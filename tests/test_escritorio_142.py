"""Unit 142 (REC-76 of `ver-fitness`, R-445..R-449, G-85, G-86): TriData on the computer, «Tendencias» — the efficiency
of the easy runs, the pace at a fixed HR (half of the Z2 of Ajustes ± 3 ppm), the drift of each session with the
temperature of its day and the best paces and HRs sustained, against the period compared.

Plans v65: R-445 (C-573), R-446 (C-565), R-447 (C-566), R-448 (C-567), R-449 (C-568) · G-85, G-86. Unit level for the
pure module (`escritorio_tendencias`) and integration for its route; the page is the E2E's. Criterio portante: R3
(R-447), the pace at half of the Z2. Every value is invented: the sessions, the HR, the paces.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient

from tridata import escritorio, escritorio_tendencias as tendencias
from tridata.models import Activity
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 12, 3)  # a Thursday
ZONAS = [[55, 124], [125, 145], [146, 155], [156, 168], [169, 180]]  # Z2 from 125 to 145: its half, 135
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
ZONAS_T = tuple(tuple(z) for z in ZONAS)


@pytest.fixture(autouse=True)
def _limpio(monkeypatch):
    monkeypatch.setenv("TRIDATA_HR_MAX", "190")
    monkeypatch.setenv("TRIDATA_HR_REST", "60")
    escritorio.olvidar()
    tendencias.olvidar()  # the figures kept in memory by session: each test starts clean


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


def _escalon(antes: float, despues: float, corte: int):
    return lambda i: antes if i < corte else despues


# -- G-86: the HR it looks at --------------------------------------------------------------------------------------------

def test_pulso_fijo_es_la_mitad_de_la_z2():  # R3 · G-86: Z2 from 125 to 145 → 135
    assert tendencias.pulso_fijo(ZONAS_T) == 135
    assert tendencias.pulso_fijo(((55, 120), (121, 140), (141, 155), (156, 168), (169, 180))) == 131  # 130,5 up
    assert tendencias.pulso_fijo(None) is None
    assert tendencias.pulso_fijo(()) is None


# -- R3 (R-447, G-86): the pace at a fixed HR, week by week — criterio portante --------------------------------------

def test_minutos_a_pulso_fijo_solo_cuentan_los_estables_en_135_mas_menos_3():  # R3 · G-86
    # 40 minutes at 135 ppm and 2,688 m/s (6:12 /km): the first 10 are left out → 30 minutes, 30 × 60 × 2,688 m
    v = 1000 / 372
    segundos, metros = tendencias.minutos_a_pulso(_detalle(2400, lambda i: 135.0, lambda i: v), 135)
    assert segundos == 1800 and metros == pytest.approx(1800 * v)
    # 138 is inside (135 + 3); 139 is not
    assert tendencias.minutos_a_pulso(_detalle(2400, lambda i: 138.0, lambda i: v), 135)[0] == 1800
    assert tendencias.minutos_a_pulso(_detalle(2400, lambda i: 139.0, lambda i: v), 135)[0] == 0
    assert tendencias.minutos_a_pulso(_detalle(2400, lambda i: 132.0, lambda i: v), 135)[0] == 1800
    assert tendencias.minutos_a_pulso(_detalle(2400, lambda i: 131.0, lambda i: v), 135)[0] == 0
    # the first 10 minutes at 135 do not count: from minute 10 on, 150 ppm
    assert tendencias.minutos_a_pulso(_detalle(2400, _escalon(135.0, 150.0, 600), lambda i: v), 135)[0] == 0
    # a minute that is not steady (a hill walked, at half the speed) does not count, even at 135
    lento = tendencias.minutos_a_pulso(_detalle(2400, lambda i: 135.0, lambda i: v / 2 if 1200 <= i < 1260 else v),
                                       135)
    assert lento[0] == 1740
    assert tendencias.minutos_a_pulso({"t": [], "pulso": [], "velocidad": [], "distancia": []}, 135) == (0.0, 0.0)


def _semanas_de_prueba():
    """8 weeks from Monday 5 October: the pace at 135 improves from 6:12 to 5:46 /km; week 4 on holiday (nothing) and
    week 6 with only 8 minutes at 135."""
    lunes = date(2026, 10, 5)
    ritmos = [372, 368, 364, None, 356, 352, 350, 346]
    filas = []
    for semana, ritmo in enumerate(ritmos):
        if ritmo is None:
            continue
        dia = lunes + timedelta(days=7 * semana + 2)
        segundos = 480.0 if semana == 5 else 1800.0
        filas.append((dia, segundos, segundos * 1000 / ritmo))
    return lunes, filas


def test_ritmo_a_pulso_fijo_por_semana_de_612_a_546():  # R3 · C-566 · criterio portante
    lunes, filas = _semanas_de_prueba()
    r = tendencias.ritmo_pulso_fijo(filas, lunes, lunes + timedelta(days=55), "correr")
    semanas = r["semanas"]
    assert [s["desde"] for s in semanas] == [(lunes + timedelta(days=7 * k)).isoformat() for k in range(8)]
    assert [s["ritmo_s_km"] for s in semanas] == [372, 368, 364, None, 356, None, 350, 346]
    assert semanas[3]["minutos"] == 0 and semanas[5]["minutos"] == 8  # under 10 minutes: no bar
    assert r["primero"] == 372 and r["ultimo"] == 346
    assert r["texto"] == "6:12 → 5:46 /km"


def test_ritmo_a_pulso_fijo_suma_las_sesiones_de_la_semana():  # R3: the mean pace of every minute of the week
    lunes = date(2026, 10, 5)
    filas = [(lunes, 300.0, 300 * 1000 / 360), (lunes + timedelta(days=3), 600.0, 600 * 1000 / 330)]
    r = tendencias.ritmo_pulso_fijo(filas, lunes, lunes + timedelta(days=6), "correr")
    assert r["semanas"][0]["ritmo_s_km"] == round(900 / (300 / 360 + 600 / 330))  # 900 s over its km
    assert r["semanas"][0]["minutos"] == 15


def test_ritmo_a_pulso_fijo_en_bici_va_en_kmh():  # R1: Bici
    lunes = date(2026, 10, 5)
    r = tendencias.ritmo_pulso_fijo([(lunes, 1200.0, 1200 * 7.5)], lunes, lunes + timedelta(days=6), "bici")
    assert r["semanas"][0]["velocidad_kmh"] == 27.0 and r["semanas"][0]["ritmo_s_km"] is None
    assert r["texto"] == "27 → 27 km/h"


def test_ritmo_a_pulso_fijo_sin_semanas_con_punto():  # R6
    lunes = date(2026, 10, 5)
    r = tendencias.ritmo_pulso_fijo([(lunes, 300.0, 1000.0)], lunes, lunes + timedelta(days=13), "correr")
    assert [s["ritmo_s_km"] for s in r["semanas"]] == [None, None]
    assert r["primero"] is None and r["ultimo"] is None and r["texto"] is None


# -- R2 (R-446): the efficiency of the easy runs --------------------------------------------------------------------------

def test_eficiencia_de_un_rodaje_suave_sin_los_10_primeros_minutos():  # R2
    # first 10 minutes slower and lower; then 2,6 m/s at 130 ppm: 156 m/min ÷ 130 = 1,2
    d = _detalle(2400, _escalon(110.0, 130.0, 600), _escalon(2.0, 2.6, 600))
    assert tendencias.eficiencia_sesion(d, ZONAS_T) == pytest.approx(1.2, abs=1e-6)


def test_eficiencia_solo_rodajes_en_z1_z2_de_30_minutos():  # R2: Z3, 25′ or no zones → no point
    assert tendencias.eficiencia_sesion(_detalle(2400, lambda i: 150.0, lambda i: 3.0), ZONAS_T) is None
    assert tendencias.eficiencia_sesion(_detalle(1500, lambda i: 130.0, lambda i: 2.6), ZONAS_T) is None
    assert tendencias.eficiencia_sesion(_detalle(2400, lambda i: 130.0, lambda i: 2.6), None) is None
    assert tendencias.eficiencia_sesion(_detalle(2400, lambda i: 130.0, lambda i: None), ZONAS_T) is None


def test_eficiencia_media_de_4_semanas_y_cambio_en_pct():  # R2 · C-565
    inicio = date(2026, 10, 5)
    valores = [1.20, 1.20, 1.20, 1.20, 1.29, 1.29, 1.29, 1.29]
    filas = [{"actividad_id": f"r{k}", "fecha": (inicio + timedelta(days=7 * k)).isoformat(), "valor": v}
             for k, v in enumerate(valores)]
    r = tendencias.eficiencia(filas)
    assert [p["valor"] for p in r["puntos"]] == valores
    # the mean of 4 weeks: the points of the 28 days up to each one
    assert [m["valor"] for m in r["media"]] == pytest.approx([1.2, 1.2, 1.2, 1.2, 1.2225, 1.245, 1.2675, 1.29])
    assert r["cambio_pct"] == 7.5  # the 4 first weeks (1,20) against the 4 last (1,29)
    assert r["texto"] == "+7,5 %"
    baja = tendencias.eficiencia([{**f, "valor": 1.0 if k < 4 else 0.9} for k, f in enumerate(filas)])
    assert baja["cambio_pct"] == -10.0 and baja["texto"] == "−10 %"
    assert tendencias.eficiencia([])["cambio_pct"] is None


# -- R5 (R-449): the best paces and HRs sustained ------------------------------------------------------------------------

def _larga():
    """2 h at 3 m/s and 140 ppm; one minute at 5 m/s and 175 ppm (from 1000 s) and 20′ at 4 m/s and 165 ppm (from 3000
    s)."""
    def v(i):
        return 5.0 if 1000 <= i < 1060 else 4.0 if 3000 <= i < 4200 else 3.0

    def p(i):
        return 175.0 if 1000 <= i < 1060 else 165.0 if 3000 <= i < 4200 else 140.0
    return _detalle(7200, p, v)


def test_mejores_de_una_sesion():  # R5
    m = tendencias.mejores_sesion(_larga())
    assert tendencias.DURACIONES == (60, 300, 600, 1200, 3600, 7200)
    assert m["velocidad"][0] == pytest.approx(5.0)
    assert m["velocidad"][3] == pytest.approx(4.0)  # 20′
    assert m["velocidad"][5] == pytest.approx(3.0 + (60 * 2 + 1200 * 1) / 7200, abs=1e-3)  # the whole 2 h
    assert m["pulso"][0] == pytest.approx(175.0) and m["pulso"][3] == pytest.approx(165.0)
    corta = tendencias.mejores_sesion(_detalle(3600, lambda i: 150.0, lambda i: 3.5))
    assert corta["velocidad"][4] == pytest.approx(3.5) and corta["velocidad"][5] is None  # 2 h only with 2 h


def test_mejores_sostenidos_del_periodo_y_del_comparado():  # R5 · C-568: two lines from 1′ to 2 h
    ahora = [tendencias.mejores_sesion(_larga()), tendencias.mejores_sesion(_detalle(1800, lambda i: 150.0,
                                                                                       lambda i: 4.2))]
    r = tendencias.mejores_sostenidos(ahora, "correr")
    assert r["ritmo"][0] == 200 and r["ritmo"][3] == 238  # 1′ at 5 m/s; 20′ at 4,2 m/s (the short one)
    assert r["pulso"][0] == 175 and r["pulso"][3] == 165
    assert r["ritmo"][5] is not None
    bici = tendencias.mejores_sostenidos(ahora, "bici")
    assert bici["ritmo"][0] == 18.0  # km/h on a ride
    vacio = tendencias.mejores_sostenidos([], "correr")
    assert vacio["ritmo"] == [None] * 6 and vacio["pulso"] == [None] * 6


# -- R1, R4, R6: everything from the store --------------------------------------------------------------------------------

class Base:
    def __init__(self, tmp_path, *, con_zonas: bool = True) -> None:
        self.db = tmp_path / "data.sqlite3"
        self.ajustes = Ajustes(self.db)
        datos = {"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000}
        if con_zonas:
            datos.update(PULSO)
        self.ajustes.cambiar(datos, desde=DESDE_SIEMPRE)
        self.store = DataStore(self.db)

    @property
    def historial(self):
        return self.ajustes.historial_fc()

    def actividad(self, ident: str, dia: date, segundos: int, pulso, velocidad, *, tipo: str = "running",
                  temperatura: float | None = None) -> None:
        detalle = _detalle(segundos, pulso, velocidad)
        self.store.save_activities([Activity(
            activity_id=ident, activity_date=dia, activity_type=tipo, name="Garmin", duration_seconds=segundos,
            distance_meters=round(detalle["distancia"][-1]), avg_hr=140,
            start_time_local=f"{dia.isoformat()} 08:00:00")])
        if temperatura is not None:
            self.store.save_activity_weather(ident, {"temp_c": temperatura, "condition": "despejado"})
        self.store.guardar_detalle(ident, detalle)


@pytest.fixture
def base(tmp_path) -> Base:
    return Base(tmp_path)


def _sembrar(b: Base) -> None:
    # 6 months: an easy run every week at 135 ppm, faster and faster (6:12 → 5:46)
    lunes = date(2026, 6, 8)
    for k in range(25):
        ritmo = 372 - k * 26 / 24
        b.actividad(f"suave{k}", lunes + timedelta(days=7 * k + 1), 2400, lambda i: 135.0,
                    lambda i, r=ritmo: 1000 / r)
    # the long run of 20 November at 24 °C: the HR climbing from 135 to 158 at 2,8 m/s → orange drift (Z3 on average:
    # not an easy run)
    b.actividad("tirada", date(2026, 11, 20), 6120, lambda i: 135 + 23 * i / 6120, lambda i: 2.8, temperatura=24)
    # a ride (not in Correr) and a run of a year ago, faster on 20′ than now
    b.actividad("bici", date(2026, 11, 22), 3600, lambda i: 130.0, lambda i: 8.0, tipo="cycling")
    b.actividad("hace-un-ano", date(2025, 11, 10), 2400, lambda i: 160.0, lambda i: 4.0)


def test_tendencias_seis_meses_frente_a_hace_un_ano(base):  # R1-R5 · C-565..C-568, C-573
    _sembrar(base)
    t = tendencias.tendencias(base.store, base.historial, HOY)
    assert (t["meses"], t["deporte"], t["comparar"]) == (6, "correr", "anio")
    assert t["desde"] == "2026-06-05" and t["hasta"] == "2026-12-03"
    assert t["comparado"] == {"desde": "2025-06-05", "hasta": "2025-12-03", "nombre": "Hace un año"}
    # R2: 25 easy runs (the long run is Z3 on average: no point)
    ef = t["eficiencia"]
    assert len(ef["puntos"]) == 25 and ef["cambio_pct"] > 0 and ef["aviso"] is None
    # R3: 135 ppm, from 6:12 to 5:46
    fijo = t["pulso_fijo"]
    assert fijo["ppm"] == 135 and fijo["aviso"] is None
    assert fijo["primero"] == 372 and fijo["ultimo"] == 346 and fijo["texto"] == "6:12 → 5:46 /km"
    # R4: the long run in orange at 24 °C (the easy ones at a steady 135 have no drift worth a colour other than green)
    larga = next(p for p in t["derivas"]["puntos"] if p["actividad_id"] == "tirada")
    assert larga["color"] == "naranja" and larga["temperatura"] == 24 and larga["fecha"] == "2026-11-20"
    assert 5 < larga["pct"] <= 10
    assert all(p["actividad_id"] != "bici" for p in t["derivas"]["puntos"])
    # R5: two lines; a year ago its best 20′ was 4:10 (4 m/s), now 5:46
    m = t["mejores"]
    assert m["duraciones"] == [60, 300, 600, 1200, 3600, 7200] and m["unidad"] == "/km"
    assert m["ritmo"]["antes"][3] == 250 and m["ritmo"]["ahora"][3] == 346
    assert m["ritmo"]["antes"][4] is None  # a year ago nothing lasted 60′
    assert m["pulso"]["antes"][3] == 160


def test_tendencias_periodo_anterior_y_un_ano(base):  # R1 · C-573: everything changes with the period
    _sembrar(base)
    t = tendencias.tendencias(base.store, base.historial, HOY, meses=12, comparar="anterior")
    assert t["desde"] == "2025-12-04" and t["comparado"] == {"desde": "2024-12-04", "hasta": "2025-12-03",
                                                              "nombre": "Periodo anterior"}
    assert t["mejores"]["ritmo"]["antes"][3] == 250  # the run of a year ago is in the year before this one
    assert t["mejores"]["ritmo"]["ahora"][3] == 346
    tres = tendencias.tendencias(base.store, base.historial, HOY, meses=3)
    assert tres["desde"] == "2026-09-04" and tres["comparado"]["desde"] == "2025-09-04"
    assert 0 < len(tres["eficiencia"]["puntos"]) < 25


def test_tendencias_bici(base):  # R1: Bici
    _sembrar(base)
    t = tendencias.tendencias(base.store, base.historial, HOY, deporte="bici")
    assert t["mejores"]["unidad"] == "km/h" and t["mejores"]["ritmo"]["ahora"][0] == 28.8
    assert t["eficiencia"]["puntos"][0]["actividad_id"] == "bici"


def test_tendencias_sin_zonas(tmp_path):  # R6: R3 says «pon tus zonas en Ajustes», the rest comes out
    b = Base(tmp_path, con_zonas=False)
    _sembrar(b)
    t = tendencias.tendencias(b.store, b.historial, HOY)
    assert t["pulso_fijo"]["ppm"] is None and "pon tus zonas en Ajustes" in t["pulso_fijo"]["aviso"]
    assert t["pulso_fijo"]["semanas"] == []
    assert any(p["actividad_id"] == "tirada" for p in t["derivas"]["puntos"])
    assert t["mejores"]["ritmo"]["ahora"][0] is not None and t["mejores"]["aviso"] is None


def test_tendencias_sin_sesiones(base):  # R6: «sin sesiones para esto en el periodo», no empty charts
    t = tendencias.tendencias(base.store, base.historial, HOY)
    for parte in ("eficiencia", "pulso_fijo", "derivas", "mejores"):
        assert t[parte]["aviso"] == "Sin sesiones para esto en el periodo.", parte
    assert tendencias.tendencias(None, None, HOY)["mejores"]["aviso"] == "Sin sesiones para esto en el periodo."


def test_tendencias_valores_que_no_valen():  # R1
    for malo in ({"meses": 2}, {"deporte": "nadar"}, {"comparar": "ayer"}):
        with pytest.raises(ValueError):
            tendencias.tendencias(None, None, HOY, **malo)


# -- R1, R6: the route (integration) -----------------------------------------------------------------------------------

class Web(Base):
    def __init__(self, tmp_path, **kw) -> None:
        super().__init__(tmp_path, **kw)
        self.cliente = TestClient(crear_app(RegistroComidas(self.db), MagicMock(), self.ajustes, hoy=lambda: HOY,
                                            objetivos=ObjetivosDia(self.db), store=self.store,
                                            actualizar_garmin=MagicMock(), ahora=lambda: datetime(2026, 12, 3, 10)))


def test_ruta_pagina_de_tendencias(tmp_path):  # R1
    r = Web(tmp_path).cliente.get("/escritorio/tendencias")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"] and "escritorio.js" in r.text


def test_ruta_tendencias(tmp_path):  # R1-R5 through the web
    w = Web(tmp_path)
    _sembrar(w)
    r = w.cliente.get("/api/escritorio/tendencias")
    assert r.status_code == 200
    cuerpo = r.json()
    assert {"eficiencia", "pulso_fijo", "derivas", "mejores", "comparado"} <= set(cuerpo)
    assert cuerpo["meses"] == 6 and cuerpo["pulso_fijo"]["ppm"] == 135
    otro = w.cliente.get("/api/escritorio/tendencias?meses=12&deporte=bici&comparar=anterior").json()
    assert (otro["meses"], otro["deporte"], otro["comparar"]) == (12, "bici", "anterior")
    for malo in ("meses=2", "meses=x", "deporte=nadar", "comparar=ayer"):
        assert w.cliente.get(f"/api/escritorio/tendencias?{malo}").status_code == 400, malo


def test_ruta_tendencias_sin_zonas_y_sin_garmin(tmp_path):  # R6
    w = Web(tmp_path, con_zonas=False)
    assert "pon tus zonas en Ajustes" in w.cliente.get("/api/escritorio/tendencias").json()["pulso_fijo"]["aviso"]
    db = tmp_path / "otra.sqlite3"
    cliente = TestClient(crear_app(RegistroComidas(db), MagicMock(), Ajustes(db), hoy=lambda: HOY,
                                   objetivos=ObjetivosDia(db), store=None, actualizar_garmin=MagicMock(),
                                   ahora=lambda: datetime(2026, 12, 3, 10)))
    assert cliente.get("/api/escritorio/tendencias").json()["derivas"]["puntos"] == []
