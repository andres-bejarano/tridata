"""Unit 119: the last leftovers of the plan (REC-60 of `llevar-plan`, R-367..R-369 · C-465..C-468).

R1: Google Calendar uses the sport saved in the session (`plan_sesion.deporte`), and only without one reads the title.
R2: a session added after deleting the last one never takes the event of Google of the deleted one.
R3: the log of a pass of «Garmin manda» that fails says what failed (type and message); nothing is written.
R4: «Bajar .md» gets the incidents of the plan; `plan/markdown.py` never reads `store._db_path`.
R5: the time by hand of a race is `h:mm:ss` or `mm:ss`, else a warning and nothing saved.
R6: «Half Marathon», «Marathon», «10K Run» are run races; «Ironman 70.3», «Half Triathlon» still triathlons.
R7 (portante), R8: a race of the plan and the same one of Ajustes go together on a change of name or date; nothing
is created in Ajustes, and removing or moving a race of the plan does not touch Ajustes.

Google and Garmin are ALWAYS doubled. Every value is invented.
"""
from __future__ import annotations

import inspect
import logging
import sqlite3
from datetime import date, datetime

import pytest
from test_calendario import AHORA, HOY, RODAJE, SERIES, Base, BaseHechos, hecho, plan_inventado
from test_plan_web import Web
from test_sync import HOY_061, PLAN_061, _cliente_061, _sesiones

from tridata.calendario.sincronizar import CLAVE, cuerpo_del_evento, sincronizar
from tridata.nutricion import Ajustes
from tridata.plan import Planes
from tridata.plan import markdown as plan_markdown
from tridata.plan import semanas
from tridata.plan.desde_garmin import Cambios
from tridata.plan.markdown import escribir
from tridata.storage import DataStore
from tridata.sync import SyncService

TIEMPO_MAL = "Pon el tiempo como h:mm:ss o mm:ss"


def _deporte(db, plan_id: int, titulo: str, deporte: str | None) -> None:
    """The sport saved in a session, as «Garmin manda» (unit 113) leaves it."""
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE plan_sesion SET deporte = ? WHERE plan_id = ? AND titulo = ?", (deporte, plan_id, titulo))


# -- R1: the sport saved in the session gives the icon and the comparison with what was done ---------------------------

Z2 = {"apartado": 0, "fecha": "2026-10-28", "titulo": "Z2 60'", "bloques": ["60' en Z2"], "clave": False}


@pytest.mark.parametrize(("deporte", "icono"), [("bici", "🚴"), ("natacion", "🏊"), ("fuerza", "🏋️"),
                                                ("carrera", "🏃")])
def test_el_icono_sale_del_deporte_guardado(deporte, icono):  # R1
    cuerpo = cuerpo_del_evento("1-0", {"fecha": "2026-10-28", "titulo": "Z2 60'", "bloques": ["60' en Z2"],
                                       "deporte": deporte})
    assert cuerpo["summary"] == f"{icono} Z2 60'"


@pytest.mark.parametrize(("titulo", "icono"), [("Rodaje 40'", "🏃"), ("Rodillo 60'", "🚴"), ("Piscina 2000", "🏊")])
def test_sin_deporte_guardado_sale_del_titulo_como_hoy(titulo, icono):  # R1
    for deporte in (None, "otro"):
        cuerpo = cuerpo_del_evento("1-0", {"fecha": "2026-10-28", "titulo": titulo, "bloques": [], "deporte": deporte})
        assert cuerpo["summary"] == f"{icono} {titulo}"


@pytest.mark.parametrize(("deporte", "icono"), [("bici", "🚴"), ("natacion", "🏊")])
def test_una_bici_sin_la_palabra_va_con_su_icono_y_no_la_esconde_una_carrera(tmp_path, deporte, icono):  # R1
    h = BaseHechos(tmp_path)
    plan_id = h.planes.crear(plan_inventado([Z2]), AHORA)
    _deporte(h.db, plan_id, "Z2 60'", deporte)
    h.store.save_activities([hecho("h-tempo", "2026-10-28", "running", 3600, 12000.0, hora="19:00:00")])
    h.conectar()
    h.pasada()
    # a run was done that day, but the session is a ride (or a swim): it stays, with its own icon
    # (unit 159, R-483: a past day without a training of its sport, «No hecha» after the icon)
    assert sorted(e["summary"] for e in h.google.de(h.cal())) == sorted([f"{icono} No hecha · Z2 60'",
                                                                          "🏃 60' · 12,0 km"])


def test_sin_deporte_guardado_la_carrera_hecha_la_sigue_escondiendo(tmp_path):  # R1: as today
    h = BaseHechos(tmp_path)
    h.planes.crear(plan_inventado([Z2]), AHORA)
    h.store.save_activities([hecho("h-tempo", "2026-10-28", "running", 3600, 12000.0, hora="19:00:00")])
    h.conectar()
    h.pasada()
    assert [e["summary"] for e in h.google.de(h.cal())] == ["🏃 60' · 12,0 km"]


# -- R2: a deleted session never leaves its event to the next one ------------------------------------------------------

def _pasada(b: Base) -> dict[str, int]:
    return sincronizar(b.planes, b.calendario, HOY)


def _claves(b: Base) -> dict[str, dict]:
    return {e["extendedProperties"]["private"][CLAVE]: e for e in b.google.de(b.cal())}


def test_borrar_la_ultima_y_anadir_otra_no_hereda_su_evento(tmp_path):  # R2
    b = Base(tmp_path)
    plan_id = b.planes.crear(plan_inventado([SERIES, RODAJE]), AHORA)
    b.conectar()
    assert _pasada(b) == {"creados": 2, "cambiados": 0, "borrados": 0}
    viejo = _claves(b)[f"{plan_id}-1"]["id"]  # the event of RODAJE, the session with the highest `orden`

    rodaje = next(s for s in b.planes.sesiones_reloj(plan_id) if s["titulo"] == RODAJE["titulo"])
    b.planes.borrar_sesion(rodaje["id"], HOY)
    nueva = b.planes.anadir_sesion(plan_id, "2026-10-30", "Rodaje nuevo inventado", ["30' suave"], HOY)

    # the next pass removes the event of the deleted one and creates one for the new one
    assert _pasada(b) == {"creados": 1, "cambiados": 0, "borrados": 1}
    eventos = list(_claves(b).values())
    assert viejo not in [e["id"] for e in eventos]
    assert sorted(e["summary"] for e in eventos) == ["🏃 Rodaje nuevo inventado", "🏃 Series 4×12' a 4:00"]
    assert b.planes.sesion(nueva)["titulo"] == "Rodaje nuevo inventado"
    assert viejo not in b.calendario.eventos_guardados().values()
    assert _pasada(b) == {"creados": 0, "cambiados": 0, "borrados": 0}


def test_lo_que_anade_garmin_tampoco_hereda_el_evento_de_una_borrada(tmp_path):  # R2: «Garmin manda» adds at the end
    b = Base(tmp_path)
    plan_id = b.planes.crear(plan_inventado([SERIES, RODAJE]), AHORA)
    b.conectar()
    _pasada(b)
    viejo = _claves(b)[f"{plan_id}-1"]["id"]
    rodaje = next(s for s in b.planes.sesiones_reloj(plan_id) if s["titulo"] == RODAJE["titulo"])
    b.planes.borrar_sesion(rodaje["id"], HOY)
    b.planes.aplicar_garmin(plan_id, Cambios(anadir=[{"fecha": "2026-10-31", "titulo": "Entreno inventado de Garmin",
                                                      "bloques": ["45' suave"], "deporte": "carrera"}]))
    assert _pasada(b) == {"creados": 1, "cambiados": 0, "borrados": 1}
    assert viejo not in [e["id"] for e in b.google.de(b.cal())]


def test_una_base_de_antes_abre_igual_y_sigue_numerando(tmp_path):  # R2: the change of the base is only additive
    db = tmp_path / "data.sqlite3"
    planes = Planes(db)
    plan_id = planes.crear(plan_inventado([SERIES, RODAJE]), AHORA)
    antes = planes.leer(plan_id)
    otra = Planes(db)  # opened again: nothing is redone
    assert otra.leer(plan_id) == antes
    nueva = otra.anadir_sesion(plan_id, "2026-10-30", "Rodaje nuevo inventado", [], HOY)
    with sqlite3.connect(db) as conn:
        ordenes = [f[0] for f in conn.execute("SELECT orden FROM plan_sesion WHERE plan_id = ? ORDER BY orden",
                                              (plan_id,))]
    assert ordenes == [0, 1, 2] and otra.sesion(nueva) is not None


# -- R3: the log says what failed ----------------------------------------------------------------------------------------

def test_si_garmin_falla_a_mitad_no_se_escribe_nada_y_el_registro_dice_que(tmp_path, caplog):  # R3
    store = DataStore(tmp_path / "t.db")
    Planes(store.db_path).crear(PLAN_061, datetime(2026, 10, 20, 9))
    antes = _sesiones(store)
    client = _cliente_061(falla_detalle=RuntimeError("Garmin no contesta inventado"))
    with caplog.at_level(logging.WARNING, logger="tridata.sync"):
        SyncService(client, store).sync(since=HOY_061, until=HOY_061, revalidate_days=0)
    assert _sesiones(store) == antes  # the whole pass is dropped, as before
    avisos = [r.getMessage() for r in caplog.records if "plan" in r.getMessage()]
    assert any("RuntimeError" in m and "Garmin no contesta inventado" in m for m in avisos), avisos


# -- R4: «Bajar .md» gets the incidents --------------------------------------------------------------------------------

def test_markdown_no_lee_el_atributo_privado_del_store():  # R4
    assert "_db_path" not in inspect.getsource(plan_markdown)


def test_con_las_incidencias_dadas_el_md_es_el_mismo(tmp_path):  # R4
    db = tmp_path / "data.sqlite3"
    planes = Planes(db)
    plan_id = planes.crear(plan_inventado([SERIES], incidencias=[
        {"apartado": 0, "fecha": "2026-10-20", "texto": "Molestia inventada"}]), AHORA)
    planes.abrir_incidencia(plan_id, "tobillo", "derecho", date(2026, 10, 22), "torcedura inventada", AHORA)
    con_store = escribir(planes.leer(plan_id), DataStore(db), HOY)
    assert "  - Estado: abierta" in con_store
    assert escribir(planes.leer(plan_id), None, HOY, planes.incidencias(plan_id)) == con_store


def test_bajar_md_le_pasa_las_incidencias_del_plan(tmp_path, monkeypatch):  # R4
    web = Web(tmp_path)
    planes = Planes(web.db)
    plan_id = planes.crear(plan_inventado([SERIES]), AHORA)
    planes.abrir_incidencia(plan_id, "gemelo", None, date(2026, 10, 20), "carga inventada", AHORA)
    llamadas: list[tuple] = []
    real = plan_markdown.escribir

    def espia(*args, **kwargs):
        llamadas.append((args, kwargs))
        return real(*args, **kwargs)

    monkeypatch.setattr("tridata.web.plan.escribir", espia)
    r = web.cliente.get(f"/api/plan/{plan_id}.md")
    assert r.status_code == 200 and "  - Estado: abierta" in r.text
    (args, kwargs), = llamadas
    dadas = kwargs.get("incidencias", args[3] if len(args) > 3 else None)
    assert dadas == planes.incidencias(plan_id)


# -- R5: the time by hand is a time ---------------------------------------------------------------------------------------

def _con_carrera(tmp_path) -> tuple[Planes, int]:
    planes = Planes(tmp_path / "data.sqlite3")
    return planes, planes.crear(plan_inventado([]), AHORA)


@pytest.mark.parametrize("tiempo", ["3:12:40", "42:10", " 1:05:00 ", "0:59", ""])
def test_un_tiempo_valido_o_vacio_se_guarda(tmp_path, tiempo):  # R5
    planes, plan_id = _con_carrera(tmp_path)
    planes.editar_carrera(plan_id, "Maratón inventado", {"resultado": tiempo})
    carrera = planes.leer(plan_id)["carreras"][0]
    assert carrera.get("resultado") == (tiempo.strip() or None)


@pytest.mark.parametrize("tiempo", ["abc", "3h12", "99:99", "3:60:00", "1:2:3", "12", "3:12:40:00", "-1:00"])
def test_un_tiempo_que_no_es_un_tiempo_avisa_y_no_guarda(tmp_path, tiempo):  # R5
    planes, plan_id = _con_carrera(tmp_path)
    planes.editar_carrera(plan_id, "Maratón inventado", {"resultado": "3:10:00"})
    antes = planes.leer(plan_id)
    with pytest.raises(ValueError, match=TIEMPO_MAL):
        planes.editar_carrera(plan_id, "Maratón inventado", {"resultado": tiempo, "objetivo": "otro inventado"})
    assert planes.leer(plan_id) == antes


def test_la_web_avisa_del_tiempo_mal_puesto(tmp_path):  # R5, through POST /api/plan/carrera
    web = Web(tmp_path)
    plan_id = Planes(web.db).crear(plan_inventado([]), AHORA)
    r = web.cliente.post("/api/plan/carrera", json={"id": plan_id, "carrera": "Maratón inventado", "tiempo": "abc"})
    assert r.status_code == 400 and TIEMPO_MAL in r.json()["error"]
    r = web.cliente.post("/api/plan/carrera", json={"id": plan_id, "carrera": "Maratón inventado",
                                                     "tiempo": "3:12:40"})
    assert r.status_code == 200 and r.json()["plan"]["carreras"][0]["estado"] == "✅ 3:12:40"


# -- R6: the names in English -----------------------------------------------------------------------------------------

def _actividad(tipo: str, km: float, minutos: float) -> dict:
    return {"activity_type": tipo, "distance_meters": km * 1000, "duration_seconds": minutos * 60}


CORRER = _actividad("running", 21.1, 90)
LARGA = _actividad("running", 42.2, 190)
DIEZ = _actividad("running", 10.0, 40)
BICI = _actividad("cycling", 90.0, 160)
NADO = _actividad("open_water_swimming", 1.9, 35)


@pytest.mark.parametrize(("nombre", "actividades", "km"), [
    ("Half Marathon inventado", [CORRER, BICI], 21.1),
    ("Marathon inventado", [LARGA, BICI], 42.2),
    ("10K Run inventado", [DIEZ, BICI], 10.0),
    ("Media maratón inventada", [CORRER, BICI], 21.1),
])
def test_las_carreras_a_pie_en_ingles_son_a_pie(nombre, actividades, km):  # R6
    assert semanas._de_garmin(nombre, actividades)["km"] == km


@pytest.mark.parametrize(("nombre", "actividades", "km"), [
    ("Ironman 70.3 inventado", [NADO, BICI, CORRER], 113.0),
    ("Half Triathlon inventado", [NADO, BICI, CORRER], 113.0),
    ("Triatlón inventado", [NADO, BICI, CORRER], 113.0),
])
def test_los_triatlones_siguen_siendo_triatlones(nombre, actividades, km):  # R6
    assert semanas._de_garmin(nombre, actividades)["km"] == km


# -- R7 (portante), R8: the races of the plan and of Ajustes together -----------------------------------------------------

def _juntas(tmp_path, carreras: list[tuple[str, str]],
            en_ajustes: list[tuple[str, str, int]]) -> tuple[Planes, Ajustes, int]:
    db = tmp_path / "data.sqlite3"
    planes, ajustes = Planes(db), Ajustes(db)
    plan = plan_inventado([], carreras=[{"apartado": 0, "nombre": n, "fecha": f, "objetivo": "acabar",
                                         "estado": "pendiente", "principal": i == 0}
                                        for i, (n, f) in enumerate(carreras)])
    plan_id = planes.crear(plan, AHORA)
    for nombre, fecha, dias in en_ajustes:
        ajustes.anadir_carrera(nombre, fecha, dias)
    return planes, ajustes, plan_id


def _de_ajustes(ajustes: Ajustes) -> list[tuple[str, str, int]]:
    return sorted((c.nombre, c.fecha.isoformat(), c.dias_mantenimiento) for c in ajustes.carreras())


def test_cambiar_la_fecha_en_el_plan_la_cambia_en_ajustes(tmp_path):  # R7 · C-465 (portante)
    planes, ajustes, plan_id = _juntas(tmp_path, [("Maratón de Valencia", "2026-12-06")],
                                       [("maratón de valencia", "2026-12-06", 3), ("Otra inventada", "2027-03-01", 2)])
    assert planes.editar_carrera(plan_id, "Maratón de Valencia", {"fecha": "2026-12-07"}) is True
    assert _de_ajustes(ajustes) == [("Otra inventada", "2027-03-01", 2), ("maratón de valencia", "2026-12-07", 3)]
    # and back
    assert planes.editar_carrera(plan_id, "Maratón de Valencia", {"fecha": "2026-12-06"}) is True
    assert _de_ajustes(ajustes) == [("Otra inventada", "2027-03-01", 2), ("maratón de valencia", "2026-12-06", 3)]


def test_renombrarla_en_el_plan_la_renombra_en_ajustes(tmp_path):  # R7 · C-466
    planes, ajustes, plan_id = _juntas(tmp_path, [("Behobia", "2026-11-08")], [("BEHOBIA", "2026-11-08", 2)])
    assert planes.editar_carrera(plan_id, "Behobia", {"nombre": "Behobia-San Sebastián", "fecha": "2026-11-08",
                                                      "objetivo": "1:25"}) is True
    assert _de_ajustes(ajustes) == [("Behobia-San Sebastián", "2026-11-08", 2)]


def test_sin_mirar_acentos_ni_mayusculas_pero_si_la_fecha(tmp_path):  # R7: the same name and the date it had
    planes, ajustes, plan_id = _juntas(tmp_path, [("Maraton de Valencia", "2026-12-06")],
                                       [("MARATÓN DE  VALENCIA", "2026-12-06", 3), ("Maratón de Valencia", "2025-12-07", 4)])
    assert planes.editar_carrera(plan_id, "Maraton de Valencia", {"fecha": "2026-12-05"}) is True
    assert _de_ajustes(ajustes) == [("MARATÓN DE  VALENCIA", "2026-12-05", 3), ("Maratón de Valencia", "2025-12-07", 4)]


def test_solo_el_objetivo_o_el_tiempo_no_tocan_ajustes(tmp_path):  # R7: only the name or the date
    planes, ajustes, plan_id = _juntas(tmp_path, [("Maratón de Valencia", "2026-12-06")],
                                       [("maratón de valencia", "2026-12-06", 3)])
    assert planes.editar_carrera(plan_id, "Maratón de Valencia",
                                 {"nombre": "Maratón de Valencia", "fecha": "2026-12-06", "objetivo": "2:59"}) is False
    assert _de_ajustes(ajustes) == [("maratón de valencia", "2026-12-06", 3)]


def test_sin_fecha_en_el_plan_ajustes_se_queda_con_la_suya(tmp_path):  # R7: Ajustes always has a date
    planes, ajustes, plan_id = _juntas(tmp_path, [("Maratón de Valencia", "2026-12-06")],
                                       [("maratón de valencia", "2026-12-06", 3)])
    assert planes.editar_carrera(plan_id, "Maratón de Valencia", {"fecha": ""}) is False
    assert _de_ajustes(ajustes) == [("maratón de valencia", "2026-12-06", 3)]


def test_si_no_esta_en_ajustes_no_se_crea(tmp_path):  # R8 · C-467
    planes, ajustes, plan_id = _juntas(tmp_path, [("Maratón inventado", "2026-12-06"),
                                                  ("San Silvestre inventada", "2026-12-31")],
                                       [("Maratón inventado", "2026-12-06", 3)])
    assert planes.editar_carrera(plan_id, "San Silvestre inventada", {"fecha": "2026-12-30"}) is False
    assert _de_ajustes(ajustes) == [("Maratón inventado", "2026-12-06", 3)]
    assert planes.leer(plan_id)["carreras"][1]["fecha"] == "2026-12-30"


def test_una_base_sin_ajustes_edita_el_plan_igual(tmp_path):  # R8: the plans alone, no table of Ajustes
    planes = Planes(tmp_path / "data.sqlite3")
    plan_id = planes.crear(plan_inventado([]), AHORA)
    assert planes.editar_carrera(plan_id, "Maratón inventado", {"fecha": "2026-12-07"}) is False
    assert planes.leer(plan_id)["carreras"][0]["fecha"] == "2026-12-07"


def test_quitarla_o_pasarla_a_otro_plan_no_toca_ajustes(tmp_path):  # R8 · C-468
    planes, ajustes, plan_id = _juntas(tmp_path, [("Maratón de Valencia", "2026-12-06"),
                                                  ("Behobia", "2026-11-08")],
                                       [("maratón de valencia", "2026-12-06", 3), ("Behobia", "2026-11-08", 2)])
    otro = planes.nuevo("Otro plan inventado", {"nombre": "Otra inventada", "fecha": "2027-04-01",
                                                "objetivo": ""}, AHORA)
    planes.quitar_carrera(plan_id, "Maratón de Valencia")
    planes.mover_carrera(plan_id, "Behobia", otro)
    assert _de_ajustes(ajustes) == [("Behobia", "2026-11-08", 2), ("maratón de valencia", "2026-12-06", 3)]


def test_el_aviso_de_guardado_dice_que_tambien_cambio_en_ajustes(tmp_path):  # R7 · C-465, through the web
    web = Web(tmp_path)
    planes, ajustes = Planes(web.db), Ajustes(web.db)
    plan_id = planes.crear(plan_inventado([], carreras=[
        {"apartado": 0, "nombre": "Maratón de Valencia", "fecha": "2026-12-06", "objetivo": "3:05",
         "estado": "pendiente", "principal": True},
        {"apartado": 0, "nombre": "San Silvestre inventada", "fecha": "2026-12-31", "objetivo": "",
         "estado": "pendiente", "principal": False}]), AHORA)
    ajustes.anadir_carrera("maratón de valencia", "2026-12-06", 3)
    r = web.cliente.post("/api/plan/carrera", json={"id": plan_id, "carrera": "Maratón de Valencia",
                                                     "nombre": "Maratón de Valencia", "fecha": "2026-12-07",
                                                     "objetivo": "3:05", "tiempo": ""})
    assert r.status_code == 200, r.text
    assert "Ajustes" in r.json()["aviso"]
    assert r.json()["plan"]["carreras"][0]["fecha"] == "2026-12-07"
    assert _de_ajustes(ajustes) == [("maratón de valencia", "2026-12-07", 3)]
    # one that is not in Ajustes: no word of it
    r = web.cliente.post("/api/plan/carrera", json={"id": plan_id, "carrera": "San Silvestre inventada",
                                                     "fecha": "2026-12-30"})
    assert r.status_code == 200 and "aviso" not in r.json()


def test_plan_js_ensena_el_aviso_de_la_carrera():  # R7: the screen shows the warning of the answer
    from pathlib import Path

    import tridata.web as web_pkg

    js = (Path(web_pkg.__file__).parent / "static" / "plan.js").read_text(encoding="utf-8")
    trozo = js[js.index("function formCarrera"):js.index("function accionesCarrera")]
    assert "datos.aviso" in trozo
