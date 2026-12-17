"""Unit 173 in a real Chromium at 360 and 390 px, light and dark (E2E-10 of `mandar-sesion-reloj`, widened to swimming):
Ajustes › Piscina says 25 m without having touched it, saves 50 m from a date and refuses 30 saying why; Fitness › Plan ›
a week › «Mandar a mi Garmin» on a swimming session shows the card in metres with the stroke and the rest; confirming
it, the swim goes to Garmin in the pool of Ajustes (50 m). A steady swim says why and brings no card; the file of a swim
says it is only for a run and gives its blocks.

Uses the `conftest.py` of unit 010 with Garmin doubled where the app connects to it (`plan.reloj.cliente_garmin`, the
double of `tests/test_plan_reloj.py`): nothing leaves for Garmin. The plan is invented (C-686, C-688, C-692, C-695,
C-696, C-697).
"""
from __future__ import annotations

import importlib.util
from datetime import date, datetime
from pathlib import Path

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.plan import Planes, reloj  # noqa: E402

_ruta = Path(__file__).parents[1] / "test_plan_reloj.py"
_spec = importlib.util.spec_from_file_location("doble_de_garmin_173", _ruta)
assert _spec is not None and _spec.loader is not None
doble = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(doble)

TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])
ANCHOS = pytest.mark.parametrize("ancho", [360, 390])
_SESIONES = [
    ("2026-10-28", "Series 4×12'", ["20' a 5:45", "4×12' a 4:00 (2' rec)", "10' suave"]),
    ("2026-10-29", "Natación 300-8×100-300", ["300 m calentamiento", "8×100 m crol (20\" rec)",
                                              "300 m vuelta a la calma"]),
    ("2026-10-30", "Natación 4×200", ["200 m calentamiento", "4×200 m crol", "200 m vuelta a la calma"]),
    ("2026-10-31", "Natación continua", ["2000 m continuos"]),
]
PLAN = {
    "nombre": "Road to Ejemplo 26",
    "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
    "carreras": [{"apartado": 0, "nombre": "Triatlón de ejemplo", "fecha": "2026-12-06", "objetivo": "3:05",
                  "estado": "pendiente", "principal": True}],
    "semanas": [
        {"apartado": 1, "n": 1, "desde": "2026-10-19", "hasta": "2026-10-25", "previsto_s": 14400, "clave": "rodajes",
         "hecho_plan_s": None, "hecho_plan_km": None},
        {"apartado": 1, "n": 2, "desde": "2026-10-26", "hasta": "2026-11-01", "previsto_s": 18000, "clave": "agua",
         "hecho_plan_s": None, "hecho_plan_km": None},
    ],
    "sesiones": [{"apartado": 1, "fecha": f, "titulo": t, "bloques": b, "clave": False} for f, t, b in _SESIONES],
    "nutricion": [], "incidencias": [], "notas": [],
}


@pytest.fixture
def garmin(servidor, monkeypatch):
    Planes(servidor.db).crear(PLAN, datetime(2026, 10, 20, 9, 0))
    g = doble.GarminDoble()
    monkeypatch.setattr(reloj, "cliente_garmin", lambda entorno=None: g)
    return g


def _sin_scroll(p, pantalla: str, ancho: int = 390) -> None:
    medido = p.evaluate("document.documentElement.scrollWidth")
    assert medido <= ancho, f"{pantalla}: horizontal scroll ({medido}px)"


def _dia(p, titulo: str):
    """The day of the week 2 with that session (Monday is 0)."""
    p.locator("#plan-semanas .semana").filter(has_text="S2").click()
    semana = p.locator("#plan-semana")
    expect(semana).to_be_visible()
    fecha = next(f for f, t, _ in _SESIONES if t == titulo)
    dia = semana.locator(".dia-plan").nth(date.fromisoformat(fecha).weekday())
    expect(dia).to_contain_text(titulo)
    dia.locator(".linea-dia").click()  # unit 175 (R-548): its buttons, in the day unfolded
    return dia


def _plan(servidor, abrir, oscuro: bool = False, ancho: int = 390):
    p = abrir(servidor, "/#fitness/plan", oscuro=oscuro, esperar=False)
    p.set_viewport_size({"width": ancho, "height": 844})
    expect(p.locator("#plan-nombre")).to_have_text("Road to Ejemplo 26")
    return p


def _piscina(p):
    return p.locator("#perfil .ajuste", has_text="Piscina")


@TEMAS
@ANCHOS
def test_la_piscina_en_ajustes(servidor, abrir, capturar, garmin, oscuro, ancho):  # R4, R5 · C-695, C-696
    sufijo = f"-{ancho}-{'oscuro' if oscuro else 'claro'}"
    p = abrir(servidor, "/ajustes", oscuro=oscuro)
    p.set_viewport_size({"width": ancho, "height": 844})
    fila = _piscina(p)
    expect(fila).to_contain_text("25 m")  # never touched: 25 m
    _sin_scroll(p, "ajustes piscina", ancho)
    fila.scroll_into_view_if_needed()
    capturar(p, f"piscina-25{sufijo}")

    fila.click()
    tarjeta = p.locator("#perfil .tarjeta")
    tarjeta.locator("input").first.fill("30")
    tarjeta.get_by_role("button", name="Guardar").click()
    expect(tarjeta.locator(".aviso")).to_contain_text("La piscina es de 25 o de 50 m")
    assert servidor.ajustes.vigentes(date(2026, 10, 21)).piscina_m == 25  # nothing saved
    _sin_scroll(p, "piscina 30", ancho)
    capturar(p, f"piscina-30-no{sufijo}")

    tarjeta.locator("input").first.fill("50")
    tarjeta.get_by_role("button", name="Guardar").click()
    expect(p.locator("#mensaje")).to_contain_text("Guardado: piscina")
    expect(_piscina(p)).to_contain_text("50 m")
    assert servidor.ajustes.vigentes(date(2026, 10, 29)).piscina_m == 50
    _piscina(p).scroll_into_view_if_needed()
    capturar(p, f"piscina-50{sufijo}")


@TEMAS
@ANCHOS
def test_mandar_una_natacion_en_la_piscina_de_ajustes(servidor, abrir, capturar, garmin, oscuro, ancho):  # R1, R5, R8
    sufijo = f"-{ancho}-{'oscuro' if oscuro else 'claro'}"
    servidor.ajustes.cambiar({"piscina_m": 50}, desde="2026-10-21")
    p = _plan(servidor, abrir, oscuro, ancho)
    dia = _dia(p, "Natación 300-8×100-300")
    dia.get_by_role("button", name="Mandar a mi Garmin").click()
    tarjeta = dia.locator(".tarjeta-reloj")
    expect(tarjeta).to_contain_text("Voy a mandar a tu Garmin: Natación 300-8×100-300 (jue 29/10)")
    lineas = tarjeta.locator(".lineas li")
    expect(lineas).to_have_count(3)
    expect(lineas.nth(0)).to_have_text("Calentamiento · 300 m")
    expect(lineas.nth(1)).to_have_text("8× 100 m crol · descanso 20\"")
    expect(lineas.nth(2)).to_have_text("Vuelta a la calma · 300 m")
    expect(tarjeta).not_to_contain_text("/km")
    expect(tarjeta).not_to_contain_text("sin ritmo")
    assert garmin.llamadas == []  # the card is not the sending (R-161)
    _sin_scroll(p, "tarjeta natación", ancho)
    capturar(p, f"natacion-tarjeta{sufijo}", completa=True)

    tarjeta.get_by_role("button", name="Confirmar").click()
    expect(dia.locator(".en-garmin")).to_contain_text("en tu Garmin")
    (entreno,) = garmin.del_dia(date(2026, 10, 29))
    assert entreno["sportType"]["sportTypeId"] == 4 and entreno["poolLength"] == 50  # R1, R5
    assert entreno["workoutSegments"][0]["poolLength"] == 50
    _sin_scroll(p, "natación en tu Garmin", ancho)
    capturar(p, f"natacion-en-tu-garmin{sufijo}", completa=True)


def test_sin_descanso_dicho_el_boton(servidor, abrir, capturar, garmin):  # R3, R8 · C-694
    p = _plan(servidor, abrir)
    dia = _dia(p, "Natación 4×200")
    dia.get_by_role("button", name="Mandar a mi Garmin").click()
    expect(dia.locator(".tarjeta-reloj .lineas li").nth(1)).to_have_text(
        "4× 200 m crol · descanso hasta pulsar el botón")
    capturar(p, "natacion-boton-390-claro", completa=True)


def test_un_rodaje_de_natacion_dice_por_que_no_se_manda(servidor, abrir, capturar, garmin):  # R6 · C-697
    p = _plan(servidor, abrir)
    dia = _dia(p, "Natación continua")
    dia.get_by_role("button", name="Mandar a mi Garmin").click()
    expect(dia.locator(".aviso").filter(has_text="No puedo mandarla a tu Garmin")).to_contain_text(
        "un rodaje a ritmo constante no se manda al reloj")
    expect(dia.locator(".tarjeta-reloj")).to_have_count(0)
    assert garmin.llamadas == []
    capturar(p, "natacion-no-se-manda-rodaje-390-claro", completa=True)


def test_el_fichero_de_una_natacion_no_se_baja(servidor, abrir, garmin):  # R11 · C-688
    p = _plan(servidor, abrir)
    ids = {s["titulo"]: s["id"] for s in Planes(servidor.db).sesiones_reloj(Planes(servidor.db).lista()[0]["id"])}
    r = p.request.get(f"{servidor.url}/api/plan/sesion/{ids['Natación 300-8×100-300']}.fit")
    assert r.status == 422
    error = r.json()["error"]
    assert "el fichero solo se puede bajar de sesiones de carrera a pie" in error.lower()
    assert "8×100 m crol (20\" rec)" in error
    carrera = ids["Series 4×12'"]
    r = p.request.get(f"{servidor.url}/api/plan/sesion/{carrera}.fit")  # the run's: as before
    assert r.status == 200
