"""Unit 124 (REC-64 of `ver-fitness`, R-387..R-390): the analysis of the HR of one activity. Pure: it receives the
series second by second (`storage.leer_detalle`), the zones of its sport that day, its laps and the blocks of the plan's
session paired with it (`fitness.detalle_actividad` finds them) and only computes.

- `serie`: the curve to draw and read with the finger — at most `MAX_PUNTOS` points, each the mean of its bucket, with
  its second (`t`), km, HR, pace (s/km; a ride in km/h, a swim in s/100 m) and zone. Without distance (treadmill,
  strength) the km are None and there is only a time axis.
- `leer_bloques`: the blocks of a session as they are written («15' Z2», «2×5' a 4:05 (2' rec)», «20' suave a 135-145
  ppm», «1h a 30 km/h»), read with the reader of the watch (`plan.reloj._bloque`) once the zone, the HR range and the
  speed are taken out. Each block (each repetition and each recovery) is a step with its target: a zone is the HR range
  of that zone, a pace that pace ±5 %, and warming up, cooling down or recovering without a target is Z1–Z2. A block
  that cannot be read leaves the whole session without boxes (nothing half done).
- The steps go one after another on the timer (a distance, when the distance gets there); when the watch lapped each
  step (as many laps as steps), the laps say where each one starts. Each step says what was done (time, pace, mean HR)
  and the % of its seconds inside what it asked; the fidelity is that % over every step with a target.
- `deriva` (R-390): Friel's decoupling in the longest steady stretch of 20 min or more without the first 10 min — the
  speed by heartbeat of its first half against its second, (EF1 − EF2) / EF1. Steady: each minute's speed within ±15 %
  of the median of the session (a single minute out does not cut it). ≤ 5 % «bien», 5–10 % «algo alta», > 10 % «alta».
"""
from __future__ import annotations

import re
from bisect import bisect_left
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import inf
from statistics import median
from typing import Any

MAX_PUNTOS = 1200  # the curve is reduced only to draw it; every second counts for the blocks and the drift
SIN_INICIO_S = 10 * 60  # R-390: the first 10 minutes are left out
TRAMO_MINIMO_S = 20 * 60  # R-390: a steady stretch of 20 minutes or more
VENTANA_S = 60
MARGEN_ESTABLE = 0.15  # a minute is steady within ±15 % of the median speed (opinion: TrainingPeaks fixes none)
MARGEN_RITMO = 0.05  # a pace asked: that pace ±5 %
DENTRO_BLOQUE = 80  # a block is «dentro» with 80 % or more of its seconds inside what it asked
PARADO = 0.3  # m/s: under this, stopped (no pace)
LECTURAS = ((5.0, "bien", "bien: menos del 5 %"), (10.0, "algo alta", "algo alta: entre el 5 y el 10 %"),
            (inf, "alta", "alta: más del 10 %"))

Zonas = Sequence[Sequence[int]]
Detalle = Mapping[str, Sequence[float | None]]


def _zona(pulso: float | None, zonas: Zonas | None) -> int | None:
    """As `fitness.zona`: the highest zone whose «from» it reaches; under zone 1, zone 1 (it has HR)."""
    if pulso is None or not zonas:
        return None
    return max([n for n, z in enumerate(zonas, start=1) if pulso >= z[0]] or [1])


def _mmss(segundos: float) -> str:
    s = round(segundos)
    return f"{s // 60}:{s % 60:02d}"


def _duracion(segundos: float) -> str:
    """«15′», «1′30″»."""
    m, s = divmod(round(segundos), 60)
    return f"{m}′{s:02d}″" if s else f"{m}′"


def _coma(valor: float) -> str:
    return f"{valor:g}".replace(".", ",")


# -- the series to draw (R-387, R-388) -------------------------------------------------------------------------------

def _puntos(detalle: Detalle) -> list[tuple[float, float, float | None, float | None, float | None]]:
    """[(t, seconds it lasts, distance m, HR, speed m/s)] of the points with a time, in order; a point lasts until
    the next one (the last, one second); a repeated second lasts 0."""
    t = detalle.get("t") or []
    n = len(t)
    columnas = [list(detalle.get(k) or [None] * n) for k in ("distancia", "pulso", "velocidad")]
    crudos = [(ti, d, p or None, v) for ti, d, p, v in zip(t, *columnas, strict=True) if ti is not None]
    puntos = []
    for i, (ti, d, p, v) in enumerate(crudos):
        paso = crudos[i + 1][0] - ti if i + 1 < len(crudos) else 1.0
        puntos.append((float(ti), max(0.0, float(paso)), d, p, v))
    return puntos


def _ritmo(v: float | None, deporte: str) -> float | None:
    if v is None or deporte == "fuerza" or v < PARADO:
        return None
    if deporte == "bici":
        return round(v * 3.6, 1)
    return round((100 if deporte == "nadar" else 1000) / v)


def unidad_ritmo(deporte: str) -> str | None:
    return None if deporte == "fuerza" else {"bici": "km/h", "nadar": "/100 m"}.get(deporte, "/km")


def _texto_ritmo(v: float, deporte: str) -> str:
    if deporte == "bici":
        return f"{_coma(round(v * 3.6, 1))} km/h"
    if deporte == "nadar":
        return f"{_mmss(100 / v)} /100 m"
    return f"{_mmss(1000 / v)} /km"


def _media(valores: list[tuple[float, float | None]]) -> float | None:
    con = [(w, x) for w, x in valores if x is not None]
    total = sum(w for w, _ in con)
    if total:
        return sum(w * x for w, x in con) / total
    return sum(x for _, x in con) / len(con) if con else None  # repeated seconds only: a plain mean


def serie(detalle: Detalle, zonas: Zonas | None, deporte: str) -> dict[str, list[Any]]:
    """`{t, km, pulso, ritmo, zona}`: at most `MAX_PUNTOS` points, each the mean of a bucket of consecutive ones."""
    puntos = _puntos(detalle)
    cubo = max(1, -(-len(puntos) // MAX_PUNTOS))
    salida: dict[str, list[Any]] = {"t": [], "km": [], "pulso": [], "ritmo": [], "zona": []}
    for i in range(0, len(puntos), cubo):
        trozo = puntos[i:i + cubo]
        con_d = [d for _, _, d, _, _ in trozo if d is not None]
        pulso = _media([(1.0, p) for _, _, _, p, _ in trozo])
        velocidad = _media([(1.0, v) for _, _, _, _, v in trozo])
        salida["t"].append(round(sum(ti for ti, *_ in trozo) / len(trozo), 1))
        salida["km"].append(round(sum(con_d) / len(con_d) / 1000, 3) if con_d and deporte != "fuerza" else None)
        salida["pulso"].append(round(pulso, 1) if pulso is not None else None)
        salida["ritmo"].append(_ritmo(velocidad, deporte))
        salida["zona"].append(_zona(pulso, zonas))
    return salida


# -- the blocks of the plan (R-389) ----------------------------------------------------------------------------------

@dataclass(frozen=True)
class Paso:
    nombre: str  # «Calentar 15′», «Serie 1 · 5′», «Recuperar 2′», «Soltar 15′», «Bloque 60′»
    fin: str  # "time" (seconds) | "distance" (metres)
    valor: float
    pedido: str  # «Z2 · 121–140», «Z1–Z2 · 55–140», «135–145 ppm», «a 4:05 /km», «a 30 km/h», «sin objetivo»
    etiqueta: str | None  # what the box says: «Z2», «4:05», «30 km/h»
    pulso: tuple[float, float] | None  # the HR range to be inside (the zone 1 open below, the 5 above)
    caja: tuple[int, int] | None  # the HR range drawn (None: a pace, a box of the whole height)
    ritmo: tuple[float, float] | None  # the pace to be inside, s/km (fastest, slowest)


_FC_ENTRE = re.compile(r"\([^()]*\b(?:fc|pulso|ppm|lpm)\b[^()]*\)")
_PULSO_RANGO = re.compile(r"(?:\ba\s+)?\b(\d{2,3})\s*-\s*(\d{2,3})\s*(?:ppm|lpm)\b")
_PULSO_TOPE = re.compile(r"\b(?:fc|pulso)\s*[<>]=?\s*\d{2,3}\s*(?:ppm|lpm)?")
_ZONA = re.compile(r"(?:\ben\s+)?\b(?:zona\s*|z)([1-5])(?:\s*-\s*(?:zona\s*|z)?([1-5]))?\b")
_KMH = re.compile(r"\ba\s*(\d+(?:[.,]\d+)?)\s*km/h")
_TIPO = {"warmup": "Calentar", "cooldown": "Soltar", "recovery": "Recuperar", "interval": "Bloque"}


class _Objetivo:
    """What a block asks, before it is a step: a zone, an HR range, a pace or a speed (or nothing)."""

    def __init__(self, zonas_pedidas: tuple[int, int] | None = None, pulso: tuple[int, int] | None = None,
                 ritmo: tuple[int, int] | None = None, kmh: float | None = None) -> None:
        self.zonas_pedidas, self.pulso, self.ritmo, self.kmh = zonas_pedidas, pulso, ritmo, kmh

    def vacio(self) -> bool:
        return self.zonas_pedidas is None and self.pulso is None and self.ritmo is None and self.kmh is None


def _de_zonas(a: int, b: int, zonas: Zonas | None) -> tuple[str, str, tuple[float, float] | None,
                                                            tuple[int, int] | None]:
    nombre = f"Z{a}" if a == b else f"Z{a}–Z{b}"
    if not zonas:
        return f"{nombre} (sin zonas confirmadas)", nombre, None, None
    bajo, alto = int(zonas[a - 1][0]), int(zonas[b - 1][1])
    return f"{nombre} · {bajo}–{alto}", nombre, (0.0 if a == 1 else bajo, inf if b == 5 else alto), (bajo, alto)


def _paso(nombre: str, tipo: str, fin: str, valor: float, objetivo: _Objetivo, zonas: Zonas | None) -> Paso:
    if objetivo.vacio() and tipo in ("warmup", "cooldown", "recovery"):
        objetivo = _Objetivo(zonas_pedidas=(1, 2))  # warming up, cooling down or recovering: Z1–Z2
    if objetivo.pulso is not None:
        bajo, alto = objetivo.pulso
        return Paso(nombre, fin, valor, f"{bajo}–{alto} ppm", f"{bajo}–{alto}", (bajo, alto), (bajo, alto), None)
    if objetivo.zonas_pedidas is not None:
        pedido, etiqueta, rango, caja = _de_zonas(*objetivo.zonas_pedidas, zonas)
        return Paso(nombre, fin, valor, pedido, etiqueta, rango, caja, None)
    if objetivo.ritmo is not None:
        rapido, lento = objetivo.ritmo
        if lento - rapido == 2 * _margen_reloj():  # «a 4:05»: the reader gives ±5", it is that pace
            medio = (rapido + lento) / 2
            texto, rango = _mmss(medio), (medio * (1 - MARGEN_RITMO), medio * (1 + MARGEN_RITMO))
        else:  # «a 4:00-4:15»: that range, ±5 %
            texto, rango = f"{_mmss(rapido)}–{_mmss(lento)}", (rapido * (1 - MARGEN_RITMO), lento * (1 + MARGEN_RITMO))
        return Paso(nombre, fin, valor, f"a {texto} /km", texto, None, None, rango)
    if objetivo.kmh is not None:
        medio = 3600 / objetivo.kmh
        texto = f"{_coma(objetivo.kmh)} km/h"
        return Paso(nombre, fin, valor, f"a {texto}", texto, None, None,
                    (medio * (1 - MARGEN_RITMO), medio * (1 + MARGEN_RITMO)))
    return Paso(nombre, fin, valor, "sin objetivo", None, None, None, None)


def _margen_reloj() -> int:
    from .plan.reloj import MARGEN_S_KM

    return MARGEN_S_KM


def _cuanto(cuanto: Any) -> str:
    return _duracion(cuanto.valor) if cuanto.fin == "time" else str(cuanto.texto())


def _limpiar(texto: str) -> tuple[str, _Objetivo]:
    """The block without what the watch's reader does not know — the HR range, a note of the HR, the zone and the
    speed — and that target apart. «soltar» is cooling down."""
    from .plan.reloj import _normal

    s = _FC_ENTRE.sub(" ", _normal(texto))
    objetivo = _Objetivo()
    if m := _PULSO_RANGO.search(s):
        objetivo.pulso = tuple(sorted((int(m[1]), int(m[2]))))  # type: ignore[assignment]
        s = s[:m.start()] + " " + s[m.end():]
    s = _PULSO_TOPE.sub(" ", s)
    if m := _ZONA.search(s):
        a, b = int(m[1]), int(m[2] or m[1])
        objetivo.zonas_pedidas = (min(a, b), max(a, b))
        s = s[:m.start()] + " " + s[m.end():]
    if m := _KMH.search(s):
        objetivo.kmh = float(m[1].replace(",", "."))
        s = s[:m.start()] + " " + s[m.end():]
    s = re.sub(r"\bsoltar\b", "enfriar", s)
    return " ".join(s.split()), objetivo


def _leer(textos: Sequence[Any], zonas: Zonas | None) -> tuple[list[Paso] | None, str | None]:
    """(steps, None), or (None, why) when a block cannot be read; (None, None) without blocks."""
    from .plan.reloj import NoTraducible, _bloque

    textos = [str(t) for t in textos if str(t).strip()]
    if not textos:
        return None, None
    leidos = []
    for texto in textos:
        limpio, objetivo = _limpiar(texto)
        try:
            leidos.append((_bloque(limpio), objetivo))
        except NoTraducible:
            return None, f"No sé leer el bloque «{texto}» de la sesión del plan: sin cajas ni fidelidad."
    pasos: list[Paso] = []
    for i, (b, objetivo) in enumerate(leidos):
        if b.veces is not None:
            if objetivo.vacio() and b.ritmo is not None:
                objetivo.ritmo = b.ritmo
            for k in range(1, b.veces + 1):
                pasos.append(_paso(f"Serie {k} · {_cuanto(b.cuanto)}", "interval", b.cuanto.fin, b.cuanto.valor,
                                   objetivo, zonas))
                if k < b.veces and b.recuperacion is not None:
                    pasos.append(_paso(f"Recuperar {_cuanto(b.recuperacion)}", "recovery", b.recuperacion.fin,
                                       b.recuperacion.valor, _Objetivo(ritmo=b.ritmo_rec), zonas))
            continue
        tipo = b.tipo or ("warmup" if len(leidos) > 1 and i == 0
                          else "cooldown" if len(leidos) > 1 and i == len(leidos) - 1 else "interval")
        if objetivo.vacio() and b.ritmo is not None:
            objetivo.ritmo = b.ritmo
        pasos.append(_paso(f"{_TIPO[tipo]} {_cuanto(b.cuanto)}", tipo, b.cuanto.fin, b.cuanto.valor, objetivo, zonas))
    return pasos, None


def leer_bloques(textos: Sequence[Any], zonas: Zonas | None) -> list[Paso] | None:
    """The steps of a session's blocks, or None if one of them cannot be read (or it has none)."""
    return _leer(textos, zonas)[0]


def _colocar(pasos: list[Paso], tramos: Sequence[tuple[float, float]],
             puntos: list[tuple[float, float, float | None, float | None, float | None]]) -> list[tuple[float, float]]:
    """Where each step starts and ends on the timer: the laps when there are as many as steps; else one after
    another (a distance until the distance gets there), cut at the end of the session."""
    if tramos and len(tramos) == len(pasos):
        return [(float(a), float(b)) for a, b in tramos]
    final = puntos[-1][0] + puntos[-1][1] if puntos else 0.0
    distancias = [(p[0], p[2]) for p in puntos if p[2] is not None]
    lugares, cursor = [], (puntos[0][0] if puntos else 0.0)
    for paso in pasos:
        if paso.fin == "time":
            fin = cursor + paso.valor
        else:
            desde = next((d for t, d in reversed(distancias) if t <= cursor), 0.0) if distancias else None
            meta = None if desde is None else desde + paso.valor
            fin = next((t for t, d in distancias if t > cursor and d >= meta), final) if meta is not None else cursor
        lugares.append((min(cursor, final), min(fin, final)))
        cursor = fin
    return lugares


def _dentro(paso: Paso, p: float | None, v: float | None) -> bool | None:
    """Whether one second was inside what the step asked; None: not measured (no HR, no speed, no target)."""
    if paso.pulso is not None:
        return None if p is None else paso.pulso[0] <= p <= paso.pulso[1]
    if paso.ritmo is not None:
        if v is None:
            return None
        return v >= PARADO and paso.ritmo[0] <= 1000 / v <= paso.ritmo[1]
    return None


def _bloques(pasos: list[Paso], lugares: list[tuple[float, float]], puntos: list, deporte: str) -> list[dict]:
    tiempos = [p[0] for p in puntos]
    salida = []
    for n, (paso, (inicio, fin)) in enumerate(zip(pasos, lugares, strict=True), start=1):
        trozo = puntos[bisect_left(tiempos, inicio):bisect_left(tiempos, fin)] if fin > inicio else []
        segundos = sum(w for _, w, *_ in trozo)
        medido = dentro = 0.0
        for _, w, _, p, v in trozo:
            esta = _dentro(paso, p, v)
            if esta is not None:
                medido += w
                dentro += w if esta else 0.0
        pulso = _media([(w, p) for _, w, _, p, _ in trozo])
        velocidad = _media([(w, v) for _, w, _, _, v in trozo])
        hecho = "no hecho" if not trozo else _duracion(segundos) + (
            f" a {_texto_ritmo(velocidad, deporte)}" if velocidad and velocidad >= PARADO and deporte != "fuerza"
            else "")
        pct = round(100 * dentro / medido) if medido else None
        salida.append({"n": n, "nombre": paso.nombre, "pedido": paso.pedido, "etiqueta": paso.etiqueta,
                       "inicio_s": round(inicio), "fin_s": round(fin),
                       "pulso": list(paso.caja) if paso.caja else None, "hecho": hecho,
                       "pulso_medio": round(pulso) if pulso is not None else None, "dentro_pct": pct,
                       "dentro": None if pct is None else pct >= DENTRO_BLOQUE,
                       "_medido": medido, "_dentro": dentro})
    return salida


# -- the drift of the HR (R-390) -------------------------------------------------------------------------------------

def deriva(detalle: Detalle, zonas: Zonas | None, deporte: str = "correr") -> dict[str, Any] | None:
    """`{pct, lectura, texto, zona, minutos}` of the longest steady stretch of 20 min or more after the first 10, or
    None (too short, not steady, without speed or HR, a swim or strength)."""
    if deporte in ("nadar", "fuerza"):
        return None
    puntos = _puntos(detalle)
    if not puntos:
        return None
    inicio = puntos[0][0] + SIN_INICIO_S
    resto = [p for p in puntos if p[0] >= inicio]
    ventanas: dict[int, list] = {}
    for p in resto:
        ventanas.setdefault(int((p[0] - inicio) // VENTANA_S), []).append(p)
    claves = sorted(ventanas)
    velocidades = {k: _media([(w, v) for _, w, _, _, v in ventanas[k]]) for k in claves}
    movidas = [v for v in velocidades.values() if v is not None and v >= PARADO]
    if not movidas:
        return None
    centro = median(movidas)

    def estable(k: int) -> bool:
        v = velocidades.get(k)
        return v is not None and v >= PARADO and abs(v - centro) <= MARGEN_ESTABLE * centro

    mejor: tuple[int, int] | None = None
    k = 0
    ultima = claves[-1] if claves else -1
    while k <= ultima:
        if not estable(k):
            k += 1
            continue
        fin = k
        while fin + 1 <= ultima and (estable(fin + 1) or (estable(fin + 2) and fin + 2 <= ultima)):
            fin += 1
        if mejor is None or fin - k > mejor[1] - mejor[0]:
            mejor = (k, fin)
        k = fin + 1
    if mejor is None:
        return None
    tramo = [p for k in range(mejor[0], mejor[1] + 1) for p in ventanas.get(k, [])]
    desde, hasta = tramo[0][0], tramo[-1][0] + tramo[-1][1]
    if hasta - desde < TRAMO_MINIMO_S:
        return None
    mitad = (desde + hasta) / 2

    def eficiencia(trozo: list) -> float | None:
        con = [(w, p, v) for _, w, _, p, v in trozo if p is not None and v is not None]
        v = _media([(w, v) for w, _, v in con])
        p = _media([(w, p) for w, p, _ in con])
        return v / p if v and p else None

    ef1 = eficiencia([p for p in tramo if p[0] < mitad])
    ef2 = eficiencia([p for p in tramo if p[0] >= mitad])
    if not ef1 or not ef2:
        return None
    pct = round((ef1 - ef2) / ef1 * 100, 1)
    _, lectura, texto = next(x for x in LECTURAS if pct <= x[0])
    pulso = _media([(w, p) for _, w, _, p, _ in tramo])
    zona = _zona(pulso, zonas)
    return {"pct": pct, "lectura": lectura, "texto": texto, "zona": f"Z{zona}" if zona else None,
            "minutos": round((hasta - desde) / 60)}


# -- all of it --------------------------------------------------------------------------------------------------------

def analizar(detalle: Detalle | None, zonas: Zonas | None, deporte: str, tramos: Sequence[tuple[float, float]],
             bloques: Sequence[Any] | None) -> dict[str, Any]:
    """`{serie, eje_km, unidad_ritmo, bloques, fidelidad, aviso_bloques, deriva}` of one activity. `bloques`: the
    texts of the plan's session paired with it, or None without one. Without the series second by second: no curve,
    no blocks measured, no drift."""
    pasos, aviso = _leer(bloques, zonas) if bloques is not None else (None, None)
    if detalle is None:
        return {"serie": None, "eje_km": False, "unidad_ritmo": unidad_ritmo(deporte), "bloques": None,
                "fidelidad": None, "aviso_bloques": aviso, "deriva": None}
    puntos = _puntos(detalle)
    datos = serie(detalle, zonas, deporte)
    medidos = None
    fidelidad = None
    if pasos:
        medidos = _bloques(pasos, _colocar(pasos, tramos, puntos), puntos, deporte)
        total = sum(b.pop("_medido") for b in medidos)
        dentro = sum(b.pop("_dentro") for b in medidos)
        fidelidad = round(100 * dentro / total) if total else None
    return {"serie": datos, "eje_km": any(k for k in datos["km"] if k), "unidad_ritmo": unidad_ritmo(deporte),
            "bloques": medidos, "fidelidad": fidelidad, "aviso_bloques": aviso,
            "deriva": deriva(detalle, zonas, deporte)}
