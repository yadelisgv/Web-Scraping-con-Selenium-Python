"""Configuración por variables de entorno."""
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./v2_local.db")
REDIS_URL = os.getenv("REDIS_URL")            # sin Redis, los jobs se ejecutan en un hilo (solo local)
RAW_STORAGE_DIR = os.getenv("RAW_STORAGE_DIR", "./raw")
BASE_URL = os.getenv("PORTAL_BASE_URL", "https://www.idealista.com")
MAX_PAGES = int(os.getenv("MAX_PAGES", "3"))            # páginas de listado por municipio
MAX_LISTINGS = int(os.getenv("MAX_LISTINGS", "60"))     # fichas por job (límite de cortesía)
MIN_SECONDS_BETWEEN_REQUESTS = float(os.getenv("MIN_SECONDS_BETWEEN_REQUESTS", "8"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
PARSE_OK_ALERT_THRESHOLD = float(os.getenv("PARSE_OK_ALERT_THRESHOLD", "0.95"))

MUNICIPIOS = {
    "malaga": "Málaga", "marbella": "Marbella", "fuengirola": "Fuengirola",
    "torremolinos": "Torremolinos", "benalmadena": "Benalmádena", "estepona": "Estepona",
    "mijas": "Mijas", "ronda": "Ronda", "velez-malaga": "Vélez-Málaga", "antequera": "Antequera",
    "nerja": "Nerja", "alhaurin-de-la-torre": "Alhaurín de la Torre", "manilva": "Manilva",
    "coin": "Coín", "alora": "Álora", "torrox": "Torrox", "casares": "Casares",
    "archidona": "Archidona", "monda": "Monda", "cartama": "Cártama",
}
