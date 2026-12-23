"""What the modules of routes of the plan share (unit 191, moved from `web/plan.py`): the answer of GET /api/plan and how
a change of the plan, of a week or of a session is done and answered."""
from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from ..plan import ABIERTA, Planes, semanas
from ..storage import DataStore
from .comun import cuerpo as _cuerpo, error as _error

NO_ESTA = "Ese plan ya no está."


def con_km(plan: dict, semana: dict[str, Any]) -> None:
    """Unit 115 (R5): the planned km of that week, only when it has them."""
    km = next((s.get("previsto_km") for s in plan["semanas"] if s["n"] == semana["n"]), None)
    if km is not None:
        semana["previsto_km"] = km


def texto(cuerpo: dict, clave: str) -> str:
    valor = cuerpo.get(clave)
    return valor if isinstance(valor, str) else ""


def _juntar(extra: dict[str, Any], resultado: Any) -> None:
    if isinstance(resultado, dict):
        extra.update(resultado)


def _con(respuesta: Response, extra: dict[str, Any]) -> Response:
    """The answer of `hacer` with `extra` (a warning, a count) added when it went well."""
    if respuesta.status_code != 200 or not extra:
        return respuesta
    return JSONResponse({**json.loads(bytes(respuesta.body)), **extra})


class ComunPlan:
    """The repositories of the plan and the answers built with them, one object for all its routes."""

    def __init__(self, planes: Planes, store: DataStore | None, hoy: Callable[[], date]) -> None:
        self.planes, self.store, self.hoy = planes, store, hoy

    def vista(self, plan: dict | None) -> dict[str, Any]:
        dia = self.hoy()
        en_curso = self.planes.en_curso(dia)
        vista = semanas.vista(plan, self.store, dia) if plan is not None else None
        if plan is not None and vista is not None:
            vista["abiertas"] = len([i for i in self.planes.incidencias(plan["id"]) if i["estado"] == ABIERTA])
            for semana in vista["semanas"]:
                con_km(plan, semana)
        return {"hoy": dia.isoformat(), "plan": vista,
                "planes": [{"id": p["id"], "nombre": p["nombre"], "en_curso": p["id"] == en_curso}
                           for p in self.planes.lista()]}

    async def hacer(self, accion: Callable[[], Any], despues: Callable[[], dict | None], falta: str) -> Response:
        """Runs `accion` and answers like GET /api/plan with the plan `despues` gives; 400 with why, 404 `falta`."""
        try:
            await run_in_threadpool(accion)
        except LookupError:
            return _error(falta, 404)
        except ValueError as exc:
            return _error(f"{exc}: no se ha guardado nada.", 400)
        return JSONResponse(await run_in_threadpool(lambda: self.vista(despues())))

    async def de_sesion(self, request: Request, accion: Callable[[dict, dict], Any]) -> Response:
        cuerpo = await _cuerpo(request)
        if cuerpo is None:
            return _error("Lo enviado no se entiende: no se ha guardado nada.", 400)
        ident = cuerpo.get("sesion")
        sesion = None
        if isinstance(ident, int) and not isinstance(ident, bool):
            sesion = await run_in_threadpool(self.planes.sesion, ident)
        if sesion is None:
            return _error("Esa sesión ya no está en el plan.", 404)
        extra: dict[str, Any] = {}
        respuesta = await self.hacer(lambda: _juntar(extra, accion(cuerpo, sesion)),
                                     lambda: self.planes.leer(sesion["plan_id"]), "Esa sesión ya no está en el plan.")
        return _con(respuesta, extra)

    async def del_plan(self, request: Request, accion: Callable[[dict, int], Any], falta: str) -> Response:
        cuerpo = await _cuerpo(request)
        if cuerpo is None:
            return _error("Lo enviado no se entiende: no se ha guardado nada.", 400)
        ident = cuerpo.get("id")
        if not isinstance(ident, int) or isinstance(ident, bool) or await run_in_threadpool(self.planes.leer, ident) is None:
            return _error(NO_ESTA, 404)
        extra: dict[str, Any] = {}
        respuesta = await self.hacer(lambda: _juntar(extra, accion(cuerpo, ident)), lambda: self.planes.leer(ident), falta)
        return _con(respuesta, extra)
