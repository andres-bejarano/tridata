"""Unit 162 (REC-81 of `apuntar-fuerza`): the web API of strength, `web/fuerza.py`, over a temporary SQLite.

R1 (the session and what the plan foresaw), R2 (portante: «Guardar» keeps it at once with origin «tú»), R3 (repeat
the last), R4 (which session of Garmin), R5 (the days of the plan), R6/R7 (the progression), R8 (the names),
R10 (month and week) and R12 (reading creates nothing). Every name, kg and activity is invented.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime

import pytest
from starlette.testclient import TestClient

from tridata.fuerza import Fuerza
from tridata.models import Activity
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, RegistroComidas
from tridata.plan import Planes
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 12, 14)  # a Monday
AHORA = datetime(2026, 12, 14, 20, 0)
TABLAS_FUERZA = {"fuerza_registro", "fuerza_ejercicio"}
APUNTADO = [
    {"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 60},
    {"nombre": "Peso muerto", "series": 3, "reps": 6, "kg": 80},
    {"nombre": "Remo con barra", "no_hecho": True, "nota": "molestia en el hombro"},
]


def _gym(ident: str, dia: str, nombre: str, minutos: int, hora: str, pulso: float | None = None,
         kcal: float | None = None) -> Activity:
    return Activity(activity_id=ident, activity_date=date.fromisoformat(dia), activity_type="strength_training",
                    name=nombre, duration_seconds=minutos * 60, avg_hr=pulso, calories=kcal,
                    start_time_local=f"{dia}T{hora}:00")


class Mundo:
    def __init__(self, tmp_path, *, con_historia: bool = True) -> None:
        self.db = tmp_path / "data.sqlite3"
        ajustes = Ajustes(self.db)
        ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04}, desde=DESDE_SIEMPRE)
        self.store = DataStore(self.db)
        self.store.save_activities([
            _gym("g-hoy", "2026-12-14", "Fuerza", 55, "18:40", pulso=112, kcal=310),
            _gym("g-lun", "2026-12-07", "Fuerza pierna", 50, "19:00", pulso=105),
            _gym("g-a", "2026-12-10", "Fuerza mañana", 30, "08:10"),
            _gym("g-b", "2026-12-10", "Fuerza tarde", 45, "19:30"),
            Activity(activity_id="r-hoy", activity_date=HOY, activity_type="running", name="Rodaje inventado",
                     duration_seconds=1800, distance_meters=5000),
        ])
        Planes(self.db).crear({"nombre": "Plan inventado", "apartados": [{"titulo": "Semanas", "parte": "previsto"}],
                               "carreras": [], "semanas": [], "nutricion": [], "incidencias": [], "notas": [],
                               "sesiones": [
                                   {"apartado": 0, "fecha": "2026-12-14", "titulo": "Gimnasio · pierna",
                                    "bloques": ["Sentadilla, peso muerto y remo"], "clave": False},
                                   {"apartado": 0, "fecha": "2026-12-10", "titulo": "Gimnasio · torso",
                                    "bloques": ["Press banca y dominadas"], "clave": False},
                                   {"apartado": 0, "fecha": "2026-12-11", "titulo": "Rodaje 40′",
                                    "bloques": ["40′ suave"], "clave": False}]},
                              datetime(2026, 11, 30, 9, 0))
        if con_historia:
            fuerza = Fuerza(self.db)
            fuerza.guardar(date(2026, 12, 1), None, [{"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 55}],
                           AHORA, origen="andres")
            fuerza.guardar(date(2026, 12, 4), None, [
                {"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 57.5},
                {"nombre": "Dominadas", "series": [{"reps": 6}, {"reps": 6}, {"reps": 5}], "peso_corporal": True}],
                AHORA, origen="andres")
            fuerza.guardar(date(2026, 12, 7), "g-lun", [
                {"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 60},
                {"nombre": "Peso muerto", "series": 3, "reps": 6, "kg": 80}], AHORA, origen="andres")
        self.cliente = TestClient(crear_app(RegistroComidas(self.db), None, ajustes, hoy=lambda: HOY,
                                            store=self.store, ahora=lambda: AHORA))

    def get(self, ruta: str):
        return self.cliente.get(ruta)

    def post(self, cuerpo: dict):
        return self.cliente.post("/api/fuerza/sesion", json=cuerpo)

    def tablas(self) -> set[str]:
        with sqlite3.connect(self.db) as conn:
            return {f[0] for f in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}

    def volcado(self) -> list[str]:
        conn = sqlite3.connect(self.db)
        try:
            return list(conn.iterdump())
        finally:
            conn.close()

    def registros(self) -> list[tuple]:
        with sqlite3.connect(self.db) as conn:
            return conn.execute("SELECT dia, activity_id, origen, papel FROM fuerza_registro ORDER BY dia, id").fetchall()


@pytest.fixture
def mundo(tmp_path) -> Mundo:
    return Mundo(tmp_path)


@pytest.fixture
def vacio(tmp_path) -> Mundo:
    return Mundo(tmp_path, con_historia=False)


# -- R12: reading never creates the tables ---------------------------------------------------------------------------

def test_leer_en_una_base_sin_tablas_no_crea_ninguna(vacio):  # R12 · trap of the 082
    assert not TABLAS_FUERZA & vacio.tablas()
    sesion = vacio.get("/api/fuerza/sesion?dia=2026-12-14")
    assert sesion.status_code == 200
    assert sesion.json()["registro"] is None
    assert sesion.json()["vacio"] == "Aún no has apuntado nada de fuerza."
    assert sesion.json()["hay_ultima"] is False
    assert vacio.get("/api/fuerza/ultima?antes=2026-12-14").json() is None
    assert vacio.get("/api/fuerza/nombres").json() == {"nombres": []}
    nunca = vacio.get("/api/fuerza/ejercicio?nombre=Sentadilla")
    assert nunca.status_code == 404 and nunca.json()["error"] == "Aún no has apuntado nada de fuerza."
    dias = vacio.get("/api/fuerza/dias?desde=2026-12-08&hasta=2026-12-14").json()
    assert dias["dias"]["2026-12-14"]["lineas"] == [] and dias["dias"]["2026-12-14"]["gimnasio"] is True
    resumen = vacio.get("/api/fuerza/resumen").json()
    assert resumen["mes"] == [] and resumen["aviso"] == "Aún no has apuntado nada de fuerza."
    assert not TABLAS_FUERZA & vacio.tablas()


# -- R1: the session -----------------------------------------------------------------------------------------------------

def test_sesion_de_hoy_sin_apuntar_con_garmin_y_lo_previsto(mundo):  # R1 · C-591
    antes = mundo.volcado()
    d = mundo.get("/api/fuerza/sesion?dia=2026-12-14").json()
    assert d["actividad"] == "g-hoy" and d["sin_garmin"] is False
    assert d["garmin"] == {"actividad_id": "g-hoy", "nombre": "Fuerza", "minutos": 55, "pulso": 112, "kcal": 310,
                           "hora": "18:40"}
    assert d["titulo"] == "Fuerza"
    assert d["fecha_hora"] == "Lunes 14 de diciembre · 18:40"
    assert d["registro"] is None and d["ejercicios"] == []
    assert d["vacio"] == "Aún no has apuntado nada de esta sesión."
    assert d["previsto"] == [{"titulo": "Gimnasio · pierna", "texto": "Sentadilla, peso muerto y remo"}]
    assert d["fuente"].startswith("Tiempo, pulso y 310 kcal, de Garmin.")
    assert d["hay_ultima"] is True
    assert mundo.volcado() == antes


def test_sesion_ya_apuntada_con_etiquetas_y_ultima(mundo):  # R1 · R9 · R3 (‹ última)
    d = mundo.get("/api/fuerza/sesion?dia=2026-12-07&actividad=g-lun").json()
    assert d["titulo"] == "Fuerza · Fuerza pierna"
    assert d["quien"] == "apuntado por ti"
    (sent, muerto) = d["ejercicios"]
    assert sent["nombre"] == "Sentadilla" and sent["series_texto"] == "4 × 8" and sent["kg_texto"] == "60 kg"
    assert sent["carga"]["texto"] == "60"
    assert sent["comparado"] == {"tipo": "record", "texto": "récord"}
    assert sent["ultima"] == "4 × 8 · 57,5"
    assert sent["mini"]["puntos"] == [55, 57.5, 60] and sent["mini"]["unidad"] == "kg"
    assert muerto["comparado"] == {"tipo": "primera", "texto": "primera vez"} and muerto["ultima"] is None
    assert d["cifras"] == {"series": 7, "volumen_kg": 1920 + 1440, "volumen": {"valor": "3,4", "unidad": "t"},
                           "hechos": 2, "apuntados": 2}


def test_lo_del_equipo_se_ve_igual_con_quien(mundo):  # R12 (158)
    Fuerza(mundo.db).guardar(date(2026, 12, 12), None, [{"nombre": "Sentadilla", "series": 3, "reps": 5, "kg": 70}],
                             AHORA, origen="equipo", papel="entrenador")
    d = mundo.get("/api/fuerza/sesion?dia=2026-12-12").json()
    assert d["quien"] == "apuntado por el equipo · entrenador"
    assert d["ejercicios"][0]["texto"] == "Sentadilla 3 × 5 · 70 kg"


@pytest.mark.parametrize("dia", ["2026-13-01", "ayer", "2026-12-15"])
def test_dia_mal_escrito_o_futuro_es_400(mundo, dia):  # R12
    r = mundo.get(f"/api/fuerza/sesion?dia={dia}")
    assert r.status_code == 400 and r.json()["error"]


def test_actividad_que_no_es_de_fuerza_de_ese_dia_es_404(mundo):  # R12
    assert mundo.get("/api/fuerza/sesion?dia=2026-12-14&actividad=r-hoy").status_code == 404
    assert mundo.get("/api/fuerza/sesion?dia=2026-12-14&actividad=g-lun").status_code == 404


# -- R2 (portante): «Guardar» ----------------------------------------------------------------------------------------

def test_guardar_lo_deja_en_la_sesion_con_origen_tu(mundo):  # R2 · G-89 · C-591 · C-592
    r = mundo.post({"dia": "2026-12-14", "ejercicios": APUNTADO + [
        {"nombre": "Press banca", "series": [{"reps": 10, "kg": 40}, {"reps": 8, "kg": 45}, {"reps": 6, "kg": "50"}]}]})
    assert r.status_code == 200, r.text
    assert ("2026-12-14", "g-hoy", "andres", None) in mundo.registros()
    d = r.json()
    assert d["actividad"] == "g-hoy" and d["quien"] == "apuntado por ti"
    textos = [e["texto"] for e in d["ejercicios"]]
    assert textos == ["Sentadilla 4 × 8 · 60 kg", "Peso muerto 3 × 6 · 80 kg",
                      "Remo con barra · no lo hizo — molestia en el hombro",
                      "Press banca 10 / 8 / 6 · 40 / 45 / 50 kg"]
    remo = d["ejercicios"][2]
    assert remo["no_hecho"] is True and remo["nota"] == "molestia en el hombro"
    assert remo["comparado"] == {"tipo": "no_hecho", "texto": "no lo hice"}
    banca = d["ejercicios"][3]
    assert (banca["series_texto"], banca["kg_texto"]) == ("10 / 8 / 6", "40 / 45 / 50 kg")
    assert mundo.get("/api/fuerza/sesion?dia=2026-12-14").json()["ejercicios"] == d["ejercicios"]


def test_kg_con_coma_y_record(mundo):  # R2 · R3 · R9
    r = mundo.post({"dia": "2026-12-14", "actividad": "g-hoy", "ejercicios": [
        {"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": "62,5"}]})
    assert r.status_code == 200, r.text
    (sent,) = r.json()["ejercicios"]
    assert sent["kg_texto"] == "62,5 kg" and sent["comparado"] == {"tipo": "record", "texto": "récord"}
    assert sent["ultima"] == "4 × 8 · 60"


def test_fuera_de_rango_no_guarda_nada_y_dice_por_que(mundo):  # R2 · C-592
    antes = mundo.volcado()
    r = mundo.post({"dia": "2026-12-14", "ejercicios": [
        {"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 60},
        {"nombre": "Peso muerto", "series": 3, "reps": 6, "kg": 900}]})
    assert r.status_code == 400
    assert r.json()["indice"] == 1 and "kg" in r.json()["error"] and "Peso muerto" in r.json()["error"]
    assert mundo.volcado() == antes


def test_un_rechazo_en_una_base_vacia_no_crea_las_tablas(vacio):  # R2 · R12
    r = vacio.post({"dia": "2026-12-14", "ejercicios": [{"nombre": "Sentadilla", "series": 4, "reps": 0, "kg": 60}]})
    assert r.status_code == 400 and r.json()["indice"] == 0
    assert not TABLAS_FUERZA & vacio.tablas()


def test_volver_a_apuntar_sustituye_y_vacio_quita(mundo):  # R2 · C-591
    mundo.post({"dia": "2026-12-14", "ejercicios": APUNTADO})
    r = mundo.post({"dia": "2026-12-14", "ejercicios": [{"nombre": "Sentadilla", "series": 5, "reps": 5, "kg": 70}]})
    assert [e["texto"] for e in r.json()["ejercicios"]] == ["Sentadilla 5 × 5 · 70 kg"]
    assert [x for x in mundo.registros() if x[0] == "2026-12-14"] == [("2026-12-14", "g-hoy", "andres", None)]
    quitado = mundo.post({"dia": "2026-12-14", "ejercicios": []})
    assert quitado.status_code == 200 and quitado.json()["registro"] is None
    assert not [x for x in mundo.registros() if x[0] == "2026-12-14"]


def test_guardar_un_dia_futuro_es_400(mundo):  # R12
    antes = mundo.volcado()
    assert mundo.post({"dia": "2026-12-20", "ejercicios": APUNTADO}).status_code == 400
    assert mundo.volcado() == antes


# -- R4: which session of Garmin ----------------------------------------------------------------------------------------

def test_dos_sesiones_sin_elegir_pregunta_y_luego_guarda_en_la_elegida(mundo):  # R4 · C-595
    antes = mundo.volcado()
    r = mundo.post({"dia": "2026-12-10", "ejercicios": APUNTADO})
    assert r.status_code == 409
    assert r.json()["error"] == "¿Cuál de las dos?"
    assert [(s["actividad_id"], s["nombre"], s["hora"], s["minutos"]) for s in r.json()["elegir"]] == [
        ("g-a", "Fuerza mañana", "08:10", 30), ("g-b", "Fuerza tarde", "19:30", 45)]
    assert mundo.volcado() == antes
    ok = mundo.post({"dia": "2026-12-10", "actividad": "g-b", "ejercicios": APUNTADO})
    assert ok.status_code == 200 and ok.json()["actividad"] == "g-b"
    assert ("2026-12-10", "g-b", "andres", None) in mundo.registros()
    assert mundo.get("/api/fuerza/sesion?dia=2026-12-10&actividad=g-a").json()["registro"] is None


def test_sin_garmin_se_guarda_en_el_dia_y_se_liga_sola_al_llegar(mundo):  # R4 · C-595
    r = mundo.post({"dia": "2026-12-12", "ejercicios": APUNTADO})
    assert r.status_code == 200
    assert r.json()["sin_garmin"] is True
    assert r.json()["aviso_garmin"] == "Sin actividad de Garmin todavía: se ligará sola cuando llegue"
    assert ("2026-12-12", None, "andres", None) in mundo.registros()
    mundo.store.save_activities([_gym("g-sab", "2026-12-12", "Fuerza 55 min", 55, "11:00")])
    d = mundo.get("/api/fuerza/sesion?dia=2026-12-12").json()
    assert d["actividad"] == "g-sab" and d["sin_garmin"] is False
    assert [e["nombre"] for e in d["ejercicios"]] == ["Sentadilla", "Peso muerto", "Remo con barra"]


# -- R3: repeat the last --------------------------------------------------------------------------------------------

def test_repetir_la_ultima_lee_sin_escribir(mundo):  # R3 · C-593
    antes = mundo.volcado()
    u = mundo.get("/api/fuerza/ultima?antes=2026-12-14").json()
    assert u["dia"] == "2026-12-07" and u["dia_texto"] == "lunes 7"
    assert [(e["nombre"], e["series"], e["peso_corporal"], e["no_hecho"]) for e in u["ejercicios"]] == [
        ("Sentadilla", [{"reps": 8, "kg": 60}] * 4, False, False),
        ("Peso muerto", [{"reps": 6, "kg": 80}] * 3, False, False)]
    assert [e["ultima"] for e in u["ejercicios"]] == ["4 × 8 · 60", "3 × 6 · 80"]
    assert mundo.get("/api/fuerza/ultima?antes=2026-12-01").json() is None
    assert mundo.volcado() == antes


# -- R8: the names -------------------------------------------------------------------------------------------------

def test_nombres_usados_y_unificados_al_guardar(mundo):  # R8 · G-90 · C-598
    nombres = mundo.get("/api/fuerza/nombres?antes=2026-12-14").json()["nombres"]
    assert {n["nombre"]: n["ultima"] for n in nombres} == {"Dominadas": "6 / 6 / 5 · peso corporal",
                                                          "Peso muerto": "3 × 6 · 80", "Sentadilla": "4 × 8 · 60"}
    r = mundo.post({"dia": "2026-12-14", "ejercicios": [{"nombre": "sentádilla ", "series": 4, "reps": 8,
                                                         "kg": 62.5}]})
    assert r.json()["ejercicios"][0]["nombre"] == "Sentadilla"
    assert len(mundo.get("/api/fuerza/ejercicio?nombre=sentadilla").json()["puntos"]) == 4


# -- R6 / R7: the progression ------------------------------------------------------------------------------------------

def test_progresion_de_un_ejercicio(mundo):  # R6 · C-597 · C-628
    p = mundo.get("/api/fuerza/ejercicio?nombre=Sentadilla").json()
    assert [(x["dia"], x["valor"]) for x in p["puntos"]] == [("2026-12-01", 55), ("2026-12-04", 57.5),
                                                              ("2026-12-07", 60)]
    assert p["cambio"]["texto"] == "+5 kg en 6 días" and p["record"]["texto"] == "60 kg"


def test_progresion_a_peso_corporal_y_nunca_hecho(mundo):  # R7 · R12 · C-629
    p = mundo.get("/api/fuerza/ejercicio?nombre=Dominadas").json()
    assert p["unidad"] == "reps" and p["grafica"] is False
    assert p["aviso"] == "A peso corporal se sigue por repeticiones: tu mejor serie"
    r = mundo.get("/api/fuerza/ejercicio?nombre=Curl de bíceps")
    assert r.status_code == 404 and "Curl de bíceps" in r.json()["error"]


# -- R5: the days of the plan ------------------------------------------------------------------------------------------

def test_dias_lo_hecho_en_lineas_cortas_y_el_gimnasio_del_plan(mundo):  # R5 · C-596
    mundo.post({"dia": "2026-12-10", "actividad": "g-a", "ejercicios": APUNTADO})
    d = mundo.get("/api/fuerza/dias?desde=2026-12-07&hasta=2026-12-13").json()["dias"]
    assert d["2026-12-07"]["lineas"] == [{"texto": "Sentadilla 4 × 8 · 60 kg", "no_hecho": False},
                                         {"texto": "Peso muerto 3 × 6 · 80 kg", "no_hecho": False}]
    assert d["2026-12-07"]["actividad"] == "g-lun" and d["2026-12-07"]["gimnasio"] is False
    assert d["2026-12-10"]["gimnasio"] is True and d["2026-12-10"]["actividad"] == "g-a"
    assert d["2026-12-10"]["lineas"][2] == {"texto": "Remo con barra · no lo hizo — molestia en el hombro",
                                            "no_hecho": True}
    assert d["2026-12-11"]["gimnasio"] is False and d["2026-12-11"]["lineas"] == []


def test_dias_con_un_periodo_largo_o_mal_escrito_es_400(mundo):  # R12
    assert mundo.get("/api/fuerza/dias?desde=2026-01-01&hasta=2026-12-14").status_code == 400
    assert mundo.get("/api/fuerza/dias?desde=mal&hasta=2026-12-14").status_code == 400


# -- R10: the month and the week of the computer ---------------------------------------------------------------------

def test_resumen_del_escritorio(mundo):  # R10 · C-630
    r = mundo.get("/api/fuerza/resumen").json()
    filas = {f["nombre"]: f for f in r["mes"]}
    assert filas["Sentadilla"]["texto"] == "55 → 60 kg" and filas["Sentadilla"]["etiqueta"]["texto"] == "+9 %"
    assert r["semana"]["previstas"] == 1 and r["semana"]["sesiones"] == 0
    mundo.post({"dia": "2026-12-14", "ejercicios": APUNTADO})
    assert mundo.get("/api/fuerza/resumen").json()["semana"]["sesiones"] == 1
