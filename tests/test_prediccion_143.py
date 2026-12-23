"""Unit 143 (REC-77 of `ver-fitness`, R-450..R-452, G-87): TriData on the computer, «Predicción» — for 5 km, 10 km,
Behobia (20 km), half and marathon, always a range «between A and B», the most likely with its pace per km and each
method with its number: Garmin's predictor (`race_predictions`), Riegel (t × (d2/d1)^1,06) from the best mark of 5 km
or more of the last 12 weeks and, in half and marathon, the correction by weekly km of 6 months (2/3) and long runs
(1/3). Whether the km are there, and the HR at that pace in the recent long sessions.

Plans v65: R-450 (C-569), R-451, R-452 (C-571) · G-87. Unit level for the pure module (`prediccion`) and integration
for its route; the page is the E2E's (E2E-32). Criterio portante: R1 (R-450), the range with each method. Every value
is invented: the sessions, the HR, the paces, the predictions.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient

from tridata import escritorio, escritorio_tendencias, prediccion
from tridata.models import Activity, RacePrediction
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 12, 3)
ZONAS = [[55, 124], [125, 145], [146, 155], [156, 168], [169, 180]]  # Z3 from 146 to 155
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
MEDIA_M = 21097.5
MARATON_M = 42195.0
MEDIA_S = 5525  # the best half of C-569: 1:32:05
RITMO_MARATON = 283  # 4:43 /km, the most likely of C-569
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def _limpio(monkeypatch):
    monkeypatch.setenv("TRIDATA_HR_MAX", "190")
    monkeypatch.setenv("TRIDATA_HR_REST", "60")
    escritorio.olvidar()
    escritorio_tendencias.olvidar()
    prediccion.olvidar()


def _detalle(segundos: int, pulso, velocidad) -> dict[str, list[float | None]]:
    """A series of `segundos` points, one per second, with its distance added from the speed."""
    v = [velocidad(i) for i in range(segundos)]
    distancia, d = [], 0.0
    for x in v:
        distancia.append(round(d, 3))
        d += x or 0.0
    return {"t": [float(i) for i in range(segundos)], "distancia": distancia,
            "pulso": [pulso(i) for i in range(segundos)], "velocidad": v,
            "altura": [None] * segundos, "potencia": [None] * segundos}


# -- G-87: Riegel --------------------------------------------------------------------------------------------------------

def test_riegel_con_exponente_1_06():  # R1 · G-87
    assert prediccion.EXPONENTE == 1.06
    assert prediccion.riegel(1000, 1000, 2000) == pytest.approx(1000 * 2 ** 1.06)
    # the best half of C-569 (1:32:05) → marathon 3:12
    t = prediccion.riegel(MEDIA_S, MEDIA_M, MARATON_M)
    assert t == pytest.approx(11519, abs=1)
    assert prediccion.texto_tiempo(t) == "3:12"
    # the same distance is the same mark
    assert prediccion.riegel(1500, 5000, 5000) == 1500


def test_texto_tiempo():  # R1: hours and minutes from an hour on, minutes and seconds under it
    assert prediccion.texto_tiempo(11946.7) == "3:19"
    assert prediccion.texto_tiempo(5525) == "1:32"
    assert prediccion.texto_tiempo(1290) == "21:30"
    assert prediccion.texto_tiempo(3599.6) == "1:00"


def test_mejores_tramos_de_una_sesion():  # R1 · G-87: «tramo de una sesión», 5 km or more
    # 24 km at 4 m/s → 5 km in 1250 s, 10 km in 2500, half in 5275 (21.097,5 / 4 rounded up); no marathon
    tramos = prediccion.mejores_tramos(_detalle(6000, lambda i: 150.0, lambda i: 4.0))
    assert tramos[5000]["segundos"] == 1250
    assert tramos[10000]["segundos"] == 2500
    assert tramos[MEDIA_M]["segundos"] == 5275
    assert MARATON_M not in tramos
    # a fast 5 km (5 m/s, 1000 s) in the middle of a slow session is found, with where it starts
    rapido = prediccion.mejores_tramos(_detalle(5000, lambda i: 150.0, lambda i: 5.0 if 2000 <= i < 3000 else 3.0))
    assert rapido[5000]["segundos"] == 1000 and rapido[5000]["desde_s"] == pytest.approx(2000, abs=1)
    # nothing of 5 km: no mark
    assert prediccion.mejores_tramos(_detalle(1000, lambda i: 150.0, lambda i: 3.0)) == {}
    assert prediccion.mejores_tramos({"t": [], "distancia": [], "pulso": [], "velocidad": []}) == {}


# -- G-87: the range --------------------------------------------------------------------------------------------------------

def test_horquilla_con_tres_metodos():  # R1 · C-569: 3:12-3:27, most likely 3:19 · 4:43 /km
    h = prediccion.horquilla([11519.0, 11880.0, 12441.3], MARATON_M)
    assert (h["desde_s"], h["hasta_s"]) == (11519, 12441)
    assert h["probable_s"] == pytest.approx(11947, abs=1)
    assert h["ritmo_s_km"] == RITMO_MARATON
    assert h["texto"] == "entre 3:12 y 3:27"
    assert h["probable"] == "3:19" and h["ritmo"] == "4:43 /km"


def test_horquilla_con_un_solo_metodo_nunca_es_un_numero_solo():  # R3 · G-87: ± 2,5 % around it
    h = prediccion.horquilla([11880.0], MARATON_M)
    assert h["desde_s"] < 11880 < h["hasta_s"]
    assert h["texto"] == "entre 3:13 y 3:23" and h["probable"] == "3:18"
    # two methods very close: the range still opens to ± 2,5 % of the most likely
    junto = prediccion.horquilla([11880.0, 11900.0], MARATON_M)
    assert junto["desde_s"] <= round(11890 * 0.975) and junto["hasta_s"] >= round(11890 * 1.025)
    assert prediccion.horquilla([], MARATON_M) is None


# -- G-87: the correction by weekly km (2/3) and long runs (1/3) ------------------------------------------------------

def test_forma_dos_tercios_km_un_tercio_tiradas():  # R1 · G-87
    assert prediccion.forma(52, 68, 3, 4) == pytest.approx(2 / 3 * 52 / 68 + 1 / 3 * 3 / 4)
    assert prediccion.forma(80, 68, 6, 4) == 1.0  # more than asked does not go over 100 %
    assert prediccion.forma(0, 68, 0, 4) == 0.0


def test_corregir_por_km_maraton_y_media():  # R1 · G-87: the marathon 3:12 with 52 of 68 km and 3 of 4 → 3:27
    f = prediccion.forma(52, 68, 3, 4)
    corregido = prediccion.corregir(11519.0, f, "maraton")
    assert prediccion.texto_tiempo(corregido) == "3:27"
    assert prediccion.corregir(11519.0, 1.0, "maraton") == 11519.0  # in shape: Riegel as it is
    assert prediccion.corregir(5525.0, 0.5, "media") > 5525.0
    # the half is corrected less than the marathon for the same shape
    assert prediccion.corregir(5525.0, 0.5, "media") / 5525 < prediccion.corregir(11519.0, 0.5, "maraton") / 11519


# -- the HR at the predicted pace (R-451) ---------------------------------------------------------------------------------

def _pulso_a_ritmo(detalle, ritmo_s_km):
    """What the app runs for the HR at a pace (`prediccion._figuras` and its reading), one session at a time."""
    return prediccion._pulso_de(prediccion._a_ritmo(prediccion._minutos(detalle), ritmo_s_km))


def test_pulso_a_ese_ritmo_y_su_deriva():  # R2 · R-451
    v = 1000 / RITMO_MARATON
    # 2 h at 4:43 /km, the HR climbing from 145 to 157
    d = _detalle(7200, lambda i: 145 + 12 * i / 7200, lambda i: v)
    r = _pulso_a_ritmo(d, RITMO_MARATON)
    assert r["minutos"] == 110  # without the first 10
    assert 150 <= r["pulso"] <= 152
    assert 2 < r["deriva_pct"] < 6
    # ± 5 s/km: 4:49 is outside
    assert _pulso_a_ritmo(_detalle(7200, lambda i: 150.0, lambda i: 1000 / 289), RITMO_MARATON) is None
    assert _pulso_a_ritmo(_detalle(7200, lambda i: 150.0, lambda i: 1000 / 288), RITMO_MARATON) is not None


# -- R1-R4 from the store ------------------------------------------------------------------------------------------------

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

    def actividad(self, ident: str, dia: date, segundos: int, pulso=None, velocidad=None, *,
                  metros: float | None = None, nombre: str = "Garmin") -> None:
        """With `pulso` and `velocidad`, a session with its series; with `metros`, only its summary."""
        detalle = _detalle(segundos, pulso, velocidad) if velocidad is not None else None
        if detalle is not None:
            ultimo = detalle["distancia"][-1] + (detalle["velocidad"][-1] or 0.0)
            metros = ultimo
        self.store.save_activities([Activity(
            activity_id=ident, activity_date=dia, activity_type="running", name=nombre, duration_seconds=segundos,
            distance_meters=metros, avg_hr=140, start_time_local=f"{dia.isoformat()} 08:00:00")])
        if detalle is not None:
            self.store.guardar_detalle(ident, detalle)

    def garmin(self, dia: date = date(2026, 11, 30), **tiempos) -> None:
        self.store.save_race_predictions(RacePrediction(prediction_date=dia, **tiempos))


MEDIA_DIA = HOY - timedelta(weeks=5)
LARGAS = [HOY - timedelta(days=d) for d in (10, 24, 38)]


def _c569(b: Base, *, garmin: bool = True) -> None:
    """C-569: Garmin 3:18, the best half 1:32:05 five weeks ago, 52 km per week of 6 months, 3 long runs of 28 km in
    the last 8 weeks (at 4:43 /km, the HR from 145 to 157)."""
    if garmin:
        b.garmin(time_5k_seconds=1260, time_10k_seconds=2640, time_half_marathon_seconds=5640,
                 time_marathon_seconds=11880)
    v_media = MEDIA_M / MEDIA_S
    b.actividad("media", MEDIA_DIA, MEDIA_S + 1, lambda i: 168.0, lambda i: v_media, nombre="Media de Valencia")
    v = 1000 / RITMO_MARATON
    largo = round(28000 / v) + 1
    for k, dia in enumerate(LARGAS):
        b.actividad(f"larga{k}", dia, largo, lambda i, n=largo: 145 + 12 * i / n, lambda i: v, nombre="Tirada larga")
    # the rest of the 6 months in summaries of 2 runs a week: 52 × 26 km in all
    hechos = MEDIA_M + 3 * (largo * v)
    resto = (52 * 26 * 1000 - hechos) / 52
    for k in range(26):
        for j in range(2):
            b.actividad(f"rodaje{k}-{j}", HOY - timedelta(days=7 * k + 2 + 3 * j), round(resto * 0.36),
                        metros=resto)


@pytest.fixture
def base(tmp_path) -> Base:
    return Base(tmp_path)


def test_maraton_c569_horquilla_con_los_tres_metodos(base):  # R1 · C-569 — criterio portante
    _c569(base)
    p = prediccion.prediccion(base.store, base.historial, HOY, "maraton")
    assert p["distancia"] == "maraton" and p["nombre"] == "Maratón"
    por_id = {m["id"]: m for m in p["metodos"]}
    assert set(por_id) == {"riegel", "garmin", "km"}
    assert por_id["riegel"]["texto"] == "3:12"
    assert por_id["garmin"]["texto"] == "3:18"
    assert por_id["km"]["texto"] == "3:27"
    h = p["horquilla"]
    assert h["texto"] == "entre 3:12 y 3:27"
    assert h["probable"] == "3:19" and h["ritmo"] == "4:43 /km"
    # in the order of the timeline
    assert [m["id"] for m in p["metodos"]] == ["riegel", "garmin", "km"]
    assert "media" in por_id["riegel"]["etiqueta"] and "Riegel" in por_id["riegel"]["etiqueta"]


def test_maraton_cada_metodo_explica_su_origen(base):  # R3 · R-452
    _c569(base)
    p = prediccion.prediccion(base.store, base.historial, HOY, "maraton")
    por_id = {m["id"]: m for m in p["metodos"]}
    riegel = por_id["riegel"]["explica"]
    assert riegel["sesion"] == {"actividad_id": "media", "fecha": MEDIA_DIA.isoformat(), "nombre": "Media de Valencia"}
    assert "1:32:05" in riegel["texto"] and "1,06" in riegel["formula"]
    garmin = por_id["garmin"]["explica"]
    assert garmin["sesion"] is None and "30 nov" in garmin["texto"]
    km = por_id["km"]["explica"]
    assert "52" in km["texto"] and "68" in km["texto"] and "Runalyze" in km["texto"]
    assert "2/3" in km["formula"] and "1/3" in km["formula"]


def test_maraton_te_dan_los_km_y_el_pulso(base):  # R2 · R-451
    _c569(base)
    p = prediccion.prediccion(base.store, base.historial, HOY, "maraton")
    km = p["km"]
    assert (km["semana"], km["pide"]) == (52, 68)
    assert (km["largas"], km["largas_pide"], km["larga_km"]) == (3, 4, 28)
    assert km["texto_semana"] == "52 de 68" and km["texto_largas"] == "3 de 4"
    pulso = p["pulso"]
    assert pulso["ritmo"] == "4:43 /km"
    assert 150 <= pulso["pulso"] <= 152 and pulso["zona"] == 3
    assert 2 < pulso["deriva_pct"] < 6
    assert sorted(s["actividad_id"] for s in pulso["sesiones"]) == ["larga0", "larga1", "larga2"]
    assert all(s["pulso"] and s["fecha"] for s in pulso["sesiones"])


def test_media_lleva_correccion_y_5k_no(base):  # R1: the correction only in half and marathon
    _c569(base)
    media = prediccion.prediccion(base.store, base.historial, HOY, "media")
    assert [m["id"] for m in media["metodos"]] == sorted(
        [m["id"] for m in media["metodos"]], key=lambda i: next(m["segundos"] for m in media["metodos"] if m["id"] == i))
    assert {m["id"] for m in media["metodos"]} == {"riegel", "garmin", "km"}
    assert media["km"]["larga_km"] == 16
    cinco = prediccion.prediccion(base.store, base.historial, HOY, "5k")
    assert {m["id"] for m in cinco["metodos"]} == {"riegel", "garmin"}
    assert cinco["km"]["pide"] is None and cinco["km"]["semana"] == 52
    assert cinco["horquilla"]["texto"].startswith("entre ")


def test_behobia_por_riegel_con_aviso_de_cuestas(base):  # R3 · R-452: Garmin does not predict it
    _c569(base)
    p = prediccion.prediccion(base.store, base.historial, HOY, "behobia")
    assert p["nombre"] == "Behobia" and p["metros"] == 20000
    assert [m["id"] for m in p["metodos"]] == ["riegel"]
    assert p["metodos"][0]["segundos"] == pytest.approx(prediccion.riegel(MEDIA_S, MEDIA_M, 20000), abs=1)
    assert "tiene cuestas: orientativo" in p["aviso"].lower()
    h = p["horquilla"]
    assert h["desde_s"] < p["metodos"][0]["segundos"] < h["hasta_s"]  # never a number alone


def test_sin_marca_en_12_semanas_solo_garmin(base):  # R4 · C-571
    base.garmin(time_marathon_seconds=11880)
    # a fast half 13 weeks ago: too old
    base.actividad("vieja", HOY - timedelta(weeks=13), MEDIA_S + 1, lambda i: 168.0, lambda i: MEDIA_M / MEDIA_S)
    p = prediccion.prediccion(base.store, base.historial, HOY, "maraton")
    assert [m["id"] for m in p["metodos"]] == ["garmin"]
    assert "12 semanas" in p["sin_marca"]
    assert p["horquilla"]["texto"] == "entre 3:13 y 3:23"
    behobia = prediccion.prediccion(base.store, base.historial, HOY, "behobia")
    assert behobia["metodos"] == [] and behobia["horquilla"] is None
    assert "no hay de qué partir" in behobia["sin_marca"].lower()


def test_sin_garmin_sin_esa_linea_y_nada_inventado(base):  # R4
    _c569(base, garmin=False)
    p = prediccion.prediccion(base.store, base.historial, HOY, "maraton")
    assert {m["id"] for m in p["metodos"]} == {"riegel", "km"}
    vacio = prediccion.prediccion(base.store, base.historial, HOY, "10k")
    assert {m["id"] for m in vacio["metodos"]} == {"riegel"}
    nada = prediccion.prediccion(None, None, HOY, "maraton")
    assert nada["metodos"] == [] and nada["horquilla"] is None and nada["sin_marca"]
    assert nada["pulso"]["sesiones"] == []


def test_distancia_que_no_vale():
    with pytest.raises(ValueError):
        prediccion.prediccion(None, None, HOY, "ironman")


# -- R1-R4: the route (integration) -------------------------------------------------------------------------------------

class Web(Base):
    def __init__(self, tmp_path) -> None:
        super().__init__(tmp_path)
        self.cliente = TestClient(crear_app(RegistroComidas(self.db), MagicMock(), self.ajustes, hoy=lambda: HOY,
                                            objetivos=ObjetivosDia(self.db), store=self.store,
                                            actualizar_garmin=MagicMock(), ahora=lambda: datetime(2026, 12, 3, 10)))


def _garmin_del_fixture(store: DataStore) -> None:
    """`race_predictions.json` as the sync saves it (`garmin_client.get_race_predictions`)."""
    raw = json.loads((FIXTURES / "race_predictions.json").read_text())
    store.save_race_predictions(RacePrediction(
        prediction_date=date.fromisoformat(raw["calendarDate"]), time_5k_seconds=raw.get("time5K"),
        time_10k_seconds=raw.get("time10K"), time_half_marathon_seconds=raw.get("timeHalfMarathon"),
        time_marathon_seconds=raw.get("timeMarathon")))


def test_ruta_pagina_de_prediccion(tmp_path):  # R1
    r = Web(tmp_path).cliente.get("/escritorio/prediccion")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"] and "escritorio.js" in r.text


def test_ruta_prediccion_por_distancia(tmp_path):  # R1, R2 through the web
    w = Web(tmp_path)
    _garmin_del_fixture(w.store)
    r = w.cliente.get("/api/escritorio/prediccion")
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["distancia"] == "maraton"  # the default
    assert {"horquilla", "metodos", "km", "pulso", "sin_marca", "aviso", "nota"} <= set(cuerpo)
    assert [m["texto"] for m in cuerpo["metodos"]] == ["4:40"]  # Garmin's 16.800 s, nothing else to start from
    diez = w.cliente.get("/api/escritorio/prediccion?distancia=10k").json()
    assert [m["texto"] for m in diez["metodos"]] == ["55:00"]
    assert w.cliente.get("/api/escritorio/prediccion?distancia=behobia").json()["horquilla"] is None
    for malo in ("ironman", "half", ""):
        assert w.cliente.get(f"/api/escritorio/prediccion?distancia={malo}").status_code == 400, malo


def test_ruta_prediccion_sin_garmin(tmp_path):  # R4
    db = tmp_path / "otra.sqlite3"
    cliente = TestClient(crear_app(RegistroComidas(db), MagicMock(), Ajustes(db), hoy=lambda: HOY,
                                   objetivos=ObjetivosDia(db), store=None, actualizar_garmin=MagicMock(),
                                   ahora=lambda: datetime(2026, 12, 3, 10)))
    cuerpo = cliente.get("/api/escritorio/prediccion?distancia=media").json()
    assert cuerpo["metodos"] == [] and cuerpo["horquilla"] is None
