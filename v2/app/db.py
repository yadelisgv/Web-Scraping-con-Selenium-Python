"""Esquema: inmuebles, histórico de precios y jobs de scraping (antes no se guardaba nada)."""
from sqlalchemy import (JSON, BigInteger, Column, DateTime, ForeignKey, Integer, MetaData,
                        PrimaryKeyConstraint, String, Table, Text, create_engine)

from . import config

metadata = MetaData()

listings = Table(
    "listings", metadata,
    Column("listing_id", String(32), primary_key=True),
    Column("municipio", String(64), nullable=False, index=True),
    Column("titulo", Text, nullable=False),
    Column("localizacion", Text),
    Column("precio", BigInteger, nullable=False),          # último precio visto
    Column("caracteristicas_basicas", JSON),
    Column("caracteristicas_extra", JSON),
    Column("ubicacion", JSON),
    Column("first_seen", DateTime, nullable=False),
    Column("last_seen", DateTime, nullable=False),
)

price_history = Table(
    "price_history", metadata,
    Column("listing_id", String(32), ForeignKey("listings.listing_id"), nullable=False),
    Column("precio", BigInteger, nullable=False),
    Column("scraped_at", DateTime, nullable=False),
    PrimaryKeyConstraint("listing_id", "scraped_at"),
)

scrape_jobs = Table(
    "scrape_jobs", metadata,
    Column("job_id", String(36), primary_key=True),
    Column("municipio", String(64), nullable=False),
    Column("status", String(20), nullable=False),   # queued | running | done | failed
    Column("items_ok", Integer, nullable=False, default=0),
    Column("items_failed", Integer, nullable=False, default=0),
    Column("error", Text),
    Column("created_at", DateTime, nullable=False),
    Column("finished_at", DateTime),
)

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(config.DATABASE_URL, future=True)
        metadata.create_all(_engine)
    return _engine


def reset_engine():
    global _engine
    _engine = None
