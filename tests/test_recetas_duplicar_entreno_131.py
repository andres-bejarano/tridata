"""Unit 131 (REC-66, REC-67 of `ver-dia-movil` / `apuntar-comida`): duplicar un alimento y el entreno previsto de hoy.

- R3 (R-402, C-506) — criterio portante: POST /api/alimento/ID/duplicar crea una copia idéntica (nombre, cantidad,
  unidad, kcal, macros, origen, provisional, estimado, postre, estado) en la MISMA sección y el mismo día; suma al
  total del día y el original no cambia.
- R5: la copia de un alimento de «kcal a mano» o de una receta conserva su origen; mover la copia no cambia el total.
- R4 (R-400, C-503..C-505): GET /api/hoy trae `entreno_previsto`, las sesiones del plan en curso de hoy con su lectura
  (repeticiones agrupadas y tira por zonas, la de `web/plan.py`), sus minutos y si está en el Garmin; sin plan, [].
  Y `entreno_hecho`, lo de `entreno` con distancia, ritmo y pulso.

Every value is invented.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from starlette.testclient import TestClient

from tridata.models import Activity
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, Alimento, RegistroComidas
from tridata.nutricion.recetas import Recetario
from tridata.plan import Planes
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 10, 21)  # a Wednesday
MANANA = HOY + timedelta(days=1)
SERIES = ["20′ suave", *["5′ a 4:05", "2′ rec"] * 3, "15′ suave"]


class Entorno:
    def __init__(self, tmp_path) -> None:
        self.db = tmp_path / "data.sqlite3"
        self.ajustes = Ajustes(self.db)
        self.ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000},
                             desde=DESDE_SIEMPRE)
        self.registro = RegistroComidas(self.db)
        self.store = DataStore(self.db)
        self.cliente = TestClient(crear_app(self.registro, None, self.ajustes, hoy=lambda: HOY, store=self.store,
                                            actualizar_garmin=MagicMock(), ahora=lambda: datetime(2026, 10, 21, 10)))

    def ok(self, ruta: str, cuerpo: dict | None = None) -> dict:
        r = self.cliente.post(ruta, json=cuerpo or {})
        assert r.status_code == 200, r.text
        return r.json()

    def dia(self, fecha: date = HOY) -> dict:
        return self.cliente.get(f"/api/dia?fecha={fecha.isoformat()}").json()

    def arroz(self, seccion: str = "comida") -> dict:
        """Arroz cocido, 180 g, 232 kcal, con macros, en `seccion`."""
        a = Alimento(nombre="Arroz cocido", dia=HOY, cantidad=180, unidad="g", kcal=232, proteina_g=4.9,
                     hidratos_g=50.4, grasa_g=0.5, estimado=True, supuestos=["ración de táper"],
                     origen="estimado a ojo", postre=False)
        return self.registro.guardar([a], hoy=HOY, texto="arroz", sin_cambios=True, seccion=seccion)[0]


@pytest.fixture
def e(tmp_path) -> Entorno:
    return Entorno(tmp_path)


CAMPOS = ("dia", "nombre", "cantidad", "unidad", "kcal", "proteina_g", "hidratos_g", "grasa_g", "estado", "estimado",
          "supuestos", "pendiente_cantidad", "origen", "provisional", "seccion", "postre")


# -- R3 (portante): la copia lleva TODOS los campos, en la misma sección, y suma al día --------------------------------

def test_duplicar_copia_todos_los_campos_y_suma_al_total(e):  # R3 · R-402, C-506
    original = e.arroz()
    e.registro.guardar([Alimento(nombre="Pan de molde", dia=HOY, cantidad=2, unidad="unidades", kcal=168)],
                       hoy=HOY, texto="pan", sin_cambios=True, seccion="comida")
    antes = e.dia()["total_kcal"]

    r = e.ok(f"/api/alimento/{original['id']}/duplicar")

    copia = r["alimento"]
    assert copia["id"] != original["id"]
    assert copia["copia_de"] == original["id"]
    for campo in CAMPOS:
        assert copia[campo] == original[campo], f"R3: la copia no lleva el mismo «{campo}»"
    assert r["dia"]["total_kcal"] == pytest.approx(antes + 232), "R3: la copia no suma al total del día"
    assert e.dia()["total_kcal"] == pytest.approx(antes + 232)
    del_dia = [a for a in e.dia()["alimentos"] if a["nombre"] == "Arroz cocido"]
    assert len(del_dia) == 2 and all(a["seccion"] == "comida" for a in del_dia)
    assert e.registro.alimento(original["id"]) == original  # el original, intacto


def test_duplicar_un_planeado_sigue_planeado(e):  # R3: copia idéntica también en su estado
    planeado = e.registro.guardar([Alimento(nombre="Salmón al horno", dia=MANANA, cantidad=180, unidad="g", kcal=374)],
                                  hoy=HOY, texto="salmón", sin_cambios=True, seccion="cena")[0]
    copia = e.ok(f"/api/alimento/{planeado['id']}/duplicar")["alimento"]
    assert (copia["estado"], copia["dia"], copia["seccion"]) == ("planeado", MANANA.isoformat(), "cena")
    assert e.dia(MANANA)["planeado_kcal"] == pytest.approx(748)


def test_duplicar_un_postre_sin_seccion_lo_deja_igual(e):  # R3
    postre = e.registro.guardar([Alimento(nombre="Yogur", dia=HOY, cantidad=125, unidad="g", kcal=80, postre=True)],
                                hoy=HOY, texto="yogur", sin_cambios=True)[0]
    copia = e.ok(f"/api/alimento/{postre['id']}/duplicar")["alimento"]
    assert (copia["postre"], copia["seccion"]) == (True, None)


def test_duplicar_lo_que_no_esta_no_crea_nada(e):  # R3
    r = e.cliente.post("/api/alimento/999/duplicar", json={})
    assert r.status_code == 404
    assert e.dia()["alimentos"] == []


# -- R5: kcal a mano y receta conservan su origen; mover la copia no cambia el total -----------------------------------

def test_duplicar_kcal_a_mano_conserva_que_es_a_mano(e):  # R5
    a_mano = e.ok("/api/alimento", {"nombre": "dátiles", "dia": HOY.isoformat(), "kcal": 17})["alimento"]
    copia = e.ok(f"/api/alimento/{a_mano['id']}/duplicar")["alimento"]
    assert (copia["cantidad"], copia["kcal"], copia["estimado"], copia["pendiente_cantidad"]) == (None, 17, False, False)
    assert e.dia()["total_kcal"] == pytest.approx(34)


def test_duplicar_de_una_receta_conserva_su_origen(e):  # R5
    rec = Recetario(e.db)
    receta = rec.crear_receta({"nombre": "Lentejas de la abuela", "peso_neto_g": 2000, "ingredientes": [
        {"nombre": "lenteja seca", "cantidad": 500, "unidad": "g", "kcal": 1650}]}, HOY)
    apuntada = e.ok("/api/alimento", {"nombre": "Lentejas de la abuela", "dia": HOY.isoformat(), "cantidad": 300,
                                      "unidad": "g", "guardado": {"tipo": "receta", "id": receta["id"]}})["alimento"]
    assert apuntada["origen"]  # «de tu receta …»
    copia = e.ok(f"/api/alimento/{apuntada['id']}/duplicar")["alimento"]
    assert (copia["origen"], copia["kcal"], copia["provisional"]) == (apuntada["origen"], apuntada["kcal"],
                                                                     apuntada["provisional"])


def test_mover_la_copia_no_cambia_el_total(e):  # R5 · R-402
    original = e.arroz()
    copia = e.ok(f"/api/alimento/{original['id']}/duplicar")["alimento"]
    total = e.dia()["total_kcal"]
    movida = e.ok(f"/api/alimento/{copia['id']}/seccion", {"seccion": "cena"})
    assert movida["alimento"]["seccion"] == "cena"
    assert movida["dia"]["total_kcal"] == pytest.approx(total)


# -- R4: el entreno previsto de hoy en /api/hoy ---------------------------------------------------------------------

def _plan(sesiones: list[dict]) -> dict:
    lunes = HOY - timedelta(days=HOY.weekday())
    return {"nombre": "Maratón inventada", "apartados": [{"titulo": "Semanas", "parte": "previsto"}],
            "carreras": [{"apartado": 0, "nombre": "Maratón inventada", "fecha": "2026-12-13", "objetivo": "2:59",
                          "estado": "pendiente", "principal": True}],
            "semanas": [{"apartado": 0, "n": 1, "desde": lunes.isoformat(),
                         "hasta": (lunes + timedelta(days=6)).isoformat(), "previsto_s": 18000, "clave": "series",
                         "hecho_plan_s": None, "hecho_plan_km": None}],
            "sesiones": sesiones, "nutricion": [], "incidencias": [], "notas": []}


def _sesion(dia: date, titulo: str, bloques: list[str]) -> dict:
    return {"apartado": 0, "fecha": dia.isoformat(), "titulo": titulo, "bloques": bloques, "clave": False}


def test_hoy_sin_plan_no_trae_previsto(e):  # R4 · C-505
    h = e.cliente.get("/api/hoy").json()
    assert h["entreno_previsto"] == []
    assert h["entreno_hecho"] == []


def test_hoy_trae_la_sesion_prevista_con_su_lectura(e):  # R4 · R-400, C-503
    planes = Planes(e.db)
    ident = planes.crear(_plan([_sesion(HOY - timedelta(days=1), "Rodaje 40'", ["40' suave"]),
                                _sesion(HOY, "Series 3×5′ a 4:05", SERIES),
                                _sesion(HOY, "Descanso", ["descanso"]),
                                _sesion(MANANA, "Bici", ["1h30 en llano"])]), datetime(2026, 10, 1, 9))
    (hoy_sesion,) = [s for s in planes.sesiones_garmin(ident, HOY, HOY) if s["titulo"].startswith("Series")]
    planes.marcar_garmin(hoy_sesion["id"], 123, 456, datetime(2026, 10, 20, 9), "texto")

    h = e.cliente.get("/api/hoy").json()

    (previsto,) = h["entreno_previsto"]  # el descanso no es un entreno previsto
    assert previsto["titulo"] == "Series 3×5′ a 4:05"
    assert previsto["deporte"] == "carrera"
    assert [p["texto"] for p in previsto["partes"]] == ["20′ suave", "3 × 5′ a 4:05 (2′ rec)", "15′ suave"]
    assert [p["grupo"] for p in previsto["partes"]] == [False, True, False]
    assert [t["zona"] for t in previsto["tira"]] == ["z2", "z4", "rec", "z4", "rec", "z4", "rec", "z2"]
    assert previsto["minutos"] == 56  # 20 + 3 × (5 + 2) + 15
    assert previsto["en_garmin"] is True
    assert h["entreno"] == [] and h["entreno_hecho"] == []


def test_hoy_con_actividad_trae_lo_hecho_y_lo_previsto(e):  # R4 · R-400, C-504
    Planes(e.db).crear(_plan([_sesion(HOY, "Series 3×5′ a 4:05", SERIES)]), datetime(2026, 10, 1, 9))
    e.store.save_activities([Activity(activity_id="r-131", activity_date=HOY, activity_type="running",
                                      name="Chispa 2×5′", duration_seconds=2520, distance_meters=8400, avg_hr=141,
                                      calories=605, avg_pace_seconds_per_km=300)])
    h = e.cliente.get("/api/hoy").json()
    assert [p["titulo"] for p in h["entreno_previsto"]] == ["Series 3×5′ a 4:05"]
    assert h["entreno_previsto"][0]["en_garmin"] is False
    (hecho,) = h["entreno_hecho"]
    assert hecho == {"actividad_id": "r-131", "nombre": "Chispa 2×5′", "deporte": "Carrera", "minutos": 42,
                     "kcal": 605, "km": 8.4, "ritmo": "5:00/km", "pulso": 141}
    assert h["entreno"] == [{"actividad_id": "r-131", "nombre": "Chispa 2×5′", "deporte": "Carrera", "minutos": 42,
                             "kcal": 605}]  # `entreno` sigue como estaba


def test_hoy_hecho_sin_distancia_ni_pulso_no_inventa(e):  # R4: lo que Garmin no dio no sale
    e.store.save_activities([Activity(activity_id="g-131", activity_date=HOY, activity_type="strength_training",
                                      name="Fuerza", duration_seconds=1800)])
    (hecho,) = e.cliente.get("/api/hoy").json()["entreno_hecho"]
    assert (hecho["km"], hecho["ritmo"], hecho["pulso"], hecho["kcal"]) == (None, None, None, None)
