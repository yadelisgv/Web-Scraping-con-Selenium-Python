import pytest

from app import parser
from conftest import FIXTURES


def test_listing_ids_skip_articles_without_id():
    html = (FIXTURES / "listado.html").read_text(encoding="utf-8")
    assert parser.parse_listing_ids(html) == ["101", "102", "103"]


def test_parse_full_listing():
    data = parser.parse_listing((FIXTURES / "ficha_101.html").read_text(encoding="utf-8"))
    assert data["titulo"] == "Piso en venta en calle Larios"
    assert data["localizacion"] == "Centro"
    assert data["precio"] == 245000
    assert data["caracteristicas_basicas"] == ["90 m² construidos", "3 habitaciones"]
    assert data["ubicacion"] == ["Calle Larios", "Centro", "Málaga"]


def test_optional_fields_do_not_break():
    data = parser.parse_listing((FIXTURES / "ficha_102.html").read_text(encoding="utf-8"))
    assert data["precio"] == 410000 and data["localizacion"] is None and data["ubicacion"] == []


def test_changed_html_raises_clear_error():
    with pytest.raises(parser.ParseError, match="título"):
        parser.parse_listing((FIXTURES / "ficha_103.html").read_text(encoding="utf-8"))
