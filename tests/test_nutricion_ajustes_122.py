"""Unit 122 (REC-62 of `ver-dia-movil`): Nutrición › Día and Ajustes with the look of 2026-12-02 — the texts served.

Plans: R-377..R-382 · C-477..C-482. R1 and R4 of the unit, at the level of the static files the app serves (the
screen itself is in `tests/e2e/test_nutricion_ajustes_122_e2e.py`). Only the presentation changes: `/api/dia` is
not touched. Every value is invented; nothing calls Garmin or any outside service.
"""
from __future__ import annotations

from datetime import date, datetime
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient

from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 10, 21)


@pytest.fixture
def cliente(tmp_path) -> TestClient:
    db = tmp_path / "data.sqlite3"
    ajustes = Ajustes(db)
    ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000}, desde=DESDE_SIEMPRE)
    return TestClient(crear_app(RegistroComidas(db), MagicMock(), ajustes, hoy=lambda: HOY, pesos=RegistroPeso(db),
                                objetivos=ObjetivosDia(db), store=DataStore(db),
                                ahora=lambda: datetime(2026, 10, 21, 10, 0)))


def _servido(cliente: TestClient, ruta: str) -> str:
    r = cliente.get(ruta)
    assert r.status_code == 200, ruta
    return r.text


def test_dos_barras_y_sin_el_parrafo(cliente):  # R1 · R-377, C-477
    app = _servido(cliente, "/static/app.js")
    pagina = _servido(cliente, "/")
    assert ">Objetivo<" in pagina and ">Actual<" in pagina  # P-20261202-bd4a6935: «Objetivo» / «Actual»
    assert 'id="barra-ahora"' in pagina
    for viejo in ("Con lo hecho ahora", "si cumples el plan", "Te quedan para comer"):
        assert viejo not in app and viejo not in pagina, viejo
    # the other levels (−30 / −20 / −10) are not under the bars any more: they live in «ajustar el día»
    assert 'id="otros"' not in pagina


def test_textos_del_balance(cliente):  # R4 · R-380, C-480
    app = _servido(cliente, "/static/app.js")
    for nuevo in ("Balance de hoy", "Balance del día", "según el gasto estimado", "Media de la semana", "kcal/día"):
        assert nuevo in app, nuevo
    pagina = _servido(cliente, "/")
    assert ">Tu día<" not in pagina
    assert '"Tu día"' not in app


def test_ajustar_el_dia_con_como_se_calcula_plegado(cliente):  # R2 · R-378, C-478
    pagina = _servido(cliente, "/")
    hoja = pagina[pagina.index('<dialog id="hoja"'):pagina.index("</dialog>")]
    orden = [hoja.index(f'id="{i}"') for i in ("bloque-gasto", "objetivo-hoy", "previsto", "bloque-nivel",
                                                  "como-se-calcula", "bloque-garmin")]
    assert orden == sorted(orden), "the sheet reads top to bottom: expenditure, objective, training, levels, how"
    assert '<details id="como-se-calcula"' in hoja


def test_ajustes_con_cabecera_e_iconos(cliente):  # R6 · R-382, C-482
    pagina = _servido(cliente, "/ajustes")
    assert 'id="cabecera-ajustes"' in pagina
    assert "/static/icono-app-180.png" in pagina
    assert pagina.count('class="icono-grupo') >= 6
