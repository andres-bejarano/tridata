"""The routes of Fitness (its tab, a week and one activity), mounted by `crear_app`.

    GET  /api/fitness             unit 031 (REC-19): the Fitness tab in one answer (`fitness.py`): `carga` (CTL, ATL, TSB
                                  of today and the days that end today, and `pulso`: where today's HR comes from),
                                  `ultima_actividad` and `recuperacion` (sleep, resting HR, HRV with their 7-day means,
                                  each with its `estado`). Every day with the HR in force that day in Ajustes (G-49).
                                  Unit 090: `?dias=14|42|91|365` (42 by default; another value, 400) and `semanas`: the
                                  2, 6, 13 or 52 Monday-to-Sunday weeks by sport (hours, km, load, time by zone);
                                  unit 094: the zones second by second where there is detail, and each week's
                                  `aproximado` (some session of it still by laps). Unit 097: or
                                  `?desde=AAAA-MM-DD&hasta=AAAA-MM-DD` (7 days to 2 years, «hasta» up to today; 400
                                  saying why otherwise): the load cut to those dates and the weeks that touch them;
                                  `periodo`. Unit 108 (REC-51): no `comparacion` any more (R-264); each week with its
                                  `zonas_km` and `subida_m`, `historial_desde`, and `?otro_desde=&otro_hasta=` (a
                                  second period to compare with, 400 saying why if it does not go): `otro` = {periodo,
                                  semanas, historial_desde}; comparing, both «hasta» may be after today (the weeks
                                  only up to the one in course)
    GET  /api/fitness/semana      unit 093 (REC-37): `?lunes=AAAA-MM-DD&deporte=todos|correr|bici|nadar|fuerza|otros`
                                  the activities of that week (newest first) with its hours, km, load and sessions
                                  next to the mean of the 4 weeks before (`fitness.actividades_semana`); a date that
                                  is not a Monday up to this week, or another sport, is 422
    GET  /api/actividad/ID        unit 031: one activity with its laps (pace or speed, mean HR and its zone) and its
                                  weather; 404 if it does not exist. Unit 093: each lap also with its cadence, stride,
                                  SWOLF and climb, by sport. Unit 094: `curva`, the HR second by second (reduced to
                                  draw), the seconds in each zone, the zones of that day and each lap's segment;
                                  None without detail (`fitness._curva`)

Unit 191: moved here from `web/app.py`.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..fitness import (DIAS_POR_DEFECTO, RANGOS_DIAS, TODOS, actividades_semana, comprobar_semana, datos_periodo,
                       detalle_actividad, fitness, otro_periodo, periodo, semanas_periodo, texto_pulso)
from .comun import error as _error
from .pantalla import Pantalla


def rutas(pantalla: Pantalla) -> list[Route]:
    store, ajustes, hoy = pantalla.store, pantalla.ajustes, pantalla.hoy

    def _fitness(dias: int | None, desde: date, hasta: date, otro: tuple[date, date] | None = None) -> dict:
        """Unit 031: the three blocks of Fitness; without Garmin data, an empty store's answer (nothing invented).
        Unit 090: the load of `dias` days and the weeks of that range (at zero without Garmin). Unit 097: or the
        dates `desde`-`hasta` (`dias` None), already checked. Unit 108: and `otro`, the second period, also checked."""
        historial = ajustes.historial_fc()
        if store is None:
            falta = {"estado": "no_ha_llegado", "valor": None, "media_7d": None}
            respuesta: dict[str, Any] = {
                "fecha": hoy().isoformat(), "ultima_actividad": None, "periodo": datos_periodo(None, desde, hasta, dias),
                "carga": {"hoy": None, "serie": [], "pulso": texto_pulso(historial.vigente(hoy()))},
                "recuperacion": {"sueno": {"estado": "no_ha_llegado", "segundos": None, "puntuacion": None,
                                           "media_7d": None}, "pulso_reposo": falta, "hrv": dict(falta)},
                "semanas": semanas_periodo(None, historial, hoy(), dias, desde, hasta), "historial_desde": None}
            if otro is not None:
                respuesta["otro"] = otro_periodo(None, historial, hoy(), otro)
            return respuesta
        if dias is not None:
            return fitness(store, historial, hoy(), dias, otro=otro)
        return fitness(store, historial, hoy(), desde=desde, hasta=hasta, otro=otro)

    async def ver_fitness(request: Request) -> Response:
        consulta = request.query_params
        otro = None
        if "otro_desde" in consulta or "otro_hasta" in consulta:  # unit 108 (R-313, R-316): a second period
            try:
                otro = periodo(hoy(), desde=consulta.get("otro_desde"), hasta=consulta.get("otro_hasta"), futuro=True)
            except ValueError as exc:
                return _error(str(exc), 400)
        if "desde" in consulta or "hasta" in consulta:  # unit 097 (R-268): dates, or 400 saying why
            try:
                desde, hasta = periodo(hoy(), desde=consulta.get("desde"), hasta=consulta.get("hasta"),
                                       futuro=otro is not None)
            except ValueError as exc:
                return _error(str(exc), 400)
            return JSONResponse(await run_in_threadpool(_fitness, None, desde, hasta, otro))
        texto = consulta.get("dias", str(DIAS_POR_DEFECTO))
        dias = int(texto) if texto.isascii() and texto.isdigit() else -1  # unit 107: «²» is a digit for isdigit
        if dias not in RANGOS_DIAS:
            return _error("El rango de Fitness es de 14, 42, 91 o 365 días.", 400)
        desde, hasta = periodo(hoy(), dias=dias)
        return JSONResponse(await run_in_threadpool(_fitness, dias, desde, hasta, otro))

    async def ver_semana(request: Request) -> Response:
        try:
            lunes, deporte = comprobar_semana(request.query_params.get("lunes", ""),
                                              request.query_params.get("deporte", TODOS), hoy())
        except ValueError as exc:
            return _error(f"{exc}", 422)
        return JSONResponse(await run_in_threadpool(actividades_semana, store, ajustes.historial_fc(), lunes, deporte,
                                                    hoy()))

    async def ver_actividad(request: Request) -> Response:
        if store is None:
            return _error("Esa actividad no está.", 404)
        detalle = await run_in_threadpool(detalle_actividad, store, ajustes.historial_fc(), request.path_params["id"])
        if detalle is None:
            return _error("Esa actividad no está.", 404)
        return JSONResponse(detalle)

    return [
        Route("/api/fitness", ver_fitness),
        Route("/api/fitness/semana", ver_semana),
        Route("/api/actividad/{id}", ver_actividad),
    ]
