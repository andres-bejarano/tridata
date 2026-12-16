"""Unit 171 (REC-87 of `llevar-plan`: R-521, R-522, R-526, G-97, G-98): the type of a session and its planned training.

- The type (G-98): the selector of «Añadir sesión» / «Editar» has five, saved in `plan_sesion.deporte`: descanso →
  `descanso`, gimnasio → `fuerza`, bici → `bici`, natación → `natacion`, carrera → `carrera` (`tipo_valido`). None
  («según el título») leaves the column as before: the sport is read from the title.
- The planned training of a session is DERIVED when a day is read, never saved (`ObjetivosConPlan`): only today and
  the days to come (a past day neither wins nor loses one, C-672), only the plan in course (`Planes.en_curso`, the same
  as Hoy), never a rest day (by type or by title) nor, today, a session already done (Garmin has an activity of its
  sport, `estado_sesiones.dias`: what is done counts and the planned one stops counting by itself).
- Minutes (R4): its blocks as the watch reads them (`reloj.duracion`); else its title (`minutos_del_titulo`); else the
  median duration of its sport in the last 90 days; else 60 (as the calendar, C-270).
- Kcal (R4): the median kcal/min of the activities of its sport in the last 90 days (rides of commute left out,
  `calendario.sincronizar._desplazamiento`) × minutes; without any, 11/8/9/6 kcal/min (carrera/bici/natación/
  gimnasio) and the planned training says `estimado: "sin historial"`.
- Once (R-526, G-97): a planned training by hand of that sport that day (by its Garmin `tipo` or its `deporte`) counts,
  and the sessions of that sport add none. The ones of the sessions go after the ones by hand (whose positions do not
  change), marked `origen: "plan"` and `sesion_id`; writing never saves them.
"""
from __future__ import annotations

import re
import sqlite3
import statistics
import unicodedata
from collections.abc import Callable, Mapping
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from ..calendario.sincronizar import _DEPORTES, _deporte, _desplazamiento
from ..nutricion.objetivo_dia import ObjetivosDia
from . import estado_sesiones

TIPOS = {"descanso": "descanso", "gimnasio": "fuerza", "bici": "bici", "natacion": "natacion", "carrera": "carrera"}
TIPO_DE = {guardado: tipo for tipo, guardado in TIPOS.items()}  # what is saved → the option of the selector
DESCANSO = "descanso"
TIPO_MALO = "Ese tipo no vale: elige descanso, gimnasio, bici, natación o carrera (o déjalo según el título)"
_SINONIMOS = {"gimnasio": "fuerza", "gym": "fuerza", "fuerza": "fuerza", "bici": "bici", "ciclismo": "bici",
              "natacion": "natacion", "nadar": "natacion", "carrera": "carrera", "correr": "carrera"}
KCAL_POR_MINUTO = {"carrera": 11.0, "bici": 8.0, "natacion": 9.0, "fuerza": 6.0}  # without any activity of it
DIAS_HISTORIAL = 90
MINUTOS_SIN_NADA = 60
SIN_HISTORIAL = "sin historial"
_HECHAS = (estado_sesiones.HECHA, estado_sesiones.CAMBIADA)
_DEL_TIPO_GARMIN = {tipo: clave for tipos, _, clave in _DEPORTES for tipo in tipos}


def _plano(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().strip().lower()


def tipo_valido(texto: Any) -> str | None:
    """What `plan_sesion.deporte` saves for the option `texto` of the selector (also what is saved, «fuerza»); None
    for «según el título» (None or empty). ValueError (`TIPO_MALO`) for anything else."""
    if texto is None:
        return None
    if not isinstance(texto, str):
        raise ValueError(TIPO_MALO)
    plano = _plano(texto)
    if not plano:
        return None
    if plano in TIPOS:
        return TIPOS[plano]
    if plano in TIPO_DE:
        return plano
    raise ValueError(TIPO_MALO)


def deporte_de_texto(texto: Any) -> str | None:
    """`carrera|bici|natacion|fuerza` of a word that names a sport («gimnasio», «gym», «nadar», «Ciclismo»…); None."""
    return _SINONIMOS.get(_plano(texto)) if isinstance(texto, str) else None


def deporte_de_previsto(previsto: Mapping[str, Any]) -> str | None:
    """The sport of a planned training by hand: its `deporte` (unit 171, part B) or the one of its Garmin `tipo`."""
    if previsto.get("deporte") in KCAL_POR_MINUTO:
        return str(previsto["deporte"])
    return _DEL_TIPO_GARMIN.get(str(previsto.get("tipo") or ""))


def _entrenos(store: Any, deporte: str, hoy: date) -> list[tuple[float, float | None]]:
    """(minutes, kcal or None) of the activities of that sport in the last 90 days, commutes left out."""
    if store is None:
        return []
    salida = []
    for a in store.activities_between(hoy - timedelta(days=DIAS_HISTORIAL), hoy):
        del_entreno = _deporte(a)
        if del_entreno is None or del_entreno[1] != deporte or _desplazamiento(a):
            continue
        minutos = float(a.get("duration_seconds") or 0) / 60
        if minutos > 0:
            kcal = a.get("calories")
            salida.append((minutos, float(kcal) if kcal is not None else None))
    return salida


def kcal_por_minuto(store: Any, deporte: str, hoy: date) -> tuple[float, bool]:
    """(the median kcal/min of that sport in 90 days, False); without any, (the one by default, True)."""
    ritmos = [kcal / minutos for minutos, kcal in _entrenos(store, deporte, hoy) if kcal]
    if not ritmos:
        return KCAL_POR_MINUTO[deporte], True
    return round(statistics.median(ritmos), 2), False


def minutos_tipicos(store: Any, deporte: str, hoy: date) -> int | None:
    """The median duration of that sport in 90 days, in whole minutes; None without any."""
    minutos = [m for m, _ in _entrenos(store, deporte, hoy)]
    return round(statistics.median(minutos)) if minutos else None


# «1h30», «1h 30'», «1 h 30 min», «90'», «90 min», «2h» at the start of a block (ronda 4)
_TIEMPO_DELANTE = re.compile(r"^\s*(?:(\d+)\s*h(?:oras?)?\s*(?:(\d+)\s*(?:'|′|min)?)?|(\d+)\s*(?:'|′|min\b))",
                             re.IGNORECASE)


def _minutos_que_encabezan(bloques: list[str]) -> int | None:
    """Ronda 4 (R4): a block with a zone or watts and no series («1h30 en Z2», «90' en Z2», «2h a 200 W») is not
    translated by the watch, but the time it starts with is its duration. The sum of all of them; None if any block
    does not start with a time (an unreadable block of series still goes to the title or the median)."""
    total = 0
    for bloque in bloques:
        m = _TIEMPO_DELANTE.match(bloque)
        if m is None:
            return None
        horas, mas, solo = m.groups()
        total += int(solo) if solo is not None else int(horas) * 60 + int(mas or 0)
    return total or None


def minutos_de_sesion(sesion: Mapping[str, Any], store: Any, hoy: date) -> int:
    """Its blocks as the watch reads them → the time each block starts with → its title → the median of its sport →
    60 (R4), between 1 and 600."""
    from . import reloj
    from .nombre_corto import minutos_del_titulo

    deporte = estado_sesiones.deporte_de_sesion(dict(sesion)) or "carrera"
    bloques = [str(b) for b in sesion.get("bloques") or []]
    segundos = reloj.duracion(bloques, deporte)
    minutos = round(segundos / 60) if segundos else _minutos_que_encabezan(bloques)
    minutos = minutos or minutos_del_titulo(str(sesion.get("titulo") or "")) or minutos_tipicos(store, deporte, hoy)
    return max(1, min(600, int(minutos or MINUTOS_SIN_NADA)))


def previsto_de(sesion: Mapping[str, Any], store: Any, hoy: date,
                ritmos: dict[str, tuple[float, bool]] | None = None) -> dict[str, Any] | None:
    """The planned training of a session: `{sesion_id, deporte, nombre, minutos, kcal, origen: "plan", estimado?}`;
    None for a rest day. `ritmos` keeps the kcal/min of each sport between calls (the store read once per sport)."""
    deporte = estado_sesiones.deporte_de_sesion(dict(sesion))
    if deporte is None:
        return None
    if ritmos is None:
        ritmos = {}
    if deporte not in ritmos:
        ritmos[deporte] = kcal_por_minuto(store, deporte, hoy)
    por_minuto, sin_historial = ritmos[deporte]
    minutos = minutos_de_sesion(sesion, store, hoy)
    previsto = {"sesion_id": sesion.get("id"), "deporte": deporte, "nombre": str(sesion.get("titulo") or ""),
                "minutos": minutos, "kcal": round(por_minuto * minutos, 1), "origen": "plan"}
    if sin_historial:
        previsto["estimado"] = SIN_HISTORIAL
    return previsto


def sesiones_del_dia(planes: Any, dia: date, hoy: date) -> list[dict[str, Any]]:
    """The sessions of the plan in course that day (with their blocks), only today or a day to come; [] without plan
    or without its tables."""
    if planes is None or dia < hoy:
        return []
    try:
        plan_id = planes.en_curso(hoy)
        return planes.sesiones_garmin(plan_id, dia, dia) if plan_id is not None else []
    except sqlite3.OperationalError:  # a base without the tables of the plan
        return []


def de_sesiones(planes: Any, store: Any, dia: date, hoy: date) -> list[dict[str, Any]]:
    """The planned trainings of the sessions of `dia` (R3: today or after; not rest days; today not the done ones)."""
    sesiones = sesiones_del_dia(planes, dia, hoy)
    if not sesiones:
        return []
    hechas: set[Any] = set()
    if dia == hoy:
        plan_id = planes.en_curso(hoy)
        estados = estado_sesiones.dias(planes, plan_id, store, hoy, hoy, hoy).get(hoy.isoformat(), {})
        hechas = {s["id"] for s in estados.get("sesiones", []) if s["estado"] in _HECHAS}
    ritmos: dict[str, tuple[float, bool]] = {}
    salida = []
    for sesion in sesiones:
        if sesion["id"] in hechas:
            continue
        previsto = previsto_de(sesion, store, hoy, ritmos)
        if previsto is not None:
            salida.append(previsto)
    return salida


def _vacio(dia: date) -> dict[str, Any]:
    """The shape of `ObjetivosDia.del_dia` for a day without a row (`creado` None: nothing was saved)."""
    return {"dia": dia.isoformat(), "tipo": None, "porcentaje": None, "niveles": None, "entreno": None, "pasos": None,
            "repartido": False, "creado": None, "previstos": [], "previsto": None}


def _sin_los_del_plan(campos: dict[str, Any]) -> dict[str, Any]:
    if isinstance(campos.get("previstos"), list):
        campos["previstos"] = [p for p in campos["previstos"]
                               if not (isinstance(p, Mapping) and p.get("origen") == "plan")]
    if isinstance(campos.get("previsto"), Mapping) and campos["previsto"].get("origen") == "plan":
        raise ValueError("ese entreno previsto sale de una sesión del plan: se cambia en Fitness › Plan")
    return campos


class ObjetivosConPlan(ObjetivosDia):
    """The objectives of each day with the planned trainings of the sessions of the plan added when read (R2, G-97).

    `planes` (None: no plan, as before), `store` (the `DataStore`, None: no Garmin) and `hoy` (the clock of the app)."""

    def __init__(self, db_path: Path | str, planes: Any, store: Any, hoy: Callable[[], date]) -> None:
        super().__init__(db_path)
        self._planes = planes
        self._store = store
        self._hoy = hoy

    @classmethod
    def en(cls, db_path: Path | str, store: Any, hoy: Callable[[], date]) -> ObjetivosConPlan:
        """Over `db_path`, with its plans only if the base has them (R11: the tables of the plan are not created)."""
        from . import Planes

        db_path = Path(db_path)
        planes = None
        if db_path.exists():
            with sqlite3.connect(db_path) as conn:
                hay = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'plan_sesion'"
                                   ).fetchone()
            planes = Planes(db_path) if hay else None
        return cls(db_path, planes, store, hoy)

    def sesion_del_deporte(self, dia: date, deporte: str | None) -> dict[str, Any] | None:
        """The first session of that sport that day (plan in course, today or after, not a rest day); None."""
        if deporte is None:
            return None
        hoy = self._hoy()
        return next((s for s in sesiones_del_dia(self._planes, dia, hoy)
                     if estado_sesiones.deporte_de_sesion(dict(s)) == deporte), None)

    def del_dia(self, dia: date) -> dict | None:
        datos = super().del_dia(dia)
        de_plan = de_sesiones(self._planes, self._store, dia, self._hoy())
        a_mano = list(datos["previstos"]) if datos else []
        ya = {deporte_de_previsto(p) for p in a_mano}
        de_plan = [p for p in de_plan if p["deporte"] not in ya]  # R-526: the one by hand counts
        if not de_plan:
            return datos
        datos = datos or _vacio(dia)
        datos["previstos"] = [*a_mano, *de_plan]
        datos["previsto"] = datos["previstos"][0]
        return datos

    def cambiar(self, dia: date, *, repartido: bool = False, **campos: Any) -> dict:
        return super().cambiar(dia, repartido=repartido, **_sin_los_del_plan(campos))

    def cambiar_varios(self, dias: list[date], **campos: Any) -> list[dict]:
        return super().cambiar_varios(dias, **_sin_los_del_plan(campos))


__all__ = ["DESCANSO", "KCAL_POR_MINUTO", "SIN_HISTORIAL", "TIPOS", "TIPO_DE", "TIPO_MALO", "ObjetivosConPlan",
           "de_sesiones", "deporte_de_previsto", "deporte_de_texto", "kcal_por_minuto", "minutos_de_sesion",
           "minutos_tipicos", "previsto_de", "sesiones_del_dia", "tipo_valido"]
