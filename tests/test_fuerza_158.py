"""Unit 158a (REC-81 of `apuntar-fuerza`): the rules and the repository of what was done in the gym (`fuerza.py`).

R3 (R-471, C-592) the forms of a row and what is rejected, R8 (R-477, G-90, C-598) the names, R4/R9 (R-474, C-595)
which session of Garmin a record goes to, R5 (C-591) one record per session, R7 (R-476, C-597) the last times of an
exercise. Every name, kg and activity is invented.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta

import pytest

from tridata.fuerza import (ErrorFuerza, Fuerza, leer_sin_crear, ligada_al_leer, nombre_canonico, normal,
                            resolver_sesion, sesiones_de_fuerza, texto_fila, ultimas_sin_crear, validar)
from tridata.models import Activity
from tridata.storage import DataStore

HOY = date(2026, 12, 14)  # a Monday
AHORA = datetime(2026, 12, 14, 19, 30)


def _fila(**e) -> str:
    return texto_fila(validar([e])[0])


# -- R3 (R-471, C-592): the forms of a row ---------------------------------------------------------------------------

@pytest.mark.parametrize(("entrada", "texto"), [
    ({"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 60}, "Sentadilla 4 × 8 · 60 kg"),
    ({"nombre": "Press banca", "series": [{"reps": 10, "kg": 40}, {"reps": 8, "kg": 45}, {"reps": 6, "kg": 50}]},
     "Press banca 10 / 8 / 6 · 40 / 45 / 50 kg"),
    ({"nombre": "Dominadas", "series": 3, "reps": 8, "peso_corporal": True}, "Dominadas 3 × 8 · peso corporal"),
    ({"nombre": "Remo", "no_hecho": True, "nota": "molestia en el hombro"}, "Remo · no lo hizo — molestia en el hombro"),
    ({"nombre": "Sentadilla", "series": 3, "reps": 5, "kg": "62,5"}, "Sentadilla 3 × 5 · 62,5 kg"),
    ({"nombre": "Peso muerto", "series": 3, "reps": 6, "kg": 80.0, "nota": "buena técnica"},
     "Peso muerto 3 × 6 · 80 kg — buena técnica"),
])
def test_formas_de_una_fila(entrada, texto):  # R3 · R-471 · C-592
    assert _fila(**entrada) == texto


@pytest.mark.parametrize(("ejercicios", "motivo"), [
    ([{"nombre": "Sentadilla", "series": 0, "reps": 8, "kg": 60}], "series"),
    ([{"nombre": "Sentadilla", "series": 21, "reps": 8, "kg": 60}], "series"),
    ([{"nombre": "Sentadilla", "series": 3, "reps": 0, "kg": 60}], "repeticiones"),
    ([{"nombre": "Sentadilla", "series": 3, "reps": 101, "kg": 60}], "repeticiones"),
    ([{"nombre": "Sentadilla", "series": 3, "reps": 8, "kg": -1}], "kg"),
    ([{"nombre": "Sentadilla", "series": 3, "reps": 8, "kg": 401}], "kg"),
    ([{"nombre": "", "series": 3, "reps": 8, "kg": 60}], "nombre"),
    ([{"nombre": "x" * 61, "series": 3, "reps": 8, "kg": 60}], "60 letras"),
    ([{"nombre": "Remo", "no_hecho": True, "nota": "n" * 201}], "nota"),
    ([{"nombre": f"Ejercicio {i}", "series": 1, "reps": 5, "kg": 10} for i in range(31)], "30"),
])
def test_rechazos(ejercicios, motivo):  # R3
    with pytest.raises(ErrorFuerza, match=motivo):
        validar(ejercicios)


def test_treinta_ejercicios_si_valen():  # R3: the limit itself
    assert len(validar([{"nombre": f"E{i}", "series": 1, "reps": 5, "kg": 10} for i in range(30)])) == 30


@pytest.mark.parametrize("dia", ["2026-12-15", "31-02", "2026-02-31", "ayer"])
def test_dia_futuro_o_mal_escrito(tmp_path, dia):  # R3
    from tridata.fuerza import dia_de

    with pytest.raises(ErrorFuerza):
        dia_de(dia, HOY)
    assert dia_de("2026-12-11", HOY) == date(2026, 12, 11)


# -- R8 (R-477, G-90, C-598): one name ------------------------------------------------------------------------------

@pytest.mark.parametrize(("escrito", "guardado"), [
    ("sentadilla ", "Sentadilla"), ("SENTADILLA", "Sentadilla"), ("  séntadilla", "Sentadilla"),
    ("Sentadilla búlgara", "Sentadilla búlgara"),
])
def test_nombre_unificado(escrito, guardado):  # R8 · G-90
    assert nombre_canonico(escrito, ["Sentadilla", "Peso muerto"]) == guardado
    assert normal("  Séntadilla   BÚLGARA ") == "sentadilla bulgara"


def test_el_repositorio_guarda_con_el_nombre_ya_usado(tmp_path):  # R8 · C-598
    repo = Fuerza(tmp_path / "data.sqlite3")
    repo.guardar(date(2026, 12, 7), None, [{"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 55}], AHORA)
    guardado = repo.guardar(HOY, None, [{"nombre": "SENTADILLA ", "series": 4, "reps": 8, "kg": 60}], AHORA)
    assert guardado["ejercicios"][0]["nombre"] == "Sentadilla"
    assert repo.nombres() == ["Sentadilla"]
    assert [u["dia"] for u in repo.ultimas("sentadilla")] == ["2026-12-14", "2026-12-07"]


# -- R4 / R9 (R-474, C-595): the session of Garmin -------------------------------------------------------------------

def _gym(ident: str, dia: date, nombre: str = "Fuerza inventada", minutos: int = 45) -> Activity:
    return Activity(activity_id=ident, activity_date=dia, activity_type="strength_training", name=nombre,
                    duration_seconds=minutos * 60)


@pytest.fixture
def store(tmp_path) -> DataStore:
    store = DataStore(tmp_path / "data.sqlite3")
    store.save_activities([
        _gym("g1", HOY),
        Activity(activity_id="r1", activity_date=HOY, activity_type="running", name="Rodaje inventado",
                 duration_seconds=1800, distance_meters=5000),
        _gym("g2", date(2026, 12, 12)), _gym("g3", date(2026, 12, 12), "Core inventado", 20),
    ])
    return store


def test_resolver_la_sesion(store):  # R4 · C-595: the five branches
    hoy = sesiones_de_fuerza(store, HOY, HOY)
    assert [s["activity_id"] for s in hoy] == ["g1"]  # the run is not a session of strength
    assert resolver_sesion(HOY, None, hoy) == "g1"  # one: it goes to it
    assert resolver_sesion(HOY, "g1", hoy) == "g1"  # given and valid
    assert resolver_sesion(date(2026, 12, 10), None, []) is None  # none: «sin actividad de Garmin»
    with pytest.raises(ErrorFuerza, match="no es una sesión de fuerza"):
        resolver_sesion(HOY, "r1", hoy)  # given, but a run
    with pytest.raises(ErrorFuerza, match="no es una sesión de fuerza"):
        resolver_sesion(HOY, "g2", hoy)  # given, but of another day
    dos = sesiones_de_fuerza(store, date(2026, 12, 12), date(2026, 12, 12))
    with pytest.raises(ErrorFuerza, match="2 sesiones de fuerza") as error:
        resolver_sesion(date(2026, 12, 12), None, dos)
    assert "g2" in str(error.value) and "g3" in str(error.value) and "Core inventado" in str(error.value)


def test_ligada_al_leer_cuando_llega_despues():  # R4: the session that arrives later, without anybody doing anything
    registro = {"activity_id": None}
    assert ligada_al_leer(registro, [], set()) == (None, None)
    assert ligada_al_leer(registro, [{"activity_id": "g9"}], set()) == ("g9", None)
    _, aviso = ligada_al_leer(registro, [{"activity_id": "g9"}, {"activity_id": "g10"}], set())  # R9
    assert aviso == "sin elegir: hay dos sesiones de fuerza ese día"
    assert ligada_al_leer(registro, [{"activity_id": "g9"}, {"activity_id": "g10"}], {"g9"}) == ("g10", None)
    assert ligada_al_leer({"activity_id": "g9"}, [], set()) == ("g9", None)


# -- R5 (C-591): one record per session -----------------------------------------------------------------------------

def test_un_registro_por_sesion(tmp_path):  # R5 · C-591
    repo = Fuerza(tmp_path / "data.sqlite3")
    repo.guardar(HOY, "g1", [{"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 60}], AHORA, papel="entrenador")
    repo.guardar(HOY, "g1", [{"nombre": "Press banca", "series": 3, "reps": 10, "kg": 40}], AHORA, papel="entrenador")
    (unico,) = repo.del_dia(HOY)
    assert [e["nombre"] for e in unico["ejercicios"]] == ["Press banca"]
    assert unico["origen"] == "equipo" and unico["papel"] == "entrenador"
    assert repo.quitar(HOY, "g1", AHORA) is True
    assert repo.del_dia(HOY) == [] and repo.quitar(HOY, "g1", AHORA) is False


def test_sin_garmin_es_uno_por_dia_y_la_sesion_lo_toma(tmp_path):  # R5, R9: never duplicated
    repo = Fuerza(tmp_path / "data.sqlite3")
    repo.guardar(HOY, None, [{"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 60}], AHORA)
    repo.guardar(HOY, None, [{"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 62.5}], AHORA)
    assert len(repo.del_dia(HOY)) == 1
    repo.guardar(HOY, "g1", [{"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 65}], AHORA)
    (unico,) = repo.del_dia(HOY)
    assert unico["activity_id"] == "g1" and unico["ejercicios"][0]["series"][0]["kg"] == 65
    with sqlite3.connect(tmp_path / "data.sqlite3") as conn:
        assert conn.execute("SELECT COUNT(*) FROM fuerza_ejercicio").fetchone() == (1,)


# -- R7 (R-476, C-597): the last times -------------------------------------------------------------------------------

def test_progresion_ultimas_diez(tmp_path):  # R7 · C-597
    db = tmp_path / "data.sqlite3"
    repo = Fuerza(db)
    for i in range(12):  # 55 → 62,5 kg, one each 3 days
        dia = HOY - timedelta(days=3 * (11 - i))
        repo.guardar(dia, None, [{"nombre": "sentadilla" if i % 2 else "Sentadilla", "series": 4, "reps": 8,
                                  "kg": 55 + i * 0.75}], AHORA)
    ultimas = ultimas_sin_crear(db, "SENTADILLA")
    assert len(ultimas) == 10
    assert ultimas[0]["dia"] == HOY.isoformat() and ultimas[0]["series"][0]["kg"] == 63.25
    assert [u["dia"] for u in ultimas] == sorted((u["dia"] for u in ultimas), reverse=True)
    assert {u["nombre"] for u in ultimas} == {"Sentadilla"}


def test_leer_sin_crear_no_crea_tablas(tmp_path):  # R6: read only (trap of the 082)
    db = tmp_path / "data.sqlite3"
    assert leer_sin_crear(db, HOY) is None
    sqlite3.connect(db).close()
    assert leer_sin_crear(db, HOY) is None and ultimas_sin_crear(db, "Sentadilla") == []
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT name FROM sqlite_master").fetchall() == []
