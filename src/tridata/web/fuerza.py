"""The gym in the app (unit 162, REC-81 of `apuntar-fuerza`: R-470..R-477, R-499, R-500, G-89, G-90), mounted by
`crear_app`.

    GET  /api/fuerza/sesion?dia=AAAA-MM-DD[&actividad=ID]   the session of strength of that day: what Garmin brought
                (name, hour, minutes, HR, kcal) or «sin actividad de Garmin», the sessions of strength of that day (to
                choose), what the plan in course foresaw (its gym sessions), what was written down, each exercise with
                its text, load, label against the time before (R9), «‹ última» and mini chart, who wrote it, and the
                figures (R1). 400 a day badly written or to come; 404 an activity that is not of strength that day
    POST /api/fuerza/sesion  {dia, actividad?, ejercicios}: saved at once with origin «tú» (G-89: only what the team
                writes goes through Andrés' «sí»), the whole record of that session replaced; an empty list removes it.
                The session as the GET. 400 with the reason (and `indice`, the exercise) and nothing saved; 409
                {error, elegir} with two sessions of strength that day and none chosen (R4)
    GET  /api/fuerza/ultima?antes=AAAA-MM-DD   the last session written down before that day (R3); null without any
    GET  /api/fuerza/nombres[?antes=]          the names used, each with its last time (R8, «‹ última»)
    GET  /api/fuerza/ejercicio?nombre=         its progression (R6/R7); 404 if it was never done
    GET  /api/fuerza/dias?desde=&hasta=        per day, what was done in short lines, the session it goes to and whether
                the plan in course has gym that day (R5); 62 days at most
    GET  /api/fuerza/resumen                   «Cómo vas este mes» and «Esta semana» of the computer (R10)

Reading never creates the tables (`fuerza.*_sin_crear`, `mode=ro`: R12, trap of the 082); only «Guardar» does.
Behind the middleware `Origen` of the app, as every write. `fuerza.py`, `web/plan.py` and `hoy.py` are only read.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from .. import fuerza_vista as vista
from ..fuerza import (ANDRES, ErrorFuerza, Fuerza, dia_de, leer_sin_crear, ligada_al_leer, normal, quien,
                      resolver_sesion, sesiones_de_fuerza, texto_fila, ultimas_sin_crear, validar)
from ..hoy import _deporte_sesion

log = logging.getLogger(__name__)

NADA = "Aún no has apuntado nada de fuerza."
NADA_SESION = "Aún no has apuntado nada de esta sesión."
SIN_GARMIN = "Sin actividad de Garmin todavía: se ligará sola cuando llegue"
ELIGE = "Hay varias sesiones de fuerza de Garmin ese día: elige cuál es."
NO_ES = "Esa actividad no es una sesión de fuerza de Garmin de ese día."
FECHA_MAL = "La fecha «{}» no se entiende: escríbela AAAA-MM-DD."
MAX_DIAS = 62
DESDE_SIEMPRE = date(2000, 1, 1)
NUMEROS = {2: "dos", 3: "tres", 4: "cuatro"}


class NoEsta(LookupError):
    """A 404 with its text."""


def _hora(a: dict[str, Any]) -> str | None:
    """«18:40» from Garmin's `start_time_local` («2026-12-14T18:40:00» or with a space)."""
    momento = str(a.get("start_time_local") or "").replace(" ", "T")
    return momento.split("T", 1)[1][:5] if "T" in momento else None


def _garmin(a: dict[str, Any]) -> dict[str, Any]:
    return {"actividad_id": str(a["activity_id"]), "nombre": a.get("name") or "Fuerza",
            "minutos": round(float(a.get("duration_seconds") or 0) / 60),
            "pulso": round(float(a["avg_hr"])) if a.get("avg_hr") else None,
            "kcal": round(float(a["calories"])) if a.get("calories") else None, "hora": _hora(a)}


def _corta(a: dict[str, Any]) -> dict[str, Any]:
    g = _garmin(a)
    return {k: g[k] for k in ("actividad_id", "nombre", "hora", "minutos")}


def _fecha(valor: Any) -> date:
    try:
        if not isinstance(valor, str):
            raise ValueError(valor)
        return date.fromisoformat(valor.strip())
    except ValueError:
        raise ErrorFuerza(FECHA_MAL.format(valor)) from None


def rutas(store: Any, db_path: Path | str, planes: Any, hoy: Callable[[], date],
          ahora: Callable[[], datetime]) -> list[Route]:
    db = Path(db_path)

    def leer(hasta: date | None = None) -> dict[str, Any] | None:
        dia = hoy()
        return leer_sin_crear(db, dia, DESDE_SIEMPRE, max(hasta or dia, dia))

    def gimnasio_del_plan(desde: date, hasta: date) -> list[dict[str, Any]]:
        """The gym sessions of the plan in course (as Hoy reads them, `hoy._deporte_sesion`)."""
        ident = planes.en_curso(hoy())
        if ident is None:
            return []
        return [s for s in planes.sesiones_garmin(ident, desde, hasta) if _deporte_sesion(s) == "gimnasio"]

    def ejercicio(e: dict[str, Any], registros: list[dict[str, Any]], r: dict[str, Any]) -> dict[str, Any]:
        previas = vista.anteriores(registros, e["nombre"], r["dia"], r["id"])
        hecha = next((p for p in previas if not p.get("no_hecho")), None)
        series, kg = vista.partes_series(e)
        return {"nombre": e["nombre"], "series": e["series"], "peso_corporal": e["peso_corporal"],
                "no_hecho": e["no_hecho"], "nota": e["nota"], "texto": texto_fila(e), "series_texto": series,
                "kg_texto": kg, "carga": vista.carga(e), "volumen_kg": vista.volumen_kg(e),
                "comparado": vista.comparar(e, previas), "ultima": vista.corto(hecha) if hecha else None,
                "mini": vista.mini(e, previas)}

    def sesion(dia: date, pedida: str | None) -> dict[str, Any]:
        leido = leer()
        registros = leido["registros"] if leido else []
        del_dia = [r for r in registros if r["dia"] == dia.isoformat()]
        sesiones = sesiones_de_fuerza(store, dia, dia)
        if pedida is not None and not any(str(s["activity_id"]) == pedida for s in sesiones):
            raise NoEsta(NO_ES)
        ligadas = {str(r["activity_id"]) for r in del_dia if r["activity_id"]}
        vinculos = [(r, *ligada_al_leer(r, sesiones, ligadas)) for r in del_dia]
        if pedida is None and len(sesiones) == 1:
            pedida = str(sesiones[0]["activity_id"])
        actividad = pedida
        registro = next((r for r, ident, _ in vinculos if ident == actividad), None)
        aviso = None
        if actividad is None:
            registro = next((r for r, ident, _ in vinculos if ident is None), None)
            aviso = SIN_GARMIN if not sesiones else ELIGE
        a = next((s for s in sesiones if str(s["activity_id"]) == actividad), None)
        garmin = _garmin(a) if a else None
        titulo = "Fuerza" if not garmin or normal(garmin["nombre"]) == "fuerza" else f"Fuerza · {garmin['nombre']}"
        if garmin:
            kcal = f" y {garmin['kcal']} kcal" if garmin["kcal"] else ""
            fuente = f"Tiempo, pulso{kcal}, de Garmin. Series y volumen (kg × reps), de lo que apuntaste."
        else:
            fuente = "Series y volumen (kg × reps), de lo que apuntaste."
        previsto = [{"titulo": s["titulo"], "texto": " · ".join(str(b) for b in s["bloques"])}
                    for s in gimnasio_del_plan(dia, dia)]
        ejercicios = [ejercicio(e, registros, registro) for e in registro["ejercicios"]] if registro else []
        return {
            "dia": dia.isoformat(), "dia_texto": vista.dia_largo(dia),
            "fecha_hora": vista.dia_largo(dia) + (f" · {garmin['hora']}" if garmin and garmin["hora"] else ""),
            "titulo": titulo, "garmin": garmin, "actividad": actividad, "sin_garmin": not sesiones,
            "aviso_garmin": aviso, "sesiones": [_corta(s) for s in sesiones], "previsto": previsto,
            "registro": None if registro is None else {k: registro[k] for k in ("id", "dia", "activity_id", "origen",
                                                                                 "papel")},
            "quien": None if registro is None else ("apuntado por ti" if registro["origen"] == ANDRES
                                                    else f"apuntado por {quien(registro)}"),
            "ejercicios": ejercicios, "cifras": vista.cifras(registro or {"ejercicios": []}), "fuente": fuente,
            "vacio": None if registro else (NADA if leido is None else NADA_SESION),
            "hay_ultima": any(r["dia"] < dia.isoformat() and r["ejercicios"] for r in registros),
        }

    def error(texto: str, estado: int, **mas: Any) -> JSONResponse:
        return JSONResponse({"error": texto, **mas}, status_code=estado)

    async def ver_sesion(request: Request) -> Response:
        q = request.query_params
        try:
            dia = dia_de(q.get("dia"), hoy())
            return JSONResponse(await run_in_threadpool(sesion, dia, q.get("actividad") or None))
        except ErrorFuerza as exc:
            return error(str(exc), 400)
        except NoEsta as exc:
            return error(str(exc), 404)

    def guardar(cuerpo: dict[str, Any]) -> dict[str, Any] | JSONResponse:
        dia = dia_de(cuerpo.get("dia"), hoy())
        ejercicios = cuerpo.get("ejercicios")
        if isinstance(ejercicios, list):
            for i, e in enumerate(ejercicios):
                try:
                    validar([e])
                except ErrorFuerza as exc:
                    return error(str(exc), 400, indice=i)
        validar(ejercicios)
        sesiones = sesiones_de_fuerza(store, dia, dia)
        actividad = cuerpo.get("actividad")
        if actividad in (None, "") and len(sesiones) >= 2:
            return error(f"¿Cuál de las {NUMEROS.get(len(sesiones), len(sesiones))}?", 409,
                         elegir=[_corta(s) for s in sesiones])
        activity_id = resolver_sesion(dia, actividad, sesiones)
        Fuerza(db).guardar(dia, activity_id, ejercicios, ahora(), origen=ANDRES)
        log.info("strength saved from the app")
        return sesion(dia, activity_id)

    async def guardar_sesion(request: Request) -> Response:
        try:
            cuerpo = await request.json()
        except ValueError:
            cuerpo = None
        if not isinstance(cuerpo, dict):
            return error("Manda {dia, ejercicios}.", 400)
        try:
            hecho = await run_in_threadpool(guardar, cuerpo)
        except ErrorFuerza as exc:
            return error(str(exc), 400)
        return hecho if isinstance(hecho, Response) else JSONResponse(hecho)

    def ultima(antes: date) -> dict[str, Any] | None:
        leido = leer()
        for r in leido["registros"] if leido else []:
            if r["dia"] < antes.isoformat() and r["ejercicios"]:
                return {"dia": r["dia"], "dia_texto": vista.dia_corto(r["dia"]),
                        "ejercicios": [{k: e[k] for k in ("nombre", "series", "peso_corporal", "no_hecho", "nota")}
                                       | {"ultima": vista.corto(e)} for e in r["ejercicios"]]}
        return None

    async def ver_ultima(request: Request) -> Response:
        try:
            antes = _fecha(request.query_params.get("antes"))
        except ErrorFuerza as exc:
            return error(str(exc), 400)
        return JSONResponse(await run_in_threadpool(ultima, antes))

    def nombres(antes: date | None) -> dict[str, Any]:
        leido = leer()
        if leido is None:
            return {"nombres": []}
        salida = []
        for nombre in leido["nombres"]:
            previas = vista.anteriores(leido["registros"], nombre, (antes or date.max).isoformat(), None)
            hecha = next((p for p in previas if not p.get("no_hecho")), None)
            salida.append({"nombre": nombre, "ultima": vista.corto(hecha) if hecha else None})
        return {"nombres": salida}

    async def ver_nombres(request: Request) -> Response:
        try:
            antes = _fecha(request.query_params["antes"]) if request.query_params.get("antes") else None
        except ErrorFuerza as exc:
            return error(str(exc), 400)
        return JSONResponse(await run_in_threadpool(nombres, antes))

    def progresion(nombre: str) -> dict[str, Any]:
        if leer() is None:
            raise NoEsta(NADA)
        hecho = vista.progresion(ultimas_sin_crear(db, nombre))
        if hecho is None:
            raise NoEsta(f"Aún no has hecho nunca «{' '.join(nombre.split())}».")
        return hecho

    async def ver_ejercicio(request: Request) -> Response:
        nombre = request.query_params.get("nombre") or ""
        if not nombre.strip():
            return error("Di el nombre del ejercicio.", 400)
        try:
            return JSONResponse(await run_in_threadpool(progresion, nombre))
        except NoEsta as exc:
            return error(str(exc), 404)

    def dias(desde: date, hasta: date) -> dict[str, Any]:
        leido = leer_sin_crear(db, hoy(), desde, hasta)
        registros = leido["registros"] if leido else []
        sesiones = sesiones_de_fuerza(store, desde, hasta)
        gimnasio = {s["fecha"] for s in gimnasio_del_plan(desde, hasta)}
        salida = {}
        for i in range((hasta - desde).days + 1):
            dia = (desde + timedelta(days=i)).isoformat()
            del_dia = sorted((r for r in registros if r["dia"] == dia), key=lambda r: r["id"])
            de_garmin = [s for s in sesiones if str(s["activity_date"]) == dia]
            ligadas = {str(r["activity_id"]) for r in del_dia if r["activity_id"]}
            actividad = ligada_al_leer(del_dia[0], de_garmin, ligadas)[0] if del_dia else None
            salida[dia] = {"lineas": [{"texto": texto_fila(e), "no_hecho": e["no_hecho"]}
                                      for r in del_dia for e in r["ejercicios"]],
                           "actividad": actividad, "gimnasio": dia in gimnasio}
        return {"hoy": hoy().isoformat(), "dias": salida}

    async def ver_dias(request: Request) -> Response:
        q = request.query_params
        try:
            desde, hasta = _fecha(q.get("desde")), _fecha(q.get("hasta"))
        except ErrorFuerza as exc:
            return error(str(exc), 400)
        if desde > hasta or (hasta - desde).days >= MAX_DIAS:
            return error(f"Pide de 1 a {MAX_DIAS} días, «desde» antes que «hasta».", 400)
        return JSONResponse(await run_in_threadpool(dias, desde, hasta))

    def resumen() -> dict[str, Any]:
        dia = hoy()
        lunes = dia - timedelta(days=dia.weekday())
        previstas = len(gimnasio_del_plan(lunes, lunes + timedelta(days=6)))
        leido = leer()
        registros = leido["registros"] if leido else []
        return {"mes": vista.mes(registros, dia), "semana": vista.semana(registros, previstas, dia),
                "aviso": NADA if leido is None else None}

    async def ver_resumen(request: Request) -> Response:
        return JSONResponse(await run_in_threadpool(resumen))

    return [Route("/api/fuerza/sesion", ver_sesion), Route("/api/fuerza/sesion", guardar_sesion, methods=["POST"]),
            Route("/api/fuerza/ultima", ver_ultima), Route("/api/fuerza/nombres", ver_nombres),
            Route("/api/fuerza/ejercicio", ver_ejercicio), Route("/api/fuerza/dias", ver_dias),
            Route("/api/fuerza/resumen", ver_resumen)]


__all__ = ["rutas"]
