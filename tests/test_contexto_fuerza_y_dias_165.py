"""Unit 165 (R-475, R-482, R-490, R-494, R-501): the team of the PC sees at once the gym, the past days of the plan
and the short name of each session, and shows the gym training of the day in an artifact.

- R1, R2 (R-475, S-132): `fuerza`, `fuerza_sin_apuntar` and `ejercicios_de_fuerza` in `get_contexto`, the same as
  `get_fuerza` says.
- R3: reading creates nothing; without strength, the JSON does not change.
- R4 (portante), R8 (R-482, G-91): `estado` / `nota` of each past session and `fuera_del_plan`, from
  `estado_sesiones.dias`, in the context and in `get_plan`.
- R5 (R-490, R-494, G-92): `nombre_corto` of each session, the same as Hoy.
- R6 (R-501): the instructions. R7 (Q-18): the size.

Over a temporary SQLite with the clock fixed; every name, kg, activity and plan is invented.
"""
from __future__ import annotations

import asyncio
import json
import re
import sqlite3
from datetime import date, datetime, timedelta

import pytest

from tridata.conversaciones import contexto as modulo_contexto
from tridata.conversaciones.contexto import INSTRUCCIONES, plan_del_equipo
from tridata.conversaciones.desde_pc import contexto, montar_equipo
from tridata.fuerza import ANDRES, EQUIPO, Fuerza, fecha_con_dia
from tridata.mcp_server import build_server
from tridata.models import Activity
from tridata.plan import Planes, estado_sesiones
from tridata.storage import DataStore
from tridata.web.hoy_semana import semana_del_plan

LUNES = date(2026, 12, 14)  # a Monday
AHORA = datetime(2026, 12, 14, 19, 30)
SENTADILLA = {"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 60}
PRESS = {"nombre": "Press banca", "series": [{"reps": 10, "kg": 40}, {"reps": 8, "kg": 45}, {"reps": 6, "kg": 50}]}
REMO = {"nombre": "Remo", "no_hecho": True, "nota": "molestia en el hombro"}
CLAVES_FUERZA = ("fuerza", "fuerza_sin_apuntar", "ejercicios_de_fuerza")


def _gym(ident: str, dia: date, nombre: str = "Fuerza inventada", minutos: int = 45) -> Activity:
    return Activity(activity_id=ident, activity_date=dia, activity_type="strength_training", name=nombre,
                    duration_seconds=minutos * 60)


def _actividad(ident: str, dia: date, tipo: str, minutos: float, metros: float | None) -> Activity:
    return Activity(activity_id=ident, activity_date=dia, activity_type=tipo, name=f"Actividad inventada {ident}",
                    duration_seconds=minutos * 60, distance_meters=metros, moving_duration_seconds=minutos * 60,
                    start_time_local=f"{dia.isoformat()} 18:30:00")


class Mundo:
    def __init__(self, tmp_path, hoy: date = LUNES, actividades: tuple[Activity, ...] = ()) -> None:
        self.db = tmp_path / "data.sqlite3"
        self.hoy = hoy
        self.store = DataStore(self.db)
        if actividades:
            self.store.save_activities(list(actividades))
        self.equipo = montar_equipo(self.db, store=self.store, token=tmp_path / "google-token.json",
                                    hoy=lambda: hoy, ahora=lambda: AHORA)
        self.server = build_server(self.store, equipo=self.equipo)

    @property
    def planes(self) -> Planes:
        return self.equipo.asistente.planes

    def apuntar(self, dia: date, ejercicios: list, actividad: str | None = None, origen: str = EQUIPO) -> None:
        Fuerza(self.db).guardar(dia, actividad, ejercicios, AHORA, origen=origen,
                                papel="entrenador" if origen == EQUIPO else None)

    def llamar(self, nombre: str, argumentos: dict | None = None) -> str:
        resultado = asyncio.run(self.server.call_tool(nombre, argumentos or {}))
        assert not resultado.is_error, resultado
        return "".join(c.text for c in resultado.content)

    def texto(self) -> str:
        return contexto(self.equipo).bloques[-1]

    def datos(self) -> dict:
        return json.loads(self.texto())

    def tablas(self) -> set[str]:
        with sqlite3.connect(self.db) as conn:
            return {f[0] for f in conn.execute("SELECT name FROM sqlite_master")}

    def get_plan(self, plan_id: int) -> dict:
        texto = self.llamar("get_plan", {"plan": str(plan_id)})
        return json.loads(texto[texto.index("\n") + 1:])


def _bloques_get_fuerza(texto: str) -> dict[str, list[str]]:
    """Each record of `get_fuerza` (its line «- fecha · sesión · apuntado por …:») with its rows."""
    bloques: dict[str, list[str]] = {}
    actual = None
    for linea in texto.splitlines():
        if linea.startswith("- ") and "apuntado por" in linea:
            actual = linea
            bloques[actual] = []
        elif linea.startswith("  - ") and actual is not None:
            bloques[actual].append(linea[4:])
        else:
            actual = None
    return bloques


# == R1, R2 (R-475, S-132): the strength, as `get_fuerza` says it =====================================================

@pytest.fixture
def gimnasio(tmp_path) -> Mundo:
    m = Mundo(tmp_path, actividades=(
        _gym("g-hoy", LUNES, "Fuerza inventada", 50),
        _gym("g-mie", LUNES - timedelta(days=5), "Gimnasio inventado", 40),  # without a record
        _gym("g-a", date(2026, 12, 10), "Fuerza A"), _gym("g-b", date(2026, 12, 10), "Core B"),
    ))
    m.apuntar(LUNES, [SENTADILLA, PRESS, REMO], "g-hoy")
    m.apuntar(date(2026, 12, 10), [{"nombre": "Zancadas", "series": 3, "reps": 10, "kg": 20}])  # two sessions
    m.apuntar(date(2026, 12, 12), [{"nombre": "Plancha", "series": 3, "reps": 1, "peso_corporal": True}],
              origen=ANDRES)  # no Garmin that day
    m.apuntar(date(2026, 12, 1), [{"nombre": "Hip thrust", "series": 3, "reps": 10, "kg": 70}])  # 13 days ago: in
    m.apuntar(date(2026, 11, 30), [{"nombre": "Dominadas", "series": 3, "reps": 5, "kg": 0}])  # 14 days ago: out
    return m


def test_la_fuerza_de_catorce_dias_en_el_contexto(gimnasio):  # R1 · R-475
    fuerza = gimnasio.datos()["fuerza"]
    assert [r["fecha"] for r in fuerza] == ["2026-12-14", "2026-12-12", "2026-12-10", "2026-12-01"]
    hoy, sabado, jueves, martes = fuerza
    assert hoy == {"fecha": "2026-12-14", "dia": "lunes", "sesion": "«Fuerza inventada» (50 min)", "id": "g-hoy",
                   "apuntado_por": "el equipo · entrenador",
                   "ejercicios": ["Sentadilla 4 × 8 · 60 kg", "Press banca 10 / 8 / 6 · 40 / 45 / 50 kg",
                                  "Remo · no lo hizo — molestia en el hombro"]}
    assert sabado["sesion"] == "sin actividad de Garmin" and "id" not in sabado and sabado["apuntado_por"] == "tú"
    assert sabado["dia"] == "sábado"
    assert jueves["sesion"] == "sin elegir: hay dos sesiones de fuerza ese día" and "id" not in jueves
    assert martes["dia"] == "martes" and martes["ejercicios"] == ["Hip thrust 3 × 10 · 70 kg"]
    assert "Dominadas" not in json.dumps(fuerza, ensure_ascii=False)


def test_cada_registro_dice_lo_mismo_que_get_fuerza(gimnasio):  # R1: the same linking and rows as `get_fuerza`
    bloques = _bloques_get_fuerza(gimnasio.llamar("get_fuerza"))
    fuerza = gimnasio.datos()["fuerza"]
    assert len(bloques) == len(fuerza)
    for registro, (cabecera, filas) in zip(fuerza, bloques.items(), strict=True):
        # `get_fuerza` writes the id inside the brackets of the session; the context carries it apart, as `id`
        sesion = registro["sesion"][:-1] + f", id {registro['id']})" if registro["sesion"].endswith(" min)") \
            else registro["sesion"]
        assert cabecera == (f"- {fecha_con_dia(registro['fecha'])} · {sesion} · "
                            f"apuntado por {registro['apuntado_por']}:")
        assert filas == registro["ejercicios"]


def test_sin_apuntar_y_los_nombres_como_get_fuerza(gimnasio):  # R2 · R-473, S-132
    datos = gimnasio.datos()
    assert datos["fuerza_sin_apuntar"] == [  # the two of the Thursday stay too: its record is «sin elegir»
        {"fecha": "2026-12-09", "dia": "miércoles", "id": "g-mie", "nombre": "Gimnasio inventado", "minutos": 40},
        {"fecha": "2026-12-10", "dia": "jueves", "id": "g-a", "nombre": "Fuerza A", "minutos": 45},
        {"fecha": "2026-12-10", "dia": "jueves", "id": "g-b", "nombre": "Core B", "minutos": 45}]
    leido = gimnasio.llamar("get_fuerza")
    sin_apuntar = leido[leido.index("sin apuntar"):]
    for s in datos["fuerza_sin_apuntar"]:
        assert f"{fecha_con_dia(s['fecha'])} · «{s['nombre']}» ({s['minutos']} min, id {s['id']})" in sin_apuntar
    nombres = leido[leido.index("Ejercicios ya usados (escríbelos así): "):].split(": ", 1)[1].rstrip(".")
    assert datos["ejercicios_de_fuerza"] == nombres.split(", ")
    assert "Dominadas" in datos["ejercicios_de_fuerza"]  # every name used, also the old ones


@pytest.mark.parametrize("con_tablas", [True, False])
@pytest.mark.parametrize("hace, sale", [(6, True), (7, False)])
def test_el_borde_de_siete_dias(tmp_path, con_tablas, hace, sale):  # R2, R3: the edge of 7 days, with and without tables
    m = Mundo(tmp_path, actividades=(_gym("g-borde", LUNES - timedelta(days=hace), "Fuerza del borde", 30),))
    if con_tablas:
        m.apuntar(date(2026, 12, 13), [SENTADILLA])
    datos = m.datos()
    leido = m.llamar("get_fuerza")
    if sale:
        assert [s["id"] for s in datos["fuerza_sin_apuntar"]] == ["g-borde"]
        assert "g-borde" in leido[leido.index("sin apuntar"):]
    else:
        assert "fuerza_sin_apuntar" not in datos
        assert "g-borde" not in leido
    assert ("fuerza" in datos) is con_tablas and ("ejercicios_de_fuerza" in datos) is con_tablas


# == R3: reading creates nothing, and without strength nothing changes ===============================================

def test_leer_el_contexto_no_crea_nada_y_sin_fuerza_no_cambia(tmp_path, monkeypatch):  # R3 · trap of the 082
    m = Mundo(tmp_path, actividades=(_actividad("r-1", LUNES - timedelta(days=1), "running", 40, 8000.0),))
    antes = m.tablas()
    uno = m.texto()
    assert m.tablas() == antes and "fuerza_registro" not in antes
    datos = json.loads(uno)
    assert not set(CLAVES_FUERZA) & set(datos)
    assert m.texto() == uno  # two reads, byte to byte
    monkeypatch.setattr(modulo_contexto.contexto_fuerza, "para_el_contexto", lambda *a, **k: {})
    assert m.texto() == uno  # the same JSON as without this unit


def test_sin_tablas_con_una_sesion_de_ayer_solo_sin_apuntar(tmp_path):  # R3
    m = Mundo(tmp_path, actividades=(_gym("g-ayer", LUNES - timedelta(days=1), "Fuerza de ayer", 35),))
    antes = m.tablas()
    datos = m.datos()
    assert m.tablas() == antes
    assert [k for k in CLAVES_FUERZA if k in datos] == ["fuerza_sin_apuntar"]
    assert datos["fuerza_sin_apuntar"] == [{"fecha": "2026-12-13", "dia": "domingo", "id": "g-ayer",
                                            "nombre": "Fuerza de ayer", "minutos": 35}]


# == R4 (portante), R8 (R-482, G-91): the past days of the plan ======================================================

HOY_PLAN = date(2026, 12, 3)  # a Thursday
CARRERA = "2026-12-06"


def _sesion(fecha: str, titulo: str, bloques: list[str], deporte: str | None = None) -> dict:
    return {"apartado": 1, "fecha": fecha, "titulo": titulo, "bloques": bloques, "clave": False,
            **({"deporte": deporte} if deporte else {})}


SESIONES = [
    _sesion("2026-11-24", "Rodaje en grupo 50′", ["50'"]),
    _sesion("2026-11-25", "Series 6 × 1 km", ["20' a 5:30", "6×1000 a 4:00 (2' rec)", "10' suave"]),
    _sesion("2026-11-27", "Descanso", []),
    _sesion("2026-11-29", "Tirada 90′", ["90'"]),
    _sesion("2026-12-01", "Gimnasio", ["45'"]),
    _sesion("2026-12-02", "Series 5 × 1 km", ["20' a 5:30", "5×1000 a 4:00 (2' rec)", "10' suave"]),
    _sesion("2026-12-03", "Gimnasio: pierna", ["40'"]),
    _sesion("2026-12-04", "Rodaje suave 40'", ["40' a 5:40"]),
    _sesion("2026-12-05", "Descanso", []),
    _sesion(CARRERA, "Media Inventada", ["21 km a 4:30"]),
]
ACTIVIDADES_PLAN = (
    _actividad("a-25", date(2026, 11, 25), "running", 55, 11000.0),  # makes the series of the 25th done
    _actividad("a-26", date(2026, 11, 26), "running", 42, 8400.0),  # a day without session: out of the plan
    _actividad("a-bici", date(2026, 11, 27), "cycling", 69, 30000.0),  # the rest day: out of the plan
    _actividad("a-ida", date(2026, 11, 27), "cycling", 15, 4000.0),  # a commute: never out of the plan
    _gym("g-01", date(2026, 12, 1), "Gimnasio inventado", 45),  # the gym of the 1st, done
)


def _plan(nombre: str, sesiones: list[dict], carrera: str, semanas: list[tuple[int, str, str]]) -> dict:
    return {"nombre": nombre,
            "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
            "carreras": [{"apartado": 0, "nombre": f"Carrera de {nombre}", "fecha": carrera, "objetivo": "1:35",
                          "estado": "pendiente", "principal": True}],
            "semanas": [{"apartado": 1, "n": n, "desde": d, "hasta": h, "previsto_s": 4 * 3600, "clave": "",
                         "hecho_plan_s": None, "hecho_plan_km": None} for n, d, h in semanas],
            "sesiones": sesiones, "nutricion": [], "incidencias": [], "notas": []}


class MundoPlan(Mundo):
    def __init__(self, tmp_path) -> None:
        super().__init__(tmp_path, hoy=HOY_PLAN, actividades=ACTIVIDADES_PLAN)
        self.plan_id = self.planes.crear(_plan("Plan Inventado 165", SESIONES, CARRERA,
                                               [(12, "2026-11-23", "2026-11-29"), (13, "2026-11-30", "2026-12-06")]),
                                         AHORA)
        self.planes.marcar_no_hecha(self.id_de("2026-11-24"), "resfriado", HOY_PLAN)

    def id_de(self, fecha: str) -> int:
        (s,) = [s for s in self.planes.sesiones_reloj(self.plan_id) if s["fecha"] == fecha]
        return int(s["id"])

    def plan(self) -> dict:
        return self.datos()["plan"]


@pytest.fixture
def con_plan(tmp_path) -> MundoPlan:
    return MundoPlan(tmp_path)


def _por_fecha(plan: dict) -> dict[str, dict]:
    return {s["fecha"]: s for s in plan["sesiones"]}


def test_el_estado_de_los_dias_pasados_en_el_contexto(con_plan):  # R4 (portante) · R-482, C-606, G-91
    sesiones = _por_fecha(con_plan.plan())
    assert sesiones["2026-11-24"]["estado"] == "no_hecha" and sesiones["2026-11-24"]["nota"] == "resfriado"
    assert sesiones["2026-11-25"]["estado"] == "hecha" and "nota" not in sesiones["2026-11-25"]
    assert sesiones["2026-11-29"]["estado"] == "no_hecha" and "nota" not in sesiones["2026-11-29"]
    assert sesiones["2026-12-01"]["estado"] == "hecha"
    assert sesiones["2026-12-02"]["estado"] == "no_hecha"
    assert "estado" not in sesiones["2026-11-27"]  # a rest day
    for futura in ("2026-12-03", "2026-12-04", "2026-12-05", CARRERA):  # today and after: no state
        assert "estado" not in sesiones[futura] and "nota" not in sesiones[futura]


def test_fuera_del_plan_en_el_contexto(con_plan):  # R4 · G-91: without name nor HR, without the short rides
    assert con_plan.plan()["fuera_del_plan"] == [
        {"fecha": "2026-11-26", "dia": "jueves", "id": "a-26", "deporte": "carrera", "minutos": 42, "km": 8.4},
        {"fecha": "2026-11-27", "dia": "viernes", "id": "a-bici", "deporte": "bici", "minutos": 69, "km": 30},
    ]


def test_dice_lo_mismo_que_fitness_plan(con_plan):  # R4: the very same source as Fitness › Plan
    plan = con_plan.plan()
    dias = estado_sesiones.dias(con_plan.planes, con_plan.plan_id, con_plan.store, date(2026, 11, 23),
                                HOY_PLAN - timedelta(days=1), HOY_PLAN)
    esperado = {s["id"]: (s["estado"], s["nota"]) for d in dias.values() for s in d["sesiones"]
                if s["estado"] != estado_sesiones.DESCANSO}
    visto = {s["id"]: (s["estado"], s.get("nota")) for s in plan["sesiones"] if "estado" in s}
    assert visto == esperado
    assert [f["id"] for f in plan["fuera_del_plan"]] == [a["actividad_id"] for d in dias.values()
                                                          for a in d["fuera_del_plan"]]


def test_get_plan_lleva_lo_mismo(con_plan):  # R4: `get_plan` reads it the same way
    del_get_plan = con_plan.get_plan(con_plan.plan_id)
    plan = con_plan.plan()
    assert del_get_plan["sesiones"] == plan["sesiones"]
    assert del_get_plan["fuera_del_plan"] == plan["fuera_del_plan"]


def test_una_cambiada_y_hecha_sigue_hecha_para_el_equipo(con_plan):  # unit 168 (S-146; R-210, R-211)
    """A session moved or changed after it was put in the plan, and done, is «cambiada» in Fitness › Plan and Hoy; the
    team still reads it «hecha» (that it sees «cambiada» is out of the scope of unit 168)."""
    for fecha in ("2026-11-25", "2026-12-01"):  # by a card of the team: other blocks
        assert con_plan.planes.reescribir_sesion(con_plan.id_de(fecha), ["50' suave"])
    dias = estado_sesiones.dias(con_plan.planes, con_plan.plan_id, con_plan.store, date(2026, 11, 25),
                                date(2026, 12, 1), HOY_PLAN)
    assert {d["sesiones"][0]["estado"] for f, d in dias.items() if f in ("2026-11-25", "2026-12-01")} == {"cambiada"}
    for plan in (con_plan.plan(), con_plan.get_plan(con_plan.plan_id)):
        sesiones = _por_fecha(plan)
        assert sesiones["2026-11-25"]["estado"] == "hecha"
        assert sesiones["2026-12-01"]["estado"] == "hecha"
        assert sesiones["2026-11-24"]["estado"] == "no_hecha"  # the rest, as before


def test_plan_futuro_plan_pasado_y_sin_store(con_plan):  # R8
    planes = con_plan.planes
    futuro = planes.crear(_plan("Plan Futuro", [_sesion("2027-03-01", "Rodaje 40'", ["40'"]),
                                                _sesion("2027-03-03", "Gimnasio", ["45'"])], "2027-03-14",
                                [(1, "2027-03-01", "2027-03-07")]), AHORA)
    pasado = planes.crear(_plan("Plan Pasado", [_sesion("2026-10-05", "Rodaje 40'", ["40'"]),
                                                _sesion("2026-10-07", "Gimnasio", ["45'"])], "2026-10-11",
                                [(1, "2026-10-05", "2026-10-11")]), AHORA)
    con_plan.store.save_activities([_actividad("a-oct", date(2026, 10, 5), "running", 40, 8000.0),
                                    _actividad("a-oct-2", date(2026, 10, 6), "running", 30, 6000.0)])
    leido = con_plan.get_plan(futuro)
    assert not any("estado" in s for s in leido["sesiones"]) and "fuera_del_plan" not in leido
    leido = con_plan.get_plan(pasado)
    assert [s["estado"] for s in leido["sesiones"]] == ["hecha", "no_hecha"]
    assert [f["id"] for f in leido["fuera_del_plan"]] == ["a-oct-2"]
    sin_store = plan_del_equipo(planes, planes.leer(con_plan.plan_id), None, HOY_PLAN)
    pasadas = [s for s in sin_store["sesiones"] if s["fecha"] < HOY_PLAN.isoformat() and s["titulo"] != "Descanso"]
    assert pasadas and all(s["estado"] == "no_hecha" for s in pasadas)
    assert "fuera_del_plan" not in sin_store


def test_dos_lecturas_iguales_con_plan(con_plan):  # R8: byte to byte
    assert con_plan.texto() == con_plan.texto()


# == R5 (R-490, R-494, G-92): the short name, the same as Hoy =========================================================

def test_el_nombre_corto_es_el_de_hoy(con_plan):  # R5
    sesiones = _por_fecha(con_plan.plan())
    semana = semana_del_plan(con_plan.planes, con_plan.store, HOY_PLAN)
    de_hoy = {s["id"]: s["nombre"] for d in semana["dias"] for s in d["sesiones"] if s["id"] is not None}
    assert de_hoy
    por_id = {s["id"]: s["nombre_corto"] for s in sesiones.values()}
    for ident, nombre in de_hoy.items():
        assert por_id[ident] == nombre
    assert {f: sesiones[f]["nombre_corto"] for f in ("2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04",
                                                     "2026-12-05", CARRERA)} == {
        "2026-12-01": "Gym", "2026-12-02": "Series", "2026-12-03": "Gym", "2026-12-04": "Easy Run",
        "2026-12-05": "Rest", CARRERA: "Race"}
    assert sesiones["2026-11-29"]["nombre_corto"] == "Long Run"  # every session of the plan, not only this week
    assert all(s.get("nombre_corto") for s in con_plan.plan()["sesiones"])


def test_el_nombre_puesto_gana_y_sin_columna_no_falla(con_plan):  # R5 · R-494 (the column is of unit 166)
    with sqlite3.connect(con_plan.db) as conn:
        columnas = {f[1] for f in conn.execute("PRAGMA table_info(plan_sesion)")}
    if "nombre_corto" not in columnas:  # before unit 166: the rule, without error
        assert _por_fecha(con_plan.plan())["2026-12-04"]["nombre_corto"] == "Easy Run"
        with sqlite3.connect(con_plan.db) as conn:
            conn.execute("ALTER TABLE plan_sesion ADD COLUMN nombre_corto TEXT")
    with sqlite3.connect(con_plan.db) as conn:
        conn.execute("UPDATE plan_sesion SET nombre_corto = 'Paseo' WHERE id = ?", (con_plan.id_de("2026-12-04"),))
    sesiones = _por_fecha(con_plan.plan())
    assert sesiones["2026-12-04"]["nombre_corto"] == "Paseo"
    assert sesiones["2026-12-02"]["nombre_corto"] == "Series"  # the others, by the rule
    assert _por_fecha(con_plan.get_plan(con_plan.plan_id))["2026-12-04"]["nombre_corto"] == "Paseo"


# == R6 (R-501, C-631, G-89): the instructions ========================================================================

def test_las_instrucciones_nombran_las_claves_nuevas():  # R6
    for clave in ("fuerza", "fuerza_sin_apuntar", "ejercicios_de_fuerza", "estado", "nota", "fuera_del_plan",
                  "nombre_corto"):
        assert f'"{clave}"' in INSTRUCCIONES, clave
    assert "no está en get_contexto" not in INSTRUCCIONES.lower()
    assert "no está en el contexto" not in INSTRUCCIONES.lower()
    pasados = INSTRUCCIONES[INSTRUCCIONES.index('"fuera_del_plan"') - 400:INSTRUCCIONES.index('"fuera_del_plan"') + 400]
    assert "no se dio por hecho" in INSTRUCCIONES or "no lo des por hecho" in pasados
    sin_apuntar = INSTRUCCIONES[INSTRUCCIONES.index('"fuerza_sin_apuntar"'):]
    assert sin_apuntar.index("preparar_fuerza") < sin_apuntar.index("«sí»") < sin_apuntar.index("apuntar_fuerza")


def test_el_parrafo_del_entreno_del_gimnasio():  # R6 · R-501, C-631, G-89
    parrafo = next(p for p in INSTRUCCIONES.split("\n- ") if "artefacto" in p)
    for palabra in ("Gym", "get_fuerza", "orientativos", "no se guarda", "Markdown", "series", "repeticiones",
                    "la última vez", "minutos"):
        assert palabra in parrafo, palabra
    preparar = parrafo.index("preparar_fuerza")  # first what would be saved, then his «sí», then it is saved
    si = parrafo.index("«sí»", preparar)
    assert parrafo.index("apuntar_fuerza", si) > si
    assert not re.search(r"\b(tarjeta|cards?)\b", INSTRUCCIONES, re.IGNORECASE)
    assert not any(c.isdigit() for c in INSTRUCCIONES.split('"macros"', 1)[1].split("\n", 1)[0])  # test of the 099


# == R7 (Q-18): the size ===============================================================================================

def test_el_tamano_crece_como_mucho_diez_mil_caracteres(tmp_path):  # R7 · Q-18
    hoy = date(2026, 12, 14)  # Monday of week 13 of 16: 12 weeks over
    lunes0 = hoy - timedelta(weeks=12)
    titulos = [("Gimnasio", ["45'"]), ("Series 6 × 1 km", ["20'", "6×1000 a 4:00 (2' rec)", "10'"]),
               ("Gimnasio", ["45'"]), ("Rodaje 40'", ["40'"]), ("Gimnasio", ["45'"]), ("Tirada 100′", ["100'"])]
    sesiones, semanas, actividades = [], [], []
    for n in range(16):
        lunes = lunes0 + timedelta(weeks=n)
        semanas.append((n + 1, lunes.isoformat(), (lunes + timedelta(days=6)).isoformat()))
        for i, (titulo, bloques) in enumerate(titulos):
            sesiones.append(_sesion((lunes + timedelta(days=i)).isoformat(), titulo, bloques))
        if n < 12:  # 2 out of the plan each past week: a ride on the Monday of gym, a run on the free Sunday
            for j, dia in enumerate((lunes + timedelta(days=0), lunes + timedelta(days=6))):
                actividades.append(_actividad(f"fuera-{n}-{j}", dia, "running" if j else "cycling", 60, 12000.0))
    # the sessions of strength of Garmin fall on the days of gym of the plan (Monday, Wednesday, Friday): 4 with a
    # record in 14 days (today, 7, 10 and 12 days ago) and 2 without one in the last 7 (3 and 5 days ago)
    con_registro, sin_registro = (0, 7, 10, 12), (3, 5)
    actividades += [_gym(f"g-{k}", hoy - timedelta(days=k), "Fuerza inventada", 45)
                    for k in (*con_registro, *sin_registro)]
    m = Mundo(tmp_path, hoy=hoy, actividades=tuple(actividades))
    m.planes.crear(_plan("Plan de Dieciséis", sesiones, (lunes0 + timedelta(weeks=16, days=-1)).isoformat(),
                         semanas), AHORA)
    nombres = ["Sentadilla", "Peso muerto", "Press banca", "Remo con barra", "Dominadas", "Zancadas", "Hip thrust",
               "Press militar", "Fondos", "Plancha", "Curl femoral", "Gemelo", "Remo con mancuerna", "Face pull",
               "Elevación lateral", "Puente de glúteo", "Peso muerto rumano", "Step up", "Press inclinado",
               "Jalón al pecho", "Pallof press", "Copenhague", "Sentadilla búlgara", "Rueda abdominal",
               "Remo invertido"]  # invented, as a real list of names would be
    for k, hace in enumerate(con_registro):  # 4 records of 6 exercises in 14 days; the last name, older
        m.apuntar(hoy - timedelta(days=hace),
                  [{"nombre": nombres[(k * 6 + e) % 24], "series": 4, "reps": 8, "kg": 20 + e} for e in range(6)],
                  f"g-{hace}")
    m.apuntar(hoy - timedelta(days=40), [{"nombre": nombres[24], "series": 3, "reps": 10, "kg": 10}])
    datos = m.datos()
    assert len(datos["fuerza"]) == 4 and len(datos["fuerza_sin_apuntar"]) == 2 and len(datos["ejercicios_de_fuerza"]) == 25
    assert len(datos["plan"]["fuera_del_plan"]) == 24
    nuevo = m.texto()
    sin = {k: v for k, v in datos.items() if k not in CLAVES_FUERZA}
    sin["plan"] = {k: v for k, v in datos["plan"].items() if k != "fuera_del_plan"}
    sin["plan"]["sesiones"] = [{k: v for k, v in s.items() if k not in ("estado", "nota", "nombre_corto")}
                               for s in datos["plan"]["sesiones"]]
    antes = json.dumps(sin, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    instrucciones_nuevas = sum(len(t) for t in modulo_contexto.TEXTOS_165)
    assert all(t in INSTRUCCIONES for t in modulo_contexto.TEXTOS_165)
    crecimiento = len(nuevo) - len(antes) + instrucciones_nuevas
    assert crecimiento <= 10_000, (len(nuevo) - len(antes), instrucciones_nuevas)
