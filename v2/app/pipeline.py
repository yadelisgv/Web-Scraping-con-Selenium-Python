"""Un job = un municipio: descarga listado(s) → guarda raw → parsea fichas → upsert + histórico."""
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import insert, select, update
from sqlalchemy.dialects import postgresql, sqlite

from . import config, db, parser, storage

log = logging.getLogger("pipeline")


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def listing_page_url(municipio: str, page: int) -> str:
    base = f"{config.BASE_URL}/venta-viviendas/{municipio}-malaga/"
    return base if page == 1 else f"{base}pagina-{page}.htm"


def listing_url(listing_id: str) -> str:
    return f"{config.BASE_URL}/inmueble/{listing_id}/"


def create_job(municipio: str) -> str:
    if municipio not in config.MUNICIPIOS:
        raise ValueError(f"municipio no soportado: {municipio}")
    job_id = str(uuid.uuid4())
    with db.get_engine().begin() as conn:
        conn.execute(insert(db.scrape_jobs).values(
            job_id=job_id, municipio=municipio, status="queued", items_ok=0, items_failed=0,
            created_at=_now()))
    return job_id


def upsert_listing(conn, listing_id, municipio, data, seen_at):
    dialect = sqlite if conn.engine.dialect.name == "sqlite" else postgresql
    row = {"listing_id": listing_id, "municipio": municipio, **data,
           "first_seen": seen_at, "last_seen": seen_at}
    stmt = dialect.insert(db.listings).values(**row)
    stmt = stmt.on_conflict_do_update(
        index_elements=["listing_id"],
        set_={k: stmt.excluded[k] for k in row if k not in ("listing_id", "first_seen")})
    conn.execute(stmt)
    conn.execute(insert(db.price_history).values(
        listing_id=listing_id, precio=data["precio"], scraped_at=seen_at))


def run_job(job_id: str, fetcher=None):
    """Lo ejecuta el worker. `fetcher` se inyecta en los tests."""
    engine = db.get_engine()
    jobs = db.scrape_jobs
    with engine.begin() as conn:
        municipio = conn.execute(select(jobs.c.municipio).where(jobs.c.job_id == job_id)).scalar_one()
        conn.execute(update(jobs).where(jobs.c.job_id == job_id).values(status="running"))

    own_fetcher = fetcher is None
    ok = failed = 0
    values = {}
    try:
        if own_fetcher:
            from .fetcher import ChromeFetcher
            fetcher = ChromeFetcher()
        ids = []
        for page in range(1, config.MAX_PAGES + 1):
            html = fetcher.fetch(listing_page_url(municipio, page))
            storage.save_html("listados", f"{municipio}_p{page}", html)
            page_ids = parser.parse_listing_ids(html)
            new = [i for i in page_ids if i not in ids]
            if not new:
                break  # no hay más páginas
            ids += new
            if len(ids) >= config.MAX_LISTINGS:
                break
        for listing_id in ids[:config.MAX_LISTINGS]:
            try:
                html = fetcher.fetch(listing_url(listing_id))
                seen_at = _now()
                storage.save_html("fichas", listing_id, html, at=seen_at)
                data = parser.parse_listing(html)
                with engine.begin() as conn:
                    upsert_listing(conn, listing_id, municipio, data, seen_at)
                ok += 1
            except Exception as e:  # una ficha mala no tumba el job
                failed += 1
                log.warning("ficha %s: %s", listing_id, e)
        values = {"status": "done"}
        total = ok + failed
        if total and ok / total < config.PARSE_OK_ALERT_THRESHOLD:
            log.error("ALERTA job=%s municipio=%s: solo %.0f%% de fichas OK, ¿ha cambiado el HTML?",
                      job_id, municipio, 100 * ok / total)
    except Exception as e:
        log.exception("job %s falló", job_id)
        values = {"status": "failed", "error": str(e)}
    finally:
        if own_fetcher and fetcher is not None:
            fetcher.close()
        with engine.begin() as conn:
            conn.execute(update(jobs).where(jobs.c.job_id == job_id).values(
                items_ok=ok, items_failed=failed, finished_at=_now(), **values))
    log.info("job=%s municipio=%s ok=%d failed=%d", job_id, municipio, ok, failed)
