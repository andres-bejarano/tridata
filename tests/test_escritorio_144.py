"""Unit 144 (REC-78 of `ver-fitness`, R-456..R-459, G-65, G-85): TriData on the computer, «Nutrición» — the week by
macros against the expenditure with its training on top, the day chosen with its meals, and food and training together.

Plans v65: R-456 (C-576), R-457 (C-577), R-458 (C-578), R-459 (C-579) · G-65, G-85. Unit level for the pure module
(`escritorio_nutricion`) and integration for its route; the page is the E2E's. Criterio portante: R2 (R-457), what was
eaten by macros against the expenditure with the training on top. Every value is invented: foods, weights, sessions.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest
from starlette.testclient import TestClient

from tridata import escritorio, escritorio_nutricion as nutri
from tridata.models import Activity
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, Alimento, Cierres, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.nutricion import macros
from tridata.nutricion.suplementacion import Suplementacion
from tridata.plan import Planes
from tridata.storage import DataStore
from tridata.web import crear_app

HOY = date(2026, 11, 29)  # a Sunday: the week from Monday 23 to Sunday 29
LUNES = date(2026, 11, 23)
JUEVES = date(2026, 11, 26)
AJUSTES = {"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000, "objetivo_pct": -10}
# a food whose three macros give exactly its kcal: 4 × 20 + 4 × 50 + 9 × 10 = 370
P, C, G = 20.0, 50.0, 10.0


class Mundo:
    """A temporary SQLite with the repositories of the app over it."""

    def __init__(self, carpeta) -> None:
        self.db = carpeta / "data.sqlite3"
        self.registro = RegistroComidas(self.db)
        self.pesos = RegistroPeso(self.db)
        self.objetivos = ObjetivosDia(self.db)
        self.ajustes = Ajustes(self.db)
        self.ajustes.cambiar(AJUSTES, desde=DESDE_SIEMPRE)
        self.store = DataStore(self.db)
        self.cierres = Cierres(self.db, ajustes=self.ajustes, pesos=self.pesos, objetivos=self.objetivos,
                               store=self.store, registro=self.registro)
        self.suplementacion = Suplementacion(self.db)
        self.planes = Planes(self.db)

    def fuentes(self) -> nutri.Fuentes:
        return nutri.Fuentes(registro=self.registro, pesos=self.pesos, ajustes=self.ajustes, objetivos=self.objetivos,
                             cierres=self.cierres, store=self.store, planes=self.planes,
                             suplementacion=self.suplementacion)

    def comer(self, dia: date, nombre: str, kcal: float | None, p: float | None = None, c: float | None = None,
              g: float | None = None, *, seccion: str | None = None, hoy: date = HOY) -> None:
        alimento = Alimento(nombre=nombre, dia=dia, cantidad=100, unidad="g", kcal=kcal, proteina_g=p,
                            hidratos_g=c, grasa_g=g)
        self.registro.guardar([alimento], hoy=hoy, texto=nombre, sin_cambios=True, seccion=seccion)

    def sesion(self, ident: str, dia: date, tipo: str, segundos: int, *, metros: float | None = None,
               nombre: str = "Garmin") -> None:
        self.store.save_activities([Activity(activity_id=ident, activity_date=dia, activity_type=tipo, name=nombre,
                                             duration_seconds=segundos, distance_meters=metros, avg_hr=140,
                                             start_time_local=f"{dia.isoformat()} 09:00:00")])

    def app(self):
        return crear_app(self.registro, None, self.ajustes, hoy=lambda: HOY, pesos=self.pesos,
                         objetivos=self.objetivos, store=self.store, cierres=self.cierres)


@pytest.fixture(autouse=True)
def _limpio(monkeypatch):
    monkeypatch.setenv("TRIDATA_HR_MAX", "190")
    monkeypatch.setenv("TRIDATA_HR_REST", "60")
    escritorio.olvidar()
    nutri.olvidar()


@pytest.fixture
def mundo(tmp_path) -> Mundo:
    return Mundo(tmp_path)


def _semana_de_prueba(m: Mundo) -> None:
    """Monday to Saturday closed (Wednesday without food: never closed), Sunday open. Thursday: a ride of 1 h 30 and
    its four meals; Tuesday a food without macros; weights 75,0 the Sunday before and 74,6 on Saturday; goal 72."""
    m.ajustes.cambiar({"objetivo_peso": {"kg": 72.0, "fecha": "2027-03-01"}}, desde=DESDE_SIEMPRE)
    for i in range(7):
        dia = LUNES + timedelta(days=i)
        if dia == LUNES + timedelta(days=2):  # Wednesday: nothing eaten
            continue
        m.comer(dia, "Arroz de prueba", 370, P, C, G, seccion="comida")
        m.comer(dia, "Avena de prueba", 370, P, C, G, seccion="desayuno")
    m.comer(LUNES + timedelta(days=1), "Bollo sin macros", 300)  # Tuesday: 300 kcal without macros
    m.comer(JUEVES, "Gel de prueba", 370, P, C, G, seccion="carrera")
    m.comer(JUEVES, "Pasta de prueba", 370, P, C, G, seccion="cena")
    m.suplementacion.poner_hora_seccion(JUEVES, "desayuno", "07:30")
    m.sesion("bici", JUEVES, "road_biking", 5400, metros=45000)
    m.sesion("rodaje", LUNES, "running", 2700, metros=8000)
    m.pesos.apuntar(LUNES - timedelta(days=1), 75.0, hoy=HOY)
    m.pesos.apuntar(HOY - timedelta(days=1), 74.6, hoy=HOY)
    for i in range(6):
        dia = LUNES + timedelta(days=i)
        if dia != LUNES + timedelta(days=2):
            m.cierres.cerrar_comida(dia)


# -- R1 (R-456): the four figures of the week, the same as the app ------------------------------------------------------

def test_cifras_de_la_semana_iguales_a_la_app(mundo):  # R1 · C-576
    _semana_de_prueba(mundo)
    datos = nutri.nutricion(mundo.fuentes(), HOY)
    assert datos["vista"] == "semana"
    assert (datos["desde"], datos["hasta"]) == ("2026-11-23", "2026-11-29")
    assert datos["titulo"] == "Del 23 al 29 de noviembre"
    assert datos["anterior"] == "2026-11-22" and datos["siguiente"] is None  # the week of today: none after it

    with TestClient(mundo.app()) as cliente:
        app = cliente.get("/api/balance/semana", params={"fecha": HOY.isoformat()}).json()
        de_la_app = cliente.get("/api/balance/semanas").json()["semanas"][0]
    b = datos["cifras"]["balance"]
    assert b["kcal"] == app["acumulado_kcal"]
    assert b["media_kcal"] == app["semana"]["balance_medio_kcal"]
    assert b["dias"] == app["semana"]["dias"] == 5  # Monday, Tuesday, Thursday, Friday and Saturday

    p = datos["cifras"]["peso"]
    assert p["kg"] == 74.6 and p["cambio_kg"] == -0.4 and p["objetivo_kg"] == 72.0

    pr = datos["cifras"]["proteina"]  # the mean of the days with a verdict, as the card «Macros» of the app
    dias = macros._dias(mundo.registro, mundo.pesos, mundo.store, mundo.planes, LUNES, HOY, HOY)
    juzgados = [d["proteina"]["g_kg"] for d in dias.values() if d["proteina"]["veredicto"] is not None]
    assert juzgados and pr["g_kg"] == round(sum(juzgados) / len(juzgados), 1)
    assert pr["objetivo_g_kg"] == [1.6, 2.0]

    e = datos["cifras"]["entreno"]
    assert e["segundos"] == 5400 + 2700 and e["texto"] == "2 h 15"
    assert e["gasto_medio_kcal"] == de_la_app["gasto_medio_kcal"]


# -- R2 (R-457): what was eaten by macros against the expenditure, the training on top — criterio portante -----------

def test_barras_por_macros_con_el_gasto_y_el_entreno_encima(mundo):  # R2 · C-577
    _semana_de_prueba(mundo)
    datos = nutri.nutricion(mundo.fuentes(), HOY)
    g = datos["grafica"]
    assert g["agrupado"] == "dia"
    cols = g["columnas"]
    assert [c["dia"] for c in cols] == [(LUNES + timedelta(days=i)).isoformat() for i in range(7)]

    jueves = cols[3]
    # four foods of 370 kcal: protein 80, carbohydrates 200 and fat 90 kcal each
    assert (jueves["proteina_kcal"], jueves["hidratos_kcal"], jueves["grasa_kcal"]) == (320, 800, 360)
    assert jueves["sin_macros_kcal"] == 0 and jueves["comido_kcal"] == 1480
    assert jueves["entreno"] == "Bici 1 h 30"
    with TestClient(mundo.app()) as cliente:
        filas = cliente.get("/api/balance/semana", params={"fecha": HOY.isoformat()}).json()["filas"]
    assert [c["gasto_kcal"] for c in cols] == [f["gasto_kcal"] for f in filas]  # the line: the app's expenditure
    assert all(c["comido_kcal"] == f["comido_kcal"] for c, f in zip(cols, filas, strict=True))

    martes = cols[1]  # R5: the food without macros counts in kcal, grey
    assert martes["sin_macros_kcal"] == 300
    assert martes["proteina_kcal"] + martes["hidratos_kcal"] + martes["grasa_kcal"] + 300 == martes["comido_kcal"]
    assert cols[0]["entreno"] == "Rodaje" and cols[1]["entreno"] == "Descanso"
    assert cols[2]["sin_comida"] is True and cols[2]["comido_kcal"] == 0  # R5: Wednesday without a bar


def test_macros_que_no_suman_sus_kcal_se_reparten_en_proporcion(mundo):  # R2: the bar adds up to what was eaten
    mundo.comer(HOY, "Plato de prueba", 400, P, C, G)  # its macros give 370: each one × 400/370
    col = nutri.nutricion(mundo.fuentes(), HOY)["grafica"]["columnas"][6]
    for clave, kcal in (("proteina_kcal", 80), ("hidratos_kcal", 200), ("grasa_kcal", 90)):
        assert abs(col[clave] - kcal * 400 / 370) < 1, clave  # whole kcal, rounded so that they add up
    assert col["proteina_kcal"] + col["hidratos_kcal"] + col["grasa_kcal"] == 400


def test_mes_y_tres_meses_por_semanas_con_el_peso(mundo):  # R2: by weeks, the mean a day, with the weight
    _semana_de_prueba(mundo)
    mes = nutri.nutricion(mundo.fuentes(), HOY, vista="mes")
    assert mes["desde"] == "2026-11-02" and mes["hasta"] == "2026-11-29"
    g = mes["grafica"]
    assert g["agrupado"] == "semana" and len(g["columnas"]) == 4
    ultima = g["columnas"][-1]
    with TestClient(mundo.app()) as cliente:
        semana = cliente.get("/api/balance/semanas").json()["semanas"][0]
    assert ultima["desde"] == "2026-11-23"
    assert ultima["comido_kcal"] == semana["comido_medio_kcal"] and ultima["gasto_kcal"] == semana["gasto_medio_kcal"]
    assert ultima["peso_kg"] == semana["peso_medio_kg"]
    total = ultima["proteina_kcal"] + ultima["hidratos_kcal"] + ultima["grasa_kcal"] + ultima["sin_macros_kcal"]
    assert abs(total - ultima["comido_kcal"]) <= 2  # rounded parts
    assert g["columnas"][0]["sin_comida"] is True
    tres = nutri.nutricion(mundo.fuentes(), HOY, vista="3m")
    assert len(tres["grafica"]["columnas"]) == 13 and tres["anterior"] == "2026-08-30"


# -- R3 (R-458): the day chosen -------------------------------------------------------------------------------------

def test_dia_elegido_objetivo_macros_y_comidas(mundo):  # R3 · C-578
    _semana_de_prueba(mundo)
    datos = nutri.nutricion(mundo.fuentes(), HOY, dia=JUEVES)
    d = datos["dia"]
    assert d["fecha"] == "2026-11-26" and d["titulo"] == "Jueves 26" and d["etiqueta"] == "Bici 1 h 30"
    with TestClient(mundo.app()) as cliente:
        app = cliente.get("/api/dia", params={"fecha": JUEVES.isoformat()}).json()
    assert d["objetivo_kcal"] == app["barra"]["objetivo_kcal"] and d["comido_kcal"] == app["barra"]["comido_kcal"]
    assert d["planeado_kcal"] == app["planeado_kcal"]

    m = d["macros"]  # G-65 with 74,6 kg (the last weight up to that day: 75,0) and 1 h 30
    assert m["proteina"]["g"] == 80 and m["proteina"]["objetivo_g"] == [120, 150]
    assert m["hidratos"]["g"] == 200 and m["hidratos"]["objetivo_g"] == [450, 750]
    assert m["grasa"]["g"] == 40 and m["grasa"]["objetivo_g_min"] == round(1480 * 0.2 / 9)
    assert m["aviso_peso"] is None

    secciones = d["comidas"]
    assert [s["seccion"] for s in secciones] == ["desayuno", "comida", "cena", "carrera"]
    assert [s["nombre"] for s in secciones] == ["Desayuno", "Comida", "Cena", "Nutrición en carrera"]
    assert secciones[0]["hora"] == "07:30" and secciones[0]["aproximada"] is False
    assert secciones[1]["hora"] == "14:30" and secciones[1]["aproximada"] is True  # the typical one
    assert secciones[0]["kcal"] == 370 and secciones[0]["alimentos"][0]["nombre"] == "Avena de prueba"


def test_dia_por_defecto_hoy_o_el_ultimo_con_datos(mundo):  # R2: today, or the last day with data
    _semana_de_prueba(mundo)
    assert nutri.nutricion(mundo.fuentes(), HOY)["dia"]["fecha"] == HOY.isoformat()
    antes = nutri.nutricion(mundo.fuentes(), HOY, desde=LUNES - timedelta(days=7))
    assert antes["dia"]["fecha"] == "2026-11-22"  # nothing eaten that week: its last day
    mundo.comer(date(2026, 11, 18), "Cena de prueba", 370, P, C, G, hoy=HOY)
    antes = nutri.nutricion(mundo.fuentes(), HOY, desde=LUNES - timedelta(days=7))
    assert antes["dia"]["fecha"] == "2026-11-18"


def test_dia_sin_peso_y_sin_macros(mundo):  # R3, R5: without a weight the app's warning; a food without macros, grey
    mundo.comer(HOY, "Bollo sin macros", 300, seccion="merienda")
    d = nutri.nutricion(mundo.fuentes(), HOY)["dia"]
    assert d["macros"]["aviso_peso"] == macros.AVISO_SIN_PESO
    assert d["macros"]["proteina"]["objetivo_g"] is None
    assert d["comidas"][0]["alimentos"][0]["sin_macros"] is True


def test_dia_futuro_no_se_elige(mundo):  # R5
    with pytest.raises(ValueError):
        nutri.nutricion(mundo.fuentes(), HOY, dia=HOY + timedelta(days=1))
    datos = nutri.nutricion(mundo.fuentes(), date(2026, 11, 26))  # Thursday: Friday to Sunday still to come
    assert [c["futuro"] for c in datos["grafica"]["columnas"]] == [False] * 4 + [True] * 3
    assert all(c["gasto_kcal"] is None and c["entreno"] is None for c in datos["grafica"]["columnas"][4:])


# -- R4 (R-459): food and training together -------------------------------------------------------------------------

def test_comida_y_entreno_juntos(mundo):  # R4 · C-579
    _semana_de_prueba(mundo)
    mundo.sesion("tirada", HOY, "running", 2 * 3600, metros=22000, nombre="Tirada")
    mundo.sesion("corta", HOY - timedelta(days=1), "running", 74 * 60, metros=12000)  # 74′: not long
    datos = nutri.nutricion(mundo.fuentes(), HOY)
    filas = datos["cruce"]["filas"]
    assert [f["actividad_id"] for f in filas] == ["tirada", "bici"]  # newest first; 75′ or more
    tirada = filas[0]
    assert tirada["fecha"] == HOY.isoformat() and tirada["nombre"] == "Tirada larga"
    # Saturday: 2 foods with 50 g of carbohydrates each over 74,6 kg
    assert tirada["hidratos_antes_g_kg"] == round(100 / 74.6, 1)
    assert tirada["kcal_dia"] == 740
    assert tirada["deriva"] is None and tirada["fidelidad"] is None  # no series second by second
    assert "pocas para sacar conclusiones" in datos["cruce"]["frase"]


def test_cruce_de_series_del_plan_y_frase_con_seis(mundo):  # R4: the plan with reps counts; with 6, no «pocas»
    dias = [HOY - timedelta(days=k) for k in (1, 3, 5, 8, 10, 12)]
    for k, dia in enumerate(dias):
        mundo.sesion(f"larga{k}", dia, "running", 80 * 60, metros=15000)
        mundo.comer(dia - timedelta(days=1), "Pasta de prueba", 370, P, C, G)
    datos = nutri.nutricion(mundo.fuentes(), HOY, vista="mes")
    assert len(datos["cruce"]["filas"]) == 6
    assert "pocas" not in datos["cruce"]["frase"]
    assert nutri.frase_cruce([]) == nutri.SIN_SESIONES


def test_color_de_la_deriva_g85():  # R4 · G-85: the colour of the 124
    assert nutri.color_deriva(4.9) == "verde" and nutri.color_deriva(5.0) == "verde"
    assert nutri.color_deriva(7.0) == "naranja" and nutri.color_deriva(10.0) == "naranja"
    assert nutri.color_deriva(10.1) == "rojo" and nutri.color_deriva(None) == "gris"


# -- the route --------------------------------------------------------------------------------------------------------

def test_ruta_semana_mes_dia_y_errores(mundo):  # R1, R5 · integration
    _semana_de_prueba(mundo)
    with TestClient(mundo.app()) as cliente:
        assert cliente.get("/escritorio/nutricion").status_code == 200
        semana = cliente.get("/api/escritorio/nutricion").json()
        assert semana["desde"] == "2026-11-23" and semana["dia"]["fecha"] == HOY.isoformat()
        mes = cliente.get("/api/escritorio/nutricion", params={"vista": "mes", "desde": "2026-11-10"}).json()
        assert mes["desde"] == "2026-10-19" and mes["hasta"] == "2026-11-15"
        dia = cliente.get("/api/escritorio/nutricion", params={"dia": "2026-11-25"}).json()["dia"]
        assert dia["sin_comida"] is True and dia["comidas"] == [] and dia["aviso"] == nutri.SIN_COMIDA
        for malo in ({"vista": "año"}, {"desde": "ayer"}, {"dia": "2026-13-01"}, {"dia": "2026-11-30"}):
            r = cliente.get("/api/escritorio/nutricion", params=malo)
            assert r.status_code == 400, malo
            assert r.json()["error"]
        assert cliente.post("/api/escritorio/nutricion").status_code == 405  # read only


def test_nada_se_escribe(mundo):  # R5: reading the week changes nothing in the base
    _semana_de_prueba(mundo)
    import sqlite3

    def volcado() -> list[str]:
        conn = sqlite3.connect(mundo.db)
        try:
            return list(conn.iterdump())
        finally:
            conn.close()

    antes = volcado()
    nutri.nutricion(mundo.fuentes(), HOY, vista="3m", dia=JUEVES)
    assert volcado() == antes
