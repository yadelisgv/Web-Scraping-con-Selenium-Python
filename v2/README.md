# Web scraping de inmuebles · v2

Esta es la evolución del scraper original, que sigue en la raíz del repositorio. El motivo de cada cambio está en [`../EVOLUCION.md`](../EVOLUCION.md).

> Antes de ejecutar el scraper contra un portal real, revisa su `robots.txt` y sus términos de uso. Si el portal ofrece una API oficial, úsala. Los límites de velocidad están en `MIN_SECONDS_BETWEEN_REQUESTS`, `MAX_PAGES` y `MAX_LISTINGS`.

## Stack
Flask + gunicorn · SQLAlchemy · PostgreSQL 16 · Redis + RQ · Selenium / undetected-chromedriver (headless) · BeautifulSoup · pytest · GitHub Actions

## Ejecutar con Docker
```bash
cd v2
docker compose up --build --scale worker=2
```
- Web: http://localhost:5000 (lee de la base de datos; botón para actualizar un municipio)
- Carga nocturna de todos los municipios (cron del host):
  `0 3 * * *  cd /ruta/v2 && docker compose run --rm web python -m app.schedule_daily`

## API
| Método y ruta | Qué hace |
| --- | --- |
| `POST /v1/scrape-jobs` `{"municipio": "malaga"}` | Encola un job y devuelve `202` + `job_id` |
| `GET /v1/scrape-jobs/<job_id>` | Estado del job, `items_ok` e `items_failed` |
| `GET /v1/listings?municipio=&max_price=&page=` | Inmuebles guardados, paginados |
| `GET /v1/listings/<id>/prices` | Histórico de precios de un inmueble |

## Reprocesar sin volver a scrapear
Si el portal cambia su HTML, se corrige `app/parser.py` y se reprocesa el HTML guardado de ese día:
```bash
python -m app.reprocess 2026-12-18
```

## Tests
No hacen ninguna petición real: usan HTML de ejemplo en `tests/fixtures/` y un navegador falso.
```bash
cd v2
pip install -r requirements-dev.txt
pytest -q
```
La CI ejecuta los tests sobre SQLite y PostgreSQL.

## Estructura
| Fichero | Responsabilidad |
| --- | --- |
| `app/main.py` | API y página web (Flask) |
| `app/pipeline.py` | Un job = un municipio: listado(s) → fichas → raw → parseo → upsert + histórico |
| `app/fetcher.py` | Chrome headless, límite de velocidad y reintentos con backoff |
| `app/parser.py` | Extracción de campos (sin red, testeable) |
| `app/storage.py` | Guardado del HTML original (en cloud sería S3/GCS) |
| `app/queue.py`, `app/worker.py` | Cola RQ y worker |
| `app/schedule_daily.py` | Encola un job por municipio (para cron) |
| `app/reprocess.py` | Reprocesa el HTML guardado |
| `app/db.py` | Tablas `listings`, `price_history`, `scrape_jobs` |
