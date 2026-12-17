"""Unit 167 (REC-85 of `ver-dia-movil`, plans v70) in a real Chromium at 390 × 844 (and 360), light and dark: Hoy more
compact.

- R1..R5 (R-503, R-400, R-98, G-93 · C-635..C-638, C-503..C-505, C-139, E2E-3): «Entreno de hoy» folded in one or two
  lines, its detail unfolded in place by tapping it; «Ver plan ›»/«Ver Fitness ›» still navigates, the card does not.
- R6 (R-504, C-639): «Movimiento del día» in its line inside the card, also folded.
- R7, R8 (R-505, G-88 · C-640..C-642): the line «Ayer» and its jump to that day in Fitness › Plan.
- R9 (R-497, R-498 · C-624..C-626): the weight inside «Cómo llegas», taking to Balance.
- R10 (R-496, R-498 · C-622, C-623, E2E-39): «Próxima carrera» folded at the end.
- R11, R12 (R-372, R-502, R-274, R-277 · C-472, C-632..C-634, S-147, C-627): the macros in rows with the band of their
  objective; the order of Hoy; 390 and 360 px; light and dark.

Unit 174 (REC-89, plans v71; R-503, R-504, R-505, R-372, R-502, R-277 changed on 2026-12-17): «Entreno de hoy» and
«Ayer» are gone — today and yesterday are their lines in «Esta semana» (R-539, R-540, R-542, R-543), the movement is a
line of that card (R-541), the weight and the pulse share one line («78,4 kg · −0,6 en 14 d», R-537) and each macro
says only its grams with its bar, always (R-544, R-545). Each test keeps its case (foreseen, done, several, kcal that
did not arrive, nothing, yesterday…) and checks it where it is now; the race (R-496, R-498) does not change.

Every value is invented (the server's «today» is Wednesday 21/10/2026, `conftest.HOY`; Garmin is a `MagicMock`).
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402
from test_hoy_completa_120_e2e import _CONTRASTE, _abrir_hoy, _sin_scroll  # noqa: E402

from tridata.models import Activity, DailyStats  # noqa: E402
from tridata.nutricion import Alimento  # noqa: E402
from tridata.plan import Planes  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py, a Wednesday
AYER = HOY - timedelta(days=1)
LUNES = HOY - timedelta(days=2)
TEMAS = pytest.mark.parametrize("tema", ["claro", "oscuro"])
SERIES = ["20′ suave", *["5′ a 4:05", "2′ rec"] * 3, "15′ suave"]
VALENCIA = "2026-11-13"  # 23 days after HOY


def _plan(servidor, sesiones=None, *, carrera: str = VALENCIA, al_garmin: str | None = "Series 3×5′") -> None:
    """The plan in course this week: today «Series 3×5′» (in the Garmin) unless `sesiones` says otherwise, and the
    Maratón de Valencia on `carrera`."""
    sesiones = sesiones if sesiones is not None else [(LUNES, "Rodaje 40′", ["40' suave"]),
                                                      (HOY, "Series 3×5′", SERIES)]
    planes = Planes(servidor.db)
    ident = planes.crear({
        "nombre": "plan inventado", "apartados": [{"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón de Valencia", "fecha": carrera, "objetivo": "2:59",
                      "estado": "pendiente", "principal": True}],
        "semanas": [{"apartado": 0, "n": 1, "desde": LUNES.isoformat(), "hasta": (LUNES + timedelta(days=6)).isoformat(),
                     "previsto_s": 18000, "clave": "series", "hecho_plan_s": None, "hecho_plan_km": None}],
        "sesiones": [{"apartado": 0, "fecha": d.isoformat(), "titulo": t, "bloques": b, "clave": False}
                     for d, t, b in sesiones],
        "nutricion": [], "incidencias": [], "notas": []}, datetime(2026, 10, 1, 9))
    if al_garmin:
        (s,) = [s for s in planes.sesiones_garmin(ident, HOY, HOY) if s["titulo"] == al_garmin]
        planes.marcar_garmin(s["id"], 123, 456, datetime(2026, 10, 20, 9), "texto")


def _act(ident, tipo, nombre, minutos, kcal, *, dia=HOY, km=None, pulso=None):
    return Activity(activity_id=ident, activity_date=dia, activity_type=tipo, name=nombre,
                    duration_seconds=minutos * 60, moving_duration_seconds=minutos * 60, calories=kcal,
                    distance_meters=km * 1000 if km else None, avg_hr=pulso)


def _ayer(servidor) -> None:
    """Yesterday a run of 45′ (420 kcal) and a commute by bike of 25′."""
    servidor.store.save_activities([_act("ayer-carrera", "running", "Rodaje inventado", 45, 420, dia=AYER, km=9),
                                    _act("ayer-bici", "cycling", "Al trabajo", 25, 160, dia=AYER, km=6)])


def _pesos(servidor) -> None:
    for hace in range(21):
        servidor.pesos.apuntar(HOY - timedelta(days=hace), 79.0 if hace >= 14 else (78.7 if hace >= 7 else 78.4),
                               hoy=HOY)


def _comer(servidor, kcal, p=None, h=None, g=None) -> None:
    servidor.registro.guardar([Alimento(nombre="Comida inventada", dia=HOY, cantidad=1, unidad="ración", kcal=kcal,
                                        proteina_g=p, hidratos_g=h, grasa_g=g)],
                              hoy=HOY, texto="comida inventada", sin_cambios=True)


def _todo(servidor) -> None:
    """What «Cómo lo pruebas tú» describes: «Series 3×5′» foreseen today, yesterday a run and a commute, the weights
    of three weeks, the Maratón de Valencia in the plan and food with its macros."""
    _plan(servidor)
    _ayer(servidor)
    _pesos(servidor)
    _comer(servidor, 1400, 95, 190, 48)


def _fila(p, fecha: str):
    """Unit 174: the line of a day in «Esta semana» (always open)."""
    return p.locator(f'#hoy-semana-plan .dia-semana-plan[data-fecha="{fecha}"]')


def _hoy(p):
    return _fila(p, HOY.isoformat())


def _piezas(loc):
    return loc.locator(".sesion-semana-plan")


def _sin_scroll_a(p, ancho: int, pantalla: str) -> None:
    real = p.evaluate("document.documentElement.scrollWidth")
    assert real <= ancho, f"{pantalla}: horizontal scroll ({real}px)"


def _una_linea(loc) -> None:
    alto, letra = loc.evaluate("e => [e.getBoundingClientRect().height, parseFloat(getComputedStyle(e).fontSize)]")
    assert alto < letra * 1.9, f"more than one line ({alto}px for {letra}px)"


def _toque_44(loc) -> None:
    """Unit 174: the weight is a link inside the line of «Cómo llegas»: its touch area (its ::after) is 44 px tall."""
    assert loc.evaluate("e => parseFloat(getComputedStyle(e, '::after').height)") >= 44


# -- R1, R5 (portante) · C-635, C-503 → unit 174 (R-539, R-542): today's line, and its detail in Fitness › Plan ---------

@TEMAS
def test_entreno_previsto_plegado_y_desplegado(servidor, abrir, capturar, tema):  # R1, R5 · C-635, C-503, C-139
    _todo(servidor)
    p = _abrir_hoy(abrir, servidor, tema=tema)
    expect(p.locator("#hoy-entreno, #hoy-entreno-resumen")).to_have_count(0)  # unit 174 (R-539)
    hoy = _hoy(p)
    expect(_piezas(hoy)).to_have_text(["Series"])  # foreseen: the short name, no mark
    _una_linea(hoy.locator(".sesiones-semana-plan"))
    expect(p.locator("#hoy-semana-plan .tira")).to_have_count(0)
    capturar(p, f"167-entreno-plegado-{tema}")

    hoy.locator(".letra-dia").click()  # nothing done today: that day in Fitness › Plan, with its blocks
    expect(p).to_have_url(f"{servidor.url}/#fitness/plan")
    expect(p.locator("#fitness-plan")).to_be_visible()
    miercoles = p.locator('#plan-semana .dia-plan[data-fecha="2026-10-21"]')
    expect(miercoles).to_be_in_viewport()
    expect(miercoles).to_contain_text("Series 3×5′")
    expect(miercoles).to_contain_text("5′ a 4:05")
    capturar(p, f"167-entreno-previsto-desplegado-{tema}")


def test_titulo_largo_se_corta_los_minutos_nunca(servidor, abrir):  # R1 · C-635 → 174 R-539, R10
    _plan(servidor, [(HOY, "Series largas de umbral en cuesta con cambios de ritmo 3×5′", SERIES)], al_garmin=None)
    p = _abrir_hoy(abrir, servidor)
    expect(_piezas(_hoy(p))).to_have_text(["Series"])  # the short name (G-92): the long title stays in the plan
    _una_linea(_hoy(p).locator(".sesiones-semana-plan"))
    expect(p.locator("section#hoy")).not_to_contain_text("Series largas de umbral")


def test_dos_y_tres_previstos(servidor, abrir):  # R1 · C-635 → 174 R-539
    _plan(servidor, [(HOY, "Series 3×5′", SERIES), (HOY, "Natación técnica", ["40' suave"])], al_garmin=None)
    p = _abrir_hoy(abrir, servidor)
    expect(_piezas(_hoy(p))).to_have_text(["Series", "Swim"])
    _una_linea(_hoy(p).locator(".sesiones-semana-plan"))


def test_gimnasio_previsto_lleva_su_boton_al_desplegar(servidor, abrir):  # R1 · unit 162 → 174 R-539, R-542
    _plan(servidor, [(HOY, "Gimnasio: pierna", [])], al_garmin=None)
    p = _abrir_hoy(abrir, servidor)
    expect(_piezas(_hoy(p))).to_have_text(["Gym"])
    expect(p.get_by_role("button", name="Abrir la sesión de fuerza ›")).to_have_count(0)  # no detail in Hoy
    _hoy(p).locator(".letra-dia").click()  # not done yet: that day in Fitness › Plan
    expect(p).to_have_url(f"{servidor.url}/#fitness/plan")
    expect(p.locator('#plan-semana .dia-plan[data-fecha="2026-10-21"]')).to_contain_text("Gimnasio: pierna")


# -- R2, R4 · C-636, C-638, C-504, C-505 → unit 174 (R-540, R-542): what was done, with a ✓ ---------------------------

@TEMAS
def test_hecho_con_previsto(servidor, abrir, capturar, tema):  # R2 · C-636, C-504
    _plan(servidor)
    servidor.store.save_activities([_act("hoy-c", "running", "Series inventadas", 45, 420, km=8.4, pulso=141)])
    p = _abrir_hoy(abrir, servidor, tema=tema)
    expect(_piezas(_hoy(p))).to_have_text(["Series ✓ hecho"])
    capturar(p, f"167-entreno-hecho-plegado-{tema}")
    _piezas(_hoy(p)).click()  # its analysis in Fitness: name, distance, pace, HR, kcal
    expect(p).to_have_url(f"{servidor.url}/#fitness/semanas/{LUNES.isoformat()}/hoy-c")
    expect(p.locator('#fitness-semana-lista button.actividad-semana[data-id="hoy-c"]')).to_have_attribute(
        "aria-expanded", "true")
    expect(p.locator("#fitness-sesion")).to_be_visible()
    capturar(p, f"167-entreno-hecho-desplegado-{tema}")


def test_hecho_sin_previsto_solo_lo_hecho(servidor, abrir):  # R2 · C-505 → 174 R-540 («Bici 1h14 ✓»)
    servidor.store.save_activities([_act("bici", "road_biking", "Salida inventada", 90, 900, km=45)])
    p = _abrir_hoy(abrir, servidor)
    expect(_piezas(_hoy(p))).to_have_text(["Bici 1h30 ✓ hecho"])
    expect(p.locator("section#hoy")).not_to_contain_text("fuera del plan")


def test_dos_y_tres_actividades(servidor, abrir):  # R2 → 174 R-540, R10
    servidor.store.save_activities([_act("a1", "running", "Rodaje", 45, 420),
                                    _act("a2", "strength_training", "Fuerza", 50, 300)])
    p = _abrir_hoy(abrir, servidor)
    expect(_piezas(_hoy(p))).to_have_text(["Carrera 45′ ✓ hecho", "Fuerza 50′ ✓ hecho"])
    servidor.store.save_activities([_act("a3", "lap_swimming", "Nado", 30, 250)])
    p = _abrir_hoy(abrir, servidor)
    expect(_piezas(_hoy(p))).to_have_count(3)  # all of them, in one line
    _una_linea(_hoy(p).locator(".sesiones-semana-plan"))


def test_kcal_que_no_han_llegado(servidor, abrir):  # R4 · G-93, G-47, C-638 → 174: the line has no kcal
    servidor.store.save_activities([_act("c", "running", "Rodaje", 45, None)])
    p = _abrir_hoy(abrir, servidor)
    expect(_piezas(_hoy(p))).to_have_text(["Carrera 45′ ✓ hecho"])
    # never «0 kcal» (not «400 kcal» of the movement line: a 0 that is not the end of another figure)
    expect(p.locator("#hoy-semana-plan")).not_to_contain_text(re.compile(r"(?<![\d.])0 kcal"))


def test_sin_nada_no_se_despliega_nada(servidor, abrir):  # R3 · C-637 → 174 R-540: «descanso»
    p = _abrir_hoy(abrir, servidor)
    expect(_piezas(_hoy(p))).to_have_text(["descanso"])
    expect(_hoy(p).locator("a.sesion-semana-plan")).to_have_count(0)  # nothing done: nothing to open
    expect(_hoy(p).locator(".ir-dia")).to_have_attribute("href", "#fitness/plan/2026-10-21")


def test_las_demas_tarjetas_siguen_navegando(servidor, abrir):  # R5 · C-139 → 174 R-544 (the food opens its detail)
    _todo(servidor)
    p = _abrir_hoy(abrir, servidor)
    p.locator("#hoy-como-llegas h2").click()
    expect(p).to_have_url(f"{servidor.url}/#fitness")
    p.locator("nav.pestanas .pestana", has_text="Hoy").click()
    expect(p.locator("section#hoy")).to_be_visible()
    p.locator("#hoy-comida h2").click()  # unit 174: tapping the food opens its detail in place
    expect(p.locator("#hoy-macros-semanas")).to_be_visible()
    expect(p.locator("section#hoy")).to_be_visible()
    p.locator("#hoy-comida .ver-mas").click()  # «Ver Nutrición ›» still takes to Día
    expect(p).to_have_url(f"{servidor.url}/#dia")


# -- R6 · C-639 → unit 174 (R-541): the movement in its line, inside «Esta semana» -------------------------------------

def test_movimiento_en_su_linea_plegado(servidor, abrir):  # R6 · R-504, C-639
    servidor.store.save_daily_stats(DailyStats(stat_date=HOY, steps=7900))
    servidor.store.save_activities([_act("bici-hoy", "cycling", "Al gimnasio", 25, 160, km=6)])
    p = _abrir_hoy(abrir, servidor)
    linea = p.locator("#hoy-semana-plan #hoy-movimiento .linea-movimiento")
    expect(linea).to_be_visible()
    expect(linea).to_contain_text(re.compile(r"Movimiento del día: 7\.900 pasos \+ bici 25 min · [\d.]+ kcal"))
    expect(p.locator("#hoy-movimiento")).to_have_count(1)  # no card apart
    expect(_piezas(_hoy(p))).to_have_text(["descanso"])  # the commute is not a training (G-88)


# -- R7, R8 · C-640..C-642 → unit 174 (R-543): no «Ayer»; yesterday is its line in «Esta semana» -----------------------

def test_ayer_su_linea_y_su_salto(servidor, abrir, capturar):  # R7 · R-505, G-88, C-640
    _todo(servidor)
    p = _abrir_hoy(abrir, servidor)
    expect(p.locator("#hoy-ayer")).to_have_count(0)
    expect(p.locator("section#hoy")).not_to_contain_text("Ayer")
    ayer = _fila(p, "2026-10-20")
    expect(_piezas(ayer)).to_have_text(["Carrera 45′ ✓ hecho"])  # without the commute
    _una_linea(ayer.locator(".sesiones-semana-plan"))
    assert ayer.bounding_box()["height"] >= 44
    ayer.locator(".letra-dia").click()  # a day with a training done: its analysis
    expect(p).to_have_url(f"{servidor.url}/#fitness/semanas/{LUNES.isoformat()}/ayer-carrera")
    expect(p.locator('#fitness-semana-lista button.actividad-semana[data-id="ayer-carrera"]')).to_have_attribute(
        "aria-expanded", "true")


def test_ayer_dos_entrenos_y_se_corta(servidor, abrir):  # R7 · C-640 → 174 R10: one line, never wider
    servidor.store.save_activities([_act("a1", "running", "Rodaje", 45, 420, dia=AYER),
                                    _act("a2", "strength_training", "Fuerza", 50, 300, dia=AYER),
                                    _act("a3", "lap_swimming", "Nado", 40, 350, dia=AYER)])
    p = _abrir_hoy(abrir, servidor)
    ayer = _fila(p, "2026-10-20")
    expect(_piezas(ayer)).to_have_text(["Carrera 45′ ✓ hecho", "Fuerza 50′ ✓ hecho", "Natación 40′ ✓ hecho"])
    _una_linea(ayer.locator(".sesiones-semana-plan"))
    _sin_scroll(p, "ayer-larga")


def test_ayer_descanso_y_sin_kcal(servidor, abrir):  # R8 · C-641, C-642 → 174 R-540, R-543
    p = _abrir_hoy(abrir, servidor)
    expect(_piezas(_fila(p, "2026-10-20"))).to_have_text(["descanso"])
    expect(p.locator("section#hoy")).not_to_contain_text("Ayer: descanso")
    servidor.store.save_activities([_act("nado", "lap_swimming", "Nado", 40, None, dia=AYER)])
    p = _abrir_hoy(abrir, servidor)
    expect(_piezas(_fila(p, "2026-10-20"))).to_have_text(["Natación 40′ ✓ hecho"])
    expect(p.locator("#hoy-semana-plan")).not_to_contain_text(re.compile(r"(?<![\d.])0 kcal"))


# -- R9 · C-624..C-626 → unit 174 (R-537): the weight inside «Cómo llegas», one line with the pulse ---------------------

def test_peso_dentro_de_como_llegas(servidor, abrir, capturar):  # R9 · R-497, R-498, C-624, C-626
    _todo(servidor)
    p = _abrir_hoy(abrir, servidor)
    peso = p.locator("#hoy-como-llegas #hoy-peso")
    expect(peso).to_have_text("78,4 kg · −0,6 en 14 d")
    assert peso.bounding_box()["y"] > p.locator("#hoy-como-llegas .anillos").bounding_box()["y"]  # under the rings
    _toque_44(peso)
    expect(p.locator("section#hoy > #hoy-peso, .lineas-hoy")).to_have_count(0)  # no longer below
    p.locator("#hoy-como-llegas").scroll_into_view_if_needed()
    capturar(p, "167-como-llegas-con-peso")
    peso.click()
    expect(p).to_have_url(f"{servidor.url}/#balance")  # Balance, not Fitness
    expect(p.locator("section#balance")).to_be_visible()


def test_peso_unico_y_sin_peso(servidor, abrir):  # R9 · C-625
    p = _abrir_hoy(abrir, servidor)
    expect(p.locator("#hoy-peso")).to_be_hidden()
    servidor.pesos.apuntar(HOY - timedelta(days=2), 78.4, hoy=HOY)
    p = _abrir_hoy(abrir, servidor)
    expect(p.locator("#hoy-peso")).to_have_text("78,4 kg · último, 19 oct")


# -- R10 · C-622, C-623, E2E-39: the race, folded at the end ------------------------------------------------------------

@TEMAS
def test_carrera_plegada_al_final(servidor, abrir, capturar, tema):  # R10 · R-496, R-498, C-622, C-623
    _todo(servidor)
    p = _abrir_hoy(abrir, servidor, tema=tema)
    carrera = p.locator("#hoy-carrera")
    expect(carrera).to_be_visible()
    assert p.evaluate("[...document.querySelectorAll('section#hoy > *')].filter((e) => !e.hidden).pop().id") == \
        "hoy-carrera"
    assert not carrera.evaluate("e => e.open")
    expect(carrera.locator("summary")).to_have_text("Próxima carrera · en 23 días")
    assert carrera.locator("summary").bounding_box()["height"] >= 44
    linea = carrera.locator("#hoy-carrera-linea")
    expect(linea).to_be_hidden()
    carrera.locator("summary").click()
    expect(linea).to_be_visible()
    expect(linea.locator(".texto-linea-hoy")).to_have_text("Maratón de Valencia · en 23 días")
    expect(carrera).not_to_contain_text("2:59")  # no objective nor big figure
    expect(carrera.locator("svg")).to_have_count(0)
    carrera.scroll_into_view_if_needed()
    capturar(p, f"167-carrera-abierta-{tema}")
    linea.click()
    expect(p).to_have_url(f"{servidor.url}/#fitness/plan")
    expect(p.locator("#fitness-plan")).to_be_visible()


def test_carrera_manana_y_sin_plan(servidor, abrir):  # R10 · C-623
    p = _abrir_hoy(abrir, servidor)
    expect(p.locator("#hoy-carrera")).to_be_hidden()
    _plan(servidor, carrera=(HOY + timedelta(days=1)).isoformat())
    p = _abrir_hoy(abrir, servidor)
    expect(p.locator("#hoy-carrera summary")).to_have_text("Próxima carrera · mañana")


# -- R11 · C-472, C-632, C-633: the macros in rows with their band (unit 174, R-544: «95 g», the bar always) --------

def _pct(loc, propiedad: str) -> float:
    return float(loc.evaluate(f"e => e.style.{propiedad}").rstrip("%"))


@pytest.mark.parametrize(("comida", "estado"), [(95, "bajo"), (120, "dentro"), (150, "encima")])
def test_macro_en_fila_con_su_franja(servidor, abrir, comida, estado):  # R11 · R-372, R-502, C-632, C-633
    servidor.pesos.apuntar(HOY - timedelta(days=30), 70, hoy=HOY)
    servidor.store.save_activities([_act("bici-hoy", "road_biking", "Bici inventada", 90, None)])
    _comer(servidor, 1400, comida, 190, 48)
    p = _abrir_hoy(abrir, servidor)
    api = p.request.get(servidor.url + "/api/hoy").json()
    a, b = api["macros"]["hoy"]["proteina"]["objetivo_g"]
    assert (a, b) == (112, 140)
    filas = p.locator("#hoy-macros-barras .macro-fila")
    expect(filas).to_have_count(3)
    proteina = filas.nth(0)
    expect(proteina.locator(".nombre-macro")).to_have_text("Proteína")
    expect(proteina.locator(".cifra-macro")).to_have_text(f"{comida} g")  # unit 174 (R-544): only the grams eaten
    escala = 140 * 1.25
    lleno, franja = proteina.locator(".lleno-macro"), proteina.locator(".franja-macro")
    assert _pct(lleno, "width") == pytest.approx(min(100, comida / escala * 100), abs=0.05)
    assert _pct(franja, "left") == pytest.approx(112 / escala * 100, abs=0.05)
    assert _pct(franja, "width") == pytest.approx(28 / escala * 100, abs=0.05)
    expect(proteina).to_have_attribute("data-estado", estado)
    fin = _pct(lleno, "width")
    assert (fin < _pct(franja, "left")) if estado == "bajo" else (
        _pct(franja, "left") <= fin <= _pct(franja, "left") + _pct(franja, "width") if estado == "dentro"
        else fin > _pct(franja, "left") + _pct(franja, "width"))
    hidratos = filas.nth(1)
    expect(hidratos.locator(".nombre-macro")).to_have_text("Hidratos")
    expect(hidratos.locator(".cifra-macro")).to_have_text("190 g")
    grasa = filas.nth(2)
    minimo = api["grasa_objetivo_g"]
    expect(grasa.locator(".cifra-macro")).to_have_text("48 g")
    assert _pct(grasa.locator(".marca-macro"), "left") == pytest.approx(100 / 1.5, abs=0.05)
    assert _pct(grasa.locator(".lleno-macro"), "width") == pytest.approx(min(100, 48 / (minimo * 1.5) * 100), abs=0.05)
    p.locator("#hoy-macros").click()  # its 8 weeks still open in place (unit 174: with the objectives)
    expect(p.locator("#hoy-macros-semanas")).to_be_visible()
    expect(p.locator("#hoy-macros-semanas")).to_contain_text("Proteína: objetivo 112–140 g")
    expect(p.locator("#hoy-macros-semanas")).to_contain_text(f"Grasa: objetivo ≥ {minimo} g")


def test_macros_sin_peso_y_bajo_el_80(servidor, abrir):  # R11 · R-274, R-277 → 174 R-545
    _comer(servidor, 1400, 95, 190, 48)
    p = _abrir_hoy(abrir, servidor)
    proteina = p.locator("#hoy-macros-barras .macro-fila").nth(0)
    expect(proteina).to_contain_text("Proteína")
    expect(proteina.locator(".cifra-macro")).to_have_text("95 g")
    expect(p.locator("#hoy-macros-barras .macro-fila").nth(0).locator(".barra-macro")).to_have_count(0)
    p.locator("#hoy-macros").click()  # unit 174: the g/kg of the objective, in the detail
    expect(p.locator("#hoy-macros-semanas")).to_contain_text("Proteína: objetivo 1,6–2,0 g/kg")
    _comer(servidor, 6000)  # now under 80 % of the kcal with macros
    p = _abrir_hoy(abrir, servidor)
    expect(p.locator("#hoy-macros-aviso")).to_be_hidden()  # unit 174 (R-545): the warning, in the detail
    expect(p.locator("#hoy-macros-barras .macro-fila")).to_have_count(3)  # and the rows always
    p.locator("#hoy-macros").click()
    expect(p.locator("#hoy-macros-aviso")).to_be_visible()
    expect(p.locator("#hoy-macros-semanas")).to_contain_text("objetivo")


# -- R12 · S-147, C-627, C-634: the order, the widths and the two themes (unit 174: plans v71) ------------------------

ORDEN = ["hoy-como-llegas", "hoy-comida", "hoy-semana-plan", "hoy-carrera"]


@TEMAS
@pytest.mark.parametrize("ancho", [390, 360])
def test_orden_anchos_y_temas(servidor, abrir, capturar, tema, ancho):  # R12 · S-147, C-627, C-634, R-498
    _todo(servidor)
    servidor.store.save_daily_stats(DailyStats(stat_date=HOY, steps=7900))
    p = _abrir_hoy(abrir, servidor, tema=tema)
    p.set_viewport_size({"width": ancho, "height": 844})
    visibles = p.evaluate("[...document.querySelectorAll('section#hoy > [id]')].filter((e) => !e.hidden && "
                          "e.id !== 'hoy-fecha').map((e) => e.id)")
    assert visibles == ORDEN
    expect(p.locator("#hoy-semana-plan .dia-semana-plan")).to_have_count(7)  # open
    expect(p.locator("#hoy-semana-plan .fila-deporte")).to_have_count(4)  # the totals, inside the week (R-541)
    expect(p.locator("#hoy-comida .grande-hoy")).to_contain_text(re.compile(r"^1\.400 de [\d.]+ kcal$"))
    _sin_scroll_a(p, ancho, f"hoy-{tema}-{ancho}")
    for cifra in p.locator("#hoy-macros-barras .cifra-macro").all():  # no figure broken nor cut
        _una_linea(cifra)
        assert cifra.evaluate("e => e.scrollWidth <= e.clientWidth + 0.5"), cifra.inner_text()
    _toque_44(p.locator("#hoy-peso"))
    for sitio in ("#hoy-carrera summary", "#hoy-semana-plan .dia-semana-plan"):
        assert p.locator(sitio).first.bounding_box()["height"] >= 44, sitio
    malos = p.evaluate(_CONTRASTE)
    assert malos == [], f"hoy-{tema}-{ancho}: texts under 4,5:1: {malos}"
    capturar(p, f"167-hoy-plegada-{ancho}-{tema}", completa=True)
    capturar(p, f"167-hoy-arriba-{ancho}-{tema}")
    p.locator("#hoy-macros").click()
    p.locator("#hoy-carrera summary").click()
    _sin_scroll_a(p, ancho, f"hoy-abierta-{tema}-{ancho}")
    malos = p.evaluate(_CONTRASTE)
    assert malos == [], f"hoy-abierta-{tema}-{ancho}: texts under 4,5:1: {malos}"
    capturar(p, f"167-hoy-desplegada-{ancho}-{tema}", completa=True)
    p.locator("#hoy-macros").scroll_into_view_if_needed()
    capturar(p, f"167-macros-{ancho}-{tema}")
