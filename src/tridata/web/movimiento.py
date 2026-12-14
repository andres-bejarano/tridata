"""«Fue entrenamiento» / «Fue desplazamiento» (unit 157, REC-79 of `ver-dia-movil`, R-463, G-88), mounted by `crear_app`.

    POST /api/actividad/{id}/clase   {"clase": "entreno" | "desplazamiento"}: Andrés' word for that ride, kept apart
                                     from Garmin's payload (`movimiento.ClasesBici`), so a sync never undoes it.
                                     200 `{actividad_id, clase, origen, decidido_en, corregible}`; 400 with a class
                                     that is not one; 404 if it is not a ride outdoors he may change (nothing saved)

Behind the middleware `Origen` of the app, as every write.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..movimiento import CLASE_MAL, NO_CORREGIBLE, ErrorClase, cambiar


def rutas(store: Any, ahora: Callable[[], datetime]) -> list[Route]:
    async def poner_clase(request: Request) -> Response:
        try:
            cuerpo = await request.json()
        except ValueError:
            cuerpo = None
        if not isinstance(cuerpo, dict):
            return JSONResponse({"error": CLASE_MAL}, status_code=400)
        try:
            hecho = await run_in_threadpool(cambiar, store, request.path_params["id"], cuerpo.get("clase"), ahora())
        except ErrorClase as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        except KeyError:
            return JSONResponse({"error": NO_CORREGIBLE}, status_code=404)
        return JSONResponse(hecho)

    return [Route("/api/actividad/{id}/clase", poner_clase, methods=["POST"])]


__all__ = ["rutas"]
