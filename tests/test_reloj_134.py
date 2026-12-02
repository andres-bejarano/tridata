"""Unit 134 (P-20261126-765d5002, P-20261127-a8ebffe5): the watch reads «N×(work + recovery)» as the athlete says it,
and the steps of a race strategy go to the watch as plain stretches (never «warmup»/«cooldown» for being first or last);
the cap of 50 steps keeps its source. Every value is invented; nothing calls Garmin."""
from __future__ import annotations

import pytest

from tridata.plan import estrategia_reloj
from tridata.plan.reloj import a_garmin, lineas


def _sesion(bloques: list[str], titulo: str = "Series de prueba") -> dict:
    return {"titulo": titulo, "fecha": "2026-12-10", "bloques": bloques}


def _tipos(entreno: dict) -> list[str]:
    return [p["stepType"]["stepTypeKey"] for p in entreno["workoutSegments"][0]["workoutSteps"]]


@pytest.mark.parametrize("con_mas, como_hoy", [
    ("4×(1 km a 4:10 + 2' suave)", "4×1 km a 4:10 (2' suave rec)"),
    ("3×(8' a 4:00 + 2')", "3×8' a 4:00 (2' rec)"),
    ("5 × (400 m a 3:30 + 200 m trote)", "5×400 m a 3:30 (200 m rec trote)"),
    ("4×(1 km a 4:10 + 2' a 5:30)", "4×1 km a 4:10 (2' a 5:30)"),
])
def test_la_recuperacion_con_mas_se_lee_como_entre_parentesis(con_mas, como_hoy):  # R1
    leida = a_garmin(_sesion(["15' a 5:30", con_mas, "10' a 5:30"]))
    esperada = a_garmin(_sesion(["15' a 5:30", como_hoy, "10' a 5:30"]))
    assert leida["workoutSegments"] == esperada["workoutSegments"]


def test_la_estrategia_va_como_tramos_normales():  # R2
    titulo = f"Maratón de prueba{estrategia_reloj.SUFIJO_TITULO}"
    entreno = a_garmin(_sesion(["5 km a 4:10", "30 km a 4:05", "7,2 km a 4:00"], titulo=titulo))
    assert _tipos(entreno) == ["interval", "interval", "interval"]
    assert not any("calentamiento" in linea or "calma" in linea for linea in lineas(_sesion(
        ["5 km a 4:10", "30 km a 4:05", "7,2 km a 4:00"], titulo=titulo)))


def test_una_sesion_normal_sigue_con_calentamiento_y_vuelta():  # R2: what must not change
    entreno = a_garmin(_sesion(["15' a 5:30", "30' a 4:30", "10' a 5:30"]))
    assert _tipos(entreno) == ["warmup", "interval", "cooldown"]


def test_el_tope_de_pasos_sigue_en_50_con_su_fuente():  # R3
    assert estrategia_reloj.MAX_PASOS == 50
    assert "maximum expected number of 50 steps" in (estrategia_reloj.__doc__ or "") + estrategia_reloj.FUENTE_MAX_PASOS
