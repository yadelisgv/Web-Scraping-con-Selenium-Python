"""Parseo del HTML separado de la descarga: si el portal cambia su HTML,
se corrige aquí y se reprocesa el HTML guardado sin volver a scrapear."""
from bs4 import BeautifulSoup


class ParseError(Exception):
    pass


def _text(node):
    return node.get_text(strip=True) if node else None


def parse_listing_ids(html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.find("main", {"class": "listing-items"})
    if main is None:
        raise ParseError("no se encontró <main class='listing-items'> en el listado")
    ids = [a.get("data-element-id") for a in main.find_all("article")]
    return [i for i in ids if i]


def parse_price(raw: str) -> int:
    digits = "".join(ch for ch in raw if ch.isdigit())
    if not digits:
        raise ParseError(f"precio no numérico: {raw!r}")
    return int(digits)


def parse_listing(html: str) -> dict:
    """Devuelve los campos de una ficha. Título y precio son obligatorios;
    el resto es opcional (antes, cualquier campo ausente provocaba un error 500)."""
    soup = BeautifulSoup(html, "html.parser")
    titulo = _text(soup.find("span", {"class": "main-info__title-main"}))
    if not titulo:
        raise ParseError("falta el título (span.main-info__title-main)")
    precio_node = soup.find("span", {"class": "txt-bold"})
    if precio_node is None:
        raise ParseError("falta el precio")
    loc = _text(soup.find("span", {"class": "main-info__title-minor"}))

    def items(div_class):
        div = soup.find("div", class_=div_class)
        return [li.get_text(strip=True) for li in div.find_all("li")] if div else []

    mapa = soup.find("div", {"id": "headerMap"})
    return {
        "titulo": titulo,
        "localizacion": loc.split(",")[0].strip() if loc else None,
        "precio": parse_price(precio_node.get_text()),
        "caracteristicas_basicas": items("details-property-feature-one"),
        "caracteristicas_extra": items("details-property-feature-two"),
        "ubicacion": [li.get_text(strip=True) for li in mapa.find_all("li")] if mapa else [],
    }
