"""The routes of Hoy and of «Actualizar Garmin», mounted by `crear_app`.

    POST /api/garmin/actualizar   brings today from Garmin with the `tridata sync` sync and returns
                                  today recomputed; 409 if one is running, 502 `motivo` "sesion"/"red",
                                  503 without Garmin credentials. Unit 018: it brings from the day of the last
                                  good sync (at most 45 days), writes down `ok_en` when it ends well, and a 429 is
                                  502 `motivo` "limite"; a failure is not written down (the routine does that)
    GET  /api/hoy                 unit 030 (REC-18): the four cards of Hoy in one answer: `comida` (eaten and what is
                                  left at the marked level, from the same day as /api/dia), `entreno` (today's
                                  activities), `como_llegas` (sleep, resting HR, HRV and its 7-day mean, TSB, each
                                  with its `estado`, `hoy.py`), `garmin_sync` (/api/dia's plus `texto_hora` and the
                                  routine's `motivos`). Unit 080: without the card of the Asistente. Writes nothing new.
                                  Unit 099 (REC-43): `macros` = {hoy, ayer, semanas} of `nutricion.macros.vista` (what
                                  is eaten against the objective of its weight and its hours, and the 8 weeks)
                                  Unit 131 (R-400): `entreno_previsto`, the sessions of today in the plan in course
                                  (not a rest day) with `lectura` of `web/plan_lectura.py` (`partes`, `tira`), `minutos` and
                                  `en_garmin`; [] without any. `entreno_hecho`, `entreno` plus `km`, `ritmo` and
                                  `pulso` (None when Garmin gave none, never 0)
                                  Unit 157 (R-461): `entreno` and `entreno_hecho` without the commutes by bike, and
                                  `movimiento` (`movimiento.del_dia`: Garmin's steps and the commutes, with the kcal
                                  of the line «Movimiento del día» of Nutrición › Día)
                                  Unit 160 (R-489..R-493): `semana_plan` (`web/hoy_semana.py`), Monday to Sunday of
                                  the plan in course with a short name per session (G-92) and, on past days, the
                                  state of Fitness › Plan (G-91). Unit 168 (R-506): `semana_viva`, also «cambiada»,
                                  today's state once done, what was done out of the plan and `titulo`, `planeadas`,
                                  `hechas`, `fuera`, `anterior`, `siguiente`; never null (without a plan, what was
                                  done is out of the plan)
    GET  /api/hoy/semana?lunes=   Unit 168 (R-507): the same for the week before or after (`web/hoy_semana.py`)
                                  Unit 030 (G-48): «Actualizar Garmin» also takes the routine's lock (`sync.lock`
                                  next to the database): with `tridata sync` running it is the same 409 «en_marcha»,
                                  and it brings at least yesterday and today

Unit 191: moved here from `web/app.py`; a failure of «Actualizar Garmin» without a known cause leaves its type in the log.
"""
from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from garminconnect import GarminConnectTooManyRequestsError

from ..garmin_client import GarminAuthError, GarminRateLimitError
from ..hoy import (_deporte_sesion, como_llegas, entreno, entrenos_del_dia, frase_kcal, peso as peso_hoy, proxima_carrera, semana as semana_hoy,
                   texto_sync, zapatillas as zapatillas_hoy)
from ..movimiento import del_dia as movimiento_del_dia
from ..nutricion.macros import objetivo as objetivo_macros, vista as vista_macros
from ..plan import Planes
from ..storage import DataStore
from ..sync import MOTIVOS, SyncEnMarcha, cerrojo_sync
from .comun import error as _error
from .hoy_semana import semana_viva  # unit 168: the week alive
from .pantalla import Pantalla
from .plan_lectura import lectura

log = logging.getLogger(__name__)

FALTA_GARMIN = "Faltan GARMIN_EMAIL / GARMIN_PASSWORD en .env: no puedo traer Garmin."
# unit 016 (R6): a fixed text; the library's exception (it may carry the e-mail) never reaches the screen or the log
SESION_GARMIN = ("La sesión de Garmin ha fallado. Prueba otra vez y, si sigue, revisa GARMIN_EMAIL y "
                 "GARMIN_PASSWORD en .env.")
LIMITE_GARMIN = "Garmin está limitando las peticiones: espera unos minutos y vuelve a probar."  # unit 018 (R3)
EN_MARCHA = "Ya estoy actualizando Garmin: espera a que acabe."
# unit 030 (R-101): the button of Hoy says why with the words of the routine's warning (`sync.MOTIVOS`)
MOTIVOS_BOTON = {"sesion": MOTIVOS["sesion"], "limite": MOTIVOS["limite"], "red": MOTIVOS["conexion"]}


def _ritmo(a: dict) -> str | None:
    """Unit 131 (R-400): «5:00/km» running, «1:55/100 m» swimming, «28,4 km/h» on the bike; None without data."""
    tipo = str(a.get("activity_type") or "")
    segundos = float(a.get("duration_seconds") or 0)
    metros = float(a.get("distance_meters") or 0)
    if not metros or not segundos:
        return None
    if "swim" in tipo:
        por_100 = round(segundos / metros * 100)
        return f"{por_100 // 60}:{por_100 % 60:02d}/100 m"
    if "cycling" in tipo or "biking" in tipo or "ride" in tipo:
        return f"{metros / 1000 / (segundos / 3600):.1f} km/h".replace(".", ",")
    if "run" in tipo:
        por_km = round(float(a.get("avg_pace_seconds_per_km") or segundos / metros * 1000))
        return f"{por_km // 60}:{por_km % 60:02d}/km"
    return None


def _hecho(store: DataStore, dia: date) -> list[dict]:
    """Unit 131 (R-400, C-504): `hoy.entreno` of `dia` plus `km`, `ritmo` and `pulso` (None when Garmin gave none)."""
    actividades, _ = entrenos_del_dia(store, dia)  # unit 157: the same list as `entreno` (zip strict)
    return [{**e, "km": round(float(a["distance_meters"]) / 1000, 1) if a.get("distance_meters") else None,
             "ritmo": _ritmo(a), "pulso": round(float(a["avg_hr"])) if a.get("avg_hr") else None}
            for e, a in zip(entreno(store, dia), actividades, strict=True)]


def _previsto(planes: Planes, dia: date) -> list[dict]:
    """Unit 131 (R-400, C-503, C-505): the sessions of `dia` in the plan in course, without rest days, each with the
    `lectura` of Fitness › Plan (`partes`, `tira`), its minutes (the strip's, an estimate) and whether it is in the
    Garmin; [] without a plan in course or without sessions that day."""
    ident = planes.en_curso(dia)
    if ident is None:
        return []
    salida = []
    for s in planes.sesiones_garmin(ident, dia, dia):
        deporte = _deporte_sesion(s)
        if deporte is None:  # «Descanso»
            continue
        leida = lectura(s["bloques"])
        salida.append({"id": s["id"], "titulo": s["titulo"], "deporte": deporte, **leida,
                       "minutos": round(sum(t["s"] for t in leida["tira"]) / 60) if leida["tira"] else None,
                       "en_garmin": s["garmin_workout_id"] is not None})
    return salida


def rutas(pantalla: Pantalla, actualizar_garmin: Callable[[date], None] | None, carpeta_datos: Path) -> list[Route]:
    """`carpeta_datos`: where `tridata sync` keeps its lock (unit 030, G-48)."""
    pesos, ajustes, registro, store = pantalla.pesos, pantalla.ajustes, pantalla.registro, pantalla.store
    planes, zapatillas, hoy, ahora = pantalla.planes, pantalla.zapatillas, pantalla.hoy, pantalla.ahora
    cerrojo_garmin = threading.Lock()

    async def actualizar(request: Request) -> Response:
        """«Actualizar Garmin»: one at a time; on any failure the saved data stay as they were (R13)."""
        if actualizar_garmin is None:
            return _error(FALTA_GARMIN, 503, motivo="credenciales")
        if not cerrojo_garmin.acquire(blocking=False):
            return _error(EN_MARCHA, 409, motivo="en_marcha")
        try:
            with cerrojo_sync(carpeta_datos):  # unit 030 (G-48): the routine's `tridata sync` neither
                await run_in_threadpool(actualizar_garmin, hoy())
            if store is not None:  # unit 018 (R-90): a good one is written down; a failure, never here
                store.marcar_sync_ok(ahora())
        except SyncEnMarcha:  # unit 030 (R-103): the routine of the morning is syncing
            return _error(EN_MARCHA, 409, motivo="en_marcha")
        except (GarminRateLimitError, GarminConnectTooManyRequestsError):  # unit 018 (R3): a 429, said as such
            return _error(LIMITE_GARMIN, 502, motivo="limite")
        except GarminAuthError:  # its text is not shown nor logged (R6 of unit 016)
            return _error(SESION_GARMIN, 502, motivo="sesion")
        except Exception as exc:  # network, Garmin down, anything else: said, never hidden
            # unit 191 (R4): only its type; its text may carry the e-mail
            log.warning("«Actualizar Garmin» failed: %s", type(exc).__name__)
            return _error("No se ha podido conectar con Garmin. Inténtalo más tarde.", 502, motivo="red")
        finally:
            cerrojo_garmin.release()
        return JSONResponse({"dia": pantalla.dia(hoy())})

    def _hoy() -> dict:
        """Unit 030: the four cards. Comida is today's `pantalla.dia` (the same figures as Nutrición › Día). Unit 120: and what
        «Hoy completa» adds (`hoy.py`)."""
        dia_hoy = hoy()
        resumen = pantalla.dia(dia_hoy)
        marcado = next((m for m in resumen["margenes"] if m.get("objetivo")), None) or next(
            (m for m in resumen["margenes"] if m["nivel"] == resumen["objetivo"]["porcentaje"]), resumen["margenes"][0])
        comida = {"total_kcal": resumen["total_kcal"], "nivel": marcado["nivel"], "queda_kcal": marcado["kcal"],
                  "objetivo_kcal": resumen["barra"]["objetivo_kcal"], "pct": resumen["barra"]["pct"],
                  "planeado_kcal": resumen["planeado_kcal"]}
        garmin_sync = {**resumen["garmin_sync"], "texto_hora": texto_sync(resumen["garmin_sync"]["ok_en"], ahora()),
                       "motivos": MOTIVOS_BOTON}
        sin_garmin = {"sueno": {"estado": "no_ha_llegado", "segundos": None, "puntuacion": None},
                      "pulso_reposo": {"estado": "no_ha_llegado", "valor": None},
                      "hrv": {"estado": "no_ha_llegado", "valor": None, "media_7d": None},
                      "frescura": {"estado": "no_ha_llegado", "valor": None}}
        return {"fecha": dia_hoy.isoformat(), "comida": comida,
                "entreno": entreno(store, dia_hoy) if store is not None else [],
                # unit 167 (R-505, G-88, G-47): what was trained yesterday (the commutes out, kcal None and never 0);
                # None without Garmin data in the app, so Hoy never invents a rest day
                "ayer": ({"fecha": (dia_hoy - timedelta(days=1)).isoformat(),
                          "entreno": entreno(store, dia_hoy - timedelta(days=1))} if store is not None else None),
                # unit 131 (R-400): what the plan foresees today and, once Garmin brings it, what was done
                "entreno_previsto": _previsto(planes, dia_hoy),
                "entreno_hecho": _hecho(store, dia_hoy) if store is not None else [],
                # unit 160 (R-489..R-493): the week of the plan, a short name per session and the marks of 159;
                # unit 168 (R-506): the week alive (also «cambiada» and what was out of the plan), never None
                "semana_plan": semana_viva(planes, store, dia_hoy),
                # unit 157 (R-461): the steps and the commutes by bike, with the kcal of Nutrición › Día
                "movimiento": movimiento_del_dia(resumen["gasto"].get("desglose"),
                                                 (resumen["gasto"].get("desglose") or {}).get("pasos_garmin")),
                # unit 031 (R8): the TSB with the HR of each day in Ajustes, the same as Fitness
                "como_llegas": (como_llegas(store, dia_hoy, limites=ajustes.historial_fc().limites)
                                if store is not None else sin_garmin),
                "garmin_sync": garmin_sync,  # unit 080 (S-27): no card of the Asistente
                # unit 099 (R-276..R-278): the card «Macros», below Comida, and its 8 weeks
                "macros": vista_macros(registro=registro, pesos=pesos, store=store, planes=planes, hoy=dia_hoy),
                # unit 102 (R-289): the shoes with 50 km or less to their cap; [] and Hoy shows nothing of them
                "zapatillas": zapatillas_hoy(zapatillas, dia_hoy),
                # unit 120 (REC-61): the kcal in positive (R-371); the fat in grams, kept out of `macros` because the
                # team's context reads the same `macros` (R-372); the week by sport (R-373), the next race (R-374) and
                # the weight with its trend (R-375)
                "comida_frase": frase_kcal(comida["queda_kcal"]),
                "grasa_objetivo_g": (objetivo_macros(None, 0, comida["objetivo_kcal"])["grasa"]["g_min"]
                                     if comida["objetivo_kcal"] else None),
                "semana": semana_hoy(store, planes, dia_hoy),
                "proxima_carrera": proxima_carrera(planes, dia_hoy),
                "peso": peso_hoy(pesos, dia_hoy)}

    async def ver_hoy(request: Request) -> Response:
        await run_in_threadpool(pantalla.al_dia)
        return JSONResponse(await run_in_threadpool(_hoy))

    return [
        Route("/api/garmin/actualizar", actualizar, methods=["POST"]),
        Route("/api/hoy", ver_hoy),
    ]
