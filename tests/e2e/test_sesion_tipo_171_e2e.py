"""E2E of unit 171, part A (E2E-6 of `llevar-plan`, R1, R2, R5 · C-668, C-669, C-670): Andrés's walk on the phone.

The app of `conftest.py` («today» Wednesday 2026-10-21, every outside service doubled) with an invented plan in course
(week 19-25/10, «Rodaje 40′» on Sunday) and invented rides of 60 min and 480 kcal in the last weeks. In Fitness › Plan
he adds on Thursday «Fuerza tren inferior» of type gimnasio (Hoy says «Gym» that day), on Friday «Bici 1 h» of type
bici (Nutrición › día of Friday shows its planned training «del plan», without «Cambiar» nor «Quitar», and the
expenditure 480 − 66.7 of the basal of its 60 min up, bug 181), and changes Sunday's run to type descanso (Hoy says «Rest», Nutrición no planned training).
With `TRIDATA_CAPTURAS` the form with the selector is saved at 390 and 360 px, light and dark.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity  # noqa: E402
from tridata.plan import Planes  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py, a Wednesday
LUNES = HOY - timedelta(days=2)
TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])


def _plan(servidor) -> None:
    Planes(servidor.db).crear({
        "nombre": "Valencia inventado",
        "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón de prueba", "fecha": "2026-12-06", "objetivo": "acabar",
                      "estado": "", "principal": True}],
        "semanas": [{"apartado": 1, "n": 1, "desde": LUNES.isoformat(), "hasta": (LUNES + timedelta(days=6)).isoformat(),
                     "previsto_s": 5 * 3600, "clave": "", "hecho_plan_s": None, "hecho_plan_km": None}],
        "sesiones": [{"apartado": 1, "fecha": (LUNES + timedelta(days=6)).isoformat(), "titulo": "Rodaje 40′",
                      "bloques": [], "clave": False}]},
        datetime(2026, 10, 1, 9, 0))
    servidor.store.save_activities([
        Activity(activity_id=f"bici-{i}", activity_date=HOY - timedelta(days=4 + 7 * i), activity_type="cycling",
                 name="Bici inventada", duration_seconds=3600, calories=480) for i in range(3)])


def _kcal(texto: str) -> int:
    return int(re.sub(r"\D", "", texto))


def _en_su_menu(dia, item: str) -> None:
    linea = dia.locator(".linea-dia")  # unit 175 (R-548): the «⋯» of a day is in the day unfolded
    if linea.get_attribute("aria-expanded") != "true":
        linea.click()
    dia.locator(".caja-menu > .mas").first.click()
    dia.locator(f".menu-acciones {item}").click()


def _a_la_semana(p, ir_a):
    ir_a(p, "fitness")
    p.locator("#fitness-partes a", has_text="Plan").click()
    p.locator("#plan-semanas .semana").filter(has_text="S1").click()
    dias = p.locator("#plan-semana .dia-plan")
    expect(dias).to_have_count(7)
    return dias


def _sin_scroll(p, ancho_max: int, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= ancho_max, f"{pantalla}: horizontal scroll ({ancho}px)"


def _dia_de_nutricion(p, ir_a, saltos: int):
    """Nutrición › día, `saltos` days after today, with its sheet «Ajustes del día» open."""
    ir_a(p, "dia")
    for _ in range(saltos):
        p.locator("#siguiente").click()
    expect(p.locator("body")).to_have_attribute("data-dia", (HOY + timedelta(days=saltos)).isoformat())
    p.locator("#abrir-hoja").click()
    expect(p.locator("#hoja")).to_be_visible()
    return p.locator("#previsto-lista .previsto-fila")


def _cerrar_hoja(p) -> None:
    p.keyboard.press("Escape")
    expect(p.locator("#hoja")).to_be_hidden()


def test_tipo_de_sesion_y_su_previsto(servidor, abrir, ir_a, capturar):  # R1, R2, R5 · C-668, C-669, C-670
    _plan(servidor)
    p = abrir(servidor)
    filas = _dia_de_nutricion(p, ir_a, 2)  # Friday, before: no planned training
    expect(filas).to_have_count(0)
    gasto_viernes = _kcal(p.locator("#gasto-total").text_content())
    _cerrar_hoja(p)

    # R1: Thursday «Fuerza tren inferior» of type gimnasio
    dias = _a_la_semana(p, ir_a)
    jueves = dias.nth(3)
    _en_su_menu(jueves, ".anadir-sesion")
    tipo = jueves.locator(".form-anadir-sesion select[name=sesion-tipo]")
    expect(tipo).to_have_value("")  # «según el título» by default
    expect(tipo.locator("option")).to_have_text(["según el título", "descanso", "gimnasio", "bici", "natación",
                                                 "carrera"])
    jueves.locator("input[name=sesion-titulo]").fill("Fuerza tren inferior")
    tipo.select_option("gimnasio")
    jueves.get_by_role("button", name="Guardar sesión").click()
    expect(dias.nth(3).locator(".linea-dia")).to_contain_text("Jue 22 · Gimnasio")  # unit 175 (R-548): its type

    # R2: Friday «Bici 1 h» of type bici
    viernes = dias.nth(4)
    _en_su_menu(viernes, ".anadir-sesion")
    viernes.locator("input[name=sesion-titulo]").fill("Bici 1 h")
    viernes.locator(".form-anadir-sesion select[name=sesion-tipo]").select_option("bici")
    viernes.get_by_role("button", name="Guardar sesión").click()
    expect(dias.nth(4).locator(".linea-dia")).to_contain_text("Vie 23 · Bici ~60′")  # unit 175 (R-548)

    # R1: Sunday's run to type descanso; editing again shows the type it has
    domingo = dias.nth(6)
    _en_su_menu(domingo, ".cambiar-sesion")
    editar = domingo.locator(".form-cambiar-sesion select[name=sesion-tipo]")
    expect(editar).to_have_value("")
    editar.select_option("descanso")
    domingo.get_by_role("button", name="Guardar cambios").click()
    expect(dias.nth(6).locator(".form-cambiar-sesion")).to_be_hidden()  # the week painted again
    expect(dias.nth(6).locator(".linea-dia")).to_contain_text("Dom 25 · Descanso")  # unit 175 (R-548)
    _en_su_menu(dias.nth(6), ".cambiar-sesion")
    expect(dias.nth(6).locator(".form-cambiar-sesion select[name=sesion-tipo]")).to_have_value("descanso")
    _en_su_menu(dias.nth(3), ".cambiar-sesion")
    expect(dias.nth(3).locator(".form-cambiar-sesion select[name=sesion-tipo]")).to_have_value("gimnasio")
    _sin_scroll(p, 390, "plan-tipo")

    # Hoy: Thursday «Gym», Sunday «Rest» (Hoy reads its week when the app opens: opened again, as on the phone)
    p.goto(servidor.url + "/#hoy")
    p.reload()
    expect(p.locator("#hoy-semana-plan-linea")).to_contain_text(" de ")  # unit 174: its week, always open («N de M»); P-20261217-b7d9b4a4: only the dates
    semana = p.locator("#hoy-semana-plan .dia-semana-plan")
    expect(semana.nth(3).locator(".sesion-semana-plan")).to_have_text(["Gym"])
    expect(semana.nth(6).locator(".sesion-semana-plan")).to_have_text(["Rest"])

    # R2, R5: Nutrición › día of Friday with the planned training of its session, «del plan», no buttons
    filas = _dia_de_nutricion(p, ir_a, 2)
    expect(filas).to_have_count(1)
    expect(filas.first).to_contain_text("Bici 1 h · 60 min")
    expect(filas.first).to_contain_text("del plan · se cambia en Fitness › Plan")
    expect(filas.first.locator("button")).to_have_count(0)
    expect(p.locator("#desglose")).to_contain_text("Entreno previsto · Bici 1 h (60 min)")
    p.wait_for_function(f"() => document.querySelector('#gasto-total').textContent.replace(/\\D/g, '') === "
                        f"'{gasto_viernes + round(480 - 66.7)}'")  # bug 181: minus the basal of its 60 min
    capturar(p, "171-nutricion-previsto-del-plan", completa=True)
    _cerrar_hoja(p)

    # Sunday, a rest day: no planned training
    filas = _dia_de_nutricion(p, ir_a, 4)
    expect(filas).to_have_count(0)


@TEMAS
@pytest.mark.parametrize("ancho", [360, 390])
def test_capturas_del_selector(servidor, abrir, ir_a, capturar, oscuro, ancho):  # R1 (screens to look at)
    _plan(servidor)
    p = abrir(servidor, oscuro=oscuro)
    p.set_viewport_size({"width": ancho, "height": 844})
    dias = _a_la_semana(p, ir_a)
    _en_su_menu(dias.nth(3), ".anadir-sesion")
    formulario = dias.nth(3).locator(".form-anadir-sesion")
    expect(formulario.locator("select[name=sesion-tipo]")).to_be_visible()
    caja = formulario.locator("select[name=sesion-tipo]").bounding_box()
    assert caja["height"] >= 44  # a finger fits
    _sin_scroll(p, ancho, f"selector-{ancho}")
    formulario.scroll_into_view_if_needed()
    capturar(p, f"171-plan-selector-tipo-{ancho}-{'oscuro' if oscuro else 'claro'}")
