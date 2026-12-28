"""Unit 197 (REC-100 of `preguntar-equipo`: R-601..R-605, G-102): the stretches with a name.

A named stretch is a piece of a session done («from km 15.3 to 21.2 is …»): its points every 50 m, in the direction it
was done, its length and its climb. `reconocer` finds where a session passes it: from less than 60 m of its start to
less than 60 m of its end, with its length ±10 % and its intermediate points (one every 500 m, at least five) less than
100 m away and in order; done the other way round it is not that stretch. `puede_llevar` says, with what is already on
the PC, which sessions cannot carry it, so that Garmin is not asked for them.

`Tramos` keeps the stretch and, of each session looked at, only whether it passes and in which km (`pasos`: [] is
«looked, it does not»; NULL is «could not be looked», which is tried again). The route of a session is never kept, and
no text, log or error made here carries a coordinate (`puntos` stays out of every repr).
"""
from __future__ import annotations

import json
import math
import sqlite3
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from ..conexion import BaseSQLite
from ..nutricion.recetas import normalizar
from ..sync import CYCLING_TYPES, RUNNING_TYPES
from .rutas import Punto, _interpolar, _metros, puntos_detalle

_DE_INTERIOR = ("indoor_cycling", "virtual_ride", "treadmill_running", "indoor_running")
FAMILIAS = {"bici": tuple(t for t in CYCLING_TYPES if t not in _DE_INTERIOR),
            "carrera": tuple(t for t in RUNNING_TYPES if t not in _DE_INTERIOR),
            "caminata": ("hiking", "walking")}  # outdoors only: the others have no route
LARGO_MINIMO_M = 500
_EXTREMO_M = 60  # how near its start and its end
_MEDIO_M = 100  # how near its intermediate points
_LARGO = 0.10  # ±10 %
_MEDIOS_CADA_M, _MEDIOS_MINIMO = 500, 5
_MARGEN_SENTIDO_M = 15  # what a GPS cannot tell between going and coming back by the same road
_SALTO = 12  # points of the search (120 m) out of there that do not make another time
_PARES = 8  # how many pairs of start and end are tried of each two times it comes near them
_PASO_TRAMO_M, _PASO_BUSCA_M = 50, 10
_HUECO_M = 500  # a piece whose route has a longer hole is not kept
_DESNIVEL_M, _DESNIVEL = 30, 0.35  # what two sessions may differ in the climb of the same stretch (m, or its part)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tramo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    clave TEXT NOT NULL UNIQUE,
    familia TEXT NOT NULL,
    largo_m REAL NOT NULL,
    desnivel_m REAL,
    puntos TEXT NOT NULL,
    creado TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tramo_mirado (
    tramo_id INTEGER NOT NULL REFERENCES tramo(id) ON DELETE CASCADE,
    activity_id TEXT NOT NULL,
    visto TEXT NOT NULL,
    pasos TEXT,
    fallos INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (tramo_id, activity_id)
);
"""

Sitio = tuple[float, float, float]  # metres from the start, latitude, longitude
Paso = tuple[float, float]  # from which metre to which metre of the session


class TrozoMal(ValueError):
    """That piece of the session has no route to keep."""


class NombreUsado(ValueError):
    """There is already a stretch with that name."""


@dataclass(frozen=True)
class Trozo:
    largo_m: float
    desnivel_m: float | None
    puntos: Sequence[Sitio] = field(repr=False)


@dataclass(frozen=True)
class Tramo(Trozo):
    id: int
    nombre: str
    familia: str


@dataclass(frozen=True)
class Mirado:
    visto: str  # how the session was when it was looked at
    pasos: list[Paso] | None  # None: it could not be looked at
    fallos: int


def familia(tipo: Any) -> str | None:
    """The sport of a session outdoors («the same sport», R-602), or None if it has no route to recognise."""
    return next((nombre for nombre, tipos in FAMILIAS.items() if tipo in tipos), None)


# -- the routes ----------------------------------------------------------------------------------------------------------

def _situados(puntos: Sequence[Punto]) -> list[Sitio]:
    """The points with a position, always forward."""
    salida: list[Sitio] = []
    for p in puntos:
        if p.lat is not None and p.lon is not None and (not salida or p.distancia_m > salida[-1][0]):
            salida.append((p.distancia_m, p.lat, p.lon))
    return salida


def _rejilla(sitios: list[Sitio], desde: float, hasta: float, paso: float) -> list[Sitio]:
    """The route every `paso` metres from `desde` to `hasta` (both included), between its points."""
    ds = [s[0] for s in sitios]
    metros = [desde + i * paso for i in range(int((hasta - desde) // paso) + 1)]
    if hasta - metros[-1] > 1e-6:
        metros.append(hasta)
    salida = []
    for d in metros:
        i = min(max(bisect_right(ds, d), 1), len(ds) - 1)
        a, b = sitios[i - 1], sitios[i]
        t = min(1.0, max(0.0, (d - a[0]) / (b[0] - a[0])))
        salida.append((d, a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2])))
    return salida


def cortar(puntos: Sequence[Punto], desde_m: float, hasta_m: float) -> Trozo:
    """The piece of that route between two of its metres, with only its own points. `TrozoMal` if they are missing."""
    sitios = _situados(puntos)
    dentro = [desde_m, *(s[0] for s in sitios if desde_m < s[0] < hasta_m), hasta_m]
    if (len(sitios) < 2 or sitios[0][0] > desde_m + _EXTREMO_M or sitios[-1][0] < hasta_m - _EXTREMO_M
            or max(b - a for a, b in zip(dentro, dentro[1:], strict=False)) > _HUECO_M):
        raise TrozoMal("that piece has no route")
    con_altitud = [p for p in puntos if p.altitud_m is not None]
    desnivel = None
    if len(con_altitud) >= 2 and len(con_altitud) >= len(puntos) / 2:
        desnivel = _interpolar(con_altitud, hasta_m) - _interpolar(con_altitud, desde_m)
    sitios_del_trozo = [(d - desde_m, lat, lon) for d, lat, lon in _rejilla(sitios, desde_m, hasta_m, _PASO_TRAMO_M)]
    return Trozo(hasta_m - desde_m, desnivel, sitios_del_trozo)


def puede_llevar(detalle: dict[str, list[float | None]] | None, distancia_m: float | None, tramo: Trozo) -> bool:
    """False only when what is on the PC (its km, and its altitude if it has it) says that session cannot carry the
    stretch: too short, or nowhere in it that climb in that length. When in doubt, True (it is looked at)."""
    puntos = puntos_detalle(detalle) if detalle else []
    largos = [float(distancia_m)] if distancia_m else []
    if len(puntos) >= 2:
        largos.append(puntos[-1].distancia_m - puntos[0].distancia_m)
    if largos and max(largos) < tramo.largo_m * (1 - _LARGO):
        return False
    con_altitud = [p for p in puntos if p.altitud_m is not None]
    if tramo.desnivel_m is None or len(con_altitud) < 2 or len(con_altitud) < 0.95 * len(puntos):
        return True
    alturas = [_interpolar(con_altitud, d) for d in range(int(puntos[0].distancia_m), int(puntos[-1].distancia_m), 100)]
    n = min(round(tramo.largo_m / 100), len(alturas) - 1)
    margen = max(_DESNIVEL_M, _DESNIVEL * abs(tramo.desnivel_m))
    return n < 1 or any(abs(b - a - tramo.desnivel_m) <= margen for a, b in zip(alturas, alturas[n:], strict=False))


def _cerca(ruta: list[Sitio], sitio: Sitio) -> list[list[tuple[int, float]]]:
    """Each time the route comes near that place: its points there, with how far they are. Coming back at once is the
    same time: at the edge the wobble of a GPS goes in and out."""
    veces: list[list[tuple[int, float]]] = []
    for i, p in enumerate(ruta):
        lejos = _metros(p[1:], sitio[1:])
        if lejos < _EXTREMO_M:
            if veces and i - veces[-1][-1][0] <= _SALTO:
                veces[-1].append((i, lejos))
            else:
                veces.append([(i, lejos)])
    return veces


def _es_el_tramo(ruta: list[Sitio], b: int, e: int, tramo: Trozo) -> bool:
    """Whether the route from `b` to `e` goes by the intermediate points of the stretch, in its order and direction."""
    n = max(_MEDIOS_MINIMO, math.ceil(tramo.largo_m / _MEDIOS_CADA_M))
    ultimo = len(tramo.puntos) - 1
    medios = [tramo.puntos[min(ultimo, round(tramo.largo_m * k / (n + 1) / _PASO_TRAMO_M))] for k in range(1, n + 1)]
    j = b
    for m in medios:
        while j <= e and _metros(ruta[j][1:], m[1:]) >= _MEDIO_M:
            j += 1
        if j > e:
            return False
    # with both ends near each other (a lap, a hairpin) the ends do not tell the direction: its own points do
    hechos = [ruta[b + round((e - b) * k / (n + 1))] for k in range(1, n + 1)]
    al_derecho = sum(_metros(h[1:], m[1:]) for h, m in zip(hechos, medios, strict=True)) / n
    al_reves = sum(_metros(h[1:], m[1:]) for h, m in zip(hechos, reversed(medios), strict=True)) / n
    return al_derecho <= al_reves + _MARGEN_SENTIDO_M


def _pasadas(vez: list[tuple[int, float]]) -> list[tuple[int, float]]:
    """Each approach to that place of one of `_cerca` (its local minima): who turns round beside it passes it twice."""
    return [x for k, x in enumerate(vez)
            if (k == 0 or x[1] < vez[k - 1][1]) and (k == len(vez) - 1 or x[1] <= vez[k + 1][1])]


def _el_paso(ruta: list[Sitio], inicio: list[tuple[int, float]], final: list[tuple[int, float]],
             tramo: Trozo) -> tuple[int, int] | None:
    """From which point to which one it does the stretch between a time near its start and a time near its end, or None.
    Of the pairs with its length, the shortest one that goes by both ends: turning round beside an end is not part of
    the stretch, so of the two passes there it is the last one by the start and the first one by the end."""
    pares = []
    for b, lejos_b in _pasadas(inicio):
        for e, lejos_e in _pasadas(final):
            largo = ruta[e][0] - ruta[b][0]
            if abs(largo - tramo.largo_m) <= _LARGO * tramo.largo_m:
                # a metre away from an end counts as three of length: noise near an end does not shorten it
                pares.append((largo + 3 * (lejos_b + lejos_e), b, e))
    return next(((b, e) for _, b, e in sorted(pares)[:_PARES] if _es_el_tramo(ruta, b, e, tramo)), None)


def reconocer(puntos: Sequence[Punto], tramo: Trozo) -> list[Paso]:
    """R-602: each time that route does the stretch in its direction, in order: from which metre to which one."""
    sitios = _situados(puntos)
    if len(sitios) < 2 or sitios[-1][0] - sitios[0][0] < tramo.largo_m * (1 - _LARGO):
        return []
    primero = min(math.ceil(sitios[0][0] / _PASO_BUSCA_M) * _PASO_BUSCA_M, sitios[-1][0])
    ruta = _rejilla(sitios, primero, sitios[-1][0], _PASO_BUSCA_M)
    inicios, finales = _cerca(ruta, tramo.puntos[0]), _cerca(ruta, tramo.puntos[-1])
    pasos: list[Paso] = []
    libre = 0  # from here on it is not part of a time already found
    for final in finales:
        for inicio in reversed(inicios):  # the last time it left the start before getting to that end
            paso = _el_paso(ruta, [x for x in inicio if x[0] >= libre], final, tramo)
            if paso is not None:
                pasos.append((ruta[paso[0]][0], ruta[paso[1]][0]))
                libre = paso[1]
                break
    return pasos


# -- what is kept --------------------------------------------------------------------------------------------------------

def _clave(nombre: str) -> str:
    return normalizar(nombre) or nombre.casefold().strip()


def _json_pasos(pasos: Sequence[Paso]) -> str:
    return json.dumps([[round(a, 1), round(b, 1)] for a, b in pasos])


class Tramos(BaseSQLite):
    """The stretches with a name and, of each one, the sessions already looked at (their rows go with it)."""

    _CLAVES_AJENAS = True

    def __init__(self, db_path: Path | str) -> None:
        self._db_path = Path(db_path)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    @staticmethod
    def _tramo(f: sqlite3.Row) -> Tramo:
        return Tramo(id=f["id"], nombre=f["nombre"], familia=f["familia"], largo_m=f["largo_m"],
                     desnivel_m=f["desnivel_m"], puntos=[(d, lat, lon) for d, lat, lon in json.loads(f["puntos"])])

    def lista(self) -> list[Tramo]:
        with self._connect() as conn:
            return [self._tramo(f) for f in conn.execute("SELECT * FROM tramo ORDER BY clave").fetchall()]

    def por_nombre(self, nombre: str) -> Tramo | None:
        with self._connect() as conn:
            fila = conn.execute("SELECT * FROM tramo WHERE clave = ?", (_clave(nombre),)).fetchone()
        return self._tramo(fila) if fila else None

    def guardar(self, nombre: str, deporte: str, trozo: Trozo, activity_id: str, visto: str, pasos: Sequence[Paso],
                ahora: datetime) -> Tramo:
        """The stretch and the session it comes from, already looked at: both or none. `NombreUsado` if it is taken."""
        try:
            with self._connect() as conn:
                nuevo = conn.execute(
                    "INSERT INTO tramo (nombre, clave, familia, largo_m, desnivel_m, puntos, creado) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (nombre, _clave(nombre), deporte, trozo.largo_m, trozo.desnivel_m,
                     json.dumps([[round(d, 1), round(lat, 6), round(lon, 6)] for d, lat, lon in trozo.puntos]),
                     ahora.isoformat(timespec="seconds"))).lastrowid
                conn.execute("INSERT INTO tramo_mirado (tramo_id, activity_id, visto, pasos) VALUES (?, ?, ?, ?)",
                             (nuevo, activity_id, visto, _json_pasos(pasos)))
        except sqlite3.IntegrityError:
            usado = True
        else:
            usado = False
        if usado or nuevo is None:
            raise NombreUsado("that name is taken")
        return Tramo(id=nuevo, nombre=nombre, familia=deporte, largo_m=trozo.largo_m, desnivel_m=trozo.desnivel_m,
                     puntos=trozo.puntos)

    def quitar(self, tramo_id: int) -> bool:
        """The stretch and everything looked at for it, together. False if it was not there."""
        with self._connect() as conn:
            return conn.execute("DELETE FROM tramo WHERE id = ?", (tramo_id,)).rowcount > 0

    def mirados(self, tramo_id: int) -> dict[str, Mirado]:
        with self._connect() as conn:
            filas = conn.execute("SELECT activity_id, visto, pasos, fallos FROM tramo_mirado WHERE tramo_id = ?",
                                 (tramo_id,)).fetchall()
        return {f["activity_id"]: Mirado(
            f["visto"], None if f["pasos"] is None else [(a, b) for a, b in json.loads(f["pasos"])], f["fallos"])
            for f in filas}

    def apuntar_mirado(self, tramo_id: int, activity_id: str, visto: str, pasos: Sequence[Paso]) -> None:
        """Looked at: where it passes, or [] if it does not. Nothing if the stretch was removed meanwhile."""
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO tramo_mirado (tramo_id, activity_id, visto, pasos) "
                "SELECT id, ?, ?, ? FROM tramo WHERE id = ?", (activity_id, visto, _json_pasos(pasos), tramo_id))

    def apuntar_fallo(self, tramo_id: int, activity_id: str, visto: str) -> None:
        """Garmin did not give it: it stays to be looked at, after the ones that never failed."""
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO tramo_mirado (tramo_id, activity_id, visto, pasos, fallos) "
                "SELECT id, ?, ?, NULL, 1 FROM tramo WHERE id = ? "
                "ON CONFLICT (tramo_id, activity_id) DO UPDATE SET visto = excluded.visto, pasos = NULL, "
                "fallos = fallos + 1 WHERE pasos IS NULL OR visto <> excluded.visto", (activity_id, visto, tramo_id))


__all__ = ["FAMILIAS", "LARGO_MINIMO_M", "Mirado", "NombreUsado", "Paso", "Tramo", "Tramos", "Trozo", "TrozoMal",
           "cortar", "familia", "puede_llevar", "reconocer"]
