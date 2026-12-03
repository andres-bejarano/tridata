"""Unit 140 in a real Chromium at 1440 × 900 and 800 × 900 (REC-75 of `ver-fitness`, E2E-30): `/escritorio` opens
TriData on the computer — the fixed side menu, the sessions of 3 months with their drift in colour, a session in three
strips that move together (HR over its zones, pace, height), the mouse reading every strip at once, dragging a stretch
with its efficiency and drift, double click back to the whole, the wheel zooming, the Km axis, the laps of the watch,
of 1 km and of 5 km, the blocks of the plan, and the edge cases (no series, treadmill). Uses the `conftest.py` of unit
010 (its server; its own desktop context). Every value is invented (C-560, C-561, C-562, C-563, C-564, C-572).
"""
from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity, ActivityLap  # noqa: E402
from tridata.nutricion import DESDE_SIEMPRE  # noqa: E402
from tridata.plan import Planes  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py
RELOJ_DEL_MOVIL = datetime(2026, 10, 21, 10, 0, 0)
ZONAS = [[55, 120], [121, 140], [141, 155], [156, 168], [169, 180]]
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
BLOQUES = ["15' calentar", "2x5' a 4:05 (2' rec)", "15' soltar"]
RITMO_405 = round(1000 / 245, 3)
SUAVE = round(1000 / 330, 3)
TIRADA = HOY - timedelta(days=3)  # Sunday 18 October
UMBRAL = HOY - timedelta(days=7)
LARGO = 6120  # 1:42


def _guardar(store, ident, dia, tipo, segundos, pulso, velocidad, altura=None, *, con_gps=True) -> None:
    v = [velocidad(i) for i in range(segundos)]
    distancia, d = [], 0.0
    for x in v:
        distancia.append(round(d, 1))
        d += x or 0.0
    store.save_activities([Activity(activity_id=ident, activity_date=dia, activity_type=tipo, name="Garmin",
                                    duration_seconds=segundos, distance_meters=round(d) if con_gps else None,
                                    avg_hr=142, start_time_local=f"{dia.isoformat()} 08:00:00")])
    store.guardar_detalle(ident, {"t": [float(i) for i in range(segundos)],
                                  "distancia": distancia if con_gps else [None] * segundos,
                                  "pulso": [pulso(i) for i in range(segundos)],
                                  "velocidad": v if con_gps else [None] * segundos,
                                  "altura": [altura(i) for i in range(segundos)] if altura else [None] * segundos,
                                  "potencia": [None] * segundos})


def _pulso_umbral(i: int) -> float:
    tramos = ((900, 130), (960, 150), (1200, 162), (1260, 150), (1320, 135), (1620, 162), (1800, 150), (2520, 130))
    return float(next(p for fin, p in tramos if i < fin))


def _sembrar(servidor) -> None:
    store = servidor.store
    servidor.ajustes.cambiar(PULSO, desde=DESDE_SIEMPRE)
    # the long run: 3 m/s (5:33 /km), the HR climbing from 135 to 155 (a drift of about 6 %, orange), hills
    _guardar(store, "tirada", TIRADA, "running", LARGO, lambda i: 135 + 20 * i / LARGO, lambda i: 3.0,
             lambda i: 30 + 15 * math.sin(i / 600))
    store.save_activity_weather("tirada", {"temp_c": 11.2, "condition": "despejado"})
    _guardar(store, "umbral", UMBRAL, "running", 2520, _pulso_umbral,
             lambda i: RITMO_405 if 900 <= i < 1200 or 1320 <= i < 1620 else SUAVE)
    _guardar(store, "cinta", HOY - timedelta(days=2), "treadmill_running", 1800, lambda i: 140.0, lambda i: None,
             con_gps=False)
    store.save_activities([Activity(activity_id="sinserie", activity_date=HOY - timedelta(days=1),
                                    activity_type="running", name="Garmin", duration_seconds=1800,
                                    distance_meters=5400, avg_hr=138,
                                    start_time_local=f"{(HOY - timedelta(days=1)).isoformat()} 08:00:00")])
    store.save_activity_laps([ActivityLap("sinserie", 1, distance_meters=5400, duration_seconds=1800, avg_hr=138)])
    Planes(servidor.db).crear({
        "nombre": "Plan de prueba", "apartados": [{"titulo": "Sesiones", "parte": "sesiones_clave"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón de prueba", "fecha": "2026-12-06", "objetivo": "",
                      "estado": "", "principal": True}],
        "sesiones": [{"apartado": 0, "fecha": UMBRAL.isoformat(), "titulo": "Umbral 2×5′", "bloques": BLOQUES,
                      "clave": False}]}, datetime(2026, 10, 1, 9, 0))


@pytest.fixture
def escritorio(navegador):
    """`escritorio(servidor, ancho=1440, oscuro=False)` -> a page of a computer at /escritorio (mouse, es-ES)."""
    contextos, errores = [], []

    def _abrir(servidor, ancho: int = 1440, *, oscuro: bool = False):
        contexto = navegador.new_context(viewport={"width": ancho, "height": 900}, locale="es-ES",
                                         timezone_id="Europe/Madrid", color_scheme="dark" if oscuro else "light",
                                         service_workers="block")
        contextos.append(contexto)
        pagina = contexto.new_page()
        pagina.on("pageerror", lambda e: errores.append(str(e)))
        pagina.clock.install(time=RELOJ_DEL_MOVIL)
        pagina.goto(servidor.url + "/escritorio")
        return pagina

    yield _abrir
    for c in contextos:
        c.close()
    assert errores == [], f"JavaScript errors on the page: {errores}"


def _x(p, segundo: float) -> tuple[float, float]:
    """The point of the screen of `segundo` on the axis (the svg says where its axis starts and ends, and which
    window it shows), at the height of the HR strip."""
    svg = p.locator("#grafica svg.franjas")
    caja = svg.bounding_box()
    x0, x1, desde, hasta, ancho = (float(svg.get_attribute(a))
                                   for a in ("data-x0", "data-x1", "data-desde", "data-hasta", "width"))
    escala = caja["width"] / ancho
    return caja["x"] + (x0 + (segundo - desde) / (hasta - desde) * (x1 - x0)) * escala, caja["y"] + 60 * escala


def _arrastrar(p, desde: float, hasta: float) -> None:
    x0, y = _x(p, desde)
    x1, _ = _x(p, hasta)
    p.mouse.move(x0, y)
    p.mouse.down()
    p.mouse.move((x0 + x1) / 2, y, steps=4)
    p.mouse.move(x1, y, steps=4)
    p.mouse.up()


def _sin_scroll(p, ancho: int) -> None:
    real = p.evaluate("document.documentElement.scrollWidth")
    assert real <= ancho, f"horizontal scroll ({real}px)"


def test_sesiones_en_el_ordenador(servidor, escritorio, capturar):  # R1-R6 · E2E-30 · C-560..C-564, C-572
    _sembrar(servidor)
    p = escritorio(servidor)

    # R1 · C-572: the side menu, Sesiones chosen, the warning of the HR and the way back to the app
    menu = p.locator("nav.menu")
    for texto in ("Hoy", "Nutrición", "Entreno", "Sesiones", "Tendencias", "Tu forma", "Plan", "Predicción",
                  "Ajustes"):
        expect(menu.get_by_text(texto, exact=True)).to_be_visible()
    expect(menu.locator('a[aria-current="page"]')).to_have_text("Sesiones")
    expect(menu.get_by_text("Nutrición", exact=True)).to_have_attribute("href", "/escritorio/nutricion")
    expect(menu.get_by_text("Ajustes", exact=True)).to_have_attribute("href", "/ajustes")
    expect(p.locator(".aviso-pulso")).to_have_text("Pulso de muñeca · tus zonas de Ajustes")
    expect(p.locator("a.abrir-app")).to_have_attribute("href", "/")

    # R2 · C-560: 3 months of runs, newest first, the pool out, the drift in colour or «—»
    filas = p.locator("#lista-sesiones .sesion-fila")
    expect(filas).to_have_count(4)
    assert [filas.nth(i).get_attribute("data-id") for i in range(4)] == ["sinserie", "cinta", "tirada", "umbral"]
    tirada = p.locator('#lista-sesiones .sesion-fila[data-id="tirada"]')
    expect(tirada.locator(".chip-deriva")).to_have_text(re.compile(r"^\d+,\d %$"))
    expect(tirada.locator(".chip-deriva")).to_have_class(re.compile("deriva-naranja"))
    expect(tirada).to_contain_text("dom 18 oct · 18,4 km · 1:42 · 11 °C")
    expect(p.locator('.sesion-fila[data-id="umbral"] .chip-deriva')).to_have_text("—")
    expect(p.locator('.sesion-fila[data-id="umbral"] .chip-deriva')).to_have_class(re.compile("deriva-gris"))
    p.locator("#solo-deriva").check()
    expect(filas).to_have_count(1)
    p.locator("#solo-deriva").uncheck()
    expect(filas).to_have_count(4)

    # R6: the first opens on entering — this one has no series: it says so, with its figures and its lap
    sesion = p.locator("#sesion")
    expect(sesion.locator(".aviso-serie")).to_have_text("Sin pulso segundo a segundo de Garmin para esta sesión")
    expect(sesion.locator(".cifras")).to_contain_text("30:00")
    expect(p.locator("#vueltas tbody tr")).to_have_count(1)

    # R3 · C-561: the long run in three strips over the bands of its zones
    tirada.click()
    expect(sesion.locator("h2.nombre-sesion")).to_have_text("Tirada larga")
    expect(sesion.locator(".meta-sesion")).to_contain_text("Domingo 18 de octubre · Correr · 11 °C")
    cifras = sesion.locator(".cifras")
    for texto in ("1:42:00", "18,4 km", "142 ppm", "5:33 /km", "Deriva del pulso"):
        expect(cifras).to_contain_text(texto)
    svg = p.locator("#grafica svg.franjas")
    expect(svg.locator("g.franja")).to_have_count(3)
    expect(svg.locator("rect.banda-zona")).to_have_count(5)
    p.mouse.move(*_x(p, 3840))
    etiqueta = p.locator("#grafica .etiqueta-punto")
    expect(etiqueta).to_be_visible()
    for texto in ("1:04:00", "km 11,5", "ppm", "Z3", "5:33 /km", " m"):
        expect(etiqueta).to_contain_text(texto)
    expect(svg.locator("line.cursor")).to_be_visible()
    capturar(p, "escritorio-1440-sesion")

    # R4 · C-562 (criterio portante): drag 0:30 → 1:30, the stretch with its efficiency and drift
    _arrastrar(p, 1800, 5400)
    tramo = p.locator("#tramo")
    expect(tramo.locator("h3")).to_have_text("Tramo elegido · 0:30 a 1:30")
    for texto in ("60:00", "10,8 km", "Eficiencia", "Deriva del tramo", "1.ª mitad", "2.ª mitad"):
        expect(tramo).to_contain_text(texto)
    expect(tramo.locator(".tramo-deriva")).to_have_text(re.compile(r"^\d+,\d %$"))
    expect(svg.locator("rect.tramo")).to_have_count(1)
    capturar(p, "escritorio-1440-tramo")
    p.mouse.dblclick(*_x(p, 3000))
    expect(svg.locator("rect.tramo")).to_have_count(0)
    expect(tramo.locator(".tramo-vacio")).to_be_visible()

    # C-563: a stretch of 12 minutes, figures without drift
    _arrastrar(p, 1800, 2520)
    expect(tramo).to_contain_text("hace falta un tramo de 20 minutos")
    expect(tramo).to_contain_text("Eficiencia")
    p.mouse.dblclick(*_x(p, 3000))

    # R4: the wheel zooms over the mouse; double click shows the whole session again
    x, y = _x(p, 3000)
    p.mouse.move(x, y)
    p.mouse.wheel(0, -400)
    expect(svg).not_to_have_attribute("data-hasta", str(LARGO))
    assert float(svg.get_attribute("data-desde")) > 0
    p.mouse.dblclick(x, y)
    expect(svg).to_have_attribute("data-desde", "0")
    expect(svg).to_have_attribute("data-hasta", str(LARGO))

    # R3: a strip hides with its box; the Km axis
    sesion.locator('.franjas-elegir input[data-franja="altura"]').uncheck()
    expect(svg.locator("g.franja")).to_have_count(2)
    sesion.locator('.franjas-elegir input[data-franja="altura"]').check()
    sesion.locator('.eje button[data-eje="km"]').click()
    expect(p.locator("#grafica svg.franjas")).to_have_attribute("data-eje", "km")
    expect(p.locator("#grafica svg.franjas text.titulo-eje-x")).to_have_text("km")

    # R5: the laps of 1 km and of 5 km, computed with the series
    vueltas = p.locator("#vueltas")
    vueltas.locator('button[data-vueltas="km1"]').click()
    expect(vueltas.locator("tbody tr")).to_have_count(19)
    vueltas.locator('button[data-vueltas="km5"]').click()
    expect(vueltas.locator("tbody tr")).to_have_count(4)
    expect(vueltas.locator("tbody tr").first).to_contain_text("0-5")

    # R5 · C-564: a session of the plan with its blocks and the fidelity
    p.locator('.sesion-fila[data-id="umbral"]').click()
    expect(sesion.locator("h2.nombre-sesion")).to_have_text("Umbral 2×5′")
    expect(sesion.locator(".meta-sesion")).to_contain_text("del plan")
    expect(p.locator("#bloques li")).to_have_count(5)
    expect(p.locator("#bloques .fidelidad")).to_contain_text("90 %")

    # R6: a treadmill run, no km axis and no height strip
    p.locator('.sesion-fila[data-id="cinta"]').click()
    expect(sesion.locator("h2.nombre-sesion")).not_to_have_text("Umbral 2×5′")
    expect(sesion.locator('.eje button[data-eje="km"]')).to_be_disabled()
    expect(p.locator("#grafica svg.franjas")).to_have_attribute("data-eje", "tiempo")
    expect(p.locator('#grafica g.franja[data-franja="altura"]')).to_have_count(0)

    # R1: the rest of the menu opens the app's screen
    _sin_scroll(p, 1440)
    p.locator("nav.menu").get_by_text("Nutrición", exact=True).click()
    p.wait_for_url(re.compile(r"/escritorio/nutricion$"))


def test_escritorio_estrecho_y_oscuro(servidor, escritorio, capturar):  # R1: under 900 px stacked, no side scroll
    _sembrar(servidor)
    p = escritorio(servidor, 800)
    expect(p.locator("#lista-sesiones .sesion-fila")).to_have_count(4)
    p.locator('.sesion-fila[data-id="tirada"]').click()
    expect(p.locator("#grafica svg.franjas g.franja")).to_have_count(3)
    lista, sesion = (p.locator(s).bounding_box() for s in ("#lista-sesiones", "#sesion"))
    assert sesion["y"] >= lista["y"] + lista["height"] - 1  # stacked: the session under the list
    _sin_scroll(p, 800)
    capturar(p, "escritorio-800", completa=True)

    o = escritorio(servidor, 1440, oscuro=True)
    o.locator('.sesion-fila[data-id="tirada"]').click()
    expect(o.locator("#grafica svg.franjas g.franja")).to_have_count(3)
    fondo = o.evaluate("getComputedStyle(document.body).backgroundColor")
    assert fondo not in ("rgb(255, 255, 255)", "rgb(238, 241, 246)"), fondo
    capturar(o, "escritorio-1440-oscuro")
