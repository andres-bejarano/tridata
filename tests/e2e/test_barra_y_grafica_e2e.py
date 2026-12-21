"""Unit 017 (asked by Andrés on 2026-10-22): today's bar in two layers and a readable weight-and-deficit chart.

R10-R11 the bar (planned and done now according to Garmin) · R12 the chart of Balance (unit 027: the Peso tab is
inside Balance, its chart is this one, «Las dos» by default): two panels,
the «kg» and «kcal» axes, a mark every Monday whose labels never overlap and are 44 px or more apart, and
its legend. Real Chromium at 390 × 844, light and dark; Claude, Whisper and «Actualizar Garmin» are
`MagicMock`s (conftest.py). Invented data only; «today» is Wednesday 2026-10-21.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import DailyStats  # noqa: E402

HOY = date(2026, 10, 21)
AYER = HOY - timedelta(days=1)
ANCHO = 390
LEYENDA = "● peso · — media 7 d · ┄ objetivo 70,0 kg · ▮ déficit · ▮ superávit"
OBJETIVO_PESO = {"objetivo_peso": {"kg": 70.0, "fecha": (HOY + timedelta(days=130)).isoformat()}}


def _sin_scroll(p, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= ANCHO, f"{pantalla}: horizontal scroll ({ancho}px)"


def _etiquetas_legibles(grafica) -> list[str]:
    """The X labels: none overlaps another and there are 44 px or more between two of them (on screen)."""
    cajas = [e.bounding_box() for e in grafica.locator(".etiqueta-x").all()]
    cajas.sort(key=lambda c: c["x"])
    for a, b in zip(cajas, cajas[1:], strict=False):
        assert a["x"] + a["width"] <= b["x"], f"labels overlap: {a} {b}"
        assert (b["x"] + b["width"] / 2) - (a["x"] + a["width"] / 2) >= 44, f"labels closer than 44 px: {a} {b}"
    return [t.strip() for t in grafica.locator(".etiqueta-x").all_text_contents()]


# -- R10, R11: the bar in two layers ------------------------------------------------------------------

@pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])
def test_barra_de_dos_capas(arrancar, abrir, capturar, oscuro):  # R10, R11 · R-23 (unit 122, R-377: two bars)
    servidor = arrancar({"limite_saludable_pct": 25})
    servidor.hoy_con_garmin(6000, 400)
    servidor.apuntar("Comida", HOY, None, 1000)
    servidor.apuntar("Comida de ayer", AYER, None, 2000, hoy=AYER)
    servidor.store.save_daily_stats(DailyStats(stat_date=AYER, steps=10000, total_calories=2550))
    p = abrir(servidor, oscuro=oscuro)
    # bug 181: the planned swim adds 400 − 44.4 of the basal of its 40 min: 2,355.6 × 0.9 = 2,120 − 1,000
    expect(p.locator("#queda-cifra")).to_contain_text("1.120")
    # unit 122: what is done now is its own bar under the day's, on the same scale (the day's objective, 2.120)
    ahora = p.locator("#barra-ahora")
    expect(ahora).to_be_visible()
    expect(p.locator("#barra-ahora-titulo")).to_have_text("a 656")  # P-20261202-bd4a6935: «Actual · a N» (objective 1.656)
    pista = p.locator("#barra-pista").bounding_box()
    comido = p.locator("#barra-relleno").bounding_box()["width"] / pista["width"]
    assert abs(comido - 1000 / 2120) < 0.01, comido
    pista_ahora = ahora.locator(".barra-pista")
    meta = pista_ahora.evaluate("(e) => parseFloat(getComputedStyle(e).getPropertyValue('--meta'))")
    assert abs(meta / 100 - 1656 / 2120) < 0.01, meta
    comido_ahora = p.locator("#barra-ahora-relleno").bounding_box()["width"] / pista_ahora.bounding_box()["width"]
    assert abs(comido_ahora - 1000 / 2120) < 0.01, comido_ahora
    # the steps done and the planned swim not yet in Garmin are said in «ajustar el día», one line each
    desglose = p.locator("#desglose")
    expect(desglose).to_contain_text("Pasos hechos · 6.000")
    expect(desglose).to_contain_text("Pasos supuestos · 4.000")
    expect(desglose).to_contain_text("Entreno previsto · Natación (40 min)")
    _sin_scroll(p, "hoy-dos-capas")
    p.locator("#queda").scroll_into_view_if_needed()
    capturar(p, "hoy-dos-capas" + ("-oscuro" if oscuro else ""))

    p.locator("#anterior").click()
    expect(p.locator("#titulo")).to_have_text("Ayer")
    expect(ahora).to_be_hidden()  # closed with Garmin: one bar, and the balance says it is the real expenditure
    expect(p.locator("#cierre-balance-nota")).to_have_text("con el gasto real de Garmin")
    if not oscuro:
        capturar(p, "ayer-una-capa")
    p.locator("#siguiente").click()
    expect(p.locator("#titulo")).to_have_text("Hoy")  # unit 122: painted before tapping again
    p.locator("#siguiente").click()
    expect(p.locator("#titulo")).to_have_text("Mañana")
    expect(ahora).to_be_hidden()
    expect(p.locator("#barra")).to_be_visible()


@pytest.mark.parametrize(("porcentaje", "pasado"), [(-15, "1.436"), (0, "1.160")])
def test_con_lo_hecho_dice_contra_que_objetivo(arrancar, abrir, porcentaje, pasado):  # unit 033: R1, R2 · R-23
    servidor = arrancar()
    servidor.hoy_con_garmin(6000, 400)
    servidor.objetivos.cambiar(HOY, porcentaje=porcentaje)
    servidor.apuntar("Comida", HOY, None, 3000)
    p = abrir(servidor)
    texto = p.locator("#barra-ahora-titulo")
    # done now 1.840 kcal (basal 1.600 + 6.000 steps) with the day's objective: 3.000 eaten are past it
    expect(texto).to_have_text(f"+{pasado}")
    antes = texto.text_content()
    p.locator("#barras").click()
    otro = p.locator("#segmentado button[aria-pressed='false']").first  # another level: the bar keeps the day's
    cifra = p.locator("#queda-cifra").text_content()
    otro.click()
    p.locator("#cerrar-hoja").click()
    expect(p.locator("#queda-cifra")).not_to_have_text(cifra)
    expect(texto).to_have_text(antes)


def test_barra_pasos_incompletos(arrancar, abrir):  # R11 · R-26
    from tridata.models import Activity

    servidor = arrancar()
    servidor.store.save_daily_stats(DailyStats(stat_date=HOY, steps=3000, total_calories=None))
    servidor.store.save_activities([Activity(activity_id="c1", activity_date=HOY, activity_type="running",
                                             name="Carrera", duration_seconds=1800, calories=400, avg_cadence=170)])
    servidor.apuntar("Comida", HOY, None, 1000)
    p = abrir(servidor)
    # bug 181: the run adds 400 − 33.3 of the basal of its 30 min: (1,600 + 366.7) × 0.9 − 1,000
    expect(p.locator("#barra-ahora-titulo")).to_have_text("a 770")
    expect(p.locator("#gasto-avisos")).to_contain_text(
        "os pasos de Garmin de hoy están incompletos: lo hecho no cuenta pasos")


# -- R12: the chart, readable -------------------------------------------------------------------------

@pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])
def test_grafica_de_peso_legible(arrancar, abrir, capturar, oscuro):  # R12
    servidor = arrancar(OBJETIVO_PESO)
    servidor.pesos_de_prueba()
    servidor.semana_de_prueba()
    p = abrir(servidor, "/#balance", oscuro=oscuro)  # unit 027: the Peso tab is inside Balance
    tarjeta = p.locator("#balance-grafica")
    grafica = tarjeta.locator("svg")
    expect(grafica).to_have_count(1)
    expect(grafica.locator("circle.punto-peso")).to_have_count(3)
    expect(grafica.locator("polyline.linea-media")).to_have_count(1)
    expect(grafica.locator("line.linea-objetivo")).to_have_count(1)
    assert _textos_ejes(grafica) == ["kg", "kcal"]
    expect(grafica.locator(".barra-superavit")).to_have_count(2)  # Monday and Tuesday
    expect(grafica.locator(".barra-deficit")).to_have_count(1)  # today, open and striped
    expect(grafica.locator(".barra-kcal.provisional")).to_have_count(1)
    expect(grafica.locator(".linea-cero")).to_have_count(1)
    expect(grafica.locator(".marca-x")).to_have_count(4)
    assert _etiquetas_legibles(grafica) == ["28 sept", "5 oct", "12 oct", "19 oct"]
    expect(tarjeta.locator(".leyenda-grafica")).to_have_text(LEYENDA)
    _sin_scroll(p, "balance con pesos")
    tarjeta.scroll_into_view_if_needed()
    capturar(p, "peso-grafica" + ("-oscuro" if oscuro else ""))


def _textos_ejes(grafica) -> list[str]:
    return [t.strip() for t in grafica.locator(".titulo-eje").all_text_contents()]


def test_grafica_de_balance_legible(servidor, abrir, capturar):  # R7, R12
    servidor.ajustes.cambiar(OBJETIVO_PESO, desde=date(1, 1, 1))
    servidor.historial_de_prueba(date(2026, 6, 1))
    p = abrir(servidor, "/#balance")
    grafica = p.locator("#balance-grafica svg")
    expect(grafica.locator(".barra-kcal")).to_have_count(28)
    assert _textos_ejes(grafica) == ["kg", "kcal"]
    expect(grafica.locator(".marca-x")).to_have_count(4)
    assert _etiquetas_legibles(grafica) == ["28 sept", "5 oct", "12 oct", "19 oct"]
    expect(grafica.locator(".barra-deficit")).not_to_have_count(0)
    expect(grafica.locator(".barra-superavit")).not_to_have_count(0)
    expect(p.locator("#balance-grafica .leyenda-grafica")).to_have_text(LEYENDA)

    p.locator("#balance-rangos button", has_text="3 meses").click()
    expect(grafica.locator(".barra-kcal")).to_have_count(91)
    expect(grafica.locator(".marca-x")).to_have_count(13)
    etiquetas = _etiquetas_legibles(grafica)
    assert etiquetas == ["27 jul", "10 ago", "24 ago", "7 sept", "21 sept", "5 oct", "19 oct"]  # one yes, one no
    _sin_scroll(p, "3 meses")
    p.locator("#balance-grafica").scroll_into_view_if_needed()
    capturar(p, "balance-3m")

    p.locator("#balance-rangos button", has_text="Todo").click()
    expect(grafica.locator(".barra-kcal")).to_have_count(21)
    expect(grafica.locator(".marca-x")).to_have_count(21)
    etiquetas = _etiquetas_legibles(grafica)
    assert etiquetas == ["1 jun", "29 jun", "27 jul", "24 ago", "21 sept", "19 oct"]  # every 4
    assert re.fullmatch(r"● peso · — media 7 d · ┄ objetivo 70,0 kg · ▮ déficit · ▮ superávit",
                        p.locator("#balance-grafica .leyenda-grafica").inner_text().strip())
    _sin_scroll(p, "todo")
