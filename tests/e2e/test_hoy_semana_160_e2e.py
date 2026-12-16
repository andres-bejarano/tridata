"""Unit 160 (REC-84, REC-85 of `ver-dia-movil`) in a real Chromium at 390 × 844, light and dark: «Semana del plan» in
Hoy and the next race and the weight in one line each.

Plans: R-489, R-492, R-493, R-496..R-498 · C-612, C-617, C-619, C-622, C-624, C-626, C-627. R1, R7, R8, R9, R10, R11
and R12 of the unit. Uses the `conftest.py` of unit 010 («today» is Wednesday 2026-10-21: the days of C-612 go to the
week of 19 to 25/10). Invented data only; Garmin is a `MagicMock`.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402
from test_hoy_completa_120_e2e import _CONTRASTE, _abrir_hoy, _sin_scroll  # noqa: E402

from tridata.models import Activity  # noqa: E402
from tridata.plan import Planes  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py, a Wednesday
LUNES = HOY - timedelta(days=2)
TEMAS = pytest.mark.parametrize("tema", ["claro", "oscuro"])


def dia(n: int) -> str:
    return (LUNES + timedelta(days=n)).isoformat()


C612 = [(dia(0), "Rodaje suave 40′ con el perro", ["40' suave"]), (dia(1), "Bici suave 60′", ["60' Z2"]),
        (dia(2), "Series 3×2 km", ["15' suave", "3×2000 a 4:10 (2' rec)", "10' suave"]), (dia(2), "Fuerza pierna", []),
        (dia(4), "Fuerza", []), (dia(5), "Tirada 1 h 40", []), (dia(6), "Rodaje 45′", [])]


def _plan(servidor, sesiones=C612) -> None:
    """C-612 in the week of 19 to 25/10, the race 46 days ahead; Monday's run done in Garmin, Tuesday's bike not;
    weights of three weeks (79,0 → 78,4)."""
    Planes(servidor.db).crear({
        "nombre": "plan inventado",
        "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón de Valencia", "fecha": "2026-12-06", "objetivo": "2:59",
                      "estado": "", "principal": True}],
        "semanas": [{"apartado": 1, "n": 1, "desde": dia(0), "hasta": dia(6), "previsto_s": 6 * 3600, "clave": "",
                     "hecho_plan_s": None, "hecho_plan_km": None}],
        "sesiones": [{"apartado": 1, "fecha": f, "titulo": t, "bloques": b, "clave": False} for f, t, b in sesiones]},
        datetime(2026, 10, 1, 9, 0))
    servidor.store.save_activities([Activity(
        activity_id="lunes", activity_date=LUNES, activity_type="running", name="Rodaje inventado",
        duration_seconds=2400, moving_duration_seconds=2400, distance_meters=8000)])
    for hace in range(21):
        servidor.pesos.apuntar(HOY - timedelta(days=hace), 79.0 if hace >= 14 else (78.7 if hace >= 7 else 78.4),
                               hoy=HOY)
    servidor.dia_de_prueba()


def _filas(p):
    return p.locator("#hoy-semana-plan .dia-semana-plan")


def _abrir_semana(p) -> None:
    """Unit 168 (R-489): the week is folded in one line; it is opened before looking at its days."""
    p.locator("#hoy-semana-plan-linea").click()
    expect(p.locator("#hoy-semana-plan-linea")).to_have_attribute("aria-expanded", "true")


# -- R1, R7 · C-612, C-617: the card under «Entreno de hoy», today marked, ✓ and struck through ----------------------

@TEMAS
def test_semana_del_plan_en_hoy(servidor, abrir, capturar, tema):  # R1 (portante), R7 · C-612, C-617
    _plan(servidor)
    p = _abrir_hoy(abrir, servidor, tema=tema)
    tarjeta = p.locator("#hoy-semana-plan")
    expect(tarjeta).to_be_visible()
    expect(tarjeta.locator("h2")).to_contain_text("Semana")  # unit 168: «Semana 19–25 oct · 1 de 7 hechas», folded
    _abrir_semana(p)
    # unit 167 (S-147): under «Esta semana» now (it was under «Entreno de hoy»)
    semana = p.locator("#hoy-semana").bounding_box()
    assert semana["y"] < tarjeta.bounding_box()["y"]  # under «Esta semana»…
    assert p.evaluate("document.getElementById('hoy-semana').nextElementSibling.id") == "hoy-semana-plan"  # just
    filas = _filas(p)
    expect(filas).to_have_count(7)
    expect(filas.locator(".letra-dia")).to_have_text(list("LMXJVSD"))
    nombres = [["Easy Run"], ["Easy Bike"], ["Series", "Gym"], ["—"], ["Gym"], ["Long Run"], ["Easy Run"]]
    for i, esperado in enumerate(nombres):
        expect(filas.nth(i).locator(".sesion-semana-plan")).to_have_count(len(esperado))
        for j, n in enumerate(esperado):
            expect(filas.nth(i).locator(".sesion-semana-plan").nth(j)).to_contain_text(n)
    expect(p.locator("#hoy-semana-plan .dia-semana-plan.hoy")).to_have_count(1)  # only today
    expect(filas.nth(2)).to_have_class(__import__("re").compile(r"\bhoy\b"))
    expect(filas.nth(2).locator(".ir-dia")).to_have_attribute("aria-current", "date")  # unit 168: the link of the day
    # R7: Monday done (✓), Tuesday not done (struck through); today and after without a mark
    expect(filas.nth(0).locator(".sesion-semana-plan.hecha")).to_contain_text("Easy Run ✓")
    tachada = filas.nth(1).locator(".sesion-semana-plan.no_hecha s")  # unit 168: the name struck, «no hecha» read
    expect(tachada).to_have_text("Easy Bike")
    assert "line-through" in tachada.evaluate("e => getComputedStyle(e).textDecorationLine")
    expect(p.locator("#hoy-semana-plan .hecha, #hoy-semana-plan .no_hecha")).to_have_count(2)
    expect(tarjeta).not_to_contain_text("Rodaje suave")  # the long title stays in Fitness › Plan
    _sin_scroll(p, f"hoy-semana-{tema}")
    tarjeta.scroll_into_view_if_needed()
    capturar(p, f"160-hoy-semana-{tema}")
    capturar(p, f"160-hoy-completa-{tema}", completa=True)


def test_sin_plan_la_tarjeta_sale_sin_entrenos(servidor, abrir):  # R2 · C-618, modified by unit 168 (R8)
    servidor.dia_de_prueba()
    p = _abrir_hoy(abrir, servidor)
    expect(p.locator("#hoy-semana-plan")).to_be_visible()  # unit 168: never hidden
    expect(p.locator("#hoy-semana-plan-linea")).to_have_text("Semana 19–25 oct · sin entrenos")
    expect(p.locator("#hoy-entreno")).to_be_visible()
    expect(p.locator("#hoy-semana .fila-deporte")).to_have_count(4)  # «Esta semana» as before


# -- R8 · C-619: a day takes to Fitness › Plan, that week, that day in sight -------------------------------------------

@TEMAS
def test_tocar_un_dia_abre_ese_dia_en_el_plan(servidor, abrir, capturar, tema):  # R8 · C-619
    _plan(servidor)
    p = _abrir_hoy(abrir, servidor, tema=tema)
    _abrir_semana(p)
    p.locator('#hoy-semana-plan .dia-semana-plan[data-fecha="2026-10-21"]').click()
    expect(p.locator("#plan-semana")).to_be_visible()
    expect(p).to_have_url(f"{servidor.url}/#fitness/plan")
    miercoles = p.locator('#plan-semana .dia-plan[data-fecha="2026-10-21"]')
    expect(miercoles).to_be_in_viewport()
    expect(miercoles).to_contain_text("Series 3×2 km")
    expect(miercoles).to_contain_text("3×2000 a 4:10 (2' rec)")  # its blocks
    expect(p.locator("#plan-semana .titulo-semana")).to_contain_text("Semana 1")
    capturar(p, f"160-plan-dia-{tema}")
    p.locator("nav.pestanas .pestana", has_text="Hoy").click()  # and again from Hoy, another day
    _abrir_semana(p)
    p.locator('#hoy-semana-plan .dia-semana-plan[data-fecha="2026-10-24"]').click()
    expect(p.locator('#plan-semana .dia-plan[data-fecha="2026-10-24"]')).to_be_in_viewport()
    expect(p.locator('#plan-semana .dia-plan[data-fecha="2026-10-24"]')).to_contain_text("Tirada 1 h 40")


def test_dia_sin_semana_del_plan_abre_el_plan_sin_error(servidor, abrir):  # R8: no week holds it
    _plan(servidor)
    p = abrir(servidor, "/#fitness/plan/2027-03-01", esperar=False)
    expect(p.locator("#plan-vista")).to_be_visible()
    expect(p.locator("#plan-semana")).to_be_hidden()
    expect(p.locator("#plan-aviso")).to_be_hidden()  # no error (the page fails the test on a JS error too)


# -- R9..R11 · C-622, C-624, C-626, C-627: one line each, taking to their place ---------------------------------------

def test_carrera_y_peso_en_una_linea(servidor, abrir, ir_a):  # R9, R10, R11 · C-622, C-624, C-626, C-627
    _plan(servidor)
    p = _abrir_hoy(abrir, servidor)
    carrera, peso = p.locator("#hoy-carrera"), p.locator("#hoy-peso")
    carrera.locator("summary").click()  # unit 167 (R-496): the race is folded at the end; its line, once open
    expect(carrera.locator(".texto-linea-hoy")).to_have_text("Maratón de Valencia · en 46 días")
    expect(peso.locator(".texto-linea-hoy")).to_have_text("78,4 kg · −0,6 en 14 días")
    for linea in (carrera, peso):
        expect(linea.locator("svg")).to_have_count(0)  # no chart
        expect(linea.locator(".cifra-hoy")).to_have_count(0)  # no big figure
        alto = linea.locator(".texto-linea-hoy").evaluate("e => e.getBoundingClientRect().height")
        renglon = linea.locator(".texto-linea-hoy").evaluate("e => parseFloat(getComputedStyle(e).fontSize) * 1.8")
        assert alto < renglon, f"one line ({alto}px)"
    expect(carrera).not_to_contain_text("objetivo")
    peso.locator(".texto-linea-hoy").click()
    expect(p).to_have_url(f"{servidor.url}/#balance")
    expect(p.locator("section#balance")).to_be_visible()
    ir_a(p, "hoy")
    if not carrera.evaluate("e => e.open"):
        carrera.locator("summary").click()
    carrera.locator(".texto-linea-hoy").click()
    expect(p).to_have_url(f"{servidor.url}/#fitness/plan")
    expect(p.locator("#fitness-plan")).to_be_visible()
    ir_a(p, "hoy")
    expect(p.locator("#hoy-semana .fila-deporte")).to_have_count(4)  # «Esta semana» and the food as before
    expect(p.locator("#hoy-comida .grande-hoy")).to_contain_text("kcal del objetivo")


def test_carrera_de_nombre_largo_sigue_en_una_linea(servidor, abrir):  # R9, R12: a long name is cut, the days not
    _plan(servidor)
    with __import__("sqlite3").connect(servidor.db) as conn:
        conn.execute("UPDATE plan_carrera SET nombre = 'Maratón Internacional de la Ciudad Inventada'")
    p = _abrir_hoy(abrir, servidor)
    p.locator("#hoy-carrera summary").click()  # unit 167 (R-496): folded; its line, once open
    texto = p.locator("#hoy-carrera .texto-linea-hoy")
    expect(texto).to_have_text("Maratón Internacional de la Ciudad Inventada · en 46 días")
    resto, caja = p.locator("#hoy-carrera .resto-linea").bounding_box(), texto.bounding_box()
    assert resto["width"] > 0 and resto["x"] + resto["width"] <= caja["x"] + caja["width"] + 0.5  # the days, whole
    assert texto.evaluate("e => e.getBoundingClientRect().height") < 30
    _sin_scroll(p, "hoy-carrera-larga")


def test_peso_sin_comparar_en_una_linea(servidor, abrir):  # R10 · C-625
    servidor.dia_de_prueba()
    servidor.pesos.apuntar(HOY - timedelta(days=2), 78.4, hoy=HOY)
    p = _abrir_hoy(abrir, servidor)
    expect(p.locator("#hoy-peso .texto-linea-hoy")).to_have_text("78,4 kg · último, 19 oct")
    expect(p.locator("#hoy-carrera")).to_be_hidden()  # no plan: no race line


# -- R12: 390 px, a day with three sessions, light and dark, contrast 4,5:1 --------------------------------------------

@TEMAS
def test_ancho_y_contraste(servidor, abrir, capturar, tema):  # R12
    _plan(servidor, [*C612, (dia(1), "Natación técnica", []), (dia(1), "Gimnasio: core", []),
                     (dia(0), "Bici larga 2 h 30", [])])
    p = _abrir_hoy(abrir, servidor, tema=tema)
    _abrir_semana(p)
    martes = _filas(p).nth(1)
    expect(martes.locator(".sesion-semana-plan")).to_have_count(3)  # three sessions, the first struck through
    _sin_scroll(p, f"hoy-semana-tres-{tema}")
    caja = p.locator("#hoy-semana-plan").bounding_box()
    assert caja["x"] >= 0 and caja["x"] + caja["width"] <= 390
    malos = p.evaluate(_CONTRASTE)
    assert malos == [], f"hoy-{tema}: texts under 4,5:1: {malos}"
    p.locator("#hoy-semana-plan").scroll_into_view_if_needed()
    capturar(p, f"160-hoy-semana-tres-sesiones-{tema}")
