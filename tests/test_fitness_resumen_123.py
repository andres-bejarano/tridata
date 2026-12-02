"""Unit 123 (REC-63 of `ver-fitness`): Fitness with four blocks, «Tus semanas» on a screen of its own, the activities
of a week named by what they were and the zone colours of the Garmin watch.

Plans v59: R-383..R-386 · C-483..C-487. Unit level: the name by content (`fitness.actividades_semana`, criterio
portante R4), the colours served (`estilos.css`) and what the page no longer carries. Every value is invented: the
sessions, the HR, the laps, the names.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from tridata import fitness
from tridata.garmin_client import ActividadGarmin
from tridata.models import Activity, ActivityLap
from tridata.nutricion import DESDE_SIEMPRE, Ajustes
from tridata.plan import Planes
from tridata.storage import DataStore

ESTATICOS = Path(__file__).resolve().parents[1] / "src" / "tridata" / "web" / "static"
HOY = date(2026, 12, 3)  # a Thursday
LUNES = date(2026, 11, 30)  # «la semana del 30 nov»
MIERCOLES = LUNES + timedelta(days=2)
ZONAS = [[55, 120], [121, 140], [141, 155], [156, 168], [169, 180]]
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
GARMIN = {"z1": "#9E9E9E", "z2": "#3FA9F5", "z3": "#43B02A", "z4": "#FF8A00", "z5": "#E5252A"}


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

    def actividad(self, ident: str, dia: date, tipo: str, segundos: float, metros: float | None,
                  pulso: float | None = None, nombre: str = "San Sebastián Carrera",
                  vueltas: list[tuple[float, float, float | None]] | None = None, hora: str = "08:00") -> None:
        """`vueltas`: (metres, seconds, mean HR) of each lap."""
        self.store.save_activities([Activity(activity_id=ident, activity_date=dia, activity_type=tipo, name=nombre,
                                             duration_seconds=segundos, distance_meters=metros, avg_hr=pulso,
                                             start_time_local=f"{dia.isoformat()} {hora}:00")])
        if vueltas:
            self.store.save_activity_laps([ActivityLap(ident, i, distance_meters=m, duration_seconds=s, avg_hr=fc)
                                           for i, (m, s, fc) in enumerate(vueltas)])

    def plan(self, sesiones: list[dict], carreras: list[dict] | None = None) -> int:
        datos = {"nombre": "plan inventado", "apartados": [{"titulo": "Sesiones", "parte": "sesiones_clave"}],
                 "carreras": [{"apartado": 0, "nombre": "Maratón inventado", "fecha": "2027-03-07", "objetivo": "",
                               "estado": "", "principal": True}]
                 + [{"apartado": 0, "objetivo": "", "estado": "", "principal": False, **c} for c in carreras or []],
                 "sesiones": [{"apartado": 0, "bloques": [], "clave": False, **s} for s in sesiones]}
        return Planes(self.db).crear(datos, datetime(2026, 11, 1, 9, 0))

    def semana(self, deporte: str = fitness.TODOS) -> list[dict]:
        return fitness.actividades_semana(self.store, self.ajustes.historial_fc(), LUNES, deporte, HOY)["actividades"]


@pytest.fixture
def base(tmp_path) -> Base:
    return Base(tmp_path)


def _de(actividades: list[dict], ident: str) -> dict:
    return next(a for a in actividades if a["actividad_id"] == ident)


# -- R4 · R-386 (criterio portante): each activity of the week said by its content, never by Garmin's name ----------

def test_con_sesion_del_plan_sale_su_titulo_y_sus_bloques(base):  # R4 · R-386, C-486
    base.plan([{"fecha": MIERCOLES.isoformat(), "titulo": "Umbral 2×5′",
                "bloques": ["15' calentar", "2x5' a 4:05 (2' rec)", "15' soltar"]}])
    base.actividad("u1", MIERCOLES, "running", 42 * 60, 8200, 152, nombre="San Sebastián Carrera")
    a = _de(base.semana(), "u1")
    assert a["nombre_contenido"] == "Umbral 2×5′"
    assert a["linea"] == "15′ calentar · 2×5′ a 4:05 · 15′ soltar"
    assert "San Sebastián" not in a["nombre_contenido"] + a["linea"]
    assert a["duracion_s"] == 42 * 60 and a["fecha"] == MIERCOLES.isoformat()  # its day and its duration


def test_sin_plan_un_rodaje_en_z2_dice_distancia_ritmo_y_fc(base):  # R4 · R-386, C-487
    base.actividad("r1", LUNES, "running", 10.2 * 312, 10200, 141, nombre="San Sebastián Carrera",
                   vueltas=[(5100, 5.1 * 312, 138), (5100, 5.1 * 312, 144)])
    a = _de(base.semana(), "r1")
    assert a["nombre_contenido"] == "Rodaje Z2"
    assert a["linea"] == "10,2 km a 5:12 /km · FC media 141"


def test_sin_plan_el_tipo_se_deduce_de_lo_que_fue(base):  # R4 · R-386: Tirada larga, Series, Natación, Bici, Fuerza
    base.actividad("larga", LUNES, "running", 2 * 3600, 21100, 138, vueltas=[(21100, 7200, 138)])
    base.actividad("series", LUNES + timedelta(days=1), "running", 50 * 60, 10000, 150,
                   vueltas=[(2000, 720, 125), (1000, 230, 172), (400, 180, 130), (1000, 230, 174), (400, 180, 130),
                            (1000, 230, 175), (4200, 1430, 128)])
    base.actividad("agua", LUNES + timedelta(days=2), "lap_swimming", 46 * 60, 2400, None)
    base.actividad("bici", LUNES + timedelta(days=3), "road_biking", 2 * 3600, 57000, 128)
    base.actividad("gym", LUNES + timedelta(days=3), "strength_training", 45 * 60, None, 105, hora="19:00")
    semana = base.semana()
    assert _de(semana, "larga")["nombre_contenido"] == "Tirada larga"
    assert _de(semana, "series")["nombre_contenido"] == "Series"
    assert _de(semana, "agua")["nombre_contenido"] == "Natación"
    assert _de(semana, "agua")["linea"] == "2.400 m a 1:55 /100 m"
    assert _de(semana, "bici")["nombre_contenido"] == "Bici"
    assert _de(semana, "bici")["linea"] == "57,0 km a 28,5 km/h · FC media 128"
    assert _de(semana, "gym")["nombre_contenido"] == "Fuerza"
    for a in semana:
        assert "San Sebastián" not in a["nombre_contenido"] + a["linea"]


def test_la_sesion_del_plan_se_empareja_por_dia_y_deporte(base):  # R4 · R-386: a ride of the plan is not the run
    base.plan([{"fecha": MIERCOLES.isoformat(), "titulo": "Bici suave", "bloques": ["1h30 suave"]},
               {"fecha": (MIERCOLES + timedelta(days=1)).isoformat(), "titulo": "Rodaje 40′",
                "bloques": ["40' a 5:30"]}])
    base.actividad("corre", MIERCOLES, "running", 40 * 60, 8000, 140, vueltas=[(8000, 2400, 135)])
    base.actividad("pedal", MIERCOLES, "road_biking", 90 * 60, 45000, 125, hora="18:00")
    semana = base.semana()
    assert _de(semana, "pedal")["nombre_contenido"] == "Bici suave"
    assert _de(semana, "pedal")["linea"] == "1h30 suave"
    assert _de(semana, "corre")["nombre_contenido"] == "Rodaje Z2"  # the run of the plan is the next day


def test_sin_pulso_ni_vueltas_no_rompe(base):  # R5: a run without HR, without laps, without distance
    base.actividad("nada", LUNES, "running", 30 * 60, None, None)
    a = _de(base.semana(), "nada")
    assert a["nombre_contenido"] == "Rodaje"
    assert a["linea"] == ""


# -- R4 · R-386 (asked by the parent, 2026-12-02): a race is said as the race it was -------------------------------

def test_la_carrera_del_plan_toma_su_nombre_y_su_linea(base):  # R4 · R-386: «su tipo» on a race day
    base.plan([], carreras=[{"nombre": "Maratón de Valencia", "fecha": MIERCOLES.isoformat()}])
    base.actividad("calentar", MIERCOLES, "running", 12 * 60, 2000, 120, hora="08:00")
    base.actividad("mvlc", MIERCOLES, "running", 3 * 3600 + 5 * 60 + 12, 42195, 160, nombre="Valencia Carrera",
                   hora="08:30")
    semana = base.semana()
    assert _de(semana, "mvlc")["nombre_contenido"] == "Maratón de Valencia"
    assert _de(semana, "mvlc")["linea"] == "42,2 km en 3:05:12 a 4:23 /km · FC media 160"
    assert _de(semana, "calentar")["nombre_contenido"] == "Rodaje Z1"  # the warm-up is not the race


def test_la_carrera_de_ajustes_tambien(base):  # R4 · R-386: the races of Ajustes too
    base.ajustes.anadir_carrera("10K de prueba", (LUNES + timedelta(days=1)).isoformat(), 0)
    base.actividad("diez", LUNES + timedelta(days=1), "running", 40 * 60, 10000, 168)
    a = _de(base.semana(), "diez")
    assert a["nombre_contenido"] == "10K de prueba"
    assert a["linea"] == "10,0 km en 40:00 a 4:00 /km · FC media 168"


def test_una_competicion_de_garmin_sin_carrera_apuntada_sale_carrera(base):  # R4 · R-386
    base.store.save_activities([ActividadGarmin(activity_id="cg", activity_date=LUNES, activity_type="running",
                                                name="Behobia Carrera", duration_seconds=80 * 60,
                                                distance_meters=20030, avg_hr=165, event_type="race")])
    a = _de(base.semana(), "cg")
    assert a["nombre_contenido"] == "Carrera"
    assert a["linea"] == "20,0 km en 1:20:00 a 4:00 /km · FC media 165"


# -- R2 · R-384, C-484: the zone colours of the Garmin watch, light and dark -----------------------------------------

def _variables(css: str, selector: str) -> dict[str, str]:
    bloque = re.search(re.escape(selector) + r"([^}]*)\}", css)
    assert bloque, selector
    return {k: v.strip().upper() for k, v in re.findall(r"--zona-(\d):\s*([^;]+);", bloque.group(1))}


def test_las_zonas_tienen_los_colores_del_reloj_garmin():  # R2 · R-384, C-484
    css = (ESTATICOS / "estilos.css").read_text(encoding="utf-8")
    claro = _variables(css, ":root {\n  --dep-correr")
    assert claro == {str(i): GARMIN[f"z{i}"] for i in range(1, 6)}
    oscuro = _variables(css, ':root[data-tema="oscuro"] {\n  --dep-correr')
    assert set(oscuro) == {"1", "2", "3", "4", "5"}
    # the lap pills use the same five colours, not a palette of their own
    for i in range(1, 6):
        assert re.search(rf"\.zona-vuelta\.z{i}\s*\{{[^}}]*var\(--zona-{i}\)", css), i


# -- R1 · R-383: what Fitness no longer shows, and 3 months by default ------------------------------------------------

def test_fitness_ya_no_lleva_ultima_actividad_recuperacion_ni_ultimas_carreras():  # R1 · R-383, C-483
    html = (ESTATICOS / "index.html").read_text(encoding="utf-8")
    for viejo in ('id="fitness-ultima"', 'id="fitness-recuperacion"', 'id="fitness-carreras"', "Última actividad"):
        assert viejo not in html, viejo
    for nuevo in ('id="fitness-carga"', 'id="fitness-semanas"', 'id="fitness-resumen"', 'id="fitness-zapatillas"'):
        assert nuevo in html, nuevo
    orden = [html.index(f'id="{i}"') for i in ("fitness-carga", "fitness-semanas", "fitness-resumen",
                                                "fitness-zapatillas")]
    assert orden == sorted(orden)
    assert re.search(r'data-dias="91" aria-pressed="true"', html)  # 3 months by default
