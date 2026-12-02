"""Unit 029 in a real Chromium at 390 × 844, light and dark: the app in five tabs (four since unit 080) (Hoy · Nutrición · Fitness ·
Asistente · Ajustes); Nutrición with its selector Día · Balance · Recetas; Hoy, Fitness and Asistente say in one
sentence what they will bring; the dictation box only in Nutrición › Día; the addresses of before.
Unit 030 (decision of 2026-10-24): the app opens in Hoy, which now has its four cards and the box (R1, R8 of
unit 030); `/#hoy` and reloading in Hoy open Hoy. Fitness and Asistente still say what they will bring.

Uses the `conftest.py` of unit 010 (temporary SQLite, every outside service doubled). Invented data only.
Plans v6 (surface, P-20261023-a848b00b) · `pedir-al-asistente` S-16. R1-R7 of the unit.

Unit 080 (P-20261105-cf32bea5, S-23, S-6, S-27): FOUR tabs (Hoy · Nutrición · Fitness · Ajustes), without the
Asistente; Hoy has three cards (comida, entreno, cómo llegas) and no box to write or dictate is anywhere; an old
`#asistente` opens Nutrición › Día.
"""
from __future__ import annotations

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.nutricion.recetas import Recetario  # noqa: E402

TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])
PESTANAS = ["Hoy", "Nutrición", "Fitness", "Ajustes"]  # unit 080 (S-23)
PARTES = ["Día", "Balance", "Recetas"]
PRONTO = {"fitness": "Tu forma"}  # unit 123 (R-383): the first of its four blocks


def _textos(locator) -> list[str]:
    return [t.strip() for t in locator.all_inner_texts()]


def _marcada(p) -> str:
    return p.locator('nav.pestanas .pestana[aria-current="page"]').inner_text().strip()


def _parte_marcada(p) -> str:
    return p.locator('#partes [aria-current="page"]').inner_text().strip()


def _sin_scroll(p, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 390, f"{pantalla}: horizontal scroll ({ancho}px)"


# -- R1, R2: five tabs, and Nutrición › Día (unit 030: the app opens in Hoy, see test_direcciones_de_antes) ------

@TEMAS
def test_cinco_pestanas_y_nutricion_dia(servidor, abrir, capturar, oscuro):  # R1 · R2
    servidor.dia_de_prueba()
    sufijo = "-oscuro" if oscuro else "-claro"
    p = abrir(servidor, "/#dia", oscuro=oscuro)
    assert _textos(p.locator("nav.pestanas .pestana")) == PESTANAS
    assert _marcada(p) == "Nutrición"
    expect(p.locator("section#dia")).to_be_visible()
    expect(p.locator("#queda-cifra")).not_to_have_text("—")
    expect(p.locator("#barra")).to_be_visible()
    p.locator("#lista-dia .seccion-abrir").first.click()  # unit 122 (R-379): the sections come folded
    expect(p.locator("#lista-dia .fila", has_text="Avena")).to_be_visible()
    expect(p.locator("#partes")).to_be_visible()
    assert _textos(p.locator("#partes a")) == PARTES
    assert _parte_marcada(p) == "Día"
    for b in p.locator("nav.pestanas .pestana").all() + p.locator("#partes a").all():
        assert b.bounding_box()["height"] >= 44
    _sin_scroll(p, "día")
    capturar(p, f"dia-con-selector{sufijo}")


# -- R2, R7: the selector of Nutrición -------------------------------------------------------------------------

@TEMAS
def test_selector_de_nutricion(servidor, abrir, capturar, oscuro):  # R2 · R7
    servidor.semana_de_prueba()
    Recetario(servidor.db).crear_fijo({"nombre": "dátiles de prueba", "kcal": 280, "por": "100g"})
    sufijo = "-oscuro" if oscuro else "-claro"
    p = abrir(servidor, "/#dia", oscuro=oscuro)

    p.locator("#partes a", has_text="Balance").click()
    expect(p).to_have_url(servidor.url + "/#balance")
    expect(p.locator("section#balance")).to_be_visible()
    expect(p.locator("section#dia")).to_be_hidden()
    expect(p.locator("#balance-semana .fila-dia")).to_have_count(7)
    assert _marcada(p) == "Nutrición"
    assert _parte_marcada(p) == "Balance"
    _sin_scroll(p, "balance")
    capturar(p, f"balance{sufijo}")
    # a day tapped in Balance opens in Nutrición › Día (unit 017)
    p.locator("#balance-semana .fila-dia").nth(0).click()
    expect(p.locator("section#dia")).to_be_visible()
    expect(p.locator("body")).to_have_attribute("data-dia", "2026-10-19")
    assert _parte_marcada(p) == "Día"
    # «Día» while in Día goes back to today (what Hoy in Hoy did)
    p.locator("#partes a", has_text="Día").click()
    expect(p.locator("body")).to_have_attribute("data-dia", "2026-10-21")
    expect(p.locator("section#dia")).to_be_visible()

    p.locator("#partes a", has_text="Recetas").click()
    expect(p.locator("section#recetas")).to_be_visible()
    assert _parte_marcada(p) == "Recetas"
    assert _marcada(p) == "Nutrición"
    _sin_scroll(p, "recetas")
    capturar(p, f"recetas{sufijo}")
    caja = p.locator("#apartado-fijos")
    caja.locator(".elemento", has_text="dátiles de prueba").click()
    calc = caja.locator(".ficha .calculadora")
    calc.get_by_label("¿Cuánto has cogido? (g)").fill("6")
    calc.get_by_role("button", name="Apuntar en hoy").click()
    expect(p.locator("#recetas-mensaje")).to_contain_text("Apuntado en hoy: dátiles de prueba")
    p.locator("#partes a", has_text="Día").click()
    expect(p.locator("#lista-dia .fila", has_text="dátiles de prueba")).to_be_visible()


# -- R3: the «coming soon» screens (unit 030: Hoy is no longer one: its cards, and the box, R8 of unit 030) ------

@TEMAS
def test_pantallas_llega_pronto(servidor, abrir, capturar, oscuro):  # R3
    sufijo = "-oscuro" if oscuro else "-claro"
    p = abrir(servidor, "/#dia", oscuro=oscuro)
    p.locator("nav.pestanas .pestana", has_text="Hoy").click()
    expect(p).to_have_url(f"{servidor.url}/#hoy")
    expect(p.locator("section#hoy")).to_be_visible()
    expect(p.locator("section#hoy h1")).to_have_text("Hoy")
    expect(p.locator("section#hoy #hoy-comida")).to_be_visible()
    expect(p.locator("section#dia")).to_be_hidden()
    expect(p.locator("#partes")).to_be_hidden()
    expect(p.locator("#entrada")).to_have_count(0)  # unit 080 (S-6): no box
    assert _marcada(p) == "Hoy"
    _sin_scroll(p, "hoy")
    for sitio, nombre in (("fitness", "Fitness"),):
        p.locator("nav.pestanas .pestana", has_text=nombre).click()
        expect(p).to_have_url(f"{servidor.url}/#{sitio}")
        pantalla = p.locator(f"section#{sitio}")
        expect(pantalla).to_be_visible()
        expect(pantalla.locator("h1")).to_have_text(nombre)
        expect(pantalla).to_contain_text(PRONTO[sitio])
        expect(p.locator("section#dia")).to_be_hidden()
        expect(p.locator("#partes")).to_be_hidden()
        assert _marcada(p) == nombre
        _sin_scroll(p, sitio)
        capturar(p, f"pronto-{sitio}{sufijo}")


# -- R4 (unit 080, S-6, R2): no box to write or dictate anywhere -------------------------------------------------

def test_sin_caja_en_ninguna_parte(servidor, abrir):  # R4 · unit 080 R2
    p = abrir(servidor, "/#dia")
    for sitio in ("hoy", "dia", "balance", "recetas", "fitness"):
        p.evaluate(f"location.hash = '{sitio}'")
        expect(p.locator(f"section#{sitio}")).to_be_visible()
        expect(p.locator("#entrada")).to_have_count(0)
        expect(p.locator("#texto")).to_have_count(0)
        expect(p.locator("#grabar")).to_have_count(0)
    p.locator("nav.pestanas .pestana", has_text="Ajustes").click()
    expect(p).to_have_url(servidor.url + "/ajustes")
    expect(p.locator("#entrada")).to_have_count(0)
    expect(p.locator("#grabar")).to_have_count(0)


# -- R5: the bar in Ajustes -------------------------------------------------------------------------------------

def test_la_barra_en_ajustes(servidor, abrir, capturar):  # R5
    p = abrir(servidor, "/ajustes")
    assert _textos(p.locator("nav.pestanas .pestana")) == PESTANAS
    assert _marcada(p) == "Ajustes"
    capturar(p, "ajustes-barra")
    p.locator("nav.pestanas .pestana", has_text="Nutrición").click()
    expect(p.locator("section#dia")).to_be_visible()
    expect(p.locator("body[data-dia]")).to_have_count(1)
    assert _parte_marcada(p) == "Día"
    for sitio, nombre in (("hoy", "Hoy"), ("fitness", "Fitness")):
        p.locator("nav.pestanas .pestana", has_text="Ajustes").click()
        expect(p).to_have_url(servidor.url + "/ajustes")
        p.locator("nav.pestanas .pestana", has_text=nombre).click()
        expect(p.locator(f"section#{sitio}")).to_be_visible()
        if sitio == "hoy":  # unit 030: Hoy has its cards
            expect(p.locator("section#hoy #hoy-comida")).to_be_visible()
        else:
            expect(p.locator(f"section#{sitio}")).to_contain_text(PRONTO[sitio])
        assert _marcada(p) == nombre


# -- R6: the addresses of before (unit 030, decision of 2026-10-24: none and `#hoy` open Hoy) -------------------

@pytest.mark.parametrize(("ruta", "sitio", "parte"), [
    ("/#balance", "balance", "Balance"), ("/#recetas", "recetas", "Recetas"), ("/#peso", "balance", "Balance"),
    ("/#hoy", "hoy", None), ("/", "hoy", None), ("/#nada", "dia", "Día"), ("/#dia", "dia", "Día"),
    ("/#asistente", "dia", "Día"),  # unit 080: the Asistente is gone, an old address opens Día
], ids=["balance", "recetas", "peso", "hoy", "ninguna", "no-existe", "dia", "asistente"])
def test_direcciones_de_antes(servidor, abrir, ruta, sitio, parte):  # R6
    p = abrir(servidor, ruta, esperar=False)
    expect(p.locator(f"section#{sitio}")).to_be_visible()
    expect(p.locator("section#asistente")).to_have_count(0)  # unit 080 (S-23)
    for otro in ("hoy", "dia", "balance", "recetas", "fitness"):
        if otro != sitio:
            expect(p.locator(f"section#{otro}")).to_be_hidden()
    if parte is None:  # Hoy: its own tab, outside Nutrición
        assert _marcada(p) == "Hoy"
        expect(p.locator("#partes")).to_be_hidden()
    else:
        assert _marcada(p) == "Nutrición"
        assert _parte_marcada(p) == parte
