"""Unit 171, part B (R6-R10 of `llevar-plan`: R-523, R-524, R-525, R-526, R-15, R-76, R-210, R-211, G-77): the team
and the planned training of the sessions.

- The cards of the plan (`plan_anadir_sesion`, `plan_cambiar_sesion`) say the planned training they put (and, changing,
  before → after) and its effect on the expenditure; nothing is written until the «sí» (G-77), and the planned
  training comes from the session itself.
- `entreno_previsto` takes a sport («gimnasio», «gym», «fuerza», «bici», «ciclismo», «natación», «nadar», «carrera»,
  «correr») even if no activity of the last 14 days is called so; an id or a date still choose that activity (R-210).
  Gym or bike, with a plan in course that covers the day and no session of it that day, offer to create the session
  in the same card («Crear también la sesión en el plan»: sí / no). A sport that already has a session that day is a
  «no» that says to change the session (R9).
- The context of the team carries the planned trainings of the sessions in `entrenos_previstos`, once, `del_plan`.

Over the invented world of `test_sesion_previsto_171.py` (today Wednesday 2026-12-16, plan «Valencia» from 14-12 to
27-12, rides of 60 min with 480 kcal, strength of 50 min with 300 kcal, no swimming) with the Asistente's `Contexto`
and hand-written `CambioInterpretado` (no AI is called).
"""
from __future__ import annotations

import json
from datetime import timedelta

import pytest
from test_sesion_previsto_171 import HOY, MANANA, Mundo

from tridata.conversaciones.cambios import CambioInterpretado
from tridata.conversaciones.contexto import montar
from tridata.conversaciones.desde_pc import montar_equipo
from tridata.nutricion import RegistroComidas
from tridata.nutricion.asistente import Contexto, Peticion, catalogo, confirmar, proponer, rehacer
from tridata.nutricion.objetivo_dia import ObjetivosDia, previsto_valido
from tridata.nutricion.recetas import Recetario
from tridata.plan import previsto_sesion as ps

AYER = HOY - timedelta(days=1)
LEJOS = HOY + timedelta(days=20)  # out of the weeks of the plan


class Equipo:
    def __init__(self, tmp_path, *, con_plan: bool = True) -> None:
        self.m = Mundo(tmp_path, con_plan=con_plan)
        store = self.m.store
        self.ctx = Contexto(registro=RegistroComidas(self.m.db), objetivos=self.m.objetivos, ajustes=self.m.ajustes,
                            pesos=self.m.pesos, recetario=Recetario(self.m.db), hoy=lambda: HOY, store=store,
                            recientes=lambda: store.activities_between(HOY - timedelta(days=14), AYER),
                            planes=self.m.planes)

    def uno(self, **campos) -> dict:
        (resultado,) = proponer([CambioInterpretado(**campos)], self.ctx, Peticion(texto="texto de prueba", fecha=HOY))
        return resultado

    def sesiones(self, dia) -> list[dict]:
        if self.m.plan_id is None:
            return []
        return self.m.planes.sesiones_garmin(self.m.plan_id, dia, dia)

    def a_mano(self, dia) -> list:
        return (ObjetivosDia(self.m.db).del_dia(dia) or {}).get("previstos") or []


@pytest.fixture
def eq(tmp_path) -> Equipo:
    return Equipo(tmp_path)


def _todo(t: dict) -> str:
    return " | ".join([t["texto"], *t.get("avisos", []), *t.get("lineas", [])])


# -- R6: the cards of the plan say their planned training ---------------------------------------------------------------

def test_anadir_natacion_dice_su_previsto_y_con_el_si_sale_en_nutricion(eq):  # R6 · C-673
    t = eq.uno(accion="plan_anadir_sesion", dia=MANANA, texto="Natación 45′")
    assert t["tipo"] == "propuesta", t
    todo = _todo(t)
    assert "Entreno previsto: natación 45 min, ~405 kcal (estimado sin historial)" in todo
    assert "Gasto estimado del" in todo
    assert eq.sesiones(MANANA) == [] and eq.m.previstos(MANANA) == []  # G-77: nothing until the «sí»
    confirmar(t, eq.ctx)
    (sesion,) = eq.sesiones(MANANA)
    assert [(p["nombre"], p["kcal"], p["sesion_id"]) for p in eq.m.previstos(MANANA)] == \
        [("Natación 45′", 405.0, sesion["id"])]
    assert eq.a_mano(MANANA) == []  # it comes from the session: nothing saved in Nutrición


def test_cambiar_bici_dice_antes_y_despues(eq):  # R6 · C-674
    eq.m.sesion(MANANA, "Bici 1 h", tipo="bici")
    t = eq.uno(accion="plan_cambiar_sesion", dia=MANANA, texto="Bici 1 h 30")
    assert t["tipo"] == "propuesta", t
    todo = _todo(t)
    assert "Entreno previsto: bici 60 → 90 min, ~480 → ~720 kcal" in todo
    assert "Gasto estimado del" in todo and "→" in todo
    confirmar(t, eq.ctx)
    assert [p["minutos"] for p in eq.m.previstos(MANANA)] == [90]


def test_descanso_no_habla_de_previsto(eq):  # R6
    t = eq.uno(accion="plan_anadir_sesion", dia=MANANA, texto="Descanso")
    assert t["tipo"] == "propuesta", t
    assert "Entreno previsto" not in _todo(t)


def test_un_dia_pasado_no_tiene_tarjeta_de_previsto(eq):  # R6
    t = eq.uno(accion="plan_anadir_sesion", dia=AYER, texto="Bici 1 h")
    assert t["tipo"] == "no"


def test_la_accion_dice_que_el_previsto_se_pone_solo():  # R6
    assert "entreno previsto" in catalogo()["plan_anadir_sesion"].linea_para_claude
    assert "tipo de deporte" in catalogo()["entreno_previsto"].linea_para_claude


# -- R7: a planned training by sport ------------------------------------------------------------------------------------

def test_gimnasio_sin_actividad_que_se_llame_asi(eq):  # R7 · C-675
    t = eq.uno(accion="entreno_previsto", objeto="gimnasio", cantidad=60, dia=HOY)
    assert t["tipo"] == "propuesta", t
    assert "60 min de Gimnasio (360 kcal, estimadas con la mediana de tus sesiones de fuerza)" in t["texto"]
    assert t["parametros"]["deporte"] == "fuerza"


@pytest.mark.parametrize(("objeto", "deporte"), [
    ("gimnasio", "fuerza"), ("Gym", "fuerza"), ("fuerza", "fuerza"), ("bici", "bici"), ("ciclismo", "bici"),
    ("natación", "natacion"), ("Nadar", "natacion"), ("carrera", "carrera"), ("correr", "carrera"),
])
def test_los_nombres_de_cada_deporte(eq, objeto, deporte):  # R7
    t = eq.uno(accion="entreno_previsto", objeto=objeto, cantidad=45, dia=MANANA)
    assert t["tipo"] == "propuesta", t
    assert t["parametros"]["deporte"] == deporte


def test_el_id_o_la_fecha_siguen_eligiendo_la_actividad(eq):  # R7 · R-210
    t = eq.uno(accion="entreno_previsto", objeto="bici-0", cantidad=60, dia=MANANA)
    assert t["tipo"] == "propuesta" and t["parametros"]["actividad_id"] == "bici-0"
    t = eq.uno(accion="entreno_previsto", objeto="Ida al trabajo", cantidad=30, dia=MANANA)
    assert t["tipo"] == "propuesta" and t["parametros"]["actividad_id"].startswith("ida-")


def test_previsto_valido_con_deporte_y_nunca_uno_del_plan():  # R7 (objetivo_dia)
    limpio = previsto_valido({"deporte": "natacion", "nombre": "Natación", "minutos": 45, "kcal": 405,
                              "estimado": "sin historial"})
    assert limpio == {"deporte": "natacion", "nombre": "Natación", "minutos": 45, "kcal": 405,
                      "estimado": "sin historial"}
    with pytest.raises(ValueError):
        previsto_valido({"deporte": "yoga", "minutos": 45, "kcal": 100})
    with pytest.raises(ValueError):
        previsto_valido({"minutos": 45, "kcal": 100})  # neither activity nor sport
    with pytest.raises(ValueError):
        previsto_valido({"deporte": "bici", "minutos": 60, "kcal": 480, "origen": "plan", "sesion_id": 3})


# -- R8: offer the session (gym and bike) -------------------------------------------------------------------------------

def test_bici_hoy_ofrece_la_sesion_y_con_un_si_sale_una_vez(eq):  # R8 · C-676
    t = eq.uno(accion="entreno_previsto", objeto="bici", cantidad=60, dia=HOY)
    assert t["tipo"] == "propuesta", t
    assert "60 min de Bici (480 kcal" in t["texto"]
    assert "y añadir en el plan: mié 16/12 · Bici 60′" in t["texto"]
    (crear,) = [c for c in t["campos"] if c["clave"] == "crear_sesion"]
    assert crear["etiqueta"] == "Crear también la sesión en el plan" and crear["valor"] == "sí"
    assert eq.sesiones(HOY) == [] and eq.m.previstos(HOY) == []  # nothing without the «sí»
    confirmar(t, eq.ctx)
    (sesion,) = eq.sesiones(HOY)
    assert (sesion["titulo"], sesion["deporte"]) == ("Bici 60′", "bici")
    (previsto,) = eq.m.previstos(HOY)
    assert previsto["origen"] == "plan" and previsto["kcal"] == 480.0
    assert eq.a_mano(HOY) == []


def test_con_no_solo_el_previsto_por_deporte(eq):  # R8 · C-677
    t = eq.uno(accion="entreno_previsto", objeto="gimnasio", cantidad=60, dia=MANANA)
    otra = rehacer(t, eq.ctx, valores={"crear_sesion": "no"})
    assert otra["tipo"] == "propuesta" and "añadir en el plan" not in otra["texto"]
    confirmar(otra, eq.ctx)
    assert eq.sesiones(MANANA) == []
    (previsto,) = eq.a_mano(MANANA)
    assert previsto["deporte"] == "fuerza" and previsto["minutos"] == 60 and previsto["kcal"] == 360.0
    assert "actividad_id" not in previsto
    assert [p["kcal"] for p in eq.m.previstos(MANANA)] == [360.0]  # once


def test_dicho_desde_el_pc_con_texto_no(eq):  # R8: the coach says «no» in the change itself
    t = eq.uno(accion="entreno_previsto", objeto="bici", cantidad=60, dia=MANANA, texto="no")
    assert t["tipo"] == "propuesta" and "añadir en el plan" not in t["texto"]
    assert t["parametros"]["crear_sesion"] == "no"


def test_natacion_y_carrera_no_ofrecen_sesion(eq):  # R8
    for objeto in ("natación", "carrera"):
        t = eq.uno(accion="entreno_previsto", objeto=objeto, cantidad=45, dia=MANANA)
        assert t["tipo"] == "propuesta", t
        assert "añadir en el plan" not in t["texto"]
        assert all(c["clave"] != "crear_sesion" for c in t["campos"])
    confirmar(eq.uno(accion="entreno_previsto", objeto="natación", cantidad=45, dia=MANANA), eq.ctx)
    assert eq.sesiones(MANANA) == []
    assert [(p["deporte"], p["kcal"], p.get("estimado")) for p in eq.a_mano(MANANA)] == \
        [("natacion", 405.0, "sin historial")]


def test_sin_plan_que_cubra_el_dia_no_se_ofrece(tmp_path):  # R8
    sin_plan = Equipo(tmp_path / "a", con_plan=False)
    t = sin_plan.uno(accion="entreno_previsto", objeto="bici", cantidad=60, dia=MANANA)
    assert t["tipo"] == "propuesta" and "añadir en el plan" not in t["texto"]
    eq = Equipo(tmp_path / "b")
    t = eq.uno(accion="entreno_previsto", objeto="bici", cantidad=60, dia=LEJOS)
    assert t["tipo"] == "propuesta" and "añadir en el plan" not in t["texto"]


def test_sin_el_si_nada(eq):  # R8 · G-77
    eq.uno(accion="entreno_previsto", objeto="gimnasio", cantidad=60, dia=MANANA)
    assert eq.sesiones(MANANA) == [] and eq.m.previstos(MANANA) == []


# -- R9: a sport that already has its session that day ------------------------------------------------------------------

def test_ya_hay_sesion_de_ese_deporte(eq):  # R9 · C-678
    eq.m.sesion(MANANA, "Bici 1 h", tipo="bici")
    for objeto in ("bici", "bici-0"):  # by sport or by an activity of that sport
        t = eq.uno(accion="entreno_previsto", objeto=objeto, cantidad=60, dia=MANANA)
        assert t["tipo"] == "no", t
        assert t["texto"] == ("Mañana ya tiene «Bici 1 h» en el plan, que cuenta su entreno previsto (60 min, "
                              "~480 kcal): para cambiarlo, cambia la sesión")
    assert [p["nombre"] for p in eq.m.previstos(MANANA)] == ["Bici 1 h"]
    cambiar = eq.uno(accion="plan_cambiar_sesion", dia=MANANA, texto="Bici 1 h 30")
    assert cambiar["tipo"] == "propuesta"  # the way to change it


# -- R10: the context of the team ---------------------------------------------------------------------------------------

def test_el_contexto_lleva_los_de_las_sesiones_una_vez(eq):  # R10 · C-679, C-261
    eq.m.sesion(MANANA, "Gimnasio 45′", tipo="gimnasio")
    datos = json.loads(montar(registro=eq.ctx.registro, pesos=eq.m.pesos, ajustes=eq.m.ajustes, store=eq.m.store,
                              transcripciones=[], aviso_medico=None, hoy=HOY, planes=eq.m.planes).bloques[-1])
    (dia,) = datos["entrenos_previstos"]
    assert dia["fecha"] == MANANA.isoformat()
    assert dia["previstos"] == [{"nombre": "Gimnasio 45′", "minutos": 45, "kcal": 270, "del_plan": True}]


def test_sin_sesiones_el_contexto_como_antes(eq):  # R10
    datos = json.loads(montar(registro=eq.ctx.registro, pesos=eq.m.pesos, ajustes=eq.m.ajustes, store=eq.m.store,
                              transcripciones=[], aviso_medico=None, hoy=HOY, planes=eq.m.planes).bloques[-1])
    assert "entrenos_previstos" not in datos


def test_el_equipo_del_pc_lee_los_objetivos_con_el_plan(eq):  # R10, R6 (montar_equipo)
    equipo = montar_equipo(eq.m.db, store=eq.m.store, token=eq.m.db.parent / "google-token.json", hoy=lambda: HOY)
    assert isinstance(equipo.asistente.objetivos, ps.ObjetivosConPlan)
    eq.m.sesion(MANANA, "Bici 1 h", tipo="bici")
    assert [p["nombre"] for p in equipo.asistente.objetivos.del_dia(MANANA)["previstos"]] == ["Bici 1 h"]
