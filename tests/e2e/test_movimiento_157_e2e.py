"""Unit 157 (E2E-34 of the plans · REC-79, REC-80) in a real Chromium at 390 × 844: the movement of the day.

- R3 (C-580, C-582): Hoy says «Movimiento del día: 7.900 pasos + bici 25 min» and the training of today is only the run.
- R10 (C-589): in Fitness › Tus semanas › Bici, the week lists the ride of 1 h 30 first and, at the end and dimmed, the two
  commutes with «Desplazamiento»; the week counts 1,5 h.
- R5 (C-584): «Fue entrenamiento» on the commute of today moves it to the training of today, and the week of bike
  goes up 25 min.
- Unit 163 (R-461, R-463 of the plans v69): Hoy has no row per commute and no buttons of class; the correction is made in
  the detail of the ride in Fitness, and Hoy shows it.
- Unit 174 (R-541, R-539, R-540): the line of the movement is inside «Esta semana» and the training of today is its line
  there («Carrera 45′ ✓»): the same checks, where they are now.
- Unit 178 (R-551, C-721): Hoy no longer shows «Movimiento del día»; the steps and the commute still count in the
  expenditure of Nutrición › Día (R-462), which is where these tests read them now.

Every value is invented (the server's «today» is Wednesday 21/10/2026, `conftest.HOY`).
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity, DailyStats  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py
LUNES = HOY - timedelta(days=2)


def _sembrar(servidor) -> None:
    servidor.store.save_daily_stats(DailyStats(stat_date=HOY, steps=7900))
    servidor.store.save_activities([
        Activity(activity_id="bici-hoy", activity_date=HOY, activity_type="cycling", name="Al gimnasio",
                 duration_seconds=25 * 60, distance_meters=6000, calories=160, avg_hr=110),
        Activity(activity_id="carrera-hoy", activity_date=HOY, activity_type="running", name="Rodaje inventado",
                 duration_seconds=45 * 60, distance_meters=9000, calories=520, avg_hr=145),
        Activity(activity_id="bici-larga", activity_date=LUNES, activity_type="road_biking", name="Salida inventada",
                 duration_seconds=90 * 60, distance_meters=45000, calories=900, avg_hr=135),
        Activity(activity_id="bici-martes", activity_date=LUNES + timedelta(days=1), activity_type="cycling",
                 name="Al gimnasio", duration_seconds=25 * 60, distance_meters=6000, calories=160, avg_hr=110)])


def _abrir_hoy(abrir, servidor):
    p = abrir(servidor, "/", esperar=False)
    expect(p.locator("section#hoy")).to_be_visible()
    expect(p.locator("#hoy-comida .cifra")).not_to_have_text("—")
    return p


def _semana_de_bici(p, ir_a):
    ir_a(p, "fitness")
    p.locator("#fitness-semanas-abrir").click()
    p.locator("#fitness-deporte").get_by_role("button", name="Bici").click()
    p.locator(f'#fitness-grafica-semanas g.semana[data-lunes="{LUNES.isoformat()}"]').click()
    semana = p.locator("#fitness-semana")
    expect(semana).to_be_visible()
    return semana


def _sin_scroll(p, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 390, f"{pantalla}: horizontal scroll ({ancho}px)"


def test_hoy_corregir_y_fitness(servidor, abrir, ir_a, capturar):  # E2E-34 · R3, R5, R10 · C-580, C-582, C-584
    _sembrar(servidor)
    p = _abrir_hoy(abrir, servidor)
    tarjeta = p.locator("#hoy-semana-plan")  # unit 174 (R-541): the movement, inside «Esta semana»
    expect(p.locator("#hoy-movimiento")).to_have_count(0)  # unit 178 (R-551): no movement of the day in Hoy
    expect(p.locator("section#hoy")).not_to_contain_text("Movimiento del día")
    expect(p.locator(".desplazamiento-hoy")).to_have_count(0)  # unit 163 (R1): no row per commute
    # the steps and the commute of today, in the expenditure of Nutrición › Día (R-462)
    expect(p.locator("#gasto")).to_contain_text("7900 hechos")
    expect(p.locator("#gasto")).to_contain_text("movimiento del día: bici 25 min")
    expect(p.locator("section#hoy").get_by_role("button", name="Fue entrenamiento")).to_have_count(0)
    expect(p.locator("section#hoy").get_by_role("button", name="Fue desplazamiento")).to_have_count(0)
    hechas = tarjeta.locator(".dia-semana-plan.hoy .sesion-semana-plan")  # unit 174 (R-540): today's line
    expect(hechas).to_have_text(["Carrera 45′ ✓ hecho"])  # only the run: the commute is movement
    _sin_scroll(p, "hoy")
    tarjeta.scroll_into_view_if_needed()
    capturar(p, "157-hoy-movimiento-del-dia")

    # R10: the week of bike, the ride of 1 h 30 first and the two commutes at the end, dimmed
    semana = _semana_de_bici(p, ir_a)
    filas = semana.locator("li")
    expect(filas).to_have_count(3)
    expect(filas.first).not_to_have_class("desplazamiento")
    expect(semana.locator("li.desplazamiento")).to_have_count(2)
    for i in (1, 2):
        expect(filas.nth(i)).to_have_class("desplazamiento")
        expect(filas.nth(i)).to_contain_text("Desplazamiento")
        expect(filas.nth(i).locator("strong.suave")).to_have_count(1)
    expect(p.locator("#fitness-semana-totales")).to_contain_text("1,5 h")
    _sin_scroll(p, "semana de bici")
    semana.scroll_into_view_if_needed()
    capturar(p, "157-semana-de-bici-con-desplazamientos", completa=True)

    # R5 · unit 163 (R3): «Fue entrenamiento» on the commute of today, in its detail in Fitness; Hoy shows it
    semana.locator('button.actividad-semana[data-id="bici-hoy"]').click()
    p.locator("#fitness-sesion").get_by_role("button", name="Fue entrenamiento").click()
    expect(semana.locator("li.desplazamiento")).to_have_count(1)
    expect(p.locator("#fitness-semana-totales")).to_contain_text("1,9 h")  # 1 h 55: up 25 min

    p = _abrir_hoy(abrir, servidor)
    tarjeta = p.locator("#hoy-semana-plan")
    # unit 174: today's line still has the run with its ✓. The ride turned into a training is not in the week: the
    # week reads the state of Fitness › Plan (`plan/estado_sesiones.py`, out of this unit), which still counts every
    # ride under 50 min as a commute — written down in the findings of unit 174 as work discovered
    hoy = tarjeta.locator(".dia-semana-plan.hoy .sesion-semana-plan")
    expect(hoy.filter(has_text="Carrera 45′ ✓")).to_have_count(1)
    expect(p.locator(".desplazamiento-hoy")).to_have_count(0)
    expect(p.locator("#hoy-movimiento")).to_have_count(0)  # unit 178 (R-551)
    expect(p.locator("#gasto")).not_to_contain_text("movimiento del día: bici")  # it is a training now
    expect(p.locator("section#hoy").get_by_role("button", name="Fue desplazamiento")).to_have_count(0)  # unit 163
    tarjeta.scroll_into_view_if_needed()
    capturar(p, "157-hoy-tras-fue-entrenamiento")


def test_detalle_de_un_desplazamiento_fue_entrenamiento(servidor, abrir, ir_a):  # R10 · C-589
    _sembrar(servidor)
    p = _abrir_hoy(abrir, servidor)
    semana = _semana_de_bici(p, ir_a)
    semana.locator("li.desplazamiento button.actividad-semana").first.click()
    sesion = p.locator("#fitness-sesion")
    boton = sesion.get_by_role("button", name="Fue entrenamiento")
    expect(boton).to_be_visible()
    boton.click()
    expect(semana.locator("li.desplazamiento")).to_have_count(1)
    expect(p.locator("#fitness-semana-totales")).to_contain_text("1,9 h")
