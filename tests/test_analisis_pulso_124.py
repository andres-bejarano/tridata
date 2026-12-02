"""Unit 124 (REC-64 of `ver-fitness`): the analysis of the HR of one activity — its curve second by second for the
chart (time or km, pace and zone of each point), the blocks of the plan's session of that day and sport with what was
asked and what was done and the fidelity, and the drift of the HR (Friel's decoupling) in steady stretches.

Plans v59: R-387..R-390 · C-488..C-492. Unit level for the pure module (`analisis_pulso`) and what
`fitness.detalle_actividad` answers (`analisis`); the interactive curve is the E2E's. Criterio portante: R3 (R-389),
the blocks and the fidelity. Every value is invented: the sessions, the HR, the paces, the plans.
"""
from __future__ import annotations

from datetime import date, datetime

import pytest

from tridata import analisis_pulso, fitness
from tridata.models import Activity, ActivityLap
from tridata.nutricion import DESDE_SIEMPRE, Ajustes
from tridata.plan import Planes
from tridata.storage import DataStore

DIA = date(2026, 12, 2)  # a Wednesday
ZONAS = [[55, 120], [121, 140], [141, 155], [156, 168], [169, 180]]
TUPLAS = tuple(tuple(z) for z in ZONAS)
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
RITMO_405 = round(1000 / 245, 3)  # m/s of 4:05 /km
RITMO_430 = round(1000 / 270, 3)  # 4:30 /km: more than 5 % slower than 4:05
SUAVE = round(1000 / 330, 3)  # 5:30 /km


@pytest.fixture(autouse=True)
def _entorno(monkeypatch):
    monkeypatch.setenv("TRIDATA_HR_MAX", "190")
    monkeypatch.setenv("TRIDATA_HR_REST", "60")


class Base:
    def __init__(self, tmp_path) -> None:
        self.db = tmp_path / "data.sqlite3"
        self.ajustes = Ajustes(self.db)
        self.ajustes.cambiar(PULSO, desde=DESDE_SIEMPRE)
        self.store = DataStore(self.db)

    def actividad(self, ident: str, segundos: int, pulso, velocidad, *, tipo: str = "running",
                  con_gps: bool = True, vueltas: list[tuple[float, float]] | None = None, nombre: str = "Garmin") -> None:
        """A session of `segundos` points, one per second: `pulso(i)` and `velocidad(i)` (m/s) of each second."""
        v = [velocidad(i) for i in range(segundos)]
        distancia, d = [], 0.0
        for x in v:
            distancia.append(round(d, 1))
            d += x or 0.0
        self.store.save_activities([Activity(activity_id=ident, activity_date=DIA, activity_type=tipo, name=nombre,
                                             duration_seconds=segundos, distance_meters=round(d) if con_gps else None,
                                             avg_hr=140, start_time_local=f"{DIA.isoformat()} 08:00:00")])
        if vueltas:
            self.store.save_activity_laps([ActivityLap(ident, i, distance_meters=m, duration_seconds=s, avg_hr=140)
                                           for i, (m, s) in enumerate(vueltas, start=1)])
        self.store.guardar_detalle(ident, {"t": [float(i) for i in range(segundos)],
                                           "distancia": distancia if con_gps else [None] * segundos,
                                           "pulso": [pulso(i) for i in range(segundos)],
                                           "velocidad": v if con_gps else [None] * segundos,
                                           "altura": [None] * segundos, "potencia": [None] * segundos})

    def plan(self, titulo: str, bloques: list[str]) -> None:
        Planes(self.db).crear({
            "nombre": "plan inventado", "apartados": [{"titulo": "Sesiones", "parte": "sesiones_clave"}],
            "carreras": [{"apartado": 0, "nombre": "Maratón inventado", "fecha": "2027-03-07", "objetivo": "",
                          "estado": "", "principal": True}],
            "sesiones": [{"apartado": 0, "fecha": DIA.isoformat(), "titulo": titulo, "bloques": bloques,
                          "clave": False}]}, datetime(2026, 11, 1, 9, 0))

    def analisis(self, ident: str) -> dict:
        return fitness.detalle_actividad(self.store, self.ajustes.historial_fc(), ident)["analisis"]


@pytest.fixture
def base(tmp_path) -> Base:
    return Base(tmp_path)


def _pulso_umbral(i: int) -> float:
    """42′: 15′ Z2 · 5′ (1′ in Z3, 4′ in Z4) · 2′ (1′ Z3, 1′ Z2) · 5′ (4′ Z4, 1′ Z5) · 15′ (3′ Z3, 12′ Z2):
    36 of the 42 minutes in what each block asked."""
    tramos = ((900, 130), (960, 150), (1200, 162), (1260, 150), (1320, 135), (1560, 162), (1620, 172),
              (1800, 150), (2520, 130))
    return next(p for fin, p in tramos if i < fin)


# -- R3 · R-389 (criterio portante): the blocks of the plan, what was asked and what was done, and the fidelity -----

def test_bloques_por_zona_y_fidelidad(base):  # R3 · R-389, C-490
    base.plan("Umbral 2×5′", ["15' Z2", "2×5' Z4 (2' rec)", "15' Z2"])
    base.actividad("u", 2520, _pulso_umbral, lambda i: SUAVE)
    a = base.analisis("u")
    assert a["del_plan"] is True and a["nombre"] == "Umbral 2×5′"
    bloques = a["bloques"]
    assert [b["nombre"] for b in bloques] == ["Calentar 15′", "Serie 1 · 5′", "Recuperar 2′", "Serie 2 · 5′",
                                              "Soltar 15′"]
    assert [(b["inicio_s"], b["fin_s"]) for b in bloques] == [(0, 900), (900, 1200), (1200, 1320), (1320, 1620),
                                                              (1620, 2520)]
    # the box of each block: the HR range of its zone; recovering without a target is Z1–Z2
    assert [b["pulso"] for b in bloques] == [[121, 140], [156, 168], [55, 140], [156, 168], [121, 140]]
    assert [b["pedido"] for b in bloques] == ["Z2 · 121–140", "Z4 · 156–168", "Z1–Z2 · 55–140", "Z4 · 156–168",
                                              "Z2 · 121–140"]
    assert [b["dentro_pct"] for b in bloques] == [100, 80, 50, 80, 80]
    assert [b["dentro"] for b in bloques] == [True, True, False, True, True]
    assert [b["pulso_medio"] for b in bloques] == [130, 160, 142, 164, 134]
    assert bloques[0]["hecho"] == "15′ a 5:30 /km"
    assert a["fidelidad"] == 86  # 36 of 42 min
    assert a["cifras"]["fidelidad"] == 86


def test_bloques_por_ritmo_y_calentar_sin_objetivo(base):  # R3 · R-389: a pace is that pace ±5 %
    base.plan("Umbral 2×5′", ["15' calentar", "2x5' a 4:05 (2' rec)", "15' soltar"])

    def velocidad(i: int) -> float:
        if 900 <= i < 1200:
            return RITMO_405
        if 1320 <= i < 1620:
            return RITMO_430
        return SUAVE

    base.actividad("r", 2520, lambda i: 130.0, velocidad)
    bloques = base.analisis("r")["bloques"]
    serie_1, serie_2 = bloques[1], bloques[3]
    assert serie_1["pedido"] == "a 4:05 /km" and serie_1["pulso"] is None and serie_1["etiqueta"] == "4:05"
    assert serie_1["dentro_pct"] == 100 and serie_1["hecho"] == "5′ a 4:05 /km"
    assert serie_2["dentro_pct"] == 0 and serie_2["dentro"] is False
    assert bloques[0]["pedido"] == "Z1–Z2 · 55–140" and bloques[0]["pulso"] == [55, 140]  # calentar: Z1–Z2
    assert bloques[4]["nombre"] == "Soltar 15′" and bloques[4]["dentro_pct"] == 100
    assert base.analisis("r")["fidelidad"] == round(100 * (2520 - 300) / 2520)


def test_con_tantas_vueltas_como_pasos_los_bloques_van_por_vueltas(base):  # R3: the watch laps each step
    base.plan("Series", ["10' Z2", "2×3' Z4 (1' rec)", "5' Z2"])
    vueltas = [(1500.0, 630.0), (900.0, 170.0), (200.0, 70.0), (900.0, 185.0), (900.0, 300.0)]
    base.actividad("v", 1355, lambda i: 130.0, lambda i: SUAVE, vueltas=vueltas)
    bloques = base.analisis("v")["bloques"]
    assert [(b["inicio_s"], b["fin_s"]) for b in bloques] == [(0, 630), (630, 800), (800, 870), (870, 1055),
                                                              (1055, 1355)]


def test_sin_sesion_del_plan_ni_cajas_ni_fidelidad(base):  # R3 · R-389: without a session of the plan
    base.actividad("libre", 2520, _pulso_umbral, lambda i: SUAVE)
    a = base.analisis("libre")
    assert a["del_plan"] is False and a["bloques"] is None and a["fidelidad"] is None
    assert a["cifras"]["fidelidad"] is None


def test_otro_deporte_no_se_empareja_con_la_sesion(base):  # R3: same day AND sport
    base.plan("Umbral 2×5′", ["15' Z2", "2×5' Z4 (2' rec)", "15' Z2"])
    base.actividad("bici", 2520, _pulso_umbral, lambda i: 8.0, tipo="road_biking")
    a = base.analisis("bici")
    assert a["del_plan"] is False and a["bloques"] is None


@pytest.mark.parametrize(("textos", "esperado"), [
    (["60' en Z2"], [("Bloque 60′", 3600, "Z2 · 121–140")]),
    (["Z2 60'"], [("Bloque 60′", 3600, "Z2 · 121–140")]),
    (["20' suave a 135-145 ppm", "10' suave"], [("Calentar 20′", 1200, "135–145 ppm"),
                                                 ("Soltar 10′", 600, "Z1–Z2 · 55–140")]),
    (["1h a 30 km/h"], [("Bloque 60′", 3600, "a 30 km/h")]),
    (["10' suave", "4×12' a 4:00 (FC < 172 lpm)", "10' suave"],
     [("Calentar 10′", 600, "Z1–Z2 · 55–140")] + [(f"Serie {k} · 12′", 720, "a 4:00 /km") for k in (1, 2, 3, 4)]
     + [("Soltar 10′", 600, "Z1–Z2 · 55–140")]),
])
def test_lee_los_bloques_como_se_escriben(textos, esperado):  # R3: the plans as they are written
    pasos = analisis_pulso.leer_bloques(textos, TUPLAS)
    assert pasos is not None
    assert [(p.nombre, p.valor, p.pedido) for p in pasos] == esperado


def test_un_bloque_que_no_se_lee_deja_la_sesion_sin_cajas(base):  # R3: nothing half done
    assert analisis_pulso.leer_bloques(["texto raro"], TUPLAS) is None
    base.plan("Raro", ["texto raro"])
    base.actividad("x", 1200, lambda i: 130.0, lambda i: SUAVE)
    a = base.analisis("x")
    assert a["del_plan"] is True and a["bloques"] is None and a["fidelidad"] is None
    assert "texto raro" in a["aviso_bloques"]


# -- R4 · R-390: the drift of the HR (Friel's decoupling) -------------------------------------------------------------

def test_deriva_en_un_rodaje_estable_de_60(base):  # R4 · R-390, C-491
    # first 10′ out; the 50′ left: 25′ at 137 and 25′ at 141 at the same pace → 1 − 137/141 = 2,8 %, mean 139 (Z2)
    base.actividad("rodaje", 3600, lambda i: 120.0 if i < 600 else (137.0 if i < 2100 else 141.0), lambda i: 3.0)
    deriva = base.analisis("rodaje")["deriva"]
    assert deriva == {"pct": 2.8, "lectura": "bien", "texto": "bien: menos del 5 %", "zona": "Z2", "minutos": 50}


def test_en_15_minutos_no_sale(base):  # R4 · C-491: under 20′ steady after the first 10′, nothing
    base.actividad("corta", 900, lambda i: 140.0 if i < 450 else 150.0, lambda i: 3.0)
    assert base.analisis("corta")["deriva"] is None


@pytest.mark.parametrize(("segunda", "lectura"), [(150.5, "algo alta"), (159.0, "alta")])
def test_lectura_de_la_deriva(segunda, lectura):  # R4: ≤ 5 % bien, 5–10 % algo alta, > 10 % alta
    n = 3600
    detalle = {"t": [float(i) for i in range(n)], "pulso": [140.0 if i < 2100 else segunda for i in range(n)],
               "velocidad": [3.0] * n, "distancia": [i * 3.0 for i in range(n)]}
    assert analisis_pulso.deriva(detalle, TUPLAS)["lectura"] == lectura


def test_series_no_dan_deriva(base):  # R4: no steady stretch of 20′ in a session of series
    base.actividad("series", 2520, _pulso_umbral,
                   lambda i: RITMO_405 if 900 <= i < 1200 or 1320 <= i < 1620 else (2.2 if 1200 <= i < 1320 else SUAVE))
    assert base.analisis("series")["deriva"] is None


# -- R1, R2 · R-387, R-388: the figures and the series of the chart --------------------------------------------------

def test_cifras_y_serie_para_la_grafica(base):  # R1, R2 · R-387, R-388, C-488, C-489
    base.actividad("larga", 3600, lambda i: 120.0 if i < 600 else 165.0, lambda i: RITMO_405)
    a = base.analisis("larga")
    assert a["fecha"] == DIA.isoformat() and a["deporte"] == "Carrera" and a["del_plan"] is False
    assert a["cifras"]["duracion_s"] == 3600 and a["cifras"]["pulso_medio"] == 140
    serie = a["serie"]
    assert set(serie) == {"t", "km", "pulso", "ritmo", "zona"}
    assert 0 < len(serie["t"]) <= analisis_pulso.MAX_PUNTOS and len(serie["t"]) == len(serie["km"]) == len(serie["zona"])
    assert serie["t"] == sorted(serie["t"]) and serie["km"] == sorted(serie["km"])
    assert serie["km"][-1] == pytest.approx(3600 * RITMO_405 / 1000, abs=0.02)
    assert serie["ritmo"][-1] == 245 and serie["zona"][-1] == 4 and serie["zona"][0] == 1  # 4:05 /km · Z4
    assert a["eje_km"] is True and a["unidad_ritmo"] == "/km"


def test_bici_en_km_h(base):  # R2: a ride's speed in km/h
    base.actividad("bici", 1200, lambda i: 130.0, lambda i: 8.0, tipo="road_biking")
    a = base.analisis("bici")
    assert a["unidad_ritmo"] == "km/h" and a["serie"]["ritmo"][0] == 28.8


# -- R5 · C-492: without the series second by second, and without GPS -----------------------------------------------

def test_sin_serie_por_segundo_sus_vueltas(base):  # R5 · C-492
    base.store.save_activities([Activity(activity_id="vieja", activity_date=DIA, activity_type="running",
                                          name="Garmin", duration_seconds=1800, distance_meters=5000, avg_hr=140)])
    base.store.save_activity_laps([ActivityLap("vieja", 1, distance_meters=5000, duration_seconds=1800, avg_hr=140)])
    d = fitness.detalle_actividad(base.store, base.ajustes.historial_fc(), "vieja")
    a = d["analisis"]
    assert a["serie"] is None and a["deriva"] is None and a["eje_km"] is False
    assert len(d["vueltas"]) == 1  # its laps, as today


def test_sin_gps_solo_eje_de_tiempo(base):  # R5: treadmill or strength: time axis only, never an error
    base.actividad("fuerza", 1800, lambda i: 110.0, lambda i: None, tipo="strength_training", con_gps=False)
    a = base.analisis("fuerza")
    assert a["eje_km"] is False and a["serie"]["km"] == [None] * len(a["serie"]["t"])
    assert a["serie"]["ritmo"] == [None] * len(a["serie"]["t"]) and a["deriva"] is None
