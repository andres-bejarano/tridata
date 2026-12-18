"""Unit 168 (REC-84, REC-86 of `ver-dia-movil`; S-146 of `llevar-plan`): the week alive in Hoy.

Plans: R-489, R-493, R-506, R-507, R-508, G-91, G-94, S-146 · C-612, C-617, C-618 (modified), C-643, C-644, C-645,
C-646, C-647. R1..R9 of the unit (R10 is the E2E).

- R4 (S-146): «cambiada» is marked in `plan_sesion` by the four paths that move or change a session after it was put
  in the plan (`mover_sesion`, `cambiar_sesion`, `reescribir_sesion`, `aplicar_garmin`), never by the hour, the short
  name, the sport or «no hecha»; `plan.estado_sesiones.dias` says `cambiada` where it said `hecha`.
- R3, R7, R9: the states of each day, and the activity of a session done (the first of its sport that day by hour).
- R1, R2, R5, R8: `web/hoy_semana.semana_viva` in /api/hoy (`semana_plan`) and GET /api/hoy/semana?lunes=, each state
  the same one GET /api/plan/semana/N says for that day (G-94).

Every value is invented; nothing calls Garmin, Google or any outside service, nothing touches `~/.tridata`.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta

import pytest
from test_hoy_semana_160 import LUNES, Entorno, dia

from tridata.models import Activity
from tridata.plan import Planes, estado_sesiones
from tridata.plan.desde_garmin import Cambios
from tridata.web import hoy_semana

VIERNES = date(2026, 10, 23)  # «al abrirla el viernes» (R3); its week goes from Monday 19 to Sunday 25 of October


def actividad(ident: str, dia_: date, tipo: str, minutos: int, hora: str = "18:30:00") -> Activity:
    return Activity(activity_id=ident, activity_date=dia_, activity_type=tipo, name=f"Actividad inventada {ident}",
                    duration_seconds=minutos * 60, moving_duration_seconds=minutos * 60, distance_meters=minutos * 200,
                    start_time_local=f"{dia_.isoformat()} {hora}")


# -- the plan of R3: Monday Easy Run done, «Series» moved from Monday to Tuesday and done as a run, Wednesday's Easy
#    Bike not done, Thursday a run out of the plan; today (Friday) a gym; the weeks before and after with sessions ------

R3 = [(dia(-7), "Rodaje 45′", []), (dia(-5), "Bici suave 60′", []),  # the week before
      (dia(0), "Rodaje suave 40′", ["40' suave"]), (dia(0), "Series 3×2 km", ["15' suave", "3×2000 a 4:10", "10' suave"]),
      (dia(2), "Bici suave 60′", ["60' Z2"]), (dia(4), "Fuerza", []), (dia(5), "Tirada 1 h 40", []),
      (dia(6), "Descanso", []),
      (dia(8), "Rodaje 45′", []), (dia(10), "Series 5×1 km", ["5×1000 a 4:00"])]  # the week after


def plan_de_tres_semanas(e: Entorno, sesiones: list[tuple[str, str, list[str]]]) -> int:
    """The plan of `sesiones` with the week before (n 1), this one (n 2) and the one after (n 3)."""
    return e.planes.crear({
        "nombre": "plan inventado",
        "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón inventado", "fecha": "2026-12-06", "objetivo": "2:59",
                      "estado": "", "principal": True}],
        "semanas": [{"apartado": 1, "n": n + 2, "desde": dia(7 * n), "hasta": dia(7 * n + 6), "previsto_s": 6 * 3600,
                     "clave": "", "hecho_plan_s": None, "hecho_plan_km": None} for n in (-1, 0, 1)],
        "sesiones": [{"apartado": 1, "fecha": f, "titulo": t, "bloques": b, "clave": False} for f, t, b in sesiones]},
        datetime(2026, 10, 1, 9, 0))


def entorno_r3(tmp_path, hoy: date = VIERNES) -> tuple[Entorno, int]:
    e = Entorno(tmp_path, hoy=hoy)
    ident = plan_de_tres_semanas(e, R3)
    series = next(s["id"] for s in e.planes.sesiones_entre(ident, LUNES, LUNES) if s["titulo"].startswith("Series"))
    e.planes.mover_sesion(series, dia(1), LUNES)  # moved on Monday morning, to Tuesday
    e.store.save_activities([
        actividad("lun", LUNES, "running", 40),
        actividad("mar", LUNES + timedelta(days=1), "running", 50),  # done «como rodaje»: the app does not judge it
        actividad("jue", LUNES + timedelta(days=3), "running", 40),  # out of the plan
        actividad("pasada", LUNES - timedelta(days=7), "running", 45),  # the week before: its Monday done
    ])
    return e, ident


def _sesiones(semana: dict, i: int) -> list[tuple[str, str | None]]:
    return [(s["nombre"], s["estado"]) for s in semana["dias"][i]["sesiones"]]


# == R4 · S-146: «cambiada» by the four paths, and by nothing else ====================================================

class Plan:
    def __init__(self, tmp_path) -> None:
        self.e = Entorno(tmp_path, hoy=LUNES)
        self.id = self.e.plan([(dia(1), "Rodaje 40′", ["40' suave"]), (dia(2), "Series 3×2 km", ["3×2000"]),
                               (dia(3), "Bici 60′", ["60' Z2"])])
        self.planes: Planes = self.e.planes

    def ids(self) -> list[int]:
        return [s["id"] for s in self.planes.sesiones_entre(self.id, LUNES, LUNES + timedelta(days=13))]

    def cambiada(self) -> dict[str, bool]:
        return {s["titulo"]: s.get("cambiada", False) for s in
                self.planes.sesiones_entre(self.id, LUNES, LUNES + timedelta(days=13))}


@pytest.fixture
def p(tmp_path) -> Plan:
    return Plan(tmp_path)


def test_sin_tocar_no_hay_ninguna_cambiada(p):  # R4
    assert p.cambiada() == {"Rodaje 40′": False, "Series 3×2 km": False, "Bici 60′": False}


def test_mover_de_dia_la_marca(p):  # R4 · «Mover»
    rodaje, series, _ = p.ids()
    p.planes.mover_sesion(rodaje, dia(4), LUNES)
    p.planes.mover_sesion(series, dia(2), LUNES)  # to the day it already had: not a move
    assert p.cambiada() == {"Rodaje 40′": True, "Series 3×2 km": False, "Bici 60′": False}


def test_editar_titulo_o_bloques_la_marca_y_la_hora_no(p):  # R4 · «Editar»
    rodaje, series, bici = p.ids()
    p.planes.cambiar_sesion(rodaje, "Rodaje 50′", ["40' suave"], LUNES)  # another title
    p.planes.cambiar_sesion(series, "Series 3×2 km", ["3×2000", "10' suave"], LUNES)  # other blocks
    p.planes.cambiar_sesion(bici, "Bici 60′", ["60' Z2"], LUNES, hora="07:30")  # only the hour
    assert p.cambiada() == {"Rodaje 50′": True, "Series 3×2 km": True, "Bici 60′": False}


def test_la_tarjeta_del_equipo_la_marca_y_la_hora_no(p):  # R4 · a card of the team (`reescribir_sesion`)
    rodaje, series, bici = p.ids()
    assert p.planes.reescribir_sesion(rodaje, ["50' suave"])
    assert p.planes.reescribir_sesion(series, ["3×2000"], titulo="Series 4×2 km")
    assert p.planes.reescribir_sesion(bici, ["60' Z2"], hora="19:00")  # the same blocks, another hour
    assert p.cambiada() == {"Rodaje 40′": True, "Series 4×2 km": True, "Bici 60′": False}


def test_garmin_manda_la_marca_y_el_deporte_no(p):  # R4 · a pass of «Garmin manda» (`aplicar_garmin`)
    rodaje, series, bici = p.ids()
    p.planes.aplicar_garmin(p.id, Cambios(
        actualizar={rodaje: {"fecha": dia(5)}, series: {"bloques": ["3×2000", "5' suave"]},
                    bici: {"deporte": "bici", "garmin_revisado": dia(0), "titulo": "Bici 60′"}},
        anadir=[{"fecha": dia(6), "titulo": "Natación 30′", "bloques": ["30'"], "deporte": "natacion"}]))
    assert p.cambiada() == {"Rodaje 40′": True, "Series 3×2 km": True, "Bici 60′": False, "Natación 30′": False}


def test_nombre_corto_y_no_hecha_no_la_marcan(p):  # R4
    rodaje, series, _ = p.ids()
    p.planes.poner_nombre_corto(series, "Intervals")
    p.planes.marcar_no_hecha(rodaje, "me dolía", LUNES + timedelta(days=2))
    p.planes.deshacer_no_hecha(rodaje, LUNES + timedelta(days=2))
    assert not any(p.cambiada().values())


def test_una_base_sin_la_columna_la_gana_sin_perder_filas(tmp_path):  # R4: the ALTER on a base of before
    p = Plan(tmp_path)
    with sqlite3.connect(p.e.db) as conn:
        conn.execute("ALTER TABLE plan_sesion DROP COLUMN cambiada")
        antes = conn.execute("SELECT id, fecha, titulo, bloques FROM plan_sesion ORDER BY id").fetchall()
    planes = Planes(p.e.db)
    with sqlite3.connect(p.e.db) as conn:
        assert "cambiada" in {f[1] for f in conn.execute("PRAGMA table_info(plan_sesion)")}
        assert conn.execute("SELECT id, fecha, titulo, bloques FROM plan_sesion ORDER BY id").fetchall() == antes
    assert [s.get("cambiada", False) for s in planes.sesiones_entre(p.id, LUNES, LUNES + timedelta(days=6))] == [False] * 3


# == R3, R4, R7, R8, R9 · G-88, G-91, G-94: the states of each day (`estado_sesiones.dias`) ===========================

def _dias(e: Entorno, ident: int | None, hoy: date = VIERNES) -> dict:
    return estado_sesiones.dias(e.planes, ident, e.store, LUNES, LUNES + timedelta(days=6), hoy, con_actividad=True)


def test_estados_del_ejemplo(tmp_path):  # R3, R4, R7 · C-644
    e, ident = entorno_r3(tmp_path)
    d = _dias(e, ident)
    estado = {f: [(s["titulo"], s["estado"]) for s in v["sesiones"]] for f, v in d.items()}
    assert estado[dia(0)] == [("Rodaje suave 40′", "hecha")]
    assert estado[dia(1)] == [("Series 3×2 km", "cambiada")]
    assert estado[dia(2)] == [("Bici suave 60′", "no_hecha")]
    assert estado[dia(3)] == [] and [a["actividad_id"] for a in d[dia(3)]["fuera_del_plan"]] == ["jue"]
    assert estado[dia(4)] == [("Fuerza", "hoy")]
    assert estado[dia(5)] == [("Tirada 1 h 40", "pendiente")]
    assert estado[dia(6)] == [("Descanso", "descanso")]
    actividades = {s["titulo"]: s["actividad"] for v in d.values() for s in v["sesiones"]}
    assert actividades == {"Rodaje suave 40′": {"id": "lun", "deporte": "carrera"},
                           "Series 3×2 km": {"id": "mar", "deporte": "carrera"},
                           "Bici suave 60′": None, "Fuerza": None, "Tirada 1 h 40": None, "Descanso": None}


def test_sin_con_actividad_la_sesion_no_cambia_de_forma(tmp_path):  # unit 159's shape stays (Fitness › Plan)
    e, ident = entorno_r3(tmp_path)
    d = estado_sesiones.dias(e.planes, ident, e.store, LUNES, LUNES + timedelta(days=6), VIERNES)
    assert all("actividad" not in s for v in d.values() for s in v["sesiones"])
    assert [s["estado"] for s in d[dia(1)]["sesiones"]] == ["cambiada"]


@pytest.mark.parametrize(("caso", "esperado"), [
    ("movida_sin_hacer", "no_hecha"),  # moved and not done: «no hecha» as always
    ("movida_y_marcada", "no_hecha"),  # marked «no hecha» with a note: struck through, its activity not out of plan
    ("hoy_hecha", "hecha"),
    ("hoy_movida_y_hecha", "cambiada"),
    ("hoy_sin_hacer", "hoy"),
])
def test_estados_parametrizados(tmp_path, caso, esperado):  # R3, R4, R9
    e = Entorno(tmp_path, hoy=LUNES)
    ident = e.plan([(dia(2), "Rodaje 45′", ["45'"])])
    (sesion,) = e.planes.sesiones_entre(ident, LUNES, LUNES + timedelta(days=6))
    if "movida" in caso:
        e.planes.mover_sesion(sesion["id"], dia(1), LUNES)
    fecha = date.fromisoformat(dia(1) if "movida" in caso else dia(2))
    hoy = fecha + timedelta(days=1) if not caso.startswith("hoy") else fecha
    if caso in ("movida_y_marcada", "hoy_hecha", "hoy_movida_y_hecha"):
        e.store.save_activities([actividad("a", fecha, "running", 45)])
    if caso == "movida_y_marcada":
        e.planes.marcar_no_hecha(sesion["id"], "me dolía", hoy)
    d = _dias(e, ident, hoy)
    (s,) = d[fecha.isoformat()]["sesiones"]
    assert s["estado"] == esperado
    assert s["actividad"] == ({"id": "a", "deporte": "carrera"} if esperado in ("hecha", "cambiada") else None)
    assert d[fecha.isoformat()]["fuera_del_plan"] == []


def test_la_actividad_es_la_primera_por_hora(tmp_path):  # R7: the first of its sport that day by hour
    e = Entorno(tmp_path, hoy=VIERNES)
    ident = e.plan([(dia(0), "Rodaje 40′", [])])
    e.store.save_activities([actividad("a-tarde", LUNES, "running", 30, "19:00:00"),
                             actividad("z-manana", LUNES, "running", 40, "07:00:00"),
                             actividad("bici", LUNES, "road_biking", 70, "06:00:00")])
    (s,) = _dias(e, ident)[dia(0)]["sesiones"]
    assert s["actividad"] == {"id": "z-manana", "deporte": "carrera"}


def test_desplazamiento_y_dos_sesiones_con_una_actividad(tmp_path):  # R9 · G-88, G-91
    e = Entorno(tmp_path, hoy=VIERNES)
    ident = e.plan([(dia(0), "Rodaje 40′", []), (dia(0), "Rodaje 20′ por la tarde", []),
                    (dia(1), "Bici suave 60′", [])])
    e.store.save_activities([actividad("una", LUNES, "running", 40),
                             actividad("ir-al-curro", LUNES + timedelta(days=1), "road_biking", 30)])
    d = _dias(e, ident)
    assert [s["estado"] for s in d[dia(0)]["sesiones"]] == ["hecha", "hecha"]  # G-91, literal
    assert d[dia(0)]["fuera_del_plan"] == []
    assert [s["estado"] for s in d[dia(1)]["sesiones"]] == ["no_hecha"]  # a 30' ride is a commute
    assert d[dia(1)]["fuera_del_plan"] == []


def test_sin_plan_todo_lo_hecho_es_fuera_del_plan(tmp_path):  # R8
    e = Entorno(tmp_path, hoy=VIERNES)
    e.store.save_activities([actividad("mar", LUNES + timedelta(days=1), "running", 40),
                             actividad("gym", LUNES + timedelta(days=2), "strength_training", 45)])
    d = _dias(e, None)
    assert all(v["sesiones"] == [] for v in d.values())
    assert [(a["actividad_id"], a["deporte"]) for v in d.values() for a in v["fuera_del_plan"]] == [
        ("mar", "carrera"), ("gym", "fuerza")]


# == R1, R2, R3, R5, R8 · G-94: the week alive, in /api/hoy and /api/hoy/semana =======================================

def test_semana_viva_en_api_hoy(tmp_path):  # R1, R2, R3 (portante) · C-643, C-644
    e, ident = entorno_r3(tmp_path)
    s = e.hoy_api()["semana_plan"]
    assert (s["lunes"], s["domingo"], s["titulo"]) == ("2026-10-19", "2026-10-25", "19–25 oct")
    assert (s["planeadas"], s["hechas"], s["fuera"]) == (5, 2, 1)  # rest out of «N de M»
    assert (s["anterior"], s["siguiente"]) == ("2026-10-12", "2026-10-26")
    assert [d["letra"] for d in s["dias"]] == list("LMXJVSD")
    assert [d["hoy"] for d in s["dias"]] == [False] * 4 + [True, False, False]
    assert _sesiones(s, 0) == [("Easy Run", "hecha")]
    assert _sesiones(s, 1) == [("Series", "cambiada")]
    assert _sesiones(s, 2) == [("Easy Bike", "no_hecha")]
    assert _sesiones(s, 3) == []
    assert s["dias"][3]["fuera_del_plan"] == [{"actividad_id": "jue", "deporte": "carrera", "minutos": 40,
                                               "texto": "Carrera 40′"}]
    assert _sesiones(s, 4) == [("Gym", None)]  # today, not done yet: no mark
    assert _sesiones(s, 5) == [("Long Run", None)]
    assert _sesiones(s, 6) == [("Rest", None)]
    assert s["dias"][0]["sesiones"][0]["actividad"] == {"id": "lun", "deporte": "carrera"}
    assert s["dias"][2]["sesiones"][0]["actividad"] is None


def test_cada_estado_es_el_de_fitness_plan(tmp_path):  # R3 · G-94: Hoy cannot say anything else than the plan
    e, ident = entorno_r3(tmp_path)
    s = e.hoy_api()["semana_plan"]
    plan = e.cliente.get(f"/api/plan/semana/2?id={ident}").json()
    assert plan["desde"] == s["lunes"]
    for d_hoy, d_plan in zip(s["dias"], plan["dias"], strict=True):
        marcas = [x["estado"] for x in d_plan["sesiones"]]
        assert [x["estado"] for x in d_hoy["sesiones"]] == [m if m in ("hecha", "cambiada", "no_hecha") else None
                                                           for m in marcas]
        fuera = [a["actividad_id"] for a in d_plan["actividades"] if a["fuera_del_plan"]]
        assert [a["actividad_id"] for a in d_hoy["fuera_del_plan"]] == fuera


def test_titulo_con_dos_meses_y_hoy_hecha(tmp_path):  # R1, R3
    e = Entorno(tmp_path, hoy=date(2026, 12, 30))  # Wednesday; its week goes from 28 Dec to 3 Jan
    e.plan([("2026-12-28", "Rodaje 40′", []), ("2026-12-30", "Rodaje 45′", [])],
           carreras=[{"nombre": "San Silvestre inventada", "fecha": "2026-12-31"}])
    e.store.save_activities([actividad("hoy", date(2026, 12, 30), "running", 45)])
    s = e.hoy_api()["semana_plan"]
    assert s["titulo"] == "28 dic–3 ene"
    assert [x["estado"] for x in s["dias"][2]["sesiones"]] == ["hecha"]  # today, done: with its state
    assert _sesiones(s, 3) == [("Race", None)]  # a race day without a session
    assert (s["planeadas"], s["hechas"]) == (2, 1)  # «Race» without a session does not count


def test_la_anterior_y_la_siguiente(tmp_path):  # R5 · C-645
    e, _ = entorno_r3(tmp_path)
    antes = e.cliente.get("/api/hoy/semana?lunes=2026-10-12")
    assert antes.status_code == 200
    a = antes.json()
    assert (a["titulo"], a["anterior"], a["siguiente"]) == ("12–18 oct", None, "2026-10-19")
    assert _sesiones(a, 0) == [("Easy Run", "hecha")] and _sesiones(a, 2) == [("Easy Bike", "no_hecha")]
    assert (a["planeadas"], a["hechas"]) == (2, 1)
    despues = e.cliente.get("/api/hoy/semana?lunes=2026-10-26").json()
    assert (despues["titulo"], despues["anterior"], despues["siguiente"]) == ("26 oct–1 nov", "2026-10-19", None)
    assert _sesiones(despues, 1) == [("Easy Run", None)] and _sesiones(despues, 3) == [("Series", None)]
    assert (despues["planeadas"], despues["hechas"]) == (2, 0)
    actual = e.cliente.get("/api/hoy/semana?lunes=2026-10-19").json()
    hoy_api = e.hoy_api()
    # unit 180 (R-568): the route adds this week's `deportes`, the very same `semana.deportes` of /api/hoy
    assert actual.pop("deportes") == hoy_api["semana"]["deportes"]
    assert actual == hoy_api["semana_plan"]


@pytest.mark.parametrize("lunes", ["2026-10-20", "2026-10-05", "2026-11-02", "nada", ""])
def test_la_ruta_solo_da_la_anterior_la_actual_y_la_siguiente(tmp_path, lunes):  # R5: 400 otherwise
    e, _ = entorno_r3(tmp_path)
    r = e.cliente.get(f"/api/hoy/semana?lunes={lunes}")
    assert r.status_code == 400
    assert r.json()["error"]


def test_sin_plan_sale_con_lo_hecho_fuera_del_plan(tmp_path):  # R8 · C-618 (modified)
    e = Entorno(tmp_path, hoy=VIERNES)
    e.store.save_activities([actividad("mar", LUNES + timedelta(days=1), "running", 40)])
    s = e.hoy_api()["semana_plan"]
    assert s is not None
    assert (s["planeadas"], s["hechas"], s["fuera"]) == (0, 0, 1)
    assert all(d["sesiones"] == [] for d in s["dias"])
    assert [a["texto"] for a in s["dias"][1]["fuera_del_plan"]] == ["Carrera 40′"]
    assert (s["anterior"], s["siguiente"]) == ("2026-10-12", "2026-10-26")


def test_semana_sin_nada_y_plan_que_acabo(tmp_path):  # R8: never None
    e = Entorno(tmp_path, hoy=VIERNES)
    e.plan([("2026-11-20", "Rodaje 45′", [])])  # a plan in course with nothing this week
    s = e.hoy_api()["semana_plan"]
    assert (s["planeadas"], s["hechas"], s["fuera"]) == (0, 0, 0)
    assert all(d["sesiones"] == [] and d["fuera_del_plan"] == [] for d in s["dias"])


def test_semana_viva_sin_planes(tmp_path):  # R8: without `planes` at all (an app without plans), the week still is
    e = Entorno(tmp_path, hoy=VIERNES)
    e.store.save_activities([actividad("mar", LUNES + timedelta(days=1), "lap_swimming", 30)])
    s = hoy_semana.semana_viva(None, e.store, VIERNES)
    assert [a["texto"] for d in s["dias"] for a in d["fuera_del_plan"]] == ["Natación 30′"]
