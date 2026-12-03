"""Bug 145: the mg of a coffee get the same ceiling as those of a gel (`TOPES["mg"]`, 1000), so an absurd value is
refused with a sentence instead of making the day's total infinite and the day impossible to open (error 500).

Plans: `apuntar-comida` R-225, R-226 (the day always opens); R7 of the 109 (a reasonable ceiling per unit).
Every value is invented.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from tridata.nutricion import DESDE_SIEMPRE, Ajustes, RegistroComidas
from tridata.nutricion.suplementacion import Suplementacion
from tridata.web import crear_app

HOY = date(2026, 10, 21)
AHORA = datetime(2026, 10, 21, 16, 40)
CAFE = {"que": "cafe", "forma": "doble", "hora": "10:00"}


@pytest.fixture
def db(tmp_path) -> Path:
    db = tmp_path / "data.sqlite3"
    RegistroComidas(db)
    return db


@pytest.fixture
def sup(db) -> Suplementacion:
    return Suplementacion(db)


@pytest.fixture
def cliente(db) -> TestClient:
    ajustes = Ajustes(db)
    ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04}, desde=DESDE_SIEMPRE)
    return TestClient(crear_app(RegistroComidas(db), None, ajustes, hoy=lambda: HOY, ahora=lambda: AHORA))


def test_un_cafe_de_mas_de_1000_mg_se_rechaza(sup):
    with pytest.raises(ValueError, match=r"^los mg de cafeína: 1500 es demasiado \(como mucho 1000\)$"):
        sup.apuntar(HOY, {**CAFE, "mg": 1500}, hoy=HOY, ahora=AHORA)
    assert sup.tomas_del_dia(HOY) == []


def test_cambiar_un_cafe_a_mas_de_1000_mg_no_cambia(sup):
    toma = sup.apuntar(HOY, {**CAFE, "mg": 130}, hoy=HOY, ahora=AHORA)
    with pytest.raises(ValueError, match="como mucho 1000"):
        sup.cambiar(toma["id"], {"mg": 1e308})
    assert sup.toma(toma["id"]) == toma


@pytest.mark.parametrize("mg", [130, 1000])
def test_un_cafe_de_hasta_1000_mg_se_guarda_como_siempre(sup, mg):  # «NO debe haber cambiado»
    toma = sup.apuntar(HOY, {**CAFE, "mg": mg}, hoy=HOY, ahora=AHORA)
    assert toma["mg"] == mg and sup.resumen(HOY)["cafeina_mg"] == mg


def test_api_cafe_enorme_es_422_y_el_dia_se_sigue_abriendo(cliente, db):
    for _ in range(2):  # two coffees of 1e308 mg summed `inf` in the day and broke its JSON (500)
        r = cliente.post("/api/toma", json={"dia": HOY.isoformat(), **CAFE, "mg": 1e308})
        assert r.status_code == 422 and "como mucho 1000" in r.json()["error"]
    assert Suplementacion(db).tomas_del_dia(HOY) == []
    assert cliente.get(f"/api/dia?fecha={HOY.isoformat()}").status_code == 200
