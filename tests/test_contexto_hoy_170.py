"""Unit 170 (R-520, C-666, C-667, G-91): the team also sees what Andrés has done TODAY without a session of its sport,
as «fuera del plan», the same as the days already over; the commutes never count, and the sessions of today still
carry no `estado` (C-606 of unit 165).

- R1 (portante): a ride of 74 min today without a session → a row of today in `fuera_del_plan` (context and `get_plan`).
- R2: two commutes (12 and 11 min) today → no row of today.
- R3: a ride today with a session of bike today → no row; with a session of gym today → a row.
- R4: today and after, without `estado` / `nota`; the past days, unchanged.
- R5: a plan over before today, one starting after, without `store`; two readings byte to byte equal.
- R6: the instructions say that `fuera_del_plan` includes today.

Same model of plan and Garmin as `tests/test_contexto_fuerza_y_dias_165.py`; every activity and plan is invented.
"""
from __future__ import annotations

from datetime import date

import pytest

from tridata.conversaciones import contexto as modulo_contexto
from tridata.conversaciones.contexto import INSTRUCCIONES, plan_del_equipo

from test_contexto_fuerza_y_dias_165 import (ACTIVIDADES_PLAN, AHORA, CARRERA, SESIONES, Mundo, _actividad, _gym,
                                            _plan, _por_fecha, _sesion)

LUNES_SIN_SESION = date(2026, 11, 30)  # a Monday of the plan without any session
JUEVES_GYM = date(2026, 12, 3)  # a Thursday with «Gimnasio: pierna»
PASADOS_165 = [
    {"fecha": "2026-11-26", "dia": "jueves", "id": "a-26", "deporte": "carrera", "minutos": 42, "km": 8.4},
    {"fecha": "2026-11-27", "dia": "viernes", "id": "a-bici", "deporte": "bici", "minutos": 69, "km": 30},
]


class MundoHoy(Mundo):
    """The plan of the 165 read on `hoy`, with Garmin of the 165 plus the activities of `hoy`."""

    def __init__(self, tmp_path, hoy: date, de_hoy: tuple = (), sesiones: list[dict] | None = None) -> None:
        super().__init__(tmp_path, hoy=hoy, actividades=(*ACTIVIDADES_PLAN, *de_hoy))
        self.plan_id = self.planes.crear(_plan("Plan Inventado 170", sesiones or SESIONES, CARRERA,
                                               [(12, "2026-11-23", "2026-11-29"), (13, "2026-11-30", "2026-12-06")]),
                                         AHORA)
        (s,) = [s for s in self.planes.sesiones_reloj(self.plan_id) if s["fecha"] == "2026-11-24"]
        self.planes.marcar_no_hecha(int(s["id"]), "resfriado", hoy)

    def plan(self) -> dict:
        return self.datos()["plan"]


def _bici(ident: str, dia: date, minutos: float, metros: float | None) -> object:
    return _actividad(ident, dia, "cycling", minutos, metros)


@pytest.fixture
def bici_hoy(tmp_path) -> MundoHoy:
    return MundoHoy(tmp_path, LUNES_SIN_SESION, (_bici("b-hoy", LUNES_SIN_SESION, 74, 30500.0),))


# == R1 (portante · R-520, C-666) =====================================================================================

def test_la_bici_de_hoy_sin_sesion_sale_fuera_del_plan(bici_hoy):  # R1
    assert bici_hoy.plan()["fuera_del_plan"] == [
        *PASADOS_165,
        {"fecha": "2026-11-30", "dia": "lunes", "id": "b-hoy", "deporte": "bici", "minutos": 74, "km": 30.5},
    ]


def test_get_plan_lleva_la_de_hoy(bici_hoy):  # R1: `get_plan` of the plan in progress, the same
    del_get_plan = bici_hoy.get_plan(bici_hoy.plan_id)
    assert del_get_plan["fuera_del_plan"] == bici_hoy.plan()["fuera_del_plan"]
    assert del_get_plan["fuera_del_plan"][-1]["id"] == "b-hoy"


def test_sin_km_no_lleva_km(tmp_path):  # R1: «y km si lo tiene»
    m = MundoHoy(tmp_path, LUNES_SIN_SESION, (_bici("b-rodillo", LUNES_SIN_SESION, 74, None),))
    assert m.plan()["fuera_del_plan"][-1] == {"fecha": "2026-11-30", "dia": "lunes", "id": "b-rodillo",
                                              "deporte": "bici", "minutos": 74}


# == R2 (R-520, C-667, G-91): the commutes are not training ===========================================================

def test_los_desplazamientos_de_hoy_no_salen(tmp_path):  # R2
    m = MundoHoy(tmp_path, LUNES_SIN_SESION, (_bici("ida", LUNES_SIN_SESION, 12, 3000.0),
                                              _bici("vuelta", LUNES_SIN_SESION, 11, 2900.0)))
    assert m.plan()["fuera_del_plan"] == PASADOS_165


# == R3 (R-520): «without a session of its sport» =====================================================================

def test_con_sesion_de_bici_hoy_la_bici_no_sale(tmp_path):  # R3
    sesiones = [*SESIONES, _sesion("2026-11-30", "Bici 75′", ["75'"], deporte="bici")]
    m = MundoHoy(tmp_path, LUNES_SIN_SESION, (_bici("b-hoy", LUNES_SIN_SESION, 74, 30500.0),), sesiones)
    assert m.plan()["fuera_del_plan"] == PASADOS_165


def test_con_gimnasio_hoy_la_bici_si_sale(tmp_path):  # R3: another sport
    m = MundoHoy(tmp_path, JUEVES_GYM, (_bici("b-hoy", JUEVES_GYM, 74, 30500.0),))
    assert m.plan()["fuera_del_plan"] == [
        *PASADOS_165,
        {"fecha": "2026-12-03", "dia": "jueves", "id": "b-hoy", "deporte": "bici", "minutos": 74, "km": 30.5},
    ]


# == R4 (R-520, C-606 intact) =========================================================================================

def test_hoy_y_despues_sin_estado_y_lo_pasado_igual(tmp_path):  # R4
    sin_hoy = MundoHoy(tmp_path / "a", JUEVES_GYM).plan()
    con_hoy = MundoHoy(tmp_path / "b", JUEVES_GYM, (_gym("g-hoy", JUEVES_GYM, "Fuerza inventada", 40),
                                                    _bici("b-hoy", JUEVES_GYM, 74, 30500.0))).plan()
    sesiones = _por_fecha(con_hoy)
    for fecha in ("2026-12-03", "2026-12-04", "2026-12-05", CARRERA):  # the gym of today is done, but no state
        assert "estado" not in sesiones[fecha] and "nota" not in sesiones[fecha], fecha
    pasadas = [s for s in con_hoy["sesiones"] if s["fecha"] < JUEVES_GYM.isoformat()]
    assert pasadas == [s for s in sin_hoy["sesiones"] if s["fecha"] < JUEVES_GYM.isoformat()]
    assert sesiones["2026-11-24"]["estado"] == "no_hecha" and sesiones["2026-11-24"]["nota"] == "resfriado"
    assert sesiones["2026-11-25"]["estado"] == "hecha"
    assert con_hoy["fuera_del_plan"][:-1] == sin_hoy["fuera_del_plan"] == PASADOS_165


# == R5 (R-520): the edges ============================================================================================

def test_plan_pasado_plan_futuro_y_sin_store(bici_hoy):  # R5
    planes = bici_hoy.planes
    futuro = planes.crear(_plan("Plan Futuro", [_sesion("2027-03-01", "Rodaje 40'", ["40'"])], "2027-03-14",
                                [(1, "2027-03-01", "2027-03-07")]), AHORA)
    pasado = planes.crear(_plan("Plan Pasado", [_sesion("2026-10-05", "Rodaje 40'", ["40'"]),
                                                _sesion("2026-10-07", "Gimnasio", ["45'"])], "2026-10-11",
                                [(1, "2026-10-05", "2026-10-11")]), AHORA)
    bici_hoy.store.save_activities([_actividad("a-oct", date(2026, 10, 5), "running", 40, 8000.0),
                                    _actividad("a-oct-2", date(2026, 10, 6), "running", 30, 6000.0)])
    leido = bici_hoy.get_plan(futuro)
    assert not any("estado" in s for s in leido["sesiones"]) and "fuera_del_plan" not in leido
    leido = bici_hoy.get_plan(pasado)
    assert [s["estado"] for s in leido["sesiones"]] == ["hecha", "no_hecha"]
    assert [f["id"] for f in leido["fuera_del_plan"]] == ["a-oct-2"]  # nothing of today in a plan already over
    sin_store = plan_del_equipo(planes, planes.leer(bici_hoy.plan_id), None, LUNES_SIN_SESION)
    assert "fuera_del_plan" not in sin_store
    assert all("estado" not in s for s in sin_store["sesiones"] if s["fecha"] >= LUNES_SIN_SESION.isoformat())


def test_dos_lecturas_iguales(bici_hoy):  # R5: byte to byte
    assert bici_hoy.texto() == bici_hoy.texto()


# == R6 (R-520): the instructions =====================================================================================

def test_las_instrucciones_dicen_que_incluye_hoy():  # R6
    texto = modulo_contexto.PLAN_DIAS_PASADOS
    assert texto in INSTRUCCIONES
    fuera = texto[texto.index('"fuera_del_plan"'):]
    assert "hoy" in fuera, fuera
    assert "lo que hizo en días pasados sin sesión" not in INSTRUCCIONES
    assert "ir y venir" in fuera  # the commutes, still out
