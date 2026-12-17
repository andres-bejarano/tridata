"""Unit 159 (REC-82 of `llevar-plan`, R-478, G-91, C-599, C-600): whether each session of the plan was done, day by day,
and what was done in Garmin out of the plan. Read only: nothing here writes, and nothing is saved («hecha» and «fuera
del plan» are computed when they are shown). Fitness › Plan (`web/plan.py`) and Hoy (unit 160) paint the same thing
from here, so the two screens cannot disagree.

- The sport of a session: the one saved (`plan_sesion.deporte`: carrera, bici, natacion, fuerza); else the one of the
  icon of its title, as Google Calendar reads it (`calendario.sincronizar._icono`). «Descanso» in its title, or the
  type `descanso` saved (unit 171, G-98): a rest day, without a state (`descanso`).
- The sport of an activity: running, bike, swimming or strength (`calendario.sincronizar._deporte`); a ride of less
  than 50 minutes is a commute (`_desplazamiento`): it neither makes a session done nor goes out of the plan. Bug 177
  (R-463, G-88): what Andrés said for that activity («Fue entrenamiento» / «Fue desplazamiento») wins over the rule.
  A bike in the plan that day does not make a commute training here (G-91, C-600).
- A day that is over: `no_hecha` if the athlete marked it (R-479), else `hecha` if that day has an activity of its sport
  and `no_hecha` if not. Today: `hecha` with an activity of its sport, else `hoy`. After today: `pendiente`.
- «Fuera del plan»: each activity of a day up to today without any session of its sport that day.
- Two sessions of the same sport with one activity: both `hecha` (G-91, literal; not paired one to one).

Unit 168 (S-146, G-94): a session done that, after it was put in the plan, was moved to another day or got another
title or blocks (`plan_sesion.cambiada`, set by `Planes.mover_sesion`, `cambiar_sesion`, `reescribir_sesion` and
`aplicar_garmin`) is `cambiada` where it would be `hecha`; not done, it is `no_hecha` as always. Without a plan
(`plan_id` None) there are no sessions: everything done up to today is out of the plan. With `con_actividad`, each
session carries `actividad` (`{id, deporte}` of the first activity of its sport that day by hour; None if not done),
for Hoy to take to its detail in Fitness (R-508); without it the shape is the one of unit 159.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from ..calendario.sincronizar import _DEPORTES, _deporte, _desplazamiento, _icono, _plano

HECHA, NO_HECHA, HOY, PENDIENTE, DESCANSO = "hecha", "no_hecha", "hoy", "pendiente", "descanso"
CAMBIADA = "cambiada"  # unit 168 (S-146): done, but moved or changed in the plan after it was put there
_DESCANSO = re.compile(r"\bdescanso\b")
_CLAVES = {clave for _, _, clave in _DEPORTES}
_DEL_ICONO = {icono: clave for _, icono, clave in _DEPORTES}
_NOMBRES = {"carrera": "Carrera", "bici": "Bici", "natacion": "Natación", "fuerza": "Fuerza"}


def deporte_de_sesion(sesion: dict[str, Any]) -> str | None:
    """`carrera|bici|natacion|fuerza` of a session (the saved one, else its title's); None for a rest day."""
    guardado = sesion.get("deporte")
    if guardado == DESCANSO:  # unit 171 (G-98): the type «descanso» chosen, whatever its title says
        return None
    if guardado in _CLAVES:
        return str(guardado)
    titulo = str(sesion.get("titulo") or "")
    if _DESCANSO.search(_plano(titulo)):
        return None
    return _DEL_ICONO.get(_icono(titulo), "carrera")


def _segundos(a: dict[str, Any]) -> int:
    return round(float(a.get("moving_duration_seconds") or a.get("duration_seconds") or 0))


def _hora(a: dict[str, Any]) -> str:
    return str(a.get("start_time_local") or a.get("start_time_gmt") or "~")


def dias(planes: Any, plan_id: int | None, store: Any, desde: date, hasta: date, hoy: date, *,
         con_actividad: bool = False) -> dict[str, dict[str, Any]]:
    """For each ISO day from `desde` to `hasta`: `{"sesiones": [{id, titulo, deporte, estado, marcada, nota}],
    "fuera_del_plan": [{actividad_id, deporte, nombre, segundos, distancia_m}]}` (R8). Without `store`, every past
    session not marked is `no_hecha` and nothing is out of the plan."""
    salida: dict[str, dict[str, Any]] = {}
    for i in range((hasta - desde).days + 1):
        salida[(desde + timedelta(days=i)).isoformat()] = {"sesiones": [], "fuera_del_plan": []}
    entrenos: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    fin = min(hasta, hoy)
    if store is not None and desde <= fin:
        from ..movimiento import DESPLAZAMIENTO, decisiones  # bug 177: Andrés' word (R-463) before the rule

        dichas = decisiones(getattr(store, "db_path", None))
        for a in store.activities_between(desde, fin):
            del_entreno = _deporte(a)
            dicha = dichas.get(str(a.get("activity_id")))
            commute = dicha["clase"] == DESPLAZAMIENTO if dicha is not None else _desplazamiento(a)
            if del_entreno is None or commute:
                continue
            entrenos.setdefault(str(a["activity_date"]), []).append((del_entreno[1], a))
    for lista in entrenos.values():  # unit 168: by hour, so the activity of a session is the first of its sport
        lista.sort(key=lambda x: _hora(x[1]))
    deportes_del_dia: dict[str, set[str]] = {}
    for s in planes.sesiones_entre(plan_id, desde, hasta) if plan_id is not None else []:
        dia = date.fromisoformat(s["fecha"])
        deporte = deporte_de_sesion(s)
        hechos = {clave for clave, _ in entrenos.get(s["fecha"], [])}
        marcada = bool(s.get("no_hecha")) and dia < hoy
        if deporte is None:
            estado = DESCANSO
            marcada = False
        else:
            deportes_del_dia.setdefault(s["fecha"], set()).add(deporte)
            hecha = CAMBIADA if s.get("cambiada") else HECHA  # unit 168 (S-146)
            if dia < hoy:
                estado = NO_HECHA if marcada or deporte not in hechos else hecha
            elif dia == hoy:
                estado = hecha if deporte in hechos else HOY
            else:
                estado = PENDIENTE
        fila = {"id": s["id"], "titulo": s["titulo"], "deporte": deporte, "estado": estado, "marcada": marcada,
                "nota": s.get("nota") if marcada else None}
        if con_actividad:  # unit 168 (R-508): the first activity of its sport that day, by hour
            a = next((a for clave, a in entrenos.get(s["fecha"], []) if clave == deporte), None) \
                if estado in (HECHA, CAMBIADA) else None
            fila["actividad"] = {"id": a.get("activity_id"), "deporte": deporte} if a is not None else None
        salida[s["fecha"]]["sesiones"].append(fila)
    for fecha, lista in entrenos.items():
        if fecha not in salida:
            continue
        for clave, a in lista:
            if clave in deportes_del_dia.get(fecha, set()):
                continue
            salida[fecha]["fuera_del_plan"].append({
                "actividad_id": a.get("activity_id"), "deporte": clave,
                "nombre": a.get("name") or _NOMBRES[clave], "segundos": _segundos(a),
                "distancia_m": a.get("distance_meters") or None})
    return salida


__all__ = ["CAMBIADA", "DESCANSO", "HECHA", "HOY", "NO_HECHA", "PENDIENTE", "deporte_de_sesion", "dias"]
