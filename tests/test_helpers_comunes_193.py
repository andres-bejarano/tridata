"""Unit 193: the pieces of Python that were copied live in one place, and nothing behaves differently.

R1 only `conexion.py` defines `_connect`; R2 each of the 18 classes opens the base exactly as before (rows by name and
foreign keys); R3 it saves, undoes and closes; R4 only `web/comun.py` reads the body of a request and defines the
answer of an error, and the answers are the same byte by byte; R5 one `recientes` for the web and the coach; R6
`nutricion/cafeina.py` does not open the base. The tests that read the code fail before the unit; the ones of
behaviour pass before and after it. Garmin, Google and Strava are never called. Every value is invented.
"""
from __future__ import annotations

import ast
import json
import sqlite3
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from starlette.testclient import TestClient

from tridata.calendario import Calendario
from tridata.conversaciones import Conversaciones
from tridata.conversaciones.medicos import Medicos
from tridata.fuerza import Fuerza
from tridata.models import Activity
from tridata.movimiento import ClasesBici
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, Cierres, ObjetivosDia, Recetario, RegistroComidas, RegistroPeso
from tridata.nutricion.asistente import Tarjetas
from tridata.nutricion.cafeina import cafeina_por_dia
from tridata.nutricion.importar_deficit import Importaciones
from tridata.nutricion.suplementacion import Suplementacion
from tridata.plan import Planes
from tridata.storage import DataStore
from tridata.umbral import Propuestas
from tridata.web import crear_app
from tridata.zapatillas import Zapatillas

SRC = Path(__file__).resolve().parents[1] / "src" / "tridata"
WEB = SRC / "web"
HOY = date(2026, 3, 10)
AHORA = datetime(2026, 3, 10, 12, 0)

# the class, how it is made, whether its rows go by name, whether it watches the keys between tables (as of f58a827)
CLASES: list[tuple[type, Callable[[Path], Any], bool, bool]] = [
    (DataStore, DataStore, False, False),
    (Calendario, lambda db: Calendario(db, db.parent / "token.json", None), False, False),
    (Conversaciones, Conversaciones, True, True),
    (Fuerza, Fuerza, True, True),
    (Propuestas, Propuestas, True, False),
    (Zapatillas, Zapatillas, True, False),
    (ClasesBici, ClasesBici, True, False),
    (Planes, Planes, True, False),
    (Medicos, lambda db: Medicos(db, None), True, False),
    (ObjetivosDia, ObjetivosDia, True, False),
    (Cierres, Cierres, True, False),
    (RegistroComidas, RegistroComidas, True, False),
    (Recetario, Recetario, True, False),
    (Suplementacion, Suplementacion, True, False),
    (Ajustes, Ajustes, True, False),
    (Importaciones, Importaciones, True, False),
    (RegistroPeso, RegistroPeso, True, False),
    (Tarjetas, Tarjetas, True, False),
]
CADA_CLASE = pytest.mark.parametrize(("clase", "crear", "filas", "claves"), CLASES, ids=[c[0].__name__ for c in CLASES])


@pytest.fixture(autouse=True)
def _sin_servicios(monkeypatch):
    monkeypatch.delenv("TRIDATA_GOOGLE_CLIENTE", raising=False)
    monkeypatch.delenv("TRIDATA_STRAVA_CLIENTE", raising=False)


def _arbol(fichero: Path) -> ast.Module:
    return ast.parse(fichero.read_text(encoding="utf-8"))


def _funciones(fichero: Path) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    return [n for n in ast.walk(_arbol(fichero)) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)]


# -- R1 --------------------------------------------------------------------------------------------------------------------

def test_solo_conexion_define_connect():  # R1
    definen = [f.relative_to(SRC).as_posix() for f in sorted(SRC.rglob("*.py"))
               for n in _funciones(f) if n.name == "_connect"]
    assert definen == ["conexion.py"]


def test_las_18_clases_heredan_el_mismo_connect():  # R1
    assert len({c[0] for c in CLASES}) == 18
    assert [c[0].__name__ for c in CLASES if "_connect" in vars(c[0])] == []
    assert len({c[0]._connect for c in CLASES}) == 1


# -- R2 --------------------------------------------------------------------------------------------------------------------

def test_son_14_2_y_2():  # R2
    assert sum(f and not c for _, _, f, c in CLASES) == 14
    assert sum(f and c for _, _, f, c in CLASES) == 2
    assert sum(not f and not c for _, _, f, c in CLASES) == 2


@CADA_CLASE
def test_cada_clase_abre_la_base_como_siempre(tmp_path, clase, crear, filas, claves):  # R2
    db = tmp_path / "data.sqlite3"
    repo = crear(db)
    assert type(repo) is clase
    with repo._connect() as conn:
        assert conn.row_factory is (sqlite3.Row if filas else None), f"R2: filas por nombre de {clase.__name__}"
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == int(claves), (
            f"R2: claves entre tablas de {clase.__name__}")
        # and what no class ever set: the wait for a locked base, the transactions and the file
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
        assert conn.isolation_level == ""
        assert Path(conn.execute("PRAGMA database_list").fetchone()[2]) == db


# -- R3 --------------------------------------------------------------------------------------------------------------------

def _cerrada(conn: sqlite3.Connection) -> bool:
    try:
        conn.execute("SELECT 1")
    except sqlite3.ProgrammingError:
        return True
    return False


def _guardado(db: Path) -> list[int]:
    conn = sqlite3.connect(db)
    try:
        return [f[0] for f in conn.execute("SELECT n FROM prueba_193 ORDER BY n")]
    finally:
        conn.close()


@CADA_CLASE
def test_guarda_deshace_y_cierra(tmp_path, clase, crear, filas, claves):  # R3
    db = tmp_path / "data.sqlite3"
    repo = crear(db)
    with repo._connect() as conn:
        conn.execute("CREATE TABLE prueba_193 (n INTEGER)")
        conn.execute("INSERT INTO prueba_193 VALUES (1)")
    assert _cerrada(conn)
    assert _guardado(db) == [1]
    with pytest.raises(RuntimeError, match="a mitad"):
        with repo._connect() as conn:
            conn.execute("INSERT INTO prueba_193 VALUES (2)")
            raise RuntimeError("a mitad")
    assert _cerrada(conn)
    assert _guardado(db) == [1]


# -- R4 --------------------------------------------------------------------------------------------------------------------

def _es_respuesta_de_error(funcion: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """A function named so, or whose only line answers `JSONResponse({"error": ...}, ...)`."""
    if funcion.name.strip("_") == "error":
        return True
    ultima = funcion.body[-1]
    return (len(funcion.body) == 1 and isinstance(ultima, ast.Return) and isinstance(ultima.value, ast.Call)
            and isinstance(ultima.value.func, ast.Name) and ultima.value.func.id == "JSONResponse"
            and bool(ultima.value.args) and isinstance(ultima.value.args[0], ast.Dict)
            and any(isinstance(k, ast.Constant) and k.value == "error" for k in ultima.value.args[0].keys))


def test_solo_comun_lee_el_cuerpo_de_una_peticion():  # R4
    leen = {f.name for f in WEB.glob("*.py") for n in ast.walk(_arbol(f))
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr in ("json", "body", "form", "stream")
            and isinstance(n.func.value, ast.Name) and n.func.value.id == "request"}
    assert leen == {"comun.py"}


def test_solo_comun_define_la_respuesta_de_error():  # R4
    assert {f.name for f in WEB.glob("*.py") for n in _funciones(f) if _es_respuesta_de_error(n)} == {"comun.py"}


@pytest.fixture
def cliente(tmp_path) -> TestClient:
    db = tmp_path / "data.sqlite3"
    ajustes = Ajustes(db)
    ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000}, desde=DESDE_SIEMPRE)
    return TestClient(crear_app(RegistroComidas(db), None, ajustes, hoy=lambda: HOY, ahora=lambda: AHORA,
                                store=DataStore(db)))


def _es_error(r: Any, estado: int, datos: dict[str, Any]) -> None:
    """The whole answer: its code, its headers and its bytes (the order of the keys too)."""
    cuerpo = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).encode()
    assert (r.status_code, r.content) == (estado, cuerpo)
    assert r.headers["content-type"] == "application/json"
    assert r.headers["content-length"] == str(len(cuerpo))


NO_ES_UN_OBJETO = {"vacio": b"", "mal_escrito": b'{"km": ', "no_utf8": b'{"km": "\xff"}', "lista": b"[]",
                   "lista_con_objeto": b'[{"km": 3}]', "numero": b"3", "nulo": b"null", "texto": b'"km"',
                   "cierto": b"true"}
RUTAS_CON_CUERPO = {
    "/api/zapatillas": "Di el nombre, los km, el tope y para qué la usas.",
    "/api/zapatillas/z1": "Di los km o el tope de la zapatilla, una cosa cada vez.",
    "/api/zapatillas/carrera/a1": "Di con qué zapatilla corriste.",
    "/api/fuerza/sesion": "Manda {dia, ejercicios}.",
    "/api/actividad/a1/clase": "Di si fue «entreno» o «desplazamiento».",
    "/api/recetas": "Lo enviado no se entiende: no se ha guardado nada.",
}


@pytest.mark.parametrize("cuerpo", NO_ES_UN_OBJETO.values(), ids=NO_ES_UN_OBJETO.keys())
@pytest.mark.parametrize("ruta", RUTAS_CON_CUERPO)
def test_un_cuerpo_que_no_es_un_objeto_se_rechaza_igual(cliente, ruta, cuerpo):  # R4
    r = cliente.post(ruta, content=cuerpo, headers={"content-type": "application/json"})
    _es_error(r, 400, {"error": RUTAS_CON_CUERPO[ruta]})


def test_un_objeto_vacio_o_que_no_vale_se_rechaza_igual(cliente):  # R4
    una_cosa = {"error": RUTAS_CON_CUERPO["/api/zapatillas/z1"]}
    _es_error(cliente.post("/api/zapatillas/z1", json={}), 400, una_cosa)
    _es_error(cliente.post("/api/zapatillas/z1", json={"km": 1, "tope": 2}), 400, una_cosa)
    _es_error(cliente.post("/api/zapatillas/z1", json={"activar": 1}), 400, una_cosa)
    _es_error(cliente.post("/api/zapatillas/z1", json={"retirar": 1}), 400, una_cosa)
    _es_error(cliente.post("/api/zapatillas/z1", json={"activar": True}), 404,
              {"error": "Esa zapatilla no está entre las retiradas."})
    _es_error(cliente.post("/api/zapatillas/z1", json={"tope": 700}), 404,
              {"error": "Esa zapatilla no está entre las que tienes en activo."})
    _es_error(cliente.post("/api/zapatillas/carrera/a1", json={}), 400,
              {"error": RUTAS_CON_CUERPO["/api/zapatillas/carrera/a1"]})
    sin_carrera = {"error": "Esa carrera no está entre las contadas aquí."}
    _es_error(cliente.post("/api/zapatillas/carrera/a1", json={"zapatilla": "z1"}), 404, sin_carrera)
    _es_error(cliente.get("/api/zapatillas/carrera/a1"), 404, sin_carrera)
    _es_error(cliente.post("/api/actividad/a1/clase", json={}), 400,
              {"error": RUTAS_CON_CUERPO["/api/actividad/a1/clase"]})


def test_los_errores_con_datos_de_mas_salen_igual(cliente):  # R4: the extras after the text, in their order
    r = cliente.post("/api/fuerza/sesion", json={"dia": HOY.isoformat(), "ejercicios": [
        {"nombre": "Sentadilla", "series": [{"reps": 5, "kg": 60}]}, {"nombre": ""}]})
    assert r.status_code == 400
    assert list(r.json()) == ["error", "indice"] and r.json()["indice"] == 1
    _es_error(r, 400, r.json())
    receta = {"nombre": "Lentejas inventadas", "peso_cocido_g": 1000,
              "ingredientes": [{"nombre": "Lentejas", "cantidad": 300, "kcal": 1000}]}
    primera = cliente.post("/api/recetas", json=receta)
    assert primera.status_code == 200, primera.text
    r = cliente.post("/api/recetas", json=receta)
    assert r.status_code == 409
    assert list(r.json()) == ["error", "otra_tanda", "receta_id"] and r.json()["otra_tanda"] is True
    _es_error(r, 409, r.json())


def test_los_errores_de_escritorio_y_de_fuerza_salen_igual(cliente):  # R4
    _es_error(cliente.get("/api/escritorio/sesion/a1?desde=x"), 400, {"error": "La ventana va en segundos."})
    _es_error(cliente.get("/api/escritorio/sesion/a1"), 404, {"error": "Esa sesión no está."})
    _es_error(cliente.get("/api/escritorio/sesion/a1/tramo"), 400,
              {"error": "Falta dónde empieza o acaba el tramo."})
    _es_error(cliente.get("/api/fuerza/ejercicio"), 400, {"error": "Di el nombre del ejercicio."})
    _es_error(cliente.get("/api/fuerza/ejercicio?nombre=Remo"), 404,
              {"error": "Aún no has apuntado nada de fuerza."})
    _es_error(cliente.get("/api/fuerza/ultima?antes=ayer"), 400,
              {"error": "La fecha «ayer» no se entiende: escríbela AAAA-MM-DD."})


# -- R5 --------------------------------------------------------------------------------------------------------------------

def _con_actividades(db: Path) -> DataStore:
    store = DataStore(db)
    store.save_activities([
        Activity(activity_id=f"a{dias}", activity_date=HOY - timedelta(days=dias), activity_type="running",
                 name="Carrera inventada", duration_seconds=1800) for dias in (-1, 0, 1, 7, 14, 15)])
    return store


def _recientes_de_la_web(db: Path, store: DataStore | None) -> list[dict]:
    from tridata.web.pantalla import Pantalla

    ajustes, pesos, objetivos, registro = Ajustes(db), RegistroPeso(db), ObjetivosDia(db), RegistroComidas(db)
    pantalla = Pantalla(registro=registro, pesos=pesos, ajustes=ajustes, objetivos=objetivos, store=store,
                        recetario=Recetario(db), suplementacion=Suplementacion(db), planes=Planes(db),
                        cierres=Cierres(db, ajustes=ajustes, pesos=pesos, objetivos=objetivos, registro=registro),
                        zapatillas=Zapatillas(db), hoy=lambda: HOY, ahora=lambda: AHORA)
    return pantalla.recientes()


def _recientes_del_coach(db: Path, store: DataStore | None) -> list[dict]:
    from tridata.conversaciones.desde_pc import montar_equipo

    return list(montar_equipo(db, store=store, hoy=lambda: HOY, ahora=lambda: AHORA).asistente.recientes())


@pytest.mark.parametrize("de", [_recientes_de_la_web, _recientes_del_coach], ids=["web", "coach"])
def test_recientes_son_los_14_dias_de_antes_de_hoy(tmp_path, de):  # R5
    db = tmp_path / "data.sqlite3"
    assert de(db, None) == []  # without Garmin
    assert [a["activity_id"] for a in de(db, _con_actividades(db))] == ["a14", "a7", "a1"]  # neither today nor day 15


def test_hay_una_sola_funcion_de_recientes():  # R5
    from tridata.web.app import DIAS_RECIENTES

    buscan = [(f.relative_to(SRC).as_posix(), n.name) for f in sorted(SRC.rglob("*.py")) for n in _funciones(f)
              if any(isinstance(x, ast.Name) and x.id == "DIAS_RECIENTES" for x in ast.walk(n))
              and any(isinstance(x, ast.Attribute) and x.attr == "activities_between" for x in ast.walk(n))]
    assert DIAS_RECIENTES == 14
    assert buscan == [("nutricion/objetivo_dia.py", "recientes")]


# -- R6 --------------------------------------------------------------------------------------------------------------------

def test_cafeina_no_abre_la_base():  # R6
    arbol = _arbol(SRC / "nutricion" / "cafeina.py")
    usa = {n.attr for n in ast.walk(arbol) if isinstance(n, ast.Attribute)}
    usa |= {n.id for n in ast.walk(arbol) if isinstance(n, ast.Name)}
    usa |= {a.name for n in ast.walk(arbol) if isinstance(n, ast.Import | ast.ImportFrom) for a in n.names}
    assert usa & {"_db_path", "sqlite3", "connect", "_connect"} == set()


VACIO = {"desde": HOY.isoformat(), "hasta": HOY.isoformat(), "semanas": 4, "dias": [],
         "media": {"todo": None, "cafe": None, "geles": None}, "dias_completos": 0}


def _suplementacion(db: Path, caso: str) -> Suplementacion:
    RegistroComidas(db)
    sup = Suplementacion(db)
    if caso == "sin_cafeina":  # a coffee without its mg, a B12 and a gel still to come do not count
        sup.apuntar(HOY, {"que": "cafe", "forma": "doble", "hora": "09:00", "mg": None, "mg_estimado": False},
                    hoy=HOY, ahora=AHORA)
        sup.apuntar(HOY, {"que": "b12", "hora": "08:00", "dosis": "1000 µg"}, hoy=HOY, ahora=AHORA)
        sup.apuntar(HOY + timedelta(days=4), {"que": "gel", "producto": "Gel inventado", "mg": 100, "cantidad": 1,
                                              "minuto": 60}, hoy=HOY, ahora=AHORA)
    if caso == "sin_tabla":
        conn = sqlite3.connect(db)
        conn.execute("DROP TABLE toma_suplemento")
        conn.commit()
        conn.close()
    if caso == "sin_fichero":
        db.unlink()
    return sup


CASOS_VACIOS = pytest.mark.parametrize("caso", ["sin_fichero", "sin_tabla", "sin_cafeina", "sin_nada"])


@CASOS_VACIOS
def test_sin_cafeina_apuntada_no_hay_dias_ni_se_escribe_nada(tmp_path, caso):  # R6
    db = tmp_path / "data.sqlite3"
    sup = _suplementacion(db, caso)
    antes = {f.name: f.read_bytes() for f in tmp_path.iterdir()}
    assert cafeina_por_dia(sup, HOY, 4) == VACIO
    assert {f.name: f.read_bytes() for f in tmp_path.iterdir()} == antes


def test_con_cafeina_empieza_su_primer_dia_y_no_se_escribe_nada(tmp_path):  # R6
    db = tmp_path / "data.sqlite3"
    sup = _suplementacion(db, "sin_cafeina")
    sup.apuntar(HOY - timedelta(days=2), {"que": "cafe", "forma": "doble", "hora": "09:00", "mg": 130,
                                          "mg_estimado": False}, hoy=HOY, ahora=AHORA)
    antes = db.read_bytes()
    datos = cafeina_por_dia(sup, HOY, 4)
    assert [(d["dia"], d["cafe_mg"], d["geles_mg"]) for d in datos["dias"]] == [
        ("2026-03-08", 130, 0), ("2026-03-09", 0, 0), ("2026-03-10", 0, 0)]
    assert datos["media"] == {"todo": 65.0, "cafe": 65.0, "geles": 0.0}
    assert db.read_bytes() == antes


@CASOS_VACIOS
def test_el_metodo_publico_sin_cafeina_es_none(tmp_path, caso):  # R6
    db = tmp_path / "data.sqlite3"
    sup = _suplementacion(db, caso)
    assert sup.primer_dia_con_cafeina(HOY) is None
    assert db.exists() is (caso != "sin_fichero")


def test_el_metodo_publico_da_el_primer_dia_hasta_hoy(tmp_path):  # R6
    sup = _suplementacion(tmp_path / "data.sqlite3", "sin_cafeina")
    gel = {"que": "gel", "producto": "Gel inventado", "mg": 50, "cantidad": 1, "hora": "11:00"}
    sup.apuntar(HOY - timedelta(days=9), gel, hoy=HOY, ahora=AHORA)
    sup.apuntar(HOY - timedelta(days=3), gel, hoy=HOY, ahora=AHORA)
    assert sup.primer_dia_con_cafeina(HOY) == HOY - timedelta(days=9)
    assert sup.primer_dia_con_cafeina(HOY - timedelta(days=10)) is None
