"""API v2 (Flask, como v1): ya no scrapea dentro de la petición; encola un job y
sirve los datos desde la base de datos."""
import logging

from flask import Flask, abort, jsonify, render_template, request, url_for
from sqlalchemy import func, select

from . import config, db, pipeline, queue

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
app = Flask(__name__)


def _listings(municipio=None, max_price=None, page=1, per_page=20):
    t = db.listings
    stmt = select(t)
    if municipio:
        stmt = stmt.where(t.c.municipio == municipio)
    if max_price:
        stmt = stmt.where(t.c.precio <= max_price)
    stmt = stmt.order_by(t.c.last_seen.desc(), t.c.listing_id).limit(per_page).offset((page - 1) * per_page)
    with db.get_engine().connect() as conn:
        rows = [dict(r) for r in conn.execute(stmt).mappings()]
    for r in rows:
        for k in ("first_seen", "last_seen"):
            r[k] = r[k].isoformat()
    return rows


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.post("/v1/scrape-jobs")
def create_scrape_job():
    municipio = (request.get_json(silent=True) or {}).get("municipio") or request.form.get("municipio")
    if municipio not in config.MUNICIPIOS:
        abort(400, description=f"municipio no válido; opciones: {sorted(config.MUNICIPIOS)}")
    job_id = pipeline.create_job(municipio)
    queue.enqueue(job_id)
    return jsonify(job_id=job_id, status="queued",
                   status_url=url_for("get_scrape_job", job_id=job_id)), 202


@app.get("/v1/scrape-jobs/<job_id>")
def get_scrape_job(job_id):
    t = db.scrape_jobs
    with db.get_engine().connect() as conn:
        row = conn.execute(select(t).where(t.c.job_id == job_id)).mappings().first()
    if row is None:
        abort(404)
    row = dict(row)
    for k in ("created_at", "finished_at"):
        row[k] = row[k].isoformat() if row[k] else None
    return jsonify(row)


@app.get("/v1/listings")
def list_listings():
    return jsonify(_listings(request.args.get("municipio"), request.args.get("max_price", type=int),
                             max(1, request.args.get("page", 1, type=int))))


@app.get("/v1/listings/<listing_id>/prices")
def listing_prices(listing_id):
    t = db.price_history
    with db.get_engine().connect() as conn:
        rows = conn.execute(select(t.c.precio, t.c.scraped_at).where(t.c.listing_id == listing_id)
                            .order_by(t.c.scraped_at)).mappings().all()
    if not rows:
        abort(404)
    return jsonify([{"precio": r["precio"], "scraped_at": r["scraped_at"].isoformat()} for r in rows])


@app.get("/")
def index():
    """Misma idea que la página de v1, pero lee de la BD al instante."""
    municipio = request.args.get("municipio")
    data = _listings(municipio, per_page=50) if municipio else []
    with db.get_engine().connect() as conn:
        counts = dict(conn.execute(select(db.listings.c.municipio, func.count())
                                   .group_by(db.listings.c.municipio)).all())
    return render_template("index.html", municipios=config.MUNICIPIOS, municipio=municipio,
                           data=data, counts=counts)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
