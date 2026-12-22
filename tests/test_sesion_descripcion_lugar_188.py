"""Unit 188 (REC-96, R-580..R-584): the description and the place of a session of the plan, up to its Google event.

- R1 (R-580, C-758): the coach adds a session with `descripcion` and `lugar`; the card of the «sí» shows them (they
  count in its fingerprint) and, with the «sí», the session keeps both. The description may have several lines; the
  place is one line (line breaks → a space).
- R2 (R-581, C-759): changing a session without saying them keeps them; said empty, they go. A change with only
  them (no `texto`) changes only that. Fitness › Plan by hand and «Garmin manda» do not lose them.
- R3 (R-582, C-760, load-bearing): the Google event carries in `description` the blocks, a blank line and the
  description; in `location` the place. Putting, changing or removing either changes the event on the next pass;
  without them, the event is the one of always.
- R4 (R-583, C-761): `get_plan` and `get_contexto` show them in the sessions that have them, and nothing in the rest.
- R5 (R-584, C-762): changing only them in a session sent to Garmin does not call Garmin, does not offer the watch
  and does not make it «cambió desde que la mandaste».

Every datum is invented; Garmin and Google are doubles; nothing talks to a paid service.
"""
from __future__ import annotations

import json
import re
from datetime import date

import pytest
from test_calendario import AHORA as AHORA_CAL
from test_calendario import HOY as HOY_CAL
from test_calendario import RODAJE, SERIES, Base, plan_inventado
from test_entrenador_reloj_114 import HOY, Mundo

from tridata.calendario.sincronizar import cuerpo_del_evento, sincronizar
from tridata.conversaciones.cambios import CambioInterpretado
from tridata.plan.desde_garmin import Cambios

SABADO = "2026-10-31"
MIERCOLES = "2026-10-28"
TITULO = "Rodaje 1h con el club"
TEXTO = f"{TITULO} | 60' suave"
DESCRIPCION = "Organiza club Arraun · reserva AB12"
LUGAR = "Puerto de Pasaia"
HUELLA = re.compile(r"Huella: ([0-9a-f]{12})")
OFERTA = "¿Te la mando al reloj?"
ZONA = "Europe/Madrid"


@pytest.fixture
def mundo(tmp_path) -> Mundo:
    return Mundo(tmp_path)


def _anadir(mundo: Mundo, **extra) -> dict:
    return {"accion": "plan_anadir_sesion", "dia": SABADO, "texto": TEXTO, "descripcion": DESCRIPCION,
            "lugar": LUGAR, **extra}


def _ident(mundo: Mundo, dia: str) -> int:
    (fila,) = [s for s in mundo.planes.sesiones_reloj(mundo.plan_id) if s["fecha"] == dia]
    return int(fila["id"])


def _huella(texto: str) -> str:
    encontrada = HUELLA.search(texto)
    assert encontrada, texto
    return encontrada.group(1)


# -- R1 · R-580, C-758: added with the «sí», shown on the card ----------------------------------------------------------

def test_anadir_con_descripcion_y_lugar_la_tarjeta_los_ensena_y_se_guardan(mundo):  # R1 · C-758
    cambio = _anadir(mundo)
    vista = mundo.llamar("preparar_cambio", {"cambio": cambio})
    assert f"Descripción: {DESCRIPCION}" in vista and f"Lugar: {LUGAR}" in vista
    assert TITULO in vista
    assert [s for s in mundo.planes.sesiones_reloj(mundo.plan_id) if s["fecha"] == SABADO] == []  # writes nothing
    assert mundo.hacer(cambio).startswith("Hecho")
    sesion = mundo.planes.sesion(_ident(mundo, SABADO))
    assert (sesion["titulo"], sesion["bloques"]) == (TITULO, ["60' suave"])
    assert (sesion["descripcion"], sesion["lugar"]) == (DESCRIPCION, LUGAR)


def test_la_descripcion_y_el_lugar_cuentan_en_la_huella(mundo):  # R1
    una = _huella(mundo.llamar("preparar_cambio", {"cambio": _anadir(mundo)}))
    otra_desc = _huella(mundo.llamar("preparar_cambio", {"cambio": _anadir(mundo, descripcion="reserva CD34")}))
    otro_lugar = _huella(mundo.llamar("preparar_cambio", {"cambio": _anadir(mundo, lugar="Playa inventada")}))
    assert len({una, otra_desc, otro_lugar}) == 3
    # the «sí» was to the card with AB12: another description with that fingerprint does nothing
    hecho = mundo.llamar("hacer_cambio", {"papel": "entrenador", "cambio": _anadir(mundo, descripcion="reserva CD34"),
                                          "huella": una})
    assert not hecho.startswith("Hecho")
    assert [s for s in mundo.planes.sesiones_reloj(mundo.plan_id) if s["fecha"] == SABADO] == []


def test_la_descripcion_admite_varias_lineas_y_el_lugar_es_una(mundo):  # R1
    cambio = _anadir(mundo, descripcion="Organiza club Arraun\nreserva AB12", lugar="Puerto de\nPasaia")
    assert mundo.hacer(cambio).startswith("Hecho")
    sesion = mundo.planes.sesion(_ident(mundo, SABADO))
    assert sesion["descripcion"] == "Organiza club Arraun\nreserva AB12"
    assert sesion["lugar"] == "Puerto de Pasaia"


def test_sin_descripcion_ni_lugar_la_sesion_es_la_de_siempre(mundo):  # R1: optional
    assert mundo.hacer({"accion": "plan_anadir_sesion", "dia": SABADO, "texto": TEXTO}).startswith("Hecho")
    sesion = mundo.planes.sesion(_ident(mundo, SABADO))
    assert "descripcion" not in sesion and "lugar" not in sesion


def test_el_cambio_distingue_no_dicho_de_vacio():  # R2: «» is «quitar», null is «no lo dice»
    vacio = CambioInterpretado.model_validate({"accion": "plan_cambiar_sesion", "descripcion": "", "lugar": ""})
    assert (vacio.descripcion, vacio.lugar) == ("", "")
    nada = CambioInterpretado.model_validate({"accion": "plan_cambiar_sesion"})
    assert (nada.descripcion, nada.lugar) == (None, None)
    assert CambioInterpretado.model_validate({"accion": "x", "texto": ""}).texto is None  # the rest, as before


# -- R2 · R-581, C-759: kept, removed, or changed alone -----------------------------------------------------------------

def test_cambiar_sin_decirlos_los_conserva_y_vacios_los_quita(mundo):  # R2 · C-759
    mundo.hacer(_anadir(mundo))
    ident = _ident(mundo, SABADO)
    cambio = {"accion": "plan_cambiar_sesion", "dia": SABADO, "texto": f"{TITULO} | 70' suave"}
    assert mundo.hacer(cambio).startswith("Hecho")
    sesion = mundo.planes.sesion(ident)
    assert sesion["bloques"] == ["70' suave"]
    assert (sesion["descripcion"], sesion["lugar"]) == (DESCRIPCION, LUGAR)

    vista = mundo.llamar("preparar_cambio", {"cambio": {**cambio, "lugar": ""}})
    assert f"Lugar: {LUGAR}" in vista  # before: the one it had
    assert mundo.hacer({**cambio, "lugar": ""}).startswith("Hecho")
    sesion = mundo.planes.sesion(ident)
    assert sesion["descripcion"] == DESCRIPCION and "lugar" not in sesion


def test_cambiar_solo_la_descripcion_no_toca_titulo_bloques_ni_hora(mundo):  # R2 · C-759
    mundo.hacer(_anadir(mundo, hora="09:30"))
    ident = _ident(mundo, SABADO)
    vista = mundo.llamar("preparar_cambio", {"cambio": {"accion": "plan_cambiar_sesion", "dia": SABADO,
                                                        "descripcion": "Organiza club Arraun · reserva CD34"}})
    assert "reserva AB12" in vista and "reserva CD34" in vista  # before → after
    hecho = mundo.hacer({"accion": "plan_cambiar_sesion", "dia": SABADO, "descripcion": "Organiza club Arraun · reserva CD34"})
    assert hecho.startswith("Hecho"), hecho
    sesion = mundo.planes.sesion(ident)
    assert (sesion["titulo"], sesion["bloques"], sesion["hora"]) == (TITULO, ["60' suave"], "09:30")
    assert (sesion["descripcion"], sesion["lugar"]) == ("Organiza club Arraun · reserva CD34", LUGAR)

    assert mundo.hacer({"accion": "plan_cambiar_sesion", "dia": SABADO, "lugar": ""}).startswith("Hecho")
    sesion = mundo.planes.sesion(ident)
    assert (sesion["titulo"], sesion["bloques"], sesion["hora"]) == (TITULO, ["60' suave"], "09:30")
    assert "lugar" not in sesion and sesion["descripcion"] == "Organiza club Arraun · reserva CD34"


def test_cambiar_sin_texto_ni_descripcion_ni_lugar_sigue_sin_saber_que_poner(mundo):  # R2: as before
    mundo.hacer(_anadir(mundo))
    vista = mundo.llamar("preparar_cambio", {"cambio": {"accion": "plan_cambiar_sesion", "dia": SABADO}})
    assert "No sé qué sesión quieres poner" in vista


def test_a_mano_y_garmin_manda_no_los_pierden(mundo):  # R2
    mundo.hacer(_anadir(mundo))
    ident = _ident(mundo, SABADO)
    planes = mundo.planes
    planes.cambiar_sesion(ident, "Rodaje inventado a mano", ["50' suave"], HOY, hora="10:00")
    planes.mover_sesion(ident, "2026-11-01", HOY)
    planes.aplicar_garmin(mundo.plan_id, Cambios(actualizar={ident: {"titulo": "Rodaje según Garmin",
                                                                       "bloques": ["55' suave"]}}))
    sesion = planes.sesion(ident)
    assert (sesion["titulo"], sesion["fecha"]) == ("Rodaje según Garmin", "2026-11-01")
    assert (sesion["descripcion"], sesion["lugar"]) == (DESCRIPCION, LUGAR)


# -- R3 · R-582, C-760: the Google event (load-bearing) -----------------------------------------------------------------

def test_el_evento_lleva_bloques_linea_en_blanco_descripcion_y_el_lugar():  # R3 · C-760 — criterio portante
    sesion = {**RODAJE, "descripcion": DESCRIPCION, "lugar": LUGAR}
    cuerpo = cuerpo_del_evento("7-3", sesion)
    assert cuerpo["description"] == f"40' a 5:40\n\n{DESCRIPCION}"
    assert cuerpo["location"] == LUGAR
    sin_bloques = cuerpo_del_evento("7-3", {**sesion, "bloques": []})
    assert sin_bloques["description"] == DESCRIPCION
    solo_lugar = cuerpo_del_evento("7-3", {**RODAJE, "lugar": LUGAR})
    assert solo_lugar["description"] == "40' a 5:40" and solo_lugar["location"] == LUGAR
    assert cuerpo_del_evento("7-3", RODAJE) == cuerpo_del_evento("7-3", {**RODAJE, "descripcion": None,
                                                                         "lugar": None})
    assert "location" not in cuerpo_del_evento("7-3", RODAJE)


def test_poner_cambiar_y_quitar_cambia_el_evento_en_la_siguiente_pasada(tmp_path):  # R3 · C-760 — portante
    b = Base(tmp_path)
    plan_id = b.planes.crear(plan_inventado([SERIES, RODAJE]), AHORA_CAL)
    filas = {s["titulo"]: int(s["id"]) for s in b.planes.sesiones_reloj(plan_id)}
    rodaje = filas[RODAJE["titulo"]]
    b.conectar()
    sincronizar(b.planes, b.calendario, HOY_CAL, zona=ZONA)
    cal = b.cal()

    def evento(titulo: str) -> dict:
        (uno,) = [e for e in b.google.de(cal) if e["summary"].endswith(titulo)]
        return uno

    def pasada() -> dict:
        resumen = sincronizar(b.planes, b.calendario, HOY_CAL, zona=ZONA)
        assert sincronizar(b.planes, b.calendario, HOY_CAL, zona=ZONA) == {"creados": 0, "cambiados": 0,
                                                                            "borrados": 0}  # idempotent
        return resumen

    assert b.planes.reescribir_sesion(rodaje, None, descripcion=DESCRIPCION, lugar=LUGAR)
    assert pasada() == {"creados": 0, "cambiados": 1, "borrados": 0}  # only the rodaje: the series is not patched
    assert evento(RODAJE["titulo"])["description"] == f"40' a 5:40\n\n{DESCRIPCION}"
    assert evento(RODAJE["titulo"])["location"] == LUGAR

    b.planes.reescribir_sesion(rodaje, None, descripcion="Organiza club Arraun · reserva CD34")
    assert pasada()["cambiados"] == 1
    assert evento(RODAJE["titulo"])["description"] == "40' a 5:40\n\nOrganiza club Arraun · reserva CD34"
    assert evento(RODAJE["titulo"])["location"] == LUGAR

    b.planes.reescribir_sesion(rodaje, None, lugar="")
    assert pasada()["cambiados"] == 1
    assert not evento(RODAJE["titulo"]).get("location")  # without a place, no location

    b.planes.reescribir_sesion(rodaje, None, descripcion="")
    assert pasada()["cambiados"] == 1
    assert evento(RODAJE["titulo"])["description"] == "40' a 5:40"
    series = evento(SERIES["titulo"])
    assert "location" not in series
    parches = [ll for ll in b.google.escrituras() if ll[1] == "patch"]
    assert all(ll[2]["eventId"] != series["id"] for ll in parches)  # the session of always: never patched


def test_con_hora_el_lugar_tambien_llega(tmp_path):  # R3: the path of a session with its hour
    b = Base(tmp_path)
    plan_id = b.planes.crear(plan_inventado([{**RODAJE, "hora": "20:00"}]), AHORA_CAL)
    (fila,) = b.planes.sesiones_reloj(plan_id)
    b.conectar()
    sincronizar(b.planes, b.calendario, HOY_CAL, zona=ZONA)
    b.planes.reescribir_sesion(int(fila["id"]), None, lugar=LUGAR)
    assert sincronizar(b.planes, b.calendario, HOY_CAL, zona=ZONA)["cambiados"] == 1
    (evento,) = b.google.de(b.cal())
    assert evento["location"] == LUGAR and evento["start"]["dateTime"].startswith("2026-10-29T20:00")
    b.planes.reescribir_sesion(int(fila["id"]), None, lugar="")
    assert sincronizar(b.planes, b.calendario, HOY_CAL, zona=ZONA)["cambiados"] == 1
    (evento,) = b.google.de(b.cal())
    assert not evento.get("location")


# -- R4 · R-583, C-761: get_plan and get_contexto -----------------------------------------------------------------------

def _sesiones_json(texto: str) -> list[dict]:
    """The sessions of the JSON a tool answers (the first object of the text with «sesiones»)."""
    inicio = texto.index("{", texto.index("entero") if "entero" in texto else 0)
    datos, _ = json.JSONDecoder().raw_decode(texto[inicio:])
    return datos["sesiones"]


def test_get_plan_y_get_contexto_los_traen_solo_en_las_que_los_tienen(mundo):  # R4 · C-761
    mundo.hacer(_anadir(mundo))
    sesiones = _sesiones_json(mundo.llamar("get_plan", {"plan": str(mundo.plan_id)}))
    (sabado,) = [s for s in sesiones if s["fecha"] == SABADO]
    assert (sabado["descripcion"], sabado["lugar"]) == (DESCRIPCION, LUGAR)
    otras = [s for s in sesiones if s["fecha"] != SABADO]
    assert otras and all("descripcion" not in s and "lugar" not in s for s in otras)

    contexto = mundo.llamar("get_contexto")  # its JSON may go with or without a space after «:»
    assert len(re.findall(rf'"descripcion": ?"{re.escape(DESCRIPCION)}"', contexto)) == 1
    assert len(re.findall(rf'"lugar": ?"{re.escape(LUGAR)}"', contexto)) == 1
    assert len(re.findall(r'"lugar": ?', contexto)) == 1  # nothing in the other sessions


# -- R5 · R-584, C-762: the watch does not carry them ------------------------------------------------------------------

def test_mandada_a_garmin_cambiar_solo_la_descripcion_no_llama_a_garmin(mundo):  # R5 · C-762
    assert mundo.hacer({"accion": "mandar_a_garmin", "dia": MIERCOLES}).startswith("Hecho")
    ident = _ident(mundo, MIERCOLES)
    conexiones, llamadas = mundo.conexiones, list(mundo.garmin.llamadas)
    for cambio in ({"descripcion": DESCRIPCION, "lugar": LUGAR}, {"descripcion": "reserva CD34"}, {"lugar": ""}):
        hecho = mundo.hacer({"accion": "plan_cambiar_sesion", "dia": MIERCOLES, **cambio})
        assert hecho.startswith("Hecho") and OFERTA not in hecho, hecho
    assert mundo.conexiones == conexiones and mundo.garmin.llamadas == llamadas  # Garmin, not called
    (fila,) = [s for s in mundo.planes.sesiones_reloj(mundo.plan_id) if s["id"] == ident]
    assert fila["estado"] == "al_dia"  # not «cambió desde que la mandaste»
    (entre,) = [s for s in mundo.planes.sesiones_entre(mundo.plan_id, date(2026, 10, 28), date(2026, 10, 28))]
    assert "cambiada" not in entre
    assert mundo.planes.sesion(ident)["descripcion"] == "reserva CD34"


# -- decision of Andrés (2026-12-22): the description, a short summary easy to read --------------------------------------

def test_la_herramienta_pide_una_descripcion_resumida_y_sin_datos_de_salud(mundo):  # R1 · decisión de Andrés 22-12
    import asyncio

    from tridata.nutricion.asistente import texto_acciones

    herramienta = next(t for t in asyncio.run(mundo.server.list_tools()) if t.name == "preparar_cambio")
    forma = herramienta.description.split("texto (optional)")[0]
    assert "short, easy-to-read summary" in forma and "no heart rate" in forma
    campo = CambioInterpretado.model_fields["descripcion"].description or ""
    assert "resumen corto y fácil de leer" in campo and "sin pulsaciones" in campo
    linea = next(x for x in texto_acciones().splitlines() if x.startswith("- plan_anadir_sesion:"))
    assert "resumen corto y fácil de leer" in linea and "sin pulsaciones" in linea
