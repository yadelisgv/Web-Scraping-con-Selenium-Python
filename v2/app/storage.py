"""Raw storage (capa bronze): el HTML tal cual se descargó. En cloud: S3/GCS."""
import os
from datetime import datetime, timezone

from . import config


TS_FORMAT = "%Y%m%dT%H%M%S%fZ"


def save_html(kind: str, key: str, html: str, at: datetime | None = None) -> str:
    """`at` (UTC, naive) es el momento del scraping; va en el nombre del fichero
    para que el reproceso use la misma fecha que el histórico de precios."""
    at = at or datetime.now(timezone.utc).replace(tzinfo=None)
    ts = at.strftime(TS_FORMAT)
    folder = os.path.join(config.RAW_STORAGE_DIR, kind, at.strftime("%Y-%m-%d"))
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{key}_{ts}.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path
