"""Unit 130 (R-405, C-511): how a session of the plan is read, its blocks grouped and its strip of colours by zone.

Used by Fitness › Plan, by Hoy and, through `web/plan.py`, by the short names of the plan and the coach's context.
Unit 191: moved here from `web/plan.py`.
"""
from __future__ import annotations

import re
from typing import Any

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
