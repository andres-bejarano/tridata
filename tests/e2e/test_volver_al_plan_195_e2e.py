"""Unit 195 in a real Chromium: back from a session of strength to the week of the plan and Fitness tapped at once.

R1: the answer of `/api/plan` comes after Fitness was tapped, before or after the browser tells of the new address: it
is Fitness that shows, with «Tus semanas › Abrir», and the address is `#fitness`.
R2: without that race, «‹» of the session is that week with that day in sight, and so is a day tapped in Hoy.

The order is forced, never waited for: `fetch` keeps the answer of `/api/plan` until the test lets it go, and the test
goes on when the plan has painted it. The world is the invented one of unit 162 («today» is Wednesday 2026-10-21).
"""
from __future__ import annotations

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402
from test_fuerza_162_e2e import _sembrar  # noqa: E402
from test_hoy_completa_120_e2e import _abrir_hoy  # noqa: E402

DIA = "2026-10-15"  # a Thursday with its session of strength written down

# `__soltar()` lets the kept answers go and ends when the plan has painted them: the plan shows its first view and, in
# the same turn, decides whether it opens the day (a MutationObserver runs right after that turn)
RETENER = r"""() => {
  const original = window.fetch;
  window.__retenidas = [];
  window.fetch = async (url, opciones) => {
    const r = await original(url, opciones);
    if (!/\/api\/plan(\?|$)/.test(String(url))) return r;
    const datos = await r.json();
    await new Promise((seguir) => window.__retenidas.push(seguir));
    return { ok: r.ok, status: r.status, json: async () => datos };
  };
  window.__soltar = () => new Promise((hecho) => {
    const vista = document.getElementById("plan-vista");
    new MutationObserver((_, yo) => { if (!vista.hidden) { yo.disconnect(); hecho(); } })
      .observe(vista, { attributes: true, attributeFilter: ["hidden"] });
    for (const seguir of window.__retenidas.splice(0)) seguir();
  });
}"""


def _volver_de_la_fuerza(servidor, abrir):
    """The week of the plan again after «‹» of the session of strength, with the new answer of the plan kept."""
    _sembrar(servidor)
    p = _abrir_hoy(abrir, servidor)
    p.evaluate(f"location.hash = '#fitness/plan/{DIA}'")
    dia = p.locator(f'#plan-semana .dia-plan[data-fecha="{DIA}"]')
    dia.locator(".fuerza-hecha").click()
    expect(p.locator("#fuerza-hecho .ej")).to_have_count(3)
    p.evaluate(RETENER)
    p.locator("#fuerza-volver").click()
    expect(dia).to_be_visible()  # the week of before, still without the new answer
    p.wait_for_function("window.__retenidas.length === 1")
    return p, dia


def _es_fitness(p, servidor) -> None:
    expect(p, "R1: the address stays Fitness").to_have_url(f"{servidor.url}/#fitness")
    expect(p.locator("#fitness-forma"), "R1: Fitness shows").to_be_visible()
    expect(p.locator("#fitness-semanas-abrir"), "R1: «Tus semanas › Abrir» shows").to_be_visible()
    expect(p.locator("#fitness-plan"), "R1: the plan does not come back").to_be_hidden()


def test_r1_la_respuesta_llega_antes_de_que_el_navegador_avise(servidor, abrir):
    p, _ = _volver_de_la_fuerza(servidor, abrir)
    # in one turn of the page: the browser tells of the new address (`hashchange`) after the answer is painted
    p.evaluate("() => { location.hash = '#fitness'; return window.__soltar(); }")
    _es_fitness(p, servidor)


def test_r1_la_respuesta_llega_despues_de_que_el_navegador_avise(servidor, abrir):
    p, _ = _volver_de_la_fuerza(servidor, abrir)
    p.evaluate("location.hash = '#fitness'")
    expect(p.locator("#fitness-semanas-abrir")).to_be_visible()  # Fitness is already there
    p.evaluate("window.__soltar()")
    _es_fitness(p, servidor)


def test_r2_sin_carrera_vuelve_a_esa_semana_con_ese_dia(servidor, abrir):
    p, dia = _volver_de_la_fuerza(servidor, abrir)
    p.evaluate("window.__soltar()")
    expect(p).to_have_url(f"{servidor.url}/#fitness/plan")
    expect(dia).to_be_in_viewport()
    expect(dia.locator(".linea-dia")).to_have_attribute("aria-expanded", "true")
    p.evaluate("location.hash = '#fitness'")
    _es_fitness(p, servidor)


def test_r2_un_dia_tocado_en_hoy_abre_su_semana(servidor, abrir):
    _sembrar(servidor)
    p = _abrir_hoy(abrir, servidor)
    p.locator('#hoy-semana-plan .dia-semana-plan[data-fecha="2026-10-23"] .ir-dia').click()
    dia = p.locator('#plan-semana .dia-plan[data-fecha="2026-10-23"]')
    expect(dia).to_be_in_viewport()
    expect(p).to_have_url(f"{servidor.url}/#fitness/plan")
