"""Bug 182 (`mandar-sesion-reloj`, C-199): the recovery of a series goes BETWEEN the repetitions. «3×8' a 4:00 (rec 2')»
reached the watch as a repeat group of «8' + 2'» done three times whole, so the watch added 2' of recovery after the
last one, just before the cool-down (rows 7 and 12 of the coach's report). Garmin's own «skip last recovery» box of the
repeat group (`skipLastRestStep`) is now ticked, on a run, a bike (unit 172) and a swim (unit 173).

Nothing here talks to Garmin nor touches ~/.tridata. Every session and value is invented.
"""
from __future__ import annotations

import pytest

from tridata.plan.reloj import _firma, a_garmin, de_garmin

CARRERA = {"id": 1, "fecha": "2026-12-23", "titulo": "Series 3×8'",
           "bloques": ["20' suave", "3×8' a 4:00 (2' rec)", "10' suave"]}
BICI = {"id": 2, "fecha": "2026-12-24", "titulo": "Bici 4×8'",
        "bloques": ["15' suave", "4×8' a 220-240 W (3' rec)", "10' suave"]}
NADO = {"id": 3, "fecha": "2026-12-25", "titulo": "Natación 300-8×100-300",
        "bloques": ["300 m calentamiento", "8×100 m crol (20\" rec)", "300 m vuelta a la calma"]}
NADO_BOTON = {"id": 4, "fecha": "2026-12-26", "titulo": "Natación 4×200",
              "bloques": ["200 m calentamiento", "4×200 m crol", "200 m vuelta a la calma"]}


def _grupo(entreno: dict) -> dict:
    return next(p for p in entreno["workoutSegments"][0]["workoutSteps"] if p["type"] == "RepeatGroupDTO")


@pytest.mark.parametrize("sesion", [CARRERA, BICI, NADO, NADO_BOTON], ids=["carrera", "bici", "nado", "nado-boton"])
def test_la_ultima_serie_va_directa_a_la_vuelta_a_la_calma(sesion):  # R1 · R2
    entreno = a_garmin(sesion)
    grupo = _grupo(entreno)
    assert grupo["skipLastRestStep"] is True
    trabajo, recuperacion = grupo["workoutSteps"]  # R3: the recovery between series stays, as it was
    assert trabajo["stepType"]["stepTypeKey"] == "interval"
    assert recuperacion["stepType"]["stepTypeKey"] in ("recovery", "rest")
    assert entreno["workoutSegments"][0]["workoutSteps"][-1]["stepType"]["stepTypeKey"] == "cooldown"


def test_las_series_sin_recuperacion_no_cambian():  # R3
    grupo = _grupo(a_garmin({**CARRERA, "bloques": ["20' suave", "4×1 km a 4:10", "10' suave"]}))
    assert [p["stepType"]["stepTypeKey"] for p in grupo["workoutSteps"]] == ["interval"]


@pytest.mark.parametrize("sesion", [CARRERA, BICI, NADO], ids=["carrera", "bici", "nado"])
def test_leida_de_vuelta_dice_lo_mismo_y_no_se_ve_distinta(sesion):  # R3
    ida = a_garmin(sesion)
    assert de_garmin(ida) == (sesion["titulo"], sesion["bloques"])
    subido_antes = a_garmin(sesion)  # one uploaded before the fix: Garmin gives the box back as null
    _grupo(subido_antes)["skipLastRestStep"] = None
    assert _firma(subido_antes) == _firma(ida)
