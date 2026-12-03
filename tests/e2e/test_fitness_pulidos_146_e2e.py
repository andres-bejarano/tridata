"""Unit 146 (R-235, R-311, R-315 of `ver-fitness`): two polishes of «Tus semanas». Comparing two periods, the line
under the chart says that tapping a week shows both, side by side; and in km «por zonas» a run that comes from Garmin
without laps puts its km in the zone of its mean HR, as the hours already do. Uses the `conftest.py` of unit 010
(its server, a phone of 390 × 844). Every value is invented.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata import fitness  # noqa: E402
from tridata.models import Activity  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py
ZONAS = ((100, 120), (121, 140), (141, 155), (156, 168), (169, 185))
SIN_COMPARAR = "Toca una semana para ver sus actividades."
COMPARANDO = "Toca una semana para ver las dos, una al lado de la otra."


# -- R2, R3: the km of a run without laps go to the zone of its mean HR --------------------------------------------

def test_carrera_sin_vueltas_cuenta_sus_km_en_la_zona_de_su_pulso():  # R2
    a = {"distance_meters": 10000, "duration_seconds": 3000, "avg_hr": 150}
    km = fitness._km_por_zona(a, [], ZONAS)
    assert km["z3"] == pytest.approx(10.0)
    assert km["sin_pulso"] == 0
    # its laps without distance count as no laps
    km = fitness._km_por_zona(a, [{"distance_meters": None, "duration_seconds": 3000, "avg_hr": 150}], ZONAS)
    assert km["z3"] == pytest.approx(10.0)


def test_sin_pulso_o_sin_zonas_siguen_en_sin_pulso():  # R2
    assert fitness._km_por_zona({"distance_meters": 8000, "avg_hr": None}, [], ZONAS)["sin_pulso"] == pytest.approx(8.0)
    assert fitness._km_por_zona({"distance_meters": 8000, "avg_hr": 150}, [], None)["sin_pulso"] == pytest.approx(8.0)
    # a mean HR under zone 1 is zone 1, as in hours
    assert fitness._km_por_zona({"distance_meters": 8000, "avg_hr": 90}, [], ZONAS)["z1"] == pytest.approx(8.0)


def test_carrera_con_vueltas_reparte_como_hoy():  # R3: unchanged
    a = {"distance_meters": 10000, "avg_hr": 150}
    vueltas = [{"distance_meters": 6000, "avg_hr": 130}, {"distance_meters": 4000, "avg_hr": 160}]
    km = fitness._km_por_zona(a, vueltas, ZONAS)
    assert km["z2"] == pytest.approx(6.0)
    assert km["z4"] == pytest.approx(4.0)
    assert km["sin_pulso"] == 0


# -- R1: the line under the chart, comparing and not -------------------------------------------------------------

def _sembrar(servidor) -> None:
    actividades = []
    for n in range(0, 200, 3):
        dia = HOY - timedelta(days=n)
        actividades.append(Activity(activity_id=f"c{n}", activity_date=dia, activity_type="running",
                                    name="Carrera de prueba", duration_seconds=3000, distance_meters=10000,
                                    avg_hr=145))
    servidor.store.save_activities(actividades)


def test_el_pie_dice_lo_que_pasa_al_comparar(servidor, abrir, ir_a, capturar):  # R1 · R-315
    _sembrar(servidor)
    p = abrir(servidor, "/#dia")
    ir_a(p, "fitness")
    p.locator("#fitness-semanas-abrir").click()
    pie = p.locator(".toca-semana")
    expect(p.locator("#fitness-grafica-semanas g.semana")).to_have_count(13)  # the period loaded before comparing
    expect(pie).to_have_text(SIN_COMPARAR)
    anterior = p.locator("#fitness-comparar-anterior")
    anterior.click()  # 200 days of history: the period before exists
    expect(anterior).to_have_attribute("aria-pressed", "true")
    expect(pie).to_have_text(COMPARANDO)
    capturar(p, "146-comparando", completa=True)
    anterior.click()  # unit 123: pressed again, back to one period
    expect(anterior).to_have_attribute("aria-pressed", "false")
    expect(pie).to_have_text(SIN_COMPARAR)
