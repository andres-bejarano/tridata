"""Unit 172 in a real Chromium at 390 × 844, light and dark (E2E-10 of `mandar-sesion-reloj`, widened to the bike):
Fitness › Plan › a week › «Mandar a mi Garmin» on a bike session shows the card with each interval and its watts or
its heart rate (the bike zone of Ajustes); confirming it, the session says «en tu Garmin». A steady ride and a power
in % of the FTP say why and bring no card; if Garmin fails with a bike, the card says the file is only for a run,
without «Bajar fichero». The run of the plan is as before.

Uses the `conftest.py` of unit 010 with Garmin doubled where the app connects to it (`plan.reloj.cliente_garmin`, the
double of `tests/test_plan_reloj.py`): nothing leaves for Garmin. The plan and the zones are invented (C-687, C-689,
C-690, C-691, C-697, C-699).
"""
from __future__ import annotations

import importlib.util
from datetime import date, datetime
from pathlib import Path

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.garmin_client import GarminWorkoutError  # noqa: E402
from tridata.nutricion import DESDE_SIEMPRE  # noqa: E402
from tridata.plan import Planes, reloj  # noqa: E402

_ruta = Path(__file__).parents[1] / "test_plan_reloj.py"
_spec = importlib.util.spec_from_file_location("doble_de_garmin_172", _ruta)
assert _spec is not None and _spec.loader is not None
doble = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(doble)

TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])
PULSO = {"fc_max": 190, "fc_reposo": 50, "zonas_fc": [[50, 140], [141, 150], [151, 160], [161, 172], [173, 190]],
         "zonas_fc_bici": [[50, 130], [131, 140], [141, 152], [153, 165], [166, 190]]}
_SESIONES = [
    ("2026-10-28", "Series 4×12'", ["20' a 5:45", "4×12' a 4:00 (2' rec)", "10' suave"]),
    ("2026-10-29", "Bici FTP", ["4×8' al 90% FTP"]),
    ("2026-10-30", "Bici larga", ["1h30 suave"]),
    ("2026-10-31", "Bici 4×8'", ["15' calentamiento", "4×8' a 220-240 W (3' rec)", "10' vuelta a la calma"]),
    ("2026-11-01", "Bici pulso", ["3×10' en Z3 (5' rec)"]),
]
PLAN = {
    "nombre": "Road to Ejemplo 26",
    "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
    "carreras": [{"apartado": 0, "nombre": "Maratón de ejemplo", "fecha": "2026-12-06", "objetivo": "3:05",
                  "estado": "pendiente", "principal": True}],
    "semanas": [
        {"apartado": 1, "n": 1, "desde": "2026-10-19", "hasta": "2026-10-25", "previsto_s": 14400, "clave": "rodajes",
         "hecho_plan_s": None, "hecho_plan_km": None},
        {"apartado": 1, "n": 2, "desde": "2026-10-26", "hasta": "2026-11-01", "previsto_s": 18000, "clave": "series",
         "hecho_plan_s": None, "hecho_plan_km": None},
    ],
    "sesiones": [{"apartado": 1, "fecha": f, "titulo": t, "bloques": b, "clave": False} for f, t, b in _SESIONES],
    "nutricion": [], "incidencias": [], "notas": [],
}


@pytest.fixture
def garmin(servidor, monkeypatch):
    servidor.ajustes.cambiar(PULSO, desde=DESDE_SIEMPRE)
    Planes(servidor.db).crear(PLAN, datetime(2026, 10, 20, 9, 0))
    g = doble.GarminDoble()
    monkeypatch.setattr(reloj, "cliente_garmin", lambda entorno=None: g)
    return g


def _sin_scroll(p, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 390, f"{pantalla}: horizontal scroll ({ancho}px)"


def _dia(p, titulo: str):
    """The day of the week 2 with that session (Monday is 0)."""
    p.locator("#plan-semanas .semana").filter(has_text="S2").click()
    semana = p.locator("#plan-semana")
    expect(semana).to_be_visible()
    indice = next(i for i, (f, t, _) in enumerate(_SESIONES) if t == titulo)
    dia = semana.locator(".dia-plan").nth(date.fromisoformat(_SESIONES[indice][0]).weekday())
    expect(dia).to_contain_text(titulo)
    dia.locator(".linea-dia").click()  # unit 175 (R-548): its buttons, in the day unfolded
    return dia


def _abrir(servidor, abrir, oscuro: bool = False):
    p = abrir(servidor, "/#fitness/plan", oscuro=oscuro, esperar=False)
    expect(p.locator("#plan-nombre")).to_have_text("Road to Ejemplo 26")
    return p


@TEMAS
def test_mandar_una_bici_con_vatios(servidor, abrir, capturar, garmin, oscuro):  # R1, R2 · C-687, C-690
    sufijo = "-oscuro" if oscuro else "-claro"
    p = _abrir(servidor, abrir, oscuro)
    dia = _dia(p, "Bici 4×8'")
    dia.get_by_role("button", name="Mandar a mi Garmin").click()
    tarjeta = dia.locator(".tarjeta-reloj")
    expect(tarjeta).to_contain_text("Voy a mandar a tu Garmin: Bici 4×8' (sáb 31/10)")
    lineas = tarjeta.locator(".lineas li")
    expect(lineas).to_have_count(3)
    expect(lineas.nth(0)).to_have_text("Calentamiento: 15' sin objetivo")
    expect(lineas.nth(1)).to_have_text("4 × 8' a 220-240 W, con 3' de recuperación")
    expect(lineas.nth(2)).to_have_text("Vuelta a la calma: 10' sin objetivo")
    assert garmin.llamadas == []  # the card is not the sending (R-161)
    _sin_scroll(p, "tarjeta bici")
    capturar(p, f"bici-tarjeta{sufijo}", completa=True)

    tarjeta.get_by_role("button", name="Confirmar").click()
    expect(dia.locator(".en-garmin")).to_contain_text("en tu Garmin")
    (entreno,) = garmin.del_dia(date(2026, 10, 31))
    assert entreno["sportType"]["sportTypeKey"] == "cycling"  # R2: a cycling workout, with its power
    trabajo = entreno["workoutSegments"][0]["workoutSteps"][1]["workoutSteps"][0]
    assert trabajo["targetType"]["workoutTargetTypeKey"] == "power.zone"
    assert (trabajo["targetValueOne"], trabajo["targetValueTwo"]) == (220, 240)
    _sin_scroll(p, "bici en tu Garmin")
    capturar(p, f"bici-en-tu-garmin{sufijo}", completa=True)


@TEMAS
def test_la_bici_con_zona_usa_las_zonas_de_ajustes(servidor, abrir, capturar, garmin, oscuro):  # R3 · C-691
    sufijo = "-oscuro" if oscuro else "-claro"
    p = _abrir(servidor, abrir, oscuro)
    dia = _dia(p, "Bici pulso")
    dia.get_by_role("button", name="Mandar a mi Garmin").click()
    linea = dia.locator(".tarjeta-reloj .lineas li")
    expect(linea).to_have_text("3 × 10' en Z3 de pulso de bici (141-152 ppm), con 5' de recuperación")
    _sin_scroll(p, "tarjeta pulso")
    capturar(p, f"bici-pulso{sufijo}", completa=True)


@pytest.mark.parametrize(("titulo", "dice"), [
    ("Bici larga", "un rodaje a ritmo constante no se manda al reloj"),
    ("Bici FTP", "no sé tu FTP"),
], ids=["rodaje", "ftp"])
def test_lo_que_no_se_manda_dice_por_que(servidor, abrir, capturar, garmin, titulo, dice):  # R4, R5 · C-697, C-699
    p = _abrir(servidor, abrir)
    dia = _dia(p, titulo)
    dia.get_by_role("button", name="Mandar a mi Garmin").click()
    expect(dia.locator(".aviso").filter(has_text="No puedo mandarla a tu Garmin")).to_contain_text(dice)
    expect(dia.locator(".tarjeta-reloj")).to_have_count(0)
    assert garmin.llamadas == []
    capturar(p, f"bici-no-se-manda-{'rodaje' if 'larga' in titulo else 'ftp'}-claro", completa=True)


@TEMAS
def test_si_garmin_falla_con_una_bici_no_hay_fichero(servidor, abrir, capturar, garmin, oscuro):  # R7 · C-689
    sufijo = "-oscuro" if oscuro else "-claro"
    garmin.falla_en, garmin.error = "subir_entreno", GarminWorkoutError("no answer")
    p = _abrir(servidor, abrir, oscuro)
    dia = _dia(p, "Bici 4×8'")
    dia.get_by_role("button", name="Mandar a mi Garmin").click()
    tarjeta = dia.locator(".tarjeta-reloj")
    tarjeta.get_by_role("button", name="Confirmar").click()
    expect(tarjeta).to_contain_text("No ha llegado a tu Garmin")
    expect(tarjeta).to_contain_text("no se puede bajar como fichero")
    expect(tarjeta).to_contain_text("4×8' a 220-240 W (3' rec)")
    expect(tarjeta.get_by_role("link", name="Bajar fichero")).to_have_count(0)
    expect(dia.locator(".en-garmin")).to_have_count(0)
    _sin_scroll(p, "fallo bici")
    capturar(p, f"bici-fallo{sufijo}", completa=True)


def test_la_carrera_sigue_igual_y_si_falla_se_baja_el_fichero(servidor, abrir, garmin):  # R7: the run unchanged
    garmin.falla_en, garmin.error = "subir_entreno", GarminWorkoutError("no answer")
    p = _abrir(servidor, abrir)
    dia = _dia(p, "Series 4×12'")
    dia.get_by_role("button", name="Mandar a mi Garmin").click()
    tarjeta = dia.locator(".tarjeta-reloj")
    expect(tarjeta.locator(".lineas li").nth(1)).to_have_text("4 × 12' a 3:55-4:05 /km, con 2' de recuperación")
    tarjeta.get_by_role("button", name="Confirmar").click()
    expect(tarjeta).to_contain_text("No ha llegado a tu Garmin")
    expect(tarjeta.get_by_role("link", name="Bajar fichero")).to_have_count(1)
