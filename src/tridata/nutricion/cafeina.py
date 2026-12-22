"""Unit 185 (REC-94 of `apuntar-comida`, R-570..R-573): the caffeine of each day of the last 4, 8 or 12 weeks.

One row per day, from the first day with caffeine logged or the start of the weeks (the later of the two) up to today,
never a day to come (the gels planned for a race do not come out). Each day its mg of coffee and of gels, worked out
by `suplementacion.resumen_dia` itself, so they are the same as the block of that day (R-318): the mg of a gel is
already its total (× the number). A day without anything is 0, with no gap, and counts in the mean (R-571). The mean
is of the full days shown (today is not over: it is in its column, not in the mean, R-572), for everything, coffee
and gels (R-573). Read only: nothing is created or written.
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from .suplementacion import Suplementacion, resumen_dia

SEMANAS = (4, 8, 12)
SEMANAS_POR_DEFECTO = 4


def _primer_dia(db_path: Path, hoy: date) -> date | None:
    """The first day up to `hoy` with a coffee or a gel with its mg; None without any (or without the table yet)."""
    if not db_path.is_file():
        return None
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'toma_suplemento'").fetchone():
            return None
        fila = conn.execute("SELECT MIN(dia) FROM toma_suplemento WHERE que IN ('cafe', 'gel') AND mg IS NOT NULL "
                            "AND dia <= ?", (hoy.isoformat(),)).fetchone()
    finally:
        conn.close()
    return date.fromisoformat(fila[0]) if fila and fila[0] else None


def _media(valores: list[float | int]) -> float | None:
    return round(sum(valores) / len(valores), 1) if valores else None


def cafeina_por_dia(suplementacion: Suplementacion, hoy: date, semanas: int = SEMANAS_POR_DEFECTO) -> dict[str, Any]:
    """{desde, hasta, semanas, dias: [{dia, cafe_mg, geles_mg}], media: {todo, cafe, geles}, dias_completos}.

    `dias` is empty without any caffeine logged up to `hoy`; each mean is None without a full day (only today).
    `semanas` other than 4, 8 or 12 is a `ValueError`.
    """
    if semanas not in SEMANAS:
        raise ValueError("las semanas tienen que ser 4, 8 o 12")
    inicio = hoy - timedelta(days=7 * semanas - 1)
    primero = _primer_dia(Path(suplementacion._db_path), hoy)
    desde = max(inicio, primero) if primero else hoy
    dias: list[dict[str, Any]] = []
    if primero is not None:
        dia = desde
        while dia <= hoy:
            resumen = resumen_dia(suplementacion.tomas_del_dia(dia), None)
            geles = resumen.get("cafeina_geles_mg", 0)
            cafe = resumen.get("cafeina_cafe_mg", resumen["cafeina_mg"])
            dias.append({"dia": dia.isoformat(), "cafe_mg": cafe, "geles_mg": geles})
            dia += timedelta(days=1)
    completos = [d for d in dias if d["dia"] < hoy.isoformat()]
    return {
        "desde": desde.isoformat(), "hasta": hoy.isoformat(), "semanas": semanas, "dias": dias,
        "media": {"todo": _media([d["cafe_mg"] + d["geles_mg"] for d in completos]),
                  "cafe": _media([d["cafe_mg"] for d in completos]),
                  "geles": _media([d["geles_mg"] for d in completos])},
        "dias_completos": len(completos)}


__all__ = ["SEMANAS", "SEMANAS_POR_DEFECTO", "cafeina_por_dia"]
