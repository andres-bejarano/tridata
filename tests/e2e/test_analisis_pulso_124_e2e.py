"""Unit 124 in a real Chromium at 390 × 844, light and dark (REC-64 of `ver-fitness`): tapping an activity of «Tus
semanas» opens the analysis of its HR — name by content, date, sport and «del plan», its figures and the fidelity, the
curve second by second over the bands of the zones with marks on both axes and a Tiempo/Km switch; tapping or
dragging over the curve says the time (or km), HR, pace and zone of that point; the blocks of the plan's session as
dashed boxes and a list «pedido · hecho»; an activity without the series says so and keeps its laps; one without GPS
only has a time axis. Uses the `conftest.py` of unit 010. Every value is invented (C-488, C-489, C-490, C-492); the
short session is `tests/fixtures/garmin_detalle_sintetico.json` read as the sync reads Garmin.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.garmin_client import GarminClient  # noqa: E402
from tridata.models import Activity, ActivityLap  # noqa: E402
from tridata.nutricion import DESDE_SIEMPRE  # noqa: E402
from tridata.plan import Planes  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "garmin_detalle_sintetico.json"
LUNES = date(2026, 10, 12)  # last week of conftest's HOY (21/10)
MIERCOLES = LUNES + timedelta(days=2)
TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])
ZONAS = [[55, 120], [121, 140], [141, 155], [156, 168], [169, 180]]
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
BLOQUES = ["15' calentar", "2x5' a 4:05 (2' rec)", "15' soltar"]
RITMO_405 = round(1000 / 245, 3)
SUAVE = round(1000 / 330, 3)


def _pulso(i: int) -> float:
    """42′: 15′ at 130 · 5′ (1′ at 150, 4′ at 162) · 2′ (1′ at 150, 1′ at 135) · 5′ at 162 · 15′ (3′ at 150, 12′ at
    130). Calentar, recuperar and soltar ask Z1–Z2 (up to 140), the series 4:05 /km: 38 of 42 min inside (90 %)."""
    tramos = ((900, 130), (960, 150), (1200, 162), (1260, 150), (1320, 135), (1620, 162), (1800, 150), (2520, 130))
    return float(next(p for fin, p in tramos if i < fin))


def _velocidad(i: int) -> float:
    return RITMO_405 if 900 <= i < 1200 or 1320 <= i < 1620 else SUAVE


def _sembrar(servidor) -> None:
    store = servidor.store
    servidor.ajustes.cambiar(PULSO, desde=DESDE_SIEMPRE)
    v = [_velocidad(i) for i in range(2520)]
    distancia, d = [], 0.0
    for x in v:
        distancia.append(round(d, 1))
        d += x
    store.save_activities([
        Activity(activity_id="umbral", activity_date=MIERCOLES, activity_type="running", name="Garmin 1",
                 duration_seconds=2520, distance_meters=round(d), avg_hr=142,
                 start_time_local=f"{MIERCOLES.isoformat()} 08:00:00"),
        Activity(activity_id="corto", activity_date=LUNES + timedelta(days=4), activity_type="running",
                 name="Garmin 2", duration_seconds=38, distance_meters=114, avg_hr=135),
        Activity(activity_id="vieja", activity_date=LUNES + timedelta(days=5), activity_type="running",
                 name="Garmin 3", duration_seconds=1800, distance_meters=5000, avg_hr=140),
        Activity(activity_id="fuerza", activity_date=LUNES + timedelta(days=3), activity_type="strength_training",
                 name="Garmin 4", duration_seconds=1800, avg_hr=110),
    ])
    store.save_activity_laps([ActivityLap("vieja", 1, distance_meters=5000, duration_seconds=1800, avg_hr=140)])
    store.guardar_detalle("umbral", {"t": [float(i) for i in range(2520)], "distancia": distancia,
                                     "pulso": [_pulso(i) for i in range(2520)], "velocidad": v,
                                     "altura": [None] * 2520, "potencia": [None] * 2520})
    cliente = GarminClient.__new__(GarminClient)
    cliente._api = MagicMock()
    cliente._api.get_activity_details.return_value = json.loads(FIXTURE.read_text())
    store.guardar_detalle("corto", cliente.get_activity_detail("corto", 39))
    store.guardar_detalle("fuerza", {"t": [float(i) for i in range(1800)], "distancia": [None] * 1800,
                                     "pulso": [110.0] * 1800, "velocidad": [None] * 1800, "altura": [None] * 1800,
                                     "potencia": [None] * 1800})
    Planes(servidor.db).crear({
        "nombre": "Plan de prueba", "apartados": [{"titulo": "Sesiones", "parte": "sesiones_clave"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón de prueba", "fecha": "2026-12-06", "objetivo": "",
                      "estado": "", "principal": True}],
        "sesiones": [{"apartado": 0, "fecha": MIERCOLES.isoformat(), "titulo": "Umbral 2×5′", "bloques": BLOQUES,
                      "clave": False}]}, datetime(2026, 10, 1, 9, 0))


def _sin_scroll(p, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 390, f"{pantalla}: horizontal scroll ({ancho}px)"


def _abrir(p, ir_a, ident: str):
    ir_a(p, "fitness")
    p.locator(f'#fitness-grafica-semanas g.semana[data-lunes="{LUNES.isoformat()}"]').click()
    p.locator(f'#fitness-semana .actividad-semana[data-id="{ident}"]').click()
    sesion = p.locator("#fitness-sesion")
    expect(sesion.locator(".cabecera-analisis")).to_be_visible()
    return sesion


def _tocar(p, svg, segundo: float) -> None:
    """Taps the curve at `segundo` of the time axis (the svg says where its axis starts and ends)."""
    svg.scroll_into_view_if_needed()  # a full-page capture may leave it out of the viewport
    caja = svg.bounding_box()
    x0, x1, fin, ancho = (float(svg.get_attribute(a)) for a in ("data-x0", "data-x1", "data-fin", "width"))
    x = caja["x"] + (x0 + segundo / fin * (x1 - x0)) * caja["width"] / ancho
    p.mouse.click(x, caja["y"] + caja["height"] * 0.4)


@TEMAS
def test_analisis_de_una_sesion_del_plan(servidor, abrir, ir_a, capturar, oscuro):  # R1-R3 · C-488, C-489, C-490
    _sembrar(servidor)
    sufijo = "-oscuro" if oscuro else "-claro"
    p = abrir(servidor, "/#dia", oscuro=oscuro)
    sesion = _abrir(p, ir_a, "umbral")

    # C-488: name by content, date, sport, «del plan» and the figures with the fidelity
    cabecera = sesion.locator(".cabecera-analisis")
    expect(cabecera).to_contain_text("Umbral 2×5′")
    expect(cabecera).to_contain_text("miércoles 14 oct · carrera · del plan")
    cifras = sesion.locator(".cifras-analisis")
    expect(cifras).to_contain_text("42′")
    expect(cifras).to_contain_text("FC media 142")
    expect(cifras).to_contain_text("Fidelidad 90 %")

    # the curve over the five bands, marks on both axes, in time
    svg = sesion.locator(".curva-pulso svg")
    expect(svg.locator("rect.banda-zona")).to_have_count(5)
    expect(svg.locator("text.eje").first).to_be_visible()
    expect(svg.locator("text.etiqueta-x").first).to_be_visible()
    expect(svg.locator("text.titulo-eje-x")).to_have_text("minutos")

    # C-490: a dashed box per block — the HR range of Z1–Z2, or the pace for the series — and the list
    cajas = svg.locator("rect.caja-bloque")
    expect(cajas).to_have_count(5)
    expect(svg.locator("text.etiqueta-bloque", has_text="4:05")).to_have_count(2)
    borde = cajas.first.evaluate("e => getComputedStyle(e).strokeDasharray")
    assert borde not in ("none", ""), borde
    lista = sesion.locator(".bloques-plan li")
    expect(lista).to_have_count(5)
    expect(lista.nth(0)).to_contain_text("Calentar 15′")
    expect(lista.nth(0)).to_contain_text("pedido Z1–Z2 · 55–140")
    expect(lista.nth(1)).to_contain_text("pedido a 4:05 /km")
    expect(lista.nth(1)).to_contain_text("hecho 5′ a 4:05 /km")
    expect(lista.nth(1)).to_contain_text("dentro")
    expect(lista.nth(2)).to_contain_text("fuera")

    # C-489: tapping the curve at minute 17 → time, HR, pace and zone, with a vertical line
    lectura = sesion.locator(".lectura-pulso")
    _tocar(p, svg, 17 * 60)
    expect(lectura.locator('[data-campo="x"]')).to_have_text(re.compile(r"^(16:5\d|17:0\d)$"))
    expect(lectura.locator('[data-campo="pulso"]')).to_have_text("162 ppm")
    expect(lectura.locator('[data-campo="ritmo"]')).to_have_text("4:05 /km")
    expect(lectura.locator('[data-campo="zona"]')).to_have_text("Z4")
    expect(svg.locator(".cursor-pulso line")).to_be_visible()
    _sin_scroll(p, "análisis")
    sesion.scroll_into_view_if_needed()
    capturar(p, f"analisis-curva-tocada{sufijo}", completa=True)

    # dragging moves the reading
    svg.scroll_into_view_if_needed()
    caja = svg.bounding_box()
    p.mouse.move(caja["x"] + caja["width"] * 0.2, caja["y"] + caja["height"] * 0.4)
    p.mouse.down()
    p.mouse.move(caja["x"] + caja["width"] * 0.9, caja["y"] + caja["height"] * 0.4, steps=6)
    p.mouse.up()
    expect(lectura.locator('[data-campo="zona"]')).to_have_text("Z2")

    # the switch: Km → the bottom axis in kilometres, the reading in km
    sesion.get_by_role("button", name="Km").click()
    expect(sesion.get_by_role("button", name="Km")).to_have_attribute("aria-pressed", "true")
    svg = sesion.locator(".curva-pulso svg")
    expect(svg.locator("text.titulo-eje-x")).to_have_text("kilómetros")
    expect(svg.locator("text.etiqueta-x", has_text="km").first).to_be_visible()
    expect(svg.locator("rect.caja-bloque")).to_have_count(5)
    _tocar(p, svg, 0.5 * float(svg.get_attribute("data-fin")))
    expect(lectura.locator('[data-campo="x"]')).to_have_text(re.compile(r"^\d+,\d\d km$"))
    capturar(p, f"analisis-eje-km{sufijo}", completa=True)
    sesion.get_by_role("button", name="Tiempo").click()
    expect(sesion.locator(".curva-pulso svg text.titulo-eje-x")).to_have_text("minutos")


def test_curva_de_garmin_se_lee_al_tocar(servidor, abrir, ir_a):  # R2 · C-489 with Garmin's shape
    _sembrar(servidor)
    p = abrir(servidor, "/#dia")
    sesion = _abrir(p, ir_a, "corto")
    expect(sesion.locator(".cabecera-analisis")).not_to_contain_text("del plan")
    expect(sesion.locator(".cifras-analisis")).not_to_contain_text("Fidelidad")
    svg = sesion.locator(".curva-pulso svg")
    expect(svg.locator("rect.caja-bloque")).to_have_count(0)
    lectura = sesion.locator(".lectura-pulso")
    _tocar(p, svg, 0)
    expect(lectura.locator('[data-campo="x"]')).to_have_text("0:00")
    expect(lectura.locator('[data-campo="pulso"]')).to_have_text("118 ppm")
    expect(lectura.locator('[data-campo="zona"]')).to_have_text("Z1")
    expect(lectura.locator('[data-campo="ritmo"]')).to_have_text(re.compile(r"^\d:\d\d /km$"))
    _tocar(p, svg, float(svg.get_attribute("data-fin")))
    expect(lectura.locator('[data-campo="pulso"]')).to_have_text("157 ppm")
    expect(lectura.locator('[data-campo="zona"]')).to_have_text("Z4")
    sesion.get_by_role("button", name="Km").click()
    expect(sesion.locator(".curva-pulso svg text.titulo-eje-x")).to_have_text("kilómetros")


@TEMAS
def test_sin_serie_y_sin_gps(servidor, abrir, ir_a, capturar, oscuro):  # R5 · C-492
    _sembrar(servidor)
    sufijo = "-oscuro" if oscuro else "-claro"
    p = abrir(servidor, "/#dia", oscuro=oscuro)
    sesion = _abrir(p, ir_a, "vieja")
    expect(sesion).to_contain_text("Sin pulso segundo a segundo de Garmin para esta sesión")
    expect(sesion.locator(".curva-pulso svg")).to_have_count(0)
    expect(sesion.locator(".vuelta")).to_have_count(1)  # its laps, as today
    _sin_scroll(p, "sin serie")
    sesion.scroll_into_view_if_needed()
    capturar(p, f"analisis-sin-serie{sufijo}", completa=True)

    p.locator('#fitness-semana .actividad-semana[data-id="fuerza"]').click()
    # unit 162 (R1, decision of Andrés 16-12): strength opens its own screen, which paints this same curve
    sesion = p.locator("#fitness-fuerza")
    svg = sesion.locator(".curva-pulso svg")
    expect(svg).to_be_visible()
    expect(sesion.get_by_role("button", name="Km")).to_have_count(0)  # without GPS, only the time axis
    expect(svg.locator("text.titulo-eje-x")).to_have_text("minutos")
    _tocar(p, svg, 600)
    expect(sesion.locator('.lectura-pulso [data-campo="ritmo"]')).to_have_count(0)  # unit 162: no pace in strength
    expect(sesion.locator('.lectura-pulso [data-campo="pulso"]')).to_have_text("110 ppm")
