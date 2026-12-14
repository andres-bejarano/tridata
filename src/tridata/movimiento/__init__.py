"""The movement of the day (unit 157, REC-79 of `ver-dia-movil` and REC-80 of `ver-fitness`: R-460..R-469, G-88).

ONE rule in ONE place: whether an outdoor bike ride of Garmin was a training or a commute (going to the gym). A ride
outdoors (`cycling`, `road_biking`, `mountain_biking`, `gravel_cycling`) under 50 minutes (`UMBRAL_S`, Garmin's
`duration_seconds`) is a commute (`desplazamiento`): it adds to the movement of the day with the steps and counts as
training nowhere; from 50 minutes on it is training (`entreno`). Always training, whatever they last: the trainer and
the virtual rides (`indoor_cycling`, `virtual_ride`) and the bike leg of a triathlon (it carries
`parent_activity_id`). A short ride outdoors is training too, decided by the plan, on a day the plan in course has a
session of bike or a race (supposition approved by Andrés with the plans, question 1 of `ver-dia-movil`).

What Andrés says for one activity («Fue entrenamiento» / «Fue desplazamiento») wins over the rule and is kept in its
own table of the same SQLite (`clase_bici`), never in the payload of the activity: Garmin rewrites that one at every
sync, and his word stays (G-88). Only what he says is saved; what the rule gives is computed every time, never copied.
Reading never creates anything (`mode=ro`, the trap of the 082): only `ClasesBici`, which writes, creates its table.

`clasificar` gives `{activity_id: {clase, origen, decidido_en, corregible}}` for the bikes of a list (`origen`:
`regla`, `plan`, `andres` or `siempre`); `de_entreno` is the same list without the commutes (same order), what every
screen that counts training passes its activities through; `del_dia` is the block «movimiento» of Hoy built from the
breakdown of the expenditure (`nutricion/gasto.py`), so its kcal are those of the line «Movimiento del día» of
Nutrición › Día. The kcal of a commute are the ones Garmin gives for it: they only change box (from «entreno» to
«movimiento del día»), the total of the day never moves (S-130).
"""
from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any

UMBRAL_S = 50 * 60  # R-460 (plans v68, unit 161): under 50 minutes, a commute; from 50 on, a training. The same cut
# as `calendario.sincronizar.MINIMO_BICI_S` (056) and the past days of the plan (159); not imported from there because
# `plan/semanas.py` imports this module and `calendario.sincronizar` imports `plan` (a test keeps both equal)
AIRE_LIBRE = ("cycling", "road_biking", "mountain_biking", "gravel_cycling")  # of `sync.CYCLING_TYPES`
RODILLO = ("indoor_cycling", "virtual_ride")  # the rest of `sync.CYCLING_TYPES`: always training (R-464)
BICIS = AIRE_LIBRE + RODILLO
ENTRENO, DESPLAZAMIENTO = "entreno", "desplazamiento"
CLASES = (ENTRENO, DESPLAZAMIENTO)
REGLA, PLAN, ANDRES, SIEMPRE = "regla", "plan", "andres", "siempre"
TEXTO_ORIGEN = {REGLA: "por la regla de los 50 min", PLAN: "por el plan de ese día", ANDRES: "lo decidió Andrés",
                SIEMPRE: "siempre es entreno"}
CLASE_MAL = "Di si fue «entreno» o «desplazamiento»."
NO_CORREGIBLE = "Solo se puede cambiar una salida en bici al aire libre que no sea tramo de un triatlón."
NO_HA_LLEGADO = "aún no ha llegado"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS clase_bici (
    activity_id TEXT PRIMARY KEY,
    clase TEXT NOT NULL CHECK (clase IN ('entreno', 'desplazamiento')),
    decidido_en TEXT NOT NULL
);
"""


class ErrorClase(ValueError):
    """What Andrés asked cannot be saved; its text says why (400)."""


def _miles(n: float) -> str:
    return f"{round(n):,}".replace(",", ".")


def minutos(a: Mapping[str, Any]) -> int:
    return round(float(a.get("duration_seconds") or 0) / 60)


def es_bici(a: Mapping[str, Any]) -> bool:
    return a.get("activity_type") in BICIS


def corregible(a: Mapping[str, Any]) -> bool:
    """R-463: only a ride outdoors that is not a leg of a triathlon may be changed by Andrés."""
    return a.get("activity_type") in AIRE_LIBRE and not a.get("parent_activity_id")


class ClasesBici:
    """What Andrés said of each ride (`clase_bici`), over the same SQLite as the app. It creates its table."""

    def __init__(self, db_path: Path | str) -> None:
        self._db_path = Path(db_path)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def guardar(self, activity_id: str, clase: str, ahora: datetime) -> None:
        if clase not in CLASES:
            raise ErrorClase(CLASE_MAL)
        with self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO clase_bici (activity_id, clase, decidido_en) VALUES (?, ?, ?)",
                         (activity_id, clase, ahora.isoformat(timespec="seconds")))


def decisiones(db_path: Path | str | None) -> dict[str, dict[str, str]]:
    """Every word of Andrés, read WITHOUT creating anything (`mode=ro`); {} without the table or the base."""
    if db_path is None:
        return {}
    ruta = Path(db_path)
    if not ruta.is_file():
        return {}
    conn = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)
    try:
        hay = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'clase_bici'").fetchone()
        if not hay:
            return {}
        return {f[0]: {"clase": f[1], "decidido_en": f[2]}
                for f in conn.execute("SELECT activity_id, clase, decidido_en FROM clase_bici")}
    finally:
        conn.close()


def _hay_planes(db_path: Path) -> bool:
    if not db_path.is_file():
        return False
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        return conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'plan'").fetchone() is not None
    finally:
        conn.close()


class _PlanDelDia:
    """R2: whether the plan in course on a day has a session of bike or a race that day; one look per day."""

    def __init__(self, db_path: Path | None, planes: Any) -> None:
        self._db_path, self._planes = db_path, planes
        self._dias: dict[str, bool] = {}
        self._abierto = planes is not None

    def _repo(self) -> Any:
        if not self._abierto:
            self._abierto = True
            if self._db_path is not None and _hay_planes(self._db_path):
                from ..plan import Planes  # here: plan/semanas.py imports this module

                self._planes = Planes(self._db_path)
        return self._planes

    def es_de_bici(self, dia: str) -> bool:
        if dia not in self._dias:
            self._dias[dia] = self._mirar(dia)
        return self._dias[dia]

    def _mirar(self, dia: str) -> bool:
        from ..hoy import _deporte_sesion

        planes = self._repo()
        if planes is None:
            return False
        fecha = date.fromisoformat(dia)
        ident = planes.en_curso(fecha)
        if ident is None:
            return False
        if any(c.get("plan_id") == ident for c in planes.carreras_el_dia(dia)):
            return True
        return any(_deporte_sesion(s) == "bici" for s in planes.sesiones_garmin(ident, fecha, fecha))


def clasificar(store: Any, actividades: Iterable[Mapping[str, Any]], planes: Any = None) -> dict[str, dict[str, Any]]:
    """`{activity_id: {clase, origen, decidido_en, corregible}}` of the bikes of `actividades` (R1, R2, R-463, R-464);
    the rest of the sports have no class. One read of Andrés' words per call; the plan only for the short rides
    outdoors without a word of his, once per day. `store` gives the SQLite (`db_path`); None: only the rule."""
    bicis = [a for a in actividades if es_bici(a) and a.get("activity_id")]
    if not bicis:
        return {}
    db_path = Path(store.db_path) if store is not None and getattr(store, "db_path", None) else None
    dichas = decisiones(db_path)
    plan = _PlanDelDia(db_path, planes)
    resultado: dict[str, dict[str, Any]] = {}
    for a in bicis:
        ident = str(a["activity_id"])
        if not corregible(a):
            resultado[ident] = {"clase": ENTRENO, "origen": SIEMPRE, "decidido_en": None, "corregible": False}
            continue
        dicha = dichas.get(ident)
        if dicha is not None:
            resultado[ident] = {"clase": dicha["clase"], "origen": ANDRES, "decidido_en": dicha["decidido_en"],
                                "corregible": True}
        elif float(a.get("duration_seconds") or 0) >= UMBRAL_S:
            resultado[ident] = {"clase": ENTRENO, "origen": REGLA, "decidido_en": None, "corregible": True}
        elif a.get("activity_date") and plan.es_de_bici(str(a["activity_date"])[:10]):
            resultado[ident] = {"clase": ENTRENO, "origen": PLAN, "decidido_en": None, "corregible": True}
        else:
            resultado[ident] = {"clase": DESPLAZAMIENTO, "origen": REGLA, "decidido_en": None, "corregible": True}
    return resultado


def es_desplazamiento(clases: Mapping[str, Mapping[str, Any]], a: Mapping[str, Any]) -> bool:
    return (clases.get(str(a.get("activity_id"))) or {}).get("clase") == DESPLAZAMIENTO


def de_entreno(store: Any, actividades: Iterable[Mapping[str, Any]], clases: Mapping[str, Mapping[str, Any]] | None = None,
               planes: Any = None) -> list[Any]:
    """The activities that count as training: the same list without the commutes, in the same order (R-467, R-469)."""
    lista = list(actividades)
    clases = clasificar(store, lista, planes) if clases is None else clases
    return [a for a in lista if not es_desplazamiento(clases, a)]


def texto_bici(minutos_: float) -> str:
    return f"bici {round(minutos_)} min"


def del_dia(gasto: Mapping[str, Any] | None, pasos_garmin: Any) -> dict[str, Any]:
    """R-461 (R3): the block «Movimiento del día» of Hoy from the breakdown of the expenditure of that day (`desglose`
    of `gasto.estimar_gasto`): Garmin's steps (None, `estado` «no_ha_llegado», never a 0, G-47), each commute with its
    minutes and kcal, and the kcal of all of it (`kcal`, the same as the line of Nutrición › Día, R4). `texto`:
    «7.900 pasos + bici 25 min»."""
    d = (gasto or {}).get("desglose") if gasto and "desglose" in gasto else gasto
    d = d or {}
    desplazamientos = [dict(x) for x in d.get("desplazamientos") or []]
    pasos = pasos_garmin if pasos_garmin is not None else None
    partes = [f"{_miles(pasos)} pasos" if pasos is not None else f"pasos: {NO_HA_LLEGADO}"]
    partes += [texto_bici(x.get("minutos") or 0) for x in desplazamientos]
    kcal = d.get("movimiento_kcal")
    if kcal is None and d.get("pasos_kcal") is not None:
        kcal = round(float(d["pasos_kcal"]) + sum(float(x.get("kcal") or 0) for x in desplazamientos), 1)
    return {"pasos": pasos, "estado_pasos": "ok" if pasos is not None else "no_ha_llegado",
            "pasos_kcal": d.get("pasos_kcal"), "desplazamientos": desplazamientos,
            "desplazamientos_kcal": d.get("desplazamientos_kcal") or 0.0, "kcal": kcal, "texto": " + ".join(partes)}


def cambiar(store: Any, activity_id: str, clase: Any, ahora: datetime) -> dict[str, Any]:
    """R5 (R-463): Andrés' word for one ride — `{actividad_id, clase, origen, decidido_en, corregible}` after it.
    `ErrorClase` for a class that is not one; `KeyError` if it is not a ride he may change (nothing is saved)."""
    if not isinstance(clase, str) or clase not in CLASES:
        raise ErrorClase(CLASE_MAL)
    actividad = store.get_activity(activity_id) if store is not None else None
    if actividad is None or not corregible(actividad):
        raise KeyError(activity_id)
    ClasesBici(store.db_path).guardar(str(activity_id), clase, ahora)
    return {"actividad_id": str(activity_id), **clasificar(store, [actividad])[str(activity_id)]}


__all__ = ["AIRE_LIBRE", "ANDRES", "BICIS", "CLASES", "CLASE_MAL", "DESPLAZAMIENTO", "ENTRENO", "NO_CORREGIBLE", "PLAN",
           "REGLA", "RODILLO", "SIEMPRE", "TEXTO_ORIGEN", "UMBRAL_S", "ClasesBici", "ErrorClase", "cambiar",
           "clasificar", "corregible", "de_entreno", "decisiones", "del_dia", "es_bici", "es_desplazamiento",
           "minutos", "texto_bici"]
