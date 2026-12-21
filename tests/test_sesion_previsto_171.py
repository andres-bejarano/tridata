"""Unit 171, part A (R1-R5, R11 of `llevar-plan`: R-521, R-522, R-526, G-97, G-98): each session of the plan with its
type and its planned training.

- The type (G-98): «Añadir sesión» / «Editar» save `plan_sesion.deporte` from the five of the selector (descanso,
  gimnasio, bici, natación, carrera); «según el título» leaves it as before; a saved `descanso` is a rest day in the
  three readers of the sport (`estado_sesiones`, `hoy`, the short name).
- The planned training of a session is DERIVED when the day is read (`plan.previsto_sesion.ObjetivosConPlan`), never
  saved: today and the days to come, the plan in course, not the rest days nor, today, the ones already done; minutes
  of its blocks, else its title, else the median of 90 days, else 60; kcal with the median kcal/min of its sport in 90
  days (rides of commute left out), else 11/8/9/6 «estimado sin historial». A planned training by hand of the same
  sport that day counts and the session adds no other (counted once).

Unit level for the rules, integration over a temporary SQLite (`Planes` + `ObjetivosConPlan` + `DataStore`) and the
web with Starlette's TestClient. Every value is invented: today Wednesday 2026-12-16; plan «Valencia» in course with
weeks from 14-12 to 27-12; in 90 days, rides of 60 min with 480 kcal (8 kcal/min) and commutes of 12 min with 60 kcal
(5 kcal/min, more of them: if they counted, the median would be 5), strength sessions of 50 min with 300 kcal
(6 kcal/min) and no swimming. Settings: basal 1,600 kcal, 0.04 kcal/step, 10,000 steps.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient

from tridata.hoy import _deporte_sesion
from tridata.models import Activity
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, Cierres, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.nutricion.cierre import gasto_estimado_del_dia
from tridata.nutricion.objetivo_dia import PREVISTOS_MAX
from tridata.plan import Planes, estado_sesiones
from tridata.plan import previsto_sesion as ps
from tridata.plan.nombre_corto import nombre_corto
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 12, 16)  # a Wednesday
AYER = HOY - timedelta(days=1)
MANANA = HOY + timedelta(days=1)
PASADO = HOY + timedelta(days=2)
DOMINGO = date(2026, 12, 20)
AHORA = datetime(2026, 12, 16, 9, 0)


def _actividad(ident: str, hace: int, tipo: str, minutos: int, kcal: float, nombre: str = "") -> Activity:
    return Activity(activity_id=ident, activity_date=HOY - timedelta(days=hace), activity_type=tipo,
                    name=nombre or ident, duration_seconds=minutos * 60, calories=kcal)


HISTORIAL = [
    *[_actividad(f"bici-{i}", 3 + 7 * i, "cycling", 60, 480, "Salida en carretera") for i in range(3)],
    *[_actividad(f"ida-{i}", 2 + 7 * i, "cycling", 12, 60, "Ida al trabajo") for i in range(5)],
    *[_actividad(f"fuerza-{i}", 4 + 7 * i, "strength_training", 50, 300, "Pesas") for i in range(3)],
    _actividad("bici-vieja", 120, "cycling", 60, 900, "Bici de hace mucho"),  # out of the 90 days
]


class Mundo:
    """Planes, Garmin and the objectives over one temporary SQLite; plan «Valencia» in course."""

    def __init__(self, tmp_path, *, historial: bool = True, con_plan: bool = True) -> None:
        self.db = tmp_path / "data.sqlite3"
        self.store = DataStore(self.db)
        if historial:
            self.store.save_activities(HISTORIAL)
        self.planes = Planes(self.db)
        self.plan_id = None
        if con_plan:
            self.plan_id = self.planes.nuevo("Valencia", {"nombre": "Maratón de Valencia", "fecha": "2026-12-27",
                                                          "objetivo": "acabar"}, AHORA)
            for n, desde, hasta in ((1, "2026-12-14", "2026-12-20"), (2, "2026-12-21", "2026-12-27")):
                self.planes.anadir_semana(self.plan_id, {"n": n, "desde": desde, "hasta": hasta})
        self.objetivos = ps.ObjetivosConPlan(self.db, self.planes, self.store, lambda: HOY)
        self.ajustes = Ajustes(self.db)
        self.ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000},
                             desde=DESDE_SIEMPRE)
        self.pesos = RegistroPeso(self.db)

    def sesion(self, dia: date, titulo: str, bloques: list[str] | None = None, tipo: str | None = None,
               *, pasada: bool = False) -> int:
        if pasada:  # a day that is over: as an imported plan or a card leaves it
            return self.planes.sesion_de_tarjeta(self.plan_id, dia.isoformat(), titulo, bloques or [])
        return self.planes.anadir_sesion(self.plan_id, dia.isoformat(), titulo, bloques or [], HOY, deporte=tipo)

    def previstos(self, dia: date) -> list[dict]:
        return (self.objetivos.del_dia(dia) or {}).get("previstos") or []

    def de_plan(self, dia: date) -> list[dict]:
        return [p for p in self.previstos(dia) if p.get("origen") == "plan"]

    def gasto(self, dia: date, objetivos=None) -> dict:
        return gasto_estimado_del_dia(dia, self.ajustes, self.pesos, objetivos or self.objetivos, self.store)


@pytest.fixture
def mundo(tmp_path) -> Mundo:
    return Mundo(tmp_path)


# -- the type (R1, G-98, C-668, C-669) -------------------------------------------------------------------------------

@pytest.mark.parametrize(("texto", "guardado"), [
    ("descanso", "descanso"), ("gimnasio", "fuerza"), ("Gimnasio", "fuerza"), ("bici", "bici"), ("BICI", "bici"),
    ("natación", "natacion"), ("natacion", "natacion"), ("Natación ", "natacion"), ("carrera", "carrera"),
    ("fuerza", "fuerza"),  # what is saved is also understood (the cards of part B pass it)
])
def test_los_cinco_tipos_y_como_se_guardan(texto, guardado):  # R1
    assert ps.tipo_valido(texto) == guardado


@pytest.mark.parametrize("vacio", [None, "", "  "])
def test_segun_el_titulo_no_guarda_tipo(vacio):  # R1
    assert ps.tipo_valido(vacio) is None


@pytest.mark.parametrize("malo", ["yoga", "otro", "remo", 3])
def test_un_tipo_que_no_es_de_los_cinco_no_vale(malo):  # R1
    with pytest.raises(ValueError, match="descanso, gimnasio, bici, natación o carrera"):
        ps.tipo_valido(malo)


@pytest.mark.parametrize(("objeto", "deporte"), [
    ("gimnasio", "fuerza"), ("Gym", "fuerza"), ("fuerza", "fuerza"), ("bici", "bici"), ("Ciclismo", "bici"),
    ("natación", "natacion"), ("nadar", "natacion"), ("carrera", "carrera"), ("Correr", "carrera"), ("pilates", None),
])
def test_deporte_de_un_texto(objeto, deporte):  # R7 (shared with part B)
    assert ps.deporte_de_texto(objeto) == deporte


def test_anadir_con_tipo_gimnasio_guarda_fuerza_y_sale_gym(mundo):  # R1 · C-668
    ident = mundo.sesion(MANANA, "Fuerza tren inferior", tipo="gimnasio")
    sesion = mundo.planes.sesion(ident)
    assert sesion["deporte"] == "fuerza"
    assert _deporte_sesion(sesion) == "gimnasio" and nombre_corto(sesion) == "Gym"
    # even a title that says nothing about the gym
    otra = mundo.planes.sesion(mundo.sesion(PASADO, "Tren inferior", tipo="gimnasio"))
    assert nombre_corto(otra) == "Gym" and estado_sesiones.deporte_de_sesion(otra) == "fuerza"


def test_segun_el_titulo_se_comporta_como_antes(mundo):  # R1
    ident = mundo.sesion(MANANA, "Rodaje 40′")
    assert mundo.planes.sesion(ident)["deporte"] is None
    assert estado_sesiones.deporte_de_sesion(mundo.planes.sesion(ident)) == "carrera"


def test_cambiar_a_descanso_es_dia_de_descanso_sin_previsto(mundo):  # R1, R3 · C-669
    ident = mundo.sesion(DOMINGO, "Rodaje 40′")
    assert len(mundo.de_plan(DOMINGO)) == 1
    mundo.planes.cambiar_sesion(ident, "Rodaje 40′", [], HOY, deporte="descanso")
    sesion = mundo.planes.sesion(ident)
    assert sesion["deporte"] == "descanso"
    assert _deporte_sesion(sesion) is None and nombre_corto(sesion) == "Rest"
    (dia,) = estado_sesiones.dias(mundo.planes, mundo.plan_id, mundo.store, DOMINGO, DOMINGO, HOY).values()
    assert dia["sesiones"][0]["estado"] == estado_sesiones.DESCANSO
    assert mundo.de_plan(DOMINGO) == []


def test_cambiar_sin_tipo_lo_conserva_y_un_tipo_malo_no_cambia_nada(mundo):  # R1
    ident = mundo.sesion(MANANA, "Bici 1 h", tipo="bici")
    mundo.planes.cambiar_sesion(ident, "Bici 1 h 30", [], HOY)
    assert mundo.planes.sesion(ident)["deporte"] == "bici"
    with pytest.raises(ValueError):
        mundo.planes.cambiar_sesion(ident, "Bici 2 h", [], HOY, deporte="yoga")
    assert mundo.planes.sesion(ident)["titulo"] == "Bici 1 h 30" and mundo.planes.sesion(ident)["deporte"] == "bici"
    with pytest.raises(ValueError):
        mundo.planes.anadir_sesion(mundo.plan_id, PASADO.isoformat(), "Algo", [], HOY, deporte="yoga")
    assert [s for s in mundo.planes.sesiones_entre(mundo.plan_id, PASADO, PASADO)] == []
    mundo.planes.cambiar_sesion(ident, "Bici 1 h 30", [], HOY, deporte=None)  # back to «según el título»
    assert mundo.planes.sesion(ident)["deporte"] is None


def test_descanso_por_titulo_tampoco_tiene_previsto(mundo):  # R3
    mundo.sesion(MANANA, "Descanso")
    assert mundo.de_plan(MANANA) == []


# -- minutes and kcal (R4) ------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("titulo", "bloques", "tipo", "minutos"), [
    ("Series", ["15' a 5:45", "3x1000 a 4:00 (2' rec)"], None, 33),  # as the watch reads them: 1,980 s
    ("Rodaje", ["45' a 5:30"], None, 45),
    ("Bici 1 h", [], "bici", 60),  # the title
    ("Bici 1 h 30", [], "bici", 90),
    ("Bici 1 h", ["cosas que no se leen"], "bici", 60),  # unreadable blocks: the title (R11)
    ("Fuerza tren inferior", [], "gimnasio", 50),  # the median of its sport in 90 days
    ("Fuerza", ["cosas que no se leen"], "gimnasio", 50),  # unreadable and no title: the median (R11)
    ("Natación técnica", [], "natacion", 60),  # nothing at all: 60
    # ronda 4: blocks with a zone or watts and no series (the watch does not translate them): the time they start with
    ("Rodillo", ["1h30 en Z2"], "bici", 90),
    ("Rodillo", ["90' en Z2"], "bici", 90),
    ("Rodillo", ["2h a 200 W"], "bici", 120),
    ("Rodillo", ["1h 30' en Z2"], "bici", 90),
    ("Rodillo", ["45' suave", "1h en Z2"], "bici", 105),
    ("Rodaje largo", ["1h en Z2"], None, 60),
    ("Rodaje largo", ["1h10 en Z2"], None, 70),  # not the median of the runs (60)
    ("Bici 1 h 30", ["30' en Z2", "cosas que no se leen"], "bici", 90),  # one unreadable block: the title, as before
])
def test_minutos_de_una_sesion(mundo, titulo, bloques, tipo, minutos):  # R4
    sesion = {"id": 1, "titulo": titulo, "bloques": bloques, "deporte": ps.tipo_valido(tipo)}
    assert ps.minutos_de_sesion(sesion, mundo.store, HOY) == minutos


def test_kcal_por_minuto_con_la_mediana_y_sin_desplazamientos(mundo):  # R4
    assert ps.kcal_por_minuto(mundo.store, "bici", HOY) == (8.0, False)
    assert ps.kcal_por_minuto(mundo.store, "fuerza", HOY) == (6.0, False)
    assert ps.minutos_tipicos(mundo.store, "bici", HOY) == 60


@pytest.mark.parametrize(("deporte", "por_minuto"), [("carrera", 11), ("bici", 8), ("natacion", 9), ("fuerza", 6)])
def test_sin_historial_kcal_por_defecto(deporte, por_minuto):  # R4
    assert ps.kcal_por_minuto(None, deporte, HOY) == (por_minuto, True)
    assert ps.minutos_tipicos(None, deporte, HOY) is None


def test_previsto_de_una_sesion(mundo):  # R4
    bici = ps.previsto_de({"id": 7, "titulo": "Bici 1 h", "bloques": [], "deporte": "bici"}, mundo.store, HOY)
    assert bici == {"sesion_id": 7, "deporte": "bici", "nombre": "Bici 1 h", "minutos": 60, "kcal": 480.0,
                    "origen": "plan"}
    nado = ps.previsto_de({"id": 8, "titulo": "Natación 45′", "bloques": [], "deporte": "natacion"}, mundo.store, HOY)
    assert nado["minutos"] == 45 and nado["kcal"] == 405.0 and nado["estimado"] == "sin historial"


# -- the planned training of a session, read with the day (R2, R3, R5, R11) -------------------------------------------

def test_anadir_cambiar_mover_y_borrar_la_sesion_mueve_su_previsto(mundo):  # R2 · C-670, C-671 (load-bearing)
    antes = mundo.gasto(MANANA)["kcal"]
    ident = mundo.sesion(MANANA, "Bici 1 h", tipo="bici")
    (previsto,) = mundo.previstos(MANANA)
    assert previsto["nombre"] == "Bici 1 h" and previsto["minutos"] == 60 and previsto["kcal"] == 480.0
    assert previsto["origen"] == "plan" and previsto["sesion_id"] == ident
    gasto = mundo.gasto(MANANA)
    # bug 181 (R1): the planned training adds its kcal minus the basal of its minutes (1600 / 1440 per minute)
    assert gasto["kcal"] == pytest.approx(antes + 480 - 66.7) and gasto["desglose"]["previsto_kcal"] == 413.3

    mundo.planes.cambiar_sesion(ident, "Bici 1 h 30", [], HOY)
    (previsto,) = mundo.previstos(MANANA)
    assert previsto["minutos"] == 90 and previsto["kcal"] == 720.0
    assert mundo.gasto(MANANA)["kcal"] == pytest.approx(antes + 720 - 100)  # bug 181: − basal of 90 min

    viernes = HOY + timedelta(days=2)
    mundo.planes.mover_sesion(ident, viernes.isoformat(), HOY)
    assert mundo.previstos(MANANA) == [] and mundo.gasto(MANANA)["kcal"] == pytest.approx(antes)
    assert [p["sesion_id"] for p in mundo.previstos(viernes)] == [ident]

    mundo.planes.borrar_sesion(ident, HOY)
    assert mundo.previstos(viernes) == []
    assert mundo.objetivos.del_dia(viernes) is None  # nothing was ever saved for that day


def test_un_plan_importado_trae_sus_previstos(tmp_path):  # R2
    m = Mundo(tmp_path, con_plan=False)
    m.planes.crear({"nombre": "Importado", "apartados": [{"titulo": "Sesiones", "parte": "sesiones"}],
                    "carreras": [{"apartado": 0, "nombre": "10K", "fecha": "2027-01-10", "objetivo": "", "estado": "",
                                  "principal": True}],
                    "sesiones": [{"apartado": 0, "fecha": MANANA.isoformat(), "titulo": "Bici 1 h", "bloques": [],
                                  "clave": False}]}, AHORA)
    assert [(p["nombre"], p["kcal"]) for p in m.previstos(MANANA)] == [("Bici 1 h", 480.0)]


def test_un_dia_pasado_no_cambia(mundo):  # R3 · C-672
    sin_objetivos = ObjetivosDia(mundo.db)
    antes = mundo.gasto(AYER, sin_objetivos)
    mundo.sesion(AYER, "Bici 1 h", pasada=True)
    assert mundo.objetivos.del_dia(AYER) is None
    assert mundo.gasto(AYER) == antes


def test_hoy_lo_hecho_cuenta_y_el_previsto_deja_de_contar(mundo):  # R3
    mundo.sesion(HOY, "Bici 1 h", tipo="bici")
    mundo.store.save_activities([_actividad("hoy-ida", 0, "cycling", 12, 60, "Ida al trabajo")])
    assert [p["nombre"] for p in mundo.previstos(HOY)] == ["Bici 1 h"]  # a commute does not make it done
    mundo.store.save_activities([_actividad("hoy-bici", 0, "cycling", 65, 520, "Bici de hoy")])
    assert mundo.previstos(HOY) == []


def test_gimnasio_mananana_cuenta_una_vez(mundo):  # R5 · C-679
    antes = mundo.gasto(MANANA)["kcal"]
    mundo.sesion(MANANA, "Gimnasio 45′", tipo="gimnasio")
    (previsto,) = mundo.previstos(MANANA)
    assert previsto["minutos"] == 45 and previsto["kcal"] == 270.0
    assert mundo.gasto(MANANA)["kcal"] == pytest.approx(antes + 270 - 50)  # bug 181: − basal of 45 min


def test_un_previsto_a_mano_del_mismo_deporte_gana(mundo):  # R5 · G-97
    a_mano = {"actividad_id": "bici-0", "nombre": "Bici de entreno", "tipo": "cycling", "minutos": 60, "kcal": 480}
    ObjetivosDia(mundo.db).cambiar(MANANA, previstos=[a_mano])  # saved before this unit
    mundo.sesion(MANANA, "Bici 1 h 30", tipo="bici")
    mundo.sesion(MANANA, "Fuerza", tipo="gimnasio")
    previstos = mundo.previstos(MANANA)
    assert [p.get("actividad_id") or p["nombre"] for p in previstos] == ["bici-0", "Fuerza"]  # a mano first
    # bug 181: each minus the basal of its minutes (60 min: 66.7; 50 min: 55.6)
    assert mundo.gasto(MANANA)["desglose"]["previsto_kcal"] == pytest.approx(480 - 66.7 + 300 - 55.6)


def test_escribir_no_guarda_los_del_plan(mundo):  # R5, G-97
    a_mano = {"actividad_id": "fuerza-0", "nombre": "Fuerza", "tipo": "strength_training", "minutos": 50, "kcal": 300}
    mundo.objetivos.cambiar(MANANA, previstos=[a_mano])
    mundo.sesion(MANANA, "Bici 1 h", tipo="bici")
    lista = mundo.previstos(MANANA)
    assert [p.get("origen") for p in lista] == [None, "plan"]
    mundo.objetivos.cambiar(MANANA, previstos=lista)  # what the screen sends back, as it reads it
    mundo.objetivos.cambiar_varios([MANANA, PASADO], porcentaje=-5)
    with sqlite3.connect(mundo.db) as conn:
        filas = {d: json.loads(p) if p else None for d, p in conn.execute("SELECT dia, previsto FROM objetivo_dia")}
    assert filas[MANANA.isoformat()] == [a_mano]
    assert filas[PASADO.isoformat()] is None
    assert mundo.objetivos.del_dia(MANANA)["porcentaje"] == -5
    with pytest.raises(ValueError, match="Fitness › Plan"):
        mundo.objetivos.cambiar(MANANA, previsto=lista[1])


def test_dos_sesiones_del_mismo_deporte_son_dos_previstos(mundo):  # R11
    mundo.sesion(MANANA, "Bici 1 h", tipo="bici")
    mundo.sesion(MANANA, "Bici 1 h 30", tipo="bici")
    assert [p["minutos"] for p in mundo.previstos(MANANA)] == [60, 90]


def test_mas_de_previstos_max_no_rompe_la_lectura(mundo):  # R11
    for i in range(PREVISTOS_MAX + 2):
        mundo.sesion(MANANA, f"Rodaje {30 + i}′")
    assert len(mundo.previstos(MANANA)) == PREVISTOS_MAX + 2
    assert mundo.gasto(MANANA)["desglose"]["previsto_kcal"] > 0


def test_sin_plan_sin_store_o_sin_tablas_todo_como_antes(tmp_path):  # R11
    sin_plan = Mundo(tmp_path / "a", con_plan=False)
    assert sin_plan.objetivos.del_dia(MANANA) is None
    m = Mundo(tmp_path / "b")
    m.sesion(MANANA, "Bici 1 h", tipo="bici")
    sin_store = ps.ObjetivosConPlan(m.db, m.planes, None, lambda: HOY)
    (previsto,) = sin_store.del_dia(MANANA)["previstos"]
    assert previsto["kcal"] == 480.0 and previsto["estimado"] == "sin historial"  # 8 kcal/min by default
    sin_planes = ps.ObjetivosConPlan(m.db, None, m.store, lambda: HOY)
    assert sin_planes.del_dia(MANANA) is None
    # a base without the tables of the plan: nothing read, nothing created
    db = tmp_path / "c" / "data.sqlite3"
    objetivos = ps.ObjetivosConPlan.en(db, None, lambda: HOY)
    assert objetivos.del_dia(MANANA) is None
    with sqlite3.connect(db) as conn:
        tablas = {t for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert not any(t.startswith("plan") for t in tablas)
    # with them, the same as with its `Planes`
    assert [p["nombre"] for p in ps.ObjetivosConPlan.en(m.db, m.store, lambda: HOY).del_dia(MANANA)["previstos"]] \
        == ["Bici 1 h"]


# -- the web (R1, R2, R5) -----------------------------------------------------------------------------------------------

class Web:
    def __init__(self, tmp_path) -> None:
        self.m = Mundo(tmp_path)
        db = self.m.db
        self.registro, self.objetivos = RegistroComidas(db), ObjetivosDia(db)
        cierres = Cierres(db, ajustes=self.m.ajustes, pesos=self.m.pesos, objetivos=self.objetivos, store=self.m.store,
                          registro=self.registro)
        self.cliente = TestClient(crear_app(self.registro, MagicMock(), self.m.ajustes, hoy=lambda: HOY,
                                            pesos=self.m.pesos, objetivos=self.objetivos, store=self.m.store,
                                            cierres=cierres))

    def post(self, ruta: str, **cuerpo):
        return self.cliente.post(ruta, json=cuerpo)

    def dia(self, dia: date) -> dict:
        r = self.cliente.get(f"/api/dia?fecha={dia.isoformat()}")
        assert r.status_code == 200, r.text
        return r.json()

    def previstos(self, dia: date) -> list[dict]:
        return self.dia(dia)["gasto"]["desglose"]["previstos"]

    def sesiones(self, dia: date) -> list[dict]:
        r = self.cliente.get(f"/api/plan/semana/1?id={self.m.plan_id}")
        assert r.status_code == 200, r.text
        return next(d for d in r.json()["dias"] if d["fecha"] == dia.isoformat())["sesiones"]


@pytest.fixture
def web(tmp_path) -> Web:
    return Web(tmp_path)


def test_web_anadir_y_editar_con_tipo(web):  # R1
    r = web.post("/api/plan/sesion/anadir", id=web.m.plan_id, fecha=MANANA.isoformat(), titulo="Fuerza tren inferior",
                 bloques="", tipo="gimnasio")
    assert r.status_code == 200, r.text
    (sesion,) = web.sesiones(MANANA)
    assert sesion["tipo"] == "gimnasio"
    (ident,) = [s["id"] for s in web.m.planes.sesiones_entre(web.m.plan_id, MANANA, MANANA)]
    r = web.post("/api/plan/sesion/anadir", id=web.m.plan_id, fecha=DOMINGO.isoformat(), titulo="Rodaje 40′",
                 bloques="")
    assert r.status_code == 200, r.text
    assert "tipo" not in web.sesiones(DOMINGO)[0]  # «según el título»: as before
    (domingo,) = [s["id"] for s in web.m.planes.sesiones_entre(web.m.plan_id, DOMINGO, DOMINGO)]
    r = web.post("/api/plan/sesion/cambiar", sesion=domingo, titulo="Rodaje 40′", bloques=[], tipo="descanso")
    assert r.status_code == 200, r.text
    (sesion,) = web.sesiones(DOMINGO)
    assert sesion["tipo"] == "descanso" and sesion["estado"] == "descanso"
    assert web.previstos(DOMINGO) == []
    # a change without `tipo` keeps it
    r = web.post("/api/plan/sesion/cambiar", sesion=ident, titulo="Fuerza tren inferior", bloques=["45'"])
    assert r.status_code == 200, r.text
    assert web.m.planes.sesion(ident)["deporte"] == "fuerza"


def test_web_un_tipo_malo_responde_400_y_no_guarda(web):  # R1
    r = web.post("/api/plan/sesion/anadir", id=web.m.plan_id, fecha=MANANA.isoformat(), titulo="Yoga", bloques="",
                 tipo="yoga")
    assert r.status_code == 400 and "no se ha guardado nada" in r.json()["error"]
    assert "descanso, gimnasio, bici, natación o carrera" in r.json()["error"]
    assert web.sesiones(MANANA) == []


def test_web_el_dia_trae_el_previsto_de_la_sesion(web):  # R2
    antes = web.dia(MANANA)["gasto"]["kcal"]
    web.post("/api/plan/sesion/anadir", id=web.m.plan_id, fecha=MANANA.isoformat(), titulo="Bici 1 h", bloques="",
             tipo="bici")
    (previsto,) = web.previstos(MANANA)
    # bug 181 (R1): the breakdown says the gross kcal and what it adds (480 − 66.7 of the basal of 60 min)
    assert (previsto["nombre"], previsto["minutos"], previsto["kcal_garmin"], previsto["kcal"], previsto["origen"]) == \
        ("Bici 1 h", 60, 480.0, 413.3, "plan")
    assert web.dia(MANANA)["gasto"]["kcal"] == pytest.approx(antes + 413.3)


def test_web_el_previsto_del_plan_no_se_cambia_ni_se_quita_en_nutricion(web):  # R5
    hecho = web.post("/api/dia/objetivo", fecha=MANANA.isoformat(),
                     previsto_anadir={"actividad_id": "fuerza-0", "minutos": 50})
    assert hecho.status_code == 200, hecho.text
    web.post("/api/plan/sesion/anadir", id=web.m.plan_id, fecha=MANANA.isoformat(), titulo="Bici 1 h", bloques="",
             tipo="bici")
    antes = web.previstos(MANANA)
    assert [p.get("origen") for p in antes] == [None, "plan"]
    for cuerpo in ({"previsto_quitar": 1}, {"previsto_cambiar": {"posicion": 1, "minutos": 30}}):
        r = web.post("/api/dia/objetivo", fecha=MANANA.isoformat(), **cuerpo)
        assert r.status_code == 400, r.text
        assert "Fitness › Plan" in r.json()["error"]
    assert web.previstos(MANANA) == antes
    # the one by hand still changes and goes, as always
    r = web.post("/api/dia/objetivo", fecha=MANANA.isoformat(), previsto_cambiar={"posicion": 0, "minutos": 25})
    assert r.status_code == 200, r.text
    assert [p["minutos"] for p in web.previstos(MANANA)] == [25, 60]
    r = web.post("/api/dia/objetivo", fecha=MANANA.isoformat(), previsto_quitar=0)
    assert r.status_code == 200, r.text
    assert [p["nombre"] for p in web.previstos(MANANA)] == ["Bici 1 h"]


def test_web_anadir_a_mano_un_deporte_con_sesion_no_guarda(web):  # R5
    web.post("/api/plan/sesion/anadir", id=web.m.plan_id, fecha=MANANA.isoformat(), titulo="Bici 1 h", bloques="",
             tipo="bici")
    antes = web.previstos(MANANA)
    r = web.post("/api/dia/objetivo", fecha=MANANA.isoformat(), previsto_anadir={"actividad_id": "bici-0", "minutos": 60})
    assert r.status_code == 400, r.text
    assert ("ya tiene «Bici 1 h» en el plan, que cuenta su entreno previsto: cámbiala en Fitness › Plan"
            in r.json()["error"])
    assert web.previstos(MANANA) == antes
    r = web.post("/api/dia/objetivo", fecha=MANANA.isoformat(), previsto={"actividad_id": "bici-0", "minutos": 60})
    assert r.status_code == 400, r.text
    # another sport that day: added as always
    r = web.post("/api/dia/objetivo", fecha=MANANA.isoformat(), previsto_anadir={"actividad_id": "fuerza-0",
                                                                                 "minutos": 50})
    assert r.status_code == 200, r.text
    assert [p["nombre"] for p in web.previstos(MANANA)] == ["Pesas", "Bici 1 h"]
