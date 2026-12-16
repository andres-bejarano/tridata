"""Unit 167 (REC-85 of `ver-dia-movil`, R-505 · G-88, G-47 · C-640..C-642): the field `ayer` of GET /api/hoy.

`ayer` is `{"fecha": "2026-10-20", "entreno": [...]}` with the training of yesterday (`hoy.entreno`: the commutes
out, kcal None when Garmin gave none, never 0), and None without Garmin data in the app (nothing invented). R7, R8 of
the unit. Every value is invented; Garmin is never called.
"""
from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import MagicMock

from starlette.testclient import TestClient

from tridata.models import Activity
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 10, 21)
AYER = HOY - timedelta(days=1)


def _cliente(tmp_path, *, con_store: bool = True):
    db = tmp_path / "data.sqlite3"
    ajustes = Ajustes(db)
    ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000}, desde=DESDE_SIEMPRE)
    store = DataStore(db) if con_store else None
    app = crear_app(RegistroComidas(db), MagicMock(), ajustes, hoy=lambda: HOY, objetivos=ObjetivosDia(db),
                    store=store, actualizar_garmin=MagicMock())
    return TestClient(app), store


def _actividad(ident, tipo, nombre, minutos, kcal, *, dia=AYER, km=None):
    return Activity(activity_id=ident, activity_date=dia, activity_type=tipo, name=nombre,
                    duration_seconds=minutos * 60, calories=kcal,
                    distance_meters=km * 1000 if km else None)


def test_ayer_la_carrera_sin_la_bici_de_desplazamiento(tmp_path):  # R7 · R-505, G-88, C-640
    cliente, store = _cliente(tmp_path)
    store.save_activities([
        _actividad("ayer-carrera", "running", "Rodaje inventado", 45, 420, km=9),
        _actividad("ayer-bici", "cycling", "Al gimnasio", 25, 160, km=6),
        _actividad("hoy-carrera", "running", "Hoy no es ayer", 30, 300, dia=HOY)])
    ayer = cliente.get("/api/hoy").json()["ayer"]
    assert ayer == {"fecha": "2026-10-20", "entreno": [
        {"actividad_id": "ayer-carrera", "nombre": "Rodaje inventado", "deporte": "Carrera", "minutos": 45,
         "kcal": 420}]}


def test_ayer_dos_entrenos_en_orden(tmp_path):  # R7 · C-640
    cliente, store = _cliente(tmp_path)
    store.save_activities([_actividad("a1", "running", "Rodaje", 45, 420),
                           _actividad("a2", "strength_training", "Fuerza", 50, 300)])
    entreno = cliente.get("/api/hoy").json()["ayer"]["entreno"]
    assert [(e["deporte"], e["minutos"], e["kcal"]) for e in entreno] == [("Carrera", 45, 420), ("Fuerza", 50, 300)]


def test_ayer_sin_entrenos_es_lista_vacia(tmp_path):  # R8 · C-641
    cliente, _ = _cliente(tmp_path)
    assert cliente.get("/api/hoy").json()["ayer"] == {"fecha": "2026-10-20", "entreno": []}


def test_ayer_kcal_que_no_han_llegado_son_none_nunca_cero(tmp_path):  # R8 · G-47, C-642
    cliente, store = _cliente(tmp_path)
    store.save_activities([_actividad("nado", "lap_swimming", "Natación inventada", 40, None)])
    (nado,) = cliente.get("/api/hoy").json()["ayer"]["entreno"]
    assert nado["deporte"] == "Natación" and nado["minutos"] == 40
    assert nado["kcal"] is None


def test_sin_almacen_no_hay_ayer(tmp_path):  # R8: no Garmin data in the app, no invented rest day
    cliente, _ = _cliente(tmp_path, con_store=False)
    h = cliente.get("/api/hoy").json()
    assert "ayer" in h
    assert h["ayer"] is None
