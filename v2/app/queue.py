"""Encolado de jobs: RQ si hay Redis; si no, un hilo (solo para desarrollo local)."""
import threading

from . import config, pipeline


def enqueue(job_id: str):
    if config.REDIS_URL:
        from redis import Redis
        from rq import Queue
        Queue("scraping", connection=Redis.from_url(config.REDIS_URL)).enqueue(
            "app.pipeline.run_job", job_id, job_timeout=3600)
    else:
        threading.Thread(target=pipeline.run_job, args=(job_id,), daemon=True).start()
