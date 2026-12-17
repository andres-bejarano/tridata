"""Unit 130 (REC-68 of `llevar-plan`, R-403..R-406) in a real Chromium at 390 × 844, light and dark: Fitness › Plan
with the new look of the approved mock-ups (`Plan.dc.html`, `PlanSemana.dc.html`).

- R1 (R-403, C-509): a drop-down with the plan seen and every plan saved; «⋯» keeps the actions of the plan (Borrar
  plan the last one, in red); the card of the plan says the week in course, the days to the main race and the hours.
- R2 (R-404, C-510): the races in compact rows (date in a box, name, target, result or «★ en N d»), tapping one opens
  its form; the weeks in a chart of planned against done and a short list (today's marked, «Ver las N semanas»).
- R3, R4 (R-405, R-406, C-512): an open week, one card per day with its strip of colours by zone, the repetitions
  grouped and its state; «⋯» with Mover, Editar and Mandar al Garmin; never a «null» nor an empty text.
Unit 175 (REC-90, R-546..R-548): no card «En curso», no three figures; each day one line that unfolds (its strip,
blocks and «⋯» inside).

Every value is invented (the server's «today» is Wednesday 21/10/2026, `conftest.HOY`).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity  # noqa: E402
from tridata.plan import Planes  # noqa: E402

TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])
LUNES_1 = date(2026, 8, 31)  # week 8 is 19–25/10, today's
SERIES = ["20′ suave", *["8′ a 4:00", "2′ rec"] * 3, "20′ suave"]


def _sesion(dia: date, titulo: str, bloques: list[str], clave: bool = False) -> dict:
    return {"apartado": 1, "fecha": dia.isoformat(), "titulo": titulo, "bloques": bloques, "clave": clave}


def _plan(nombre: str = "Maratón inventada sub3", semanas: int = 15) -> dict:
    lunes8 = LUNES_1 + timedelta(weeks=7)
    return {
        "nombre": nombre,
        "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [
            {"apartado": 0, "nombre": "10K inventado", "fecha": "2026-09-20", "objetivo": "PR", "estado": "✅ 38:10",
             "principal": False},
            {"apartado": 0, "nombre": "Media inventada", "fecha": "2026-10-11", "objetivo": "1:24",
             "estado": "✅ 1:23:50", "principal": False},
            {"apartado": 0, "nombre": "15K inventado", "fecha": "2026-11-08", "objetivo": "~56:00",
             "estado": "pendiente", "principal": False},
            {"apartado": 0, "nombre": "Maratón inventada", "fecha": "2026-12-13", "objetivo": "4:05/km → ~2:52",
             "estado": "pendiente", "principal": True}],
        "semanas": [{"apartado": 1, "n": n, "desde": (LUNES_1 + timedelta(weeks=n - 1)).isoformat(),
                     "hasta": (LUNES_1 + timedelta(weeks=n - 1, days=6)).isoformat(), "previsto_s": 14400 + 600 * n,
                     "clave": "series + tirada", "hecho_plan_s": None, "hecho_plan_km": None}
                    for n in range(1, semanas + 1)],
        "sesiones": [
            _sesion(lunes8, "Rodaje 40'", ["40' suave"]),  # a day that is over, not done: only «Mover»
            _sesion(lunes8 + timedelta(days=1), "Series 4×1000", ["15' suave", "4×1000 a 3:55 (2' rec)", "10' suave"],
                    True),
            _sesion(lunes8 + timedelta(days=2), "Series 3×8'", SERIES, True),  # today
            _sesion(lunes8 + timedelta(days=3), "Bici en llano", ["1h30 en llano"]),
            _sesion(lunes8 + timedelta(days=5), "Rodaje corto", ["30' a 5:30"]),
            _sesion(lunes8 + timedelta(days=5), "Fuerza", ["core 20'"]),
            _sesion(lunes8 + timedelta(days=6), "Tirada por bloques",
                    ["5 km a 5:00", "5 km a 4:30", "5 km a 4:05-4:10", "3 km a 5:00"], True)],
        "nutricion": [], "incidencias": [], "notas": [],
    }


@pytest.fixture
def planes(servidor):
    """The plan in course (15 weeks, 4 races) and an older one, «Base inventada»; Tuesday's series done."""
    p = Planes(servidor.db)
    p.crear(_plan(), datetime(2026, 8, 30, 9, 0))
    viejo = _plan("Base inventada", semanas=2)
    viejo["carreras"] = [{**viejo["carreras"][0], "principal": True}]
    viejo["semanas"] = [{**s, "desde": s["desde"].replace("2026", "2025"), "hasta": s["hasta"].replace("2026", "2025")}
                        for s in viejo["semanas"]]
    viejo["carreras"][0]["fecha"] = "2025-09-20"
    viejo["sesiones"] = []
    p.crear(viejo, datetime(2025, 8, 30, 9, 0))
    servidor.store.save_activities([Activity(activity_id="r-130", activity_date=date(2026, 10, 20),
                                             activity_type="running", name="Series de prueba", duration_seconds=2580,
                                             distance_meters=7500, avg_hr=134)])
    return p


def _abrir_plan(abrir, servidor, oscuro: bool):
    """Fitness › Plan; dark is the theme of Ajustes kept in this phone (unit 120), not the phone's own."""
    def _tema(pagina):
        if oscuro:
            pagina.add_init_script("try { localStorage.setItem('tridata.tema', 'oscuro'); } catch (e) {}")
    p = abrir(servidor, "/#fitness/plan", oscuro=oscuro, esperar=False, antes=_tema)
    if oscuro:
        expect(p.locator("html")).to_have_attribute("data-tema", "oscuro")
    return p


def _sin_scroll(p, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 390, f"{pantalla}: horizontal scroll ({ancho}px)"


def _color(p, locator) -> str:
    return locator.evaluate("e => getComputedStyle(e).color")


PELIGRO = {False: "rgb(180, 35, 24)", True: "rgb(255, 122, 107)"}  # --peligro, light and dark


@TEMAS
def test_desplegable_y_menu_del_plan(servidor, planes, abrir, capturar, oscuro):  # R1 · R-403, C-509
    sufijo = "-oscuro" if oscuro else "-claro"
    p = _abrir_plan(abrir, servidor, oscuro)
    expect(p.locator("#plan-nombre")).to_have_text("Maratón inventada sub3")
    elegir = p.locator("#plan-elegir")
    expect(elegir.locator("option")).to_have_count(2)
    expect(elegir.locator("option:checked")).to_have_text("Maratón inventada sub3")

    # unit 175 (R-546, C-713): no card «En curso»; the days to the main race and its target, in «Carreras»
    expect(p.locator("#plan-curso")).to_have_count(0)
    expect(p.locator("#plan-vista")).not_to_contain_text("En curso")
    expect(p.locator("#plan-carreras .carrera-plan.principal")).to_contain_text("★ en 53 d")
    expect(p.locator("#plan-carreras .carrera-plan.principal")).to_contain_text("4:05/km → ~2:52")

    # «⋯»: the actions of the plan, Borrar plan the last one and in red; none of them loose on the screen
    for suelto in ("Cambiar nombre", "Borrar plan", "Nuevo plan"):
        expect(p.locator("#plan-vista").get_by_role("button", name=suelto, exact=True)).to_have_count(0)
    p.get_by_role("button", name="Más acciones del plan").click()
    menu = p.locator("#plan-menu")
    expect(menu).to_be_visible()
    expect(menu.locator(".item-menu")).to_have_text(
        ["Cambiar nombre", "Bajar .md", "Nuevo plan", "Añadir semana", "Añadir fase", "Incidencias", "Borrar plan"])
    expect(menu.locator("#plan-bajar")).to_have_attribute("href", "/api/plan/1.md")
    assert _color(p, menu.locator("#plan-borrar")) == PELIGRO[oscuro]
    _sin_scroll(p, "menu")
    capturar(p, f"130-plan-menu{sufijo}")
    menu.get_by_role("button", name="Cambiar nombre").click()
    expect(menu).to_be_hidden()
    expect(p.locator("#plan-renombrar-form")).to_be_visible()

    # another plan from the drop-down, and back
    elegir.select_option(label="Base inventada")
    expect(p.locator("#plan-nombre")).to_have_text("Base inventada")
    expect(p.locator("#plan-curso")).to_have_count(0)  # unit 175 (R-546)
    p.locator("#plan-elegir").select_option(label="Maratón inventada sub3")
    expect(p.locator("#plan-nombre")).to_have_text("Maratón inventada sub3")

    # the menu closes tapping outside
    p.get_by_role("button", name="Más acciones del plan").click()
    expect(p.locator("#plan-menu")).to_be_visible()
    p.mouse.click(8, 8)  # the menu covers the card under it: a tap at the top of the screen
    expect(p.locator("#plan-menu")).to_be_hidden()
    _sin_scroll(p, "plan")
    capturar(p, f"130-plan{sufijo}", completa=True)


@TEMAS
def test_carreras_compactas_y_semanas_en_barras(servidor, planes, abrir, capturar, oscuro):  # R2 · R-404, C-510
    sufijo = "-oscuro" if oscuro else "-claro"
    p = _abrir_plan(abrir, servidor, oscuro)
    carreras = p.locator("#plan-carreras li.carrera-plan")
    expect(carreras).to_have_count(4)
    expect(carreras.locator(".fecha-carrera")).to_have_text(["20sept", "11oct", "8nov", "13dic"])
    expect(carreras.nth(0)).to_contain_text("10K inventado")
    expect(carreras.nth(0)).to_contain_text("objetivo PR")
    expect(carreras.nth(0).locator(".resultado-carrera")).to_contain_text("✓ 38:10")
    expect(carreras.nth(2).locator(".resultado-carrera")).to_have_text("en 18 d")
    principal = carreras.nth(3)
    expect(principal).to_have_class(__import__("re").compile(r"\bprincipal\b"))
    expect(principal).to_contain_text("principal · 4:05/km → ~2:52")
    expect(principal.locator(".resultado-carrera")).to_have_text("★ en 53 d")
    assert carreras.nth(1).bounding_box()["height"] < 80  # compact
    # tapping a race opens its form, as before
    carreras.nth(1).get_by_role("button", name="Editar Media inventada").click()
    formulario = carreras.nth(1).locator(".form-carrera")
    expect(formulario).to_be_visible()
    expect(formulario.locator("input[name=nombre]")).to_have_value("Media inventada")
    carreras.nth(1).get_by_role("button", name="Editar Media inventada").click()
    expect(formulario).to_be_hidden()

    # the weeks: a bar chart of the hours planned against done, and a short list with today's marked
    grafica = p.locator("#plan-grafica")
    expect(grafica.locator(".barra-previsto")).to_have_count(15)
    expect(grafica.locator(".barra-hecho")).to_have_count(8)  # the weeks started, up to today's
    expect(grafica.locator(".barra-hecho.hoy")).to_have_count(1)
    semanas = p.locator("#plan-semanas .semana")
    expect(semanas).to_have_count(15)
    visibles = p.locator("#plan-semanas li:not([hidden]) .semana")
    expect(visibles).to_have_count(5)
    expect(visibles).to_contain_text(["S6", "S7", "S8", "S9", "S10"])
    hoy = p.locator("#plan-semanas .semana.hoy")
    expect(hoy).to_contain_text("S8")
    expect(hoy).to_contain_text("esta semana")
    expect(hoy.locator(".barra-semana")).to_be_visible()
    _sin_scroll(p, "semanas")
    capturar(p, f"130-carreras-semanas{sufijo}", completa=True)
    p.get_by_role("button", name="Ver las 15 semanas").click()
    expect(visibles).to_have_count(15)
    p.get_by_role("button", name="Ver menos semanas").click()
    expect(visibles).to_have_count(5)


@TEMAS
def test_la_semana_abierta_se_lee_sin_null(servidor, planes, abrir, capturar, oscuro):  # R3, R4, R5 · C-512
    sufijo = "-oscuro" if oscuro else "-claro"
    p = _abrir_plan(abrir, servidor, oscuro)
    p.locator("#plan-semanas .semana").filter(has_text="S8").click()
    semana = p.locator("#plan-semana")
    expect(semana).to_be_visible()
    expect(semana.locator(".cab-semana")).to_contain_text("Semana 8 · Maratón inventada sub3")
    expect(semana.locator("h2")).to_have_text("19 – 25 oct")

    # unit 175 (R-547, C-714): no figures Hecho/Carrera/Otros, no «Prevista …», no legend
    expect(semana.locator(".cifra-semana-plan")).to_have_count(0)
    expect(semana.locator(".resumen-semana, .leyenda-zonas")).to_have_count(0)

    # unit 175 (R-548): one line per day with its date; the rest in the day unfolded
    dias = semana.locator(".dia-plan")
    expect(dias).to_have_count(7)
    expect(dias.nth(0).locator(".fecha-linea")).to_have_text("Lun 19")
    lunes, martes, miercoles, jueves = dias.nth(0), dias.nth(1), dias.nth(2), dias.nth(3)
    expect(lunes.locator(".linea-dia")).not_to_contain_text("✓")  # unit 175 (R-478 changed): not done, no mark
    expect(lunes).not_to_contain_text("no hecha")
    expect(martes.locator(".linea-dia")).to_contain_text("✓")
    for dia in (lunes, martes, miercoles, jueves):
        dia.locator(".linea-dia").click()
    expect(martes.locator("button.hecha")).to_contain_text("Series de prueba")
    expect(martes.locator(".bloques")).to_contain_text("4×1000 a 3:55 (2' rec)")
    # today: the repetitions grouped and the strip, one stretch per block, by zone
    expect(miercoles.locator(".bloques li")).to_have_text(["20′ suave", "3 × 8′ a 4:00 (2′ rec)", "20′ suave"])
    expect(miercoles.locator(".bloques li strong")).to_have_text(["3 × 8′ a 4:00 (2′ rec)"])
    tira = miercoles.locator(".tira > span")
    expect(tira).to_have_count(8)
    expect(tira.nth(0)).to_have_class(__import__("re").compile(r"\bz2\b"))
    expect(tira.nth(1)).to_have_class(__import__("re").compile(r"\bz4\b"))
    expect(tira.nth(2)).to_have_class(__import__("re").compile(r"\brec\b"))
    fondo = [tira.nth(i).evaluate("e => getComputedStyle(e).backgroundColor") for i in (0, 1, 2)]
    assert len(set(fondo)) == 3, fondo
    anchos = [tira.nth(i).bounding_box()["width"] for i in (0, 1)]
    assert anchos[0] > anchos[1] * 2  # 20′ against 8′
    expect(miercoles.get_by_role("button", name="Mandar a mi Garmin")).to_have_count(1)
    # R5: a ride without pace nor zone, grey, its text as it is
    expect(jueves.locator(".tira > span")).to_have_count(1)
    expect(jueves.locator(".tira > span")).to_have_class(__import__("re").compile(r"\bsin\b"))
    expect(jueves.locator(".bloques li")).to_have_text(["1h30 en llano"])
    _sin_scroll(p, "semana")
    capturar(p, f"130-semana{sufijo}", completa=True)

    # «⋯» of a day: Mover, Editar and Mandar al Garmin; a day that is over only «Mover» — and never a «null»
    miercoles.get_by_role("button", name="Acciones del miércoles").click()
    menu = miercoles.locator(".menu-acciones")
    expect(menu).to_be_visible()
    expect(menu.locator(".item-menu")).to_contain_text(["Mover", "Editar", "Mandar al Garmin", "Borrar",
                                                        "Añadir sesión"])
    capturar(p, f"130-semana-menu{sufijo}")
    menu.get_by_role("button", name="Mover").click()
    expect(miercoles.locator(".form-mover-sesion")).to_be_visible()
    lunes.get_by_role("button", name="Acciones del lunes").click()
    # unit 159 (R-207 v67): a day that is over also offers «No la hice» and «Quitar»; never «Editar» nor «Borrar»
    expect(lunes.locator(".menu-acciones .item-menu")).to_have_text(["Mover", "No la hice", "Quitar"])
    lunes.locator(".menu-acciones").get_by_role("button", name="Mover").click()
    expect(lunes.locator(".form-mover-sesion")).to_be_visible()
    texto = semana.text_content()
    assert "null" not in texto and "undefined" not in texto, texto
    for vacio in semana.locator(".bloques li, .linea-dia, .fecha-linea, .pieza-dia").all():  # unit 175
        assert vacio.text_content().strip(), "an empty text in the open week"
    _sin_scroll(p, "semana-mover")
