"""Unit 178 (REC-91 of `ver-dia-movil`) in a real Chromium, light and dark, at 390 and 360 px: Hoy más compacta.

Plans: R-550..R-554 · C-719..C-724 (and R-538, R-539, R-544, still in force). R1..R7 of the unit; the rows 1-5 of «Cómo
lo pruebas tú». The server's «today» is Thursday 2026-10-22 (the week of 19 to 25/10): Monday a ride of 1 h 14 (32 km),
Tuesday a run of 40 min (6,6 km), Wednesday a gym of 45′, nothing of swimming; the plan foresaw 2 runs and has the
«Maratón inventado» in 23 days. Weight 80,9 kg and resting HR 59 ppm. «Cómo llegas» carries both in the line of its
title; under the seven days of «Esta semana», each sport with its time and its km (gym, its sessions) and its bar
measured against the sport with the most time of the week; no «Movimiento del día» and no «Próxima carrera». Invented
data only; Garmin is a `MagicMock`.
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
CARRERA = JUEVES + timedelta(days=23)
TEMAS = pytest.mark.parametrize("tema", ["claro", "oscuro"])
ANCHOS = pytest.mark.parametrize("ancho", [390, 360])
DEPORTES = ["Natación", "Bici", "Carrera", "Gimnasio"]


def dia(n: int) -> str:
    return (LUNES + timedelta(days=n)).isoformat()


def actividad(ident: str, n: int, tipo: str, minutos: int, metros: float | None) -> Activity:
    return Activity(activity_id=ident, activity_date=LUNES + timedelta(days=n), activity_type=tipo,
                    name=f"Actividad inventada {ident}", duration_seconds=minutos * 60,
                    moving_duration_seconds=minutos * 60, distance_meters=metros,
                    start_time_local=f"{dia(n)} 18:30:00")


def _plan(servidor) -> None:
    """The plan foresaw 2 runs this week (C-722: no «1 de 2» anywhere) and has a race in 23 days (C-724)."""
    Planes(servidor.db).crear({
        "nombre": "plan inventado",
        "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón inventado", "fecha": CARRERA.isoformat(), "objetivo": "2:59",
                      "estado": "", "principal": True}],
        "semanas": [{"apartado": 1, "n": 3, "desde": dia(0), "hasta": dia(6), "previsto_s": 6 * 3600, "clave": "",
                     "hecho_plan_s": None, "hecho_plan_km": None}],
        "sesiones": [{"apartado": 1, "fecha": dia(1), "titulo": "Rodaje suave 40′", "bloques": [], "clave": False},
                     {"apartado": 1, "fecha": dia(5), "titulo": "Rodaje 45′", "bloques": [], "clave": False}]},
        datetime(2026, 10, 1, 9, 0))


def _semana(servidor, *, peso: bool = True, pulso: bool = True, movimiento: bool = False) -> None:
    servidor.hoy = JUEVES
    servidor.ahora = datetime(2026, 10, 22, 10, 0)
    _plan(servidor)
    actividades = [actividad("lun-bici", 0, "road_biking", 74, 32000.0),
                   actividad("mar-carrera", 1, "running", 40, 6600.0),
                   actividad("mie-gym", 2, "strength_training", 45, None)]
    if movimiento:  # C-721: a ride of 25′ to work today (a commute: movement, not training)
        actividades.append(Activity(activity_id="jue-trabajo", activity_date=JUEVES, activity_type="cycling",
                                    name="Al trabajo", duration_seconds=25 * 60, distance_meters=6000, calories=160))
    servidor.store.save_activities(actividades)
    servidor.store.save_daily_stats(DailyStats(stat_date=JUEVES, steps=7900, resting_hr=59 if pulso else None))
    if peso:
        servidor.pesos.apuntar(JUEVES - timedelta(days=14), 76.9, hoy=JUEVES)
        servidor.pesos.apuntar(JUEVES, 80.9, hoy=JUEVES)
    servidor.sync_de_prueba(datetime(2026, 10, 22, 8, 5))
    servidor.dia_de_prueba()


def _abrir(abrir, servidor, tema="claro", ancho=390):
    p = _abrir_hoy(abrir, servidor, tema=tema)
    p.set_viewport_size({"width": ancho, "height": 844})
    return p


def _titulo(p):
    return p.locator("#hoy-como-llegas .cab-hoy h2")


def _deportes(p):
    return p.locator("#hoy-semana-plan .semana-hoy .fila-deporte")


def _parte_llena(fila) -> float:
    """How much of its bar a sport fills, 0-1 (the filled span against its track)."""
    return fila.evaluate("""f => { const pista = f.querySelector('.barra-deporte');
      const lleno = pista.querySelector('span');
      return lleno.getBoundingClientRect().width / pista.getBoundingClientRect().width; }""")


def _una_linea(locator, que: str) -> None:
    alto = locator.bounding_box()["height"]
    renglon = locator.evaluate("e => parseFloat(getComputedStyle(e).fontSize) * 1.8")
    assert alto < renglon, f"{que}: in two lines ({alto}px)"
    assert locator.evaluate("e => e.scrollWidth <= e.clientWidth + 1"), f"{que}: cut"


def _sin_scroll(p, ancho: int, que: str) -> None:
    assert p.evaluate("document.documentElement.scrollWidth") <= ancho, f"{que}: horizontal scroll"


# -- R1, R7 · C-719, R-538: «Cómo llegas · 80,9 kg · 59 ppm» in the line of the title, nothing under the rings -------

@TEMAS
@ANCHOS
def test_como_llegas_en_el_titulo(servidor, abrir, capturar, tema, ancho):  # R1, R7 · rows 1, 2
    _semana(servidor)
    p = _abrir(abrir, servidor, tema, ancho)
    tarjeta = p.locator("#hoy-como-llegas")
    titulo = _titulo(p)
    expect(titulo).to_have_text("Cómo llegas · 80,9 kg · 59 ppm")
    expect(tarjeta.locator(".anillo")).to_have_count(3)
    expect(p.locator("#hoy-actualizar")).to_have_text("↻ Actualizar Garmin")
    expect(tarjeta).not_to_contain_text("en 14 d")  # no change of the weight
    expect(tarjeta).not_to_contain_text("Pulso")
    expect(p.locator("#hoy-llegas-linea")).to_have_count(0)  # no line under the rings
    # under the rings, only the button (the warnings of Garmin are hidden while all is fine)
    entre = tarjeta.evaluate("""t => { const out = []; let n = t.querySelector('.anillos').nextElementSibling;
      for (; n && n.id !== 'hoy-actualizar'; n = n.nextElementSibling) if (!n.hidden) out.push(n.id || n.className);
      return out; }""")
    assert entre == [], entre
    _una_linea(titulo, "título de Cómo llegas")  # R7
    _una_linea(tarjeta.locator(".cab-hoy"), "cabecera de Cómo llegas")
    _sin_scroll(p, ancho, f"como-llegas-{tema}-{ancho}")
    assert p.evaluate(_CONTRASTE) == []
    tarjeta.scroll_into_view_if_needed()
    capturar(p, f"178-como-llegas-{tema}-{ancho}")
    p.locator("#hoy-peso").click()  # the weight still takes to Balance
    expect(p).to_have_url(re.compile(r"#balance$"))


def test_como_llegas_sin_peso_sin_pulso_sin_nada(arrancar, abrir):  # R1 · C-720
    sin_peso = arrancar()
    _semana(sin_peso, peso=False)
    p = _abrir(abrir, sin_peso)
    expect(_titulo(p)).to_have_text("Cómo llegas · 59 ppm")
    expect(p.locator("#hoy-peso")).to_be_hidden()
    sin_pulso = arrancar()
    _semana(sin_pulso, pulso=False)
    p = _abrir(abrir, sin_pulso)
    expect(_titulo(p)).to_have_text("Cómo llegas · 80,9 kg")
    sin_nada = arrancar()
    _semana(sin_nada, peso=False, pulso=False)
    p = _abrir(abrir, sin_nada)
    expect(_titulo(p)).to_have_text("Cómo llegas")


def test_garmin_sin_sincronizar_sigue_avisando(servidor, abrir, capturar):  # R1 · R-538
    _semana(servidor)
    servidor.store.marcar_sync_ok(datetime(2026, 10, 19, 8, 5))  # three days without a good sync
    p = _abrir(abrir, servidor)
    aviso = p.locator("#hoy-como-llegas #hoy-garmin-aviso")
    expect(aviso).to_be_visible()
    expect(aviso).to_contain_text("Garmin no se ha sincronizado desde")
    expect(_titulo(p)).to_have_text("Cómo llegas · 80,9 kg · 59 ppm")
    p.locator("#hoy-como-llegas").scroll_into_view_if_needed()
    capturar(p, "178-garmin-aviso-claro")


# -- R2, R5 · C-721, C-724: no «Movimiento del día» and no «Próxima carrera», with data of both ----------------------

def test_sin_movimiento_ni_carrera(servidor, abrir, ir_a, capturar):  # R2, R5 · row 4
    _semana(servidor, movimiento=True)
    p = _abrir(abrir, servidor)
    datos = p.evaluate("fetch('/api/hoy').then((r) => r.json())")
    assert datos["movimiento"] and "7.900 pasos" in datos["movimiento"]["texto"]  # the server still sends both
    assert datos["proxima_carrera"]["texto"] == "Maratón inventado · en 23 días"
    hoy = p.locator("section#hoy")
    for frase in ("Movimiento del día", "7.900 pasos", "Próxima carrera", "Maratón inventado", "en 23 días"):
        expect(hoy).not_to_contain_text(frase)  # textContent: not even hidden for a screen reader
    expect(p.locator("#hoy-movimiento")).to_have_count(0)
    expect(p.locator("#hoy-carrera")).to_have_count(0)
    capturar(p, "178-hoy-entera-claro", completa=True)
    ir_a(p, "dia")  # Nutrición › Día keeps its breakdown of the expenditure (R-462)
    expect(p.locator("#gasto")).to_contain_text("7900 hechos")
    expect(p.locator("#gasto")).to_contain_text("movimiento del día: bici 25 min")


# -- R3, R4, R7 · C-722, C-723: each sport with its time and km, the bar against the one with the most time ---------

@TEMAS
@ANCHOS
def test_semana_por_deporte(servidor, abrir, capturar, tema, ancho):  # R3, R4 (portante), R7 · row 3
    _semana(servidor)
    p = _abrir(abrir, servidor, tema, ancho)
    filas = _deportes(p)
    expect(filas.locator(".nombre-deporte")).to_have_text(DEPORTES)
    # unit 180 (R-566): the gym says its time and its sessions
    expect(filas.locator(".valor-deporte")).to_have_text(["0 min", "1 h 14 · 32 km", "40 min · 6,6 km",
                                                          "45 min · 1 sesión"])
    expect(p.locator("#hoy-semana-plan .semana-hoy")).not_to_contain_text(re.compile(r"\d+ de \d+"))
    partes = [_parte_llena(filas.nth(i)) for i in range(4)]
    assert partes[1] == pytest.approx(1, abs=0.01), partes  # the bike: the most time, full
    assert partes[2] == pytest.approx(40 / 74, abs=0.02), partes  # the run, in proportion to its time
    assert partes[3] == pytest.approx(45 / 74, abs=0.02), partes  # the gym, by its time
    assert partes[0] == 0, partes  # nothing of swimming: empty
    for i in range(4):
        expect(filas.nth(i).locator(".barra-deporte")).to_be_visible()
        _una_linea(filas.nth(i).locator(".valor-deporte"), f"deporte {DEPORTES[i]}")  # R7
    _sin_scroll(p, ancho, f"semana-{tema}-{ancho}")
    assert p.evaluate(_CONTRASTE) == []
    p.locator("#hoy-semana-plan .semana-hoy").scroll_into_view_if_needed()
    capturar(p, f"178-semana-{tema}-{ancho}")


def test_semana_vacia_barras_vacias(servidor, abrir, capturar):  # R3, R4 · C-723
    servidor.hoy = LUNES
    servidor.ahora = datetime(2026, 10, 19, 8, 0)
    p = _abrir(abrir, servidor)
    filas = _deportes(p)
    expect(filas.locator(".valor-deporte")).to_have_text(["0 min", "0 min", "0 min", "0 min"])  # unit 180 (R-566)
    assert [_parte_llena(filas.nth(i)) for i in range(4)] == [0, 0, 0, 0]
    for i in range(4):
        expect(filas.nth(i).locator(".barra-deporte")).to_be_visible()
    p.locator("#hoy-semana-plan .semana-hoy").scroll_into_view_if_needed()
    capturar(p, "178-semana-vacia-claro")


# -- R6 · R-539, R-544: the food, the seven days, their arrows and their header, as they were -----------------------

def test_comida_y_siete_dias_igual(servidor, abrir):  # R6 · row 5
    _semana(servidor)
    servidor.registro.guardar([Alimento(nombre="Comida inventada", dia=JUEVES, cantidad=1, unidad="ración", kcal=1000,
                                        proteina_g=95, hidratos_g=300, grasa_g=24)],
                              hoy=JUEVES, texto="comida inventada", sin_cambios=True)
    p = _abrir(abrir, servidor)
    expect(p.locator("#hoy-macros-barras .macro-fila .nombre-macro")).to_have_text(["Proteína", "Hidratos", "Grasa"])
    expect(p.locator("#hoy-macros-barras .barra-macro")).to_have_count(3)
    expect(p.locator("#hoy-macros-barras .franja-macro")).to_have_count(2)
    expect(p.locator("#hoy-macros-barras .marca-macro")).to_have_count(1)
    p.locator("#hoy-comida .grande-hoy").click()
    expect(p.locator("#hoy-macros-semanas .macro-semana")).to_have_count(8)
    linea = p.locator("#hoy-semana-plan-linea")
    expect(linea).to_have_text("19–25 oct · 3 de 2")
    filas = p.locator("#hoy-semana-plan .dia-semana-plan")
    expect(filas).to_have_count(7)
    expect(filas.locator(".letra-dia")).to_have_text(list("LMXJVSD"))
    expect(p.locator("#hoy-semana-plan-anterior")).to_be_visible()
    expect(p.locator("#hoy-semana-plan-siguiente")).to_be_visible()
    p.locator("#hoy-semana-plan-anterior").click()
    # unit 180 (R-568): the week before shows its own totals (the swim of 40 min of every test server, Sunday 18)
    expect(linea).to_contain_text("12–18 oct")
    expect(p.locator("#hoy-semana-pie")).to_be_visible()
    expect(_deportes(p).locator(".valor-deporte")).to_have_text(["40 min", "0 min", "0 min", "0 min"])
    p.locator("#hoy-semana-plan-siguiente").click()
    expect(p.locator("#hoy-semana-pie")).to_be_visible()
    expect(linea).to_have_text("19–25 oct · 3 de 2")
