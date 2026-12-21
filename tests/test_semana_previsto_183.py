"""Bug 183: the week mean added a planned training not done on a day already over (R1-R2 of the bug).

Since bug 181 the day screen stops adding a planned training not done once its day is over (`hoy`), but the week
mean (`Cierres.semana`) estimated the past days not yet closed with Garmin without `hoy`, so the planned training
kept adding there until Garmin closed the day. The week mean now estimates them as the day screen does (R1); a
planned training of today still adds and a day closed with Garmin keeps its real expenditure (R2).

Every value is invented. Basal 1,440 kcal (1 kcal per minute), 5,000 default steps at 0.04 kcal: a day without
Garmin data is 1,640 kcal; the planned run of 45′ and 550 kcal adds 505 (550 − 45 of basal) while it counts.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from tridata.nutricion import DESDE_SIEMPRE, Ajustes, Cierres, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.nutricion.dia import resumen_completo
from tridata.nutricion.registro import Alimento
from tridata.storage import DataStore

HOY = date(2026, 11, 11)  # a Wednesday
AYER = HOY - timedelta(days=1)
SIN_ENTRENO = 1440 + 5000 * 0.04
PREVISTO = [{"deporte": "carrera", "nombre": "Rodaje", "minutos": 45, "kcal": 550}]
NETO_PREVISTO = 550 - 45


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

    def comida_cerrada(self, dia, kcal=2000):
        self.registro.guardar([Alimento(nombre="Comida", dia=dia, cantidad=1, unidad="ración", kcal=kcal)], hoy=dia,
                              texto="Comida", sin_cambios=True)
        assert self.cierres.cerrar_comida(dia)

    def semana(self, fecha):
        return resumen_completo(fecha, registro=self.registro, pesos=self.pesos, ajustes=self.ajustes,
                                objetivos=self.objetivos, store=self.store, cierres=self.cierres,
                                hoy=HOY)["cierre"]["semana"]


@pytest.fixture
def m(tmp_path):
    return Mundo(tmp_path)


def test_media_de_la_semana_sin_el_previsto_no_hecho_de_un_dia_pasado(m):  # R1: el síntoma del reporte
    m.objetivos.cambiar(AYER, previstos=PREVISTO)
    m.comida_cerrada(AYER)  # food closed, Garmin has not closed it yet
    semana = m.semana(HOY)
    assert semana["dias"] == 1
    assert semana["balance_medio_kcal"] == round(2000 - SIN_ENTRENO, 1)  # +360, not 2000 − 2145 = −145


def test_media_de_la_semana_vista_desde_otro_dia_pasado_tampoco_lo_suma(m):  # R1: the screen of another past day
    antes = HOY - timedelta(days=2)
    m.objetivos.cambiar(AYER, previstos=PREVISTO)
    m.comida_cerrada(AYER)
    m.comida_cerrada(antes)
    semana = m.semana(antes)
    assert semana["dias"] == 2
    assert semana["balance_medio_kcal"] == round(2000 - SIN_ENTRENO, 1)


def test_media_de_la_semana_con_el_previsto_de_hoy_aun_sin_hacer(m):  # R2: today still adds
    m.objetivos.cambiar(HOY, previstos=PREVISTO)
    m.comida_cerrada(HOY)
    m.comida_cerrada(AYER)
    semana = m.semana(AYER)  # the week seen from yesterday: today is estimated by `semana` itself
    assert semana["dias"] == 2
    esperado = ((2000 - SIN_ENTRENO) + (2000 - SIN_ENTRENO - NETO_PREVISTO)) / 2
    assert semana["balance_medio_kcal"] == round(esperado, 1)


def test_semana_sin_hoy_sigue_como_antes(m):  # R2: a caller without `hoy` (the API of before) does not change
    m.objetivos.cambiar(AYER, previstos=PREVISTO)
    m.comida_cerrada(AYER)
    semana = m.cierres.semana(HOY)
    assert semana["balance_medio_kcal"] == round(2000 - SIN_ENTRENO - NETO_PREVISTO, 1)
