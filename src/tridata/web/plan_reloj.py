"""The routes that take a session of the plan to the watch: its card and its file, mounted by `web/plan.py`.

    POST /api/plan/sesion/ID/garmin   unit 042: {tarjeta} «Voy a mandar a tu Garmin» for that session (nothing goes to
                                      Garmin here, G-55); 422 with why if it cannot be sent (a block it cannot read, a
                                      day that is over), 404 without that session
    POST /api/plan/sesion/ID/garmin/confirmar   unit 080: {tarjeta} that card, redone and compared as every card
                                      (`nutricion.asistente.confirmar`, G-41): 200 {hecho, tarjeta} when it is sent;
                                      409 {error, tarjeta} with the card redone and nothing sent when it changed; 422
                                      {error, fichero} when Garmin does not take it (`fichero` false for what is not
                                      a run, unit 172); 400 for what is not the card of THAT session
    POST /api/plan/sesion/ID/garmin/descartar   unit 080: {tarjeta} nothing is sent; the card is written down as
                                      `descartada` (R-70). Until unit 080 both were /api/asistente/confirmar and
                                      /api/asistente/descartar, gone with the rest of the assistant
    GET  /api/plan/sesion/ID.fit      unit 042: the session as a FIT workout file, made here (R-159); 422, 404 as above (422 for a
                                      session that is not a run, with its blocks: unit 172)

Unit 191: moved here from `web/plan.py`. Nothing here logs a text of the plan (R9).
"""
from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..nutricion.asistente import CAMBIADO, Cambiado, Contexto, NoValida, TarjetaMal, confirmar, descartar
from ..plan import Planes
from ..plan.acciones import tarjeta_garmin
from ..plan.reloj import NoTraducible, fit_local, sin_fichero
from .comun import cuerpo as _cuerpo, error as _error

MANDAR_A_GARMIN = "mandar_a_garmin"  # the only card the app still confirms (unit 080)


def rutas(planes: Planes, contexto: Contexto, hoy: Callable[[], date]) -> list[Route]:
    """`contexto` is what the card of the watch is confirmed with (the same of the screens by hand, unit 021)."""

    async def tarjeta_reloj(request: Request) -> Response:
        ident = request.path_params["id"]
        if await run_in_threadpool(planes.sesion, ident) is None:
            return _error("Esa sesión ya no está en el plan.", 404)
        resultado = await run_in_threadpool(tarjeta_garmin, planes, ident, hoy())
        if resultado["tipo"] != "propuesta":
            return _error(f"{resultado['texto']}.", 422)
        return JSONResponse({"tarjeta": resultado})

    async def _tarjeta_de(request: Request) -> dict:
        """The card of the watch of THAT session; `TarjetaMal` for anything else."""
        tarjeta = (await _cuerpo(request) or {}).get("tarjeta")
        if (not isinstance(tarjeta, dict) or tarjeta.get("accion") != MANDAR_A_GARMIN
                or not isinstance(tarjeta.get("parametros"), dict)
                or tarjeta["parametros"].get("sesion") != request.path_params["id"]):
            raise TarjetaMal("eso no es la tarjeta de mandar esta sesión a tu Garmin")
        return tarjeta

    async def confirmar_reloj(request: Request) -> Response:
        try:
            tarjeta = await _tarjeta_de(request)
            hecho = await run_in_threadpool(confirmar, tarjeta, contexto)
        except TarjetaMal as exc:
            return _error(f"No se ha mandado nada: {exc}.", 400)
        except Cambiado as exc:
            return _error(f"{CAMBIADO}. No se ha mandado nada.", 409, tarjeta=exc.tarjeta)
        except NoValida as exc:  # unit 172 (R7): `fichero` false when it is not a run (no «Bajar fichero»)
            sesion = await run_in_threadpool(planes.sesion, request.path_params["id"])
            return _error(str(exc), 422, fichero=sesion is not None and sin_fichero(sesion) is None)
        return JSONResponse({"hecho": f"Hecho: {hecho['hecho']}.", "tarjeta": hecho["tarjeta"]})

    async def descartar_reloj(request: Request) -> Response:
        try:
            await run_in_threadpool(descartar, await _tarjeta_de(request), contexto)
        except TarjetaMal as exc:
            return _error(f"No se ha descartado nada: {exc}.", 400)
        return JSONResponse({"descartada": True})

    async def bajar_fit(request: Request) -> Response:
        sesion = await run_in_threadpool(planes.sesion, request.path_params["id"])
        if sesion is None:
            return _error("Esa sesión ya no está en el plan.", 404)
        try:
            fichero = await run_in_threadpool(fit_local, sesion)
        except NoTraducible as exc:
            return _error(f"{exc}.", 422)
        nombre = re.sub(r"[^a-z0-9]+", "-", f"{sesion['fecha']} {sesion['titulo']}".lower()).strip("-")
        return Response(fichero, media_type="application/octet-stream",
                        headers={"Content-Disposition": f'attachment; filename="{nombre or "sesion"}.fit"'})

    return [
        Route("/api/plan/sesion/{id:int}/garmin", tarjeta_reloj, methods=["POST"]),
        Route("/api/plan/sesion/{id:int}/garmin/confirmar", confirmar_reloj, methods=["POST"]),
        Route("/api/plan/sesion/{id:int}/garmin/descartar", descartar_reloj, methods=["POST"]),
        Route("/api/plan/sesion/{id:int}.fit", bajar_fit),
    ]
