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


def _resumen(p):
    return p.locator("#hoy-entreno-resumen")


def _lineas(p):
    return p.locator("#hoy-entreno-resumen .linea-entreno")


def _sin_scroll_a(p, ancho: int, pantalla: str) -> None:
    real = p.evaluate("document.documentElement.scrollWidth")
    assert real <= ancho, f"{pantalla}: horizontal scroll ({real}px)"


def _una_linea(loc) -> None:
    alto, letra = loc.evaluate("e => [e.getBoundingClientRect().height, parseFloat(getComputedStyle(e).fontSize)]")
    assert alto < letra * 1.9, f"more than one line ({alto}px for {letra}px)"


# -- R1, R5 (portante) · C-635, C-503: folded in one line, unfolded in place ------------------------------------------

@TEMAS
def test_entreno_previsto_plegado_y_desplegado(servidor, abrir, capturar, tema):  # R1, R5 · C-635, C-503, C-139
    _todo(servidor)
    p = _abrir_hoy(abrir, servidor, tema=tema)
    tarjeta, resumen, detalle = p.locator("#hoy-entreno"), _resumen(p), p.locator("#hoy-actividades")
    expect(_lineas(p)).to_have_count(1)
    expect(_lineas(p).first).to_have_text("Series 3×5′ · ~56′")
    _una_linea(_lineas(p).first)
    expect(resumen).to_have_attribute("aria-expanded", "false")
    expect(detalle).to_be_hidden()
    expect(tarjeta.locator(".tira")).not_to_be_visible()
    url = p.url
    capturar(p, f"167-entreno-plegado-{tema}")

    resumen.click()  # unfolded here, without leaving Hoy
    expect(resumen).to_have_attribute("aria-expanded", "true")
    expect(detalle).to_be_visible()
    expect(detalle.locator(".titulo-131")).to_have_text("Series 3×5′")
    expect(detalle.locator(".tira")).to_be_visible()
    expect(detalle.locator(".bloques-131")).to_have_text(
        "20′ suave · 3 × 5′ a 4:05 (2′ rec) · 15′ suave · ~56′ · ⌚ en tu Garmin")
    assert p.url == url
    expect(p.locator("section#hoy")).to_be_visible()
    tarjeta.scroll_into_view_if_needed()
    capturar(p, f"167-entreno-previsto-desplegado-{tema}")

    resumen.click()  # folds again
    expect(resumen).to_have_attribute("aria-expanded", "false")
    expect(detalle).to_be_hidden()

    tarjeta.locator("h2").click()  # R5: the card itself no longer takes to Fitness
    assert p.url == url
    expect(p.locator("section#hoy")).to_be_visible()
    tarjeta.locator(".ver-mas").click()  # its link does («Ver plan ›» before training)
    expect(p).to_have_url(f"{servidor.url}/#fitness/plan")
    expect(p.locator("#fitness-plan")).to_be_visible()


def test_titulo_largo_se_corta_los_minutos_nunca(servidor, abrir):  # R1 · C-635
    _plan(servidor, [(HOY, "Series largas de umbral en cuesta con cambios de ritmo 3×5′", SERIES)], al_garmin=None)
    p = _abrir_hoy(abrir, servidor)
    linea = _lineas(p).first
    expect(linea).to_have_text("Series largas de umbral en cuesta con cambios de ritmo 3×5′ · ~56′")
    _una_linea(linea)
    nombre = linea.locator(".nombre-linea")
    assert nombre.evaluate("e => e.scrollWidth > e.clientWidth"), "a long title is cut with «…»"
    resto, caja = linea.locator(".resto-linea").bounding_box(), linea.bounding_box()
    assert resto["width"] > 0 and resto["x"] + resto["width"] <= caja["x"] + caja["width"] + 0.5  # «~56′», whole


def test_dos_y_tres_previstos(servidor, abrir):  # R1 · C-635
    _plan(servidor, [(HOY, "Series 3×5′", SERIES), (HOY, "Natación técnica", ["40' suave"])], al_garmin=None)
    p = _abrir_hoy(abrir, servidor)
    expect(_lineas(p)).to_have_count(2)
    expect(_lineas(p).nth(0)).to_have_text("Series 3×5′ · ~56′")
    expect(_lineas(p).nth(1)).to_contain_text("Natación técnica")


def test_gimnasio_previsto_lleva_su_boton_al_desplegar(servidor, abrir):  # R1 · unit 162
    _plan(servidor, [(HOY, "Gimnasio: pierna", [])], al_garmin=None)
    p = _abrir_hoy(abrir, servidor)
    expect(_lineas(p).first).to_contain_text("Gimnasio: pierna")
    boton = p.get_by_role("button", name="Abrir la sesión de fuerza ›")
    expect(boton).to_be_hidden()
    _resumen(p).click()
    expect(boton).to_be_visible()
    boton.click()
    expect(p).to_have_url(re.compile(r"#fitness/fuerza/2026-10-21"))


# -- R2, R4 · C-636, C-638, C-504, C-505: what was done -----------------------------------------------------------------

@TEMAS
def test_hecho_con_previsto(servidor, abrir, capturar, tema):  # R2 · C-636, C-504
    _plan(servidor)
    servidor.store.save_activities([_act("hoy-c", "running", "Series inventadas", 45, 420, km=8.4, pulso=141)])
    p = _abrir_hoy(abrir, servidor, tema=tema)
    tarjeta = p.locator("#hoy-entreno")
    expect(_lineas(p)).to_have_count(1)
    expect(_lineas(p).first).to_have_text("Carrera · 45′ · 420 kcal")
    expect(tarjeta.locator(".comparar-131")).not_to_be_visible()
    expect(tarjeta.locator(".ver-mas")).to_have_text("Ver Fitness ›")
    capturar(p, f"167-entreno-hecho-plegado-{tema}")
    _resumen(p).click()
    detalle = p.locator("#hoy-actividades")
    expect(detalle.locator(".actividad-hoy strong")).to_have_text("Series inventadas · 45 min")
    expect(detalle.locator(".actividad-hoy span").first).to_contain_text("Carrera · 8,4 km")
    expect(detalle.locator(".actividad-hoy span").first).to_contain_text("420 kcal")
    filas = detalle.locator(".comparar-131 .fila-131")
    expect(filas).to_have_count(2)
    expect(filas.nth(0)).to_have_text("Previsto Series 3×5′ · ~56′")
    expect(filas.nth(1)).to_have_text("Hecho 8,4 km · 45′")
    tarjeta.scroll_into_view_if_needed()
    capturar(p, f"167-entreno-hecho-desplegado-{tema}")
    tarjeta.locator(".ver-mas").click()
    expect(p).to_have_url(f"{servidor.url}/#fitness")


def test_hecho_sin_previsto_solo_lo_hecho(servidor, abrir):  # R2 · C-505
    servidor.store.save_activities([_act("bici", "road_biking", "Salida inventada", 90, 900, km=45)])
    p = _abrir_hoy(abrir, servidor)
    expect(_lineas(p).first).to_have_text("Bici · 90′ · 900 kcal")
    _resumen(p).click()
    expect(p.locator("#hoy-actividades .actividad-hoy")).to_have_count(1)
    expect(p.locator("#hoy-actividades .comparar-131")).to_have_count(0)


def test_dos_y_tres_actividades(servidor, abrir):  # R2
    servidor.store.save_activities([_act("a1", "running", "Rodaje", 45, 420),
                                    _act("a2", "strength_training", "Fuerza", 50, 300)])
    p = _abrir_hoy(abrir, servidor)
    expect(_lineas(p)).to_have_count(2)
    expect(_lineas(p).nth(0)).to_have_text("Carrera · 45′ · 420 kcal")
    expect(_lineas(p).nth(1)).to_have_text("Fuerza · 50′ · 300 kcal")
    servidor.store.save_activities([_act("a3", "lap_swimming", "Nado", 30, 250)])
    p = _abrir_hoy(abrir, servidor)
    expect(_lineas(p)).to_have_count(2)
    expect(_lineas(p).nth(1)).to_have_text("y 2 más")
    _resumen(p).click()
    expect(p.locator("#hoy-actividades .actividad-hoy")).to_have_count(3)  # the detail has all of them


def test_kcal_que_no_han_llegado(servidor, abrir):  # R4 · G-93, G-47, C-638
    servidor.store.save_activities([_act("c", "running", "Rodaje", 45, None)])
    p = _abrir_hoy(abrir, servidor)
    expect(_lineas(p).first).to_have_text("Carrera · 45′ · ⚠ incompleto")
    _resumen(p).click()
    # never «0 kcal» (not «400 kcal» of the movement line: a 0 that is not the end of another figure)
    expect(p.locator("#hoy-entreno")).not_to_contain_text(re.compile(r"(?<![\d.])0 kcal"))
    expect(p.locator("#hoy-actividades")).to_contain_text("⚠ incompleto")


def test_sin_nada_no_se_despliega_nada(servidor, abrir):  # R3 · C-637
    p = _abrir_hoy(abrir, servidor)
    expect(_lineas(p)).to_have_count(1)
    expect(_lineas(p).first).to_contain_text("Hoy aún no has entrenado")
    _resumen(p).click()
    expect(p.locator("#hoy-actividades")).to_be_hidden()
    expect(_resumen(p)).not_to_have_attribute("aria-expanded", "true")


def test_las_demas_tarjetas_siguen_navegando(servidor, abrir):  # R5 · C-139
    _todo(servidor)
    p = _abrir_hoy(abrir, servidor)
    for tarjeta, url in (("#hoy-comida", "#dia"), ("#hoy-como-llegas", "#fitness")):
        p.locator(tarjeta).locator("h2").first.click()
        expect(p).to_have_url(f"{servidor.url}/{url}")
        p.locator("nav.pestanas .pestana", has_text="Hoy").click()
        expect(p.locator("section#hoy")).to_be_visible()


# -- R6 · C-639: the movement in its line, folded too ---------------------------------------------------------------

def test_movimiento_en_su_linea_plegado(servidor, abrir):  # R6 · R-504, C-639
    servidor.store.save_daily_stats(DailyStats(stat_date=HOY, steps=7900))
    servidor.store.save_activities([_act("bici-hoy", "cycling", "Al gimnasio", 25, 160, km=6)])
    p = _abrir_hoy(abrir, servidor)
    linea = p.locator("#hoy-entreno #hoy-movimiento .linea-movimiento")
    expect(linea).to_be_visible()
    expect(linea).to_contain_text(re.compile(r"Movimiento del día: 7\.900 pasos \+ bici 25 min · [\d.]+ kcal"))
    expect(p.locator("#hoy-actividades #hoy-movimiento")).to_have_count(0)  # not inside the folded detail
    expect(p.locator("#hoy-movimiento")).to_have_count(1)  # no card apart


# -- R7, R8 · C-640..C-642: «Ayer» --------------------------------------------------------------------------------------

def test_ayer_su_linea_y_su_salto(servidor, abrir, capturar):  # R7 · R-505, G-88, C-640
    _todo(servidor)
    p = _abrir_hoy(abrir, servidor)
    ayer = p.locator("#hoy-ayer")
    expect(ayer.locator(".texto-ayer")).to_have_text("Ayer: Carrera · 45′ · 420 kcal")  # without the commute
    _una_linea(ayer.locator(".texto-ayer"))
    llegas, entreno = p.locator("#hoy-como-llegas").bounding_box(), p.locator("#hoy-entreno").bounding_box()
    caja = ayer.bounding_box()
    assert llegas["y"] + llegas["height"] <= caja["y"] and caja["y"] + caja["height"] <= entreno["y"]
    assert caja["height"] >= 44
    ayer.click()
    expect(p).to_have_url(f"{servidor.url}/#fitness/plan/2026-10-20")
    expect(p.locator('#plan-semana .dia-plan[data-fecha="2026-10-20"]')).to_be_in_viewport()


def test_ayer_dos_entrenos_y_se_corta(servidor, abrir):  # R7 · C-640
    servidor.store.save_activities([_act("a1", "running", "Rodaje", 45, 420, dia=AYER),
                                    _act("a2", "strength_training", "Fuerza", 50, 300, dia=AYER),
                                    _act("a3", "lap_swimming", "Nado", 40, 350, dia=AYER)])
    p = _abrir_hoy(abrir, servidor)
    texto = p.locator("#hoy-ayer .texto-ayer")
    expect(texto).to_have_text("Ayer: Carrera · 45′ · 420 kcal · Fuerza · 50′ · 300 kcal · Natación · 40′ · 350 kcal")
    _una_linea(texto)
    assert texto.evaluate("e => e.scrollWidth > e.clientWidth"), "too long: cut with «…»"
    _sin_scroll(p, "ayer-larga")


def test_ayer_descanso_y_sin_kcal(servidor, abrir):  # R8 · C-641, C-642
    p = _abrir_hoy(abrir, servidor)
    expect(p.locator("#hoy-ayer .texto-ayer")).to_have_text("Ayer: descanso")
    servidor.store.save_activities([_act("nado", "lap_swimming", "Nado", 40, None, dia=AYER)])
    p = _abrir_hoy(abrir, servidor)
    expect(p.locator("#hoy-ayer .texto-ayer")).to_have_text("Ayer: Natación · 40′")
    expect(p.locator("#hoy-ayer")).not_to_contain_text("0 kcal")


# -- R9 · C-624..C-626: the weight inside «Cómo llegas» -----------------------------------------------------------------

def test_peso_dentro_de_como_llegas(servidor, abrir, capturar):  # R9 · R-497, R-498, C-624, C-626
    _todo(servidor)
    p = _abrir_hoy(abrir, servidor)
    peso = p.locator("#hoy-como-llegas #hoy-peso")
    expect(peso.locator(".texto-linea-hoy")).to_have_text("78,4 kg · −0,6 en 14 días")
    assert peso.bounding_box()["y"] > p.locator("#hoy-como-llegas .anillos").bounding_box()["y"]  # under the rings
    assert peso.bounding_box()["height"] >= 44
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
    expect(p.locator("#hoy-peso .texto-linea-hoy")).to_have_text("78,4 kg · último, 19 oct")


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


# -- R11 · C-472, C-632, C-633: the macros in rows with their band -----------------------------------------------------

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
    expect(proteina.locator(".cifra-macro")).to_have_text(f"{comida} de 112–140 g")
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
    expect(hidratos.locator(".cifra-macro")).to_have_text(re.compile(r"^190 de \d+–\d+ g$"))
    grasa = filas.nth(2)
    minimo = api["grasa_objetivo_g"]
    expect(grasa.locator(".cifra-macro")).to_have_text(f"48 de {minimo} g")
    assert _pct(grasa.locator(".marca-macro"), "left") == pytest.approx(100 / 1.5, abs=0.05)
    assert _pct(grasa.locator(".lleno-macro"), "width") == pytest.approx(min(100, 48 / (minimo * 1.5) * 100), abs=0.05)
    p.locator("#hoy-macros").click()  # its 8 weeks still open in place
    expect(p.locator("#hoy-macros-semanas")).to_be_visible()


def test_macros_sin_peso_y_bajo_el_80(servidor, abrir):  # R11 · R-274, R-277
    _comer(servidor, 1400, 95, 190, 48)
    p = _abrir_hoy(abrir, servidor)
    proteina = p.locator("#hoy-macros-barras .macro-fila").nth(0)
    expect(proteina).to_contain_text("Proteína")
    expect(proteina.locator(".cifra-macro")).to_have_text("95 g · 1,6–2,0 g/kg")
    expect(p.locator("#hoy-macros-barras .macro-fila").nth(0).locator(".barra-macro")).to_have_count(0)
    _comer(servidor, 6000)  # now under 80 % of the kcal with macros
    p = _abrir_hoy(abrir, servidor)
    expect(p.locator("#hoy-macros-aviso")).to_be_visible()
    expect(p.locator("#hoy-macros-barras .barra-macro")).to_have_count(0)
    expect(p.locator("#hoy-macros-barras")).to_contain_text("objetivo")


# -- R12 · S-147, C-627, C-634: the order, the widths and the two themes ----------------------------------------------

ORDEN = ["hoy-como-llegas", "hoy-ayer", "hoy-entreno", "hoy-comida", "hoy-semana", "hoy-semana-plan", "hoy-carrera"]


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
    expect(p.locator("#hoy-semana-plan .dia-semana-plan")).to_have_count(7)  # still open (168 folds it)
    expect(p.locator("#hoy-semana .fila-deporte")).to_have_count(4)  # «Esta semana» as before
    expect(p.locator("#hoy-comida .grande-hoy")).to_contain_text("kcal del objetivo")
    _sin_scroll_a(p, ancho, f"hoy-{tema}-{ancho}")
    for cifra in p.locator("#hoy-macros-barras .cifra-macro").all():  # no figure broken nor cut
        _una_linea(cifra)
        assert cifra.evaluate("e => e.scrollWidth <= e.clientWidth + 0.5"), cifra.inner_text()
    for sitio in ("#hoy-ayer", "#hoy-peso", "#hoy-entreno-resumen", "#hoy-carrera summary"):
        assert p.locator(sitio).bounding_box()["height"] >= 44, sitio
    malos = p.evaluate(_CONTRASTE)
    assert malos == [], f"hoy-{tema}-{ancho}: texts under 4,5:1: {malos}"
    capturar(p, f"167-hoy-plegada-{ancho}-{tema}", completa=True)
    capturar(p, f"167-hoy-arriba-{ancho}-{tema}")
    _resumen(p).click()
    p.locator("#hoy-carrera summary").click()
    _sin_scroll_a(p, ancho, f"hoy-abierta-{tema}-{ancho}")
    malos = p.evaluate(_CONTRASTE)
    assert malos == [], f"hoy-abierta-{tema}-{ancho}: texts under 4,5:1: {malos}"
    capturar(p, f"167-hoy-desplegada-{ancho}-{tema}", completa=True)
    p.locator("#hoy-macros").scroll_into_view_if_needed()
    capturar(p, f"167-macros-{ancho}-{tema}")
