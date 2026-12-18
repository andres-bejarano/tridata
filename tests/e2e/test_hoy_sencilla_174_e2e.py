"""Unit 174 (REC-89 of `ver-dia-movil`) in a real Chromium, light and dark, at 390 and 360 px: Hoy sencilla, with the
week in sight.

Plans: R-537..R-545 · C-704..C-712, C-718 (and R-502, R-507, R-508, R-373, still in force). R1..R10 of the unit; the
rows 1-8 of «Cómo lo pruebas tú». The server's «today» is Thursday 2026-10-22 (the week of 19 to 25/10): Monday an
Easy Run done and an Easy Bike moved there from Wednesday and done («cambiada» for Fitness › Plan), Tuesday «Series»
not done and a ride of 74′ out of the plan, Wednesday nothing, today a gym to do, Saturday an Easy Run to come. On top
«Cómo llegas» with one line of weight and pulse and no hour of Garmin; then «Comida» in little room; then «Esta
semana» always open, a ✓ on what was done (also the changed and the out of the plan, never said as such), «descanso»
on the days without anything, and under the days the movement of the day and the totals by sport. No «Entreno de hoy»
and no «Ayer». Invented data only; Garmin is a `MagicMock`.

Unit 178 (REC-91; R-550..R-554): the weight and the pulse go to the line of the title of «Cómo llegas» («Cómo llegas ·
72,4 kg · 55 ppm», no change in 14 days, nothing under the rings); no movement of the day and no race in Hoy; each
sport with its time and km (gym, its sessions), never «N de M». The tests below check that where it is now.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402
from test_hoy_completa_120_e2e import _CONTRASTE, _abrir_hoy  # noqa: E402

from tridata.models import Activity, DailyStats  # noqa: E402
from tridata.nutricion import Alimento  # noqa: E402
from tridata.plan import Planes  # noqa: E402

LUNES = date(2026, 10, 19)
JUEVES = date(2026, 10, 22)
TEMAS = pytest.mark.parametrize("tema", ["claro", "oscuro"])
ANCHOS = pytest.mark.parametrize("ancho", [390, 360])
NUNCA = ("fuera del plan", "cambiada", "Entreno de hoy", "Ayer", "sincronizado a las")


def dia(n: int) -> str:
    return (LUNES + timedelta(days=n)).isoformat()


def actividad(ident: str, n: int, tipo: str, minutos: int) -> Activity:
    return Activity(activity_id=ident, activity_date=LUNES + timedelta(days=n), activity_type=tipo,
                    name=f"Actividad inventada {ident}", duration_seconds=minutos * 60,
                    moving_duration_seconds=minutos * 60,
                    distance_meters=minutos * 200.0 if tipo != "strength_training" else None,
                    start_time_local=f"{dia(n)} 18:30:00")


SESIONES = [(dia(-7), "Rodaje 45′", []), (dia(0), "Rodaje suave 40′", ["40' suave"]),
            (dia(1), "Series 5×1 km", ["5×1000 a 4:00"]), (dia(2), "Bici suave 60′", ["60' Z2"]),
            (dia(3), "Fuerza", []), (dia(5), "Rodaje 45′", []), (dia(8), "Rodaje 45′", [])]


def _plan(servidor) -> None:
    planes = Planes(servidor.db)
    ident = planes.crear({
        "nombre": "plan inventado",
        "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón inventado", "fecha": "2026-12-06", "objetivo": "2:59",
                      "estado": "", "principal": True}],
        "semanas": [{"apartado": 1, "n": n + 2, "desde": dia(7 * n), "hasta": dia(7 * n + 6),
                     "previsto_s": 6 * 3600, "clave": "", "hecho_plan_s": None, "hecho_plan_km": None}
                    for n in (-1, 0, 1)],
        "sesiones": [{"apartado": 1, "fecha": f, "titulo": t, "bloques": b, "clave": False} for f, t, b in SESIONES]},
        datetime(2026, 10, 1, 9, 0))
    # the coach moved Wednesday's bike to Monday (C-718: the plan changes during the week)
    bici = next(s["id"] for s in planes.sesiones_entre(ident, LUNES, LUNES + timedelta(days=6))
                if s["titulo"].startswith("Bici"))
    planes.mover_sesion(bici, dia(0), LUNES)


def _semana(servidor, *, con_plan: bool = True, pasos: bool = True) -> None:
    servidor.hoy = JUEVES
    servidor.ahora = datetime(2026, 10, 22, 10, 0)
    if con_plan:
        _plan(servidor)
    servidor.store.save_activities([actividad("lun", 0, "running", 40), actividad("lun-bici", 0, "road_biking", 65),
                                    actividad("mar-bici", 1, "road_biking", 74), actividad("pasada", -7, "running", 45)])
    if pasos:
        servidor.store.save_daily_stats(DailyStats(stat_date=JUEVES, steps=7900, resting_hr=55))
    servidor.pesos.apuntar(JUEVES - timedelta(days=14), 70.0, hoy=JUEVES)
    servidor.pesos.apuntar(JUEVES, 72.4, hoy=JUEVES)
    servidor.sync_de_prueba(datetime(2026, 10, 22, 8, 5))
    servidor.dia_de_prueba()


def _abrir(abrir, servidor, tema="claro", ancho=390):
    p = _abrir_hoy(abrir, servidor, tema=tema)
    p.set_viewport_size({"width": ancho, "height": 844})
    return p


def _filas(p):
    return p.locator("#hoy-semana-plan .dia-semana-plan")


def _piezas(p, n: int):
    return _filas(p).nth(n).locator(".sesion-semana-plan")


def _api(p) -> dict:
    return p.evaluate("fetch('/api/hoy').then((r) => r.json())")


def _una_linea(locator, que: str) -> None:
    alto = locator.bounding_box()["height"]
    renglon = locator.evaluate("e => parseFloat(getComputedStyle(e).fontSize) * 1.8")
    assert alto < renglon, f"{que}: in two lines ({alto}px)"
    assert locator.evaluate("e => e.scrollWidth <= e.clientWidth + 1"), f"{que}: cut"


def _sin_scroll(p, ancho: int, que: str) -> None:
    assert p.evaluate("document.documentElement.scrollWidth") <= ancho, f"{que}: horizontal scroll"


# -- R3, R4, R7, R10 · C-706, C-707, C-710, C-718: the week open, the ✓ and «descanso» ------------------------------

@TEMAS
@ANCHOS
def test_semana_abierta_con_lo_hecho(servidor, abrir, capturar, tema, ancho):  # R3 (portante), R4, R7, R10 · rows 2, 5
    _semana(servidor)
    p = _abrir(abrir, servidor, tema, ancho)
    hoy = p.locator("section#hoy")
    expect(p.locator("#hoy-entreno")).to_have_count(0)  # R3: no «Entreno de hoy»
    expect(p.locator("#hoy-ayer")).to_have_count(0)  # R7: no «Ayer»
    linea = p.locator("#hoy-semana-plan-linea")
    expect(linea).to_have_text("19–25 oct · 3 de 5")  # P-20261217-b7d9b4a4: only the dates
    expect(linea).not_to_have_attribute("aria-expanded", re.compile(".*"))  # no folding: always open
    filas = _filas(p)
    expect(filas).to_have_count(7)  # open on load, without any tap
    expect(filas.first).to_be_visible()
    expect(filas.locator(".letra-dia")).to_have_text(list("LMXJVSD"))
    expect(_piezas(p, 0)).to_have_text(["Easy Run ✓ hecho", "Easy Bike ✓ hecho"])  # done, and done though moved
    expect(_piezas(p, 1)).to_have_text(["Series", "Bici 1h14 ✓ hecho"])  # not done: no mark; out of the plan: ✓
    expect(_piezas(p, 2)).to_have_text(["descanso"])
    expect(_piezas(p, 3)).to_have_text(["Gym"])
    expect(_piezas(p, 4)).to_have_text(["descanso"])
    expect(_piezas(p, 5)).to_have_text(["Easy Run"])
    expect(_piezas(p, 6)).to_have_text(["descanso"])
    expect(filas.nth(3)).to_have_class(re.compile(r"\bhoy\b"))  # today marked
    expect(filas.nth(3).locator(".ir-dia")).to_have_attribute("aria-current", "date")
    expect(p.locator("#hoy-semana-plan .dia-semana-plan.hoy")).to_have_count(1)
    expect(p.locator("#hoy-semana-plan s")).to_have_count(0)  # nothing struck through (C-707)
    for frase in NUNCA:
        expect(hoy).not_to_contain_text(frase)
    expect(p.locator("#hoy-semana-plan-anterior")).to_be_visible()  # R-507: the arrows, always
    expect(p.locator("#hoy-semana-plan-siguiente")).to_be_visible()
    for i in range(7):  # R10: no line of the week broken in two nor cut
        _una_linea(filas.nth(i).locator(".sesiones-semana-plan"), f"día {i}")
        assert filas.nth(i).bounding_box()["height"] >= 44
    _una_linea(p.locator("#hoy-semana-plan-linea .texto-semana"), "cabecera")
    _sin_scroll(p, ancho, f"semana-{tema}-{ancho}")
    assert p.evaluate(_CONTRASTE) == []
    p.locator("#hoy-semana-plan").scroll_into_view_if_needed()
    capturar(p, f"174-semana-{tema}-{ancho}")
    capturar(p, f"174-hoy-completa-{tema}-{ancho}", completa=True)


def test_flechas_y_la_semana_siguiente(servidor, abrir):  # R3 · R-507
    _semana(servidor)
    p = _abrir(abrir, servidor)
    linea = p.locator("#hoy-semana-plan-linea")
    p.locator("#hoy-semana-plan-anterior").click()
    expect(linea).to_have_text("12–18 oct · 2 de 1")  # P-20261217-b7d9b4a4: only the dates
    expect(_piezas(p, 0)).to_have_text(["Easy Run ✓ hecho"])
    expect(_piezas(p, 6)).to_have_text(["Natación 40′ ✓ hecho"])  # out of the plan: a ✓ and nothing else
    expect(p.locator("#hoy-semana-pie")).to_be_visible()  # unit 180 (R-568): the week before, its own totals
    expect(p.locator("#hoy-semana-plan .semana-hoy .fila-deporte").first).to_contain_text("40 min")
    expect(p.locator("#hoy-semana-plan-anterior")).to_be_disabled()
    p.locator("#hoy-semana-plan-siguiente").click()
    expect(linea).to_have_text("19–25 oct · 3 de 5")  # P-20261217-b7d9b4a4: only the dates
    expect(p.locator("#hoy-semana-pie")).to_be_visible()
    p.locator("#hoy-semana-plan-siguiente").click()
    expect(linea).to_have_text("26 oct–1 nov · 0 de 1")  # P-20261217-b7d9b4a4: only the dates
    expect(_piezas(p, 1)).to_have_text(["Easy Run"])
    expect(_piezas(p, 0)).to_have_text(["descanso"])


# -- R5 · C-708 → unit 178 (R-551, R-552): the totals by sport in the same card, no movement of the day ---------------

def test_movimiento_y_totales_dentro_de_la_semana(servidor, abrir, capturar):  # R5 · row 8 → 178 R-551, R-552
    _semana(servidor)
    p = _abrir(abrir, servidor)
    tarjeta = p.locator("#hoy-semana-plan")
    expect(p.locator("#hoy-semana")).to_have_count(0)  # no second card «Esta semana»
    expect(tarjeta.locator("#hoy-movimiento")).to_have_count(0)  # unit 178 (R-551)
    expect(p.locator("section#hoy")).not_to_contain_text("Movimiento del día")
    filas = tarjeta.locator(".semana-hoy .fila-deporte")
    expect(filas.locator(".nombre-deporte")).to_have_text(["Natación", "Bici", "Carrera", "Gimnasio"])
    expect(filas.nth(1)).to_contain_text("2 h 19")
    expect(filas.nth(2)).to_contain_text("8 km")
    expect(filas.nth(2)).to_contain_text("40 min")  # unit 178 (R-552): its time, not «1 de 3»
    expect(filas.nth(3).locator(".valor-deporte")).to_have_text("0 min")  # unit 180 (R-566); not «0 de 1»
    expect(tarjeta.locator(".semana-hoy")).not_to_contain_text(re.compile(r"\d+ de \d+"))
    assert tarjeta.locator(".semana-hoy").bounding_box()["y"] > _filas(p).last.bounding_box()["y"], "under the days"
    tarjeta.scroll_into_view_if_needed()
    capturar(p, "174-totales-claro")


# -- R6 · C-709: a day with something done → its analysis; without anything done → that day in Fitness › Plan --------

def test_tocar_un_dia(servidor, abrir, ir_a):  # R6 · rows 6, 7
    _semana(servidor)
    p = _abrir(abrir, servidor)
    _filas(p).nth(0).locator(".letra-dia").click()  # Monday: done → the analysis of that run
    expect(p).to_have_url(f"{servidor.url}/#fitness/semanas/{dia(0)}/lun")
    expect(p.locator('#fitness-semana-lista button.actividad-semana[data-id="lun"]')).to_have_attribute(
        "aria-expanded", "true")
    ir_a(p, "hoy")
    _filas(p).nth(1).locator(".numero-dia").click()  # Tuesday: the ride out of the plan was done
    expect(p).to_have_url(f"{servidor.url}/#fitness/semanas/{dia(0)}/mar-bici")
    ir_a(p, "hoy")
    _filas(p).nth(0).locator(".sesion-semana-plan", has_text="Easy Bike").click()  # each training done, its own
    expect(p).to_have_url(f"{servidor.url}/#fitness/semanas/{dia(0)}/lun-bici")
    ir_a(p, "hoy")
    _filas(p).nth(3).locator(".letra-dia").click()  # Thursday (today): nothing done → that day in Fitness › Plan
    expect(p).to_have_url(f"{servidor.url}/#fitness/plan")
    expect(p.locator(f'#plan-semana .dia-plan[data-fecha="{dia(3)}"]')).to_be_in_viewport()


# -- R10 · R6: without a plan in course, what was done with ✓ and «descanso»; strength opens its session --------------

@TEMAS
def test_sin_plan_y_la_fuerza(servidor, abrir, capturar, tema):  # R10, R6
    servidor.hoy = JUEVES
    servidor.store.save_activities([actividad("lun", 0, "running", 40), actividad("gym-mie", 2, "strength_training", 45)])
    servidor.dia_de_prueba()
    p = _abrir(abrir, servidor, tema)
    expect(p.locator("#hoy-semana-plan-linea")).to_have_text("19–25 oct · 2 entrenos")  # P-20261217-b7d9b4a4: only the dates
    expect(_piezas(p, 0)).to_have_text(["Carrera 40′ ✓ hecho"])
    expect(_piezas(p, 2)).to_have_text(["Fuerza 45′ ✓ hecho"])
    for n in (1, 3, 4, 5, 6):
        expect(_piezas(p, n)).to_have_text(["descanso"])
    expect(p.locator("section#hoy")).not_to_contain_text("fuera del plan")
    p.locator("#hoy-semana-plan").scroll_into_view_if_needed()
    capturar(p, f"174-sin-plan-{tema}")
    _filas(p).nth(2).locator(".letra-dia").click()  # strength: its session (unit 162)
    expect(p).to_have_url(f"{servidor.url}/#fitness/fuerza/{dia(2)}/gym-mie")


def test_semana_vacia_dice_descanso_y_sin_entrenos(servidor, abrir):  # R10
    servidor.hoy = JUEVES
    p = _abrir(abrir, servidor)
    expect(p.locator("#hoy-semana-plan-linea")).to_have_text("19–25 oct · sin entrenos")  # P-20261217-b7d9b4a4: only the dates
    expect(_filas(p).locator(".sesion-semana-plan")).to_have_text(["descanso"] * 7)


# -- R1, R2 · C-704, C-705 → unit 178 (R-550): weight and pulse in the title of «Cómo llegas», no hour of Garmin ------

@TEMAS
def test_como_llegas_una_linea(servidor, abrir, capturar, tema):  # R1 · row 1
    _semana(servidor)
    p = _abrir(abrir, servidor, tema)
    tarjeta = p.locator("#hoy-como-llegas")
    expect(tarjeta.locator(".anillo")).to_have_count(3)
    linea = tarjeta.locator(".cab-hoy h2")
    expect(linea).to_have_text("Cómo llegas · 72,4 kg · 55 ppm")  # unit 178 (R-550)
    expect(p.locator("#hoy-llegas-linea")).to_have_count(0)  # nothing under the rings
    _una_linea(linea, "peso y pulso")
    expect(p.locator("#hoy-actualizar")).to_have_text("↻ Actualizar Garmin")
    expect(p.locator("#hoy-garmin-hora")).to_have_count(0)
    expect(tarjeta).not_to_contain_text("sincronizado")
    expect(p.locator("#hoy-garmin-aviso")).to_be_hidden()  # all fine: nothing about Garmin
    tarjeta.scroll_into_view_if_needed()
    capturar(p, f"174-como-llegas-{tema}")
    p.locator("#hoy-peso").click()  # the weight still takes to Balance
    expect(p).to_have_url(re.compile(r"#balance$"))


def test_como_llegas_sin_peso_y_sin_pulso(arrancar, abrir):  # R1
    sin_peso = arrancar()
    sin_peso.hoy = JUEVES
    sin_peso.store.save_daily_stats(DailyStats(stat_date=JUEVES, steps=7900, resting_hr=55))
    p = _abrir(abrir, sin_peso)
    expect(p.locator("#hoy-como-llegas .cab-hoy h2")).to_have_text("Cómo llegas · 55 ppm")  # unit 178 (R-550)
    expect(p.locator("#hoy-peso")).to_be_hidden()
    sin_pulso = arrancar()
    _semana(sin_pulso, pasos=False)
    p = _abrir(abrir, sin_pulso)
    expect(p.locator("#hoy-como-llegas .cab-hoy h2")).to_have_text("Cómo llegas · 72,4 kg")  # unit 178 (R-550)


def test_garmin_sin_sincronizar_sigue_avisando(servidor, abrir, capturar):  # R2 · C-705
    _semana(servidor)
    servidor.store.marcar_sync_ok(datetime(2026, 10, 19, 8, 5))  # three days without a good sync
    p = _abrir(abrir, servidor)
    aviso = p.locator("#hoy-como-llegas #hoy-garmin-aviso")
    expect(aviso).to_be_visible()
    expect(aviso).to_contain_text("Garmin no se ha sincronizado desde")
    p.locator("#hoy-como-llegas").scroll_into_view_if_needed()
    capturar(p, "174-garmin-aviso-claro")


# -- R8, R9 · C-711, C-712: «Comida» in little room; tapping it opens the detail -------------------------------------

def _comer(servidor, dia_, kcal, p=None, h=None, g=None) -> None:
    servidor.registro.guardar([Alimento(nombre="Comida inventada", dia=dia_, cantidad=1, unidad="ración", kcal=kcal,
                                        proteina_g=p, hidratos_g=h, grasa_g=g)],
                              hoy=servidor.hoy, texto="comida inventada", sin_cambios=True)


def _con_bici_y_peso(servidor) -> None:
    hoy = servidor.hoy
    servidor.pesos.apuntar(hoy - timedelta(days=30), 70, hoy=hoy)
    servidor.store.save_activities([Activity(activity_id="bici-hoy", activity_date=hoy, activity_type="road_biking",
                                             name="Bici inventada", duration_seconds=5400)])


def _fila(p, nombre: str):
    return p.locator("#hoy-macros-barras .macro-fila", has_text=nombre)


@TEMAS
@ANCHOS
def test_comida_compacta(servidor, abrir, capturar, tema, ancho):  # R8 · C-711 · rows 3, 4
    _con_bici_y_peso(servidor)
    _comer(servidor, servidor.hoy, 1000, 95, 300, 1000 * 0.22 / 9)
    p = _abrir(abrir, servidor, tema, ancho)
    comida = p.locator("#hoy-comida")
    datos = _api(p)
    objetivo = f"{round(datos['comida']['objetivo_kcal']):,}".replace(",", ".")
    expect(comida.locator(".grande-hoy")).to_have_text(f"1.000 de {objetivo} kcal")
    expect(comida.locator(".barra-hoy")).to_be_visible()
    expect(p.locator("#hoy-macros-barras .macro-fila .nombre-macro")).to_have_text(["Proteína", "Hidratos", "Grasa"])
    expect(_fila(p, "Proteína").locator(".cifra-macro")).to_have_text("95 g")
    expect(_fila(p, "Hidratos").locator(".cifra-macro")).to_have_text("300 g")
    expect(_fila(p, "Grasa").locator(".cifra-macro")).to_have_text("24 g")
    expect(p.locator("#hoy-macros-barras .barra-macro")).to_have_count(3)
    expect(p.locator("#hoy-macros-barras .franja-macro")).to_have_count(2)  # the band of the objective (R-502)
    expect(p.locator("#hoy-macros-barras .marca-macro")).to_have_count(1)  # the fat's minimum
    for frase in ("Macros", "sin macros", "objetivo", "Ayer"):
        expect(comida).not_to_contain_text(frase)  # the detail is closed: none of that in sight
    for i in range(3):
        _una_linea(p.locator("#hoy-macros-barras .cifra-macro").nth(i), f"macro {i}")
    _sin_scroll(p, ancho, f"comida-{tema}-{ancho}")
    assert p.evaluate(_CONTRASTE) == []
    comida.scroll_into_view_if_needed()
    capturar(p, f"174-comida-{tema}-{ancho}")
    comida.locator(".grande-hoy").click()  # tapping the food opens its detail in place
    detalle = p.locator("#hoy-macros-semanas")
    expect(detalle).to_be_visible()
    expect(p.locator("section#hoy")).to_be_visible()
    expect(detalle.locator(".macro-semana")).to_have_count(8)  # the 8 weeks (R-278)
    expect(detalle).to_contain_text("112–140 g")  # the objectives, in the detail
    detalle.scroll_into_view_if_needed()
    capturar(p, f"174-comida-detalle-{tema}-{ancho}")
    comida.locator(".grande-hoy").click()
    expect(detalle).to_be_hidden()
    comida.locator(".ver-mas").click()  # «Ver Nutrición ›» still takes to Día
    expect(p.locator("section#dia")).to_be_visible()


def test_comida_bajo_el_80_con_barras_y_el_aviso_en_el_detalle(servidor, abrir, capturar):  # R9 · C-712
    _con_bici_y_peso(servidor)
    _comer(servidor, servidor.hoy, 480, 40, 50, 13)
    for _ in range(12):
        _comer(servidor, servidor.hoy, 1520 / 12)
    p = _abrir(abrir, servidor)
    expect(p.locator("#hoy-macros-barras .barra-macro")).to_have_count(3)  # always the bars
    expect(_fila(p, "Proteína").locator(".cifra-macro")).to_have_text("40 g")
    expect(_fila(p, "Hidratos").locator(".cifra-macro")).to_have_text("50 g")
    expect(_fila(p, "Grasa").locator(".cifra-macro")).to_have_text("13 g")
    aviso = p.locator("#hoy-macros-aviso")
    expect(aviso).to_be_hidden()  # in the detail, closed
    p.locator("#hoy-comida .grande-hoy").click()
    expect(aviso).to_be_visible()
    expect(aviso).to_have_text("Macros de solo el 24 % de lo comido · 12 alimentos sin macros: pídeselos al equipo")
    capturar(p, "174-comida-bajo-80-claro", completa=True)


def test_comida_sin_peso_sin_franja(servidor, abrir):  # R9
    _comer(servidor, servidor.hoy, 1300, 80, 150, 40)
    p = _abrir(abrir, servidor)
    expect(_fila(p, "Proteína").locator(".cifra-macro")).to_have_text("80 g")
    expect(_fila(p, "Hidratos").locator(".cifra-macro")).to_have_text("150 g")
    expect(p.locator("#hoy-macros-barras .franja-macro")).to_have_count(0)
    expect(p.locator("#hoy-comida")).not_to_contain_text("g/kg")
    p.locator("#hoy-comida .grande-hoy").click()
    expect(p.locator("#hoy-macros-semanas")).to_contain_text("apunta tu peso para verlo en gramos")


# -- the order of Hoy, top to bottom --------------------------------------------------------------------------------

def test_orden_de_hoy(servidor, abrir):  # R1, R3, R5, R8: Cómo llegas · Comida · Esta semana (178: no race)
    _semana(servidor)
    p = _abrir(abrir, servidor)
    ys = [p.locator(s).bounding_box()["y"] for s in ("#hoy-como-llegas", "#hoy-comida", "#hoy-semana-plan")]
    assert ys == sorted(ys), ys
    expect(p.locator("#hoy-carrera")).to_have_count(0)  # unit 178 (R-554): no race in Hoy
