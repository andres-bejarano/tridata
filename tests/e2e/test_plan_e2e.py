"""Unit 040 in a real Chromium at 390 × 844, light and dark (E2E-6 of `llevar-plan`): Fitness › Plan without a plan
says so; the invented .md imported shows the plan with its races and its weeks (today's marked); a week shows its days
(a past one without anything, «no hecho») and a done session its laps. Fitness › Forma stays as it was.

Unit 080 (R-131 to the coach): the app has no «Importar .md» any more; the coach imports it from the PC with the same
`plan.importar.proponer` / `confirmar`, so here the plan is imported that way (with the double of
`tests/test_plan_importar.py` as the AI, never the API) before the page is opened. Every value is invented (C-169,
C-170, C-171, C-172, C-173).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from datetime import datetime  # noqa: E402

from tridata.models import Activity, ActivityLap  # noqa: E402
from tridata.plan import Planes  # noqa: E402
from tridata.plan.importar import confirmar, proponer  # noqa: E402

_ruta = Path(__file__).parents[1] / "test_plan_importar.py"
_spec = importlib.util.spec_from_file_location("doble_del_plan", _ruta)
assert _spec is not None and _spec.loader is not None
doble = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(doble)

TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])


class _OrdenadorDoble:
    """The AI of the import, doubled (`tests/test_plan_importar.py`): never the API."""

    def ordenar(self, titulo, texto, hoy):
        return doble.ordenar_como_la_ia(titulo, texto), dict(doble.USO), "claude-haiku-5-5"


def _importado_por_el_coach(servidor) -> int:
    """The .md imported as the coach does it from the PC (unit 080): the plan's side of every difference."""
    propuesta = proponer(doble.FIXTURE.read_text(encoding="utf-8"), _OrdenadorDoble(), servidor.store, servidor.hoy,
                         nombre="plan-inventado")
    return confirmar(propuesta, {}, Planes(servidor.db), datetime(2026, 10, 21, 9, 0))


def _menu_del_plan(p, item: str) -> None:
    """Unit 130 (R-403): the actions of the plan live in its «⋯»."""
    p.get_by_role("button", name="Más acciones del plan").click()
    p.locator(f"#plan-menu {item}").click()


def _desplegar(dia) -> None:
    """Unit 175 (R-548): a day is one line; its buttons, blocks and laps are in the day unfolded."""
    linea = dia.locator(".linea-dia")
    if linea.get_attribute("aria-expanded") != "true":
        linea.click()


def _en_su_menu(dia, item: str) -> None:
    """Unit 130 (R-405): the actions of a day and its session live in its «⋯» (unit 175: in the day unfolded)."""
    _desplegar(dia)
    dia.locator(".caja-menu > .mas").first.click()
    dia.locator(f".menu-acciones {item}").click()


def _sin_scroll(p, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 390, f"{pantalla}: horizontal scroll ({ancho}px)"


@TEMAS
def test_recorrido_del_plan(servidor, abrir, ir_a, capturar, oscuro):  # E2E-6 · C-169, C-170, C-173
    doble.sembrar_garmin(servidor.store)
    sufijo = "-oscuro" if oscuro else "-claro"
    p = abrir(servidor, "/#dia", oscuro=oscuro)
    ir_a(p, "fitness")
    partes = p.locator("#fitness-partes")
    expect(partes).to_be_visible()
    expect(p.locator("#fitness-carga")).to_be_visible()  # Forma first, as always
    partes.locator("a", has_text="Plan").click()
    plan = p.locator("#fitness-plan")
    expect(plan).to_be_visible()
    expect(p.locator("#fitness-carga")).to_be_hidden()
    expect(plan).to_contain_text("Aún no tienes plan")
    expect(p.locator("#plan-fichero")).to_have_count(0)  # unit 080 (R-131): no «Importar .md»
    expect(plan).not_to_contain_text("Importar")
    _sin_scroll(p, "plan-vacio")

    # the coach imports the .md from the PC; the app shows it when Plan is opened again
    _importado_por_el_coach(servidor)
    partes.locator("a", has_text="Forma").click()
    partes.locator("a", has_text="Plan").click()

    # the plan: its races (the 10K with its result) and its weeks, today's marked
    expect(p.locator("#plan-nombre")).to_have_text("Road to Ejemplo 26")
    carreras = p.locator("#plan-carreras li")
    expect(carreras).to_have_count(4)
    expect(carreras.first).to_contain_text("10K de ejemplo")
    expect(carreras.first).to_contain_text("✓ 38:10")  # unit 130: the result in its compact row
    semanas = p.locator("#plan-semanas .semana")
    expect(semanas).to_have_count(11)
    hoy = p.locator("#plan-semanas .semana.hoy")
    expect(hoy).to_have_count(1)
    expect(hoy).to_contain_text("S9")
    expect(hoy).to_contain_text("esta semana")  # unit 130
    expect(hoy).to_contain_text("48'")  # done up to today in moving time: the run of today, 2900 s
    expect(hoy).to_contain_text("9,0 km")
    expect(p.locator("#plan-bajar")).to_have_attribute("href", "/api/plan/1.md")
    _sin_scroll(p, "plan")
    capturar(p, f"plan{sufijo}", completa=True)

    # a week: its days with the session and what was done; a past day without anything, «no hecho»
    semanas.filter(has_text="S8").click()
    semana = p.locator("#plan-semana")
    expect(semana).to_be_visible()
    expect(semana.locator("h2")).to_contain_text("12 – 18 oct")  # unit 130: «Semana 8 · …» over it
    expect(semana.locator(".cab-semana")).to_contain_text("Semana 8")
    dias = semana.locator(".dia-plan")
    expect(dias).to_have_count(7)
    expect(dias.nth(1)).to_contain_text("40' suaves")
    # unit 175 (R-548, R-478 changed): not done, no mark at all (no «✗ no hecha», no ✓)
    expect(dias.nth(1)).not_to_contain_text("no hecha")
    expect(dias.nth(1).locator(".linea-dia")).not_to_contain_text("✓")
    expect(dias.nth(2)).to_contain_text("Series 4×1000")
    expect(dias.nth(2)).to_contain_text("4×1000 a 4:00 (2' rec)")
    _sin_scroll(p, "semana")
    capturar(p, f"plan-semana{sufijo}", completa=True)

    # a done session: its laps with pace, HR and cadence (unit 175, R-549: the day unfolded opens them)
    _desplegar(dias.nth(2))
    vueltas = semana.locator(".vuelta")
    expect(vueltas).to_have_count(12)
    expect(vueltas.first).to_contain_text("5:10 /km")
    expect(vueltas.first).to_contain_text("141")
    expect(vueltas.first).to_contain_text("171 ppm")
    _sin_scroll(p, "sesion")
    capturar(p, f"plan-sesion{sufijo}", completa=True)

    # back to the plan, and Forma as it was
    semana.get_by_role("button", name="Volver al plan").click()
    expect(p.locator("#plan-vista")).to_be_visible()
    partes.locator("a", has_text="Forma").click()
    expect(p.locator("#fitness-carga")).to_be_visible()
    expect(plan).to_be_hidden()


@TEMAS
def test_el_plan_a_mano(servidor, abrir, capturar, oscuro):  # unit 067 · REC-30, C-247, C-249, C-250, C-253
    """A new plan built by hand on the screen: two weeks, the phase «Base» over them, a session added on Friday,
    changed, moved to Saturday and deleted (confirming); nothing goes through the team."""
    sufijo = "-oscuro" if oscuro else "-claro"
    p = abrir(servidor, "/#fitness/plan", oscuro=oscuro, esperar=False)
    vista = p.locator("#plan-vista")
    expect(vista).to_contain_text("Aún no tienes plan")
    p.locator("#plan-nuevo-boton").click()
    nuevo = p.locator("#plan-nuevo-form")
    nuevo.locator("input[name=plan-nombre]").fill("Prueba a mano 27")
    nuevo.locator("input[name=carrera-nombre]").fill("Media de prueba")
    nuevo.locator("input[name=carrera-fecha]").fill("2027-03-07")
    nuevo.get_by_role("button", name="Crear plan").click()
    expect(p.locator("#plan-nombre")).to_have_text("Prueba a mano 27")
    expect(vista).to_contain_text("Este plan no tiene semanas.")

    # two weeks, the second one with the dates it proposes (the day after the first)
    _menu_del_plan(p, "#plan-anadir-semana")
    semana = p.locator("#plan-anadir-semana-form")
    semana.locator("input[name=semana-desde]").fill("2026-10-19")
    semana.locator("input[name=semana-desde]").dispatch_event("change")
    expect(semana.locator("input[name=semana-hasta]")).to_have_value("2026-10-25")
    semana.locator("input[name=semana-previsto]").fill("4:30")
    semana.get_by_role("button", name="Añadir semana").click()
    expect(p.locator("#plan-semanas .semana")).to_have_count(1)
    _menu_del_plan(p, "#plan-anadir-semana")
    expect(p.locator("#plan-anadir-semana-form input[name=semana-n]")).to_have_value("2")
    expect(p.locator("#plan-anadir-semana-form input[name=semana-desde]")).to_have_value("2026-10-26")
    p.locator("#plan-anadir-semana-form").get_by_role("button", name="Añadir semana").click()
    expect(p.locator("#plan-semanas .semana")).to_have_count(2)

    # the phase «Base» over both
    _menu_del_plan(p, "#plan-anadir-fase")
    fase = p.locator("#plan-anadir-fase-form")
    fase.locator("input[name=fase-nombre]").fill("Base")
    fase.locator("input[name=fase-hasta]").fill("2")
    fase.get_by_role("button", name="Añadir fase").click()
    expect(p.locator("#plan-semanas .fase-plan")).to_have_count(1)
    expect(p.locator("#plan-semanas .fase-plan")).to_contain_text("Base · S1–S2")
    _sin_scroll(p, "plan-a-mano")

    # a session on Friday 23/10, at once
    p.locator("#plan-semanas .semana").filter(has_text="S1").click()
    s1 = p.locator("#plan-semana")
    expect(s1.locator("h2")).to_contain_text("19 – 25 oct")  # unit 130
    expect(s1.locator(".cab-semana")).to_contain_text("Semana 1 · Prueba a mano 27 · Base")
    dias = s1.locator(".dia-plan")
    expect(dias).to_have_count(7)
    expect(dias.nth(0).locator(".anadir-sesion")).to_have_count(0)  # Monday is over: no «Añadir sesión»
    viernes = dias.nth(4)
    _en_su_menu(viernes, ".anadir-sesion")
    viernes.locator("input[name=sesion-titulo]").fill("Rodaje")
    viernes.locator("textarea[name=sesion-bloques]").fill("45' a 5:30")
    viernes.get_by_role("button", name="Guardar sesión").click()
    expect(dias.nth(4).locator(".linea-dia")).to_contain_text("Vie 23 · Rodaje")  # unit 175 (R-548): its line
    expect(dias.nth(4)).to_contain_text("45' a 5:30")

    # changed to 50' and moved to Saturday: the same session, the Friday free
    _en_su_menu(dias.nth(4), ".cambiar-sesion")
    dias.nth(4).locator(".form-cambiar-sesion textarea").fill("50' a 5:30")
    dias.nth(4).get_by_role("button", name="Guardar cambios").click()
    expect(dias.nth(4)).to_contain_text("50' a 5:30")
    _en_su_menu(dias.nth(4), ".mover-sesion")
    dias.nth(4).locator(".form-mover-sesion input[name=sesion-dia]").fill("2026-10-24")
    dias.nth(4).locator(".form-mover-sesion button[type=submit]").click()
    expect(dias.nth(5).locator(".linea-dia")).to_contain_text("Sáb 24 · Rodaje")  # unit 175 (R-548)
    expect(dias.nth(5)).to_contain_text("50' a 5:30")
    expect(dias.nth(4).locator(".linea-dia")).to_contain_text("Vie 23 · Descanso")  # unit 175 (R-548): «Descanso»
    _sin_scroll(p, "semana-a-mano")
    capturar(p, f"plan-a-mano-semana{sufijo}", completa=True)

    # deleted: cancelling keeps it, confirming takes it out
    p.once("dialog", lambda d: d.dismiss())
    _en_su_menu(dias.nth(5), ".borrar-sesion")
    expect(dias.nth(5)).to_contain_text("Rodaje")
    p.once("dialog", lambda d: d.accept())
    _en_su_menu(dias.nth(5), ".borrar-sesion")
    expect(dias.nth(5).locator(".linea-dia")).to_contain_text("Sáb 24 · Descanso")  # unit 175 (R-548)

    s1.get_by_role("button", name="Volver al plan").click()
    expect(p.locator("#plan-semanas .fase-plan")).to_contain_text("Base")
    capturar(p, f"plan-a-mano{sufijo}", completa=True)


@TEMAS
def test_la_hora_de_una_sesion_a_mano(servidor, abrir, capturar, oscuro):  # unit 076 · R3 (R-218, C-268, C-271)
    """A session added on Friday at 19:30 shows «19:30 · Rodaje»; «25:00» is not saved and says how it goes; moved to
    Saturday it keeps its hour; cleared, only the title."""
    sufijo = "-oscuro" if oscuro else "-claro"
    p = abrir(servidor, "/#fitness/plan", oscuro=oscuro, esperar=False)
    expect(p.locator("#plan-vista")).to_contain_text("Aún no tienes plan")
    p.locator("#plan-nuevo-boton").click()
    nuevo = p.locator("#plan-nuevo-form")
    nuevo.locator("input[name=plan-nombre]").fill("Prueba de hora 27")
    nuevo.locator("input[name=carrera-nombre]").fill("Media de prueba")
    nuevo.locator("input[name=carrera-fecha]").fill("2027-03-07")
    nuevo.get_by_role("button", name="Crear plan").click()
    expect(p.locator("#plan-nombre")).to_have_text("Prueba de hora 27")
    _menu_del_plan(p, "#plan-anadir-semana")
    semana = p.locator("#plan-anadir-semana-form")
    semana.locator("input[name=semana-desde]").fill("2026-10-19")
    semana.locator("input[name=semana-desde]").dispatch_event("change")
    semana.get_by_role("button", name="Añadir semana").click()
    expect(p.locator("#plan-semanas .semana")).to_have_count(1)

    p.locator("#plan-semanas .semana").filter(has_text="S1").click()
    dias = p.locator("#plan-semana .dia-plan")
    expect(dias).to_have_count(7)
    viernes = dias.nth(4)
    _en_su_menu(viernes, ".anadir-sesion")
    viernes.locator("input[name=sesion-titulo]").fill("Rodaje")
    viernes.locator("textarea[name=sesion-bloques]").fill("45' a 5:30")
    viernes.locator("input[name=sesion-hora]").fill("19:30")
    viernes.get_by_role("button", name="Guardar sesión").click()
    expect(dias.nth(4).locator(".linea-dia")).to_contain_text("Vie 23 · 19:30 · Rodaje")  # unit 175 (R-548)

    # a bad hour is not saved and says how it goes
    _en_su_menu(dias.nth(4), ".cambiar-sesion")
    cambiar = dias.nth(4).locator(".form-cambiar-sesion")
    expect(cambiar.locator("input[name=sesion-hora]")).to_have_value("19:30")
    cambiar.locator("input[name=sesion-hora]").fill("25:00")
    cambiar.get_by_role("button", name="Guardar cambios").click()
    expect(dias.nth(4).locator(".acciones-sesion .aviso")).to_contain_text("HH:MM")
    expect(dias.nth(4).locator(".linea-dia")).to_contain_text("Vie 23 · 19:30 · Rodaje")  # unit 175 (R-548)

    # moved to Saturday: it keeps its hour
    _en_su_menu(dias.nth(4), ".mover-sesion")
    dias.nth(4).locator(".form-mover-sesion input[name=sesion-dia]").fill("2026-10-24")
    dias.nth(4).locator(".form-mover-sesion button[type=submit]").click()
    expect(dias.nth(5).locator(".linea-dia")).to_contain_text("Sáb 24 · 19:30 · Rodaje")  # unit 175 (R-548)
    _sin_scroll(p, "sesion-con-hora")
    capturar(p, f"plan-sesion-con-hora{sufijo}", completa=True)

    # cleared: only the title
    _en_su_menu(dias.nth(5), ".cambiar-sesion")
    dias.nth(5).locator(".form-cambiar-sesion input[name=sesion-hora]").fill("")
    dias.nth(5).get_by_role("button", name="Guardar cambios").click()
    expect(dias.nth(5).locator(".linea-dia")).to_contain_text("Sáb 24 · Rodaje")  # unit 175 (R-548)
    expect(dias.nth(5)).not_to_contain_text("19:30")


@TEMAS
def test_la_bici_hecha_con_su_cadencia(servidor, abrir, ir_a, capturar, oscuro):  # unit 107 R3, R4 · R-130
    """Fitness › Plan opens a done session with Fitness's own detail (GET /api/actividad/ID): a ride shows its pedal
    cadence in rpm and its climb; a run, its steps in ppm and its stride."""
    doble.sembrar_garmin(servidor.store)
    servidor.store.save_activities([Activity(activity_id="b-jue", activity_date=datetime(2026, 10, 15).date(),
                                             activity_type="road_biking", name="Bici de prueba",
                                             duration_seconds=5400, distance_meters=45000, avg_hr=132,
                                             elevation_gain_m=380)])
    servidor.store.save_activity_laps([ActivityLap("b-jue", i, distance_meters=15000, duration_seconds=1800,
                                                   avg_hr=130 + i, avg_bike_cadence=84 + i, elevation_gain_m=120 + i)
                                       for i in range(1, 4)])
    servidor.store.save_activity_laps([ActivityLap("r-vie", 1, distance_meters=6200, duration_seconds=2100,
                                                   avg_pace_seconds_per_km=339, avg_hr=148, avg_cadence=172,
                                                   avg_stride_length_cm=102, elevation_gain_m=15)])
    _importado_por_el_coach(servidor)
    sufijo = "-oscuro" if oscuro else "-claro"
    p = abrir(servidor, "/#dia", oscuro=oscuro)
    ir_a(p, "fitness")
    p.locator("#fitness-partes").locator("a", has_text="Plan").click()
    p.locator("#plan-semanas .semana").filter(has_text="S8").click()
    semana = p.locator("#plan-semana")
    dias = semana.locator(".dia-plan")
    expect(dias).to_have_count(7)

    # the ride of Thursday: its own cadence in rpm (it was the run's, empty), and the climb of each lap
    _desplegar(dias.nth(3))  # unit 175 (R-549): the day unfolded opens the laps of what was done
    bici = dias.nth(3).locator(".detalle-sesion")
    vueltas = bici.locator(".vuelta")
    expect(vueltas).to_have_count(3)
    expect(vueltas.first).to_contain_text("cadencia 85 rpm")
    expect(vueltas.first).to_contain_text("subida +121 m")
    expect(vueltas.first).to_contain_text("30,0 km/h")
    expect(bici).not_to_contain_text("ppm")
    expect(bici).to_contain_text("pulso medio 132")
    _sin_scroll(p, "bici")
    bici.scroll_into_view_if_needed()
    capturar(p, f"plan-sesion-bici{sufijo}", completa=True)

    # the run of Friday: as always, its steps per minute, its stride and its climb
    _desplegar(dias.nth(4))  # unit 175 (R-549)
    carrera = dias.nth(4).locator(".detalle-sesion")
    expect(carrera.locator(".vuelta")).to_have_count(1)
    expect(carrera.locator(".vuelta").first).to_contain_text("cadencia 172 ppm")
    expect(carrera.locator(".vuelta").first).to_contain_text("zancada 1,02 m")
    expect(carrera.locator(".vuelta").first).to_contain_text("subida +15 m")
    expect(carrera.locator(".vuelta").first).to_contain_text("5:39 /km")
