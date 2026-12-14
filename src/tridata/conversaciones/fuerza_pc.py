"""Unit 158a (REC-81 of `apuntar-fuerza`: R-473..R-477, G-89, G-90): what was done in the gym, by the team of the PC.

`preparar_fuerza_desde_pc` says, writing NOTHING (not even the tables), the rows that would be saved for a session of
strength, which session of Garmin they go to, what there was and the names unified, with its fingerprint;
`apuntar_fuerza_desde_pc` saves them only with that fingerprint (the athlete's «sí», G-89) and leaves the message of
the `papel` in «Desde el PC»; `fuerza_desde_pc` is `get_fuerza`: what is written down (14 days, or between dates),
the sessions of strength of Garmin of the last 7 days without a record, the names used, or the last times of one
exercise. It lives apart from `desde_pc.py` (too big and shared) and imports from it without touching it.
"""
from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from ..fuerza import (DIAS_REGISTROS, DIAS_SIN_APUNTAR, EQUIPO, SIN_GARMIN, ErrorFuerza, Fuerza, de_la_sesion, dia_de,
                      del_dia_sin_crear, fecha_con_dia, leer_sin_crear, ligada_al_leer, nombre_canonico,
                      nombres_sin_crear, por_dia, quien, resolver_sesion, sesiones_de_fuerza, texto_fila,
                      texto_series, texto_sesion, ultimas_sin_crear, validar)
from .desde_pc import CAMBIO_VISTO, NADA, PAPELES_PC, Equipo, _apuntar, _huella_de, papel_no_valido

log = logging.getLogger(__name__)

PREGUNTA_FUERZA = ("Enséñaselo a Andrés tal cual y pregúntale; solo con su «sí», llama a apuntar_fuerza con lo mismo "
                   "que diste a preparar_fuerza (dia, ejercicios y, si la diste, actividad) y esta huella.")
NADA_APUNTADO = "No hay nada de fuerza apuntado."


def _db(equipo: Equipo) -> Path:
    return Path(equipo.asistente.registro.db_path)


def _sesiones(equipo: Equipo, desde: date, hasta: date) -> list[dict[str, Any]]:
    return sesiones_de_fuerza(equipo.asistente.store, desde, hasta)


def _lineas(ejercicios: list[dict[str, Any]]) -> str:
    return "\n".join(f"- {texto_fila(e)}" for e in ejercicios)


def _unificados(filas: list[dict[str, Any]], usados: list[str]) -> tuple[list[dict[str, Any]], list[str]]:
    """G-90: each row with the name already used (as `Fuerza.guardar` will save it) and what was unified."""
    usados = list(usados)
    hechas, avisos = [], []
    for e in filas:
        nombre = nombre_canonico(e["nombre"], usados)
        if nombre != e["nombre"]:
            avisos.append(f"«{e['nombre']}» se guarda como «{nombre}», el nombre que ya usa.")
        if nombre not in usados:
            usados.append(nombre)
        hechas.append({**e, "nombre": nombre})
    return hechas, avisos


def _propuesta(equipo: Equipo, dia: Any, ejercicios: Any,
               actividad: Any) -> tuple[str, str, Callable[[str], str]] | str:
    """(what would be saved in words, its fingerprint, what saves it), or why not. Reads only (`mode=ro`)."""
    hoy = equipo.asistente.hoy()
    try:
        el_dia = dia_de(dia, hoy)
        filas = validar(ejercicios)
        activity_id = resolver_sesion(el_dia, actividad, _sesiones(equipo, el_dia, el_dia))
    except ErrorFuerza as exc:
        return f"No se puede: {exc} {NADA}"
    db = _db(equipo)
    antes = de_la_sesion(del_dia_sin_crear(db, el_dia), activity_id)
    if not filas and not antes:
        return f"No hay nada apuntado de esa sesión de fuerza del {fecha_con_dia(el_dia)} que quitar. {NADA}"
    filas, avisos = _unificados(filas, nombres_sin_crear(db))
    sesion = next((s for s in _sesiones(equipo, el_dia, el_dia) if str(s["activity_id"]) == activity_id), None)
    partes = [f"Sesión de fuerza del {fecha_con_dia(el_dia)} · {texto_sesion(sesion)}"]
    if antes:
        partes.append(f"Ya había (apuntado por {quien(antes)}):\n{_lineas(antes['ejercicios'])}")
        partes.append(f"Quedaría:\n{_lineas(filas)}" if filas else "Se quitaría todo lo apuntado de esa sesión.")
    else:
        partes.append(f"Se apuntaría:\n{_lineas(filas)}")
    partes.extend(avisos)
    vista = "\n".join(partes)
    huella = _huella_de(accion="fuerza", dia=el_dia.isoformat(), sesion=activity_id, filas=filas,
                        antes=None if not antes else [antes["id"], antes["activity_id"], antes["cambiado"],
                                                      antes["ejercicios"]])

    def hacer(papel: str) -> str:
        guardado = Fuerza(db).guardar(el_dia, activity_id, filas, equipo.ahora(), origen=EQUIPO, papel=papel)
        donde = f"la sesión de fuerza del {fecha_con_dia(el_dia)} ({texto_sesion(sesion)})"
        if guardado is None:
            return f"Hecho: quitado lo apuntado de {donde}."
        return f"Hecho: apuntado en {donde}:\n{_lineas(guardado['ejercicios'])}"

    return vista, huella, hacer


def preparar_fuerza_desde_pc(equipo: Equipo, dia: Any, ejercicios: Any, actividad: Any = None) -> str:
    """R-473 (C-594): what `apuntar_fuerza_desde_pc` would save and its fingerprint. Writes nothing."""
    hecho = _propuesta(equipo, dia, ejercicios, actividad)
    if isinstance(hecho, str):
        return hecho
    vista, huella, _ = hecho
    return f"Esto es lo que se guardaría (aún no está guardado):\n{vista}\n{PREGUNTA_FUERZA}\nHuella: {huella}"


def apuntar_fuerza_desde_pc(equipo: Equipo, papel: str, dia: Any, ejercicios: Any, huella: Any, texto: str = "",
                            actividad: Any = None) -> str:
    """R-473 (G-89): what was shown, only if it is still that (`huella`); then the message of R-196. Else nothing."""
    if papel not in PAPELES_PC:
        return papel_no_valido(papel)
    hecho = _propuesta(equipo, dia, ejercicios, actividad)
    if isinstance(hecho, str):
        return hecho
    vista, la_huella, hacer = hecho
    if la_huella != str(huella or "").strip():
        return f"{CAMBIO_VISTO} {NADA} Lo que se guardaría ahora:\n{vista}\n{PREGUNTA_FUERZA}\nHuella: {la_huella}"
    try:
        hecho_texto = hacer(papel)
    except (ErrorFuerza, sqlite3.Error) as exc:
        log.warning("strength from the PC not saved (%s)", type(exc).__name__)
        return f"No se ha guardado. {NADA}"
    log.info("strength saved from the PC")
    _apuntar(equipo, papel, texto, hecho_texto)
    return hecho_texto


# -- get_fuerza ----------------------------------------------------------------------------------------------------------

def _fecha(valor: Any, nombre: str) -> date | str:
    try:
        if not isinstance(valor, str):
            raise ValueError(valor)
        return date.fromisoformat(valor.strip())
    except ValueError:
        return f"«{nombre}» no se entiende ({valor!r}): escribe la fecha AAAA-MM-DD, por ejemplo 2026-12-01."


def _progresion(equipo: Equipo, ejercicio: str) -> str:
    """R-476 (C-597): the last times of an exercise, newest first, up to 10."""
    veces = ultimas_sin_crear(_db(equipo), ejercicio)
    if not veces:
        return f"No hay ninguna vez apuntada de «{ejercicio.strip()}»."
    lineas = [f"Últimas veces de «{veces[0]['nombre']}» (la más reciente primero, hasta 10):"]
    for v in veces:
        nota = f" — {v['nota']}" if v.get("nota") else ""
        lineas.append(f"- {fecha_con_dia(v['dia'])}: {texto_series(v)}{nota}")
    return "\n".join(lineas)


def fuerza_desde_pc(equipo: Equipo, ejercicio: Any = None, desde: Any = None, hasta: Any = None) -> str:
    """R-475 (the part the team reads) and R-476: read only, creates nothing."""
    if ejercicio not in (None, "") and str(ejercicio).strip():
        return _progresion(equipo, str(ejercicio))
    hoy = equipo.asistente.hoy()
    por_fechas = desde not in (None, "") or hasta not in (None, "")
    fin = _fecha(hasta, "hasta") if hasta not in (None, "") else hoy
    if isinstance(fin, str):
        return fin
    inicio = _fecha(desde, "desde") if desde not in (None, "") else fin - timedelta(days=DIAS_REGISTROS - 1)
    if isinstance(inicio, str):
        return inicio
    if inicio > fin:
        return "«desde» va después de «hasta»: dales la vuelta."
    leido = leer_sin_crear(_db(equipo), hoy, inicio, fin)
    registros = leido["registros"] if leido else []
    sesiones = por_dia(_sesiones(equipo, min(inicio, hoy - timedelta(days=DIAS_SIN_APUNTAR - 1)), max(fin, hoy)))
    ligadas_por_dia: dict[str, set[str]] = {}
    for r in registros:
        if r["activity_id"]:
            ligadas_por_dia.setdefault(r["dia"], set()).add(str(r["activity_id"]))
    lineas: list[str] = []
    con_registro: set[str] = set()
    if not registros:
        lineas.append(NADA_APUNTADO if leido is None else
                      f"No hay nada de fuerza apuntado del {fecha_con_dia(inicio)} al {fecha_con_dia(fin)}.")
    else:
        lineas.append(f"Fuerza apuntada del {fecha_con_dia(inicio)} al {fecha_con_dia(fin)} (la más reciente primero):")
        for r in registros:
            del_dia = sesiones.get(r["dia"], [])
            ident, aviso = ligada_al_leer(r, del_dia, ligadas_por_dia.get(r["dia"], set()))
            if ident:
                con_registro.add(ident)
            sesion = next((s for s in del_dia if str(s["activity_id"]) == ident), None)
            donde = aviso or (texto_sesion(sesion) if sesion else
                              (f"actividad {ident}" if ident else SIN_GARMIN))
            lineas.append(f"- {fecha_con_dia(r['dia'])} · {donde} · apuntado por {quien(r)}:")
            lineas.extend(f"  - {texto_fila(e)}" for e in r["ejercicios"])
    if not por_fechas:
        desde_7 = hoy - timedelta(days=DIAS_SIN_APUNTAR - 1)
        faltan = [s for dia, lista in sorted(sesiones.items()) if desde_7.isoformat() <= dia <= hoy.isoformat()
                  for s in lista if str(s["activity_id"]) not in con_registro]
        if faltan:
            lineas.append("Sesiones de fuerza de Garmin sin apuntar (últimos 7 días; pregunta a Andrés qué hizo):")
            lineas.extend(f"- {fecha_con_dia(str(s['activity_date']))} · {texto_sesion(s)}" for s in faltan)
        else:
            lineas.append("Ninguna sesión de fuerza de Garmin sin apuntar en los últimos 7 días.")
        if leido and leido["nombres"]:
            lineas.append("Ejercicios ya usados (escríbelos así): " + ", ".join(leido["nombres"]) + ".")
    return "\n".join(lineas)


__all__ = ["NADA_APUNTADO", "apuntar_fuerza_desde_pc", "fuerza_desde_pc", "preparar_fuerza_desde_pc"]
