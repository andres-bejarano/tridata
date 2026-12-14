"""Unidad 154 (S2 de la auditoría): toda respuesta de la web lleva las cabeceras que impiden enmarcarla en otra página.

`crear_app` con una SQLite temporal y el intérprete doblado, como `tests/test_origen_web.py`. Datos inventados.
"""
from datetime import date
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient

from tridata.nutricion import DESDE_SIEMPRE, Ajustes, RegistroComidas
from tridata.web import crear_app

HOY = date(2026, 3, 4)
ESPERADAS = {
    "content-security-policy": "frame-ancestors 'none'",
    "x-frame-options": "DENY",
    "x-content-type-options": "nosniff",
    "referrer-policy": "same-origin",
}


@pytest.fixture
def cliente(tmp_path):
    registro = RegistroComidas(tmp_path / "data.sqlite3")
    ajustes = Ajustes(tmp_path / "data.sqlite3")
    ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04}, desde=DESDE_SIEMPRE)
    return TestClient(crear_app(registro, MagicMock(), ajustes, hoy=lambda: HOY))


def _comprueba(respuesta):
    for nombre, valor in ESPERADAS.items():
        assert respuesta.headers.get(nombre) == valor, (nombre, respuesta.headers.get(nombre))


@pytest.mark.parametrize("ruta", ["/", "/api/hoy", "/static/app.js", "/sw.js", "/no-existe-154"])
def test_r1_cada_respuesta_lleva_las_cuatro_cabeceras(cliente, ruta):
    _comprueba(cliente.get(ruta))


def test_r1_tambien_el_403_del_filtro_de_origen(cliente):
    respuesta = cliente.get("/", headers={"host": "otra-web.example"})
    assert respuesta.status_code == 403
    _comprueba(respuesta)


def test_r2_la_csp_solo_restringe_el_marco(cliente):
    assert cliente.get("/").headers["content-security-policy"] == "frame-ancestors 'none'"
