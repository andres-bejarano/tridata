"""The routes of Nutrición › Balance and Nutrición › Peso, mounted by `crear_app`.

    GET  /api/peso                the weights of the 30 days up to ?hasta=AAAA-MM-DD (default today), the
                                  7-day mean of each of those days that has one and the weight goal
                                  (unit 010); writes nothing
    POST /api/peso/AAAA-MM-DD     unit 080 (R-223): {"kg"} changes the weight of that day, only if it HAS one (404
                                  otherwise: no weight is written down here, S-74); its note stays. A value that is
                                  not a weight is 422 and nothing changes. Answers {"peso", "resumen"}: the weight
                                  block of that day (7-day mean, basal, projection) recomputed
    GET  /api/balance/semana      unit 017 (nutricion/balance.py): the week (Monday to Sunday) of ?fecha= (default
                                  today), its rows, sum, what is above the objective and the week of unit 014;
                                  `reparto_posible` (true or why not) only for the week of today
    GET  /api/balance             ?rango=4s|3m|todo: the bars of the balance (by day, or by week past 91 days),
                                  the weights and their 7-day means and the weight goal; another range is 400.
                                  Unit 018: or ?desde=AAAA-MM-DD&hasta=AAAA-MM-DD (both, without `rango`; desde ≤
                                  hasta ≤ today, else 400), the same answer from the first day with data on;
                                  `vacio` if those dates have no data. Every answer says `primer_dia`
    GET  /api/balance/semanas     every week from today's back to the first day with data, newest first
    POST /api/balance/repartir    {"aplicar": false} -> the proposal to spread what is above the objective, saving
                                  NOTHING; {"aplicar": true, "propuesta": {...}} recomputes it: if it changed, 409
                                  with the new one and nothing saved, else the % of each day goes to `objetivo_dia`
                                  marked `repartido`. Unit 018: only what is still pending is proposed
                                  (`ya_repartido` when everything is already spread)
    POST /api/balance/volver-al-plan  {"confirmado": true}: the days that are left lose the % set for them
                                  (also one set by hand), except the maintenance days before a race (unit 018);
                                  without it 400 and nothing changes
Every Balance route sends only totals (no food, no names) and computes each day ONCE per request with the
same `resumen_completo` as /api/dia. Unit 017 also adds `barras` (the 30 days, by day) to /api/peso.

Unit 191: moved here from `web/app.py`.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..nutricion import DESDE_SIEMPRE, media_7_dias
from ..nutricion.balance import (
    NADA, SIN_DIAS, dias_que_quedan, lunes_de, reparto_de_la_semana, semana as semana_balance, semanas, serie,
    texto_reparto,
)
from .comun import cuerpo as _cuerpo, error as _error
from .pantalla import Pantalla

DIAS_GRAFICA_PESO = 30  # the weight chart of the Peso tab (unit 010, R10)
RANGOS_BALANCE = {"4s": 28, "3m": 91, "todo": None}  # unit 017: the 28 or 91 days that end today, or all
AL_REVES = "La fecha de inicio tiene que ser anterior o igual a la de fin"
SIN_PESO = "Ese día no tiene peso apuntado: no se ha cambiado nada. Un peso nuevo se le dice al coach."  # unit 080


def rutas(pantalla: Pantalla) -> list[Route]:
    registro, pesos, ajustes, objetivos = pantalla.registro, pantalla.pesos, pantalla.ajustes, pantalla.objetivos
    hoy = pantalla.hoy

    # -- unit 017: Balance ------------------------------------------------------------------------

    def _primer_dia() -> date | None:
        """The first day with something eaten or a weight (where «Todo» starts)."""
        candidatos = [d for d in (registro.primer_dia(),) if d is not None]
        primer_peso = pesos.entre(DESDE_SIEMPRE, hoy())
        if primer_peso:
            candidatos.append(date.fromisoformat(primer_peso[0]["dia"]))
        return min(candidatos) if candidatos else None

    def _propuesta(resumen: Callable[[date], dict | None], s: dict) -> dict:
        dia_hoy = hoy()
        propuesta = reparto_de_la_semana(s, dias_que_quedan(dia_hoy, s, ajustes),
                                         ajustes.vigentes(dia_hoy).limite_saludable_pct)
        return {**propuesta, "desde": s["desde"], "texto": texto_reparto(propuesta)}

    def _vista_semana(fecha: date, resumen: Callable[[date], dict | None] | None = None) -> dict:
        resumen = resumen or pantalla.resumenes()
        dia_hoy = hoy()
        s = semana_balance(fecha, resumen=resumen)
        es_actual = s["desde"] == lunes_de(dia_hoy).isoformat()
        primer = _primer_dia()
        vista = {**s, "hoy": dia_hoy.isoformat(), "es_actual": es_actual, "vacio": primer is None,
                 "primer_dia": primer.isoformat() if primer else None, "reparto_posible": None,
                 "volver_al_plan": False}
        if es_actual:
            propuesta = _propuesta(resumen, s)
            # unit 018: with everything already spread the button stays, and says so when pressed
            vista["reparto_posible"] = True if propuesta["motivo"] in (None, "ya_repartido") else (
                NADA if propuesta["motivo"] == "nada_que_repartir" else SIN_DIAS)
            quedan = {q["dia"] for q in dias_que_quedan(dia_hoy, s, ajustes) if not q["mantenimiento"]}
            vista["volver_al_plan"] = any(f["dia"] in quedan and f.get("objetivo_origen") == "dia" for f in s["filas"])
        return vista

    async def peso(request: Request) -> Response:
        texto = request.query_params.get("hasta")
        try:
            hasta = date.fromisoformat(texto) if texto else hoy()
        except ValueError:
            return _error(f"Fecha no válida: {texto!r}", 400)
        desde = hasta - timedelta(days=DIAS_GRAFICA_PESO - 1)
        # the 6 days before the window too, so its first days have their 7-day mean
        todos = pesos.entre(desde - timedelta(days=6), hasta)
        medias = []
        for i in range(DIAS_GRAFICA_PESO):
            dia_i = desde + timedelta(days=i)
            media = media_7_dias(todos, dia_i)
            if media is not None:
                medias.append({"dia": dia_i.isoformat(), **media.como_dict()})
        meta = ajustes.vigentes(hasta).objetivo_peso
        barras = (await run_in_threadpool(serie, desde, hasta, resumen=pantalla.resumenes(), pesos=[], hoy=hoy()))["barras"]
        return JSONResponse({
            "hasta": hasta.isoformat(), "dias": DIAS_GRAFICA_PESO,
            "pesos": [{"dia": p["dia"], "kg": p["kg"], "nota": p["nota"]} for p in todos if p["dia"] >= desde.isoformat()],
            "medias": medias,
            "objetivo": {"kg": meta.kg, "fecha": meta.fecha.isoformat()} if meta is not None else None,
            "barras": barras,  # unit 017 (R12): the balance of each of those days, for the chart
        })

    async def cambiar_peso(request: Request) -> Response:
        """Unit 080 (R-223, C-276, C-277): another value for a weight already written down; never a new one (S-74)."""
        try:
            fecha = date.fromisoformat(request.path_params["dia"])
        except ValueError:
            return _error(f"Fecha no válida: {request.path_params['dia']!r}", 400)
        cuerpo = await _cuerpo(request)
        if cuerpo is None or "kg" not in cuerpo:
            return _error("No se ha cambiado nada: falta el peso (kg).", 400)
        try:
            cambiado = pesos.cambiar(fecha, cuerpo["kg"])
        except KeyError:
            return _error(SIN_PESO, 404)
        except ValueError as exc:
            return _error(f"No se ha cambiado nada: {exc}.", 422)
        resumen = await run_in_threadpool(pantalla.dia, fecha)
        return JSONResponse({"peso": cambiado, "resumen": resumen["peso"]})

    async def balance_semana(request: Request) -> Response:
        texto = request.query_params.get("fecha")
        try:
            fecha = date.fromisoformat(texto) if texto else hoy()
        except ValueError:
            return _error(f"Fecha no válida: {texto!r}", 400)
        return JSONResponse(await run_in_threadpool(_vista_semana, fecha))

    def _serie(rango: str | None, fechas: tuple[date, date] | None = None) -> dict:
        """The chart of a range that ends today (`rango`) or between two dates (`fechas`, unit 018)."""
        dia_hoy = hoy()
        primer = _primer_dia()
        objetivo = ajustes.vigentes(dia_hoy).objetivo_peso
        meta = {"kg": objetivo.kg, "fecha": objetivo.fecha.isoformat()} if objetivo else None
        hasta = fechas[1] if fechas else dia_hoy
        vacio: dict[str, Any] = {
            "rango": rango, "vacio": True, "desde": fechas[0].isoformat() if fechas else None,
            "hasta": hasta.isoformat(), "agrupado": "dia", "barras": [], "pesos": [], "medias": [],
            "objetivo": meta, "primer_dia": primer.isoformat() if primer else None}
        if primer is None or hasta < primer:
            return vacio
        if fechas:
            desde = max(primer, fechas[0])
        else:
            dias = RANGOS_BALANCE[rango or "todo"]
            desde = primer if dias is None else max(primer, dia_hoy - timedelta(days=dias - 1))
        datos = serie(desde, hasta, resumen=pantalla.resumenes(), pesos=pesos.entre(desde - timedelta(days=6), hasta),
                      hoy=dia_hoy)
        if fechas and not datos["barras"] and not datos["pesos"]:
            return {**vacio, "desde": desde.isoformat()}
        return {"rango": rango, "vacio": False, **datos, "objetivo": meta, "primer_dia": primer.isoformat()}

    def _fechas_del_grafico(desde_texto: str | None, hasta_texto: str | None) -> tuple[date, date]:
        """Unit 018 (R8): both dates, well written, desde ≤ hasta ≤ today; ValueError says what is wrong."""
        if not desde_texto or not hasta_texto:
            raise ValueError("Faltan las dos fechas: desde y hasta.")
        try:
            desde, hasta = date.fromisoformat(desde_texto), date.fromisoformat(hasta_texto)
        except ValueError:
            raise ValueError(f"Fecha no válida: {desde_texto!r} o {hasta_texto!r}.") from None
        if desde > hasta:
            raise ValueError(f"{AL_REVES}.")
        if hasta > hoy():
            raise ValueError("La fecha de fin no puede ser después de hoy.")
        return desde, hasta

    async def balance_serie(request: Request) -> Response:
        rango = request.query_params.get("rango")
        desde, hasta = request.query_params.get("desde"), request.query_params.get("hasta")
        if desde is not None or hasta is not None:
            if rango is not None:
                return _error("O un rango o dos fechas, no las dos cosas.", 400)
            try:
                fechas = _fechas_del_grafico(desde, hasta)
            except ValueError as exc:
                return _error(str(exc), 400)
            return JSONResponse(await run_in_threadpool(_serie, None, fechas))
        if rango not in RANGOS_BALANCE:
            return _error(f"Rango no válido: {rango!r} (4s, 3m o todo).", 400)
        return JSONResponse(await run_in_threadpool(_serie, rango))

    def _semanas() -> dict:
        dia_hoy = hoy()
        primer = _primer_dia()
        if primer is None:
            return {"hoy": dia_hoy.isoformat(), "semanas": []}
        return {"hoy": dia_hoy.isoformat(),
                "semanas": semanas(primer, dia_hoy, resumen=pantalla.resumenes(), pesos=pesos.entre(primer, dia_hoy))}

    async def balance_semanas(request: Request) -> Response:
        return JSONResponse(await run_in_threadpool(_semanas))

    async def balance_repartir(request: Request) -> Response:
        """Propose (saves nothing) or apply the proposal the athlete looked at, only if it is still the same (R-20)."""
        cuerpo = await _cuerpo(request) or {}
        dia_hoy = hoy()
        resumen = pantalla.resumenes()
        propuesta = _propuesta(resumen, semana_balance(dia_hoy, resumen=resumen))
        if cuerpo.get("aplicar") is not True:
            return JSONResponse({"propuesta": propuesta})
        enviada = cuerpo.get("propuesta")
        if not isinstance(enviada, dict):
            return _error("Falta la propuesta que has mirado: no se ha cambiado nada.", 400)
        if enviada != propuesta:
            return _error("La semana ha cambiado desde la propuesta: mírala otra vez. No se ha cambiado nada.", 409,
                          propuesta=propuesta)
        if not propuesta["dias"]:
            return _error(f"No se ha cambiado nada: {propuesta['texto']}.", 422, propuesta=propuesta)
        for x in propuesta["dias"]:  # unit 018: marked as coming from the spread (R11)
            objetivos.cambiar(date.fromisoformat(x["dia"]), porcentaje=x["nuevo_pct"], repartido=True)
        return JSONResponse({"semana": _vista_semana(dia_hoy), "dia": pantalla.dia(dia_hoy)})

    async def balance_volver(request: Request) -> Response:
        if (await _cuerpo(request) or {}).get("confirmado") is not True:
            return _error("Hay que confirmar antes de volver al plan: no se ha cambiado nada.", 400)
        dia_hoy = hoy()
        s = semana_balance(dia_hoy, resumen=pantalla.resumenes())
        for q in dias_que_quedan(dia_hoy, s, ajustes):
            if q["mantenimiento"]:  # unit 018 (R10): the days before a race stay as they are
                continue
            dia_q = date.fromisoformat(q["dia"])
            actual = objetivos.del_dia(dia_q)
            if actual is not None and actual.get("porcentaje") is not None:
                objetivos.cambiar(dia_q, porcentaje=None)
        return JSONResponse({"semana": _vista_semana(dia_hoy), "dia": pantalla.dia(dia_hoy)})

    return [
        Route("/api/peso", peso),
        Route("/api/peso/{dia}", cambiar_peso, methods=["POST"]),
        Route("/api/balance", balance_serie),
        Route("/api/balance/semana", balance_semana),
        Route("/api/balance/semanas", balance_semanas),
        Route("/api/balance/repartir", balance_repartir, methods=["POST"]),
        Route("/api/balance/volver-al-plan", balance_volver, methods=["POST"]),
    ]
