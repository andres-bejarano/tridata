"""Unit 143 in a real Chromium at 1440 × 900 (REC-77 of `ver-fitness`, E2E-32): «Predicción» on the computer — the
menu opens it on the marathon, a range «entre 3:12 y 3:27» with the most likely 3:19 · 4:43 /km and the three methods
on a timeline (Riegel from the best half, Garmin's predictor and the correction by weekly km); touching a method
explains where it comes from; «¿Te dan los km?» with its bars (52 de 68, 3 de 4) and the HR at that pace in the long
runs, each linked to its session. Behobia: by Riegel only, with the warning of its hills. Without a mark in 12 weeks
and without Garmin: nothing invented. Uses the `conftest.py` of unit 010 (its server; its own desktop context). Every
value is invented (C-569, C-571).
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity, RacePrediction  # noqa: E402
from tridata.nutricion import DESDE_SIEMPRE  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py
RELOJ_DEL_MOVIL = datetime(2026, 10, 21, 10, 0, 0)
ZONAS = [[55, 124], [125, 145], [146, 155], [156, 168], [169, 180]]
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
MEDIA_M = 21097.5
MEDIA_S = 5525  # 1:32:05
RITMO = 283  # 4:43 /km
MEDIA_DIA = HOY - timedelta(weeks=5)


def _guardar(store, ident, dia, segundos, pulso=None, velocidad=None, *, metros=None, nombre="Garmin") -> None:
    detalle = None
    if velocidad is not None:
        v = [velocidad(i) for i in range(segundos)]
        distancia, d = [], 0.0
        for x in v:
            distancia.append(round(d, 3))
            d += x
        metros = d
        detalle = {"t": [float(i) for i in range(segundos)], "distancia": distancia,
                   "pulso": [pulso(i) for i in range(segundos)], "velocidad": v,
                   "altura": [None] * segundos, "potencia": [None] * segundos}
    store.save_activities([Activity(activity_id=ident, activity_date=dia, activity_type="running", name=nombre,
                                    duration_seconds=segundos, distance_meters=metros, avg_hr=140,
                                    start_time_local=f"{dia.isoformat()} 08:00:00")])
    if detalle is not None:
        store.guardar_detalle(ident, detalle)


def _sembrar(servidor) -> None:
    """C-569: Garmin 3:18, the best half 1:32:05 five weeks ago, 52 km a week for 6 months, 3 long runs of 28 km at
    4:43 /km in the last 8 weeks."""
    store = servidor.store
    servidor.ajustes.cambiar(PULSO, desde=DESDE_SIEMPRE)
    store.save_race_predictions(RacePrediction(prediction_date=HOY - timedelta(days=3), time_5k_seconds=1260,
                                               time_10k_seconds=2640, time_half_marathon_seconds=5640,
                                               time_marathon_seconds=11880))
    _guardar(store, "media", MEDIA_DIA, MEDIA_S + 1, lambda i: 168.0, lambda i: MEDIA_M / MEDIA_S,
             nombre="Media de Valencia")
    v = 1000 / RITMO
    largo = round(28000 / v) + 1
    for k, dias in enumerate((10, 24, 38)):
        _guardar(store, f"larga{k}", HOY - timedelta(days=dias), largo, lambda i: 145 + 12 * i / largo, lambda i: v,
                 nombre="Tirada larga")
    resto = (52 * 26 * 1000 - MEDIA_M - 3 * largo * v) / 52
    for k in range(26):
        for j in range(2):
            _guardar(store, f"rodaje{k}-{j}", HOY - timedelta(days=7 * k + 2 + 3 * j), round(resto * 0.36),
                     metros=resto)


@pytest.fixture
def escritorio(navegador):
    """`escritorio(servidor, ruta)` -> a page of a computer at 1440 × 900 (mouse, es-ES)."""
    contextos, errores = [], []

    def _abrir(servidor, ruta: str = "/escritorio/prediccion"):
        contexto = navegador.new_context(viewport={"width": 1440, "height": 900}, locale="es-ES",
                                         timezone_id="Europe/Madrid", service_workers="block")
        contextos.append(contexto)
        pagina = contexto.new_page()
        pagina.on("pageerror", lambda e: errores.append(str(e)))
        pagina.clock.install(time=RELOJ_DEL_MOVIL)
        pagina.goto(servidor.url + ruta)
        return pagina

    yield _abrir
    for c in contextos:
        c.close()
    assert errores == [], f"JavaScript errors on the page: {errores}"


def test_prediccion_en_el_ordenador(servidor, escritorio, capturar):  # R1-R3 · E2E-32 · C-569
    _sembrar(servidor)
    p = escritorio(servidor, "/escritorio")

    # the menu opens Predicción, on the marathon
    p.locator("nav.menu").get_by_text("Predicción", exact=True).click()
    expect(p).to_have_url(re.compile(r"/escritorio/prediccion$"))
    expect(p.locator('nav.menu a[aria-current="page"]')).to_have_text("Predicción")
    expect(p.locator("#prediccion h1")).to_have_text("Predicción de carrera")
    expect(p.locator("#pantalla-sesiones")).to_be_hidden()
    expect(p.locator('#prediccion [data-distancia="maraton"]')).to_have_class(re.compile("elegida"))

    # R1 · C-569: the range, the most likely and the three methods on the timeline
    h = p.locator("#p-horquilla")
    expect(h.locator("h2")).to_have_text("Maratón: entre 3:12 y 3:27")
    expect(h.locator(".p-probable")).to_have_text("3:19 · 4:43 /km")
    metodos = h.locator("svg .metodo")
    expect(metodos).to_have_count(3)
    expect(h.locator('svg .metodo[data-metodo="riegel"]')).to_contain_text("3:12")
    expect(h.locator('svg .metodo[data-metodo="garmin"]')).to_contain_text("3:18")
    expect(h.locator('svg .metodo[data-metodo="km"]')).to_contain_text("3:27")
    expect(h.locator("svg .banda-horquilla")).to_have_count(1)
    expect(h.locator(".p-nota")).to_contain_text("Siempre una horquilla")

    # R2: the km and the HR at that pace
    km = p.locator("#p-km")
    expect(km.locator("h2")).to_have_text("¿Te dan los km para esa marca?")
    expect(km.locator(".p-barra")).to_have_count(2)
    expect(km.locator(".p-barra").nth(0)).to_contain_text("52 de 68")
    expect(km.locator(".p-barra").nth(1)).to_contain_text("3 de 4")
    expect(km.locator(".p-runalyze")).to_contain_text("Runalyze")
    pulso = p.locator("#p-pulso")
    expect(pulso.locator("h2")).to_have_text("Y tu pulso a ese ritmo")
    expect(pulso.locator(".p-frase")).to_contain_text("4:43 /km")
    expect(pulso.locator(".p-frase")).to_contain_text("ppm")
    expect(pulso.locator("a.p-sesion")).to_have_count(3)
    expect(pulso.locator("a.p-sesion").first).to_have_attribute("href", re.compile(r"/escritorio\?sesion=larga"))
    p.wait_for_timeout(300)
    capturar(p, "prediccion-1440-maraton", completa=True)

    # R3: touching a method explains where it comes from
    h.locator('svg .metodo[data-metodo="riegel"]').click()
    explica = h.locator(".p-explica")
    expect(explica).to_be_visible()
    expect(explica).to_contain_text("1:32:05")
    expect(explica).to_contain_text("1,06")
    expect(explica.locator("a")).to_have_attribute("href", re.compile(r"/escritorio\?sesion=media"))
    capturar(p, "prediccion-1440-explica-riegel")
    h.locator('svg .metodo[data-metodo="km"]').click()
    expect(explica).to_contain_text("2/3")
    expect(explica).to_contain_text("Runalyze")

    # R3 · Behobia: Riegel only, with its hills
    p.locator('#prediccion [data-distancia="behobia"]').click()
    expect(h.locator("h2")).to_have_text(re.compile(r"^Behobia: entre \d:\d{2} y \d:\d{2}$"))
    expect(h.locator("svg .metodo")).to_have_count(1)
    expect(h.locator('svg .metodo[data-metodo="garmin"]')).to_have_count(0)
    expect(h.locator(".p-aviso")).to_contain_text("tiene cuestas: orientativo")
    capturar(p, "prediccion-1440-behobia", completa=True)


def test_prediccion_sin_marca_ni_garmin(servidor, escritorio, capturar):  # R4 · C-571
    p = escritorio(servidor)
    h = p.locator("#p-horquilla")
    expect(h.locator(".p-aviso")).to_be_visible()
    expect(h.locator("svg .metodo")).to_have_count(0)
    expect(h.locator("h2")).not_to_contain_text("entre")
    p.locator('#prediccion [data-distancia="behobia"]').click()
    expect(h.locator(".p-aviso")).to_contain_text("No hay de qué partir")
    expect(h.locator("svg .metodo")).to_have_count(0)
    capturar(p, "prediccion-1440-sin-marca")
