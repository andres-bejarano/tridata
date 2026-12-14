"""Unit 159 (REC-82 of `llevar-plan`, R-478..R-481, R-483, G-91, R-207 v67): the past days of the plan, as they were.

- R1, R8: `plan.estado_sesiones.dias` says, for each day, every session with its state (`hecha` / `no_hecha` / `hoy` /
  `pendiente` / `descanso`) and the activities done «fuera del plan» (G-91); read only.
- R2: «No la hice» (with a note) on a past session, and undoing it (`Planes.marcar_no_hecha`, `deshacer_no_hecha`).
- R3: «Quitar» a past session lowers the planned time of its week by what its blocks last
  (`Planes.quitar_sesion_pasada`).
- R4: a past day is still closed to changing, adding and deleting by hand (R-207, C-256).
- R5: the cards of the team `plan_quitar_sesion` and `plan_no_hecha` on a past day, only with the «sí» (G-41).
- R7: Google Calendar (always doubled, `GoogleDoble`) follows: the removed one leaves, the not done one says
  «No hecha ·» after its icon.

Every value is invented; Garmin and Google are doubles; nothing touches `~/.tridata`.
"""
from __future__ import annotations

import hashlib
import sqlite3
from datetime import date, datetime
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient
from test_calendario import GoogleDoble
from test_calendario import Base as BaseCalendario

from tridata.calendario.sincronizar import CLAVE, sincronizar
from tridata.conversaciones.cambios import CambioInterpretado
from tridata.models import Activity
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.nutricion.asistente import Cambiado, Contexto, Peticion, catalogo, confirmar, proponer, texto_acciones
from tridata.nutricion.recetas import Recetario
from tridata.plan import Planes, estado_sesiones
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 12, 3)  # Thursday, the week after
AHORA = datetime(2026, 12, 3, 9, 0)
# the days of the example of the contract (there 24/11 is a Monday, as in 2025); in 2026 the 24th is a Tuesday, so
# the days are named by their number and the cards say the real weekday («mar 24/11»)
D24, D25, D26, D27, D28, D29, D30 = (date(2026, 11, d) for d in range(24, 31))
CINCO_HORAS = 5 * 3600

RODAJE = {"apartado": 1, "fecha": "2026-11-24", "titulo": "Rodaje en grupo 50′", "bloques": ["50'"], "clave": False}
SERIES_6 = {"apartado": 1, "fecha": "2026-11-25", "titulo": "Series 6 × 1 km",
            "bloques": ["20' a 5:30", "6×1000 a 4:00 (2' rec)", "10' suave"], "clave": True}
SERIES_5 = {"apartado": 1, "fecha": "2026-11-27", "titulo": "Series 5 × 1 km",
            "bloques": ["20' a 5:30", "5×1000 a 4:00 (2' rec)", "10' suave"], "clave": True}
TIRADA = {"apartado": 1, "fecha": "2026-11-29", "titulo": "Tirada 90′", "bloques": ["90'"], "clave": True}
QUE_VIENE = {"apartado": 1, "fecha": "2026-12-05", "titulo": "Rodaje 40'", "bloques": ["40' a 5:40"], "clave": False}


def plan_inventado(sesiones: list[dict] | None = None, previsto_s: int | None = CINCO_HORAS) -> dict:
    return {
        "nombre": "Plan Inventado 26",
        "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón Inventado", "fecha": "2026-12-13", "objetivo": "3:05",
                      "estado": "pendiente", "principal": True}],
        "semanas": [
            {"apartado": 1, "n": 12, "desde": "2026-11-24", "hasta": "2026-11-30", "previsto_s": previsto_s,
             "clave": "series + tirada", "hecho_plan_s": None, "hecho_plan_km": None},
            {"apartado": 1, "n": 13, "desde": "2026-12-01", "hasta": "2026-12-07", "previsto_s": 4 * 3600,
             "clave": "", "hecho_plan_s": None, "hecho_plan_km": None},
        ],
        "sesiones": sesiones if sesiones is not None else [RODAJE, SERIES_6, SERIES_5, TIRADA, QUE_VIENE],
        "nutricion": [], "incidencias": [], "notas": [],
    }


def actividad(ident: str, dia: date, tipo: str, segundos: float, metros: float | None) -> Activity:
    return Activity(activity_id=ident, activity_date=dia, activity_type=tipo, name=f"Actividad inventada {ident}",
                    duration_seconds=segundos, distance_meters=metros, moving_duration_seconds=segundos,
                    start_time_local=f"{dia.isoformat()} 18:30:00")


RODAJE_42 = actividad("a-mie", D26, "running", 42 * 60, 8400.0)
BICI_LARGA = actividad("a-bici", D27, "cycling", 69 * 60, 30000.0)
BICI_GIMNASIO = actividad("a-gym", D27, "cycling", 15 * 60, 4000.0)  # going to the gym: a commute


class Mundo:
    def __init__(self, tmp_path, *, sesiones: list[dict] | None = None, previsto_s: int | None = CINCO_HORAS,
                 actividades: tuple[Activity, ...] = (RODAJE_42, BICI_LARGA, BICI_GIMNASIO)) -> None:
        self.db = tmp_path / "data.sqlite3"
        self.planes = Planes(self.db)
        self.store = DataStore(self.db)
        self.store.save_activities(list(actividades))
        self.plan_id = self.planes.crear(plan_inventado(sesiones, previsto_s), AHORA)

    def id_de(self, dia: date) -> int:
        (sesion,) = [s for s in self.planes.sesiones_reloj(self.plan_id) if s["fecha"] == dia.isoformat()]
        return int(sesion["id"])

    def dias(self, hoy: date = HOY, desde: date = D24, hasta: date = D30, store: object = "el") -> dict:
        return estado_sesiones.dias(self.planes, self.plan_id, self.store if store == "el" else store, desde, hasta,
                                    hoy)

    def previsto(self, n: int = 12) -> int | None:
        return next(s["previsto_s"] for s in self.planes.leer(self.plan_id)["semanas"] if s["n"] == n)


@pytest.fixture
def m(tmp_path) -> Mundo:
    return Mundo(tmp_path)


def _estados(dia: dict) -> list[tuple[str, str]]:
    return [(s["titulo"], s["estado"]) for s in dia["sesiones"]]


def _fuera(dia: dict) -> list[str]:
    return [a["actividad_id"] for a in dia["fuera_del_plan"]]


# == R1, R8: the state of each session and what was done out of the plan (G-91) ======================================

def test_el_ejemplo_de_la_semana(m):  # R1 · R-478, G-91, C-599, C-600; R8
    dias = m.dias()
    assert list(dias) == [d.isoformat() for d in (D24, D25, D26, D27, D28, D29, D30)]
    assert _estados(dias["2026-11-24"]) == [("Rodaje en grupo 50′", "no_hecha")]
    assert _estados(dias["2026-11-25"]) == [("Series 6 × 1 km", "no_hecha")]
    assert dias["2026-11-26"]["sesiones"] == []
    assert dias["2026-11-26"]["fuera_del_plan"] == [{"actividad_id": "a-mie", "deporte": "carrera",
                                                     "nombre": "Actividad inventada a-mie", "segundos": 2520,
                                                     "distancia_m": 8400.0}]
    assert _estados(dias["2026-11-27"]) == [("Series 5 × 1 km", "no_hecha")]
    assert _fuera(dias["2026-11-27"]) == ["a-bici"]  # the 15' to the gym is not a training: not out of the plan
    assert _estados(dias["2026-11-29"]) == [("Tirada 90′", "no_hecha")]
    for vacio in ("2026-11-28", "2026-11-30"):
        assert dias[vacio] == {"sesiones": [], "fuera_del_plan": []}
    (rodaje,) = dias["2026-11-24"]["sesiones"]
    assert rodaje == {"id": m.id_de(D24), "titulo": "Rodaje en grupo 50′", "deporte": "carrera",
                      "estado": "no_hecha", "marcada": False, "nota": None}


def test_una_actividad_de_su_deporte_la_hace_hecha_y_no_sale_fuera(tmp_path):  # R1 · G-91
    m = Mundo(tmp_path, actividades=(actividad("a-lun", D24, "running", 3000, 10000.0), BICI_LARGA))
    dias = m.dias()
    assert _estados(dias["2026-11-24"]) == [("Rodaje en grupo 50′", "hecha")]
    assert dias["2026-11-24"]["fuera_del_plan"] == []
    assert _estados(dias["2026-11-27"]) == [("Series 5 × 1 km", "no_hecha")] and _fuera(dias["2026-11-27"]) == ["a-bici"]


def test_la_bici_de_ir_y_venir_no_hace_hecha_una_sesion_de_bici(tmp_path):  # R1 · C-600 (desplazamiento)
    bici = {"apartado": 1, "fecha": "2026-11-27", "titulo": "Rodillo 1h", "bloques": ["1h suave"], "clave": False}
    m = Mundo(tmp_path, sesiones=[bici], actividades=(BICI_GIMNASIO,))
    jueves = m.dias()["2026-11-27"]
    assert [(s["deporte"], s["estado"]) for s in jueves["sesiones"]] == [("bici", "no_hecha")]
    assert jueves["fuera_del_plan"] == []
    m.store.save_activities([BICI_LARGA])
    jueves = m.dias()["2026-11-27"]
    assert [(s["deporte"], s["estado"]) for s in jueves["sesiones"]] == [("bici", "hecha")]
    assert jueves["fuera_del_plan"] == []


def test_el_deporte_guardado_gana_al_titulo(tmp_path):  # R1: the saved sport, else the one of its title
    natacion = {"apartado": 1, "fecha": "2026-11-28", "titulo": "Técnica en piscina", "bloques": ["40'"],
                "clave": False}
    m = Mundo(tmp_path, sesiones=[RODAJE, natacion],
              actividades=(actividad("a-lun-bici", D24, "cycling", 3600, 25000.0),
                           actividad("a-nado", date(2026, 11, 28), "lap_swimming", 2400, 2000.0)))
    with sqlite3.connect(m.db) as conn:
        conn.execute("UPDATE plan_sesion SET deporte = 'bici' WHERE fecha = '2026-11-24'")
    dias = m.dias()
    assert [(s["deporte"], s["estado"]) for s in dias["2026-11-24"]["sesiones"]] == [("bici", "hecha")]
    assert dias["2026-11-24"]["fuera_del_plan"] == []
    assert [(s["deporte"], s["estado"]) for s in dias["2026-11-28"]["sesiones"]] == [("natacion", "hecha")]


def test_descanso_hoy_y_pendiente(tmp_path):  # R1: rest has no state; today without activity, after it
    descanso = {"apartado": 1, "fecha": "2026-11-26", "titulo": "Descanso", "bloques": [], "clave": False}
    m = Mundo(tmp_path, sesiones=[RODAJE, descanso, SERIES_5, TIRADA])
    dias = m.dias(hoy=D27)
    assert [(s["deporte"], s["estado"]) for s in dias["2026-11-26"]["sesiones"]] == [(None, "descanso")]
    assert _fuera(dias["2026-11-26"]) == ["a-mie"]  # a rest day with a run: out of the plan
    assert _estados(dias["2026-11-27"]) == [("Series 5 × 1 km", "hoy")]
    assert _fuera(dias["2026-11-27"]) == ["a-bici"]  # today counts (≤ hoy)
    assert _estados(dias["2026-11-29"]) == [("Tirada 90′", "pendiente")]
    m.store.save_activities([actividad("a-jue", D27, "running", 3000, 10000.0)])
    assert _estados(m.dias(hoy=D27)["2026-11-27"]) == [("Series 5 × 1 km", "hecha")]


def test_sin_store_lo_pasado_es_no_hecha_y_no_hay_fuera_del_plan(m):  # R1
    dias = m.dias(store=None)
    assert _estados(dias["2026-11-24"]) == [("Rodaje en grupo 50′", "no_hecha")]
    assert all(d["fuera_del_plan"] == [] for d in dias.values())


def test_dias_no_escribe_nada(m):  # R8
    antes = hashlib.sha256(m.db.read_bytes()).hexdigest()
    m.dias()
    m.dias(hoy=D27)
    assert hashlib.sha256(m.db.read_bytes()).hexdigest() == antes


# == R2: «No la hice» =================================================================================================

def test_marcar_y_deshacer_no_hecha(tmp_path):  # R2 · R-479, C-601
    m = Mundo(tmp_path, actividades=(actividad("a-lun", D24, "running", 3000, 10000.0),))
    lunes = m.id_de(D24)
    assert m.planes.marcar_no_hecha(lunes, "resfriado", HOY) is True
    (sesion,) = m.dias()["2026-11-24"]["sesiones"]
    assert (sesion["estado"], sesion["marcada"], sesion["nota"]) == ("no_hecha", True, "resfriado")  # despite the run
    assert m.previsto() == CINCO_HORAS
    assert m.planes.sesiones_entre(m.plan_id, D24, D24) == [
        {"id": lunes, "fecha": "2026-11-24", "titulo": "Rodaje en grupo 50′", "deporte": None, "no_hecha": True,
         "nota": "resfriado"}]
    assert m.planes.deshacer_no_hecha(lunes, HOY) is True
    (sesion,) = m.dias()["2026-11-24"]["sesiones"]
    assert (sesion["estado"], sesion["marcada"], sesion["nota"]) == ("hecha", False, None)  # Garmin says again


def test_no_hecha_sin_nota_y_solo_si(m):  # R2: the note is optional; `solo_si` for the cards
    martes = m.id_de(D25)
    assert m.planes.marcar_no_hecha(martes, None, HOY, solo_si=(m.plan_id, "2026-11-25", "otro título")) is False
    assert m.dias()["2026-11-25"]["sesiones"][0]["marcada"] is False
    assert m.planes.marcar_no_hecha(martes, "  ", HOY, solo_si=(m.plan_id, "2026-11-25", "Series 6 × 1 km")) is True
    (sesion,) = m.dias()["2026-11-25"]["sesiones"]
    assert (sesion["marcada"], sesion["nota"]) == (True, None)


@pytest.mark.parametrize("dia", [HOY, date(2026, 12, 5)], ids=["hoy", "que-viene"])
def test_no_hecha_solo_en_un_dia_pasado(tmp_path, dia):  # R2
    m = Mundo(tmp_path, sesiones=[RODAJE, {**QUE_VIENE, "fecha": dia.isoformat()}])
    with pytest.raises(ValueError, match="Solo se marca «no hecha» una sesión de un día que ya pasó"):
        m.planes.marcar_no_hecha(m.id_de(dia), "x", HOY)
    with pytest.raises(ValueError, match="ya pasó"):
        m.planes.deshacer_no_hecha(m.id_de(dia), HOY)
    with pytest.raises(LookupError):
        m.planes.marcar_no_hecha(9999, "x", HOY)


def test_las_columnas_nuevas_llegan_a_una_base_vieja(tmp_path):  # R2: the ALTER on a base of before
    m = Mundo(tmp_path)
    with sqlite3.connect(m.db) as conn:
        conn.execute("ALTER TABLE plan_sesion DROP COLUMN no_hecha")
        conn.execute("ALTER TABLE plan_sesion DROP COLUMN nota_no_hecha")
    planes = Planes(m.db)
    assert planes.marcar_no_hecha(m.id_de(D24), "resfriado", HOY) is True
    assert planes.sesiones_entre(m.plan_id, D24, D24)[0]["no_hecha"] is True


# == R3: «Quitar» a past session ======================================================================================

def test_quitar_una_pasada_baja_el_previsto_de_su_semana(m):  # R3 · R-480, C-602
    sabado = m.id_de(D29)
    assert m.planes.quitar_sesion_pasada(sabado, HOY) == {"previsto_bajado_s": 5400}
    assert m.planes.sesion(sabado) is None
    assert m.previsto() == 3 * 3600 + 30 * 60  # 3 h 30
    assert m.previsto(13) == 4 * 3600  # the other week, untouched
    assert m.dias()["2026-11-29"]["sesiones"] == []


def test_quitar_sin_duracion_o_sin_previsto_no_toca_el_previsto(tmp_path):  # R3
    rara = {**TIRADA, "bloques": ["texto raro"]}
    m = Mundo(tmp_path, sesiones=[RODAJE, rara])
    assert m.planes.quitar_sesion_pasada(m.id_de(D29), HOY) == {"previsto_bajado_s": None}
    assert m.previsto() == CINCO_HORAS
    (tmp_path / "otra").mkdir()
    m2 = Mundo(tmp_path / "otra", previsto_s=None)
    assert m2.planes.quitar_sesion_pasada(m2.id_de(D29), HOY) == {"previsto_bajado_s": None}
    assert m2.previsto() is None


def test_quitar_nunca_deja_el_previsto_por_debajo_de_cero(tmp_path):  # R3
    m = Mundo(tmp_path, previsto_s=3000)
    assert m.planes.quitar_sesion_pasada(m.id_de(D29), HOY) == {"previsto_bajado_s": 3000}
    assert m.previsto() == 0


def test_quitar_pasada_rechaza_hoy_y_lo_que_viene(m):  # R3
    with pytest.raises(ValueError, match="ya pasó"):
        m.planes.quitar_sesion_pasada(m.id_de(date(2026, 12, 5)), HOY)
    with pytest.raises(LookupError):
        m.planes.quitar_sesion_pasada(9999, HOY)
    with pytest.raises(LookupError):
        m.planes.quitar_sesion_pasada(m.id_de(D29), HOY, solo_si=(m.plan_id, "2026-11-29", "otro título"))
    assert m.previsto() == CINCO_HORAS


# == R4: a past day still closed (R-207, C-256) =======================================================================

def test_un_dia_pasado_sigue_cerrado(m):  # R4 · R-207, C-256
    lunes = m.id_de(D24)
    with pytest.raises(ValueError, match="Ese día ya pasó: lo hecho lo trae Garmin"):
        m.planes.cambiar_sesion(lunes, "Otro", ["30'"], HOY)
    with pytest.raises(ValueError, match="Ese día ya pasó: lo hecho lo trae Garmin"):
        m.planes.anadir_sesion(m.plan_id, "2026-11-26", "Rodaje", ["30'"], HOY)
    with pytest.raises(ValueError, match="Ese día ya pasó: lo hecho lo trae Garmin"):
        m.planes.borrar_sesion(lunes, HOY)
    with pytest.raises(ValueError, match="Ese día ya pasó: lo hecho lo trae Garmin"):
        m.planes.mover_sesion(lunes, "2026-11-28", HOY)
    m.planes.mover_sesion(lunes, "2026-12-04", HOY)  # to a day to come: as always
    assert m.planes.sesion(lunes)["fecha"] == "2026-12-04"


def test_borrar_una_que_viene_no_toca_el_previsto(m):  # R4 · R-202
    m.planes.borrar_sesion(m.id_de(date(2026, 12, 5)), HOY)
    assert m.previsto(13) == 4 * 3600 and m.previsto() == CINCO_HORAS


# == R2, R3 through the web (Fitness › Plan) ==========================================================================

class Web(Mundo):
    def __init__(self, tmp_path, **kwargs) -> None:
        super().__init__(tmp_path, **kwargs)
        ajustes = Ajustes(self.db)
        ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000}, desde=DESDE_SIEMPRE)
        self.cliente = TestClient(crear_app(RegistroComidas(self.db), MagicMock(), ajustes, hoy=lambda: HOY,
                                            objetivos=ObjetivosDia(self.db), store=self.store,
                                            actualizar_garmin=MagicMock(), ahora=lambda: AHORA))

    def semana(self, n: int = 12) -> dict:
        r = self.cliente.get(f"/api/plan/semana/{n}?id={self.plan_id}")
        assert r.status_code == 200, r.text
        return {d["fecha"]: d for d in r.json()["dias"]}

    def post(self, ruta: str, **cuerpo):
        return self.cliente.post(ruta, json=cuerpo)


@pytest.fixture
def web(tmp_path) -> Web:
    return Web(tmp_path)


def test_la_semana_lleva_estado_y_fuera_del_plan(web):  # R1, R8 through Fitness › Plan
    dias = web.semana()
    (rodaje,) = dias["2026-11-24"]["sesiones"]
    assert (rodaje["estado"], rodaje["marcada"], rodaje["nota"]) == ("no_hecha", False, None)
    assert [(a["actividad_id"], a["fuera_del_plan"]) for a in dias["2026-11-26"]["actividades"]] == [("a-mie", True)]
    jueves = {a["actividad_id"]: a["fuera_del_plan"] for a in dias["2026-11-27"]["actividades"]}
    assert jueves == {"a-bici": True}  # 157 (G-88): the ride to the gym is a commute and leaves the week of the plan
    assert dias["2026-11-27"]["sesiones"][0]["estado"] == "no_hecha"
    estado = estado_sesiones.dias(web.planes, web.plan_id, web.store, D24, D30, HOY)
    for fecha, dia in dias.items():  # the two screens cannot disagree
        assert [(s["estado"], s["marcada"], s["nota"]) for s in dia["sesiones"]] == \
            [(s["estado"], s["marcada"], s["nota"]) for s in estado[fecha]["sesiones"]]


def test_no_hecha_y_deshacer_desde_la_web(web):  # R2 · R-479, C-601
    lunes = web.id_de(D24)
    r = web.post("/api/plan/sesion/no_hecha", sesion=lunes, nota="resfriado")
    assert r.status_code == 200, r.text
    assert r.json()["plan"]["semanas"][0]["previsto_s"] == CINCO_HORAS
    (sesion,) = web.semana()["2026-11-24"]["sesiones"]
    assert (sesion["estado"], sesion["marcada"], sesion["nota"]) == ("no_hecha", True, "resfriado")
    r = web.post("/api/plan/sesion/no_hecha", sesion=lunes, deshacer=True)
    assert r.status_code == 200, r.text
    (sesion,) = web.semana()["2026-11-24"]["sesiones"]
    assert (sesion["estado"], sesion["marcada"], sesion["nota"]) == ("no_hecha", False, None)


def test_no_hecha_web_rechaza_lo_que_viene_y_lo_que_no_esta(web):  # R2
    r = web.post("/api/plan/sesion/no_hecha", sesion=web.id_de(date(2026, 12, 5)))
    assert r.status_code == 400 and "ya pasó" in r.json()["error"]
    assert web.post("/api/plan/sesion/no_hecha", sesion=9999).status_code == 404
    assert web.cliente.post("/api/plan/sesion/no_hecha", content=b"no es json").status_code == 400


def test_quitar_pasada_desde_la_web(web):  # R3 · R-480, C-602, C-603
    r = web.post("/api/plan/sesion/quitar_pasada", sesion=web.id_de(D29))
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert "aviso" not in cuerpo and "previsto" not in cuerpo
    assert next(s for s in cuerpo["plan"]["semanas"] if s["n"] == 12)["previsto_s"] == 12600
    assert web.semana()["2026-11-29"]["sesiones"] == []
    assert web.post("/api/plan/sesion/quitar_pasada", sesion=9999).status_code == 404


def test_quitar_pasada_web_rechaza_lo_que_viene_sin_tocar_garmin(web, monkeypatch):  # R3
    from tridata.plan import reloj

    llamadas = []
    monkeypatch.setattr(reloj, "cliente_garmin", lambda entorno=None: llamadas.append(1))
    viene = web.id_de(date(2026, 12, 5))
    web.planes.marcar_garmin(viene, 11, 12, AHORA, "Rodaje 40': 40' a 5:40")
    r = web.post("/api/plan/sesion/quitar_pasada", sesion=viene)
    assert r.status_code == 400 and "ya pasó" in r.json()["error"]
    assert llamadas == [] and web.planes.sesion(viene) is not None


def test_quitar_pasada_web_con_garmin_caido_y_sin_duracion(tmp_path, monkeypatch):  # R3: `aviso` and `previsto`
    from tridata.plan import reloj

    def caido(entorno=None):
        raise RuntimeError("Garmin inventado no responde")

    monkeypatch.setattr(reloj, "cliente_garmin", caido)
    web = Web(tmp_path, sesiones=[RODAJE, {**TIRADA, "bloques": ["texto raro"]}])
    sabado = web.id_de(D29)
    web.planes.marcar_garmin(sabado, 21, 22, AHORA, "Tirada 90′: texto raro")
    r = web.post("/api/plan/sesion/quitar_pasada", sesion=sabado)
    assert r.status_code == 200, r.text
    assert "sigue en tu reloj" in r.json()["aviso"]
    assert r.json()["previsto"] == "Lo previsto de la semana no cambia: no sé cuánto duraba"
    assert web.planes.sesion(sabado) is None and web.previsto() == CINCO_HORAS


def test_la_web_sigue_sin_dejar_cambiar_ni_anadir_ni_borrar_el_pasado(web):  # R4 · R-207, C-256
    lunes = web.id_de(D24)
    for ruta, cuerpo in (("/api/plan/sesion/cambiar", {"sesion": lunes, "titulo": "Otro", "bloques": ["30'"]}),
                         ("/api/plan/sesion/anadir", {"id": web.plan_id, "fecha": "2026-11-26", "titulo": "X",
                                                      "bloques": ["30'"]}),
                         ("/api/plan/sesion/borrar", {"sesion": lunes})):
        r = web.cliente.post(ruta, json=cuerpo)
        assert r.status_code == 400 and "Ese día ya pasó" in r.json()["error"], ruta
    assert web.previsto() == CINCO_HORAS


# == R5: the cards of the team ========================================================================================

class Equipo(Mundo):
    def __init__(self, tmp_path) -> None:
        super().__init__(tmp_path)
        ajustes = Ajustes(self.db)
        ajustes.cambiar({"basal_kcal": 1800, "kcal_por_paso": 0.04, "pasos_por_defecto": 9000, "objetivo_pct": -10},
                        desde=DESDE_SIEMPRE)
        self.ctx = Contexto(registro=RegistroComidas(self.db), objetivos=ObjetivosDia(self.db), ajustes=ajustes,
                            pesos=RegistroPeso(self.db), recetario=Recetario(self.db), hoy=lambda: HOY,
                            planes=self.planes)

    def uno(self, **campos) -> dict:
        (resultado,) = proponer([CambioInterpretado(**campos)], self.ctx, Peticion(texto="texto de prueba", fecha=HOY))
        return resultado


@pytest.fixture
def eq(tmp_path) -> Equipo:
    return Equipo(tmp_path)


def test_plan_no_hecha_esta_en_el_catalogo():  # R5
    assert "plan_no_hecha" in catalogo()
    assert "- plan_no_hecha:" in texto_acciones()
    quitar = next(x for x in texto_acciones().splitlines() if x.startswith("- plan_quitar_sesion:"))
    assert "también de un día pasado que ya no era el plan" in quitar


def test_el_equipo_quita_una_pasada_solo_con_el_si(eq):  # R5 · R-481, G-77, C-604
    antes = eq.planes.leer(eq.plan_id)
    t = eq.uno(accion="plan_quitar_sesion", dia=D27)
    assert t["tipo"] == "propuesta", t
    assert t["texto"] == "Voy a quitar del plan: vie 27/11 · Series 5 × 1 km"
    assert eq.planes.leer(eq.plan_id) == antes  # nothing until the «sí»
    hecho = confirmar(t, eq.ctx)["hecho"]
    assert "27/11" in hecho and "previsto" in hecho
    assert eq.planes.sesion(eq.id_de(D29)) is not None
    assert [s for s in eq.planes.leer(eq.plan_id)["sesiones"] if s["fecha"] == "2026-11-27"] == []
    # «20' a 5:30» + 5×(1000 a 4:00 + 2') + «10' suave»: 1200 + 5×360 + 600 = 3600 s
    assert eq.previsto() == CINCO_HORAS - 3600


def test_el_equipo_marca_no_hecha_solo_con_el_si(eq):  # R5 · R-481, C-605
    t = eq.uno(accion="plan_no_hecha", dia=D24, texto="resfriado")
    assert t["tipo"] == "propuesta", t
    assert t["texto"] == "Voy a marcar como no hecha: mar 24/11 · Rodaje en grupo 50′ · resfriado"
    assert eq.dias()["2026-11-24"]["sesiones"][0]["marcada"] is False  # nothing until the «sí»
    confirmar(t, eq.ctx)
    (sesion,) = eq.dias()["2026-11-24"]["sesiones"]
    assert (sesion["marcada"], sesion["nota"]) == (True, "resfriado")
    sin_nota = eq.uno(accion="plan_no_hecha", dia=D25)
    assert sin_nota["texto"] == "Voy a marcar como no hecha: mié 25/11 · Series 6 × 1 km"


@pytest.mark.parametrize(("campos", "dice"), [
    ({"accion": "plan_no_hecha", "dia": date(2026, 12, 5)}, "ya pasó"),
    ({"accion": "plan_no_hecha", "dia": HOY}, "no hay ninguna sesión"),
    ({"accion": "plan_cambiar_sesion", "dia": D24, "texto": "Otro | 30'"}, "ya pasó"),
    ({"accion": "plan_anadir_sesion", "dia": D26, "texto": "Rodaje | 30'"}, "ya pasó"),
], ids=["no-hecha-que-viene", "no-hecha-sin-sesion", "cambiar-pasada", "anadir-pasada"])
def test_lo_que_el_equipo_no_puede_en_el_pasado(eq, campos, dice):  # R5 · R-207
    t = eq.uno(**campos)
    assert t["tipo"] == "no" and dice in t["texto"].lower(), t


@pytest.mark.parametrize("accion", ["plan_quitar_sesion", "plan_no_hecha"])
def test_si_la_sesion_cambio_entre_medias_se_rehace(eq, accion):  # R5 · G-41
    t = eq.uno(accion=accion, dia=D27)
    with sqlite3.connect(eq.db) as conn:
        conn.execute("UPDATE plan_sesion SET titulo = 'Series cambiadas' WHERE fecha = '2026-11-27'")
    with pytest.raises(Cambiado) as exc:
        confirmar(t, eq.ctx)
    assert "Series cambiadas" in exc.value.tarjeta["texto"]
    (sesion,) = eq.dias()["2026-11-27"]["sesiones"]
    assert (sesion["titulo"], sesion["marcada"]) == ("Series cambiadas", False)  # nothing applied
    assert eq.previsto() == CINCO_HORAS


# == R7: Google Calendar follows the plan =============================================================================

class Calendario(BaseCalendario):
    def __init__(self, tmp_path) -> None:
        super().__init__(tmp_path, GoogleDoble([{"id": "cal-otro", "summary": "Trabajo inventado"}]))
        self.store = DataStore(self.db)
        self.plan_id = self.planes.crear(plan_inventado(), AHORA)

    def pasada(self) -> dict[str, int]:
        return sincronizar(self.planes, self.calendario, HOY, self.store, zona="Europe/Madrid")

    def de_sesiones(self) -> dict[str, str]:
        """`{day: title}` of the events of sessions in «TriData»."""
        return {(e["start"].get("date") or e["start"]["dateTime"][:10]): e["summary"] for e in self.google.de(self.cal())
                if CLAVE in ((e.get("extendedProperties") or {}).get("private") or {})}

    def id_de(self, dia: date) -> int:
        (sesion,) = [s for s in self.planes.sesiones_reloj(self.plan_id) if s["fecha"] == dia.isoformat()]
        return int(sesion["id"])


def test_calendar_sigue_a_los_dias_pasados(tmp_path):  # R7 · R-483
    c = Calendario(tmp_path)
    c.conectar()
    c.pasada()
    assert c.de_sesiones() == {"2026-11-24": "🏃 No hecha · Rodaje en grupo 50′",
                               "2026-11-25": "🏃 No hecha · Series 6 × 1 km",
                               "2026-11-27": "🏃 No hecha · Series 5 × 1 km",
                               "2026-11-29": "🏃 No hecha · Tirada 90′",
                               "2026-12-05": "🏃 Rodaje 40'"}  # a day to come, as always
    assert c.pasada() == {"creados": 0, "cambiados": 0, "borrados": 0}

    c.store.save_activities([actividad("a-lun", D24, "running", 3000, 10000.0)])  # trained: only the training
    c.pasada()
    assert "2026-11-24" not in c.de_sesiones()
    c.planes.marcar_no_hecha(c.id_de(D24), "resfriado", HOY)  # marked: «No hecha» although trained
    c.pasada()
    assert c.de_sesiones()["2026-11-24"] == "🏃 No hecha · Rodaje en grupo 50′"
    assert c.pasada() == {"creados": 0, "cambiados": 0, "borrados": 0}
    c.planes.deshacer_no_hecha(c.id_de(D24), HOY)  # undone and trained: as it was
    c.pasada()
    assert "2026-11-24" not in c.de_sesiones()

    c.planes.quitar_sesion_pasada(c.id_de(D29), HOY)  # removed: its event leaves
    resumen = c.pasada()
    assert resumen["borrados"] == 1 and "2026-11-29" not in c.de_sesiones()
    assert c.pasada() == {"creados": 0, "cambiados": 0, "borrados": 0}


def test_calendar_sin_store_solo_marca_las_marcadas(tmp_path):  # R7: without the activities, only the marked ones
    c = Calendario(tmp_path)
    c.conectar()
    c.planes.marcar_no_hecha(c.id_de(D25), None, HOY)
    sincronizar(c.planes, c.calendario, HOY, zona="Europe/Madrid")
    titulos = c.de_sesiones()
    assert titulos["2026-11-25"] == "🏃 No hecha · Series 6 × 1 km"
    assert titulos["2026-11-24"] == "🏃 Rodaje en grupo 50′"
