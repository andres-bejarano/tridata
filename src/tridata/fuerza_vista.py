"""What the screens of strength show (unit 162, REC-81 of `apuntar-fuerza`: R-470, R-475, R-476, R-499, R-500, G-90).

Pure rules over what `fuerza.py` reads (that module is not touched): the «carga» of an exercise one time (its heaviest
series in kg; at body weight, its best series in reps), its volume (reps × kg of the series with kg), the label against
the time before (R9: récord, sube, igual, baja, primera vez, no lo hice), the figures of a session, the progression of
one exercise (R6/R7), and the month and the week of the computer (R10). Every number is written with a decimal comma
(«62,5»), as `fuerza.py` writes them.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .fuerza import normal, texto_series

EPS = 1e-9
MINI = 6  # the mini chart of the computer: the last 6 times
DIAS_MES = 30
SEMANA_CORTA = ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")
SEMANA_LARGA = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre")
AVISO_REPS = "A peso corporal se sigue por repeticiones: tu mejor serie"
AVISO_UNA = "Aún hay una sola vez: la gráfica sale desde la segunda."
MENOS = "−"


def cifra(x: float | int) -> str:
    """62.5 → «62,5»; 60.0 → «60»."""
    if abs(float(x) - round(float(x))) < EPS:
        return str(int(round(float(x))))
    return f"{float(x):.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _valor(x: float) -> float | int:
    return int(round(x)) if abs(x - round(x)) < EPS else x


def _dia(valor: date | str) -> date:
    return valor if isinstance(valor, date) else date.fromisoformat(str(valor))


def fecha_corta(dia: date | str) -> str:
    """«Vie 11/12»."""
    d = _dia(dia)
    return f"{SEMANA_CORTA[d.weekday()]} {d.day}/{d.month}"


def dia_largo(dia: date | str) -> str:
    """«Viernes 11 de diciembre»."""
    d = _dia(dia)
    return f"{SEMANA_LARGA[d.weekday()]} {d.day} de {MESES[d.month - 1]}"


def dia_corto(dia: date | str) -> str:
    """«lunes 7»."""
    d = _dia(dia)
    return f"{SEMANA_LARGA[d.weekday()].lower()} {d.day}"


# -- one exercise ----------------------------------------------------------------------------------------------------

def carga(ej: dict[str, Any]) -> dict[str, Any] | None:
    """The heaviest series in kg, or the best series in reps at body weight; None when it was not done."""
    if ej.get("no_hecho") or not ej.get("series"):
        return None
    if ej.get("peso_corporal") or all(s.get("kg") is None for s in ej["series"]):
        valor: float = max(int(s["reps"]) for s in ej["series"])
        unidad = "reps"
    else:
        valor = max(float(s["kg"]) for s in ej["series"] if s.get("kg") is not None)
        unidad = "kg"
    return {"valor": _valor(valor), "unidad": unidad, "texto": cifra(valor)}


def volumen_kg(ej: dict[str, Any]) -> float:
    """Reps × kg of the series with kg (body weight does not add)."""
    if ej.get("no_hecho"):
        return 0
    return _valor(sum(int(s["reps"]) * float(s["kg"]) for s in ej.get("series") or [] if s.get("kg") is not None))


def texto_volumen(kg: float) -> dict[str, str]:
    """«820 kg», «6,2 t», «2,0 t» (in tonnes, always one decimal, as the mockup)."""
    if kg >= 1000:
        return {"valor": f"{kg / 1000:.1f}".replace(".", ","), "unidad": "t"}
    return {"valor": cifra(round(kg)), "unidad": "kg"}


def partes_series(ej: dict[str, Any]) -> tuple[str, str]:
    """(«4 × 8», «60 kg»), («10 / 8 / 6», «40 / 45 / 50 kg»), («7 / 6 / 5», «peso corporal»), («», «no lo hice»)."""
    if ej.get("no_hecho"):
        return "", "no lo hice"
    series, _, kg = texto_series(ej).partition(" · ")
    return series, kg


def texto_series_completo(vez: dict[str, Any]) -> str:
    """«7 / 6 / 5 · peso corporal» of one time of `progresion`."""
    return f"{vez['series_texto']} · {vez['kg_texto']}" if vez["series_texto"] else vez["kg_texto"]


def corto(ej: dict[str, Any]) -> str | None:
    """«4 × 8 · 60» (the reminder «‹ última»); None when it was not done."""
    if ej.get("no_hecho"):
        return None
    texto = texto_series(ej)
    return texto[:-3] if texto.endswith(" kg") else texto


def _delta(diferencia: float, unidad: str) -> str:
    signo = "+" if diferencia > 0 else MENOS
    if unidad == "reps":
        n = int(round(abs(diferencia)))
        return f"{signo}{n} {'rep' if n == 1 else 'reps'}"
    return f"{signo}{cifra(abs(diferencia))} kg"


def _cargas(anteriores: list[dict[str, Any]], unidad: str) -> list[float]:
    salida = []
    for a in anteriores:
        c = carga(a)
        if c is not None and c["unidad"] == unidad:
            salida.append(float(c["valor"]))
    return salida


def comparar(ej: dict[str, Any], anteriores: list[dict[str, Any]]) -> dict[str, str]:
    """R9: the label against the time before (`anteriores` newest first; the «no lo hice» do not count)."""
    c = carga(ej)
    if c is None:
        return {"tipo": "no_hecho", "texto": "no lo hice"}
    previas = _cargas(anteriores, c["unidad"])
    if not previas:
        return {"tipo": "primera", "texto": "primera vez"}
    valor = float(c["valor"])
    if valor > max(previas) + EPS:
        return {"tipo": "record", "texto": "récord"}
    diferencia = valor - previas[0]
    if abs(diferencia) < EPS:
        return {"tipo": "igual", "texto": "igual"}
    return {"tipo": "sube" if diferencia > 0 else "baja", "texto": _delta(diferencia, c["unidad"])}


def mini(ej: dict[str, Any], anteriores: list[dict[str, Any]]) -> dict[str, Any] | None:
    """R10: the loads of the last 6 times up to this one, old → new, and which one is the best."""
    c = carga(ej)
    if c is None:
        return None
    puntos = [_valor(x) for x in reversed(_cargas(anteriores, c["unidad"])[:MINI - 1])] + [c["valor"]]
    mejor = max(puntos)
    return {"puntos": puntos, "unidad": c["unidad"],
            "record": max(i for i, x in enumerate(puntos) if x == mejor) if len(puntos) > 1 else None}


def anteriores(registros: list[dict[str, Any]], nombre: str, dia: str, registro_id: int | None) -> list[dict[str, Any]]:
    """The times of `nombre` (unified, G-90) before that session (by day, then by record), newest first, each with
    its `dia`; the «no lo hice» included."""
    clave = normal(nombre)
    tope = (dia, registro_id if registro_id is not None else float("inf"))
    salida: list[dict[str, Any]] = []
    for r in sorted(registros, key=lambda r: (r["dia"], r["id"]), reverse=True):
        if (r["dia"], r["id"]) >= tope:
            continue
        salida.extend({"dia": r["dia"], **e} for e in r["ejercicios"] if normal(e["nombre"]) == clave)
    return salida


def cifras(registro: dict[str, Any]) -> dict[str, Any]:
    """Series, volume, done / written down of one session."""
    ejercicios = registro.get("ejercicios") or []
    hechos = [e for e in ejercicios if not e.get("no_hecho")]
    volumen = _valor(sum(volumen_kg(e) for e in hechos))
    return {"series": sum(len(e["series"]) for e in hechos), "volumen_kg": volumen, "volumen": texto_volumen(volumen),
            "hechos": len(hechos), "apuntados": len(ejercicios)}


# -- R6 / R7: the progression ----------------------------------------------------------------------------------------

def _periodo(dias: int) -> str:
    if dias < 14:
        return f"{dias} {'día' if dias == 1 else 'días'}"
    return f"{round(dias / 7)} semanas"


def progresion(ultimas: list[dict[str, Any]]) -> dict[str, Any] | None:
    """R6/R7 from `fuerza.ultimas_sin_crear` (newest first, up to 10, only the times done): the points of the chart
    old → new, the last times new → old, the best and the change since the first point; None without any time."""
    hechas = [u for u in ultimas if carga(u) is not None]
    if not hechas:
        return None
    ultima = carga(hechas[0]) or {}
    unidad = ultima["unidad"]
    veces = [u for u in hechas if (carga(u) or {}).get("unidad") == unidad]

    def vez(u: dict[str, Any]) -> dict[str, Any]:
        series, kg = partes_series(u)
        c = carga(u) or {}
        return {"dia": u["dia"], "fecha": fecha_corta(u["dia"]), "valor": c["valor"], "texto": c["texto"],
                "volumen_kg": volumen_kg(u), "volumen": texto_volumen(volumen_kg(u)), "series_texto": series,
                "kg_texto": kg}

    puntos = [vez(u) for u in reversed(veces)]
    mejor = max(p["valor"] for p in puntos)
    indice = max(i for i, p in enumerate(puntos) if p["valor"] == mejor)
    nombre_unidad = "kg" if unidad == "kg" else "reps"
    cambio = None
    if len(puntos) >= 2:
        diferencia = float(puntos[-1]["valor"]) - float(puntos[0]["valor"])
        dias = (_dia(puntos[-1]["dia"]) - _dia(puntos[0]["dia"])).days
        if abs(diferencia) < EPS:
            cambio = {"tipo": "igual", "texto": f"igual en {_periodo(dias)}"}
        else:
            cambio = {"tipo": "sube" if diferencia > 0 else "baja",
                      "texto": f"{_delta(diferencia, unidad)} en {_periodo(dias)}"}
    return {"nombre": hechas[0]["nombre"], "unidad": unidad, "puntos": puntos,
            "ultimas": [vez(u) for u in hechas], "ultima": ultima,
            "record": {"indice": indice, "valor": mejor, "texto": f"{cifra(mejor)} {nombre_unidad}"},
            "cambio": cambio, "grafica": len(puntos) >= 2,
            "aviso": AVISO_REPS if unidad == "reps" else (AVISO_UNA if len(puntos) == 1 else None)}


# -- R10: the month and the week -------------------------------------------------------------------------------------

def _nota_corta(nota: str | None) -> str:
    if not nota:
        return "sin hacer"
    return nota if len(nota) <= 16 else nota.split()[-1]


def _etiqueta_mes(primera: float, ultima: float, unidad: str) -> dict[str, str]:
    diferencia = ultima - primera
    if unidad == "reps" or primera <= 0:
        if abs(diferencia) < EPS:
            return {"tipo": "igual", "texto": "estancado"}
        return {"tipo": "sube" if diferencia > 0 else "baja", "texto": _delta(diferencia, unidad)}
    pct = round(diferencia / primera * 100)
    if pct == 0:
        return {"tipo": "igual", "texto": "estancado"}
    return {"tipo": "sube" if pct > 0 else "baja", "texto": f"{'+' if pct > 0 else MENOS}{abs(pct)} %"}


def mes(registros: list[dict[str, Any]], hoy: date) -> list[dict[str, Any]]:
    """R10 «Cómo vas este mes»: each exercise of the last 30 days, its first → last load with its label, or how many
    sessions in a row it was skipped (with its short note). The most recent first."""
    desde = (hoy - timedelta(days=DIAS_MES - 1)).isoformat()
    grupos: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    nombres: dict[str, str] = {}
    for r in sorted(registros, key=lambda r: (r["dia"], r["id"]), reverse=True):
        if not desde <= r["dia"] <= hoy.isoformat():
            continue
        for e in r["ejercicios"]:
            clave = normal(e["nombre"])
            nombres.setdefault(clave, e["nombre"])
            grupos.setdefault(clave, []).append((r["dia"], e))
    salida = []
    for clave, veces in grupos.items():
        nombre = nombres[clave]
        if veces[0][1].get("no_hecho"):
            n = 0
            for _, e in veces:
                if not e.get("no_hecho"):
                    break
                n += 1
            salida.append({"nombre": nombre, "texto": f"{n} {'sesión' if n == 1 else 'sesiones'} sin hacer",
                           "etiqueta": {"tipo": "baja", "texto": _nota_corta(veces[0][1].get("nota"))}})
            continue
        ultima = carga(veces[0][1]) or {"unidad": "kg"}
        cargas = _cargas([e for _, e in veces], ultima["unidad"])
        unidad = ultima["unidad"]
        if len(cargas) == 1:
            salida.append({"nombre": nombre, "texto": f"{cifra(cargas[0])} {unidad}",
                           "etiqueta": {"tipo": "igual", "texto": "una vez"}})
            continue
        salida.append({"nombre": nombre, "texto": f"{cifra(cargas[-1])} → {cifra(cargas[0])} {unidad}",
                       "etiqueta": _etiqueta_mes(cargas[-1], cargas[0], unidad)})
    return salida


def semana(registros: list[dict[str, Any]], previstas: int, hoy: date) -> dict[str, Any]:
    """R10 «Esta semana»: the sessions of strength written down this week (Monday to Sunday) against those of the
    plan, and their volume."""
    lunes = hoy - timedelta(days=hoy.weekday())
    domingo = lunes + timedelta(days=6)
    de_la_semana = [r for r in registros if lunes.isoformat() <= r["dia"] <= domingo.isoformat()
                    and any(not e.get("no_hecho") for e in r["ejercicios"])]
    volumen = _valor(sum(cifras(r)["volumen_kg"] for r in de_la_semana))
    n = len(de_la_semana)
    if not previstas:
        texto = "Sin sesiones de gimnasio en el plan esta semana."
    elif n >= previstas:
        texto = f"Las {previstas} del plan, hechas y apuntadas."
    else:
        texto = f"{n} de {previstas} del plan apuntadas."
    return {"sesiones": n, "previstas": previstas, "volumen_kg": volumen, "volumen": texto_volumen(volumen),
            "texto": texto}


__all__ = ["anteriores", "carga", "cifra", "cifras", "comparar", "corto", "dia_corto", "dia_largo", "fecha_corta",
           "mes", "mini", "partes_series", "progresion", "semana", "texto_series_completo", "texto_volumen",
           "volumen_kg"]
