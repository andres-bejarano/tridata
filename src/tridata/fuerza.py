"""What was done in the gym (unit 158a, REC-81 of `apuntar-fuerza`: R-471, R-473, R-474, R-476, R-477, G-89, G-90).

Garmin gives of a strength session only its time and heart rate; what was lifted lives here, in the same SQLite, in
two tables of its own (only these are created; nothing else is touched):

- `fuerza_registro`: one per session (C-591): its day, the session of Garmin it goes to (`activity_id`, NULL while
  there is none: «sin actividad de Garmin»), who wrote it down (`origen` `equipo`|`andres`, and the `papel` of the
  team) and when. Unique by (day, session); a NULL session counts as one per day.
- `fuerza_ejercicio`: its exercises in order: name, series (JSON `[{reps, kg|null}]`), body weight, not done, note.

Pure rules: `validar` (the two forms of a row, R-471: equal series `series: 3, reps: 10, kg: 40` or distinct ones
`series: [{reps, kg}, ...]`, «peso corporal», «no lo hizo» and a note), `normal` / `nombre_canonico` (G-90: a name
equal to one already used but for case, accents and spaces is saved with the one used), `texto_fila` («Sentadilla
4 × 8 · 60 kg», «Press banca 10 / 8 / 6 · 40 / 45 / 50 kg»), `resolver_sesion` (R-474: which session of Garmin a
row goes to when it is saved) and `ligada_al_leer` (R-474/R9: a row «sin actividad de Garmin» shows linked to the
ONE session of strength that arrived later that day, without anybody doing anything; with two, «sin elegir»).

`leer_sin_crear` is what the team reads (`get_fuerza`; 158b will reuse it for the context): read only (`mode=ro`),
it creates nothing (trap of the 082).
"""
from __future__ import annotations

import json
import sqlite3
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .sync import GYM_TYPES

EQUIPO, ANDRES = "equipo", "andres"
MAX_EJERCICIOS = 30
MAX_SERIES = 20
REPS_MIN, REPS_MAX = 1, 100
KG_MIN, KG_MAX = 0, 400
MAX_NOMBRE = 60
MAX_NOTA = 200
N_ULTIMAS = 10
DIAS_REGISTROS = 14  # R-475: today and the 13 before
DIAS_SIN_APUNTAR = 7  # R-475: today and the 6 before
SIN_GARMIN = "sin actividad de Garmin"
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS fuerza_registro (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dia TEXT NOT NULL,
    activity_id TEXT,
    origen TEXT NOT NULL,
    papel TEXT,
    creado TEXT NOT NULL,
    cambiado TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS fuerza_registro_sesion ON fuerza_registro (dia, COALESCE(activity_id, ''));
CREATE TABLE IF NOT EXISTS fuerza_ejercicio (
    registro_id INTEGER NOT NULL REFERENCES fuerza_registro(id) ON DELETE CASCADE,
    orden INTEGER NOT NULL,
    nombre TEXT NOT NULL,
    series TEXT NOT NULL,
    peso_corporal INTEGER NOT NULL DEFAULT 0,
    no_hecho INTEGER NOT NULL DEFAULT 0,
    nota TEXT,
    PRIMARY KEY (registro_id, orden)
);
"""


class ErrorFuerza(ValueError):
    """What was given cannot be saved: its text says why, safe to show."""


# -- pure rules ----------------------------------------------------------------------------------------------------------

def normal(nombre: str) -> str:
    """G-90: lower case, without accents and with single spaces: «  SENTÁDILLA » is «sentadilla»."""
    sin = unicodedata.normalize("NFKD", str(nombre).lower())
    return " ".join("".join(c for c in sin if not unicodedata.combining(c)).split())


def nombre_canonico(nombre: str, usados: list[str]) -> str:
    """G-90: the name already used that is the same but for case, accents and spaces; else the name, tidied."""
    limpio = " ".join(str(nombre).split())
    clave = normal(limpio)
    for usado in usados:
        if normal(usado) == clave:
            return usado
    return limpio


def dia_de(valor: Any, hoy: date) -> date:
    """The day of a session: AAAA-MM-DD, not in the future."""
    try:
        if isinstance(valor, date):
            dia = valor
        else:
            if not isinstance(valor, str):
                raise ValueError(valor)
            dia = date.fromisoformat(valor.strip())
    except ValueError:
        raise ErrorFuerza(f"El día «{valor}» no se entiende: escríbelo AAAA-MM-DD, por ejemplo "
                          f"{hoy.isoformat()}.") from None
    if dia > hoy:
        raise ErrorFuerza(f"El día {dia.isoformat()} es futuro: solo se apunta lo ya hecho.")
    return dia


def _numero(valor: Any, que: str) -> float:
    if isinstance(valor, bool):
        raise ErrorFuerza(f"{que} tiene que ser un número.")
    if isinstance(valor, str):
        valor = valor.strip().replace(",", ".")
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        raise ErrorFuerza(f"{que} tiene que ser un número (no «{valor}»).") from None
    if numero != numero:  # NaN
        raise ErrorFuerza(f"{que} tiene que ser un número.")
    return numero


def _reps(valor: Any, nombre: str) -> int:
    numero = _numero(valor, f"Las repeticiones de «{nombre}»")
    if numero != int(numero) or not REPS_MIN <= numero <= REPS_MAX:
        raise ErrorFuerza(f"Las repeticiones de «{nombre}» son un número entero de {REPS_MIN} a {REPS_MAX} "
                          f"(no {_num(numero)}).")
    return int(numero)


def _kg(valor: Any, nombre: str) -> float:
    numero = _numero(valor, f"Los kg de «{nombre}»")
    if not KG_MIN <= numero <= KG_MAX:
        raise ErrorFuerza(f"Los kg de «{nombre}» van de {KG_MIN} a {KG_MAX} (no {_num(numero)}).")
    return round(numero, 2)


def _una(crudo: Any, n: int) -> dict[str, Any]:
    if not isinstance(crudo, dict):
        raise ErrorFuerza(f"El ejercicio {n} no tiene la forma {{nombre, series, reps, kg}}.")
    nombre = " ".join(str(crudo.get("nombre") or "").split())
    if not nombre:
        raise ErrorFuerza(f"El ejercicio {n} no tiene nombre.")
    if len(nombre) > MAX_NOMBRE:
        raise ErrorFuerza(f"El nombre «{nombre[:20]}…» pasa de {MAX_NOMBRE} letras.")
    nota = " ".join(str(crudo.get("nota") or "").split()) or None
    if nota and len(nota) > MAX_NOTA:
        raise ErrorFuerza(f"La nota de «{nombre}» pasa de {MAX_NOTA} letras.")
    peso_corporal = bool(crudo.get("peso_corporal"))
    no_hecho = bool(crudo.get("no_hecho"))
    series = crudo.get("series")
    if no_hecho:
        if series not in (None, 0, []) or crudo.get("reps") is not None or crudo.get("kg") is not None:
            raise ErrorFuerza(f"«{nombre}» no lo hizo: entonces no lleva series, repeticiones ni kg.")
        return {"nombre": nombre, "series": [], "peso_corporal": False, "no_hecho": True, "nota": nota}
    if isinstance(series, list):
        if not series or len(series) > MAX_SERIES:
            raise ErrorFuerza(f"«{nombre}» lleva de 1 a {MAX_SERIES} series (no {len(series)}).")
        crudas = series
    else:
        cuantas = _numero(series, f"Las series de «{nombre}»")
        if cuantas != int(cuantas) or not 1 <= cuantas <= MAX_SERIES:
            raise ErrorFuerza(f"«{nombre}» lleva de 1 a {MAX_SERIES} series (no {_num(cuantas)}).")
        crudas = [{"reps": crudo.get("reps"), "kg": crudo.get("kg")}] * int(cuantas)
    hechas: list[dict[str, Any]] = []
    for s in crudas:
        if not isinstance(s, dict):
            raise ErrorFuerza(f"Cada serie de «{nombre}» es {{reps, kg}}.")
        reps = _reps(s.get("reps"), nombre)
        if peso_corporal:
            hechas.append({"reps": reps, "kg": None})
        elif s.get("kg") is None:
            raise ErrorFuerza(f"Faltan los kg de «{nombre}» (o di peso_corporal si es con el propio cuerpo).")
        else:
            hechas.append({"reps": reps, "kg": _kg(s.get("kg"), nombre)})
    return {"nombre": nombre, "series": hechas, "peso_corporal": peso_corporal, "no_hecho": False, "nota": nota}


def validar(ejercicios: Any) -> list[dict[str, Any]]:
    """R-471 (C-592): each row in its normal form `{nombre, series: [{reps, kg|None}], peso_corporal, no_hecho, nota}`,
    or ErrorFuerza with what is wrong. An empty list is valid (it removes the record of the session, R5)."""
    if ejercicios is None:
        ejercicios = []
    if not isinstance(ejercicios, list):
        raise ErrorFuerza("Los ejercicios son una lista: [{nombre, series, reps, kg}, ...].")
    if len(ejercicios) > MAX_EJERCICIOS:
        raise ErrorFuerza(f"Son {len(ejercicios)} ejercicios: como mucho {MAX_EJERCICIOS} por sesión.")
    return [_una(e, n) for n, e in enumerate(ejercicios, start=1)]


def _num(x: float | int) -> str:
    """62.5 → «62,5»; 60.0 → «60»."""
    if float(x) == int(x):
        return str(int(x))
    return f"{float(x):.2f}".rstrip("0").rstrip(".").replace(".", ",")


def texto_series(ej: dict[str, Any]) -> str:
    """«4 × 8 · 60 kg», «10 / 8 / 6 · 40 / 45 / 50 kg», «3 × 8 · peso corporal», «no lo hizo»."""
    if ej["no_hecho"]:
        return "no lo hizo"
    series = ej["series"]
    reps = [s["reps"] for s in series]
    kgs = [s["kg"] for s in series]
    iguales = len(set(reps)) == 1 and len(set(kgs)) == 1
    parte_reps = f"{len(series)} × {reps[0]}" if iguales else " / ".join(str(r) for r in reps)
    if ej["peso_corporal"]:
        parte_kg = "peso corporal"
    elif len(set(kgs)) == 1:
        parte_kg = f"{_num(kgs[0])} kg"
    else:
        parte_kg = " / ".join(_num(k) for k in kgs) + " kg"
    return f"{parte_reps} · {parte_kg}"


def texto_fila(ej: dict[str, Any]) -> str:
    """The row as the athlete sees it: «Sentadilla 4 × 8 · 60 kg», «Remo · no lo hizo — molestia en el hombro»."""
    if ej["no_hecho"]:
        base = f"{ej['nombre']} · no lo hizo"
    else:
        base = f"{ej['nombre']} {texto_series(ej)}"
    return f"{base} — {ej['nota']}" if ej.get("nota") else base


def fecha_con_dia(dia: date | str) -> str:
    """«lunes 2026-12-14» (each date with its weekday: trap of the 052)."""
    d = date.fromisoformat(dia) if isinstance(dia, str) else dia
    return f"{DIAS[d.weekday()]} {d.isoformat()}"


def _minutos(sesion: dict[str, Any]) -> int:
    return round(float(sesion.get("duration_seconds") or 0) / 60)


def texto_sesion(sesion: dict[str, Any] | None) -> str:
    """«“Fuerza inventada” (45 min)» or «sin actividad de Garmin»."""
    if not sesion:
        return SIN_GARMIN
    return f"«{sesion.get('name') or 'Fuerza'}» ({_minutos(sesion)} min, id {sesion['activity_id']})"


def resolver_sesion(dia: date, activity_id: Any, sesiones: list[dict[str, Any]]) -> str | None:
    """R-474 (C-595) when saving: the session of Garmin the record goes to (`None`: «sin actividad de Garmin»).

    `sesiones` are the sessions of strength of Garmin of that day. Given one, it must be one of them; without it, the
    only one there is, none, or ErrorFuerza with the ones there are so the athlete chooses."""
    if activity_id not in (None, ""):
        ident = str(activity_id).strip()
        if any(str(s["activity_id"]) == ident for s in sesiones):
            return ident
        hay = ", ".join(texto_sesion(s) for s in sesiones) or "ninguna"
        raise ErrorFuerza(f"La actividad {ident} no es una sesión de fuerza de Garmin del {fecha_con_dia(dia)}: "
                          f"ese día hay {hay}.")
    if not sesiones:
        return None
    if len(sesiones) == 1:
        return str(sesiones[0]["activity_id"])
    raise ErrorFuerza(f"El {fecha_con_dia(dia)} hay {len(sesiones)} sesiones de fuerza de Garmin: "
                      + ", ".join(texto_sesion(s) for s in sesiones)
                      + ". Pregunta a Andrés cuál es y prepáralo otra vez con su actividad.")


def ligada_al_leer(registro: dict[str, Any], sesiones: list[dict[str, Any]],
                   ligadas: set[str]) -> tuple[str | None, str | None]:
    """R-474/R9 when reading: (the session it goes to, or None; «sin elegir: …» when it cannot be said).

    A record with its session keeps it. One «sin actividad de Garmin» goes to the ONE session of strength of its day
    no other record has; with two or more, «sin elegir»; with none, it stays «sin actividad de Garmin»."""
    if registro.get("activity_id"):
        return str(registro["activity_id"]), None
    libres = [s for s in sesiones if str(s["activity_id"]) not in ligadas]
    if not sesiones:
        return None, None
    if len(libres) == 1:
        return str(libres[0]["activity_id"]), None
    n = len(sesiones)
    cuantas = "dos" if n == 2 else str(n)
    return None, f"sin elegir: hay {cuantas} sesiones de fuerza ese día"


def sesiones_de_fuerza(store: Any, desde: date, hasta: date) -> list[dict[str, Any]]:
    """The sessions of strength of Garmin between two days (both included), oldest first; [] without a store."""
    if store is None:
        return []
    return [a for a in store.activities_between(desde, hasta) if a.get("activity_type") in GYM_TYPES]


def por_dia(sesiones: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    dias: dict[str, list[dict[str, Any]]] = {}
    for s in sesiones:
        dias.setdefault(str(s["activity_date"]), []).append(s)
    return dias


# -- reading (shared by the repository and the read-only path) ---------------------------------------------------------

def _tablas(conn: sqlite3.Connection) -> set[str]:
    return {f[0] for f in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def _ejercicio(fila: sqlite3.Row) -> dict[str, Any]:
    return {"nombre": fila["nombre"], "series": json.loads(fila["series"]), "peso_corporal": bool(fila["peso_corporal"]),
            "no_hecho": bool(fila["no_hecho"]), "nota": fila["nota"]}


def _registros(conn: sqlite3.Connection, donde: str, args: tuple[Any, ...]) -> list[dict[str, Any]]:
    filas = [dict(f) for f in conn.execute(
        "SELECT id, dia, activity_id, origen, papel, creado, cambiado FROM fuerza_registro "  # noqa: S608 - fixed text
        f"WHERE {donde} ORDER BY dia DESC, id DESC", args)]
    for r in filas:
        r["ejercicios"] = [_ejercicio(e) for e in conn.execute(
            "SELECT * FROM fuerza_ejercicio WHERE registro_id = ? ORDER BY orden", (r["id"],))]
    return filas


def _entre(conn: sqlite3.Connection, desde: date, hasta: date) -> list[dict[str, Any]]:
    return _registros(conn, "dia BETWEEN ? AND ?", (desde.isoformat(), hasta.isoformat()))


def _del_dia(conn: sqlite3.Connection, dia: date) -> list[dict[str, Any]]:
    return _registros(conn, "dia = ?", (dia.isoformat(),))


def _nombres(conn: sqlite3.Connection) -> list[str]:
    filas = conn.execute("SELECT nombre, MAX(registro_id) AS ultimo FROM fuerza_ejercicio GROUP BY nombre "
                         "ORDER BY nombre COLLATE NOCASE").fetchall()
    return [f[0] for f in filas]


def _ultimas(conn: sqlite3.Connection, nombre: str, n: int) -> list[dict[str, Any]]:
    clave = normal(nombre)
    filas = conn.execute(
        "SELECT r.dia, r.id, e.* FROM fuerza_ejercicio e JOIN fuerza_registro r ON r.id = e.registro_id "
        "WHERE e.no_hecho = 0 ORDER BY r.dia DESC, r.id DESC, e.orden").fetchall()
    halladas = []
    for f in filas:
        if normal(f["nombre"]) == clave:
            halladas.append({"dia": f["dia"], **_ejercicio(f)})
            if len(halladas) >= n:
                break
    return halladas


def de_la_sesion(registros_del_dia: list[dict[str, Any]], activity_id: str | None) -> dict[str, Any] | None:
    """C-591: the record of that session of that day: its own one, else (with a session) the one still without a
    session of Garmin that day, which it takes over (R4, R9: never duplicated)."""
    for r in registros_del_dia:
        if (r["activity_id"] or None) == activity_id:
            return r
    if activity_id is not None:
        for r in registros_del_dia:
            if not r["activity_id"]:
                return r
    return None


@contextmanager
def _solo_lectura(db_path: Path | str) -> Iterator[sqlite3.Connection | None]:
    """A read-only connection (`mode=ro`) when the tables of strength are there; None otherwise. Creates nothing."""
    ruta = Path(db_path)
    if not ruta.is_file():
        yield None
        return
    conn = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        tablas = _tablas(conn)
        yield conn if {"fuerza_registro", "fuerza_ejercicio"} <= tablas else None
    finally:
        conn.close()


def leer_sin_crear(db_path: Path | str, hoy: date, desde: date | None = None,
                   hasta: date | None = None) -> dict[str, Any] | None:
    """R-475 for the team (`get_fuerza`; 158b: the context): the records between `desde` and `hasta` (by default today
    and the 13 before) and the names used, read only. None when there are no tables (nothing written down yet)."""
    desde = desde or hoy - timedelta(days=DIAS_REGISTROS - 1)
    hasta = hasta or hoy
    with _solo_lectura(db_path) as conn:
        if conn is None:
            return None
        return {"registros": _entre(conn, desde, hasta), "nombres": _nombres(conn)}


def del_dia_sin_crear(db_path: Path | str, dia: date) -> list[dict[str, Any]]:
    """The records of a day, read only; [] without tables."""
    with _solo_lectura(db_path) as conn:
        return [] if conn is None else _del_dia(conn, dia)


def nombres_sin_crear(db_path: Path | str) -> list[str]:
    with _solo_lectura(db_path) as conn:
        return [] if conn is None else _nombres(conn)


def ultimas_sin_crear(db_path: Path | str, nombre: str, n: int = N_ULTIMAS) -> list[dict[str, Any]]:
    """R-476 (C-597): the last times (up to `n`) of an exercise, newest first, read only; [] without tables."""
    with _solo_lectura(db_path) as conn:
        return [] if conn is None else _ultimas(conn, nombre, n)


# -- the repository ------------------------------------------------------------------------------------------------------

def _momento(ahora: datetime) -> str:
    return ahora.replace(microsecond=0).isoformat()


class Fuerza:
    """The records of strength of this PC, over the same SQLite as the app. Creates its two tables (only those)."""

    def __init__(self, db_path: Path | str) -> None:
        self._db_path = Path(db_path)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    @property
    def db_path(self) -> Path:
        return self._db_path

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def del_dia(self, dia: date) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return _del_dia(conn, dia)

    def de_la_sesion(self, dia: date, activity_id: str | None) -> dict[str, Any] | None:
        return de_la_sesion(self.del_dia(dia), activity_id)

    def entre(self, desde: date, hasta: date) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return _entre(conn, desde, hasta)

    def nombres(self) -> list[str]:
        with self._connect() as conn:
            return _nombres(conn)

    def ultimas(self, nombre: str, n: int = N_ULTIMAS) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return _ultimas(conn, nombre, n)

    def guardar(self, dia: date, activity_id: str | None, ejercicios: Any, ahora: datetime, *,
                origen: str = EQUIPO, papel: str | None = None) -> dict[str, Any] | None:
        """C-591: the record of that session, replaced whole (its exercises validated and with the names used,
        G-90). An empty list removes it (R5). Returns the record saved, or None when removed."""
        filas = validar(ejercicios)
        if origen not in (EQUIPO, ANDRES):
            raise ErrorFuerza(f"Origen desconocido: {origen}.")
        momento = _momento(ahora)
        with self._connect() as conn:
            usados = _nombres(conn)
            antes = de_la_sesion(_del_dia(conn, dia), activity_id)
            creado = antes["creado"] if antes else momento
            if antes:
                conn.execute("DELETE FROM fuerza_ejercicio WHERE registro_id = ?", (antes["id"],))
                conn.execute("DELETE FROM fuerza_registro WHERE id = ?", (antes["id"],))
            if not filas:
                return None
            cursor = conn.execute(
                "INSERT INTO fuerza_registro (dia, activity_id, origen, papel, creado, cambiado) "
                "VALUES (?, ?, ?, ?, ?, ?)", (dia.isoformat(), activity_id, origen, papel, creado, momento))
            ident = cursor.lastrowid
            for orden, e in enumerate(filas):
                nombre = nombre_canonico(e["nombre"], usados)
                if nombre not in usados:
                    usados.append(nombre)
                conn.execute(
                    "INSERT INTO fuerza_ejercicio (registro_id, orden, nombre, series, peso_corporal, no_hecho, nota) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (ident, orden, nombre, json.dumps(e["series"]), int(e["peso_corporal"]), int(e["no_hecho"]),
                     e["nota"]))
            return _registros(conn, "id = ?", (ident,))[0]

    def quitar(self, dia: date, activity_id: str | None, ahora: datetime) -> bool:
        """R5: removes the record of that session; False when there was none."""
        antes = self.de_la_sesion(dia, activity_id)
        self.guardar(dia, activity_id, [], ahora)
        return antes is not None


def quien(registro: dict[str, Any]) -> str:
    """«el equipo · entrenador» or «tú»."""
    if registro.get("origen") == ANDRES:
        return "tú"
    return f"el equipo · {registro['papel']}" if registro.get("papel") else "el equipo"


__all__ = ["ANDRES", "DIAS", "EQUIPO", "ErrorFuerza", "Fuerza", "N_ULTIMAS", "SIN_GARMIN", "de_la_sesion", "dia_de",
           "del_dia_sin_crear", "fecha_con_dia", "leer_sin_crear", "ligada_al_leer", "nombre_canonico",
           "nombres_sin_crear", "normal", "por_dia", "quien", "resolver_sesion", "sesiones_de_fuerza", "texto_fila",
           "texto_series", "texto_sesion", "ultimas_sin_crear", "validar"]
