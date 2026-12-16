"""Unit 162 (REC-81 of `apuntar-fuerza`): what the screens of strength show, pure rules of `fuerza_vista`.

R9 (the labels against the time before), R6/R7 (the progression of one exercise), R10 (the month and the week) and
G-90 (the names unified). Every name and kg is invented.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from tridata import fuerza_vista as v


def ej(nombre: str, reps, kg=None, *, series: int | None = None, peso_corporal: bool = False,
       no_hecho: bool = False, nota: str | None = None) -> dict:
    """An exercise in the normal form of `fuerza.validar`: `reps` a number (with `series`) or a list."""
    if no_hecho:
        return {"nombre": nombre, "series": [], "peso_corporal": False, "no_hecho": True, "nota": nota}
    lista_reps = reps if isinstance(reps, list) else [reps] * (series or 1)
    lista_kg = kg if isinstance(kg, list) else [kg] * len(lista_reps)
    return {"nombre": nombre, "series": [{"reps": r, "kg": None if peso_corporal else k}
                                         for r, k in zip(lista_reps, lista_kg, strict=True)],
            "peso_corporal": peso_corporal, "no_hecho": False, "nota": nota}


def registro(dia: str, *ejercicios: dict, ident: int = 1, origen: str = "andres") -> dict:
    return {"id": ident, "dia": dia, "activity_id": None, "origen": origen, "papel": None,
            "ejercicios": list(ejercicios)}


# -- carga and volume ---------------------------------------------------------------------------------------------------

def test_carga_es_la_serie_mas_pesada_con_coma():  # R9 · R6
    assert v.carga(ej("Press banca", [10, 8, 6], [40, 45, 50])) == {"valor": 50, "unidad": "kg", "texto": "50"}
    assert v.carga(ej("Sentadilla", 8, 62.5, series=4)) == {"valor": 62.5, "unidad": "kg", "texto": "62,5"}


def test_carga_a_peso_corporal_es_la_mejor_serie_en_reps():  # R7
    assert v.carga(ej("Dominadas", [7, 6, 5], peso_corporal=True)) == {"valor": 7, "unidad": "reps", "texto": "7"}


def test_sin_carga_si_no_lo_hizo():  # R9
    assert v.carga(ej("Remo", None, no_hecho=True)) is None


def test_volumen_suma_reps_por_kg_y_el_peso_corporal_no_suma():  # R1 · R10
    assert v.volumen_kg(ej("Sentadilla", 8, 60, series=4)) == 1920
    assert v.volumen_kg(ej("Press banca", [10, 8, 6], [40, 45, 50])) == 400 + 360 + 300
    assert v.volumen_kg(ej("Dominadas", [7, 6, 5], peso_corporal=True)) == 0
    assert v.volumen_kg(ej("Remo", None, no_hecho=True)) == 0


@pytest.mark.parametrize(("kg", "texto"), [(820, ("820", "kg")), (2000, ("2,0", "t")), (6200, ("6,2", "t")), (11800, ("11,8", "t")),
                                           (0, ("0", "kg"))])
def test_texto_del_volumen(kg, texto):  # R1 (maqueta: «6,2 t»)
    assert v.texto_volumen(kg) == {"valor": texto[0], "unidad": texto[1]}


def test_series_y_kg_por_separado():  # R1, R2 (chips de la maqueta)
    assert v.partes_series(ej("Sentadilla", 8, 60, series=4)) == ("4 × 8", "60 kg")
    assert v.partes_series(ej("Press banca", [10, 8, 6], [40, 45, 50])) == ("10 / 8 / 6", "40 / 45 / 50 kg")
    assert v.partes_series(ej("Dominadas", [7, 6, 5], peso_corporal=True)) == ("7 / 6 / 5", "peso corporal")
    assert v.partes_series(ej("Remo", None, no_hecho=True)) == ("", "no lo hice")


# -- R9: the label against the time before ---------------------------------------------------------------------------

SENT = "Sentadilla"


@pytest.mark.parametrize(("ahora", "antes", "esperado"), [
    # récord: above every one before (and there was one)
    (ej(SENT, 8, 62.5, series=4), [ej(SENT, 8, 60, series=4), ej(SENT, 8, 57.5, series=4)], ("record", "récord")),
    # sube: above the time before, not above the best
    (ej(SENT, 8, 60, series=4), [ej(SENT, 8, 55, series=4), ej(SENT, 8, 65, series=4)], ("sube", "+5 kg")),
    (ej(SENT, 8, 57.5, series=4), [ej(SENT, 8, 55, series=4), ej(SENT, 8, 65, series=4)], ("sube", "+2,5 kg")),
    # igual
    (ej(SENT, 8, 60, series=4), [ej(SENT, 8, 60, series=4)], ("igual", "igual")),
    # baja
    (ej(SENT, 8, 57.5, series=4), [ej(SENT, 8, 60, series=4)], ("baja", "−2,5 kg")),
    # primera vez
    (ej(SENT, 8, 60, series=4), [], ("primera", "primera vez")),
    # no lo hice
    (ej(SENT, None, no_hecho=True), [ej(SENT, 8, 60, series=4)], ("no_hecho", "no lo hice")),
    # the «no lo hice» do not count as the time before
    (ej(SENT, 8, 60, series=4), [ej(SENT, None, no_hecho=True), ej(SENT, 8, 55, series=4)], ("record", "récord")),
    (ej(SENT, 8, 60, series=4), [ej(SENT, None, no_hecho=True)], ("primera", "primera vez")),
])
def test_etiqueta_frente_a_la_vez_anterior(ahora, antes, esperado):  # R9
    assert v.comparar(ahora, antes) == {"tipo": esperado[0], "texto": esperado[1]}


@pytest.mark.parametrize(("reps", "antes", "esperado"), [
    ([7, 6, 5], [[6, 6, 5], [5, 5, 4], [8, 6, 5]], ("sube", "+1 rep")),
    ([8, 6, 5], [[6, 6, 5], [5, 5, 4]], ("record", "récord")),
    ([6, 6, 5], [[8, 6, 5]], ("baja", "−2 reps")),
    ([6, 6, 5], [[7, 6, 5]], ("baja", "−1 rep")),
    ([7, 6, 5], [[7, 7, 7]], ("igual", "igual")),
])
def test_etiqueta_a_peso_corporal_por_repeticiones(reps, antes, esperado):  # R9 · R7
    ahora = ej("Dominadas", reps, peso_corporal=True)
    previas = [ej("Dominadas", r, peso_corporal=True) for r in antes]
    assert v.comparar(ahora, previas) == {"tipo": esperado[0], "texto": esperado[1]}


def test_anteriores_por_nombre_unificado_y_antes_de_la_sesion():  # R9 · G-90
    registros = [  # newest first, as `fuerza.leer_sin_crear` gives them
        registro("2026-12-11", ej("Sentadilla", 8, 60, series=4), ident=3),
        registro("2026-12-04", ej("SENTÁDILLA ", 8, 57.5, series=4), ej("Remo", None, no_hecho=True), ident=2),
        registro("2026-12-01", ej("sentadilla", 8, 55, series=4), ident=1),
    ]
    previas = v.anteriores(registros, "Sentadilla", "2026-12-11", 3)
    assert [p["dia"] for p in previas] == ["2026-12-04", "2026-12-01"]
    assert v.anteriores(registros, "Sentadilla", "2026-12-01", 1) == []
    assert [p["dia"] for p in v.anteriores(registros, "remo", "2026-12-11", 3)] == ["2026-12-04"]


def test_cifras_de_la_sesion():  # R1 · R10 (Ejercicios hechos / apuntados)
    r = registro("2026-12-11", ej("Sentadilla", 8, 60, series=4), ej("Peso muerto", 6, 80, series=3),
                 ej("Dominadas", [7, 6, 5], peso_corporal=True), ej("Remo", None, no_hecho=True))
    assert v.cifras(r) == {"series": 10, "volumen_kg": 1920 + 1440, "volumen": {"valor": "3,4", "unidad": "t"},
                           "hechos": 3, "apuntados": 4}


# -- R6 / R7: the progression ------------------------------------------------------------------------------------------

def vez(dia: str, *args, **kwargs) -> dict:
    return {"dia": dia, **ej("Sentadilla", *args, **kwargs)}


def test_progresion_tres_veces_sube_de_55_a_60():  # R6 · C-597 · C-628
    ultimas = [vez("2026-12-11", 8, 60, series=4), vez("2026-12-04", 8, 57.5, series=4),
               vez("2026-12-01", 8, 55, series=4)]
    p = v.progresion(ultimas)
    assert p["nombre"] == "Sentadilla" and p["unidad"] == "kg"
    assert [(x["dia"], x["valor"]) for x in p["puntos"]] == [("2026-12-01", 55), ("2026-12-04", 57.5),
                                                              ("2026-12-11", 60)]
    assert p["puntos"][-1]["volumen_kg"] == 1920 and p["puntos"][-1]["series_texto"] == "4 × 8"
    assert p["ultima"] == {"valor": 60, "unidad": "kg", "texto": "60"}
    assert p["record"] == {"indice": 2, "valor": 60, "texto": "60 kg"}
    assert p["cambio"] == {"tipo": "sube", "texto": "+5 kg en 10 días"}
    assert [(u["fecha"], u["series_texto"], u["kg_texto"]) for u in p["ultimas"]] == [
        ("Vie 11/12", "4 × 8", "60 kg"), ("Vie 4/12", "4 × 8", "57,5 kg"), ("Mar 1/12", "4 × 8", "55 kg")]
    assert p["grafica"] is True and p["aviso"] is None


def test_progresion_en_semanas_y_tope_de_diez():  # R6 · C-597
    primero = date(2026, 10, 2)
    ultimas = [vez((primero + timedelta(days=7 * i)).isoformat(), 8, 50 + i * 2.5, series=4)
               for i in reversed(range(10))]  # newest first
    p = v.progresion(ultimas)
    assert len(p["puntos"]) == 10 and len(p["ultimas"]) == 10
    assert p["puntos"][0]["dia"] < p["puntos"][-1]["dia"]  # old → new
    assert p["ultimas"][0]["dia"] > p["ultimas"][-1]["dia"]  # new → old
    assert p["cambio"]["texto"].endswith("semanas")


def test_progresion_baja_y_estancada():  # R6
    bajando = v.progresion([vez("2026-12-11", 8, 55, series=4), vez("2026-11-27", 8, 60, series=4)])
    assert bajando["cambio"] == {"tipo": "baja", "texto": "−5 kg en 2 semanas"}
    quieta = v.progresion([vez("2026-12-11", 8, 60, series=4), vez("2026-12-04", 8, 60, series=4)])
    assert quieta["cambio"] == {"tipo": "igual", "texto": "igual en 7 días"}


def test_dominadas_una_sola_vez_sin_grafica_rota():  # R7 · C-629
    p = v.progresion([{"dia": "2026-12-11", **ej("Dominadas", [7, 6, 5], peso_corporal=True)}])
    assert p["unidad"] == "reps" and p["grafica"] is False and p["cambio"] is None
    assert p["aviso"] == "A peso corporal se sigue por repeticiones: tu mejor serie"
    assert [(u["series_texto"], u["kg_texto"]) for u in p["ultimas"]] == [("7 / 6 / 5", "peso corporal")]
    assert v.texto_series_completo(p["ultimas"][0]) == "7 / 6 / 5 · peso corporal"


def test_dominadas_dos_veces_grafica_en_reps():  # R7
    p = v.progresion([{"dia": "2026-12-11", **ej("Dominadas", [7, 6, 5], peso_corporal=True)},
                      {"dia": "2026-12-04", **ej("Dominadas", [6, 6, 5], peso_corporal=True)}])
    assert p["grafica"] is True and p["unidad"] == "reps"
    assert [x["valor"] for x in p["puntos"]] == [6, 7]
    assert p["cambio"] == {"tipo": "sube", "texto": "+1 rep en 7 días"}
    assert p["aviso"] == "A peso corporal se sigue por repeticiones: tu mejor serie"


def test_con_kg_una_sola_vez_un_punto_y_su_aviso():  # R7
    p = v.progresion([vez("2026-12-11", 8, 60, series=4)])
    assert len(p["puntos"]) == 1 and p["grafica"] is False
    assert p["aviso"] == "Aún hay una sola vez: la gráfica sale desde la segunda."


def test_progresion_sin_veces_es_none():  # R12
    assert v.progresion([]) is None


# -- R10: the month and the week -------------------------------------------------------------------------------------

HOY = date(2026, 12, 11)  # a Friday


def test_mes_primera_y_ultima_carga_con_su_etiqueta():  # R10
    registros = [
        registro("2026-12-11", ej("Sentadilla", 8, 62.5, series=4), ej("Dominadas", [7, 6, 5], peso_corporal=True),
                 ej("Remo", None, no_hecho=True, nota="molestia en el hombro"), ident=5),
        registro("2026-12-08", ej("Press banca", 8, 40, series=3), ej("Remo", None, no_hecho=True,
                                                                         nota="hombro"), ident=4),
        registro("2026-11-30", ej("Sentadilla", 8, 55, series=4), ej("Press banca", 8, 40, series=3),
                 ej("Dominadas", [5, 5, 4], peso_corporal=True), ej("Remo", 10, 40, series=3), ident=3),
        registro("2026-11-20", ej("Peso muerto", 6, 100, series=3), ident=2),  # 21 days before: in
        registro("2026-11-01", ej("Zancadas", 10, 16, series=3), ident=1),  # 40 days before: out
    ]
    filas = {f["nombre"]: f for f in v.mes(registros, HOY)}
    assert set(filas) == {"Sentadilla", "Dominadas", "Remo", "Press banca", "Peso muerto"}
    assert filas["Sentadilla"]["texto"] == "55 → 62,5 kg"
    assert filas["Sentadilla"]["etiqueta"] == {"tipo": "sube", "texto": "+14 %"}
    assert filas["Press banca"]["etiqueta"] == {"tipo": "igual", "texto": "estancado"}
    assert filas["Dominadas"]["texto"] == "5 → 7 reps"
    assert filas["Dominadas"]["etiqueta"] == {"tipo": "sube", "texto": "+2 reps"}
    assert filas["Remo"]["texto"] == "2 sesiones sin hacer"
    assert filas["Remo"]["etiqueta"]["tipo"] == "baja"
    assert "hombro" in filas["Remo"]["etiqueta"]["texto"]
    assert filas["Peso muerto"]["etiqueta"] == {"tipo": "igual", "texto": "una vez"}


def test_mes_baja_en_porcentaje():  # R10
    registros = [registro("2026-12-10", ej("Sentadilla", 8, 57, series=4), ident=2),
                 registro("2026-12-01", ej("Sentadilla", 8, 60, series=4), ident=1)]
    (fila,) = v.mes(registros, HOY)
    assert fila["etiqueta"] == {"tipo": "baja", "texto": "−5 %"}


def test_semana_sesiones_frente_al_plan_y_volumen():  # R10
    registros = [registro("2026-12-11", ej("Sentadilla", 8, 60, series=4), ident=3),
                 registro("2026-12-08", ej("Peso muerto", 6, 80, series=3), ident=2),  # Tuesday: in
                 registro("2026-12-06", ej("Sentadilla", 8, 55, series=4), ident=1)]  # Sunday before: out
    s = v.semana(registros, 2, HOY)
    assert s["sesiones"] == 2 and s["previstas"] == 2
    assert s["volumen_kg"] == 1920 + 1440 and s["volumen"] == {"valor": "3,4", "unidad": "t"}
    assert s["texto"] == "Las 2 del plan, hechas y apuntadas."
    assert v.semana([], 2, HOY)["texto"] == "0 de 2 del plan apuntadas."
    assert v.semana([], 0, HOY)["texto"] == "Sin sesiones de gimnasio en el plan esta semana."


def test_fechas_en_palabras():  # R1, R6, R10
    assert v.fecha_corta("2026-12-11") == "Vie 11/12"
    assert v.dia_largo("2026-12-11") == "Viernes 11 de diciembre"
    assert v.dia_corto("2026-12-07") == "lunes 7"
