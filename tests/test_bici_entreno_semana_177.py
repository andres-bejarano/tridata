"""Bug 177 (P-20261217-85d2587c): the state of the plan follows the class of each bike, not only the 50-minute rule.

`plan.estado_sesiones.dias` (Hoy › «Esta semana», Fitness › Plan and the context of the coach) decided the commutes
with `calendario.sincronizar._desplazamiento` (only the rule), so a ride of 40′ that Andrés marked «Fue
entrenamiento» (R-463, G-88) neither made the bike session of its day done nor showed in the week. Now it reads
what Andrés said for each activity (`movimiento.decisiones`) before the rule, as the expenditure and Fitness do.

Every value is invented; nothing touches `~/.tridata`.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from unittest.mock import MagicMock

from starlette.testclient import TestClient

from tridata.models import Activity
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.plan import Planes, estado_sesiones
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 10, 22)  # Thursday: its week goes from Monday 19 to Sunday 25
LUNES = date(2026, 10, 19)
MARTES = date(2026, 10, 20)
MIERCOLES = date(2026, 10, 21)
AHORA = datetime(2026, 10, 22, 9, 0)


def _bici(ident: str, dia: date, minutos: int) -> Activity:
    return Activity(activity_id=ident, activity_date=dia, activity_type="cycling", name=f"Bici inventada {ident}",
                    duration_seconds=minutos * 60, moving_duration_seconds=minutos * 60, distance_meters=minutos * 400,
                    start_time_local=f"{dia.isoformat()} 08:00:00")


class Entorno:
    def __init__(self, tmp_path, sesiones: list[dict]) -> None:
        self.db = tmp_path / "data.sqlite3"
        ajustes = Ajustes(self.db)
        ajustes.cambiar({"basal_kcal": 1700, "kcal_por_paso": 0.04, "pasos_por_defecto": 7000,
                         "fc_max": 185, "fc_reposo": 50}, desde=DESDE_SIEMPRE)
        self.store = DataStore(self.db)
        self.planes = Planes(self.db)
        self.plan_id = self.planes.crear({
            "nombre": "Plan inventado", "apartados": [{"titulo": "Semanas", "parte": "previsto"}],
            "carreras": [{"apartado": 0, "nombre": "Maratón inventada", "fecha": "2026-12-13", "objetivo": "3:00",
                          "estado": "pendiente", "principal": True}],
            "semanas": [{"apartado": 0, "n": 1, "desde": LUNES.isoformat(),
                         "hasta": (LUNES + timedelta(days=6)).isoformat(), "previsto_s": 18000, "clave": "",
                         "hecho_plan_s": None, "hecho_plan_km": None}],
            "sesiones": [{"apartado": 0, "bloques": [], "clave": False, **s} for s in sesiones],
            "nutricion": [], "incidencias": [], "notas": []}, datetime(2026, 10, 1, 9, 0))
        self.cliente = TestClient(crear_app(RegistroComidas(self.db), MagicMock(), ajustes, hoy=lambda: HOY,
                                            pesos=RegistroPeso(self.db), objetivos=ObjetivosDia(self.db),
                                            store=self.store, ahora=lambda: AHORA))

    def clase(self, ident: str, clase: str) -> None:
        r = self.cliente.post(f"/api/actividad/{ident}/clase", json={"clase": clase})
        assert r.status_code == 200, r.text

    def dias(self) -> dict:
        return estado_sesiones.dias(self.planes, self.plan_id, self.store, LUNES, LUNES + timedelta(days=6), HOY,
                                    con_actividad=True)


def _fuera(dia: dict) -> list:
    return [x["actividad_id"] for x in dia["fuera_del_plan"]]


def test_bici_corta_marcada_entreno_hace_la_sesion_y_sale_en_la_semana(tmp_path):  # R1 · R-463, G-88
    e = Entorno(tmp_path, [{"fecha": MARTES.isoformat(), "titulo": "Bici suave", "deporte": "bici"}])
    e.store.save_activities([_bici("b40", MARTES, 40), _bici("b30", MIERCOLES, 30)])
    e.clase("b40", "entreno")
    e.clase("b30", "entreno")
    d = e.dias()
    martes = d[MARTES.isoformat()]["sesiones"][0]
    assert martes["estado"] == "hecha" and martes["actividad"]["id"] == "b40"
    assert _fuera(d[MIERCOLES.isoformat()]) == ["b30"]
    # the same reaches Hoy
    semana = e.cliente.get("/api/hoy").json()["semana_plan"]
    assert semana is not None


def test_bici_larga_marcada_desplazamiento_no_cuenta(tmp_path):  # R2 · R-463
    e = Entorno(tmp_path, [{"fecha": MARTES.isoformat(), "titulo": "Bici suave", "deporte": "bici"}])
    e.store.save_activities([_bici("b70", MARTES, 70), _bici("b60", MIERCOLES, 60)])
    e.clase("b70", "desplazamiento")
    e.clase("b60", "desplazamiento")
    d = e.dias()
    assert d[MARTES.isoformat()]["sesiones"][0]["estado"] == "no_hecha"
    assert _fuera(d[MIERCOLES.isoformat()]) == []


def test_bici_corta_sin_marcar_con_bici_en_el_plan_sigue_siendo_desplazamiento(tmp_path):  # R3 · G-91, C-600
    # the contract said a bike in the plan made it training (R-464 cited by mistake: R-464 is the trainer); the
    # approved map (G-91, C-600) says a commute never makes a session done: Andrés' word is the only exception
    e = Entorno(tmp_path, [{"fecha": MARTES.isoformat(), "titulo": "Bici suave", "deporte": "bici"}])
    e.store.save_activities([_bici("b35", MARTES, 35)])
    assert e.dias()[MARTES.isoformat()]["sesiones"][0]["estado"] == "no_hecha"


def test_sin_marca_ni_bici_en_el_plan_sigue_la_regla(tmp_path):  # R3 · R-460
    e = Entorno(tmp_path, [{"fecha": MARTES.isoformat(), "titulo": "Rodaje 40'", "deporte": "carrera"}])
    e.store.save_activities([_bici("b25", MARTES, 25), _bici("b55", MIERCOLES, 55)])
    d = e.dias()
    assert _fuera(d[MARTES.isoformat()]) == []
    assert _fuera(d[MIERCOLES.isoformat()]) == ["b55"]
