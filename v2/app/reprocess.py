"""Reprocesa el HTML guardado de un día sin volver a descargar nada.
Uso: python -m app.reprocess 2026-12-18"""
import glob
import logging
import os
import sys
from datetime import datetime

from sqlalchemy import select

from . import config, db, parser, pipeline, storage


def reprocess(day: str) -> tuple[int, int]:
    ok = failed = 0
    engine = db.get_engine()
    for path in sorted(glob.glob(os.path.join(config.RAW_STORAGE_DIR, "fichas", day, "*.html"))):
        name = os.path.basename(path)[:-5]
        listing_id, ts = name.rsplit("_", 1)
        try:
            with open(path, encoding="utf-8") as f:
                data = parser.parse_listing(f.read())
            with engine.begin() as conn:
                municipio = conn.execute(select(db.listings.c.municipio)
                                         .where(db.listings.c.listing_id == listing_id)).scalar()
                if municipio is None:
                    raise ValueError("inmueble desconocido; no se sabe su municipio")
                seen = datetime.strptime(ts, storage.TS_FORMAT)
                if conn.execute(select(db.price_history.c.listing_id).where(
                        db.price_history.c.listing_id == listing_id,
                        db.price_history.c.scraped_at == seen)).first():
                    continue  # ya procesado
                pipeline.upsert_listing(conn, listing_id, municipio, data, seen)
            ok += 1
        except Exception as e:  # noqa: BLE001
            failed += 1
            logging.warning("%s: %s", name, e)
    return ok, failed


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("ok=%d failed=%d" % reprocess(sys.argv[1]))
