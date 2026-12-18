"""Unit 160 (REC-84 of `ver-dia-movil`, R-489..R-493, G-92) and unit 168 (REC-86, R-489, R-493, R-506..R-508, G-94):
the week alive of Hoy. Read only.

Monday to Sunday of a week (today's by default), each session of the plan in course with its short name
(`plan.nombre_corto.nombre_en_hoy`, G-92, the one the team set first, unit 166; its minutes, the estimate of its blocks
with `web/plan.py::lectura`, the same as «Entreno de hoy · previsto») and its state, and what was done out of the plan,
all of it from `plan.estado_sesiones.dias` (G-91 of unit 159 and «cambiada» of unit 168: the very same function that
feeds Fitness › Plan, nothing is recomputed here, G-94). The day of a race of the plan without a session says «Race».
Without a plan in course, or a week without anything of it, the week is still there, with what was done as «fuera del
plan» (R8 of unit 168): never None.

    GET /api/hoy/semana?lunes=AAAA-MM-DD   the week before, this one or the one after (400 any other day); read only,
                                           behind the middleware `Origen` of the app, as every route. Unit 180
                                           (R-568): the week before and this one also bring `deportes`, the times
                                           by sport of `hoy.semana` for that Monday; the one after, not
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..plan import estado_sesiones
from ..plan.nombre_corto import nombre_en_hoy

LETRAS = "LMXJVSD"
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
_MARCAS = {estado_sesiones.HECHA, estado_sesiones.CAMBIADA, estado_sesiones.NO_HECHA}
_HECHAS = {estado_sesiones.HECHA, estado_sesiones.CAMBIADA}
_NOMBRES = {"carrera": "Carrera", "bici": "Bici", "natacion": "Natación", "fuerza": "Fuerza"}
SEMANA_MAL = "Esa semana no está: solo la anterior, esta y la siguiente, por su lunes (AAAA-MM-DD)."


def _titulo(lunes: date, domingo: date) -> str:
    """«14–20 dic»; two months, «28 dic–3 ene»."""
    if lunes.month == domingo.month:
        return f"{lunes.day}–{domingo.day} {MESES[domingo.month - 1]}"
    return f"{lunes.day} {MESES[lunes.month - 1]}–{domingo.day} {MESES[domingo.month - 1]}"


def lunes_de(dia: date) -> date:
    return dia - timedelta(days=dia.weekday())


def semana_viva(planes: Any, store: Any, hoy: date, lunes: date | None = None) -> dict[str, Any]:
    """`{lunes, domingo, titulo, planeadas, hechas, fuera, anterior, siguiente, dias: [{fecha, letra, hoy, pasado,
    sesiones: [{id, nombre, estado, actividad}], fuera_del_plan: [{actividad_id, deporte, minutos, texto}]}]}`.
    `estado` is `hecha`, `cambiada` or `no_hecha` (as Fitness › Plan says; today too once done), else None; `actividad`
    `{id, deporte}` of a session done, else None; a race day without a session has one row `{id: None, nombre:
    "Race", estado: None, actividad: None}`. `planeadas`: the sessions that are not rest; `hechas`: those `hecha` or
    `cambiada`; `fuera`: the activities out of the plan. `anterior` / `siguiente`: their Mondays, None beyond the week
    before or after today's."""
    actual = lunes_de(hoy)
    lunes = lunes or actual
    domingo = lunes + timedelta(days=6)
    ident = planes.en_curso(hoy) if planes is not None else None
    plan = (planes.leer(ident) or {}) if ident is not None else {}
    carreras = {c["fecha"] for c in plan.get("carreras") or [] if c.get("fecha")}
    estados = estado_sesiones.dias(planes, ident, store, lunes, domingo, hoy, con_actividad=True)
    estado_de = {s["id"]: s for d in estados.values() for s in d["sesiones"]}
    por_dia: dict[str, list[dict[str, Any]]] = {}
    planeadas = hechas = 0
    for s in planes.sesiones_garmin(ident, lunes, domingo) if ident is not None else []:
        e = estado_de.get(s["id"]) or {}
        estado = e.get("estado") if e.get("estado") in _MARCAS else None
        if e.get("estado") != estado_sesiones.DESCANSO:
            planeadas += 1
            hechas += estado in _HECHAS
        por_dia.setdefault(s["fecha"], []).append({"id": s["id"], "nombre": nombre_en_hoy(s, carreras),
                                                   "estado": estado, "actividad": e.get("actividad")})
    dias, fuera = [], 0
    for i in range(7):
        d = lunes + timedelta(days=i)
        fecha = d.isoformat()
        sesiones = por_dia.get(fecha) or (
            [{"id": None, "nombre": "Race", "estado": None, "actividad": None}] if fecha in carreras else [])
        del_dia = [{"actividad_id": a["actividad_id"], "deporte": a["deporte"], "minutos": round(a["segundos"] / 60),
                    "texto": f"{_NOMBRES[a['deporte']]} {round(a['segundos'] / 60)}′"}
                   for a in estados[fecha]["fuera_del_plan"]]
        fuera += len(del_dia)
        dias.append({"fecha": fecha, "letra": LETRAS[i], "hoy": d == hoy, "pasado": d < hoy, "sesiones": sesiones,
                     "fuera_del_plan": del_dia})
    return {"lunes": lunes.isoformat(), "domingo": domingo.isoformat(), "titulo": _titulo(lunes, domingo),
            "planeadas": planeadas, "hechas": hechas, "fuera": fuera,
            "anterior": (lunes - timedelta(days=7)).isoformat() if lunes > actual - timedelta(days=7) else None,
            "siguiente": (lunes + timedelta(days=7)).isoformat() if lunes < actual + timedelta(days=7) else None,
            "dias": dias}


def semana_del_plan(planes: Any, store: Any, hoy: date) -> dict[str, Any]:
    """Unit 160's name, kept for who still calls it: the week alive of today (`semana_viva`)."""
    return semana_viva(planes, store, hoy)


def _semana_con_deportes(planes: Any, store: Any, hoy: date, lunes: date) -> dict[str, Any]:
    """Unit 180 (R-568, C-737, C-738): the week alive plus its four sports (`deportes`, the same count as `semana` of
    /api/hoy, `hoy.semana` with this Monday); the week after, without `deportes` (nothing done yet)."""
    from ..hoy import semana

    resultado = semana_viva(planes, store, hoy, lunes)
    if lunes <= lunes_de(hoy):
        resultado["deportes"] = semana(store, planes, hoy, lunes)["deportes"]
    return resultado


def rutas(planes: Any, store: Any, hoy: Callable[[], date]) -> list[Route]:
    async def ver_semana(request: Request) -> Response:
        dia_hoy = hoy()
        try:
            lunes = date.fromisoformat(request.query_params.get("lunes") or "")
        except ValueError:
            return JSONResponse({"error": SEMANA_MAL}, status_code=400)
        if lunes.weekday() != 0 or abs((lunes - lunes_de(dia_hoy)).days) > 7:
            return JSONResponse({"error": SEMANA_MAL}, status_code=400)
        return JSONResponse(await run_in_threadpool(_semana_con_deportes, planes, store, dia_hoy, lunes))

    return [Route("/api/hoy/semana", ver_semana)]


__all__ = ["rutas", "semana_del_plan", "semana_viva"]
