"""Unit 189 (REC-97 of `preguntar-equipo`, R-585..R-589, C-763..C-767): `get_contexto` by parts.

Without arguments the team of the PC gets a summary that fits one read of the tool: the last 7 days, every other part
but the old weeks (`semanas`), and `partes_disponibles` with the size of each part asked whole. With `partes` it gets
only those (plus the instructions and the date of today, always); with `dias` (1 to 56), that many days back. A part
that does not exist or days out of range say what to fix and give no data. Asking every part with 56 days gives the
same data as the whole context of today (`texto_contexto`, unchanged), plus `partes_disponibles`.

Over a temporary SQLite with the clock fixed; every datum is invented. Nothing talks to Anthropic, Garmin or Google.
"""
from __future__ import annotations

import asyncio
import json
from datetime import date, datetime, timedelta

import pytest

from tridata.conversaciones.contexto import DIAS_DIA_A_DIA, INSTRUCCIONES
from tridata.conversaciones.desde_pc import contexto, montar_equipo, nota_desde_pc
from tridata.conversaciones.medicos import TranscripcionMedica, ValorMedico
from tridata.mcp_server import INSTRUCTIONS, build_server
from tridata.models import DailyStats
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, Alimento, RegistroComidas, RegistroPeso
from tridata.plan import Planes
from tridata.storage import DataStore

HOY = date(2026, 11, 21)  # a Saturday
AHORA = datetime(2026, 11, 21, 9, 30)
SIEMPRE = ("hoy", "dia_semana", "calendario")
GLUCOSA = "glucosa inventada 189"


def _hace(n: int) -> date:
    return HOY - timedelta(days=n)


def _plan() -> dict:
    return {"nombre": "Plan Inventado 189", "apartados": [{"titulo": "Semanas", "parte": "previsto"}],
            "carreras": [{"apartado": 0, "nombre": "Maratón inventado 189", "fecha": "2027-02-14", "objetivo": "3:10",
                          "estado": "pendiente", "principal": True}],
            "semanas": [], "sesiones": [{"apartado": 0, "fecha": "2026-11-22", "titulo": "Tirada inventada 189",
                                         "bloques": ["1h20 suave"], "clave": True}],
            "nutricion": [], "notas": [],
            "incidencias": [{"apartado": 0, "fecha": "2026-11-18", "texto": "Molestia inventada en el sóleo"}]}


class Mundo:
    """A temporary SQLite with invented foods and steps every day of the last 120 days (so there are old weeks), a
    weight, a plan in course with an incident, a note of the team and a medical transcription already made."""

    def __init__(self, tmp_path) -> None:
        self.db = tmp_path / "data.sqlite3"
        Ajustes(self.db).cambiar({"basal_kcal": 1650, "kcal_por_paso": 0.04, "pasos_por_defecto": 9000,
                                  "objetivo_pct": -10}, desde=DESDE_SIEMPRE)
        Ajustes(self.db).anadir_carrera("10K inventado 189", "2026-12-13", 1)
        self.store = DataStore(self.db)
        registro = RegistroComidas(self.db)
        for n in range(120):
            dia = _hace(n)
            registro.guardar([Alimento(nombre=f"alimento inventado del {dia.isoformat()}", dia=dia, cantidad=100,
                                       unidad="g", kcal=300 + n)], hoy=HOY, texto="inventado", sin_cambios=True)
            self.store.save_daily_stats(DailyStats(stat_date=dia, steps=8000 + n, resting_hr=47))
        RegistroPeso(self.db).apuntar(HOY, 71.3, hoy=HOY)
        Planes(self.db).crear(_plan(), AHORA)
        carpeta = tmp_path / "medicos"
        carpeta.mkdir()
        (carpeta / "analitica-inventada.pdf").write_bytes(b"%PDF-1.4 inventado 189")
        self.equipo = montar_equipo(self.db, store=self.store, medicos_dir=carpeta,
                                    token=tmp_path / "google-token.json", hoy=lambda: HOY, ahora=lambda: AHORA)
        nombre, huella = self.equipo.medicos.pdf("analitica-inventada.pdf")
        self.equipo.medicos.guardar(nombre, huella, TranscripcionMedica(
            tipo="analitica", titulo="Analítica inventada", fecha="2026-10-02", notas=[],
            valores=[ValorMedico(prueba=GLUCOSA, valor="88", unidad="mg/dL", rango=None, fecha=None)]))
        assert nota_desde_pc(self.equipo, "entrenador", "Nota inventada del entrenador").startswith("Hecho")
        self.server = build_server(self.store, equipo=self.equipo)

    def llamar(self, argumentos: dict | None = None) -> str:
        resultado = asyncio.run(self.server.call_tool("get_contexto", argumentos or {}))
        assert not resultado.is_error, resultado
        return "".join(c.text for c in resultado.content)

    def entero(self) -> tuple[str, str, dict]:
        """The whole context of today, as `texto_contexto` gives it: instructions, medical block, data."""
        instrucciones, medico, datos = contexto(self.equipo).bloques
        return instrucciones, medico, json.loads(datos)


def _datos(texto: str) -> dict:
    """The JSON block of an answer: the last block."""
    return json.loads(texto.rsplit("\n\n", 1)[-1])


@pytest.fixture(scope="module")
def mundo(tmp_path_factory) -> Mundo:
    return Mundo(tmp_path_factory.mktemp("contexto189"))


def _partes(datos_enteros: dict) -> set[str]:
    return set(datos_enteros) - set(SIEMPRE) | {"medico"}


# -- R1 · R-585, C-763 -----------------------------------------------------------------------------------------------

def test_solo_plan_e_incidencias(mundo):  # R1
    texto = mundo.llamar({"partes": ["plan", "incidencias"]})
    instrucciones, _, entero = mundo.entero()
    assert texto.startswith(instrucciones)
    assert GLUCOSA not in texto  # no medical part
    datos = _datos(texto)
    assert set(datos) == {*SIEMPRE, "plan", "incidencias", "partes_disponibles"}
    for clave in SIEMPRE:
        assert datos[clave] == entero[clave], clave
    assert datos["plan"] == entero["plan"] and datos["plan"]["nombre"] == "Plan Inventado 189"
    assert datos["incidencias"] == entero["incidencias"]
    assert "Molestia inventada en el sóleo" in json.dumps(datos["incidencias"], ensure_ascii=False)
    assert set(datos["partes_disponibles"]) == _partes(entero)


# -- R2 · R-586, C-764 -----------------------------------------------------------------------------------------------

def test_dias_35_de_hoy_hacia_atras(mundo):  # R2
    datos = _datos(mundo.llamar({"partes": ["dias"], "dias": 35}))
    dias = datos["dias"]
    assert len(dias) == 35
    assert dias[-1]["fecha"] == HOY.isoformat() and dias[0]["fecha"] == _hace(34).isoformat()
    con = [d for d in dias if "comidas" in d]
    sin = [d for d in dias if "comidas" not in d]
    assert len(con) == 14 and len(sin) == 21
    assert all(d["fecha"] >= _hace(13).isoformat() for d in con)
    assert all("kcal_comidas" in d for d in sin)
    _, _, entero = mundo.entero()
    assert dias == entero["dias"][-35:]  # the same days as in the whole context
    assert set(datos) == {*SIEMPRE, "dias", "partes_disponibles"}


def test_parte_dias_sin_dias_va_con_56(mundo):  # R2
    datos = _datos(mundo.llamar({"partes": ["dias"]}))
    _, _, entero = mundo.entero()
    assert len(datos["dias"]) == DIAS_DIA_A_DIA == 56
    assert datos["dias"] == entero["dias"]


def test_dias_sin_partes_es_el_resumen_con_esos_dias(mundo):  # R2 + R3
    datos = _datos(mundo.llamar({"dias": 20}))
    _, _, entero = mundo.entero()
    assert datos["dias"] == entero["dias"][-20:]
    assert "semanas" not in datos and "plan" in datos and "macros" in datos


# -- R3 · R-587, C-765 (criterio portante) ---------------------------------------------------------------------------

def test_sin_nada_es_el_resumen_de_7_dias(mundo):  # R3 (portante)
    texto = mundo.llamar()
    instrucciones, medico, entero = mundo.entero()
    assert texto.startswith(instrucciones)
    assert medico in texto and GLUCOSA in texto  # the medical part is in the summary
    datos = _datos(texto)
    assert "semanas" in entero and entero["semanas"]  # there are old weeks to leave out
    assert "semanas" not in datos
    assert [d["fecha"] for d in datos["dias"]] == [_hace(n).isoformat() for n in range(6, -1, -1)]
    assert datos["dias"] == entero["dias"][-7:]
    for clave in set(entero) - {"semanas", "dias"}:  # everything else, as in the whole one
        assert datos[clave] == entero[clave], clave
    assert len(texto) < len("\n\n".join(contexto(mundo.equipo).bloques))


def test_partes_disponibles_con_su_tamano(mundo):  # R3: the sizes do not lie
    datos = _datos(mundo.llamar())
    _, medico, entero = mundo.entero()
    disponibles = datos["partes_disponibles"]
    assert set(disponibles) == _partes(entero)
    for clave, tamano in disponibles.items():
        if clave == "medico":
            assert tamano == len(medico)
        else:
            assert tamano == len(json.dumps(entero[clave], ensure_ascii=False, sort_keys=True,
                                            separators=(",", ":"))), clave
    # `dias` measured whole (56 days), not the 7 of the summary
    assert disponibles["dias"] > len(json.dumps(datos["dias"], ensure_ascii=False, separators=(",", ":")))


def test_una_parte_vacia_no_sale(mundo):  # R3: as in the whole context, what has nothing is not there
    _, _, entero = mundo.entero()
    assert "eventos" not in entero
    assert "eventos" not in _datos(mundo.llamar())["partes_disponibles"]


# -- R4 · R-588, C-766 -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("argumentos", [{"partes": ["cenas"]}, {"partes": ["plan", "cenas"]}, {"dias": 0},
                                        {"dias": 90}, {"partes": ["dias"], "dias": 57}, {"dias": -3}])
def test_parte_o_dias_que_no_valen(mundo, argumentos):  # R4
    texto = mundo.llamar(argumentos)
    assert "1 a 56" in texto
    for parte in ("dias", "plan", "incidencias", "macros", "medico"):
        assert parte in texto, parte
    assert "{" not in texto and GLUCOSA not in texto  # no JSON of data, no medical transcription
    assert "Plan Inventado 189" not in texto and "alimento inventado" not in texto
    assert not texto.startswith(INSTRUCCIONES[:200])
    if "cenas" in json.dumps(argumentos):
        assert "«cenas»" in texto


# -- R5 · R-589, C-767 -----------------------------------------------------------------------------------------------

def test_instrucciones_dicen_como_pedir_mas(mundo):  # R5
    tools = {t.name: t for t in asyncio.run(mundo.server.list_tools())}
    descripcion = tools["get_contexto"].description
    for texto, siete, partes, dias, comidas in (
            (INSTRUCCIONES, "resumen de 7 días", "partes", "56", "get_comidas"),
            (descripcion, "summary of 7 days", "partes", "56", "get_comidas"),
            (INSTRUCTIONS, "summary of 7 days", "partes", "56", "get_comidas")):
        for frase in (siete, partes, dias, comidas):
            assert frase in texto, frase
    assert "partes_disponibles" in INSTRUCCIONES and "partes_disponibles" in descripcion
    assert "Andrés" not in descripcion and "Andrés" not in INSTRUCTIONS
    esquema = tools["get_contexto"].input_schema["properties"]
    assert set(esquema) == {"partes", "dias"}
    assert "required" not in tools["get_contexto"].input_schema or not tools["get_contexto"].input_schema["required"]


# -- R6 (no cambia) --------------------------------------------------------------------------------------------------

def test_todo_pedido_con_56_dias_es_el_entero(mundo):  # R6
    instrucciones, medico, entero = mundo.entero()
    todas = sorted(_partes(entero))
    texto = mundo.llamar({"partes": todas, "dias": 56})
    bloques = texto.split("\n\n")
    assert texto.startswith(instrucciones + "\n\n" + medico + "\n\n")
    datos = json.loads(bloques[-1])
    disponibles = datos.pop("partes_disponibles")
    assert datos == entero
    assert set(disponibles) == set(todas)
    assert texto == "\n\n".join((instrucciones, medico, bloques[-1]))
