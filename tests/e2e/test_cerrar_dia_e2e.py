"""Unit 014 in a real Chromium at 390 × 844, light and dark: «Cerrar el día», yesterday closed with Garmin,
a day waiting for Garmin, the warning of a correction with «Entendido» and the calibration in the breakdown.

Uses the `conftest.py` of unit 010 (temporary SQLite, Claude and Garmin are `MagicMock`s); the Garmin rows
are written straight into the temporary `DataStore`. Invented data only.
Plans: `cerrar-dia` R-24..R-28 (C-24, C-25, C-26, C-27, C-28), G-25, states of «Día de comida».
R1, R3, R4, R5, R6, R8 of the unit.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity, DailyStats  # noqa: E402

HOY = date(2026, 10, 21)  # the same fixed «today» as conftest.py (a Wednesday)

ANCHO = 390
MARTES = HOY - timedelta(days=1)
LUNES = HOY - timedelta(days=2)
TEXTO_ESPERA = "Garmin aún no tiene el día completo: sigue con el gasto estimado"
TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])


def _garmin(servidor, dia, total, pasos=10000, actividades=()):
    servidor.store.save_daily_stats(DailyStats(stat_date=dia, steps=pasos, total_calories=total))
    if actividades:
        servidor.store.save_activities(list(actividades))


def _sin_scroll(p, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= ANCHO, f"{pantalla}: horizontal scroll ({ancho}px)"


def _alto_minimo(locator, pantalla: str) -> None:
    caja = locator.bounding_box()
    assert caja is not None and caja["height"] >= 44, f"{pantalla}: touch target under 44 px"


@TEMAS
def test_cerrar_el_dia_de_hoy(servidor, abrir, capturar, oscuro):  # R1, R8 · R-24, C-24
    servidor.apuntar("Comida", LUNES, 1, 2000, hoy=LUNES, unidad="ración")
    _garmin(servidor, LUNES, 2500)  # Monday closes with −500 on 2,500
    servidor.apuntar("Comida", HOY, 1, 1400, unidad="ración")
    servidor.apuntar("Cena", HOY, 1, 600, hoy=MARTES, unidad="ración")  # planned yesterday for today
    _garmin(servidor, HOY, None, pasos=4000, actividades=[Activity(
        activity_id="e2e-hoy", activity_date=HOY, activity_type="lap_swimming", name="Natación",
        duration_seconds=2700, calories=300)])
    sufijo = "-oscuro" if oscuro else ""
    p = abrir(servidor, oscuro=oscuro)
    boton = p.get_by_role("button", name="Cerrar el día")
    expect(boton).to_be_visible()
    expect(p.locator("#cierre-estado")).to_be_hidden()  # unit 122 (R-380): «Abierto» is not said any more
    # bug 181: the swim adds 300 − 50 of the basal of its 45 min: 1,400 − 2,250
    expect(p.locator("#cierre-balance")).to_have_text("Balance de hoy −850 kcal (−37,8 %)")
    expect(p.locator("#cierre-balance-nota")).to_have_text("según el gasto estimado")
    _alto_minimo(boton, "cerrar")

    boton.click()

    expect(p.locator("#cierre-estado")).to_have_text("Comida cerrada · gasto estimado")
    expect(p.locator("#total")).to_have_text("2.000 kcal comidas")
    # unit 122 (R-380); bug 181: 2,000 − 2,250
    expect(p.locator("#cierre-balance")).to_have_text("Balance del día −250 kcal (−11,1 %)")
    expect(p.locator("#cierre-balance-nota")).to_have_text("provisional, según el gasto estimado")
    # bug 181: (−500 − 250) / 2; −750 / 4,750
    expect(p.locator("#cierre-semana")).to_have_text("Media de la semana −375 kcal/día (2 días)")
    expect(p.locator("#cierre-semana")).to_have_attribute("title", "−15,8 % de media")
    expect(boton).to_have_count(0)
    expect(p.locator(".fila[data-grupo='planeado']")).to_have_count(0)  # the dinner is eaten now
    _sin_scroll(p, "cerrado" + sufijo)
    p.locator("#cierre").scroll_into_view_if_needed()
    capturar(p, f"cierre-hoy{sufijo}")


@TEMAS
def test_ayer_cerrado_con_garmin(servidor, abrir, capturar, oscuro):  # R3, R8 · R-25, C-25
    servidor.apuntar("Comida", MARTES, 1, 2000, hoy=MARTES, unidad="ración")
    _garmin(servidor, MARTES, 2550, pasos=15100, actividades=[Activity(
        activity_id="e2e-carrera", activity_date=MARTES, activity_type="running", name="Carrera",
        duration_seconds=1800, calories=400, avg_cadence=170)])
    sufijo = "-oscuro" if oscuro else ""
    p = abrir(servidor, oscuro=oscuro)
    expect(p.locator("#titulo")).to_have_text("Hoy")

    p.locator("#anterior").click()

    expect(p.locator("#titulo")).to_have_text("Ayer")
    # bug 181: the run adds 400 − 33.3 of the basal of its 30 min
    expect(p.locator("#cierre-estado")).to_have_text("Cerrado con Garmin: gasto real 2.550 (estimado 2.367)")
    expect(p.locator("#cierre-balance")).to_have_text("Balance del día −550 kcal (−21,6 %)")  # unit 122 (R-380)
    expect(p.locator("#cierre-balance-nota")).to_have_text("con el gasto real de Garmin")
    expect(p.get_by_role("button", name="Cerrar el día")).to_have_count(0)
    expect(p.locator("#ajustar-resumen")).to_contain_text("gasto 2.550")
    _sin_scroll(p, "garmin" + sufijo)
    p.locator("#cierre").scroll_into_view_if_needed()
    capturar(p, f"cierre-garmin{sufijo}")

    p.locator("#siguiente").click()
    expect(p.locator("#titulo")).to_have_text("Hoy")  # unit 122: painted before tapping again
    p.locator("#siguiente").click()  # tomorrow: a future day has no close
    expect(p.locator("#titulo")).to_have_text("Mañana")
    expect(p.get_by_role("button", name="Cerrar el día")).to_have_count(0)


@TEMAS
def test_dia_que_espera_a_garmin(servidor, abrir, capturar, oscuro):  # R4, R8 · R-26, C-26
    servidor.apuntar("Comida", MARTES, 1, 2000, hoy=MARTES, unidad="ración")
    _garmin(servidor, MARTES, 1450)  # below the basal: not the whole day yet
    sufijo = "-oscuro" if oscuro else ""
    p = abrir(servidor, oscuro=oscuro)
    expect(p.locator("#titulo")).to_have_text("Hoy")

    p.locator("#anterior").click()

    expect(p.locator("#cierre-estado")).to_have_text(TEXTO_ESPERA)
    expect(p.locator("#cierre-balance-nota")).to_contain_text("provisional")  # unit 122 (R-380)
    _sin_scroll(p, "espera" + sufijo)
    p.locator("#cierre").scroll_into_view_if_needed()
    capturar(p, f"cierre-espera{sufijo}")


@TEMAS
def test_aviso_de_correccion_con_entendido(servidor, abrir, capturar, oscuro):  # R5 · R-27, C-27, G-25
    catorce = date(2026, 10, 14)
    servidor.apuntar("Comida", catorce, 1, 2000, hoy=catorce, unidad="ración")
    _garmin(servidor, catorce, 2500)
    servidor.cierres.al_dia(HOY)  # closed with Garmin some days ago
    _garmin(servidor, catorce, 2800)  # the weekly sweep corrects it
    sufijo = "-oscuro" if oscuro else ""
    p = abrir(servidor, oscuro=oscuro)
    aviso = p.locator(".aviso-cierre")
    expect(aviso).to_have_count(1)
    expect(aviso).to_contain_text("Garmin ha corregido el gasto del 2026-10-14: 2.500 → 2.800 kcal; balance −500 → −800")
    entendido = aviso.get_by_role("button", name="Entendido")
    _alto_minimo(entendido, "aviso")
    _sin_scroll(p, "aviso" + sufijo)
    aviso.scroll_into_view_if_needed()
    capturar(p, f"cierre-aviso{sufijo}")

    entendido.click()

    expect(p.locator(".aviso-cierre")).to_have_count(0)
    p.reload()
    expect(p.locator("#titulo")).to_have_text("Hoy")
    expect(p.locator(".aviso-cierre")).to_have_count(0)


@TEMAS
def test_desglose_con_la_calibracion(servidor, abrir, capturar, oscuro):  # R6 · R-28, C-28
    for i, dia in enumerate((date(2026, 10, 13), date(2026, 10, 14), date(2026, 10, 15))):
        servidor.apuntar("Comida", dia, 1, 2000, hoy=dia, unidad="ración")
        _garmin(servidor, dia, 2450, actividades=[Activity(
            activity_id=f"e2e-n{i}", activity_date=dia, activity_type="lap_swimming", name="Natación",
            duration_seconds=2700, calories=300)])
    sufijo = "-oscuro" if oscuro else ""
    p = abrir(servidor, oscuro=oscuro)
    p.locator("#abrir-hoja").click()

    expect(p.locator("#como-se-calcula")).to_contain_text("calibrado con Garmin el 2026-10-21")  # unit 122: folded
    p.locator("#como-se-calcula summary").click()
    # bug 181 (R3): (2,450 − 1,600 − 250 net) / 10,000 = 0,06 kcal/step: 1,600 + 600
    expect(p.locator("#gasto-total")).to_have_text("2.200 kcal")
    _sin_scroll(p, "calibracion" + sufijo)
    p.locator("#como-se-calcula").scroll_into_view_if_needed()
    capturar(p, f"cierre-calibracion{sufijo}")



# -- bug 049: ◀ ▶ tapped twice before the first answer arrives -----------------------------------------------------

def _retener_el_primero(pagina, fallar: bool = False):
    """From now on the first `/api/dia?fecha=…` is held (or the PC answers it with an error, `fallar`); the rest go
    through."""
    retenidas = []

    def retener(ruta):
        if not retenidas and "fecha=" in ruta.request.url:
            retenidas.append(ruta)
            if fallar:
                ruta.fulfill(status=500, json={"error": "Error de prueba del PC."})
        else:
            ruta.continue_()

    pagina.route("**/api/dia*", retener)
    return retenidas


@pytest.mark.parametrize(("flecha", "dia"), [("#siguiente", "2026-10-22"), ("#anterior", "2026-10-18")],
                         ids=["siguiente", "anterior"])
def test_dos_toques_seguidos_son_dos_dias(servidor, abrir, flecha, dia):  # 049 R1 · REC-1
    p = abrir(servidor)
    p.locator("#anterior").click()
    expect(p.locator("body")).to_have_attribute("data-dia", "2026-10-20")  # Ayer
    retenidas = _retener_el_primero(p)

    p.locator(flecha).click()  # its answer is held: the day on screen is still Ayer
    p.locator(flecha).click()

    expect(p.locator("body")).to_have_attribute("data-dia", dia)
    assert len(retenidas) == 1
    retenidas[0].continue_()  # the late answer of the first tap does not take the screen back
    p.wait_for_timeout(300)
    expect(p.locator("body")).to_have_attribute("data-dia", dia)


def test_tras_un_fallo_la_flecha_cuenta_desde_el_dia_que_se_ve(servidor, abrir):  # 049 R2
    p = abrir(servidor)
    p.locator("#anterior").click()
    expect(p.locator("body")).to_have_attribute("data-dia", "2026-10-20")
    retenidas = _retener_el_primero(p, fallar=True)

    p.locator("#siguiente").click()  # Hoy is asked and the PC fails: Ayer stays
    expect(p.locator("#mensaje")).to_have_text("Error de prueba del PC.")
    assert len(retenidas) == 1
    expect(p.locator("body")).to_have_attribute("data-dia", "2026-10-20")
    p.locator("#siguiente").click()

    expect(p.locator("body")).to_have_attribute("data-dia", "2026-10-21")
    expect(p.locator("#titulo")).to_have_text("Hoy")
