"""Unit 141 in a real Chromium at 1440 × 900 (REC-75 of `ver-fitness`, E2E-30 widened): the series with zoom on the
computer — over the strips a small view of the whole session with a blue window; dragging it moves the zoom, pulling
its edges narrows it and, at 20 minutes or less, the strips show 1 point per second (the pace in steps); the buttons
go from rep to rep and «⟲ Toda» opens it whole; what the plan asked in dotted boxes; the table of repetitions with its
colours and «Baja en 1′», the rows the window covers highlighted, a row taking the window to it; the short reading
under it; a session without repetitions keeps the window and has no buttons or table. Uses the `conftest.py` of unit
010. Every value is invented (C-574, C-575).
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity  # noqa: E402
from tridata.nutricion import DESDE_SIEMPRE  # noqa: E402
from tridata.plan import Planes  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py
RELOJ_DEL_MOVIL = datetime(2026, 10, 21, 10, 0, 0)
ZONAS = [[55, 120], [121, 140], [141, 155], [156, 168], [169, 180]]
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
SUAVE = round(1000 / 330, 3)
CALENTAR, REP, REC = 600, 240, 120
LLEGA = [36, 32, 28, 22, 17, 13]
BAJA = [27, 26, 29, 29, 28, 30]
RITMOS = [245, 245, 245, 245, 245, 260]
TOTAL = CALENTAR + 6 * REP + 5 * REC + 600
SERIES = HOY - timedelta(days=1)


def _inicio(k: int) -> int:
    return CALENTAR + k * (REP + REC)


def _pulso(i: int) -> float:
    for k in range(6):
        a = _inicio(k)
        if a <= i < a + REP:
            s = i - a
            return 135 + 21 * s / LLEGA[k] if s < LLEGA[k] else 156.0 if s == LLEGA[k] else 161.0 + k
        if a + REP <= i < a + REP + (REC if k < 5 else 600):
            return 161.0 + k - BAJA[k] * min(i - a - REP + 1, 60) / 60
    return 130.0


def _velocidad(i: int) -> float:
    for k in range(6):
        if _inicio(k) <= i < _inicio(k) + REP:
            return round(1000 / RITMOS[k], 3)
    return SUAVE


def _guardar(store, ident, dia, segundos, pulso, velocidad) -> None:
    v = [velocidad(i) for i in range(segundos)]
    distancia, d = [], 0.0
    for x in v:
        distancia.append(round(d, 1))
        d += x
    store.save_activities([Activity(activity_id=ident, activity_date=dia, activity_type="running", name="Garmin",
                                    duration_seconds=segundos, distance_meters=round(d), avg_hr=150,
                                    start_time_local=f"{dia.isoformat()} 08:00:00")])
    store.guardar_detalle(ident, {"t": [float(i) for i in range(segundos)], "distancia": distancia,
                                  "pulso": [pulso(i) for i in range(segundos)], "velocidad": v,
                                  "altura": [None] * segundos, "potencia": [None] * segundos})


def _sembrar(servidor) -> None:
    servidor.ajustes.cambiar(PULSO, desde=DESDE_SIEMPRE)
    # 4 h at 3 m/s, so the whole is reduced (more than 2.000 points) and only the zoom gives 1 point per second
    _guardar(servidor.store, "rodaje", HOY - timedelta(days=3), 4 * 3600, lambda i: 140.0, lambda i: 3.0)
    _guardar(servidor.store, "series", SERIES, TOTAL, _pulso, _velocidad)
    Planes(servidor.db).crear({
        "nombre": "Plan de prueba", "apartados": [{"titulo": "Sesiones", "parte": "sesiones_clave"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón de prueba", "fecha": "2026-12-06", "objetivo": "",
                      "estado": "", "principal": True}],
        "sesiones": [{"apartado": 0, "fecha": SERIES.isoformat(), "titulo": "Series 6×4′",
                      "bloques": ["10' calentar", "6x4' a 4:05 (2' rec)", "10' soltar"], "clave": False}]},
        datetime(2026, 10, 1, 9, 0))


@pytest.fixture
def escritorio(navegador):
    contextos, errores = [], []

    def _abrir(servidor, *, oscuro: bool = False):
        contexto = navegador.new_context(viewport={"width": 1440, "height": 900}, locale="es-ES",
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


def _x_vista(p, segundo: float) -> tuple[float, float]:
    """The point of the screen of `segundo` on the small view (its svg says where its axis starts and ends)."""
    svg = p.locator("#vista svg.vista-general")
    caja = svg.bounding_box()
    x0, x1, fin, ancho, alto = (float(svg.get_attribute(a))
                                for a in ("data-x0", "data-x1", "data-fin", "width", "height"))
    escala = caja["width"] / ancho
    return caja["x"] + (x0 + segundo / fin * (x1 - x0)) * escala, caja["y"] + alto / 2 * escala


def _ventana(p) -> tuple[float, float]:
    v = p.locator("#vista rect.ventana")
    return float(v.get_attribute("data-desde")), float(v.get_attribute("data-hasta"))


def _tirar(p, desde: float, hasta: float) -> None:
    x0, y = _x_vista(p, desde)
    x1, _ = _x_vista(p, hasta)
    p.mouse.move(x0, y)
    p.mouse.down()
    p.mouse.move((x0 + x1) / 2, y, steps=4)
    p.mouse.move(x1, y, steps=4)
    p.mouse.up()


def test_series_con_zoom(servidor, escritorio, capturar):  # R1-R5 · E2E-30 · C-574, C-575
    _sembrar(servidor)
    p = escritorio(servidor)
    expect(p.locator(".sesion-fila").first).to_have_attribute("data-id", "series")
    sesion = p.locator("#sesion")
    expect(sesion.locator("h2.nombre-sesion")).to_have_text("Series 6×4′")

    # R1: the small view of the whole session, its 6 reps shaded, the blue window over all of it
    vista = p.locator("#vista")
    expect(vista.locator("svg.vista-general")).to_be_visible()
    expect(vista.locator("rect.rep-sombra")).to_have_count(6)
    expect(vista.locator("rect.ventana")).to_have_attribute("data-desde", "0")
    expect(vista.locator("rect.ventana")).to_have_attribute("data-hasta", str(TOTAL))
    expect(vista.locator("path.vista-pulso")).to_have_count(1)
    expect(vista.locator("path.vista-ritmo")).to_have_count(1)
    franjas = p.locator("#grafica svg.franjas")

    # R1: pulling the right edge narrows it; pulling the left one too; the strips show only what it covers
    _tirar(p, TOTAL, _inicio(4))
    d, h = _ventana(p)
    assert d == 0 and abs(h - _inicio(4)) < 25, (d, h)
    _tirar(p, 0, _inicio(1) - 30)
    d, h = _ventana(p)
    assert abs(d - (_inicio(1) - 30)) < 25 and abs(h - _inicio(4)) < 25, (d, h)
    expect(franjas).to_have_attribute("data-desde", str(round(d)))
    expect(franjas).to_have_attribute("data-hasta", str(round(h)))
    # dragging its body moves it without changing its width
    centro = (d + h) / 2
    _tirar(p, centro, centro + 120)
    d2, h2 = _ventana(p)
    assert abs((d2 - d) - 120) < 25 and abs((h2 - d2) - (h - d)) < 2, (d, h, d2, h2)
    # 18 minutes: 1 point per second, the pace in steps, the boxes of what the plan asked
    expect(franjas).to_have_attribute("data-resolucion", "1")
    expect(p.locator("#vista .resolucion")).to_have_text("Zoom: 1 punto por segundo")
    expect(franjas.locator('g.franja[data-franja="ritmo"] rect.caja-plan')).not_to_have_count(0)
    expect(franjas.locator("text.rep-nombre").first).to_be_visible()
    expect(vista.locator(".reps-actual")).to_have_text(re.compile(r"^Reps \d a \d$"))
    capturar(p, "escritorio-141-1440-zoom")

    # R2: «⟲ Toda» opens it whole; «Rep siguiente ›» three times, to rep 3 (30 s before, 60 s after)
    vista.locator("button.toda").click()
    expect(vista.locator("rect.ventana")).to_have_attribute("data-hasta", str(TOTAL))
    expect(franjas).to_have_attribute("data-hasta", str(TOTAL))
    expect(franjas).not_to_have_attribute("data-resolucion", "1")  # the whole, reduced
    for _ in range(3):
        vista.locator("button.rep-siguiente").click()
    expect(vista.locator(".reps-actual")).to_have_text("Rep 3")
    expect(vista.locator("rect.ventana")).to_have_attribute("data-desde", str(_inicio(2) - 30))
    expect(vista.locator("rect.ventana")).to_have_attribute("data-hasta", str(_inicio(2) + REP + 60))
    expect(franjas).to_have_attribute("data-desde", str(_inicio(2) - 30))
    expect(franjas).to_have_attribute("data-resolucion", "1")
    vista.locator("button.rep-anterior").click()
    expect(vista.locator(".reps-actual")).to_have_text("Rep 2")

    # R3: the table, one row per rep, the 6th in orange, «Baja en 1′»; the rows the window covers highlighted
    tabla = p.locator("#repeticiones")
    filas = tabla.locator("tbody tr")
    expect(filas).to_have_count(6)
    expect(filas.nth(0)).to_contain_text("4:05")
    expect(filas.nth(0)).to_contain_text("−27")
    expect(filas.nth(0).locator(".ritmo-rep")).to_have_class(re.compile("dentro"))
    expect(filas.nth(5).locator(".ritmo-rep")).to_have_text("4:20")
    expect(filas.nth(5).locator(".ritmo-rep")).to_have_class(re.compile("fuera"))
    expect(filas.nth(5)).to_contain_text("166")
    expect(filas.nth(1)).to_have_class(re.compile("en-ventana"))
    expect(filas.nth(0)).not_to_have_class(re.compile("en-ventana"))
    filas.nth(4).click()
    expect(vista.locator(".reps-actual")).to_have_text("Rep 5")
    expect(filas.nth(4)).to_have_class(re.compile("en-ventana"))
    # R4: the short reading under it
    lectura = tabla.locator(".lectura-reps")
    expect(lectura).to_contain_text("rep 1: a los 36 s")
    expect(lectura).to_contain_text("rep 6: a los 13 s")
    expect(lectura).to_contain_text("4:20 /km")
    capturar(p, "escritorio-141-1440-reps")

    # R1: the wheel of the 140 moves the window the same; double click opens the whole
    vista.locator("button.toda").click()
    caja = franjas.bounding_box()
    p.mouse.move(caja["x"] + caja["width"] / 2, caja["y"] + 60)
    p.mouse.wheel(0, -400)
    expect(vista.locator("rect.ventana")).not_to_have_attribute("data-hasta", str(TOTAL))
    p.mouse.dblclick(caja["x"] + caja["width"] / 2, caja["y"] + 60)
    expect(vista.locator("rect.ventana")).to_have_attribute("data-hasta", str(TOTAL))

    # R5: a session without plan or interval laps: the window stays, no rep buttons, no table
    p.locator('.sesion-fila[data-id="rodaje"]').click()
    expect(sesion.locator("h2.nombre-sesion")).not_to_have_text("Series 6×4′")
    expect(vista.locator("svg.vista-general")).to_be_visible()
    expect(vista.locator("rect.rep-sombra")).to_have_count(0)
    expect(vista.locator("button.rep-siguiente")).to_be_hidden()
    expect(tabla).to_be_hidden()
    expect(franjas).not_to_have_attribute("data-resolucion", "1")
    _tirar(p, 4 * 3600, 3600)
    _tirar(p, 0, 3600 - 15 * 60)
    expect(franjas).to_have_attribute("data-resolucion", "1")  # 15 minutes of a 4 h run: 1 point per second


def test_series_oscuro(servidor, escritorio, capturar):  # R1: the same in dark
    _sembrar(servidor)
    o = escritorio(servidor, oscuro=True)
    expect(o.locator("#vista rect.rep-sombra")).to_have_count(6)
    o.locator("#vista button.rep-siguiente").click()
    expect(o.locator("#vista .reps-actual")).to_have_text("Rep 1")
    expect(o.locator("#repeticiones tbody tr")).to_have_count(6)
    capturar(o, "escritorio-141-1440-oscuro")
