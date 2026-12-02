"""Unit 132 (REC-69 of `mandar-sesion-reloj`, R-407..R-410 · C-514..C-519): the athlete's own events (the trip to a
race: bus, boarding, flights) in a day of the plan, in Fitness › Plan, in «TriData» of Google Calendar and for the coach.

- R1 (R-407, C-514, C-519): an event is saved with its title, day, start and end (or all day), note and race of the
  plan; the week shows it in its day ordered by hour; it is changed and removed.
- R2 (R-408, C-515, C-516): each event goes to «TriData» tied by `extendedProperties.private.tridata_evento`; changed,
  its event changes; removed, it is deleted; never two; the events without that key are not touched (portante).
- R3 (R-409, C-517): `evento_anadir`, `evento_cambiar`, `evento_quitar` of the catalogue: shown first with its
  fingerprint and made only with the «sí»; `get_contexto` carries the events of today to 14 days.
- R4 (R-410, C-518): to Google only the title, the hours, the note and the name of the race.
- R5: an end before the start or an empty title is not saved and says why; Google failing, the event is saved and the
  next pass uploads it.

Google and Garmin are ALWAYS doubles; every value is invented.
"""
from __future__ import annotations

import asyncio
import json
import re
import sqlite3
from datetime import date, datetime
from unittest.mock import MagicMock, patch

import pytest
from starlette.testclient import TestClient
from test_calendario import AHORA as AHORA_CAL
from test_calendario import SERIES, Base, plan_inventado
from test_mcp_equipo import Mundo

from tridata.calendario import ErrorCalendario
from tridata.calendario.sincronizar import sincronizar
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas
from tridata.nutricion.asistente import catalogo, texto_acciones
from tridata.plan import Planes, eventos
from tridata.web import crear_app
from tridata.web.calendario import despierta

ZONA = "Europe/Madrid"
HOY = date(2026, 10, 26)  # Monday (the HOY of test_calendario and test_mcp_equipo)
VIERNES = "2026-10-30"
BUS = {"fecha": VIERNES, "titulo": "Bus al aeropuerto", "inicio": "13:00", "fin": "14:30", "nota": "",
       "carrera": None, "plan_id": None}


def _evento(db, **cambios) -> int:
    return eventos.anadir(db, {**BUS, **cambios}, datetime(2026, 10, 26, 9, 0))


# -- R1 · R5: saved, changed, removed, and what is not saved ----------------------------------------------------------

def test_guardar_cambiar_y_quitar_un_evento(tmp_path):  # R1 · C-514, C-519
    db = tmp_path / "data.sqlite3"
    assert eventos.leer(db) == []  # no table yet: nothing, and nothing created
    ident = _evento(db)
    (e,) = eventos.leer(db)
    assert e == {"id": ident, "fecha": VIERNES, "titulo": "Bus al aeropuerto", "inicio": "13:00", "fin": "14:30",
                 "nota": "", "plan_id": None, "carrera": None}
    assert eventos.texto(e) == "13:00–14:30 · Bus al aeropuerto"
    eventos.cambiar(db, ident, {**BUS, "inicio": "13:15", "nota": "dársena 4"})
    assert eventos.evento(db, ident)["inicio"] == "13:15" and eventos.evento(db, ident)["nota"] == "dársena 4"
    eventos.quitar(db, ident)
    assert eventos.leer(db) == []
    with pytest.raises(LookupError):
        eventos.quitar(db, ident)
    with pytest.raises(LookupError):
        eventos.cambiar(db, ident, BUS)


def test_ordenados_por_dia_y_hora_con_los_de_todo_el_dia_primero(tmp_path):  # R1
    db = tmp_path / "data.sqlite3"
    _evento(db, titulo="Vuelo", inicio="15:45", fin="16:55")
    _evento(db, titulo="Viaje", inicio=None, fin=None)
    _evento(db)
    _evento(db, titulo="Recoger dorsal", fecha="2026-10-31", inicio="10:00", fin="11:00")
    assert [e["titulo"] for e in eventos.leer(db)] == ["Viaje", "Bus al aeropuerto", "Vuelo", "Recoger dorsal"]
    assert [e["titulo"] for e in eventos.leer(db, date(2026, 10, 31), date(2026, 10, 31))] == ["Recoger dorsal"]
    assert eventos.texto(eventos.leer(db)[0]) == "Todo el día · Viaje"


@pytest.mark.parametrize(("cambios", "motivo"), [
    ({"inicio": "14:30", "fin": "13:00"}, "fin"),
    ({"inicio": "13:00", "fin": "13:00"}, "fin"),
    ({"titulo": "  "}, "título"),
    ({"inicio": "13:00", "fin": None}, "fin"),
    ({"inicio": "25:00"}, "HH:MM"),
    ({"fecha": "2026-02-30"}, "fecha"),
], ids=["fin-antes", "fin-igual", "sin-titulo", "sin-fin", "hora-mala", "fecha-mala"])
def test_lo_que_no_vale_no_se_guarda_y_dice_por_que(tmp_path, cambios, motivo):  # R5
    db = tmp_path / "data.sqlite3"
    with pytest.raises(ValueError, match=motivo):
        _evento(db, **cambios)
    assert eventos.leer(db) == []


def test_la_carrera_tiene_que_ser_del_plan(tmp_path):  # R1: optional race of the plan
    db = tmp_path / "data.sqlite3"
    plan_id = Planes(db).crear(plan_inventado([]), AHORA_CAL)
    ident = _evento(db, plan_id=plan_id, carrera="Maratón inventado")
    assert eventos.evento(db, ident)["carrera"] == "Maratón inventado"
    with pytest.raises(ValueError, match="carrera"):
        _evento(db, plan_id=plan_id, carrera="Otra carrera inventada")


# -- R2 · R4 · R5: the pass of Google Calendar (criterio portante) ----------------------------------------------------

def _propios(b: Base) -> list[dict]:
    return [e for e in b.google.de(b.cal())
            if (e.get("extendedProperties") or {}).get("private", {}).get(eventos.CLAVE)]


def test_el_evento_va_a_tridata_a_su_hora_y_otra_pasada_no_lo_duplica(tmp_path):  # R2 · C-515
    b = Base(tmp_path)
    b.conectar()
    ident = _evento(b.db)
    assert sincronizar(b.planes, b.calendario, HOY, zona=ZONA) == {"creados": 1, "cambiados": 0, "borrados": 0}
    (e,) = _propios(b)
    assert e["summary"] == "Bus al aeropuerto"
    assert e["start"] == {"dateTime": "2026-10-30T13:00:00+01:00", "timeZone": ZONA}
    assert e["end"] == {"dateTime": "2026-10-30T14:30:00+01:00", "timeZone": ZONA}
    assert e["extendedProperties"] == {"private": {eventos.CLAVE: str(ident)}}
    escrito = len(b.google.escrituras())
    assert sincronizar(b.planes, b.calendario, HOY, zona=ZONA) == {"creados": 0, "cambiados": 0, "borrados": 0}
    assert len(b.google.escrituras()) == escrito and len(_propios(b)) == 1


def test_cambiarlo_lo_cambia_quitarlo_lo_borra_y_lo_de_a_mano_no_se_toca(tmp_path):  # R2 · C-515, C-516 (portante)
    b = Base(tmp_path)
    b.conectar()
    plan_id = b.planes.crear(plan_inventado([SERIES]), AHORA_CAL)
    cal = b.cal()
    a_mano = b.google._events_insert(cal, {"summary": "Comida con el club", "start": {"date": VIERNES},
                                           "end": {"date": "2026-10-31"}})
    a_mano_con_otra_clave = b.google._events_insert(cal, {
        "summary": "Cena", "start": {"date": VIERNES}, "end": {"date": "2026-10-31"},
        "extendedProperties": {"private": {"otra_app": "1"}}})
    ident = _evento(b.db)
    assert sincronizar(b.planes, b.calendario, HOY, zona=ZONA) == {"creados": 2, "cambiados": 0, "borrados": 0}

    eventos.cambiar(b.db, ident, {**BUS, "inicio": "13:15", "nota": "dársena 4"})
    assert sincronizar(b.planes, b.calendario, HOY, zona=ZONA) == {"creados": 0, "cambiados": 1, "borrados": 0}
    (e,) = _propios(b)
    assert e["start"]["dateTime"] == "2026-10-30T13:15:00+01:00" and e["description"] == "dársena 4"

    # a day moved and all day: the same event, now all day
    eventos.cambiar(b.db, ident, {**BUS, "fecha": "2026-10-31", "inicio": None, "fin": None})
    sincronizar(b.planes, b.calendario, HOY, zona=ZONA)
    (e,) = _propios(b)
    assert e["start"].get("date") == "2026-10-31" and not e["start"].get("dateTime")
    assert e["end"].get("date") == "2026-11-01"

    eventos.quitar(b.db, ident)
    assert sincronizar(b.planes, b.calendario, HOY, zona=ZONA) == {"creados": 0, "cambiados": 0, "borrados": 1}
    assert _propios(b) == []
    quedan = {x["id"]: x for x in b.google.de(cal)}
    assert quedan[a_mano["id"]] == a_mano and quedan[a_mano_con_otra_clave["id"]] == a_mano_con_otra_clave
    sesiones = [x for x in quedan.values() if "tridata_sesion" in x.get("extendedProperties", {}).get("private", {})]
    assert [x["extendedProperties"]["private"]["tridata_sesion"] for x in sesiones] == [f"{plan_id}-0"]


def test_nunca_dos_eventos_del_mismo_evento(tmp_path):  # R2: an extra one (a pass cut in the middle) is deleted
    b = Base(tmp_path)
    b.conectar()
    ident = _evento(b.db)
    sincronizar(b.planes, b.calendario, HOY, zona=ZONA)
    (bueno,) = _propios(b)
    copia = {k: v for k, v in bueno.items() if k != "id"}
    b.google._events_insert(b.cal(), copia)
    huerfano = {**copia, "extendedProperties": {"private": {eventos.CLAVE: str(ident + 7)}}}
    b.google._events_insert(b.cal(), huerfano)  # of an event no longer in the app: deleted whatever its day
    assert sincronizar(b.planes, b.calendario, HOY, zona=ZONA) == {"creados": 0, "cambiados": 0, "borrados": 2}
    assert [e["id"] for e in _propios(b)] == [bueno["id"]]


def test_a_google_solo_va_titulo_horas_nota_y_carrera(tmp_path):  # R4 · C-518
    b = Base(tmp_path)
    b.conectar()
    plan_id = b.planes.crear(plan_inventado([]), AHORA_CAL)
    _evento(b.db, titulo="Vuelo Bilbao-Valencia", inicio="15:45", fin="16:55", nota="asiento 12A",
            plan_id=plan_id, carrera="Maratón inventado")
    sincronizar(b.planes, b.calendario, HOY, zona=ZONA)
    (e,) = _propios(b)
    assert set(e) == {"id", "summary", "description", "start", "end", "extendedProperties"}
    assert e["summary"] == "Vuelo Bilbao-Valencia"
    assert e["description"] == "asiento 12A\nCarrera: Maratón inventado"
    assert e["end"] == {"dateTime": "2026-10-30T16:55:00+01:00", "timeZone": ZONA}


def test_google_fallando_el_evento_se_guarda_y_la_pasada_siguiente_lo_sube(tmp_path):  # R5
    b = Base(tmp_path)
    b.conectar()
    b.google.fallo = RuntimeError("Google inventado caído")
    _evento(b.db)
    with pytest.raises((ErrorCalendario, RuntimeError)):
        sincronizar(b.planes, b.calendario, HOY, zona=ZONA)
    assert len(eventos.leer(b.db)) == 1  # saved in the app all the same
    b.google.fallo = None
    assert sincronizar(b.planes, b.calendario, HOY, zona=ZONA)["creados"] == 1
    assert len(_propios(b)) == 1


def test_la_pasada_no_crea_la_tabla(tmp_path):  # the pass only reads: no event table is created by it
    b = Base(tmp_path)
    b.conectar()
    sincronizar(b.planes, b.calendario, HOY, zona=ZONA)
    with sqlite3.connect(b.db) as conn:
        tablas = {t for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "plan_evento" not in tablas


# -- R3 · C-517: the coach, with its fingerprint and the «sí» -----------------------------------------------------------

VUELO = {"accion": "evento_anadir", "dia": VIERNES, "texto": "Vuelo Bilbao-Valencia | asiento 12A",
         "hora": "15:45", "campo": "16:55"}
HUELLA = re.compile(r"Huella: ([0-9a-f]{12})")


@pytest.fixture
def mundo(tmp_path) -> Mundo:
    return Mundo(tmp_path)


def test_el_catalogo_tiene_las_tres_acciones_sin_cifras_ni_nombre():  # R3 · G-38
    assert {"evento_anadir", "evento_cambiar", "evento_quitar"} <= set(catalogo())
    texto = texto_acciones()
    for accion in ("evento_anadir", "evento_cambiar", "evento_quitar"):
        linea = next(x for x in texto.splitlines() if x.startswith(f"- {accion}:"))
        assert "Andrés" not in linea and re.search(r"\d", linea) is None, linea
    assert re.search(r"\d", texto) is None


def test_el_coach_ensena_el_evento_y_lo_guarda_solo_con_el_si(mundo):  # R3 · C-517
    antes = mundo.volcado()
    texto, huella = mundo.preparar(VUELO)
    assert "Vuelo Bilbao-Valencia" in texto and "15:45–16:55" in texto and "vie 30/10" in texto
    assert "asiento 12A" in texto
    assert mundo.volcado() == antes  # preparing writes nothing, not even the table
    assert mundo.preparar(VUELO)[1] == huella
    with patch("tridata.web.calendario.sincronizar", return_value={"creados": 1, "cambiados": 0, "borrados": 0}):
        mundo.token.write_text("{}", encoding="utf-8")
        hecho = mundo.llamar("hacer_cambio", {"papel": "entrenador", "cambio": VUELO, "huella": huella})
    assert hecho.startswith("Hecho"), hecho
    (e,) = eventos.leer(mundo.db)
    assert (e["fecha"], e["titulo"], e["inicio"], e["fin"], e["nota"]) == \
        (VIERNES, "Vuelo Bilbao-Valencia", "15:45", "16:55", "asiento 12A")


def test_el_coach_cambia_y_quita_un_evento(mundo):  # R3
    assert mundo.hacer(VUELO).startswith("Hecho")
    (e,) = eventos.leer(mundo.db)
    cambio = {"accion": "evento_cambiar", "objeto": "vuelo", "hora": "16:00", "campo": "17:10"}
    texto, _ = mundo.preparar(cambio)
    assert "15:45–16:55" in texto and "16:00–17:10" in texto
    assert mundo.hacer(cambio).startswith("Hecho")
    assert (eventos.evento(mundo.db, e["id"])["inicio"], eventos.evento(mundo.db, e["id"])["fin"]) == ("16:00", "17:10")
    assert eventos.evento(mundo.db, e["id"])["nota"] == "asiento 12A"  # not said: kept
    quitar = {"accion": "evento_quitar", "objeto": f"#{e['id']}"}
    assert "Vuelo Bilbao-Valencia" in mundo.preparar(quitar)[0]
    assert mundo.hacer(quitar).startswith("Hecho")
    assert eventos.leer(mundo.db) == []


def test_el_coach_con_fin_antes_que_inicio_no_guarda_nada(mundo):  # R3 · R5
    malo = {**VUELO, "hora": "16:55", "campo": "15:45"}
    texto = mundo.llamar("preparar_cambio", {"cambio": malo})
    assert "Huella" not in texto and "fin" in texto
    assert eventos.leer(mundo.db) == []


def test_cambiado_entre_medias_no_se_hace(mundo):  # R3: the fingerprint of what was shown
    assert mundo.hacer(VUELO).startswith("Hecho")
    (e,) = eventos.leer(mundo.db)
    cambio = {"accion": "evento_quitar", "objeto": "vuelo"}
    _, huella = mundo.preparar(cambio)
    eventos.cambiar(mundo.db, e["id"], {**e, "inicio": "18:00", "fin": "19:00"})  # changed by hand in between
    respuesta = mundo.llamar("hacer_cambio", {"papel": "entrenador", "cambio": cambio, "huella": huella})
    assert not respuesta.startswith("Hecho"), respuesta
    assert len(eventos.leer(mundo.db)) == 1


def test_get_contexto_lleva_los_eventos_de_hoy_a_catorce_dias(mundo):  # R3
    _evento(mundo.db, nota="dársena 4")
    _evento(mundo.db, titulo="Vuelta a casa inventada", fecha="2026-11-20")  # beyond 14 days
    _evento(mundo.db, titulo="Ayer inventado", fecha="2026-10-25")
    antes = mundo.volcado()
    texto = mundo.llamar("get_contexto")
    assert mundo.volcado() == antes
    datos = json.loads(texto.split("\n\n")[-1])
    assert datos["eventos"] == [{"id": 1, "fecha": VIERNES, "dia": "viernes", "titulo": "Bus al aeropuerto",
                                 "inicio": "13:00", "fin": "14:30", "nota": "dársena 4"}]
    assert "evento_anadir" in texto.rsplit("\n\n", 1)[0]  # the instructions, before the data


def test_get_contexto_sin_eventos_no_crea_nada(mundo):  # R3: read only (trap of the 082)
    antes = mundo.volcado()
    texto = mundo.llamar("get_contexto")
    assert mundo.volcado() == antes
    assert "\"eventos\"" not in texto.split("\n\n")[-1]


# -- R1 through the web: the week, and the routes of «⋯ › Añadir evento» --------------------------------------------------

class Web:
    def __init__(self, tmp_path) -> None:
        self.db = tmp_path / "data.sqlite3"
        ajustes = Ajustes(self.db)
        ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000}, desde=DESDE_SIEMPRE)
        semana = {"apartado": 0, "n": 1, "desde": "2026-10-26", "hasta": "2026-11-01", "previsto_s": 14400,
                  "clave": "", "hecho_plan_s": None, "hecho_plan_km": None}
        self.plan_id = Planes(self.db).crear(plan_inventado([SERIES], semanas=[semana]), AHORA_CAL)
        self.cliente = TestClient(crear_app(RegistroComidas(self.db), MagicMock(), ajustes, hoy=lambda: HOY,
                                            objetivos=ObjetivosDia(self.db), ahora=lambda: AHORA_CAL))

    def post(self, ruta: str, **cuerpo):
        return self.cliente.post(ruta, json=cuerpo)

    def viernes(self) -> dict:
        r = self.cliente.get(f"/api/plan/semana/1?id={self.plan_id}")
        assert r.status_code == 200, r.text
        return r.json()["dias"][4]


@pytest.fixture
def web(tmp_path) -> Web:
    return Web(tmp_path)


def test_anadir_evento_desde_la_semana_sale_en_su_dia(web):  # R1 · C-514
    r = web.post("/api/plan/evento/anadir", id=web.plan_id, fecha=VIERNES, titulo="Bus al aeropuerto", inicio="13:00",
                 fin="14:30", nota="", carrera="Maratón inventado")
    assert r.status_code == 200, r.text
    assert r.json()["plan"]["id"] == web.plan_id  # answers like GET /api/plan
    web.post("/api/plan/evento/anadir", id=web.plan_id, fecha=VIERNES, titulo="Vuelo", inicio="08:00", fin="09:10")
    assert web.viernes()["eventos"] == [
        {"id": 2, "titulo": "Vuelo", "inicio": "08:00", "fin": "09:10", "nota": "", "carrera": None},
        {"id": 1, "titulo": "Bus al aeropuerto", "inicio": "13:00", "fin": "14:30", "nota": "",
         "carrera": "Maratón inventado"}]
    lunes = web.cliente.get(f"/api/plan/semana/1?id={web.plan_id}").json()["dias"][0]
    assert lunes["eventos"] == []


def test_cambiar_y_quitar_un_evento_desde_la_semana(web):  # R1 · C-519
    web.post("/api/plan/evento/anadir", id=web.plan_id, fecha=VIERNES, titulo="Bus al aeropuerto", inicio="13:00",
             fin="14:30")
    r = web.post("/api/plan/evento/cambiar", id=web.plan_id, evento=1, fecha=VIERNES, titulo="Bus al aeropuerto",
                 inicio="13:15", fin="14:30", nota="dársena 4", carrera="")
    assert r.status_code == 200, r.text
    (e,) = web.viernes()["eventos"]
    assert (e["inicio"], e["nota"]) == ("13:15", "dársena 4")
    r = web.post("/api/plan/evento/cambiar", id=web.plan_id, evento=1, fecha=VIERNES, titulo="Bus", inicio="",
                 fin="")  # all day
    assert r.status_code == 200 and web.viernes()["eventos"][0]["inicio"] is None
    assert web.post("/api/plan/evento/quitar", id=web.plan_id, evento=1).status_code == 200
    assert web.viernes()["eventos"] == []
    assert web.post("/api/plan/evento/quitar", id=web.plan_id, evento=1).status_code == 404


@pytest.mark.parametrize(("campos", "motivo"), [
    ({"inicio": "14:30", "fin": "13:00"}, "fin"),
    ({"titulo": ""}, "título"),
    ({"carrera": "Carrera que no está"}, "carrera"),
], ids=["fin-antes", "sin-titulo", "carrera-ajena"])
def test_la_web_dice_por_que_no_lo_guarda(web, campos, motivo):  # R5
    cuerpo = {"id": web.plan_id, "fecha": VIERNES, "titulo": "Bus", "inicio": "13:00", "fin": "14:30", **campos}
    r = web.post("/api/plan/evento/anadir", **cuerpo)
    assert r.status_code == 400 and motivo in r.json()["error"], r.text
    assert web.viernes()["eventos"] == []


def test_guardar_un_evento_despierta_al_calendario():  # R2: «al guardar», as every POST of the plan (062)
    for ruta in ("/api/plan/evento/anadir", "/api/plan/evento/cambiar", "/api/plan/evento/quitar"):
        assert despierta("POST", ruta), ruta


def test_el_mcp_dice_como_se_apuntan_los_eventos(mundo):  # R3: without naming the athlete
    from tridata.mcp_server import INSTRUCTIONS
    assert "evento_anadir" in INSTRUCTIONS and "Andrés" not in INSTRUCTIONS
    tools = {t.name: t for t in asyncio.run(mundo.server.list_tools())}
    assert "eventos" in tools["get_contexto"].description and "Andrés" not in tools["get_contexto"].description
    assert "evento_anadir" in tools["preparar_cambio"].description
    assert "Andrés" not in tools["preparar_cambio"].description
