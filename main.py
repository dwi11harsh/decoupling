import asyncio
from bullmq import Queue, Worker
from config_models import load_config


async def default_processor(job):
    print(f"[{job.queueName}] Processing job {job.id}: {job.data}")
    # Simulate work
    await asyncio.sleep(1)
    print(f"[{job.queueName}] Job {job.id} completed.")


async def main():
    # 1. load and validate config
    try:
        config = load_config("config.yml")
    except Exception as e:
        print(f"🔴 Failed to load configuration: {e}")
        return

    print("✅ Configuration loaded successfully.")

    # Redis connection options (adjust as needed)
    redis_opts = {"host": "localhost", "port": 6379}

    # 2. Initialize all queues from config
    queues = {}
    for key, entry in config.queues.items():
        queues[key] = Queue(
            entry.name,
            {"connection": redis_opts}
        )
        print(f"📦 Queue '{entry.name}' initialized.")

    # 3. Initialize workers based on configuration
    workers = []
    for key, entry in config.queues.items():
        worker_config = entry.worker

        # Create the worker with options from config
        worker = Worker(
            entry.name,
            default_processor,
            {
                "connection": redis_opts,
                "concurrency": worker_config.concurrency,
                "lockDuration": worker_config.lock_duration,
                "lockRenewTime": worker_config.lock_renew_time,
                "autorun": worker_config.autorun,
            }
        )
        workers.append(worker)
        print(
            f"👷 Worker for '{entry.name}' started (concurrency={worker_config.concurrency}, "
            f"min_workers={worker_config.min_workers}, max_workers={worker_config.max_workers})"
        )

    # 4. (Optional) Add a sample job to demonstrate
    if "email_notifications" in queues:
        await queues["email_notifications"].add(
            "welcome-email",
            {"user_id": 123, "template": "welcome"},
        )
        print("📧 Added sample job to 'email-queue'")

    # Keep the process alive
    print("🚀 System running. Press Ctrl+C to exit.")
    try:
        await asyncio.Event().wait()
    except asyncio.CancelledError:
        pass
    finally:
        # Cleanup
        print("🔴 Shutting down...")
        for worker in workers:
            await worker.close()
        for queue in queues.values():
            await queue.close()


if __name__ == "__main__":
    asyncio.run(main())