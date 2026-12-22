"""Unit 185 (REC-94 of `apuntar-comida`, R-569..R-574): the caffeine of each day of the last weeks.

- `nutricion.cafeina.cafeina_por_dia(suplementacion, hoy, semanas)`: a row per day (coffee and gels apart, 0 when
  nothing), from the first day with caffeine or the start of the weeks (the later) up to today; never a future day;
  the mean of the full days (without today), for everything, coffee and gels. The same mg as the block of each day.
- `GET /api/cafeina?semanas=4|8|12` (4 by default; another value is 422), with the `hoy()` of the app.

Over a temporary SQLite, every value invented. Plans: `apuntar-comida` R-570..R-573, C-741..C-746.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from tridata.nutricion import DESDE_SIEMPRE, Ajustes, RegistroComidas
from tridata.nutricion.cafeina import cafeina_por_dia
from tridata.nutricion.suplementacion import Suplementacion
from tridata.web import crear_app

HOY = date(2026, 12, 16)  # a Wednesday
AHORA = datetime(2026, 12, 16, 12, 0)
INICIO_4 = HOY - timedelta(days=27)  # the first of the 28 days of 4 weeks


def _apuntar(sup: Suplementacion, dia: date, **datos) -> dict:
    return sup.apuntar(dia, datos, hoy=HOY, ahora=AHORA)


def _cafe(sup: Suplementacion, dia: date, mg: float | None, hora: str = "09:00") -> dict:
    return _apuntar(sup, dia, que="cafe", forma="doble", hora=hora, mg=mg, mg_estimado=False)


@pytest.fixture
def sup(tmp_path: Path) -> Suplementacion:
    RegistroComidas(tmp_path / "data.sqlite3")  # the foods' table: `resumen` reads the milk of the coffees from it
    return Suplementacion(tmp_path / "data.sqlite3")


@pytest.fixture
def con_tomas(sup: Suplementacion) -> Suplementacion:
    """Coffee before the weeks (so they start at their first day), coffee and gels inside, nothing most days, a B12
    and a salt (no caffeine), a coffee without mg, today 55 mg and two gels for a race on Sunday (future)."""
    _cafe(sup, HOY - timedelta(days=40), 200)  # before the 4 weeks
    _cafe(sup, INICIO_4, 100)
    lunes = HOY - timedelta(days=20)
    _cafe(sup, lunes, 130)
    _apuntar(sup, lunes, que="gel", producto="Gel inventado", mg=50, cantidad=2, hora="11:00")  # 2 × 50 = 100
    _apuntar(sup, lunes, que="b12", hora="08:00", dosis="1000 µg")
    _apuntar(sup, lunes, que="sal", producto="Sal inventada", sodio_mg=200, minuto=30)
    _cafe(sup, HOY - timedelta(days=5), None)  # a coffee without its mg: 0, as in the block
    _cafe(sup, HOY - timedelta(days=1), 65)
    _cafe(sup, HOY, 55)
    _apuntar(sup, HOY + timedelta(days=4), que="gel", producto="Gel inventado", mg=100, cantidad=2, minuto=60)
    return sup


def test_un_dia_por_fila_ceros_y_sin_futuro(con_tomas):  # R2, R3 · R-570, R-571, C-741, C-742, C-743
    datos = cafeina_por_dia(con_tomas, HOY, 4)
    assert (datos["desde"], datos["hasta"], datos["semanas"]) == (INICIO_4.isoformat(), HOY.isoformat(), 4)
    dias = datos["dias"]
    assert [d["dia"] for d in dias] == [(INICIO_4 + timedelta(days=i)).isoformat() for i in range(28)]
    por_dia = {d["dia"]: (d["cafe_mg"], d["geles_mg"]) for d in dias}
    assert por_dia[INICIO_4.isoformat()] == (100, 0)
    assert por_dia[(HOY - timedelta(days=20)).isoformat()] == (130, 100)  # the gel: its total (× the number)
    assert por_dia[(HOY - timedelta(days=1)).isoformat()] == (65, 0)
    assert por_dia[HOY.isoformat()] == (55, 0)  # today in its column
    assert por_dia[(HOY - timedelta(days=5)).isoformat()] == (0, 0)
    assert por_dia[(HOY - timedelta(days=10)).isoformat()] == (0, 0)  # nothing: 0, no gap
    assert sum(1 for c, g in por_dia.values() if c == 0 and g == 0) == 24
    assert dias[-1]["dia"] == HOY.isoformat()  # the race gels on Sunday never come out


def test_los_mg_son_los_del_bloque_de_cada_dia(con_tomas):  # R2 · R-570 (R-318): the same as `resumen_dia`
    for d in cafeina_por_dia(con_tomas, HOY, 4)["dias"]:
        resumen = con_tomas.resumen(date.fromisoformat(d["dia"]))
        assert d["cafe_mg"] + d["geles_mg"] == resumen["cafeina_mg"], d
        if "cafeina_geles_mg" in resumen:
            assert (d["cafe_mg"], d["geles_mg"]) == (resumen["cafeina_cafe_mg"], resumen["cafeina_geles_mg"])


def test_la_media_es_de_los_dias_completos_sin_hoy(con_tomas):  # R3, R4 · R-571, R-572, C-744
    datos = cafeina_por_dia(con_tomas, HOY, 4)
    assert datos["dias_completos"] == 27
    assert datos["media"]["todo"] == pytest.approx((100 + 230 + 65) / 27, abs=0.05)
    assert datos["media"]["cafe"] == pytest.approx((100 + 130 + 65) / 27, abs=0.05)
    assert datos["media"]["geles"] == pytest.approx(100 / 27, abs=0.05)


def test_empieza_el_primer_dia_con_cafeina(sup):  # R2, R5 · R-570, R-573, C-746
    primero = HOY - timedelta(days=10)
    _cafe(sup, primero, 90)
    _cafe(sup, HOY - timedelta(days=3), 120)
    for semanas in (4, 8, 12):
        datos = cafeina_por_dia(sup, HOY, semanas)
        assert datos["semanas"] == semanas
        assert datos["desde"] == primero.isoformat()
        assert len(datos["dias"]) == 11 and datos["dias_completos"] == 10
        assert datos["media"] == {"todo": 21.0, "cafe": 21.0, "geles": 0}


def test_doce_semanas_empiezan_antes_que_cuatro(con_tomas):  # R5 · R-573
    datos = cafeina_por_dia(con_tomas, HOY, 12)
    assert datos["desde"] == (HOY - timedelta(days=40)).isoformat()  # the first day with caffeine, after 84 days ago
    assert len(datos["dias"]) == 41 and datos["dias_completos"] == 40
    assert datos["media"]["todo"] == pytest.approx((200 + 100 + 230 + 65) / 40, abs=0.05)
    ocho = cafeina_por_dia(con_tomas, HOY, 8)
    assert ocho["desde"] == (HOY - timedelta(days=40)).isoformat() and len(ocho["dias"]) == 41


def test_sin_cafeina_ninguna_dia_vacio(sup):  # R2: nothing to draw
    _apuntar(sup, HOY - timedelta(days=2), que="b12", hora="08:00")
    _apuntar(sup, HOY + timedelta(days=4), que="gel", mg=100, minuto=60)  # only a future gel: still nothing
    datos = cafeina_por_dia(sup, HOY, 4)
    assert datos["dias"] == [] and datos["media"] == {"todo": None, "cafe": None, "geles": None}
    assert datos["dias_completos"] == 0


def test_solo_hoy_sin_media(sup):  # R4 · R-572: today never counts in the mean
    _cafe(sup, HOY, 80)
    datos = cafeina_por_dia(sup, HOY, 4)
    assert [(d["dia"], d["cafe_mg"], d["geles_mg"]) for d in datos["dias"]] == [(HOY.isoformat(), 80, 0)]
    assert datos["dias_completos"] == 0 and datos["media"] == {"todo": None, "cafe": None, "geles": None}


def test_semanas_que_no_son(sup):
    with pytest.raises(ValueError):
        cafeina_por_dia(sup, HOY, 5)


# -- GET /api/cafeina ----------------------------------------------------------------------------------------------------

@pytest.fixture
def cliente(tmp_path: Path) -> tuple[TestClient, Suplementacion]:
    db = tmp_path / "data.sqlite3"
    ajustes = Ajustes(db)
    ajustes.cambiar({"basal_kcal": 1600, "kcal_por_paso": 0.04}, desde=DESDE_SIEMPRE)
    app = crear_app(RegistroComidas(db), None, ajustes, hoy=lambda: HOY, ahora=lambda: AHORA)
    return TestClient(app), Suplementacion(db)


def test_api_cafeina_por_defecto_cuatro_semanas(cliente):  # R2, R4 · R-570, R-572
    c, sup = cliente
    _cafe(sup, HOY - timedelta(days=40), 200)
    _cafe(sup, HOY - timedelta(days=1), 65)
    _apuntar(sup, HOY - timedelta(days=1), que="gel", mg=100, hora="12:00")
    _cafe(sup, HOY, 55)
    antes = c.get(f"/api/dia?fecha={HOY.isoformat()}").json()
    r = c.get("/api/cafeina")
    assert r.status_code == 200, r.text
    datos = r.json()
    assert datos == cafeina_por_dia(sup, HOY, 4)
    assert datos["desde"] == INICIO_4.isoformat() and len(datos["dias"]) == 28
    assert datos["dias"][-2:] == [{"dia": (HOY - timedelta(days=1)).isoformat(), "cafe_mg": 65, "geles_mg": 100},
                                  {"dia": HOY.isoformat(), "cafe_mg": 55, "geles_mg": 0}]
    assert datos["media"]["todo"] == pytest.approx(165 / 27, abs=0.05)
    assert c.get(f"/api/dia?fecha={HOY.isoformat()}").json() == antes  # R1, R7: reading changes nothing


@pytest.mark.parametrize("semanas", [8, 12])
def test_api_cafeina_ocho_y_doce_semanas(cliente, semanas):  # R5 · R-573
    c, sup = cliente
    _cafe(sup, HOY - timedelta(days=100), 200)  # before 12 weeks: the weeks start at their first day
    r = c.get(f"/api/cafeina?semanas={semanas}")
    assert r.status_code == 200, r.text
    datos = r.json()
    assert datos["semanas"] == semanas
    assert datos["desde"] == (HOY - timedelta(days=7 * semanas - 1)).isoformat()
    assert len(datos["dias"]) == 7 * semanas
    assert datos["media"] == {"todo": 0, "cafe": 0, "geles": 0}


@pytest.mark.parametrize("semanas", ["5", "0", "abc", "4.5", ""])
def test_api_cafeina_semanas_no_validas(cliente, semanas):
    c, _ = cliente
    r = c.get(f"/api/cafeina?semanas={semanas}")
    assert r.status_code == 422, r.text
    assert "4, 8 o 12" in r.json()["error"]


def test_api_cafeina_sin_tomas(cliente):  # nothing logged: no days, no mean
    c, _ = cliente
    r = c.get("/api/cafeina")
    assert r.status_code == 200, r.text
    assert r.json()["dias"] == [] and r.json()["media"]["todo"] is None
