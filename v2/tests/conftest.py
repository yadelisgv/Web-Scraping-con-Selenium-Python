import os
import pathlib

import pytest

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


class FakeFetcher:
    """Sustituye al navegador: devuelve HTML de fixtures según la URL."""

    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def fetch(self, url):
        self.calls.append(url)
        for key, name in self.pages.items():
            if url.endswith(key):
                return (FIXTURES / name).read_text(encoding="utf-8")
        return "<html><main class='listing-items'></main></html>"  # página vacía

    def close(self):
        pass


@pytest.fixture()
def fake_fetcher():
    return FakeFetcher({
        "/venta-viviendas/malaga-malaga/": "listado.html",
        "/inmueble/101/": "ficha_101.html",
        "/inmueble/102/": "ficha_102.html",
        "/inmueble/103/": "ficha_103.html",
    })


@pytest.fixture(autouse=True)
def setup_db(tmp_path, monkeypatch):
    from app import config, db
    url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setattr(config, "DATABASE_URL", url)
    monkeypatch.setattr(config, "RAW_STORAGE_DIR", str(tmp_path / "raw"))
    monkeypatch.setattr(config, "REDIS_URL", None)
    db.reset_engine()
    yield
    db.metadata.drop_all(db.get_engine())
    db.reset_engine()
