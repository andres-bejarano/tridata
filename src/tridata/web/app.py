"""Starlette app: the day page and its JSON routes.

    GET  /                        the page (static HTML + JS modules + CSS)
    GET  /sw.js                   the service worker, at the root so it serves the page offline (unit 006)
    GET  /ajustes                 the settings page
    GET  /api/coach               unit 080 (R-224): «Lo que ha hecho el coach», the last 20 changes made from the PC
                                  (the conversation «Desde el PC»), newest first; read only

Unit 191: the rest of the JSON routes live in one module per domain, each with its `rutas(...)` and its documentation:
`web/dia.py` (the day, its objective, closing it), `web/alimentos.py`, `web/suplementacion.py`, `web/balance.py` (Balance
and Peso), `web/ajustes.py`, `web/hoy.py` (Hoy and «Actualizar Garmin»), `web/fitness.py`, and:
    GET  /api/plan*               unit 040 (REC-22): Fitness › Plan, the routes of `web/plan.py` (the plan of the
                                  current objective, its weeks and downloading the .md; unit 080: importing it is
                                  the coach's)
    GET  /api/calendario*         unit 043 (REC-27): Ajustes › Google Calendar, the routes of `web/calendario.py`
                                  (connect once; every planned session of the plan in course, an all-day event of
                                  «TriData»); the pass also runs at start and every 10 minutes, in its own thread,
                                  and (unit 062) right after a good answer of what changes the plan or «Actualizar
                                  Garmin»; POST /api/calendario/desconectar withdraws the permission
    GET  /api/zapatillas*         unit 102 (REC-46 of `ver-fitness`): Fitness › Zapatillas, the routes of
    GET  /api/strava*             `web/zapatillas.py`: each shoe in use with its km, cap and what is left (from Strava
                                  or said by the athlete, with its date), changing its km or its cap, and Ajustes › Strava
                                  (connect once: then the daily routine reads it, `tridata strava`). /api/hoy also
                                  brings `zapatillas`: the shoes with 50 km or less to their cap, [] when none
    GET  /api/recetas             unit 011, the Recetas tab (web/recetas.py): recipes with their versions,
    POST /api/recetas[/N[/version|/borrar]]   fixed foods and pots; new recipe or batch, correct the one
    POST /api/fijos[/N[/borrar]]  in use, choose a batch, delete with {"confirmado": true}; add, change and
    POST /api/ollas[/N[/borrar]]  delete fixed foods and pots
    POST /api/recetas/N/apuntar   unit 013: {"cantidad": n} of that recipe or fixed food, logged today as eaten;
                                  unit 019: optional "unidad" ("receta": a fraction of the recipe)
    POST /api/fijos/N/apuntar     with the kcal worked out on the server with what is saved (R-57)

What several domains share is in `web/pantalla.py` (`Pantalla`), built here and given to each one.

Unit 080 (P-20261105-cf32bea5, S-5): the app calls no AI. Gone are the box to write or dictate (/api/interpretar,
/api/dictado, /api/confirmar), the cards of the assistant (/api/asistente/*), the Asistente's conversations
(/api/conversaciones*, /api/equipo, /api/rutas) and importing a plan (/api/plan/importar, /api/plan/confirmar): all
that is asked to the coach (Claude Code on the PC, `mcp_server.py`), which uses the same mechanisms underneath. The
conversations, cards and transcriptions already saved stay in the base (R10). The card of the watch («Mandar al
reloj») is confirmed or discarded with the routes of `web/plan_reloj.py`.

A day with no basal or kcal per step is a 409, in any route.
"""
from __future__ import annotations

import os
import threading
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import FileResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from ..nutricion import Ajustes, Cierres, ObjetivosDia, Recetario, RegistroComidas, RegistroPeso
from ..nutricion.asistente import Contexto as ContextoAsistente
from ..nutricion.dia import FaltanAjustes
from ..nutricion.objetivo_dia import DIAS_RECIENTES as DIAS_RECIENTES  # still importable from here
from ..nutricion.suplementacion import Suplementacion
from ..umbral import Propuestas
from ..storage import DataStore
from ..conversaciones import Conversaciones
from ..plan import Planes
from ..plan.previsto_sesion import ObjetivosConPlan
from ..calendario import Calendario
from ..strava import Strava
from ..zapatillas import Zapatillas
from .ajustes import rutas as rutas_ajustes
from .alimentos import rutas as rutas_alimentos
from .balance import rutas as rutas_balance
from .cabeceras import Cabeceras
from .calendario import Despertar, Sincronizacion, rutas as rutas_calendario
from .comun import error as _error
from .conversaciones import rutas_coach
from .dia import rutas as rutas_dia
from .escritorio import rutas as rutas_escritorio  # unit 140: TriData on the computer
from .fitness import rutas as rutas_fitness
from .fuerza import rutas as rutas_fuerza  # unit 162: the gym in the app
from .hoy import rutas as rutas_hoy
from .hoy_semana import rutas as rutas_hoy_semana  # unit 168: the week alive
from .movimiento import rutas as rutas_movimiento  # unit 157: «Fue entrenamiento» / «Fue desplazamiento»
from .origen import Origen
from .pantalla import Pantalla
from .plan import rutas as rutas_plan
from .recetas import rutas as rutas_recetas
from .suplementacion import rutas as rutas_suplementacion
from .zapatillas import rutas as rutas_zapatillas

ESTATICOS = Path(__file__).parent / "static"


def crear_app(
    registro: RegistroComidas, interprete: Any, ajustes: Ajustes, hoy: Callable[[], date] = date.today, *,
    pesos: RegistroPeso | None = None, objetivos: ObjetivosDia | None = None,
    store: DataStore | None = None, actualizar_garmin: Callable[[date], None] | None = None,
    recetario: Recetario | None = None, cierres: Cierres | None = None,
    ahora: Callable[[], datetime] = datetime.now, conversador: Any = None,
    ordenador_plan: Any = None, calendario: Calendario | None = None,
    strava: Strava | None = None, zapatillas: Zapatillas | None = None,
) -> Starlette:
    """Unit 080 (R6): the app calls no AI. Unit 083: `interprete` (positional), `conversador` and `ordenador_plan` are
    IGNORED and only still accepted because tests outside that unit pass them (see its `hallazgos.md`); there is no
    AI module left to give them.

    Every day is computed with `ajustes.vigentes(that day)`: no expenditure config is fixed at start.
    Weights and objectives of the day live in the same SQLite as `registro` unless given.
    `store` is the Garmin data (`DataStore`); without it every day has no Garmin data.
    `actualizar_garmin(dia)` brings that day from Garmin (the «Actualizar Garmin» button); without
    it the button says the Garmin credentials are missing.
    `recetario` holds the recipes, fixed foods and pots (unit 011); by default, in the same SQLite.
    `cierres` is the close of the day (unit 014); by default, in the same SQLite with these settings and `store`.
    `ahora` is the clock of the Garmin warning and of the sync record (unit 018).
    Unit 040: the plans live in the same SQLite (`plan.Planes`) and their routes are `web/plan.py`.
    Unit 043: `calendario` is Google Calendar (by default the token next to the database, `google-token.json`, and the
    client's JSON where TRIDATA_GOOGLE_CLIENTE says); without a token nothing talks to Google.
    Unit 102: `strava` is Strava (the token next to the database, `strava-token.json`, and the client's JSON where
    TRIDATA_STRAVA_CLIENTE says), only for «Conectar Strava» and its first read; `zapatillas` the shoes, in the same
    SQLite by default (its tables created here, at start).
    """
    recetario = recetario or Recetario(registro.db_path)
    pesos = pesos or RegistroPeso(registro.db_path)
    # unit 040/021: the plans live in the same SQLite (before the objectives: unit 171 reads their sessions)
    planes = Planes(registro.db_path)
    # unit 171 (R-522, G-97): every day read with the planned trainings of the sessions of the plan
    if not isinstance(objetivos, ObjetivosConPlan):
        objetivos = ObjetivosConPlan(objetivos._db_path if objetivos is not None else registro.db_path, planes, store,
                                     hoy)
    cierres = cierres or Cierres(registro.db_path, ajustes=ajustes, pesos=pesos, objetivos=objetivos, store=store,
                                 registro=registro)
    carpeta_datos = Path(registro.db_path).parent  # unit 030: where `tridata sync` keeps its lock (G-48)

    # unit 021: what the cards read and change, the same repositories as the screens by hand (`planes`, above); unit
    # 080: only the card of the watch is confirmed in the app now (`web/plan_reloj.py`); the coach makes the rest from the PC
    # unit 043: the sessions of the plan in Google Calendar, a pass at start and every 10 minutes (`ciclo`)
    if calendario is None:
        cliente = os.environ.get("TRIDATA_GOOGLE_CLIENTE", "").strip()
        calendario = Calendario(registro.db_path, carpeta_datos / "google-token.json",
                                str(Path(cliente).expanduser()) if cliente else None)
    sincronizacion = Sincronizacion(calendario, planes, hoy, ahora, store)
    # unit 102: the shoes and Strava; Strava is only read when connecting (the routine reads it every day)
    zapatillas = zapatillas or Zapatillas(registro.db_path)
    if strava is None:
        cliente_strava = os.environ.get("TRIDATA_STRAVA_CLIENTE", "").strip()
        strava = Strava(carpeta_datos / "strava-token.json",
                        str(Path(cliente_strava).expanduser()) if cliente_strava else None)
    asistente = ContextoAsistente(registro=registro, objetivos=objetivos, ajustes=ajustes, pesos=pesos,
                                  recetario=recetario, hoy=hoy, store=store, cierres=cierres, planes=planes,
                                  recientes=lambda: pantalla.recientes())

    # unit 080 (R-224): the conversation «Desde el PC», only read (what the coach has done)
    conversaciones = Conversaciones(registro.db_path)
    # unit 082 (REC-34): the doses of the day, the milk of the coffees and the hours of the sections, apart from the foods
    suplementacion = Suplementacion(registro.db_path)
    # unit 191: what several domains share, given to the routes of each one
    pantalla = Pantalla(registro=registro, pesos=pesos, ajustes=ajustes, objetivos=objetivos, store=store,
                        recetario=recetario, cierres=cierres, suplementacion=suplementacion, planes=planes,
                        zapatillas=zapatillas, hoy=hoy, ahora=ahora)
    propuestas = Propuestas(store.db_path if store is not None else registro.db_path)  # unit 096: next to Garmin's

    async def faltan_ajustes(request: Request, exc: Exception) -> Response:
        return _error(f"{exc} Ponlos en Ajustes.", 409)

    async def pagina(request: Request) -> Response:
        return FileResponse(ESTATICOS / "index.html")

    async def pagina_ajustes(request: Request) -> Response:
        return FileResponse(ESTATICOS / "ajustes.html")

    async def service_worker(request: Request) -> Response:
        return FileResponse(ESTATICOS / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})

    @asynccontextmanager
    async def ciclo(app: Starlette) -> AsyncIterator[None]:
        parar_calendario = threading.Event()  # unit 043: Google never makes the app wait (R4)
        threading.Thread(target=sincronizacion.en_segundo_plano, args=(parar_calendario,), name="google-calendar",
                         daemon=True).start()
        yield
        parar_calendario.set()
        sincronizacion.pronto()  # unit 062: wakes the thread so it sees `parar`

    # unit 154: `Cabeceras` wraps everything, the 403 of `Origen` too (`web/cabeceras.py`); bug 078: then `Origen`, so
    # that what does not come from the app itself reaches nothing (`web/origen.py`)
    # unit 062 (R1): what changes the plan wakes the calendar's thread (`web/calendario.py::Despertar`)
    return Starlette(exception_handlers={FaltanAjustes: faltan_ajustes}, lifespan=ciclo,
                     middleware=[Middleware(Cabeceras), Middleware(Origen), Middleware(Despertar, sinc=sincronizacion)], routes=[
        Route("/", pagina),
        Route("/sw.js", service_worker),
        Route("/ajustes", pagina_ajustes),
        *rutas_dia(pantalla),
        *rutas_balance(pantalla),
        *rutas_hoy(pantalla, actualizar_garmin, carpeta_datos),
        *rutas_fitness(pantalla),
        *rutas_ajustes(pantalla, propuestas),
        *rutas_alimentos(pantalla),
        *rutas_suplementacion(pantalla),
        *rutas_recetas(recetario, hoy, registro),
        *rutas_coach(conversaciones),
        *rutas_plan(planes, store, ajustes, asistente, hoy, ahora),
        *rutas_calendario(sincronizacion),
        *rutas_zapatillas(zapatillas, strava, hoy, ahora),
        *rutas_movimiento(store, ahora),
        *rutas_escritorio(store, ajustes, hoy),
        *rutas_fuerza(store, registro.db_path, planes, hoy, ahora),
        *rutas_hoy_semana(planes, store, hoy),  # unit 168 (R-507): GET /api/hoy/semana?lunes=
        Mount("/static", StaticFiles(directory=ESTATICOS), name="static"),
    ])
