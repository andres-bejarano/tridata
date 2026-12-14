"""Unit 130 (REC-68 of `llevar-plan`, R-405, C-511): how a session of the plan is read in an open week.

`web.plan.lectura(bloques)` gives, for the blocks of one session, its text with the repetitions grouped («20′ suave ·
3 × 8′ a 4:00 (2′ rec) · 20′ suave») and its strip of colours: one stretch per block (each repetition and recovery of a
grouped block too), with its zone and its weight, the time it lasts. GET /api/plan/semana/N brings it per session in
`lectura`, beside `sesiones` and in its order, so the sessions themselves stay as they were. Every value is invented.
"""
from __future__ import annotations

from datetime import date, datetime
from unittest.mock import MagicMock

from starlette.testclient import TestClient

from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas
from tridata.plan import Planes
from tridata.storage import DataStore
from tridata.web import crear_app
from tridata.web.plan import lectura

HOY = date(2026, 10, 21)
AHORA = datetime(2026, 10, 21, 10)


def _textos(leida: dict) -> list[str]:
    return [p["texto"] for p in leida["partes"]]


def _zonas(leida: dict) -> list[str | None]:
    return [t["zona"] for t in leida["tira"]]


def test_las_repeticiones_se_agrupan_y_cada_bloque_tiene_su_zona():  # R3 · R-405, C-511 (criterio portante)
    bloques = ["20′ suave", *["8′ a 4:00", "2′ rec"] * 3, "20′ suave"]
    leida = lectura(bloques)
    assert " · ".join(_textos(leida)) == "20′ suave · 3 × 8′ a 4:00 (2′ rec) · 20′ suave"
    assert [p["grupo"] for p in leida["partes"]] == [False, True, False]
    assert _zonas(leida) == ["z2", "z4", "rec", "z4", "rec", "z4", "rec", "z2"]
    assert [t["s"] for t in leida["tira"]] == [1200, 480, 120, 480, 120, 480, 120, 1200]  # proportional to its time


def test_la_ultima_repeticion_sin_recuperacion_cuenta():  # R3
    leida = lectura(["10' suave", "8' a 4:00", "2' rec", "8' a 4:00", "10' suave"])
    assert _textos(leida) == ["10' suave", "2 × 8' a 4:00 (2' rec)", "10' suave"]


def test_bloques_iguales_seguidos_se_agrupan():  # R3
    assert _textos(lectura(["1000 m a 3:50", "1000 m a 3:50", "1000 m a 3:50"])) == ["3 × 1000 m a 3:50"]


def test_un_bloque_ya_agrupado_se_queda_como_esta_y_su_tira_se_abre():  # R3: what the .md wrote, untouched
    leida = lectura(["20' a 5:45", "4×12' a 4:00 (2' rec)", "10' suave"])
    assert _textos(leida) == ["20' a 5:45", "4×12' a 4:00 (2' rec)", "10' suave"]
    assert [p["grupo"] for p in leida["partes"]] == [False, True, False]
    assert _zonas(leida) == ["z2", *["z4", "rec"] * 4, "z2"]
    assert [t["s"] for t in leida["tira"]][1:3] == [720, 120]


def test_la_zona_sale_del_ritmo():  # R3: a long run by blocks; strides at 3:50
    leida = lectura(["5 km a 5:00", "5 km a 4:30", "5 km a 4:05-4:10", "3 km a 5:00"])
    assert _zonas(leida) == ["z2", "z3", "z4", "z2"]
    assert [t["s"] for t in leida["tira"]] == [1500, 1350, 1238, 900]  # the km at the middle of its pace
    assert _zonas(lectura(['4×15" a 3:50 (1\')']))[:2] == ["z5", "rec"]
    assert _zonas(lectura(["55' a 5:00-6:00"])) == ["z2"]


def test_sin_ritmo_ni_zona_sale_gris_y_otros_deportes_sin_agrupar():  # R5
    leida = lectura(["1h30 en llano", "Fuerza: core 20'"])
    assert _textos(leida) == ["1h30 en llano", "Fuerza: core 20'"]
    assert [p["grupo"] for p in leida["partes"]] == [False, False]
    assert _zonas(leida) == [None, None]  # grey on the strip
    assert [t["s"] for t in leida["tira"]] == [5400, 1200]
    natacion = lectura(["400 m suave", "8×50 m fuerte (15\" rec)", "200 m suave"])
    assert _textos(natacion) == ["400 m suave", "8×50 m fuerte (15\" rec)", "200 m suave"]
    assert lectura([]) == {"partes": [], "tira": []}


def test_la_semana_trae_la_lectura_de_cada_sesion_sin_tocar_las_sesiones(tmp_path):  # R3 · C-512
    db = tmp_path / "data.sqlite3"
    ajustes = Ajustes(db)
    ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000}, desde=DESDE_SIEMPRE)
    store = DataStore(db)
    series = ["20′ suave", *["8′ a 4:00", "2′ rec"] * 3, "20′ suave"]
    Planes(db).crear({
        "nombre": "Plan inventado 130", "apartados": [{"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón inventada", "fecha": "2026-12-06", "objetivo": "3:00",
                      "estado": "pendiente", "principal": True}],
        "semanas": [{"apartado": 0, "n": 1, "desde": "2026-10-19", "hasta": "2026-10-25", "previsto_s": 14400,
                     "clave": "series", "hecho_plan_s": None, "hecho_plan_km": None}],
        "sesiones": [{"apartado": 0, "fecha": "2026-10-22", "titulo": "Series 3×8'", "bloques": series, "clave": True},
                     {"apartado": 0, "fecha": "2026-10-22", "titulo": "Fuerza", "bloques": [], "clave": False}],
        "nutricion": [], "incidencias": [], "notas": []}, AHORA)
    cliente = TestClient(crear_app(RegistroComidas(db), MagicMock(), ajustes, hoy=lambda: HOY,
                                   objetivos=ObjetivosDia(db), store=store, actualizar_garmin=MagicMock(),
                                   ahora=lambda: AHORA))
    jueves = next(d for d in cliente.get("/api/plan/semana/1").json()["dias"] if d["fecha"] == "2026-10-22")
    assert jueves["sesiones"][0] == {"titulo": "Series 3×8'", "bloques": series, "clave": True,  # as before,
                                     "estado": "pendiente", "marcada": False, "nota": None}  # + its state (unit 159)
    assert len(jueves["lectura"]) == 2
    assert " · ".join(p["texto"] for p in jueves["lectura"][0]["partes"]) == (
        "20′ suave · 3 × 8′ a 4:00 (2′ rec) · 20′ suave")
    assert jueves["lectura"][1] == {"partes": [], "tira": []}
    lunes = next(d for d in cliente.get("/api/plan/semana/1").json()["dias"] if d["fecha"] == "2026-10-19")
    assert lunes["lectura"] == []
