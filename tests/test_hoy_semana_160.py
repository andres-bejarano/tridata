"""Unit 160 (REC-84, REC-85 of `ver-dia-movil`): «Semana del plan» in GET /api/hoy, and the race and the weight in one
line each.

Plans: R-489..R-493, R-496..R-498, G-91, G-92 · C-612, C-617, C-618, C-622..C-625. R1, R2, R5, R6, R7, R9 and R10 of
the unit. The state of the past days is the one of unit 159 (`plan.estado_sesiones.dias`), compared here with what
GET /api/plan/semana/N says for the same days. Every value is invented; nothing calls Garmin or any outside service.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from unittest.mock import MagicMock

from starlette.testclient import TestClient

from tridata.models import Activity
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.plan import Planes
from tridata.storage import DataStore
from tridata.web import crear_app

MIERCOLES = date(2026, 10, 21)  # its week goes from Monday 19 to Sunday 25
LUNES = date(2026, 10, 19)


def dia(n: int) -> str:
    return (LUNES + timedelta(days=n)).isoformat()


class Entorno:
    def __init__(self, tmp_path, hoy: date = MIERCOLES) -> None:
        self.hoy = hoy
        self.db = tmp_path / "data.sqlite3"
        self.ajustes = Ajustes(self.db)
        self.ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000},
                             desde=DESDE_SIEMPRE)
        self.pesos = RegistroPeso(self.db)
        self.store = DataStore(self.db)
        self.planes = Planes(self.db)
        self.cliente = TestClient(crear_app(RegistroComidas(self.db), MagicMock(), self.ajustes, hoy=lambda: self.hoy,
                                            pesos=self.pesos, objetivos=ObjetivosDia(self.db), store=self.store,
                                            ahora=lambda: datetime.combine(self.hoy, datetime.min.time())))

    def hoy_api(self) -> dict:
        r = self.cliente.get("/api/hoy")
        assert r.status_code == 200
        return r.json()

    def plan(self, sesiones: list[tuple[str, str, list[str]]], carreras: list[dict] | None = None) -> int:
        carreras = carreras or [{"nombre": "Maratón de Valencia", "fecha": "2026-12-06", "objetivo": "2:59",
                                 "principal": True}]
        return self.planes.crear({
            "nombre": "plan inventado",
            "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
            "carreras": [{"apartado": 0, "estado": "", "principal": False, "objetivo": "", **c} for c in carreras],
            "semanas": [{"apartado": 1, "n": 1, "desde": dia(0), "hasta": dia(6), "previsto_s": 6 * 3600,
                         "clave": "", "hecho_plan_s": None, "hecho_plan_km": None}],
            "sesiones": [{"apartado": 1, "fecha": f, "titulo": t, "bloques": b, "clave": False}
                         for f, t, b in sesiones]}, datetime(2026, 10, 1, 9, 0))


C612 = [(dia(0), "Rodaje suave 40′ con el perro", []), (dia(1), "Bici suave 60′", []),
        (dia(2), "Series 3×2 km", ["15' suave", "3×2000 a 4:10 (2' rec)", "10' suave"]), (dia(2), "Fuerza pierna", []),
        (dia(4), "Fuerza", []), (dia(5), "Tirada 1 h 40", []), (dia(6), "Rodaje 45′", [])]


def _nombres(s: dict) -> list[list[str]]:
    return [[x["nombre"] for x in d["sesiones"]] for d in s["dias"]]


# -- R1 · R-489, C-612: the week of the plan with a short name per session ---------------------------------------------

def test_semana_del_plan_en_api_hoy(tmp_path):  # R1 (portante), R6 · C-612
    e = Entorno(tmp_path)
    e.plan(C612)
    s = e.hoy_api()["semana_plan"]
    assert (s["lunes"], s["domingo"]) == ("2026-10-19", "2026-10-25")
    assert [d["letra"] for d in s["dias"]] == list("LMXJVSD")
    assert [d["fecha"] for d in s["dias"]] == [dia(i) for i in range(7)]
    assert _nombres(s) == [["Easy Run"], ["Easy Bike"], ["Series", "Gym"], [], ["Gym"], ["Long Run"], ["Easy Run"]]
    assert [d["hoy"] for d in s["dias"]] == [False, False, True, False, False, False, False]  # only today
    assert [d["pasado"] for d in s["dias"]] == [True, True, False, False, False, False, False]
    assert all(x["id"] for d in s["dias"] for x in d["sesiones"])


def test_el_titulo_largo_no_cambia_en_el_plan(tmp_path):  # R4 · C-614: Fitness › Plan still says «Social run»
    e = Entorno(tmp_path)
    ident = e.plan([(dia(3), "Social run", ["65'"])])
    assert _nombres(e.hoy_api()["semana_plan"])[3] == ["Easy Run"]
    semana = e.cliente.get(f"/api/plan/semana/1?id={ident}").json()
    assert semana["dias"][3]["sesiones"][0]["titulo"] == "Social run"
    assert semana["dias"][3]["sesiones"][0]["bloques"] == ["65'"]


# -- R2 · R-489, C-618 (modified by unit 168, R8): without a plan in course the week still is, with what was done -----

def test_sin_plan_la_semana_sale_con_lo_hecho(tmp_path):  # R2 · C-618 modified by unit 168 (R8)
    e = Entorno(tmp_path)
    e.store.save_activities([Activity(activity_id="mar", activity_date=LUNES + timedelta(days=1),
                                      activity_type="running", name="Carrera inventada", duration_seconds=2400,
                                      moving_duration_seconds=2400, distance_meters=8000)])
    h = e.hoy_api()
    s = h["semana_plan"]
    assert (s["lunes"], s["planeadas"], s["fuera"]) == ("2026-10-19", 0, 1)  # «Semana … · 1 fuera del plan»
    assert all(d["sesiones"] == [] for d in s["dias"])
    assert [a["actividad_id"] for a in s["dias"][1]["fuera_del_plan"]] == ["mar"]
    assert h["semana"]["deportes"]  # the rest of Hoy as before
    assert h["entreno_previsto"] == []


def test_semana_sin_nada_del_plan_sale_vacia(tmp_path):  # R2 → unit 168 (R8): never None, nothing planned
    e = Entorno(tmp_path)
    e.plan([("2026-11-20", "Rodaje 45′", [])])
    s = e.hoy_api()["semana_plan"]
    assert (s["planeadas"], s["hechas"], s["fuera"]) == (0, 0, 0)
    assert _nombres(s) == [[]] * 7


# -- R5 · G-92: the day of a race --------------------------------------------------------------------------------------

def test_dia_de_carrera_con_y_sin_sesion(tmp_path):  # R5 · G-92
    e = Entorno(tmp_path)
    e.plan([(dia(4), "Media inventada", []), (dia(4), "Fuerza", [])],
           carreras=[{"nombre": "Media inventada", "fecha": dia(4)}, {"nombre": "10K inventado", "fecha": dia(5)},
                     {"nombre": "Maratón de Valencia", "fecha": "2026-12-06", "principal": True}])
    n = _nombres(e.hoy_api()["semana_plan"])
    assert n[4] == ["Race", "Gym"]  # the run of that day is the race
    assert n[5] == ["Race"]  # no session: «Race» instead of «—»
    assert n[6] == []


# -- R7 · R-492, G-91, C-617: the past days with the state of Fitness › Plan -------------------------------------------

def test_estado_de_los_dias_pasados_igual_que_fitness_plan(tmp_path):  # R7 · C-617
    e = Entorno(tmp_path, hoy=date(2026, 10, 22))  # Thursday
    ident = e.plan([(dia(0), "Rodaje 40′", []), (dia(1), "Bici suave 60′", []), (dia(2), "Series 3×2 km", []),
                    (dia(3), "Rodaje 45′", []), (dia(5), "Tirada 1 h 40", [])])
    e.store.save_activities([
        Activity(activity_id="lun", activity_date=LUNES, activity_type="running", name="Rodaje inventado",
                 duration_seconds=2400, moving_duration_seconds=2400, distance_meters=8000),
        Activity(activity_id="mar", activity_date=LUNES + timedelta(days=1), activity_type="road_biking",
                 name="Bici inventada", duration_seconds=3600, moving_duration_seconds=3600, distance_meters=30000),
        Activity(activity_id="jue", activity_date=date(2026, 10, 22), activity_type="running", name="Rodaje de hoy",
                 duration_seconds=2700, moving_duration_seconds=2700, distance_meters=9000)])
    lunes_id = next(s["id"] for s in e.planes.sesiones_entre(ident, LUNES, LUNES))
    e.planes.marcar_no_hecha(lunes_id, "me dolía", date(2026, 10, 22))  # done in Garmin, marked «no hecha»
    s = e.hoy_api()["semana_plan"]
    estados = [[x["estado"] for x in d["sesiones"]] for d in s["dias"]]
    # unit 168 (R3): today, once done, with its state; after today, no mark
    assert estados == [["no_hecha"], ["hecha"], ["no_hecha"], ["hecha"], [], [None], []]
    plan = e.cliente.get(f"/api/plan/semana/1?id={ident}").json()
    for d_hoy, d_plan in zip(s["dias"][:4], plan["dias"][:4], strict=True):  # the same as Fitness › Plan
        assert [x["estado"] for x in d_hoy["sesiones"]] == [x["estado"] for x in d_plan["sesiones"]]


def test_sesion_quitada_no_sale(tmp_path):  # R7: a removed session is not there
    e = Entorno(tmp_path, hoy=date(2026, 10, 22))
    ident = e.plan([(dia(1), "Bici suave 60′", []), (dia(1), "Rodaje 40′", [])])
    quitar = next(s["id"] for s in e.planes.sesiones_entre(ident, LUNES, LUNES + timedelta(days=1))
                  if s["titulo"] == "Rodaje 40′")
    e.planes.quitar_sesion_pasada(quitar, date(2026, 10, 22))
    assert _nombres(e.hoy_api()["semana_plan"])[1] == ["Easy Bike"]


# -- R9 · R-496, C-622, C-623: the next race in one line ---------------------------------------------------------------

def test_proxima_carrera_en_una_linea(tmp_path):  # R9 · C-622, C-623
    e = Entorno(tmp_path, hoy=date(2026, 11, 13))
    e.plan([], carreras=[{"nombre": "Maratón de Valencia", "fecha": "2026-12-06", "objetivo": "2:59",
                          "principal": True}])
    c = e.hoy_api()["proxima_carrera"]
    assert c["texto"] == "Maratón de Valencia · en 23 días"
    assert "objetivo" not in c["texto"]
    e.hoy = date(2026, 12, 5)
    assert e.hoy_api()["proxima_carrera"]["texto"] == "Maratón de Valencia · mañana"
    e.hoy = date(2026, 12, 6)
    assert e.hoy_api()["proxima_carrera"]["texto"] == "Maratón de Valencia · hoy"
    e.hoy = date(2026, 12, 7)
    assert e.hoy_api()["proxima_carrera"] is None  # no race ahead


# -- R10 · R-497, C-624, C-625: the weight in one line -----------------------------------------------------------------

def test_peso_en_una_linea(tmp_path):  # R10 · C-624, C-625
    e = Entorno(tmp_path)
    assert e.hoy_api()["peso"] is None  # no weight: no line
    e.pesos.apuntar(MIERCOLES - timedelta(days=2), 78.4, hoy=MIERCOLES)
    p = e.hoy_api()["peso"]
    assert (p["kg"], p["dia"], p["texto"]) == (78.4, "2026-10-19", None)  # the line says «último, 19 oct»
    assert "serie" not in p
    for hace in range(21):  # down: 79,0 → 78,4
        e.pesos.apuntar(MIERCOLES - timedelta(days=hace), 79.0 if hace >= 14 else (78.7 if hace >= 7 else 78.4),
                        hoy=MIERCOLES)
    assert e.hoy_api()["peso"]["texto"] == "−0,6 en 14 días"


def test_peso_que_sube_en_una_linea(tmp_path):  # R10 · C-624: «+0,3»
    e = Entorno(tmp_path)
    e.pesos.apuntar(MIERCOLES - timedelta(days=14), 78.0, hoy=MIERCOLES)
    e.pesos.apuntar(MIERCOLES, 78.3, hoy=MIERCOLES)
    p = e.hoy_api()["peso"]
    assert p["texto"] == "+0,3 en 14 días"
    assert "serie" not in p
