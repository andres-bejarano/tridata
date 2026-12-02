"""The athlete's own events of a day (unit 132, REC-69 of `mandar-sesion-reloj`: R-407..R-410, C-514..C-519).

The trip to a race (bus, boarding, flights) or anything of the sport that is not a session: a title, a day, a start
and an end (`HH:MM`; both empty: all day), an optional note and, optionally, a race of a plan (`plan_id` + its name).
Only the table `plan_evento` is created here (`CREATE TABLE IF NOT EXISTS`, the first time one is saved); nothing else
of the base is touched. Reading never creates it (`leer`, `evento`: `mode=ro`), so the context of the coach, a card
that only proposes and the pass of Google Calendar write nothing (trap of the 082).

Fitness › Plan shows them in their day (`web/plan.py`), the coach adds, changes and removes them with its cards
(`plan/acciones.py`) and sees those of the next days (`conversaciones/contexto.py`), and each one goes to «TriData» of
Google Calendar tied by `extendedProperties.private.tridata_evento` (its id, `CLAVE`): only its title, hours, note and
the name of its race (`calendario/sincronizar.py`, R-410).
"""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any

from . import hora_de

CLAVE = "tridata_evento"  # its id, in `extendedProperties.private` of its event in Google
TITULO_MAX, NOTA_MAX = 200, 2000
SIN_TITULO = "Ponle un título al evento"
SIN_HORAS = "Pon la hora de inicio y la de fin, o déjalo de todo el día"
FIN_ANTES = "La hora de fin tiene que ser después de la de inicio"
NO_ESTA = "Ese evento ya no está"
CARRERA_AJENA = "Esa carrera no está en el plan"
CAMPOS = ("id", "fecha", "titulo", "inicio", "fin", "nota", "plan_id", "carrera")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS plan_evento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    titulo TEXT NOT NULL,
    inicio TEXT,
    fin TEXT,
    nota TEXT NOT NULL DEFAULT '',
    plan_id INTEGER,
    carrera TEXT,
    creado TEXT NOT NULL
);
"""


@contextmanager
def _escribir(db_path: Path | str) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(Path(db_path))
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(_SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


def _filas(db_path: Path | str, donde: str = "", args: tuple = ()) -> list[dict[str, Any]]:
    """The events (ordered by day, the all-day ones first, then by hour), read WITHOUT creating anything."""
    ruta = Path(db_path)
    if not ruta.is_file():
        return []
    conn = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'plan_evento'").fetchone() is None:
            return []
        filas = conn.execute(f"SELECT {', '.join(CAMPOS)} FROM plan_evento {donde} "  # noqa: S608 - fixed text
                             "ORDER BY fecha, inicio IS NOT NULL, inicio, id", args).fetchall()
    finally:
        conn.close()
    return [dict(f) for f in filas]


def leer(db_path: Path | str, desde: date | None = None, hasta: date | None = None) -> list[dict[str, Any]]:
    """Every event, or those of `desde`..`hasta` (both included). Read only: [] without the table."""
    if desde is None and hasta is None:
        return _filas(db_path)
    return _filas(db_path, "WHERE fecha >= ? AND fecha <= ?",
                  ((desde or date.min).isoformat(), (hasta or date.max).isoformat()))


def evento(db_path: Path | str, ident: Any) -> dict[str, Any] | None:
    """That event, or None. Read only."""
    if not isinstance(ident, int) or isinstance(ident, bool):
        return None
    filas = _filas(db_path, "WHERE id = ?", (ident,))
    return filas[0] if filas else None


def _carrera_del_plan(db_path: Path | str, plan_id: Any, carrera: Any) -> tuple[int | None, str | None]:
    """(plan_id, the name as the plan has it) of a race of that plan, or (None, None) without one; else ValueError."""
    nombre = " ".join(str(carrera or "").split())
    if not nombre:
        return None, None
    if not isinstance(plan_id, int) or isinstance(plan_id, bool):
        raise ValueError(CARRERA_AJENA)
    conn = sqlite3.connect(f"file:{Path(db_path)}?mode=ro", uri=True)
    try:
        filas = conn.execute("SELECT nombre FROM plan_carrera WHERE plan_id = ?", (plan_id,)).fetchall()
    except sqlite3.Error:
        filas = []
    finally:
        conn.close()
    igual = next((f[0] for f in filas if f[0].casefold() == nombre.casefold()), None)
    if igual is None:
        raise ValueError(CARRERA_AJENA)
    return plan_id, igual


def comprobar(db_path: Path | str, datos: dict[str, Any]) -> dict[str, Any]:
    """`datos` (fecha, titulo, inicio, fin, nota, plan_id, carrera) as they are saved; ValueError saying why not (R5)."""
    titulo = " ".join(str(datos.get("titulo") or "").split())
    if not titulo:
        raise ValueError(SIN_TITULO)
    if len(titulo) > TITULO_MAX:
        raise ValueError(f"El título es demasiado largo (como mucho {TITULO_MAX} letras)")
    texto_fecha = str(datos.get("fecha") or "").strip()
    try:
        if len(texto_fecha) != 10:
            raise ValueError(texto_fecha)
        fecha = date.fromisoformat(texto_fecha).isoformat()
    except ValueError:
        raise ValueError(f"La fecha «{texto_fecha}» no es una fecha válida (año-mes-día)") from None
    inicio, fin = hora_de(datos.get("inicio")), hora_de(datos.get("fin"))
    if (inicio is None) != (fin is None):
        raise ValueError(SIN_HORAS)
    if inicio is not None and fin is not None and fin <= inicio:
        raise ValueError(f"{FIN_ANTES} ({inicio} → {fin})")
    nota = str(datos.get("nota") or "").strip()
    if len(nota) > NOTA_MAX:
        raise ValueError(f"La nota es demasiado larga (como mucho {NOTA_MAX} letras)")
    plan_id, carrera = _carrera_del_plan(db_path, datos.get("plan_id"), datos.get("carrera"))
    return {"fecha": fecha, "titulo": titulo, "inicio": inicio, "fin": fin, "nota": nota, "plan_id": plan_id,
            "carrera": carrera}


def anadir(db_path: Path | str, datos: dict[str, Any], ahora: datetime) -> int:
    """Saves a new event (checked by `comprobar`) and returns its id."""
    limpio = comprobar(db_path, datos)
    with _escribir(db_path) as conn:
        cursor = conn.execute(
            "INSERT INTO plan_evento (fecha, titulo, inicio, fin, nota, plan_id, carrera, creado) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (limpio["fecha"], limpio["titulo"], limpio["inicio"], limpio["fin"], limpio["nota"], limpio["plan_id"],
             limpio["carrera"], ahora.isoformat(timespec="seconds")))
        return int(cursor.lastrowid or 0)


def cambiar(db_path: Path | str, ident: int, datos: dict[str, Any]) -> None:
    """That event says `datos` now (checked first); LookupError if it is not there."""
    if evento(db_path, ident) is None:
        raise LookupError(ident)
    limpio = comprobar(db_path, datos)
    with _escribir(db_path) as conn:
        conn.execute("UPDATE plan_evento SET fecha = ?, titulo = ?, inicio = ?, fin = ?, nota = ?, plan_id = ?, "
                     "carrera = ? WHERE id = ?",
                     (limpio["fecha"], limpio["titulo"], limpio["inicio"], limpio["fin"], limpio["nota"],
                      limpio["plan_id"], limpio["carrera"], ident))


def quitar(db_path: Path | str, ident: int) -> None:
    """Out of the app (the next pass deletes it from Google); LookupError if it is not there."""
    if evento(db_path, ident) is None:
        raise LookupError(ident)
    with _escribir(db_path) as conn:
        conn.execute("DELETE FROM plan_evento WHERE id = ?", (ident,))


def horas(e: dict[str, Any]) -> str:
    """«13:00–14:30», or «Todo el día»."""
    return f"{e['inicio']}–{e['fin']}" if e.get("inicio") and e.get("fin") else "Todo el día"


def texto(e: dict[str, Any]) -> str:
    """«13:00–14:30 · Bus al aeropuerto», as the cards and the day say it."""
    return f"{horas(e)} · {e['titulo']}"


__all__ = ["CLAVE", "anadir", "cambiar", "comprobar", "evento", "horas", "leer", "quitar", "texto"]
