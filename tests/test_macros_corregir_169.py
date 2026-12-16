"""Unit 169 (P-20261216-863c24ea, mapa v70): the team corrects, from the PC, the macros of a saved ingredient or common
food that already has them, and saves them «de etiqueta» when they come from a label.

- R1 (R-515, G-96, C-656, C-657, load-bearing): with `corregir: true` a `fijo:<id>` that already has macros enters the
  table; without it, «ya tiene sus macros: no se tocan» and nothing changes. The same for a common food. A clave that
  does not exist: «no es nada que falte».
- R2 (R-516, R-270, C-658, C-659): with `corregido: true` it is saved «etiqueta» (also when filling in one without
  macros); without it, «estimado». The table says it («se guarda como») before the «sí».
- R3 (R-517, C-660, C-661): the table shows «antes» and «ahora» side by side; if what is saved changes between preparing
  and saving, nothing is saved and the new table comes back (the fingerprint includes «antes»).
- R4 (R-518, C-662, C-663): a correction touches only protein, carbs, fat and their mark: the kcal stay, what was logged
  yesterday keeps its macros and kcal, what is logged from then on takes the new ones, the recipe in use is recomputed.
- R5 (R-519, C-664, C-665): `corregir: true` on a recipe line or on a logged food is refused; impossible values are
  refused as today; `corregir` that is not a boolean is refused. Nothing is saved.

Every datum is invented; every database is a temporary SQLite; nothing talks to an outside service.
"""
from __future__ import annotations

import asyncio
import re
import sqlite3
from datetime import date, datetime
from pathlib import Path

import pytest

from tridata.conversaciones.desde_pc import montar_equipo
from tridata.mcp_server import build_server
from tridata.nutricion import Alimento, RegistroComidas
from tridata.nutricion.recetas import Recetario
from tridata.storage import DataStore

HOY = date(2026, 12, 16)
AYER = date(2026, 12, 15)
AHORA = datetime(2026, 12, 16, 10, 0)
HUELLA = re.compile(r"Huella: ([0-9a-f]{12})")
PEPITAS = "pepitas inventadas"
COMUN = "cacahuete común inventado"


def _tablas(db: Path) -> list[str]:
    conn = sqlite3.connect(db)
    try:
        return list(conn.iterdump())
    finally:
        conn.close()


def _apuntados(db: Path) -> list[tuple]:
    conn = sqlite3.connect(db)
    try:
        return conn.execute("SELECT * FROM alimento_apuntado ORDER BY id").fetchall()
    finally:
        conn.close()


class Equipo:
    """The team of the PC over a temporary SQLite, through the MCP server as the coach calls it."""

    def __init__(self, tmp_path: Path) -> None:
        self.db = tmp_path / "data.sqlite3"
        self.store = DataStore(self.db)
        self.equipo = montar_equipo(self.db, store=self.store, medicos_dir=None, token=tmp_path / "token.json",
                                    hoy=lambda: HOY, ahora=lambda: AHORA)
        self.recetario: Recetario = self.equipo.asistente.recetario
        self.registro: RegistroComidas = self.equipo.asistente.registro
        self.server = build_server(self.store, equipo=self.equipo)

    def llamar(self, nombre: str, argumentos: dict | None = None) -> str:
        resultado = asyncio.run(self.server.call_tool(nombre, argumentos or {}))
        assert not resultado.is_error, resultado
        return "".join(c.text for c in resultado.content)

    def huella(self, texto: str) -> str:
        encontrada = HUELLA.search(texto)
        assert encontrada, texto
        return encontrada.group(1)

    def fijo(self, nombre: str) -> dict:
        return next(f for f in self.recetario.fijos() if f["nombre"] == nombre)


@pytest.fixture
def eq(tmp_path) -> Equipo:
    return Equipo(tmp_path)


def _base(eq: Equipo) -> dict:
    """Pepitas 5/62/26 per 100 g «estimado» (filled in by the team), a common food with its macros «estimado», an
    ingredient without macros, a recipe in use with 20 g of pepitas, and 40 g of pepitas logged yesterday."""
    rec = eq.recetario
    pepitas = rec.crear_fijo({"nombre": PEPITAS, "kcal": 500, "por": "100g"})
    rec.guardar_macros([{"clave": f"fijo:{pepitas['id']}", "proteina": 5, "hidratos": 62, "grasa": 26}])
    assert eq.fijo(PEPITAS)["macros_origen"] == "estimado"
    rec.cargar_comunes([{"nombre": COMUN, "kcal": 580, "por": "100g", "proteina": 25, "hidratos": 16, "grasa": 49}])
    avena = rec.crear_fijo({"nombre": "avena sin macros inventada", "kcal": 370, "por": "100g"})
    receta = rec.crear_receta({"nombre": "Yogur con pepitas", "ingredientes": [
        {"nombre": PEPITAS, "cantidad": 20, "unidad": "g", "kcal": 1, "guardado": PEPITAS}]}, HOY)
    datos = rec.para_apuntar("fijo", pepitas["id"], 40)
    eq.registro.guardar([Alimento.desde_dict({**datos, "dia": AYER.isoformat()})], hoy=HOY, texto="ayer",
                        sin_cambios=False)
    return {"pepitas": pepitas, "comun": eq.fijo(COMUN), "avena": avena, "receta": receta}


def _correccion(cosas: dict, **extra) -> list[dict]:
    return [{"clave": f"fijo:{cosas['pepitas']['id']}", "proteina": 6, "hidratos": 59, "grasa": 25, **extra}]


def _guardar(eq: Equipo, propuestas: list[dict]) -> tuple[str, str]:
    texto = eq.llamar("preparar_macros", {"propuestas": propuestas})
    hecho = eq.llamar("guardar_macros", {"papel": "nutricionista", "propuestas": propuestas,
                                         "huella": eq.huella(texto)})
    return texto, hecho


# -- R1 · R-515, G-96, C-656, C-657 (load-bearing) ------------------------------------------------------------------

def test_corregir_admite_un_ingrediente_con_macros_y_sin_corregir_se_rechaza(eq):  # R1 · C-656, C-657 (portante)
    cosas = _base(eq)
    antes = _tablas(eq.db)
    sin = eq.llamar("preparar_macros", {"propuestas": _correccion(cosas)})
    assert f"«{PEPITAS}» ya tiene sus macros: no se tocan" in sin and not HUELLA.search(sin)
    con = eq.llamar("preparar_macros", {"propuestas": _correccion(cosas, corregir=True)})
    assert eq.huella(con) and PEPITAS in con, con
    assert _tablas(eq.db) == antes  # preparing writes nothing


def test_corregir_vale_para_un_comun_guardado(eq):  # R1 · C-656
    cosas = _base(eq)
    propuesta = [{"clave": f"fijo:{cosas['comun']['id']}", "proteina": 26, "hidratos": 15, "grasa": 48}]
    sin = eq.llamar("preparar_macros", {"propuestas": propuesta})
    assert f"«{COMUN}» ya tiene sus macros: no se tocan" in sin and not HUELLA.search(sin)
    _, hecho = _guardar(eq, [{**propuesta[0], "corregir": True}])
    assert hecho.startswith("Hecho"), hecho
    comun = eq.fijo(COMUN)
    assert (comun["proteina"], comun["hidratos"], comun["grasa"], comun["kcal"]) == (26, 15, 48, 580)


def test_corregir_una_clave_que_no_existe_no_es_nada_que_falte(eq):  # R1
    _base(eq)
    texto = eq.llamar("preparar_macros", {"propuestas": [
        {"clave": "fijo:9999", "proteina": 1, "hidratos": 1, "grasa": 1, "corregir": True}]})
    assert "no es nada que falte" in texto and not HUELLA.search(texto)


# -- R2 · R-516, R-270, C-658, C-659: the mark -------------------------------------------------------------------

def test_corregir_con_corregido_queda_de_etiqueta(eq):  # R2 · C-658
    cosas = _base(eq)
    texto, hecho = _guardar(eq, _correccion(cosas, corregir=True, corregido=True))
    linea = next(x for x in texto.splitlines() if PEPITAS in x)
    assert "de etiqueta" in linea, texto  # what it will be saved as, before the «sí»
    assert hecho.startswith("Hecho") and "de etiqueta" in hecho, hecho
    pepitas = eq.fijo(PEPITAS)
    assert (pepitas["proteina"], pepitas["hidratos"], pepitas["grasa"]) == (6, 59, 25)
    assert pepitas["macros_origen"] == "etiqueta"


def test_corregir_sin_corregido_queda_estimado(eq):  # R2 · C-659
    cosas = _base(eq)
    texto, hecho = _guardar(eq, _correccion(cosas, corregir=True))
    linea = next(x for x in texto.splitlines() if PEPITAS in x)
    assert "| estimado |" in linea, texto
    assert hecho.startswith("Hecho"), hecho
    pepitas = eq.fijo(PEPITAS)
    assert (pepitas["proteina"], pepitas["macros_origen"]) == (6, "estimado")


def test_relleno_con_corregido_queda_de_etiqueta_y_sin_el_estimado(eq):  # R2 · R-270
    cosas = _base(eq)
    otra = eq.recetario.crear_fijo({"nombre": "arroz sin macros inventado", "kcal": 350, "por": "100g"})
    propuestas = [{"clave": f"fijo:{cosas['avena']['id']}", "proteina": 13, "hidratos": 60, "grasa": 7,
                   "corregido": True},
                  {"clave": f"fijo:{otra['id']}", "proteina": 7, "hidratos": 78, "grasa": 1}]
    texto, hecho = _guardar(eq, propuestas)
    assert "de etiqueta" in next(x for x in texto.splitlines() if "avena sin macros" in x)
    assert hecho.startswith("Hecho"), hecho
    assert eq.fijo("avena sin macros inventada")["macros_origen"] == "etiqueta"
    assert eq.fijo("arroz sin macros inventado")["macros_origen"] == "estimado"


# -- R3 · R-517, C-660, C-661: «antes» and «ahora», and the fingerprint ----------------------------------------------

def test_tabla_de_correccion_ensena_antes_y_ahora(eq):  # R3 · C-660
    cosas = _base(eq)
    texto = eq.llamar("preparar_macros", {"propuestas": _correccion(cosas, corregir=True, corregido=True)})
    cabecera = next(x for x in texto.splitlines() if x.startswith("| clave"))
    assert "antes" in cabecera and "ahora" in cabecera, cabecera
    linea = next(x for x in texto.splitlines() if PEPITAS in x)
    assert re.search(r"5 / 62 / 26 \(estimado\)", linea), linea
    assert all(n in linea for n in ("| 6 |", "| 59 |", "| 25 |")), linea
    assert "de etiqueta" in linea


def test_si_lo_guardado_cambia_entre_preparar_y_guardar_no_se_guarda(eq):  # R3 · C-661
    cosas = _base(eq)
    propuestas = _correccion(cosas, corregir=True, corregido=True)
    texto = eq.llamar("preparar_macros", {"propuestas": propuestas})
    eq.recetario.cambiar_fijo(cosas["pepitas"]["id"], {"nombre": PEPITAS, "kcal": 500, "por": "100g",
                                                       "proteina": 5.5, "hidratos": 60, "grasa": 26})
    antes = _tablas(eq.db)
    respuesta = eq.llamar("guardar_macros", {"papel": "nutricionista", "propuestas": propuestas,
                                             "huella": eq.huella(texto)})
    assert not respuesta.startswith("Hecho") and "cambiado" in respuesta, respuesta
    assert "5,5 / 60 / 26 (de etiqueta)" in respuesta, respuesta  # the new table, with the new «antes»
    assert eq.huella(respuesta) != eq.huella(texto)
    assert _tablas(eq.db) == antes


# -- R4 · R-518, C-662, C-663: kcal and what was logged stay; recipes recomputed --------------------------------------

def test_corregir_no_toca_kcal_ni_lo_apuntado_y_recalcula_la_receta(eq):  # R4 · C-662, C-663
    cosas = _base(eq)
    apuntado_antes = _apuntados(eq.db)
    receta_antes = eq.recetario.receta(cosas["receta"]["id"])["en_uso"]
    texto, hecho = _guardar(eq, _correccion(cosas, corregir=True, corregido=True))
    assert "Recetas en uso que se recalculan" in texto and "Yogur con pepitas" in texto, texto
    assert hecho.startswith("Hecho"), hecho
    assert eq.fijo(PEPITAS)["kcal"] == 500
    assert _apuntados(eq.db) == apuntado_antes  # 40 g yesterday: same macros and kcal
    receta = eq.recetario.receta(cosas["receta"]["id"])["en_uso"]
    assert receta["kcal_total"] == receta_antes["kcal_total"]
    assert receta["macros_total"] == {"proteina_g": 1.2, "hidratos_g": 11.8, "grasa_g": 5.0}
    nuevo = eq.recetario.para_apuntar("fijo", cosas["pepitas"]["id"], 40)  # what is logged from now on
    assert (nuevo["proteina_g"], nuevo["hidratos_g"], nuevo["grasa_g"]) == (2.4, 23.6, 10.0)


# -- R5 · R-519, C-664, C-665: limits ------------------------------------------------------------------------------

def test_corregir_una_linea_de_receta_o_lo_apuntado_se_rechaza(eq):  # R5 · C-664
    cosas = _base(eq)
    receta = eq.recetario.crear_receta({"nombre": "Tostada inventada", "ingredientes": [
        {"nombre": "mermelada casera", "cantidad": 20, "unidad": "g", "kcal": 50}]}, HOY)
    eq.registro.guardar([Alimento.desde_dict({"nombre": "galleta suelta inventada", "cantidad": 30, "unidad": "g",
                                              "kcal": 140, "dia": AYER.isoformat()})], hoy=HOY, texto="ayer",
                        sin_cambios=False)
    apuntado = next(f["clave"] for f in eq.recetario.macros_que_faltan(hoy=HOY)["filas"] if f["tipo"] == "apuntado")
    antes = _tablas(eq.db)
    linea = eq.llamar("preparar_macros", {"propuestas": _correccion(cosas, corregir=True) + [
        {"clave": f"receta:{receta['id']}:0", "proteina": 0.1, "hidratos": 12, "grasa": 0, "corregir": True}]})
    assert "se corrige el ingrediente que la origina" in linea and not HUELLA.search(linea), linea
    comido = eq.llamar("preparar_macros", {"propuestas": [
        {"clave": apuntado, "proteina": 2, "hidratos": 20, "grasa": 6, "corregir": True}]})
    assert "lo apuntado no se corrige" in comido and not HUELLA.search(comido), comido
    assert _tablas(eq.db) == antes


@pytest.mark.parametrize("cambio, motivo", [
    ({"proteina": 50, "hidratos": 45, "grasa": 10}, "100 g"),
    ({"proteina": -2, "hidratos": 60, "grasa": 7}, "negativ"),
])
def test_corregir_con_valores_imposibles_se_rechaza(eq, cambio, motivo):  # R5 · C-665
    cosas = _base(eq)
    antes = _tablas(eq.db)
    texto = eq.llamar("preparar_macros", {"propuestas": [{**_correccion(cosas, corregir=True)[0], **cambio}]})
    assert motivo in texto and PEPITAS in texto and not HUELLA.search(texto), texto
    assert _tablas(eq.db) == antes


def test_corregir_que_no_es_booleano_se_rechaza(eq):  # R5
    cosas = _base(eq)
    texto = eq.llamar("preparar_macros", {"propuestas": _correccion(cosas, corregir="sí")})
    assert "corregir tiene que ser true o false" in texto and not HUELLA.search(texto), texto


# -- R1, R2: the team only knows what the tool says ---------------------------------------------------------------

def test_descripciones_mencionan_corregir_y_corregido(eq):  # R1, R2 (R-515, R-516)
    herramientas = {t.name: t for t in asyncio.run(eq.server.list_tools())}
    for nombre in ("preparar_macros", "guardar_macros"):
        descripcion = herramientas[nombre].description
        assert "corregir: true" in descripcion and "corregido: true" in descripcion, descripcion
        assert re.search(r"corregido: true[^.]*ingredient", descripcion), descripcion
