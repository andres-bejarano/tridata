"""Bug 149: a triathlon (Garmin's `multi_sport`) did not reach the history nor the load, and brought no legs.

The double of Garmin answers with the REAL shape of `get_activity` for a multisport parent and its children
(`metadataDTO.childIds`, `childActivityTypes`, `summaryDTO` per child, `metadataDTO.parentId`) and of
`get_activity_splits` per child; every value is invented. The database is a real SQLite in a temporary folder.
No network: the client never logs in (the `api` is the double).
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from garminconnect import GarminConnectTooManyRequestsError

from tridata.conversaciones.contexto import _entreno
from tridata.exporters import MarkdownExporter
from tridata.hoy import entreno
from tridata import fitness
from tridata.fitness import _de_la_carrera
from tridata.garmin_client import GarminClient
from tridata.mcp_server import list_activities
from tridata.metrics import daily_tss, trimp_for_activity
from tridata.nutricion.gasto import estimar_gasto
from tridata.nutricion.margen import ConfigGasto
from tridata.nutricion.macros import horas_por_dia
from tridata.plan import semanas as semanas_plan
from tridata.plan.semanas import _de_garmin
from tridata.storage import DataStore
from tridata.sync import ALL_SPORT_TYPES, SyncService

DIA = date(2026, 6, 28)
PADRE = 900000100
# (id, type, start, duration s, distance m, avg HR, max HR, kcal, laps) — invented
HIJAS = (
    (900000001, "open_water_swimming", "09:30:17", 1500.0, 1300.0, 130.0, 150.0, 350.0, 3),
    (900000002, "transition_v2", "09:55:17", 240.0, 480.0, 135.0, 145.0, 30.0, 1),
    (900000003, "cycling", "09:59:17", 5000.0, 39000.0, 158.0, 175.0, 1200.0, 4),
    (900000004, "transition_v2", "11:22:37", 120.0, 250.0, 140.0, 150.0, 15.0, 1),
    (900000005, "running", "11:24:37", 2400.0, 9800.0, 172.0, 185.0, 600.0, 5),
)
DEPORTES = {"open_water_swimming", "cycling", "running"}
DURACION_PADRE = sum(h[3] for h in HIJAS)
DISTANCIA_PADRE = sum(h[4] for h in HIJAS)


def _listado_padre() -> dict[str, Any]:
    """The parent as the list of the day gives it (`get_activities_by_date`): no `childIds`, no HR."""
    return {"activityId": PADRE, "activityName": "Triatlón inventado", "activityType": {"typeKey": "multi_sport"},
            "startTimeLocal": f"{DIA.isoformat()} 09:30:17", "duration": DURACION_PADRE,
            "distance": DISTANCIA_PADRE, "averageHR": None, "maxHR": 185.0, "calories": 2195.0,
            "eventType": {"typeKey": "race"}}


def _detalle_padre(con_hijas: bool = True) -> dict[str, Any]:
    meta: dict[str, Any] = {"parentId": None}
    if con_hijas:
        meta["childIds"] = [h[0] for h in HIJAS]
        meta["childActivityTypes"] = [h[1] for h in HIJAS]
    return {"activityId": PADRE, "activityName": "Triatlón inventado", "activityTypeDTO": {"typeKey": "multi_sport"},
            "isMultiSportParent": None, "metadataDTO": meta, "locationName": "Inventada",
            "summaryDTO": {"startTimeLocal": f"{DIA.isoformat()}T09:30:17.0", "duration": DURACION_PADRE,
                           "distance": DISTANCIA_PADRE, "averageHR": None, "maxHR": 185.0}}


# The keys of `summaryDTO` of a real leg (read only, `.runtime/P-20261203-8f7e40ec/garmin-claves-hija.txt`), with
# invented values: they are NOT those of the list of the day (`trainingEffect`, `averageSWOLF`, `strideLength`…).
_POR_DEPORTE: dict[str, dict[str, Any]] = {
    "open_water_swimming": {"averageSWOLF": 48.0, "averageSwimCadence": 27.0, "totalNumberOfStrokes": 640.0,
                            "averageTemperature": 19.0, "averageStrokeDistance": 2.0},
    "running": {"averageRunCadence": 170.0, "strideLength": 112.0, "verticalOscillation": 8.5,
                "groundContactTime": 245.0, "averagePower": 290.0, "steps": 6800},
    "cycling": {"averagePower": 180.0},
}


def _detalle_hija(hija: tuple) -> dict[str, Any]:
    aid, tipo, hora, dur, dist, fc, fcmax, kcal, _ = hija
    resumen = {"startTimeLocal": f"{DIA.isoformat()}T{hora}.0", "startTimeGMT": f"{DIA.isoformat()}T{hora}.0",
               "duration": dur, "elapsedDuration": dur, "movingDuration": dur - 10, "distance": dist,
               "averageHR": fc, "maxHR": fcmax, "minHR": fc - 30, "calories": kcal, "bmrCalories": 20.0,
               "averageSpeed": dist / dur, "averageMovingSpeed": dist / dur, "maxSpeed": dist / dur * 1.5,
               "elevationGain": 10.0, "elevationLoss": 9.0, "trainingEffect": 3.1, "anaerobicTrainingEffect": 1.2,
               "trainingEffectLabel": "TEMPO", "activityTrainingLoad": 80.0, **_POR_DEPORTE.get(tipo, {})}
    return {"activityId": aid, "activityName": f"Tramo {tipo}", "activityTypeDTO": {"typeKey": tipo},
            "isMultiSportParent": None, "metadataDTO": {"parentId": PADRE, "childIds": None}, "summaryDTO": resumen}


def _vueltas(hija: tuple) -> dict[str, Any]:
    aid, _, _, dur, dist, fc, fcmax, _, n = hija
    return {"activityId": aid, "lapDTOs": [
        {"lapIndex": i, "distance": dist / n, "duration": dur / n, "averageSpeed": dist / dur,
         "averageHR": fc + i - 1, "maxHR": fcmax} for i in range(1, n + 1)]}


class ApiDoble:
    """What `garminconnect.Garmin` answers, with the real shape. `fallos` maps an id to the exception its
    `get_activity` raises; `sin_hijas` gives the parent without `childIds`."""

    def __init__(self, fallos: dict[int, BaseException] | None = None, sin_hijas: bool = False) -> None:
        self.fallos = dict(fallos or {})
        self.sin_hijas = sin_hijas
        self.pedidas: list[int] = []

    def get_activities_by_date(self, start: str, end: str) -> list[dict[str, Any]]:
        return [_listado_padre()] if start <= DIA.isoformat() <= end else []

    def get_activity(self, activity_id: int | str) -> dict[str, Any]:
        aid = int(activity_id)
        self.pedidas.append(aid)
        if aid in self.fallos:
            raise self.fallos[aid]
        if aid == PADRE:
            return _detalle_padre(con_hijas=not self.sin_hijas)
        return _detalle_hija(next(h for h in HIJAS if h[0] == aid))

    def get_activity_splits(self, activity_id: int | str) -> dict[str, Any]:
        return _vueltas(next(h for h in HIJAS if h[0] == int(activity_id)))


class ClienteDoble(GarminClient):
    """The real `GarminClient` over `ApiDoble`: never logs in, and the daily metrics of the pass give nothing."""

    def __init__(self, api: ApiDoble) -> None:  # noqa: D107 - no credentials, no token folder
        self._api = api  # type: ignore[assignment]

    def login(self) -> None:
        return None

    def get_daily_stats(self, day): return None  # noqa: E704
    def get_sleep(self, day): return None  # noqa: E704
    def get_hrv(self, day): return None  # noqa: E704
    def get_vo2max(self, day): return None  # noqa: E704
    def get_training_readiness(self, day): return None  # noqa: E704
    def get_training_status(self, day): return None  # noqa: E704
    def get_body_battery(self, day): return None  # noqa: E704
    def get_spo2(self, day): return None  # noqa: E704
    def get_respiration(self, day): return None  # noqa: E704
    def get_floors(self, day): return None  # noqa: E704
    def get_intensity_minutes(self, day): return None  # noqa: E704
    def get_hydration(self, day): return None  # noqa: E704
    def get_personal_records(self): return []  # noqa: E704
    def get_race_predictions(self): return None  # noqa: E704
    def entrenos_programados(self, desde, hasta): return []  # noqa: E704


@pytest.fixture
def store(tmp_path) -> DataStore:
    return DataStore(tmp_path / "data.sqlite3")


def _pasada(store: DataStore, api: ApiDoble) -> SyncService:
    servicio = SyncService(ClienteDoble(api), store)
    servicio.sync(since=DIA, until=DIA, revalidate_days=0)
    return servicio


def _del_dia(store: DataStore) -> dict[str, dict]:
    """Everything saved that day, the parent too."""
    return {a["activity_id"]: a for a in store.activities_between(DIA, DIA, con_padres=True)}


# -- R1 (portante): the children are asked and saved as normal activities -------------------------------------------

def test_r1_las_hijas_se_guardan_como_actividades_normales(store):
    _pasada(store, ApiDoble())

    guardadas = _del_dia(store)
    assert str(PADRE) in guardadas  # the parent stays
    for aid, tipo, hora, dur, dist, fc, _, kcal, _ in HIJAS:
        hija = guardadas.get(str(aid))
        assert hija is not None, f"la hija {aid} ({tipo}) no se guardó"
        assert hija["activity_type"] == tipo
        assert hija["avg_hr"] == fc
        assert hija["calories"] == kcal
        assert hija["duration_seconds"] == dur
        assert hija["distance_meters"] == dist
        assert hija["start_time_local"] == f"{DIA.isoformat()} {hora}"
        assert hija["activity_date"] == DIA.isoformat()
        assert hija["moving_duration_seconds"] == dur - 10
        assert hija["training_effect_aerobic"] == 3.1
        assert hija["training_effect_anaerobic"] == 1.2
        assert (hija["elevation_gain_m"], hija["elevation_loss_m"]) == (10.0, 9.0)
        assert hija["parent_activity_id"] == str(PADRE)
    natacion, carrera = guardadas[str(900000001)], guardadas[str(900000005)]
    assert (natacion["avg_swolf"], natacion["avg_swim_cadence"], natacion["total_strokes"]) == (48.0, 27.0, 640.0)
    assert natacion["avg_water_temp_c"] == 19.0
    assert (carrera["avg_cadence"], carrera["avg_stride_length_cm"]) == (170.0, 112.0)
    assert (carrera["avg_vertical_oscillation_cm"], carrera["avg_ground_contact_time_ms"]) == (8.5, 245.0)
    assert carrera["avg_power"] == 290.0


def test_r1_las_hijas_salen_en_list_activities_y_en_el_contexto(store):
    _pasada(store, ApiDoble())

    texto = list_activities(store, DIA.isoformat(), DIA.isoformat())
    for aid, tipo, *_ in HIJAS:
        assert (f"id {aid}" in texto) == (tipo in DEPORTES), tipo
    assert f"id {PADRE}" not in texto  # the parent stays out of the lists, as before
    assert "(3)" in texto
    for sport, aid in (("swimming", 900000001), ("cycling", 900000003), ("running", 900000005)):
        assert f"id {aid}" in list_activities(store, DIA.isoformat(), DIA.isoformat(), sport=sport)

    # the context of the team reads the trainings of each day from `activities_between` (`_entreno`)
    deportes = {_entreno(store, a)["id"]: _entreno(store, a)["deporte"] for a in store.activities_between(DIA, DIA)}
    assert deportes.get(str(900000001)) == "Natación"
    assert deportes.get(str(900000003)) == "Bici"
    assert deportes.get(str(900000005)) == "Carrera"


# -- R2: the laps of each child, as those of any activity -----------------------------------------------------------

def test_r2_las_vueltas_de_cada_hija_se_traen(store):
    servicio = _pasada(store, ApiDoble())
    servicio.sync_laps(limit=20)

    for aid, tipo, _, _, _, _, _, _, n in HIJAS:
        # the legs of a sport, as any activity of its sport; the transitions (not a sport) ask for none, as the
        # rest of the types outside `SyncService._LAP_TYPES` (fixed by test_running_exporter::test_lap_types_is_union)
        assert len(store.get_laps(str(aid))) == (n if tipo in DEPORTES else 0), tipo
    assert store.get_laps(str(PADRE)) == []  # the parent asks for none, as before


# -- R3: nothing counts twice; the load of the day takes swim, bike and run with their HR ----------------------------

def test_r3_la_carga_del_dia_suma_natacion_bici_y_carrera(store):
    _pasada(store, ApiDoble())

    leidas = store.get_activities_with_laps(ALL_SPORT_TYPES)
    ids = {a["activity_id"] for a in leidas}
    assert str(PADRE) not in ids  # the parent stays out of the totals and the load
    assert {str(h[0]) for h in HIJAS if h[1] == "transition_v2"}.isdisjoint(ids)  # transitions are not a sport
    assert {str(h[0]) for h in HIJAS if h[1] in DEPORTES} == ids

    esperada = sum(trimp_for_activity(a, a["laps"]) for a in leidas)
    carga = daily_tss(leidas)
    assert esperada > 0
    assert carga[DIA] == pytest.approx(esperada)


def test_r3_las_kcal_de_ejercicio_del_dia_son_las_de_los_tramos(store):
    """The expenditure of the day (`nutricion.gasto`, `nutricion.cierre`, `hoy.dia_a_medias`) sums the kcal of
    `activities_between` with `_daily_activity_aggregates`: the parent's would count the race twice."""
    _pasada(store, ApiDoble())
    kcal = sum(h[7] for h in HIJAS)
    del_dia = MarkdownExporter._daily_activity_aggregates(store.activities_between(DIA, DIA))
    assert del_dia[DIA.isoformat()]["exercise_calories"] == pytest.approx(kcal)
    gasto = estimar_gasto(ConfigGasto(basal_kcal=1600.0, kcal_por_paso=0.04), {"stat_date": DIA.isoformat(),
                          "steps": 20000}, store.activities_between(DIA, DIA))
    # bug 181 (R1): each leg adds its kcal minus the basal of its minutes (1600 / 1440 per minute)
    netas = sum(h[7] - round(1600.0 * h[3] / 60 / 1440, 1) for h in HIJAS)
    assert gasto["desglose"]["entreno_hecho_kcal"] == pytest.approx(netas)
    # the daily metrics of the coach (`get_daily_metrics`, from `export_all`) too
    exportadas = MarkdownExporter._daily_activity_aggregates(store.export_all()["activities"])
    assert exportadas[DIA.isoformat()]["exercise_calories"] == pytest.approx(kcal)


def test_r3_las_horas_de_entreno_del_dia_son_las_de_los_tramos(store):
    _pasada(store, ApiDoble())
    assert horas_por_dia(store, None, DIA, DIA)[DIA] == pytest.approx(DURACION_PADRE / 3600)


def test_r3_el_dia_y_el_coach_ven_los_tramos_no_el_padre(store):
    _pasada(store, ApiDoble())
    assert {e["actividad_id"] for e in entreno(store, DIA)} == {str(h[0]) for h in HIJAS}


def test_r3_las_transiciones_se_guardan(store):
    _pasada(store, ApiDoble())
    transiciones = [a for a in _del_dia(store).values() if a["activity_type"] == "transition_v2"]
    assert len(transiciones) == 2


def test_r3_la_semana_de_fitness_no_cuenta_el_triatlon_dos_veces(store):
    lunes = DIA - timedelta(days=DIA.weekday())
    _pasada(store, ApiDoble(sin_hijas=True))  # as today: only the parent, in «otros»
    solo_padre = fitness.semanas(store, None, DIA, 1, ultimo_lunes=lunes)[0]
    assert solo_padre["total"]["horas"] == round(DURACION_PADRE / 3600, 2)
    assert solo_padre["deportes"]["otros"]["horas"] == round(DURACION_PADRE / 3600, 2)

    _pasada(store, ApiDoble())
    semana = fitness.semanas(store, None, DIA, 1, ultimo_lunes=lunes)[0]
    assert semana["total"]["horas"] == round(DURACION_PADRE / 3600, 2)  # the legs replace the parent, not add to it
    assert semana["total"]["km"] == round(DISTANCIA_PADRE / 1000, 2)
    assert semana["deportes"]["nadar"]["horas"] == round(1500.0 / 3600, 2)
    assert semana["deportes"]["bici"]["horas"] == round(5000.0 / 3600, 2)
    assert semana["deportes"]["correr"]["horas"] == round(2400.0 / 3600, 2)
    assert semana["deportes"]["otros"]["horas"] == round(360.0 / 3600, 2)  # the two transitions, not the parent
    assert semana["total"]["carga"] > 0

    # the sessions of «otros» in the week (Fitness › semana › otros) are the two transitions
    detalle = fitness.actividades_semana(store, None, lunes, "otros", DIA)
    assert detalle["totales"]["sesiones"] == 2
    assert {a["actividad_id"] for a in detalle["actividades"]} == {"900000002", "900000004"}


# -- R4: the result of a triathlon of the plan still takes the parent ------------------------------------------------

def test_r4_el_resultado_de_la_carrera_sigue_tomando_el_padre(store):
    _pasada(store, ApiDoble())
    del_dia = semanas_plan._actividades(store, DIA, DIA)  # how Plan reads the day of a race
    assert str(PADRE) in {a["activity_id"] for a in del_dia}

    resultado = _de_garmin("Triatlón de Donostia", del_dia)
    assert resultado is not None
    assert resultado["km"] == round(DISTANCIA_PADRE / 1000, 1)
    con_padre = store.activities_between(DIA, DIA, con_padres=True)
    assert [a["activity_id"] for a in _de_la_carrera("Triatlón de Donostia", con_padre)] == [str(PADRE)]


def test_r4_en_fitness_los_tramos_del_triatlon_son_la_carrera(store, monkeypatch):
    _pasada(store, ApiDoble())
    monkeypatch.setattr(fitness, "_carreras_apuntadas", lambda _s, dias: {DIA.isoformat(): ["Triatlón de Donostia"]})
    carreras = fitness._carreras_de(store, store.activities_between(DIA, DIA))
    assert set(carreras) == {str(PADRE), *(str(h[0]) for h in HIJAS)}
    assert set(carreras.values()) == {"Triatlón de Donostia"}


# -- R5: the parents already saved get their children once, never duplicated; a 429 waits for another pass --------

def test_r5_un_padre_ya_guardado_recibe_sus_hijas_una_sola_vez(store):
    api = ApiDoble()
    # the parent already in the database (saved before the fix): the next pass brings its children
    store.save_activities(ClienteDoble(api).get_activities(DIA, DIA))
    servicio = SyncService(ClienteDoble(api), store)

    servicio.sync(since=DIA, until=DIA, revalidate_days=0)
    assert len(_del_dia(store)) == 1 + len(HIJAS)
    pedidas = len(api.pedidas)
    assert api.pedidas.count(PADRE) == 1

    servicio.sync(since=DIA, until=DIA, revalidate_days=1)
    servicio.sync(since=DIA, until=DIA, revalidate_days=0)
    assert len(api.pedidas) == pedidas  # not asked again on every pass
    assert len(_del_dia(store)) == 1 + len(HIJAS)  # nor duplicated


def test_r5_un_429_deja_el_padre_para_otra_pasada(store):
    api = ApiDoble(fallos={PADRE: GarminConnectTooManyRequestsError("429 Too Many Requests")})
    _pasada(store, api)  # the pass ends: no exception goes up
    assert set(_del_dia(store)) == {str(PADRE)}

    api.fallos.clear()
    _pasada(store, api)
    assert len(_del_dia(store)) == 1 + len(HIJAS)


# -- R6: without childIds, or a child failing, the pass goes on and the parent stays as today; retried next time ----

def test_r6_sin_childids_el_padre_queda_como_hoy_y_se_reintenta(store):
    api = ApiDoble(sin_hijas=True)
    _pasada(store, api)
    assert set(_del_dia(store)) == {str(PADRE)}

    api.sin_hijas = False
    _pasada(store, api)
    assert len(_del_dia(store)) == 1 + len(HIJAS)


def test_r6_si_falla_una_hija_no_se_guarda_ninguna_y_se_reintenta(store):
    api = ApiDoble(fallos={900000003: RuntimeError("Garmin Connect answered 500")})
    _pasada(store, api)
    assert set(_del_dia(store)) == {str(PADRE)}

    api.fallos.clear()
    _pasada(store, api)
    assert len(_del_dia(store)) == 1 + len(HIJAS)
