"""Unit 165 (R-475, the part «en el contexto que lee el equipo» · R-473, S-132): what was done in the gym, in the context.

`para_el_contexto` gives the three keys of strength of `get_contexto`, only the ones with something in them:
`fuerza` (the records of today and the 13 days before, the newest first, each linked to its session of Garmin as
`get_fuerza` links it), `fuerza_sin_apuntar` (the sessions of strength of Garmin of today and the 6 days before without
a record) and `ejercicios_de_fuerza` (the names already used). It follows the very logic of
`conversaciones/fuerza_pc.py::fuerza_desde_pc` (without arguments) with the functions of `fuerza.py`, so the two never
say different things. Read only: without the tables of strength nothing is created (`mode=ro`, trap of the 082).
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

from ..fuerza import (DIAS, DIAS_REGISTROS, DIAS_SIN_APUNTAR, SIN_GARMIN, leer_sin_crear, ligada_al_leer, por_dia, quien,
                      sesiones_de_fuerza, texto_fila)


def _dia(fecha: str) -> str:
    return DIAS[date.fromisoformat(fecha).weekday()]


def _minutos(sesion: dict[str, Any]) -> int:
    return round(float(sesion.get("duration_seconds") or 0) / 60)


def _nombre(sesion: dict[str, Any]) -> str:
    return str(sesion.get("name") or "Fuerza")


def para_el_contexto(db_path: Path | str, store: Any, hoy: date) -> dict[str, Any]:
    """`{fuerza, fuerza_sin_apuntar, ejercicios_de_fuerza}`, each only when it has something."""
    inicio = hoy - timedelta(days=DIAS_REGISTROS - 1)
    desde_7 = hoy - timedelta(days=DIAS_SIN_APUNTAR - 1)
    leido = leer_sin_crear(db_path, hoy)
    registros = leido["registros"] if leido else []
    sesiones = por_dia(sesiones_de_fuerza(store, min(inicio, desde_7), hoy))
    ligadas_por_dia: dict[str, set[str]] = {}
    for r in registros:
        if r["activity_id"]:
            ligadas_por_dia.setdefault(r["dia"], set()).add(str(r["activity_id"]))
    fuerza: list[dict[str, Any]] = []
    con_registro: set[str] = set()
    for r in registros:
        del_dia = sesiones.get(r["dia"], [])
        ident, aviso = ligada_al_leer(r, del_dia, ligadas_por_dia.get(r["dia"], set()))
        if ident:
            con_registro.add(ident)
        sesion = next((s for s in del_dia if str(s["activity_id"]) == ident), None)
        if aviso:
            donde: str | None = aviso
        elif sesion is not None:
            donde = f"«{_nombre(sesion)}» ({_minutos(sesion)} min)"
        else:
            donde = None if ident else SIN_GARMIN  # an id that is not a session of strength now: only its id
        fila: dict[str, Any] = {"fecha": r["dia"], "dia": _dia(r["dia"])}
        if donde:
            fila["sesion"] = donde
        if ident:
            fila["id"] = ident
        fila["apuntado_por"] = quien(r)
        fila["ejercicios"] = [texto_fila(e) for e in r["ejercicios"]]
        fuerza.append(fila)
    sin_apuntar = [{"fecha": str(s["activity_date"]), "dia": _dia(str(s["activity_date"])), "id": str(s["activity_id"]),
                    "nombre": _nombre(s), "minutos": _minutos(s)}
                   for dia, lista in sorted(sesiones.items()) if desde_7.isoformat() <= dia <= hoy.isoformat()
                   for s in lista if str(s["activity_id"]) not in con_registro]
    salida: dict[str, Any] = {}
    if fuerza:
        salida["fuerza"] = fuerza
    if sin_apuntar:
        salida["fuerza_sin_apuntar"] = sin_apuntar
    if leido and leido["nombres"]:
        salida["ejercicios_de_fuerza"] = list(leido["nombres"])
    return salida


__all__ = ["para_el_contexto"]
