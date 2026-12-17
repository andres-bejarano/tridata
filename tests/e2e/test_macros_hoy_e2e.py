"""Unit 099 in a real Chromium at 390 × 844, light and dark: the card «Macros» of Hoy and its 8 weeks.

Plans `consultar-margen` REC-43: R-276, R-278 · C-338, C-341, C-344, C-346. R4, R5 and R6 of the unit. Unit 101
(REC-45, R-277 · C-341): below 80 % only the warning and the objective, without bars. Uses the
`conftest.py` of unit 010 («today» is Wednesday 2026-10-21; Garmin is a `MagicMock`). Invented data only.

Unit 174 (REC-89; R-276, R-277, R-278, R-372, R-502 changed on 2026-12-17; R-544, R-545): the macros are rows inside
Comida with only the grams eaten and their bar, always — no title «Macros», no «Ayer», no objective in the row. The
objectives, the warnings (share with macros, weight) and the 8 weeks are in the detail that a tap opens in place.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity  # noqa: E402
from tridata.nutricion import Alimento  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py
AYER = HOY - timedelta(days=1)
TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])


def _comer(servidor, dia, kcal, p=None, h=None, g=None) -> None:
    servidor.registro.guardar([Alimento(nombre="Comida inventada", dia=dia, cantidad=1, unidad="ración", kcal=kcal,
                                        proteina_g=p, hidratos_g=h, grasa_g=g)],
                              hoy=HOY, texto="comida inventada", sin_cambios=True)


def _macros_de_prueba(servidor) -> None:
    """70 kg; 1 h 30 of bike today (C-338) and yesterday; yesterday 150 g P, 380 g H, 25 % fat (C-346); today 95 g P;
    and the week before last, 5 days with macros."""
    servidor.pesos.apuntar(HOY - timedelta(days=30), 70, hoy=HOY)
    servidor.store.save_activities([
        Activity(activity_id="bici-hoy", activity_date=HOY, activity_type="road_biking", name="Bici inventada",
                 duration_seconds=5400),
        Activity(activity_id="bici-ayer", activity_date=AYER, activity_type="road_biking", name="Bici inventada",
                 duration_seconds=5400)])
    _comer(servidor, AYER, 2000, 150, 380, 2000 * 0.25 / 9)
    _comer(servidor, HOY, 1000, 95, 300, 1000 * 0.22 / 9)
    lunes = HOY - timedelta(days=HOY.weekday() + 14)
    for i in range(5):
        _comer(servidor, lunes + timedelta(days=i), 2000, 119, 300, 2000 * 0.25 / 9)


def _abrir_hoy(abrir, servidor, **k):
    p = abrir(servidor, "/", esperar=False, **k)
    expect(p.locator("section#hoy")).to_be_visible()
    expect(p.locator("#hoy-macros-barras .macro-fila")).to_have_count(3)
    return p


@TEMAS
def test_tarjeta_macros_y_sus_ocho_semanas(servidor, abrir, capturar, oscuro):  # R4, R6 · C-338, C-344, C-346
    _macros_de_prueba(servidor)
    p = _abrir_hoy(abrir, servidor, oscuro=oscuro)
    tarjeta = p.locator("#hoy-macros")
    # below Comida
    assert tarjeta.bounding_box()["y"] > p.locator("#hoy-comida").bounding_box()["y"]
    expect(p.locator("#hoy-comida")).not_to_contain_text("Macros")  # unit 174 (R-544): no title
    barras = p.locator("#hoy-macros-barras")
    # unit 174 (R-544, C-708): a row each with only the grams eaten and its bar; the objective, in the detail
    expect(barras.locator(".cifra-macro")).to_have_text(["95 g", "300 g", "24 g"])
    expect(barras).not_to_contain_text(" de ")
    expect(p.locator("#hoy-macros-barras .barra-macro")).to_have_count(3)
    expect(p.locator("#hoy-macros-ayer")).to_have_count(0)  # unit 174 (R-544): no «Ayer»
    expect(p.locator("#hoy-comida")).not_to_contain_text("Ayer")
    expect(p.locator("#hoy-macros-semanas")).to_be_hidden()
    assert p.evaluate("document.documentElement.scrollWidth") <= 390
    capturar(p, f"macros-tarjeta-{'oscuro' if oscuro else 'claro'}", completa=True)

    tarjeta.click()  # the 8 weeks open in the card; Hoy stays
    semanas = p.locator("#hoy-macros-semanas")
    expect(semanas).to_be_visible()
    expect(p.locator("section#hoy")).to_be_visible()
    expect(semanas.locator(".macro-semana")).to_have_count(8)
    expect(semanas).to_contain_text("Proteína: objetivo 112–140 g")  # unit 174 (R-545): the objectives, here
    expect(semanas).to_contain_text("Hidratos: objetivo 420–700 g")
    expect(semanas).to_contain_text(re.compile(r"Grasa: objetivo ≥ \d+ g"))
    expect(semanas).to_contain_text("proteína 1,7 g/kg · 5 de 5 días")
    expect(semanas.locator(".macro-semana", has_text="sin macros")).to_have_count(6)  # weeks 1-5 and last week
    assert p.evaluate("document.documentElement.scrollWidth") <= 390
    semanas.scroll_into_view_if_needed()
    capturar(p, f"macros-semanas-{'oscuro' if oscuro else 'claro'}", completa=True)

    tarjeta.click()
    expect(semanas).to_be_hidden()


def test_tarjeta_aproximado_y_sin_peso(servidor, abrir, capturar):  # R5, R2 · C-341, C-347; unit 101 R5 (R-277)
    _comer(servidor, HOY, 1300, 80, 150, 40)
    _comer(servidor, HOY, 700)
    p = _abrir_hoy(abrir, servidor)
    # unit 174 (R-545): the rows always, with the grams eaten; without a weight, no band (no bar for P and H)
    expect(p.locator("#hoy-macros-barras .cifra-macro")).to_have_text(["80 g", "150 g", "40 g"])
    expect(p.locator("#hoy-macros-barras .macro-fila").nth(0).locator(".barra-macro")).to_have_count(0)
    expect(p.locator("#hoy-macros-barras")).not_to_contain_text("g/kg")
    expect(p.locator("#hoy-macros-ayer")).to_have_count(0)
    p.locator("#hoy-macros").click()  # the warnings and the objective in g/kg, in the detail
    expect(p.locator("#hoy-macros-aviso")).to_contain_text(
        "Macros de solo el 65 % de lo comido · 1 alimento sin macros: pídeselos al equipo")
    expect(p.locator("#hoy-macros-aviso")).to_contain_text("apunta tu peso para verlo en gramos")
    expect(p.locator("#hoy-macros-semanas")).to_contain_text("1,6–2,0 g/kg")  # unit 167: the range with «–»
    capturar(p, "macros-aproximado-sin-peso-claro", completa=True)


@TEMAS
def test_tarjeta_bajo_el_80_solo_el_aviso_y_su_objetivo(servidor, abrir, capturar, oscuro):  # 101 R5 · C-341
    """2000 kcal today, 480 of them with macros (24 %) and 12 foods without.

    Unit 174 (R-545, C-709): the rows and their bars stay, with the grams eaten; the warning and the objectives go to
    the detail (before: only the warning and the objective, without bars).
    """
    servidor.pesos.apuntar(HOY - timedelta(days=30), 70, hoy=HOY)
    servidor.store.save_activities([Activity(activity_id="bici-hoy", activity_date=HOY, activity_type="road_biking",
                                             name="Bici inventada", duration_seconds=5400)])
    _comer(servidor, HOY, 480, 40, 50, 13)
    for _ in range(12):
        _comer(servidor, HOY, 1520 / 12)
    p = _abrir_hoy(abrir, servidor, oscuro=oscuro)
    aviso = p.locator("#hoy-macros-aviso")
    expect(aviso).to_be_hidden()  # unit 174 (R-545): closed, no warning
    barras = p.locator("#hoy-macros-barras")
    expect(barras.locator(".barra-macro")).to_have_count(3)  # unit 174 (C-709): the bars always
    expect(barras.locator(".cifra-macro")).to_have_text(["40 g", "50 g", "13 g"])
    expect(barras).not_to_contain_text(" / ")  # nothing eaten next to its objective
    expect(barras).not_to_contain_text("de las kcal")  # no % of fat
    expect(barras).not_to_contain_text("objetivo")
    p.locator("#hoy-macros").click()
    expect(aviso).to_be_visible()
    expect(aviso).to_have_text("Macros de solo el 24 % de lo comido · 12 alimentos sin macros: pídeselos al equipo")
    objetivos = p.locator("#hoy-macros-objetivos")
    expect(objetivos).to_contain_text("112–140 g")  # its objective of the day (S-95); unit 167: the range with «–»
    expect(objetivos).to_contain_text("420–700 g")
    expect(objetivos).to_contain_text(re.compile(r"objetivo ≥ \d+ g"))  # unit 120: the fat's objective in grams
    assert p.evaluate("document.documentElement.scrollWidth") <= 390
    capturar(p, f"macros-bajo-80-{'oscuro' if oscuro else 'claro'}", completa=True)


def test_las_otras_tarjetas_siguen_igual(servidor, abrir):  # «NO debe haber cambiado»: Comida still goes to Día
    servidor.dia_de_prueba()
    p = _abrir_hoy(abrir, servidor)
    expect(p.locator("#hoy-comida .grande-hoy")).to_have_text(re.compile(r"^760 de [\d.]+ kcal$"))  # unit 174 (R-544)
    expect(p.locator("section#hoy .tarjeta-hoy")).to_have_count(2)  # «Cómo llegas» and Comida
    p.locator("#hoy-macros").click()
    expect(p.locator("section#hoy")).to_be_visible()  # the card of the macros does not navigate
    p.locator("#hoy-comida .grande-hoy").click()  # unit 174: tapping the food opens its detail, it does not navigate
    expect(p.locator("section#hoy")).to_be_visible()
    p.locator("#hoy-comida .ver-mas").click()  # «Ver Nutrición ›» still goes to Día
    expect(p.locator("section#dia")).to_be_visible()
