"""The routes of Fitness › Plan that change its sessions, weeks and phases by hand, mounted by `web/plan.py`.

    POST /api/plan/sesion/anadir      unit 067: {id, fecha, titulo, bloques, hora?}: a session that day (`bloques` a
                                      list, or a text with a line per block; `hora` «HH:MM» or empty, unit 076)
    POST /api/plan/sesion/cambiar     unit 067: {sesion, titulo, bloques, hora?}: another title and blocks, in its row;
                                      `hora` (076) «HH:MM», empty to remove it, absent to keep it
    POST /api/plan/sesion/mover       unit 067: {sesion, fecha}: to another day, in its row (its `orden` stays: Google
                                      Calendar keeps one event, R-201)
    POST /api/plan/sesion/borrar      unit 067: {sesion}: out of the plan; sent to Garmin, it is removed from Garmin
                                      first (`plan.reloj.quitar`, R-206); if Garmin fails it is deleted anyway and the
                                      answer brings `aviso` «… sigue en tu reloj: bórrala allí»
    POST /api/plan/semana/anadir      unit 067: {id, n, desde, hasta, previsto, clave, km?}: a week of that plan
    POST /api/plan/semana/cambiar     unit 067: {id, semana, n?, desde?, hasta?, previsto?, clave?, km?}
    POST /api/plan/semana/borrar      unit 067: {id, semana}: the week with its sessions (the sent ones out of Garmin
                                      first); the answer brings `borradas`, how many went with it
    POST /api/plan/fase/anadir        unit 067: {id, nombre, desde, hasta}: a phase over weeks desde..hasta
    POST /api/plan/fase/cambiar       unit 067: {id, fase, nombre, desde, hasta}
    POST /api/plan/fase/borrar        unit 067: {id, fase}: the phase, its weeks stay
                                      The ten answer like GET /api/plan with the plan of that session, week or phase;
                                      400 with why (a day that is over, dates that do not fit, phases that overlap),
                                      404 without that plan, session, week or phase

Unit 115 (R5): each week of GET /api/plan and of GET /api/plan/semana/N with planned km brings `previsto_km`; one
without them, as before. The two forms of a week send `km` («45», «45,5»; empty: none).

Unit 171 (R-521, G-98): «Añadir sesión» (/sesion/anadir) and «Editar» (/sesion/cambiar) take `tipo`, one of descanso,
gimnasio, bici, natación or carrera (empty or absent at adding: read from its title; absent at changing: the one it
had); another one answers 400 and saves nothing. Each session of a day of GET /api/plan/semana/N with one of the five
saved brings its `tipo` (as the selector names it: `fuerza` is «gimnasio»).

Unit 159 (REC-82, R-478..R-480, G-91): a session of a day that is over is not changed, but:
    POST /api/plan/sesion/no_hecha    {sesion, nota?, deshacer?}: marks it «no hecha» with its note (the planned time
                                      of its week does not change), or undoes it (`deshacer` true)
    POST /api/plan/sesion/quitar_pasada  {sesion}: out of the plan (out of Garmin first if it was sent, as «borrar»)
                                      and the planned time of its week lowered by what its blocks last; with `aviso`
                                      if Garmin failed and `previsto` when it is not known how long it lasted
                                      The two answer like GET /api/plan; 400 with why for a session of today or a day
                                      to come, 404 without it

Unit 191: moved here from `web/plan.py`.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from ..plan import CONSERVA, YA_PASO_NO
from ..plan.reloj import GarminNoLlega, quitar
from .comun import cuerpo as _cuerpo, error as _error
from .plan_comun import NO_ESTA, ComunPlan, texto as _texto

PREVISTO_IGUAL = "Lo previsto de la semana no cambia: no sé cuánto duraba"  # unit 159 (R-480)


def rutas(comun: ComunPlan) -> list[Route]:
    planes, hoy = comun.planes, comun.hoy

    # -- unit 067: the plan by hand: sessions, weeks and phases ---------------------------------------------------------

    def _de_garmin(sesiones: list[dict]) -> str | None:
        """Removes from Garmin what was sent of those sessions (R-206); the warning if Garmin failed, else None."""
        fallos = []
        for sesion in sesiones:
            try:
                quitar(sesion, planes.garmin)
            except GarminNoLlega as exc:
                fallos.append((sesion, exc))
        if not fallos:
            return None
        if len(fallos) == 1:
            return f"«{fallos[0][0]['titulo']}» sigue en tu reloj: bórrala allí ({fallos[0][1]})"
        return f"{len(fallos)} sesiones siguen en tu reloj: bórralas allí ({fallos[0][1]})"

    async def anadir_sesion(request: Request) -> Response:
        cuerpo = await _cuerpo(request)
        if cuerpo is None:
            return _error("Lo enviado no se entiende: no se ha guardado nada.", 400)
        ident = cuerpo.get("id")
        if not isinstance(ident, int) or isinstance(ident, bool) or await run_in_threadpool(planes.leer, ident) is None:
            return _error(NO_ESTA, 404)
        return await comun.hacer(lambda: planes.anadir_sesion(ident, _texto(cuerpo, "fecha"), _texto(cuerpo, "titulo"),
                                                              _bloques(cuerpo), hoy(), hora=_texto(cuerpo, "hora"),
                                                              deporte=cuerpo.get("tipo")),
                                 lambda: planes.leer(ident), NO_ESTA)

    def _bloques(cuerpo: dict) -> list[str] | str:
        valor = cuerpo.get("bloques")
        if isinstance(valor, list):
            return [b for b in valor if isinstance(b, str)]
        return valor if isinstance(valor, str) else []

    async def cambiar_sesion(request: Request) -> Response:
        return await comun.de_sesion(request, lambda c, s: planes.cambiar_sesion(
            s["id"], _texto(c, "titulo"), _bloques(c), hoy(), hora=_texto(c, "hora") if "hora" in c else CONSERVA,
            deporte=c.get("tipo") if "tipo" in c else CONSERVA))  # unit 171: without `tipo`, the one it had

    async def mover_sesion(request: Request) -> Response:
        return await comun.de_sesion(request, lambda c, s: planes.mover_sesion(s["id"], _texto(c, "fecha"), hoy()))

    def _borrar_sesion(cuerpo: dict, sesion: dict) -> dict[str, Any]:
        if date.fromisoformat(sesion["fecha"]) < hoy():
            planes.borrar_sesion(sesion["id"], hoy())  # says why (R-207) before Garmin is touched
        aviso = _de_garmin([sesion])
        planes.borrar_sesion(sesion["id"], hoy())
        return {"aviso": aviso} if aviso else {}

    async def borrar_sesion(request: Request) -> Response:
        return await comun.de_sesion(request, _borrar_sesion)

    # -- unit 159 (R-479, R-480): a past session «no hecha» or removed -------------------------------------------------

    def _no_hecha(cuerpo: dict, sesion: dict) -> None:
        if cuerpo.get("deshacer") is True:
            planes.deshacer_no_hecha(sesion["id"], hoy())
        else:
            planes.marcar_no_hecha(sesion["id"], _texto(cuerpo, "nota"), hoy())

    async def no_hecha(request: Request) -> Response:
        return await comun.de_sesion(request, _no_hecha)

    def _quitar_pasada(cuerpo: dict, sesion: dict) -> dict[str, Any]:
        if date.fromisoformat(sesion["fecha"]) >= hoy():
            raise ValueError(YA_PASO_NO)  # says why before Garmin is touched
        aviso = _de_garmin([sesion])
        bajado = planes.quitar_sesion_pasada(sesion["id"], hoy())["previsto_bajado_s"]
        extra: dict[str, Any] = {"aviso": aviso} if aviso else {}
        if bajado is None:
            extra["previsto"] = PREVISTO_IGUAL
        return extra

    async def quitar_pasada(request: Request) -> Response:
        return await comun.de_sesion(request, _quitar_pasada)

    _SEMANA = ("n", "desde", "hasta", "previsto", "clave", "km")  # unit 115: its planned km

    def _semana_de(cuerpo: dict) -> dict[str, Any]:
        return {c: cuerpo[c] for c in _SEMANA if c in cuerpo and isinstance(cuerpo[c], (str, int, float))
                and not isinstance(cuerpo[c], bool)}

    def _n(cuerpo: dict, clave: str) -> int:
        valor = cuerpo.get(clave)
        if not isinstance(valor, int) or isinstance(valor, bool):
            raise LookupError(valor)
        return valor

    async def anadir_semana(request: Request) -> Response:
        return await comun.del_plan(request, lambda c, i: planes.anadir_semana(i, _semana_de(c)), NO_ESTA)

    async def cambiar_semana(request: Request) -> Response:
        return await comun.del_plan(request, lambda c, i: planes.cambiar_semana(i, _n(c, "semana"), _semana_de(c)),
                               "Esa semana ya no está en el plan.")

    def _borrar_semana(cuerpo: dict, ident: int) -> dict[str, Any]:
        n = _n(cuerpo, "semana")
        plan = planes.leer(ident) or {}
        semana = next((s for s in plan.get("semanas", []) if s["n"] == n), None)
        if semana is None:
            raise LookupError(n)
        mandadas = [s for s in planes.sesiones_garmin(ident, date.fromisoformat(semana["desde"]),
                                                      date.fromisoformat(semana["hasta"]))
                    if s["garmin_workout_id"] is not None or s["garmin_schedule_id"] is not None]
        aviso = _de_garmin(mandadas)
        borradas = planes.borrar_semana(ident, n)
        return {"borradas": borradas, **({"aviso": aviso} if aviso else {})}

    async def borrar_semana(request: Request) -> Response:
        return await comun.del_plan(request, _borrar_semana, "Esa semana ya no está en el plan.")

    def _de_fase(cuerpo: dict, ident: int) -> int:
        fase = _n(cuerpo, "fase")
        encontrada = planes.fase(fase)
        if encontrada is None or encontrada["plan_id"] != ident:
            raise LookupError(fase)
        return fase

    async def anadir_fase(request: Request) -> Response:
        return await comun.del_plan(request, lambda c, i: planes.anadir_fase(i, _texto(c, "nombre"), c.get("desde"),
                                                                        c.get("hasta")), NO_ESTA)

    async def cambiar_fase(request: Request) -> Response:
        return await comun.del_plan(request, lambda c, i: planes.cambiar_fase(_de_fase(c, i), _texto(c, "nombre"),
                                                                         c.get("desde"), c.get("hasta")),
                               "Esa fase ya no está en el plan.")

    async def borrar_fase(request: Request) -> Response:
        return await comun.del_plan(request, lambda c, i: planes.borrar_fase(_de_fase(c, i)), "Esa fase ya no está en el plan.")

    return [
        Route("/api/plan/sesion/anadir", anadir_sesion, methods=["POST"]),
        Route("/api/plan/sesion/cambiar", cambiar_sesion, methods=["POST"]),
        Route("/api/plan/sesion/mover", mover_sesion, methods=["POST"]),
        Route("/api/plan/sesion/borrar", borrar_sesion, methods=["POST"]),
        Route("/api/plan/sesion/no_hecha", no_hecha, methods=["POST"]),
        Route("/api/plan/sesion/quitar_pasada", quitar_pasada, methods=["POST"]),
        Route("/api/plan/semana/anadir", anadir_semana, methods=["POST"]),
        Route("/api/plan/semana/cambiar", cambiar_semana, methods=["POST"]),
        Route("/api/plan/semana/borrar", borrar_semana, methods=["POST"]),
        Route("/api/plan/fase/anadir", anadir_fase, methods=["POST"]),
        Route("/api/plan/fase/cambiar", cambiar_fase, methods=["POST"]),
        Route("/api/plan/fase/borrar", borrar_fase, methods=["POST"]),
    ]
