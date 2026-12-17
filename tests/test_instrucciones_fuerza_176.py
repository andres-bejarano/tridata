"""Unit 176 (P-20261217-a4662cb8): what the coach reads says the truth about the strength. Since unit 165 get_contexto
carries the gym of the last 14 days (`fuerza`), the strength sessions of Garmin still «sin apuntar»
(`fuerza_sin_apuntar`) and the names of exercise used (`ejercicios_de_fuerza`); the text of the server and the help of
get_fuerza still said it did not. get_plan names the short name and, on past days, the state. Only texts change."""

from __future__ import annotations

import asyncio
from datetime import date, datetime

import pytest

from tridata.conversaciones.desde_pc import montar_equipo
from tridata.mcp_server import INSTRUCTIONS, build_server
from tridata.storage import DataStore

HOY = date(2026, 10, 21)
AHORA = datetime(2026, 10, 21, 9, 0)


@pytest.fixture
def herramientas(tmp_path):
    db = tmp_path / "tridata.sqlite3"
    store = DataStore(db)
    medicos = tmp_path / "medicos"
    medicos.mkdir()
    equipo = montar_equipo(db, store=store, medicos_dir=medicos, token=tmp_path / "google-token.json",
                           hoy=lambda: HOY, ahora=lambda: AHORA)
    server = build_server(store, equipo=equipo)
    return {t.name: t for t in asyncio.run(server.list_tools())}


def test_las_instrucciones_dicen_que_la_fuerza_esta_en_el_contexto():  # R1
    texto = " ".join(INSTRUCTIONS.split())  # the text is wrapped at any word
    assert "NOT in get_contexto" not in texto
    parrafo = texto[texto.index("`fuerza`") - 200:]
    for clave in ("get_contexto", "`fuerza`", "`fuerza_sin_apuntar`", "`ejercicios_de_fuerza`", "14 days"):
        assert clave in parrafo, clave
    # the old records and the last times of one exercise, with get_fuerza
    assert "get_fuerza" in parrafo
    # writing it down still asks first
    preparar = parrafo.index("preparar_fuerza")
    si = parrafo.index("«sí»", preparar)
    assert si < parrafo.index("apuntar_fuerza", si)


def test_la_ayuda_de_get_fuerza_ya_no_dice_que_no_esta(herramientas):  # R2
    ayuda = herramientas["get_fuerza"].description
    assert "it is not in get_contexto" not in ayuda
    assert "also in get_contexto" in ayuda


def test_la_ayuda_de_get_plan_nombra_nombre_corto_y_estado(herramientas):  # R2
    ayuda = herramientas["get_plan"].description
    assert "nombre_corto" in ayuda and "estado" in ayuda and "fuera_del_plan" in ayuda


def test_ninguna_herramienta_cambia_de_argumentos(herramientas):  # R3
    assert set(herramientas["get_fuerza"].input_schema["properties"]) == {"ejercicio", "desde", "hasta"}
    assert set(herramientas["get_plan"].input_schema["properties"]) == {"plan"}
