"""Unit 125 (REC-65 of `ver-fitness`, R-391..R-394) in a real Chromium at 390 × 844, light and dark: «Analizar ›» of
Tu forma opens its screen (`#fitness/forma`) — the day chosen with its state in large, form, fatigue and freshness, the
period (14 d · 6 sem · 3 m · 6 m · 1 año), the chart of form and fatigue with the area between them, the freshness over
its five bands, an «i» on each chart with its formula and the numbers of the day, and tapping a day its load and its
activities. Uses the `conftest.py` of unit 010. Every value is invented.
"""
from __future__ import annotations

import math
import re
from datetime import date, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata import fitness  # noqa: E402
from tridata.models import Activity  # noqa: E402
from tridata.nutricion import DESDE_SIEMPRE  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py (a Wednesday)
SABADO = date(2026, 10, 17)
TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])
CLAVE_TEMA = "tridata.tema"
ZONAS = [[55, 120], [121, 140], [141, 155], [156, 168], [169, 180]]
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
BANDAS = ["pasado", "fresco", "neutro", "mejorando", "riesgo"]
NOMBRES = ["Pasado de fresco", "Fresco", "Neutro", "Mejorando", "Riesgo"]
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"]


def _redondo(v: float) -> int:
    return math.floor(v + 0.5)  # as JavaScript's Math.round


def _con_signo(v: int) -> str:
    return f"+{v}" if v > 0 else f"−{-v}" if v < 0 else "0"


def _sembrar(servidor, desde: date) -> None:
    """From `desde` to yesterday: a ride every other day and, each Saturday, a long run (HR of PULSO confirmed)."""
    actividades, dia = [], desde
    while dia < HOY:
        n = (dia - desde).days
        if dia.weekday() == 5:
            actividades.append(Activity(activity_id=f"t{n}", activity_date=dia, activity_type="running",
                                        name="Morning Run", duration_seconds=6900, distance_meters=22000, avg_hr=138))
        elif n % 2 == 0:
            actividades.append(Activity(activity_id=f"b{n}", activity_date=dia, activity_type="cycling",
                                        name="Rodaje de prueba", duration_seconds=3600 + 300 * (n % 5),
                                        distance_meters=30000, avg_hr=128 + n % 7))
        dia += timedelta(days=1)
    servidor.store.save_activities(actividades)
    servidor.ajustes.cambiar(PULSO, desde=DESDE_SIEMPRE)


def _carga(servidor) -> dict:
    return fitness.carga(servidor.store, servidor.ajustes.historial_fc(), HOY, dias=365)


def _abrir_tu_forma(servidor, abrir, ir_a, oscuro):
    def antes(pagina) -> None:
        if oscuro:
            pagina.add_init_script(f"try {{ localStorage.setItem('{CLAVE_TEMA}', 'oscuro'); }} catch (e) {{}}")
    p = abrir(servidor, "/#dia", oscuro=oscuro, antes=antes)
    ir_a(p, "fitness")
    expect(p.locator("#fitness-ctl")).not_to_have_text("—")
    p.locator("#fitness-analizar").click()
    expect(p.locator("#fitness-tu-forma")).to_be_visible()
    return p


def _sin_scroll(p, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 390, f"{pantalla}: horizontal scroll ({ancho}px)"


def _fecha(dia: date) -> str:
    return f"{dia.day} {MESES[dia.month - 1]}"


# -- R1, R2, R3 · C-493, C-494, C-495: the day, the two charts, the bands and the «i» -------------------------------

@TEMAS
def test_pantalla_graficas_bandas_e_i(servidor, abrir, ir_a, capturar, oscuro):  # R1-R3 · C-493..C-495
    _sembrar(servidor, HOY - timedelta(days=60))
    sufijo = "oscuro" if oscuro else "claro"
    carga = _carga(servidor)
    hoy, ayer = carga["serie"][-1], carga["serie"][-2]
    p = _abrir_tu_forma(servidor, abrir, ir_a, oscuro)
    assert p.evaluate("location.hash") == "#fitness/forma"
    # the rest of Fitness hides on this screen
    for fuera in ("#fitness-carga", "#fitness-semanas", "#fitness-resumen", "#fitness-periodo"):
        expect(p.locator(fuera)).to_be_hidden()

    # R1 · C-493: today, its state in large with a sentence, and its form, fatigue and freshness
    estado = fitness.estado_forma(hoy["tsb"])
    expect(p.locator("#forma-fecha")).to_have_text(f"Hoy, mié {_fecha(HOY)}")
    expect(p.locator("#forma-estado")).to_have_text(estado["nombre"])
    expect(p.locator("#forma-estado")).to_have_class(f"estado-grande {estado['clave']}")
    expect(p.locator("#forma-frase")).to_have_text(estado["frase"])
    expect(p.locator("#forma-ctl")).to_have_text(str(_redondo(hoy["ctl"])))
    expect(p.locator("#forma-atl")).to_have_text(str(_redondo(hoy["atl"])))
    expect(p.locator("#forma-tsb")).to_have_text(_con_signo(_redondo(hoy["tsb"])))
    periodo = p.locator("#forma-periodo button")
    expect(periodo).to_have_text(["14 d", "6 sem", "3 m", "6 m", "1 año"])
    expect(p.locator('#forma-periodo button[aria-pressed="true"]')).to_have_text("6 sem")

    # R2 · C-494: form (line and area) and fatigue (line), the area between them where the fatigue goes above
    ctl = p.locator("#forma-grafica-ctl svg")
    expect(ctl.locator("rect.toque-dia")).to_have_count(42)
    for marca in ("path.area-ctl", "path.area-entre", "polyline.linea-ctl", "polyline.linea-atl"):
        expect(ctl.locator(marca)).to_have_count(1)
    expect(ctl.locator("path.area-entre")).to_have_attribute("clip-path", re.compile(r"^url\(#"))
    expect(p.locator("#forma-ley-ctl")).to_contain_text("Forma física")
    expect(p.locator("#forma-ley-ctl")).to_contain_text("Fatiga")
    # the freshness over its five bands, with their names and their edges
    tsb = p.locator("#forma-grafica-tsb svg")
    expect(tsb.locator("rect.banda-forma")).to_have_count(5)
    assert [tsb.locator("rect.banda-forma").nth(i).get_attribute("data-banda") for i in range(5)] == BANDAS
    expect(tsb.locator("text.eje")).to_have_text(["+20", "+5", "−10", "−30"])
    expect(tsb.locator("polyline.linea-tsb")).to_have_count(1)
    expect(tsb.locator("rect.toque-dia")).to_have_count(42)
    expect(p.locator("#forma-ley-tsb .ley-banda")).to_have_text(NOMBRES)
    colores = [tsb.locator(f'rect.banda-forma[data-banda="{b}"]').evaluate("e => getComputedStyle(e).fill")
               for b in BANDAS]
    assert len(set(colores)) == 5, colores
    # today marked on both charts
    for svg in (ctl, tsb):
        expect(svg.locator("line.raya-dia")).to_have_attribute("data-dia", HOY.isoformat())
    _sin_scroll(p, "tu forma")
    capturar(p, f"125-tu-forma-{sufijo}", completa=True)

    # R3 · C-495: the «i» of the freshness — its formula with today's numbers (yesterday's form and fatigue) and what
    # each band means
    info = p.locator("#forma-info-tsb")
    formula = p.locator("#forma-formula-tsb")
    expect(formula).to_be_hidden()
    expect(info).to_have_attribute("aria-expanded", "false")
    info.click()
    expect(info).to_have_attribute("aria-expanded", "true")
    expect(formula).to_be_visible()
    a, b, t = _redondo(ayer["ctl"]), _redondo(ayer["atl"]), _redondo(hoy["tsb"])
    assert a - b == t, "the seeded data must give whole numbers that add up"
    expect(formula).to_contain_text("Frescura = forma física − fatiga")
    expect(formula).to_contain_text(f"Hoy: {a} − {b} = {_con_signo(t)}")
    for banda in ("Por encima de +20", "De +5 a +20", "De −10 a +5", "De −30 a −10", "Por debajo de −30"):
        expect(formula).to_contain_text(banda)
    # the «i» of form and fatigue: the load by HR with the HR of that day, and the two averages with today's numbers
    p.locator("#forma-info-ctl").click()
    expect(p.locator("#forma-formula-ctl")).to_be_visible()
    texto = p.locator("#forma-formula-ctl")
    for parte in ("TRIMP", "FC máxima 180", "en reposo 55", "÷ 42", "÷ 7", "6 semanas", "1 semana"):
        expect(texto).to_contain_text(parte)
    uno = lambda v: f"{v:.1f}".replace(".", ",")  # noqa: E731
    expect(texto).to_contain_text(f"Hoy: {uno(ayer['ctl'])} + ({uno(hoy['tss'])} − {uno(ayer['ctl'])}) ÷ 42 = "
                                  f"{uno(hoy['ctl'])}")
    expect(texto).to_contain_text(f"Hoy: {uno(ayer['atl'])} + ({uno(hoy['tss'])} − {uno(ayer['atl'])}) ÷ 7 = "
                                  f"{uno(hoy['atl'])}")
    _sin_scroll(p, "tu forma con las «i»")
    p.locator("#forma-info-tsb").scroll_into_view_if_needed()
    capturar(p, f"125-tu-forma-i-{sufijo}", completa=True)

    # «‹» goes back to Fitness, with Tu forma as it was
    p.locator("#forma-volver").click()
    expect(p.locator("#fitness-carga")).to_be_visible()
    expect(p.locator("#fitness-tu-forma")).to_be_hidden()
    expect(p.locator("#fitness-ctl")).to_contain_text(str(_redondo(hoy["ctl"])))
    # tapping the block (not only «Analizar ›») opens it too
    p.locator("#fitness-carga .cifras-carga").click()
    expect(p.locator("#fitness-tu-forma")).to_be_visible()


# -- R4, R5 · C-496, C-497: tapping a day, and a period longer than the history ------------------------------------

@TEMAS
def test_tocar_un_dia_y_el_periodo(servidor, abrir, ir_a, capturar, oscuro):  # R4, R5 · C-496, C-497
    inicio = HOY - timedelta(days=19)  # 20 days of history (2/10 to 21/10)
    _sembrar(servidor, inicio)
    sufijo = "oscuro" if oscuro else "claro"
    carga = _carga(servidor)
    por_dia = {p["fecha"]: p for p in carga["serie"]}
    p = _abrir_tu_forma(servidor, abrir, ir_a, oscuro)

    # R5: 6 weeks asked, 20 days there: the chart starts where the data does, and says so; the form is low still
    ctl, tsb = p.locator("#forma-grafica-ctl svg"), p.locator("#forma-grafica-tsb svg")
    expect(ctl.locator("rect.toque-dia")).to_have_count(20)
    expect(ctl.locator("rect.toque-dia").first).to_have_attribute("data-dia", inicio.isoformat())
    expect(p.locator("#forma-desde")).to_have_text(f"desde el {_fecha(inicio)}")
    expect(p.locator("#forma-aviso")).to_be_visible()
    expect(p.locator("#forma-aviso")).to_contain_text("42 días")

    # R4 · C-496: the Saturday of the long run, tapped on the chart of form and fatigue
    ctl.locator(f'rect.toque-dia[data-dia="{SABADO.isoformat()}"]').click()
    sabado = por_dia[SABADO.isoformat()]
    estado = fitness.estado_forma(sabado["tsb"])
    expect(p.locator("#forma-fecha")).to_have_text(f"sáb {_fecha(SABADO)}")
    expect(p.locator("#forma-estado")).to_have_text(estado["nombre"])
    expect(p.locator("#forma-ctl")).to_have_text(str(_redondo(sabado["ctl"])))
    expect(p.locator("#forma-atl")).to_have_text(str(_redondo(sabado["atl"])))
    expect(p.locator("#forma-tsb")).to_have_text(_con_signo(_redondo(sabado["tsb"])))
    for svg in (ctl, tsb):
        expect(svg.locator("line.raya-dia")).to_have_attribute("data-dia", SABADO.isoformat())
    expect(p.locator("#forma-dia-titulo")).to_have_text(f"sáb {_fecha(SABADO)} · carga del día {_redondo(sabado['tss'])}")
    filas = p.locator("#forma-actividades button.actividad-forma")
    expect(filas).to_have_count(1)
    expect(filas.first).to_contain_text("Tirada larga")  # by content (unit 123), never «Morning Run»
    expect(filas.first).not_to_contain_text("Morning Run")
    expect(filas.first).to_contain_text(f"carga {_redondo(sabado['actividades'][0]['carga'])}")
    # the «i» follow the day chosen
    p.locator("#forma-info-tsb").click()
    vispera = por_dia[(SABADO - timedelta(days=1)).isoformat()]
    a, b = _redondo(vispera["ctl"]), _redondo(vispera["atl"])
    if a - b == _redondo(sabado["tsb"]):
        expect(p.locator("#forma-formula-tsb")).to_contain_text(f"17 oct: {a} − {b} = {_con_signo(a - b)}")
    else:
        expect(p.locator("#forma-formula-tsb")).to_contain_text("17 oct: ")
    capturar(p, f"125-tu-forma-dia-{sufijo}", completa=True)
    # tapping the activity opens its analysis (unit 124)
    filas.first.click()
    sesion = p.locator("#forma-sesion")
    expect(sesion).to_be_visible()
    expect(sesion.locator(".cabecera-analisis h3")).to_have_text("Tirada larga")
    sesion.scroll_into_view_if_needed()
    capturar(p, f"125-tu-forma-actividad-{sufijo}", completa=True)

    # C-497: a day without activities, tapped on the chart of the freshness
    descanso = next(d for d in sorted(por_dia) if not por_dia[d]["actividades"] and d > inicio.isoformat())
    tsb.locator(f'rect.toque-dia[data-dia="{descanso}"]').click()
    expect(p.locator("#forma-actividades")).to_have_text("Día de descanso")
    expect(p.locator("#forma-sesion")).to_be_hidden()
    expect(p.locator("#forma-dia-titulo")).to_contain_text("carga del día 0")

    # R5: «1 año» starts where the data does too; «14 d», the last 14 days without saying anything
    p.locator("#forma-periodo").get_by_role("button", name="1 año").click()
    expect(ctl.locator("rect.toque-dia")).to_have_count(20)
    expect(p.locator("#forma-desde")).to_have_text(f"desde el {_fecha(inicio)}")
    p.locator("#forma-periodo").get_by_role("button", name="14 d").click()
    expect(ctl.locator("rect.toque-dia")).to_have_count(14)
    expect(ctl.locator("rect.toque-dia").first).to_have_attribute("data-dia", (HOY - timedelta(days=13)).isoformat())
    expect(p.locator("#forma-desde")).to_be_hidden()
    _sin_scroll(p, "tu forma 14 días")


def test_un_ano_de_historial(servidor, abrir, ir_a):  # R1 · «1 año» shows the whole year (Cómo lo pruebas, 4)
    _sembrar(servidor, HOY - timedelta(days=400))
    p = _abrir_tu_forma(servidor, abrir, ir_a, False)
    p.locator("#forma-periodo").get_by_role("button", name="1 año").click()
    expect(p.locator("#forma-grafica-ctl svg rect.toque-dia")).to_have_count(365)
    expect(p.locator("#forma-grafica-tsb svg rect.toque-dia")).to_have_count(365)
    expect(p.locator("#forma-desde")).to_be_hidden()
    expect(p.locator("#forma-aviso")).to_be_hidden()  # more than 42 days of history today
    p.locator("#forma-periodo").get_by_role("button", name="6 m").click()
    expect(p.locator("#forma-grafica-ctl svg rect.toque-dia")).to_have_count(182)
    _sin_scroll(p, "tu forma 1 año")
