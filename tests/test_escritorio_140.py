"""Unit 140 (REC-75 of `ver-fitness`, R-453, R-441..R-444): TriData on the computer — the list of sessions with the
drift of the HR in colour, one session in three synchronised strips (HR over its zones, pace, height) and a stretch
chosen with its efficiency and drift.

Plans v65: R-441 (C-560), R-442 (C-561), R-443 (C-562, C-563), R-444 (C-564), R-453 (C-572) · G-85. Unit level for the
pure module (`escritorio`) and integration for its four routes; the page is the E2E's. Criterio portante: R4 (R-443),
choosing a stretch and reading its drift and efficiency. Every value is invented: the sessions, the HR, the paces.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient

from tridata import analisis_pulso, escritorio
from tridata.garmin_client import GarminClient
from tridata.models import Activity, ActivityLap
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas
from tridata.plan import Planes
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 12, 3)
ZONAS = [[55, 120], [121, 140], [141, 155], [156, 168], [169, 180]]
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "garmin_detalle_sintetico.json"
RITMO_405 = round(1000 / 245, 3)
SUAVE = round(1000 / 330, 3)


@pytest.fixture(autouse=True)
def _entorno(monkeypatch):
    monkeypatch.setenv("TRIDATA_HR_MAX", "190")
    monkeypatch.setenv("TRIDATA_HR_REST", "60")
    escritorio.olvidar()  # the cache in memory of the drifts: each test starts clean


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

    def actividad(self, ident: str, dia: date, segundos: int, pulso, velocidad, *, tipo: str = "running",
                  con_gps: bool = True, altura=None, vueltas: list[tuple[float, float]] | None = None,
                  temperatura: float | None = None, con_serie: bool = True, hora: str = "08:00:00") -> float:
        """A session of `segundos` points, one per second: `pulso(i)`, `velocidad(i)` (m/s) and `altura(i)` (m).
        Answers its distance in metres."""
        v = [velocidad(i) for i in range(segundos)]
        distancia, d = [], 0.0
        for x in v:
            distancia.append(round(d, 1))
            d += x or 0.0
        self.store.save_activities([Activity(
            activity_id=ident, activity_date=dia, activity_type=tipo, name="Garmin", duration_seconds=segundos,
            distance_meters=round(d) if con_gps else None, avg_hr=140, start_time_local=f"{dia.isoformat()} {hora}")])
        if vueltas:
            self.store.save_activity_laps([ActivityLap(ident, i, distance_meters=m, duration_seconds=s, avg_hr=140)
                                           for i, (m, s) in enumerate(vueltas, start=1)])
        if temperatura is not None:
            self.store.save_activity_weather(ident, {"temp_c": temperatura, "condition": "despejado"})
        if con_serie:
            self.store.guardar_detalle(ident, {
                "t": [float(i) for i in range(segundos)],
                "distancia": distancia if con_gps else [None] * segundos,
                "pulso": [pulso(i) for i in range(segundos)],
                "velocidad": v if con_gps else [None] * segundos,
                "altura": [altura(i) for i in range(segundos)] if altura else [None] * segundos,
                "potencia": [None] * segundos})
        return d


@pytest.fixture
def base(tmp_path) -> Base:
    return Base(tmp_path)


def _escalon(antes: float, despues: float, corte: int):
    return lambda i: antes if i < corte else despues


def _series(i: int) -> float:
    """4′ fast, 2′ slow: never 20 steady minutes."""
    return 4.0 if (i // 60) % 6 < 4 else 2.5


def _sembrar_lista(base: Base) -> None:
    # 60′ at 3 m/s: from minute 10 the whole is steady, halves at minute 35 → 1 − p1/p2
    base.actividad("estable", HOY - timedelta(days=2), 3600, _escalon(147, 150, 2100), lambda i: 3.0,
                   temperatura=11.4)
    base.actividad("deriva", HOY - timedelta(days=5), 3600, _escalon(140, 151, 2100), lambda i: 3.0)
    base.actividad("series", HOY - timedelta(days=8), 3600, lambda i: 150, _series)
    base.actividad("bici", HOY - timedelta(days=3), 3600, _escalon(130, 131, 2100), lambda i: 8.0, tipo="cycling")
    base.actividad("vieja", HOY - timedelta(days=60), 3600, _escalon(147, 150, 2100), lambda i: 3.0)
    base.actividad("lejana", HOY - timedelta(days=120), 3600, _escalon(147, 150, 2100), lambda i: 3.0)
    base.store.save_activities([
        Activity(activity_id="piscina", activity_date=HOY - timedelta(days=1), activity_type="lap_swimming",
                 name="Garmin", duration_seconds=2400, distance_meters=2000, avg_hr=130),
        Activity(activity_id="fuerza", activity_date=HOY - timedelta(days=4), activity_type="strength_training",
                 name="Garmin", duration_seconds=1800, avg_hr=110)])


# -- R2 (R-441, C-560, G-85): the list ----------------------------------------------------------------------------------

def test_lista_con_deriva_en_color_y_sin_piscina(base):  # R2 · C-560 · G-85
    _sembrar_lista(base)
    lista = escritorio.sesiones(base.store, base.historial, HOY)
    assert (lista["dias"], lista["deporte"]) == (91, "correr")
    ids = [s["actividad_id"] for s in lista["sesiones"]]
    assert ids == ["estable", "deriva", "series", "vieja"]  # newest first; 3 months; only runs; no pool
    por_id = {s["actividad_id"]: s for s in lista["sesiones"]}

    estable = por_id["estable"]
    assert estable["deriva"]["pct"] == 2.0 and estable["deriva"]["color"] == "verde"
    assert estable["fecha"] == (HOY - timedelta(days=2)).isoformat()
    assert estable["km"] == 10.8 and estable["duracion_s"] == 3600 and estable["temperatura"] == 11
    assert estable["nombre"]  # the name by content of Fitness, never Garmin's
    assert estable["nombre"] != "Garmin"

    assert 5 < por_id["deriva"]["deriva"]["pct"] <= 10 and por_id["deriva"]["deriva"]["color"] == "naranja"
    assert por_id["series"]["deriva"] is None and por_id["series"]["color"] == "gris"
    assert por_id["deriva"]["temperatura"] is None


def test_lista_corte_rojo_mas_del_10(base):  # G-85: > 10 %, red
    base.actividad("roja", HOY - timedelta(days=1), 3600, _escalon(130, 150, 2100), lambda i: 3.0)
    (s,) = escritorio.sesiones(base.store, base.historial, HOY)["sesiones"]
    assert s["deriva"]["pct"] > 10 and s["color"] == "rojo"


def test_lista_deriva_es_la_de_analisis_pulso(base):  # G-85: one method, the 124's
    _sembrar_lista(base)
    for s in escritorio.sesiones(base.store, base.historial, HOY, deporte="todo")["sesiones"]:
        a = base.store.get_activity(s["actividad_id"])
        detalle = base.store.leer_detalle(s["actividad_id"])
        esperado = None
        if detalle is not None:
            from tridata.fitness import deporte_semana

            esperado = analisis_pulso.deriva(detalle, ZONAS, deporte_semana(a))
        assert (s["deriva"] or {}).get("pct") == (esperado or {}).get("pct"), s["actividad_id"]


def test_lista_periodos_y_deportes(base):  # R2
    _sembrar_lista(base)
    assert [s["actividad_id"] for s in escritorio.sesiones(base.store, base.historial, HOY, dias=14)["sesiones"]] == [
        "estable", "deriva", "series"]
    assert [s["actividad_id"] for s in escritorio.sesiones(base.store, base.historial, HOY, dias=182)["sesiones"]] == [
        "estable", "deriva", "series", "vieja", "lejana"]
    assert [s["actividad_id"] for s in escritorio.sesiones(base.store, base.historial, HOY,
                                                           deporte="bici")["sesiones"]] == ["bici"]
    todo = [s["actividad_id"] for s in escritorio.sesiones(base.store, base.historial, HOY, deporte="todo")["sesiones"]]
    assert todo == ["estable", "bici", "fuerza", "deriva", "series", "vieja"]  # R6: the pool is never there
    for malo in ({"dias": 30}, {"deporte": "nadar"}):
        with pytest.raises(ValueError):
            escritorio.sesiones(base.store, base.historial, HOY, **malo)


def test_lista_cache_se_invalida_si_llega_el_detalle(base):  # «un caché por activity_id; se invalida si cambia»
    base.actividad("tarde", HOY - timedelta(days=1), 3600, _escalon(147, 150, 2100), lambda i: 3.0, con_serie=False)
    (s,) = escritorio.sesiones(base.store, base.historial, HOY)["sesiones"]
    assert s["deriva"] is None
    base.actividad("tarde", HOY - timedelta(days=1), 3600, _escalon(147, 150, 2100), lambda i: 3.0)
    (s,) = escritorio.sesiones(base.store, base.historial, HOY)["sesiones"]
    assert s["deriva"]["pct"] == 2.0


# -- R4 (R-443, C-562, C-563): the stretch — criterio portante ----------------------------------------------------------

def _tirada(base: Base) -> float:
    """1:42 at 3 m/s (5:33 /km); the HR 144 up to the hour and 150 after: the stretch 0:30-1:30 drifts 4 %."""
    return base.actividad("tirada", HOY - timedelta(days=1), 6120, _escalon(144, 150, 3600), lambda i: 3.0,
                          altura=lambda i: 20 + (i % 600) / 60)


def test_tramo_cifras_eficiencia_y_deriva(base):  # R4 · C-562
    _tirada(base)
    t = escritorio.tramo(base.store, base.historial, "tirada", 1800, 5400)
    assert (t["desde"], t["hasta"], t["duracion_s"]) == (1800, 5400, 3600)
    assert t["distancia_m"] == pytest.approx(10800, abs=3)
    assert t["pulso_medio"] == 147
    assert t["ritmo_s_km"] == 333 and t["velocidad_kmh"] is None
    assert t["eficiencia"] == round(180 / 147, 2)  # metres per minute ÷ mean HR
    assert t["deriva"]["pct"] == 4.0 and t["deriva"]["color"] == "verde" and t["aviso"] is None
    (m1, m2) = t["mitades"]
    assert (m1["pulso"], m2["pulso"]) == (144, 150) and m1["ritmo_s_km"] == m2["ritmo_s_km"] == 333
    assert t["frase"].startswith("1.ª mitad: 144 ppm a 5:33 /km · 2.ª mitad: 150 ppm a 5:33 /km")
    assert "bien" in t["frase"]


def test_tramo_corto_sin_deriva(base):  # R4 · C-563
    _tirada(base)
    t = escritorio.tramo(base.store, base.historial, "tirada", 1800, 1800 + 12 * 60)
    assert t["duracion_s"] == 720 and t["pulso_medio"] == 144 and t["eficiencia"] == round(180 / 144, 2)
    assert t["deriva"] is None and t["mitades"] is None
    assert t["aviso"] == "hace falta un tramo de 20 minutos"


def test_tramo_de_toda_la_sesion_da_lo_mismo_que_deriva(base):  # G-85: the same method as the 124
    base.actividad("rodaje", HOY, 3600, _escalon(140, 151, 2100), lambda i: 3.0)
    detalle = base.store.leer_detalle("rodaje")
    esperado = analisis_pulso.deriva(detalle, ZONAS, "correr")
    t = escritorio.tramo(base.store, base.historial, "rodaje", analisis_pulso.SIN_INICIO_S, 3600)
    assert t["deriva"]["pct"] == esperado["pct"] and t["deriva"]["lectura"] == esperado["lectura"]


def test_tramo_bici_en_kmh_y_bordes(base):  # R4 (km/h on a ride) and stretches out of the session
    base.actividad("bici", HOY, 3600, _escalon(130, 132, 1800), lambda i: 8.0, tipo="cycling")
    t = escritorio.tramo(base.store, base.historial, "bici", 0, 3600)
    assert t["velocidad_kmh"] == 28.8 and t["ritmo_s_km"] is None
    assert t["frase"].startswith("1.ª mitad: 130 ppm a 28,8 km/h · 2.ª mitad: 132 ppm a 28,8 km/h")
    assert escritorio.tramo(base.store, base.historial, "bici", 3000, 99999)["duracion_s"] == 600
    assert escritorio.tramo(base.store, base.historial, "no-esta", 0, 60) is None
    with pytest.raises(ValueError):
        escritorio.tramo(base.store, base.historial, "bici", 600, 600)


# -- R3, R5: the series reduced and the laps ----------------------------------------------------------------------------

def test_serie_reducida_y_ventana_a_un_punto_por_segundo(base):  # R3 · the 141 uses the window to zoom
    _tirada(base)
    s = escritorio.sesion(base.store, base.historial, "tirada")
    serie = s["serie"]
    assert 1000 < len(serie["t"]) <= escritorio.MAX_PUNTOS
    assert set(serie) >= {"t", "km", "pulso", "velocidad", "altura", "potencia", "zona"}
    assert all(len(v) == len(serie["t"]) for v in serie.values())
    assert s["ventana"] == {"desde": 0, "hasta": 6120, "fin": 6120}
    corta = escritorio.sesion(base.store, base.historial, "tirada", desde=600, hasta=1200)["serie"]
    assert len(corta["t"]) == 600 and corta["t"][0] == 600 and corta["t"][-1] == 1199
    assert corta["pulso"][0] == 144 and corta["zona"][0] == 3 and corta["altura"][0] == 20.0


def test_sesion_cabecera_cifras_y_zonas(base):  # R3 · C-561
    _tirada(base)
    base.store.save_activity_weather("tirada", {"temp_c": 10.6, "condition": "nubes"})
    s = escritorio.sesion(base.store, base.historial, "tirada")
    assert (s["fecha"], s["deporte"], s["temperatura"], s["del_plan"]) == (
        (HOY - timedelta(days=1)).isoformat(), "correr", 11, False)
    c = s["cifras"]
    assert (c["duracion_s"], c["pulso_medio"], c["ritmo_s_km"], c["velocidad_kmh"]) == (6120, 140, 333, None)
    assert c["distancia_m"] == pytest.approx(18360, abs=3)
    assert c["deriva"]["pct"] == analisis_pulso.deriva(base.store.leer_detalle("tirada"), ZONAS)["pct"]
    assert s["zonas"] == ZONAS
    assert s["tiene"] == {"serie": True, "gps": True, "altura": True, "potencia": False}
    assert s["aviso"] is None


def test_vueltas_de_1_y_5_km_suman_la_distancia(base):  # R5
    distancia = _tirada(base)
    s = escritorio.sesion(base.store, base.historial, "tirada")
    total = base.store.leer_detalle("tirada")["distancia"][-1]
    for clave, n in (("km1", 19), ("km5", 4)):
        vueltas = s["vueltas"][clave]
        assert len(vueltas) == n, clave
        assert sum(v["distancia_m"] for v in vueltas) == pytest.approx(total, abs=1)
        assert sum(v["duracion_s"] for v in vueltas) == pytest.approx(6119, abs=2)
        assert all(v["pulso_medio"] in (144, 145, 146, 147, 148, 149, 150) for v in vueltas)
        assert vueltas[0]["ritmo_s_km"] == 333
    assert s["vueltas"]["km5"][0]["etiqueta"] == "0-5"
    assert distancia == pytest.approx(18360, abs=1)


def test_vueltas_del_reloj_por_defecto(base):  # R5
    base.actividad("con-vueltas", HOY, 1200, lambda i: 140, lambda i: 3.0, vueltas=[(1800, 600), (1800, 600)])
    s = escritorio.sesion(base.store, base.historial, "con-vueltas")
    assert [(v["n"], v["distancia_m"], v["duracion_s"], v["ritmo_s_km"], v["pulso_medio"])
            for v in s["vueltas"]["reloj"]] == [(1, 1800, 600, 333, 140), (2, 1800, 600, 333, 140)]


def test_vueltas_del_fixture_de_garmin(base):  # R5 over the series read as the sync reads Garmin
    base.store.save_activities([Activity(activity_id="corto", activity_date=HOY, activity_type="running",
                                         name="Garmin", duration_seconds=38, distance_meters=114, avg_hr=135)])
    cliente = GarminClient.__new__(GarminClient)
    cliente._api = MagicMock()
    cliente._api.get_activity_details.return_value = json.loads(FIXTURE.read_text())
    detalle = cliente.get_activity_detail("corto", 39)
    base.store.guardar_detalle("corto", detalle)
    s = escritorio.sesion(base.store, base.historial, "corto")
    distancias = [d for d in base.store.leer_detalle("corto")["distancia"] if d is not None]
    for clave in ("km1", "km5"):
        assert len(s["vueltas"][clave]) == 1
        assert s["vueltas"][clave][0]["distancia_m"] == pytest.approx(distancias[-1] - distancias[0], abs=0.5)
    assert len(s["serie"]["t"]) == len(base.store.leer_detalle("corto")["t"])


def test_sesion_del_plan_con_bloques_y_fidelidad(base):  # R5 · C-564
    def pulso(i: int) -> float:
        tramos = ((900, 130), (960, 150), (1200, 162), (1260, 150), (1320, 135), (1620, 162), (1800, 150),
                  (2520, 130))
        return float(next(p for fin, p in tramos if i < fin))

    base.actividad("umbral", HOY, 2520, pulso,
                   lambda i: RITMO_405 if 900 <= i < 1200 or 1320 <= i < 1620 else SUAVE)
    Planes(base.db).crear({
        "nombre": "plan inventado", "apartados": [{"titulo": "Sesiones", "parte": "sesiones_clave"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón inventado", "fecha": "2027-03-07", "objetivo": "",
                      "estado": "", "principal": True}],
        "sesiones": [{"apartado": 0, "fecha": HOY.isoformat(), "titulo": "Umbral 2×5′",
                      "bloques": ["15' calentar", "2x5' a 4:05 (2' rec)", "15' soltar"], "clave": False}]},
        datetime(2026, 11, 1, 9, 0))
    s = escritorio.sesion(base.store, base.historial, "umbral")
    assert s["del_plan"] is True and s["nombre"] == "Umbral 2×5′"
    assert len(s["bloques"]) == 5 and s["fidelidad"] == 90
    assert s["bloques"][1]["pedido"] == "a 4:05 /km"
    (fila,) = [x for x in escritorio.sesiones(base.store, base.historial, HOY)["sesiones"]
               if x["actividad_id"] == "umbral"]
    assert fila["del_plan"] is True


# -- R6: the edge cases -------------------------------------------------------------------------------------------------

def test_sin_serie_dice_por_que_y_da_cifras_y_vueltas(base):  # R6
    base.actividad("sin", HOY, 1800, lambda i: 140, lambda i: 3.0, vueltas=[(5400, 1800)], con_serie=False)
    s = escritorio.sesion(base.store, base.historial, "sin")
    assert s["aviso"] == "Sin pulso segundo a segundo de Garmin para esta sesión"
    assert s["serie"] is None and s["tiene"]["serie"] is False
    assert s["cifras"]["duracion_s"] == 1800 and s["cifras"]["deriva"] is None
    assert len(s["vueltas"]["reloj"]) == 1 and s["vueltas"]["km1"] == [] and s["vueltas"]["km5"] == []
    t = escritorio.tramo(base.store, base.historial, "sin", 0, 1800)
    assert t["aviso"] == "Sin pulso segundo a segundo de Garmin para esta sesión" and t["deriva"] is None


def test_cinta_y_fuerza_sin_gps(base):  # R6: no km axis and no height strip
    base.actividad("cinta", HOY, 1800, lambda i: 140, lambda i: None, tipo="treadmill_running", con_gps=False)
    s = escritorio.sesion(base.store, base.historial, "cinta")
    assert s["tiene"]["gps"] is False and s["tiene"]["altura"] is False
    assert all(k is None for k in s["serie"]["km"])
    assert s["vueltas"]["km1"] == []
    t = escritorio.tramo(base.store, base.historial, "cinta", 0, 1800)
    assert t["distancia_m"] is None and t["eficiencia"] is None and t["pulso_medio"] == 140 and t["deriva"] is None


# -- R1, R6: the routes (integration) -----------------------------------------------------------------------------------

class Web(Base):
    def __init__(self, tmp_path) -> None:
        super().__init__(tmp_path)
        self.cliente = TestClient(crear_app(RegistroComidas(self.db), MagicMock(), self.ajustes, hoy=lambda: HOY,
                                            objetivos=ObjetivosDia(self.db), store=self.store,
                                            actualizar_garmin=MagicMock(), ahora=lambda: datetime(2026, 12, 3, 10)))


@pytest.fixture
def web(tmp_path) -> Web:
    return Web(tmp_path)


def test_ruta_pagina_de_escritorio(web):  # R1 · C-572
    r = web.cliente.get("/escritorio")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "escritorio.js" in r.text and "escritorio.css" in r.text


def test_rutas_lista_sesion_y_tramo(web):  # R1-R4 through the web
    _sembrar_lista(web)
    _tirada(web)
    r = web.cliente.get("/api/escritorio/sesiones")
    assert r.status_code == 200 and r.json()["dias"] == 91
    assert r.json()["sesiones"][0]["actividad_id"] == "tirada"
    assert web.cliente.get("/api/escritorio/sesiones?dias=14&deporte=bici").json()["sesiones"][0][
        "actividad_id"] == "bici"
    for malo in ("dias=30", "deporte=nadar", "dias=x"):
        assert web.cliente.get(f"/api/escritorio/sesiones?{malo}").status_code == 400, malo

    s = web.cliente.get("/api/escritorio/sesion/tirada")
    assert s.status_code == 200 and s.json()["cifras"]["duracion_s"] == 6120
    corta = web.cliente.get("/api/escritorio/sesion/tirada?desde=600&hasta=1200").json()
    assert len(corta["serie"]["t"]) == 600
    assert web.cliente.get("/api/escritorio/sesion/tirada?desde=x").status_code == 400

    t = web.cliente.get("/api/escritorio/sesion/tirada/tramo?desde=1800&hasta=5400")
    assert t.status_code == 200 and t.json()["deriva"]["pct"] == 4.0
    assert web.cliente.get("/api/escritorio/sesion/tirada/tramo?desde=1800").status_code == 400
    assert web.cliente.get("/api/escritorio/sesion/tirada/tramo?desde=900&hasta=600").status_code == 400


def test_rutas_404_y_sin_detalle(web):  # R6
    assert web.cliente.get("/api/escritorio/sesion/no-esta").status_code == 404
    assert web.cliente.get("/api/escritorio/sesion/no-esta/tramo?desde=0&hasta=60").status_code == 404
    web.actividad("sin", HOY, 1800, lambda i: 140, lambda i: 3.0, con_serie=False)
    s = web.cliente.get("/api/escritorio/sesion/sin")
    assert s.status_code == 200 and s.json()["aviso"] == "Sin pulso segundo a segundo de Garmin para esta sesión"


def test_rutas_sin_garmin(tmp_path):  # R6: without a Garmin store nothing breaks
    db = tmp_path / "data.sqlite3"
    ajustes = Ajustes(db)
    cliente = TestClient(crear_app(RegistroComidas(db), MagicMock(), ajustes, hoy=lambda: HOY,
                                   objetivos=ObjetivosDia(db), store=None, actualizar_garmin=MagicMock(),
                                   ahora=lambda: datetime(2026, 12, 3, 10)))
    assert cliente.get("/api/escritorio/sesiones").json()["sesiones"] == []
    assert cliente.get("/api/escritorio/sesion/x").status_code == 404
