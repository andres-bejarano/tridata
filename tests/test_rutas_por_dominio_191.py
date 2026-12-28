"""Unit 191: the routes of the app live in one module per domain, and the app answers exactly the same.

R1 the size of `crear_app` and of every `rutas` of `web/`; R2 the list of routes of the mounted app; R4 the trace of an
unknown failure of «Actualizar Garmin»; R5 the names other modules import from `web/app.py` and `web/plan.py`.
Garmin and Google are never called. Every value is invented.
"""
import ast
import logging
from datetime import date
from itertools import combinations
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from starlette.routing import Mount, compile_path
from starlette.testclient import TestClient

from tridata.nutricion import DESDE_SIEMPRE, Ajustes, RegistroComidas
from tridata.storage import DataStore
from tridata.web import crear_app

WEB = Path(__file__).resolve().parents[1] / "src" / "tridata" / "web"
HOY = date(2026, 3, 10)
CORREO = "usuario.inventado@ejemplo.com"

# every route of the app before unit 191, in its order: the address and its methods
RUTAS = """
/ GET,HEAD
/sw.js GET,HEAD
/ajustes GET,HEAD
/api/dia GET,HEAD
/api/dia/objetivo POST
/api/dia/cerrar POST
/api/aviso-cierre/{id:int}/visto POST
/api/peso GET,HEAD
/api/peso/{dia} POST
/api/balance GET,HEAD
/api/balance/semana GET,HEAD
/api/balance/semanas GET,HEAD
/api/balance/repartir POST
/api/balance/volver-al-plan POST
/api/actividades-recientes GET,HEAD
/api/simular POST
/api/garmin/actualizar POST
/api/hoy GET,HEAD
/api/fitness GET,HEAD
/api/fitness/semana GET,HEAD
/api/actividad/{id} GET,HEAD
/api/ajustes GET,HEAD
/api/ajustes POST
/api/umbral/propuestas GET,HEAD
/api/umbral/propuestas/{id:int} POST
/api/carrera POST
/api/carrera/{id:int} POST
/api/carrera/{id:int}/quitar POST
/api/alimento POST
/api/alimento/{id:int} POST
/api/alimento/{id:int}/borrar POST
/api/alimento/{id:int}/comido POST
/api/alimento/{id:int}/seccion POST
/api/alimento/{id:int}/postre POST
/api/alimento/{id:int}/duplicar POST
/api/toma POST
/api/toma/{id:int} POST
/api/toma/{id:int} DELETE
/api/cafeina GET,HEAD
/api/leche GET,HEAD
/api/producto GET,HEAD
/api/producto POST
/api/producto/{id:int} POST
/api/producto/{id:int} DELETE
/api/dia/{dia}/hora POST
/api/recetas GET,HEAD
/api/recetas POST
/api/recetas/{id:int} POST
/api/recetas/{id:int}/version POST
/api/recetas/{id:int}/borrar POST
/api/recetas/{id:int}/apuntar POST
/api/fijos POST
/api/fijos/{id:int} POST
/api/fijos/{id:int}/borrar POST
/api/fijos/{id:int}/apuntar POST
/api/ollas POST
/api/ollas/{id:int} POST
/api/ollas/{id:int}/borrar POST
/api/coach GET,HEAD
/api/plan GET,HEAD
/api/plan/semana/{n:int} GET,HEAD
/api/plan/{id:int}.md GET,HEAD
/api/plan/sesion/{id:int}/garmin POST
/api/plan/sesion/{id:int}/garmin/confirmar POST
/api/plan/sesion/{id:int}/garmin/descartar POST
/api/plan/sesion/{id:int}.fit GET,HEAD
/api/plan/carrera POST
/api/plan/nuevo POST
/api/plan/{id:int}/renombrar POST
/api/plan/{id:int}/borrar POST
/api/plan/carrera/anadir POST
/api/plan/carrera/quitar POST
/api/plan/carrera/mover POST
/api/plan/carrera/principal POST
/api/plan/sesion/anadir POST
/api/plan/sesion/cambiar POST
/api/plan/sesion/mover POST
/api/plan/sesion/borrar POST
/api/plan/sesion/no_hecha POST
/api/plan/sesion/quitar_pasada POST
/api/plan/semana/anadir POST
/api/plan/semana/cambiar POST
/api/plan/semana/borrar POST
/api/plan/fase/anadir POST
/api/plan/fase/cambiar POST
/api/plan/fase/borrar POST
/api/plan/evento/anadir POST
/api/plan/evento/cambiar POST
/api/plan/evento/quitar POST
/api/plan/incidencias GET,HEAD
/api/plan/incidencia/{id:int}/cerrar POST
/api/calendario GET,HEAD
/api/calendario/conectar POST
/api/calendario/sincronizar POST
/api/calendario/desconectar POST
/api/zapatillas GET,HEAD
/api/zapatillas POST
/api/zapatillas/carrera/{activity_id} GET,HEAD
/api/zapatillas/carrera/{activity_id} POST
/api/zapatillas/{id} POST
/api/strava GET,HEAD
/api/strava/conectar POST
/api/actividad/{id}/clase POST
/escritorio GET,HEAD
/escritorio/nutricion GET,HEAD
/api/escritorio/nutricion GET,HEAD
/escritorio/tendencias GET,HEAD
/escritorio/prediccion GET,HEAD
/api/escritorio/prediccion GET,HEAD
/api/escritorio/tendencias GET,HEAD
/api/escritorio/sesiones GET,HEAD
/api/escritorio/sesion/{id} GET,HEAD
/api/escritorio/sesion/{id}/tramo GET,HEAD
/api/fuerza/sesion GET,HEAD
/api/fuerza/sesion POST
/api/fuerza/ultima GET,HEAD
/api/fuerza/nombres GET,HEAD
/api/fuerza/ejercicio GET,HEAD
/api/fuerza/dias GET,HEAD
/api/fuerza/resumen GET,HEAD
/api/hoy/semana GET,HEAD
/static MOUNT
"""


@pytest.fixture(autouse=True)
def _sin_servicios(monkeypatch):
    monkeypatch.delenv("TRIDATA_GOOGLE_CLIENTE", raising=False)
    monkeypatch.delenv("TRIDATA_STRAVA_CLIENTE", raising=False)


def _app(db, actualizar=None):
    ajustes = Ajustes(db)
    ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000}, desde=DESDE_SIEMPRE)
    return crear_app(RegistroComidas(db), None, ajustes, hoy=lambda: HOY, store=DataStore(db),
                     actualizar_garmin=actualizar)


def _funciones(fichero: Path, nombre: str) -> list[ast.FunctionDef]:
    return [n for n in ast.walk(ast.parse(fichero.read_text(encoding="utf-8")))
            if isinstance(n, ast.FunctionDef) and n.name == nombre]


def _lineas(funcion: ast.FunctionDef) -> int:
    return (funcion.end_lineno or 0) - funcion.lineno + 1


# -- R1 --------------------------------------------------------------------------------------------------------------------

def test_crear_app_solo_monta():  # R1
    (crear,) = _funciones(WEB / "app.py", "crear_app")
    assert _lineas(crear) < 200


def test_app_no_atiende_ninguna_ruta_de_api():  # R1
    arbol = ast.parse((WEB / "app.py").read_text(encoding="utf-8"))
    de_api = [n.args[0].value for n in ast.walk(arbol)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "Route"
              and isinstance(n.args[0], ast.Constant) and str(n.args[0].value).startswith("/api")]
    assert de_api == []


def test_ninguna_funcion_rutas_pasa_de_250_lineas():  # R1
    medidas = {f.name: _lineas(r) for f in sorted(WEB.glob("*.py")) for r in _funciones(f, "rutas")}
    assert len(medidas) >= 8  # the pattern of `web/recetas.py`, `web/zapatillas.py`...: it measures something
    assert {f: n for f, n in medidas.items() if n > 250} == {}


# -- R2 --------------------------------------------------------------------------------------------------------------------

def _lista(texto: str) -> list[tuple[str, str]]:
    return [(linea.split()[0], linea.split()[1]) for linea in texto.strip().splitlines()]


def _montadas(app) -> list[tuple[str, str]]:
    return [(r.path, "MOUNT" if isinstance(r, Mount) else ",".join(sorted(r.methods))) for r in app.routes]


def _direccion_comun(a: str, b: str) -> bool:
    """Whether one same address may be answered by both paths (`/x/{id}` and `/x/algo`, or the same path twice)."""
    if a == b:
        return True
    trozos_a, trozos_b = a.split("/"), b.split("/")
    if len(trozos_a) != len(trozos_b):
        return False
    comun = "/".join(tb if "{" in ta else ta for ta, tb in zip(trozos_a, trozos_b, strict=True))
    comun = comun.replace(":int}", "}")
    while "{" in comun:  # both had a parameter there
        comun = comun[:comun.index("{")] + "7" + comun[comun.index("}") + 1:]
    return all(compile_path(ruta)[0].match(comun) for ruta in (a, b))


def _solapes(rutas: list[tuple[str, str]]) -> list[tuple[tuple[str, str], tuple[str, str]]]:
    """The pairs of routes that may answer the same address, each in the order the app looks at them."""
    return sorted((a, b) for a, b in combinations(rutas, 2) if _direccion_comun(a[0], b[0]))


def test_la_app_tiene_las_mismas_rutas(tmp_path):  # R2
    montadas = _montadas(_app(tmp_path / "data.sqlite3"))
    esperadas = _lista(RUTAS)
    assert sorted(set(esperadas) - set(montadas)) == [], "faltan rutas"
    assert sorted(set(montadas) - set(esperadas)) == [], "sobran rutas"
    assert sorted(montadas) == sorted(esperadas)  # and none twice


def test_las_rutas_que_se_solapan_conservan_su_orden(tmp_path):  # R2
    assert _direccion_comun("/api/x/{id}", "/api/x/algo") and _direccion_comun("/api/{a}/x", "/api/y/{b}")
    assert not _direccion_comun("/api/x/{id:int}", "/api/x/algo")
    esperados = _solapes(_lista(RUTAS))
    assert (("/api/ajustes", "GET,HEAD"), ("/api/ajustes", "POST")) in esperados
    assert _solapes(_montadas(_app(tmp_path / "data.sqlite3"))) == esperados


# -- R4 --------------------------------------------------------------------------------------------------------------------

class FalloInventadoError(Exception):
    pass


def test_un_fallo_desconocido_de_garmin_deja_su_tipo_y_nunca_su_texto(tmp_path, caplog):  # R4
    actualizar = MagicMock(side_effect=FalloInventadoError(f"no se pudo entrar como {CORREO}"))
    cliente = TestClient(_app(tmp_path / "data.sqlite3", actualizar))
    with caplog.at_level(logging.DEBUG):
        r = cliente.post("/api/garmin/actualizar")
    assert r.status_code == 502
    assert r.json() == {"error": "No se ha podido conectar con Garmin. Inténtalo más tarde.", "motivo": "red"}
    avisos = [a for a in caplog.records if a.levelno == logging.WARNING and "FalloInventadoError" in a.getMessage()]
    assert len(avisos) == 1
    assert avisos[0].exc_info is None  # a trace would carry the text
    assert CORREO not in caplog.text and "no se pudo entrar" not in caplog.text


# -- R5 --------------------------------------------------------------------------------------------------------------------

def test_lo_que_otros_importan_sigue_donde_estaba():  # R5
    from tridata.plan.markdown import escribir as escribir_md
    from tridata.web.app import DIAS_RECIENTES, ESTATICOS, crear_app as de_app
    from tridata.web.plan import escribir, lectura

    assert de_app is crear_app
    assert (ESTATICOS / "index.html").is_file()
    assert DIAS_RECIENTES == 14
    assert escribir is escribir_md
    assert lectura(["2 km a 5:00"])["partes"] == [{"texto": "2 km a 5:00", "grupo": False}]
