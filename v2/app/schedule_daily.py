"""Carga nocturna: encola un job por municipio. Pensado para cron, p. ej.:
   0 3 * * *  docker compose run --rm api python -m app.schedule_daily"""
import logging

from . import config, pipeline, queue

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for municipio in config.MUNICIPIOS:
        job_id = pipeline.create_job(municipio)
        queue.enqueue(job_id)
        logging.info("encolado %s → %s", municipio, job_id)
