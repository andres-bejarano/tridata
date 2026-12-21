"""Unit 157 (REC-79 of `ver-dia-movil`, REC-80 of `ver-fitness`, G-88): the movement of the day.

Plans v67: R-460..R-469 · C-580..C-590. R1..R11 of the unit. A ride outdoors under 50 minutes is a commute
(`desplazamiento`): it goes to «Movimiento del día» with the steps and counts as training nowhere (Hoy, Fitness, the
plan, the load, the context of the team); from 50 minutes on, the trainer, the virtual rides, the bike leg of a
triathlon and a short ride on a day of bike (or a race) of the plan are training. Andrés changes it ride by ride (in the
app or with the team and his «sí») and his word stays after a sync. The total of the expenditure never moves.

Every value is invented; nothing calls Garmin or any outside service.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient

from tridata.garmin_client import HijaMultideporte
from tridata.models import Activity, DailyStats
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, Cierres, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.nutricion.gasto import estimar_gasto, gasto_hecho
from tridata.nutricion.margen import ConfigGasto
from tridata.plan import Planes
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 10, 21)  # a Wednesday: its week goes from Monday 19 to Sunday 25
LUNES = HOY - timedelta(days=2)
AYER = HOY - timedelta(days=1)
AHORA = datetime(2026, 10, 21, 18, 30)


def _act(ident: str, dia: date, tipo: str, segundos: float, kcal: float | None = None, metros: float | None = None,
         hr: float | None = None, nombre: str | None = None) -> Activity:
    return Activity(activity_id=ident, activity_date=dia, activity_type=tipo, name=nombre or f"{tipo} inventado",
                    duration_seconds=segundos, distance_meters=metros, calories=kcal, avg_hr=hr)


class Entorno:
    def __init__(self, tmp_path, hoy: date = HOY, nombre: str = "data.sqlite3") -> None:
        self.hoy = hoy
        self.db = tmp_path / nombre
        self.ajustes = Ajustes(self.db)
        self.ajustes.cambiar({"basal_kcal": 1700, "kcal_por_paso": 0.04, "pasos_por_defecto": 7000,
                              "fc_max": 185, "fc_reposo": 50}, desde=DESDE_SIEMPRE)
        self.registro = RegistroComidas(self.db)
        self.pesos = RegistroPeso(self.db)
        self.objetivos = ObjetivosDia(self.db)
        self.store = DataStore(self.db)
        self.planes = Planes(self.db)
        self.cliente = TestClient(crear_app(self.registro, MagicMock(), self.ajustes, hoy=lambda: self.hoy,
                                            pesos=self.pesos, objetivos=self.objetivos, store=self.store,
                                            ahora=lambda: AHORA))

    def get(self, ruta: str) -> dict:
        r = self.cliente.get(ruta)
        assert r.status_code == 200, r.text
        return r.json()

    def clase(self, ident: str, clase: str):
        return self.cliente.post(f"/api/actividad/{ident}/clase", json={"clase": clase})

    def plan(self, carreras: list[dict], sesiones: list[dict]) -> int:
        datos = {"nombre": "plan inventado", "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}],
                 "carreras": [{"apartado": 0, "estado": "", "objetivo": "", "principal": True, **c} for c in carreras],
                 "sesiones": [{"apartado": 0, "bloques": [], "clave": False, **s} for s in sesiones]}
        return self.planes.crear(datos, datetime(2026, 10, 1, 9, 0))

    def plan_con_semana(self) -> int:
        datos = {"nombre": "plan con semana", "apartados": [{"titulo": "Semanas", "parte": "previsto"}],
                 "carreras": [{"apartado": 0, "nombre": "Maratón inventada", "fecha": "2026-12-13", "objetivo": "3:00",
                               "estado": "pendiente", "principal": True}],
                 "semanas": [{"apartado": 0, "n": 1, "desde": LUNES.isoformat(),
                              "hasta": (LUNES + timedelta(days=6)).isoformat(), "previsto_s": 18000, "clave": "",
                              "hecho_plan_s": None, "hecho_plan_km": None}],
                 "sesiones": [], "nutricion": [], "incidencias": [], "notas": []}
        return self.planes.crear(datos, datetime(2026, 10, 1, 9, 0))


def _clasificar():
    from tridata.movimiento import clasificar
    return clasificar


# -- R1 · R2: the rule (criterio portante) ---------------------------------------------------------------------------

def test_regla_de_la_clase(tmp_path):  # R1 · R-460, R-464, G-88 · C-580, C-581, C-585
    e = Entorno(tmp_path)
    dia = HOY - timedelta(days=5)
    tramo = HijaMultideporte(activity_id="tramo", activity_date=dia, activity_type="cycling", name="tramo bici",
                             duration_seconds=1800, parent_activity_id="padre")
    lista = [_act("b25", dia, "cycling", 25 * 60, 160), _act("b4459", dia, "road_biking", 44 * 60 + 59),
             _act("b45", dia, "gravel_cycling", 45 * 60), _act("b4959", dia, "cycling", 49 * 60 + 59),
             _act("b50", dia, "road_biking", 50 * 60), _act("b105", dia, "mountain_biking", 65 * 60),
             _act("rodillo", dia, "indoor_cycling", 1800), _act("virtual", dia, "virtual_ride", 1800), tramo,
             _act("carrera", dia, "running", 1200)]
    e.store.save_activities(lista)
    clases = _clasificar()(e.store, e.store.activities_between(dia, dia))
    assert {k: (v["clase"], v["origen"]) for k, v in clases.items()} == {
        "b25": ("desplazamiento", "regla"), "b4459": ("desplazamiento", "regla"), "b45": ("desplazamiento", "regla"),
        "b4959": ("desplazamiento", "regla"), "b50": ("entreno", "regla"),
        "b105": ("entreno", "regla"), "rodillo": ("entreno", "siempre"), "virtual": ("entreno", "siempre"),
        "tramo": ("entreno", "siempre")}
    assert "carrera" not in clases  # only the bikes have a class
    assert clases["rodillo"]["corregible"] is False and clases["tramo"]["corregible"] is False
    assert clases["b25"]["corregible"] is True



def test_un_solo_corte_de_50_minutos():  # unit 161 · R1 · R2: the same cut as Calendar and the plan (056, 159)
    import tridata.movimiento as movimiento
    from tridata.calendario.sincronizar import MINIMO_BICI_S
    from tridata.conversaciones import contexto
    from tridata.movimiento.acciones import ACCIONES
    assert movimiento.UMBRAL_S == MINIMO_BICI_S == 50 * 60
    textos = [movimiento.TEXTO_ORIGEN[movimiento.REGLA], ACCIONES[0].linea_para_claude, contexto.__doc__ or "",
              open(contexto.__file__, encoding="utf-8").read()]
    assert movimiento.TEXTO_ORIGEN[movimiento.REGLA] == "por la regla de los 50 min"
    assert "cincuenta minutos" in ACCIONES[0].linea_para_claude
    assert "de menos de cincuenta minutos" in textos[3]
    assert not any("cuarenta y cinco" in t or "45 min" in t for t in textos)

def test_bici_del_dia_de_una_carrera_del_plan_es_entreno(tmp_path):  # R1 · R-464
    e = Entorno(tmp_path)
    dia = HOY - timedelta(days=3)
    e.plan([{"nombre": "Triatlón inventado", "fecha": dia.isoformat()}], [])
    e.store.save_activities([_act("b30", dia, "cycling", 1800), _act("otro", dia - timedelta(days=1), "cycling", 1800)])
    clases = _clasificar()(e.store, e.store.activities_between(dia - timedelta(days=1), dia))
    assert (clases["b30"]["clase"], clases["b30"]["origen"]) == ("entreno", "plan")
    assert clases["otro"]["clase"] == "desplazamiento"


def test_bici_corta_un_dia_de_bici_en_el_plan_es_entreno(tmp_path):  # R2
    e = Entorno(tmp_path)
    dia_bici, dia_carrera = HOY - timedelta(days=2), HOY - timedelta(days=1)
    e.plan([{"nombre": "Maratón inventada", "fecha": "2026-12-13"}],
           [{"fecha": dia_bici.isoformat(), "titulo": "Bici suave 30'"},
            {"fecha": dia_carrera.isoformat(), "titulo": "Rodaje 40'"}])
    e.store.save_activities([_act("con-sesion", dia_bici, "cycling", 1800),
                             _act("sin-sesion", dia_carrera, "cycling", 1800)])
    clases = _clasificar()(e.store, e.store.activities_between(dia_bici, dia_carrera))
    assert (clases["con-sesion"]["clase"], clases["con-sesion"]["origen"]) == ("entreno", "plan")
    assert (clases["sin-sesion"]["clase"], clases["sin-sesion"]["origen"]) == ("desplazamiento", "regla")


# -- R4 · R7: the expenditure and the calibration ----------------------------------------------------------------------

def _dia_r4() -> tuple[dict, list[dict]]:
    stats = {"stat_date": HOY.isoformat(), "steps": 7900}
    acts = [_act("bici", HOY, "cycling", 25 * 60, 160).to_dict(),
            _act("carrera", HOY, "running", 45 * 60, 520).to_dict()]
    return stats, acts


def test_reparto_del_gasto_sin_mover_el_total():  # R4 · R-462 · C-583
    stats, acts = _dia_r4()
    config = ConfigGasto(basal_kcal=1700, kcal_por_paso=0.04, pasos=7000)
    clases = {"bici": {"clase": "desplazamiento", "origen": "regla", "decidido_en": None, "corregible": True}}
    antes = estimar_gasto(config, stats, acts)
    ahora = estimar_gasto(config, stats, acts, clases=clases)
    assert ahora["kcal"] == antes["kcal"]
    d = ahora["desglose"]
    # bug 181 (R1): each one adds its kcal minus the basal of its minutes (1700 / 1440 per minute): the commute of
    # 25 min 160 − 29.5 = 130.5, the run of 45 min 520 − 53.1 = 466.9
    assert d["pasos_kcal"] == 316 and d["desplazamientos_kcal"] == 130.5 and d["movimiento_kcal"] == 446.5
    assert d["entreno_kcal"] == 466.9
    assert ahora["kcal"] == round(1700 + 446.5 + 466.9, 1) == 2613.4
    assert d["entreno_hecho_kcal"] == antes["desglose"]["entreno_hecho_kcal"] == 597.4  # what margen.py reads
    assert [x["actividad_id"] for x in d["desplazamientos"]] == ["bici"]
    assert d["desplazamientos"][0]["minutos"] == 25 and d["desplazamientos"][0]["origen"] == "regla"
    assert {h["actividad_id"]: h["clase"] for h in d["entreno_hecho"]} == {"bici": "desplazamiento", "carrera": None}
    assert gasto_hecho(ahora)["kcal"] == gasto_hecho(antes)["kcal"]


def test_pasos_supuestos_no_bajan_por_ir_en_bici():  # R4 · S-130
    stats, acts = _dia_r4()
    config = ConfigGasto(basal_kcal=1700, kcal_por_paso=0.04, pasos=10000)
    clases = {"bici": {"clase": "desplazamiento", "origen": "regla", "decidido_en": None, "corregible": True}}
    antes, ahora = estimar_gasto(config, stats, acts), estimar_gasto(config, stats, acts, clases=clases)
    assert ahora["desglose"]["pasos_supuestos"] == antes["desglose"]["pasos_supuestos"] == 2100
    assert ahora["kcal"] == antes["kcal"]


def test_calibracion_resta_tambien_los_desplazamientos(tmp_path):  # R7 · R-465 · C-586
    e = Entorno(tmp_path)
    dia = HOY - timedelta(days=2)
    e.store.save_daily_stats(DailyStats(stat_date=dia, steps=9000, total_calories=2900))
    e.store.save_activities([_act("bici", dia, "cycling", 25 * 60, 160)])
    cierres = Cierres(e.db, ajustes=e.ajustes, pesos=e.pesos, objetivos=e.objetivos, store=e.store,
                      registro=e.registro)
    with sqlite3.connect(e.db) as conn:
        conn.execute("INSERT INTO cierre_dia (dia, estado, comida_cerrada_en, motivo_cierre, gasto_estimado, "
                     "gasto_real) VALUES (?, 'cerrado_garmin', ?, 'boton', 2400, 2900)",
                     (dia.isoformat(), datetime(2026, 10, 20, 9).isoformat()))
    (fila,) = cierres._dias_cerrados_para_calibrar()
    assert fila["actividades_kcal"] == 130.5  # bug 181 (R3): 160 − 29.5 of the basal of its 25 min


# -- R3: Hoy ---------------------------------------------------------------------------------------------------------

def _hoy_r3(e: Entorno, pasos: int | None = 7900) -> None:
    if pasos is not None:
        e.store.save_daily_stats(DailyStats(stat_date=HOY, steps=pasos))
    e.store.save_activities([_act("bici-hoy", HOY, "cycling", 25 * 60, 160, metros=6000),
                             _act("carrera-hoy", HOY, "running", 45 * 60, 520, metros=9000)])


def test_hoy_movimiento_del_dia_y_entreno(tmp_path):  # R3 · R-461 · C-580, C-582
    e = Entorno(tmp_path)
    _hoy_r3(e)
    h = e.get("/api/hoy")
    m = h["movimiento"]
    assert m["texto"] == "7.900 pasos + bici 25 min"
    assert m["pasos"] == 7900
    assert [x["actividad_id"] for x in m["desplazamientos"]] == ["bici-hoy"]
    assert m["desplazamientos"][0]["kcal"] == 130.5 and m["desplazamientos"][0]["minutos"] == 25  # bug 181: net
    dia = e.get(f"/api/dia?fecha={HOY.isoformat()}")
    assert m["kcal"] == dia["gasto"]["desglose"]["movimiento_kcal"] == 316 + 130.5
    assert [a["actividad_id"] for a in h["entreno"]] == ["carrera-hoy"]
    assert [a["actividad_id"] for a in h["entreno_hecho"]] == ["carrera-hoy"]
    assert h["entreno_hecho"][0]["nombre"].startswith("running")


def test_hoy_sin_pasos_aun_no_ha_llegado_y_sin_desplazamientos_solo_pasos(tmp_path):  # R3 · G-47
    e = Entorno(tmp_path)
    _hoy_r3(e, pasos=None)
    m = e.get("/api/hoy")["movimiento"]
    assert m["pasos"] is None and m["estado_pasos"] == "no_ha_llegado"
    assert "aún no ha llegado" in m["texto"] and "0 pasos" not in m["texto"]

    otro = Entorno(tmp_path, nombre="otra.sqlite3")
    otro.store.save_daily_stats(DailyStats(stat_date=HOY, steps=7900))
    m = otro.get("/api/hoy")["movimiento"]
    assert m["texto"] == "7.900 pasos" and m["desplazamientos"] == []


def test_bici_larga_de_hoy_es_entreno_con_su_boton(tmp_path):  # R3 · C-581
    e = Entorno(tmp_path)
    e.store.save_activities([_act("orio", HOY, "road_biking", 65 * 60, 700)])
    h = e.get("/api/hoy")
    (bici,) = h["entreno"]
    assert bici["clase"] == "entreno" and bici["corregible"] is True
    assert h["movimiento"]["desplazamientos"] == []


# -- R5: the correction in the app, and after a sync ----------------------------------------------------------------

def _semana_bici(e: Entorno) -> dict:
    s = e.get("/api/fitness?dias=42")["semanas"][-1]
    assert s["lunes"] == LUNES.isoformat()
    return s["deportes"]["bici"]


def test_correccion_en_la_app_y_tras_sincronizar(tmp_path):  # R5 · R-463, G-88 · C-584
    e = Entorno(tmp_path)
    e.plan_con_semana()
    e.store.save_activities([_act("b40", HOY, "cycling", 40 * 60, 250, metros=12000)])
    assert [x["actividad_id"] for x in e.get("/api/hoy")["movimiento"]["desplazamientos"]] == ["b40"]
    assert _semana_bici(e)["horas"] == 0

    r = e.clase("b40", "entreno")
    assert r.status_code == 200, r.text
    assert r.json()["clase"] == "entreno" and r.json()["origen"] == "andres"
    assert r.json()["decidido_en"].startswith("2026-10-21")
    h = e.get("/api/hoy")
    assert [a["actividad_id"] for a in h["entreno"]] == ["b40"] and h["movimiento"]["desplazamientos"] == []
    dia = e.get(f"/api/dia?fecha={HOY.isoformat()}")
    assert dia["gasto"]["desglose"]["desplazamientos"] == []
    assert round(_semana_bici(e)["horas"], 2) == 0.67
    from tridata.plan.semanas import vista
    plan = e.planes.leer(e.planes.en_curso(HOY))
    assert vista(plan, e.store, HOY)["semanas"][0]["hecho"]["bici"]["n"] == 1

    # Garmin brings the same activity again, even with another name: Andrés' word stays
    e.store.save_activities([_act("b40", HOY, "cycling", 40 * 60, 250, metros=12000, nombre="Otro nombre")])
    assert [a["actividad_id"] for a in e.get("/api/hoy")["entreno"]] == ["b40"]


def test_al_reves_fue_desplazamiento(tmp_path):  # R5
    e = Entorno(tmp_path)
    e.store.save_activities([_act("b50", HOY, "cycling", 50 * 60, 300)])
    assert e.clase("b50", "desplazamiento").status_code == 200
    h = e.get("/api/hoy")
    assert h["entreno"] == [] and [x["actividad_id"] for x in h["movimiento"]["desplazamientos"]] == ["b50"]
    assert h["movimiento"]["desplazamientos"][0]["origen"] == "andres"


def test_correccion_que_no_se_puede(tmp_path):  # R5
    e = Entorno(tmp_path)
    e.store.save_activities([_act("b40", HOY, "cycling", 40 * 60), _act("run", HOY, "running", 1800),
                             _act("rodillo", HOY, "indoor_cycling", 1800),
                             HijaMultideporte(activity_id="tramo", activity_date=HOY, activity_type="cycling",
                                              name="tramo", duration_seconds=1800, parent_activity_id="p")])
    assert e.clase("b40", "entrenamiento").status_code == 400
    assert e.cliente.post("/api/actividad/b40/clase", json=["entreno"]).status_code == 400
    for ident in ("run", "rodillo", "tramo", "no-existe"):
        assert e.clase(ident, "entreno").status_code == 404, ident
    from tridata.movimiento import decisiones
    assert decisiones(e.db) == {}


# -- R6: with the team and the «sí» ----------------------------------------------------------------------------------

def _equipo(e: Entorno):
    from tridata.conversaciones.desde_pc import montar_equipo
    return montar_equipo(e.db, store=e.store, medicos_dir=e.db.parent / "medicos", hoy=lambda: e.hoy,
                         ahora=lambda: AHORA)


def test_correccion_con_el_equipo(tmp_path):  # R6 · R-463
    from tridata.conversaciones.desde_pc import hacer_desde_pc, preparar_desde_pc
    from tridata.movimiento import clasificar, decisiones

    e = Entorno(tmp_path)
    e.store.save_activities([_act("ayer-bici", AYER, "cycling", 25 * 60, 160)])
    equipo = _equipo(e)
    entrada = {"accion": "bici_clase", "dia": AYER.isoformat(), "texto": "entreno"}
    texto = preparar_desde_pc(equipo, entrada, "la bici de ayer fue entrenamiento")
    assert "Huella:" in texto and "25 min" in texto and "160 kcal" in texto, texto
    assert decisiones(e.db) == {}  # proposing writes nothing
    huella = texto.rsplit("Huella:", 1)[1].strip()
    hecho = hacer_desde_pc(equipo, "entrenador", entrada, huella, "la bici de ayer fue entrenamiento")
    assert hecho.startswith("Hecho"), hecho
    clase = clasificar(e.store, e.store.activities_between(AYER, AYER))["ayer-bici"]
    assert (clase["clase"], clase["origen"]) == ("entreno", "andres")


def test_equipo_dos_bicis_elige_y_sin_bici_no(tmp_path):  # R6
    from tridata.conversaciones.desde_pc import preparar_desde_pc

    e = Entorno(tmp_path)
    e.store.save_activities([_act("ida", AYER, "cycling", 20 * 60, 120, nombre="Ida al gimnasio"),
                             _act("vuelta", AYER, "cycling", 22 * 60, 130, nombre="Vuelta a casa"),
                             _act("rodillo", HOY, "indoor_cycling", 1800)])
    equipo = _equipo(e)
    texto = preparar_desde_pc(equipo, {"accion": "bici_clase", "dia": AYER.isoformat(), "texto": "entreno"})
    assert texto.startswith("Hay más de uno"), texto
    texto = preparar_desde_pc(equipo, {"accion": "bici_clase", "dia": AYER.isoformat(), "texto": "entreno",
                                       "objeto": "vuelta"})
    assert "Huella:" in texto and "22 min" in texto, texto
    texto = preparar_desde_pc(equipo, {"accion": "bici_clase", "dia": AYER.isoformat(), "texto": "entreno",
                                       "eleccion": 1})
    assert "Huella:" in texto, texto
    texto = preparar_desde_pc(equipo, {"accion": "bici_clase", "dia": HOY.isoformat(), "texto": "desplazamiento"})
    assert texto.startswith("No se puede"), texto


# -- R9 · R10: the weeks and the plan without commutes --------------------------------------------------------------

def _semana_r9(e: Entorno) -> None:
    e.store.save_activities([
        _act("larga", LUNES, "road_biking", 90 * 60, 900, metros=45000, hr=135),
        _act("ida", LUNES + timedelta(days=1), "cycling", 25 * 60, 160, metros=6000, hr=110),
        _act("vuelta", LUNES + timedelta(days=1), "cycling", 25 * 60, 160, metros=6000, hr=110)])


def test_semanas_y_plan_sin_desplazamientos(tmp_path):  # R9 · R-467 · C-588
    e = Entorno(tmp_path)
    ident = e.plan_con_semana()
    _semana_r9(e)
    bici = _semana_bici(e)
    assert bici["horas"] == 1.5 and bici["km"] == 45
    assert e.get("/api/fitness?dias=42")["semanas"][-1]["total"]["horas"] == 1.5
    (b,) = [d for d in e.get("/api/hoy")["semana"]["deportes"] if d["clave"] == "bici"]
    assert b["texto"] == "1 h 30" and b["sesiones"] == 1
    from tridata.plan.semanas import semana, vista
    plan = e.planes.leer(ident)
    assert vista(plan, e.store, HOY)["semanas"][0]["hecho"]["bici"]["segundos"] == 5400
    dias = {d["fecha"]: d for d in semana(plan, 1, e.store, HOY)["dias"]}
    assert dias[(LUNES + timedelta(days=1)).isoformat()]["estado"] == "no_hecho"  # only commutes: not done
    assert dias[LUNES.isoformat()]["estado"] == "hecho"


def test_lista_de_la_semana_con_desplazamientos_al_final(tmp_path):  # R10 · R-468 · C-589
    e = Entorno(tmp_path)
    _semana_r9(e)
    s = e.get(f"/api/fitness/semana?lunes={LUNES.isoformat()}&deporte=bici")
    assert [a["actividad_id"] for a in s["actividades"]][0] == "larga"
    assert sorted(a["actividad_id"] for a in s["actividades"][1:]) == ["ida", "vuelta"]
    assert [bool(a.get("desplazamiento")) for a in s["actividades"]] == [False, True, True]
    assert s["totales"]["sesiones"] == 1 and s["totales"]["horas"] == 1.5
    detalle = e.get("/api/actividad/ida")
    assert detalle["clase"]["clase"] == "desplazamiento" and detalle["clase"]["corregible"] is True
    assert e.get("/api/actividad/larga")["clase"]["clase"] == "entreno"

    assert e.clase("ida", "entreno").status_code == 200
    s = e.get(f"/api/fitness/semana?lunes={LUNES.isoformat()}&deporte=bici")
    assert s["totales"]["horas"] == round((90 + 25) / 60, 2) and s["totales"]["sesiones"] == 2
    (b,) = [d for d in e.get("/api/hoy")["semana"]["deportes"] if d["clave"] == "bici"]
    assert b["texto"] == "1 h 55"


# -- R11: the load and the last activity ------------------------------------------------------------------------------

def test_carga_y_ultima_actividad_sin_desplazamientos(tmp_path):  # R11 · R-469 · C-590
    con, sin = Entorno(tmp_path, nombre="con.sqlite3"), Entorno(tmp_path, nombre="sin.sqlite3")
    entreno = _act("rodaje", AYER, "running", 3000, 500, metros=10000, hr=150)
    for e in (con, sin):
        e.store.save_activities([entreno])
    con.store.save_activities([_act("ida", HOY, "cycling", 25 * 60, 160, metros=6000, hr=140)])
    f_con, f_sin = con.get("/api/fitness?dias=42"), sin.get("/api/fitness?dias=42")
    assert f_con["carga"]["hoy"]["tsb"] == f_sin["carga"]["hoy"]["tsb"]
    assert f_con["carga"]["hoy"]["atl"] == f_sin["carga"]["hoy"]["atl"]
    assert f_con["carga"]["hoy"]["actividades"] == []
    assert f_con["ultima_actividad"]["actividad_id"] == "rodaje"
    assert (con.get("/api/hoy")["como_llegas"]["frescura"] == sin.get("/api/hoy")["como_llegas"]["frescura"])


# -- R8: the context of the team ------------------------------------------------------------------------------------

def _contexto(e: Entorno) -> tuple[str, dict]:
    from tridata.conversaciones.desde_pc import contexto
    bloques = contexto(_equipo(e)).bloques
    return bloques[0], json.loads(bloques[2])


def test_contexto_del_equipo(tmp_path):  # R8 · R-466 · C-587
    e = Entorno(tmp_path)
    sin = Entorno(tmp_path, nombre="sin.sqlite3")
    for x in (e, sin):
        x.store.save_activities([_act("carrera", AYER, "running", 45 * 60, 520, metros=9000, hr=150)])
    e.store.save_daily_stats(DailyStats(stat_date=AYER, steps=8000))
    e.store.save_activities([_act("bici", AYER, "cycling", 25 * 60, 160, metros=6000, hr=140),
                             _act("orio", HOY, "road_biking", 65 * 60, 700, metros=30000, hr=130)])
    instrucciones, datos = _contexto(e)
    (dia,) = [d for d in datos["dias"] if d["fecha"] == AYER.isoformat()]
    assert [x["id"] for x in dia["entrenos"]] == ["carrera"]
    mov = dia["movimiento"]
    assert mov["pasos"] == 8000
    (d,) = mov["desplazamientos"]
    assert d["id"] == "bici" and d["minutos"] == 25 and d["kcal"] == 160
    assert d["clase"] == "desplazamiento" and d["decidido_por"] == "regla"
    (hoy,) = [x for x in datos["dias"] if x["fecha"] == HOY.isoformat()]
    (orio,) = hoy["entrenos"]
    assert orio["clase"] == "entreno" and orio["decidido_por"] == "regla"
    _, datos_sin = _contexto(sin)
    (dia_sin,) = [x for x in datos_sin["dias"] if x["fecha"] == AYER.isoformat()]
    assert dia["carga"] == dia_sin["carga"]
    assert "desplazamiento" in instrucciones and "bici_clase" in instrucciones


def test_contexto_no_crea_la_tabla(tmp_path):  # R8: read without creating anything (trap of the 082)
    e = Entorno(tmp_path)
    e.store.save_activities([_act("bici", AYER, "cycling", 25 * 60, 160)])
    _contexto(e)
    with sqlite3.connect(e.db) as conn:
        assert conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'clase_bici'").fetchone() is None


@pytest.mark.parametrize("ruta", ["/api/hoy", "/api/fitness?dias=42"])
def test_sin_bicis_nada_cambia(tmp_path, ruta):  # nothing changes without bikes
    e = Entorno(tmp_path)
    e.store.save_activities([_act("run", HOY, "running", 1800, 300, hr=140)])
    assert e.get(ruta)
