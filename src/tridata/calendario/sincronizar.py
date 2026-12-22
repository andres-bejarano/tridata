"""The planned sessions of the plan in course, made events of «TriData» (unit 043: R2, R3, R5 · C-207..C-211, G-59),
and the trainings done in Garmin (unit 054: R1-R6, R8).

`sincronizar` compares every session of the plan of the current objective, the past days too (`Planes.en_curso`;
unit 054, R5), with the events of «TriData», each one tied to its session by `extendedProperties.private.tridata_sesion`
(`<plan>-<orden>`, the row of `plan_sesion`, which the cards of the 041 change in place):

- a session without its event: an all-day event is created («🏃 Series 4×12' a 4:00», the blocks one per line);
- a session whose title, blocks or day changed: its event changes title, description and day. If the athlete put it at an
  hour (`dateTime`), the hour and the duration stay and only the day moves;
- an event whose session left the plan in course: deleted, whatever its day; one of another plan: deleted only if
  its day is today or to come (a past one is history);
- two events of the same session: the extra ones are deleted. Never two events of one session.

Unit 054: each activity of the `DataStore` since `DESDE_HECHOS` is one event tied by `tridata_actividad` (its
`activity_id`): «✅ 🏃 Carrera · 52' · 10,2 km», at its hour and lasting what Garmin said (all day while it has no
hour), «Hecho según Garmin» as description. It changes when the activity changes and is deleted when it leaves the
base. The sessions and the trainings are crossed by their own key: one never changes or deletes the other (R6).

Unit 076 (R-219, C-269, C-270): a session with an hour (`plan_sesion.hora`) is an event from that hour, in the zone of
this PC (as the trainings done), lasting what its blocks say (read as the watch reads them, `plan.reloj`; one hour if
a block says no duration). The event keeps that hour in `tridata_hora`, so a session that loses it goes back to all
day, while an hour the athlete put in Google to a session without one (R3) stays.

Unit 119 (R1): the icon of a session (and so the sport it is compared by with what was done) is its saved sport
(`plan_sesion.deporte`, unit 113); only a session without one (or `otro`) reads it from its title.

Unit 132 (R-408, R-410, C-515, C-516, C-518): each own event of the athlete (`plan.eventos`, the trip to a race) is one
event tied by `tridata_evento` (its id): its title, at its hours in `zona` (all day without them), its note and the name
of its race as description, and nothing else. Changed in the app, it changes; removed, it is deleted, whatever its
day; never two. Its table is only read (the pass creates nothing in the base).

Unit 159 (R-483): a session of a day that is over that is still wanted (with `store`: no training of its sport that
day, so `_sin_las_entrenadas` did not hide it; only from `DESDE_HECHOS`, since before it the trainings are not read) or
that the athlete marked «no hecha» (`plan_sesion.no_hecha`; marked, it stays even with a training) is titled «🏃 No
hecha · Rodaje en grupo», the icon first (`_dia_y_deporte` reads it). A session removed from a past day leaves the
calendar on its own: its row is gone.

Unit 188 (R-582, C-760, G-59 of 2026-12-22): a session with a description carries it in `description` after its
blocks and a blank line (only it, without blocks); one with a place, `location`. Putting, changing or removing either
patches the event on the next pass (without a place, `location` empty); a session without them makes the event of
always (no `location`), so the events of before are not patched.

Idempotent: a second pass in a row writes nothing. Only the type, the day, the blocks (and, unit 188, the session's
own description and place) go to Google: no plan name,
no incidents, no figure of heart rate (G-59); of a training, only its sport, hour, duration and distance: no heart
rate, kcal, load, pace, training effect, name of the activity or place (G-59 widened, R2). It does not touch the code
of the plan: it reads its SQLite.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ..plan import Planes, reloj
from ..plan import eventos as eventos_propios
from ..storage import DataStore
from ..sync import CYCLING_TYPES, GYM_TYPES, RUNNING_TYPES, SWIMMING_TYPES
from . import DESDE_HECHOS, SIN_CONECTAR, Calendario, ErrorCalendario

CLAVE = "tridata_sesion"
CLAVE_HORA = "tridata_hora"  # unit 076: the hour TriData gave the event of a session («» or absent: none)
UNA_HORA = timedelta(hours=1)  # unit 076: a session whose blocks do not say how long it lasts (C-270)
CLAVE_EVENTO = eventos_propios.CLAVE  # unit 132: the id of an own event of the athlete
CLAVE_HECHO = "tridata_actividad"  # unit 054; since 057, `<day>/<sport>`: what was done of one sport that day
MINIMO_BICI_S = 50 * 60  # unit 056: a shorter ride is a commute, not a training: it does not go to the calendar
HECHO = "Hecho según Garmin"
_DEPORTES = ((RUNNING_TYPES, "🏃", "carrera"), (CYCLING_TYPES, "🚴", "bici"), (SWIMMING_TYPES, "🏊", "natacion"),
             (GYM_TYPES, "🏋️", "fuerza"))
_ENTRE_PARENTESIS = re.compile(r"\s*\([^()]*\)\s*$")
_ICONOS = (
    (re.compile(r"\b(bici|rodillo|ciclismo|btt|mtb|carretera en bici)\b"), "🚴"),
    (re.compile(r"\b(natacion|nadar|piscina|aguas abiertas|crol)\b"), "🏊"),
    (re.compile(r"\b(fuerza|gimnasio|gym|pesas)\b"), "🏋️"),
)
# a heart-rate figure («a 135-145 ppm», «(FC < 172 lpm)»), with its «a» and its brackets: never goes to Google (G-59)
_PULSO = re.compile(r"\s*(?:\ba\s+)?\(?\s*(?:FC\s*)?(?:[<>≤≥]=?\s*)?\d{2,3}(?:\s*[-–]\s*\d{2,3})?\s*"
                    r"(?:ppm|lpm|bpm|pulsaciones)\b\s*\)?", re.IGNORECASE)
_SIN_FC = re.compile(r"\s*\(?\bFC\b[^,;)]*\)?", re.IGNORECASE)


def _plano(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sin_tildes.lower()


# unit 119 (R1): the icon of the sport saved in the session (`plan_sesion.deporte`, unit 113)
_ICONO_DEL_DEPORTE = {clave: icono for _, icono, clave in _DEPORTES}


def _icono(titulo: str, deporte: str | None = None) -> str:
    """The icon of the session: its saved sport (unit 119, R1); without one (or `otro`), read from its title."""
    if deporte in _ICONO_DEL_DEPORTE:
        return _ICONO_DEL_DEPORTE[deporte]
    plano = _plano(titulo)
    return next((icono for patron, icono in _ICONOS if patron.search(plano)), "🏃")


def _sin_pulso(texto: str) -> str:
    limpio = _SIN_FC.sub("", _PULSO.sub("", texto))
    return " ".join(limpio.split()).strip(" ,;·-")


def duracion(bloques: list[str]) -> timedelta:
    """Unit 076: how long the blocks of a session last, read as the watch reads them (`plan.reloj.duracion`, unit 139).
    One hour if there are none or a block says no duration (one it cannot read, a distance without a pace), C-270."""
    segundos = reloj.duracion(bloques)
    return timedelta(seconds=segundos) if segundos is not None else UNA_HORA


def cuerpo_del_evento(sesion_id: str, sesion: dict[str, Any], zona: str | None = None) -> dict[str, Any]:
    """The event of one session: its type in the title, its day (all day) and its blocks. Nothing else (R5).

    Unit 119 (R1): the type is the sport saved in the session (`deporte`), and only without one the title says it.

    Unit 076: with its `hora`, from that hour in `zona` (the one of this PC) for as long as its blocks last
    (`duracion`), with that hour kept in `tridata_hora`; without it, all day as always."""
    dia = date.fromisoformat(sesion["fecha"])
    titulo = _sin_pulso(sesion["titulo"]) or sesion["titulo"]
    bloques = [b for b in (_sin_pulso(b) for b in sesion.get("bloques") or []) if b]
    descripcion = "\n\n".join(x for x in ("\n".join(bloques), sesion.get("descripcion") or "") if x)  # unit 188
    cuerpo: dict[str, Any] = {"summary": f"{_icono(titulo, sesion.get('deporte'))} {titulo}", "description": descripcion,
                              "start": {"date": dia.isoformat()}, "end": {"date": (dia + timedelta(days=1)).isoformat()},
                              "extendedProperties": {"private": {CLAVE: sesion_id}}}
    if sesion.get("lugar"):  # unit 188 (R-582): its place, as the location of the event
        cuerpo["location"] = str(sesion["lugar"])
    hora = sesion.get("hora")
    if hora:
        horas, minutos = (int(x) for x in str(hora).split(":"))
        leida = datetime(dia.year, dia.month, dia.day, horas, minutos)
        inicio = leida.replace(tzinfo=ZoneInfo(zona)) if zona else leida.astimezone()
        fin = (inicio + duracion([str(b) for b in sesion.get("bloques") or []])).astimezone(inicio.tzinfo)
        extra = {"timeZone": zona} if zona else {}
        cuerpo["start"] = {"dateTime": inicio.isoformat(), **extra}
        cuerpo["end"] = {"dateTime": fin.isoformat(), **extra}
        cuerpo["extendedProperties"]["private"][CLAVE_HORA] = str(hora)
    return cuerpo


NO_HECHA = "No hecha"  # unit 159 (R-483): before the title of a past session not done, after its icon


def _previstas(planes: Planes, ident: int | None, zona: str | None = None,
               marcadas: set[str] | None = None) -> dict[str, dict[str, Any]]:
    """`{session id: its event}` of the plan in course, every day of it (unit 054, R5); with its hour (076) in `zona`.
    Unit 159: the ids of the sessions marked «no hecha» are added to `marcadas`."""
    if ident is None:
        return {}
    with planes._connect() as conn:  # the same SQLite of `Planes`, as the cards of the 041 do
        filas = conn.execute("SELECT orden, fecha, titulo, bloques, hora, deporte, no_hecha, descripcion, lugar "
                             "FROM plan_sesion "
                             "WHERE plan_id = ? ORDER BY fecha, orden", (ident,)).fetchall()
    if marcadas is not None:
        marcadas.update(f"{ident}-{f['orden']}" for f in filas if f["no_hecha"])
    return {f"{ident}-{f['orden']}": cuerpo_del_evento(f"{ident}-{f['orden']}", {
        "fecha": f["fecha"], "titulo": f["titulo"], "bloques": json.loads(f["bloques"]), "hora": f["hora"],
        "deporte": f["deporte"], "descripcion": f["descripcion"], "lugar": f["lugar"]}, zona)
        for f in filas}


def _no_hechas(deseadas: dict[str, dict], marcadas: set[str], hoy: date, con_store: bool) -> None:
    """Unit 159 (R-483): «🏃 No hecha · …» on each wanted session of a day that is over that is marked or, with the
    trainings read (`con_store`, from `DESDE_HECHOS`), has none of its sport that day."""
    for sesion, cuerpo in deseadas.items():
        dia = _dia(cuerpo)
        if dia >= hoy or not (sesion in marcadas or (con_store and dia >= DESDE_HECHOS)):
            continue
        icono, _, titulo = cuerpo["summary"].partition(" ")
        cuerpo["summary"] = f"{icono} {NO_HECHA} · {titulo}"


# -- unit 054: the trainings done ---------------------------------------------------------------------------------------

def zona_local() -> str | None:
    """The IANA zone of this PC (`TZ`, or where `/etc/localtime` points), or None if it cannot be told."""
    candidatas = [os.environ.get("TZ", "").lstrip(":")]
    try:
        destino = str(Path("/etc/localtime").resolve())
        candidatas.append(destino.split("zoneinfo/", 1)[1] if "zoneinfo/" in destino else "")
    except OSError:
        pass
    for nombre in candidatas:
        try:
            if nombre:
                ZoneInfo(nombre)
                return nombre
        except (ZoneInfoNotFoundError, ValueError):
            continue
    return None


def _distancia(metros: float, natacion: bool) -> str:
    if natacion:
        return f"{round(metros)} m"
    return f"{metros / 1000:.1f}".replace(".", ",") + " km"


def _deporte(actividad: dict[str, Any]) -> tuple[str, str] | None:
    """Its icon and its key (`carrera`, `bici`, `natacion`, `fuerza`), or None if it is none of them (057 R3)."""
    tipo = actividad.get("activity_type")
    return next(((icono, clave) for tipos, icono, clave in _DEPORTES if tipo in tipos), None)


def _hora(valor: Any) -> datetime | None:
    """The start of an activity, or None if it has none or it cannot be read (062 R2: then the event is all day)."""
    if not valor:
        return None
    try:
        return datetime.fromisoformat(str(valor))
    except ValueError:
        return None


def cuerpo_del_hecho(actividades: list[dict[str, Any]], zona: str | None, carrera: str | None = None) -> dict[str, Any]:
    """The event of what was done of one sport in a day (unit 057): «🏃 80' · 17,0 km (Salto 15K)», the minutes and the
    distance summed, from the start of the first one to the end of the last one in `zona` (the one of this PC); all
    day if one has no hour or one that cannot be read (062 R2). Nothing else of the activities (054 R1, R2);
    `carrera`, the race of the plan that day."""
    icono, clave = _deporte(actividades[0]) or ("🏃", "otro")
    segundos = sum(float(a.get("duration_seconds") or 0) for a in actividades)
    metros = sum(float(a.get("distance_meters") or 0) for a in actividades)
    partes = [f"{icono} {round(segundos / 60)}'"]
    if metros > 0:
        partes.append(_distancia(metros, clave == "natacion"))
    titulo = " · ".join(partes) + (f" ({carrera})" if carrera else "")
    cuerpo: dict[str, Any] = {"summary": titulo, "description": HECHO}
    dia = date.fromisoformat(str(actividades[0]["activity_date"]))
    leidas = [i for i in (_hora(a.get("start_time_local")) for a in actividades) if i is not None]
    if len(leidas) == len(actividades):
        tramos = []
        for a, leida in zip(actividades, leidas, strict=True):
            inicio = leida.replace(tzinfo=ZoneInfo(zona)) if zona else leida.astimezone()
            tramos.append((inicio, inicio + timedelta(seconds=round(float(a.get("duration_seconds") or 0)))))
        extra = {"timeZone": zona} if zona else {}
        cuerpo["start"] = {"dateTime": min(t[0] for t in tramos).isoformat(), **extra}
        cuerpo["end"] = {"dateTime": max(t[1] for t in tramos).isoformat(), **extra}
    else:
        cuerpo["start"] = {"date": dia.isoformat()}
        cuerpo["end"] = {"date": (dia + timedelta(days=1)).isoformat()}
    cuerpo["extendedProperties"] = {"private": {CLAVE_HECHO: f"{dia.isoformat()}/{clave}"}}
    return cuerpo


def _carreras(planes: Planes, ident: int | None) -> dict[str, str]:
    """`{day: the name of the race of the plan in course}`, without what goes in brackets at its end (057 R2)."""
    if ident is None:
        return {}
    with planes._connect() as conn:
        filas = conn.execute("SELECT fecha, nombre FROM plan_carrera WHERE plan_id = ? AND fecha IS NOT NULL "
                             "ORDER BY orden", (ident,)).fetchall()
    dias: dict[str, str] = {}
    for f in filas:
        dias.setdefault(f["fecha"], _ENTRE_PARENTESIS.sub("", f["nombre"]).strip() or f["nombre"])
    return dias


def _hechos(store: DataStore, hoy: date, zona: str | None,
            carreras: dict[str, str] | None = None) -> dict[str, dict[str, Any]]:
    """`{<day>/<sport>: its event}` of what was done since `DESDE_HECHOS` (054 R1, R3), one per day and sport (057),
    but the commutes, a ride of less than `MINIMO_BICI_S` (056), and what is not a sport (057 R3). An event no longer
    wanted (the per-activity ones of the 054 too) leaves the calendar."""
    grupos: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for a in store.activities_between(DESDE_HECHOS, hoy):
        deporte = _deporte(a)
        if deporte is None or _desplazamiento(a):
            continue
        grupos.setdefault((str(a["activity_date"]), deporte[1]), []).append(a)
    carreras = carreras or {}
    return {f"{dia}/{clave}": cuerpo_del_hecho(sorted(grupo, key=lambda a: str(a.get("start_time_local") or "")),
                                               zona, carreras.get(dia))
            for (dia, clave), grupo in grupos.items()}


def _dia_y_deporte(cuerpo: dict[str, Any]) -> tuple[str, str]:
    """The day and the sport (its icon, the first word of «🏃 80' …» and of «🏃 Series …», 057) of an event."""
    inicio = cuerpo["start"]
    return (inicio.get("date") or inicio["dateTime"][:10]), cuerpo["summary"].split()[0]


def _sin_las_entrenadas(deseadas: dict[str, dict], hechos: dict[str, dict]) -> dict[str, dict]:
    """Unit 056 (R3): a session of a day that already has a training done of its sport is not wanted: that day
    shows only the training. A session of a sport not done that day stays."""
    entrenado = {_dia_y_deporte(c) for c in hechos.values()}
    return {sesion: c for sesion, c in deseadas.items() if _dia_y_deporte(c) not in entrenado}


def _desplazamiento(actividad: dict[str, Any]) -> bool:
    return (actividad.get("activity_type") in CYCLING_TYPES
            and float(actividad.get("duration_seconds") or 0) < MINIMO_BICI_S)


def _mismo_momento(actual: dict, deseado: dict) -> bool:
    """Whether a start (or an end) of Google says the same as the wanted one: the same day, or the same instant
    whatever the offset Google writes it with."""
    if "date" in deseado:
        return actual.get("date") == deseado["date"] and not actual.get("dateTime")
    if not actual.get("dateTime"):
        return False
    return _fecha_hora(actual["dateTime"]) == _fecha_hora(deseado["dateTime"])


def _cambio_hecho(evento: dict, cuerpo: dict) -> dict:
    """What to patch so the event says what the activity says now. When it goes from all day to its hour (or back),
    the other field is cleared (`None`), as a patch of Google needs."""
    cambio = {k: cuerpo[k] for k in ("summary", "description") if evento.get(k) != cuerpo[k]}
    for lado in ("start", "end"):
        actual = evento.get(lado) or {}
        if not _mismo_momento(actual, cuerpo[lado]):
            otro = {"dateTime": None, "timeZone": None} if "date" in cuerpo[lado] else {"date": None}
            cambio[lado] = {**{k: v for k, v in otro.items() if k in actual}, **cuerpo[lado]}
    return cambio


def _fecha_hora(texto: str) -> datetime:
    return datetime.fromisoformat(texto[:-1] + "+00:00" if texto.endswith("Z") else texto)


def _dia(evento: dict) -> date:
    inicio = evento.get("start") or {}
    if inicio.get("date"):
        return date.fromisoformat(inicio["date"])
    return _fecha_hora(inicio["dateTime"]).date()


def _cambio(evento: dict, cuerpo: dict) -> dict:
    """What to patch so the event says what the session says now, keeping the hour the athlete gave it (R3).

    Unit 076: a session with its hour wins (its start and end, as `_cambio_hecho`); one that lost the hour TriData gave
    its event (`tridata_hora`) goes back to all day.

    Unit 188 (R-582): its place too: an event without `location` is one without a place; a place removed is patched
    as an empty `location`."""
    cambio = _cambio_sin_lugar(evento, cuerpo)
    lugar = cuerpo.get("location") or ""
    if (evento.get("location") or "") != lugar:
        cambio["location"] = lugar
    return cambio


def _cambio_sin_lugar(evento: dict, cuerpo: dict) -> dict:
    """`_cambio` but the place (unit 076: the summary, the description and the hour)."""
    privado = (evento.get("extendedProperties") or {}).get("private") or {}
    hora_dada, hora = privado.get(CLAVE_HORA) or None, cuerpo["extendedProperties"]["private"].get(CLAVE_HORA)
    if hora or hora_dada:
        cambio = _cambio_hecho(evento, cuerpo)
        if hora != hora_dada:
            cambio["extendedProperties"] = {"private": {**cuerpo["extendedProperties"]["private"],
                                                        CLAVE_HORA: hora or ""}}
        return cambio
    cambio = {k: cuerpo[k] for k in ("summary", "description") if evento.get(k) != cuerpo[k]}
    dia = date.fromisoformat(cuerpo["start"]["date"])
    inicio, fin = evento.get("start") or {}, evento.get("end") or {}
    if inicio.get("dateTime") and fin.get("dateTime"):
        desde, hasta = _fecha_hora(inicio["dateTime"]), _fecha_hora(fin["dateTime"])
        if desde.date() != dia:
            nuevo = datetime.combine(dia, desde.timetz())
            cambio["start"] = {**inicio, "dateTime": nuevo.isoformat()}
            cambio["end"] = {**fin, "dateTime": (nuevo + (hasta - desde)).isoformat()}
    elif not _mismo_momento(inicio, cuerpo["start"]) or not _mismo_momento(fin, cuerpo["end"]):
        cambio["start"], cambio["end"] = cuerpo["start"], cuerpo["end"]
    return cambio


# -- unit 132: the own events of the athlete ------------------------------------------------------------------------

def cuerpo_del_propio(evento: dict[str, Any], zona: str | None = None) -> dict[str, Any]:
    """The event of «TriData» of one own event: its title, its hours in `zona` (all day without them) and, as
    description, its note and «Carrera: <its race>». Nothing else (R-410)."""
    dia = date.fromisoformat(evento["fecha"])
    descripcion = "\n".join(x for x in (evento.get("nota") or "",
                                         f"Carrera: {evento['carrera']}" if evento.get("carrera") else "") if x)
    cuerpo: dict[str, Any] = {"summary": evento["titulo"], "description": descripcion,
                              "start": {"date": dia.isoformat()}, "end": {"date": (dia + timedelta(days=1)).isoformat()},
                              "extendedProperties": {"private": {CLAVE_EVENTO: str(evento["id"])}}}
    if evento.get("inicio") and evento.get("fin"):
        extra = {"timeZone": zona} if zona else {}
        for lado, hora in (("start", evento["inicio"]), ("end", evento["fin"])):
            horas, minutos = (int(x) for x in str(hora).split(":"))
            leida = datetime(dia.year, dia.month, dia.day, horas, minutos)
            momento = leida.replace(tzinfo=ZoneInfo(zona)) if zona else leida.astimezone()
            cuerpo[lado] = {"dateTime": momento.isoformat(), **extra}
    return cuerpo


def _propios(planes: Planes, zona: str | None) -> dict[str, dict[str, Any]]:
    """`{its id: its event}` of every own event (read only: without its table, none)."""
    ruta = getattr(planes, "_db_path", None)  # the same SQLite of `Planes`
    return {str(e["id"]): cuerpo_del_propio(e, zona) for e in eventos_propios.leer(ruta)} if ruta is not None else {}


def _cambio_propio(evento: dict, cuerpo: dict) -> dict:
    """What to patch so it says what the event of the app says; an empty description Google leaves out is empty."""
    return _cambio_hecho({**evento, "description": evento.get("description") or "",
                          "summary": evento.get("summary") or ""}, cuerpo)


def _del_plan(sesion: str, ident: int | None) -> bool:
    return ident is not None and sesion.split("-", 1)[0] == str(ident)


def sincronizar(planes: Planes, calendario: Calendario, hoy: date, store: DataStore | None = None, *,
                zona: str | None = None) -> dict[str, int]:
    """One pass: `{creados, cambiados, borrados}`. `ErrorCalendario` if Google fails (the next pass tries again: what
    was already made stays and is found by its key, R8) or without connecting (then nothing talks to Google, R6).

    Unit 054: with `store`, the trainings done since `DESDE_HECHOS` too, at their hour in `zona` (by default the one
    of this PC); without it, the events of trainings are not touched."""
    if not calendario.conectado:
        raise ErrorCalendario(SIN_CONECTAR)
    ident = planes.en_curso(hoy)
    zona = zona or zona_local()
    marcadas: set[str] = set()
    deseadas = _previstas(planes, ident, zona, marcadas)
    hechos = _hechos(store, hoy, zona, _carreras(planes, ident)) if store is not None else None
    if hechos:  # unit 159: a session marked «no hecha» stays even with a training of its sport that day
        deseadas = {**_sin_las_entrenadas(deseadas, hechos),
                    **{s: c for s, c in deseadas.items() if s in marcadas and _dia(c) < hoy}}
    _no_hechas(deseadas, marcadas, hoy, store is not None)
    calendario.asegurar()  # «TriData» is still there (the athlete may have deleted it: then a new one)
    por_sesion: dict[str, list[dict]] = {}
    por_actividad: dict[str, list[dict]] = {}
    por_propio: dict[str, list[dict]] = {}  # unit 132
    for evento in calendario.eventos():
        privado = (evento.get("extendedProperties") or {}).get("private") or {}
        if privado.get(CLAVE):  # an event of the athlete's own in «TriData» is not touched
            por_sesion.setdefault(privado[CLAVE], []).append(evento)
        elif privado.get(CLAVE_HECHO):
            por_actividad.setdefault(privado[CLAVE_HECHO], []).append(evento)
        elif privado.get(CLAVE_EVENTO):  # unit 132: one of the own events of the app; without a key, not touched
            por_propio.setdefault(privado[CLAVE_EVENTO], []).append(evento)

    resumen = {"creados": 0, "cambiados": 0, "borrados": 0}
    actuales: dict[str, dict] = {}
    for sesion, eventos in por_sesion.items():
        if sesion in deseadas:
            actuales[sesion], sobran = eventos[0], eventos[1:]
        elif _del_plan(sesion, ident):  # it left the plan in course: whatever its day (R5)
            sobran = eventos
        else:  # another plan: a past day is history
            sobran = [e for e in eventos if _dia(e) >= hoy]
        for evento in sobran:
            calendario.borrar(evento["id"])
            resumen["borrados"] += 1

    hechos_actuales: dict[str, dict] = {}
    if hechos is not None:
        for actividad, eventos in por_actividad.items():
            if actividad in hechos:
                hechos_actuales[actividad], sobran = eventos[0], eventos[1:]
            else:
                sobran = eventos
            for evento in sobran:
                calendario.borrar(evento["id"])
                resumen["borrados"] += 1

    ids: dict[str, str] = {}
    for sesion, cuerpo in deseadas.items():
        actual = actuales.get(sesion)
        if actual is None:
            ids[sesion] = str(calendario.crear(cuerpo)["id"])
            resumen["creados"] += 1
            continue
        ids[sesion] = str(actual["id"])
        cambio = _cambio(actual, cuerpo)
        if cambio:
            calendario.cambiar(actual["id"], cambio)
            resumen["cambiados"] += 1
    calendario.recordar(ids)

    for actividad, cuerpo in (hechos or {}).items():
        actual = hechos_actuales.get(actividad)
        if actual is None:
            calendario.crear(cuerpo)
            resumen["creados"] += 1
            continue
        cambio = _cambio_hecho(actual, cuerpo)
        if cambio:
            calendario.cambiar(actual["id"], cambio)
            resumen["cambiados"] += 1

    _pasar_propios(calendario, _propios(planes, zona), por_propio, resumen)  # unit 132
    return resumen


def _pasar_propios(calendario: Calendario, deseados: dict[str, dict], por_propio: dict[str, list[dict]],
                   resumen: dict[str, int]) -> None:
    """Unit 132 (R-408): each own event, one event in «TriData»: the extra ones and those of events no longer in the
    app are deleted, the missing ones created, the others changed only if they say something else."""
    actuales: dict[str, dict] = {}
    for ident, encontrados in por_propio.items():
        if ident in deseados:
            actuales[ident], sobran = encontrados[0], encontrados[1:]
        else:
            sobran = encontrados
        for evento in sobran:
            calendario.borrar(evento["id"])
            resumen["borrados"] += 1
    for ident, cuerpo in deseados.items():
        actual = actuales.get(ident)
        if actual is None:
            calendario.crear(cuerpo)
            resumen["creados"] += 1
            continue
        cambio = _cambio_propio(actual, cuerpo)
        if cambio:
            calendario.cambiar(actual["id"], cambio)
            resumen["cambiados"] += 1


__all__ = ["CLAVE", "CLAVE_EVENTO", "CLAVE_HECHO", "CLAVE_HORA", "cuerpo_del_evento", "cuerpo_del_hecho",
           "cuerpo_del_propio", "duracion", "sincronizar",
           "zona_local"]
