"""Unit 141 (REC-75 of `ver-fitness`, R-454, R-455): the series with zoom on the computer — the repetitions of a
session (from the blocks of its plan or, without a plan, from the laps of the watch marked as interval), the table of
repetitions with «Baja en 1′» and the short reading of how the HR got to the zone in the first and the last.

Plans v65: R-454 (C-574), R-455 (C-575). Unit level for `escritorio.repeticiones`/`lectura_reps` through
`escritorio.sesion` and integration for its route; the window, the buttons and the 1 point per second are the E2E's.
Every value is invented: the sessions, the HR, the paces.
"""
from __future__ import annotations

from datetime import date, datetime
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient

from tridata import escritorio
from tridata.models import Activity, ActivityLap
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas
from tridata.plan import Planes
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 12, 3)
ZONAS = [[55, 120], [121, 140], [141, 155], [156, 168], [169, 180]]
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
SUAVE = round(1000 / 330, 3)
CALENTAR = 600
REP, REC = 240, 120
LLEGA = [36, 32, 28, 22, 17, 13]  # seconds until the HR reaches Z4 (156) in each rep
BAJA = [27, 26, 29, 29, 28, 30]  # what the HR goes down in the first minute after each rep
RITMOS = [245, 245, 245, 245, 245, 260]  # s/km: the 6th, 4:20, out of 4:05 ± 5 %
TOTAL = CALENTAR + 6 * REP + 5 * REC + 600  # 10′ warming up, 6 × (4′ + 2′), 10′ cooling down (the last rec is it)


@pytest.fixture(autouse=True)
def _entorno(monkeypatch):
    monkeypatch.setenv("TRIDATA_HR_MAX", "190")
    monkeypatch.setenv("TRIDATA_HR_REST", "60")
    escritorio.olvidar()


def _inicio(k: int) -> int:
    return CALENTAR + k * (REP + REC)


def _pulso_rep(k: int, s: int) -> float:
    """The HR `s` seconds into rep `k` (0-based): from 135 it reaches 156 at `LLEGA[k]`, then 160 + k + 1."""
    if s < LLEGA[k]:
        return 135 + 21 * s / LLEGA[k]
    return 156.0 if s == LLEGA[k] else 161.0 + k


def _pulso(i: int) -> float:
    for k in range(6):
        a = _inicio(k)
        if a <= i < a + REP:
            return _pulso_rep(k, i - a)
        if a + REP <= i < a + REP + (REC if k < 5 else 600):
            r = i - a - REP
            return 161.0 + k - BAJA[k] * min(r + 1, 60) / 60
    return 130.0


def _velocidad(i: int) -> float:
    for k in range(6):
        if _inicio(k) <= i < _inicio(k) + REP:
            return round(1000 / RITMOS[k], 3)
    return SUAVE


class Base:
    def __init__(self, tmp_path) -> None:
        self.db = tmp_path / "data.sqlite3"
        self.ajustes = Ajustes(self.db)
        self.ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000, **PULSO},
                             desde=DESDE_SIEMPRE)
        self.store = DataStore(self.db)

    @property
    def historial(self):
        return self.ajustes.historial_fc()

    def actividad(self, ident: str, segundos: int, pulso, velocidad, *, vueltas=None) -> None:
        v = [velocidad(i) for i in range(segundos)]
        distancia, d = [], 0.0
        for x in v:
            distancia.append(round(d, 1))
            d += x or 0.0
        self.store.save_activities([Activity(
            activity_id=ident, activity_date=HOY, activity_type="running", name="Garmin", duration_seconds=segundos,
            distance_meters=round(d), avg_hr=150, start_time_local=f"{HOY.isoformat()} 08:00:00")])
        if vueltas:
            self.store.save_activity_laps([ActivityLap(ident, i, duration_seconds=s, distance_meters=s * 3.0,
                                                       avg_hr=150, intensity_type=tipo)
                                           for i, (tipo, s) in enumerate(vueltas, start=1)])
        self.store.guardar_detalle(ident, {
            "t": [float(i) for i in range(segundos)], "distancia": distancia,
            "pulso": [pulso(i) for i in range(segundos)], "velocidad": v,
            "altura": [None] * segundos, "potencia": [None] * segundos})

    def plan(self, bloques: list[str], titulo: str = "Series 6×4′") -> None:
        Planes(self.db).crear({
            "nombre": "plan inventado", "apartados": [{"titulo": "Sesiones", "parte": "sesiones_clave"}],
            "carreras": [{"apartado": 0, "nombre": "Maratón inventado", "fecha": "2027-03-07", "objetivo": "",
                          "estado": "", "principal": True}],
            "sesiones": [{"apartado": 0, "fecha": HOY.isoformat(), "titulo": titulo, "bloques": bloques,
                          "clave": False}]}, datetime(2026, 11, 1, 9, 0))


@pytest.fixture
def base(tmp_path) -> Base:
    return Base(tmp_path)


def _series_del_plan(base: Base) -> dict:
    base.actividad("series", TOTAL, _pulso, _velocidad)
    base.plan(["10' calentar", "6x4' a 4:05 (2' rec)", "10' soltar"])
    s = escritorio.sesion(base.store, base.historial, "series")
    assert s is not None
    return s


# -- R2, R3 (R-454, R-455, C-575): the repetitions from the plan and their table ----------------------------------------

def test_repeticiones_del_plan_tabla_y_baja_en_un_minuto(base):  # R2 · R3 · C-575
    s = _series_del_plan(base)
    reps = s["repeticiones"]
    assert [r["n"] for r in reps] == [1, 2, 3, 4, 5, 6]
    assert [(r["inicio_s"], r["fin_s"]) for r in reps] == [(_inicio(k), _inicio(k) + REP) for k in range(6)]
    assert [r["ritmo_s_km"] for r in reps] == RITMOS
    assert [r["pulso_max"] for r in reps] == [161 + k for k in range(6)]
    medias = [round(sum(_pulso_rep(k, x) for x in range(REP)) / REP) for k in range(6)]
    assert [r["pulso_medio"] for r in reps] == medias
    assert [r["baja_1min"] for r in reps] == BAJA  # HR at the end − HR 60 s later
    # what the plan asked: 4:05 ± 5 % (as the 124), no HR range (it asked a pace)
    rapido, lento = reps[0]["objetivo"]["ritmo"]
    assert (round(rapido, 2), round(lento, 2)) == (232.75, 257.25)
    assert reps[0]["objetivo"]["pulso"] is None and reps[0]["objetivo"]["texto"] == "a 4:05 /km"
    assert [r["dentro"] for r in reps] == [True] * 5 + [False]  # the 6th, 4:20: out (orange)
    assert [r["llega_s"] for r in reps] == LLEGA  # to Z4: it asked a pace


def test_lectura_primera_y_ultima(base):  # R4 (R-455)
    s = _series_del_plan(base)
    frase = s["lectura"]
    assert "Z4" in frase and "cada vez antes" in frase
    assert "rep 1: a los 36 s" in frase and "rep 6: a los 13 s" in frase
    assert "la última se te fue a 4:20 /km" in frase


def test_repeticiones_con_zona_pedida(base):  # R2 · R3: a zone asked → HR box, «dentro» by the HR
    base.actividad("zona", TOTAL, _pulso, _velocidad)
    base.plan(["10' calentar", "6x4' Z4 (2' rec)", "10' soltar"], "Series en Z4")
    reps = escritorio.sesion(base.store, base.historial, "zona")["repeticiones"]
    assert len(reps) == 6
    assert reps[0]["objetivo"]["pulso"] == [156, 168] and reps[0]["objetivo"]["ritmo"] is None
    assert all(r["dentro"] is True for r in reps)  # every mean HR inside Z4
    lectura = escritorio.sesion(base.store, base.historial, "zona")["lectura"]
    assert "Z4" in lectura and "la última" in lectura and "dentro de lo pedido" in lectura


# -- R5: without a plan, the laps of the watch; without either, nothing ---------------------------------------------

def test_sin_plan_las_vueltas_de_intervalo(base):  # R5
    vueltas = [("WARMUP", 600), ("INTERVAL", 240), ("RECOVERY", 120), ("INTERVAL", 240), ("RECOVERY", 120),
               ("INTERVAL", 240), ("RECOVERY", 30)]
    total = sum(s for _, s in vueltas)

    def velocidad(i: int) -> float:
        return 4.0 if any(600 + k * 360 <= i < 840 + k * 360 for k in range(3)) else SUAVE

    def pulso(i: int) -> float:
        return 165.0 if any(600 + k * 360 <= i < 840 + k * 360 for k in range(3)) else 140.0

    base.actividad("vueltas", total, pulso, velocidad, vueltas=vueltas)
    s = escritorio.sesion(base.store, base.historial, "vueltas")
    reps = s["repeticiones"]
    assert [(r["inicio_s"], r["fin_s"]) for r in reps] == [(600, 840), (960, 1200), (1320, 1560)]
    assert [r["ritmo_s_km"] for r in reps] == [250, 250, 250]
    assert all(r["objetivo"] is None and r["dentro"] is None for r in reps)  # nothing asked: no colour
    assert [r["baja_1min"] for r in reps] == [25, 25, None]  # the last, 30 s behind it: «—»
    assert s["lectura"] and "Z4" in s["lectura"] and "se te fue" not in s["lectura"]


def test_sin_plan_ni_vueltas_no_hay_repeticiones(base):  # R5
    base.actividad("rodaje", 1800, lambda i: 140.0, lambda i: 3.0)
    s = escritorio.sesion(base.store, base.historial, "rodaje")
    assert s["repeticiones"] == [] and s["lectura"] is None
    assert s["ventana"] == {"desde": 0, "hasta": 1800, "fin": 1800}  # the window stays


def test_ruta_sesion_lleva_repeticiones_y_lectura(tmp_path):  # R1-R4 through the web
    web = Base(tmp_path)
    cliente = TestClient(crear_app(RegistroComidas(web.db), MagicMock(), web.ajustes, hoy=lambda: HOY,
                                   objetivos=ObjetivosDia(web.db), store=web.store, actualizar_garmin=MagicMock(),
                                   ahora=lambda: datetime(2026, 12, 3, 10)))
    web.actividad("series", TOTAL, _pulso, _velocidad)
    web.plan(["10' calentar", "6x4' a 4:05 (2' rec)", "10' soltar"])
    datos = cliente.get("/api/escritorio/sesion/series").json()
    assert len(datos["repeticiones"]) == 6 and "a los 13 s" in datos["lectura"]
    zoom = cliente.get(f"/api/escritorio/sesion/series?desde={_inicio(2) - 30}&hasta={_inicio(2) + REP + 60}").json()
    assert len(zoom["serie"]["t"]) == REP + 90  # R1: the window at 1 point per second
    assert zoom["serie"]["t"][:2] == [_inicio(2) - 30, _inicio(2) - 29]


# -- the detail the reviewer of the 140 left: a GPS jump over more than one km ----------------------------------------

def test_vueltas_por_km_salto_de_gps_de_mas_de_un_km():
    # 0 → 900 m in 300 s, then a jump to 2300 m, then on to 3020 m
    puntos = [(float(i), 1.0, 3.0 * i, 150.0, 3.0) for i in range(301)]
    puntos += [(301.0, 1.0, 2300.0, 150.0, 3.0)]
    puntos += [(301.0 + i, 1.0, 2300.0 + 3.0 * i, 150.0, 3.0) for i in range(1, 241)]
    vueltas = escritorio._vueltas_por_km(puntos, 1, "correr")
    assert [v["etiqueta"] for v in vueltas] == ["0-2", "2-3", "3-3,0"]  # one lap over the jump, not two
    assert round(sum(v["distancia_m"] for v in vueltas)) == round(puntos[-1][2])
