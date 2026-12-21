"""A session of the plan to the watch (unit 042, REC-26 of `mandar-sesion-reloj`): its blocks as a guided running
workout of Garmin Connect, scheduled on its day, and the same as a FIT file when Garmin fails (R-159, G-58).

The blocks are lines of text with a fixed shape (unit 040), read here without AI:

- an optional label («calentamiento», «enfriar», «vuelta a la calma»), an optional «N×» and how much: a time
  («20'», «12'30"», «90"», «1h30») or a distance («10 km», «2,5 km», «400 m»; a bare number after «N×» is metres);
- the pace, «a 4:00» (the target is that pace ±5" per km) or «a 3:55-4:05» (that range), as a range of speed in
  m/s; «suave», «fácil», «trote», «rodaje» or «por esfuerzo»: no target;
- after «N×», the recovery between parentheses: «(2' rec)», «(200 m rec trote)», or with its pace and no «rec»:
  «(5' a 4:50)»; written with «con» it is the same: «con 3' de recuperación suave» (bug 053);
- a block that is only a recovery, «3' rec», is a recovery step without target (bug 053);
- what does not change the step is read and left out: «por km» or «el km» after the pace, «continuos»,
  «esfuerzo cómodo» and a note of the pulse, «pulso por debajo de 150» (bug 053).

Anything else in a block (a word it does not know, a recovery without how much, a line without time or distance)
makes the whole session not translatable, saying which block (R6): nothing is sent half done. Without a label, the
first block of several is the warm-up, the last the cool-down and the rest the work.

Unit 172 (REC-88, G-99, G-100): the sport of the session (`deporte`: its column `deporte`, else its title) chooses the
reader. A run is read as above, untouched. A bike session is a cycling workout, by time only: a label, «N×», the time,
its target — power in watts («a 220 W» = 210-230 W, «220-240 W») or heart rate in ppm («pulso 150-160», «fc 150»,
«150-160 ppm»; one value is ±5) or the range of a heart-rate zone of the bike in force that day («Z3», «en Z3»,
«pulso Z3», from `zonas`) — and the recovery between parentheses, without target. A power in zones or in % of the FTP
is not sent (the app does not know the FTP, R-535), nor a steady ride: no «N×» and one block, or no target at all
(R-534). The gym is not sent. The FIT file is only for running (`fit_local`).

Unit 173 (G-99, G-100, R-531..R-536): a swimming session (by its sport, its title, or blocks in metres with a stroke) is
a swimming workout of series by distance: a label, «N×», the metres («300 m», «1,5 km» = 1500 m), the stroke («crol» or
«libre» 6, «espalda» 2, «braza» 3, «mariposa» 5; none said, free choice 0) and the rest between repetitions — «(20" rec)»,
«descanso 20"», «con 30" de descanso» — by time, or until the lap button when it says none. No target ever (no pace per
100 m, S-159), never a rest by distance, never a compound series; a steady swim (no series) is not sent (R-534). The
pool length (25 or 50 m, Ajustes in force on the day of the session) goes in the workout and its segment.

`mandar` replaces what was sent before (R-160): unschedule and delete the old one, then upload and schedule the new
one; if scheduling fails, the new one is deleted too. Nothing here logs a text of the plan.

Unit 067 (R-206): `quitar` is the first half of `mandar` on its own — unschedule and delete what was sent of a session —
for a session deleted by hand, so the next pass of «Garmin manda» does not bring it back to the plan.
"""
from __future__ import annotations

import logging
import os
import re
import struct
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
from typing import Any

from ..garmin_client import GarminAuthError, GarminClient, GarminRateLimitError
from .estrategia_reloj import SUFIJO_TITULO
from ..nutricion.recetas import normalizar

log = logging.getLogger(__name__)

MARGEN_S_KM = 5  # the target of a pace: ±5" per km
MARGEN_W = 10  # unit 172: the target of one value of power, ±10 W
MARGEN_PPM = 5  # unit 172: the target of one value of heart rate, ±5 ppm
# unit 172: moved here from `desde_garmin` (which re-exports `deporte_de_sesion`), so `reloj` can say the sport
_DEPORTES = ((re.compile(r"\b(bici\w*|rodillo|ciclismo|btt|mtb)\b"), "bici"),
             (re.compile(r"\b(natacion|nadar|piscina|aguas abiertas|crol)\b"), "natacion"),
             (re.compile(r"\b(fuerza|gimnasio|gym|pesas)\b"), "fuerza"))
_SIN_RELOJ = {"fuerza": "Las sesiones de gimnasio no van al reloj"}
_RODAJE = "un rodaje a ritmo constante no se manda al reloj: hazlo por sensaciones"  # R-534: bike and swimming
_ETIQUETAS = {"calentamiento": "warmup", "calentar": "warmup", "enfriar": "cooldown", "enfriamiento": "cooldown",
              "calma": "cooldown"}
_PALABRAS = {"suave", "suaves", "facil", "faciles", "trote", "rodaje", "por", "esfuerzo", "calentamiento", "calentar",
             "enfriar", "enfriamiento", "vuelta", "a", "la", "calma", "de", "en", "continuo", "continuos", "seguido",
             "seguidos", "comodo", "comoda"}
_RECUPERA = {"rec", "recuperacion", "recuperar"}  # a block that is only a recovery (bug 053)
_CANTIDAD = re.compile(
    r"\s*(?:(?P<h>\d+)\s*h\s*(?P<hm>\d{1,2})?\s*'?"
    r"|(?P<m>\d+)\s*'(?:\s*(?P<ms>\d{1,2})\s*\")?"
    r"|(?P<s>\d+)\s*\""
    r"|(?P<km>\d+(?:[.,]\d+)?)\s*(?:km|k)\b"
    r"|(?P<metros>\d+)\s*m\b"
    r"|(?P<desnudo>\d+)\b)")
_RITMO = re.compile(r"\ba\s*(\d{1,2}):([0-5]\d)(?:\s*-\s*(\d{1,2}):([0-5]\d))?\s*(?:min\s*)?(?:(?:/|por|el)\s*km\b)?")
_CON_REC = re.compile(r"\bcon\s+([^(),]*\brec\w*[^(),]*)")  # «con 3' de recuperación suave» = «(3' rec suave)»
_PULSO = re.compile(r"\b(?:pulso|fc)\s+(?:por debajo de|menos de|bajo|<)\s*\d{2,3}(?:\s*ppm)?")
_PARENTESIS = re.compile(r"\(([^)]*)\)")

_PASO = {"warmup": (1, "Calentamiento"), "cooldown": (2, "Vuelta a la calma"), "interval": (3, "Bloque"),
         "recovery": (4, "Recuperación"), "rest": (5, "Descanso"), "repeat": (6, "Repetición")}
# Garmin keeps the id and drops the key: 1 is the lap button (bug 068), so distance has to be 3.
_FIN = {"distance": {"conditionTypeId": 3, "conditionTypeKey": "distance", "displayOrder": 3, "displayable": True},
        "time": {"conditionTypeId": 2, "conditionTypeKey": "time", "displayOrder": 2, "displayable": True},
        "iterations": {"conditionTypeId": 7, "conditionTypeKey": "iterations", "displayOrder": 7,
                       "displayable": False}}
_SIN_OBJETIVO = {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target", "displayOrder": 1}
_OBJETIVOS = {"ritmo": {"workoutTargetTypeId": 6, "workoutTargetTypeKey": "pace.zone", "displayOrder": 6},
              "potencia": {"workoutTargetTypeId": 2, "workoutTargetTypeKey": "power.zone", "displayOrder": 2},
              "pulso": {"workoutTargetTypeId": 4, "workoutTargetTypeKey": "heart.rate.zone", "displayOrder": 4}}
_DE_OBJETIVO = {v["workoutTargetTypeKey"]: k for k, v in _OBJETIVOS.items()}
_CARRERA = {"sportTypeId": 1, "sportTypeKey": "running", "displayOrder": 1}
_CICLISMO = {"sportTypeId": 2, "sportTypeKey": "cycling", "displayOrder": 2}  # unit 172
# unit 172: the bike's blocks (G-99)
_FTP = re.compile(r"\bftp\b|%|\bde potencia\b")
_VATIOS = re.compile(r"(?:\ba\s*)?\b(\d{2,4})(?:\s*-\s*(\d{2,4}))?\s*w\b")
_PPM = re.compile(r"(?:\b(?:pulso|fc)\s*(?:a\s*)?|\ba\s*)?\b(\d{2,3})(?:\s*-\s*(\d{2,3}))?\s*ppm\b"
                  r"|\b(?:pulso|fc)\s*(?:a\s*)?(\d{2,3})(?:\s*-\s*(\d{2,3}))?\b")
_ZONA = re.compile(r"(?:\b(?:en|a)\s+)?(?:\b(?:pulso|fc)\s+(?:en\s+)?)?\b(?:z\s*|zona\s+)([1-5])\b")
_PALABRAS_BICI = {"suave", "suaves", "facil", "faciles", "rodaje", "por", "esfuerzo", "calentamiento", "calentar",
                  "enfriar", "enfriamiento", "vuelta", "a", "la", "calma", "de", "en", "continuo", "continuos",
                  "seguido", "seguidos", "comodo", "comoda", "bici", "rodillo"}
# unit 173: swimming. Garmin's swimming format is not documented: these ids are the community's reverse engineering
# (README of github.com/luisdi28ms/swim-plan and a community MCP server on glama.ai, read 2026-12-16) — sport 4 (the
# library says 3: not to be trusted, lesson of 068), stroke free 6 / back 2 / breast 3 / fly 5 / free choice 0, step
# `rest` 5, ended by time (2) or by the lap button (1), the pool length in metres in the workout and in its segment.
# Hypotheses until the real upload and its reading back (S-160): if Garmin says other ids, they change HERE.
_NATACION = {"sportTypeId": 4, "sportTypeKey": "swimming", "displayOrder": 3}
_ESTILO = {"crol": 6, "libre": 6, "espalda": 2, "braza": 3, "mariposa": 5}  # as the coach writes them
_ESTILO_GARMIN = {0: "any_stroke", 2: "backstroke", 3: "breaststroke", 5: "fly", 6: "free"}
_NOMBRE_ESTILO = {6: "crol", 2: "espalda", 3: "braza", 5: "mariposa"}  # how the card and the text say them
_BOTON = {"conditionTypeId": 1, "conditionTypeKey": "lap.button", "displayOrder": 1, "displayable": True}
_METROS = {"unitId": 1, "unitKey": "meter", "factor": 100.0}
PISCINA_M = 25  # unit 173 (R-533): the pool length when Ajustes says none
S_100_M = 120  # unit 173 (R8): a swim by distance is estimated at 2:00 per 100 m, plus the rests said
_PALABRAS_NADO = {"suave", "suaves", "facil", "faciles", "por", "esfuerzo", "calentamiento", "calentar", "enfriar",
                  "enfriamiento", "vuelta", "a", "la", "calma", "de", "en", "continuo", "continuos", "seguido",
                  "seguidos", "comodo", "comoda", "m", "metros", "nado", "estilo"}
_NADO_EN_BLOQUES = re.compile(r"\d\s*m\b.*\b(crol|espalda|braza|mariposa)\b|\b(crol|espalda|braza|mariposa)\b.*\d\s*m\b")
_DESCANSO_DICHO = re.compile(r"\bdescanso\s+(\d[^(),]*)")  # «descanso 20"» = «(20" rec)»
_CON_DESCANSO = re.compile(r"\bcon\s+(\d[^(),]*?)\s+de\s+descanso\b")  # «con 30" de descanso» = «(30" rec)»
_HORA = re.compile(r"\b\d{1,2}:[0-5]\d\b")


def deporte_de_sesion(titulo: str) -> str:
    """`carrera`, `bici`, `natacion` or `fuerza`, from the title (as the icon of Google Calendar is chosen)."""
    plano = normalizar(titulo)
    return next((deporte for patron, deporte in _DEPORTES if patron.search(plano)), "carrera")


def deporte(sesion: Mapping[str, Any]) -> str:
    """Unit 172: the sport of a session for the watch: its column `deporte` if it is one of the four, else its title;
    unit 173: a title that says nothing (a run) with blocks in metres and a stroke («8×100 m crol») is a swim."""
    guardado = sesion.get("deporte")
    if guardado in ("carrera", "bici", "natacion", "fuerza"):
        return str(guardado)
    del_titulo = deporte_de_sesion(str(sesion.get("titulo") or ""))
    if del_titulo == "carrera" and any(_NADO_EN_BLOQUES.search(normalizar(str(b))) for b in sesion.get("bloques") or []):
        return "natacion"
    return del_titulo


class NoTraducible(ValueError):
    """The session cannot go to the watch as it is (R6): its text says why, naming the block."""


class GarminNoLlega(RuntimeError):
    """Garmin did not take the session or did not answer (R-159): its text says why, in the athlete's words."""


class SinCredenciales(GarminAuthError):
    """GARMIN_EMAIL / GARMIN_PASSWORD are missing in `.env`."""


@dataclass(frozen=True)
class _Cuanto:
    fin: str  # "time" (seconds) | "distance" (metres)
    valor: float
    en_km: bool = False

    def texto(self) -> str:
        if self.fin == "distance":
            if self.en_km:
                km = self.valor / 1000
                return f"{km:g} km".replace(".", ",")
            return f"{self.valor:g} m"
        s = round(self.valor)
        if s < 60:
            return f'{s}"'
        if s >= 3600:
            h, m = divmod(s // 60, 60)
            return f"{h}h{m:02d}" if m else f"{h}h"
        m, resto = divmod(s, 60)
        return f"{m}'{resto:02d}\"" if resto else f"{m}'"


@dataclass(frozen=True)
class _Objetivo:
    """Unit 172: the target of a step. `ritmo` in s/km (bajo the fastest, alto the slowest), `potencia` in W, `pulso`
    in ppm; `zona` is the heart-rate zone it was written as («Z3»), its range already that day's."""

    tipo: str
    bajo: int
    alto: int
    zona: int | None = None

    def firma(self) -> tuple:
        return (self.tipo, self.bajo, self.alto)


@dataclass(frozen=True)
class _Bloque:
    veces: int | None
    cuanto: _Cuanto
    ritmo: tuple[int, int] | None  # (fastest, slowest) in seconds per km
    recuperacion: _Cuanto | None
    tipo: str | None  # a label: "warmup" | "cooldown" | "recovery"
    ritmo_rec: tuple[int, int] | None = None  # the pace of the recovery, «(5' a 4:50)» (bug 053)
    objetivo: _Objetivo | None = None  # unit 172: the target of the block (a run's is its pace)
    zona: int | None = None  # unit 172: a heart-rate zone of the bike still to be read in Ajustes
    estilo: int | None = None  # unit 173: the stroke of a swimming block (0: free choice); None out of the water

    def objetivo_rec(self) -> _Objetivo | None:
        return _Objetivo("ritmo", *self.ritmo_rec) if self.ritmo_rec else None


# -- reading the blocks -------------------------------------------------------------------------------------------

def _normal(texto: str) -> str:
    s = texto.lower()
    for a, b in (("’", "'"), ("´", "'"), ("`", "'"), ("′", "'"), ("″", '"'), ("–", "-"), ("—", "-"),
                 ("“", '"'), ("”", '"'), ("''", '"')):
        s = s.replace(a, b)
    s = re.sub(r"(\d)\s*[x×]\s*(\d)", r"\1×\2", s)
    return " ".join(s.split())


def _cantidad(s: str, *, desnudo: bool) -> tuple[_Cuanto, str] | None:
    m = _CANTIDAD.match(s)
    if m is None or (m["desnudo"] is not None and not desnudo):
        return None
    if m["h"] is not None:
        cuanto = _Cuanto("time", int(m["h"]) * 3600 + int(m["hm"] or 0) * 60)
    elif m["m"] is not None:
        cuanto = _Cuanto("time", int(m["m"]) * 60 + int(m["ms"] or 0))
    elif m["s"] is not None:
        cuanto = _Cuanto("time", int(m["s"]))
    elif m["km"] is not None:
        cuanto = _Cuanto("distance", round(float(m["km"].replace(",", ".")) * 1000), en_km=True)
    else:
        cuanto = _Cuanto("distance", int(m["metros"] or m["desnudo"]))
    if cuanto.valor <= 0:
        return None
    return cuanto, s[m.end():]


def _ritmo_s(minutos: str, segundos: str) -> int:
    return int(minutos) * 60 + int(segundos)


def _bloque(texto: str) -> _Bloque:
    raro = NoTraducible(f"No sé leer el bloque «{texto}»: dime su tiempo o distancia y su ritmo")
    s = _normal(texto)
    tipo = None
    etiqueta = re.match(r"(calentamiento|calentar|enfriar|enfriamiento|vuelta a la calma)\s*:?\s*", s)
    if etiqueta:
        tipo = _ETIQUETAS[etiqueta.group(1).split()[-1]]
        s = s[etiqueta.end():]
    veces = None
    repeticion = re.match(r"(\d+)\s*×\s*", s)
    if repeticion:
        veces = int(repeticion.group(1))
        s = s[repeticion.end():]
        # unit 134: «4×(1 km a 4:10 + 2' suave)», as the athlete says it, is «4×1 km a 4:10 (2' suave rec)»: the work,
        # and after the «+» its recovery (with its pace it stays as it is; without one it is a recovery)
        junto = re.fullmatch(r"\(\s*([^()+]+?)\s*\+\s*([^()+]+?)\s*\)\s*", s)
        if junto:
            trabajo, descanso = junto.group(1), junto.group(2)
            if "rec" not in descanso and not _RITMO.search(descanso):
                descanso = f"{descanso} rec"
            s = f"{trabajo} ({descanso})"
    leido = _cantidad(s, desnudo=veces is not None)
    if leido is None or (veces is not None and veces < 1):
        raise raro
    cuanto, s = leido

    con = _CON_REC.search(s) if veces is not None else None
    if con:
        s = f"{s[:con.start()]}({con.group(1)}){s[con.end():]}"
    recuperacion = ritmo_rec = None
    for dentro in _PARENTESIS.findall(s):
        marcado = _RITMO.search(dentro)
        if ("rec" not in dentro and marcado is None) or veces is None or recuperacion is not None:
            raise raro
        if marcado:
            ritmo_rec = _rango(marcado)
            dentro = dentro[:marcado.start()] + " " + dentro[marcado.end():]
        resto = re.sub(r"\b(rec\w*|de|trote|suave|andando|al)\b", " ", dentro)
        leida = _cantidad(resto.strip(), desnudo=True)
        if leida is None or leida[1].strip():
            raise raro
        recuperacion = leida[0]
    s = _PARENTESIS.sub(" ", s)
    s = _PULSO.sub(" ", s)

    ritmo = None
    marcado = _RITMO.search(s)
    if marcado:
        ritmo = _rango(marcado)
        s = s[:marcado.start()] + " " + s[marcado.end():]
    if (ritmo is not None and ritmo[0] <= 0) or (ritmo_rec is not None and ritmo_rec[0] <= 0):
        raise raro
    palabras = [p for p in re.split(r"[\s,.;:+]+", normalizar(s)) if p]
    if veces is None and palabras and palabras[0] in _RECUPERA:  # «3' rec»: only a recovery, without target
        if ritmo is not None or tipo is not None or any(p not in _RECUPERA | {"de", "trote", "suave", "andando"}
                                                        for p in palabras):
            raise raro
        return _Bloque(veces=None, cuanto=cuanto, ritmo=None, recuperacion=None, tipo="recovery")
    for palabra in palabras:
        if palabra not in _PALABRAS:
            raise raro
        tipo = tipo or _ETIQUETAS.get(palabra)
    return _Bloque(veces=veces, cuanto=cuanto, ritmo=ritmo, recuperacion=recuperacion, tipo=tipo, ritmo_rec=ritmo_rec)


def _rango(marcado: re.Match[str]) -> tuple[int, int]:
    """(fastest, slowest) of a pace «a 4:00» (±5") or «a 3:55-4:05»."""
    uno = _ritmo_s(marcado.group(1), marcado.group(2))
    if marcado.group(3):
        otro = _ritmo_s(marcado.group(3), marcado.group(4))
        return min(uno, otro), max(uno, otro)
    return uno - MARGEN_S_KM, uno + MARGEN_S_KM


def _rango_de(uno: str, otro: str | None, margen: int) -> tuple[int, int]:
    """(low, high) of «220» (± `margen`) or «220-240»."""
    if otro is None:
        return int(uno) - margen, int(uno) + margen
    return min(int(uno), int(otro)), max(int(uno), int(otro))


def _bloque_bici(texto: str) -> _Bloque:
    """Unit 172 (G-99): a block of a bike session — a label, «N×», a time, its target (watts, ppm or a heart-rate zone,
    left in `zona` for `_bloques`) and the recovery between parentheses, without target; or NoTraducible naming it."""
    raro = NoTraducible(f"No sé leer el bloque «{texto}»: dime su tiempo y sus vatios o su pulso")
    s = _normal(texto)
    if _FTP.search(normalizar(s)):  # R-535: power in zones or % of the FTP
        raise NoTraducible(f"Necesito los vatios de «{texto}»: no sé tu FTP (escríbelo así: «a 220-240 W»)")
    tipo = None
    etiqueta = re.match(r"(calentamiento|calentar|enfriar|enfriamiento|vuelta a la calma)\s*:?\s*", s)
    if etiqueta:
        tipo = _ETIQUETAS[etiqueta.group(1).split()[-1]]
        s = s[etiqueta.end():]
    veces = None
    repeticion = re.match(r"(\d+)\s*×\s*", s)
    if repeticion:
        veces = int(repeticion.group(1))
        s = s[repeticion.end():]
    leido = _cantidad(s, desnudo=False)
    if leido is None or leido[0].fin != "time" or (veces is not None and veces < 1):  # by time only (G-99)
        raise raro
    cuanto, s = leido

    con = _CON_REC.search(s) if veces is not None else None
    if con:
        s = f"{s[:con.start()]}({con.group(1)}){s[con.end():]}"
    recuperacion = None
    for dentro in _PARENTESIS.findall(s):
        if "rec" not in dentro or veces is None or recuperacion is not None:
            raise raro
        resto = re.sub(r"\b(rec\w*|de|suave|facil|al)\b", " ", normalizar(dentro))
        leida = _cantidad(resto.strip(), desnudo=False)
        if leida is None or leida[0].fin != "time" or leida[1].strip():
            raise raro
        recuperacion = leida[0]
    s = _PARENTESIS.sub(" ", s)

    objetivo = zona = None
    for patron in (_VATIOS, _PPM, _ZONA):
        marcado = patron.search(s)
        if marcado is None:
            continue
        if objetivo is not None or zona is not None:  # one target per block
            raise raro
        if patron is _VATIOS:
            objetivo = _Objetivo("potencia", *_rango_de(marcado.group(1), marcado.group(2), MARGEN_W))
        elif patron is _PPM:
            uno, otro = (marcado.group(1), marcado.group(2)) if marcado.group(1) else (marcado.group(3),
                                                                                      marcado.group(4))
            objetivo = _Objetivo("pulso", *_rango_de(uno, otro, MARGEN_PPM))
        else:
            zona = int(marcado.group(1))
        s = s[:marcado.start()] + " " + s[marcado.end():]
    if objetivo is not None and objetivo.bajo <= 0:
        raise raro
    palabras = [p for p in re.split(r"[\s,.;:+]+", normalizar(s)) if p]
    if veces is None and palabras and palabras[0] in _RECUPERA:  # «3' rec»: only a recovery, without target
        if objetivo is not None or zona is not None or tipo is not None or any(
                p not in _RECUPERA | {"de", "suave"} for p in palabras):
            raise raro
        return _Bloque(veces=None, cuanto=cuanto, ritmo=None, recuperacion=None, tipo="recovery")
    for palabra in palabras:
        if palabra not in _PALABRAS_BICI:
            raise raro
        tipo = tipo or _ETIQUETAS.get(palabra)
    return _Bloque(veces=veces, cuanto=cuanto, ritmo=None, recuperacion=recuperacion, tipo=tipo, objetivo=objetivo,
                   zona=zona)


def _bloque_natacion(texto: str) -> _Bloque:
    """Unit 173 (G-99): a block of a swimming session — a label, «N×», the metres (a time only for a steady swim, which
    `_bloques` refuses), the stroke and, after «N×», the rest by time (none: until the lap button); or NoTraducible
    naming it. A pace, a rest by distance, a compound series or two strokes are not sent."""
    raro = NoTraducible(f"No sé leer el bloque «{texto}»: dime sus metros, su estilo y su descanso")
    s = re.sub(r"(\d)\s*metros\b", r"\1 m", _normal(texto))
    if _HORA.search(s):  # S-159: no pace per 100 m
        raise NoTraducible(f"No sé leer el bloque «{texto}»: en natación no mando ritmo, solo metros, estilo y descanso")
    tipo = None
    etiqueta = re.match(r"(calentamiento|calentar|enfriar|enfriamiento|vuelta a la calma)\s*:?\s*", s)
    if etiqueta:
        tipo = _ETIQUETAS[etiqueta.group(1).split()[-1]]
        s = s[etiqueta.end():]
    veces = None
    repeticion = re.match(r"(\d+)\s*×\s*", s)
    if repeticion:
        veces = int(repeticion.group(1))
        s = s[repeticion.end():]
        if s.startswith("("):  # R13: «4×(100 m crol + 50 m piernas)», a compound series
            raise raro
    leido = _cantidad(s, desnudo=veces is not None)
    if leido is None or (veces is not None and veces < 1):
        raise raro
    cuanto, s = leido
    cuanto = replace(cuanto, en_km=False)  # R13: «1,5 km» is 1500 m

    if veces is not None:
        for patron in (_CON_DESCANSO, _DESCANSO_DICHO, _CON_REC):
            s = patron.sub(lambda m: f"({m.group(1)} rec)", s)
    recuperacion = None
    for dentro in _PARENTESIS.findall(s):
        dicho = normalizar(dentro)
        if not re.search(r"\b(rec\w*|descanso)\b", dicho) or veces is None or recuperacion is not None:
            raise raro
        leida = _cantidad(re.sub(r"\b(rec\w*|descanso|de)\b", " ", dicho).strip(), desnudo=False)
        if leida is None or leida[1].strip():
            raise raro
        if leida[0].fin != "time":  # R3: Garmin has no rest by distance
            raise NoTraducible(f"No sé mandar el descanso de «{texto}»: en natación el descanso es por tiempo o hasta "
                               "el botón (escríbelo así: «(20\" rec)», o nada para esperar al botón)")
        recuperacion = leida[0]
    s = _PARENTESIS.sub(" ", s)

    estilos = set()
    for palabra in (p for p in re.split(r"[\s,.;:+]+", normalizar(s)) if p):
        if palabra in _ESTILO:
            estilos.add(_ESTILO[palabra])
        elif palabra in _PALABRAS_NADO:
            tipo = tipo or _ETIQUETAS.get(palabra)
        else:
            raise raro
    if len(estilos) > 1:  # R13: never a series with its stroke changed in silence
        raise raro
    return _Bloque(veces=veces, cuanto=cuanto, ritmo=None, recuperacion=recuperacion, tipo=tipo,
                   estilo=estilos.pop() if estilos else 0)


ZonasDelDia = Callable[[date], "Sequence[tuple[int, int]] | None"]


def zonas_bici(db_path: Any) -> ZonasDelDia | None:
    """Unit 172 (R3): the heart-rate zones of the bike in force on a day, from Ajustes of `db_path` (its own or
    estimated from the run's, unit 096); None for a day without them. Read the first time a zone is asked for."""
    if db_path is None:
        return None
    leido: list[Any] = []

    def zonas(dia: date) -> Sequence[tuple[int, int]] | None:
        if not leido:
            from ..nutricion.ajustes import historial_fc_de  # here: Ajustes reads modules that read the plan

            leido.append(historial_fc_de(db_path))
        vigente = leido[0].vigente(dia)
        return vigente.zonas_de("bici")[0] if vigente is not None else None
    return zonas


def _con_zona(b: _Bloque, zonas_dia: Sequence[tuple[int, int]] | None) -> _Bloque:
    if b.zona is None:
        return b
    if not zonas_dia or len(zonas_dia) < b.zona:
        raise NoTraducible("me faltan tus zonas de pulso de bici para ese día: ponlas en Ajustes › Pulso y zonas")
    bajo, alto = zonas_dia[b.zona - 1]
    return replace(b, objetivo=_Objetivo("pulso", int(bajo), int(alto), zona=b.zona), zona=None)


def _bloques(sesion: Mapping[str, Any], zonas: ZonasDelDia | None = None) -> list[tuple[str, _Bloque]]:
    """[(step type, block)] of the session, or NoTraducible."""
    titulo = str(sesion.get("titulo") or "")
    textos = [str(b) for b in sesion.get("bloques") or []]
    cual = deporte(sesion)
    if cual in _SIN_RELOJ:  # R10: the gym
        raise NoTraducible(_SIN_RELOJ[cual])
    if not textos:
        raise NoTraducible(f"«{titulo}» no tiene bloques que mandar al reloj")
    if cual == "bici":
        leidos = [_bloque_bici(t) for t in textos]
        if all(b.veces is None for b in leidos) and (
                len(leidos) == 1 or all(b.objetivo is None and b.zona is None for b in leidos)):  # R-534
            raise NoTraducible(_RODAJE)
        if any(b.zona is not None for b in leidos):
            fecha = sesion.get("fecha")
            zonas_dia = zonas(date.fromisoformat(str(fecha))) if zonas is not None and fecha else None
            leidos = [_con_zona(b, zonas_dia) for b in leidos]
    elif cual == "natacion":  # unit 173
        leidos = [_bloque_natacion(t) for t in textos]
        if all(b.veces is None for b in leidos) and (len(leidos) == 1 or not any(b.estilo for b in leidos)):  # R-534
            raise NoTraducible(_RODAJE)
        for texto, b in zip(textos, leidos, strict=True):
            if b.cuanto.fin != "distance":
                raise NoTraducible(f"No sé leer el bloque «{texto}»: en natación dime sus metros (va por distancia)")
    else:
        leidos = [b if b.ritmo is None else replace(b, objetivo=_Objetivo("ritmo", *b.ritmo))
                  for b in (_bloque(t) for t in textos)]
    # unit 134: the session of a race strategy (`estrategia_reloj.SUFIJO_TITULO`) is stretches, one after another
    # (R-357): its first and last ones are not a warm-up and a cool-down for being first and last
    por_sitio = not titulo.endswith(SUFIJO_TITULO)
    tipos = []
    for i, b in enumerate(leidos):
        if b.veces is not None:
            tipos.append("repeat")
        elif b.tipo:
            tipos.append(b.tipo)
        elif por_sitio and len(leidos) > 1 and i == 0:
            tipos.append("warmup")
        elif por_sitio and len(leidos) > 1 and i == len(leidos) - 1:
            tipos.append("cooldown")
        else:
            tipos.append("interval")
    return list(zip(tipos, leidos, strict=True))


# -- what the card shows ------------------------------------------------------------------------------------------

def _mmss(s: int) -> str:
    return f"{s // 60}:{s % 60:02d}"


def _ritmo_texto(b: _Bloque) -> str:
    return f"a {_mmss(b.ritmo[0])}-{_mmss(b.ritmo[1])} /km" if b.ritmo else "sin ritmo"


def _objetivo_texto(b: _Bloque) -> str:
    """Unit 172: the target of a bike block on the card: «a 220-240 W», «a 150-160 ppm», «en Z3 de pulso de bici
    (141-152 ppm)» or «sin objetivo»."""
    o = b.objetivo
    if o is None:
        return "sin objetivo"
    if o.tipo == "potencia":
        return f"a {o.bajo}-{o.alto} W"
    if o.zona is not None:
        return f"en Z{o.zona} de pulso de bici ({o.bajo}-{o.alto} ppm)"
    return f"a {o.bajo}-{o.alto} ppm"


def _linea_nado(tipo: str, b: _Bloque) -> str:
    """Unit 173 (R8): «Calentamiento · 300 m», «8× 100 m crol · descanso 20"» or «… · descanso hasta pulsar el botón»."""
    estilo = f" {_NOMBRE_ESTILO[b.estilo]}" if b.estilo in _NOMBRE_ESTILO else ""
    if tipo != "repeat":
        return f"{_PASO[tipo][1]} · {b.cuanto.texto()}{estilo}"
    descanso = f"descanso {b.recuperacion.texto()}" if b.recuperacion else "descanso hasta pulsar el botón"
    return f"{b.veces}× {b.cuanto.texto()}{estilo} · {descanso}"


def lineas(sesion: Mapping[str, Any], zonas: ZonasDelDia | None = None) -> list[str]:
    """One line per block with how much and its margin of pace (C-199): «4 × 12' a 3:55-4:05 /km, con 2' de
    recuperación»; on a bike, its watts or its heart rate (unit 172): «4 × 8' a 220-240 W, con 3' de recuperación»;
    swimming (unit 173), its metres, stroke and rest: «8× 100 m crol · descanso 20"»."""
    salida = []
    cual = deporte(sesion)
    bici = cual == "bici"
    for tipo, b in _bloques(sesion, zonas):
        if cual == "natacion":
            salida.append(_linea_nado(tipo, b))
            continue
        objetivo = _objetivo_texto(b) if bici else _ritmo_texto(b)
        if tipo == "repeat":
            linea = f"{b.veces} × {b.cuanto.texto()} {objetivo}"
            if b.recuperacion:
                linea += f", con {b.recuperacion.texto()} de recuperación"
                if b.ritmo_rec:
                    linea += f" a {_mmss(b.ritmo_rec[0])}-{_mmss(b.ritmo_rec[1])} /km"
        else:
            linea = f"{_PASO[tipo][1]}: {b.cuanto.texto()} {objetivo}"
        salida.append(linea)
    return salida


# -- the workout of Garmin Connect ------------------------------------------------------------------------------

def _tipo_paso(tipo: str) -> dict[str, Any]:
    ident, _ = _PASO[tipo]
    return {"stepTypeId": ident, "stepTypeKey": tipo, "displayOrder": ident}


def _paso(orden: int, tipo: str, cuanto: _Cuanto, objetivo: _Objetivo | None, grupo: int | None) -> dict:
    paso: dict[str, Any] = {"type": "ExecutableStepDTO", "stepOrder": orden, "stepType": _tipo_paso(tipo),
                            "endCondition": dict(_FIN[cuanto.fin]), "endConditionValue": cuanto.valor}
    if objetivo is not None and objetivo.tipo == "ritmo":  # the speeds: from the slowest pace (less m/s) to the fastest
        paso.update(targetType=dict(_OBJETIVOS["ritmo"]), targetValueOne=1000 / objetivo.alto,
                    targetValueTwo=1000 / objetivo.bajo)
    elif objetivo is not None:  # unit 172: watts or ppm, from the low to the high
        paso.update(targetType=dict(_OBJETIVOS[objetivo.tipo]), targetValueOne=float(objetivo.bajo),
                    targetValueTwo=float(objetivo.alto))
    else:
        paso["targetType"] = dict(_SIN_OBJETIVO)
    if grupo is not None:
        paso["childStepId"] = grupo
    return paso


def _paso_nado(orden: int, tipo: str, cuanto: _Cuanto | None, estilo: int | None, grupo: int | None) -> dict:
    """Unit 173: a swimming step — by distance (or time) with its stroke, or the rest (`estilo` None), by time or, with
    no `cuanto`, until the lap button. Never a target (S-159)."""
    paso: dict[str, Any] = {"type": "ExecutableStepDTO", "stepOrder": orden, "stepType": _tipo_paso(tipo)}
    if cuanto is None:
        paso["endCondition"] = dict(_BOTON)
    else:
        paso.update(endCondition=dict(_FIN[cuanto.fin]), endConditionValue=cuanto.valor)
    paso["targetType"] = dict(_SIN_OBJETIVO)
    if estilo is not None:
        paso["strokeType"] = {"strokeTypeId": estilo, "strokeTypeKey": _ESTILO_GARMIN[estilo], "displayOrder": estilo}
    if grupo is not None:
        paso["childStepId"] = grupo
    return paso


def _segundos_nado(cuanto: _Cuanto) -> float:
    return cuanto.valor if cuanto.fin == "time" else cuanto.valor * S_100_M / 100


def _segundos(cuanto: _Cuanto, ritmo: tuple[int, int] | None) -> float:
    if cuanto.fin == "time":
        return cuanto.valor
    return cuanto.valor / 1000 * (sum(ritmo) / 2) if ritmo else 0


def duracion(bloques: Sequence[str], deporte: str | None = None) -> int | None:
    """Unit 139 (moved from `calendario.sincronizar`, unit 076): the seconds the blocks of a session last, read as the
    watch reads them — the time of each one, a distance at its pace, the repetitions with their recoveries. None when
    they say no duration: no blocks, a block it cannot read, or one without time (a distance without pace), C-270.

    Unit 173 (R8): blocks of a swim («8×100 m crol (20" rec)»: `deporte` "natacion", or said without it when they
    cannot be read as a run) are estimated at 2:00 per 100 m plus the rests said."""
    if deporte != "natacion":
        try:
            return _duracion_de([_bloque(str(t)) for t in bloques], nado=False)
        except NoTraducible:
            if deporte is not None:
                return None
    try:
        return _duracion_de([_bloque_natacion(str(t)) for t in bloques], nado=True)
    except NoTraducible:
        return None


def _duracion_de(leidos: Sequence[_Bloque], *, nado: bool) -> int | None:
    total = 0.0
    for bloque in leidos:
        if nado:
            vuelta = _segundos_nado(bloque.cuanto)
            recuperacion = bloque.recuperacion.valor if bloque.recuperacion else None
        else:
            vuelta = _segundos(bloque.cuanto, bloque.ritmo)
            recuperacion = _segundos(bloque.recuperacion, bloque.ritmo_rec) if bloque.recuperacion else None
        if vuelta <= 0 or recuperacion == 0:
            return None
        total += (bloque.veces or 1) * (vuelta + (recuperacion or 0))
    return round(total) if total > 0 else None


def a_garmin(sesion: Mapping[str, Any], zonas: ZonasDelDia | None = None,
             piscina_m: int = PISCINA_M) -> dict[str, Any]:
    """The JSON of a guided running workout (`upload_workout`) for the session, or NoTraducible (R6); a cycling one
    for a bike session (unit 172), with the heart-rate zones of the bike of `zonas` if a block says one; a swimming
    one (unit 173) in a pool of `piscina_m` metres."""
    pasos: list[dict] = []
    orden = grupos = 0
    total = 0.0
    cual = deporte(sesion)
    nado = cual == "natacion"
    for tipo, b in _bloques(sesion, zonas):
        orden += 1
        if tipo != "repeat":
            if nado:
                pasos.append(_paso_nado(orden, tipo, b.cuanto, b.estilo or 0, None))
                total += _segundos_nado(b.cuanto)
            else:
                pasos.append(_paso(orden, tipo, b.cuanto, b.objetivo, None))
                total += _segundos(b.cuanto, b.ritmo)
            continue
        grupos += 1
        veces = b.veces or 1
        grupo: dict[str, Any] = {"type": "RepeatGroupDTO", "stepOrder": orden, "stepType": _tipo_paso("repeat"),
                                 "childStepId": grupos, "numberOfIterations": veces, "smartRepeat": False,
                                 "endCondition": dict(_FIN["iterations"]), "endConditionValue": float(veces),
                                 # bug 182: Garmin's «skip last recovery» box, so the last repetition goes straight
                                 # to the cool-down (the recovery goes between repetitions, C-199)
                                 "skipLastRestStep": True, "workoutSteps": []}
        orden += 1
        if nado:  # unit 173: the series with its stroke and, always, its rest (by time, or until the button)
            grupo["workoutSteps"].append(_paso_nado(orden, "interval", b.cuanto, b.estilo or 0, grupos))
            orden += 1
            grupo["workoutSteps"].append(_paso_nado(orden, "rest", b.recuperacion, None, grupos))
            total += veces * (_segundos_nado(b.cuanto) + (b.recuperacion.valor if b.recuperacion else 0))
            pasos.append(grupo)
            continue
        grupo["workoutSteps"].append(_paso(orden, "interval", b.cuanto, b.objetivo, grupos))
        vuelta = _segundos(b.cuanto, b.ritmo)
        if b.recuperacion:
            orden += 1
            grupo["workoutSteps"].append(_paso(orden, "recovery", b.recuperacion, b.objetivo_rec(), grupos))
            vuelta += _segundos(b.recuperacion, b.ritmo_rec)
        total += veces * vuelta
        pasos.append(grupo)
    tipo_deporte = _CICLISMO if cual == "bici" else _NATACION if nado else _CARRERA
    segmento: dict[str, Any] = {"segmentOrder": 1, "sportType": dict(tipo_deporte), "workoutSteps": pasos}
    entreno: dict[str, Any] = {"workoutName": str(sesion["titulo"]), "description": "Desde TriData",
                               "sportType": dict(tipo_deporte), "estimatedDurationInSecs": round(total),
                               "workoutSegments": [segmento]}
    if nado:  # unit 173 (R-533): the pool, in the workout and in its segment
        for donde in (entreno, segmento):
            donde.update(poolLength=float(piscina_m), poolLengthUnit=dict(_METROS))
    return entreno


# -- unit 061 (R4): a workout of Garmin Connect back to the text of a session ------------------------------------------

DESDE_TRIDATA = "Desde TriData"  # the description `a_garmin` writes: not a text of the athlete's


class _NoSeDice(ValueError):
    """A step the text of a session cannot say (a heart-rate target, the lap button, a nested repeat…)."""


def _cuanto_de(paso: Mapping[str, Any]) -> _Cuanto:
    fin = (paso.get("endCondition") or {}).get("conditionTypeKey")
    valor = paso.get("endConditionValue")
    if fin not in ("time", "distance") or not valor or float(valor) <= 0:
        raise _NoSeDice(fin)
    if fin == "time":
        return _Cuanto("time", round(float(valor)))
    metros = round(float(valor))
    return _Cuanto("distance", metros, en_km=metros >= 1000 and metros % 100 == 0)


def _objetivo_de(paso: Mapping[str, Any]) -> _Objetivo | None:
    """The target of a step: a pace (fastest, slowest in seconds per km), a power (W) or a heart rate (ppm, unit 172);
    None without a target; `_NoSeDice` for any other (cadence, a zone number of the watch, a secondary target…)."""
    secundario = (paso.get("secondaryTargetType") or {}).get("workoutTargetTypeKey")
    if secundario not in (None, "no.target"):
        raise _NoSeDice(secundario)
    tipo = (paso.get("targetType") or {}).get("workoutTargetTypeKey")
    if tipo in (None, "no.target"):
        return None
    uno, dos = paso.get("targetValueOne"), paso.get("targetValueTwo")
    if tipo not in _DE_OBJETIVO or not uno or not dos:
        raise _NoSeDice(tipo)
    if tipo == "pace.zone":
        rapido, lento = sorted(round(1000 / float(v)) for v in (uno, dos))
        return _Objetivo("ritmo", rapido, lento)
    bajo, alto = sorted(round(float(v)) for v in (uno, dos))
    return _Objetivo(_DE_OBJETIVO[tipo], bajo, alto)


def _objetivo_dicho(o: _Objetivo) -> str:
    """As the coach writes it: «a 4:10» / «a 4:00-4:20»; watts and ppm always as their range, «a 220-240 W», «pulso
    150-160» (R8 of unit 172: a range of 20 W or 10 ppm is as often written as a range as as one value, and the range
    reads back the same either way)."""
    if o.tipo == "ritmo":
        return _ritmo_dicho((o.bajo, o.alto))
    if o.tipo == "potencia":
        return f"a {o.bajo}-{o.alto} W"
    return f"pulso {o.bajo}-{o.alto}"


def _ritmo_dicho(ritmo: tuple[int, int]) -> str:
    """«a 4:10» when it is that pace ±5" (what `_rango` reads back), else the range «a 4:00-4:20»."""
    if ritmo[1] - ritmo[0] == 2 * MARGEN_S_KM:
        return f"a {_mmss(ritmo[0] + MARGEN_S_KM)}"
    return f"a {_mmss(ritmo[0])}-{_mmss(ritmo[1])}"


def _tipo_de(paso: Mapping[str, Any]) -> str:
    return str((paso.get("stepType") or {}).get("stepTypeKey") or "")


def _repeticion_dicha(grupo: Mapping[str, Any]) -> str:
    """«4×1 km a 4:10 (2' rec)»: the work and, optionally, its recovery (with its pace: «(5' a 4:50)»)."""
    veces, hijos = grupo.get("numberOfIterations"), list(grupo.get("workoutSteps") or [])
    if (not isinstance(veces, int) or veces < 1 or not 1 <= len(hijos) <= 2
            or any(h.get("type") != "ExecutableStepDTO" for h in hijos) or _tipo_de(hijos[0]) != "interval"):
        raise _NoSeDice("repeat")
    objetivo = _objetivo_de(hijos[0])
    texto = f"{veces}×{_cuanto_de(hijos[0]).texto()}" + (f" {_objetivo_dicho(objetivo)}" if objetivo else "")
    if len(hijos) == 2:
        if _tipo_de(hijos[1]) != "recovery":
            raise _NoSeDice("repeat")
        cuanto, rec = _cuanto_de(hijos[1]), _objetivo_de(hijos[1])
        if rec is not None and rec.tipo != "ritmo":
            raise _NoSeDice("recovery with a target")
        texto += f" ({cuanto.texto()} {_objetivo_dicho(rec) if rec else 'rec'})"
    return texto


def _estilo_de(paso: Mapping[str, Any]) -> int:
    """Unit 173: the stroke of a swimming step (0, free choice, without one); `_NoSeDice` for one the text cannot say."""
    ident = (paso.get("strokeType") or {}).get("strokeTypeId") or 0
    if ident not in _ESTILO_GARMIN:
        raise _NoSeDice(f"stroke {ident}")
    return int(ident)


def _nado_dicho(paso: Mapping[str, Any]) -> str:
    """Unit 173: «100 m crol» — its metres and its stroke, without a target (a swim never has one)."""
    cuanto = _cuanto_de(paso)
    if cuanto.fin != "distance" or _objetivo_de(paso) is not None:
        raise _NoSeDice("swim step")
    estilo = _estilo_de(paso)
    return replace(cuanto, en_km=False).texto() + (f" {_NOMBRE_ESTILO[estilo]}" if estilo else "")


def _serie_dicha(grupo: Mapping[str, Any]) -> str:
    """Unit 173: «8×100 m crol (20" rec)», or «4×200 m crol» when its rest waits for the lap button."""
    veces, hijos = grupo.get("numberOfIterations"), list(grupo.get("workoutSteps") or [])
    if (not isinstance(veces, int) or veces < 1 or len(hijos) != 2
            or any(h.get("type") != "ExecutableStepDTO" for h in hijos)
            or [_tipo_de(h) for h in hijos] != ["interval", "rest"]):
        raise _NoSeDice("repeat")
    texto = f"{veces}×{_nado_dicho(hijos[0])}"
    if (hijos[1].get("endCondition") or {}).get("conditionTypeKey") == "lap.button":
        return texto
    cuanto = _cuanto_de(hijos[1])
    if cuanto.fin != "time":
        raise _NoSeDice("rest")
    return f"{texto} ({cuanto.texto()} rec)"


def _bloques_dichos(pasos: list[Mapping[str, Any]], *, por_sitio: bool = True, nado: bool = False) -> list[str]:
    """One line per step, as the coach writes them; a label only where the place of the line would say another
    type (`_bloques`: the first of several is the warm-up, the last the cool-down — never in the session of a
    strategy, `por_sitio=False`, unit 134). A swim (unit 173, `nado`) says its labels always, after the metres, as
    the coach writes them: «300 m calentamiento»."""
    salida = []
    for i, paso in enumerate(pasos):
        if paso.get("type") == "RepeatGroupDTO":
            salida.append(_serie_dicha(paso) if nado else _repeticion_dicha(paso))
            continue
        if nado:
            sitio = ("warmup" if len(pasos) > 1 and i == 0 else
                     "cooldown" if len(pasos) > 1 and i == len(pasos) - 1 else "interval")
            etiqueta = {"warmup": " calentamiento", "cooldown": " vuelta a la calma", "interval": ""}
            tipo = _tipo_de(paso)
            if paso.get("type") != "ExecutableStepDTO" or tipo not in etiqueta or (tipo == "interval" and sitio != "interval"):
                raise _NoSeDice(tipo)
            salida.append(_nado_dicho(paso) + etiqueta[tipo])
            continue
        if paso.get("type") != "ExecutableStepDTO":
            raise _NoSeDice(str(paso.get("type")))
        tipo, cuanto, objetivo = _tipo_de(paso), _cuanto_de(paso), _objetivo_de(paso)
        if tipo == "recovery":
            if objetivo is not None:
                raise _NoSeDice("recovery with a pace")
            salida.append(f"{cuanto.texto()} rec")
            continue
        sitio = ("warmup" if por_sitio and len(pasos) > 1 and i == 0 else
                 "cooldown" if por_sitio and len(pasos) > 1 and i == len(pasos) - 1 else "interval")
        etiquetas = {"warmup": "calentamiento ", "cooldown": "vuelta a la calma ", sitio: ""}
        if tipo not in etiquetas:  # an interval where its place says warm-up or cool-down; another type
            raise _NoSeDice(tipo)
        cola = f" {_objetivo_dicho(objetivo)}" if objetivo else (" suave" if tipo in ("warmup", "cooldown") else "")
        salida.append(f"{etiquetas[tipo]}{cuanto.texto()}{cola}")
    return salida


def _firma(entreno: Mapping[str, Any]) -> list[tuple]:
    """What makes two workouts the same for the watch: type, end and target (pace in s/km, watts or ppm) of each step,
    in order."""
    def una(p: Mapping[str, Any]) -> tuple:
        if p.get("type") == "RepeatGroupDTO":
            return ("repeat", p.get("numberOfIterations"), tuple(una(h) for h in p.get("workoutSteps") or []))
        fin = (p.get("endCondition") or {}).get("conditionTypeKey")
        objetivo = _objetivo_de(p)
        firma = (_tipo_de(p), fin, round(float(p.get("endConditionValue") or 0)), objetivo.firma() if objetivo else None)
        # unit 173: the stroke of a swim; Garmin gives every step of a run «strokeTypeId 0», which says nothing
        estilo = (p.get("strokeType") or {}).get("strokeTypeId") or None
        return (*firma, estilo) if estilo else firma
    return [una(p) for s in entreno.get("workoutSegments") or [] for p in s.get("workoutSteps") or []]


def de_garmin(entreno: Mapping[str, Any]) -> tuple[str, list[str]]:
    """The title and the blocks of a session for a workout of Garmin Connect (the inverse of `a_garmin`): a running
    workout whose steps the text can say comes back as the coach writes it («15' a 5:45», «4×1 km a 4:10 (2' rec)»),
    and only if sending it again gives the same workout; a cycling one too (unit 172: «4×8' a 220-240 W (3' rec)»,
    «3×10' pulso 150-160 (5' rec)»). Anything else (another sport, a target the text cannot say, the lap button): its
    duration and Garmin's description as it is, one block per line."""
    titulo = " ".join(str(entreno.get("workoutName") or "").split()) or "Entreno de Garmin"
    segmentos = list(entreno.get("workoutSegments") or [])
    cual = {"running": "carrera", "cycling": "bici", "swimming": "natacion"}.get(
        str((entreno.get("sportType") or {}).get("sportTypeKey")))
    if cual is not None and len(segmentos) == 1:
        try:
            bloques = _bloques_dichos(list(segmentos[0].get("workoutSteps") or []),
                                      por_sitio=not titulo.endswith(SUFIJO_TITULO), nado=cual == "natacion")
            de_nuevo = a_garmin({"titulo": titulo, "bloques": bloques, "deporte": cual})
            if bloques and _firma(de_nuevo) == _firma(entreno):
                return titulo, bloques
        except (_NoSeDice, NoTraducible, TypeError, ValueError):
            pass
    bloques = []
    segundos = entreno.get("estimatedDurationInSecs")
    if isinstance(segundos, (int, float)) and segundos > 0:
        bloques.append(_Cuanto("time", round(segundos)).texto())
    descripcion = str(entreno.get("description") or "").strip()
    if descripcion and descripcion != DESDE_TRIDATA:
        bloques += [linea.strip() for linea in descripcion.splitlines() if linea.strip()]
    return titulo, bloques


# -- the same as a FIT file (R-159) ------------------------------------------------------------------------------

_FIT_EPOCA = datetime(1989, 12, 31, tzinfo=timezone.utc)
_NADA32 = 0xFFFFFFFF
_INTENSIDAD = {"interval": 0, "recovery": 4, "warmup": 2, "cooldown": 3}
_CRC = (0x0000, 0xCC01, 0xD801, 0x1400, 0xF001, 0x3C00, 0x2800, 0xE401,
        0xA001, 0x6C00, 0x7800, 0xB401, 0x5000, 0x9C01, 0x8801, 0x4400)
# (field, size, base type) of each message, as the FIT profile numbers them
_DEF_FICHERO = ((0, 1, 0x00), (1, 2, 0x84), (2, 2, 0x84), (3, 4, 0x8C), (4, 4, 0x86))
_DEF_PASO = ((254, 2, 0x84), (1, 1, 0x00), (2, 4, 0x86), (3, 1, 0x00), (4, 4, 0x86), (5, 4, 0x86), (6, 4, 0x86),
             (7, 1, 0x00))


def _crc(datos: bytes) -> int:
    crc = 0
    for byte in datos:
        for nibble in (byte & 0xF, byte >> 4):
            tmp = _CRC[crc & 0xF]
            crc = ((crc >> 4) & 0x0FFF) ^ tmp ^ _CRC[nibble]
    return crc


def _definicion(local: int, global_: int, campos: tuple[tuple[int, int, int], ...]) -> bytes:
    return (bytes([0x40 | local, 0, 0]) + struct.pack("<HB", global_, len(campos))
            + b"".join(bytes(c) for c in campos))


def _paso_fit(indice: int, tipo: str, cuanto: _Cuanto, ritmo: tuple[int, int] | None) -> bytes:
    duracion, valor = (0, round(cuanto.valor * 1000)) if cuanto.fin == "time" else (1, round(cuanto.valor * 100))
    if ritmo:  # speed, custom range in mm/s
        objetivo, bajo, alto = 0, round(1000 / ritmo[1] * 1000), round(1000 / ritmo[0] * 1000)
    else:
        objetivo, bajo, alto = 2, _NADA32, _NADA32  # open
    return b"\x01" + struct.pack("<HBIBIIIB", indice, duracion, valor, objetivo, 0, bajo, alto, _INTENSIDAD[tipo])


_NOMBRE_DEPORTE = {"bici": "bici", "natacion": "natación", "fuerza": "gimnasio"}


def sin_fichero(sesion: Mapping[str, Any]) -> str | None:
    """Unit 172 (R-159, R7): why a session that is not a run cannot be downloaded as a file, with its blocks; None for
    a run. Unit 173 (R11): it says which sport it is."""
    cual = deporte(sesion)
    if cual == "carrera":
        return None
    bloques = " · ".join(str(b) for b in sesion.get("bloques") or []) or "sin bloques"
    return (f"Esa sesión es de {_NOMBRE_DEPORTE.get(cual, cual)} y no se puede bajar como fichero: el fichero solo se "
            f"puede bajar de sesiones de carrera a pie. Sus bloques: {bloques}")


def fit_local(sesion: Mapping[str, Any]) -> bytes:
    """The session as a FIT workout file (file_id, workout and its workout_steps), made here without Garmin. Only a run
    (unit 172): anything else is NoTraducible saying so, with its blocks."""
    motivo = sin_fichero(sesion)
    if motivo is not None:
        raise NoTraducible(motivo)
    pasos: list[bytes] = []
    for tipo, b in _bloques(sesion):
        if tipo != "repeat":
            pasos.append(_paso_fit(len(pasos), tipo, b.cuanto, b.ritmo))
            continue
        desde = len(pasos)
        pasos.append(_paso_fit(len(pasos), "interval", b.cuanto, b.ritmo))
        if b.recuperacion:
            pasos.append(_paso_fit(len(pasos), "recovery", b.recuperacion, b.ritmo_rec))
        # repeat_until_steps_cmplt: from step `desde`, `veces` times
        pasos.append(b"\x01" + struct.pack("<HBIBIIIB", len(pasos), 6, desde, 2, b.veces or 1, _NADA32, _NADA32, 0))
    dia = date.fromisoformat(str(sesion["fecha"]))
    creado = int((datetime(dia.year, dia.month, dia.day, tzinfo=timezone.utc) - _FIT_EPOCA).total_seconds())
    nombre = str(sesion["titulo"]).encode("utf-8")[:47] + b"\0"
    datos = (_definicion(0, 0, _DEF_FICHERO) + b"\x00" + struct.pack("<BHHII", 5, 255, 0, 1, creado)
             + _definicion(1, 26, ((4, 1, 0x00), (6, 2, 0x84), (8, len(nombre), 0x07)))
             + b"\x01" + struct.pack("<BH", 1, len(pasos)) + nombre
             + _definicion(1, 27, _DEF_PASO) + b"".join(pasos))
    cabecera = struct.pack("<BBHI4s", 14, 0x20, 2132, len(datos), b".FIT")
    cabecera += struct.pack("<H", _crc(cabecera))
    fichero = cabecera + datos
    return fichero + struct.pack("<H", _crc(fichero))


# -- to Garmin Connect -------------------------------------------------------------------------------------------

def cliente_garmin(entorno: Mapping[str, str] | None = None) -> GarminClient:
    """A logged-in `GarminClient` with GARMIN_EMAIL / GARMIN_PASSWORD (the same way as the daily sync, G-58)."""
    entorno = os.environ if entorno is None else entorno
    email, password = entorno.get("GARMIN_EMAIL"), entorno.get("GARMIN_PASSWORD")
    if not email or not password:
        raise SinCredenciales("GARMIN_EMAIL / GARMIN_PASSWORD are missing")
    cliente = GarminClient(email, password)
    cliente.login()
    return cliente


def _no_llega(exc: Exception, generico: str) -> GarminNoLlega:
    """What Garmin failing is, in the athlete's words (R-159)."""
    if isinstance(exc, SinCredenciales):
        return GarminNoLlega("faltan tus datos de Garmin (GARMIN_EMAIL y GARMIN_PASSWORD en .env)")
    if isinstance(exc, GarminRateLimitError):
        return GarminNoLlega("Garmin está limitando las peticiones (429): inténtalo más tarde")
    if isinstance(exc, GarminAuthError):
        return GarminNoLlega("no he podido entrar en tu Garmin Connect")
    log.warning("Garmin did not answer (%s)", type(exc).__name__)
    return GarminNoLlega(generico)


def _quitar_viejo(cliente: Any, sesion: Mapping[str, Any]) -> bool:
    """Unschedules and deletes what was sent of that session; whether there was anything."""
    viejo_programado, viejo = sesion.get("garmin_schedule_id"), sesion.get("garmin_workout_id")
    if viejo_programado:
        cliente.quitar_programado(int(viejo_programado))
    if viejo:
        cliente.borrar_entreno(int(viejo))
    return bool(viejo or viejo_programado)


def quitar(sesion: Mapping[str, Any], conectar: Callable[[], Any]) -> None:
    """Removes from Garmin Connect what was sent of that session (`garmin_schedule_id`, `garmin_workout_id`): never
    sent, Garmin is not called. GarminNoLlega, saying why, if Garmin fails (unit 067, R-206)."""
    if not (sesion.get("garmin_schedule_id") or sesion.get("garmin_workout_id")):
        return
    try:
        _quitar_viejo(conectar(), sesion)
    except Exception as exc:  # noqa: BLE001 - whatever it is, the session is deleted and the warning says it
        raise _no_llega(exc, "Garmin no responde") from None


def mandar(sesion: Mapping[str, Any], conectar: Callable[[], Any],
           al_quitar: Callable[[], None] | None = None, zonas: ZonasDelDia | None = None,
           piscina_m: int = PISCINA_M) -> tuple[int, int]:
    """Uploads the session and schedules it on its day: (workoutId, workoutScheduleId).

    If it had been sent (`garmin_workout_id`, `garmin_schedule_id`), the old one is unscheduled and deleted first and
    `al_quitar()` is called (R-160). NoTraducible before connecting; GarminNoLlega if Garmin fails (R-159). A swim
    (unit 173) goes in a pool of `piscina_m` metres (the one of Ajustes on its day, given by who sends it).
    """
    entreno = a_garmin(sesion, zonas, piscina_m)
    dia = date.fromisoformat(str(sesion["fecha"]))
    try:
        cliente = conectar()
        if _quitar_viejo(cliente, sesion) and al_quitar is not None:
            al_quitar()
        workout_id = cliente.subir_entreno(entreno)
        try:
            schedule_id = cliente.programar(workout_id, dia)
        except Exception:
            try:  # never a workout left in the library without its day
                cliente.borrar_entreno(workout_id)
            except Exception:  # noqa: BLE001 - the first error is the one that is said
                log.warning("could not delete the workout that was not scheduled")
            raise
    except Exception as exc:  # noqa: BLE001 - refused, no connection: the card says it and offers the file
        raise _no_llega(exc, "Garmin no la ha aceptado o no responde") from None
    return workout_id, schedule_id


__all__ = ["PISCINA_M", "GarminNoLlega", "NoTraducible", "SinCredenciales", "a_garmin", "cliente_garmin", "de_garmin",
           "deporte", "deporte_de_sesion", "duracion", "fit_local", "lineas", "mandar", "quitar", "sin_fichero", "zonas_bici"]
