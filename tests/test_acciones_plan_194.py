"""Unit 194: every action of the plan keeps its three steps together, in one class of `plan/acciones.py`.

- R1: each action is a class with its `id`, its `linea` and its steps (`proponer`, `rehacer`, `aplicar`; its own or
  those of the mother class of its family), and it is in `REGISTRO`; `ACCIONES` comes from there. No loose function
  `_proponer*`, `_rehacer*` or `_aplicar*` is left, and no step decides by a `que` it receives.
- R3: the catalogue has the same actions in the same order.
"""
from __future__ import annotations

import ast
from pathlib import Path

import tridata.plan.acciones as acciones

PASOS = ("proponer", "rehacer", "aplicar")
EN_ORDEN = [
    "plan_cambiar_sesion", "plan_anadir_sesion", "plan_quitar_sesion", "plan_no_hecha", "plan_nombre_corto",
    "plan_objetivo_carrera", "plan_nota", "plan_anadir_semana", "plan_cambiar_semana", "plan_quitar_semana",
    "plan_anadir_fase", "plan_cambiar_fase", "plan_quitar_fase", "mandar_a_garmin", "estrategia_al_reloj",
    "abrir_incidencia", "anadir_visita", "cerrar_incidencia", "nota_del_dia", "guardar_estrategia", "evento_anadir",
    "evento_cambiar", "evento_quitar",
]


def _arbol() -> ast.Module:
    return ast.parse(Path(acciones.__file__).read_text(encoding="utf-8"))


def test_r3_el_registro_tiene_las_acciones_de_siempre_en_su_orden():
    assert [a.id for a in acciones.REGISTRO] == EN_ORDEN
    assert [a.id for a in acciones.ACCIONES] == EN_ORDEN


def test_r1_cada_accion_es_una_clase_con_su_id_su_linea_y_sus_tres_pasos():
    clases = [type(a) for a in acciones.REGISTRO]
    assert len(set(clases)) == len(EN_ORDEN), "R1: dos acciones comparten clase"
    base = clases[0].__mro__[-2]
    for clase in clases:
        assert clase.__module__ == acciones.__name__
        assert {"id", "linea"} <= set(vars(clase)), f"R1: {clase.__name__} no dice su id o su línea"
        assert issubclass(clase, base), f"R1: {clase.__name__} no sale de la clase base"
        for paso in PASOS:
            assert getattr(clase, paso) is not getattr(base, paso), f"R1: a {clase.__name__} le falta «{paso}»"


def test_r1_el_catalogo_sale_del_registro():
    for accion, publicada in zip(acciones.REGISTRO, acciones.ACCIONES, strict=True):
        assert publicada.linea_para_claude == accion.linea
        for paso in PASOS:
            assert getattr(publicada, paso) == getattr(accion, paso), f"R1: «{paso}» de {accion.id} no es el suyo"


def test_r1_ninguna_clase_con_id_se_queda_fuera_del_registro():
    con_id = {n.name for n in _arbol().body if isinstance(n, ast.ClassDef)
              and any(isinstance(x, ast.Assign) and x.targets[0].id == "id" for x in n.body)}
    assert con_id == {type(a).__name__ for a in acciones.REGISTRO}


def test_r1_no_quedan_pasos_sueltos_ni_que_decidan_por_un_que():
    funciones = [n for n in ast.walk(_arbol()) if isinstance(n, ast.FunctionDef)]
    sueltas = [n.name for n in _arbol().body if isinstance(n, ast.FunctionDef)
               and n.name.startswith(tuple(f"_{paso}" for paso in PASOS))]
    assert sueltas == [], f"R1: pasos sueltos fuera de su clase: {sueltas}"
    con_que = [f.name for f in funciones if "que" in {a.arg for a in [*f.args.args, *f.args.kwonlyargs]}]
    assert con_que == [], f"R1: deciden por un «que» recibido: {con_que}"
