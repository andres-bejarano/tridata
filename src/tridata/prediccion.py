"""Unit 143 (REC-77 of `ver-fitness`, R-450..R-452, G-87): what TriData on the computer reads for «Predicción». Pure
and read only: it receives the activities, their series second by second (`storage.leer_detalle`) and Garmin's last
prediction (`race_predictions`), and only computes.

- G-87: always a range, never a number alone. Each method gives one time:
  - `riegel`: t2 = t1 × (d2 ÷ d1)^1,06 from the best mark of 5 km or more of the last 12 weeks — the best 5 km, 10 km,
    half or marathon inside any run with its series (a race, or a stretch of a session), or a whole run of 5 km or
    more without series —; «best» is the one that predicts the fastest time;
  - `garmin`: the predictor of Garmin, the last one the sync saved (5 km, 10 km, half and marathon; not the Behobia);
  - `km` (half and marathon): Riegel corrected by the «shape» of Runalyze — 2/3 the weekly km of 6 months against what
    the distance asks and 1/3 the long runs of the last 8 weeks against 4 —, a practical idea without a study behind
    it, and so it says. With a shape of 100 % it is Riegel; each point missing adds a third of it (a sixth in a half).
- The range goes from the fastest method to the slowest, and never narrower than ± 2,5 % of the most likely (the mean of
  the methods): with one method it is still a range.
- R-451: the weekly km and long runs against what the distance asks, and the HR at the most likely pace (± 5 s/km) in
  the long sessions (60′ or more) of the last 8 weeks, with its drift (the Pa:HR of the 124 between the first and the
  second half of those minutes).
"""
from __future__ import annotations

import json
from bisect import bisect_right
from collections.abc import Sequence
from datetime import date, timedelta
from typing import Any

from . import escritorio
from .analisis_pulso import PARADO, Detalle, _puntos, _zona
from .escritorio_tendencias import _minutos
from .fitness import deporte_semana, zonas_sesion
from .nutricion.ajustes import HistorialFC
from .storage import DataStore

EXPONENTE = 1.06
DISTANCIAS: dict[str, tuple[str, float]] = {
    "5k": ("5 km", 5000.0), "10k": ("10 km", 10000.0), "behobia": ("Behobia", 20000.0),
    "media": ("Media maratón", 21097.5), "maraton": ("Maratón", 42195.0)}
DISTANCIA_POR_DEFECTO = "maraton"
GARMIN = {"5k": "time_5k_seconds", "10k": "time_10k_seconds", "media": "time_half_marathon_seconds",
          "maraton": "time_marathon_seconds"}
MARCAS = (5000.0, 10000.0, 21097.5, 42195.0)  # the marks looked for inside a session
NOMBRE_MARCA = {5000.0: "5 km", 10000.0: "10 km", 21097.5: "media", 42195.0: "maratón"}
MINIMO_M = 5000.0  # G-87: a mark of 5 km or more
DIAS_MARCA = 12 * 7  # G-87: the last 12 weeks
DIAS_KM = 182  # the weekly km: the mean of 6 months (26 weeks)
DIAS_LARGAS = 8 * 7  # the long runs and the long sessions: the last 8 weeks
MAS_RAPIDO_M_S = 1000 / 150  # a «mark» faster than 2:30 /km is a jump of the GPS
REQUISITOS = {"media": {"km": 45, "larga_km": 16, "largas": 4},
              "maraton": {"km": 68, "larga_km": 28, "largas": 4}}
PENALIZA = {"media": 1 / 6, "maraton": 1 / 3}  # the time added with a shape of 0 %
MARGEN = 0.025  # the range is never narrower than ± 2,5 % of the most likely
RITMO_MARGEN_S = 5  # R-451: the HR at that pace ± 5 s/km
SESION_LARGA_S = 60 * 60
MINUTOS_MINIMOS = 5  # a long session counts with 5 minutes or more at that pace
MINUTOS_DERIVA = 20  # its drift, with 20 or more
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
BEHOBIA = "La Behobia tiene cuestas: orientativo. Sale de la fórmula como 20 km, y Garmin no la predice."
NOTA_MARATON = ("Siempre una horquilla: en maratón las fórmulas fallan 10 minutos o más en la mitad de los "
                "corredores populares. Tócalo y ves de dónde sale cada número.")
NOTA = "Siempre una horquilla: ninguna fórmula acierta al minuto. Tócalo y ves de dónde sale cada número."
RUNALYZE = "Es una idea práctica de Runalyze, no un estudio: se enseña como tal."

_CACHE: dict[tuple[str, str], tuple[Any, dict[str, Any]]] = {}


def olvidar() -> None:
    """Empties the figures kept in memory (the tests start clean)."""
    _CACHE.clear()


# -- texts ---------------------------------------------------------------------------------------------------------------

def _coma(valor: float, decimales: int = 1) -> str:
    return f"{valor:.{decimales}f}".replace(".", ",")


def texto_tiempo(segundos: float) -> str:
    """«3:19» (hours:minutes) from an hour on, «21:30» (minutes:seconds) under it."""
    minutos = int(segundos / 60 + 0.5)
    if minutos >= 60:
        return f"{minutos // 60}:{minutos % 60:02d}"
    s = int(segundos + 0.5)
    return f"{s // 60}:{s % 60:02d}"


def _hms(segundos: float) -> str:
    s = int(segundos + 0.5)
    if s >= 3600:
        return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}"
    return f"{s // 60}:{s % 60:02d}"


def _ritmo(segundos_km: float) -> str:
    s = int(segundos_km + 0.5)
    return f"{s // 60}:{s % 60:02d} /km"


def _fecha(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {MESES[d.month - 1]}"


def _km(metros: float) -> str:
    km = metros / 1000
    return f"{km:g}".replace(".", ",") if km == round(km, 3) else _coma(km)


# -- G-87: the methods ---------------------------------------------------------------------------------------------------

def riegel(segundos: float, desde_m: float, hasta_m: float) -> float:
    """t2 = t1 × (d2 ÷ d1)^1,06."""
    if desde_m == hasta_m:
        return segundos
    return segundos * (hasta_m / desde_m) ** EXPONENTE


def mejores_tramos(detalle: Detalle) -> dict[float, dict[str, float]]:
    """For each of `MARCAS` a session covers, its best time: `{metres: {segundos, desde_s}}`."""
    puntos = _puntos(detalle)
    n = len(puntos)
    if not n:
        return {}
    tiempos = [p[0] for p in puntos] + [puntos[-1][0] + puntos[-1][1]]
    hay_distancia = any(p[2] is not None for p in puntos)
    distancia = [0.0] * (n + 1)
    ultima = 0.0
    for i, (_, w, d, _, v) in enumerate(puntos):
        if hay_distancia:
            if d is not None:
                ultima = max(ultima, float(d))
            distancia[i] = ultima
        else:
            distancia[i + 1] = distancia[i] + (v or 0.0) * w
    if hay_distancia:
        distancia[n] = distancia[n - 1] + (puntos[-1][4] or 0.0) * puntos[-1][1]
    salida: dict[float, dict[str, float]] = {}
    for metros in MARCAS:
        if distancia[n] - distancia[0] < metros:
            continue
        mejor: tuple[float, float] | None = None
        for j in range(1, n + 1):
            i = bisect_right(distancia, distancia[j] - metros, 0, j) - 1
            if i < 0:
                continue
            tiempo = tiempos[j] - tiempos[i]
            if tiempo <= 0 or metros / tiempo > MAS_RAPIDO_M_S:
                continue
            if mejor is None or tiempo < mejor[0]:
                mejor = (tiempo, tiempos[i])
        if mejor is not None:
            salida[metros] = {"segundos": round(mejor[0], 1), "desde_s": mejor[1]}
    return salida


def forma(km_semana: float, km_pide: float, largas: int, largas_pide: int) -> float:
    """The «shape» of Runalyze: 2/3 the weekly km and 1/3 the long runs, each up to 100 %."""
    return (2 * min(1.0, km_semana / km_pide) + min(1.0, largas / largas_pide)) / 3


def corregir(segundos: float, una_forma: float, distancia: str) -> float:
    """Riegel corrected by the shape: as it is at 100 %; each point missing adds a third of it (a sixth in a half)."""
    return segundos * (1 + PENALIZA[distancia] * (1 - una_forma))


def horquilla(tiempos: Sequence[float], metros: float) -> dict[str, Any] | None:
    """G-87: `{desde_s, hasta_s, probable_s, ritmo_s_km, texto, probable, ritmo}` of the times of the methods; None
    without any."""
    if not tiempos:
        return None
    probable = sum(tiempos) / len(tiempos)
    desde = round(min(min(tiempos), probable * (1 - MARGEN)))
    hasta = round(max(max(tiempos), probable * (1 + MARGEN)))
    ritmo = round(probable / (metros / 1000))
    return {"desde_s": desde, "hasta_s": hasta, "probable_s": round(probable), "ritmo_s_km": ritmo,
            "texto": f"entre {texto_tiempo(desde)} y {texto_tiempo(hasta)}", "probable": texto_tiempo(probable),
            "ritmo": _ritmo(ritmo)}


# -- R-451: the HR at that pace ------------------------------------------------------------------------------------------

def _a_ritmo(minutos: list[dict[str, Any]], ritmo_s_km: float) -> list[dict[str, Any]]:
    elegidos = []
    for m in minutos:
        v = m["velocidad"]
        if v is None or v < PARADO or m["pulso"] is None:
            continue
        if abs(round(1000 / v, 1) - ritmo_s_km) <= RITMO_MARGEN_S:
            elegidos.append(m)
    return elegidos


def _pulso_de(elegidos: list[dict[str, Any]]) -> dict[str, Any] | None:
    if len(elegidos) < MINUTOS_MINIMOS:
        return None
    segundos = sum(m["segundos"] for m in elegidos)
    pulso = sum(m["pulso"] * m["segundos"] for m in elegidos) / segundos
    deriva = None
    if len(elegidos) >= MINUTOS_DERIVA:
        mitad = len(elegidos) // 2

        def ef(trozo: list[dict[str, Any]]) -> float:
            s = sum(m["segundos"] for m in trozo)
            return (sum(m["metros"] for m in trozo) / s) / (sum(m["pulso"] * m["segundos"] for m in trozo) / s)

        primera, segunda = ef(elegidos[:mitad]), ef(elegidos[mitad:])
        deriva = round((primera - segunda) / primera * 100, 1)
    return {"minutos": len(elegidos), "pulso": round(pulso), "pulso_exacto": pulso, "deriva_pct": deriva}


def pulso_a_ritmo(detalle: Detalle, ritmo_s_km: float) -> dict[str, Any] | None:
    """`{minutos, pulso, deriva_pct}` of the minutes after the first 10 run at `ritmo_s_km` ± 5 s/km; None with less
    than 5 of them. The drift, with 20 or more: the Pa:HR of the first half of them against the second."""
    resultado = _pulso_de(_a_ritmo(_minutos(detalle), ritmo_s_km))
    if resultado is not None:
        resultado.pop("pulso_exacto")
    return resultado


# -- from the store ------------------------------------------------------------------------------------------------------

def comprobar(distancia: str) -> None:
    if distancia not in DISTANCIAS:
        raise ValueError("La distancia es 5k, 10k, behobia, media o maraton.")


def _figuras(store: DataStore, a: dict) -> dict[str, Any]:
    """`{tramos, minutos}` of a session with its series, kept while its detail is the same; {} without it."""
    ident = a["activity_id"]
    huella = store.estado_detalle(ident)
    clave = (str(store.db_path), ident)
    guardado = _CACHE.get(clave)
    if guardado is not None and guardado[0] == huella:
        return guardado[1]
    detalle = store.leer_detalle(ident) if huella == "traido" else None
    valor = {"tramos": mejores_tramos(detalle), "minutos": _minutos(detalle)} if detalle is not None else {}
    _CACHE[clave] = (huella, valor)
    return valor


def garmin(store: DataStore | None) -> dict[str, Any] | None:
    """The last prediction of Garmin that the sync saved (`race_predictions`), or None."""
    if store is None:
        return None
    with store._connect() as conn:  # read only: `storage` has no reader for this table
        fila = conn.execute("SELECT payload FROM race_predictions ORDER BY prediction_date DESC LIMIT 1").fetchone()
    return json.loads(fila[0]) if fila else None


def _mejor_marca(store: DataStore, corridas: list[dict], metros: float) -> dict[str, Any] | None:
    mejor: dict[str, Any] | None = None
    for a in corridas:
        figuras = _figuras(store, a)
        candidatas: list[tuple[float, float, bool]] = []
        if figuras:
            total = a.get("distance_meters") or 0.0
            candidatas = [(m, f["segundos"], m < total - 50) for m, f in figuras["tramos"].items()]
        elif (a.get("distance_meters") or 0) >= MINIMO_M and a.get("duration_seconds"):
            candidatas = [(float(a["distance_meters"]), float(a["duration_seconds"]), False)]
        for m, segundos, tramo in candidatas:
            prediccion_s = riegel(segundos, m, metros)
            if mejor is None or prediccion_s < mejor["prediccion_s"]:
                mejor = {"metros": m, "segundos": segundos, "tramo": tramo, "prediccion_s": prediccion_s,
                         "actividad_id": a["activity_id"], "fecha": a["activity_date"], "nombre": a.get("name")}
    return mejor


def _nombre_marca(metros: float) -> str:
    return NOMBRE_MARCA.get(metros) or f"{_km(metros)} km"


def _metodo_riegel(marca: dict[str, Any], metros: float) -> dict[str, Any]:
    nombre = _nombre_marca(marca["metros"])
    tu_mejor = f"tu mejor {nombre}" if marca["metros"] in NOMBRE_MARCA else f"tus {nombre}"
    donde = (f"un tramo de «{marca['nombre'] or 'una sesión'}»" if marca["tramo"]
             else f"«{marca['nombre'] or 'una carrera'}»")
    factor = (metros / marca["metros"]) ** EXPONENTE
    return {"id": "riegel", "nombre": "Riegel", "etiqueta": f"desde {tu_mejor} (fórmula de Riegel)",
            "segundos": round(marca["prediccion_s"]),
            "explica": {
                "titulo": f"Desde {tu_mejor} · fórmula de Riegel",
                "texto": (f"Tu mejor marca de 5 km o más de las últimas 12 semanas: {_hms(marca['segundos'])} en "
                          f"{_km(marca['metros'])} km, {donde} del {_fecha(marca['fecha'])}."),
                "formula": (f"t × ({_km(metros)} ÷ {_km(marca['metros'])})^1,06 = {_hms(marca['segundos'])} × "
                            f"{_coma(factor, 3)} = {texto_tiempo(marca['prediccion_s'])}"),
                "sesion": {"actividad_id": marca["actividad_id"], "fecha": marca["fecha"], "nombre": marca["nombre"]}}}


def _metodo_garmin(g: dict[str, Any], segundos: float) -> dict[str, Any]:
    fecha = g.get("prediction_date")
    del_dia = f" del {_fecha(fecha)}" if fecha else ""
    return {"id": "garmin", "nombre": "Garmin", "etiqueta": "el predictor de Garmin", "segundos": round(segundos),
            "explica": {"titulo": "El predictor de Garmin",
                        "texto": (f"La predicción de tu reloj{del_dia}, con tu VO2max y tu historial de semanas. "
                                  "Muchos corredores la encuentran optimista."),
                        "formula": None, "sesion": None}}


def _metodo_km(riegel_s: float, km: dict[str, Any], distancia: str, metros: float) -> dict[str, Any]:
    f = forma(km["semana_exacta"], km["pide"], km["largas"], km["largas_pide"])
    segundos = corregir(riegel_s, f, distancia)
    mas = round((segundos - riegel_s) / 60)
    que = "media «estirada»" if distancia == "maraton" else "marca «estirada»"
    efecto = (f"el modelo te pone {mas} minutos más lento que tu {que}" if mas >= 1
              else f"el modelo te deja en tu {que}")
    parte = "un tercio" if distancia == "maraton" else "un sexto"
    return {"id": "km", "nombre": "Km semanales", "etiqueta": "corregido por tus km semanales",
            "segundos": round(segundos),
            "explica": {"titulo": "Corregido por tus km semanales y tus tiradas largas",
                        "texto": (f"Con {km['semana']} km/semana (pide {km['pide']}) y {km['largas']} de "
                                  f"{km['largas_pide']} tiradas de {km['larga_km']} km o más, {efecto}. {RUNALYZE}"),
                        "formula": (f"forma = 2/3 × {km['semana']}/{km['pide']} + 1/3 × {km['largas']}/"
                                    f"{km['largas_pide']} = {round(f * 100)} % · tiempo = Riegel × (1 + {parte} × "
                                    f"(1 − forma)) = {texto_tiempo(riegel_s)} → {texto_tiempo(segundos)}"),
                        "sesion": None}}


def _km_de(corridas_6m: list[dict], hoy: date, distancia: str) -> dict[str, Any]:
    metros = sum(a.get("distance_meters") or 0.0 for a in corridas_6m)
    semana = metros / 1000 / (DIAS_KM / 7)
    req = REQUISITOS.get(distancia)
    salida: dict[str, Any] = {"semana": round(semana), "semana_exacta": semana, "pide": None, "largas": None,
                              "largas_pide": None, "larga_km": None, "texto_semana": f"{round(semana)} km",
                              "texto_largas": None,
                              "nota": ("En 5 km, 10 km y la Behobia la fórmula no se corrige por km: aquí solo "
                                       "tus km por semana.")}
    if req is None:
        return salida
    desde = hoy - timedelta(days=DIAS_LARGAS - 1)
    largas = sum(1 for a in corridas_6m if date.fromisoformat(a["activity_date"]) >= desde
                 and (a.get("distance_meters") or 0.0) >= req["larga_km"] * 1000)
    salida.update({"pide": req["km"], "largas": largas, "largas_pide": req["largas"], "larga_km": req["larga_km"],
                   "texto_semana": f"{round(semana)} de {req['km']}",
                   "texto_largas": f"{largas} de {req['largas']}", "nota": None})
    return salida


def _pulso(store: DataStore | None, historial: HistorialFC | None, corridas_6m: list[dict], hoy: date,
           ritmo_s_km: int | None) -> dict[str, Any]:
    salida: dict[str, Any] = {"ritmo_s_km": ritmo_s_km, "ritmo": _ritmo(ritmo_s_km) if ritmo_s_km else None,
                              "pulso": None, "zona": None, "deriva_pct": None, "texto": None, "sesiones": []}
    if store is None or ritmo_s_km is None:
        return salida
    desde = hoy - timedelta(days=DIAS_LARGAS - 1)
    todos: list[dict[str, Any]] = []
    for a in sorted(corridas_6m, key=lambda a: (a["activity_date"], a["activity_id"]), reverse=True):
        if date.fromisoformat(a["activity_date"]) < desde or (a.get("duration_seconds") or 0) < SESION_LARGA_S:
            continue
        figuras = _figuras(store, a)
        if not figuras:
            continue
        elegidos = _a_ritmo(figuras["minutos"], ritmo_s_km)
        r = _pulso_de(elegidos)
        if r is None:
            continue
        todos.extend(elegidos)
        salida["sesiones"].append({"actividad_id": a["activity_id"], "fecha": a["activity_date"],
                                   "nombre": a.get("name"), "km": round((a.get("distance_meters") or 0) / 1000, 1),
                                   "minutos": r["minutos"], "pulso": r["pulso"], "deriva_pct": r["deriva_pct"]})
    ritmo = _ritmo(ritmo_s_km)
    if not salida["sesiones"]:
        salida["texto"] = (f"En tus sesiones largas de las últimas 8 semanas no corriste a {ritmo} (± 5 s) "
                           "el tiempo suficiente para saber a qué pulso.")
        return salida
    total = sum(m["segundos"] for m in todos)
    pulso = sum(m["pulso"] * m["segundos"] for m in todos) / total
    vigente = historial.vigente(hoy) if historial is not None else None
    zona = _zona(pulso, zonas_sesion(vigente, "running")[0])
    derivas = [(s["deriva_pct"], s["minutos"]) for s in salida["sesiones"] if s["deriva_pct"] is not None]
    deriva = (round(sum(d * m for d, m in derivas) / sum(m for _, m in derivas), 1) if derivas else None)
    salida.update({"pulso": round(pulso), "zona": zona, "deriva_pct": deriva})
    con_zona = f" (Z{zona})" if zona else ""
    con_deriva = f" y derivó un {_coma(deriva)} %" if deriva is not None else ""
    salida["texto"] = (f"En tus sesiones largas recientes, a {ritmo} tu pulso fue {round(pulso)} ppm de media"
                       f"{con_zona}{con_deriva}.")
    return salida


def prediccion(store: DataStore | None, historial: HistorialFC | None, hoy: date,
               distancia: str = DISTANCIA_POR_DEFECTO) -> dict[str, Any]:
    """R1-R4: `{distancia, nombre, metros, hoy, horquilla, metodos, sin_marca, aviso, nota, km, pulso}`; ValueError with a
    distance that is not one."""
    comprobar(distancia)
    nombre, metros = DISTANCIAS[distancia]
    corridas_6m: list[dict] = []
    if store is not None:
        corridas_6m = [a for a in store.activities_between(hoy - timedelta(days=DIAS_KM - 1), hoy)
                       if a.get("activity_type") not in escritorio.PISCINA and deporte_semana(a) == "correr"]
    desde_marca = hoy - timedelta(days=DIAS_MARCA - 1)
    recientes = [a for a in corridas_6m if date.fromisoformat(a["activity_date"]) >= desde_marca]
    marca = _mejor_marca(store, recientes, metros) if store is not None else None
    km = _km_de(corridas_6m, hoy, distancia)

    metodos: list[dict[str, Any]] = []
    if marca is not None:
        metodos.append(_metodo_riegel(marca, metros))
    g = garmin(store) if distancia in GARMIN else None
    if g is not None and g.get(GARMIN[distancia]):
        metodos.append(_metodo_garmin(g, float(g[GARMIN[distancia]])))
    if marca is not None and distancia in REQUISITOS:
        metodos.append(_metodo_km(marca["prediccion_s"], km, distancia, metros))
    metodos.sort(key=lambda m: m["segundos"])
    for m in metodos:
        m["texto"] = texto_tiempo(m["segundos"])
        m["ritmo"] = _ritmo(m["segundos"] / (metros / 1000))

    sin_marca = None
    if marca is None:
        if distancia == "behobia":
            sin_marca = ("No hay de qué partir: ninguna marca de 5 km o más en las últimas 12 semanas, y Garmin no "
                         "predice la Behobia.")
        elif metodos:
            sin_marca = "Sin marca de 5 km o más en las últimas 12 semanas: solo el predictor de Garmin."
        else:
            sin_marca = ("No hay de qué partir: ninguna marca de 5 km o más en las últimas 12 semanas ni "
                         "predicción de Garmin.")
    rango = horquilla([m["segundos"] for m in metodos], metros)
    km.pop("semana_exacta")
    return {"distancia": distancia, "nombre": nombre, "metros": metros, "hoy": hoy.isoformat(), "horquilla": rango, "metodos": metodos,
            "sin_marca": sin_marca, "aviso": BEHOBIA if distancia == "behobia" else None,
            "nota": NOTA_MARATON if distancia == "maraton" else NOTA, "km": km,
            "pulso": _pulso(store, historial, corridas_6m, hoy, rango["ritmo_s_km"] if rango else None)}
