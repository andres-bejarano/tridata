"""Unit 140 (REC-75 of `ver-fitness`, R-453, R-441..R-444): what TriData on the computer reads for «Sesiones». Pure and
read only: it reuses what Fitness already computes (names by content, zones of the session, laps, the analysis of the
HR of unit 124) and only adds the desktop's own figures.

- `sesiones`: the runs, rides or both (never a pool swim) of the last 14, 42, 91, 182 or 365 days, newest first, each
  with its name by content, date, km, time, temperature and the drift of its HR (`analisis_pulso.deriva`, the one
  method of G-85) with its colour: green ≤ 5 %, orange 5-10 %, red > 10 %, grey without 20 steady minutes or without
  the series second by second. The drift is kept in memory by activity (the detail does not change once brought) and
  computed again when the state of its detail or its zones change.
- `sesion`: one session to the bottom — header, five figures, its zones, the laps of the watch and of 1 and 5 km
  (cut where the series reaches each km), the blocks of the plan with the fidelity (`analisis_pulso.analizar`, through
  `fitness._analisis`) and its series (time, km, HR, speed, height, power and zone) reduced to at most `MAX_PUNTOS`
  points in the window asked, one per second when the window fits (unit 141 zooms with it).
- `tramo`: a stretch chosen with the mouse — its time, distance, mean HR, pace (km/h on a ride), efficiency (metres
  per minute ÷ mean HR) and drift: the method of `analisis_pulso.deriva` over that stretch (its halves, the speed by
  heartbeat of the first against the second), only from 20 minutes on.
"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from typing import Any

from .analisis_pulso import LECTURAS, TRAMO_MINIMO_S, _media, _puntos, _zona, deriva
from .fitness import _analisis, _contenidos, _deporte_zonas, _parejas, _vuelta, deporte_semana, zonas_sesion
from .nutricion.ajustes import HistorialFC
from .storage import DataStore

PERIODOS = (14, 42, 91, 182, 365)  # 14 days · 6 weeks · 3 months · 6 months · 1 year
DIAS_POR_DEFECTO = 91
DEPORTES = ("correr", "bici", "todo")
DEPORTE_POR_DEFECTO = "correr"
PISCINA = ("lap_swimming",)  # R6: a pool swim is never in the list
MAX_PUNTOS = 2000
SIN_SERIE = "Sin pulso segundo a segundo de Garmin para esta sesión"
TRAMO_CORTO = "hace falta un tramo de 20 minutos"
COLOR = {"bien": "verde", "algo alta": "naranja", "alta": "rojo"}
NOMBRE = {"correr": "Correr", "bici": "Bici", "nadar": "Natación", "fuerza": "Fuerza", "otros": "Otros"}

Punto = tuple[float, float, Any, Any, Any]
_CACHE: dict[tuple[str, str], tuple[Any, dict[str, Any] | None]] = {}


def olvidar() -> None:
    """Empties the drifts kept in memory (the tests start clean)."""
    _CACHE.clear()


def _con_color(d: dict[str, Any] | None) -> dict[str, Any] | None:
    return None if d is None else {**d, "color": COLOR[d["lectura"]]}


def _zonas_de(historial: HistorialFC | None, a: dict) -> tuple[tuple[int, int], ...] | None:
    pulso = historial.vigente(date.fromisoformat(a["activity_date"])) if historial is not None else None
    return zonas_sesion(pulso, a.get("activity_type"))[0]


def _deriva(store: DataStore, historial: HistorialFC | None, a: dict) -> dict[str, Any] | None:
    """The drift of the session, kept by activity while its detail and its zones are the same."""
    ident = a["activity_id"]
    zonas = _zonas_de(historial, a)
    huella = (store.estado_detalle(ident), zonas, deporte_semana(a))
    clave = (str(store.db_path), ident)
    guardado = _CACHE.get(clave)
    if guardado is not None and guardado[0] == huella:
        return guardado[1]
    detalle = store.leer_detalle(ident) if huella[0] == "traido" else None
    valor = _con_color(deriva(detalle, zonas, deporte_semana(a))) if detalle is not None else None
    _CACHE[clave] = (huella, valor)
    return valor


def _del_deporte(a: dict, deporte: str) -> bool:
    if a.get("activity_type") in PISCINA:
        return False
    return deporte == "todo" or deporte_semana(a) == deporte


def _temperatura(store: DataStore, ident: str) -> int | None:
    clima = store.get_weather(ident)
    temp = (clima or {}).get("temp_c")
    return round(temp) if temp is not None else None


def comprobar(dias: int, deporte: str) -> None:
    if dias not in PERIODOS:
        raise ValueError("El periodo es de 14, 42, 91, 182 o 365 días.")
    if deporte not in DEPORTES:
        raise ValueError("El deporte es correr, bici o todo.")


def sesiones(store: DataStore | None, historial: HistorialFC | None, hoy: date, dias: int = DIAS_POR_DEFECTO,
             deporte: str = DEPORTE_POR_DEFECTO) -> dict[str, Any]:
    """R2 (R-441): `{dias, deporte, desde, hasta, sesiones}`; ValueError with a period or sport that is not one."""
    comprobar(dias, deporte)
    desde = hoy - timedelta(days=dias - 1)
    respuesta: dict[str, Any] = {"dias": dias, "deporte": deporte, "desde": desde.isoformat(),
                                 "hasta": hoy.isoformat(), "sesiones": []}
    if store is None:
        return respuesta
    delas = [a for a in store.activities_between(desde, hoy) if _del_deporte(a, deporte)]
    delas.sort(key=lambda a: (a["activity_date"], a.get("start_time_local") or "", a["activity_id"]), reverse=True)
    contenidos = _contenidos(store, historial, delas)
    del_plan = _parejas(store, delas)
    for a in delas:
        d = _deriva(store, historial, a)
        metros = a.get("distance_meters") or None
        respuesta["sesiones"].append({
            "actividad_id": a["activity_id"], "nombre": contenidos[a["activity_id"]]["nombre_contenido"],
            "fecha": a["activity_date"], "deporte": deporte_semana(a),
            "km": round(metros / 1000, 1) if metros else None, "duracion_s": a.get("duration_seconds") or None,
            "temperatura": _temperatura(store, a["activity_id"]), "deriva": d,
            "color": d["color"] if d else "gris", "del_plan": a["activity_id"] in del_plan})
    return respuesta


# -- the series in a window ---------------------------------------------------------------------------------------------

def _ventana(puntos: Sequence[Punto], desde: float | None, hasta: float | None) -> list[Punto]:
    return [p for p in puntos if (desde is None or p[0] >= desde) and (hasta is None or p[0] < hasta)]


def _serie(detalle: dict[str, list[float | None]], zonas: Any, desde: float | None,
           hasta: float | None) -> dict[str, list[Any]]:
    """`{t, km, pulso, velocidad, altura, potencia, zona}` of the window: every point when they fit in `MAX_PUNTOS`,
    else the mean of each bucket of consecutive ones."""
    t = detalle.get("t") or []
    n = len(t)
    columnas = {k: list(detalle.get(k) or [None] * n) for k in ("distancia", "pulso", "velocidad", "altura",
                                                                 "potencia")}
    filas: list[tuple[Any, ...]] = []
    for i, ti in enumerate(t):
        if ti is None or (desde is not None and ti < desde) or (hasta is not None and ti >= hasta):
            continue
        filas.append((float(ti), *(columnas[k][i] for k in ("distancia", "pulso", "velocidad", "altura", "potencia"))))
    cubo = max(1, -(-len(filas) // MAX_PUNTOS))
    salida: dict[str, list[Any]] = {k: [] for k in ("t", "km", "pulso", "velocidad", "altura", "potencia", "zona")}

    def media(valores: list[Any], decimales: int) -> float | None:
        con = [v for v in valores if v is not None]
        return round(sum(con) / len(con), decimales) if con else None

    for i in range(0, len(filas), cubo):
        trozo = filas[i:i + cubo]
        pulso = media([f[2] for f in trozo], 1)
        distancia = media([f[1] for f in trozo], 1)
        salida["t"].append(round(sum(f[0] for f in trozo) / len(trozo), 1))
        salida["km"].append(round(distancia / 1000, 3) if distancia is not None else None)
        salida["pulso"].append(pulso)
        salida["velocidad"].append(media([f[3] for f in trozo], 3))
        salida["altura"].append(media([f[4] for f in trozo], 1))
        salida["potencia"].append(media([f[5] for f in trozo], 0))
        salida["zona"].append(_zona(pulso, zonas))
    return salida


# -- the laps -----------------------------------------------------------------------------------------------------------

def _ritmo(metros: float | None, segundos: float, deporte: str) -> tuple[int | None, float | None]:
    """(s/km, km/h): a ride in km/h, anything else in s/km; None without distance or time."""
    if not metros or not segundos or metros <= 0:
        return None, None
    if deporte == "bici":
        return None, round(metros / segundos * 3.6, 1)
    return round(segundos / metros * 1000), None


def _vueltas_por_km(puntos: list[Punto], km: int, deporte: str) -> list[dict[str, Any]]:
    """Laps of `km` cut at the first point that reaches each multiple; the last, whatever is left. They add up the
    distance and the time of the series."""
    con = [p for p in puntos if p[2] is not None]
    if len(con) < 2:
        return []
    paso = km * 1000.0
    vueltas, inicio, n = [], 0, 1
    for i in range(1, len(con)):
        ultimo = i == len(con) - 1
        if con[i][2] - con[0][2] >= n * paso or ultimo:
            trozo = con[inicio:i + 1]
            metros = con[i][2] - con[inicio][2]
            segundos = con[i][0] - con[inicio][0]
            pulso = _media([(w, p) for _, w, _, p, _ in trozo[:-1] or trozo])
            ritmo, kmh = _ritmo(metros, segundos, deporte)
            a, b = (n - 1) * km, n * km
            etiqueta = f"{a}-{b}" if not ultimo or metros >= paso - 1 else \
                f"{a}-{_coma((con[i][2] - con[0][2]) / 1000)}"
            vueltas.append({"n": n, "etiqueta": etiqueta, "distancia_m": round(metros, 1),
                            "duracion_s": round(segundos), "ritmo_s_km": ritmo, "velocidad_kmh": kmh,
                            "pulso_medio": round(pulso) if pulso is not None else None})
            inicio, n = i, n + 1
            if ultimo:
                break
    return vueltas


def _coma(valor: float) -> str:
    return f"{valor:.1f}".replace(".", ",")


def _vueltas_reloj(store: DataStore, a: dict, zonas: Any, deporte: str) -> list[dict[str, Any]]:
    vueltas = []
    for i, v in enumerate(store.get_laps(a["activity_id"]), start=1):
        vuelta = _vuelta(i, v, a.get("activity_type"), zonas)
        ritmo, kmh = _ritmo(vuelta["distancia_m"], vuelta["duracion_s"] or 0, deporte)
        vueltas.append({"n": i, "etiqueta": str(i), "distancia_m": vuelta["distancia_m"],
                        "duracion_s": vuelta["duracion_s"], "ritmo_s_km": vuelta["ritmo_s_km"] or ritmo,
                        "velocidad_kmh": vuelta["velocidad_kmh"] or kmh, "pulso_medio": vuelta["pulso_medio"]})
    return vueltas


# -- one session ---------------------------------------------------------------------------------------------------------

def sesion(store: DataStore | None, historial: HistorialFC | None, ident: str, desde: float | None = None,
           hasta: float | None = None) -> dict[str, Any] | None:
    """R3, R5, R6 (R-442, R-444): one session to the bottom, or None if it does not exist."""
    a = store.get_activity(ident) if store is not None else None
    if a is None or store is None:
        return None
    deporte = deporte_semana(a)
    zonas = _zonas_de(historial, a)
    detalle = store.leer_detalle(ident)
    puntos = _puntos(detalle) if detalle is not None else []
    vueltas_fitness = [_vuelta(i, v, a.get("activity_type"), zonas)
                       for i, v in enumerate(store.get_laps(ident), start=1)]
    analisis = _analisis(store, historial, a, detalle, vueltas_fitness, zonas)
    metros, segundos = a.get("distance_meters") or None, a.get("duration_seconds") or None
    ritmo, kmh = _ritmo(metros, segundos or 0, deporte)
    con = detalle is not None and bool(puntos)
    fin = round(puntos[-1][0] + puntos[-1][1]) if con else None
    columnas = detalle or {}
    tiene = {"serie": con,
             "gps": con and deporte != "fuerza" and any(p[2] for p in puntos),
             "altura": con and any(x is not None for x in columnas.get("altura") or []),
             "potencia": con and any(x for x in columnas.get("potencia") or [])}
    d = _con_color(analisis["deriva"]) if con else None
    return {
        "actividad_id": ident, "nombre": analisis["nombre"], "fecha": a["activity_date"], "deporte": deporte,
        "deporte_nombre": NOMBRE.get(deporte, deporte), "del_plan": analisis["del_plan"],
        "temperatura": _temperatura(store, ident),
        "cifras": {"duracion_s": segundos, "distancia_m": metros,
                   "pulso_medio": round(a["avg_hr"]) if a.get("avg_hr") else None, "ritmo_s_km": ritmo,
                   "velocidad_kmh": kmh, "deriva": d},
        "zonas": [list(z) for z in zonas] if zonas else None, "zonas_deporte": _deporte_zonas(a.get("activity_type")),
        "tiene": tiene, "aviso": None if con else SIN_SERIE,
        "serie": _serie(detalle, zonas, desde, hasta) if con and detalle is not None else None,
        "ventana": {"desde": round(desde if desde is not None else 0), "hasta": round(hasta if hasta is not None
                                                                                     else fin), "fin": fin}
        if con and fin is not None else None,
        "vueltas": {"reloj": _vueltas_reloj(store, a, zonas, deporte),
                    "km1": _vueltas_por_km(puntos, 1, deporte) if tiene["gps"] else [],
                    "km5": _vueltas_por_km(puntos, 5, deporte) if tiene["gps"] else []},
        "bloques": analisis["bloques"], "fidelidad": analisis["fidelidad"], "aviso_bloques": analisis["aviso_bloques"]}


# -- a stretch (R4, R-443: the criterio portante) -----------------------------------------------------------------------

def _mmss(segundos: float) -> str:
    s = round(segundos)
    return f"{s // 60}:{s % 60:02d}"


def _texto_ritmo(ritmo: int | None, kmh: float | None) -> str:
    if kmh is not None:
        return f"{_coma(kmh)} km/h"
    return f"{_mmss(ritmo)} /km" if ritmo is not None else "sin ritmo"


def _cifras(trozo: list[Punto], deporte: str) -> dict[str, Any]:
    """Time, distance, mean HR, pace and the speed by heartbeat of some points."""
    segundos = sum(w for _, w, *_ in trozo)
    distancias = [p[2] for p in trozo if p[2] is not None]
    metros = None
    if len(distancias) >= 2 and deporte != "fuerza":
        ultimo = trozo[-1]
        final = ultimo[2] + (ultimo[4] or 0) * ultimo[1] if ultimo[2] is not None else distancias[-1]
        metros = max(0.0, final - distancias[0]) or None
    pulso = _media([(w, p) for _, w, _, p, _ in trozo])
    ritmo, kmh = _ritmo(metros, segundos, deporte)
    con = [(w, p, v) for _, w, _, p, v in trozo if p is not None and v is not None]
    v = _media([(w, v) for w, _, v in con])
    p = _media([(w, p) for w, p, _ in con])
    return {"segundos": segundos, "metros": metros, "pulso": pulso, "ritmo": ritmo, "kmh": kmh,
            "ef": v / p if v and p else None}  # as `analisis_pulso.deriva`


def tramo(store: DataStore | None, historial: HistorialFC | None, ident: str, desde: float,
          hasta: float) -> dict[str, Any] | None:
    """R4 (R-443): the stretch [`desde`, `hasta`) in seconds of the timer, or None if the session does not exist;
    ValueError if it ends before it starts."""
    if hasta <= desde:
        raise ValueError("El tramo acaba antes de empezar.")
    a = store.get_activity(ident) if store is not None else None
    if a is None or store is None:
        return None
    deporte = deporte_semana(a)
    vacio: dict[str, Any] = {"desde": round(desde), "hasta": round(hasta), "duracion_s": None, "distancia_m": None,
                             "pulso_medio": None, "ritmo_s_km": None, "velocidad_kmh": None, "eficiencia": None,
                             "deriva": None, "mitades": None, "frase": None, "aviso": SIN_SERIE}
    detalle = store.leer_detalle(ident)
    trozo = _ventana(_puntos(detalle), desde, hasta) if detalle is not None else []
    if not trozo:
        return vacio
    inicio, fin = trozo[0][0], trozo[-1][0] + trozo[-1][1]
    todo = _cifras(trozo, deporte)
    eficiencia = None
    if todo["metros"] and todo["pulso"] and todo["segundos"]:
        eficiencia = round(todo["metros"] / (todo["segundos"] / 60) / todo["pulso"], 2)
    respuesta = {**vacio, "desde": round(inicio), "hasta": round(fin), "duracion_s": round(todo["segundos"]),
                 "distancia_m": round(todo["metros"], 1) if todo["metros"] else None,
                 "pulso_medio": round(todo["pulso"]) if todo["pulso"] is not None else None,
                 "ritmo_s_km": todo["ritmo"], "velocidad_kmh": todo["kmh"], "eficiencia": eficiencia, "aviso": None}
    if fin - inicio < TRAMO_MINIMO_S:
        respuesta["aviso"] = TRAMO_CORTO
        return respuesta
    if deporte in ("nadar", "fuerza"):
        return respuesta
    mitad = (inicio + fin) / 2
    primera = _cifras([p for p in trozo if p[0] < mitad], deporte)
    segunda = _cifras([p for p in trozo if p[0] >= mitad], deporte)
    if not primera["ef"] or not segunda["ef"]:
        return respuesta
    pct = round((primera["ef"] - segunda["ef"]) / primera["ef"] * 100, 1)
    _, lectura, texto = next(x for x in LECTURAS if pct <= x[0])
    mitades = [{"pulso": round(m["pulso"]) if m["pulso"] is not None else None, "ritmo_s_km": m["ritmo"],
                "velocidad_kmh": m["kmh"]} for m in (primera, segunda)]
    frase = (f"1.ª mitad: {mitades[0]['pulso']} ppm a {_texto_ritmo(primera['ritmo'], primera['kmh'])} · "
             f"2.ª mitad: {mitades[1]['pulso']} ppm a {_texto_ritmo(segunda['ritmo'], segunda['kmh'])}. "
             f"Deriva {texto}.")
    respuesta.update(deriva={"pct": pct, "lectura": lectura, "texto": texto, "color": COLOR[lectura]},
                     mitades=mitades, frase=frase)
    return respuesta
