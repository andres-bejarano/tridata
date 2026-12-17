"""Unit 179 (REC-92 of `preguntar-equipo`, R-555..R-564, C-725..C-732): the team in four — Watt, Joule, Hooke and
Pascal — with the app as their common memory.

- R1 (R-557, R-561, C-726, C-730): `dejar_nota` keeps a note of the team (who and when) in «Desde el PC» and answers
  «Hecho…»; an unknown role or an empty text says what to fix and keeps nothing; its description says it is shown first
  and called only with the athlete's «sí».
- R2 (R-558, C-727, the load-bearing criterion): `get_contexto` carries `notas_del_equipo`, the notes of the last 14
  days, newest first, each with who, when and its text; none, the empty list; older ones, not.
- R3 (R-563, R-564, C-732): Ajustes › «Lo que ha hecho el coach» gives each row its name (Watt…) and marks the notes.
- R4 (R-561, R-438): `psicologo` is valid for `dejar_nota` and for nothing else that writes.

Uses the `Mundo` of `test_mcp_equipo.py` (a temporary SQLite, every value invented, no paid AI).
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from tridata.conversaciones import Conversaciones
from tridata.conversaciones.desde_pc import (NOMBRES_EQUIPO, PAPELES_NOTA, PAPELES_PC, TITULO, conversacion_pc,
                                             contexto, nota_desde_pc)
from tridata.mcp_server import INSTRUCTIONS
from tridata.web.conversaciones import lo_que_ha_hecho_el_coach

from test_mcp_equipo import AHORA, HOY, PAELLA, QUITAR_DOMINGO, Mundo


@pytest.fixture
def mundo(tmp_path) -> Mundo:
    return Mundo(tmp_path)


def _datos(mundo: Mundo) -> dict:
    return json.loads(contexto(mundo.equipo).bloques[-1])


def _nota_el(mundo: Mundo, cuando: datetime, papel: str, texto: str) -> str:
    return nota_desde_pc(replace(mundo.equipo, ahora=lambda: cuando), papel, texto)


# -- R1 · R-557, R-561, C-726, C-730: dejar_nota ----------------------------------------------------------------------

def test_los_cuatro_tienen_nombre_de_fisico():  # R-555: the names live in one constant
    assert NOMBRES_EQUIPO == {"entrenador": "Watt", "nutricionista": "Joule", "fisio": "Hooke", "psicologo": "Pascal"}
    assert PAPELES_NOTA == ("entrenador", "nutricionista", "fisio", "psicologo")
    assert PAPELES_PC == ("entrenador", "nutricionista", "fisio")  # R4: Pascal does not join the ones that write


@pytest.mark.parametrize("papel", ["entrenador", "nutricionista", "fisio", "psicologo"])
def test_dejar_nota_la_guarda_con_quien_y_cuando(mundo, papel):  # R1 · R-557, C-726
    texto = f"Nota inventada de {papel}: el gemelo inventado molesta al subir escaleras."
    respuesta = mundo.llamar("dejar_nota", {"papel": papel, "texto": texto})
    assert respuesta.startswith("Hecho"), respuesta
    assert NOMBRES_EQUIPO[papel] in respuesta
    mensajes = mundo.mensajes_pc()
    assert len(mensajes) == 1
    m = mensajes[0]
    assert (m["texto"], m["papel"], m["hora"], m["quien"]) == (texto, papel, AHORA.isoformat(timespec="seconds"),
                                                              "asistente")
    assert m["tarjetas"] == [{"tipo": "nota"}] and m["propuesto"] == []  # marked as a note, nothing to confirm


@pytest.mark.parametrize("papel, texto, motivo", [
    ("médico", "Nota inventada.", "entrenador"),
    ("asistente", "Nota inventada.", "psicologo"),
    ("", "Nota inventada.", "fisio"),
    ("fisio", "", "texto"),
    ("fisio", "   \n ", "texto"),
    ("fisio", "x" * 1001, "corta"),
])
def test_una_nota_mal_dicha_dice_que_corregir_y_no_guarda(mundo, papel, texto, motivo):  # R1 · C-730
    antes = mundo.volcado()
    respuesta = mundo.llamar("dejar_nota", {"papel": papel, "texto": texto})
    assert not respuesta.startswith("Hecho") and motivo in respuesta, respuesta
    assert "No se ha hecho nada" in respuesta
    assert mundo.volcado() == antes and mundo.conversaciones() == []


def test_dejar_nota_se_ensena_primero_y_solo_con_su_si(mundo):  # R1 · R-557
    herramienta = next(t for t in asyncio.run(mundo.server.list_tools()) if t.name == "dejar_nota")
    descripcion = herramienta.description
    assert "FIRST" in descripcion and "«sí»" in descripcion
    assert all(p in descripcion for p in PAPELES_NOTA)
    assert "get_contexto" in descripcion and "notas_del_equipo" in descripcion
    assert herramienta.annotations.read_only_hint is False
    assert "dejar_nota" in INSTRUCTIONS and "notas_del_equipo" in INSTRUCTIONS


# -- R2 · R-558, C-727: notas_del_equipo in get_contexto (load-bearing) ------------------------------------------------

def test_get_contexto_trae_las_notas_de_14_dias_de_la_mas_nueva_a_la_mas_vieja(mundo):  # R2 · R-558, C-727
    _nota_el(mundo, AHORA - timedelta(days=20), "fisio", "Nota inventada de hace veinte días.")
    _nota_el(mundo, AHORA - timedelta(days=14), "fisio", "Nota inventada de hace catorce días.")
    _nota_el(mundo, AHORA - timedelta(days=13, hours=8), "psicologo", "Nota inventada de hace trece días.")
    _nota_el(mundo, AHORA - timedelta(days=2), "fisio", "Gemelo inventado: nada de series dos días.")
    _nota_el(mundo, AHORA, "nutricionista", "Cena inventada con más hidratos antes de la tirada.")
    mundo.hacer(QUITAR_DOMINGO)  # a change, not a note: it does not go here
    notas = _datos(mundo)["notas_del_equipo"]
    assert [n["texto"] for n in notas] == ["Cena inventada con más hidratos antes de la tirada.",
                                           "Gemelo inventado: nada de series dos días.",
                                           "Nota inventada de hace trece días."]
    assert notas[0] == {"quien": "Joule", "papel": "nutricionista", "hora": "2026-10-26T09:00:00", "dia": "lunes",
                        "texto": "Cena inventada con más hidratos antes de la tirada."}
    assert [(n["quien"], n["papel"]) for n in notas[1:]] == [("Hooke", "fisio"), ("Pascal", "psicologo")]
    assert notas[1]["hora"] == "2026-10-24T09:00:00" and notas[1]["dia"] == "sábado"


def test_sin_notas_la_lista_vacia(mundo):  # R2
    mundo.hacer(QUITAR_DOMINGO)  # changes made from the PC are not notes
    assert _datos(mundo)["notas_del_equipo"] == []


def test_sin_nada_en_la_base_tampoco_crea_nada(tmp_path):  # R2 · R6: get_contexto still writes nothing
    vacio = Mundo(tmp_path)
    antes = vacio.volcado()
    assert json.loads(vacio.llamar("get_contexto").split("\n\n")[-1])["notas_del_equipo"] == []
    assert vacio.volcado() == antes


def test_las_notas_de_otra_conversacion_no_cuentan(mundo):  # R2: only «Desde el PC»
    conversaciones = Conversaciones(mundo.db)
    otra = conversaciones.crear("Otra conversación inventada", AHORA)
    conversaciones.anadir_mensaje(otra["id"], "asistente", "texto inventado", AHORA, tarjetas=[{"tipo": "nota"}],
                                  papel="fisio")
    assert _datos(mundo)["notas_del_equipo"] == []


def test_las_instrucciones_del_contexto_nombran_las_notas(mundo):  # R2: the four know what they read
    instrucciones = contexto(mundo.equipo).bloques[0]
    assert '"notas_del_equipo"' in instrucciones and "dejar_nota" in instrucciones


# -- R4 · R-561, R-438: Pascal leaves notes and changes nothing ---------------------------------------------------------

def test_pascal_no_cambia_nada_en_la_app(mundo):  # R4 · R-561
    antes = mundo.volcado()
    _, huella = mundo.preparar(QUITAR_DOMINGO)
    dia = HOY.isoformat()
    for nombre, argumentos in (
            ("hacer_cambio", {"cambio": QUITAR_DOMINGO, "huella": huella}),
            ("apuntar_comida", {"dia": dia, "alimentos": [PAELLA]}),
            ("apuntar_peso", {"kg": 74, "dia": dia}),
            ("apuntar_toma", {"dia": dia, "tomas": [{"que": "cafe", "hora": "08:00"}]}),
            ("guardar_producto_suplemento", {"nombre": "Gel inventado", "tipo": "gel", "mg_cafeina": 0}),
            ("apuntar_leche_cafes", {"dia": dia, "ml": 100}),
    ):
        respuesta = mundo.llamar(nombre, {"papel": "psicologo", **argumentos})
        assert "Pascal no cambia nada en la app" in respuesta, (nombre, respuesta)
        assert "No se ha hecho nada" in respuesta and not respuesta.startswith("Hecho")
    assert mundo.volcado() == antes
    assert mundo.llamar("dejar_nota", {"papel": "psicologo", "texto": "Nota inventada de Pascal."}).startswith("Hecho")


# -- R3 · R-563, R-564, C-732: who signs each row of Ajustes ------------------------------------------------------------

def test_ajustes_firma_cada_fila_con_su_nombre_y_marca_las_notas(mundo):  # R3 · R-563, R-564
    _nota_el(mundo, AHORA - timedelta(hours=1), "fisio", "Gemelo inventado: nada de series dos días.")
    mundo.hacer(QUITAR_DOMINGO)
    conversaciones = Conversaciones(mundo.db)
    viejo = conversacion_pc(conversaciones, AHORA)  # a message of before the four, of the Asistente: no name
    conversaciones.anadir_mensaje(viejo["id"], "asistente", "Hecho: algo inventado de antes.",
                                  AHORA - timedelta(days=1), tarjetas=[])
    filas = lo_que_ha_hecho_el_coach(conversaciones)
    assert [(f["quien"], f["papel"], f["nota"]) for f in filas] == [
        ("Watt", "entrenador", False), ("Hooke", "fisio", True), (None, "asistente", False)]
    assert filas[1]["texto"] == "Gemelo inventado: nada de series dos días."
    assert {k for f in filas for k in f} == {"texto", "hora", "papel", "quien", "nota"}


def test_el_titulo_sigue_siendo_el_de_siempre():  # R6
    assert TITULO == "Desde el PC"
