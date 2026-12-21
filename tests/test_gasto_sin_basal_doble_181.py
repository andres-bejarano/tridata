"""Bug 181: the estimated expenditure counted the basal of the training minutes twice (R1-R6 of the bug).

The kcal Garmin gives for an activity are GROSS: they carry the basal of its minutes, which is already in the basal of
the whole day. The estimate adds each training done, commute and planned training minus the basal of its minutes
(basal of the day × minutes / 1,440, never below 0) (R1); the steps given during a strength training are taken out of
the steps of the day as the running ones are (15 per minute of strength: the app keeps no Garmin step slots) (R2); the
calibration of the kcal per step uses exactly the same (R3); a planned training stops adding once a training of its
sport is done that day, and on a day already over a planned training not done adds nothing (R4); the rest stays (R6).

Every value is invented. Basal 1,440 kcal unless said: 1 kcal of basal per minute, so the numbers read at a glance.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from tridata.models import Activity, DailyStats
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, Cierres, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.nutricion.cierre import gasto_estimado_del_dia
from tridata.nutricion.gasto import estimar_gasto
from tridata.nutricion.margen import ConfigGasto, resumen_del_dia
from tridata.nutricion.registro import Alimento
from tridata.storage import DataStore

DIA = "2026-11-04"
HOY = date(2026, 11, 10)
CONFIG = ConfigGasto(basal_kcal=1440, kcal_por_paso=0.05, pasos=5000)


def _act(id_, tipo, kcal, minutos, *, cadencia=None, nombre=None, dia=DIA):
    return {"activity_id": id_, "activity_date": dia, "activity_type": tipo, "name": nombre or tipo,
            "duration_seconds": minutos * 60, "calories": kcal, "avg_cadence": cadencia}


def _stats(pasos):
    return {"stat_date": DIA, "steps": pasos, "total_calories": None}


# -- R1: kcal of a training minus the basal of its minutes ------------------------------------------

def test_gimnasio_del_ejemplo_suma_sin_el_basal_de_sus_minutos():  # R1 (basal 1.749, 79′, 412 kcal → 316)
    config = ConfigGasto(basal_kcal=1749, kcal_por_paso=0.05, pasos=5000)
    g = estimar_gasto(config, _stats(13000), [_act("g1", "strength_training", 412, 79, nombre="Gimnasio")])
    h = g["desglose"]["entreno_hecho"][0]
    assert (h["kcal_garmin"], h["basal_kcal"], h["kcal"]) == (412, 96.0, 316.0)
    assert g["desglose"]["entreno_hecho_kcal"] == 316.0


def test_entreno_hecho_desplazamiento_y_previsto_restan_su_basal():  # R1
    acts = [_act("c1", "running", 500, 40, cadencia=170, nombre="Carrera"),
            _act("d1", "cycling", 100, 20, nombre="Bici al trabajo")]
    clases = {"d1": {"clase": "desplazamiento", "origen": "prueba"}}
    previsto = {"actividad_id": "p1", "tipo": "lap_swimming", "nombre": "Natación", "minutos": 60, "kcal": 600}
    g = estimar_gasto(CONFIG, _stats(12000), acts, previsto, clases=clases)
    d = g["desglose"]
    carrera, bici = d["entreno_hecho"]
    assert (carrera["kcal_garmin"], carrera["basal_kcal"], carrera["kcal"]) == (500, 40, 460)
    assert (bici["kcal_garmin"], bici["basal_kcal"], bici["kcal"]) == (100, 20, 80)
    assert d["desplazamientos"][0]["kcal"] == 80 and d["desplazamientos_kcal"] == 80
    assert d["entreno_kcal"] == 460
    p = d["previstos"][0]
    assert (p["kcal_garmin"], p["basal_kcal"], p["kcal"]) == (600, 60, 540)
    assert d["previsto_kcal"] == 540
    pasos = 12000 - round(40 * 170)
    assert g["kcal"] == round(1440 + pasos * 0.05 + 460 + 80 + 540, 1)


def test_entreno_con_menos_kcal_que_su_basal_suma_cero():  # R1: nunca menos de 0
    g = estimar_gasto(CONFIG, _stats(8000), [_act("y1", "yoga", 30, 60, nombre="Yoga")])
    h = g["desglose"]["entreno_hecho"][0]
    assert (h["kcal_garmin"], h["basal_kcal"], h["kcal"]) == (30, 60, 0)
    assert g["desglose"]["entreno_hecho_kcal"] == 0


# -- R2: the steps of a strength training are not steps of the day ----------------------------------

def test_pasos_del_gimnasio_se_quitan_de_los_del_dia():  # R2: 15 por minuto de fuerza
    g = estimar_gasto(CONFIG, _stats(13000), [_act("g1", "strength_training", 400, 60, nombre="Gimnasio")])
    d = g["desglose"]
    assert d["pasos_fuerza"] == 900
    assert d["pasos_hechos"] == 13000 - 900
    assert d["pasos_kcal"] == round((13000 - 900) * 0.05, 1)


def test_el_desglose_explica_garmin_basal_y_pasos_quitados():  # R1, R2: lo dice el desglose
    g = estimar_gasto(CONFIG, _stats(13000), [_act("g1", "strength_training", 400, 60, nombre="Gimnasio")])
    texto = resumen_del_dia([], date.fromisoformat(DIA), CONFIG, gasto_estimado=g)["gasto"]["explicacion"]
    assert "Gimnasio 340 kcal" in texto
    assert "400 de Garmin" in texto and "60 de basal" in texto
    assert "900 de la fuerza" in texto


# -- R4: a planned training done, of another sport, or on a day already over ------------------------

def test_previsto_del_mismo_deporte_ya_hecho_no_suma():  # R4
    previsto = {"deporte": "carrera", "nombre": "Rodaje", "minutos": 45, "kcal": 550}
    g = estimar_gasto(CONFIG, _stats(12000), [_act("c1", "running", 500, 40, cadencia=170)], previsto)
    d = g["desglose"]
    assert d["previsto_kcal"] == 0 and d["previstos"] == [] and d["previsto"] is None
    assert [(p["nombre"], p["motivo"]) for p in d["previstos_sin_sumar"]] == [("Rodaje", "hecho")]


def test_previstos_de_deportes_distintos_van_cada_uno_por_su_lado():  # R4
    previstos = [{"actividad_id": "p1", "tipo": "running", "nombre": "Rodaje", "minutos": 45, "kcal": 550},
                 {"deporte": "bici", "nombre": "Rodillo", "minutos": 60, "kcal": 540}]
    g = estimar_gasto(CONFIG, _stats(12000), [_act("c1", "running", 500, 40, cadencia=170)], previstos)
    d = g["desglose"]
    assert [p["nombre"] for p in d["previstos"]] == ["Rodillo"]
    assert d["previsto_kcal"] == 480


def test_un_desplazamiento_en_bici_no_sustituye_a_la_bici_prevista():  # R4: lo hecho es un ENTRENO
    previsto = {"deporte": "bici", "nombre": "Rodillo", "minutos": 60, "kcal": 540}
    clases = {"d1": {"clase": "desplazamiento", "origen": "prueba"}}
    g = estimar_gasto(CONFIG, _stats(9000), [_act("d1", "cycling", 100, 20)], previsto, clases=clases)
    assert g["desglose"]["previsto_kcal"] == 480


def test_dia_terminado_sin_hacer_el_previsto_no_suma_y_hoy_si():  # R4, R6
    previsto = {"deporte": "carrera", "nombre": "Rodaje", "minutos": 45, "kcal": 550}
    terminado = estimar_gasto(CONFIG, _stats(9000), [], previsto, terminado=True)
    assert terminado["desglose"]["previsto_kcal"] == 0
    assert [p["motivo"] for p in terminado["desglose"]["previstos_sin_sumar"]] == ["dia_terminado"]
    hoy = estimar_gasto(CONFIG, _stats(9000), [], previsto)
    assert hoy["desglose"]["previsto_kcal"] == 505


# -- R6: a day without training stays as it was ------------------------------------------------------

def test_dia_sin_entreno_no_cambia():  # R6
    g = estimar_gasto(CONFIG, _stats(9000), [])
    assert g["kcal"] == 1440 + 9000 * 0.05
    assert g["desglose"]["pasos_fuerza"] == 0


# -- with the repositories: the past day and the calibration (R3, R4) -------------------------------

class Mundo:
    def __init__(self, tmp_path):
        self.db = tmp_path / "data.sqlite3"
        self.ajustes = Ajustes(self.db)
        self.ajustes.cambiar({"basal_kcal": 1440, "kcal_por_paso": 0.04, "pasos_por_defecto": 5000},
                             desde=DESDE_SIEMPRE)
        self.registro = RegistroComidas(self.db)
        self.pesos = RegistroPeso(self.db)
        self.objetivos = ObjetivosDia(self.db)
        self.store = DataStore(self.db)
        self.cierres = Cierres(self.db, ajustes=self.ajustes, pesos=self.pesos, objetivos=self.objetivos,
                               store=self.store)

    def estimado(self, dia, **kw):
        return gasto_estimado_del_dia(dia, self.ajustes, self.pesos, self.objetivos, self.store, **kw)


@pytest.fixture
def m(tmp_path):
    return Mundo(tmp_path)


def test_dia_pasado_con_previsto_no_hecho_no_lo_suma(m):  # R4
    dia = HOY - timedelta(days=2)
    m.objetivos.cambiar(dia, previstos=[{"deporte": "carrera", "nombre": "Rodaje", "minutos": 45, "kcal": 550}])
    m.store.save_daily_stats(DailyStats(stat_date=dia, steps=9000, total_calories=None))
    assert m.estimado(dia, hoy=HOY)["desglose"]["previsto_kcal"] == 0
    assert m.estimado(HOY, hoy=HOY)["desglose"]["previsto_kcal"] == 0  # hoy no tiene previsto
    m.objetivos.cambiar(HOY, previstos=[{"deporte": "carrera", "nombre": "Rodaje", "minutos": 45, "kcal": 550}])
    assert m.estimado(HOY, hoy=HOY)["desglose"]["previsto_kcal"] == 505  # hoy aún sin hacer: suma (R6)


def test_calibracion_con_kcal_netas_y_sin_los_pasos_del_gimnasio(m):  # R3
    # each day: 10,000 steps, gym 60′ 400 kcal (net 340, 900 steps of strength), real = 1,440 + 340 + 9,100 × 0,05
    real = 1440 + 340 + 9100 * 0.05
    for i in range(3):
        dia = date(2026, 11, 1) + timedelta(days=i)
        m.registro.guardar([Alimento(nombre="Comida", dia=dia, cantidad=1, unidad="ración", kcal=2000)], hoy=dia,
                           texto="Comida", sin_cambios=True)
        m.store.save_daily_stats(DailyStats(stat_date=dia, steps=10000, total_calories=real))
        m.store.save_activities([Activity(activity_id=f"g{i}", activity_date=dia,
                                          activity_type="strength_training", name="Gimnasio",
                                          duration_seconds=3600, calories=400)])
    m.cierres.al_dia(HOY)
    assert m.ajustes.vigentes(HOY).kcal_por_paso == 0.05
    assert m.estimado(HOY)["kcal"] == 1440 + 5000 * 0.05


def test_pantalla_dia_pasado_sin_el_previsto_no_hecho_y_hoy_con_el(m):  # R4, R6: lo que lee la pantalla Día
    from tridata.nutricion.dia import resumen_completo

    previsto = [{"deporte": "carrera", "nombre": "Rodaje", "minutos": 45, "kcal": 550}]
    ayer = HOY - timedelta(days=1)
    m.objetivos.cambiar(ayer, previstos=previsto)
    m.objetivos.cambiar(HOY, previstos=previsto)

    def dia(fecha):
        return resumen_completo(fecha, registro=m.registro, pesos=m.pesos, ajustes=m.ajustes, objetivos=m.objetivos,
                                store=m.store, cierres=m.cierres, hoy=HOY)["gasto"]

    pasado = dia(ayer)
    assert pasado["desglose"]["previsto_kcal"] == 0 and pasado["kcal"] == 1440 + 5000 * 0.04
    assert "el día acabó sin hacerlo" in pasado["explicacion"]
    de_hoy = dia(HOY)
    assert de_hoy["desglose"]["previsto_kcal"] == 505  # 550 − 45 of the basal of its 45 min: still not done, adds
    assert de_hoy["kcal"] == 1440 + 5000 * 0.04 + 505
