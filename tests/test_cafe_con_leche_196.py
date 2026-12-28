"""Unit 196 (REC-99 of `apuntar-comida`, G-60, G-61, R-594..R-598): the milk of a coffee, put in the app with it.

Unit level for the kcal of each coffee and the known milks; integration with the routes of the app and the MCP server
over a temporary SQLite for writing, refusing, failing half way and migrating. Every value is invented; nothing talks
to Anthropic, Garmin or Google. Plans: C-772..C-776.
"""
from __future__ import annotations

import asyncio
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from tridata.conversaciones.desde_pc import montar_equipo
from tridata.mcp_server import build_server
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, Alimento, RegistroComidas
from tridata.nutricion.suplementacion import Suplementacion, leer_todo, resumen_dia
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 10, 26)
AHORA = datetime(2026, 10, 26, 21, 40)
SEMI = {"nombre": "leche semidesnatada", "ml": 100, "kcal": 46}


# -- the kcal of each coffee, pure (R6 · R-596) ---------------------------------------------------------------------------

def _cafe(i: int, hora: str, solo: bool = False) -> dict:
    return {"id": i, "que": "cafe", "forma": "doble", "hora": hora, "mg": 100, "solo": solo}


def test_cada_cafe_lleva_su_parte_de_kcal():  # R6 · R-596, C-774
    soja = {"alimento_id": 10, "nombre": "leche de soja", "ml": 200, "kcal": 66, "cafes": [1, 2]}
    entera = {"alimento_id": 11, "nombre": "leche entera", "ml": 50, "kcal": 32, "cafes": None}
    r = resumen_dia([_cafe(1, "08:00"), _cafe(2, "11:00"), _cafe(3, "17:00"), _cafe(4, "18:00", solo=True)],
                    [soja, entera])
    assert [(t["leche_ml"], t["leche_kcal"]) for t in r["tomas"]] == [(100, 33), (100, 33), (50, 32), (None, None)]
    assert sum(t["leche_kcal"] or 0 for t in r["tomas"]) == r["leche"]["kcal"] == 98


def test_la_suma_de_las_partes_es_la_leche():  # R6: three coffees, nothing lost
    leche = {"alimento_id": 10, "nombre": "leche", "ml": 250, "kcal": 115, "cafes": None}
    r = resumen_dia([_cafe(1, "08:00"), _cafe(2, "11:00"), _cafe(3, "17:00")], [leche])
    assert abs(sum(t["leche_kcal"] for t in r["tomas"]) - 115) < 1e-9


def test_una_leche_sin_kcal_no_inventa():  # R6
    leche = {"alimento_id": 10, "nombre": "leche", "ml": 100, "kcal": None, "cafes": None}
    (t,) = resumen_dia([_cafe(1, "08:00")], [leche])["tomas"]
    assert (t["leche_ml"], t["leche_kcal"]) == (100, None)


# -- the app and the coach over the same store ------------------------------------------------------------------------------

class Mundo:
    """Today 1.200 kcal of an invented rice; the app (`cliente`) and the MCP server over the same SQLite."""

    def __init__(self, tmp_path: Path) -> None:
        self.db = tmp_path / "data.sqlite3"
        ajustes = Ajustes(self.db)
        ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 9000, "objetivo_pct": -10},
                        desde=DESDE_SIEMPRE)
        self.registro = RegistroComidas(self.db)
        self.registro.guardar([Alimento(nombre="arroz inventado", dia=HOY, cantidad=300, unidad="g", kcal=1200)],
                              hoy=HOY, texto="arroz", sin_cambios=True, seccion="cena")
        self.cliente = TestClient(crear_app(self.registro, None, ajustes, hoy=lambda: HOY, ahora=lambda: AHORA))
        self.server = build_server(DataStore(self.db), equipo=montar_equipo(
            self.db, store=DataStore(self.db), token=tmp_path / "google-token.json", hoy=lambda: HOY,
            ahora=lambda: AHORA))

    @property
    def sup(self) -> Suplementacion:
        return Suplementacion(self.db)

    def cafe(self, hora: str = "10:00", dia: date = HOY, **datos) -> dict:
        r = self.cliente.post("/api/toma", json={"dia": dia.isoformat(), "que": "cafe", "forma": "doble",
                                                 "hora": hora, "mg": 130, **datos})
        assert r.status_code == 200, r.text
        return r.json()

    def cambiar(self, toma_id: int, **datos):
        return self.cliente.post(f"/api/toma/{toma_id}", json=datos)

    def borrar(self, toma_id: int):
        return self.cliente.request("DELETE", f"/api/toma/{toma_id}", json={"confirmado": True})

    def dia(self, fecha: date = HOY) -> dict:
        r = self.cliente.get(f"/api/dia?fecha={fecha.isoformat()}")
        assert r.status_code == 200, r.text
        return r.json()

    def conocidas(self) -> list[dict]:
        r = self.cliente.get("/api/leche")
        assert r.status_code == 200, r.text
        return r.json()["leches"]

    def equipo_dice(self, **args) -> str:
        r = asyncio.run(self.server.call_tool("apuntar_leche_cafes",
                                              {"papel": "nutricionista", "dia": HOY.isoformat(), **args}))
        return "".join(c.text for c in r.content)

    def leches(self, dia: date = HOY) -> list[tuple]:
        """The milks among the foods of the day: what the total counts."""
        return [(a["nombre"], a["cantidad"], a["unidad"], a["kcal"]) for a in self.registro.apuntes_del_dia(dia)
                if a["nombre"] != "arroz inventado"]

    def volcado(self) -> list[str]:
        conn = sqlite3.connect(self.db)
        try:
            return list(conn.iterdump())
        finally:
            conn.close()

    def sql(self, orden: str) -> None:
        conn = sqlite3.connect(self.db)
        try:
            conn.executescript(orden)
        finally:
            conn.close()


@pytest.fixture
def mundo(tmp_path) -> Mundo:
    return Mundo(tmp_path)


def _toma(dia: dict, hora: str) -> dict:
    return next(t for t in dia["suplementacion"]["tomas"] if t["hora"] == hora)


# -- R5 (the load-bearing one): the coffee and its milk together, counted once ------------------------------------------------

def test_un_cafe_con_leche_es_un_solo_alimento_y_cuenta_una_vez(mundo):  # R5, R6 · R-595, C-772
    r = mundo.cafe(leche=SEMI)
    assert mundo.leches() == [("leche semidesnatada", 100, "ml", 46)]
    assert r["dia"]["total_kcal"] == 1246 and mundo.dia()["total_kcal"] == 1246  # R5: once
    t = _toma(r["dia"], "10:00")
    assert (t["leche_ml"], t["leche_kcal"]) == (100, 46)
    s = r["dia"]["suplementacion"]
    assert s["leche"]["kcal"] == 46 and s["cafeina_mg"] == 130
    (leche,) = s["leches"]
    assert (leche["origen"], leche["cafes"]) == ("app", [r["toma"]["id"]])


def test_cambiar_los_ml_cambia_esa_leche(mundo):  # R5 · R-595, C-773
    toma = mundo.cafe(leche=SEMI)["toma"]
    r = mundo.cambiar(toma["id"], leche={**SEMI, "ml": 150, "kcal": 69})
    assert r.status_code == 200, r.text
    assert r.json()["dia"]["total_kcal"] == 1269
    assert mundo.leches() == [("leche semidesnatada", 150, "ml", 69)]
    r = mundo.cambiar(toma["id"], leche={"nombre": "leche de avena", "ml": 150, "kcal": 60})  # another one, its place
    assert mundo.leches() == [("leche de avena", 150, "ml", 60)] and r.json()["dia"]["total_kcal"] == 1260
    r = mundo.cambiar(toma["id"], hora="10:30")  # without saying the milk, it stays
    assert mundo.leches() == [("leche de avena", 150, "ml", 60)] and _toma(r.json()["dia"], "10:30")["leche_ml"] == 150


def test_la_leche_es_un_alimento_como_los_demas(mundo):  # R5: as «Añadir a mano» and its change would leave it
    toma = mundo.cafe(leche=SEMI)["toma"]
    a_mano = mundo.registro.anadir(Alimento(nombre="leche semidesnatada", dia=HOY, cantidad=100, unidad="ml", kcal=46),
                                   hoy=HOY)
    puesta = next(a for a in mundo.registro.apuntes_del_dia(HOY) if a["nombre"] == "leche semidesnatada")
    otra_vez = ("id", "creado")
    assert {k: v for k, v in puesta.items() if k not in otra_vez} == {k: v for k, v in a_mano.items()
                                                                     if k not in otra_vez}
    mundo.sql("UPDATE alimento_apuntado SET proteina_g = 3.2, hidratos_g = 4.8, grasa_g = 1.6, "
              "macros_origen = 'estimado' WHERE nombre = 'leche semidesnatada'")  # as the team fills them in (101)
    for nueva in ({**SEMI, "ml": 150, "kcal": 69}, {"nombre": "leche de avena", "ml": 150, "kcal": 60}):
        mundo.cambiar(toma["id"], leche=nueva)
        mundo.registro.cambiar(a_mano["id"], {"nombre": nueva["nombre"], "cantidad": nueva["ml"], "unidad": "ml",
                                              "kcal": nueva["kcal"]})
        una, otra = mundo.registro.alimento(puesta["id"]), mundo.registro.alimento(a_mano["id"])
        assert {k: v for k, v in una.items() if k not in otra_vez} == {k: v for k, v in otra.items()
                                                                      if k not in otra_vez}


@pytest.mark.parametrize("vacia", [None, {"nombre": "leche semidesnatada", "ml": None, "kcal": 46},
                                   {"nombre": "leche semidesnatada", "ml": ""}])
def test_dejar_los_ml_vacios_quita_la_leche(mundo, vacia):  # R5
    toma = mundo.cafe(leche=SEMI)["toma"]
    r = mundo.cambiar(toma["id"], leche=vacia)
    assert r.status_code == 200, r.text
    assert mundo.leches() == [] and r.json()["dia"]["total_kcal"] == 1200
    assert _toma(r.json()["dia"], "10:00")["leche_ml"] is None


def test_ponerla_en_un_cafe_ya_apuntado(mundo):  # R5: «nuevo o ya apuntado»
    toma = mundo.cafe()["toma"]
    r = mundo.cambiar(toma["id"], leche=SEMI)
    assert r.json()["dia"]["total_kcal"] == 1246 and len(mundo.leches()) == 1


def test_dos_cafes_cada_uno_con_la_suya(mundo):  # R5: the same milk in two coffees is two foods, one of each coffee
    mundo.cafe("08:00", leche=SEMI)
    r = mundo.cafe("10:00", leche={**SEMI, "ml": 50, "kcal": 23})
    assert r["dia"]["total_kcal"] == 1269
    assert [_toma(r["dia"], h)["leche_ml"] for h in ("08:00", "10:00")] == [100, 50]


def test_sin_kcal_salen_solas_de_las_conocidas(mundo):  # R5 · R-594
    mundo.cafe(leche={"nombre": "Leche semidesnatada", "ml": 150})
    assert mundo.leches()[0][3] == 69


@pytest.mark.parametrize("leche, motivo", [
    ({**SEMI, "ml": 0}, "ml"), ({**SEMI, "ml": -5}, "ml"), ({**SEMI, "ml": "nan"}, "ml"), ({**SEMI, "ml": 1e9}, "ml"),
    ({**SEMI, "kcal": -1}, "kcal"), ({**SEMI, "nombre": " "}, "leche"), ({"ml": 100, "kcal": 46}, "leche"),
    ({"nombre": "leche inventada", "ml": 100}, "kcal"), ("mucha", "leche"),
])
def test_una_leche_que_no_vale_no_apunta_ni_el_cafe(mundo, leche, motivo):  # R5: both or neither
    toma = mundo.cafe("08:00")["toma"]
    antes = mundo.volcado()
    r = mundo.cliente.post("/api/toma", json={"dia": HOY.isoformat(), "que": "cafe", "forma": "doble",
                                              "hora": "10:00", "leche": leche})
    assert r.status_code == 422 and motivo in r.json()["error"], r.text
    r = mundo.cambiar(toma["id"], hora="09:00", leche=leche)
    assert r.status_code == 422 and motivo in r.json()["error"], r.text
    assert mundo.volcado() == antes


@pytest.mark.parametrize("datos", [{"que": "b12"}, {"que": "cafe", "forma": "doble", "solo": True}])
def test_solo_un_cafe_que_no_sea_solo_lleva_leche(mundo, datos):  # R5
    antes = mundo.volcado()
    r = mundo.cliente.post("/api/toma", json={"dia": HOY.isoformat(), "hora": "10:00", **datos, "leche": SEMI})
    assert r.status_code == 422 and "leche" in r.json()["error"]
    assert mundo.volcado() == antes


@pytest.mark.parametrize("tabla", ["leche_cafes", "alimento_apuntado"])
def test_si_falla_a_medias_no_queda_nada(mundo, tabla):  # R5 · R-595: one transaction
    toma = mundo.cafe("08:00")["toma"]
    mundo.sql(f"CREATE TRIGGER roto BEFORE INSERT ON {tabla} BEGIN SELECT RAISE(ABORT, 'roto'); END;")
    antes = mundo.volcado()
    with pytest.raises(sqlite3.Error):
        mundo.sup.apuntar(HOY, {"que": "cafe", "forma": "doble", "hora": "10:00"}, hoy=HOY, ahora=AHORA, leche=SEMI)
    with pytest.raises(sqlite3.Error):
        mundo.sup.cambiar(toma["id"], {"hora": "09:00"}, hoy=HOY, leche=SEMI)
    assert mundo.volcado() == antes


def test_un_borrado_a_medias_no_quita_solo_la_leche(mundo):  # R8: the coffee and its milk, both or neither
    toma = mundo.cafe(leche=SEMI)["toma"]
    mundo.sql("CREATE TRIGGER roto BEFORE DELETE ON toma_suplemento BEGIN SELECT RAISE(ABORT, 'roto'); END;")
    antes = mundo.volcado()
    with pytest.raises(sqlite3.Error):
        mundo.sup.borrar(toma["id"])
    assert mundo.volcado() == antes


def test_la_de_un_dia_que_no_ha_llegado_queda_planeada(mundo):  # R5: as any food of that day
    manana = HOY + timedelta(days=1)
    mundo.cafe(dia=manana, leche=SEMI)
    (a,) = mundo.registro.apuntes_del_dia(manana)
    assert (a["estado"], a["kcal"], a["seccion"]) == ("planeado", 46, None)


def test_la_leche_borrada_como_alimento_se_puede_volver_a_poner(mundo):  # R5: never two, never a ghost
    toma = mundo.cafe(leche=SEMI)["toma"]
    (a,) = [a for a in mundo.registro.apuntes_del_dia(HOY) if a["nombre"].startswith("leche")]
    mundo.registro.borrar(a["id"])
    assert _toma(mundo.dia(), "10:00")["leche_ml"] is None
    mundo.cambiar(toma["id"], leche=SEMI)
    assert mundo.leches() == [("leche semidesnatada", 100, "ml", 46)] and mundo.dia()["total_kcal"] == 1246


# -- the known milks (R5 · R-594) ----------------------------------------------------------------------------------------------

def test_leches_conocidas_de_serie_y_las_usadas_con_su_ultimo_uso(mundo):  # R5 · R-594
    serie = {"leche entera": 64, "leche semidesnatada": 46, "leche desnatada": 34}
    assert {x["nombre"]: x["kcal_100ml"] for x in mundo.conocidas()} == serie
    mundo.cafe("08:00", leche={"nombre": "leche de soja", "ml": 200, "kcal": 80})
    mundo.cafe("09:00", leche={"nombre": "Leche de Soja", "ml": 200, "kcal": 66})
    mundo.cafe("10:00", leche={"nombre": "leche entera", "ml": 50, "kcal": 31})
    conocidas = [(x["nombre"], x["kcal_100ml"]) for x in mundo.conocidas()]
    assert conocidas == [("leche entera", 62), ("Leche de Soja", 33), ("leche semidesnatada", 46),
                         ("leche desnatada", 34)]


def test_un_sorbo_no_mueve_las_kcal_conocidas(mundo):  # R5: rounding never drifts
    mundo.cafe("08:00", leche={"nombre": "leche semidesnatada", "ml": 33})
    r = mundo.cafe("10:00", leche={"nombre": "leche semidesnatada", "ml": 100})
    assert _toma(r["dia"], "10:00")["leche_kcal"] == 46


# -- R7: the milk said to the team ------------------------------------------------------------------------------------------------

def test_un_cafe_con_la_leche_del_equipo_no_admite_otra(mundo):  # R7 · R-597, C-775
    toma = mundo.cafe("08:00")["toma"]
    assert mundo.equipo_dice(nombre="leche de soja", ml=100, kcal=33, cafes=["08:00"]).startswith("Hecho")
    antes = mundo.volcado()
    r = mundo.cambiar(toma["id"], leche={"nombre": "leche entera", "ml": 100, "kcal": 64})
    assert r.status_code == 422 and "leche de soja" in r.json()["error"]
    assert mundo.volcado() == antes
    (leche,) = mundo.dia()["suplementacion"]["leches"]
    assert (leche["origen"], leche["cafes"], leche["nombre"]) == ("equipo", [toma["id"]], "leche de soja")
    assert mundo.cambiar(toma["id"], leche=None).status_code == 200  # emptying never takes the team's away
    assert len(mundo.leches()) == 1


def test_la_del_equipo_sin_cafes_va_a_los_que_no_llevan_otra(mundo):  # R7 · R-597
    for hora in ("08:00", "11:00"):
        mundo.cafe(hora)
    mundo.cafe("17:00", leche=SEMI)
    assert mundo.equipo_dice(nombre="leche de soja", ml=200, kcal=66).startswith("Hecho")
    dia = mundo.dia()
    assert [(t["leche_ml"], t["leche_kcal"]) for t in dia["suplementacion"]["tomas"]] == [(100, 33), (100, 33),
                                                                                       (100, 46)]
    assert dia["total_kcal"] == 1200 + 66 + 46 and dia["suplementacion"]["leche"]["kcal"] == 112


def test_el_equipo_con_el_mismo_nombre_no_toca_la_de_la_app(mundo):  # R7 · R-597
    mundo.cafe("08:00", leche=SEMI)
    mundo.cafe("11:00")
    assert mundo.equipo_dice(nombre="leche semidesnatada", ml=50, kcal=23).startswith("Hecho: apuntada")
    assert mundo.leches() == [("leche semidesnatada", 100, "ml", 46), ("leche semidesnatada", 50, "ml", 23)]
    assert mundo.equipo_dice(nombre="leche semidesnatada", ml=60, kcal=28).startswith("Hecho: cambiada")  # its own
    assert mundo.leches() == [("leche semidesnatada", 100, "ml", 46), ("leche semidesnatada", 60, "ml", 28)]
    assert [t["leche_ml"] for t in mundo.dia()["suplementacion"]["tomas"]] == [100, 60]
    antes = mundo.volcado()
    r = mundo.equipo_dice(nombre="leche de soja", ml=50, kcal=17, cafes=["08:00"])
    assert "ya lleva otra leche" in r and mundo.volcado() == antes


# -- R8: the coffee goes and its own milk with it -------------------------------------------------------------------------------------

def test_borrar_un_cafe_quita_su_leche(mundo):  # R8 · R-598, C-776
    toma = mundo.cafe(leche=SEMI)["toma"]
    r = mundo.borrar(toma["id"])
    assert r.json()["dia"]["total_kcal"] == 1200 and mundo.leches() == []


def test_marcar_solo_un_cafe_quita_su_leche(mundo):  # R8 · R-598
    toma = mundo.cafe(leche=SEMI)["toma"]
    r = mundo.cambiar(toma["id"], solo=True)
    assert r.json()["dia"]["total_kcal"] == 1200 and mundo.leches() == []


@pytest.mark.parametrize("solo", [True, False])
def test_tambien_la_que_se_dijo_al_equipo_solo_para_el(mundo, solo):  # R8 · R-598
    toma = mundo.cafe("08:00")["toma"]
    mundo.equipo_dice(nombre="leche de soja", ml=100, kcal=33, cafes=["08:00"])
    r = mundo.cambiar(toma["id"], solo=True) if solo else mundo.borrar(toma["id"])
    assert r.json()["dia"]["total_kcal"] == 1200


@pytest.mark.parametrize("cafes", [["08:00", "11:00"], None])
def test_la_de_varios_o_sin_cafes_sigue_como_hoy(mundo, cafes):  # R8 · R-598, R-577
    uno, otro = mundo.cafe("08:00")["toma"], mundo.cafe("11:00")["toma"]
    mundo.equipo_dice(nombre="leche de soja", ml=200, kcal=66, cafes=cafes)
    r = mundo.borrar(uno["id"])
    assert r.json()["dia"]["total_kcal"] == 1266
    assert _toma(r.json()["dia"], "11:00")["leche_ml"] == 200
    r = mundo.cambiar(otro["id"], solo=True)  # the last one left: «a lo largo del día», as today
    assert r.json()["dia"]["total_kcal"] == 1266 and r.json()["dia"]["suplementacion"]["leche"]["repartida"] is False


def test_un_cafe_que_ya_era_solo_no_pierde_nada_al_cambiarlo(mundo):  # R8: only marking it «solo» takes its milk
    toma = mundo.cafe("08:00")["toma"]
    mundo.equipo_dice(nombre="leche de soja", ml=100, kcal=33, cafes=["08:00"])
    mundo.sql("UPDATE toma_suplemento SET solo = 1")  # as a store of before could have it
    r = mundo.cambiar(toma["id"], solo=True, hora="08:30")
    assert r.json()["dia"]["total_kcal"] == 1233


# -- R9: the store of today ---------------------------------------------------------------------------------------------------------------

_LECHE_186 = """
CREATE TABLE copia_leche AS SELECT alimento_id, dia, cafes FROM leche_cafes;
DROP TABLE leche_cafes;
CREATE TABLE leche_cafes (
    alimento_id INTEGER PRIMARY KEY,
    dia TEXT NOT NULL,
    cafes TEXT
);
CREATE INDEX IF NOT EXISTS idx_leche_cafes_dia ON leche_cafes(dia);
INSERT INTO leche_cafes (alimento_id, dia, cafes) SELECT alimento_id, dia, cafes FROM copia_leche;
DROP TABLE copia_leche;
"""


def _como_hoy(mundo: Mundo) -> None:
    """A store with the table of the 186: a soy milk in two coffees and another one without coffees said."""
    for hora in ("08:00", "11:00", "17:00"):
        mundo.cafe(hora)
    mundo.equipo_dice(nombre="leche de soja", ml=200, kcal=66, cafes=["08:00", "11:00"])
    mundo.equipo_dice(nombre="leche entera", ml=50, kcal=32)
    mundo.sql(_LECHE_186)


def test_la_base_de_hoy_se_abre_sola_con_las_mismas_leches(mundo):  # R9
    _como_hoy(mundo)
    antes = mundo.volcado()
    tomas, _horas, leches = leer_todo(mundo.db)  # the context reads it before it is migrated, without writing
    assert mundo.volcado() == antes
    reparto = [t["leche_ml"] for t in resumen_dia(tomas[HOY.isoformat()], leches[HOY.isoformat()])["tomas"]]
    assert reparto == [100, 100, 50]

    r = Suplementacion(mundo.db).resumen(HOY)
    assert [t["leche_ml"] for t in r["tomas"]] == reparto
    assert [(x["nombre"], x["ml"], x["kcal"], x["horas"], x["origen"]) for x in r["leches"]] == [
        ("leche de soja", 200, 66, ["08:00", "11:00"], "equipo"), ("leche entera", 50, 32, ["17:00"], "equipo")]
    assert mundo.dia()["total_kcal"] == 1298
    despues = mundo.volcado()
    Suplementacion(mundo.db)  # opened twice, nothing changes
    assert mundo.volcado() == despues
    assert [x for x in despues if "leche_cafes" not in x] == [x for x in antes if "leche_cafes" not in x]
