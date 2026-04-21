from pathlib import Path
from typing import Optional, Dict
import yaml
from pydantic import BaseModel, Field, model_validator


# ------------------------------
# Pydantic Models for Validation
# ------------------------------

class BackoffOptions(BaseModel):
    type: str = "exponential"
    delay: int = 2000


class JobOptions(BaseModel):
    attempts: int = 1
    backoff: Optional[BackoffOptions] = None
    removeOnComplete: Optional[int] = None
    removeOnFail: Optional[int] = None


class WorkerConfig(BaseModel):
    concurrency: int = Field(gt=0, description="Must be > 0")
    lock_duration: int = Field(gt=0)
    lock_renew_time: int = Field(gt=0)
    autorun: bool = True
    use_worker_threads: bool = False

    min_workers: int = Field(ge=0)
    max_workers: int = Field(ge=0)
    concurrency_per_worker: int = Field(gt=0)

    scale_up_threshold: int = Field(gt=0)
    scale_down_threshold: int = Field(gt=0)

    min_wait_count: Optional[int] = Field(default=None, ge=0)
    min_wait_time: Optional[int] = Field(default=None, ge=0)  # seconds
    max_idle_wait: Optional[int] = Field(default=None, ge=0)  # seconds

    @model_validator(mode='after')
    def check_lock_times(self):
        if self.lock_renew_time >= self.lock_duration:
            raise ValueError('lock_renew_time must be strictly less than lock_duration')
        return self

    @model_validator(mode='after')
    def check_worker_limits(self):
        if self.min_workers > self.max_workers:
            raise ValueError('min_workers cannot exceed max_workers')
        return self

    @model_validator(mode='after')
    def check_thresholds(self):
        if self.scale_down_threshold >= self.scale_up_threshold:
            raise ValueError('scale_down_threshold must be less than scale_up_threshold')
        return self


class QueueEntry(BaseModel):
    name: str
    default_job_options: JobOptions = Field(default_factory=JobOptions)
    worker: WorkerConfig


class GlobalSettings(BaseModel):
    max_total_workers: int = Field(gt=0)


class AppConfig(BaseModel):
    global_: GlobalSettings = Field(alias='global')
    queues: Dict[str, QueueEntry]

    @model_validator(mode='after')
    def check_total_min_workers(self):
        total_min = sum(q.worker.min_workers for q in self.queues.values())
        if total_min > self.global_.max_total_workers:
            raise ValueError(
                f"Sum of min_workers across all queues ({total_min}) exceeds global.max_total_workers "
                f"({self.global_.max_total_workers})"
            )
        return self


# ------------------------------
# Loader Function
# ------------------------------
def load_config(config_path: str = "config.yml") -> AppConfig:
    """Load and validate the YAML configuration file."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with open(path, 'r') as f:
        try:
            raw_data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML syntax in {config_path}: {e}")

    if raw_data is None:
        raise ValueError(f"Configuration file {config_path} is empty.")

    try:
        config = AppConfig.model_validate(raw_data)
    except Exception as e:
        # Pydantic ValidationError provides detailed messages
        raise ValueError(f"Configuration validation failed:\n{e}")

    return config