"""Unit 140 (REC-75, R-453): the routes of TriData on the computer. Read only.

    GET /escritorio                                   the desktop page (`static/escritorio.html`; not in the offline
                                                      cache of `sw.js`)
    GET /api/escritorio/sesiones?dias=&deporte=       the list (`escritorio.sesiones`): dias 14, 42, 91 (default), 182
                                                      or 365; deporte correr (default), bici or todo; 400 otherwise
    GET /api/escritorio/sesion/{id}?desde=&hasta=     one session (`escritorio.sesion`), its series in that window of
                                                      seconds (all of it without them); 404 if it does not exist.
                                                      Unit 141: with its `repeticiones` and `lectura` (R-454, R-455)
    GET /api/escritorio/sesion/{id}/tramo?desde=&hasta=  a stretch (`escritorio.tramo`), both required; 400, 404

Unit 142 (REC-76, R-445..R-449):

    GET /escritorio/tendencias                        the same page, open on «Tendencias»
    GET /api/escritorio/tendencias?meses=&deporte=&comparar=  `escritorio_tendencias.tendencias`: meses 3, 6 (default)
                                                      or 12; deporte correr (default) or bici; comparar anio
                                                      (default) or anterior; 400 otherwise

Unit 143 (REC-77, R-450..R-452):

    GET /escritorio/prediccion                        the same page, open on «Predicción»
    GET /api/escritorio/prediccion?distancia=         `prediccion.prediccion`: distancia 5k, 10k, behobia, media or
                                                      maraton (default); 400 otherwise
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

from .. import escritorio, escritorio_tendencias, prediccion
from ..storage import DataStore

ESTATICOS = Path(__file__).parent / "static"


def _error(texto: str, codigo: int) -> Response:
    return JSONResponse({"error": texto}, status_code=codigo)


def _segundos(texto: str | None) -> float | None:
    """A number of seconds ≥ 0, None without it; ValueError if it is not one."""
    if texto is None or texto == "":
        return None
    valor = float(texto)
    if not valor >= 0 or valor == float("inf"):
        raise ValueError(texto)
    return valor


def rutas(store: DataStore | None, ajustes: Any, hoy: Callable[[], date]) -> list[Route]:
    async def pagina(request: Request) -> Response:
        return FileResponse(ESTATICOS / "escritorio.html")

    async def ver_sesiones(request: Request) -> Response:
        consulta = request.query_params
        texto = consulta.get("dias", str(escritorio.DIAS_POR_DEFECTO))
        dias = int(texto) if texto.isascii() and texto.isdigit() else -1
        try:
            escritorio.comprobar(dias, consulta.get("deporte", escritorio.DEPORTE_POR_DEFECTO))
        except ValueError as exc:
            return _error(str(exc), 400)
        return JSONResponse(await run_in_threadpool(
            escritorio.sesiones, store, ajustes.historial_fc(), hoy(), dias,
            consulta.get("deporte", escritorio.DEPORTE_POR_DEFECTO)))

    async def ver_sesion(request: Request) -> Response:
        try:
            desde = _segundos(request.query_params.get("desde"))
            hasta = _segundos(request.query_params.get("hasta"))
        except ValueError:
            return _error("La ventana va en segundos.", 400)
        if desde is not None and hasta is not None and hasta <= desde:
            return _error("La ventana acaba antes de empezar.", 400)
        datos = await run_in_threadpool(escritorio.sesion, store, ajustes.historial_fc(), request.path_params["id"],
                                        desde, hasta)
        return _error("Esa sesión no está.", 404) if datos is None else JSONResponse(datos)

    async def ver_tramo(request: Request) -> Response:
        try:
            desde = _segundos(request.query_params.get("desde"))
            hasta = _segundos(request.query_params.get("hasta"))
        except ValueError:
            return _error("El tramo va en segundos.", 400)
        if desde is None or hasta is None:
            return _error("Falta dónde empieza o acaba el tramo.", 400)
        if hasta <= desde:
            return _error("El tramo acaba antes de empezar.", 400)
        datos = await run_in_threadpool(escritorio.tramo, store, ajustes.historial_fc(), request.path_params["id"],
                                        desde, hasta)
        return _error("Esa sesión no está.", 404) if datos is None else JSONResponse(datos)

    async def ver_tendencias(request: Request) -> Response:
        consulta = request.query_params
        texto = consulta.get("meses", str(escritorio_tendencias.MESES_POR_DEFECTO))
        meses = int(texto) if texto.isascii() and texto.isdigit() else -1
        deporte = consulta.get("deporte", escritorio_tendencias.DEPORTE_POR_DEFECTO)
        comparar = consulta.get("comparar", escritorio_tendencias.COMPARAR_POR_DEFECTO)
        try:
            escritorio_tendencias.comprobar(meses, deporte, comparar)
        except ValueError as exc:
            return _error(str(exc), 400)
        return JSONResponse(await run_in_threadpool(
            escritorio_tendencias.tendencias, store, ajustes.historial_fc(), hoy(), meses, deporte, comparar))

    async def ver_prediccion(request: Request) -> Response:
        distancia = request.query_params.get("distancia", prediccion.DISTANCIA_POR_DEFECTO)
        try:
            prediccion.comprobar(distancia)
        except ValueError as exc:
            return _error(str(exc), 400)
        return JSONResponse(await run_in_threadpool(
            prediccion.prediccion, store, ajustes.historial_fc(), hoy(), distancia))

    return [Route("/escritorio", pagina),
            Route("/escritorio/tendencias", pagina),
            Route("/escritorio/prediccion", pagina),
            Route("/api/escritorio/prediccion", ver_prediccion),
            Route("/api/escritorio/tendencias", ver_tendencias),
            Route("/api/escritorio/sesiones", ver_sesiones),
            Route("/api/escritorio/sesion/{id}", ver_sesion),
            Route("/api/escritorio/sesion/{id}/tramo", ver_tramo)]
