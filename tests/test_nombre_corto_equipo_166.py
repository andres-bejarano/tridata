"""Unit 166 (R-494, R-490, C-614, C-620, G-41, G-92 of `ver-dia-movil`): the team gives a session of the plan another
short name for the «Semana del plan» of Hoy, shown first on a card and saved only with the «sí».

- R1 (portante): `plan_nombre_corto` proposes «Voy a cambiar el nombre corto en Hoy: …» (before / after) writing nothing;
  confirmed, GET /api/hoy says the new name and the long title and blocks stay in Fitness › Plan.
- R2: without the «sí» nothing changes. R3: removing it goes back to the rule. R4: G-41 (deleted or renamed between).
- R5: the name is cleaned, at most 20 characters, not the same as now; the session is chosen as in the other actions;
  any day of the plan, also a past one.
- R6: title, blocks, hour, sport, «no hecha», the watch and Google Calendar do not change.
- R7: the name stays when moving, changing, marking «no hecha» and in the pass of «Garmin manda»; reimporting the .md
  gives a new plan with the rule.
- R8: a base of before gets the column (NULL) and Hoy says the same.

Every value is invented; nothing calls Garmin, Google or any outside service; nothing touches `~/.tridata`.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient
from test_plan_importar import OrdenadorFalso

from tridata.calendario.sincronizar import _previstas
from tridata.conversaciones.cambios import CambioInterpretado
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.nutricion.asistente import Cambiado, Contexto, Peticion, catalogo, confirmar, descartar, proponer, texto_acciones
from tridata.nutricion.recetas import Recetario
from tridata.plan import Planes, importar, texto_sesion
from tridata.plan.desde_garmin import Cambios
from tridata.plan.markdown import escribir
from tridata.web import crear_app

HOY = date(2026, 12, 16)  # a Wednesday: its week goes from Monday 14 to Sunday 20
LUNES = date(2026, 12, 14)
AHORA = datetime(2026, 12, 1, 9, 0)


def dia(n: int) -> str:
    return (LUNES + timedelta(days=n)).isoformat()


SABADO = date.fromisoformat(dia(5))
JUEVES = date.fromisoformat(dia(3))
VIERNES = date.fromisoformat(dia(4))
LUNES_PASADO = LUNES  # a day that is over (HOY is Wednesday)

SESIONES = [
    (dia(0), "Rodaje 40′", ["40'"]),  # Easy Run, a past day
    (dia(3), "Series 3×2 km", ["15' suave", "3×2000 a 4:10 (2' rec)", "10' suave"]),  # Series
    (dia(3), "Fuerza", []),  # Gym: two sessions on Thursday
    (dia(4), "Tirada 1 h 40", []),  # Long Run
    (dia(5), "Social run", ["65'"]),  # Easy Run (C-614)
]


def plan_inventado(sesiones=SESIONES) -> dict:
    return {
        "nombre": "plan inventado",
        "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón Inventado", "fecha": "2027-03-07", "objetivo": "2:59",
                      "estado": "", "principal": True}],
        "semanas": [{"apartado": 1, "n": 1, "desde": dia(0), "hasta": dia(6), "previsto_s": 6 * 3600,
                     "clave": "", "hecho_plan_s": None, "hecho_plan_km": None}],
        "sesiones": [{"apartado": 1, "fecha": f, "titulo": t, "bloques": b, "clave": False} for f, t, b in sesiones],
        "nutricion": [], "incidencias": [], "notas": []}


class Mundo:
    def __init__(self, tmp_path, *, crear: bool = True) -> None:
        self.db = tmp_path / "data.sqlite3"
        self.ajustes = Ajustes(self.db)
        self.ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000},
                             desde=DESDE_SIEMPRE)
        self.planes = Planes(self.db)
        self.plan_id = self.planes.crear(plan_inventado(), AHORA) if crear else None
        self.ctx = Contexto(registro=RegistroComidas(self.db), objetivos=ObjetivosDia(self.db), ajustes=self.ajustes,
                            pesos=RegistroPeso(self.db), recetario=Recetario(self.db), hoy=lambda: HOY,
                            planes=self.planes)
        self.cliente = TestClient(crear_app(RegistroComidas(self.db), MagicMock(), self.ajustes, hoy=lambda: HOY,
                                            pesos=RegistroPeso(self.db), objetivos=ObjetivosDia(self.db),
                                            ahora=lambda: datetime.combine(HOY, datetime.min.time())))

    def uno(self, **campos) -> dict:
        (resultado,) = proponer([CambioInterpretado(**campos)], self.ctx, Peticion(texto="texto de prueba", fecha=HOY))
        return resultado

    def poner(self, dia_: date, texto: str | None, **campos) -> dict:
        return self.uno(accion="plan_nombre_corto", dia=dia_, texto=texto, **campos)

    def id_de(self, dia_: date, titulo: str | None = None) -> int:
        (s,) = [s for s in self.planes.sesiones_reloj(self.plan_id)
                if s["fecha"] == dia_.isoformat() and (titulo is None or s["titulo"] == titulo)]
        return int(s["id"])

    def nombres_hoy(self) -> dict[str, list[str]]:
        r = self.cliente.get("/api/hoy")
        assert r.status_code == 200
        return {d["fecha"]: [x["nombre"] for x in d["sesiones"]] for d in r.json()["semana_plan"]["dias"]}

    def guardado(self, ident: int) -> str | None:
        with sqlite3.connect(self.db) as conn:
            return conn.execute("SELECT nombre_corto FROM plan_sesion WHERE id = ?", (ident,)).fetchone()[0]


@pytest.fixture
def m(tmp_path) -> Mundo:
    return Mundo(tmp_path)


def _sabado_del_plan(planes: Planes, plan_id: int) -> dict:
    (s,) = [s for s in planes.leer(plan_id)["sesiones"] if s["fecha"] == SABADO.isoformat()]
    return s


# == R1 (portante): proposed, confirmed, seen in Hoy =====================================================================

def test_esta_en_el_catalogo():  # R1: the team knows it, in plain words
    assert "plan_nombre_corto" in catalogo()
    linea = next(x for x in texto_acciones().splitlines() if x.startswith("- plan_nombre_corto:"))
    assert "nombre corto" in linea and "null" in linea


def test_proponer_confirmar_y_verlo_en_hoy(m):  # R1 · R-494, R-490, C-614
    assert m.nombres_hoy()[dia(5)] == ["Easy Run"]
    antes_plan = m.planes.leer(m.plan_id)
    t = m.poner(SABADO, "Long Run")
    assert t["tipo"] == "propuesta", t
    assert t["texto"] == "Voy a cambiar el nombre corto en Hoy: sáb 19/12 · Social run"
    assert (t["antes"], t["despues"]) == ("Easy Run", "Long Run")
    assert m.planes.leer(m.plan_id) == antes_plan and m.guardado(m.id_de(SABADO)) is None  # nothing written
    confirmar(t, m.ctx)
    assert m.nombres_hoy()[dia(5)] == ["Long Run"]
    assert m.nombres_hoy()[dia(3)] == ["Series", "Gym"]  # the others as they were
    sabado = _sabado_del_plan(m.planes, m.plan_id)
    assert (sabado["titulo"], sabado["bloques"]) == ("Social run", ["65'"])
    semana = m.cliente.get(f"/api/plan/semana/1?id={m.plan_id}").json()
    (en_plan,) = semana["dias"][5]["sesiones"]
    assert (en_plan["titulo"], en_plan["bloques"]) == ("Social run", ["65'"])
    assert m.planes.leer(m.plan_id) == antes_plan  # Fitness › Plan reads the same


def test_sesion_y_sesiones_garmin_dan_el_nombre(m):  # R1: what makes Hoy see it
    ident = m.id_de(SABADO)
    assert m.planes.sesion(ident)["nombre_corto"] is None
    confirmar(m.poner(SABADO, "Long Run"), m.ctx)
    assert m.planes.sesion(ident)["nombre_corto"] == "Long Run"
    (s,) = m.planes.sesiones_garmin(m.plan_id, SABADO, SABADO)
    assert s["nombre_corto"] == "Long Run"


# == R2 · C-620: without the «sí» nothing changes =========================================================================

def test_sin_si_no_cambia(m):  # R2 · C-620
    t = m.poner(SABADO, "Long Run")
    assert t["tipo"] == "propuesta"
    assert m.nombres_hoy()[dia(5)] == ["Easy Run"]
    descartar(t, m.ctx)
    assert m.nombres_hoy()[dia(5)] == ["Easy Run"]
    assert m.guardado(m.id_de(SABADO)) is None


# == R3: removing it, back to the rule ====================================================================================

def test_quitar_el_nombre_puesto(m):  # R3 · R-494, G-92
    confirmar(m.poner(SABADO, "Long Run"), m.ctx)
    t = m.poner(SABADO, None)
    assert t["tipo"] == "propuesta", t
    assert t["texto"] == "Voy a cambiar el nombre corto en Hoy: sáb 19/12 · Social run"
    assert (t["antes"], t["despues"]) == ("Long Run", "el de la app (Easy Run)")
    assert m.nombres_hoy()[dia(5)] == ["Long Run"]
    confirmar(t, m.ctx)
    assert m.nombres_hoy()[dia(5)] == ["Easy Run"]
    assert m.guardado(m.id_de(SABADO)) is None


@pytest.mark.parametrize("vacio", [None, "", "   "])
def test_quitar_sin_tener_es_un_no(m, vacio):  # R3: nothing to remove
    t = m.poner(SABADO, vacio)
    assert t["tipo"] == "no", t
    assert "ya sale el de la app: easy run" in t["texto"].lower()


# == R4 · G-41: the «sí» comes late ======================================================================================

def test_borrada_entre_medias_no_toca_otra(m):  # R4 · G-41
    t = m.poner(SABADO, "Long Run")
    with sqlite3.connect(m.db) as conn:
        conn.execute("DELETE FROM plan_sesion WHERE id = ?", (m.id_de(SABADO),))
    with pytest.raises(Cambiado) as exc:
        confirmar(t, m.ctx)
    assert exc.value.tarjeta["tipo"] == "no"
    assert "ya no está" in exc.value.tarjeta["texto"]
    with sqlite3.connect(m.db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM plan_sesion WHERE nombre_corto IS NOT NULL").fetchone()[0] == 0


def test_otro_nombre_entre_medias_rehace_y_no_aplica(m):  # R4 · G-41
    t = m.poner(SABADO, "Long Run")
    confirmar(m.poner(SABADO, "Tirada social"), m.ctx)
    with pytest.raises(Cambiado) as exc:
        confirmar(t, m.ctx)
    assert exc.value.tarjeta["tipo"] == "propuesta"
    assert (exc.value.tarjeta["antes"], exc.value.tarjeta["despues"]) == ("Tirada social", "Long Run")
    assert m.nombres_hoy()[dia(5)] == ["Tirada social"]  # nothing applied


# == R5: the name and the session ========================================================================================

def test_el_nombre_se_guarda_limpio(m):  # R5
    t = m.poner(SABADO, "  Long   Run ")
    assert t["despues"] == "Long Run"
    confirmar(t, m.ctx)
    assert m.guardado(m.id_de(SABADO)) == "Long Run"


@pytest.mark.parametrize(("campos", "dice"), [
    ({"dia": SABADO, "texto": "x" * 21}, "20 caracteres"),
    ({"dia": SABADO, "texto": "Easy Run"}, "ya se llama así"),
    ({"dia": VIERNES, "texto": " Long  Run "}, "ya se llama así"),  # the rule already says it
    ({"dia": JUEVES, "texto": "Calidad"}, "series 3×2 km"),  # two that day, which one?
    ({"dia": date(2026, 12, 15), "texto": "Calidad"}, "no hay ninguna sesión"),
], ids=["21-caracteres", "el-mismo", "el-de-la-regla", "dos-sesiones", "sin-sesion"])
def test_lo_que_es_un_no(m, campos, dice):  # R5
    t = m.uno(accion="plan_nombre_corto", **campos)
    assert t["tipo"] == "no", t
    assert dice in t["texto"].lower(), t
    if campos["dia"] == JUEVES:
        assert "fuerza" in t["texto"].lower()


def test_veinte_caracteres_valen(m):  # R5: the limit itself
    t = m.poner(SABADO, "x" * 20)
    assert t["tipo"] == "propuesta", t


def test_elige_por_id_o_titulo(m):  # R5: as the other actions of the plan
    fuerza = m.id_de(JUEVES, "Fuerza")
    por_id = m.poner(JUEVES, "Core", objeto=f"#{fuerza}")
    assert por_id["texto"] == "Voy a cambiar el nombre corto en Hoy: jue 17/12 · Fuerza"
    assert por_id["antes"] == "Gym"
    por_titulo = m.poner(JUEVES, "Calidad", objeto="Series")
    assert por_titulo["texto"] == "Voy a cambiar el nombre corto en Hoy: jue 17/12 · Series 3×2 km"
    confirmar(por_id, m.ctx)
    assert m.nombres_hoy()[dia(3)] == ["Series", "Core"]


def test_un_dia_pasado_vale(m):  # R5: it does not change the training, only how Hoy calls it
    t = m.poner(LUNES_PASADO, "Rodaje")
    assert t["tipo"] == "propuesta", t
    assert t["antes"] == "Easy Run"
    confirmar(t, m.ctx)
    assert m.nombres_hoy()[dia(0)] == ["Rodaje"]


# == R6 · R-490: nothing else changes ====================================================================================

def test_no_toca_titulo_bloques_reloj_ni_calendario(m):  # R6 · R-490
    ident = m.id_de(SABADO)
    m.planes.cambiar_sesion(ident, "Social run", ["65'"], HOY, hora="09:30")
    with sqlite3.connect(m.db) as conn:
        conn.execute("UPDATE plan_sesion SET deporte = 'carrera' WHERE id = ?", (ident,))
    m.planes.marcar_garmin(ident, 111, 222, AHORA, texto_sesion("Social run", ["65'"]))
    reloj = m.planes.sesiones_reloj(m.plan_id)
    assert [s["estado"] for s in reloj if s["id"] == ident] == ["al_dia"]
    sesion = {k: v for k, v in m.planes.sesion(ident).items() if k != "nombre_corto"}
    calendario = _previstas(m.planes, m.plan_id, "Europe/Madrid")
    plan = m.planes.leer(m.plan_id)
    for texto in ("Long Run", None):
        confirmar(m.poner(SABADO, texto), m.ctx)
        assert m.planes.sesiones_reloj(m.plan_id) == reloj  # not «cambiada»
        assert {k: v for k, v in m.planes.sesion(ident).items() if k != "nombre_corto"} == sesion
        assert _previstas(m.planes, m.plan_id, "Europe/Madrid") == calendario
        assert m.planes.leer(m.plan_id) == plan
        with sqlite3.connect(m.db) as conn:
            assert conn.execute("SELECT no_hecha, deporte, hora FROM plan_sesion WHERE id = ?",
                                (ident,)).fetchone() == (None, "carrera", "09:30")


def test_poner_nombre_corto_con_solo_si(m):  # R6, G-41: the write of the card, only if it is still that session
    ident = m.id_de(SABADO)
    assert not m.planes.poner_nombre_corto(ident, "Long Run", solo_si=(m.plan_id, dia(5), "Otro título", None))
    assert m.guardado(ident) is None
    assert not m.planes.poner_nombre_corto(ident, "Long Run", solo_si=(m.plan_id, dia(5), "Social run", "Otro"))
    assert m.planes.poner_nombre_corto(ident, "Long Run", solo_si=(m.plan_id, dia(5), "Social run", None))
    assert m.guardado(ident) == "Long Run"
    assert m.planes.poner_nombre_corto(ident, "", solo_si=(m.plan_id, dia(5), "Social run", "Long Run"))
    assert m.guardado(ident) is None


# == R7: the life of the name in its row =================================================================================

def test_se_conserva_al_mover_cambiar_no_hecha_y_garmin(m):  # R7 · R-494
    ident = m.id_de(SABADO)
    confirmar(m.poner(SABADO, "Long Run"), m.ctx)
    m.planes.mover_sesion(ident, dia(6), HOY)
    assert m.guardado(ident) == "Long Run"
    assert m.nombres_hoy()[dia(6)] == ["Long Run"]
    m.planes.cambiar_sesion(ident, "Social run largo", ["70'"], HOY, hora="08:00")
    assert m.guardado(ident) == "Long Run"
    confirmar(m.uno(accion="plan_cambiar_sesion", dia=date.fromisoformat(dia(6)), texto="Social run | 65'"), m.ctx)
    assert m.guardado(ident) == "Long Run"
    m.planes.aplicar_garmin(m.plan_id, Cambios(actualizar={ident: {"titulo": "Social run Garmin"}}))
    assert m.planes.sesion(ident)["titulo"] == "Social run Garmin"
    assert m.guardado(ident) == "Long Run"
    lunes = m.id_de(LUNES_PASADO)
    confirmar(m.poner(LUNES_PASADO, "Trote"), m.ctx)
    m.planes.marcar_no_hecha(lunes, "resfriado", HOY)
    assert m.guardado(lunes) == "Trote"
    assert m.nombres_hoy()[dia(0)] == ["Trote"]


def test_se_pierde_al_borrar_y_al_reimportar(m, tmp_path):  # R7
    ident = m.id_de(SABADO)
    confirmar(m.poner(SABADO, "Long Run"), m.ctx)
    md = escribir(m.planes.leer(m.plan_id), None, HOY)
    assert "Long Run" not in md  # the name does not travel in the .md
    otra = Planes(tmp_path / "otra.sqlite3")
    nuevo = importar.confirmar(importar.proponer(md, OrdenadorFalso(), None, HOY), {}, otra, AHORA)
    with sqlite3.connect(tmp_path / "otra.sqlite3") as conn:
        assert conn.execute("SELECT COUNT(*) FROM plan_sesion WHERE plan_id = ? AND nombre_corto IS NOT NULL",
                            (nuevo,)).fetchone()[0] == 0
    m.planes.borrar_sesion(ident, HOY)
    assert m.planes.sesion(ident) is None


# == R8: a base of before ================================================================================================

def test_base_de_antes(tmp_path):  # R8
    db = tmp_path / "data.sqlite3"
    planes = Planes(db)
    plan_id = planes.crear(plan_inventado(), AHORA)
    with sqlite3.connect(db) as conn:
        conn.execute("ALTER TABLE plan_sesion DROP COLUMN nombre_corto")
        assert "nombre_corto" not in {f[1] for f in conn.execute("PRAGMA table_info(plan_sesion)")}
    m = Mundo(tmp_path, crear=False)  # starts on the base of before without error
    m.plan_id = plan_id
    with sqlite3.connect(db) as conn:
        assert "nombre_corto" in {f[1] for f in conn.execute("PRAGMA table_info(plan_sesion)")}
        assert {f[0] for f in conn.execute("SELECT nombre_corto FROM plan_sesion")} == {None}
    assert m.nombres_hoy() == {dia(0): ["Easy Run"], dia(1): [], dia(2): [], dia(3): ["Series", "Gym"],
                               dia(4): ["Long Run"], dia(5): ["Easy Run"], dia(6): []}
