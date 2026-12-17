"""Unit 179 in a real Chromium at 390 × 844, light and dark: Ajustes › «Lo que ha hecho el coach» with the team in four.

R3 (R-563, R-564, C-732): the note Hooke left shows signed «Hooke · nota» and the change Watt made «Watt», each with
when; both only to look at. A row of before the four (the Asistente) keeps its role.

Uses the `conftest.py` of unit 010 (temporary SQLite, no AI). Every value is invented.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.conversaciones import Conversaciones  # noqa: E402
from tridata.conversaciones.desde_pc import conversacion_pc, montar_equipo, nota_desde_pc  # noqa: E402

TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])


def _cambio_de(db, cuando: datetime, papel: str, texto: str) -> None:
    conversaciones = Conversaciones(db)
    conv = conversacion_pc(conversaciones, cuando)
    conversaciones.anadir_mensaje(conv["id"], "asistente", texto, cuando, tarjetas=[], papel=papel)


@TEMAS
def test_ajustes_firma_la_nota_de_hooke_y_el_cambio_de_watt(servidor, abrir, capturar, oscuro):  # R3 · C-732
    _cambio_de(servidor.db, datetime(2026, 10, 21, 8, 5), "entrenador",
               "Hecho: series inventadas pasan del miércoles al jueves.")
    equipo = replace(montar_equipo(servidor.db, store=None), ahora=lambda: datetime(2026, 10, 21, 9, 15))
    assert nota_desde_pc(equipo, "fisio", "Gemelo inventado cargado: nada de series dos días.").startswith("Hecho")
    p = abrir(servidor, "/ajustes", oscuro=oscuro)
    filas = p.locator("#coach .cambio-coach")
    expect(filas).to_have_count(2)
    nota, cambio = filas.nth(0), filas.nth(1)
    expect(nota).to_contain_text("Gemelo inventado cargado")
    expect(nota.locator(".firma")).to_contain_text("Hooke · nota")
    expect(nota.locator(".firma")).to_contain_text("9:15")
    assert "nota-equipo" in (nota.get_attribute("class") or "")
    expect(cambio).to_contain_text("series inventadas pasan del miércoles al jueves")
    expect(cambio.locator(".firma")).to_contain_text("Watt · Entrenador")
    expect(cambio.locator(".firma")).not_to_contain_text("nota")
    expect(p.locator("#coach").locator("button, input, textarea, select")).to_have_count(0)  # only to look at
    assert p.evaluate("document.documentElement.scrollWidth") <= 390
    p.locator("#coach").scroll_into_view_if_needed()
    capturar(p, f"179-ajustes-equipo-{'oscuro' if oscuro else 'claro'}")
