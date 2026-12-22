"""Unit 186 (REC-95 of `apuntar-comida`, G-61, R-575..R-579): several milks in a day, each one in its coffees.

Unit level for the spread (`repartir_leches`, `resumen_dia`) and integration through the MCP server
(`apuntar_leche_cafes`, `get_contexto`) over a temporary SQLite with the clock fixed; the migration of a store with
the milk of before (one per day) is built with the schema of today. Every value is invented; nothing talks to
Anthropic, Garmin or Google.
Plans: `apuntar-comida` R-575, R-576, R-577, R-578, R-579, C-750..C-757.
"""
from __future__ import annotations

import asyncio
import json
import sqlite3
from datetime import date, datetime
from pathlib import Path

import pytest

from tridata.conversaciones.desde_pc import contexto, montar_equipo
from tridata.mcp_server import build_server
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, Alimento, RegistroComidas
from tridata.nutricion.suplementacion import Suplementacion, leer_todo, repartir_leches, resumen_dia
from tridata.storage import DataStore

HOY = date(2026, 10, 26)
AYER = date(2026, 10, 25)
AHORA = datetime(2026, 10, 26, 21, 40)


# -- the spread, pure (R-575, R-577 · G-61) -----------------------------------------------------------------------------

def _cafe(i: int, hora: str, solo: bool = False) -> dict:
    return {"id": i, "que": "cafe", "forma": "doble", "hora": hora, "mg": 100, "solo": solo}


TRES = [_cafe(1, "08:00"), _cafe(2, "11:00"), _cafe(3, "17:00")]


def test_una_leche_con_sus_cafes_va_solo_a_ellos():  # R1 · R-575, C-750 (the load-bearing one)
    soja = {"alimento_id": 10, "nombre": "leche de soja", "ml": 200, "kcal": 66, "cafes": [1, 2]}
    assert repartir_leches([soja], TRES) == {1: 100, 2: 100}


def test_dos_leches_cada_una_en_sus_cafes():  # R2 · R-576, C-751
    soja = {"alimento_id": 10, "nombre": "leche de soja", "ml": 200, "kcal": 66, "cafes": [1, 2]}
    entera = {"alimento_id": 11, "nombre": "leche entera", "ml": 50, "kcal": 32, "cafes": [3]}
    r = resumen_dia(TRES, [soja, entera])
    assert [t["leche_ml"] for t in r["tomas"]] == [100, 100, 50]
    assert (r["leche"]["ml"], r["leche"]["kcal"], r["leche"]["repartida"]) == (250, 98, True)
    assert [(x["nombre"], x["ml"], x["kcal"], x["horas"]) for x in r["leches"]] == [
        ("leche de soja", 200, 66, ["08:00", "11:00"]), ("leche entera", 50, 32, ["17:00"])]


def test_una_leche_sin_cafes_va_a_los_libres():  # R3 · R-577, C-753
    soja = {"alimento_id": 10, "nombre": "leche de soja", "ml": 100, "kcal": 33, "cafes": [1]}
    otra = {"alimento_id": 11, "nombre": "leche", "ml": 150, "kcal": 69, "cafes": None}
    assert repartir_leches([soja, otra], TRES) == {1: 100, 2: 75, 3: 75}


def test_un_cafe_borrado_o_solo_pasa_su_parte_a_los_que_quedan():  # R3 · R-577, C-754
    soja = {"alimento_id": 10, "nombre": "leche de soja", "ml": 200, "kcal": 66, "cafes": [1, 2]}
    assert repartir_leches([soja], [_cafe(1, "08:00"), _cafe(3, "17:00")]) == {1: 200}
    assert repartir_leches([soja], [_cafe(1, "08:00", solo=True), _cafe(2, "11:00")]) == {2: 200}
    r = resumen_dia([_cafe(3, "17:00")], [soja])
    assert r["leche"]["repartida"] is False and r["leches"][0]["repartida"] is False  # «a lo largo del día»
    assert r["leches"][0]["horas"] == [] and r["tomas"][0]["leche_ml"] is None
    assert r["leche"]["kcal"] == 66  # the kcal never change with the spread


def test_una_leche_sola_sin_cafes_es_la_de_siempre():  # R-228: one milk said without coffees, as today
    leche = {"alimento_id": 9, "nombre": "leche de los cafés", "ml": 250, "kcal": 115, "cafes": None}
    r = resumen_dia(TRES[:2] + [_cafe(3, "17:00", solo=True)], [leche])
    assert [t["leche_ml"] for t in r["tomas"]] == [125, 125, None]
    assert r["leche"] == {"alimento_id": 9, "ml": 250, "kcal": 115, "repartida": True}


# -- through the coach of the PC ----------------------------------------------------------------------------------------

class Mundo:
    """Today 1.200 kcal of an invented rice, and coffees at 08:00, 11:00 and 17:00."""

    def __init__(self, tmp_path: Path) -> None:
        self.db = tmp_path / "data.sqlite3"
        Ajustes(self.db).cambiar({"basal_kcal": 1650, "kcal_por_paso": 0.04, "pasos_por_defecto": 9000,
                                  "objetivo_pct": -10}, desde=DESDE_SIEMPRE)
        self.registro = RegistroComidas(self.db)
        self.registro.guardar([Alimento(nombre="arroz inventado", dia=HOY, cantidad=300, unidad="g", kcal=1200)],
                              hoy=HOY, texto="arroz", sin_cambios=True)
        self.store = DataStore(self.db)
        self.equipo = montar_equipo(self.db, store=self.store, token=tmp_path / "google-token.json",
                                    hoy=lambda: HOY, ahora=lambda: AHORA)
        self.server = build_server(self.store, equipo=self.equipo)
        self.cafes = {t["hora"]: t for t in Suplementacion(self.db).apuntar_varias(HOY, [
            {"que": "cafe", "forma": "doble", "hora": h, "mg": 100} for h in ("08:00", "11:00", "17:00")],
            hoy=HOY, ahora=AHORA)}

    def llamar(self, nombre: str, argumentos: dict) -> str:
        resultado = asyncio.run(self.server.call_tool(nombre, argumentos))
        assert not resultado.is_error, resultado
        return "".join(c.text for c in resultado.content)

    def leche(self, **argumentos) -> str:
        return self.llamar("apuntar_leche_cafes", {"papel": "nutricionista", "dia": HOY.isoformat(), **argumentos})

    def sup(self) -> Suplementacion:
        return Suplementacion(self.db)

    def por_hora(self) -> dict[str, float | None]:
        return {t["hora"]: t["leche_ml"] for t in self.sup().resumen(HOY)["tomas"]}

    def alimentos(self) -> list[tuple]:
        return [(a["nombre"], a["cantidad"], a["kcal"]) for a in self.registro.apuntes_del_dia(HOY)]

    def kcal(self) -> float:
        return sum(a["kcal"] or 0 for a in self.registro.apuntes_del_dia(HOY))

    def volcado(self) -> list[str]:
        conn = sqlite3.connect(self.db)
        try:
            return list(conn.iterdump())
        finally:
            conn.close()

    def dia_del_contexto(self) -> dict:
        datos = json.loads(contexto(self.equipo).bloques[-1])
        return next(d for d in datos["dias"] if d["fecha"] == HOY.isoformat())


@pytest.fixture
def mundo(tmp_path) -> Mundo:
    return Mundo(tmp_path)


def _soja(mundo: Mundo, ml: float = 200, kcal: float = 66, cafes: list[str] | None = None) -> str:
    return mundo.leche(nombre="leche de soja", ml=ml, kcal=kcal, cafes=["08:00", "11:00"] if cafes is None else cafes)


def test_apuntar_una_leche_en_sus_cafes(mundo):  # R1 · R-575, C-750
    respuesta = _soja(mundo)
    assert respuesta.startswith("Hecho"), respuesta
    assert "leche de soja" in respuesta and "08:00" in respuesta and "11:00" in respuesta and "+100 ml" in respuesta
    assert mundo.alimentos() == [("arroz inventado", 300, 1200), ("leche de soja", 200, 66)]
    assert mundo.por_hora() == {"08:00": 100, "11:00": 100, "17:00": None}


def test_otra_leche_es_otro_alimento_y_el_mismo_nombre_la_cambia(mundo):  # R2 · R-576, C-751, C-752
    _soja(mundo)
    respuesta = mundo.leche(nombre="leche entera", ml=50, kcal=32, cafes=["17:00"])
    assert respuesta.startswith("Hecho"), respuesta
    assert mundo.alimentos() == [("arroz inventado", 300, 1200), ("leche de soja", 200, 66), ("leche entera", 50, 32)]
    assert mundo.por_hora() == {"08:00": 100, "11:00": 100, "17:00": 50}
    leche = mundo.sup().resumen(HOY)["leche"]
    assert (leche["ml"], leche["kcal"]) == (250, 98)

    respuesta = mundo.leche(nombre="Leche de Sója", ml=240, kcal=79)  # same name, without capitals nor accents
    assert respuesta.startswith("Hecho") and "cambiada" in respuesta, respuesta
    assert [a[0] for a in mundo.alimentos()] == ["arroz inventado", "leche de soja", "leche entera"]  # never a second
    assert mundo.por_hora() == {"08:00": 120, "11:00": 120, "17:00": 50}  # its coffees kept, the whole one untouched
    assert mundo.kcal() == 1200 + 79 + 32


def test_una_leche_sin_cafes_va_a_los_que_no_llevan_otra(mundo):  # R3 · R-577, C-753
    _soja(mundo, ml=100, kcal=33, cafes=["08:00"])
    respuesta = mundo.leche(ml=150, kcal=69)
    assert respuesta.startswith("Hecho"), respuesta
    assert mundo.por_hora() == {"08:00": 100, "11:00": 75, "17:00": 75}


def test_borrar_o_marcar_solo_un_cafe_rehace_el_reparto_de_su_leche(mundo):  # R3 · R-577, C-754
    _soja(mundo)
    kcal = mundo.kcal()
    sup = mundo.sup()
    sup.borrar(mundo.cafes["11:00"]["id"])
    assert mundo.por_hora() == {"08:00": 200, "17:00": None}
    assert mundo.kcal() == kcal
    sup.cambiar(mundo.cafes["08:00"]["id"], {"solo": True})
    r = sup.resumen(HOY)
    assert [t["leche_ml"] for t in r["tomas"]] == [None, None]
    assert r["leche"]["repartida"] is False and r["leche"]["kcal"] == 66  # «a lo largo del día», same kcal


@pytest.mark.parametrize("preparar, cafes, motivo", [
    (None, ["09:00"], "no hay ningún café a las 09:00 ese día"),
    ("dos", ["08:00"], "dos cafés a las 08:00"),
    ("solo", ["17:00"], "solo"),
    ("entera", ["11:00", "17:00"], "ya lleva otra leche"),
    (None, ["25:00"], "hora"),
])
def test_un_cafe_que_no_vale_no_apunta_nada(mundo, preparar, cafes, motivo):  # R4 · R-578, C-755, C-756
    if preparar == "dos":
        mundo.sup().apuntar(HOY, {"que": "cafe", "forma": "expreso", "hora": "08:00", "mg": 60}, hoy=HOY, ahora=AHORA)
    elif preparar == "solo":
        mundo.sup().cambiar(mundo.cafes["17:00"]["id"], {"solo": True})
    elif preparar == "entera":
        mundo.leche(nombre="leche entera", ml=50, kcal=32, cafes=["17:00"])
    antes = mundo.volcado()
    respuesta = _soja(mundo, ml=100, kcal=33, cafes=cafes)
    assert respuesta.startswith("No se ha apuntado la leche"), respuesta
    assert motivo in respuesta
    assert mundo.volcado() == antes  # all or nothing


def test_cambiar_una_leche_a_sus_mismos_cafes_no_es_otra_leche(mundo):  # R2 + R4: its own coffees are not «other»
    _soja(mundo)
    respuesta = _soja(mundo, ml=180, kcal=59, cafes=["11:00"])
    assert respuesta.startswith("Hecho"), respuesta
    assert mundo.por_hora() == {"08:00": None, "11:00": 180, "17:00": None}


def test_el_contexto_trae_cada_leche(mundo):  # R5 · R-579, C-757
    _soja(mundo)
    mundo.leche(nombre="leche entera", ml=50, kcal=32, cafes=["17:00"])
    s = mundo.dia_del_contexto()["suplementacion"]
    assert s["leches"] == [{"nombre": "leche de soja", "ml": 200, "kcal": 66, "cafes": ["08:00", "11:00"]},
                           {"nombre": "leche entera", "ml": 50, "kcal": 32, "cafes": ["17:00"]}]
    assert s["leche"] == {"ml": 250, "kcal": 98, "repartida": True}
    assert [t["leche_ml"] for t in s["tomas"]] == [100, 100, 50]


def test_la_herramienta_acepta_los_cafes(mundo):  # R1: `cafes` optional, by hour
    tools = {t.name: t for t in asyncio.run(mundo.server.list_tools())}
    t = tools["apuntar_leche_cafes"]
    assert "cafes" in t.input_schema["properties"]
    assert set(t.input_schema["required"]) == {"papel", "dia", "ml"}
    assert "cafes" in t.description and "HH:MM" in t.description


# -- R6: the migration of a store with the milk of before -------------------------------------------------------------

_ESQUEMA_DE_HOY = """
CREATE TABLE IF NOT EXISTS toma_suplemento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dia TEXT NOT NULL,
    que TEXT NOT NULL CHECK (que IN ('cafe', 'b12', 'gel', 'sal')),
    forma TEXT,
    gramos REAL,
    fraccion REAL,
    cucharadas REAL,
    hora TEXT,
    mg REAL,
    mg_estimado INTEGER NOT NULL DEFAULT 0,
    solo INTEGER NOT NULL DEFAULT 0,
    dosis TEXT,
    creado TEXT NOT NULL,
    producto TEXT,
    cantidad REAL,
    minuto INTEGER,
    sodio_mg REAL
);
CREATE INDEX IF NOT EXISTS idx_toma_suplemento_dia ON toma_suplemento(dia);
CREATE TABLE IF NOT EXISTS hora_seccion (
    dia TEXT NOT NULL,
    seccion TEXT NOT NULL,
    hora TEXT NOT NULL,
    PRIMARY KEY (dia, seccion)
);
CREATE TABLE IF NOT EXISTS leche_cafes (
    dia TEXT PRIMARY KEY,
    alimento_id INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS producto_suplemento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE COLLATE NOCASE,
    tipo TEXT NOT NULL CHECK (tipo IN ('gel', 'sal')),
    mg_cafeina REAL,
    sodio_mg REAL,
    creado TEXT NOT NULL
);
"""


def _base_de_hoy(db: Path) -> dict[str, int]:
    """A store as it is today: yesterday two coffees (one «solo») and today three, each day with its one milk."""
    registro = RegistroComidas(db)
    leches = {}
    for dia, ml, kcal in ((AYER, 200, 92), (HOY, 300, 138)):
        (a,) = registro.guardar([Alimento(nombre="leche de prueba", dia=dia, cantidad=ml, unidad="ml", kcal=kcal)],
                                hoy=HOY, texto="leche", sin_cambios=False)
        leches[dia.isoformat()] = a["id"]
    with sqlite3.connect(db) as conn:
        conn.executescript(_ESQUEMA_DE_HOY)
        for dia, hora, solo in ((AYER, "09:00", 0), (AYER, "16:00", 1), (HOY, "08:00", 0), (HOY, "11:00", 0),
                                (HOY, "17:00", 0)):
            conn.execute("INSERT INTO toma_suplemento (dia, que, forma, hora, mg, solo, creado) "
                         "VALUES (?, 'cafe', 'doble', ?, 100, ?, '2026-10-20T10:00:00')", (dia.isoformat(), hora, solo))
        for dia, alimento_id in leches.items():
            conn.execute("INSERT INTO leche_cafes (dia, alimento_id) VALUES (?, ?)", (dia, alimento_id))
    return leches


def _volcado(db: Path) -> list[str]:
    conn = sqlite3.connect(db)
    try:
        return list(conn.iterdump())
    finally:
        conn.close()


def test_la_leche_de_antes_pasa_sola_a_la_tabla_nueva(tmp_path):  # R6
    db = tmp_path / "data.sqlite3"
    leches = _base_de_hoy(db)
    antes = _volcado(db)
    tomas_de, _horas, leche_de = leer_todo(db)  # the context reads it before the app migrates, read only
    assert _volcado(db) == antes
    assert [x["alimento_id"] for x in leche_de[HOY.isoformat()]] == [leches[HOY.isoformat()]]

    sup = Suplementacion(db)
    with sqlite3.connect(db) as conn:
        columnas = [c[1] for c in conn.execute("PRAGMA table_info(leche_cafes)")]
        filas = conn.execute("SELECT alimento_id, dia, cafes FROM leche_cafes ORDER BY dia").fetchall()
    assert "cafes" in columnas
    assert filas == [(leches[AYER.isoformat()], AYER.isoformat(), None), (leches[HOY.isoformat()], HOY.isoformat(), None)]
    assert [t["leche_ml"] for t in sup.resumen(AYER)["tomas"]] == [200, None]  # the same spread as before
    assert [t["leche_ml"] for t in sup.resumen(HOY)["tomas"]] == [100, 100, 100]
    assert sup.resumen(HOY)["leche"] == {"alimento_id": leches[HOY.isoformat()], "ml": 300, "kcal": 138,
                                         "repartida": True}
    for dia in (AYER, HOY):  # read before and after migrating: the same day
        assert sup.resumen(dia)["leche"] == resumen_dia(tomas_de[dia.isoformat()], leche_de[dia.isoformat()])["leche"]

    despues = _volcado(db)
    Suplementacion(db)  # a second opening migrates nothing
    assert _volcado(db) == despues


def test_la_migracion_es_todo_o_nada(tmp_path):  # R6: if it fails, the store stays as it was
    db = tmp_path / "data.sqlite3"
    leches = _base_de_hoy(db)
    with sqlite3.connect(db) as conn:  # a broken store: the same food marked on two days
        conn.execute("INSERT INTO leche_cafes (dia, alimento_id) VALUES ('2026-10-24', ?)", (leches[HOY.isoformat()],))
    antes = _volcado(db)
    with pytest.raises(sqlite3.IntegrityError):
        Suplementacion(db)
    assert _volcado(db) == antes
