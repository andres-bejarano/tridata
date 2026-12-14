"""Unit 160 (REC-84 of `ver-dia-movil`, R-489..R-493, G-92): «Semana del plan» of Hoy. Read only.

Monday to Sunday of today, each session of the plan in course with its short name (`plan.nombre_corto`, G-92; its
minutes, the estimate of its blocks with `web/plan.py::lectura`, the same as «Entreno de hoy · previsto») and, on the
days already over, the state of `plan.estado_sesiones.dias` (G-91 of unit 159, the very same function that feeds
Fitness › Plan: nothing is recomputed here). The day of a race of the plan says «Race». None without a plan in course,
or when this week has nothing of it (no session nor race), so Hoy never shows an empty card.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from ..plan import estado_sesiones
from ..plan.nombre_corto import nombre_corto
from .plan import lectura

LETRAS = "LMXJVSD"
_MARCAS: dict[str | None, str] = {estado_sesiones.HECHA: "hecha", estado_sesiones.NO_HECHA: "no_hecha"}


def semana_del_plan(planes: Any, store: Any, hoy: date) -> dict[str, Any] | None:
    """`{lunes, domingo, dias: [{fecha, letra, hoy, pasado, sesiones: [{id, nombre, estado}]}]}`: `estado` is `hecha`
    or `no_hecha` on a past day (as Fitness › Plan says), else None; a race day without a session has one row
    `{id: None, nombre: "Race", estado: None}`."""
    ident = planes.en_curso(hoy) if planes is not None else None
    if ident is None:
        return None
    lunes = hoy - timedelta(days=hoy.weekday())
    domingo = lunes + timedelta(days=6)
    plan = planes.leer(ident) or {}
    carreras = {c["fecha"] for c in plan.get("carreras") or [] if c.get("fecha")}
    estados = estado_sesiones.dias(planes, ident, store, lunes, domingo, hoy)
    estado_de = {s["id"]: s["estado"] for d in estados.values() for s in d["sesiones"]}
    por_dia: dict[str, list[dict[str, Any]]] = {}
    for s in planes.sesiones_garmin(ident, lunes, domingo):
        leida = lectura(s["bloques"])
        minutos = round(sum(t["s"] for t in leida["tira"]) / 60) if leida["tira"] else None
        dia = date.fromisoformat(s["fecha"])
        nombre = nombre_corto(s, minutos=minutos or None, dia_de_carrera=s["fecha"] in carreras)
        estado = _MARCAS.get(estado_de.get(s["id"])) if dia < hoy else None
        por_dia.setdefault(s["fecha"], []).append({"id": s["id"], "nombre": nombre, "estado": estado})
    semana = [lunes + timedelta(days=i) for i in range(7)]
    if not por_dia and not any(d.isoformat() in carreras for d in semana):
        return None
    dias = []
    for i, d in enumerate(semana):
        fecha = d.isoformat()
        sesiones = por_dia.get(fecha) or ([{"id": None, "nombre": "Race", "estado": None}] if fecha in carreras else [])
        dias.append({"fecha": fecha, "letra": LETRAS[i], "hoy": d == hoy, "pasado": d < hoy, "sesiones": sesiones})
    return {"lunes": lunes.isoformat(), "domingo": domingo.isoformat(), "dias": dias}


__all__ = ["semana_del_plan"]
