"""Expenditure of the day with what Garmin already has and the planned training (unit 008, R-13..R-15).

Pure functions over the rows `DataStore` keeps (daily stats and activities of the day):

    gasto = basal + kcal/step × steps of the day + kcal of today's activities + planned training

Steps of the day = the larger of the steps already done without running (Garmin steps − running
steps estimated as minutes × cadence) and the steps of the day (planned by unit 007 or the default
of the settings: 10,000 in total, the missing ones are assumed, C-13). If Garmin's step counter is
lower than what the running alone estimates (the «⚠ incompleto» rule of the exporter), those steps
are not used and it is said. Garmin's own total kcal of the day is never used here (that is the
close of the day, unit 007 of the roadmap).

Unit 047: the planned training may be several (a list); every one adds. The breakdown keeps `previsto` (the
first or None) and `previsto_kcal` (the sum) as before, and adds `previstos` (the list).

Unit 157 (R-462, S-130): with `clases` (`movimiento.clasificar` of the activities of the day) each activity done
carries its `clase` (None when it is not a bike) and the breakdown says where the expenditure comes from: basal +
movement of the day (`movimiento_kcal` = `pasos_kcal` + the commutes by bike, `desplazamientos`) + training
(`entreno_kcal`). The kcal of a commute are the ones Garmin gives for it: they only change box, so the total,
`entreno_hecho` and `entreno_hecho_kcal` (what `margen.py` and `gasto_hecho` read) do not change.

Bug 181: Garmin's kcal of an activity are GROSS, they carry the basal of its minutes, already in the basal of the day.
Each training done, commute and planned training adds its kcal minus the basal of its minutes (basal of the day ×
minutes / 1,440, never below 0): each one says `kcal_garmin`, `basal_kcal` and `kcal` (what it adds). The steps given
during a strength training are taken out of the steps of the day as the running ones are (`pasos_fuerza`: 15 per
minute of strength; the app keeps no Garmin step slots). A planned training stops adding once a training of its
sport is done that day, and on a day already over (`terminado`) a planned training adds nothing: both go to
`previstos_sin_sumar` with their `motivo` («hecho», «dia_terminado»). `calibrar` (cierre.py) uses the same helpers.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from typing import Any

from ..exporters import MarkdownExporter
from .margen import ConfigGasto

MINUTOS_PREVISTO = (1, 600)
PASOS_POR_MINUTO_FUERZA = 15  # bug 181 (R2): steps per minute of strength, without Garmin's step slots
MINUTOS_DIA = 1440


def _numero_es(n: float) -> str:
    return f"{n:,.0f}".replace(",", ".") if float(n).is_integer() else f"{n:g}".replace(".", ",")


def _minutos(actividad: Mapping[str, Any]) -> float:
    return round(float(actividad.get("duration_seconds") or 0) / 60, 1)


def kcal_previstas(actividad: Mapping[str, Any], minutos: Any) -> float:
    """Kcal of `minutos` of a training like `actividad`, scaled by duration (R-15, C-15)."""
    if minutos is None or isinstance(minutos, bool):
        raise ValueError("faltan los minutos del entreno previsto")
    try:
        n = float(minutos)
    except (TypeError, ValueError):
        raise ValueError(f"los minutos del entreno previsto {minutos!r} no son un número") from None
    if not math.isfinite(n) or not MINUTOS_PREVISTO[0] <= n <= MINUTOS_PREVISTO[1]:
        raise ValueError(f"los minutos del entreno previsto tienen que estar entre {MINUTOS_PREVISTO[0]} "
                         f"y {MINUTOS_PREVISTO[1]}")
    duracion = float(actividad.get("duration_seconds") or 0) / 60
    if duracion <= 0:
        raise ValueError("esa actividad no tiene duración en Garmin: no se puede escalar")
    return round(float(actividad.get("calories") or 0) * n / duracion, 1)


def basal_de_minutos(basal_dia: float, minutos: float) -> float:
    """Bug 181 (R1): the basal of `minutos` of a day whose basal is `basal_dia`, to 0.1 kcal."""
    return round(float(basal_dia) * float(minutos or 0) / MINUTOS_DIA, 1)


def kcal_netas(kcal: float, minutos: float, basal_dia: float) -> float:
    """Bug 181 (R1): the kcal of a training minus the basal of its minutes, never below 0."""
    return round(max(0.0, float(kcal or 0) - basal_de_minutos(basal_dia, minutos)), 1)


def deporte_de_actividad(actividad: Mapping[str, Any]) -> str | None:
    """carrera, bici, natacion or fuerza for a Garmin activity (as the planned trainings are matched), or None."""
    from ..plan.previsto_sesion import deporte_de_previsto  # here: the plan reads the objectives of `nutricion`

    return deporte_de_previsto({"tipo": actividad.get("activity_type")})


def pasos_de_fuerza(actividades: Iterable[Mapping[str, Any]]) -> int:
    """Bug 181 (R2): the steps given during the strength trainings of the day (15 per minute)."""
    return round(sum(float(a.get("duration_seconds") or 0) / 60 * PASOS_POR_MINUTO_FUERZA
                     for a in actividades if deporte_de_actividad(a) == "fuerza"))


def para_calibrar(actividades: Iterable[Mapping[str, Any]], basal_dia: float) -> tuple[float, int]:
    """Bug 181 (R3): net kcal of the activities of a day and steps of strength, as `estimar_gasto` counts them."""
    lista = [dict(a) for a in actividades]
    netas = sum(kcal_netas(a.get("calories") or 0, float(a.get("duration_seconds") or 0) / 60, basal_dia)
                for a in lista)
    return round(netas, 1), pasos_de_fuerza(lista)


def _previstos(previsto: Mapping[str, Any] | Iterable[Mapping[str, Any]] | None) -> list[dict]:
    """The planned trainings as a list: one object (as before unit 047), a list, or None."""
    if not previsto:
        return []
    if isinstance(previsto, Mapping):
        return [dict(previsto)]
    return [dict(p) for p in previsto]


def nombres_juntos(nombres: list[str]) -> str:
    """«Natación», «Natación y Bici», «Natación, Bici y Carrera»."""
    return nombres[0] if len(nombres) == 1 else f"{', '.join(nombres[:-1])} y {nombres[-1]}"


def estimar_gasto(
    config: ConfigGasto, stats: Mapping[str, Any] | None, actividades: Iterable[Mapping[str, Any]],
    previsto: Mapping[str, Any] | Iterable[Mapping[str, Any]] | None = None, *, cuando: str = "de hoy",
    clases: Mapping[str, Mapping[str, Any]] | None = None, terminado: bool = False,
) -> dict:
    """Expenditure of the day with its breakdown and warnings.

    `config` is the `ConfigGasto` of the day (basal of `basal_del_dia`, planned or default steps,
    kcal per step in force). `stats` and `actividades` are the `DataStore` payloads of that day.
    `previsto` is the planned training saved in `objetivo_dia` (with its scaled `kcal`): one, a list (unit 047)
    or None. `terminado` (bug 181, R4): the day is already over, so a planned training not done adds nothing.
    """
    lista: list[dict] = [dict(a) for a in actividades]
    avisos: list[str] = []
    agregados = MarkdownExporter._daily_activity_aggregates(lista)
    carrera = round(sum(a["running_steps_est"] for a in agregados.values()))
    pasos_garmin = stats.get("steps") if stats else None
    fuerza = pasos_de_fuerza(lista)

    pasos_hechos: int | None = None
    if pasos_garmin is not None and carrera > pasos_garmin:
        avisos.append(f"Los pasos de Garmin {cuando} están incompletos ({_numero_es(pasos_garmin)}, pero la carrera "
                      f"sola estima ~{_numero_es(carrera)}): cuento los {_numero_es(config.pasos)} del día.")
    elif pasos_garmin is not None:
        pasos_hechos = max(0, int(pasos_garmin) - carrera - fuerza)
    pasos = max(pasos_hechos or 0, config.pasos)
    supuestos = pasos - (pasos_hechos or 0)

    hechos: list[dict[str, Any]] = []
    for a in lista:
        sin_kcal = a.get("calories") is None
        nombre = a.get("name") or a.get("activity_type") or "actividad"
        if sin_kcal:
            avisos.append(f"«{nombre}» no trae kcal en Garmin: suma 0.")
        clase = (clases or {}).get(str(a.get("activity_id"))) or {}
        bruto = 0.0 if sin_kcal else round(float(a["calories"]), 1)
        minutos = _minutos(a)
        hechos.append({"actividad_id": a.get("activity_id"), "nombre": nombre, "tipo": a.get("activity_type"),
                       "minutos": minutos, "kcal_garmin": bruto,
                       "basal_kcal": basal_de_minutos(config.basal_kcal, minutos),
                       "kcal": kcal_netas(bruto, minutos, config.basal_kcal),
                       "sin_kcal": sin_kcal, "clase": clase.get("clase"), "origen": clase.get("origen")})
    hecho_kcal = round(sum(float(h["kcal"]) for h in hechos), 1)
    desplazamientos = [{"actividad_id": h["actividad_id"], "nombre": h["nombre"], "minutos": round(h["minutos"]),
                        "kcal": h["kcal"], "kcal_garmin": h["kcal_garmin"], "basal_kcal": h["basal_kcal"],
                        "origen": h["origen"]} for h in hechos if h["clase"] == "desplazamiento"]
    desplazamientos_kcal = round(sum(float(x["kcal"]) for x in desplazamientos), 1)
    hechos_deportes = {deporte_de_actividad(a) for a, h in zip(lista, hechos, strict=True) if h["clase"] != "desplazamiento"}
    previstos: list[dict] = []
    sin_sumar: list[dict] = []
    from ..plan.previsto_sesion import deporte_de_previsto  # here: the plan reads the objectives of `nutricion`

    for p in _previstos(previsto):
        deporte = deporte_de_previsto(p)
        motivo = ("hecho" if deporte is not None and deporte in hechos_deportes
                  else "dia_terminado" if terminado else None)
        if motivo is not None:
            sin_sumar.append({**p, "motivo": motivo})
            continue
        bruto = round(float(p["kcal"]), 1)
        minutos = float(p.get("minutos") or 0)
        previstos.append({**p, "kcal_garmin": bruto, "basal_kcal": basal_de_minutos(config.basal_kcal, minutos),
                          "kcal": kcal_netas(bruto, minutos, config.basal_kcal)})
    previsto_kcal = round(sum(float(p["kcal"]) for p in previstos), 1)
    pasos_kcal = round(pasos * config.kcal_por_paso, 1)

    hay_datos = stats is not None or bool(lista)
    if not hay_datos:
        texto = f"Sin datos de Garmin {cuando}: cuento {_numero_es(config.pasos)} pasos y ningún entreno hecho."
        texto = texto[0].lower() + texto[1:]
    else:
        partes = [f"{_numero_es(pasos_garmin)} pasos" if pasos_garmin is not None else "sin pasos"]
        if hechos:
            partes.append(", ".join(f"{h['nombre']} {_numero_es(float(h['kcal']))} kcal" for h in hechos))
        else:
            partes.append("ningún entreno")
        texto = f"Garmin {cuando}: {' y '.join(partes)}."
    return {
        "kcal": round(config.basal_kcal + pasos_kcal + hecho_kcal + previsto_kcal, 1),
        "pasos": pasos,
        "desglose": {
            "basal_kcal": config.basal_kcal,
            "pasos_garmin": pasos_garmin,
            "pasos_carrera_estimados": carrera,
            "pasos_fuerza": fuerza,  # bug 181 (R2)
            "pasos_hechos": pasos_hechos,
            "pasos_supuestos": supuestos,
            "pasos_del_dia": config.pasos,
            "kcal_por_paso": config.kcal_por_paso,
            "pasos_kcal": pasos_kcal,
            "entreno_hecho": hechos,
            "entreno_hecho_kcal": hecho_kcal,
            "desplazamientos": desplazamientos,  # unit 157 (R-462)
            "desplazamientos_kcal": desplazamientos_kcal,
            "movimiento_kcal": round(pasos_kcal + desplazamientos_kcal, 1),
            "entreno_kcal": round(hecho_kcal - desplazamientos_kcal, 1),
            "previsto": previstos[0] if previstos else None,
            "previstos": previstos,
            "previsto_kcal": previsto_kcal,
            "previstos_sin_sumar": sin_sumar,  # bug 181 (R4)
        },
        "avisos": avisos,
        "garmin": {"hay_datos": hay_datos, "texto": texto},
    }


def gasto_hecho(estimado: Mapping[str, Any], *, cuando: str = "de hoy") -> dict:
    """Unit 017 (R-23, asked on 2026-10-22): what is spent with what is already DONE, from the breakdown alone.

    basal + steps done × kcal/step + kcal of the activities Garmin already has: no assumed steps and no
    planned training. It reads nothing and adds no steps of its own, so it is never above `estimado["kcal"]`.
    The basal counts the whole day (it is not split by hours). With Garmin's steps incomplete (the «⚠
    incompleto» rule above) or without Garmin data it counts no steps and says so in `aviso`.
    """
    d = estimado["desglose"]
    pasos = d["pasos_hechos"]
    aviso = None
    if not estimado.get("garmin", {}).get("hay_datos", True):
        aviso = f"sin datos de Garmin {cuando}: lo hecho es solo el basal"
    elif d["pasos_garmin"] is not None and pasos is None:
        aviso = f"los pasos de Garmin {cuando} están incompletos: lo hecho no cuenta pasos"
    elif d["pasos_garmin"] is None:
        aviso = f"Garmin aún no trae los pasos {cuando}: lo hecho no cuenta pasos"
    kcal = d["basal_kcal"] + (pasos or 0) * d["kcal_por_paso"] + d["entreno_hecho_kcal"]
    previstos = d.get("previstos") or ([d["previsto"]] if d.get("previsto") else [])
    nombres = [p.get("nombre") or "entreno" for p in previstos]
    return {"kcal": round(min(kcal, estimado["kcal"]), 1), "pasos_hechos": pasos, "pasos_del_dia": d["pasos_del_dia"],
            "entreno_hecho_kcal": d["entreno_hecho_kcal"], "previsto_kcal": d["previsto_kcal"],
            "previsto_nombre": (previstos[0].get("nombre") if len(previstos) == 1 else nombres_juntos(nombres))
            if previstos else None, "aviso": aviso}
