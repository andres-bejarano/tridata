"""Unit 125 (REC-65 of `ver-fitness`, R-391..R-394): Tu forma, to study it as in Intervals.icu.

What the server adds to the load series of GET /api/fitness (`fitness.carga`): the state of each day by its freshness
(the five bands of Intervals.icu), the activities of each day with the load of each one (named by content, unit 123),
the HR max and rest in force that day (for the «i» of the load) and the first day of the history (R5). The load, the
form, the fatigue and the freshness do not change. Every value is invented.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest
from test_fitness import ENTORNO, HOY, PULSO_A, PULSO_B, sembrar
from test_fitness_web import Web

from tridata import fitness
from tridata.metrics import compute_pmc, daily_tss, trimp_for_activity
from tridata.models import Activity
from tridata.nutricion import DESDE_SIEMPRE, Ajustes
from tridata.storage import DataStore
from tridata.sync import ALL_SPORT_TYPES

SABADO = date(2026, 10, 17)  # the Saturday before HOY (Wednesday 21/10)
DESCANSO = date(2026, 10, 16)  # the Friday: nothing


@pytest.fixture(autouse=True)
def _entorno(monkeypatch):
    monkeypatch.setenv("TRIDATA_HR_MAX", str(ENTORNO[0]))
    monkeypatch.setenv("TRIDATA_HR_REST", str(ENTORNO[1]))


@pytest.fixture
def base(tmp_path):
    """Three weeks: a ride every Monday, Wednesday and Thursday, a long run on Saturday 17/10 (≈140 of load with the
    HR of PULSO_A) and that Saturday also a short swim; Friday 16/10, nothing."""
    db = tmp_path / "data.sqlite3"
    store, ajustes = DataStore(db), Ajustes(db)
    actividades = [Activity(activity_id=f"b{i}", activity_date=HOY - timedelta(days=i), activity_type="cycling",
                            name="Rodaje de prueba", duration_seconds=3600, distance_meters=30000, avg_hr=128)
                   for i in range(1, 21) if (HOY - timedelta(days=i)).weekday() in (0, 2, 3)]
    actividades += [
        Activity(activity_id="tirada", activity_date=SABADO, activity_type="running", name="Morning Run",
                 duration_seconds=6900, distance_meters=22000, avg_hr=130, start_time_local="2026-10-17T08:00:00"),
        Activity(activity_id="nado", activity_date=SABADO, activity_type="lap_swimming", name="Pool Swim",
                 duration_seconds=1200, distance_meters=1000, avg_hr=120, start_time_local="2026-10-17T18:30:00"),
    ]
    store.save_activities(actividades)
    ajustes.cambiar(PULSO_A, desde=DESDE_SIEMPRE)
    return store, ajustes


def _punto(carga: dict, dia: date) -> dict:
    (p,) = [p for p in carga["serie"] if p["fecha"] == dia.isoformat()]
    return p


# -- R1 · R-391, C-493: the state of a day by its freshness ---------------------------------------------------------

@pytest.mark.parametrize(("tsb", "clave", "nombre"), [
    (25, "pasado", "Pasado de fresco"), (10, "fresco", "Fresco"), (-8, "neutro", "Neutro"),
    (-20, "mejorando", "Mejorando"), (-35, "riesgo", "Riesgo"),
    # the edges, as the bands are read (the rounded freshness on screen)
    (20.4, "fresco", "Fresco"), (20.5, "pasado", "Pasado de fresco"), (5, "neutro", "Neutro"),
    (5.5, "fresco", "Fresco"), (-10, "mejorando", "Mejorando"), (-9.5, "neutro", "Neutro"),
    (-30, "riesgo", "Riesgo"), (-29.5, "mejorando", "Mejorando"),
])
def test_estado_por_frescura(tsb, clave, nombre):  # R1 · R-391, C-493
    estado = fitness.estado_forma(tsb)
    assert (estado["clave"], estado["nombre"]) == (clave, nombre)
    assert estado["frase"] and len(estado["frase"]) <= 60  # one short line


def test_cada_dia_lleva_su_estado_y_las_cinco_bandas(base):  # R1, R2 · R-391, R-392
    store, ajustes = base
    carga = fitness.carga(store, ajustes.historial_fc(), HOY, dias=42)
    for p in carga["serie"]:
        assert p["estado"] == fitness.estado_forma(p["tsb"])["clave"], p["fecha"]
    bandas = [(e["clave"], e["nombre"], e["desde"], e["hasta"]) for e in carga["estados"]]
    assert bandas == [("pasado", "Pasado de fresco", 20, None), ("fresco", "Fresco", 5, 20),
                      ("neutro", "Neutro", -10, 5), ("mejorando", "Mejorando", -30, -10),
                      ("riesgo", "Riesgo", None, -30)]
    assert all(e["frase"] for e in carga["estados"])


# -- R4 · R-394, C-496, C-497: the activities of a day and the load of each one ------------------------------------

def test_actividades_y_carga_del_dia(base):  # R4 · R-394, C-496, C-497
    store, ajustes = base
    carga = fitness.carga(store, ajustes.historial_fc(), HOY, dias=42)
    sabado = _punto(carga, SABADO)
    tirada, nado = (store.get_activity(i) for i in ("tirada", "nado"))
    carga_tirada = round(trimp_for_activity(tirada, [], (180, 55)), 1)
    assert carga_tirada == pytest.approx(140, abs=1)
    assert [a["actividad_id"] for a in sabado["actividades"]] == ["tirada", "nado"]  # in the order they were done
    t = sabado["actividades"][0]
    # named by content (unit 123), never Garmin's name
    assert (t["nombre"], t["deporte"], t["carga"]) == ("Tirada larga", "Carrera", carga_tirada)
    assert t["linea"].startswith("22,0 km a ")
    assert sabado["actividades"][1]["nombre"] == "Natación"
    # the load of the day is the sum of its activities (the same TRIMP as always)
    assert sabado["tss"] == pytest.approx(sum(a["carga"] for a in sabado["actividades"]), abs=0.11)
    # a day without anything: no activities («Día de descanso» on screen), load 0
    descanso = _punto(carga, DESCANSO)
    assert descanso["actividades"] == [] and descanso["tss"] == 0


def test_las_cifras_no_cambian(base):  # «NO debe haber cambiado»: the same calculation
    store, ajustes = base
    historial = ajustes.historial_fc()
    carga = fitness.carga(store, historial, HOY, dias=42)
    serie = compute_pmc(daily_tss(store.get_activities_with_laps(ALL_SPORT_TYPES), historial.limites))
    p = _punto(carga, SABADO)
    (s,) = [x for x in serie if x["date"] == SABADO]
    assert (p["tss"], p["ctl"], p["atl"], p["tsb"]) == tuple(round(s[k], 1) for k in ("tss", "ctl", "atl", "tsb"))


# -- R3 · R-393: the HR max and rest in force that day, for the «i» of the load ------------------------------------

def test_cada_dia_lleva_su_fc_vigente(base):  # R3 · R-393
    store, ajustes = base
    ajustes.cambiar(PULSO_B, desde=SABADO)
    carga = fitness.carga(store, ajustes.historial_fc(), HOY, dias=42)
    assert _punto(carga, SABADO - timedelta(days=1))["fc"] == {"max": 180, "reposo": 55, "confirmada": True}
    assert _punto(carga, SABADO)["fc"] == {"max": 186, "reposo": 50, "confirmada": True}


def test_sin_fc_confirmada_la_de_la_configuracion(tmp_path):  # R3 · R-393 (as the load: the environment's)
    db = tmp_path / "data.sqlite3"
    store = DataStore(db)
    sembrar(store, historia=10)
    carga = fitness.carga(store, Ajustes(db).historial_fc(), HOY, dias=14)
    assert carga["serie"][-1]["fc"] == {"max": ENTORNO[0], "reposo": ENTORNO[1], "confirmada": False}


# -- R5: less history than the period ------------------------------------------------------------------------------

def test_menos_historial_que_el_periodo(base):  # R5
    store, ajustes = base
    carga = fitness.carga(store, ajustes.historial_fc(), HOY, dias=365)
    primero = min(a["activity_date"] for a in store.get_activities_with_laps(ALL_SPORT_TYPES))
    assert carga["inicio"] == primero == carga["serie"][0]["fecha"]  # the chart starts where the data does
    assert len(carga["serie"]) < 365
    assert fitness.carga(store, ajustes.historial_fc(), HOY, dias=14)["inicio"] == primero  # the whole history's


def test_sin_actividades(tmp_path):  # R5 · G-47: nothing invented
    db = tmp_path / "data.sqlite3"
    carga = fitness.carga(DataStore(db), Ajustes(db).historial_fc(), HOY)
    assert carga["serie"] == [] and carga["hoy"] is None and carga["inicio"] is None


# -- through the API, one answer of a year (the screen cuts its periods from it) -----------------------------------

def test_api_fitness_trae_lo_de_tu_forma(tmp_path):  # R1-R5
    web = Web(tmp_path)
    web.ajustes.cambiar(PULSO_A, desde=DESDE_SIEMPRE)
    f = web.cliente.get("/api/fitness?dias=365").json()["carga"]
    h = f["hoy"]
    assert h == f["serie"][-1]
    assert {"estado", "actividades", "fc"} <= set(h)
    assert [e["clave"] for e in f["estados"]] == ["pasado", "fresco", "neutro", "mejorando", "riesgo"]
    (ayer,) = [p for p in f["serie"] if p["fecha"] == (HOY - timedelta(days=1)).isoformat()]
    assert [a["actividad_id"] for a in ayer["actividades"]] == ["c-ayer"]
    assert ayer["actividades"][0]["carga"] == ayer["tss"]
