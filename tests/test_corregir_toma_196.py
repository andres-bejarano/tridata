"""Unit 196 (REC-98 of `apuntar-comida`, R-590..R-593, and R-598 of REC-99): a dose already logged is corrected or
removed by the team of the PC — `preparar_toma` (shows it, writes nothing) and `corregir_toma` (with that fingerprint).

Integration through the MCP server over a temporary SQLite with the clock fixed. Every value is invented; nothing
talks to Anthropic, Garmin or Google. Plans: C-768, C-769, C-770, C-771, C-776.
"""
from __future__ import annotations

import asyncio
import re
import sqlite3
from datetime import date, datetime
from pathlib import Path

import pytest

from tridata.conversaciones.desde_pc import contexto, montar_equipo
from tridata.mcp_server import build_server
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, Alimento, RegistroComidas
from tridata.nutricion.suplementacion import Suplementacion
from tridata.storage import DataStore

HOY = date(2026, 10, 26)
DIA = date(2026, 10, 24)
AHORA = datetime(2026, 10, 26, 21, 40)
SOLUBLE = {"que": "cafe", "forma": "soluble", "cucharadas": 1.5, "gramos": 2, "hora": "10:00", "mg": 75}


class Mundo:
    """An invented day of 1.200 kcal and the team of the PC over it."""

    def __init__(self, tmp_path: Path) -> None:
        self.db = tmp_path / "data.sqlite3"
        Ajustes(self.db).cambiar({"basal_kcal": 1650, "kcal_por_paso": 0.04, "pasos_por_defecto": 9000,
                                  "objetivo_pct": -10}, desde=DESDE_SIEMPRE)
        self.registro = RegistroComidas(self.db)
        self.registro.guardar([Alimento(nombre="arroz inventado", dia=DIA, cantidad=300, unidad="g", kcal=1200)],
                              hoy=HOY, texto="arroz", sin_cambios=True)
        self.equipo = montar_equipo(self.db, store=DataStore(self.db), token=tmp_path / "google-token.json",
                                    hoy=lambda: HOY, ahora=lambda: AHORA)
        self.server = build_server(DataStore(self.db), equipo=self.equipo)

    @property
    def sup(self) -> Suplementacion:
        return Suplementacion(self.db)

    def toma(self, **datos) -> dict:
        return self.sup.apuntar(DIA, datos, hoy=HOY, ahora=AHORA)

    def llamar(self, nombre: str, argumentos: dict) -> str:
        resultado = asyncio.run(self.server.call_tool(nombre, argumentos))
        assert not resultado.is_error, resultado
        return "".join(c.text for c in resultado.content)

    def preparar(self, **args) -> str:
        return self.llamar("preparar_toma", {"dia": DIA.isoformat(), **args})

    def corregir(self, huella: str, papel: str = "nutricionista", **args) -> str:
        return self.llamar("corregir_toma", {"papel": papel, "dia": DIA.isoformat(), "huella": huella, **args})

    def con_el_si(self, **args) -> str:
        """Shown first (writing nothing), then done with that fingerprint."""
        antes = self.volcado()
        visto = self.preparar(**args)
        assert self.volcado() == antes, "preparar_toma does not write"
        return self.corregir(_huella(visto), **args)

    def leche(self, ml: float, kcal: float, cafes: list[str] | None, nombre: str = "leche de soja") -> str:
        r = self.llamar("apuntar_leche_cafes", {"papel": "nutricionista", "dia": DIA.isoformat(), "nombre": nombre,
                                                "ml": ml, "kcal": kcal, "cafes": cafes})
        assert r.startswith("Hecho"), r
        return r

    def kcal(self) -> float:
        return sum(a["kcal"] or 0 for a in self.registro.apuntes_del_dia(DIA))

    def volcado(self) -> list[str]:
        conn = sqlite3.connect(self.db)
        try:
            return list(conn.iterdump())
        finally:
            conn.close()


def _huella(texto: str) -> str:
    hallada = re.search(r"Huella: (\w+)", texto)
    assert hallada, texto
    return hallada.group(1)


@pytest.fixture
def mundo(tmp_path) -> Mundo:
    return Mundo(tmp_path)


# -- R1: shown before and after, then that same dose changed --------------------------------------------------------------

def test_corregir_un_soluble_ensena_y_cambia_esa_misma_toma(mundo):  # R1 · R-590, C-768
    toma = mundo.toma(**SOLUBLE)
    mundo.toma(que="cafe", forma="doble", hora="16:00", mg=130)
    cambios = {"gramos": 1.5, "mg": 55}
    antes = mundo.volcado()
    visto = mundo.preparar(cual="10:00", cambios=cambios)
    assert mundo.volcado() == antes
    assert "1.5 cucharadas de 2 g" in visto and "75 mg" in visto  # as it is
    assert "1.5 cucharadas de 1.5 g" in visto and "55 mg" in visto  # as it would be
    assert "«sí»" in visto and "corregir_toma" in visto

    hecho = mundo.corregir(_huella(visto), cual="10:00", cambios=cambios, texto="eran de 1,5 g")
    assert hecho.startswith("Hecho"), hecho
    tomas = mundo.sup.tomas_del_dia(DIA)
    assert len(tomas) == 2
    assert {**tomas[0], "mg_estimado": None} == {**toma, "gramos": 1.5, "mg": 55, "mg_estimado": None}
    assert mundo.sup.resumen(DIA)["cafeina_mg"] == 185  # 20 mg less
    assert mundo.kcal() == 1200


@pytest.mark.parametrize("toma, cual, cambios, queda", [
    (SOLUBLE, "soluble", {"hora": "9:30"}, {"hora": "09:30", "mg": 75}),
    (SOLUBLE, "10:00", {"cucharadas": 2, "mg": 90}, {"cucharadas": 2, "mg": 90}),
    (SOLUBLE, "el café de las 10:00", {"forma": "doble", "mg": 130}, {"forma": "doble", "mg": 130}),
    (SOLUBLE, "10:00", {"solo": True}, {"solo": True, "mg": 75}),
    ({"que": "cafe", "forma": "italiana", "gramos": 20, "fraccion": 0.5, "hora": "08:00", "mg": 90}, "italiana",
     {"fraccion": 1, "mg": 180}, {"fraccion": 1, "mg": 180, "gramos": 20}),
    ({"que": "b12", "hora": "09:00", "dosis": "1000 µg"}, "B12", {"dosis": "2000 µg", "hora": "08:00"},
     {"dosis": "2000 µg", "hora": "08:00"}),
    ({"que": "gel", "producto": "Gel de prueba", "mg": 100, "sodio_mg": 50, "cantidad": 1, "minuto": 60}, "min 60",
     {"minuto": 75, "cantidad": 2}, {"minuto": 75, "cantidad": 2, "mg": 200, "sodio_mg": 100}),
    ({"que": "gel", "producto": "Gel de prueba", "mg": 100, "minuto": 60}, "gel de prueba",
     {"producto": "Gel inventado", "mg": 75, "hora": "11:00", "minuto": None},
     {"producto": "Gel inventado", "mg": 75, "hora": "11:00", "minuto": None}),
    ({"que": "sal", "sodio_mg": 300, "hora": "12:00"}, "pastilla de sal", {"sodio_mg": 250}, {"sodio_mg": 250}),
])
def test_vale_para_cada_toma_y_cada_dato(mundo, toma, cual, cambios, queda):  # R1 · R-590
    previa = mundo.toma(**toma)
    hecho = mundo.con_el_si(cual=cual, cambios=cambios)
    assert hecho.startswith("Hecho"), hecho
    (ahora,) = mundo.sup.tomas_del_dia(DIA)
    assert ahora["id"] == previa["id"]
    assert {k: ahora[k] for k in queda} == queda


def test_un_producto_guardado_trae_sus_valores(mundo):  # R1: the product, as when it is logged (109)
    mundo.sup.guardar_producto({"nombre": "Gel fuerte", "tipo": "gel", "mg_cafeina": 150, "sodio_mg": 20})
    mundo.toma(que="gel", producto="Gel de prueba", mg=100, minuto=60)
    assert mundo.con_el_si(cual="gel", cambios={"producto": "gel fuerte"}).startswith("Hecho")
    (gel,) = mundo.sup.tomas_del_dia(DIA)
    assert (gel["producto"], gel["mg"], gel["sodio_mg"]) == ("Gel fuerte", 150, 20)


def test_queda_apuntado_en_desde_el_pc(mundo):  # R1: as every change of the team
    mundo.toma(**SOLUBLE)
    hecho = mundo.con_el_si(cual="10:00", cambios={"hora": "10:30"})
    conv = mundo.equipo.conversaciones
    (una,) = [c for c in conv.lista() if c["titulo"] == "Desde el PC"]
    mensajes = conv.mensajes(una["id"])
    assert [m["papel"] for m in mensajes] == ["nutricionista"] and hecho in mensajes[0]["texto"]


@pytest.mark.parametrize("cambios, motivo", [
    ({"hora": "25:00"}, "hora"), ({"mg": -4}, "negativ"), ({"minuto": 30}, "minuto"), ({"solo": "no"}, "solo"),
    ({"que": "b12"}, "que"), ({}, "cambi"), ({"hora": "10:00"}, "ya está"), ({"hora": None}, "hora"),
])
def test_un_cambio_que_no_vale_no_prepara_nada(mundo, cambios, motivo):  # R1, R3: why, and nothing written
    mundo.toma(**SOLUBLE)
    antes = mundo.volcado()
    respuesta = mundo.preparar(cual="10:00", cambios=cambios)
    assert "Huella" not in respuesta and motivo in respuesta, respuesta
    assert mundo.volcado() == antes


# -- R2: removed ----------------------------------------------------------------------------------------------------------

def test_quitar_una_toma(mundo):  # R2 · R-591, C-769
    mundo.toma(**SOLUBLE)
    mundo.toma(que="cafe", forma="doble", hora="17:00", mg=130)
    visto = mundo.preparar(cual="17:00", quitar=True)
    assert "café doble a las 17:00" in visto and len(mundo.sup.tomas_del_dia(DIA)) == 2
    assert mundo.corregir(_huella(visto), cual="17:00", quitar=True).startswith("Hecho")
    assert [t["hora"] for t in mundo.sup.tomas_del_dia(DIA)] == ["10:00"]
    assert mundo.sup.resumen(DIA)["cafeina_mg"] == 75


def test_quitar_y_cambiar_a_la_vez_no_vale(mundo):  # R2: one thing or the other
    mundo.toma(**SOLUBLE)
    respuesta = mundo.preparar(cual="10:00", quitar=True, cambios={"mg": 55})
    assert "Huella" not in respuesta


# -- R3: none, several, or changed since it was shown ------------------------------------------------------------------------

def test_ninguna_o_varias_ensena_las_del_dia_y_se_elige_por_numero(mundo):  # R3 · R-592, C-770
    mundo.toma(**SOLUBLE)
    doble = mundo.toma(que="cafe", forma="doble", hora="10:00", mg=130)
    antes = mundo.volcado()
    for cual in ("12:00", "10:00", "té", "min 60"):
        respuesta = mundo.preparar(cual=cual, quitar=True)
        assert "Huella" not in respuesta
        assert "café soluble" in respuesta and "café doble" in respuesta, respuesta
        assert f"número {doble['id']}:" in respuesta
        assert "No se ha hecho nada" in mundo.corregir("abc", cual=cual, quitar=True)
    assert "Huella" not in mundo.preparar(numero=9999, quitar=True)
    assert mundo.volcado() == antes

    assert mundo.con_el_si(numero=doble["id"], quitar=True).startswith("Hecho")
    assert [t["forma"] for t in mundo.sup.tomas_del_dia(DIA)] == ["soluble"]


def test_un_dia_sin_tomas_o_una_fecha_que_no_lo_es(mundo):  # R3
    assert "Huella" not in mundo.preparar(cual="10:00", quitar=True)
    assert "AAAA-MM-DD" in mundo.llamar("preparar_toma", {"dia": "ayer", "cual": "10:00", "quitar": True})


def test_el_numero_de_otro_dia_no_vale(mundo):  # R3: only the doses of the day he said
    de_hoy = mundo.sup.apuntar(HOY, SOLUBLE, hoy=HOY, ahora=AHORA)
    mundo.toma(**SOLUBLE)
    assert "Huella" not in mundo.preparar(numero=de_hoy["id"], quitar=True)


def test_si_cambio_desde_que_se_enseno_no_hace_nada_y_la_ensena_otra_vez(mundo):  # R3 · R-592
    toma = mundo.toma(**SOLUBLE)
    cambios = {"gramos": 1.5, "mg": 55}
    huella = _huella(mundo.preparar(cual="10:00", cambios=cambios))
    mundo.sup.cambiar(toma["id"], {"cucharadas": 2, "mg": 100})
    antes = mundo.volcado()
    respuesta = mundo.corregir(huella, cual="10:00", cambios=cambios)
    assert not respuesta.startswith("Hecho") and "2 cucharadas de 2 g" in respuesta
    assert _huella(respuesta) != huella
    assert mundo.volcado() == antes
    # another change than the one shown is not done either
    assert not mundo.corregir(_huella(respuesta), cual="10:00", cambios={"gramos": 1, "mg": 40}).startswith("Hecho")
    assert mundo.volcado() == antes


def test_un_papel_desconocido_no_corrige(mundo):
    mundo.toma(**SOLUBLE)
    huella = _huella(mundo.preparar(cual="10:00", quitar=True))
    antes = mundo.volcado()
    for papel in ("cocinero", "psicologo"):
        assert not mundo.corregir(huella, papel=papel, cual="10:00", quitar=True).startswith("Hecho")
    assert mundo.volcado() == antes


# -- R4: another coffee without its mg ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("cambios", [{"gramos": 1.5}, {"forma": "doble"}, {"cucharadas": 2}, {"fraccion": 0.5},
                                     {"gramos": 1.5, "mg": None}])
def test_cambiar_el_cafe_sin_sus_mg_no_prepara_nada(mundo, cambios):  # R4 · R-593, C-771
    mundo.toma(**SOLUBLE)
    antes = mundo.volcado()
    respuesta = mundo.preparar(cual="10:00", cambios=cambios)
    assert "faltan" in respuesta and "mg" in respuesta and "Huella" not in respuesta
    assert not mundo.corregir("abc", cual="10:00", cambios=cambios).startswith("Hecho")
    assert mundo.volcado() == antes


# -- R8 by the team: the milk said only for that coffee goes with it ----------------------------------------------------------

@pytest.mark.parametrize("que_hace, quedan", [({"quitar": True}, 0), ({"cambios": {"solo": True}}, 1)])
def test_la_leche_solo_suya_se_va_con_el_cafe_y_se_avisa(mundo, que_hace, quedan):  # R8 · R-598, C-776
    mundo.toma(que="cafe", forma="doble", hora="10:00", mg=130)
    mundo.leche(100, 46, ["10:00"])
    assert mundo.kcal() == 1246
    visto = mundo.preparar(cual="10:00", **que_hace)
    assert "leche de soja" in visto and "46 kcal" in visto
    hecho = mundo.corregir(_huella(visto), cual="10:00", **que_hace)
    assert hecho.startswith("Hecho") and "46 kcal" in hecho
    assert mundo.kcal() == 1200 and mundo.sup.leches_del_dia(DIA) == []
    assert len(mundo.sup.tomas_del_dia(DIA)) == quedan


@pytest.mark.parametrize("cafes", [["10:00", "16:00"], None])
def test_la_leche_de_varios_o_sin_cafes_sigue(mundo, cafes):  # R8 · R-598, R-577
    mundo.toma(que="cafe", forma="doble", hora="10:00", mg=130)
    mundo.toma(que="cafe", forma="doble", hora="16:00", mg=130)
    mundo.leche(200, 66, cafes)
    visto = mundo.preparar(cual="10:00", quitar=True)
    assert "66 kcal" not in visto and "leche de soja" not in visto
    assert mundo.corregir(_huella(visto), cual="10:00", quitar=True).startswith("Hecho")
    assert mundo.kcal() == 1266
    assert [t["leche_ml"] for t in mundo.sup.resumen(DIA)["tomas"]] == [200]


def test_si_la_leche_cambio_desde_que_se_enseno_se_ensena_otra_vez(mundo):  # R3 + R8: what he said «sí» to
    mundo.toma(que="cafe", forma="doble", hora="10:00", mg=130)
    huella = _huella(mundo.preparar(cual="10:00", quitar=True))
    mundo.leche(100, 46, ["10:00"])
    respuesta = mundo.corregir(huella, cual="10:00", quitar=True)
    assert not respuesta.startswith("Hecho") and "46 kcal" in respuesta
    assert mundo.kcal() == 1246


# -- the tools and the instructions --------------------------------------------------------------------------------------------

def test_las_herramientas_y_las_instrucciones(mundo):
    tools = {t.name: t for t in asyncio.run(mundo.server.list_tools())}
    preparar, corregir = tools["preparar_toma"], tools["corregir_toma"]
    assert preparar.annotations.read_only_hint and not corregir.annotations.read_only_hint
    assert set(preparar.input_schema["required"]) == {"dia"}
    assert set(corregir.input_schema["required"]) == {"papel", "dia", "huella"}
    for t in (preparar, corregir):
        assert {"cual", "numero", "cambios", "quitar"} <= set(t.input_schema["properties"])
        assert "«sí»" in t.description and "the athlete" in t.description and "Andrés" not in t.description
    instrucciones = contexto(mundo.equipo).bloques[0]
    assert "preparar_toma" in instrucciones and "corregir_toma" in instrucciones
