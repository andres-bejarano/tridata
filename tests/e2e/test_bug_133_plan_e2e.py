"""Bug 133 in a real Chromium at 390 × 844: Fitness › Plan with a plan like the real one.

- R-404: a race whose result is a long text («✅ 38:10 (3:49/km). En 2025, mismo circuito: 39:44 (3:58)») keeps its name
  readable: the right column says only «✓ 38:10» and the rest goes small under the name.
- R-403: when only some weeks have a planned time, «Hecho … de ~… previstas» compares the done and the planned of THOSE
  weeks, never the done of every week against the planned of a few. Unit 175 (R-546): that card is gone.

Every value is invented (the server's «today» is Wednesday 21/10/2026, `conftest.HOY`).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity  # noqa: E402
from tridata.plan import Planes  # noqa: E402

LUNES_1 = date(2026, 8, 31)  # week 8 is 19–25/10, today's
LARGO = "✅ 38:10 (3:49/km). En 2025, mismo circuito: 39:44 (3:58)"


def _plan() -> dict:
    return {
        "nombre": "Maratón inventada sub3",
        "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [
            {"apartado": 0, "nombre": "Cross inventado", "fecha": "2026-09-20", "objetivo": "PR", "estado": LARGO,
             "principal": False},
            {"apartado": 0, "nombre": "Maratón inventada", "fecha": "2026-12-13", "objetivo": "4:05/km → ~2:52",
             "estado": "pendiente", "principal": True}],
        # only weeks 6-15 have a planned time (4 h each); weeks 1-5 none, as in the real plan
        "semanas": [{"apartado": 1, "n": n, "desde": (LUNES_1 + timedelta(weeks=n - 1)).isoformat(),
                     "hasta": (LUNES_1 + timedelta(weeks=n - 1, days=6)).isoformat(),
                     "previsto_s": 14400 if n >= 6 else None, "clave": "", "hecho_plan_s": None,
                     "hecho_plan_km": None}
                    for n in range(1, 16)],
        "sesiones": [], "nutricion": [], "incidencias": [], "notas": [],
    }


@pytest.fixture
def planes(servidor):
    p = Planes(servidor.db)
    p.crear(_plan(), datetime(2026, 8, 30, 9, 0))
    # 10 h of running in week 2 (no planned time) and 1 h in week 7 (planned 4 h)
    servidor.store.save_activities([
        Activity(activity_id="b133-1", activity_date=date(2026, 9, 8), activity_type="running", name="Larga",
                 duration_seconds=36000, distance_meters=100000, avg_hr=140),
        Activity(activity_id="b133-2", activity_date=date(2026, 10, 13), activity_type="running", name="Rodaje",
                 duration_seconds=3600, distance_meters=12000, avg_hr=140)])
    return p


def test_resultado_largo_no_aprieta_el_nombre(servidor, planes, abrir, capturar):  # R-404
    p = abrir(servidor, "/#fitness/plan", esperar=False)
    fila = p.get_by_role("button", name="Editar Cross inventado")
    expect(fila).to_be_visible()
    expect(fila.locator(".resultado-carrera strong")).to_have_text("✓ 38:10")
    expect(fila.locator(".cuerpo-carrera")).to_contain_text("En 2025, mismo circuito: 39:44 (3:58)")
    ancho = fila.locator(".cuerpo-carrera strong").evaluate("e => e.getBoundingClientRect().width")
    assert ancho >= 100, f"el nombre se queda en {ancho}px"
    capturar(p, "bug-133-carrera")


def test_hecho_frente_a_previsto_de_las_mismas_semanas(servidor, planes, abrir, capturar):  # R-403
    # unit 175 (R-546, C-713): the card «En curso» with «Hecho … de … previstas» is gone from Fitness › Plan (the race,
    # its days and its target are in «Carreras»); what stays is the hours done against planned of each week, in its bars
    p = abrir(servidor, "/#fitness/plan", esperar=False)
    expect(p.locator("#plan-carreras")).to_be_visible()
    expect(p.locator("#plan-curso")).to_have_count(0)
    expect(p.locator("#plan-vista")).not_to_contain_text("previstas")
    expect(p.locator("#plan-grafica")).to_be_visible()
    capturar(p, "bug-133-curso")
