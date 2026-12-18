from sqlalchemy import func, select

from app import db, fetcher, pipeline
from app.main import app


def run(fake):
    job_id = pipeline.create_job("malaga")
    pipeline.run_job(job_id, fetcher=fake)
    return job_id


def test_job_stores_listings_and_counts_failures(fake_fetcher):
    job_id = run(fake_fetcher)
    client = app.test_client()
    job = client.get(f"/v1/scrape-jobs/{job_id}").get_json()
    assert job["status"] == "done" and job["items_ok"] == 2 and job["items_failed"] == 1
    listings = client.get("/v1/listings?municipio=malaga").get_json()
    assert {l["listing_id"] for l in listings} == {"101", "102"}


def test_rerun_upserts_and_builds_price_history(fake_fetcher):
    run(fake_fetcher)
    run(fake_fetcher)
    with db.get_engine().connect() as conn:
        assert conn.execute(select(func.count()).select_from(db.listings)).scalar() == 2
        assert conn.execute(select(func.count()).select_from(db.price_history)).scalar() == 4
    prices = app.test_client().get("/v1/listings/101/prices").get_json()
    assert [p["precio"] for p in prices] == [245000, 245000]


def test_api_rejects_unknown_municipio():
    r = app.test_client().post("/v1/scrape-jobs", json={"municipio": "atlantis"})
    assert r.status_code == 400


def test_api_enqueues_and_returns_202(monkeypatch):
    queued = []
    monkeypatch.setattr("app.queue.enqueue", queued.append)
    r = app.test_client().post("/v1/scrape-jobs", json={"municipio": "nerja"})
    assert r.status_code == 202 and queued == [r.get_json()["job_id"]]


def test_index_page_reads_from_db(fake_fetcher):
    run(fake_fetcher)
    html = app.test_client().get("/?municipio=malaga").get_data(as_text=True)
    assert "Piso en venta en calle Larios" in html and "245.000" in html


def test_retries_with_backoff():
    calls, sleeps = [], []

    def flaky(url):
        calls.append(url)
        if len(calls) < 3:
            raise RuntimeError("timeout")
        return "ok"

    assert fetcher.with_retries(flaky, "u", retries=3, base_delay=2, sleep=sleeps.append) == "ok"
    assert sleeps == [2, 4]


def test_reprocess_saved_html_without_fetching(fake_fetcher):
    import datetime as dt
    from app import reprocess
    run(fake_fetcher)
    n_calls = len(fake_fetcher.calls)
    day = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    ok, failed = reprocess.reprocess(day)
    assert ok == 0 and failed == 1  # 101 y 102 ya estaban procesadas: no se duplican  # la ficha 103 sigue sin poder parsearse
    assert len(fake_fetcher.calls) == n_calls  # no se ha descargado nada nuevo
    with db.get_engine().connect() as conn:
        assert conn.execute(select(func.count()).select_from(db.price_history)).scalar() == 2
