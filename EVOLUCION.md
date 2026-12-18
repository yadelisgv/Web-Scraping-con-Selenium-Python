# Evolución del proyecto: de v1 a v2

El scraper original (**v1**) se conserva intacto en la raíz del repositorio y en la rama `v1-original`. La nueva versión (**v2**) está en [`v2/`](v2/). Este documento explica qué estaba mal en v1, cómo se corrigió y por qué.

## 1. Arquitectura v1 (original)

![Arquitectura v1](docs/evolucion/1_scraper_v1.png)

Un único proceso Flask. Al enviar el formulario, la propia petición HTTP abre un Chrome con ventana, carga el listado del municipio, espera 10–12 s, recoge los ids y visita 6 fichas con más esperas. BeautifulSoup extrae los campos y se pinta una tabla. No se guarda nada.

## 2. Requisitos revisados

**Funcionales**
- Elegir un municipio de Málaga y ver sus inmuebles en venta.
- Extraer título, localización, precio, características y ubicación.
- (Nuevo) Guardar el histórico para ver la evolución de precios.

**No funcionales**
- Latencia percibida: el usuario no debe esperar minutos con la página colgada.
- Robustez: si cambia el HTML, avisar y no romperse con un error 500.
- Frescura: datos de menos de 24 h bastan.
- Buen ciudadano: límite de peticiones, `robots.txt` y términos de uso.
- Coste: un navegador consume mucha memoria; hay que limitar cuántos corren a la vez.

**Estimación:** 20 municipios, unas decenas de fichas por municipio en cada job (`MAX_LISTINGS=60`) y ~8 s entre peticiones por worker → ~10 min por municipio con un worker y ~1,5 h por noche para todos; con 2–3 workers cabe de sobra. El cuello de botella es **descargar páginas**, no la base de datos.

## 3. Problemas detectados y cómo se corrigieron

| # | Problema en v1 | Impacto | Corrección en v2 |
| --- | --- | --- | --- |
| P1 | El scraping se hacía dentro de la petición HTTP | El usuario esperaba unos 2 minutos, con riesgo de timeout | `POST /v1/scrape-jobs` → `202 + job_id`; la web lee de la BD al instante |
| P2 | Un Chrome con ventana por petición | No funcionaba en un servidor sin pantalla ni con varios usuarios a la vez | Chrome headless, uno por worker; N workers con `--scale worker=N` |
| P3 | `sleep` de 1–3 s por artículo al recorrer un HTML ya descargado | Casi un minuto perdido sin motivo | Eliminado; un `RateLimiter` espacia solo las peticiones reales |
| P4 | Sin persistencia | Cada búsqueda empezaba de cero; no había histórico | PostgreSQL: `listings`, `price_history` y `scrape_jobs` |
| P5 | Selectores fijos y `except: pass`; cualquier campo ausente → error 500 | Un cambio del portal tumbaba la app | Parser separado: título y precio obligatorios y el resto opcional; las fichas que fallan se cuentan en `items_failed` y hay una alerta en el log si menos del 95 % salen bien |
| P6 | Descarga y parseo en el mismo paso | Si el parseo fallaba, había que volver a scrapear | El HTML original se guarda (capa bronze) y `app.reprocess` lo vuelve a procesar sin tocar el portal |
| P7 | Solo 6 inmuebles, sin paginación | Muestra poco representativa | Paginación configurable (`MAX_PAGES`, `MAX_LISTINGS`) |
| P8 | Sin reintentos | Un timeout puntual perdía la ficha | Reintentos con backoff exponencial |
| P9 | Sin tests | Imposible saber si un cambio rompía algo | 11 tests con HTML de ejemplo (sin red) y CI en SQLite y PostgreSQL |

## 4. Arquitectura v2

![Arquitectura v2](docs/evolucion/2_scraper_v2.png)

1. Cada noche, `schedule_daily.py` (cron) encola un job por municipio. El usuario también puede pedir uno desde la web o la API (`202 + job_id`).
2. Los **workers** consumen la cola. Cada uno tiene su propio Chrome headless, respeta un intervalo mínimo entre peticiones y reintenta con backoff.
3. Cada página descargada se guarda tal cual en el raw storage.
4. El **parser** extrae los campos; el inmueble se guarda con upsert por `listing_id` y se añade una fila a `price_history`.
5. La web y la API leen siempre de PostgreSQL.

## 5. Decisiones y trade-offs

- **Precargar de noche frente a scrapear a demanda:** la mayoría de las consultas se sirven desde la BD en milisegundos; el scraping a demanda queda como opción y es asíncrono.
- **Separar descarga y parseo (bronze → silver):** cuesta almacenamiento, pero un cambio del HTML se arregla reprocesando, sin volver a cargar el portal.
- **Redis + RQ y no Kafka:** son decenas de jobs al día; basta una cola simple. En cloud sería SQS.
- **SQL con columnas JSON:** las relaciones (inmueble → histórico) y las consultas analíticas encajan en SQL; las características, que varían de un inmueble a otro, van en JSON.
- **Legal y ética:** límites de velocidad conservadores; antes de usarlo en serio hay que revisar los términos del portal o pedir acceso a su API.

## 6. Siguientes pasos

- Dashboard de evolución de precios por zona.
- Métricas y alertas en Prometheus/Grafana (hoy la alerta es una línea de log).
- Raw storage en S3/GCS con ciclo de vida a almacenamiento frío.
- Scrapear solo los inmuebles nuevos o cambiados para reducir peticiones.

## Diagramas editables
`docs/evolucion/*.drawio` → se abren en [app.diagrams.net](https://app.diagrams.net).
