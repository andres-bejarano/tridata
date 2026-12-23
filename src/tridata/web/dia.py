"""The routes of the day (Nutrición › Día), mounted by `crear_app`.

    GET  /api/dia                 the day table, total, expenditure, margins and plan (?fecha=AAAA-MM-DD),
                                  all with the settings in force THAT day, plus the weight block (weight,
                                  7-day mean, basal and projection) and the objective of the day.
                                  Unit 008: the expenditure with Garmin of that day and the planned
                                  training, with its breakdown and warnings; the objective (% of the
                                  day or of the plan, days of delay) and the bar with the healthy limit.
                                  Unit 010: `planeado_kcal` (planned foods with quantity and kcal) and
                                  `con_planeado`, the margins and bar if they were eaten (`simular`)
    POST /api/dia/objetivo        today or a future day: {"fecha"? (today by default), "porcentaje"?, "niveles"?,
                                  "previsto"?: {"actividad_id", "minutos"} | null}; changes `objetivo_dia` of that
                                  day, never the plan (R-16, R-18), and returns it recomputed. Unit 034: a past day
                                  or a date that is not one is 422 and changes nothing. Unit 021: also "pasos"?
                                  (0 to 50,000; null: the default steps of Ajustes). Unit 047: several planned
                                  trainings a day (at most 10), one of these at a time: "previsto_anadir":
                                  {"actividad_id", "minutos"} adds one, "previsto_cambiar": {"posicion", "minutos",
                                  "actividad_id"?} changes that one, "previsto_quitar": posicion removes it (positions
                                  from 0 in `previstos`); "previsto" (object: only that one; null: none) as before.
                                  Unit 171 (R5): `previstos` ends with the ones of the sessions of the plan
                                  (`origen: "plan"`, `sesion_id`), which are changed in Fitness › Plan: changing or
                                  removing one of them, or adding by hand a sport that day has a session of, is 400
    GET  /api/actividades-recientes  activities of the last 14 days, to choose the planned training
    POST /api/simular             {"alimentos": [...]} reviewed list -> margins and bar if eaten, and
                                  how much of each food fits; saves NOTHING (R-17, REC-2)
    POST /api/dia/cerrar          unit 014: «Cerrar el día» {"fecha"?} (today by default, or a past day still
                                  open with something logged; a future day or one with nothing is 422): what
                                  is planned becomes eaten and the food is closed; returns the day
    POST /api/aviso-cierre/N/visto  «Entendido» on the warning of a Garmin correction (marked seen, never
                                  deleted); returns the warnings still pending

Unit 016: every day the screen gets also says `hoy` (today on the server), so the page sees midnight pass.

Unit 018 (R-91): today's day also brings `garmin_sync` = `{ok_en, fallo_en, fallo_motivo, aviso, texto}`
(`sync.aviso_sync` with the clock `ahora`); any other day brings it as null.

Unit 014: today's GET /api/dia first brings the days up to date (`Cierres.al_dia`: closes the food of the past
days, closes with Garmin those it can, looks at the corrections and recalibrates the kcal per step). Every
/api/dia brings `cierre` (state, balance, trail and week, `Cierres.bloque_del_dia`), `avisos_cierre` and, in
`gasto`, `origen` ("garmin" | "estimado"), `estimado_kcal`, `real_kcal` and `calibracion`: a day closed with
Garmin computes its margins, objective and bar with the real expenditure (`gasto.kcal`).

A day with no basal or kcal per step is a 409 (`crear_app`). Unit 191: moved here from `web/app.py`.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..nutricion import Alimento, gramos_que_caben, kcal_previstas, simular
from ..nutricion.margen import cabe_de_receta
from ..nutricion.objetivo_dia import PREVISTOS_MAX
from ..plan.previsto_sesion import deporte_de_previsto
from .comun import cuerpo as _cuerpo, error as _error
from .pantalla import DIAS_RECIENTES, Pantalla


def _fecha_ajustable(valor: Any, hoy: date) -> date | None:
    """Unit 034 (R4): the day whose objective may change, today or one that has not come yet; None otherwise."""
    if not isinstance(valor, str):
        return None
    try:
        fecha = date.fromisoformat(valor)
    except ValueError:
        return None
    return fecha if fecha >= hoy else None


def _actividad_corta(a: dict) -> dict:
    return {"actividad_id": a.get("activity_id"), "fecha": a.get("activity_date"),
            "nombre": a.get("name") or a.get("activity_type"), "tipo": a.get("activity_type"),
            "minutos": round(float(a.get("duration_seconds") or 0) / 60, 1), "kcal": a.get("calories")}


def rutas(pantalla: Pantalla) -> list[Route]:
    hoy, objetivos, cierres, recetario = pantalla.hoy, pantalla.objetivos, pantalla.cierres, pantalla.recetario

    async def dia(request: Request) -> Response:
        texto = request.query_params.get("fecha")
        try:
            fecha = date.fromisoformat(texto) if texto else hoy()
        except ValueError:
            return _error(f"Fecha no válida: {texto!r}", 400)
        if fecha == hoy():
            await run_in_threadpool(pantalla.al_dia)
        return JSONResponse(pantalla.dia(fecha))

    async def cerrar_dia(request: Request) -> Response:
        """«Cerrar el día» (R-24): today or a past day still open; never a future one. Nothing else changes."""
        texto = (await _cuerpo(request) or {}).get("fecha")
        dia_hoy = hoy()
        try:
            fecha = date.fromisoformat(texto) if texto else dia_hoy
        except (TypeError, ValueError):
            return _error(f"Fecha no válida: {texto!r}", 400)
        if fecha > dia_hoy:
            return _error("Ese día aún no ha llegado: no se puede cerrar.", 422)
        try:  # unit 028 (R8): SQLite may wait for the lock; never inside the app's loop
            await run_in_threadpool(cierres.cerrar_comida, fecha, "boton")
        except ValueError as exc:
            return _error(f"No se ha cerrado: {exc}.", 422)
        if fecha < dia_hoy:  # a past day may already have its whole day in Garmin
            await run_in_threadpool(pantalla.al_dia)
        return JSONResponse({"dia": pantalla.dia(fecha)})

    async def aviso_visto(request: Request) -> Response:
        try:
            cierres.marcar_visto(request.path_params["id"])
        except KeyError:
            return _error("Ese aviso ya no está.", 404)
        return JSONResponse({"avisos_cierre": cierres.avisos_pendientes()})

    def _previsto_elegido(actividad_id: Any, minutos: Any) -> dict:
        """A planned training like one of the last 14 days, its kcal scaled to `minutos`. `ValueError` otherwise."""
        actividad = next((a for a in pantalla.recientes() if a.get("activity_id") == actividad_id), None)
        if actividad is None:
            raise ValueError(f"solo puedes elegir un entreno de los últimos {DIAS_RECIENTES} días")
        kcal = kcal_previstas(actividad, minutos)
        return {**_actividad_corta(actividad), "minutos": minutos, "kcal": kcal}

    def _posicion(valor: Any, lista: list) -> int:
        if isinstance(valor, bool) or not isinstance(valor, int) or not 0 <= valor < len(lista):
            raise ValueError(f"no hay entreno previsto en la posición {valor!r}")
        return valor

    def _no_del_plan(previsto: dict) -> dict:
        """Unit 171 (R5): the planned training of a session is changed in its session, never here."""
        if previsto.get("origen") == "plan":
            raise ValueError(f"«{previsto.get('nombre') or 'ese entreno'}» sale de la sesión del plan: se cambia o se "
                             "quita en Fitness › Plan")
        return previsto

    def _sin_sesion(fecha: date, previsto: dict) -> dict:
        """Unit 171 (R5, R-526): a planned training by hand of a sport that day already has in the plan is not saved."""
        sesion = objetivos.sesion_del_deporte(fecha, deporte_de_previsto(previsto))
        if sesion is not None:
            raise ValueError(f"ese día ya tiene «{sesion['titulo']}» en el plan, que cuenta su entreno previsto: "
                             "cámbiala en Fitness › Plan")
        return previsto

    def _previstos_por_posicion(fecha: date, campos: dict) -> None:
        """Unit 047: `previsto_anadir`, `previsto_cambiar` or `previsto_quitar` -> the whole list in `previstos`.

        One at a time (and not with the old `previsto`); `ValueError` says what is wrong and changes nothing."""
        if "previstos" in campos:  # their kcal are always computed here, never taken from the body
            raise ValueError("los entrenos previstos se añaden, cambian o quitan de uno en uno")
        claves = [c for c in ("previsto", "previsto_anadir", "previsto_cambiar", "previsto_quitar") if c in campos]
        if len(claves) > 1:
            raise ValueError("los entrenos previstos se cambian de uno en uno")
        if not claves or claves[0] == "previsto":
            return
        clave = claves[0]
        valor = campos.pop(clave)
        lista = list((objetivos.del_dia(fecha) or {}).get("previstos") or [])
        if clave == "previsto_quitar":
            _no_del_plan(lista[_posicion(valor, lista)])
            lista.pop(valor)
        elif not isinstance(valor, dict):
            raise ValueError("el entreno previsto tiene que ser un objeto")
        elif clave == "previsto_anadir":
            if len([p for p in lista if p.get("origen") != "plan"]) >= PREVISTOS_MAX:
                raise ValueError(f"como mucho {PREVISTOS_MAX} entrenos previstos en un día")
            lista.append(_sin_sesion(fecha, _previsto_elegido(valor.get("actividad_id"), valor.get("minutos"))))
        else:
            i = _posicion(valor.get("posicion"), lista)
            actual = _no_del_plan(lista[i])
            otra = valor.get("actividad_id")
            if otra is not None and otra != actual.get("actividad_id"):
                lista[i] = _previsto_elegido(otra, valor.get("minutos"))
            elif any(a.get("activity_id") == actual.get("actividad_id") for a in pantalla.recientes()):
                lista[i] = _previsto_elegido(actual.get("actividad_id"), valor.get("minutos"))
            else:  # its activity is older than 14 days by now: scaled from what was saved
                guardada = {"duration_seconds": float(actual["minutos"]) * 60, "calories": actual["kcal"]}
                lista[i] = {**actual, "minutos": valor.get("minutos"),
                            "kcal": kcal_previstas(guardada, valor.get("minutos"))}
        campos["previstos"] = lista

    async def cambiar_objetivo(request: Request) -> Response:
        """The %, levels and planned training of today or a future day (unit 034); checked first, so a bad value
        changes nothing (R6)."""
        cuerpo = await _cuerpo(request)
        if not cuerpo:
            return _error("No hay nada que cambiar en el objetivo de hoy.", 400)
        campos = dict(cuerpo)
        dia_hoy = hoy()
        fecha = _fecha_ajustable(campos.pop("fecha"), dia_hoy) if "fecha" in campos else dia_hoy
        if fecha is None:  # unit 034 (R4): a past day or a date that is not one
            return _error("No se ha cambiado nada: solo se puede ajustar hoy o un día que aún no ha llegado.", 422)
        if not campos:
            return _error("No hay nada que cambiar en el objetivo del día.", 400)
        try:
            if isinstance(campos.get("previsto"), dict):
                campos["previsto"] = _sin_sesion(fecha, _previsto_elegido(campos["previsto"].get("actividad_id"),
                                                                          campos["previsto"].get("minutos")))
            _previstos_por_posicion(fecha, campos)
        except ValueError as exc:
            return _error(f"No se ha cambiado nada: {exc}.", 400)
        try:
            guardado = objetivos.cambiar(fecha, **campos)
        except ValueError as exc:
            return _error(f"No se ha cambiado nada: {exc}.", 400)
        return JSONResponse({"objetivo_dia": guardado, "dia": pantalla.dia(fecha)})

    async def actividades_recientes(request: Request) -> Response:
        recientes = sorted(pantalla.recientes(), key=lambda a: (a.get("activity_date") or "", a.get("activity_id") or ""),
                           reverse=True)
        return JSONResponse({"dias": DIAS_RECIENTES, "actividades": [_actividad_corta(a) for a in recientes]})

    def _kcal_100g_de_receta(crudo: dict, nombre: str) -> float | None:
        """The kcal per 100 g of the saved recipe of a card: the one chosen (`guardado: {tipo, id}`) or, dictated,
        the one with that name; None if it is not a saved recipe or it is not weighed."""
        elegido = crudo.get("guardado")
        ident = elegido.get("id") if isinstance(elegido, dict) and elegido.get("tipo") == "receta" else None
        if isinstance(ident, bool) or not isinstance(ident, int):
            objetivo = recetario._objetivo(nombre)
            if objetivo is None or objetivo[0] != "receta":
                return None
            ident = objetivo[1]["id"]
        try:
            return recetario.para_apuntar("receta", ident, 100, "g")["kcal"]
        except (KeyError, ValueError):
            return None

    async def simular_lista(request: Request) -> Response:
        """The reviewed list, not yet confirmed: how the day would be if eaten. Writes nothing (REC-2)."""
        crudos = (await _cuerpo(request) or {}).get("alimentos")
        if not isinstance(crudos, list):
            return _error("Los alimentos tienen que ser una lista.", 400)
        try:
            alimentos = [Alimento.desde_dict(a) for a in crudos]
        except ValueError as exc:
            return _error(f"No se puede simular: {exc}.", 400)
        dia_hoy = hoy()
        resumen = pantalla.dia(dia_hoy)
        cuenta = [a for a in alimentos if a.dia == dia_hoy and not a.pendiente_cantidad and a.kcal is not None]
        kcal_lista = round(sum(a.kcal or 0 for a in cuenta), 1)
        margen = resumen["barra"]["objetivo_kcal"] - resumen["total_kcal"]
        caben = []
        for i, a in enumerate(alimentos):
            if a.cantidad is None or a.kcal is None:
                caben.append({"nombre": a.nombre, "cantidad": None, "unidad": a.unidad,
                              "texto": "sin cantidad o kcal: no se puede calcular"})
                continue
            if a.unidad == "receta":  # bug 024: a fraction of a recipe, said in grams and kcal (or kcal)
                cabe = cabe_de_receta(margen, a.nombre, _kcal_100g_de_receta(crudos[i], a.nombre))
                caben.append({"nombre": a.nombre, **cabe})
                continue
            cabe = gramos_que_caben(margen, a.kcal, a.cantidad)
            unidad = a.unidad or "g"
            texto = cabe["texto"] if not cabe["cantidad"] else f"te caben {cabe['cantidad']} {unidad} de {a.nombre}"
            caben.append({"nombre": a.nombre, "cantidad": cabe["cantidad"], "unidad": unidad, "texto": texto})
        return JSONResponse({"kcal_lista": kcal_lista, **simular(resumen, kcal_lista), "caben": caben,
                             "antes": {"margenes": resumen["margenes"], "barra": resumen["barra"]}})

    return [
        Route("/api/dia", dia),
        Route("/api/dia/objetivo", cambiar_objetivo, methods=["POST"]),
        Route("/api/dia/cerrar", cerrar_dia, methods=["POST"]),
        Route("/api/aviso-cierre/{id:int}/visto", aviso_visto, methods=["POST"]),
        Route("/api/actividades-recientes", actividades_recientes),
        Route("/api/simular", simular_lista, methods=["POST"]),
    ]
