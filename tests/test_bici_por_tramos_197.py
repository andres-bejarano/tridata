"""Unit 197 (REC-100 of `preguntar-equipo`, R-599..R-605, G-102): a ride by stretches, and stretches with a name.

- The profile of a session done carries the time (of its timer), the speed or pace and the heart rate of each stretch,
  from the detail kept on the PC (R1, R2 · C-777, C-778).
- `preparar_tramo` / `guardar_tramo` name a piece of a session, or remove it (R3 · C-779); `get_tramo` gives every time
  it was done in that direction and sport (R4, load-bearing · C-780); the profile says which ones it passes (R5 · C-781).
- Garmin failing, at most 15 new sessions, nothing looked twice (R6 · C-782); never a coordinate (R7 · C-783).

Every route is invented, in the open South Pacific, thousands of km from any road; Garmin is a double that counts its
calls. Nothing reads ~/.tridata.
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import random
import re
import sqlite3
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from tridata.conversaciones import Conversaciones
from tridata.conversaciones.desde_pc import TITULO, contexto, montar_equipo
from tridata.garmin_client import GarminClient, GarminRateLimitError, GarminRutaError
from tridata.mcp_server import build_server
from tridata.models import Activity
from tridata.plan import rutas
from tridata.plan.rutas import Punto
from tridata.plan.tramos import Tramos, cortar, puede_llevar, reconocer
from tridata.storage import DataStore

HOY = date(2026, 12, 28)
AHORA = datetime(2026, 12, 28, 10, 0)
LAT, LON = -58.35, -127.65  # open ocean
COORDENADA = re.compile(r"58[.,]\d|127[.,]\d|\b(lat|lon|latitud|longitud|latitude|longitude)\b", re.IGNORECASE)
HUELLA = re.compile(r"Huella: ([0-9a-f]{12})")
NOMBRE = "Puerto de prueba"


# -- invented routes: a polyline in metres over that ocean ---------------------------------------------------------------

def _grados(x: float, y: float) -> tuple[float, float]:
    return LAT + y / 111195.0, LON + x / (111195.0 * math.cos(math.radians(LAT)))


def camino(*vertices: tuple[float, float], paso: float = 10.0) -> list[tuple[float, float, float]]:
    """(distance, x, y) every `paso` metres along those vertices."""
    puntos = [(0.0, *vertices[0])]
    for (x1, y1), (x2, y2) in zip(vertices, vertices[1:], strict=False):
        largo = math.hypot(x2 - x1, y2 - y1)
        n = max(1, round(largo / paso))
        d0 = puntos[-1][0]
        puntos.extend((d0 + largo * i / n, x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n) for i in range(1, n + 1))
    return puntos


def como_puntos(ruta) -> list[Punto]:
    return [Punto(d, None, *_grados(x, y)) for d, x, y in ruta]


def altura_puerto(x: float) -> float:
    """By its place, not its km: flat, 330 m of climb from x = 15.300 to 21.200, down until 27.100, flat."""
    if x <= 15300 or x >= 27100:
        return 100.0
    return 100 + 330 * ((x - 15300) / 5900 if x <= 21200 else (27100 - x) / 5900)


SUBE = ((0, 0), (31000, 0))
BAJA = ((31000, 0), (0, 0))
LEJOS = ((0, 9000), (31000, 9000))  # the same altitudes, 9 km north: only its route tells it apart


# -- unit: the measure of a stretch ----------------------------------------------------------------------------------------

def _detalle(t, distancia, pulso=None, altura=None) -> dict:
    n = len(t)
    return {"t": list(t), "distancia": list(distancia), "pulso": list(pulso or [None] * n), "velocidad": [None] * n,
            "altura": list(altura or [100.0] * n), "potencia": [None] * n}


def test_medir_da_el_tiempo_del_reloj_la_velocidad_y_el_pulso():  # R1
    d = _detalle([0, 10, 20, 40, 60], [0, 100, 200, 300, 400], [100, 110, 120, 130, 140])
    assert rutas.medir(d, 100, 300) == {"segundos": 30, "kmh": pytest.approx(24.0), "pulso_medio": 120,
                                        "pulso_max": 130}
    # between two points it is interpolated; what is asked over the end stops at the end
    assert rutas.medir(d, 50, 250)["segundos"] == pytest.approx(25)
    assert rutas.medir(d, 300, 900)["segundos"] == 20


def test_medir_cuenta_lo_parado_con_el_reloj_en_marcha_y_no_la_pausa():  # R1
    parado = _detalle([0, 10, 70, 80], [0, 100, 100, 200], [100] * 4)  # a minute still, the timer running
    assert rutas.medir(parado, 0, 200)["segundos"] == 80
    pausado = _detalle([0, 10, 10.5, 20], [0, 100, 100, 200], [100] * 4)  # paused: Garmin's timer does not move
    assert rutas.medir(pausado, 0, 200)["segundos"] == 20
    # two stretches that touch add up to the whole: the minute still is in one of them, never in none or both
    assert rutas.medir(parado, 0, 100)["segundos"] + rutas.medir(parado, 100, 200)["segundos"] == 80


def test_medir_sin_pulso_no_pone_un_cero():  # R2
    t, d = range(0, 100), range(0, 1000, 10)
    assert rutas.medir(_detalle(t, d), 0, 900)["pulso_medio"] is None
    faltan = [150] * 50 + [None] * 50
    a_medias = rutas.medir(_detalle(t, d, faltan), 0, 990)
    assert a_medias["pulso_medio"] is None and a_medias["pulso_max"] is None and a_medias["segundos"] == 99
    assert rutas.medir(_detalle(t, d, faltan), 0, 480)["pulso_medio"] == 150
    suelto = [150] * 30 + [None] + [150] * 69  # one second lost by the strap is not a stretch without HR
    assert rutas.medir(_detalle(t, d, suelto), 0, 990)["pulso_medio"] == 150
    con_ceros = [0] * 100
    assert rutas.medir(_detalle(t, d, con_ceros), 0, 990)["pulso_medio"] is None


def test_medir_con_huecos_y_sin_datos():  # R2
    d = _detalle([0, None, 20, 30], [0, 100, None, 300], [100] * 4)
    assert rutas.medir(d, 0, 300)["segundos"] == 30
    assert rutas.medir(_detalle([None] * 3, [0, 1, 2]), 0, 2) is None
    assert rutas.medir(_detalle([0, 1, 2], [None] * 3), 0, 2) is None
    assert rutas.medir(_detalle([], []), 0, 2) is None
    assert rutas.medir(_detalle([0, 10], [0, 100]), 500, 900) is None  # out of the session


# -- unit: recognising a named stretch (load-bearing) -------------------------------------------------------------------------

def _tramo(ruta, desde: float, hasta: float):
    return cortar(como_puntos(ruta), desde, hasta)


def test_reconoce_el_mismo_sentido_y_no_el_contrario():  # R4 · C-780 (portante)
    tramo = _tramo(camino(*SUBE), 15300, 21200)
    assert reconocer(como_puntos(camino(*SUBE)), tramo) == [(pytest.approx(15300, abs=15), pytest.approx(21200, abs=15))]
    assert reconocer(como_puntos(camino(*BAJA)), tramo) == [], "R4: al revés no sale"
    assert reconocer(como_puntos(camino(*LEJOS)), tramo) == []
    assert reconocer(como_puntos(camino((0, 0), (18000, 0))), tramo) == []  # turned off half way
    assert reconocer(como_puntos(camino((17000, 0), (31000, 0))), tramo) == []  # joined it half way
    assert reconocer([], tramo) == []


def test_un_camino_paralelo_o_un_rodeo_no_es_el_tramo():  # R4
    tramo = _tramo(camino(*SUBE), 15300, 21200)
    assert reconocer(como_puntos(camino((0, 150), (31000, 150))), tramo) == []  # 150 m beside, all along
    # the same start and end, nearly the same length, by another road
    rodeo = camino((0, 0), (15300, 0), (16500, 600), (20000, 600), (21200, 0), (31000, 0))
    assert reconocer(como_puntos(rodeo), tramo) == []
    # the wobble of a GPS is still the stretch
    temblor = [(d, x, y + 25 * math.sin(d / 90)) for d, x, y in camino(*SUBE)]
    assert len(reconocer(como_puntos(temblor), tramo)) == 1


def test_hecho_dos_veces_salen_las_dos():  # R4
    tramo = _tramo(camino(*SUBE), 15300, 21200)
    dos = camino((14000, 0), (22000, 0), (14000, 0), (22000, 0))  # up, down, up
    pasos = reconocer(como_puntos(dos), tramo)
    assert pasos == [(pytest.approx(1300, abs=15), pytest.approx(7200, abs=15)),
                     (pytest.approx(17300, abs=15), pytest.approx(23200, abs=15))]


def test_una_vuelta_cerrada_cuenta_cada_vuelta_y_no_al_reves():  # R4: it starts where it ends
    vuelta = [(0, 0), (1000, 0), (1000, 700), (0, 700), (0, 0)]
    tramo = _tramo(camino(*vuelta), 0, 3400)
    tres = camino(*vuelta, *vuelta[1:], *vuelta[1:])
    assert len(reconocer(como_puntos(tres), tramo)) == 3
    assert reconocer(como_puntos(camino(*reversed(vuelta))), tramo) == []


def test_una_horquilla_estrecha_no_sale_al_reves():  # R4: both ends 50 m apart, so the ends alone do not tell
    horquilla = [(0, 0), (400, 0), (400, 50), (0, 50)]
    tramo = _tramo(camino(*horquilla), 0, 850)
    assert len(reconocer(como_puntos(camino(*horquilla)), tramo)) == 1
    assert reconocer(como_puntos(camino(*reversed(horquilla))), tramo) == []


# round 2 (the reviewer): turning round less than 60 m from an end puts both passes there together

def _ruido(ruta, semilla: int, metros: float = 4.0) -> list[Punto]:
    """That route with the wobble of a GPS, always the same for the same seed."""
    azar = random.Random(semilla)  # noqa: S311 - a test
    return como_puntos([(d, x + azar.gauss(0, metros), y + azar.gauss(0, metros)) for d, x, y in ruta])


def _recta(*xs: float) -> list[tuple[float, float, float]]:
    return camino(*((x, 0.0) for x in xs), paso=8)


def _cuadran(pasos, buenos, margen: float) -> None:
    assert len(pasos) == len(buenos), f"R4: {pasos}, y son {buenos}"
    for (a, b), (desde, hasta) in zip(pasos, buenos, strict=True):
        assert abs(a - desde) <= margen and abs(b - hasta) <= margen, f"R4: {pasos}, y son {buenos}"
    assert all(b <= c for (_, b), (c, _) in zip(pasos, pasos[1:], strict=False)), "R4: se solapan"


@pytest.mark.parametrize("largo", [600, 6000])
@pytest.mark.parametrize("giro", [10, 20, 40, 55])
def test_dar_la_vuelta_junto_al_inicio_o_al_fin(largo, giro):  # R4
    tramo = _tramo(_recta(0, largo), 0, largo)
    # down past the start, turn, and up: it begins at the second pass by the start
    desde = largo + 300 + 2 * giro
    _cuadran(reconocer(como_puntos(_recta(largo + 300, -giro, largo + 200)), tramo), [(desde, desde + largo)], 10)
    # up past the end, turn, and down: it finishes at the first pass by the end
    _cuadran(reconocer(como_puntos(_recta(-200, largo + giro, -300)), tramo), [(200, 200 + largo)], 10)


@pytest.mark.parametrize("largo", [600, 900, 1500, 6000])
@pytest.mark.parametrize("giro", [20, 45])
@pytest.mark.parametrize("semilla", [None, 1, 2, 3, 4, 5, 6])
def test_tres_series_de_una_cuesta_salen_las_tres(largo, giro, semilla):  # R4 (load-bearing)
    tramo = _tramo(_recta(0, largo), 0, largo)
    ruta = _recta(-500, largo + giro, -giro, largo + giro, -giro, largo + giro, -300)
    puntos = como_puntos(ruta) if semilla is None else _ruido(ruta, semilla)
    vuelta = 2 * (largo + 2 * giro)
    _cuadran(reconocer(puntos, tramo), [(500 + i * vuelta, 500 + i * vuelta + largo) for i in range(3)],
             10 if semilla is None else 30)


def test_un_punto_suelto_en_el_borde_no_recorta_el_tramo():  # R4: with noise, one lone point at 60 m is not a pass
    tramo = _tramo(_recta(0, 600), 0, 600)
    for semilla in range(60):
        azar = random.Random(semilla)  # noqa: S311 - a test
        giro, lado = azar.uniform(5, 50), azar.uniform(-15, 15)
        ruta = [(d, x, y + lado) for d, x, y in _recta(-500, 645, -giro, 645, -giro, 645, -300)]
        vuelta = 2 * (645 + giro)
        _cuadran(reconocer(_ruido(ruta, semilla), tramo), [(500 + i * vuelta, 1100 + i * vuelta) for i in range(3)], 40)


def test_con_ruido_siguen_sin_salir_las_que_no_son():  # R4
    tramo = _tramo(_recta(0, 3000), 0, 3000)
    for semilla in range(1, 6):
        for xs in ((3300, -300), (1500, 3300), (-300, 1500), (3300, 1500, 3300), (-300, 1500, -300)):
            assert reconocer(_ruido(_recta(*xs), semilla), tramo) == [], xs
        assert reconocer(_ruido(camino((-300, 150), (3300, 150)), semilla), tramo) == []


def test_una_circular_sale_una_vez_por_vuelta():  # R4
    vuelta = [(500 * math.sin(a * math.pi / 30), 500 - 500 * math.cos(a * math.pi / 30)) for a in range(61)]
    sola = camino(*vuelta)
    largo = sola[-1][0]
    tramo = _tramo(sola, 0, largo)
    tres = camino(*vuelta, *vuelta[1:], *vuelta[1:])
    for puntos in (como_puntos(tres), *(_ruido(tres, s) for s in range(1, 6))):
        _cuadran(reconocer(puntos, tramo), [(i * largo, (i + 1) * largo) for i in range(3)], 30)
    assert reconocer(como_puntos(camino(*reversed(vuelta))), tramo) == []


def test_una_salida_larga_con_muchos_pasos_no_tarda():  # the work has a limit
    tramo = _tramo(_recta(0, 3000), 0, 3000)
    ruta = _recta(-500, *[x for _ in range(15) for x in (3045, -45)], 40000)
    antes = time.process_time()
    assert len(reconocer(_ruido(ruta, 1), tramo)) == 16  # the last one, on the way out
    assert time.process_time() - antes < 2


def test_reconoce_con_pocos_puntos():  # R4: a watch that writes a point every 150 m
    tramo = _tramo(camino(*SUBE), 15300, 21200)
    assert len(reconocer(como_puntos(camino((40, 0), (31000, 0), paso=150)), tramo)) == 1


def test_cortar_guarda_solo_los_puntos_del_trozo():  # R7
    tramo = _tramo(camino(*SUBE), 15300, 21200)
    assert tramo.largo_m == pytest.approx(5900)
    lons = [p[2] for p in tramo.puntos]
    assert min(lons) >= _grados(15299, 0)[1] and max(lons) <= _grados(21201, 0)[1]
    assert len(tramo.puntos) < 200
    assert "58." not in repr(tramo) and "127." not in repr(tramo)  # a trace of an error never shows it


def test_el_descarte_con_los_datos_del_pc():  # R6
    puntos = [Punto(d, altura_puerto(x), *_grados(x, y)) for d, x, y in camino(*SUBE)]
    tramo = cortar(puntos, 15300, 21200)
    assert tramo.desnivel_m == pytest.approx(330, abs=1)
    ds = [p.distancia_m for p in puntos]
    sube = _detalle(ds, ds, altura=[p.altitud_m for p in puntos])
    llana = _detalle(ds, ds)
    assert puede_llevar(sube, None, tramo) and not puede_llevar(llana, None, tramo)
    assert not puede_llevar(_detalle(ds[:300], ds[:300], altura=[1.0 * i for i in range(300)]), None, tramo)  # 3 km
    assert not puede_llevar(None, 4000.0, tramo) and puede_llevar(None, 31000.0, tramo)
    assert puede_llevar(None, None, tramo)  # nothing known: it has to be looked at
    sin_altura = {**llana, "altura": [None] * len(ds)}
    assert puede_llevar(sin_altura, None, tramo)  # without altitude the climb discards nothing


# -- the Garmin client ------------------------------------------------------------------------------------------------------

@pytest.fixture
def cliente():
    c = GarminClient("a@example.com", "x")
    c._api = MagicMock()
    return c, c._api


def test_el_recorrido_de_garmin_se_lee_por_su_clave(cliente):  # R7
    c, api = cliente
    api.get_activity_details.return_value = {
        "metricDescriptors": [{"key": "directLongitude", "metricsIndex": 0}, {"key": "sumDistance", "metricsIndex": 2},
                              {"key": "directLatitude", "metricsIndex": 1},
                              {"key": "directElevation", "metricsIndex": 3}],
        "activityDetailMetrics": [{"metrics": [LON, LAT, 0.0, 5.0]}, {"metrics": [None, None, 9.0, 5.0]},
                                  {"metrics": [LON, LAT, 20.0, None]}, {"metrics": [str(LON), LAT, 30.0, 1.0]},
                                  {"metrics": [LON]}]}
    assert c.recorrido_actividad("123", 5000) == [
        {"distancia_m": 0.0, "altitud_m": 5.0, "lat": LAT, "lon": LON},
        {"distancia_m": 20.0, "altitud_m": None, "lat": LAT, "lon": LON}]
    _, extra = api.get_activity_details.call_args
    assert extra["maxpoly"] == 0 and extra["maxchart"] >= 5000


def test_sin_posicion_es_vacio_y_sin_respuesta_es_un_fallo(cliente):  # R6: «looked, no route» is not «could not look»
    c, api = cliente
    api.get_activity_details.return_value = {"metricDescriptors": [{"key": "sumDistance", "metricsIndex": 0}],
                                             "activityDetailMetrics": [{"metrics": [1.0]}]}
    assert c.recorrido_actividad("1", 10) == []
    for nada in (None, {}, "x"):
        api.get_activity_details.return_value = nada
        with pytest.raises(GarminRutaError):
            c.recorrido_actividad("1", 10)


@pytest.mark.parametrize(("fallo", "clase"), [(RuntimeError(f"boom {LAT} {LON}"), GarminRutaError),
                                              (RuntimeError(f"429 {LAT} {LON}"), GarminRateLimitError)])
def test_el_error_del_recorrido_no_arrastra_ninguna_coordenada(cliente, fallo, clase):  # R7
    c, api = cliente
    api.get_activity_details.side_effect = fallo
    with pytest.raises(clase) as visto:
        c.recorrido_actividad("1", 10)
    exc: BaseException | None = visto.value
    while exc is not None:
        assert not COORDENADA.search(f"{exc} {exc!r}")
        exc = exc.__cause__ or exc.__context__


# -- integration: the tools of the coach -------------------------------------------------------------------------------------

class GarminDoble:
    def __init__(self) -> None:
        self.recorridos: dict[str, list[dict]] = {}
        self.fallan: dict[str, Exception] = {}
        self.error: Exception | None = None
        self.pedidos: list[str] = []
        self.gpx: list[str] = []

    def recorrido_actividad(self, activity_id: str, duracion_s: float) -> list[dict]:
        self.pedidos.append(activity_id)
        fallo = self.error or self.fallan.get(activity_id)
        if fallo is not None:
            raise fallo
        return self.recorridos[activity_id]

    def gpx_actividad(self, activity_id: str) -> bytes:
        self.gpx.append(activity_id)
        if self.error is not None:
            raise self.error
        return (Path(__file__).parent / "fixtures" / "ruta-inventada.gpx").read_bytes()

    def rutas_guardadas(self) -> list[dict]:
        return []


class Mundo:
    def __init__(self, tmp_path: Path) -> None:
        self.db = tmp_path / "data.sqlite3"
        self.store = DataStore(self.db)
        self.garmin = GarminDoble()
        self.entradas = 0
        self.montar(tmp_path)

    def montar(self, tmp_path: Path) -> None:
        self.equipo = montar_equipo(self.db, store=self.store, token=tmp_path / "google-token.json",
                                    hoy=lambda: HOY, ahora=lambda: AHORA)

        def entrar():
            self.entradas += 1
            return self.garmin

        self.equipo.asistente.planes.garmin = entrar  # never the real Garmin Connect
        self.server = build_server(self.store, equipo=self.equipo)

    def salida(self, ident: str, dia: str, vertices=SUBE, *, subida_ms: float = 5900 / 1548, tipo: str = "road_biking",
               detalle: bool = True, pulso: bool = True, distancia: float | None = None) -> None:
        """A session along `vertices`: 30 km/h, and `subida_ms` where the road climbs in its direction (HR 159 there,
        with a 184; 130 elsewhere)."""
        ruta = camino(*vertices)
        t, filas = 0.0, []
        for i, (d, x, _y) in enumerate(ruta):
            sube = i > 0 and altura_puerto(x) > altura_puerto(ruta[i - 1][1])
            if i:
                t += (d - ruta[i - 1][0]) / (subida_ms if sube else 30 / 3.6)
            filas.append((t, d, (184 if round(d) == 18000 else 159) if sube else 130, altura_puerto(x)))
        self.store.save_activities([Activity(
            activity_id=ident, activity_date=date.fromisoformat(dia), activity_type=tipo, name=f"Salida {ident}",
            duration_seconds=t, distance_meters=distancia or ruta[-1][0], start_time_local=f"{dia} 09:00:00")])
        if detalle:
            self.store.guardar_detalle(ident, _detalle(
                [f[0] for f in filas], [f[1] for f in filas], [f[2] for f in filas] if pulso else None,
                [f[3] for f in filas]))
        self.garmin.recorridos[ident] = [
            {"distancia_m": d, "altitud_m": altura_puerto(x), "lat": _grados(x, y)[0], "lon": _grados(x, y)[1]}
            for d, x, y in ruta]

    def llamar(self, nombre: str, argumentos: dict | None = None) -> str:
        resultado = asyncio.run(self.server.call_tool(nombre, argumentos or {}))
        assert not resultado.is_error, resultado
        return "".join(c.text for c in resultado.content)

    def volcado(self) -> list[str]:
        conn = sqlite3.connect(self.db)
        try:
            return list(conn.iterdump())
        finally:
            conn.close()

    def con_el_si(self, **args) -> str:
        """Shown first (writing nothing), then done with that fingerprint."""
        antes = self.volcado()
        visto = self.llamar("preparar_tramo", args)
        assert self.volcado() == antes, "preparar_tramo does not write"
        huella = HUELLA.search(visto)
        assert huella, visto
        return self.llamar("guardar_tramo", {"papel": "entrenador", "huella": huella.group(1), **args})

    def nombrar(self, actividad: str = "a1", nombre: str = NOMBRE) -> None:
        r = self.con_el_si(nombre=nombre, actividad=actividad, desde_km=15.3, hasta_km=21.2)
        assert r.startswith("Hecho"), r
        self.garmin.pedidos.clear()

    def mensajes(self) -> list[dict]:
        c = Conversaciones(self.db)
        return [m for x in c.lista() if x["titulo"] == TITULO for m in c.mensajes(x["id"])]

    def tramos(self) -> list:
        return Tramos(self.db).lista()


@pytest.fixture
def mundo(tmp_path) -> Mundo:
    m = Mundo(tmp_path)
    m.salida("a1", "2026-12-24")
    return m


def _lineas(texto: str) -> list[str]:
    return [x for x in texto.splitlines() if x.startswith("- ")]


# -- R1, R2 -------------------------------------------------------------------------------------------------------------------

def test_el_perfil_da_tiempo_velocidad_y_pulso_de_cada_tramo_sin_garmin(mundo):  # R1 · C-777
    r = mundo.llamar("get_perfil_ruta", {"actividad": "a1"})
    subida = next(x for x in _lineas(r) if "subida" in x)
    assert re.search(r"km 15,\d–21,\d · subida \+3[123]\d m \(5,\d %\) · 2[56] min \d\d s · 1[34],\d km/h · "
                     r"pulso 15\d de media y 184 de máximo", subida), subida
    tramos = [x for x in _lineas(r) if " · subida" in x or " · bajada" in x or " · llano" in x]
    assert len(tramos) == 4 and all("km/h" in x and "pulso" in x and " min " in x for x in tramos), r
    assert mundo.entradas == 0 and mundo.garmin.pedidos == [] and mundo.garmin.gpx == []


@pytest.mark.parametrize("tipo", ["trail_running", "hiking"])
def test_a_pie_da_el_ritmo(mundo, tipo):  # R1
    mundo.salida("p1", "2026-12-20", tipo=tipo, subida_ms=1000 / 450)
    r = mundo.llamar("get_perfil_ruta", {"actividad": "p1"})
    subida = next(x for x in _lineas(r) if "subida" in x)
    assert re.search(r"· 7:\d\d min/km ·", subida) and "km/h" not in r


def test_sin_segundo_a_segundo_sale_como_hoy_y_lo_dice(mundo):  # R2 · C-778
    mundo.salida("vieja", "2026-11-02", detalle=False)
    r = mundo.llamar("get_perfil_ruta", {"actividad": "vieja"})
    assert "subida" in r and "Altitud cada 100 m" in r and mundo.garmin.gpx == ["vieja"]
    assert "no hay tiempos ni pulso" in r and "km/h" not in r


def test_sin_pulso_el_tramo_sale_sin_pulso(mundo):  # R2
    mundo.salida("sp", "2026-12-20", pulso=False)
    r = mundo.llamar("get_perfil_ruta", {"actividad": "sp"})
    tramos = [x for x in _lineas(r) if "km/h" in x]
    assert len(tramos) == 4 and all("sin pulso" in x and "de media" not in x for x in tramos)


# -- R3 -----------------------------------------------------------------------------------------------------------------------

def test_poner_nombre_lo_ensena_y_con_el_si_lo_guarda(mundo):  # R3 · C-779
    r = mundo.con_el_si(nombre=NOMBRE, actividad="a1", desde_km=15.3, hasta_km=21.2)
    assert r.startswith("Hecho") and NOMBRE in r and "5,9 km" in r and "+330 m" in r
    (t,) = mundo.tramos()
    assert (t.nombre, t.familia, round(t.largo_m), round(t.desnivel_m)) == (NOMBRE, "bici", 5900, 330)
    (m,) = mundo.mensajes()
    assert m["papel"] == "entrenador" and NOMBRE in m["texto"]
    assert NOMBRE in mundo.llamar("get_tramo")  # without a name: the ones there are


@pytest.mark.parametrize(("cambia", "motivo"), [
    ({"desde_km": 15.3, "hasta_km": 15.7}, "500 m"),
    ({"desde_km": 21.2, "hasta_km": 15.3}, "500 m"),
    ({"desde_km": 28, "hasta_km": 33}, "fuera"),
    ({"desde_km": -1, "hasta_km": 5}, "fuera"),
    ({"desde_km": None, "hasta_km": 5}, "km"),
    ({"actividad": "no-esta"}, "no está en el PC"),
    ({"actividad": None}, "actividad"),
    ({"nombre": "   "}, "nombre"),
    ({"nombre": "x" * 200}, "nombre"),
])
def test_lo_que_no_se_guarda_dice_por_que(mundo, cambia, motivo):  # R3
    args = {"nombre": NOMBRE, "actividad": "a1", "desde_km": 15.3, "hasta_km": 21.2, **cambia}
    antes = mundo.volcado()
    for herramienta, extra in (("preparar_tramo", {}), ("guardar_tramo", {"papel": "entrenador", "huella": "0" * 12})):
        r = mundo.llamar(herramienta, {**args, **extra})
        assert motivo in r and "Huella" not in r and not r.startswith("Hecho"), r
    assert mundo.volcado() == antes and mundo.garmin.pedidos == []


def test_justo_500_m_y_hasta_el_final_si_valen(mundo):  # R3
    assert "Huella" in mundo.llamar("preparar_tramo", {"nombre": "corto", "actividad": "a1", "desde_km": 15.3,
                                                       "hasta_km": 15.8})
    mundo.salida("larga", "2026-12-20", ((0, 0), (30960, 0)))  # its profile says 31 km
    assert "Huella" in mundo.llamar("preparar_tramo", {"nombre": "final", "actividad": "larga", "desde_km": 29,
                                                       "hasta_km": 31})


def test_un_nombre_ya_usado_no_se_guarda(mundo):  # R3
    mundo.nombrar()
    antes = mundo.volcado()
    r = mundo.llamar("preparar_tramo", {"nombre": "puerto  de PRUEBA", "actividad": "a1", "desde_km": 1, "hasta_km": 5})
    assert "Ya hay" in r and NOMBRE in r and "Huella" not in r and mundo.volcado() == antes


def test_una_salida_de_interior_o_sin_recorrido_no_da_tramo(mundo):  # R3
    mundo.salida("rodillo", "2026-12-20", tipo="indoor_cycling")
    mundo.garmin.recorridos["a1"] = []
    for actividad in ("rodillo", "a1"):
        r = mundo.llamar("preparar_tramo", {"nombre": "x", "actividad": actividad, "desde_km": 15.3, "hasta_km": 21.2})
        assert "recorrido" in r and "Huella" not in r


def test_sin_el_si_o_con_otra_huella_no_se_guarda(mundo):  # R3
    args = {"nombre": NOMBRE, "actividad": "a1", "desde_km": 15.3, "hasta_km": 21.2}
    r = mundo.llamar("guardar_tramo", {"papel": "entrenador", "huella": "0" * 12, **args})
    assert not r.startswith("Hecho") and "Huella" in r and mundo.tramos() == []
    huella = HUELLA.search(mundo.llamar("preparar_tramo", args)).group(1)
    for otro in ({"hasta_km": 21.0}, {"nombre": "Otro"}):
        assert not mundo.llamar("guardar_tramo", {"papel": "entrenador", "huella": huella, **args, **otro}
                                ).startswith("Hecho")
    r = mundo.llamar("guardar_tramo", {"papel": "psicologo", "huella": huella, **args})
    assert not r.startswith("Hecho") and mundo.tramos() == [] and mundo.mensajes() == []


def test_quitar_lo_ensena_antes_y_se_lleva_lo_mirado(mundo):  # R3
    mundo.nombrar()
    mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert "Huella" in mundo.llamar("preparar_tramo", {"nombre": NOMBRE, "quitar": True}) and len(mundo.tramos()) == 1
    r = mundo.con_el_si(nombre=NOMBRE, quitar=True)
    assert r.startswith("Hecho") and "quitado" in r and mundo.tramos() == []
    assert not [x for x in mundo.volcado() if x.startswith(('INSERT INTO "tramo"', 'INSERT INTO "tramo_mirado"'))]
    assert "No hay ningún tramo" in mundo.llamar("preparar_tramo", {"nombre": NOMBRE, "quitar": True})
    assert "No hay ningún tramo" in mundo.llamar("get_tramo", {"nombre": NOMBRE})
    mundo.nombrar()  # the name is free again, and nothing of the old one stays


def test_dos_a_la_vez_con_el_mismo_nombre_guardan_uno(mundo):  # R3: two writes at once
    tramo = _tramo(camino(*SUBE), 15300, 21200)
    repo, salen = Tramos(mundo.db), []
    barrera = threading.Barrier(4)

    def guardar() -> None:
        barrera.wait()
        try:
            salen.append(repo.guardar(NOMBRE, "bici", tramo, "a1", "v", [(15300.0, 21200.0)], AHORA).id)
        except ValueError:
            salen.append(None)

    hilos = [threading.Thread(target=guardar) for _ in range(4)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert len([x for x in salen if x is not None]) == 1 and len(salen) == 4 and len(repo.lista()) == 1


def test_lo_mirado_de_un_tramo_ya_quitado_no_deja_filas(mundo):  # another session removes it while this one looks
    mundo.nombrar()
    repo = Tramos(mundo.db)
    (t,) = repo.lista()
    assert repo.quitar(t.id) and not repo.quitar(t.id)
    repo.apuntar_mirado(t.id, "a9", "v", [])
    repo.apuntar_fallo(t.id, "a8", "v")
    assert not [x for x in mundo.volcado() if x.startswith('INSERT INTO "tramo_mirado"')]
    assert repo.guardar("Otro", "bici", _tramo(camino(*SUBE), 0, 900), "a1", "v", [], AHORA).id != t.id


def test_las_tablas_se_crean_en_una_base_que_ya_existe(mundo, tmp_path):
    conn = sqlite3.connect(mundo.db)
    conn.executescript("DROP TABLE tramo_mirado; DROP TABLE tramo;")
    conn.close()
    mundo.montar(tmp_path)
    mundo.nombrar()
    assert len(mundo.tramos()) == 1 and mundo.store.get_activity("a1") is not None


# -- R4 (portante) -------------------------------------------------------------------------------------------------------------

def test_un_tramo_da_solo_las_veces_en_ese_sentido_y_la_mas_rapida(mundo):  # R4 · C-780 (portante)
    mundo.salida("a2", "2026-12-15", subida_ms=5900 / 1512)  # 25,2 min: the fastest
    mundo.salida("baja", "2026-12-13", BAJA)
    mundo.salida("no-pasa", "2026-12-12", LEJOS)
    mundo.salida("corriendo", "2026-12-11", tipo="running")
    mundo.nombrar()
    r = mundo.llamar("get_tramo", {"nombre": "puerto de prueba"})
    veces = _lineas(r)
    assert len(veces) == 2, f"R4: solo las dos que lo suben\n{r}"
    assert "jueves 2026-12-24" in veces[0] and "martes 2026-12-15" in veces[1]
    assert re.search(r"km 15,3–21,2 · 25 min 4[789] s · 13,7 km/h · pulso 159 de media y 184 de máximo", veces[0]), r
    assert re.search(r"25 min 1[123] s · 14 km/h", veces[1]), r
    rapida = next(x for x in r.splitlines() if "más rápida" in x)
    assert "2026-12-15" in rapida and "2026-12-24" not in rapida
    assert not any(x in r for x in ("2026-12-13", "2026-12-12", "2026-12-11")) and "falta" not in r.lower()


def test_dos_veces_en_la_misma_salida_salen_las_dos(mundo):  # R4
    mundo.salida("dos", "2026-12-26", ((14000, 0), (22000, 0), (14000, 0), (22000, 0)))
    mundo.nombrar()
    veces = _lineas(mundo.llamar("get_tramo", {"nombre": NOMBRE}))
    assert [("2026-12-26" in v, "2026-12-24" in v) for v in veces] == [(True, False)] * 2 + [(False, True)]
    assert "km 17,3–23,2" in veces[0] and "km 1,3–7,2" in veces[1]  # from the newest to the oldest


def test_a_pie_se_compara_con_a_pie_y_da_el_ritmo(mundo):  # R4
    mundo.salida("c1", "2026-12-20", tipo="running", subida_ms=1000 / 360)
    mundo.salida("c2", "2026-12-18", tipo="trail_running", subida_ms=1000 / 330)
    mundo.salida("andando", "2026-12-17", tipo="hiking")
    mundo.nombrar("c1")
    r = mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert len(_lineas(r)) == 2 and re.search(r"· (6:00|5:59) min/km", r) and "5:30 min/km" in r and "km/h" not in r


def test_una_vez_sin_segundo_a_segundo_sale_sin_tiempo(mundo):  # R4, R2
    mundo.salida("vieja", "2026-11-02", detalle=False)
    mundo.nombrar()
    r = mundo.llamar("get_tramo", {"nombre": NOMBRE})
    vieja = next(x for x in _lineas(r) if "2026-11-02" in x)
    assert "sin tiempo ni pulso" in vieja
    assert "2026-12-24" in next(x for x in r.splitlines() if "más rápida" in x or "única" in x)


def test_un_nombre_que_no_esta_dice_los_que_hay(mundo):  # R4
    assert "No hay ningún tramo" in mundo.llamar("get_tramo", {"nombre": "Otro"})
    mundo.nombrar()
    r = mundo.llamar("get_tramo", {"nombre": "Otro"})
    assert "No hay ningún tramo" in r and NOMBRE in r and mundo.garmin.pedidos == []


def test_una_salida_borrada_no_sale_y_una_cambiada_se_mira_otra_vez(mundo):  # R4
    mundo.salida("a2", "2026-12-15")
    mundo.nombrar()
    assert len(_lineas(mundo.llamar("get_tramo", {"nombre": NOMBRE}))) == 2
    mundo.garmin.pedidos.clear()
    mundo.salida("a2", "2026-12-15", ((5000, 0), (31000, 0)))  # its beginning trimmed in Garmin, and synced again
    r = mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert mundo.garmin.pedidos == ["a2"] and "km 10,3–16,2" in r and len(_lineas(r)) == 2
    conn = sqlite3.connect(mundo.db)
    conn.execute("DELETE FROM activities WHERE activity_id = 'a2'")
    conn.commit()
    conn.close()
    assert len(_lineas(mundo.llamar("get_tramo", {"nombre": NOMBRE}))) == 1


# -- R5 ------------------------------------------------------------------------------------------------------------------------

def test_el_perfil_dice_por_que_tramos_pasa_y_en_que_km(mundo):  # R5 · C-781
    mundo.salida("a2", "2026-12-15", ((2000, 0), (31000, 0)))
    mundo.salida("no-pasa", "2026-12-12", LEJOS)
    mundo.nombrar()
    for _ in range(2):  # the second time, without Garmin
        r = mundo.llamar("get_perfil_ruta", {"actividad": "a2"})
        assert re.search(rf"[Pp]asa por .*«{NOMBRE}» \(km 13,3–19,2\)", r), r
    assert mundo.garmin.pedidos == ["a2"]
    assert NOMBRE not in mundo.llamar("get_perfil_ruta", {"actividad": "no-pasa"})


def test_si_garmin_falla_el_perfil_sale_y_dice_que_no_lo_ha_mirado(mundo):  # R5, R6
    mundo.salida("a2", "2026-12-15")
    mundo.nombrar()
    mundo.garmin.error = GarminRutaError("down")
    r = mundo.llamar("get_perfil_ruta", {"actividad": "a2"})
    assert "km/h" in r and "No he podido mirar" in r and NOMBRE in r
    mundo.garmin.error = None
    assert "asa por" in mundo.llamar("get_perfil_ruta", {"actividad": "a2"})  # what could not be looked is tried again


# -- R6 ------------------------------------------------------------------------------------------------------------------------

def test_garmin_deja_de_responder_y_la_proxima_vez_solo_pide_la_que_falta(mundo):  # R6 · C-782
    mundo.salida("a2", "2026-12-15")
    mundo.salida("a3", "2026-12-14")
    mundo.nombrar()
    mundo.garmin.fallan["a3"] = GarminRutaError("down")
    r = mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert len(_lineas(r)) == 2 and re.search(r"[Ff]alta 1 salida", r) and "Garmin" in r
    assert mundo.garmin.pedidos == ["a2", "a3"]
    mundo.garmin.pedidos.clear()
    mundo.garmin.fallan.clear()
    r = mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert mundo.garmin.pedidos == ["a3"] and len(_lineas(r)) == 3 and "alta" not in r.replace("Salta", "")
    mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert mundo.garmin.pedidos == ["a3"]


def test_un_429_para_en_el_acto(mundo):  # R6
    for i in range(5):
        mundo.salida(f"b{i}", f"2026-12-1{i}")
    mundo.nombrar()
    mundo.garmin.error = GarminRateLimitError("429")
    r = mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert len(mundo.garmin.pedidos) == 1 and re.search(r"[Ff]altan 5 salidas", r) and "frenando" in r
    assert len(_lineas(r)) == 1  # what was looked already


def test_garmin_caido_no_se_insiste_y_ninguna_se_queda_atras(mundo):  # R6
    for i in range(6):
        mundo.salida(f"b{i}", f"2026-12-1{i}")
    mundo.nombrar()
    for i in (3, 4, 5):  # the three newest, gone from Garmin for good
        mundo.garmin.fallan[f"b{i}"] = GarminRutaError("404")
    mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert mundo.garmin.pedidos == ["b5", "b4", "b3"]  # three failures in a row: it stops
    r = mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert mundo.garmin.pedidos[3:6] == ["b2", "b1", "b0"]  # the ones that never failed go first
    assert len(_lineas(r)) == 4 and re.search(r"[Ff]altan 3 salidas", r)


def test_si_no_se_puede_entrar_en_garmin_se_ensena_lo_mirado(mundo):  # R6
    mundo.salida("a2", "2026-12-15")
    mundo.nombrar()

    def entrar():
        raise RuntimeError(f"no login {LAT} {LON}")

    mundo.equipo.asistente.planes.garmin = entrar
    r = mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert len(_lineas(r)) == 1 and re.search(r"[Ff]alta 1 salida", r)


def test_como_mucho_15_nuevas_y_lo_mirado_no_se_repite(mundo):  # R6
    for i in range(18):
        mundo.salida(f"n{i:02d}", (date(2026, 11, 1) + timedelta(days=i)).isoformat())
    mundo.nombrar()
    entradas = mundo.entradas
    r = mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert len(mundo.garmin.pedidos) == 15 and mundo.garmin.pedidos[0] == "n17"
    assert re.search(r"[Ff]altan 3 salidas", r) and len(_lineas(r)) == 16
    assert mundo.entradas == entradas + 1  # one login, not one per session
    r = mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert sorted(mundo.garmin.pedidos) == sorted({f"n{i:02d}" for i in range(18)}) and len(_lineas(r)) == 19


def test_lo_que_el_pc_descarta_no_se_pide(mundo):  # R6
    mundo.salida("corta", "2026-12-20", ((0, 0), (4000, 0)))
    mundo.salida("llana", "2026-12-19", ((-40000, 0), (-9000, 0)))
    mundo.salida("rodillo", "2026-12-18", tipo="virtual_ride")
    mundo.salida("strava-77", "2026-12-17")  # imported from Strava: Garmin does not have it
    mundo.nombrar()
    r = mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert mundo.garmin.pedidos == [] and len(_lineas(r)) == 1 and "Strava" in r


def test_sin_ninguna_posicion_es_que_no_se_pudo_mirar(mundo):  # R6 (round 2): it is not «does not pass»
    ids = ["sg1", "sg2", "sg3"]
    for i, ident in enumerate(ids):
        mundo.salida(ident, f"2026-12-2{i}")
    mundo.salida("a2", "2026-12-15")
    mundo.nombrar()
    recorrido = mundo.garmin.recorridos["sg1"]
    for ident in ids:
        mundo.garmin.recorridos[ident] = []
    r = mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert len(_lineas(r)) == 2 and "Faltan 3 salidas" in r
    assert mundo.garmin.pedidos == ["sg3", "sg2", "sg1", "a2"]  # Garmin answers: it is not left alone
    assert "No he podido mirar" in mundo.llamar("get_perfil_ruta", {"actividad": "sg1"})
    mundo.garmin.recorridos["sg1"] = recorrido
    r = mundo.llamar("get_tramo", {"nombre": NOMBRE})
    assert len(_lineas(r)) == 3 and "Faltan 2 salidas" in r


# -- R7 ------------------------------------------------------------------------------------------------------------------------

def test_ninguna_respuesta_ni_log_lleva_una_coordenada(mundo, caplog):  # R7 · C-783, G-102
    caplog.set_level(logging.DEBUG)
    mundo.salida("a2", "2026-12-15")
    mundo.salida("a3", "2026-12-14")
    mundo.salida("vieja", "2026-11-02", detalle=False)
    args = {"nombre": NOMBRE, "actividad": "a1", "desde_km": 15.3, "hasta_km": 21.2}
    dicho = [mundo.llamar("preparar_tramo", args)]
    huella = HUELLA.search(dicho[0]).group(1)
    dicho.append(mundo.llamar("guardar_tramo", {"papel": "entrenador", "huella": "f" * 12, **args}))
    dicho.append(mundo.llamar("guardar_tramo", {"papel": "entrenador", "huella": huella, **args}))
    malo = f"boom {LAT} {LON}"
    for fallo in (RuntimeError(malo), GarminRutaError(malo), GarminRateLimitError(malo), ValueError(malo), None):
        mundo.garmin.error = fallo
        dicho += [mundo.llamar("preparar_tramo", {**args, "nombre": "Otro"}),
                  mundo.llamar("guardar_tramo", {**args, "nombre": "Otro", "papel": "entrenador", "huella": huella}),
                  mundo.llamar("get_perfil_ruta", {"actividad": "a2"}),
                  mundo.llamar("get_perfil_ruta", {"actividad": "vieja"}),
                  mundo.llamar("get_tramo", {"nombre": NOMBRE}), mundo.llamar("get_tramo"), mundo.llamar("get_rutas")]
    # a route Garmin gives broken: neither read nor shown
    mundo.salida("rota", "2026-12-10")
    mundo.garmin.recorridos["rota"] = [{"distancia_m": "x", "altitud_m": None, "lat": str(LAT), "lon": LON}] * 3
    dicho += [mundo.llamar("get_tramo", {"nombre": NOMBRE}), mundo.llamar("get_perfil_ruta", {"actividad": "rota"}),
              mundo.llamar("preparar_tramo", {**args, "actividad": "rota", "nombre": "Rota"})]
    dicho.append(mundo.con_el_si(nombre=NOMBRE, quitar=True))
    for texto in (*dicho, *(m["texto"] for m in mundo.mensajes())):
        assert not COORDENADA.search(texto), texto
    for r in caplog.records:
        assert not COORDENADA.search(r.getMessage()) and r.exc_info is None, r.getMessage()


def test_en_la_base_solo_los_puntos_del_tramo(mundo):  # R7 · G-102
    mundo.salida("a2", "2026-12-15")
    mundo.nombrar()
    mundo.llamar("get_tramo", {"nombre": NOMBRE})
    mundo.llamar("get_perfil_ruta", {"actividad": "a2"})
    con = [x for x in mundo.volcado() if re.search(r"-58\.\d{3}|-127\.\d{3}", x)]
    assert len(con) == 1 and con[0].startswith('INSERT INTO "tramo"')
    conn = sqlite3.connect(mundo.db)
    (puntos,) = conn.execute("SELECT puntos FROM tramo").fetchone()
    conn.close()
    lons = [p[2] for p in json.loads(puntos)]
    assert min(lons) >= _grados(15299, 0)[1] and max(lons) <= _grados(21201, 0)[1]


# -- R8 and what the team is told ------------------------------------------------------------------------------------------------

def test_get_rutas_ensena_las_salidas_en_bici_al_aire_libre(mundo):  # R8
    mundo.salida("rodillo", "2026-12-20", tipo="indoor_cycling")
    mundo.salida("zwift", "2026-12-20", tipo="virtual_ride")
    mundo.salida("grava", "2026-12-21", tipo="gravel_cycling")
    mundo.salida("corriendo", "2026-12-19", tipo="running")
    r = mundo.llamar("get_rutas")
    bici = r[r.index("Salidas en bici"):]
    assert bici.index("a1 ·") < bici.index("grava ·") and "2026-12-24" in bici and "31 km" in bici
    assert "rodillo" not in r and "zwift" not in r and "corriendo ·" in r[:r.index("Salidas en bici")]


def test_las_herramientas_y_las_instrucciones(mundo):
    tools = {t.name: t for t in asyncio.run(mundo.server.list_tools())}
    get, preparar, guardar = tools["get_tramo"], tools["preparar_tramo"], tools["guardar_tramo"]
    assert get.annotations.read_only_hint and preparar.annotations.read_only_hint
    assert not guardar.annotations.read_only_hint and guardar.annotations.destructive_hint
    assert get.input_schema.get("required", []) == []
    assert set(preparar.input_schema["required"]) == {"nombre"}
    assert set(guardar.input_schema["required"]) == {"papel", "nombre", "huella"}
    for t in (preparar, guardar):
        assert {"actividad", "desde_km", "hasta_km", "quitar"} <= set(t.input_schema["properties"])
        assert "«sí»" in t.description and "the athlete" in t.description
    instrucciones = contexto(mundo.equipo).bloques[0]
    assert all(x in instrucciones for x in ("get_perfil_ruta", "get_tramo", "preparar_tramo", "guardar_tramo"))
