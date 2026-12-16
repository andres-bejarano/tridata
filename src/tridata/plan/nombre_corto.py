"""Unit 160 (REC-84 of `ver-dia-movil`, R-490, R-491, G-92): the short name of a session of the plan, for the week of
Hoy. Pure: no I/O, nothing saved. The long title and the blocks of the session do not change anywhere.

G-92, in this order:
- a short name already set in the session (`nombre_corto`) wins (unit 166, R-494: the one the team saved with the
  «sí», `Planes.poner_nombre_corto`; here it is only read);
- the sport, `hoy._deporte_sesion` (the saved one, else its title as Google Calendar reads it; None = rest day):
  rest → «Rest»; swimming → «Swim»; strength or gym → «Gym»;
- running: the day of a race of the plan → «Race»; with series (repetitions «N×…», «rectas», «fartlek», «umbral» or
  «series» in its title or blocks) → «Series»; 75 min or more, or «tirada» in its title → «Long Run»; with a known
  duration or an easy word («rodaje», «suave», «social»…) → «Easy Run»; else «Run»;
- bike: with series → «Bike Series»; 2 h or more, or «larga» in its title → «Long Bike»; with a known duration or an
  easy word → «Easy Bike»; else «Bike».
The duration is the one given (`minutos`, the estimate of its blocks, the «~N′» of «Entreno de hoy · previsto»);
without it, the one of its title («1 h 40», «65 min», «60′»). The names are English always; never empty.

Unit 166: `nombre_en_hoy` is the one count of Hoy (the minutes of its blocks, the race day of its plan) shared by
`web/hoy_semana.py` and the card `plan_nombre_corto`, so the card shows as «antes» what Hoy shows.
"""
from __future__ import annotations

import re
from typing import Any

from ..calendario.sincronizar import _plano
from ..hoy import _deporte_sesion

LARGA_CARRERA_MIN = 75
LARGA_BICI_MIN = 120

_SERIES = re.compile(r"\d+\s*x\s*\d|\b(rectas?|fartlek|umbral|series?)\b")
_HORAS = re.compile(r"(?<![x\d])(\d+)\s*h\s*(\d{1,2})?\b")
_MINUTOS = re.compile(r"(?<![x\d.,:])(\d+)\s*(?:min\b|')")
_SUAVE = re.compile(r"\b(rodaje|suave|social|easy|trote|regenerativ[oa]|recuperacion|z1|z2|continuo|carrera)\b")
_SUAVE_BICI = re.compile(r"\b(suave|easy|rodillo|paseo|regenerativ[oa]|recuperacion|z1|z2|bici)\b")


def _texto(texto: str) -> str:
    """Lowercase without accents, «×» as «x» and the primes as «'» (`_plano` alone drops them)."""
    return _plano(texto.replace("×", "x").replace("″", "''").replace("′", "'").replace("’", "'"))


def minutos_del_titulo(titulo: str) -> int | None:
    """«1 h 40» → 100, «2 h» → 120, «65 min» → 65, «60′» → 60; None without a duration (a repetition «4×5′» is not)."""
    plano = _texto(titulo)
    horas = _HORAS.search(plano)
    if horas:
        return int(horas.group(1)) * 60 + int(horas.group(2) or 0)
    minutos = _MINUTOS.search(plano)
    return int(minutos.group(1)) if minutos else None


def nombre_corto(sesion: dict[str, Any], *, minutos: int | None = None, dia_de_carrera: bool = False) -> str:
    """G-92: the short name of `sesion` ({titulo, bloques, deporte, nombre_corto?})."""
    puesto = str(sesion.get("nombre_corto") or "").strip()
    if puesto:
        return puesto
    deporte = _deporte_sesion(sesion)
    if deporte is None:
        return "Rest"
    if deporte == "natacion":
        return "Swim"
    if deporte == "gimnasio":
        return "Gym"
    titulo = _texto(str(sesion.get("titulo") or ""))
    todo = " ".join([titulo, *(_texto(str(b)) for b in sesion.get("bloques") or [])])
    duracion = minutos if minutos else minutos_del_titulo(str(sesion.get("titulo") or ""))
    series = bool(_SERIES.search(todo))
    if deporte == "bici":
        if series:
            return "Bike Series"
        if (duracion or 0) >= LARGA_BICI_MIN or re.search(r"\blarga\b", titulo):
            return "Long Bike"
        return "Easy Bike" if duracion or _SUAVE_BICI.search(titulo) else "Bike"
    if dia_de_carrera:
        return "Race"
    if series:
        return "Series"
    if (duracion or 0) >= LARGA_CARRERA_MIN or re.search(r"\btirada\b", titulo):
        return "Long Run"
    return "Easy Run" if duracion or _SUAVE.search(titulo) else "Run"


def nombre_en_hoy(sesion: dict[str, Any], carreras: set[str] | frozenset[str] = frozenset(), *,
                  regla: bool = False) -> str:
    """The short name Hoy shows for `sesion` (`sesiones_garmin` / `sesion`): its minutes, the estimate of its blocks
    (`web/plan.py::lectura`, as «Entreno de hoy · previsto»), and «Race» on a day of `carreras` (ISO days of races of
    its plan). With `regla`, the one of the rule G-92 alone, the short name set left out (unit 166)."""
    from ..web.plan import lectura  # here: `web/plan.py` imports the plan, and the plan imports this

    leida = lectura(sesion.get("bloques") or [])
    minutos = round(sum(t["s"] for t in leida["tira"]) / 60) if leida["tira"] else None
    return nombre_corto({**sesion, "nombre_corto": None} if regla else sesion, minutos=minutos or None,
                        dia_de_carrera=sesion.get("fecha") in carreras)


__all__ = ["LARGA_BICI_MIN", "LARGA_CARRERA_MIN", "minutos_del_titulo", "nombre_corto", "nombre_en_hoy"]
