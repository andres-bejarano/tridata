"""Unit 142 in a real Chromium at 1440 × 900 (REC-76 of `ver-fitness`, E2E-31): «Tendencias» on the computer — the menu
opens it, four charts of 6 months against a year ago (the efficiency of the easy runs with its change, the pace at half
of the Z2 from its first week to its last, the drift of each session over the temperature and the best paces sustained
in two lines, or the HRs at a click), the period and the comparison change all of them, and touching an orange point
opens that session in Sesiones. Without zones the pace at a fixed HR asks for them. Uses the `conftest.py` of unit 010
(its server; its own desktop context). Every value is invented (C-565, C-566, C-567, C-568, C-573).
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity  # noqa: E402
from tridata.nutricion import DESDE_SIEMPRE  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py
RELOJ_DEL_MOVIL = datetime(2026, 10, 21, 10, 0, 0)
ZONAS = [[55, 124], [125, 145], [146, 155], [156, 168], [169, 180]]  # Z2 from 125 to 145: its half, 135
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
TIRADA = date(2026, 10, 9)


def _guardar(store, ident, dia, segundos, pulso, velocidad, temperatura=None) -> None:
    v = [velocidad(i) for i in range(segundos)]
    distancia, d = [], 0.0
    for x in v:
        distancia.append(round(d, 1))
        d += x
    store.save_activities([Activity(activity_id=ident, activity_date=dia, activity_type="running", name="Garmin",
                                    duration_seconds=segundos, distance_meters=round(d), avg_hr=140,
                                    start_time_local=f"{dia.isoformat()} 08:00:00")])
    if temperatura is not None:
        store.save_activity_weather(ident, {"temp_c": temperatura, "condition": "despejado"})
    store.guardar_detalle(ident, {"t": [float(i) for i in range(segundos)], "distancia": distancia,
                                  "pulso": [pulso(i) for i in range(segundos)], "velocidad": v,
                                  "altura": [None] * segundos, "potencia": [None] * segundos})


def _sembrar(servidor, *, zonas: bool = True) -> None:
    store = servidor.store
    if zonas:
        servidor.ajustes.cambiar(PULSO, desde=DESDE_SIEMPRE)
    # an easy run every week at 135 ppm, from 6:12 to 5:46 /km (the first on Tuesday 28 April, the last 20 October)
    primero = date(2026, 4, 28)
    for k in range(26):
        ritmo = 372 - k * 26 / 25
        _guardar(store, f"suave{k}", primero + timedelta(days=7 * k), 2400, lambda i: 135.0,
                 lambda i, r=ritmo: 1000 / r, temperatura=round(12 + 10 * (k % 5) / 4))
    # the long run of 9 October at 24 °C, the HR climbing → orange drift
    _guardar(store, "tirada", TIRADA, 6120, lambda i: 135 + 23 * i / 6120, lambda i: 2.8, temperatura=24)
    # a year ago: one 40′ run at 4:10
    _guardar(store, "hace-un-ano", date(2025, 10, 1), 2400, lambda i: 160.0, lambda i: 4.0)


@pytest.fixture
def escritorio(navegador):
    """`escritorio(servidor, ruta)` -> a page of a computer at 1440 × 900 (mouse, es-ES)."""
    contextos, errores = [], []

    def _abrir(servidor, ruta: str = "/escritorio/tendencias"):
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


def test_tendencias_en_el_ordenador(servidor, escritorio, capturar):  # R1-R5 · E2E-31 · C-565..C-568, C-573
    _sembrar(servidor)
    p = escritorio(servidor, "/escritorio")

    # the menu opens Tendencias
    p.locator("nav.menu").get_by_text("Tendencias", exact=True).click()
    expect(p).to_have_url(re.compile(r"/escritorio/tendencias$"))
    expect(p.locator('nav.menu a[aria-current="page"]')).to_have_text("Tendencias")
    expect(p.locator("#tendencias h1")).to_have_text("Tendencias")
    expect(p.locator("#pantalla-sesiones")).to_be_hidden()

    # R1: Correr, 6 months, against a year ago
    expect(p.locator('#tendencias [data-deporte="correr"]')).to_have_class(re.compile("elegida"))
    expect(p.locator("#t-meses")).to_have_value("6")
    expect(p.locator("#t-comparar")).to_have_value("anio")

    # R2 · C-565: one point per easy run, the mean of 4 weeks and the change in %
    ef = p.locator("#t-eficiencia")
    expect(ef.locator("h2")).to_have_text("¿Corro más rápido con el mismo pulso?")
    expect(ef.locator(".cambio")).to_have_text(re.compile(r"^\+\d+,\d % en 6 meses$"))
    expect(ef.locator("svg .punto-ef")).to_have_count(26)
    expect(ef.locator("svg .linea-media")).to_have_count(1)

    # R3 · C-566: the pace at 135 ppm, from 6:12 to 5:46
    fijo = p.locator("#t-fijo")
    expect(fijo.locator("h2")).to_have_text("Ritmo a 135 ppm (mitad de tu Z2)")
    expect(fijo.locator(".cambio")).to_have_text("6:12 → 5:46 /km")
    assert fijo.locator("svg .barra-fijo").count() >= 25
    expect(fijo.locator(".explica")).to_contain_text("135 ± 3 ppm")

    # R4: the drift of each session over the temperature of its day
    deriva = p.locator("#t-deriva")
    expect(deriva.locator("h2")).to_have_text("¿Se me va el pulso de madre en las largas?")
    expect(deriva.locator("svg .barra-temperatura")).to_have_count(27)
    expect(deriva.locator("svg .punto-deriva.deriva-naranja")).to_have_count(1)
    expect(deriva.locator("svg .punto-deriva.deriva-verde")).to_have_count(26)

    # R5 · C-568: the best paces in two lines, a year ago in grey; the HR at a click
    mejores = p.locator("#t-mejores")
    expect(mejores.locator("h2")).to_have_text("Tus mejores ritmos y pulsos sostenidos")
    expect(mejores.locator(".leyenda-t")).to_contain_text("Últimos 6 meses")
    expect(mejores.locator(".leyenda-t")).to_contain_text("Hace un año")
    expect(mejores.locator("svg .linea-ahora")).to_have_count(1)
    expect(mejores.locator("svg .linea-antes")).to_have_count(1)
    expect(mejores.locator(".a-20")).to_contain_text("4:10 /km")
    p.wait_for_timeout(300)
    capturar(p, "tendencias-1440", completa=True)
    mejores.get_by_role("button", name="Pulso").click()
    expect(mejores.locator("svg .eje-y").first).to_contain_text(re.compile(r"^\d{3}$"))
    expect(mejores.locator(".a-20")).to_contain_text("ppm")
    capturar(p, "tendencias-1440-pulso", completa=True)

    # R1 · C-573: 1 year and the period before: everything changes together
    with p.expect_response(lambda r: "meses=12" in r.url and "comparar=anterior" in r.url):
        p.locator("#t-meses").select_option("12")
        p.locator("#t-comparar").select_option("anterior")
    expect(ef.locator(".cambio")).to_have_text(re.compile(r" en 1 año$"))
    expect(mejores.locator(".leyenda-t")).to_contain_text("Periodo anterior")
    expect(mejores.locator(".leyenda-t")).to_contain_text("Último año")

    # R4 · C-567: touching the orange point opens that session in Sesiones
    p.locator("#t-meses").select_option("6")
    naranja = deriva.locator("svg .punto-deriva.deriva-naranja")
    expect(naranja).to_have_count(1)
    naranja.click()
    expect(p).to_have_url(re.compile(r"/escritorio\?sesion=tirada"))
    expect(p.locator("#pantalla-sesiones")).to_be_visible()
    expect(p.locator('.sesion-fila[data-id="tirada"]')).to_have_class(re.compile("elegida"))
    expect(p.locator(".meta-sesion")).to_contain_text("9 de octubre")
    capturar(p, "tendencias-1440-abre-sesion")


def test_tendencias_sin_zonas_y_sin_sesiones(servidor, escritorio, capturar):  # R6
    p = escritorio(servidor)
    for tarjeta in ("#t-eficiencia", "#t-fijo", "#t-deriva", "#t-mejores"):
        expect(p.locator(f"{tarjeta} .aviso-t")).to_be_visible()
        expect(p.locator(f"{tarjeta} svg")).to_have_count(0)
    expect(p.locator("#t-deriva .aviso-t")).to_have_text("Sin sesiones para esto en el periodo.")
    capturar(p, "tendencias-1440-vacia")

    _sembrar(servidor, zonas=False)
    p.reload()
    expect(p.locator("#t-fijo .aviso-t")).to_contain_text("pon tus zonas en Ajustes")
    expect(p.locator("#t-fijo h2")).to_have_text("Ritmo a pulso fijo (mitad de tu Z2)")
    expect(p.locator("#t-deriva svg .punto-deriva")).to_have_count(27)
    expect(p.locator("#t-mejores svg .linea-ahora")).to_have_count(1)
    capturar(p, "tendencias-1440-sin-zonas", completa=True)
