"""Unit 138: a session of the plan never gives its number to another one, and `plan/acciones.py` writes only through
`Planes`.

- R1: the last session of a plan deleted and another one created, the new one has another number, also after the app
  is closed and opened again (`plan_sesion.id INTEGER PRIMARY KEY AUTOINCREMENT`).
- R2: a base of before (`plan_sesion` without `id`, its rowid as the number) is rebuilt ONCE when the app starts: every
  session keeps its number, order, watch, hour and fields; the trigger of deleting still works; starting twice does
  not rebuild twice.
- R3: a rebuild that fails half way leaves the base as it was (ROLLBACK) and says so in the log.
- R4: an action of the web on the number of a deleted session answers «no existe» (404) and changes no other one.
- R5: `plan/acciones.py` does not use `Planes._connect()` nor `Planes._fase_valida`.

Every value is invented; the bases live in `tmp_path`.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import date, datetime
from pathlib import Path

import pytest
from test_plan_web import Web, _dia, _plan_con_semanas, _post

import tridata.plan.acciones as acciones
from tridata.plan import Planes

HOY = date(2026, 10, 21)
AHORA = datetime(2026, 10, 21, 10)
DATOS = {"nombre": "Plan de ejemplo", "apartados": [{"titulo": "Sesiones clave", "parte": "sesiones_clave"}]}


# -- R1: a deleted number is never given again ------------------------------------------------------------------

def test_borrar_la_ultima_y_crear_da_otro_numero(tmp_path):  # R1
    db = tmp_path / "data.sqlite3"
    planes = Planes(db)
    plan_id = planes.crear(DATOS, AHORA)
    primera = planes.anadir_sesion(plan_id, "2026-10-23", "Rodaje", ["40'"], HOY)
    ultima = planes.anadir_sesion(plan_id, "2026-10-24", "Series", ["6x1000"], HOY)
    planes.borrar_sesion(ultima, HOY)
    nueva = planes.anadir_sesion(plan_id, "2026-10-25", "Tirada", ["90'"], HOY)
    assert nueva not in (primera, ultima), "R1: el número de la sesión borrada se ha vuelto a dar"

    planes.borrar_sesion(nueva, HOY)
    reabierta = Planes(db)  # the app closed and opened again
    otra = reabierta.anadir_sesion(plan_id, "2026-10-25", "Tirada", ["90'"], HOY)
    assert otra not in (primera, ultima, nueva), "R1: tras reabrir, el número de una sesión borrada se ha vuelto a dar"
    assert reabierta.sesion(primera)["titulo"] == "Rodaje"


# -- R2: a base of before, rebuilt once ---------------------------------------------------------------------------

_PLAN_ANTIGUO = "CREATE TABLE plan (id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL, " \
                "apartados TEXT NOT NULL, creado TEXT NOT NULL)"
_SESION_ANTIGUA = ("CREATE TABLE plan_sesion (plan_id INTEGER NOT NULL REFERENCES plan(id), orden INTEGER NOT NULL, "
                   "apartado INTEGER NOT NULL, fecha TEXT NOT NULL, titulo TEXT NOT NULL, bloques TEXT NOT NULL, "
                   "clave INTEGER NOT NULL)")
# what the ALTERs of units 042..119 left in a base that lived through them (as Andrés's)
_COLUMNAS_AÑADIDAS = ("garmin_workout_id INTEGER", "garmin_schedule_id INTEGER", "garmin_enviada TEXT",
                      "garmin_texto TEXT", "garmin_actualizado TEXT", "garmin_aviso TEXT", "garmin_fecha TEXT",
                      "hora TEXT", "deporte TEXT", "garmin_revisado TEXT",
                      "no_hecha INTEGER", "nota_no_hecha TEXT")  # unit 159: every column ALTERed before the 138
_TRIGGER_ANTIGUO = """
CREATE TRIGGER plan_sesion_borrada AFTER DELETE ON plan_sesion BEGIN
    UPDATE plan SET sesion_siguiente = MAX(COALESCE(sesion_siguiente, 0), OLD.orden + 1) WHERE id = OLD.plan_id;
END;
"""


def _base_antigua(db: Path, *, con_columnas: bool) -> None:
    """A base with `plan_sesion` as it was before the 138 (no `id`): numbers 1, 3 and 10 (2 deleted, 10 by hand)."""
    with sqlite3.connect(db) as conn:
        conn.execute(_PLAN_ANTIGUO)
        conn.execute(_SESION_ANTIGUA)
        if con_columnas:
            conn.execute("ALTER TABLE plan ADD COLUMN sesion_siguiente INTEGER")
            for columna in _COLUMNAS_AÑADIDAS:
                conn.execute(f"ALTER TABLE plan_sesion ADD COLUMN {columna}")
            conn.executescript(_TRIGGER_ANTIGUO)
        conn.execute("INSERT INTO plan (nombre, apartados, creado) VALUES ('Plan viejo', ?, '2026-09-01T10:00:00')",
                     (json.dumps(DATOS["apartados"]),))
        filas = [(1, 0, "2026-10-22", "Rodaje", ["40' a 5:40"], 0), (2, 1, "2026-10-23", "Borrada", [], 0),
                 (3, 2, "2026-10-24", "Series", ["6x1000 a 4:10"], 1), (10, 3, "2026-10-26", "Tirada", ["90'"], 0)]
        for rowid, orden, fecha, titulo, bloques, clave in filas:
            conn.execute("INSERT INTO plan_sesion (rowid, plan_id, orden, apartado, fecha, titulo, bloques, clave) "
                         "VALUES (?, 1, ?, 0, ?, ?, ?, ?)", (rowid, orden, fecha, titulo, json.dumps(bloques), clave))
        conn.execute("DELETE FROM plan_sesion WHERE rowid = 2")
        if con_columnas:
            conn.execute("UPDATE plan_sesion SET hora = '07:30', garmin_workout_id = 555, garmin_schedule_id = 777, "
                         "garmin_enviada = '2026-10-20T09:00:00', garmin_texto = 'Series: 6x1000 a 4:10', "
                         "garmin_fecha = '2026-10-24', deporte = 'carrera' WHERE rowid = 3")


def _filas(db: Path) -> list[tuple]:
    with sqlite3.connect(db) as conn:
        return conn.execute("SELECT rowid, * FROM plan_sesion ORDER BY rowid").fetchall()


def _esquema(db: Path) -> dict[str, str]:
    with sqlite3.connect(db) as conn:
        return {n: s for n, s in conn.execute("SELECT name, sql FROM sqlite_master WHERE tbl_name = 'plan_sesion'")}


@pytest.mark.parametrize("con_columnas", [False, True], ids=["recien-nacida", "con-reloj-y-hora"])
def test_base_antigua_migrada_conserva_numeros_y_campos(tmp_path, con_columnas):  # R2
    db = tmp_path / "data.sqlite3"
    _base_antigua(db, con_columnas=con_columnas)

    planes = Planes(db)
    sql = _esquema(db)["plan_sesion"]
    assert "id INTEGER PRIMARY KEY AUTOINCREMENT" in sql
    reloj = planes.sesiones_reloj(1)
    assert [(s["id"], s["fecha"], s["titulo"]) for s in reloj] == [
        (1, "2026-10-22", "Rodaje"), (3, "2026-10-24", "Series"), (10, "2026-10-26", "Tirada")]
    series = planes.sesion(3)
    assert series["bloques"] == ["6x1000 a 4:10"] and series["clave"] is True
    if con_columnas:
        assert series["hora"] == "07:30"
        assert (series["garmin_workout_id"], series["garmin_schedule_id"]) == (555, 777)
        assert reloj[1]["estado"] == "al_dia" and reloj[1]["enviada"] == "2026-10-20T09:00:00"
    with sqlite3.connect(db) as conn:
        assert [o for (o,) in conn.execute("SELECT orden FROM plan_sesion ORDER BY id")] == [0, 2, 3]

    planes.borrar_sesion(10, HOY)  # the trigger of unit 119 still keeps the `orden` of a deleted session
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT sesion_siguiente FROM plan WHERE id = 1").fetchone() == (4,)
    nueva = planes.anadir_sesion(1, "2026-10-27", "Rodaje", ["30'"], HOY)
    assert nueva > 10  # never a number of before, deleted or not

    antes, esquema = _filas(db), _esquema(db)
    Planes(db)  # starting again does not rebuild again
    assert _filas(db) == antes and _esquema(db) == esquema


def test_base_nueva_nace_con_id(tmp_path):  # R2
    db = tmp_path / "data.sqlite3"
    Planes(db)
    esquema = _esquema(db)
    assert "id INTEGER PRIMARY KEY AUTOINCREMENT" in esquema["plan_sesion"]
    assert "plan_sesion_borrada" in esquema
    Planes(db)
    assert _esquema(db) == esquema


# -- R3: a rebuild that fails half way --------------------------------------------------------------------------

class _FallaAlRenombrar(sqlite3.Connection):
    def execute(self, sql, *args):  # type: ignore[override]
        if "RENAME" in sql:
            raise sqlite3.OperationalError("fallo inyectado al renombrar")
        return super().execute(sql, *args)


def test_migracion_que_falla_deja_la_base_como_estaba(tmp_path, monkeypatch, caplog):  # R3
    db = tmp_path / "data.sqlite3"
    _base_antigua(db, con_columnas=True)
    antes, esquema = _filas(db), _esquema(db)
    original = sqlite3.connect
    monkeypatch.setattr(sqlite3, "connect", lambda *a, **k: original(*a, **{**k, "factory": _FallaAlRenombrar}))

    with caplog.at_level(logging.ERROR), pytest.raises(sqlite3.OperationalError, match="fallo inyectado"):
        Planes(db)
    monkeypatch.undo()

    assert _filas(db) == antes  # the same rows with the same numbers
    assert _esquema(db) == esquema  # the old table and its trigger, no half-made one
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT name FROM sqlite_master WHERE name LIKE 'plan_sesion_%' AND type = 'table'"
                            ).fetchall() == []
    assert any("plan_sesion" in r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR)

    Planes(db)  # without the failure, it is rebuilt then
    assert "id INTEGER PRIMARY KEY AUTOINCREMENT" in _esquema(db)["plan_sesion"]
    assert [f[0] for f in _filas(db)] == [1, 3, 10]


# -- R4: the web on the number of a deleted session -------------------------------------------------------------

def test_web_sobre_sesion_borrada_dice_que_no_esta(tmp_path):  # R4
    web = Web(tmp_path)
    medio = _plan_con_semanas(web)
    assert _post(web, "/api/plan/sesion/anadir", id=medio, fecha="2026-10-23", titulo="Rodaje",
                 bloques=["40'"]).status_code == 200
    assert _post(web, "/api/plan/sesion/anadir", id=medio, fecha="2026-10-24", titulo="Series",
                 bloques=["6x1000"]).status_code == 200
    borrada = _dia(web, medio, 1, "2026-10-24")["reloj"][0]["id"]  # the last one, in a tab left open
    assert _post(web, "/api/plan/sesion/borrar", sesion=borrada).status_code == 200
    assert _post(web, "/api/plan/sesion/anadir", id=medio, fecha="2026-10-25", titulo="Tirada",
                 bloques=["90'"]).status_code == 200

    r = _post(web, "/api/plan/sesion/cambiar", sesion=borrada, titulo="Otra cosa", bloques=["1'"])
    assert r.status_code == 404, r.text
    assert _post(web, "/api/plan/sesion/mover", sesion=borrada, fecha="2026-10-27").status_code == 404
    assert _post(web, "/api/plan/sesion/borrar", sesion=borrada).status_code == 404
    assert _dia(web, medio, 1, "2026-10-25")["sesiones"] == [{"titulo": "Tirada", "bloques": ["90'"],
                                                               "clave": False, "estado": "pendiente",
                                                               "marcada": False, "nota": None}]  # + unit 159
    assert _dia(web, medio, 1, "2026-10-23")["sesiones"][0]["titulo"] == "Rodaje"


# -- R5: the actions write through `Planes` ---------------------------------------------------------------------

def test_acciones_no_entran_por_la_puerta_de_atras():  # R5
    fuente = Path(acciones.__file__).read_text(encoding="utf-8")
    assert "_connect(" not in fuente
    assert "_fase_valida" not in fuente
