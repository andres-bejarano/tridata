"""Unit 197 (REC-100 of `preguntar-equipo`: R-601..R-605, G-102): the stretches with a name, by the team of the PC.

`preparar_tramo_desde_pc` says, writing NOTHING, the piece of a session that would get a name (or the named stretch that
would be removed) with its fingerprint; `guardar_tramo_desde_pc` does it only with that fingerprint (the athlete's
«sí») and leaves the message of the `papel` in «Desde el PC». `tramo_desde_pc` (`get_tramo`) gives every time he did
it, and `tramos_de_la_salida` which ones a session passes, for its profile.

To know whether a session passes a stretch its route is asked to Garmin once, looked at in memory and dropped: what is
kept is in which km it passes. First goes what the PC already knows (`puede_llevar`); then at most `MAX_NUEVAS`
sessions each time, stopping at a 429 or after `MAX_SEGUIDOS` failures in a row. What Garmin did not give is not
«does not pass»: it is counted, and asked again the next time (R-604). No answer, log or error carries a coordinate:
of an error only its type is said.
"""
from __future__ import annotations

import logging
import math
import sqlite3
from collections.abc import Callable, Sequence
from typing import Any

from ..fuerza import fecha_con_dia
from ..garmin_client import GarminRateLimitError
from ..importar_strava import PREFIJO as DE_STRAVA
from ..nutricion.ajustes import DESDE_SIEMPRE
from ..plan.rutas import medir, puntos_garmin, texto_medida, texto_tiempo
from ..plan.tramos import (FAMILIAS, LARGO_MINIMO_M, NombreUsado, Paso, Tramo, Tramos, Trozo, TrozoMal, cortar, familia,
                           puede_llevar, reconocer)
from .desde_pc import (CAMBIO_VISTO, GARMIN_FRENA, NADA, PAPELES_PC, Equipo, _apuntar, _coma, _huella_de,
                       papel_no_valido)

log = logging.getLogger(__name__)

MAX_NUEVAS = 15  # sessions asked to Garmin each time (R-604)
MAX_SEGUIDOS = 3  # failures in a row after which Garmin is left alone
LARGO_NOMBRE = 60
PREGUNTA_TRAMO = ("Enséñaselo a Andrés tal cual y pregúntale; solo con su «sí», llama a guardar_tramo con lo mismo que "
                  "diste a preparar_tramo y esta huella.")
NO_RESPONDE = "Garmin no me ha dado su recorrido ahora. Vuelve a pedírmelo más tarde y sigo solo con lo que queda."
QUEDAN = f"miro {MAX_NUEVAS} nuevas como mucho cada vez. Vuelve a pedírmelo y sigo con las que quedan."


class _NoSePuede(Exception):
    """Why nothing is prepared, in words for the team."""


def _repo(equipo: Equipo) -> Tramos:
    return Tramos(equipo.asistente.registro.db_path)


def _km(metros: float) -> str:
    return _coma(round(metros / 1000, 1))


def _entre(paso: Paso) -> str:
    return f"km {_km(paso[0])}–{_km(paso[1])}"


def _medidas(t: Trozo) -> str:
    """«5,9 km · +330 m (5,6 %)»."""
    if t.desnivel_m is None:
        return f"{_km(t.largo_m)} km · sin altitud"
    return f"{_km(t.largo_m)} km · {round(t.desnivel_m):+d} m ({_coma(round(t.desnivel_m / t.largo_m * 100, 1) or 0.0)} %)"


def _nombres(tramos: Sequence[Tramo]) -> str:
    return ", ".join(f"«{t.nombre}»" for t in tramos)


def _no_hay(repo: Tramos, nombre: str) -> str:
    hay = repo.lista()
    return (f"No hay ningún tramo que se llame «{nombre}»: "
            + (f"los que hay son {_nombres(hay)}." if hay else "aún no hay ninguno con nombre."))


def _visto(a: dict) -> str:
    """How a session is now: if Garmin changes it (trimmed, synced again), it is looked at again."""
    return f"{a.get('distance_meters')}|{a.get('duration_seconds')}|{a.get('start_time_local')}"


# -- looking at sessions -------------------------------------------------------------------------------------------------

def _garmin(equipo: Equipo) -> Any:
    if equipo.asistente.planes is None:
        raise RuntimeError("no plans, no Garmin")
    return equipo.asistente.planes.garmin()


def _mirar(equipo: Equipo, repo: Tramos, pendientes: Sequence[tuple[dict, Sequence[Tramo]]]) -> tuple[int, str]:
    """Asks Garmin for the route of each session and writes down where it passes each of its stretches. Returns how many
    are left without looking and why (""). One login for all of them."""
    if not pendientes:
        return 0, ""
    miradas = seguidos = 0
    motivo = ""
    garmin: Any = None
    for a, tramos in pendientes[:MAX_NUEVAS]:
        ident, visto = str(a["activity_id"]), _visto(a)
        pasos: list[list[Paso]] | None = None
        sin_posicion = False
        try:
            if garmin is None:
                garmin = _garmin(equipo)
            puntos = puntos_garmin(garmin.recorrido_actividad(ident, a.get("duration_seconds") or 0))
            if any(p.lat is not None for p in puntos):
                pasos = [reconocer(puntos, t) for t in tramos]
            else:  # not one position is not «does not pass»: it could not be looked at
                sin_posicion, motivo = True, NO_RESPONDE
        except GarminRateLimitError:
            log.warning("named stretches: Garmin is limiting the requests (429)")
            motivo = GARMIN_FRENA
            break
        except Exception as exc:  # noqa: BLE001 - the unofficial way fails at times: it stays to be looked at (R-604)
            log.warning("named stretches: Garmin did not give a route (%s)", type(exc).__name__)
            motivo = NO_RESPONDE
        if pasos is None:
            if garmin is None:  # not even the login: the sessions have no blame
                break
            for t in tramos:
                repo.apuntar_fallo(t.id, ident, visto)
            seguidos = 0 if sin_posicion else seguidos + 1  # Garmin did answer
            if seguidos == MAX_SEGUIDOS:
                break
            continue
        seguidos = 0
        miradas += 1
        for t, suyos in zip(tramos, pasos, strict=True):
            repo.apuntar_mirado(t.id, ident, visto, suyos)
    faltan = len(pendientes) - miradas
    log.info("named stretches: %d sessions looked at, %d left", miradas, faltan)
    return faltan, (motivo or QUEDAN) if faltan else ""


def _lo_que_queda(equipo: Equipo, repo: Tramos, a: dict, tramo: Tramo) -> bool:
    """Whether that session has to be asked to Garmin for that stretch; what the PC rules out is written down (R-604)."""
    store = equipo.asistente.store
    detalle = store.leer_detalle(str(a["activity_id"])) if store is not None else None
    if puede_llevar(detalle, a.get("distance_meters"), tramo):
        return True
    repo.apuntar_mirado(tramo.id, str(a["activity_id"]), _visto(a), [])
    return False


def tramos_de_la_salida(equipo: Equipo, a: dict) -> str:
    """R-603: which named stretches that session passes and in which km, in a line for its profile ("" if there are none
    of its sport). It asks Garmin at most once, and only if the PC cannot tell."""
    deporte = familia(a.get("activity_type"))
    repo = _repo(equipo)
    tramos = [t for t in repo.lista() if t.familia == deporte]
    if not tramos:
        return ""
    ident = str(a["activity_id"])

    def mirado(t: Tramo) -> list[Paso] | None:
        m = repo.mirados(t.id).get(ident)
        return m.pasos if m is not None and m.visto == _visto(a) else None

    pendientes = [t for t in tramos if mirado(t) is None and _lo_que_queda(equipo, repo, a, t)]
    motivo = ""
    if pendientes and ident.startswith(DE_STRAVA):
        motivo = "vino de Strava y Garmin no tiene su recorrido."
    elif pendientes:
        _, motivo = _mirar(equipo, repo, [(a, pendientes)])
    pasa, sin_mirar = [], []
    for t in tramos:
        pasos = mirado(t)
        if pasos is None:
            sin_mirar.append(t)
        elif pasos:
            pasa.append(f"«{t.nombre}» ({' y '.join(_entre(p) for p in pasos)})")
    lineas = []
    if pasa:
        lineas.append(f"Pasa por estos tramos con nombre: {', '.join(pasa)}.")
    if sin_mirar:
        lineas.append(f"No he podido mirar si pasa por {_nombres(sin_mirar)}: {motivo or NO_RESPONDE}")
    return "\n".join(lineas) or "No pasa por ninguno de sus tramos con nombre."


# -- get_tramo -----------------------------------------------------------------------------------------------------------

def tramo_desde_pc(equipo: Equipo, nombre: Any = None) -> str:
    """R-602, R-604 (C-780, C-782): every time he did that stretch, in its direction and sport, from the newest to the
    oldest, and the fastest. Without a name, the stretches there are."""
    repo = _repo(equipo)
    if not str(nombre or "").strip():
        hay = repo.lista()
        if not hay:
            return "Aún no hay ningún tramo con nombre: se le pone a un trozo de una salida con preparar_tramo."
        return "Tramos con nombre (get_tramo con su nombre):\n" + "\n".join(
            f"- «{t.nombre}» · {t.familia} · {_medidas(t)}" for t in hay)
    tramo = repo.por_nombre(str(nombre))
    if tramo is None:
        return _no_hay(repo, str(nombre).strip())
    store = equipo.asistente.store
    salidas = [a for a in store.activities_between(DESDE_SIEMPRE, equipo.asistente.hoy())
               if a.get("activity_type") in FAMILIAS[tramo.familia]] if store is not None else []
    salidas.sort(key=lambda a: (a.get("activity_date") or "", a.get("start_time_local") or "", str(a["activity_id"])),
                 reverse=True)
    mirados = repo.mirados(tramo.id)
    pendientes, de_strava = [], 0
    for a in salidas:
        m = mirados.get(str(a["activity_id"]))
        igual = m is not None and m.visto == _visto(a)
        if m is not None and igual and m.pasos is not None:
            continue
        if not _lo_que_queda(equipo, repo, a, tramo):
            continue
        if str(a["activity_id"]).startswith(DE_STRAVA):
            de_strava += 1
        else:
            pendientes.append((m.fallos if m is not None and igual else 0, a))
    pendientes.sort(key=lambda x: x[0])  # the ones that failed go last, so they never block the others
    faltan, motivo = _mirar(equipo, repo, [(a, [tramo]) for _, a in pendientes])

    mirados = repo.mirados(tramo.id)
    a_pie = tramo.familia != "bici"
    veces: list[tuple[str, dict[str, Any] | None]] = []
    lineas = []
    for a in salidas:
        m = mirados.get(str(a["activity_id"]))
        if m is None or not m.pasos or m.visto != _visto(a):
            continue
        detalle = store.leer_detalle(str(a["activity_id"])) if store is not None else None
        for paso in reversed(m.pasos):
            medida = medir(detalle, *paso) if detalle else None
            dia = fecha_con_dia(str(a["activity_date"]))
            veces.append((dia, medida))
            lineas.append(f"- {dia} · {_entre(paso)} · {texto_medida(medida, a_pie)} · actividad {a['activity_id']}")
    cabecera = f"Tramo «{tramo.nombre}» · {tramo.familia} · {_medidas(tramo)}."
    if not lineas:
        partes = [f"{cabecera} No sale en ninguna de las salidas miradas."]
    else:
        partes = [f"{cabecera} Hecho en ese sentido, de la vez más nueva a la más vieja:", *lineas]
        con_tiempo = [(m["segundos"], dia) for dia, m in veces if m is not None]
        if len(veces) == 1:
            partes.append(f"Es la única vez en las salidas miradas ({veces[0][0]}).")
        elif con_tiempo:
            segundos, dia = min(con_tiempo, key=lambda x: x[0])
            de = "" if len(con_tiempo) == len(veces) else " (de las que tienen tiempo)"
            partes.append(f"La más rápida{de}: {dia}, {texto_tiempo(segundos)}.")
    if faltan:
        partes.append(f"{'Falta 1 salida' if faltan == 1 else f'Faltan {faltan} salidas'} por mirar: {motivo}")
    if de_strava:
        partes.append(f"Sin mirar por venir de Strava (Garmin no tiene su recorrido): {de_strava}.")
    return "\n".join(partes)


# -- naming and removing -------------------------------------------------------------------------------------------------

def _nombre_valido(nombre: Any) -> str:
    limpio = " ".join(str(nombre or "").split())
    if not limpio or len(limpio) > LARGO_NOMBRE:
        raise _NoSePuede(f"El tramo necesita un nombre de 1 a {LARGO_NOMBRE} letras.")
    return limpio


def _numero(valor: Any) -> float | None:
    es = isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)
    return float(valor) if es else None


def _el_trozo(equipo: Equipo, actividad: Any, desde_km: Any, hasta_km: Any) -> tuple[dict, str, Paso]:
    """(the session, its sport, the metres of the piece), checked with what is on the PC: Garmin is not asked yet."""
    store = equipo.asistente.store
    ident = str(actividad or "").strip()
    if not ident:
        raise _NoSePuede("Falta de qué salida es (actividad: su id, de get_rutas o list_activities).")
    a = store.get_activity(ident) if store is not None else None
    if not a:
        raise _NoSePuede("Esa actividad no está en el PC: mira su id con get_rutas o list_activities.")
    deporte = familia(a.get("activity_type"))
    if deporte is None or ident.startswith(DE_STRAVA):
        raise _NoSePuede("De esa actividad no hay recorrido en Garmin: solo se le pone nombre a un trozo de una salida "
                         "en bici, a correr o a caminar al aire libre.")
    desde, hasta = _numero(desde_km), _numero(hasta_km)
    if desde is None or hasta is None:
        raise _NoSePuede("Falta de qué km a qué km es (desde_km y hasta_km).")
    detalle = store.leer_detalle(ident) if store is not None else None
    distancias = [d for d in (detalle or {}).get("distancia", []) if d is not None]
    total = max(distancias) if distancias else float(a.get("distance_meters") or 0)
    desde_m, hasta_m = desde * 1000, hasta * 1000
    if total < hasta_m <= round(total / 1000, 1) * 1000 + 1:
        hasta_m = total  # «to km 31» of a session whose profile says 31 km and has 30.96
    if round(hasta_m - desde_m) < LARGO_MINIMO_M:
        raise _NoSePuede(f"Un tramo con nombre tiene que medir al menos {LARGO_MINIMO_M} m, del km inicial al final.")
    if desde_m < 0 or hasta_m > total:
        raise _NoSePuede(f"Ese trozo se sale fuera de la salida, que va del km 0 al {_km(total)}.")
    return a, deporte, (desde_m, hasta_m)


def _poner(equipo: Equipo, repo: Tramos, nombre: str, actividad: Any, desde_km: Any,
           hasta_km: Any) -> tuple[str, str, Callable[[], str]]:
    usado = repo.por_nombre(nombre)
    if usado is not None:
        raise _NoSePuede(f"Ya hay un tramo que se llama «{usado.nombre}» ({_medidas(usado)}): dale otro nombre, o quita "
                         "antes ese.")
    a, deporte, paso = _el_trozo(equipo, actividad, desde_km, hasta_km)
    ident = str(a["activity_id"])
    motivo = ""
    try:
        puntos = puntos_garmin(_garmin(equipo).recorrido_actividad(ident, a.get("duration_seconds") or 0))
        trozo = cortar(puntos, *paso)
    except TrozoMal:
        motivo = "Garmin no tiene el recorrido de ese trozo (sin GPS, o se perdió ahí)."
    except GarminRateLimitError:
        log.warning("naming a stretch: Garmin is limiting the requests (429)")
        motivo = GARMIN_FRENA
    except Exception as exc:  # noqa: BLE001 - the unofficial way fails at times
        log.warning("naming a stretch: Garmin did not give the route (%s)", type(exc).__name__)
        motivo = "Garmin no me ha dado el recorrido de esa salida ahora: vuelve a pedírmelo más tarde."
    if motivo:
        raise _NoSePuede(motivo)
    store = equipo.asistente.store
    detalle = store.leer_detalle(ident) if store is not None else None
    medida = medir(detalle, *paso) if detalle else None
    dicho = (f"«{nombre}» · {deporte} · {_medidas(trozo)}: {_entre(paso)} de «{a.get('name') or 'Salida'}» del "
             f"{fecha_con_dia(str(a['activity_date']))}, en el sentido en que la hizo")
    vista = f"Tramo {dicho}.\nEse día: {texto_medida(medida, deporte != 'bici')}."
    huella = _huella_de(accion="tramo", nombre=nombre, deporte=deporte, actividad=ident, visto=_visto(a), paso=paso,
                        medidas=_medidas(trozo))

    def hacer() -> str:
        repo.guardar(nombre, deporte, trozo, ident, _visto(a), reconocer(puntos, trozo) or [paso], equipo.ahora())
        return f"Hecho: guardado el tramo {dicho}. Con get_tramo salen todas las veces que lo ha hecho."

    return vista, huella, hacer


def _quitar(repo: Tramos, nombre: str) -> tuple[str, str, Callable[[], str]]:
    tramo = repo.por_nombre(nombre)
    if tramo is None:
        raise _NoSePuede(_no_hay(repo, nombre))
    dicho = f"«{tramo.nombre}» · {tramo.familia} · {_medidas(tramo)}"

    def hacer() -> str:
        if not repo.quitar(tramo.id):
            raise NombreUsado("it was removed meanwhile")
        return f"Hecho: quitado el tramo {dicho}. Las salidas no se tocan."

    return (f"Se quitaría el tramo {dicho}, y lo que se ha mirado de él. Las salidas no se tocan.",
            _huella_de(accion="quitar tramo", id=tramo.id, nombre=tramo.nombre), hacer)


def _propuesta(equipo: Equipo, nombre: Any, actividad: Any, desde_km: Any, hasta_km: Any,
               quitar: Any) -> tuple[str, str, Callable[[], str]] | str:
    """(what would be done in words, its fingerprint, what does it), or why not. Writes nothing."""
    repo = _repo(equipo)
    try:
        limpio = _nombre_valido(nombre)
        if not quitar:
            return _poner(equipo, repo, limpio, actividad, desde_km, hasta_km)
        if any(x is not None for x in (actividad, desde_km, hasta_km)):
            raise _NoSePuede("O se pone nombre a un trozo o se quita un tramo: para quitarlo, solo su nombre y quitar.")
        return _quitar(repo, limpio)
    except _NoSePuede as exc:
        return f"{exc} {NADA}"


def preparar_tramo_desde_pc(equipo: Equipo, nombre: Any, actividad: Any = None, desde_km: Any = None,
                            hasta_km: Any = None, quitar: Any = False) -> str:
    """R-601 (C-779): what `guardar_tramo_desde_pc` would do and its fingerprint. Writes nothing."""
    propuesta = _propuesta(equipo, nombre, actividad, desde_km, hasta_km, quitar)
    if isinstance(propuesta, str):
        return propuesta
    vista, huella, _ = propuesta
    return f"Esto es lo que se haría (aún no se ha hecho nada):\n{vista}\n{PREGUNTA_TRAMO}\nHuella: {huella}"


def guardar_tramo_desde_pc(equipo: Equipo, papel: str, nombre: Any, huella: Any, actividad: Any = None,
                           desde_km: Any = None, hasta_km: Any = None, quitar: Any = False, texto: str = "") -> str:
    """R-601: what was shown, only if it is still that (`huella`); then the message of R-196. Else nothing."""
    if papel not in PAPELES_PC:
        return papel_no_valido(papel)
    propuesta = _propuesta(equipo, nombre, actividad, desde_km, hasta_km, quitar)
    if isinstance(propuesta, str):
        return propuesta
    vista, la_huella, hacer = propuesta
    if la_huella != str(huella or "").strip():
        return f"{CAMBIO_VISTO} {NADA} Lo que se haría ahora:\n{vista}\n{PREGUNTA_TRAMO}\nHuella: {la_huella}"
    try:
        hecho = hacer()
    except (NombreUsado, sqlite3.Error) as exc:  # another session got there first, or the base is busy
        log.warning("named stretch from the PC not saved (%s)", type(exc).__name__)
        return f"No se ha podido: ha cambiado mientras tanto. Prepáralo otra vez. {NADA}"
    log.info("named stretch saved or removed from the PC")
    _apuntar(equipo, papel, texto, hecho)
    return hecho


__all__ = ["guardar_tramo_desde_pc", "preparar_tramo_desde_pc", "tramo_desde_pc", "tramos_de_la_salida"]
