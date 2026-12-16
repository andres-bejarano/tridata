"""Unit 158a (REC-81 of `apuntar-fuerza`): the team writes down what was done in the gym with the athlete's «sí».

End to end through the MCP (`build_server(..., equipo=)`) over a temporary SQLite with invented activities:
R1 (R-473, G-89, C-594) `preparar_fuerza` writes nothing; R2 (portante) `apuntar_fuerza` only with that fingerprint;
R4/R9 (R-474) the session of Garmin; R5 (C-591) replace and remove; R6 (R-475) `get_fuerza`; R7 (R-476) progression;
R8 (G-90) the names. Every name, kg and activity is invented.
"""
from __future__ import annotations

import asyncio
import json
import re
import sqlite3
from datetime import date, datetime, timedelta

import pytest

from tridata.conversaciones import Conversaciones
from tridata.conversaciones.desde_pc import TITULO, montar_equipo
from tridata.mcp_server import INSTRUCTIONS, build_server
from tridata.models import Activity
from tridata.storage import DataStore

HOY = date(2026, 12, 14)  # a Monday
AHORA = datetime(2026, 12, 14, 19, 30)
HUELLA = re.compile(r"Huella: (\w+)")
CONTADO = [
    {"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 60},
    {"nombre": "Peso muerto", "series": 3, "reps": 6, "kg": 80},
    {"nombre": "Remo", "no_hecho": True, "nota": "molestia en el hombro"},
]


def _gym(ident: str, dia: date, nombre: str = "Fuerza inventada", minutos: int = 45) -> Activity:
    return Activity(activity_id=ident, activity_date=dia, activity_type="strength_training", name=nombre,
                    duration_seconds=minutos * 60)


class Mundo:
    def __init__(self, tmp_path) -> None:
        self.db = tmp_path / "data.sqlite3"
        self.store = DataStore(self.db)
        self.store.save_activities([
            Activity(activity_id="r1", activity_date=HOY, activity_type="running", name="Rodaje inventado",
                     duration_seconds=1800, distance_meters=5000),
            _gym("g-hoy", HOY, "Fuerza inventada", 50),
            _gym("g-mie", HOY - timedelta(days=5), "Gimnasio inventado", 40),  # Wednesday, without a record
        ])
        self.equipo = montar_equipo(self.db, store=self.store, token=tmp_path / "google-token.json",
                                    hoy=lambda: HOY, ahora=lambda: AHORA)
        self.server = build_server(self.store, equipo=self.equipo)

    def llamar(self, nombre: str, argumentos: dict | None = None) -> str:
        resultado = asyncio.run(self.server.call_tool(nombre, argumentos or {}))
        assert not resultado.is_error, resultado
        return "".join(c.text for c in resultado.content)

    def preparar(self, dia: str, ejercicios: list, actividad: str | None = None) -> tuple[str, str]:
        args = {"dia": dia, "ejercicios": ejercicios} | ({"actividad": actividad} if actividad else {})
        texto = self.llamar("preparar_fuerza", args)
        encontrada = HUELLA.search(texto)
        assert encontrada, texto
        return texto, encontrada.group(1)

    def apuntar(self, dia: str, ejercicios: list, actividad: str | None = None, papel: str = "entrenador",
                huella: str | None = None) -> str:
        if huella is None:
            _, huella = self.preparar(dia, ejercicios, actividad)
        args = {"papel": papel, "dia": dia, "ejercicios": ejercicios, "huella": huella}
        return self.llamar("apuntar_fuerza", args | ({"actividad": actividad} if actividad else {}))

    def volcado(self) -> list[str]:
        conn = sqlite3.connect(self.db)
        try:
            return list(conn.iterdump())
        finally:
            conn.close()

    def tablas(self) -> set[str]:
        with sqlite3.connect(self.db) as conn:
            return {f[0] for f in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}

    def registros(self) -> list[tuple]:
        if "fuerza_registro" not in self.tablas():
            return []
        with sqlite3.connect(self.db) as conn:
            return conn.execute("SELECT dia, activity_id, origen, papel, cambiado FROM fuerza_registro").fetchall()

    def mensajes_pc(self) -> list[dict]:
        conversaciones = Conversaciones(self.db)
        pc = [c for c in conversaciones.lista() if c["titulo"] == TITULO]
        return conversaciones.mensajes(pc[0]["id"]) if pc else []


@pytest.fixture
def mundo(tmp_path) -> Mundo:
    return Mundo(tmp_path)


# -- R1 (R-473, G-89, C-594): preparing writes nothing --------------------------------------------------------------

def test_preparar_no_escribe(mundo):  # R1 · C-594
    antes = mundo.volcado()
    texto, _ = mundo.preparar("2026-12-14", CONTADO)
    assert mundo.volcado() == antes
    assert "fuerza_registro" not in mundo.tablas()
    for fila in ("Sentadilla 4 × 8 · 60 kg", "Peso muerto 3 × 6 · 80 kg", "Remo · no lo hizo — molestia en el hombro"):
        assert fila in texto
    assert "lunes 2026-12-14" in texto and "Fuerza inventada" in texto and "50 min" in texto
    assert "«sí»" in texto and "apuntar_fuerza" in texto


# -- R2 (portante, R-473, G-89): only with the fingerprint of the «sí» ------------------------------------------------

def test_apuntar_con_la_huella_guarda_y_deja_mensaje(mundo):  # R2 · G-89
    hecho = mundo.apuntar("2026-12-14", CONTADO)
    assert hecho.startswith("Hecho:")
    assert "Sentadilla 4 × 8 · 60 kg" in hecho
    assert mundo.registros() == [("2026-12-14", "g-hoy", "equipo", "entrenador", "2026-12-14T19:30:00")]
    (mensaje,) = mundo.mensajes_pc()
    assert mensaje["papel"] == "entrenador" and "Sentadilla 4 × 8 · 60 kg" in mensaje["texto"]


@pytest.mark.parametrize("como", ["otra_entrada", "cambio_el_registro", "papel_invalido", "sin_huella"])
def test_apuntar_sin_la_huella_buena_no_guarda(mundo, como):  # R2
    _, huella = mundo.preparar("2026-12-14", CONTADO)
    papel = "entrenador"
    ejercicios = CONTADO
    if como == "otra_entrada":
        ejercicios = [{"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 70}]
    elif como == "cambio_el_registro":
        mundo.apuntar("2026-12-14", [{"nombre": "Press banca", "series": 3, "reps": 10, "kg": 40}])
    elif como == "papel_invalido":
        papel = "fontanero"
    elif como == "sin_huella":
        huella = ""
    antes = mundo.registros()
    mensajes = len(mundo.mensajes_pc())
    respuesta = mundo.apuntar("2026-12-14", ejercicios, papel=papel, huella=huella)
    assert "No se ha hecho nada." in respuesta
    assert not respuesta.startswith("Hecho")
    assert mundo.registros() == antes
    assert len(mundo.mensajes_pc()) == mensajes


def test_entrada_mal_formada_no_guarda(mundo):  # R3 through the team
    respuesta = mundo.llamar("preparar_fuerza", {"dia": "2026-12-14", "ejercicios": [
        {"nombre": "Sentadilla", "series": 21, "reps": 8, "kg": 60}]})
    assert "No se ha hecho nada." in respuesta and "series" in respuesta
    respuesta = mundo.llamar("preparar_fuerza", {"dia": "2026-12-15", "ejercicios": CONTADO})
    assert "futuro" in respuesta and "No se ha hecho nada." in respuesta
    assert "fuerza_registro" not in mundo.tablas()


# -- R4 / R9 (R-474, C-595): the session of Garmin --------------------------------------------------------------------

def test_sesion_dada_que_no_es_de_fuerza(mundo):  # R4
    respuesta = mundo.llamar("preparar_fuerza", {"dia": "2026-12-14", "ejercicios": CONTADO, "actividad": "r1"})
    assert "no es una sesión de fuerza" in respuesta and "No se ha hecho nada." in respuesta


def test_sin_garmin_y_luego_llega_una(mundo):  # R4: it shows linked without anybody doing anything
    mundo.apuntar("2026-12-10", CONTADO)
    assert mundo.registros()[0][1] is None
    assert "sin actividad de Garmin" in mundo.llamar("get_fuerza")
    mundo.store.save_activities([_gym("g-jue", date(2026, 12, 10), "Fuerza que llega tarde", 35)])
    leido = mundo.llamar("get_fuerza")
    jueves = next(b for b in leido.split("\n- ") if "2026-12-10" in b)
    assert "Fuerza que llega tarde" in jueves and "sin actividad de Garmin" not in jueves


def test_dos_sesiones_luego_sin_elegir_y_se_elige(mundo):  # R9
    mundo.apuntar("2026-12-10", CONTADO)
    mundo.store.save_activities([_gym("g-a", date(2026, 12, 10), "Fuerza A"), _gym("g-b", date(2026, 12, 10), "Core B")])
    assert "sin elegir: hay dos sesiones de fuerza ese día" in mundo.llamar("get_fuerza")
    sin_elegir = mundo.llamar("preparar_fuerza", {"dia": "2026-12-10", "ejercicios": CONTADO})
    assert "g-a" in sin_elegir and "g-b" in sin_elegir and "No se ha hecho nada." in sin_elegir
    texto, _ = mundo.preparar("2026-12-10", CONTADO, actividad="g-b")
    assert "Ya había" in texto
    mundo.apuntar("2026-12-10", CONTADO, actividad="g-b")
    assert [(r[0], r[1]) for r in mundo.registros()] == [("2026-12-10", "g-b")]
    assert "sin elegir" not in mundo.llamar("get_fuerza")


# -- R5 (C-591): replace and remove -----------------------------------------------------------------------------------

def test_sustituir_y_quitar(mundo):  # R5 · C-591
    mundo.apuntar("2026-12-14", CONTADO)
    nuevo = [{"nombre": "Press banca", "series": [{"reps": 10, "kg": 40}, {"reps": 8, "kg": 45}, {"reps": 6, "kg": 50}]}]
    texto, _ = mundo.preparar("2026-12-14", nuevo)
    assert "Ya había" in texto and "Sentadilla 4 × 8 · 60 kg" in texto
    assert "Quedaría" in texto and "Press banca 10 / 8 / 6 · 40 / 45 / 50 kg" in texto
    mundo.apuntar("2026-12-14", nuevo)
    leido = mundo.llamar("get_fuerza")
    assert "Press banca 10 / 8 / 6 · 40 / 45 / 50 kg" in leido and "Sentadilla 4 × 8" not in leido
    assert len(mundo.registros()) == 1
    texto, _ = mundo.preparar("2026-12-14", [])
    assert "quitaría" in texto
    assert mundo.apuntar("2026-12-14", []).startswith("Hecho:")
    assert mundo.registros() == []
    assert "Press banca" not in mundo.llamar("get_fuerza")


def test_quitar_lo_que_no_hay(mundo):  # R5: nothing to remove
    respuesta = mundo.llamar("preparar_fuerza", {"dia": "2026-12-14", "ejercicios": []})
    assert "No se ha hecho nada." in respuesta


# -- R6 (R-475): what the team reads -----------------------------------------------------------------------------------

def test_get_fuerza_sin_tablas_no_crea_nada(mundo):  # R6: read only (trap of the 082)
    antes = mundo.volcado()
    leido = mundo.llamar("get_fuerza")
    assert "No hay nada de fuerza apuntado" in leido
    assert "2026-12-09" in leido and "Gimnasio inventado" in leido  # the Wednesday without a record
    assert mundo.volcado() == antes and "fuerza_registro" not in mundo.tablas()


def test_get_fuerza_lee_lo_apuntado(mundo):  # R6 · R-475
    mundo.apuntar("2026-12-14", CONTADO)
    mundo.apuntar("2026-11-29", [{"nombre": "Zancadas", "series": 3, "reps": 10, "kg": 20}])  # 15 days ago: out
    mundo.apuntar("2026-12-01", [{"nombre": "Hip thrust", "series": 3, "reps": 10, "kg": 70}])  # 13 days ago: in
    leido = mundo.llamar("get_fuerza")
    assert "lunes 2026-12-14" in leido and "«Fuerza inventada» (50 min" in leido
    assert "el equipo · entrenador" in leido
    for fila in ("Sentadilla 4 × 8 · 60 kg", "Remo · no lo hizo — molestia en el hombro"):
        assert fila in leido
    assert "Zancadas 3 × 10" not in leido and "Hip thrust 3 × 10 · 70 kg" in leido
    sin_apuntar = leido[leido.index("sin apuntar"):]
    assert "miércoles 2026-12-09" in sin_apuntar and "Gimnasio inventado" in sin_apuntar
    assert "g-hoy" not in sin_apuntar  # it has its record
    assert "Zancadas" in leido[leido.index("Ejercicios ya usados"):]  # the names used, all of them
    entre = mundo.llamar("get_fuerza", {"desde": "2026-11-29", "hasta": "2026-11-29"})
    assert "Zancadas 3 × 10 · 20 kg" in entre and "Sentadilla 4 × 8" not in entre


def test_las_instrucciones_nombran_get_fuerza_y_el_contexto_lleva_la_fuerza(mundo):  # R6
    fuerza = INSTRUCTIONS[INSTRUCTIONS.index("get_fuerza"):]
    assert "preparar_fuerza" in fuerza and "apuntar_fuerza" in fuerza and "«sí»" in fuerza
    assert fuerza.index("«sí»") < fuerza.index("apuntar_fuerza")
    assert "sin apuntar" in fuerza or "not written down" in fuerza
    mundo.apuntar("2026-12-14", CONTADO)
    contexto = mundo.llamar("get_contexto")
    # unit 165 (R-475, «en el contexto que lee el equipo»): the promise of 158a («get_contexto does not carry the
    # strength») changes on purpose: the context now carries what `get_fuerza` says without arguments
    datos = json.loads(contexto.rsplit("\n\n", 1)[-1])
    assert "Sentadilla 4 × 8 · 60 kg" in datos["fuerza"][0]["ejercicios"]
    assert [s["id"] for s in datos["fuerza_sin_apuntar"]] == ["g-mie"]


# -- R7 (R-476, C-597) and R8 (G-90): progression and names --------------------------------------------------------------

def test_progresion_por_el_equipo(mundo):  # R7 · R8
    for i in range(12):
        dia = (HOY - timedelta(days=2 * (11 - i))).isoformat()
        nombre = "sentadilla " if i % 3 == 1 else ("SENTADILLA" if i % 3 == 2 else "Sentadilla")
        mundo.apuntar(dia, [{"nombre": nombre, "series": 4, "reps": 8, "kg": 55 + i * 0.5}],
                      actividad="g-hoy" if dia == HOY.isoformat() else None)
    leido = mundo.llamar("get_fuerza", {"ejercicio": "sentadilla"})
    filas = [linea for linea in leido.splitlines() if linea.startswith("- ")]
    assert len(filas) == 10
    assert "lunes 2026-12-14" in filas[0] and "60,5 kg" in filas[0]
    assert "4 × 8" in filas[0]
    assert "2026-11-22" not in leido  # the 11th and 12th oldest are out
    assert "«Sentadilla»" in leido and "SENTADILLA" not in leido


def test_preparar_dice_el_nombre_unificado(mundo):  # R8 · G-90
    mundo.apuntar("2026-12-10", [{"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 55}])
    texto, _ = mundo.preparar("2026-12-14", [{"nombre": "SENTADILLA ", "series": 4, "reps": 8, "kg": 60}])
    assert "Sentadilla 4 × 8 · 60 kg" in texto
    assert "«SENTADILLA»" in texto and "«Sentadilla»" in texto
