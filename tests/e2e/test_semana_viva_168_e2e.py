"""Unit 168 (REC-84, REC-86 of `ver-dia-movil`; S-146 of `llevar-plan`) in a real Chromium, light and dark, at 390 and
360 px: the week alive in Hoy, and «✓ cambiada» in Fitness › Plan.

Plans: R-489, R-493, R-506, R-507, R-508, G-94, S-146 · C-643, C-644, C-645, C-646, C-647. R1..R10 of the unit; the
rows 1-9 of «Cómo lo pruebas tú». The server's «today» is Friday 2026-10-23 (the week of 19 to 25/10, as R3 «al
abrirla el viernes»): Monday Easy Run done, «Series» moved from Monday to Tuesday and done, Wednesday's Easy Bike not
done, Thursday a run out of the plan, today a gym; the week before and the one after with sessions. Invented data only;
Garmin is a `MagicMock`.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402
from test_hoy_completa_120_e2e import _CONTRASTE, _abrir_hoy  # noqa: E402

from tridata.models import Activity  # noqa: E402
from tridata.plan import Planes  # noqa: E402

VIERNES = date(2026, 10, 23)
LUNES = date(2026, 10, 19)
TEMAS = pytest.mark.parametrize("tema", ["claro", "oscuro"])
ANCHOS = pytest.mark.parametrize("ancho", [390, 360])


def dia(n: int) -> str:
    return (LUNES + timedelta(days=n)).isoformat()


def actividad(ident: str, n: int, tipo: str, minutos: int) -> Activity:
    return Activity(activity_id=ident, activity_date=LUNES + timedelta(days=n), activity_type=tipo,
                    name=f"Actividad inventada {ident}", duration_seconds=minutos * 60,
                    moving_duration_seconds=minutos * 60, distance_meters=minutos * 200.0 if tipo != "strength_training"
                    else None, start_time_local=f"{dia(n)} 18:30:00")


SESIONES = [(dia(-7), "Rodaje 45′", []), (dia(-5), "Bici suave 60′", []),
            (dia(0), "Rodaje suave 40′", ["40' suave"]), (dia(0), "Series 3×2 km", ["15' suave", "3×2000 a 4:10", "10' suave"]),
            (dia(2), "Bici suave 60′", ["60' Z2"]), (dia(4), "Fuerza", []), (dia(5), "Tirada 1 h 40", []),
            (dia(8), "Rodaje 45′", []), (dia(10), "Series 5×1 km", ["5×1000 a 4:00"])]


def _semana_viva(servidor, *, con_plan: bool = True) -> None:
    servidor.hoy = VIERNES
    if con_plan:
        planes = Planes(servidor.db)
        ident = planes.crear({
            "nombre": "plan inventado",
            "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
            "carreras": [{"apartado": 0, "nombre": "Maratón inventado", "fecha": "2026-12-06", "objetivo": "2:59",
                          "estado": "", "principal": True}],
            "semanas": [{"apartado": 1, "n": n + 2, "desde": dia(7 * n), "hasta": dia(7 * n + 6),
                         "previsto_s": 6 * 3600, "clave": "", "hecho_plan_s": None, "hecho_plan_km": None}
                        for n in (-1, 0, 1)],
            "sesiones": [{"apartado": 1, "fecha": f, "titulo": t, "bloques": b, "clave": False} for f, t, b in SESIONES]},
            datetime(2026, 10, 1, 9, 0))
        series = next(s["id"] for s in planes.sesiones_entre(ident, LUNES, LUNES) if s["titulo"].startswith("Series"))
        planes.mover_sesion(series, dia(1), LUNES)
    servidor.store.save_activities([actividad("lun", 0, "running", 40), actividad("mar", 1, "running", 50),
                                    actividad("jue", 3, "running", 40), actividad("gym-lun", 0, "strength_training", 45),
                                    actividad("pasada", -7, "running", 45)])
    servidor.dia_de_prueba()


def _abrir(abrir, servidor, tema="claro", ancho=390):
    p = _abrir_hoy(abrir, servidor, tema=tema)
    p.set_viewport_size({"width": ancho, "height": 844})
    return p


def _tarjeta(p):
    return p.locator("#hoy-semana-plan")


def _linea(p):
    return p.locator("#hoy-semana-plan-linea")


def _filas(p):
    return p.locator("#hoy-semana-plan .dia-semana-plan")


def _abrir_semana(p) -> None:
    _linea(p).click()
    expect(_linea(p)).to_have_attribute("aria-expanded", "true")
    expect(_filas(p).first).to_be_visible()


def _sin_scroll(p, ancho: int, pantalla: str) -> None:
    assert p.evaluate("document.documentElement.scrollWidth") <= ancho, f"{pantalla}: horizontal scroll"


def _alto_44(locator, que: str) -> None:
    for i in range(locator.count()):
        alto = locator.nth(i).bounding_box()["height"]
        assert alto >= 44, f"{que} {i}: {alto}px"


# -- R1, R10 · C-643: folded in one line, «Semana 19–25 oct · 2 de 5 hechas» -------------------------------------------

@TEMAS
@ANCHOS
def test_cerrada_en_una_linea(servidor, abrir, capturar, tema, ancho):  # R1, R10 · C-643 · rows 1, 9
    _semana_viva(servidor)
    p = _abrir(abrir, servidor, tema, ancho)
    expect(_tarjeta(p)).to_be_visible()
    expect(_linea(p)).to_have_text("Semana 19–25 oct · 2 de 5 hechas")
    expect(_linea(p)).to_have_attribute("aria-expanded", "false")
    expect(p.locator("#hoy-semana-plan-cuerpo")).to_be_hidden()
    expect(p.locator("#hoy-semana-plan-anterior")).to_be_hidden()  # the arrows, only open
    caja = _linea(p).bounding_box()
    renglon = _linea(p).evaluate("e => parseFloat(getComputedStyle(e).fontSize) * 1.8")
    texto = p.locator("#hoy-semana-plan-linea .texto-semana").bounding_box()
    assert texto["height"] < renglon, f"one line ({texto['height']}px)"
    assert caja["height"] >= 44
    for parte in (".fechas-semana", ".cuenta-semana"):  # never the dates nor «N de M» cut
        b = p.locator(f"#hoy-semana-plan-linea {parte}").bounding_box()
        assert b["width"] > 0 and b["x"] + b["width"] <= caja["x"] + caja["width"] + 0.5
        assert p.locator(f"#hoy-semana-plan-linea {parte}").evaluate("e => e.scrollWidth <= e.clientWidth + 1")
    _sin_scroll(p, ancho, f"cerrada-{tema}-{ancho}")
    assert p.evaluate(_CONTRASTE) == []
    _tarjeta(p).scroll_into_view_if_needed()
    capturar(p, f"168-cerrada-{tema}-{ancho}")
    _linea(p).click()  # opens in place …
    expect(p.locator("#hoy-semana-plan-cuerpo")).to_be_visible()
    _linea(p).click()  # … and closes again
    expect(p.locator("#hoy-semana-plan-cuerpo")).to_be_hidden()
    _abrir_semana(p)
    p.reload()  # reloaded: closed again, on this week
    expect(_linea(p)).to_have_attribute("aria-expanded", "false")
    expect(_linea(p)).to_have_text("Semana 19–25 oct · 2 de 5 hechas")


# -- R2, R3, R10 · C-644: open, the seven days with the four states ---------------------------------------------------

@TEMAS
@ANCHOS
def test_abierta_con_los_cuatro_estados(servidor, abrir, capturar, tema, ancho):  # R2, R3 (portante), R10 · rows 2, 9
    _semana_viva(servidor)
    p = _abrir(abrir, servidor, tema, ancho)
    _abrir_semana(p)
    filas = _filas(p)
    expect(filas).to_have_count(7)
    expect(filas.locator(".letra-dia")).to_have_text(list("LMXJVSD"))
    expect(filas.locator(".numero-dia")).to_have_text([str(n) for n in range(19, 26)])
    expect(p.locator("#hoy-semana-plan .dia-semana-plan.hoy")).to_have_count(1)
    expect(filas.nth(4)).to_have_class(re.compile(r"\bhoy\b"))
    expect(filas.nth(4).locator(".ir-dia")).to_have_attribute("aria-current", "date")
    hecha = filas.nth(0).locator(".sesion-semana-plan.hecha")
    expect(hecha).to_have_text("Easy Run ✓ hecha")  # its mark and its text for the screen reader
    cambiada = filas.nth(1).locator(".sesion-semana-plan.cambiada")
    expect(cambiada).to_have_text("Series ↻ cambiada")
    tachada = filas.nth(2).locator(".sesion-semana-plan.no_hecha")
    expect(tachada).to_contain_text("Easy Bike")
    assert "line-through" in tachada.locator("s").evaluate("e => getComputedStyle(e).textDecorationLine")
    fuera = filas.nth(3).locator(".sesion-semana-plan.fuera")
    expect(fuera).to_have_text("Carrera 40′ · fuera del plan")
    expect(filas.nth(0).locator(".sesion-semana-plan.fuera")).to_have_text("Fuerza 45′ · fuera del plan")
    expect(filas.nth(4).locator(".sesion-semana-plan")).to_have_text("Gym")  # today, not done: no mark
    expect(filas.nth(5).locator(".sesion-semana-plan")).to_have_text("Long Run")
    expect(filas.nth(6).locator(".sesion-semana-plan")).to_have_text("—")
    # the four states told apart without the colour: a mark, the strike or the words
    assert hecha.locator(".marca").inner_text() == "✓" and cambiada.locator(".marca").inner_text() == "↻"
    _alto_44(filas, "día")
    _alto_44(p.locator("#hoy-semana-plan-anterior, #hoy-semana-plan-siguiente"), "flecha")
    _sin_scroll(p, ancho, f"abierta-{tema}-{ancho}")
    assert p.evaluate(_CONTRASTE) == []
    _tarjeta(p).scroll_into_view_if_needed()
    capturar(p, f"168-abierta-{tema}-{ancho}")


def test_los_estados_son_los_de_fitness_plan(servidor, abrir, ir_a, capturar):  # R3, R4 · G-94, S-146 · row 3
    _semana_viva(servidor)
    p = _abrir(abrir, servidor)
    p.goto(f"{servidor.url}/#fitness/plan/{dia(1)}")
    martes = p.locator(f'#plan-semana .dia-plan[data-fecha="{dia(1)}"]')
    expect(martes).to_be_visible()
    expect(martes.locator(".chip-sesion")).to_have_text("✓ cambiada")
    expect(p.locator(f'#plan-semana .dia-plan[data-fecha="{dia(0)}"] .chip-sesion')).to_have_text("✓ hecha")
    expect(p.locator(f'#plan-semana .dia-plan[data-fecha="{dia(2)}"] .chip-sesion')).to_have_text("✗ no hecha")
    expect(p.locator("#plan-semana .garmin-cambiada")).to_have_count(0)  # the other «cambiada» is another thing
    martes.scroll_into_view_if_needed()
    capturar(p, "168-plan-cambiada-claro")


# -- R5 · C-645: ‹ and ›, only the week before and the one after -------------------------------------------------------

@TEMAS
def test_flechas_anterior_y_siguiente(servidor, abrir, capturar, tema):  # R5 · C-645 · rows 4, 5, 9
    _semana_viva(servidor)
    p = _abrir(abrir, servidor, tema)
    _abrir_semana(p)
    anterior, siguiente = p.locator("#hoy-semana-plan-anterior"), p.locator("#hoy-semana-plan-siguiente")
    expect(anterior).to_be_enabled()
    anterior.click()
    expect(_linea(p)).to_have_text("Semana 12–18 oct · 1 de 2 hechas")
    expect(_filas(p).nth(0).locator(".sesion-semana-plan.hecha")).to_have_text("Easy Run ✓ hecha")
    expect(_filas(p).nth(2).locator(".sesion-semana-plan.no_hecha")).to_contain_text("Easy Bike")
    expect(p.locator("#hoy-semana-plan .dia-semana-plan.hoy")).to_have_count(0)
    expect(anterior).to_be_disabled()  # no more ‹
    _tarjeta(p).scroll_into_view_if_needed()
    capturar(p, f"168-anterior-{tema}")
    siguiente.click()
    expect(_linea(p)).to_have_text("Semana 19–25 oct · 2 de 5 hechas")
    siguiente.click()
    expect(_linea(p)).to_have_text("Semana 26 oct–1 nov · 0 de 2 hechas")
    expect(_filas(p).nth(1).locator(".sesion-semana-plan")).to_have_text("Easy Run")  # what is planned, no marks
    expect(p.locator("#hoy-semana-plan .hecha, #hoy-semana-plan .cambiada, #hoy-semana-plan .no_hecha")).to_have_count(0)
    expect(siguiente).to_be_disabled()  # no more ›
    expect(anterior).to_be_enabled()
    _tarjeta(p).scroll_into_view_if_needed()
    capturar(p, f"168-siguiente-{tema}")


def test_mientras_carga_no_se_mezcla_y_un_fallo_se_dice(servidor, abrir):  # R5
    _semana_viva(servidor)
    p = _abrir(abrir, servidor)
    _abrir_semana(p)
    p.route("**/api/hoy/semana?lunes=2026-10-12", lambda ruta: ruta.fulfill(status=500, json={"error": "caído"}))
    p.locator("#hoy-semana-plan-anterior").click()
    expect(p.locator("#hoy-semana-plan-aviso")).to_be_visible()
    expect(p.locator("#hoy-semana-plan-aviso")).to_have_text("No he podido cargar esa semana.")
    expect(_filas(p)).to_have_count(0)  # the week of before is not painted with the old one
    p.unroute("**/api/hoy/semana?lunes=2026-10-12")
    p.locator("#hoy-semana-plan-siguiente").click()  # the arrows still work
    expect(_linea(p)).to_have_text("Semana 19–25 oct · 2 de 5 hechas")
    expect(p.locator("#hoy-semana-plan-aviso")).to_be_hidden()
    expect(_filas(p)).to_have_count(7)


# -- R6 · C-647: a day (or a session without a training done) opens that day in Fitness › Plan --------------------------

def test_tocar_un_dia_abre_el_plan(servidor, abrir, ir_a):  # R6 · C-619, C-647 · row 8
    _semana_viva(servidor)
    p = _abrir(abrir, servidor)
    _abrir_semana(p)
    _filas(p).nth(2).locator(".letra-dia").click()  # Wednesday: Easy Bike not done
    expect(p).to_have_url(f"{servidor.url}/#fitness/plan")
    miercoles = p.locator(f'#plan-semana .dia-plan[data-fecha="{dia(2)}"]')
    expect(miercoles).to_be_in_viewport()
    expect(miercoles).to_contain_text("60' Z2")  # its blocks
    ir_a(p, "hoy")
    if _linea(p).get_attribute("aria-expanded") != "true":
        _abrir_semana(p)
    sabado = _filas(p).nth(5).locator(".sesion-semana-plan")  # a session to come: under the link of its day
    sabado.evaluate("e => e.scrollIntoView({block: 'center'})")
    sabado.click(force=True)  # the tap lands on what is on top of it: the link of the day
    expect(p.locator(f'#plan-semana .dia-plan[data-fecha="{dia(5)}"]')).to_be_in_viewport()
    ir_a(p, "hoy")
    if _linea(p).get_attribute("aria-expanded") != "true":
        _abrir_semana(p)
    p.locator("#hoy-semana-plan-siguiente").click()  # also from the week after
    expect(_linea(p)).to_contain_text("26 oct–1 nov")
    _filas(p).nth(3).locator(".numero-dia").click()
    expect(p.locator(f'#plan-semana .dia-plan[data-fecha="{dia(10)}"]')).to_be_in_viewport()
    expect(p.locator(f'#plan-semana .dia-plan[data-fecha="{dia(10)}"]')).to_contain_text("5×1000 a 4:00")


# -- R7 · C-646: a training done takes to its detail in Fitness ---------------------------------------------------------

@TEMAS
def test_tocar_un_entreno_hecho_abre_su_detalle(servidor, abrir, capturar, tema):  # R7 · C-646 · rows 6, 7
    _semana_viva(servidor)
    p = _abrir(abrir, servidor, tema)
    _abrir_semana(p)
    _filas(p).nth(0).locator(".sesion-semana-plan.hecha").click()  # Monday's Easy Run
    expect(p).to_have_url(f"{servidor.url}/#fitness/semanas/{dia(0)}/lun")
    expect(p.locator("#fitness-semana")).to_be_visible()
    expect(p.locator("#fitness-semana-titulo")).to_contain_text("19 oct")
    boton = p.locator('#fitness-semana-lista button.actividad-semana[data-id="lun"]')
    expect(boton).to_have_attribute("aria-expanded", "true")
    expect(p.locator("#fitness-sesion")).to_be_visible()  # its detail unfolded (laps, HR, shoe)
    p.locator("#fitness-sesion").scroll_into_view_if_needed()
    capturar(p, f"168-detalle-{tema}")
    p.locator("#fitness-volver").click()  # «‹» leaves in Fitness
    expect(p).to_have_url(re.compile(r"#fitness$"))
    p.goto(f"{servidor.url}/#hoy")
    _abrir_semana(p)
    _filas(p).nth(3).locator(".sesion-semana-plan.fuera").click()  # Thursday's run out of the plan
    expect(p.locator('#fitness-semana-lista button.actividad-semana[data-id="jue"]')).to_have_attribute(
        "aria-expanded", "true")
    expect(p.locator("#fitness-sesion")).to_be_visible()


def test_un_entreno_con_otro_deporte_elegido_se_ve(servidor, abrir, ir_a):  # R7: the sport filter goes to «todos»
    _semana_viva(servidor)
    p = _abrir(abrir, servidor)
    ir_a(p, "fitness")
    p.locator("#fitness-semanas-abrir").click()
    p.locator("#fitness-deporte").get_by_role("button", name="Bici").click()
    p.goto(f"{servidor.url}/#fitness/semanas/{dia(0)}/mar")
    expect(p.locator("#fitness-deporte button[data-deporte='todos']")).to_have_attribute("aria-pressed", "true")
    expect(p.locator('#fitness-semana-lista button.actividad-semana[data-id="mar"]')).to_have_attribute(
        "aria-expanded", "true")


def test_tocar_la_fuerza_abre_su_sesion(servidor, abrir):  # R7: strength opens its session (unit 162)
    _semana_viva(servidor)
    p = _abrir(abrir, servidor)
    _abrir_semana(p)
    _filas(p).nth(0).locator(".sesion-semana-plan.fuera", has_text="Fuerza").click()
    expect(p).to_have_url(f"{servidor.url}/#fitness/fuerza/{dia(0)}/gym-lun")
    expect(p.locator("#fuerza-titulo")).to_have_text("Fuerza · Actividad inventada gym-lun")  # that session


# -- R8: without a plan in course, the same, with what was done out of the plan -----------------------------------------

@TEMAS
def test_sin_plan(servidor, abrir, capturar, tema):  # R8 · C-618 modified
    _semana_viva(servidor, con_plan=False)
    p = _abrir(abrir, servidor, tema)
    expect(_tarjeta(p)).to_be_visible()
    expect(_linea(p)).to_have_text("Semana 19–25 oct · 4 fuera del plan")
    _abrir_semana(p)
    expect(_filas(p).nth(3).locator(".sesion-semana-plan.fuera")).to_have_text("Carrera 40′ · fuera del plan")
    expect(_filas(p).nth(2).locator(".sesion-semana-plan")).to_have_text("—")
    p.locator("#hoy-semana-plan-siguiente").click()
    expect(_linea(p)).to_have_text("Semana 26 oct–1 nov · sin entrenos")
    _tarjeta(p).scroll_into_view_if_needed()
    capturar(p, f"168-sin-plan-{tema}")
