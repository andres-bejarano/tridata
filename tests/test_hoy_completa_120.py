"""Unit 120 (REC-61 of `ver-dia-movil`): «Hoy completa» — what GET /api/hoy adds and the kcal said in positive.

Plans: R-371..R-375 · C-470..C-475. R3, R4, R5 and R6 of the unit. `/api/hoy` brings, besides what it had, the phrase
of the kcal in positive (`comida_frase`, R-371), the objective of fat in grams (`grasa_objetivo_g`, R-372), the week by
sport with what the plan in course foresaw (`semana`, R-373), the next race of that plan (`proxima_carrera`, R-374) and
the last weight with the change of its 7-day mean in 14 days (`peso`, R-375). Every value is invented; nothing calls
Garmin or any outside service.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from unittest.mock import MagicMock

from starlette.testclient import TestClient

from tridata import hoy as modulo_hoy
from tridata.models import Activity
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, Alimento, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.plan import Planes
from tridata.storage import DataStore
from tridata.web import crear_app
from tridata.web.app import ESTATICOS

HOY = date(2026, 10, 21)  # a Wednesday: its week goes from Monday 19 to Sunday 25
LUNES = HOY - timedelta(days=2)


class Entorno:
    def __init__(self, tmp_path, hoy: date = HOY) -> None:
        self.hoy = hoy
        self.db = tmp_path / "data.sqlite3"
        self.ajustes = Ajustes(self.db)
        self.ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000},
                             desde=DESDE_SIEMPRE)
        self.registro = RegistroComidas(self.db)
        self.pesos = RegistroPeso(self.db)
        self.objetivos = ObjetivosDia(self.db)
        self.store = DataStore(self.db)
        self.planes = Planes(self.db)
        self.cliente = TestClient(crear_app(self.registro, MagicMock(), self.ajustes, hoy=lambda: self.hoy,
                                            pesos=self.pesos, objetivos=self.objetivos, store=self.store,
                                            ahora=lambda: datetime.combine(self.hoy, datetime.min.time())))

    def hoy_api(self) -> dict:
        r = self.cliente.get("/api/hoy")
        assert r.status_code == 200
        return r.json()

    def plan(self, carreras: list[dict], sesiones: list[dict]) -> int:
        datos = {"nombre": "plan inventado", "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}],
                 "carreras": [{"apartado": 0, "estado": "", "principal": False, **c} for c in carreras],
                 "sesiones": [{"apartado": 0, "bloques": [], "clave": False, **s} for s in sesiones]}
        return self.planes.crear(datos, datetime(2026, 10, 1, 9, 0))


def _actividad(ident: str, dia: date, tipo: str, segundos: float, metros: float | None = None) -> Activity:
    return Activity(activity_id=ident, activity_date=dia, activity_type=tipo, name=f"{tipo} inventado",
                    duration_seconds=segundos, distance_meters=metros)


# -- R3 · R-371, C-470, C-471: the kcal in positive ------------------------------------------------------------------

def test_frase_kcal_en_positivo():  # R3 · C-470, C-471
    assert modulo_hoy.frase_kcal(2280 - 1640) == {"antes": "A", "cifra": "640", "despues": "kcal del objetivo",
                                       "texto": "A 640 kcal del objetivo", "encima": False}
    assert modulo_hoy.frase_kcal(2280 - 2400) == {"antes": "", "cifra": "120", "despues": "kcal por encima del objetivo",
                                       "texto": "120 kcal por encima del objetivo", "encima": True}
    assert modulo_hoy.frase_kcal(1040.4)["texto"] == "A 1.040 kcal del objetivo"  # the thousands point always
    assert modulo_hoy.frase_kcal(-0.3)["texto"] == "A 0 kcal del objetivo"  # never «−0» nor «0 por encima»


def test_api_hoy_dice_la_frase_de_la_comida(tmp_path):  # R3 · C-470
    e = Entorno(tmp_path)
    e.registro.guardar([Alimento(nombre="comida inventada", dia=HOY, cantidad=1, unidad="ración", kcal=760)],
                       hoy=HOY, texto="comida", sin_cambios=True)
    h = e.hoy_api()
    assert h["comida_frase"] == modulo_hoy.frase_kcal(h["comida"]["queda_kcal"])
    assert h["comida_frase"]["texto"].startswith("A ")


def test_ninguna_pantalla_dice_ya_te_quedan():  # R3 · R-371: Hoy and the big figure of Nutrición
    for fichero, viejo in (("index.html", "Te quedan para comer"), ("index.html", "kcal te quedan"),
                           ("app.js", '"Te quedan para comer"'), ("app.js", '"Te has pasado"'),
                           ("hoy.js", '"kcal te quedan"'), ("hoy.js", '"kcal te has pasado"')):
        assert viejo not in (ESTATICOS / fichero).read_text(encoding="utf-8"), (fichero, viejo)
    assert "kcal del objetivo" in (ESTATICOS / "app.js").read_text(encoding="utf-8")
    assert "kcal por encima del objetivo" in (ESTATICOS / "app.js").read_text(encoding="utf-8")


# -- R4 · R-372, C-472: the fat in grams --------------------------------------------------------------------------------

def test_api_hoy_trae_el_objetivo_de_grasa_en_gramos(tmp_path):  # R4 · C-472
    h = Entorno(tmp_path).hoy_api()
    # G-65: at least 20 % of the kcal of the day's objective, in grams (9 kcal a gram)
    assert h["grasa_objetivo_g"] == round(h["comida"]["objetivo_kcal"] * 20 / 100 / 9)
    assert h["grasa_objetivo_g"] > 0


# -- R5 · R-373, C-473: the week by sport ------------------------------------------------------------------------------

def _semana_de_prueba(e: Entorno) -> None:
    """C-473: 2,4 km swum, 3 h 10 of bike, 24 km run (10 + 14), one gym session; and last Sunday's run, which is
    another week."""
    e.store.save_activities([
        _actividad("nado", LUNES, "lap_swimming", 3000, 2400),
        _actividad("bici", LUNES + timedelta(days=1), "road_biking", 11400, 95000),
        _actividad("correr-1", LUNES, "running", 3000, 10000),
        _actividad("correr-2", HOY, "running", 4200, 14000),
        _actividad("gimnasio", LUNES + timedelta(days=1), "strength_training", 3600),
        _actividad("domingo-pasado", LUNES - timedelta(days=1), "running", 6000, 20000)])


def test_semana_sin_plan_solo_lo_hecho(tmp_path):  # R5 · R-373
    e = Entorno(tmp_path)
    _semana_de_prueba(e)
    s = e.hoy_api()["semana"]
    assert (s["lunes"], s["domingo"]) == ("2026-10-19", "2026-10-25")
    assert [d["clave"] for d in s["deportes"]] == ["natacion", "bici", "carrera", "gimnasio"]
    por = {d["clave"]: d for d in s["deportes"]}
    assert [por[k]["nombre"] for k in ("natacion", "bici", "carrera", "gimnasio")] == [
        "Natación", "Bici", "Carrera", "Gimnasio"]
    assert por["natacion"]["texto"] == "2,4 km" and por["natacion"]["km"] == 2.4
    assert por["bici"]["texto"] == "3 h 10" and por["bici"]["segundos"] == 11400
    assert por["carrera"]["texto"] == "24 km" and por["carrera"]["sesiones"] == 2  # not last Sunday's
    assert por["gimnasio"]["texto"] == "1 sesión" and por["gimnasio"]["sesiones"] == 1
    assert all(d["previstas"] is None for d in s["deportes"])  # no plan: nothing foreseen
    assert s["sesiones"] is None


def test_semana_con_el_plan_n_de_m(tmp_path):  # R5 · C-473
    e = Entorno(tmp_path)
    _semana_de_prueba(e)
    dia = lambda n: (LUNES + timedelta(days=n)).isoformat()  # noqa: E731
    e.plan([{"nombre": "Maratón de prueba", "fecha": "2026-12-06", "objetivo": "2:59", "principal": True}], [
        {"fecha": dia(0), "titulo": "Natación técnica"},
        {"fecha": dia(1), "titulo": "Gimnasio: fuerza tren inferior"},
        {"fecha": dia(1), "titulo": "Rodaje Z2"},
        {"fecha": dia(3), "titulo": "Circuito"},  # its saved sport says gym, its title does not
        {"fecha": dia(4), "titulo": "Descanso"},  # a rest day is not a session of any sport
        {"fecha": dia(5), "titulo": "Bici larga"},
        {"fecha": dia(6), "titulo": "Tirada larga"},
        {"fecha": dia(7), "titulo": "Rodaje de la semana que viene"}])
    with sqlite3.connect(e.db) as conn:  # unit 113: the sport saved in the session wins over its title
        conn.execute("UPDATE plan_sesion SET deporte = 'fuerza' WHERE titulo = 'Circuito'")
    s = e.hoy_api()["semana"]
    por = {d["clave"]: d for d in s["deportes"]}
    assert {k: por[k]["previstas"] for k in por} == {"natacion": 1, "bici": 1, "carrera": 2, "gimnasio": 2}
    assert (por["gimnasio"]["sesiones"], por["gimnasio"]["previstas"]) == (1, 2)  # «1 de 2»
    assert s["sesiones"] == {"hechas": 5, "previstas": 6}


# -- R6 · R-374, C-474: the next race of the plan in course ------------------------------------------------------------

def test_proxima_carrera_del_plan_en_curso(tmp_path):  # R6 · C-474
    e = Entorno(tmp_path, hoy=date(2026, 12, 2))
    e.plan([{"nombre": "Media de prueba", "fecha": "2026-11-15", "objetivo": "1:25"},
            {"nombre": "Maratón de Valencia", "fecha": "2026-12-06", "objetivo": "2:59", "principal": True},
            {"nombre": "San Silvestre", "fecha": "2026-12-31", "objetivo": ""}], [])
    c = e.hoy_api()["proxima_carrera"]
    assert c == {"nombre": "Maratón de Valencia", "fecha": "2026-12-06", "dias": 4, "objetivo": "2:59",
                 "texto": "Maratón de Valencia · en 4 días"}  # unit 160 (R-496): one line, no objective


def test_proxima_carrera_hoy_y_sin_objetivo(tmp_path):  # R6 · R-374
    e = Entorno(tmp_path, hoy=date(2026, 12, 6))
    e.plan([{"nombre": "Maratón de Valencia", "fecha": "2026-12-06", "objetivo": "", "principal": True}], [])
    assert e.hoy_api()["proxima_carrera"]["texto"] == "Maratón de Valencia · hoy"  # unit 160 (R-496)
    e.hoy = date(2026, 12, 5)
    assert e.hoy_api()["proxima_carrera"]["texto"] == "Maratón de Valencia · mañana"


def test_sin_plan_o_sin_carreras_por_delante_no_hay_tarjeta(tmp_path):  # R6 · R-374
    e = Entorno(tmp_path, hoy=date(2026, 12, 2))
    assert e.hoy_api()["proxima_carrera"] is None
    e.plan([{"nombre": "Media de prueba", "fecha": "2026-11-15", "objetivo": "1:25", "principal": True}], [])
    assert e.hoy_api()["proxima_carrera"] is None  # all of them behind


# -- R6 · R-375, C-475: the weight and its trend -----------------------------------------------------------------------

def test_peso_con_su_tendencia_de_14_dias(tmp_path):  # R6 · C-475
    e = Entorno(tmp_path)
    for hace in range(21):  # three weeks: 72,0 the first, 71,7 the second, 71,4 this one
        kg = 72.0 if hace >= 14 else (71.7 if hace >= 7 else 71.4)
        e.pesos.apuntar(HOY - timedelta(days=hace), kg, hoy=HOY)
    p = e.hoy_api()["peso"]
    assert p["kg"] == 71.4 and p["dia"] == HOY.isoformat()
    assert p["cambio_kg"] == -0.6
    assert p["texto"] == "−0,6 en 14 días"  # unit 160 (R-497): the line says the kg before it
    assert "serie" not in p  # unit 160 (R-497): no chart


def test_peso_sin_nada_con_que_comparar(tmp_path):  # R6 · R-375
    e = Entorno(tmp_path)
    assert e.hoy_api()["peso"] is None  # no weight at all: no card
    e.pesos.apuntar(HOY - timedelta(days=2), 70.5, hoy=HOY)
    p = e.hoy_api()["peso"]
    assert (p["kg"], p["dia"], p["cambio_kg"], p["texto"]) == (70.5, "2026-10-19", None, None)


def test_peso_que_sube(tmp_path):  # R6 · R-375: «+», never a «−» for a gain
    e = Entorno(tmp_path)
    e.pesos.apuntar(HOY - timedelta(days=14), 70.0, hoy=HOY)
    e.pesos.apuntar(HOY, 70.3, hoy=HOY)
    assert e.hoy_api()["peso"]["texto"] == "+0,3 en 14 días"  # unit 160 (R-497)
