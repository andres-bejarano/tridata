"""Unit 131 (REC-66 of `ver-dia-movil`, R-400) in a real Chromium at 390 × 844, light and dark: «Entreno de hoy» in Hoy
with the look B of `EntrenoB.dc.html` — what is foreseen until Garmin brings what was done, and then what was done with
what was foreseen beside it.

- R4 (R-400, C-503..C-505): without an activity of today and with a session foreseen, the session (name, strip of
  colours by zone, repetitions grouped, «en tu Garmin»); with an activity, what was done (name, sport, distance, pace,
  HR, kcal) and the foreseen beside it; without a session foreseen, only what was done, as before; with nothing, as
  before.

Every value is invented (the server's «today» is Wednesday 21/10/2026, `conftest.HOY`).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity  # noqa: E402
from tridata.plan import Planes  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py
TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])
SERIES = ["20′ suave", *["5′ a 4:05", "2′ rec"] * 3, "15′ suave"]

# WCAG 2.x: the contrast of each visible text of the card against the first opaque background behind it (4,5:1)
_CONTRASTE = """(raiz) => {
  const canales = (c) => (c.match(/[\\d.]+/g) || []).map(Number);
  const lum = (c) => { const [r, g, b] = canales(c).slice(0, 3).map((v) => { v /= 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const opaco = (c) => { const k = canales(c); return k.length < 4 || k[3] > 0.5; };
  const fondo = (e) => { for (let n = e; n; n = n.parentElement) { const b = getComputedStyle(n).backgroundColor;
    if (opaco(b) && !/^rgba\\(0, 0, 0, 0\\)$/.test(b)) return b; } return getComputedStyle(document.documentElement).backgroundColor; };
  const malos = [];
  for (const e of raiz.querySelectorAll("*")) {
    if (e.closest("svg, [hidden], [aria-hidden='true']")) continue;
    const texto = [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join("");
    if (!texto) continue;
    const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    if (!r.width || !r.height || s.visibility === "hidden") continue;
    const a = lum(s.color), b = lum(fondo(e));
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    if (ratio < 4.5) malos.push(`${e.tagName}.${e.className} «${texto.slice(0, 24)}» ${ratio.toFixed(2)}`);
  }
  return malos;
}"""


def _plan(servidor, sesiones: list[tuple[date, str, list[str]]], *, al_garmin: str | None = None) -> None:
    lunes = HOY - timedelta(days=HOY.weekday())
    planes = Planes(servidor.db)
    ident = planes.crear({
        "nombre": "Maratón inventada", "apartados": [{"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón inventada", "fecha": "2026-12-13", "objetivo": "2:59",
                      "estado": "pendiente", "principal": True}],
        "semanas": [{"apartado": 0, "n": 1, "desde": lunes.isoformat(), "hasta": (lunes + timedelta(days=6)).isoformat(),
                     "previsto_s": 18000, "clave": "series", "hecho_plan_s": None, "hecho_plan_km": None}],
        "sesiones": [{"apartado": 0, "fecha": d.isoformat(), "titulo": t, "bloques": b, "clave": False}
                     for d, t, b in sesiones],
        "nutricion": [], "incidencias": [], "notas": []}, datetime(2026, 10, 1, 9))
    if al_garmin:
        (s,) = [s for s in planes.sesiones_garmin(ident, HOY, HOY) if s["titulo"] == al_garmin]
        planes.marcar_garmin(s["id"], 123, 456, datetime(2026, 10, 20, 9), "texto")


def _carrera(servidor) -> None:
    servidor.store.save_activities([Activity(
        activity_id="r-131", activity_date=HOY, activity_type="running", name="San Sebastián – Chispa 2×5′",
        duration_seconds=2520, distance_meters=8400, avg_hr=141, calories=605, avg_pace_seconds_per_km=300)])


def _abrir_hoy(abrir, servidor, oscuro: bool):
    def _tema(pagina):
        if oscuro:
            pagina.add_init_script("try { localStorage.setItem('tridata.tema', 'oscuro'); } catch (e) {}")
    p = abrir(servidor, "/", esperar=False, oscuro=oscuro, antes=_tema)
    expect(p.locator("section#hoy")).to_be_visible()
    expect(p.locator("#hoy-comida .cifra")).not_to_have_text("—")
    if oscuro:
        expect(p.locator("html")).to_have_attribute("data-tema", "oscuro")
    return p


def _comprobar(p, tarjeta, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 390, f"{pantalla}: horizontal scroll ({ancho}px)"
    malos = tarjeta.evaluate(_CONTRASTE)
    assert malos == [], f"{pantalla}: texts under 4,5:1 — {malos}"


@TEMAS
def test_antes_de_entrenar_la_sesion_prevista(servidor, abrir, capturar, oscuro):  # R4 · R-400, C-503
    _plan(servidor, [(HOY - timedelta(days=1), "Rodaje 40'", ["40' suave"]), (HOY, "Series 3×5′ a 4:05", SERIES)],
          al_garmin="Series 3×5′ a 4:05")
    sufijo = "-oscuro" if oscuro else "-claro"
    p = _abrir_hoy(abrir, servidor, oscuro)
    tarjeta = p.locator("#hoy-entreno")
    expect(tarjeta.locator("h2")).to_have_text("Entreno de hoy · previsto")
    expect(tarjeta.locator(".ver-mas")).to_have_text("Ver plan ›")
    expect(tarjeta.locator(".ver-mas")).to_have_attribute("href", "#fitness/plan")
    tarjeta.locator("#hoy-entreno-resumen").click()  # unit 167 (R-503): C-503 is the detail, unfolded in place
    previsto = tarjeta.locator(".previsto-131")
    expect(previsto).to_be_visible()
    expect(previsto.locator(".titulo-131")).to_have_text("Series 3×5′ a 4:05")
    tira = previsto.locator(".tira > span")
    expect(tira).to_have_count(8)  # 20′ · 3 × (5′ + 2′) · 15′
    assert [c.split()[0] for c in tira.evaluate_all("ns => ns.map((n) => n.className)")] == [
        "z2", "z4", "rec", "z4", "rec", "z4", "rec", "z2"]
    lineas = previsto.locator(".bloques-131")
    expect(lineas).to_have_text("20′ suave · 3 × 5′ a 4:05 (2′ rec) · 15′ suave · ~56′ · ⌚ en tu Garmin")
    expect(lineas.locator(".grupo-131")).to_have_text("3 × 5′ a 4:05 (2′ rec)")
    expect(tarjeta).not_to_contain_text("Hoy aún no has entrenado")
    _comprobar(p, tarjeta, "previsto" + sufijo)
    capturar(p, f"entreno-previsto{sufijo}")

    tarjeta.locator(".ver-mas").click()  # unit 167 (R-98, C-139): its link goes to the plan, the card no longer
    expect(p.locator("section#fitness")).to_be_visible()
    expect(p).to_have_url(f"{servidor.url}/#fitness/plan")


@TEMAS
def test_despues_lo_hecho_con_lo_previsto_al_lado(servidor, abrir, capturar, oscuro):  # R4 · R-400, C-504
    _plan(servidor, [(HOY, "Series 3×5′ a 4:05", SERIES)])
    _carrera(servidor)
    sufijo = "-oscuro" if oscuro else "-claro"
    p = _abrir_hoy(abrir, servidor, oscuro)
    tarjeta = p.locator("#hoy-entreno")
    expect(tarjeta.locator("h2")).to_have_text("Entreno de hoy · hecho")
    expect(tarjeta.locator(".ver-mas")).to_have_text("Ver Fitness ›")
    tarjeta.locator("#hoy-entreno-resumen").click()  # unit 167 (R-503): C-504 is the detail, unfolded in place
    hecho = tarjeta.locator(".actividad-hoy")
    expect(hecho).to_be_visible()
    expect(hecho.locator("strong")).to_have_text("San Sebastián – Chispa 2×5′ · 42 min")
    expect(hecho.locator("span").first).to_have_text("Carrera · 8,4 km · 5:00/km · FC 141 · 605 kcal")
    comparar = tarjeta.locator(".comparar-131")
    expect(comparar.locator(".fila-131")).to_have_count(2)
    expect(comparar.locator(".fila-131").nth(0)).to_have_text("Previsto Series 3×5′ a 4:05 · ~56′")
    expect(comparar.locator(".fila-131").nth(1)).to_have_text("Hecho 8,4 km · 42′")
    expect(tarjeta.locator(".tira")).to_have_count(0)
    _comprobar(p, tarjeta, "hecho" + sufijo)
    capturar(p, f"entreno-hecho{sufijo}")


def test_sin_plan_solo_lo_hecho_y_sin_nada_como_siempre(servidor, abrir):  # R4 · C-505
    p = _abrir_hoy(abrir, servidor, False)
    tarjeta = p.locator("#hoy-entreno")
    expect(tarjeta.locator("h2")).to_have_text("Entreno de hoy")
    expect(tarjeta).to_contain_text("Hoy aún no has entrenado.")
    expect(tarjeta.locator(".previsto-131, .comparar-131")).to_have_count(0)

    _carrera(servidor)
    p = _abrir_hoy(abrir, servidor, False)
    tarjeta = p.locator("#hoy-entreno")
    expect(tarjeta.locator("h2")).to_have_text("Entreno de hoy")
    expect(tarjeta.locator(".actividad-hoy strong")).to_have_text("San Sebastián – Chispa 2×5′ · 42 min")
    expect(tarjeta.locator(".comparar-131")).to_have_count(0)
    expect(tarjeta.locator(".ver-mas")).to_have_attribute("href", "#fitness")


def test_un_dia_de_descanso_no_es_un_previsto(servidor, abrir):  # R4
    _plan(servidor, [(HOY, "Descanso", ["descanso"])])
    p = _abrir_hoy(abrir, servidor, False)
    tarjeta = p.locator("#hoy-entreno")
    expect(tarjeta.locator("h2")).to_have_text("Entreno de hoy")
    expect(tarjeta).to_contain_text("Hoy aún no has entrenado.")
