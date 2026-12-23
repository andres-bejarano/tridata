"""Unit 142 (REC-76 of `ver-fitness`, R-445..R-449, G-85, G-86): what TriData on the computer reads for «Tendencias».
Pure and read only: it receives the series second by second of each session of the period (`storage.leer_detalle`)
and only computes; the figures of each session are kept in memory while its detail and its zones are the same.

- `eficiencia` (R-446): one point per easy run — a session whose mean HR, without its first 10 minutes, is in Z1-Z2 of
  its day and that lasts 30 minutes or more —, its efficiency (metres per minute ÷ mean HR, without the first 10
  minutes), the mean of the 4 weeks up to each point and the change: the mean of the first 4 weeks with points against
  the mean of the last 4, in %.
- `ritmo_pulso_fijo` (R-447, G-86): the HR is half of the Z2 of Ajustes (Z2 from 125 to 145 → 135) ± 3 ppm. Each
  minute of a session after its first 10 counts when it is steady (its speed within ±15 % of the median of the
  session's minutes, as `analisis_pulso.deriva`) and its mean HR is in that band; each week (Monday to Sunday) adds
  the seconds and metres of its minutes and its pace is their mean. A week with less than 10 minutes has no point.
- `derivas` (R-448, G-85): one point per session with a measurable drift (`escritorio._deriva`, the one method of the
  124), in its colour, with the temperature of its day.
- `mejores_sostenidos` (R-449): the best mean pace (km/h on a ride) and the best mean HR held for 1′, 5′, 10′, 20′,
  60′ and 2 h, sliding a window over each series; a duration only counts in a session that lasts it.
- `tendencias`: the four for 3, 6 (default) or 12 months of Correr or Bici, the best ones also for the period compared
  (the one before, or the same dates a year ago).
"""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from statistics import median
from typing import Any

from . import escritorio
from .analisis_pulso import MARGEN_ESTABLE, PARADO, SIN_INICIO_S, VENTANA_S, Detalle, _media, _puntos, _zona
from .fitness import deporte_semana, zonas_sesion
from .movimiento import de_entreno
from .nutricion.ajustes import HistorialFC
from .storage import DataStore

MESES = {3: 91, 6: 182, 12: 365}  # months → days, as the periods of `escritorio`
MESES_POR_DEFECTO = 6
DEPORTES = ("correr", "bici")
DEPORTE_POR_DEFECTO = "correr"
COMPARAR = {"anio": "Hace un año", "anterior": "Periodo anterior"}
COMPARAR_POR_DEFECTO = "anio"
TIPO = {"correr": "running", "bici": "cycling"}  # the type whose zones a sport uses
DURACIONES = (60, 300, 600, 1200, 3600, 7200)  # 1′, 5′, 10′, 20′, 60′, 2 h
MARGEN_PPM = 3  # G-86: half of the Z2 ± 3 ppm
MINIMO_SEMANA_S = 10 * 60  # G-86: a week with less than 10 minutes has no point
RODAJE_MINIMO_S = 30 * 60  # R-446: an easy run of 30 minutes or more
MEDIA_DIAS = 28  # R-446: the mean of 4 weeks
SIN_ZONAS = "Sin zonas no se sabe qué rodaje es suave: pon tus zonas en Ajustes."
SIN_ZONAS_FIJO = "Sin zonas no se sabe a qué pulso mirar: pon tus zonas en Ajustes."
SIN_SESIONES = "Sin sesiones para esto en el periodo."

_CACHE: dict[tuple[str, str], tuple[Any, dict[str, Any]]] = {}


def olvidar() -> None:
    """Empties the figures kept in memory (the tests start clean)."""
    _CACHE.clear()


def _coma(valor: float) -> str:
    return f"{valor:g}".replace(".", ",")


def _mmss(segundos: float) -> str:
    s = round(segundos)
    return f"{s // 60}:{s % 60:02d}"


# -- G-86: the HR it looks at ----------------------------------------------------------------------------------------

def pulso_fijo(zonas: Sequence[Sequence[int]] | None) -> int | None:
    """Half of the Z2 (its «from» and «to»), rounded half up; None without zones."""
    if not zonas or len(zonas) < 2:
        return None
    desde, hasta = zonas[1][0], zonas[1][1]
    return int((desde + hasta) / 2 + 0.5)


# -- the minutes of a session ------------------------------------------------------------------------------------------

def _minutos(detalle: Detalle) -> list[dict[str, Any]]:
    """The minutes after the first 10: `{segundos, metros, velocidad, pulso, estable}` each, in order."""
    puntos = _puntos(detalle)
    if not puntos:
        return []
    inicio = puntos[0][0] + SIN_INICIO_S
    ventanas: dict[int, list] = {}
    for p in puntos:
        if p[0] >= inicio:
            ventanas.setdefault(int((p[0] - inicio) // VENTANA_S), []).append(p)
    minutos = []
    for k in sorted(ventanas):
        trozo = ventanas[k]
        v = _media([(w, v) for _, w, _, _, v in trozo])
        segundos = sum(w for _, w, *_ in trozo)
        minutos.append({"segundos": segundos, "metros": (v or 0.0) * segundos, "velocidad": v,
                        "pulso": _media([(w, p) for _, w, _, p, _ in trozo])})
    movidas = [m["velocidad"] for m in minutos if m["velocidad"] is not None and m["velocidad"] >= PARADO]
    centro = median(movidas) if movidas else None
    for m in minutos:
        v = m["velocidad"]
        m["estable"] = (centro is not None and v is not None and v >= PARADO
                        and abs(v - centro) <= MARGEN_ESTABLE * centro)
    return minutos


def minutos_a_pulso(detalle: Detalle, ppm: int) -> tuple[float, float]:
    """R3 (G-86): `(seconds, metres)` of the steady minutes after the first 10 whose mean HR is `ppm` ± 3."""
    segundos = metros = 0.0
    for m in _minutos(detalle):
        if m["estable"] and m["pulso"] is not None and abs(m["pulso"] - ppm) <= MARGEN_PPM:
            segundos += m["segundos"]
            metros += m["metros"]
    return segundos, metros


def ritmo_pulso_fijo(filas: Sequence[tuple[date, float, float]], desde: date, hasta: date,
                     deporte: str) -> dict[str, Any]:
    """R3 (R-447): `{semanas, primero, ultimo, texto}` of the `(day, seconds, metres)` of each session; one week per
    Monday from the one of `desde` to the one of `hasta`, each with its pace (s/km, or km/h on a ride) or None."""
    lunes = desde - timedelta(days=desde.weekday())
    semanas: list[dict[str, Any]] = []
    while lunes <= hasta:
        semanas.append({"desde": lunes.isoformat(), "segundos": 0.0, "metros": 0.0})
        lunes += timedelta(days=7)
    primer_lunes = desde - timedelta(days=desde.weekday())
    for dia, segundos, metros in filas:
        k = (dia - primer_lunes).days // 7
        if desde <= dia <= hasta and 0 <= k < len(semanas):
            semanas[k]["segundos"] += segundos
            semanas[k]["metros"] += metros
    salida = []
    for s in semanas:
        ritmo = kmh = None
        if s["segundos"] >= MINIMO_SEMANA_S and s["metros"] > 0:
            if deporte == "bici":
                kmh = round(s["metros"] / s["segundos"] * 3.6, 1)
            else:
                ritmo = round(s["segundos"] / (s["metros"] / 1000))
        salida.append({"desde": s["desde"], "ritmo_s_km": ritmo, "velocidad_kmh": kmh,
                       "minutos": int(s["segundos"] // 60)})
    clave = "velocidad_kmh" if deporte == "bici" else "ritmo_s_km"
    con: list[float] = [s[clave] for s in salida if s[clave] is not None]
    if not con:
        return {"semanas": salida, "primero": None, "ultimo": None, "texto": None}
    primero, ultimo = con[0], con[-1]
    texto = (f"{_coma(primero)} → {_coma(ultimo)} km/h" if deporte == "bici"
             else f"{_mmss(primero)} → {_mmss(ultimo)} /km")
    return {"semanas": salida, "primero": primero, "ultimo": ultimo, "texto": texto}


# -- R2 (R-446): efficiency ------------------------------------------------------------------------------------------

def eficiencia_sesion(detalle: Detalle, zonas: Sequence[Sequence[int]] | None) -> float | None:
    """Metres per minute ÷ mean HR without the first 10 minutes, of an easy run (mean HR in Z1-Z2, 30′ or more)."""
    if not zonas:
        return None
    puntos = _puntos(detalle)
    if not puntos or puntos[-1][0] + puntos[-1][1] - puntos[0][0] < RODAJE_MINIMO_S:
        return None
    inicio = puntos[0][0] + SIN_INICIO_S
    trozo = [p for p in puntos if p[0] >= inicio]
    segundos = sum(w for _, w, *_ in trozo)
    pulso = _media([(w, p) for _, w, _, p, _ in trozo])
    if not segundos or pulso is None or (_zona(pulso, zonas) or 1) > 2:
        return None
    distancias = [p[2] for p in trozo if p[2] is not None]
    if len(distancias) >= 2:
        ultimo = trozo[-1]
        final = ultimo[2] + (ultimo[4] or 0) * ultimo[1] if ultimo[2] is not None else distancias[-1]
        metros = final - distancias[0]
    else:
        metros = sum((v or 0.0) * w for _, w, _, _, v in trozo)
    if metros <= 0:
        return None
    return metros / (segundos / 60) / pulso


def eficiencia(filas: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """R2: `{puntos, media, cambio_pct, texto}` of the `{actividad_id, fecha, valor}` of each easy run."""
    puntos = sorted(filas, key=lambda f: (f["fecha"], f["actividad_id"]))
    dias = [date.fromisoformat(p["fecha"]) for p in puntos]
    media = []
    for i, dia in enumerate(dias):
        valores = [puntos[j]["valor"] for j in range(i + 1) if (dia - dias[j]).days < MEDIA_DIAS]
        media.append({"fecha": puntos[i]["fecha"], "valor": sum(valores) / len(valores)})
    cambio = texto = None
    if puntos:
        primeros = [p["valor"] for p, d in zip(puntos, dias, strict=True) if (d - dias[0]).days < MEDIA_DIAS]
        ultimos = [p["valor"] for p, d in zip(puntos, dias, strict=True) if (dias[-1] - d).days < MEDIA_DIAS]
        if (dias[-1] - dias[0]).days >= MEDIA_DIAS:
            antes, ahora = sum(primeros) / len(primeros), sum(ultimos) / len(ultimos)
            cambio = round((ahora - antes) / antes * 100, 1)
            texto = f"{'+' if cambio >= 0 else '−'}{_coma(abs(cambio))} %"
    return {"puntos": [{**p, "valor": round(p["valor"], 4)} for p in puntos],
            "media": [{**m, "valor": round(m["valor"], 4)} for m in media], "cambio_pct": cambio, "texto": texto}


# -- R5 (R-449): the best sustained ----------------------------------------------------------------------------------

def mejores_sesion(detalle: Detalle) -> dict[str, list[float | None]]:
    """`{velocidad, pulso}`: for each of `DURACIONES`, the best mean speed (m/s) and HR held that long, None when the
    session does not last it."""
    puntos = _puntos(detalle)
    n = len(puntos)
    if not n:
        return {"velocidad": [None] * len(DURACIONES), "pulso": [None] * len(DURACIONES)}
    tiempos = [p[0] for p in puntos] + [puntos[-1][0] + puntos[-1][1]]
    hay_distancia = any(p[2] is not None for p in puntos)
    distancia = [0.0] * (n + 1)
    latidos = [0.0] * (n + 1)
    con_pulso = [0.0] * (n + 1)
    ultima = None
    for i, (_, w, d, p, v) in enumerate(puntos):
        if hay_distancia:
            if d is not None:
                ultima = d
            distancia[i] = ultima if ultima is not None else 0.0
        else:
            distancia[i + 1] = distancia[i] + (v or 0.0) * w
        latidos[i + 1] = latidos[i] + (p * w if p is not None else 0.0)
        con_pulso[i + 1] = con_pulso[i] + (w if p is not None else 0.0)
    if hay_distancia:
        distancia[n] = distancia[n - 1] + (puntos[-1][4] or 0.0) * puntos[-1][1]
    velocidades: list[float | None] = []
    pulsos: list[float | None] = []
    for duracion in DURACIONES:
        mejor_v = mejor_p = None
        i = 0
        for j in range(1, n + 1):
            if tiempos[j] - tiempos[0] < duracion:
                continue
            while tiempos[j] - tiempos[i + 1] >= duracion:
                i += 1
            largo = tiempos[j] - tiempos[i]
            v = (distancia[j] - distancia[i]) / largo
            if v >= PARADO and (mejor_v is None or v > mejor_v):
                mejor_v = v
            cubierto = con_pulso[j] - con_pulso[i]
            if cubierto >= largo / 2:
                p = (latidos[j] - latidos[i]) / cubierto
                if mejor_p is None or p > mejor_p:
                    mejor_p = p
        velocidades.append(mejor_v)
        pulsos.append(mejor_p)
    return {"velocidad": velocidades, "pulso": pulsos}


def mejores_sostenidos(sesiones: Sequence[dict[str, list[float | None]]], deporte: str) -> dict[str, list[Any]]:
    """R5: `{ritmo, pulso}` of a period: for each duration the best of its sessions — the pace in s/km (km/h on a
    ride) and the HR in ppm."""
    ritmo: list[Any] = []
    pulso: list[Any] = []
    for k in range(len(DURACIONES)):
        vs = [x for s in sesiones if (x := s["velocidad"][k]) is not None]
        ps = [x for s in sesiones if (x := s["pulso"][k]) is not None]
        v = max(vs) if vs else None
        p = max(ps) if ps else None
        if v is None:
            ritmo.append(None)
        else:
            ritmo.append(round(v * 3.6, 1) if deporte == "bici" else round(1000 / v))
        pulso.append(round(p) if p is not None else None)
    return {"ritmo": ritmo, "pulso": pulso}


# -- everything from the store -----------------------------------------------------------------------------------------

def comprobar(meses: int, deporte: str, comparar: str) -> None:
    if meses not in MESES:
        raise ValueError("El periodo es de 3, 6 o 12 meses.")
    if deporte not in DEPORTES:
        raise ValueError("El deporte es correr o bici.")
    if comparar not in COMPARAR:
        raise ValueError("Se compara con «anio» (hace un año) o con «anterior» (el periodo anterior).")


def _sesion(store: DataStore, historial: HistorialFC | None, a: dict, ppm: int | None) -> dict[str, Any] | None:
    """The figures of one session — `{eficiencia, fijo: (seconds, metres), mejores}` —, kept while its detail, its
    zones and the HR at which it looks are the same; None without its series."""
    ident = a["activity_id"]
    zonas = escritorio._zonas_de(historial, a)
    huella = (store.estado_detalle(ident), zonas, ppm)
    clave = (str(store.db_path), ident)
    guardado = _CACHE.get(clave)
    if guardado is not None and guardado[0] == huella:
        return guardado[1] or None
    detalle = store.leer_detalle(ident) if huella[0] == "traido" else None
    valor: dict[str, Any] = {}
    if detalle is not None:
        valor = {"eficiencia": eficiencia_sesion(detalle, zonas),
                 "fijo": minutos_a_pulso(detalle, ppm) if ppm is not None else (0.0, 0.0),
                 "mejores": mejores_sesion(detalle)}
    _CACHE[clave] = (huella, valor)
    return valor or None


def _del_deporte(store: DataStore | None, desde: date, hasta: date, deporte: str) -> list[dict]:
    if store is None:
        return []
    return de_entreno(store, [a for a in store.activities_between(desde, hasta)  # unit 164 (R-469): no commutes
                              if a.get("activity_type") not in escritorio.PISCINA and deporte_semana(a) == deporte])


def _comparado(desde: date, hasta: date, dias: int, comparar: str) -> tuple[date, date]:
    if comparar == "anterior":
        return desde - timedelta(days=dias), desde - timedelta(days=1)
    return desde - timedelta(days=365), hasta - timedelta(days=365)


def tendencias(store: DataStore | None, historial: HistorialFC | None, hoy: date, meses: int = MESES_POR_DEFECTO,
               deporte: str = DEPORTE_POR_DEFECTO, comparar: str = COMPARAR_POR_DEFECTO) -> dict[str, Any]:
    """R1-R6: `{meses, deporte, comparar, desde, hasta, comparado, eficiencia, pulso_fijo, derivas, mejores}`;
    ValueError with a period, sport or comparison that is not one."""
    comprobar(meses, deporte, comparar)
    dias = MESES[meses]
    desde, hasta = hoy - timedelta(days=dias - 1), hoy
    antes_desde, antes_hasta = _comparado(desde, hasta, dias, comparar)
    vigente = historial.vigente(hoy) if historial is not None else None
    ppm = pulso_fijo(zonas_sesion(vigente, TIPO[deporte])[0])

    ahora = _del_deporte(store, desde, hasta, deporte)
    antes = _del_deporte(store, antes_desde, antes_hasta, deporte)
    figuras = {a["activity_id"]: _sesion(store, historial, a, ppm) for a in ahora + antes} if store else {}

    filas_ef = [{"actividad_id": a["activity_id"], "fecha": a["activity_date"], "valor": f["eficiencia"]}
                for a in ahora if (f := figuras.get(a["activity_id"])) and f["eficiencia"] is not None]
    ef = eficiencia(filas_ef)
    hay_zonas = bool(vigente is not None and vigente.zonas)
    ef["aviso"] = None if filas_ef else (SIN_SESIONES if hay_zonas or not ahora else SIN_ZONAS)

    if ppm is None:
        fijo: dict[str, Any] = {"semanas": [], "primero": None, "ultimo": None, "texto": None,
                                "aviso": SIN_ZONAS_FIJO}
    else:
        filas_fijo = [(date.fromisoformat(a["activity_date"]), f["fijo"][0], f["fijo"][1])
                      for a in ahora if (f := figuras.get(a["activity_id"]))]
        fijo = ritmo_pulso_fijo(filas_fijo, desde, hasta, deporte)
        fijo["aviso"] = None if fijo["primero"] is not None else SIN_SESIONES
    fijo["ppm"] = ppm

    puntos_deriva = []
    for a in sorted(ahora, key=lambda a: (a["activity_date"], a.get("start_time_local") or "", a["activity_id"])):
        d = escritorio._deriva(store, historial, a) if store is not None else None
        if d is not None and store is not None:
            puntos_deriva.append({"actividad_id": a["activity_id"], "fecha": a["activity_date"], "pct": d["pct"],
                                  "color": d["color"], "lectura": d["lectura"],
                                  "temperatura": escritorio._temperatura(store, a["activity_id"])})
    derivas = {"puntos": puntos_deriva, "aviso": None if puntos_deriva else SIN_SESIONES}

    def mejores_de(lista: list[dict]) -> dict[str, list[Any]]:
        return mejores_sostenidos([f["mejores"] for a in lista if (f := figuras.get(a["activity_id"]))], deporte)

    m_ahora, m_antes = mejores_de(ahora), mejores_de(antes)
    mejores = {"duraciones": list(DURACIONES), "unidad": "km/h" if deporte == "bici" else "/km",
               "ritmo": {"ahora": m_ahora["ritmo"], "antes": m_antes["ritmo"]},
               "pulso": {"ahora": m_ahora["pulso"], "antes": m_antes["pulso"]},
               "aviso": None if any(x is not None for x in m_ahora["ritmo"] + m_ahora["pulso"]) else SIN_SESIONES}

    return {"meses": meses, "deporte": deporte, "comparar": comparar, "desde": desde.isoformat(),
            "hasta": hasta.isoformat(),
            "comparado": {"desde": antes_desde.isoformat(), "hasta": antes_hasta.isoformat(),
                          "nombre": COMPARAR[comparar]},
            "eficiencia": ef, "pulso_fijo": fijo, "derivas": derivas, "mejores": mejores}
