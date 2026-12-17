"""E2E of unit 175 (REC-90 of `llevar-plan`, flow `plan-sencillo`, R-546..R-549 · C-713..C-718): Fitness › Plan
simple, each day of a week in one line.

- R1 (R-546, C-713): the plan without the card «En curso»; the selector with «⋯», «Carreras» and «Semanas» stay.
- R2 (R-547, C-714): an open week without the figures Hecho/Carrera/Otros, the line «Prevista …» nor the legend.
- R3, R4 (R-548, R-478, C-715, C-718): each day ONE line «Lun 19 · Rodaje Z2 · 5:45-6:15 ✓», its short name with zone
  and pace, never the notes of the title («con el perro»); ✓ for done, changed and done without a session; no mark for
  not done; «Descanso» for an empty day; today marked; two sessions joined by «·».
- R5..R7 (R-548, R-549, C-716, C-717): the buttons, events and notes inside the day unfolded; a done day with its laps
  and «Analizar entreno ›» to `#fitness/semanas/<lunes>/<id>`; a day to come with its blocks and «Mandar a mi Garmin»,
  without «Analizar».
- R8: at 360 and 390 px, light and dark, no ✓ alone in another line; screenshots with `TRIDATA_CAPTURAS`.

Every value is invented; the server's «today» is moved to Friday 23/10/2026.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity, ActivityLap  # noqa: E402
from tridata.plan import Planes  # noqa: E402

LUNES = date(2026, 10, 19)
HOY = LUNES + timedelta(days=4)  # Friday 23
TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])


def _dia(n: int) -> str:
    return (LUNES + timedelta(days=n)).isoformat()


def _sesion(n: int, titulo: str, bloques: list[str]) -> dict:
    return {"apartado": 1, "fecha": _dia(n), "titulo": titulo, "bloques": bloques, "clave": False}


def _semana(servidor) -> None:
    servidor.hoy = HOY
    planes = Planes(servidor.db)
    ident = planes.crear({
        "nombre": "San Silvestre inventada",
        "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [{"apartado": 0, "nombre": "San Silvestre de prueba", "fecha": "2026-11-06", "objetivo": "40:00",
                      "estado": "pendiente", "principal": True}],
        "semanas": [{"apartado": 1, "n": n, "desde": (LUNES + timedelta(weeks=n - 1)).isoformat(),
                     "hasta": (LUNES + timedelta(weeks=n - 1, days=6)).isoformat(), "previsto_s": 4 * 3600,
                     "clave": "rodajes", "hecho_plan_s": None, "hecho_plan_km": None} for n in (1, 2, 3)],
        "sesiones": [
            _sesion(0, "Rodaje suave 40′ con el perro", ["40′ a 5:45-6:15"]),  # done
            _sesion(2, "Series 4×1000", ["15' suave", "4×1000 a 3:55 (2' rec)", "10' suave"]),  # not done
            _sesion(3, "Rodaje 30′", ["30' a 5:30-6:00"]),  # done, changed after it was put there
            _sesion(3, "Gimnasio 45′", []),  # the second of Thursday, not done
            _sesion(5, "Rodaje largo tranquilo", ["50′ a 5:00-6:00"]),  # to come
        ],
        "nutricion": [], "incidencias": [], "notas": []}, datetime(2026, 10, 10, 9, 0))
    with sqlite3.connect(servidor.db) as con:
        con.execute("UPDATE plan_sesion SET cambiada = 1 WHERE titulo = 'Rodaje 30′'")
    planes.nota_del_dia(ident, LUNES, "Piernas ligeras", datetime(2026, 10, 19, 20, 0))
    servidor.store.save_activities([
        Activity(activity_id="lun-175", activity_date=LUNES, activity_type="running", name="Rodaje inventado",
                 duration_seconds=2400, distance_meters=6700, avg_hr=140),
        Activity(activity_id="mar-175", activity_date=LUNES + timedelta(days=1), activity_type="cycling",
                 name="Bici inventada", duration_seconds=74 * 60, distance_meters=30000, avg_hr=130),
        Activity(activity_id="jue-175", activity_date=LUNES + timedelta(days=3), activity_type="running",
                 name="Rodaje movido", duration_seconds=1800, distance_meters=5200, avg_hr=138)])
    servidor.store.save_activity_laps([ActivityLap("lun-175", i, distance_meters=1000, duration_seconds=360,
                                                   avg_hr=140) for i in range(1, 4)])


def _abrir_semana(abrir, servidor, oscuro: bool = False, ancho: int = 390):
    p = abrir(servidor, "/#fitness/plan", oscuro=oscuro, esperar=False)
    p.set_viewport_size({"width": ancho, "height": 844})
    expect(p.locator("#plan-nombre")).to_have_text("San Silvestre inventada")
    return p


def _a_la_semana(p):
    p.locator("#plan-semanas .semana").filter(has_text="S1").click()
    dias = p.locator("#plan-semana .dias-plan > li.dia-plan")
    expect(dias).to_have_count(7)
    return dias


def _linea(dia) -> str:
    return " ".join(dia.locator(".linea-dia").inner_text().replace(" ", " ").split())


def test_plan_sin_tarjeta_en_curso(servidor, abrir):  # R1 · R-546, C-713
    _semana(servidor)
    p = _abrir_semana(abrir, servidor)
    expect(p.locator("#plan-curso")).to_have_count(0)
    vista = p.locator("#plan-vista")
    expect(vista).not_to_contain_text("En curso")
    expect(vista).not_to_contain_text("previstas")
    expect(p.get_by_role("button", name="Más acciones del plan")).to_be_visible()
    expect(p.locator("#plan-elegir")).to_be_attached()
    expect(p.locator("#plan-carreras")).to_contain_text("San Silvestre de prueba")
    expect(p.locator("#plan-carreras")).to_contain_text("★ en 14 d")
    expect(p.locator(".tarjeta-semanas")).to_contain_text("Semanas")
    expect(p.locator("#plan-semanas .semana")).to_have_count(3)


def test_semana_en_siete_lineas(servidor, abrir):  # R2, R3, R4 · R-547, R-548, R-478, C-714, C-715, C-718
    _semana(servidor)
    p = _abrir_semana(abrir, servidor)
    dias = _a_la_semana(p)
    semana = p.locator("#plan-semana")
    # R2: no figures, no «Prevista …», no legend; the header stays
    expect(semana.locator(".cifras-semana-plan")).to_have_count(0)
    expect(semana.locator(".resumen-semana")).to_have_count(0)
    expect(semana.locator(".leyenda-zonas")).to_have_count(0)
    expect(semana).not_to_contain_text("Prevista")
    expect(semana.locator(".cab-semana")).to_contain_text("Semana 1 · San Silvestre inventada")
    expect(semana.get_by_role("button", name="Acciones de la semana")).to_be_visible()
    expect(semana.get_by_role("button", name="Volver al plan")).to_be_visible()

    # R3, R4: one line per day, exact texts (R-548)
    assert [_linea(dias.nth(i)) for i in range(7)] == [
        "Lun 19 · Rodaje Z2 · 5:45-6:15 ✓",
        "Mar 20 · Bici 1h14 ✓",
        "Mié 21 · Series Z2 · 3:55",
        "Jue 22 · Rodaje Z2 · 5:30-6:00 ✓ · Gimnasio ~45′",
        "Vie 23 · Descanso",
        "Sáb 24 · Rodaje Z2 · 5:00-6:00",
        "Dom 25 · Descanso",
    ]
    visible = semana.inner_text()
    assert "Piernas ligeras" not in visible  # the notes only unfolded
    for nunca in ("con el perro", "fuera del plan", "cambiada", "✗", "no hecha", "no hecho"):
        assert nunca not in visible, f"«{nunca}» on the week"
    expect(semana.locator(".linea-dia s")).to_have_count(0)  # never struck through
    # today marked, only today
    expect(semana.locator("li.dia-plan.es-hoy")).to_have_count(1)
    assert "es-hoy" in (dias.nth(4).get_attribute("class") or "")
    expect(dias.nth(4).locator(".linea-dia")).to_have_attribute("aria-current", "date")
    # R5: the buttons are not on the line, the bodies closed
    for i in range(7):
        expect(dias.nth(i).locator(".linea-dia")).to_have_attribute("aria-expanded", "false")
        expect(dias.nth(i).locator(".cuerpo-dia")).to_be_hidden()
    expect(semana.locator(".mandar-garmin:visible")).to_have_count(0)
    expect(semana.locator(".dia-plan .caja-menu:visible")).to_have_count(0)


def test_desplegar_un_dia_hecho_y_uno_que_viene(servidor, abrir):  # R5, R6, R7 · R-549, C-716, C-717
    _semana(servidor)
    p = _abrir_semana(abrir, servidor)
    dias = _a_la_semana(p)

    lunes = dias.nth(0)
    lunes.locator(".linea-dia").click()
    expect(lunes.locator(".linea-dia")).to_have_attribute("aria-expanded", "true")
    cuerpo = lunes.locator(".cuerpo-dia")
    expect(cuerpo).to_be_visible()
    expect(cuerpo.locator(".tira")).to_be_visible()  # what was planned
    expect(cuerpo.locator(".bloques")).to_contain_text("40′ a 5:45-6:15")
    expect(cuerpo.locator(".vuelta")).to_have_count(3)  # its laps, without another tap
    expect(cuerpo.locator(".caja-menu > .mas").first).to_be_visible()  # the buttons of the day, inside
    analizar = cuerpo.get_by_role("link", name="Analizar entreno ›")
    expect(analizar).to_have_attribute("href", f"#fitness/semanas/{_dia(0)}/lun-175")
    expect(cuerpo.locator(".nota-dia")).to_have_text("📝 Piernas ligeras")  # the notes, inside too
    assert "fuera del plan" not in cuerpo.inner_text()

    # the Tuesday ride without a session: its laps and «Analizar» too (the week of its Monday)
    martes = dias.nth(1)
    martes.locator(".linea-dia").click()
    expect(martes.get_by_role("link", name="Analizar entreno ›")).to_have_attribute(
        "href", f"#fitness/semanas/{_dia(0)}/mar-175")

    # R7: Saturday, to come: its blocks and «Mandar a mi Garmin», no «Analizar»
    sabado = dias.nth(5)
    sabado.locator(".linea-dia").click()
    expect(sabado.locator(".cuerpo-dia .bloques")).to_contain_text("50′ a 5:00-6:00")
    expect(sabado.get_by_role("button", name="Mandar a mi Garmin")).to_be_visible()
    expect(sabado.get_by_role("link", name="Analizar entreno ›")).to_have_count(0)
    # folded again
    sabado.locator(".linea-dia").click()
    expect(sabado.locator(".cuerpo-dia")).to_be_hidden()

    # R6: «Analizar entreno ›» opens the same analysis as from Forma
    analizar.click()
    expect(p).to_have_url(f"{servidor.url}/#fitness/semanas/{_dia(0)}/lun-175")
    expect(p.locator('#fitness-semana-lista button.actividad-semana[data-id="lun-175"]')).to_have_attribute(
        "aria-expanded", "true")


def _sin_scroll(p, ancho: int, pantalla: str) -> None:
    total = p.evaluate("document.documentElement.scrollWidth")
    assert total <= ancho, f"{pantalla}: horizontal scroll ({total}px)"


@TEMAS
@pytest.mark.parametrize("ancho", [360, 390])
def test_lineas_a_360_y_390(servidor, abrir, capturar, oscuro, ancho):  # R8
    _semana(servidor)
    tema = "oscuro" if oscuro else "claro"
    p = _abrir_semana(abrir, servidor, oscuro=oscuro, ancho=ancho)
    if oscuro:
        expect(p.locator("html")).to_have_attribute("data-tema", "oscuro")
    capturar(p, f"175-plan-{ancho}-{tema}", completa=True)
    dias = _a_la_semana(p)
    _sin_scroll(p, ancho, f"semana-{ancho}")
    # no ✓ alone in another line: each ✓ shares its line with the text before it
    solos = p.evaluate("""() => [...document.querySelectorAll('#plan-semana .linea-dia .marca-hecha')].filter((m) => {
        const r = document.createRange(); r.selectNodeContents(m);
        const yo = r.getClientRects()[0];
        const antes = m.previousSibling; if (!antes) return true;
        const r2 = document.createRange(); r2.selectNodeContents(antes);
        const rects = r2.getClientRects(); const ultimo = rects[rects.length - 1];
        return !ultimo || Math.abs(ultimo.top - yo.top) > 4;
    }).length""")
    assert solos == 0, f"{solos} ✓ alone in a line at {ancho}px"
    marcas = p.locator("#plan-semana .linea-dia .marca-hecha")
    expect(marcas).to_have_count(3)
    # legible: the text of a line is not the colour of its card
    color, fondo = dias.nth(0).locator(".linea-dia").evaluate(
        "e => [getComputedStyle(e).color, getComputedStyle(e.closest('li')).backgroundColor]")
    assert color != fondo
    capturar(p, f"175-semana-{ancho}-{tema}", completa=True)
    dias.nth(0).locator(".linea-dia").click()
    expect(dias.nth(0).locator(".vuelta")).to_have_count(3)
    _sin_scroll(p, ancho, f"lunes-desplegado-{ancho}")
    capturar(p, f"175-lunes-desplegado-{ancho}-{tema}", completa=True)
    dias.nth(5).locator(".linea-dia").click()
    expect(dias.nth(5).get_by_role("button", name="Mandar a mi Garmin")).to_be_visible()
    dias.nth(5).scroll_into_view_if_needed()
    capturar(p, f"175-sabado-desplegado-{ancho}-{tema}")
