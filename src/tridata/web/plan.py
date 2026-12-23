"""The JSON routes of Fitness › Plan (unit 040, REC-22 of `llevar-plan`), mounted by `crear_app`.

    GET  /api/plan                    {hoy, plan, planes}: the plan of the current objective (or the one of ?id=,
                                      404 if it is not there) as `plan.semanas.vista` paints it, or None without
                                      plans; `planes` every plan with `en_curso`
    GET  /api/plan/semana/N           one week of that plan (?id= too) with its seven days (404 without it)
    GET  /api/plan/N.md               the plan as a document (`plan.markdown.escribir`), to download
    GET  /api/plan/incidencias        unit 044: {plan: {id, nombre} | None, incidencias}: the incidents of that plan
                                      (?id= too), the open ones first, with their visits and lesson (R-147)
    POST /api/plan/carrera            unit 059: {id, carrera, nombre?, fecha?, objetivo?, tiempo?}: changes those of
                                      that race (`Planes.editar_carrera`; its strategy stays with it, R3) and answers
                                      like GET /api/plan with that plan; 400 with why (a name of another race, a bad
                                      date, a time that is not h:mm:ss or mm:ss), 404 without that plan or race.
                                      Unit 119 (R-367): with `aviso` when the same race of Ajustes changed with it
    POST /api/plan/nuevo              unit 063: {nombre, carrera: {nombre, fecha, objetivo}}: a new plan with no
                                      weeks and that main race (`Planes.nuevo`); answers like GET /api/plan with it;
                                      400 with why (an empty name, a bad date)
    POST /api/plan/ID/renombrar       unit 063: {nombre}: another name (400 empty, 404 without it)
    POST /api/plan/ID/borrar          unit 063: the whole plan; answers like GET /api/plan with the current one (404)
    POST /api/plan/carrera/anadir     unit 063: {id, nombre, fecha, objetivo}: a race at the end of that plan
    POST /api/plan/carrera/quitar     unit 063: {id, carrera}: that race out of the plan
    POST /api/plan/carrera/mover      unit 063: {id, carrera, destino}: that race to plan `destino`, with its target,
                                      result and strategy; answers with the plan of origin
    POST /api/plan/carrera/principal  unit 063: {id, carrera}: the main race of that plan (only one)
                                      The four answer like GET /api/plan with plan `id`; 400 with why (a repeated
                                      name, a bad date, the same plan), 404 without that plan, race or destination
    POST /api/plan/incidencia/ID/cerrar  unit 044: {leccion}: closes it by hand with its lesson (R-148) and answers
                                      like GET /api/plan/incidencias; 400 without a lesson, 404 without it, 409 closed

Unit 191: the rest live in `web/plan_reloj.py` (the card and the file of the watch: /api/plan/sesion/ID/garmin… and
/api/plan/sesion/ID.fit) and `web/plan_sesiones.py` (sessions, weeks and phases by hand); what they share, in
`web/plan_comun.py`; `lectura`, in `web/plan_lectura.py`. `rutas` puts them all together.

Unit 042: each day of GET /api/plan/semana/N also brings `reloj`, one per session of `sesiones` and in its order:
{id, estado: "al_dia" | "cambiada" | None, enviada}, whether it is in the watch as it is now. Unit 061: and its
`aviso` from the last pass with Garmin («Ya no está en tu Garmin», or that Garmin has another one that day and which
one it replaces is not known), or None.
Unit 059: each race of GET /api/plan brings its `resultado` ({tiempo, km, origen: "garmin" | "a mano"} or None)
and its `estrategia` (unit 045), both from `plan.semanas.vista`.
Unit 076: each session of a day with an hour also brings its `hora` («HH:MM»); one without it, as before.
Unit 044: each day also brings its `notas` (how it went, R-150), and GET /api/plan its `abiertas`, how many incidents
are open («⚠️ Incidencias (1)»).

Unit 115 (R5): each week of GET /api/plan and of GET /api/plan/semana/N with planned km brings `previsto_km`; one
without them, as before.

Unit 130 (R-405, C-511): each day of GET /api/plan/semana/N also brings `lectura`, one per session of `sesiones` and in
its order (the sessions stay as they were): {partes, tira} of `lectura(bloques)`, its blocks with the repetitions
grouped and the strip of colours by zone that Fitness › Plan paints.

Unit 132 (REC-69, R-407, C-514, C-519): the athlete's own events of a day (`plan.eventos`). Each day of GET
/api/plan/semana/N also brings `eventos`, ordered by hour (the all-day ones first): [{id, titulo, inicio, fin, nota,
carrera}] (`inicio`/`fin` «HH:MM» or None: all day).
    POST /api/plan/evento/anadir      {id, fecha, titulo, inicio, fin, nota?, carrera?}: an event that day (`inicio` and
                                      `fin` empty: all day; `carrera` the name of a race of plan `id`, empty: none)
    POST /api/plan/evento/cambiar     {id, evento, fecha, titulo, inicio, fin, nota?, carrera?}: that event says that now
    POST /api/plan/evento/quitar      {id, evento}: out of the app (and of Google in the pass it wakes, 062)
                                      The three answer like GET /api/plan with plan `id`; 400 with why (an empty title,
                                      an end before the start, a race not of the plan), 404 without that plan or event

Unit 171 (R-521, G-98): each session of a day of GET /api/plan/semana/N with one of the five saved types brings its
`tipo` (as the selector names it: `fuerza` is «gimnasio»).

Unit 159 (REC-82, R-478..R-480, G-91): each session of a day of GET /api/plan/semana/N also brings its `estado`
("hecha" | "no_hecha" | "hoy" | "pendiente" | "descanso"), `marcada` (the athlete said «No la hice») and its `nota`, and
each activity `fuera_del_plan` (true when that day has no session of its sport), all from `plan.estado_sesiones.dias`
(the same that Hoy paints). What may be changed of a day that is over:
`web/plan_sesiones.py`.

Unit 080: importing a .md (/api/plan/importar, /api/plan/confirmar) called the AI and is gone: the coach imports it
from the PC. Nothing here logs a text of the plan (R9).
"""
from __future__ import annotations

import logging
import re
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..nutricion.ajustes import Ajustes
from ..nutricion.asistente import Contexto
from ..plan import ABIERTA, Planes, estado_sesiones, eventos, semanas
from ..plan.previsto_sesion import TIPO_DE
from ..plan.markdown import escribir
from ..storage import DataStore
from .comun import cuerpo as _cuerpo, error as _error
from .plan_comun import NO_ESTA, ComunPlan, con_km, texto as _texto
from .plan_lectura import lectura
from .plan_reloj import rutas as rutas_reloj
from .plan_sesiones import rutas as rutas_sesiones

log = logging.getLogger(__name__)

EVENTO_NO_ESTA = "Ese evento ya no está."
AVISO_AJUSTES = "Carrera guardada. También la he cambiado en Ajustes, con sus mismos días de mantenimiento."


def _nombre_de_fichero(nombre: str) -> str:
    limpio = re.sub(r"[^a-z0-9]+", "-", nombre.lower()).strip("-")
    return f"{limpio or 'plan'}.md"


def rutas(planes: Planes, store: DataStore | None, ajustes: Ajustes, contexto: Contexto, hoy: Callable[[], date],
          ahora: Callable[[], datetime]) -> list[Route]:
    """`contexto` is what the card of the watch is confirmed with (the same of the screens by hand, unit 021)."""
    comun = ComunPlan(planes, store, hoy)

    def _plan_pedido(request: Request) -> tuple[dict | None, bool]:
        """(the plan of ?id= or the current one, whether an ?id= was asked that is not there)."""
        pedido = request.query_params.get("id")
        if pedido is not None:
            plan = planes.leer(int(pedido)) if pedido.isdigit() else None
            return plan, plan is None
        ident = planes.en_curso(hoy())
        return (planes.leer(ident) if ident is not None else None), False

    async def ver(request: Request) -> Response:
        plan, falta = await run_in_threadpool(_plan_pedido, request)
        if falta:
            return _error(NO_ESTA, 404)
        return JSONResponse(await run_in_threadpool(comun.vista, plan))

    def _semana(plan: dict, n: int) -> dict[str, Any] | None:
        vista = semanas.semana(plan, n, store, hoy(), notas=planes.notas_del_dia(plan["id"]))
        if vista is None:
            return None
        con_km(plan, vista)
        reloj = planes.sesiones_reloj(plan["id"])  # the same order as plan["sesiones"]
        estados = estado_sesiones.dias(planes, plan["id"], store, date.fromisoformat(vista["desde"]),
                                       date.fromisoformat(vista["hasta"]), hoy())  # unit 159 (G-91)
        for dia in vista["dias"]:
            del_estado = estados.get(dia["fecha"], {"sesiones": [], "fuera_del_plan": []})
            por_id = {s["id"]: s for s in del_estado["sesiones"]}
            fuera = {a["actividad_id"] for a in del_estado["fuera_del_plan"]}
            for a in dia["actividades"]:
                a["fuera_del_plan"] = a["actividad_id"] in fuera
            for sesion, r in zip(dia["sesiones"], [s for s in reloj if s["fecha"] == dia["fecha"]], strict=False):
                e = por_id.get(r["id"])
                if e is not None:
                    sesion.update(estado=e["estado"], marcada=e["marcada"], nota=e["nota"])
        for dia in vista["dias"]:
            del_dia = [s for s in reloj if s["fecha"] == dia["fecha"]]
            dia["reloj"] = [{k: s[k] for k in ("id", "estado", "enviada", "aviso")} for s in del_dia]
            for sesion, r in zip(dia["sesiones"], del_dia, strict=False):  # unit 076: its hour, only if it has one
                if r["hora"]:
                    sesion["hora"] = r["hora"]
                if r["deporte"] in TIPO_DE:  # unit 171 (G-98): its type, only when one of the five is saved
                    sesion["tipo"] = TIPO_DE[r["deporte"]]
            dia["lectura"] = [lectura(s["bloques"]) for s in dia["sesiones"]]  # unit 130: beside, in its order
        propios: dict[str, list[dict[str, Any]]] = {}  # unit 132 (R-407): the own events of each day, by hour
        for e in eventos.leer(planes._db_path, date.fromisoformat(vista["desde"]), date.fromisoformat(vista["hasta"])):
            propios.setdefault(e["fecha"], []).append({k: e[k] for k in ("id", "titulo", "inicio", "fin", "nota",
                                                                          "carrera")})
        for dia in vista["dias"]:
            dia["eventos"] = propios.get(dia["fecha"], [])
        return vista

    async def ver_semana(request: Request) -> Response:
        plan, _ = await run_in_threadpool(_plan_pedido, request)
        vista = await run_in_threadpool(_semana, plan, request.path_params["n"]) if plan is not None else None
        if vista is None:
            return _error("Esa semana no está en el plan.", 404)
        return JSONResponse(vista)

    _CAMPOS = {"nombre": "nombre", "fecha": "fecha", "objetivo": "objetivo", "tiempo": "resultado"}

    async def editar_carrera(request: Request) -> Response:
        cuerpo = await _cuerpo(request)
        if cuerpo is None or not isinstance(cuerpo.get("carrera"), str):
            return _error("Lo enviado no se entiende: no se ha guardado nada.", 400)
        ident = cuerpo.get("id")
        if not isinstance(ident, int) or isinstance(ident, bool) or await run_in_threadpool(planes.leer, ident) is None:
            return _error(NO_ESTA, 404)
        cambios = {campo: cuerpo[clave] for clave, campo in _CAMPOS.items()
                   if clave in cuerpo and (cuerpo[clave] is None or isinstance(cuerpo[clave], str))}
        try:
            en_ajustes = await run_in_threadpool(planes.editar_carrera, ident, cuerpo["carrera"], cambios)
        except LookupError:
            return _error("Esa carrera ya no está en el plan.", 404)
        except ValueError as exc:
            return _error(f"{exc}: no se ha guardado nada.", 400)
        vista = await run_in_threadpool(lambda: comun.vista(planes.leer(ident)))
        if en_ajustes:  # unit 119 (R-367, C-465): the same race of Ajustes went with it
            vista["aviso"] = AVISO_AJUSTES
        return JSONResponse(vista)

    # -- unit 063: plans by hand ------------------------------------------------------------------------------------

    def _carrera_de(cuerpo: dict) -> dict[str, str]:
        return {c: _texto(cuerpo, c) for c in ("nombre", "fecha", "objetivo")}

    async def nuevo_plan(request: Request) -> Response:
        cuerpo = await _cuerpo(request)
        if cuerpo is None or not isinstance(cuerpo.get("carrera"), dict):
            return _error("Lo enviado no se entiende: no se ha guardado nada.", 400)
        try:
            ident = await run_in_threadpool(planes.nuevo, _texto(cuerpo, "nombre"), _carrera_de(cuerpo["carrera"]),
                                            ahora())
        except ValueError as exc:
            return _error(f"{exc}: no se ha guardado nada.", 400)
        return JSONResponse(await run_in_threadpool(lambda: comun.vista(planes.leer(ident))))

    async def renombrar(request: Request) -> Response:
        ident = request.path_params["id"]
        cuerpo = await _cuerpo(request) or {}
        return await comun.hacer(lambda: planes.renombrar(ident, _texto(cuerpo, "nombre")), lambda: planes.leer(ident),
                                 NO_ESTA)

    async def borrar(request: Request) -> Response:
        ident = request.path_params["id"]

        def en_curso() -> dict | None:
            actual = planes.en_curso(hoy())
            return planes.leer(actual) if actual is not None else None

        return await comun.hacer(lambda: planes.borrar(ident), en_curso, NO_ESTA)

    async def _de_carrera(request: Request, accion: Callable[[dict, int], Any], con_carrera: bool = True) -> Response:
        cuerpo = await _cuerpo(request)
        if cuerpo is None or (con_carrera and not isinstance(cuerpo.get("carrera"), str)):
            return _error("Lo enviado no se entiende: no se ha guardado nada.", 400)
        ident = cuerpo.get("id")
        if not isinstance(ident, int) or isinstance(ident, bool) or await run_in_threadpool(planes.leer, ident) is None:
            return _error(NO_ESTA, 404)
        return await comun.hacer(lambda: accion(cuerpo, ident), lambda: planes.leer(ident),
                                 "Esa carrera o ese plan ya no están.")

    async def anadir_carrera(request: Request) -> Response:
        return await _de_carrera(request, lambda c, i: planes.anadir_carrera(i, _carrera_de(c)), con_carrera=False)

    async def quitar_carrera(request: Request) -> Response:
        return await _de_carrera(request, lambda c, i: planes.quitar_carrera(i, c["carrera"]))

    def _mover(cuerpo: dict, ident: int) -> None:
        destino = cuerpo.get("destino")
        if not isinstance(destino, int) or isinstance(destino, bool):
            raise LookupError(destino)
        planes.mover_carrera(ident, cuerpo["carrera"], destino)

    async def mover_carrera(request: Request) -> Response:
        return await _de_carrera(request, _mover)

    async def hacer_principal(request: Request) -> Response:
        return await _de_carrera(request, lambda c, i: planes.hacer_principal(i, c["carrera"]))

    # -- unit 132: the own events of a day ------------------------------------------------------------------------------

    def _datos_evento(cuerpo: dict, ident: int) -> dict[str, Any]:
        return {"fecha": _texto(cuerpo, "fecha"), "titulo": _texto(cuerpo, "titulo"), "inicio": _texto(cuerpo, "inicio"),
                "fin": _texto(cuerpo, "fin"), "nota": _texto(cuerpo, "nota"), "plan_id": ident,
                "carrera": _texto(cuerpo, "carrera")}

    def _evento_de(cuerpo: dict) -> int:
        valor = cuerpo.get("evento")
        if not isinstance(valor, int) or isinstance(valor, bool) or eventos.evento(planes._db_path, valor) is None:
            raise LookupError(valor)
        return valor

    async def anadir_evento(request: Request) -> Response:
        return await comun.del_plan(request, lambda c, i: eventos.anadir(planes._db_path, _datos_evento(c, i), ahora()),
                               NO_ESTA)

    async def cambiar_evento(request: Request) -> Response:
        return await comun.del_plan(request, lambda c, i: eventos.cambiar(planes._db_path, _evento_de(c), _datos_evento(c, i)),
                               EVENTO_NO_ESTA)

    async def quitar_evento(request: Request) -> Response:
        return await comun.del_plan(request, lambda c, i: eventos.quitar(planes._db_path, _evento_de(c)), EVENTO_NO_ESTA)

    def _incidencias(plan: dict | None) -> dict[str, Any]:
        if plan is None:
            return {"plan": None, "incidencias": []}
        return {"plan": {"id": plan["id"], "nombre": plan["nombre"]}, "incidencias": planes.incidencias(plan["id"])}

    async def ver_incidencias(request: Request) -> Response:
        plan, falta = await run_in_threadpool(_plan_pedido, request)
        if falta:
            return _error(NO_ESTA, 404)
        return JSONResponse(await run_in_threadpool(_incidencias, plan))

    async def cerrar_incidencia(request: Request) -> Response:
        ident = request.path_params["id"]
        incidencia = await run_in_threadpool(planes.incidencia, ident)
        if incidencia is None:
            return _error("Esa incidencia ya no está en tu plan.", 404)
        if incidencia["estado"] != ABIERTA:
            return _error("Esa incidencia ya está cerrada.", 409)
        leccion = (await _cuerpo(request) or {}).get("leccion")
        leccion = " ".join(leccion.split()) if isinstance(leccion, str) else ""
        if not leccion:
            return _error("Escribe la lección que te llevas para cerrarla.", 400)
        await run_in_threadpool(planes.cerrar_incidencia, ident, leccion, hoy())
        return JSONResponse(await run_in_threadpool(lambda: _incidencias(planes.leer(incidencia["plan_id"]))))

    async def bajar(request: Request) -> Response:
        plan = await run_in_threadpool(planes.leer, request.path_params["id"])
        if plan is None:
            return _error(NO_ESTA, 404)
        incidencias = await run_in_threadpool(planes.incidencias, plan["id"])  # unit 119 (R4): given, not looked up
        texto = await run_in_threadpool(escribir, plan, store, hoy(), incidencias)
        return Response(texto, media_type="text/markdown; charset=utf-8", headers={
            "Content-Disposition": f'attachment; filename="{_nombre_de_fichero(plan["nombre"])}"'})

    return [
        Route("/api/plan", ver),
        Route("/api/plan/semana/{n:int}", ver_semana),
        Route("/api/plan/{id:int}.md", bajar),
        *rutas_reloj(planes, contexto, hoy),
        Route("/api/plan/carrera", editar_carrera, methods=["POST"]),
        Route("/api/plan/nuevo", nuevo_plan, methods=["POST"]),
        Route("/api/plan/{id:int}/renombrar", renombrar, methods=["POST"]),
        Route("/api/plan/{id:int}/borrar", borrar, methods=["POST"]),
        Route("/api/plan/carrera/anadir", anadir_carrera, methods=["POST"]),
        Route("/api/plan/carrera/quitar", quitar_carrera, methods=["POST"]),
        Route("/api/plan/carrera/mover", mover_carrera, methods=["POST"]),
        Route("/api/plan/carrera/principal", hacer_principal, methods=["POST"]),
        *rutas_sesiones(comun),
        Route("/api/plan/evento/anadir", anadir_evento, methods=["POST"]),
        Route("/api/plan/evento/cambiar", cambiar_evento, methods=["POST"]),
        Route("/api/plan/evento/quitar", quitar_evento, methods=["POST"]),
        Route("/api/plan/incidencias", ver_incidencias),
        Route("/api/plan/incidencia/{id:int}/cerrar", cerrar_incidencia, methods=["POST"]),
    ]
