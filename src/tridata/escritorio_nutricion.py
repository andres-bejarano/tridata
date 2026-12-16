"""Unit 144 (REC-78 of `ver-fitness`, R-456..R-459, G-65, G-85): what TriData on the computer reads for «Nutrición».
Read only: it composes what the app already computes and stores nothing.

- **The period:** a week from Monday to Sunday («Semana»), or the 4 or 13 weeks that end in it («Mes», «3 meses»).
  `anterior` / `siguiente` are a day of the period before / after (none after the week of today).
- **The four figures (R1, R-456):** the balance of the Balance tab (`nutricion.balance.semanas`: the sum over the days
  that count, the mean a day of unit 014 and those days), the weight (the 7-day mean of the Peso tab at the end of the
  period, its change from the day before it, and the goal of Ajustes), the protein in g/kg a day (the mean of the days
  with a verdict of the card «Macros», `nutricion.macros`) and the hours of Garmin with the mean expenditure of the
  days that count.
- **The chart (R2, R-457):** by day, what was eaten (the app's `comido_kcal`) cut in protein, carbohydrates and fat —
  each food with its three macros adds its kcal in the share 4 · 4 · 9 of its grams; the rest, «sin macros» — the
  expenditure of the day (`fila_del_dia`) and its training by name of content (`fitness._contenidos`) or «Descanso».
  By weeks in «Mes» and «3 meses»: the mean a day over the days that count, and the mean weight of the week.
- **The day chosen (R3, R-458):** the two bars of the app (objective and eaten, with what is planned; and «now», with
  only what is done, `barra.real`), its macros against G-65 (`macros.del_dia`) and its meals by section with the hour
  of the section (the one put or the typical one), what they had and their kcal.
- **Food and training together (R4, R-459):** the sessions of the period of 75′ or more, or of the plan with reps, with
  the carbohydrates of the day before in g/kg, the kcal of the day, the drift of the HR (`escritorio._deriva`, G-85)
  and the fidelity to the plan (`fitness._analisis`); and one sentence that draws no conclusion under 6 rows.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from . import escritorio
from .fitness import NOMBRE_DEPORTE, _analisis, _contenidos, _vuelta, deporte_semana
from .movimiento import de_entreno
from .nutricion import macros
from .nutricion.balance import lunes_de, semana, semanas
from .nutricion.dia import FaltanAjustes, resumen_completo
from .nutricion.peso import media_7_dias
from .nutricion.registro import MACROS, SECCIONES, falta_macros

VISTAS = {"semana": 1, "mes": 4, "3m": 13}  # weeks shown
VISTA_POR_DEFECTO = "semana"
LARGA_S = 75 * 60  # R4: a session of 75′ or more
CORTE_HIDRATOS = 5  # g/kg the day before: the two groups of the sentence
POCAS = 6  # under this many rows the sentence draws no conclusion
DESCANSO = "Descanso"
SIN_ENTRENO = "sin entreno"  # a week without any
SIN_COMIDA = "sin comida apuntada"
SIN_SESIONES = "No hay sesiones de 75′ o más ni series del plan en este periodo."
FUTURO = "Un día que no ha llegado no se puede elegir."
KCAL = {"proteina_g": 4, "hidratos_g": 4, "grasa_g": 9}
NOMBRE_SECCION = {"desayuno": "Desayuno", "media_manana": "Media mañana", "comida": "Comida", "merienda": "Merienda",
                  "cena": "Cena", "carrera": "Nutrición en carrera", None: "Sin sección"}
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
          "noviembre", "diciembre")
_DIAS = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")

Resumen = Callable[[date], "dict | None"]
_CACHE: dict[tuple[str, str], tuple[Any, int | None]] = {}


def olvidar() -> None:
    """Empties the fidelities kept in memory (the tests start clean)."""
    _CACHE.clear()


@dataclass(frozen=True)
class Fuentes:
    """The repositories the app reads, over the same SQLite."""

    registro: Any
    pesos: Any
    ajustes: Any
    objetivos: Any
    cierres: Any
    store: Any
    planes: Any
    suplementacion: Any


def comprobar(vista: str) -> None:
    if vista not in VISTAS:
        raise ValueError("La vista es semana, mes o 3m.")


# -- words ----------------------------------------------------------------------------------------------------------

def texto_horas(segundos: float) -> str:
    """«2 h 15», «2 h» from an hour on; «45′» under it."""
    minutos = round(segundos / 60)
    if minutos < 60:
        return f"{minutos}′"
    h, m = divmod(minutos, 60)
    return f"{h} h {m:02d}" if m else f"{h} h"


def titulo(desde: date, hasta: date) -> str:
    """«Del 23 al 29 de noviembre», «Del 26 de octubre al 1 de noviembre»; the year only when it changes."""
    fin = f"{hasta.day} de {_MESES[hasta.month - 1]}"
    if desde.year != hasta.year:
        return f"Del {desde.day} de {_MESES[desde.month - 1]} de {desde.year} al {fin} de {hasta.year}"
    if desde.month != hasta.month:
        return f"Del {desde.day} de {_MESES[desde.month - 1]} al {fin}"
    return f"Del {desde.day} al {fin}"


def color_deriva(pct: float | None) -> str:
    """G-85: ≤ 5 % green, 5-10 % orange, > 10 % red; grey without a drift."""
    if pct is None:
        return "gris"
    return "verde" if pct <= 5 else "naranja" if pct <= 10 else "rojo"


# -- what was eaten, by macros ------------------------------------------------------------------------------------

def _comidos(apuntes: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """The foods that add to what was eaten (`margen.total_del_dia`): eaten, with kcal, not pending."""
    return [a for a in apuntes if a["estado"] == "comido" and not a["pendiente_cantidad"] and a["kcal"] is not None]


def reparto(apuntes: Iterable[Mapping[str, Any]]) -> dict[str, float]:
    """The kcal eaten in protein, carbohydrates, fat and «sin macros» (floats that add up to what was eaten)."""
    partes = {"proteina": 0.0, "hidratos": 0.0, "grasa": 0.0, "sin_macros": 0.0}
    for a in _comidos(apuntes):
        kcal = float(a["kcal"])
        de_macros = {k: float(a[k]) * KCAL[k] for k in MACROS if a.get(k) is not None}
        suma = sum(de_macros.values())
        if len(de_macros) < len(MACROS) or suma <= 0:
            partes["sin_macros"] += kcal
            continue
        for k, v in de_macros.items():
            partes[k.removesuffix("_g")] += kcal * v / suma
    return partes


def _enteras(partes: Mapping[str, float]) -> dict[str, int]:
    """Whole kcal that add up to the rounded total (the largest remainders get the missing ones)."""
    total = round(sum(partes.values()))
    bajas = {k: int(v) for k, v in partes.items()}
    falta = total - sum(bajas.values())
    for k in sorted(partes, key=lambda k: partes[k] - bajas[k], reverse=True)[:max(falta, 0)]:
        bajas[k] += 1
    return {f"{k}_kcal": v for k, v in bajas.items()}


# -- the training of each day ---------------------------------------------------------------------------------------

def _actividades(f: Fuentes, desde: date, hasta: date) -> list[dict]:
    if f.store is None or hasta < desde:
        return []
    lista = de_entreno(f.store, f.store.activities_between(desde, hasta), planes=f.planes)  # unit 164 (R-467)
    lista.sort(key=lambda a: (a["activity_date"], a.get("start_time_local") or "", a["activity_id"]))
    return lista


def _etiquetas(f: Fuentes, historial: Any, actividades: list[dict]) -> dict[str, str]:
    """`{activity_id: «Series 6×1 km» | «Bici 1 h 30»}`: the name by content; a bare sport, with its time."""
    if not actividades:
        return {}
    contenidos = _contenidos(f.store, historial, actividades)
    salida = {}
    for a in actividades:
        nombre = contenidos[a["activity_id"]]["nombre_contenido"]
        if nombre in NOMBRE_DEPORTE.values() and a.get("duration_seconds"):
            nombre = f"{nombre} {texto_horas(float(a['duration_seconds']))}"
        salida[a["activity_id"]] = nombre
    return salida


# -- the composition ------------------------------------------------------------------------------------------------

def resumidor(f: Fuentes, hoy: date) -> Resumen:
    """`fecha -> resumen_completo` (None without settings that day), each day once: the app's `_resumenes`."""
    hechos: dict[date, dict | None] = {}
    de_la_semana: dict = {}

    def resumen(fecha: date) -> dict | None:
        if fecha not in hechos:
            try:
                hechos[fecha] = resumen_completo(fecha, registro=f.registro, pesos=f.pesos, ajustes=f.ajustes,
                                                 objetivos=f.objetivos, store=f.store, cierres=f.cierres, hoy=hoy,
                                                 semanas=de_la_semana)
            except FaltanAjustes:
                hechos[fecha] = None
        return hechos[fecha]

    return resumen


def _media(valores: list[float]) -> float | None:
    return round(sum(valores) / len(valores), 1) if valores else None


def _cifras(f: Fuentes, hoy: date, inicio: date, fin: date, de_semanas: list[dict], filas: list[dict],
            dias_macros: Mapping[date, dict], actividades: list[dict]) -> dict[str, Any]:
    con_dias = [s for s in de_semanas if s["dias"]]
    dias = sum(s["dias"] for s in con_dias)
    media = (de_semanas[0]["balance_medio_kcal"] if len(de_semanas) == 1 else
             round(sum(s["balance_medio_kcal"] * s["dias"] for s in con_dias) / dias, 1) if dias else None)
    final = min(fin, hoy)
    pesos = f.pesos.entre(inicio - timedelta(days=13), final)
    al_final, al_empezar = media_7_dias(pesos, final), media_7_dias(pesos, inicio - timedelta(days=1))
    meta = f.ajustes.vigentes(hoy).objetivo_peso
    proteina = [d["proteina"]["g_kg"] for d in dias_macros.values()
                if inicio <= date.fromisoformat(d["fecha"]) <= fin and d["proteina"]["veredicto"] is not None]
    segundos = sum(float(a.get("duration_seconds") or 0) for a in actividades)
    return {
        "balance": {"kcal": round(sum(s["acumulado_kcal"] for s in de_semanas), 1), "media_kcal": media,
                    "dias": dias},
        "peso": {"kg": round(al_final.kg, 1) if al_final else None,
                 "cambio_kg": round(al_final.kg - al_empezar.kg, 1) if al_final and al_empezar else None,
                 "objetivo_kg": meta.kg if meta else None},
        "proteina": {"g_kg": _media(proteina), "dias": len(proteina), "objetivo_g_kg": list(macros.PROTEINA_G_KG),
                     "aviso": macros.AVISO_SIN_PESO if not proteina and al_final is None else None},
        "entreno": {"segundos": round(segundos), "texto": texto_horas(segundos) if segundos else "0 h",
                    "gasto_medio_kcal": _media([x["gasto_kcal"] for x in filas if x["cuenta"]])},
    }


def _columnas_dia(f: Fuentes, hoy: date, filas: list[dict], etiquetas: dict[str, str],
                  actividades: list[dict]) -> list[dict]:
    por_dia: dict[str, list[str]] = {}
    for a in actividades:
        por_dia.setdefault(a["activity_date"], []).append(etiquetas[a["activity_id"]])
    columnas = []
    for x in filas:
        dia = date.fromisoformat(x["dia"])
        futuro = dia > hoy
        comidos = [] if futuro else _comidos(f.registro.apuntes_del_dia(dia))
        columnas.append({
            "dia": x["dia"], "futuro": futuro, "elegible": not futuro, "cerrado": x["cuenta"],
            **_enteras(reparto(comidos)),
            "comido_kcal": x.get("comido_kcal", round(sum(float(a["kcal"]) for a in comidos), 1)),
            "gasto_kcal": None if futuro else x.get("gasto_kcal"),
            "sin_comida": not futuro and not comidos,
            "entreno": None if futuro else " + ".join(por_dia.get(x["dia"], [])) or DESCANSO,
        })
    return columnas


def _columnas_semana(f: Fuentes, hoy: date, de_semanas: list[dict], filas: list[dict],
                     actividades: list[dict]) -> list[dict]:
    columnas = []
    for s in de_semanas:
        cuentan = [x for x in filas if x["cuenta"] and s["desde"] <= x["dia"] <= s["hasta"]]
        partes = {"proteina": 0.0, "hidratos": 0.0, "grasa": 0.0, "sin_macros": 0.0}
        for x in cuentan:
            for k, v in reparto(f.registro.apuntes_del_dia(date.fromisoformat(x["dia"]))).items():
                partes[k] += v / len(cuentan)
        segundos = sum(float(a.get("duration_seconds") or 0) for a in actividades
                       if s["desde"] <= a["activity_date"] <= s["hasta"])
        lunes = date.fromisoformat(s["desde"])
        columnas.append({
            "dia": s["desde"], "desde": s["desde"], "hasta": s["hasta"], "futuro": lunes > hoy,
            "elegible": lunes <= hoy, "dias": len(cuentan), **_enteras(partes),
            "comido_kcal": s["comido_medio_kcal"] or 0, "gasto_kcal": s["gasto_medio_kcal"],
            "peso_kg": s["peso_medio_kg"], "sin_comida": not cuentan,
            "entreno": texto_horas(segundos) if segundos else SIN_ENTRENO if lunes <= hoy else None,
        })
    return columnas


def _dia_por_defecto(f: Fuentes, hoy: date, inicio: date, fin: date) -> date | None:
    """Today if it is in the period, else its last day with something eaten, else its last day that has come."""
    if inicio <= hoy <= fin:
        return hoy
    final = min(fin, hoy)
    dia = final
    while dia >= inicio:
        if _comidos(f.registro.apuntes_del_dia(dia)):
            return dia
        dia -= timedelta(days=1)
    return final if final >= inicio else None


def _comidas(f: Fuentes, dia: date, apuntes: list[dict]) -> list[dict]:
    horas = f.suplementacion.horas_del_dia(dia) if f.suplementacion is not None else {}
    visibles = [a for a in apuntes if a["estado"] in ("comido", "planeado")]
    secciones = []
    for seccion in (*SECCIONES, None):
        delas = [a for a in visibles if a.get("seccion") == seccion]
        if not delas:
            continue
        hora = horas.get(seccion) or {} if seccion is not None else {}
        secciones.append({
            "seccion": seccion, "nombre": NOMBRE_SECCION[seccion], "hora": hora.get("hora"),
            "aproximada": bool(hora.get("aproximada")),
            "kcal": round(sum(float(a["kcal"]) for a in delas if a["kcal"] is not None)),
            "alimentos": [{"nombre": a["nombre"], "kcal": None if a["kcal"] is None else round(a["kcal"]),
                           "sin_macros": falta_macros(a), "planeado": a["estado"] == "planeado"} for a in delas],
        })
    return secciones


def _dia(f: Fuentes, hoy: date, dia: date, resumen: Resumen, etiqueta: str | None) -> dict[str, Any]:
    r = resumen(dia)
    apuntes = f.registro.apuntes_del_dia(dia)
    m = macros._dias(f.registro, f.pesos, f.store, f.planes, dia, dia, hoy)[dia]
    grasa_min = macros.objetivo(m["kg"], m["horas"], m["kcal_con_macros"])["grasa"].get("g_min")
    sin_comida = not _comidos(apuntes)
    barra = (r or {}).get("barra") or {}
    real = barra.get("real")
    return {
        "fecha": dia.isoformat(), "titulo": f"{_DIAS[dia.weekday()]} {dia.day}", "etiqueta": etiqueta,
        "hoy": dia == hoy, "objetivo_kcal": barra.get("objetivo_kcal"), "comido_kcal": barra.get("comido_kcal"),
        "planeado_kcal": (r or {}).get("planeado_kcal", 0),
        "real": {"objetivo_kcal": real["objetivo_kcal"], "comido_kcal": real["comido_kcal"]} if real else None,
        "objetivo_texto": (r or {}).get("objetivo", {}).get("texto"),
        "sin_comida": sin_comida, "aviso": SIN_COMIDA if sin_comida else None,
        "macros": {**m, "grasa": {**m["grasa"], "objetivo_g_min": grasa_min}},
        "comidas": _comidas(f, dia, apuntes),
    }


# -- R4: food and training together ---------------------------------------------------------------------------------

def _con_reps(f: Fuentes, historial: Any, a: dict) -> bool:
    """A session of the plan with reps: its paired session has steps «Serie k» (as the 141 reads them)."""
    pasos = escritorio._pasos_del_plan(f.store, historial, a, escritorio._zonas_de(historial, a))
    return bool(pasos) and any(p.nombre.startswith("Serie ") for p in pasos or [])


def _fidelidad(f: Fuentes, historial: Any, a: dict) -> int | None:
    """The fidelity to the plan of the 124 (`fitness._analisis`), kept while its detail and its zones are the same."""
    ident = a["activity_id"]
    zonas = escritorio._zonas_de(historial, a)
    huella = (f.store.estado_detalle(ident), zonas)
    clave = (str(f.store.db_path), ident)
    guardado = _CACHE.get(clave)
    if guardado is not None and guardado[0] == huella:
        return guardado[1]
    detalle = f.store.leer_detalle(ident) if huella[0] == "traido" else None
    valor = None
    if detalle is not None:
        vueltas = [_vuelta(i, v, a.get("activity_type"), zonas) for i, v in enumerate(f.store.get_laps(ident), 1)]
        valor = _analisis(f.store, historial, a, detalle, vueltas, zonas)["fidelidad"]
    _CACHE[clave] = (huella, valor)
    return valor


def frase_cruce(filas: list[dict]) -> str:
    """One sentence that shows and never concludes with fewer than `POCAS` rows."""
    if not filas:
        return SIN_SESIONES
    medidas = [x for x in filas if x["hidratos_antes_g_kg"] is not None and x["deriva"] is not None]
    bajas = [x["deriva"] for x in medidas if x["hidratos_antes_g_kg"] < CORTE_HIDRATOS]
    altas = [x["deriva"] for x in medidas if x["hidratos_antes_g_kg"] >= CORTE_HIDRATOS]
    partes = []
    if bajas and altas:
        def coma(v: float) -> str:
            return f"{v:.1f}".replace(".", ",")
        partes.append(f"Con menos de {CORTE_HIDRATOS} g/kg de hidratos el día antes, deriva media "
                      f"{coma(sum(bajas) / len(bajas))} % ({len(bajas)}); con {CORTE_HIDRATOS} o más, "
                      f"{coma(sum(altas) / len(altas))} % ({len(altas)}).")
    n = len(filas)
    if n < POCAS:
        partes.append(f"{'Es una sesión' if n == 1 else f'Son {n} sesiones'}: pocas para sacar conclusiones; "
                      "se enseña, no se afirma.")
    else:
        partes.append("Es lo que se ve en tus sesiones, no una regla.")
    return " ".join(partes)


def _cruce(f: Fuentes, historial: Any, actividades: list[dict], etiquetas: dict[str, str],
           dias_macros: Mapping[date, dict]) -> dict[str, Any]:
    filas = []
    for a in sorted(actividades, key=lambda a: (a["activity_date"], a.get("start_time_local") or "",
                                                a["activity_id"]), reverse=True):
        if a.get("activity_type") in escritorio.PISCINA:
            continue
        if float(a.get("duration_seconds") or 0) < LARGA_S and not _con_reps(f, historial, a):
            continue
        dia = date.fromisoformat(a["activity_date"])
        antes = dias_macros.get(dia - timedelta(days=1))
        hidratos = (antes["hidratos"]["g_kg"] if antes and antes["estado"] != macros.SIN
                    and antes["hidratos"]["g_kg"] is not None else None)
        d = escritorio._deriva(f.store, historial, a)
        pct = d["pct"] if d else None
        filas.append({
            "actividad_id": a["activity_id"], "nombre": etiquetas.get(a["activity_id"]) or a.get("name"),
            "fecha": a["activity_date"], "deporte": deporte_semana(a), "duracion_s": a.get("duration_seconds"),
            "hidratos_antes_g_kg": None if hidratos is None else round(hidratos, 1),
            "kcal_dia": round(sum(float(x["kcal"]) for x in _comidos(f.registro.apuntes_del_dia(dia)))),
            "deriva": pct, "color": color_deriva(pct), "fidelidad": _fidelidad(f, historial, a),
        })
    return {"filas": filas, "frase": frase_cruce(filas)}


# -- the answer -----------------------------------------------------------------------------------------------------

def nutricion(f: Fuentes, hoy: date, desde: date | None = None, vista: str = VISTA_POR_DEFECTO,
              dia: date | None = None) -> dict[str, Any]:
    """R1-R5: the period that ends in the week of `desde` (today by default), its figures, its chart, the day chosen
    (`dia`, or today / the last day with data) and food and training together. ValueError with a view that is not
    one or a day still to come."""
    comprobar(vista)
    if dia is not None and dia > hoy:
        raise ValueError(FUTURO)
    n = VISTAS[vista]
    lunes = lunes_de(desde or hoy)
    inicio, fin = lunes - timedelta(weeks=n - 1), lunes + timedelta(days=6)
    final = min(fin, hoy)
    historial = f.ajustes.historial_fc()
    resumen = resumidor(f, hoy)
    filas = [x for k in range(n) for x in semana(inicio + timedelta(weeks=k), resumen=resumen)["filas"]]
    de_semanas = list(reversed(semanas(inicio, fin, resumen=resumen, pesos=f.pesos.entre(inicio, fin))))
    dias_macros = (macros._dias(f.registro, f.pesos, f.store, f.planes, inicio - timedelta(days=1), final, hoy)
                   if final >= inicio else {})
    actividades = _actividades(f, inicio, final)
    etiquetas = _etiquetas(f, historial, actividades)
    columnas = (_columnas_dia(f, hoy, filas, etiquetas, actividades) if vista == "semana"
                else _columnas_semana(f, hoy, de_semanas, filas, actividades))
    elegido = dia or _dia_por_defecto(f, hoy, inicio, fin)
    etiqueta = None
    if elegido is not None:
        if not inicio <= elegido <= final:  # a day asked outside the period: its own trainings
            actividades_dia = _actividades(f, elegido, elegido)
            etiquetas.update(_etiquetas(f, historial, actividades_dia))
        else:
            actividades_dia = [a for a in actividades if a["activity_date"] == elegido.isoformat()]
        del_dia = [etiquetas[a["activity_id"]] for a in actividades_dia]
        etiqueta = " + ".join(del_dia) if del_dia else DESCANSO
    siguiente = min(fin + timedelta(weeks=n), hoy) if fin < hoy else None
    return {
        "hoy": hoy.isoformat(), "vista": vista, "desde": inicio.isoformat(), "hasta": fin.isoformat(),
        "titulo": titulo(inicio, fin), "anterior": (inicio - timedelta(days=1)).isoformat(),
        "siguiente": siguiente.isoformat() if siguiente else None,
        "cifras": _cifras(f, hoy, inicio, fin, de_semanas, filas, dias_macros, actividades),
        "grafica": {"agrupado": "dia" if vista == "semana" else "semana", "columnas": columnas},
        "dia": _dia(f, hoy, elegido, resumen, etiqueta) if elegido is not None else None,
        "cruce": _cruce(f, historial, actividades, etiquetas, dias_macros),
    }
