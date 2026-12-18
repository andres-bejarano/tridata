"""Unit 180 (REC-93 of `ver-dia-movil`) in a real Chromium, light and dark, at 375 and 360 px: the food in one line
and the time of the gym.

Plans: R-565..R-568 · C-733..C-739. R1..R4 of the unit; the rows 1-5 of «Cómo lo pruebas tú». The server's «today» is
Thursday 2026-10-22 (the week of 19 to 25/10): Monday a ride of 1 h 14 (32 km), Tuesday a run of 40 min (6,6 km),
Wednesday a gym of 1 h 19, nothing of swimming → «Total 3 h 13». The week before (12 to 18/10): a run of 50 min
(10 km), two gyms of 1 h 05 and 1 h, and the swim of 40 min that every test server carries (Sunday 18) → «Total 3 h 35».
Invented data only; Garmin is a `MagicMock`.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402
from test_hoy_completa_120_e2e import _CONTRASTE, _abrir_hoy  # noqa: E402

from tridata.models import Activity  # noqa: E402
from tridata.nutricion import Alimento  # noqa: E402

LUNES = date(2026, 10, 19)
JUEVES = date(2026, 10, 22)
TEMAS = pytest.mark.parametrize("tema", ["claro", "oscuro"])
ANCHOS = pytest.mark.parametrize("ancho", [375, 360])
DEPORTES = ["Natación", "Bici", "Carrera", "Gimnasio"]
ESTA = ["0 min", "1 h 14 · 32 km", "40 min · 6,6 km", "1 h 19 · 1 sesión"]
PASADA = ["40 min", "0 min", "50 min · 10 km", "2 h 05 · 2 sesiones"]


def actividad(ident: str, n: int, tipo: str, minutos: int, metros: float | None) -> Activity:
    dia = LUNES + timedelta(days=n)
    return Activity(activity_id=ident, activity_date=dia, activity_type=tipo, name=f"Actividad inventada {ident}",
                    duration_seconds=minutos * 60, moving_duration_seconds=minutos * 60, distance_meters=metros,
                    start_time_local=f"{dia.isoformat()} 18:30:00")


def _comer(servidor, kcal: float) -> None:
    servidor.registro.guardar([Alimento(nombre="Comida inventada", dia=JUEVES, cantidad=1, unidad="ración", kcal=kcal,
                                        proteina_g=40, hidratos_g=60, grasa_g=15)],
                              hoy=JUEVES, texto="comida inventada", sin_cambios=True)


def _semanas(servidor, *, kcal: float | None = 528) -> None:
    servidor.hoy = JUEVES
    servidor.ahora = datetime(2026, 10, 22, 10, 0)
    servidor.store.save_activities([
        actividad("lun-bici", 0, "road_biking", 74, 32000.0),
        actividad("mar-carrera", 1, "running", 40, 6600.0),
        actividad("mie-gym", 2, "strength_training", 79, None),
        actividad("pas-carrera", -6, "running", 50, 10000.0),
        actividad("pas-gym-1", -5, "strength_training", 65, None),
        actividad("pas-gym-2", -3, "strength_training", 60, None),
    ])
    servidor.sync_de_prueba(datetime(2026, 10, 22, 8, 5))
    if kcal is not None:
        _comer(servidor, kcal)


def _abrir(abrir, servidor, tema="claro", ancho=375):
    p = _abrir_hoy(abrir, servidor, tema=tema)
    p.set_viewport_size({"width": ancho, "height": 844})
    return p


def _objetivo(p) -> float:
    return p.evaluate("fetch('/api/hoy').then((r) => r.json())")["comida"]["objetivo_kcal"]


def _miles(n: float) -> str:
    return f"{round(n):,}".replace(",", ".")


# the text a person sees: every text node whose element has a real box (innerText also counts what is only for the
# screen reader, clipped to 1 px)
_VISIBLES = """c => { const out = []; const w = document.createTreeWalker(c, NodeFilter.SHOW_TEXT);
  for (let n = w.nextNode(); n; n = w.nextNode()) { const r = n.parentElement.getBoundingClientRect();
    if (r.width > 1 && r.height > 1 && n.textContent.trim()) out.push(n.textContent.trim()); }
  return out.join(" "); }"""


def _filas(p):
    return p.locator("#hoy-semana-plan .semana-hoy .fila-deporte")


def _total(p):
    return p.locator("#hoy-semana-plan .semana-hoy .fila-total")


def _misma_linea(a, b) -> None:
    ca, cb = a.bounding_box(), b.bounding_box()
    medio_a, medio_b = ca["y"] + ca["height"] / 2, cb["y"] + cb["height"] / 2
    assert abs(medio_a - medio_b) < 12, f"not in the same line: {ca} vs {cb}"


def _sin_scroll(p, ancho: int, que: str) -> None:
    assert p.evaluate("document.documentElement.scrollWidth") <= ancho, f"{que}: horizontal scroll"


# -- R1 · R-565, C-733, C-734: no «Comida» in sight, «528 de 1.900 kcal» in the line of «Ver Nutrición ›» ----------

@TEMAS
@ANCHOS
def test_comida_en_una_linea(servidor, abrir, capturar, tema, ancho):  # R1 · rows 1, 2
    _semanas(servidor)
    p = _abrir(abrir, servidor, tema, ancho)
    comida = p.locator("#hoy-comida")
    cifra = comida.locator(".grande-hoy")
    ver = comida.locator("a.ver-mas")
    expect(cifra).to_have_text(f"528 de {_miles(_objetivo(p))} kcal")
    expect(ver).to_have_text("Ver Nutrición ›")
    assert comida.evaluate(_VISIBLES).find("Comida") < 0, "«Comida» still in sight"
    expect(comida.get_by_role("heading", name="Comida")).to_have_count(1)  # the screen reader still hears it
    _misma_linea(cifra, ver)
    caja_cifra, caja_ver = cifra.bounding_box(), ver.bounding_box()
    assert caja_cifra["x"] < caja_ver["x"], "the figure on the left, «Ver Nutrición ›» on the right"
    assert caja_cifra["y"] - comida.bounding_box()["y"] < 40, "the figure is the first line of the card"
    barra = comida.locator(".barra-hoy").bounding_box()
    assert barra["y"] >= caja_cifra["y"] + caja_cifra["height"] - 1, "the bar under the figure"
    expect(p.locator("#hoy-macros-barras .macro-fila")).to_have_count(3)
    assert "pasado" not in (comida.get_attribute("class") or "")
    _sin_scroll(p, ancho, f"comida-{tema}-{ancho}")
    assert p.evaluate(_CONTRASTE) == []
    comida.scroll_into_view_if_needed()
    capturar(p, f"180-comida-{tema}-{ancho}")
    cifra.click()  # tapping the food still opens its detail
    expect(p.locator("#hoy-macros-semanas")).to_be_visible()
    expect(p.locator("#hoy-macros-semanas .macro-semana")).to_have_count(8)
    ver.click()  # and «Ver Nutrición ›» still takes to Nutrición
    expect(p).to_have_url(re.compile(r"#dia$"))


def test_comida_pasada_en_rojo(servidor, abrir, capturar):  # R1 · C-734
    _semanas(servidor, kcal=None)
    p = _abrir(abrir, servidor)
    objetivo = _objetivo(p)
    _comer(servidor, objetivo + 150)
    p.reload()
    comida = p.locator("#hoy-comida")
    cifra = comida.locator(".grande-hoy")
    expect(cifra).to_have_text(f"{_miles(objetivo + 150)} de {_miles(objetivo)} kcal")
    expect(comida).to_have_class(re.compile(r"\bpasado\b"))
    peligro = p.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--peligro').trim()")
    assert peligro, "no --peligro"
    rojo = p.evaluate(f"(() => {{ const e = document.createElement('span'); e.style.color = '{peligro}';"
                      " document.body.append(e); const c = getComputedStyle(e).color; e.remove(); return c; })()")
    expect(comida.locator(".cifra")).to_have_css("color", rojo)
    _misma_linea(cifra, comida.locator("a.ver-mas"))
    capturar(p, "180-comida-pasada-claro")


# -- R2, R3 · R-566, R-567, C-735, C-736, C-739: «Gimnasio 1 h 19 · 1 sesión» and «Total 3 h 13» --------------------

@TEMAS
@ANCHOS
def test_gimnasio_con_tiempo_y_total(servidor, abrir, capturar, tema, ancho):  # R2, R3 · row 3
    _semanas(servidor)
    p = _abrir(abrir, servidor, tema, ancho)
    filas = _filas(p)
    expect(filas.locator(".nombre-deporte")).to_have_text(DEPORTES)
    expect(filas.locator(".valor-deporte")).to_have_text(ESTA)
    expect(_total(p)).to_have_count(1)
    expect(_total(p).locator(".nombre-deporte")).to_have_text("Total")
    expect(_total(p).locator(".valor-deporte")).to_have_text("3 h 13")
    caja_total = _total(p).locator(".valor-deporte").bounding_box()
    caja_gym = filas.nth(3).locator(".valor-deporte").bounding_box()
    assert caja_total["y"] > caja_gym["y"], "the total under the four sports"
    for i in range(4):
        expect(filas.nth(i).locator(".barra-deporte")).to_be_visible()
    _sin_scroll(p, ancho, f"semana-{tema}-{ancho}")
    assert p.evaluate(_CONTRASTE) == []
    p.locator("#hoy-semana-plan .semana-hoy").scroll_into_view_if_needed()
    capturar(p, f"180-esta-semana-{tema}-{ancho}")


def test_semana_vacia_cero_min(servidor, abrir):  # R2, R3 · «0 min», «Total 0 min»
    servidor.hoy = LUNES
    servidor.ahora = datetime(2026, 10, 19, 8, 0)
    p = _abrir(abrir, servidor)
    expect(_filas(p).locator(".valor-deporte")).to_have_text(["0 min"] * 4)
    expect(_total(p).locator(".valor-deporte")).to_have_text("0 min")
    expect(p.locator("#hoy-semana-plan .semana-hoy")).not_to_contain_text("sesiones")


# -- R4 · R-568, C-737, C-738: ‹ the week before with its times and total; › none; back, this week's --------------

@TEMAS
def test_semana_pasada_con_sus_tiempos(servidor, abrir, capturar, tema):  # R4 (portante) · rows 4, 5
    _semanas(servidor)
    p = _abrir(abrir, servidor, tema, 375)
    pie = p.locator("#hoy-semana-pie")
    linea = p.locator("#hoy-semana-plan-linea")
    expect(_total(p).locator(".valor-deporte")).to_have_text("3 h 13")
    p.locator("#hoy-semana-plan-anterior").click()
    expect(linea).to_contain_text("12–18 oct")
    expect(pie).to_be_visible()
    expect(_filas(p).locator(".valor-deporte")).to_have_text(PASADA)
    expect(_total(p).locator(".valor-deporte")).to_have_text("3 h 35")
    for i in range(4):
        expect(_filas(p).nth(i).locator(".barra-deporte")).to_be_visible()
    llenos = _filas(p).evaluate_all("fs => fs.map((f) => { const pista = f.querySelector('.barra-deporte');"
                                    " return pista.querySelector('span').getBoundingClientRect().width"
                                    " / pista.getBoundingClientRect().width; })")
    assert llenos[3] == pytest.approx(1, abs=0.01) and llenos[2] == pytest.approx(50 / 125, abs=0.02), llenos
    p.locator("#hoy-semana-plan .semana-hoy").scroll_into_view_if_needed()
    capturar(p, f"180-semana-pasada-{tema}-375")
    p.locator("#hoy-semana-plan-siguiente").click()  # back to this week: this week's
    expect(linea).to_contain_text("19–25 oct")
    expect(pie).to_be_visible()
    expect(_filas(p).locator(".valor-deporte")).to_have_text(ESTA)
    expect(_total(p).locator(".valor-deporte")).to_have_text("3 h 13")
    p.locator("#hoy-semana-plan-siguiente").click()  # the one that comes: its days, no times nor total
    expect(linea).to_contain_text("26 oct")
    expect(p.locator("#hoy-semana-plan .dia-semana-plan")).to_have_count(7)
    expect(pie).to_be_hidden()


def test_semana_pasada_que_no_carga(servidor, abrir):  # R4: the notice of always, no old times mixed
    _semanas(servidor)
    p = _abrir(abrir, servidor)
    p.route(re.compile(r".*/api/hoy/semana\?.*"), lambda ruta: ruta.fulfill(status=500, json={"error": "no"}))
    p.locator("#hoy-semana-plan-anterior").click()
    expect(p.locator("#hoy-semana-plan-aviso")).to_have_text("No he podido cargar esa semana.")
    expect(p.locator("#hoy-semana-pie")).to_be_hidden()
