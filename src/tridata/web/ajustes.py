"""The routes of Ajustes (settings, thresholds and races), mounted by `crear_app`.

    GET  /api/ajustes             settings in force (?fecha=, default today), changes to come, races
    POST /api/ajustes             {"datos": {...}, "desde": "AAAA-MM-DD"} save one or more settings
                                  (`desde` defaults to today); says whether to ask for the limit. Unit 031: also
                                  «Pulso y zonas» (`fc_max`, `fc_reposo`, `zonas_fc`, `fc_origen`), checked together.
                                  Unit 096: also `zonas_fc_bici` and `zonas_fc_natacion`; GET answers `zonas_deporte`
                                  (run, ride, swim: threshold, zones, whether estimated from the run) and `propuestas`
    GET  /api/umbral/propuestas   unit 096 (REC-41, R-260): the pending proposals of a new threshold, each with
                                  «tu umbral de <deporte> pasa de X a Y (<sesión, fecha>), ¿actualizo desde hoy?» and
                                  the zones that would come out (`umbral.para_ver`)
    POST /api/umbral/propuestas/N unit 096 (R-261, G-64): {"respuesta": "si"|"no"}; «si» saves the zones of that sport
                                  from today, «no» never shows it again; 400 another answer, 404 not pending
    POST /api/carrera             add a race {"nombre", "fecha", "dias_mantenimiento"}
    POST /api/carrera/N           change a race (same body)
    POST /api/carrera/N/quitar    remove a race; only with {"confirmado": true}

A settings value that is not valid is a 400 and nothing is saved. Unit 191: moved here from `web/app.py`.
"""
from __future__ import annotations

from datetime import date

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..nutricion import DESDE_SIEMPRE
from ..nutricion.dia import plan_del_dia
from ..umbral import DEPORTES as DEPORTES_ZONAS, Propuestas, para_ver
from .comun import cuerpo as _cuerpo, error as _error
from .pantalla import Pantalla

NO_ESTA_CARRERA = "Esa carrera ya no está en tus ajustes."


def rutas(pantalla: Pantalla, propuestas: Propuestas) -> list[Route]:
    ajustes, hoy = pantalla.ajustes, pantalla.hoy

    def _zonas_deporte(fecha: date) -> list[dict]:
        """Unit 096 (R-255, R-256): the three blocks of «Pulso y zonas» in force on `fecha`."""
        pulso = ajustes.historial_fc().vigente(fecha)
        bloques = []
        for deporte in DEPORTES_ZONAS:
            zonas, estimadas = pulso.zonas_de(deporte) if pulso is not None else (None, False)
            bloques.append({"deporte": deporte, "umbral": zonas[-1][0] if zonas else None,
                            "zonas": [list(z) for z in zonas] if zonas else None, "estimadas": estimadas,
                            "desde": (pulso.desde_zonas.get(deporte) or DESDE_SIEMPRE).isoformat()
                            if pulso is not None and not estimadas and zonas else None})
        return bloques

    def _propuestas() -> list[dict]:
        return para_ver(propuestas.pendientes(), ajustes.historial_fc(), hoy())

    def _vista_ajustes(fecha: date) -> dict:
        vigentes = ajustes.vigentes(fecha)
        return {
            "fecha": fecha.isoformat(),
            "vigentes": ajustes.valores_con_fecha(fecha),
            "futuros": ajustes.cambios_futuros(fecha),
            "carreras": [c.como_dict() for c in vigentes.carreras],
            "plan": plan_del_dia(vigentes),
            "zonas_deporte": _zonas_deporte(fecha),  # unit 096
            "propuestas": _propuestas(),
        }

    async def ver_ajustes(request: Request) -> Response:
        texto = request.query_params.get("fecha")
        try:
            fecha = date.fromisoformat(texto) if texto else hoy()
        except ValueError:
            return _error(f"Fecha no válida: {texto!r}", 400)
        return JSONResponse(_vista_ajustes(fecha))

    async def guardar_ajustes(request: Request) -> Response:
        cuerpo = await _cuerpo(request) or {}
        datos = cuerpo.get("datos")
        if not isinstance(datos, dict) or not datos:
            return _error("No hay ningún ajuste que guardar.", 400)
        desde = cuerpo.get("desde") or hoy()
        try:
            guardado = ajustes.cambiar(datos, desde=desde)
        except ValueError as exc:
            return _error(f"No se ha guardado nada: {exc}.", 400)
        return JSONResponse({**guardado, "ajustes": _vista_ajustes(hoy()), "dia": pantalla.dia(hoy())})

    async def ver_propuestas(request: Request) -> Response:
        """Unit 096 (R-260): the pending proposals of a new threshold."""
        return JSONResponse({"propuestas": await run_in_threadpool(_propuestas)})

    async def responder_propuesta(request: Request) -> Response:
        """Unit 096 (R-261, G-64): only «si» saves the zones of that sport, from today."""
        cuerpo = await _cuerpo(request) or {}
        try:
            propuesta = propuestas.responder(request.path_params["id"], cuerpo.get("respuesta"), ajustes, hoy())
        except KeyError:
            return _error("Esa propuesta ya no está pendiente.", 404)
        except ValueError as exc:
            return _error(f"No se ha cambiado nada: {exc}.", 400)
        return JSONResponse({"propuesta": propuesta, "propuestas": _propuestas(), "ajustes": _vista_ajustes(hoy())})

    async def anadir_carrera(request: Request) -> Response:
        cuerpo = await _cuerpo(request) or {}
        try:
            carrera = ajustes.anadir_carrera(cuerpo.get("nombre"), cuerpo.get("fecha"), cuerpo.get("dias_mantenimiento"))
        except ValueError as exc:
            return _error(f"No se ha guardado la carrera: {exc}.", 400)
        return JSONResponse({"carrera": carrera, "ajustes": _vista_ajustes(hoy())})

    async def cambiar_carrera(request: Request) -> Response:
        cuerpo = await _cuerpo(request) or {}
        try:
            carrera = ajustes.cambiar_carrera(request.path_params["id"], cuerpo.get("nombre"), cuerpo.get("fecha"),
                                              cuerpo.get("dias_mantenimiento"))
        except KeyError:
            return _error(NO_ESTA_CARRERA, 404)
        except ValueError as exc:
            return _error(f"No se ha cambiado la carrera: {exc}.", 400)
        return JSONResponse({"carrera": carrera, "ajustes": _vista_ajustes(hoy())})

    async def quitar_carrera(request: Request) -> Response:
        if (await _cuerpo(request) or {}).get("confirmado") is not True:
            return _error("Hay que confirmar antes de quitar la carrera: no se ha quitado nada.", 400)
        try:
            carrera = ajustes.quitar_carrera(request.path_params["id"])
        except KeyError:
            return _error(NO_ESTA_CARRERA, 404)
        return JSONResponse({"carrera": carrera, "ajustes": _vista_ajustes(hoy())})

    return [
        Route("/api/ajustes", ver_ajustes),
        Route("/api/ajustes", guardar_ajustes, methods=["POST"]),
        Route("/api/umbral/propuestas", ver_propuestas),
        Route("/api/umbral/propuestas/{id:int}", responder_propuesta, methods=["POST"]),
        Route("/api/carrera", anadir_carrera, methods=["POST"]),
        Route("/api/carrera/{id:int}", cambiar_carrera, methods=["POST"]),
        Route("/api/carrera/{id:int}/quitar", quitar_carrera, methods=["POST"]),
    ]
