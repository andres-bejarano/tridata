"""The JSON routes of Fitness › Plan (unit 040, REC-22 of `llevar-plan`), mounted by `crear_app`.

    GET  /api/plan                    {hoy, plan, planes}: the plan of the current objective (or the one of ?id=,
                                      404 if it is not there) as `plan.semanas.vista` paints it, or None without
                                      plans; `planes` every plan with `en_curso`
    GET  /api/plan/semana/N           one week of that plan (?id= too) with its seven days (404 without it)
    GET  /api/plan/N.md               the plan as a document (`plan.markdown.escribir`), to download
    POST /api/plan/sesion/ID/garmin   unit 042: {tarjeta} «Voy a mandar a tu Garmin» for that session (nothing goes to
                                      Garmin here, G-55); 422 with why if it cannot be sent (a block it cannot read, a
                                      day that is over), 404 without that session
    POST /api/plan/sesion/ID/garmin/confirmar   unit 080: {tarjeta} that card, redone and compared as every card
                                      (`nutricion.asistente.confirmar`, G-41): 200 {hecho, tarjeta} when it is sent;
                                      409 {error, tarjeta} with the card redone and nothing sent when it changed; 422
                                      {error, fichero} when Garmin does not take it (`fichero` false for what is not
                                      a run, unit 172); 400 for what is not the card of THAT session
    POST /api/plan/sesion/ID/garmin/descartar   unit 080: {tarjeta} nothing is sent; the card is written down as
                                      `descartada` (R-70). Until unit 080 both were /api/asistente/confirmar and
                                      /api/asistente/descartar, gone with the rest of the assistant
    GET  /api/plan/sesion/ID.fit      unit 042: the session as a FIT workout file, made here (R-159); 422, 404 as above (422 for a
                                      session that is not a run, with its blocks: unit 172)
    GET  /api/plan/incidencias        unit 044: {plan: {id, nombre} | None, incidencias}: the incidents of that plan
                                      (?id= too), the open ones first, with their visits and lesson (R-147)
    POST /api/plan/carrera            unit 059: {id, carrera, nombre?, fecha?, objetivo?, tiempo?}: changes those of
                                      that race (`Planes.editar_carrera`; its strategy stays with it, R3) and answers
                                      like GET /api/plan with that plan; 400 with why (a name of another race, a bad
                                      date, a time that is not h:mm:ss or mm:ss), 404 without that plan or race.
                                      Unit 119 (R-367): with `aviso` when the same race of Ajustes changed with it
    POST /api/plan/nuevo              unit 063: {nombre, carrera: {nombre, fecha, objetivo}}: a new plan with no
                                      weeks and that main race (`Planes.nuevo`); answers like GET /api/plan with it;
                                      400 with why (an empty name, a bad date)
    POST /api/plan/ID/renombrar       unit 063: {nombre}: another name (400 empty, 404 without it)
    POST /api/plan/ID/borrar          unit 063: the whole plan; answers like GET /api/plan with the current one (404)
    POST /api/plan/carrera/anadir     unit 063: {id, nombre, fecha, objetivo}: a race at the end of that plan
    POST /api/plan/carrera/quitar     unit 063: {id, carrera}: that race out of the plan
    POST /api/plan/carrera/mover      unit 063: {id, carrera, destino}: that race to plan `destino`, with its target,
                                      result and strategy; answers with the plan of origin
    POST /api/plan/carrera/principal  unit 063: {id, carrera}: the main race of that plan (only one)
                                      The four answer like GET /api/plan with plan `id`; 400 with why (a repeated
                                      name, a bad date, the same plan), 404 without that plan, race or destination
    POST /api/plan/incidencia/ID/cerrar  unit 044: {leccion}: closes it by hand with its lesson (R-148) and answers
                                      like GET /api/plan/incidencias; 400 without a lesson, 404 without it, 409 closed
    POST /api/plan/sesion/anadir      unit 067: {id, fecha, titulo, bloques, hora?}: a session that day (`bloques` a
                                      list, or a text with a line per block; `hora` «HH:MM» or empty, unit 076)
    POST /api/plan/sesion/cambiar     unit 067: {sesion, titulo, bloques, hora?}: another title and blocks, in its row;
                                      `hora` (076) «HH:MM», empty to remove it, absent to keep it
    POST /api/plan/sesion/mover       unit 067: {sesion, fecha}: to another day, in its row (its `orden` stays: Google
                                      Calendar keeps one event, R-201)
    POST /api/plan/sesion/borrar      unit 067: {sesion}: out of the plan; sent to Garmin, it is removed from Garmin
                                      first (`plan.reloj.quitar`, R-206); if Garmin fails it is deleted anyway and the
                                      answer brings `aviso` «… sigue en tu reloj: bórrala allí»
    POST /api/plan/semana/anadir      unit 067: {id, n, desde, hasta, previsto, clave, km?}: a week of that plan
    POST /api/plan/semana/cambiar     unit 067: {id, semana, n?, desde?, hasta?, previsto?, clave?, km?}
    POST /api/plan/semana/borrar      unit 067: {id, semana}: the week with its sessions (the sent ones out of Garmin
                                      first); the answer brings `borradas`, how many went with it
    POST /api/plan/fase/anadir        unit 067: {id, nombre, desde, hasta}: a phase over weeks desde..hasta
    POST /api/plan/fase/cambiar       unit 067: {id, fase, nombre, desde, hasta}
    POST /api/plan/fase/borrar        unit 067: {id, fase}: the phase, its weeks stay
                                      The ten answer like GET /api/plan with the plan of that session, week or phase;
                                      400 with why (a day that is over, dates that do not fit, phases that overlap),
                                      404 without that plan, session, week or phase

Unit 042: each day of GET /api/plan/semana/N also brings `reloj`, one per session of `sesiones` and in its order:
{id, estado: "al_dia" | "cambiada" | None, enviada}, whether it is in the watch as it is now. Unit 061: and its
`aviso` from the last pass with Garmin («Ya no está en tu Garmin», or that Garmin has another one that day and which
one it replaces is not known), or None.
Unit 059: each race of GET /api/plan brings its `resultado` ({tiempo, km, origen: "garmin" | "a mano"} or None)
and its `estrategia` (unit 045), both from `plan.semanas.vista`.
Unit 076: each session of a day with an hour also brings its `hora` («HH:MM»); one without it, as before.
Unit 044: each day also brings its `notas` (how it went, R-150), and GET /api/plan its `abiertas`, how many incidents
are open («⚠️ Incidencias (1)»).

Unit 115 (R5): each week of GET /api/plan and of GET /api/plan/semana/N with planned km brings `previsto_km`; one
without them, as before. The two forms of a week send `km` («45», «45,5»; empty: none).

Unit 130 (R-405, C-511): each day of GET /api/plan/semana/N also brings `lectura`, one per session of `sesiones` and in
its order (the sessions stay as they were): {partes, tira} of `lectura(bloques)`, its blocks with the repetitions
grouped and the strip of colours by zone that Fitness › Plan paints.

Unit 132 (REC-69, R-407, C-514, C-519): the athlete's own events of a day (`plan.eventos`). Each day of GET
/api/plan/semana/N also brings `eventos`, ordered by hour (the all-day ones first): [{id, titulo, inicio, fin, nota,
carrera}] (`inicio`/`fin` «HH:MM» or None: all day).
    POST /api/plan/evento/anadir      {id, fecha, titulo, inicio, fin, nota?, carrera?}: an event that day (`inicio` and
                                      `fin` empty: all day; `carrera` the name of a race of plan `id`, empty: none)
    POST /api/plan/evento/cambiar     {id, evento, fecha, titulo, inicio, fin, nota?, carrera?}: that event says that now
    POST /api/plan/evento/quitar      {id, evento}: out of the app (and of Google in the pass it wakes, 062)
                                      The three answer like GET /api/plan with plan `id`; 400 with why (an empty title,
                                      an end before the start, a race not of the plan), 404 without that plan or event

Unit 171 (R-521, G-98): «Añadir sesión» (/sesion/anadir) and «Editar» (/sesion/cambiar) take `tipo`, one of descanso,
gimnasio, bici, natación or carrera (empty or absent at adding: read from its title; absent at changing: the one it
had); another one answers 400 and saves nothing. Each session of a day of GET /api/plan/semana/N with one of the five
saved brings its `tipo` (as the selector names it: `fuerza` is «gimnasio»).

Unit 159 (REC-82, R-478..R-480, G-91): each session of a day of GET /api/plan/semana/N also brings its `estado`
("hecha" | "no_hecha" | "hoy" | "pendiente" | "descanso"), `marcada` (the athlete said «No la hice») and its `nota`, and
each activity `fuera_del_plan` (true when that day has no session of its sport), all from `plan.estado_sesiones.dias`
(the same that Hoy paints). A session of a day that is over is not changed, but:
    POST /api/plan/sesion/no_hecha    {sesion, nota?, deshacer?}: marks it «no hecha» with its note (the planned time
                                      of its week does not change), or undoes it (`deshacer` true)
    POST /api/plan/sesion/quitar_pasada  {sesion}: out of the plan (out of Garmin first if it was sent, as «borrar»)
                                      and the planned time of its week lowered by what its blocks last; with `aviso`
                                      if Garmin failed and `previsto` when it is not known how long it lasted
                                      The two answer like GET /api/plan; 400 with why for a session of today or a day
                                      to come, 404 without it

Unit 080: importing a .md (/api/plan/importar, /api/plan/confirmar) called the AI and is gone: the coach imports it
from the PC. Nothing here logs a text of the plan (R9).
"""
from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..nutricion.ajustes import Ajustes
from ..nutricion.asistente import CAMBIADO, Cambiado, Contexto, NoValida, TarjetaMal, confirmar, descartar
from ..plan import ABIERTA, CONSERVA, YA_PASO_NO, Planes, estado_sesiones, eventos, semanas
from ..plan.previsto_sesion import TIPO_DE
from ..plan.acciones import tarjeta_garmin
from ..plan.markdown import escribir
from ..plan.reloj import GarminNoLlega, NoTraducible, fit_local, quitar, sin_fichero
from ..storage import DataStore

log = logging.getLogger(__name__)

MANDAR_A_GARMIN = "mandar_a_garmin"  # the only card the app still confirms (unit 080)
NO_ESTA = "Ese plan ya no está."
EVENTO_NO_ESTA = "Ese evento ya no está."
PREVISTO_IGUAL = "Lo previsto de la semana no cambia: no sé cuánto duraba"  # unit 159 (R-480)
AVISO_AJUSTES = "Carrera guardada. También la he cambiado en Ajustes, con sus mismos días de mantenimiento."


def _error(mensaje: str, estado: int, **extra: Any) -> JSONResponse:
    return JSONResponse({"error": mensaje, **extra}, status_code=estado)


async def _cuerpo(request: Request) -> dict | None:
    try:
        datos = await request.json()
    except (ValueError, json.JSONDecodeError):
        return None
    return datos if isinstance(datos, dict) else None


def _nombre_de_fichero(nombre: str) -> str:
    limpio = re.sub(r"[^a-z0-9]+", "-", nombre.lower()).strip("-")
    return f"{limpio or 'plan'}.md"


# -- unit 130 (R-405, C-511): how a session is read in an open week ------------------------------------------------
# The zone of a block comes from its pace (the middle of a range) or, without one, from its words; nothing of the plan
# changes. The bands are the ones of the approved mock-up (a marathon at ~4:05/km): from 4:50/km slower, easy (Z2);
# from 4:15, tempo (Z3); from 3:55, hard (Z4); faster, Z5. A block without pace nor words of a zone is grey.
_Z2_DESDE_S_KM, _Z3_DESDE_S_KM, _Z4_DESDE_S_KM = 290, 255, 235
_RITMO_SUPUESTO_S_KM = 300  # the time of a block in distance without pace, only for its width on the strip
_REPES = re.compile(r"^\s*(\d+)\s*[x×]\s*")
_CANTIDAD_130 = re.compile(r"(?:(?P<h>\d+)\s*h\s*(?P<hm>\d{1,2})?|(?P<m>\d+)\s*'(?:\s*(?P<ms>\d{1,2})\s*\")?"
                           r"|(?P<s>\d+)\s*\"|(?P<km>\d+(?:[.,]\d+)?)\s*(?:km|k)\b|(?P<metros>\d+)\s*m\b"
                           r"|(?P<desnudo>\d{3,5})\b(?!\s*[:'\"]))")
_RITMO_130 = re.compile(r"\ba\s*(\d{1,2}):([0-5]\d)(?:\s*-\s*(\d{1,2}):([0-5]\d))?")
_PARENTESIS_130 = re.compile(r"\(([^)]*)\)")
_ZONA_DICHA = re.compile(r"\bz(?:ona)?\s*([1-5])\b")
_PALABRAS_ZONA = (("rec", re.compile(r"\b(rec|recup\w*|andando|caminando)\b")),
                  ("z5", re.compile(r"\b(rectas|sprints?|maximo|max)\b")),
                  ("z4", re.compile(r"\b(fuerte|rapido|vivo|series)\b")),
                  ("z3", re.compile(r"\b(ritmo|tempo|umbral|progresivo)\b")),
                  ("z2", re.compile(r"\b(suaves?|faciles?|facil|rodaje|trote|calentamiento|calentar|enfriar|"
                                    r"enfriamiento|calma|regenerativo|comodo|comoda)\b")))


def _normal_130(texto: str) -> str:
    s = texto.lower()
    for a, b in (("’", "'"), ("´", "'"), ("`", "'"), ("′", "'"), ("″", '"'), ("–", "-"), ("—", "-"), ("''", '"'),
                 ("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u")):
        s = s.replace(a, b)
    return " ".join(s.split())


def _ritmo_medio(s: str) -> float | None:
    m = _RITMO_130.search(s)
    if m is None:
        return None
    uno = int(m.group(1)) * 60 + int(m.group(2))
    otro = int(m.group(3)) * 60 + int(m.group(4)) if m.group(3) else uno
    return (uno + otro) / 2


def _zona(s: str, ritmo: float | None) -> str | None:
    """`s` normalized, without its parentheses."""
    if ritmo is not None:
        if ritmo >= _Z2_DESDE_S_KM:
            return "z2"
        if ritmo >= _Z3_DESDE_S_KM:
            return "z3"
        return "z4" if ritmo >= _Z4_DESDE_S_KM else "z5"
    dicha = _ZONA_DICHA.search(s)
    if dicha:
        return f"z{dicha.group(1)}"
    return next((zona for zona, palabras in _PALABRAS_ZONA if palabras.search(s)), None)


def _segundos_130(s: str, ritmo: float | None) -> float | None:
    """The time of the first quantity of `s` (a distance at its pace, or at an assumed one), or None."""
    m = _CANTIDAD_130.search(s)
    if m is None:
        return None
    if m["h"] is not None:
        return int(m["h"]) * 3600 + int(m["hm"] or 0) * 60
    if m["m"] is not None:
        return int(m["m"]) * 60 + int(m["ms"] or 0)
    if m["s"] is not None:
        return int(m["s"])
    metros = float(m["km"].replace(",", ".")) * 1000 if m["km"] is not None else int(m["metros"] or m["desnudo"])
    return metros / 1000 * (ritmo or _RITMO_SUPUESTO_S_KM)


def _tramos(texto: str) -> list[dict[str, Any]]:
    """The stretches of the strip of one block: one, or each repetition and its recovery of «4×12' a 4:00 (2' rec)»."""
    s = _normal_130(texto)
    repes = _REPES.match(s)
    veces = int(repes.group(1)) if repes else 1
    if repes:
        s = s[repes.end():]
    con = re.search(r"\bcon\s+([^(),]*\brec\w*[^(),]*)", s) if repes else None
    if con:
        s = f"{s[:con.start()]}({con.group(1)}){s[con.end():]}"
    dentro = _PARENTESIS_130.findall(s)
    fuera = _PARENTESIS_130.sub(" ", s)
    ritmo = _ritmo_medio(fuera)
    trabajo = {"zona": _zona(fuera, ritmo), "s": round(_segundos_130(fuera, ritmo) or 300)}
    recuperacion = None
    if repes:
        for d in dentro:
            ritmo_rec = _ritmo_medio(d)
            segundos = _segundos_130(d, ritmo_rec)
            if segundos:
                recuperacion = {"zona": "rec" if ritmo_rec is None else _zona(d, ritmo_rec), "s": round(segundos)}
                break
    tramos: list[dict[str, Any]] = []
    for _ in range(veces):
        tramos.append(dict(trabajo))
        if recuperacion:
            tramos.append(dict(recuperacion))
    return tramos


def _es_recuperacion(texto: str) -> bool:
    s = _PARENTESIS_130.sub(" ", _normal_130(texto))
    return not _REPES.match(s) and _ritmo_medio(s) is None and _zona(s, None) == "rec"


def lectura(bloques: list[str]) -> dict[str, list[dict[str, Any]]]:
    """Unit 130 (R-405, C-511): {partes, tira} of the blocks of one session.

    `partes`: [{texto, grupo}] — the blocks as they are written, a run of the same work with its recovery
    («8′ a 4:00», «2′ rec» three times) joined as «3 × 8′ a 4:00 (2′ rec)» (the last work may go without its
    recovery), the same block repeated as «3 × 1000 m a 3:50»; `grupo` marks the repetitions (also a block written
    «4×12' a 4:00 (2' rec)», which stays as it is). `tira`: [{zona, s}] one stretch per block, each repetition and
    recovery of a grouped one too, `zona` "z1".."z5", "rec" or None (grey) and `s` its seconds, for its width."""
    textos = [str(b) for b in bloques]
    claves = [_normal_130(t) for t in textos]
    partes: list[dict[str, Any]] = []
    i = 0
    while i < len(textos):
        # bug 133: a recovery is the block between two equal works, with the word «rec» or without it («2′», «2′ suave»,
        # «1′»); without the word it needs two whole pairs (A B A B…), so «15′ suave, 40′ a 4:30, 15′ suave» (a warm-up
        # and a cool-down around the main work) never groups; «5 km a 5:00, 5 km a 4:30» has no equal work after either
        dicha = i + 1 < len(textos) and _es_recuperacion(textos[i + 1])
        entre_iguales = (i + 2 < len(textos) and claves[i + 2] == claves[i] and claves[i + 1] != claves[i]
                         and not _REPES.match(claves[i + 1]))
        if i + 1 < len(textos) and not _es_recuperacion(textos[i]) and (
                dicha or entre_iguales):
            pares = 1
            while claves[i + 2 * pares:i + 2 * pares + 2] == claves[i:i + 2]:
                pares += 1
            final = claves[i + 2 * pares:i + 2 * pares + 1] == claves[i:i + 1]
            if (pares + final >= 2) if dicha else pares >= 2:
                partes.append({"texto": f"{pares + final} × {textos[i]} ({textos[i + 1]})", "grupo": True})
                i += 2 * pares + final
                continue
        iguales = 1
        while i + iguales < len(textos) and claves[i + iguales] == claves[i]:
            iguales += 1
        if iguales >= 2:
            partes.append({"texto": f"{iguales} × {textos[i]}", "grupo": True})
        else:
            partes.append({"texto": textos[i], "grupo": bool(_REPES.match(claves[i]))})
        i += iguales
    return {"partes": partes, "tira": [t for texto in textos for t in _tramos(texto)]}


def rutas(planes: Planes, store: DataStore | None, ajustes: Ajustes, contexto: Contexto, hoy: Callable[[], date],
          ahora: Callable[[], datetime]) -> list[Route]:
    """`contexto` is what the card of the watch is confirmed with (the same of the screens by hand, unit 021)."""

    def _plan_pedido(request: Request) -> tuple[dict | None, bool]:
        """(the plan of ?id= or the current one, whether an ?id= was asked that is not there)."""
        pedido = request.query_params.get("id")
        if pedido is not None:
            plan = planes.leer(int(pedido)) if pedido.isdigit() else None
            return plan, plan is None
        ident = planes.en_curso(hoy())
        return (planes.leer(ident) if ident is not None else None), False

    def _vista(plan: dict | None) -> dict[str, Any]:
        dia = hoy()
        en_curso = planes.en_curso(dia)
        vista = semanas.vista(plan, store, dia) if plan is not None else None
        if plan is not None and vista is not None:
            vista["abiertas"] = len([i for i in planes.incidencias(plan["id"]) if i["estado"] == ABIERTA])
            for semana in vista["semanas"]:
                _con_km(plan, semana)
        return {"hoy": dia.isoformat(), "plan": vista,
                "planes": [{"id": p["id"], "nombre": p["nombre"], "en_curso": p["id"] == en_curso}
                           for p in planes.lista()]}

    async def ver(request: Request) -> Response:
        plan, falta = await run_in_threadpool(_plan_pedido, request)
        if falta:
            return _error(NO_ESTA, 404)
        return JSONResponse(await run_in_threadpool(_vista, plan))

    def _con_km(plan: dict, semana: dict[str, Any]) -> None:
        """Unit 115 (R5): the planned km of that week, only when it has them."""
        km = next((s.get("previsto_km") for s in plan["semanas"] if s["n"] == semana["n"]), None)
        if km is not None:
            semana["previsto_km"] = km

    def _semana(plan: dict, n: int) -> dict[str, Any] | None:
        vista = semanas.semana(plan, n, store, hoy(), notas=planes.notas_del_dia(plan["id"]))
        if vista is None:
            return None
        _con_km(plan, vista)
        reloj = planes.sesiones_reloj(plan["id"])  # the same order as plan["sesiones"]
        estados = estado_sesiones.dias(planes, plan["id"], store, date.fromisoformat(vista["desde"]),
                                       date.fromisoformat(vista["hasta"]), hoy())  # unit 159 (G-91)
        for dia in vista["dias"]:
            del_estado = estados.get(dia["fecha"], {"sesiones": [], "fuera_del_plan": []})
            por_id = {s["id"]: s for s in del_estado["sesiones"]}
            fuera = {a["actividad_id"] for a in del_estado["fuera_del_plan"]}
            for a in dia["actividades"]:
                a["fuera_del_plan"] = a["actividad_id"] in fuera
            for sesion, r in zip(dia["sesiones"], [s for s in reloj if s["fecha"] == dia["fecha"]], strict=False):
                e = por_id.get(r["id"])
                if e is not None:
                    sesion.update(estado=e["estado"], marcada=e["marcada"], nota=e["nota"])
        for dia in vista["dias"]:
            del_dia = [s for s in reloj if s["fecha"] == dia["fecha"]]
            dia["reloj"] = [{k: s[k] for k in ("id", "estado", "enviada", "aviso")} for s in del_dia]
            for sesion, r in zip(dia["sesiones"], del_dia, strict=False):  # unit 076: its hour, only if it has one
                if r["hora"]:
                    sesion["hora"] = r["hora"]
                if r["deporte"] in TIPO_DE:  # unit 171 (G-98): its type, only when one of the five is saved
                    sesion["tipo"] = TIPO_DE[r["deporte"]]
            dia["lectura"] = [lectura(s["bloques"]) for s in dia["sesiones"]]  # unit 130: beside, in its order
        propios: dict[str, list[dict[str, Any]]] = {}  # unit 132 (R-407): the own events of each day, by hour
        for e in eventos.leer(planes._db_path, date.fromisoformat(vista["desde"]), date.fromisoformat(vista["hasta"])):
            propios.setdefault(e["fecha"], []).append({k: e[k] for k in ("id", "titulo", "inicio", "fin", "nota",
                                                                          "carrera")})
        for dia in vista["dias"]:
            dia["eventos"] = propios.get(dia["fecha"], [])
        return vista

    async def ver_semana(request: Request) -> Response:
        plan, _ = await run_in_threadpool(_plan_pedido, request)
        vista = await run_in_threadpool(_semana, plan, request.path_params["n"]) if plan is not None else None
        if vista is None:
            return _error("Esa semana no está en el plan.", 404)
        return JSONResponse(vista)

    _CAMPOS = {"nombre": "nombre", "fecha": "fecha", "objetivo": "objetivo", "tiempo": "resultado"}

    async def editar_carrera(request: Request) -> Response:
        cuerpo = await _cuerpo(request)
        if cuerpo is None or not isinstance(cuerpo.get("carrera"), str):
            return _error("Lo enviado no se entiende: no se ha guardado nada.", 400)
        ident = cuerpo.get("id")
        if not isinstance(ident, int) or isinstance(ident, bool) or await run_in_threadpool(planes.leer, ident) is None:
            return _error(NO_ESTA, 404)
        cambios = {campo: cuerpo[clave] for clave, campo in _CAMPOS.items()
                   if clave in cuerpo and (cuerpo[clave] is None or isinstance(cuerpo[clave], str))}
        try:
            en_ajustes = await run_in_threadpool(planes.editar_carrera, ident, cuerpo["carrera"], cambios)
        except LookupError:
            return _error("Esa carrera ya no está en el plan.", 404)
        except ValueError as exc:
            return _error(f"{exc}: no se ha guardado nada.", 400)
        vista = await run_in_threadpool(lambda: _vista(planes.leer(ident)))
        if en_ajustes:  # unit 119 (R-367, C-465): the same race of Ajustes went with it
            vista["aviso"] = AVISO_AJUSTES
        return JSONResponse(vista)

    # -- unit 063: plans by hand ------------------------------------------------------------------------------------

    async def _hacer(accion: Callable[[], Any], despues: Callable[[], dict | None], falta: str) -> Response:
        """Runs `accion` and answers like GET /api/plan with the plan `despues` gives; 400 with why, 404 `falta`."""
        try:
            await run_in_threadpool(accion)
        except LookupError:
            return _error(falta, 404)
        except ValueError as exc:
            return _error(f"{exc}: no se ha guardado nada.", 400)
        return JSONResponse(await run_in_threadpool(lambda: _vista(despues())))

    def _texto(cuerpo: dict, clave: str) -> str:
        valor = cuerpo.get(clave)
        return valor if isinstance(valor, str) else ""

    def _carrera_de(cuerpo: dict) -> dict[str, str]:
        return {c: _texto(cuerpo, c) for c in ("nombre", "fecha", "objetivo")}

    async def nuevo_plan(request: Request) -> Response:
        cuerpo = await _cuerpo(request)
        if cuerpo is None or not isinstance(cuerpo.get("carrera"), dict):
            return _error("Lo enviado no se entiende: no se ha guardado nada.", 400)
        try:
            ident = await run_in_threadpool(planes.nuevo, _texto(cuerpo, "nombre"), _carrera_de(cuerpo["carrera"]),
                                            ahora())
        except ValueError as exc:
            return _error(f"{exc}: no se ha guardado nada.", 400)
        return JSONResponse(await run_in_threadpool(lambda: _vista(planes.leer(ident))))

    async def renombrar(request: Request) -> Response:
        ident = request.path_params["id"]
        cuerpo = await _cuerpo(request) or {}
        return await _hacer(lambda: planes.renombrar(ident, _texto(cuerpo, "nombre")), lambda: planes.leer(ident),
                            NO_ESTA)

    async def borrar(request: Request) -> Response:
        ident = request.path_params["id"]

        def en_curso() -> dict | None:
            actual = planes.en_curso(hoy())
            return planes.leer(actual) if actual is not None else None

        return await _hacer(lambda: planes.borrar(ident), en_curso, NO_ESTA)

    async def _de_carrera(request: Request, accion: Callable[[dict, int], Any], con_carrera: bool = True) -> Response:
        cuerpo = await _cuerpo(request)
        if cuerpo is None or (con_carrera and not isinstance(cuerpo.get("carrera"), str)):
            return _error("Lo enviado no se entiende: no se ha guardado nada.", 400)
        ident = cuerpo.get("id")
        if not isinstance(ident, int) or isinstance(ident, bool) or await run_in_threadpool(planes.leer, ident) is None:
            return _error(NO_ESTA, 404)
        return await _hacer(lambda: accion(cuerpo, ident), lambda: planes.leer(ident),
                            "Esa carrera o ese plan ya no están.")

    async def anadir_carrera(request: Request) -> Response:
        return await _de_carrera(request, lambda c, i: planes.anadir_carrera(i, _carrera_de(c)), con_carrera=False)

    async def quitar_carrera(request: Request) -> Response:
        return await _de_carrera(request, lambda c, i: planes.quitar_carrera(i, c["carrera"]))

    def _mover(cuerpo: dict, ident: int) -> None:
        destino = cuerpo.get("destino")
        if not isinstance(destino, int) or isinstance(destino, bool):
            raise LookupError(destino)
        planes.mover_carrera(ident, cuerpo["carrera"], destino)

    async def mover_carrera(request: Request) -> Response:
        return await _de_carrera(request, _mover)

    async def hacer_principal(request: Request) -> Response:
        return await _de_carrera(request, lambda c, i: planes.hacer_principal(i, c["carrera"]))

    # -- unit 067: the plan by hand: sessions, weeks and phases ---------------------------------------------------------

    def _de_garmin(sesiones: list[dict]) -> str | None:
        """Removes from Garmin what was sent of those sessions (R-206); the warning if Garmin failed, else None."""
        fallos = []
        for sesion in sesiones:
            try:
                quitar(sesion, planes.garmin)
            except GarminNoLlega as exc:
                fallos.append((sesion, exc))
        if not fallos:
            return None
        if len(fallos) == 1:
            return f"«{fallos[0][0]['titulo']}» sigue en tu reloj: bórrala allí ({fallos[0][1]})"
        return f"{len(fallos)} sesiones siguen en tu reloj: bórralas allí ({fallos[0][1]})"

    async def _de_sesion(request: Request, accion: Callable[[dict, dict], Any]) -> Response:
        cuerpo = await _cuerpo(request)
        if cuerpo is None:
            return _error("Lo enviado no se entiende: no se ha guardado nada.", 400)
        ident = cuerpo.get("sesion")
        sesion = None
        if isinstance(ident, int) and not isinstance(ident, bool):
            sesion = await run_in_threadpool(planes.sesion, ident)
        if sesion is None:
            return _error("Esa sesión ya no está en el plan.", 404)
        extra: dict[str, Any] = {}
        respuesta = await _hacer(lambda: _juntar(extra, accion(cuerpo, sesion)),
                                 lambda: planes.leer(sesion["plan_id"]), "Esa sesión ya no está en el plan.")
        return _con(respuesta, extra)

    def _juntar(extra: dict[str, Any], resultado: Any) -> None:
        if isinstance(resultado, dict):
            extra.update(resultado)

    def _con(respuesta: Response, extra: dict[str, Any]) -> Response:
        """The answer of `_hacer` with `extra` (a warning, a count) added when it went well."""
        if respuesta.status_code != 200 or not extra:
            return respuesta
        return JSONResponse({**json.loads(bytes(respuesta.body)), **extra})

    async def anadir_sesion(request: Request) -> Response:
        cuerpo = await _cuerpo(request)
        if cuerpo is None:
            return _error("Lo enviado no se entiende: no se ha guardado nada.", 400)
        ident = cuerpo.get("id")
        if not isinstance(ident, int) or isinstance(ident, bool) or await run_in_threadpool(planes.leer, ident) is None:
            return _error(NO_ESTA, 404)
        return await _hacer(lambda: planes.anadir_sesion(ident, _texto(cuerpo, "fecha"), _texto(cuerpo, "titulo"),
                                                         _bloques(cuerpo), hoy(), hora=_texto(cuerpo, "hora"),
                                                         deporte=cuerpo.get("tipo")),
                            lambda: planes.leer(ident), NO_ESTA)

    def _bloques(cuerpo: dict) -> list[str] | str:
        valor = cuerpo.get("bloques")
        if isinstance(valor, list):
            return [b for b in valor if isinstance(b, str)]
        return valor if isinstance(valor, str) else []

    async def cambiar_sesion(request: Request) -> Response:
        return await _de_sesion(request, lambda c, s: planes.cambiar_sesion(
            s["id"], _texto(c, "titulo"), _bloques(c), hoy(), hora=_texto(c, "hora") if "hora" in c else CONSERVA,
            deporte=c.get("tipo") if "tipo" in c else CONSERVA))  # unit 171: without `tipo`, the one it had

    async def mover_sesion(request: Request) -> Response:
        return await _de_sesion(request, lambda c, s: planes.mover_sesion(s["id"], _texto(c, "fecha"), hoy()))

    def _borrar_sesion(cuerpo: dict, sesion: dict) -> dict[str, Any]:
        if date.fromisoformat(sesion["fecha"]) < hoy():
            planes.borrar_sesion(sesion["id"], hoy())  # says why (R-207) before Garmin is touched
        aviso = _de_garmin([sesion])
        planes.borrar_sesion(sesion["id"], hoy())
        return {"aviso": aviso} if aviso else {}

    async def borrar_sesion(request: Request) -> Response:
        return await _de_sesion(request, _borrar_sesion)

    # -- unit 159 (R-479, R-480): a past session «no hecha» or removed -------------------------------------------------

    def _no_hecha(cuerpo: dict, sesion: dict) -> None:
        if cuerpo.get("deshacer") is True:
            planes.deshacer_no_hecha(sesion["id"], hoy())
        else:
            planes.marcar_no_hecha(sesion["id"], _texto(cuerpo, "nota"), hoy())

    async def no_hecha(request: Request) -> Response:
        return await _de_sesion(request, _no_hecha)

    def _quitar_pasada(cuerpo: dict, sesion: dict) -> dict[str, Any]:
        if date.fromisoformat(sesion["fecha"]) >= hoy():
            raise ValueError(YA_PASO_NO)  # says why before Garmin is touched
        aviso = _de_garmin([sesion])
        bajado = planes.quitar_sesion_pasada(sesion["id"], hoy())["previsto_bajado_s"]
        extra: dict[str, Any] = {"aviso": aviso} if aviso else {}
        if bajado is None:
            extra["previsto"] = PREVISTO_IGUAL
        return extra

    async def quitar_pasada(request: Request) -> Response:
        return await _de_sesion(request, _quitar_pasada)

    async def _del_plan(request: Request, accion: Callable[[dict, int], Any], falta: str) -> Response:
        cuerpo = await _cuerpo(request)
        if cuerpo is None:
            return _error("Lo enviado no se entiende: no se ha guardado nada.", 400)
        ident = cuerpo.get("id")
        if not isinstance(ident, int) or isinstance(ident, bool) or await run_in_threadpool(planes.leer, ident) is None:
            return _error(NO_ESTA, 404)
        extra: dict[str, Any] = {}
        respuesta = await _hacer(lambda: _juntar(extra, accion(cuerpo, ident)), lambda: planes.leer(ident), falta)
        return _con(respuesta, extra)

    _SEMANA = ("n", "desde", "hasta", "previsto", "clave", "km")  # unit 115: its planned km

    def _semana_de(cuerpo: dict) -> dict[str, Any]:
        return {c: cuerpo[c] for c in _SEMANA if c in cuerpo and isinstance(cuerpo[c], (str, int, float))
                and not isinstance(cuerpo[c], bool)}

    def _n(cuerpo: dict, clave: str) -> int:
        valor = cuerpo.get(clave)
        if not isinstance(valor, int) or isinstance(valor, bool):
            raise LookupError(valor)
        return valor

    async def anadir_semana(request: Request) -> Response:
        return await _del_plan(request, lambda c, i: planes.anadir_semana(i, _semana_de(c)), NO_ESTA)

    async def cambiar_semana(request: Request) -> Response:
        return await _del_plan(request, lambda c, i: planes.cambiar_semana(i, _n(c, "semana"), _semana_de(c)),
                               "Esa semana ya no está en el plan.")

    def _borrar_semana(cuerpo: dict, ident: int) -> dict[str, Any]:
        n = _n(cuerpo, "semana")
        plan = planes.leer(ident) or {}
        semana = next((s for s in plan.get("semanas", []) if s["n"] == n), None)
        if semana is None:
            raise LookupError(n)
        mandadas = [s for s in planes.sesiones_garmin(ident, date.fromisoformat(semana["desde"]),
                                                      date.fromisoformat(semana["hasta"]))
                    if s["garmin_workout_id"] is not None or s["garmin_schedule_id"] is not None]
        aviso = _de_garmin(mandadas)
        borradas = planes.borrar_semana(ident, n)
        return {"borradas": borradas, **({"aviso": aviso} if aviso else {})}

    async def borrar_semana(request: Request) -> Response:
        return await _del_plan(request, _borrar_semana, "Esa semana ya no está en el plan.")

    def _de_fase(cuerpo: dict, ident: int) -> int:
        fase = _n(cuerpo, "fase")
        encontrada = planes.fase(fase)
        if encontrada is None or encontrada["plan_id"] != ident:
            raise LookupError(fase)
        return fase

    async def anadir_fase(request: Request) -> Response:
        return await _del_plan(request, lambda c, i: planes.anadir_fase(i, _texto(c, "nombre"), c.get("desde"),
                                                                        c.get("hasta")), NO_ESTA)

    async def cambiar_fase(request: Request) -> Response:
        return await _del_plan(request, lambda c, i: planes.cambiar_fase(_de_fase(c, i), _texto(c, "nombre"),
                                                                         c.get("desde"), c.get("hasta")),
                               "Esa fase ya no está en el plan.")

    async def borrar_fase(request: Request) -> Response:
        return await _del_plan(request, lambda c, i: planes.borrar_fase(_de_fase(c, i)), "Esa fase ya no está en el plan.")

    # -- unit 132: the own events of a day ------------------------------------------------------------------------------

    def _datos_evento(cuerpo: dict, ident: int) -> dict[str, Any]:
        return {"fecha": _texto(cuerpo, "fecha"), "titulo": _texto(cuerpo, "titulo"), "inicio": _texto(cuerpo, "inicio"),
                "fin": _texto(cuerpo, "fin"), "nota": _texto(cuerpo, "nota"), "plan_id": ident,
                "carrera": _texto(cuerpo, "carrera")}

    def _evento_de(cuerpo: dict) -> int:
        valor = cuerpo.get("evento")
        if not isinstance(valor, int) or isinstance(valor, bool) or eventos.evento(planes._db_path, valor) is None:
            raise LookupError(valor)
        return valor

    async def anadir_evento(request: Request) -> Response:
        return await _del_plan(request, lambda c, i: eventos.anadir(planes._db_path, _datos_evento(c, i), ahora()),
                               NO_ESTA)

    async def cambiar_evento(request: Request) -> Response:
        return await _del_plan(request, lambda c, i: eventos.cambiar(planes._db_path, _evento_de(c), _datos_evento(c, i)),
                               EVENTO_NO_ESTA)

    async def quitar_evento(request: Request) -> Response:
        return await _del_plan(request, lambda c, i: eventos.quitar(planes._db_path, _evento_de(c)), EVENTO_NO_ESTA)

    def _incidencias(plan: dict | None) -> dict[str, Any]:
        if plan is None:
            return {"plan": None, "incidencias": []}
        return {"plan": {"id": plan["id"], "nombre": plan["nombre"]}, "incidencias": planes.incidencias(plan["id"])}

    async def ver_incidencias(request: Request) -> Response:
        plan, falta = await run_in_threadpool(_plan_pedido, request)
        if falta:
            return _error(NO_ESTA, 404)
        return JSONResponse(await run_in_threadpool(_incidencias, plan))

    async def cerrar_incidencia(request: Request) -> Response:
        ident = request.path_params["id"]
        incidencia = await run_in_threadpool(planes.incidencia, ident)
        if incidencia is None:
            return _error("Esa incidencia ya no está en tu plan.", 404)
        if incidencia["estado"] != ABIERTA:
            return _error("Esa incidencia ya está cerrada.", 409)
        leccion = (await _cuerpo(request) or {}).get("leccion")
        leccion = " ".join(leccion.split()) if isinstance(leccion, str) else ""
        if not leccion:
            return _error("Escribe la lección que te llevas para cerrarla.", 400)
        await run_in_threadpool(planes.cerrar_incidencia, ident, leccion, hoy())
        return JSONResponse(await run_in_threadpool(lambda: _incidencias(planes.leer(incidencia["plan_id"]))))

    async def tarjeta_reloj(request: Request) -> Response:
        ident = request.path_params["id"]
        if await run_in_threadpool(planes.sesion, ident) is None:
            return _error("Esa sesión ya no está en el plan.", 404)
        resultado = await run_in_threadpool(tarjeta_garmin, planes, ident, hoy())
        if resultado["tipo"] != "propuesta":
            return _error(f"{resultado['texto']}.", 422)
        return JSONResponse({"tarjeta": resultado})

    async def _tarjeta_de(request: Request) -> dict:
        """The card of the watch of THAT session; `TarjetaMal` for anything else."""
        tarjeta = (await _cuerpo(request) or {}).get("tarjeta")
        if (not isinstance(tarjeta, dict) or tarjeta.get("accion") != MANDAR_A_GARMIN
                or not isinstance(tarjeta.get("parametros"), dict)
                or tarjeta["parametros"].get("sesion") != request.path_params["id"]):
            raise TarjetaMal("eso no es la tarjeta de mandar esta sesión a tu Garmin")
        return tarjeta

    async def confirmar_reloj(request: Request) -> Response:
        try:
            tarjeta = await _tarjeta_de(request)
            hecho = await run_in_threadpool(confirmar, tarjeta, contexto)
        except TarjetaMal as exc:
            return _error(f"No se ha mandado nada: {exc}.", 400)
        except Cambiado as exc:
            return _error(f"{CAMBIADO}. No se ha mandado nada.", 409, tarjeta=exc.tarjeta)
        except NoValida as exc:  # unit 172 (R7): `fichero` false when it is not a run (no «Bajar fichero»)
            sesion = await run_in_threadpool(planes.sesion, request.path_params["id"])
            return _error(str(exc), 422, fichero=sesion is not None and sin_fichero(sesion) is None)
        return JSONResponse({"hecho": f"Hecho: {hecho['hecho']}.", "tarjeta": hecho["tarjeta"]})

    async def descartar_reloj(request: Request) -> Response:
        try:
            await run_in_threadpool(descartar, await _tarjeta_de(request), contexto)
        except TarjetaMal as exc:
            return _error(f"No se ha descartado nada: {exc}.", 400)
        return JSONResponse({"descartada": True})

    async def bajar_fit(request: Request) -> Response:
        sesion = await run_in_threadpool(planes.sesion, request.path_params["id"])
        if sesion is None:
            return _error("Esa sesión ya no está en el plan.", 404)
        try:
            fichero = await run_in_threadpool(fit_local, sesion)
        except NoTraducible as exc:
            return _error(f"{exc}.", 422)
        nombre = re.sub(r"[^a-z0-9]+", "-", f"{sesion['fecha']} {sesion['titulo']}".lower()).strip("-")
        return Response(fichero, media_type="application/octet-stream",
                        headers={"Content-Disposition": f'attachment; filename="{nombre or "sesion"}.fit"'})

    async def bajar(request: Request) -> Response:
        plan = await run_in_threadpool(planes.leer, request.path_params["id"])
        if plan is None:
            return _error(NO_ESTA, 404)
        incidencias = await run_in_threadpool(planes.incidencias, plan["id"])  # unit 119 (R4): given, not looked up
        texto = await run_in_threadpool(escribir, plan, store, hoy(), incidencias)
        return Response(texto, media_type="text/markdown; charset=utf-8", headers={
            "Content-Disposition": f'attachment; filename="{_nombre_de_fichero(plan["nombre"])}"'})

    return [
        Route("/api/plan", ver),
        Route("/api/plan/semana/{n:int}", ver_semana),
        Route("/api/plan/{id:int}.md", bajar),
        Route("/api/plan/sesion/{id:int}/garmin", tarjeta_reloj, methods=["POST"]),
        Route("/api/plan/sesion/{id:int}/garmin/confirmar", confirmar_reloj, methods=["POST"]),
        Route("/api/plan/sesion/{id:int}/garmin/descartar", descartar_reloj, methods=["POST"]),
        Route("/api/plan/sesion/{id:int}.fit", bajar_fit),
        Route("/api/plan/carrera", editar_carrera, methods=["POST"]),
        Route("/api/plan/nuevo", nuevo_plan, methods=["POST"]),
        Route("/api/plan/{id:int}/renombrar", renombrar, methods=["POST"]),
        Route("/api/plan/{id:int}/borrar", borrar, methods=["POST"]),
        Route("/api/plan/carrera/anadir", anadir_carrera, methods=["POST"]),
        Route("/api/plan/carrera/quitar", quitar_carrera, methods=["POST"]),
        Route("/api/plan/carrera/mover", mover_carrera, methods=["POST"]),
        Route("/api/plan/carrera/principal", hacer_principal, methods=["POST"]),
        Route("/api/plan/sesion/anadir", anadir_sesion, methods=["POST"]),
        Route("/api/plan/sesion/cambiar", cambiar_sesion, methods=["POST"]),
        Route("/api/plan/sesion/mover", mover_sesion, methods=["POST"]),
        Route("/api/plan/sesion/borrar", borrar_sesion, methods=["POST"]),
        Route("/api/plan/sesion/no_hecha", no_hecha, methods=["POST"]),
        Route("/api/plan/sesion/quitar_pasada", quitar_pasada, methods=["POST"]),
        Route("/api/plan/semana/anadir", anadir_semana, methods=["POST"]),
        Route("/api/plan/semana/cambiar", cambiar_semana, methods=["POST"]),
        Route("/api/plan/semana/borrar", borrar_semana, methods=["POST"]),
        Route("/api/plan/fase/anadir", anadir_fase, methods=["POST"]),
        Route("/api/plan/fase/cambiar", cambiar_fase, methods=["POST"]),
        Route("/api/plan/fase/borrar", borrar_fase, methods=["POST"]),
        Route("/api/plan/evento/anadir", anadir_evento, methods=["POST"]),
        Route("/api/plan/evento/cambiar", cambiar_evento, methods=["POST"]),
        Route("/api/plan/evento/quitar", quitar_evento, methods=["POST"]),
        Route("/api/plan/incidencias", ver_incidencias),
        Route("/api/plan/incidencia/{id:int}/cerrar", cerrar_incidencia, methods=["POST"]),
    ]
