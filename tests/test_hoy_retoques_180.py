"""Unit 180 (REC-93 of `ver-dia-movil`): the times by sport of the week before in GET /api/hoy/semana.

Plans: R-568 · C-737, C-738 (R-566, R-567 are painted by the screen: the E2E). R4 (portante) and R5 of the unit: the
week before brings its four sports (`deportes`, the same shape and the same function as `semana.deportes` of /api/hoy,
`hoy.semana` with its Monday); this week the very same ones /api/hoy says; the week after, none. The `texto` of each
sport in /api/hoy does not change (others read it).

Today is Friday 2026-10-23 (the week of 19 to 25/10). The week before: a ride of 1 h 14 (32 km), a run of 40 min
(6,6 km) and a gym of 1 h 19. This week: a run of 30 min (5 km) and two gyms of 1 h 05 and 1 h (2 h 05). Every value is
invented; nothing calls Garmin or any outside service.
"""
from __future__ import annotations

from datetime import date, timedelta

from test_hoy_semana_160 import LUNES, Entorno

from tridata import hoy
from tridata.models import Activity

VIERNES = date(2026, 10, 23)
PASADA = LUNES - timedelta(days=7)  # 2026-10-12
SIGUIENTE = LUNES + timedelta(days=7)  # 2026-10-26


def actividad(ident: str, dia: date, tipo: str, minutos: int, metros: float | None) -> Activity:
    return Activity(activity_id=ident, activity_date=dia, activity_type=tipo, name=f"Actividad inventada {ident}",
                    duration_seconds=minutos * 60, moving_duration_seconds=minutos * 60, distance_meters=metros,
                    start_time_local=f"{dia.isoformat()} 18:30:00")


def entorno(tmp_path) -> Entorno:
    e = Entorno(tmp_path, hoy=VIERNES)
    e.store.save_activities([
        actividad("pas-bici", PASADA, "road_biking", 74, 32000.0),
        actividad("pas-carrera", PASADA + timedelta(days=1), "running", 40, 6600.0),
        actividad("pas-gym", PASADA + timedelta(days=3), "strength_training", 79, None),
        actividad("est-carrera", LUNES, "running", 30, 5000.0),
        actividad("est-gym-1", LUNES + timedelta(days=1), "strength_training", 65, None),
        actividad("est-gym-2", LUNES + timedelta(days=3), "strength_training", 60, None),
    ])
    return e


def _por_clave(deportes: list[dict]) -> dict[str, dict]:
    return {d["clave"]: d for d in deportes}


def test_la_semana_pasada_trae_sus_deportes(tmp_path):  # R4 (portante) · R-568, C-737
    e = entorno(tmp_path)
    r = e.cliente.get(f"/api/hoy/semana?lunes={PASADA.isoformat()}")
    assert r.status_code == 200
    s = r.json()
    assert "deportes" in s, "the week before must bring its times by sport (R-568)"
    assert [d["clave"] for d in s["deportes"]] == ["natacion", "bici", "carrera", "gimnasio"]
    por = _por_clave(s["deportes"])
    assert (por["natacion"]["segundos"], por["natacion"]["sesiones"]) == (0, 0)
    assert (por["bici"]["segundos"], por["bici"]["km"], por["bici"]["sesiones"]) == (74 * 60, 32.0, 1)
    assert (por["carrera"]["segundos"], por["carrera"]["km"], por["carrera"]["sesiones"]) == (40 * 60, 6.6, 1)
    assert (por["gimnasio"]["segundos"], por["gimnasio"]["sesiones"]) == (79 * 60, 1)
    # its own, never this week's
    esta = _por_clave(e.hoy_api()["semana"]["deportes"])
    assert (esta["gimnasio"]["segundos"], esta["gimnasio"]["sesiones"]) == (125 * 60, 2)
    assert por["gimnasio"] != esta["gimnasio"] and por["carrera"] != esta["carrera"]


def test_la_pasada_es_la_misma_cuenta_que_la_de_hoy(tmp_path):  # R4 · the same function, `hoy.semana`, its Monday
    e = entorno(tmp_path)
    s = e.cliente.get(f"/api/hoy/semana?lunes={PASADA.isoformat()}").json()
    assert s["deportes"] == hoy.semana(e.store, e.planes, VIERNES, PASADA)["deportes"]
    assert hoy.semana(e.store, e.planes, VIERNES)["lunes"] == LUNES.isoformat()  # by default, today's Monday


def test_esta_semana_los_de_api_hoy(tmp_path):  # R4 · going back to this week, this week's
    e = entorno(tmp_path)
    s = e.cliente.get(f"/api/hoy/semana?lunes={LUNES.isoformat()}").json()
    assert s["deportes"] == e.hoy_api()["semana"]["deportes"]


def test_la_semana_que_viene_sin_deportes(tmp_path):  # R4 · C-738
    e = entorno(tmp_path)
    s = e.cliente.get(f"/api/hoy/semana?lunes={SIGUIENTE.isoformat()}").json()
    assert not s.get("deportes")


def test_el_texto_de_api_hoy_no_cambia(tmp_path):  # R5: the `texto` of each sport (the coach reads it)
    e = entorno(tmp_path)
    textos = [d["texto"] for d in e.hoy_api()["semana"]["deportes"]]
    assert textos == ["0 km", "0 min", "5 km", "2 sesiones"]
