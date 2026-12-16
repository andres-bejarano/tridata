"""Unit 164 (REC-79 of `ver-dia-movil`, REC-80 of `ver-fitness`, G-88): the commutes by bike stop counting as training
everywhere the 157 did not reach — the computer (Sesiones, Tendencias, Nutrición), the team's tools
(`get_weekly_summary`, `get_training_load`, `get_daily_metrics`), `tridata export-pmc`, the hours of training of the
macros (R-275) and the sentence of where the expenditure comes from. The total of the day never moves.

Plans: R-462, R-466, R-467, R-469, R-275, R-463, R-483 · C-583, C-587, C-588, C-590. R1..R10 of the unit. Criterio
portante: R3 (the weekly summary of the team keeps the commutes out of the bike and out of the total, in a row apart).

The test week (every value invented): a ride of 1 h 30 on Monday, two commutes of 25 min (Tuesday and Thursday, 160
kcal each) and a run of 45 min on Thursday (520 kcal). Nothing calls Garmin, Calendar or any outside service.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from tridata import escritorio, escritorio_nutricion as nutri, escritorio_tendencias, fitness
from tridata.models import Activity, DailyStats
from tridata.movimiento import ClasesBici, decisiones
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, Alimento, Cierres, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.nutricion import macros
from tridata.nutricion.suplementacion import Suplementacion
from tridata.plan import Planes
from tridata.storage import DataStore

HOY = date(2026, 11, 29)  # a Sunday: the week from Monday 23 to Sunday 29
LUNES = date(2026, 11, 23)
MARTES, MIERCOLES, JUEVES = (LUNES + timedelta(days=i) for i in (1, 2, 3))
AHORA = datetime(2026, 11, 29, 18, 0)
AJUSTES = {"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_por_defecto": 10000, "objetivo_pct": -10}
P, C, G = 20.0, 50.0, 10.0  # 4 × 20 + 4 × 50 + 9 × 10 = 370 kcal


def _act(ident: str, dia: date, tipo: str, segundos: float, kcal: float | None = None, metros: float | None = None,
         hr: float | None = None, nombre: str | None = None) -> Activity:
    return Activity(activity_id=ident, activity_date=dia, activity_type=tipo, name=nombre or f"{tipo} inventado",
                    duration_seconds=segundos, distance_meters=metros, calories=kcal, avg_hr=hr,
                    start_time_local=f"{dia.isoformat()} 09:00:00")


def semana_de_prueba(store: DataStore, lunes: date) -> None:
    martes, jueves = lunes + timedelta(days=1), lunes + timedelta(days=3)
    store.save_activities([
        _act("bici", lunes, "road_biking", 5400, 900, 40000, 140, "Bici larga"),
        _act("ida1", martes, "cycling", 25 * 60, 160, 6000, 110, "Ida al gimnasio"),
        _act("ida2", jueves, "cycling", 25 * 60, 160, 6000, 110, "Ida al gimnasio"),
        _act("carrera", jueves, "running", 45 * 60, 520, 9000, 150, "Carrera"),
    ])


class Mundo:
    """A temporary SQLite with the repositories of the app over it."""

    def __init__(self, carpeta, nombre: str = "data.sqlite3") -> None:
        self.db = carpeta / nombre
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

    def comer_la_semana(self) -> None:
        for i in range(7):
            dia = LUNES + timedelta(days=i)
            self.registro.guardar([Alimento(nombre="Arroz de prueba", dia=dia, cantidad=100, unidad="g", kcal=370,
                                            proteina_g=P, hidratos_g=C, grasa_g=G)],
                                  hoy=HOY, texto="arroz", sin_cambios=True, seccion="comida")
        for i in range(6):
            self.cierres.cerrar_comida(LUNES + timedelta(days=i))

    def plan(self, sesiones: list[dict]) -> None:
        self.planes.crear({"nombre": "Plan inventado", "apartados": [{"titulo": "Semanas", "parte": "previsto"}],
                           "carreras": [{"apartado": 0, "nombre": "Carrera inventada", "fecha": "2027-03-01",
                                         "objetivo": "terminar", "estado": "pendiente", "principal": True}],
                           "semanas": [], "nutricion": [], "incidencias": [], "notas": [], "sesiones": sesiones},
                          AHORA)


@pytest.fixture(autouse=True)
def _limpio(monkeypatch):
    monkeypatch.setenv("TRIDATA_HR_MAX", "190")
    monkeypatch.setenv("TRIDATA_HR_REST", "60")
    escritorio.olvidar()
    nutri.olvidar()


@pytest.fixture
def mundo(tmp_path) -> Mundo:
    return Mundo(tmp_path)


def _andres(m: Mundo, ident: str, clase: str) -> None:
    ClasesBici(m.db).guardar(ident, clase, AHORA)


# -- R1 · R10: the computer, Sesiones and Tendencias ------------------------------------------------------------------

def test_sesiones_del_ordenador_sin_desplazamientos(mundo):  # R1 · R-467, C-588
    semana_de_prueba(mundo.store, LUNES)
    mundo.store.save_activities([_act("rodillo", MIERCOLES, "indoor_cycling", 1800, 300, None, 130)])
    for deporte in ("bici", "todo"):
        ids = [s["actividad_id"] for s in escritorio.sesiones(mundo.store, None, HOY, 14, deporte)["sesiones"]]
        assert "bici" in ids and "rodillo" in ids
        assert "ida1" not in ids and "ida2" not in ids
    todo = [s["actividad_id"] for s in escritorio.sesiones(mundo.store, None, HOY, 14, "todo")["sesiones"]]
    assert "carrera" in todo


def test_tendencias_de_bici_sin_desplazamientos(mundo, monkeypatch):  # R1 · R-469, C-588
    semana_de_prueba(mundo.store, LUNES)
    mundo.store.save_activities([_act("rodillo", MIERCOLES, "indoor_cycling", 1800, 300, None, 130)])
    vistas: list[str] = []
    original = escritorio_tendencias._sesion

    def espia(store, historial, a, ppm):
        vistas.append(a["activity_id"])
        return original(store, historial, a, ppm)

    derivas: list[str] = []
    deriva = escritorio._deriva

    def espia_deriva(store, historial, a):
        derivas.append(a["activity_id"])
        return deriva(store, historial, a)

    monkeypatch.setattr(escritorio_tendencias, "_sesion", espia)
    monkeypatch.setattr(escritorio, "_deriva", espia_deriva)
    escritorio_tendencias.tendencias(mundo.store, None, HOY, 3, "bici")
    assert set(vistas) == {"bici", "rodillo"}  # efficiency, HR fixed pace and best sustained read these only
    assert set(derivas) == {"bici", "rodillo"}


def test_lo_que_dice_andres_gana_en_el_ordenador(mundo):  # R10 · G-88
    mundo.store.save_activities([_act("b40", MARTES, "cycling", 40 * 60, 300, 15000, 130),
                                 _act("b65", JUEVES, "road_biking", 65 * 60, 500, 25000, 130)])
    _andres(mundo, "b40", "entreno")
    _andres(mundo, "b65", "desplazamiento")
    ids = [s["actividad_id"] for s in escritorio.sesiones(mundo.store, None, HOY, 14, "bici")["sesiones"]]
    assert ids == ["b40"]


# -- R2: the computer, Nutrición ------------------------------------------------------------------------------------

def test_nutricion_del_ordenador_sin_desplazamientos(mundo):  # R2 · R-467, R-456, R-457
    semana_de_prueba(mundo.store, LUNES)
    mundo.comer_la_semana()
    datos = nutri.nutricion(mundo.fuentes(), HOY)
    e = datos["cifras"]["entreno"]
    assert e["segundos"] == 5400 + 45 * 60 and e["texto"] == "2 h 15"
    columnas = {c["dia"]: c for c in datos["grafica"]["columnas"]}
    assert columnas[MARTES.isoformat()]["entreno"] == nutri.DESCANSO
    jueves = columnas[JUEVES.isoformat()]["entreno"]
    assert "+" not in jueves and "Bici" not in jueves and jueves != nutri.DESCANSO, jueves  # only the run
    # the expenditure of each day is the one of the day (the commute still adds its kcal to the total)
    resumen = nutri.resumidor(mundo.fuentes(), HOY)
    for dia in (MARTES, JUEVES):
        assert columnas[dia.isoformat()]["gasto_kcal"] == (resumen(dia) or {}).get("gasto", {}).get("kcal")
    dia_martes = nutri.nutricion(mundo.fuentes(), HOY, dia=MARTES)["dia"]
    assert dia_martes["etiqueta"] == nutri.DESCANSO


def test_nutricion_del_ordenador_el_gasto_lleva_la_bici(mundo):  # R2: the total does not move
    semana_de_prueba(mundo.store, LUNES)
    mundo.comer_la_semana()
    con = {c["dia"]: c for c in nutri.nutricion(mundo.fuentes(), HOY)["grafica"]["columnas"]}
    martes = con[MARTES.isoformat()]["gasto_kcal"]
    miercoles = con[MIERCOLES.isoformat()]["gasto_kcal"]
    assert martes is not None and miercoles is not None and martes > miercoles  # the 160 kcal of the commute stay


# -- R3 · R10: the weekly summary of the team (criterio portante) ---------------------------------------------------

def _lunes_pasado() -> date:
    hoy = date.today()
    return hoy - timedelta(days=hoy.weekday()) - timedelta(weeks=1)


def _filas(texto: str, lunes: date) -> list[str]:
    return [linea for linea in texto.splitlines() if linea.startswith(f"| {lunes} |")]


def test_resumen_semanal_aparta_los_desplazamientos(mundo):  # R3 · R-467, C-588 (portante)
    from tridata.mcp_server import get_weekly_summary

    lunes = _lunes_pasado()
    semana_de_prueba(mundo.store, lunes)
    texto = get_weekly_summary(mundo.store, weeks=2)
    filas = _filas(texto, lunes)
    ciclismo = [f for f in filas if "| cycling |" in f]
    assert len(ciclismo) == 1 and ciclismo[0].startswith(f"| {lunes} | cycling | 1 | 1.5 | 40.0 |"), filas
    aparte = [f for f in filas if "desplazamientos (no es entreno)" in f]
    assert aparte == [f"| {lunes} | desplazamientos (no es entreno) | 2 | 0.8 | 12.0 | — |"], filas
    total = [f for f in filas if "**total**" in f]
    assert len(total) == 1 and "**2.2**" in total[0], total  # 1 h 30 + 45 min, without the commutes (3.1)
    assert filas.index(aparte[0]) == len(filas) - 2  # after the sports, before the total


def test_semana_sin_desplazamientos_sale_como_siempre(mundo):  # R3
    from tridata.mcp_server import get_weekly_summary

    lunes = _lunes_pasado()
    mundo.store.save_activities([_act("rodillo", lunes, "indoor_cycling", 1800, 300, 12000, 130)])
    texto = get_weekly_summary(mundo.store, weeks=2)
    assert "desplazamientos" not in texto
    filas = _filas(texto, lunes)
    assert len(filas) == 2 and filas[0].startswith(f"| {lunes} | cycling | 1 | 0.5 | 12.0 |")
    assert filas[1].startswith(f"| {lunes} | **total** | | **0.5** |")


def test_resumen_semanal_lo_que_dice_andres_gana(mundo):  # R10
    from tridata.mcp_server import get_weekly_summary

    lunes = _lunes_pasado()
    mundo.store.save_activities([_act("b40", lunes, "cycling", 40 * 60, 300, 15000, 130),
                                 _act("b65", lunes + timedelta(days=1), "road_biking", 65 * 60, 500, 25000, 130)])
    _andres(mundo, "b40", "entreno")
    _andres(mundo, "b65", "desplazamiento")
    filas = _filas(get_weekly_summary(mundo.store, weeks=2), lunes)
    assert any(f.startswith(f"| {lunes} | cycling | 1 | 0.7 | 15.0 |") for f in filas), filas
    assert any(f.startswith(f"| {lunes} | desplazamientos (no es entreno) | 1 | 1.1 | 25.0 |") for f in filas), filas


# -- R4 · R10: the load of the team and `export-pmc` ---------------------------------------------------------------

def _con_y_sin(tmp_path) -> tuple[Mundo, Mundo, date]:
    hoy = date.today()  # the MCP extends up to the real today
    con, sin = Mundo(tmp_path, "con.sqlite3"), Mundo(tmp_path, "sin.sqlite3")
    for m in (con, sin):
        m.store.save_activities([_act("r1", hoy - timedelta(days=2), "running", 3600, 700, 11000, 150),
                                 _act("r2", hoy, "running", 1800, 350, 6000, 145)])
    con.store.save_activities([_act("ida", hoy - timedelta(days=1), "cycling", 25 * 60, 160, 6000, 120)])
    return con, sin, hoy


def test_la_carga_del_equipo_no_sube_con_un_desplazamiento(tmp_path):  # R4 · R-469, C-590
    from tridata.mcp_server import get_training_load

    con, sin, hoy = _con_y_sin(tmp_path)
    texto = get_training_load(con.store, days=5)
    assert texto == get_training_load(sin.store, days=5)
    (fila,) = [linea for linea in texto.splitlines() if linea.startswith(f"| {hoy - timedelta(days=1)} |")]
    assert fila.split("|")[2].strip() == "0"
    # the same figures as Fitness › Tu forma with the same data
    carga = fitness.carga(con.store, None, hoy, dias=14)
    for p in carga["serie"][-5:]:
        (f,) = [linea for linea in texto.splitlines() if linea.startswith(f"| {p['fecha']} |")]
        celdas = [c.strip() for c in f.strip("|").split("|")]
        assert celdas[2:] == [f"{p['ctl']:.1f}", f"{p['atl']:.1f}", f"{p['tsb']:+.1f}"], (f, p)


def test_export_pmc_no_sube_con_un_desplazamiento(tmp_path, monkeypatch):  # R4 · C-590
    from tridata import cli

    con, sin, hoy = _con_y_sin(tmp_path)
    textos = []
    for m in (con, sin):
        monkeypatch.setattr(cli, "DEFAULT_DB_PATH", m.db)
        monkeypatch.setattr(cli, "DataStore", lambda *a, _db=m.db, **k: DataStore(_db))
        salida = tmp_path / f"pmc-{m.db.stem}.md"
        assert cli.main(["export-pmc", "--out", str(salida)]) == 0
        textos.append(salida.read_text())
    assert textos[0] == textos[1]
    (fila,) = [linea for linea in textos[0].splitlines() if linea.startswith(f"| {hoy - timedelta(days=1)} ")]
    assert fila.strip("|").split("|")[1].strip() in ("0", "0.0"), fila


def test_carga_lo_que_dice_andres_gana(tmp_path):  # R10
    from tridata.mcp_server import get_training_load

    hoy = date.today()
    m = Mundo(tmp_path)
    m.store.save_activities([_act("b40", hoy - timedelta(days=1), "cycling", 40 * 60, 300, 15000, 140),
                             _act("b65", hoy, "road_biking", 65 * 60, 500, 25000, 140)])
    antes = get_training_load(m.store, days=3)
    _andres(m, "b40", "entreno")
    _andres(m, "b65", "desplazamiento")
    texto = get_training_load(m.store, days=3)
    assert texto != antes
    filas = {linea.split("|")[1].strip(): linea.split("|")[2].strip() for linea in texto.splitlines()
             if linea.startswith("| 20")}
    assert filas[str(hoy - timedelta(days=1))] != "0" and filas[str(hoy)] == "0"


# -- R5: the metrics of the day for the team -----------------------------------------------------------------------

def _jueves_metricas(m: Mundo) -> None:
    semana_de_prueba(m.store, LUNES)
    m.store.save_daily_stats(DailyStats(stat_date=JUEVES, steps=7900, total_calories=2900))
    m.store.save_daily_stats(DailyStats(stat_date=MIERCOLES, steps=6000, total_calories=2300))


def _linea_del(texto: str, dia: date) -> str:
    (linea,) = [x for x in texto.splitlines() if x.startswith(f"- **{dia}**")]
    return linea


def test_metricas_del_dia_reparten_el_desplazamiento(mundo):  # R5 · R-466, R-462, C-587
    from tridata.mcp_server import get_daily_metrics

    _jueves_metricas(mundo)
    texto = get_daily_metrics(mundo.store, MIERCOLES.isoformat(), JUEVES.isoformat())
    linea = _linea_del(texto, JUEVES)
    assert "calorías: 2900 (520 entreno + 160 desplazamiento + 2220 basal/NEAT)" in linea, linea
    assert ("movimiento del día: 7.900 pasos + bici 25 min (desplazamiento, por la regla de los 50 min)"
            in texto), texto


def test_metricas_del_dia_sin_bici_salen_como_siempre(mundo):  # R5
    from tridata.exporters import MetricsMarkdownExporter
    from tridata.mcp_server import get_daily_metrics

    _jueves_metricas(mundo)
    texto = get_daily_metrics(mundo.store, MIERCOLES.isoformat(), JUEVES.isoformat())
    datos = mundo.store.export_all()
    viejo = MetricsMarkdownExporter().render({"daily_stats": [s for s in datos["daily_stats"]
                                                              if s["stat_date"] == MIERCOLES.isoformat()],
                                              "activities": []})
    assert _linea_del(texto, MIERCOLES) == _linea_del(viejo, MIERCOLES)
    assert "movimiento del día" not in _linea_del(texto, MIERCOLES)


def test_metricas_sin_clases_salen_como_siempre():  # R5: `tridata export` and any other caller
    from tridata.exporters import MetricsMarkdownExporter

    datos = {"daily_stats": [{"stat_date": "2026-11-26", "steps": 7900, "total_calories": 2900}],
             "activities": [{"activity_id": "ida2", "activity_date": "2026-11-26", "activity_type": "cycling",
                             "duration_seconds": 1500, "calories": 160},
                            {"activity_id": "carrera", "activity_date": "2026-11-26", "activity_type": "running",
                             "duration_seconds": 2700, "calories": 520}]}
    texto = MetricsMarkdownExporter().render(datos)
    assert "calorías: 2900 (680 ejercicio + 2220 basal/NEAT)" in texto
    assert "movimiento del día" not in texto


def test_metricas_bici_corregida_y_aviso_incompleto(mundo):  # R5: his word; «⚠ incompleto» with every kcal
    from tridata.mcp_server import get_daily_metrics

    mundo.store.save_activities([_act("b65", JUEVES, "road_biking", 65 * 60, 500, 25000, 130)])
    mundo.store.save_daily_stats(DailyStats(stat_date=JUEVES, steps=8000, total_calories=2600))
    _andres(mundo, "b65", "desplazamiento")
    texto = get_daily_metrics(mundo.store, JUEVES.isoformat(), JUEVES.isoformat())
    assert "bici 65 min (desplazamiento, lo decidió Andrés)" in texto, texto
    assert "(0 entreno + 500 desplazamiento + 2100 basal/NEAT)" in texto, texto

    mundo.store.save_daily_stats(DailyStats(stat_date=JUEVES, steps=8000, total_calories=400))
    texto = get_daily_metrics(mundo.store, JUEVES.isoformat(), JUEVES.isoformat())
    assert "calorías: 400 (⚠ incompleto: el ejercicio solo suma 500)" in texto, texto


# -- R6 · R10: the hours of training of the macros -----------------------------------------------------------------

def _sesion(fecha: date, bloques: list[str], titulo: str = "Rodaje inventado") -> dict:
    return {"apartado": 0, "fecha": fecha.isoformat(), "titulo": titulo, "bloques": bloques, "clave": False}


def test_horas_de_los_macros_sin_desplazamientos(mundo):  # R6 · R-275, G-88
    semana_de_prueba(mundo.store, LUNES)
    mundo.store.save_activities([_act("ida3", MIERCOLES, "cycling", 25 * 60, 160, 6000, 110)])
    mundo.plan([_sesion(MIERCOLES, ["2h suave"])])
    horas = macros.horas_por_dia(mundo.store, mundo.planes, LUNES, JUEVES)
    assert horas[MARTES] == 0
    assert horas[LUNES] == 1.5
    assert horas[MIERCOLES] == 2  # the plan's, the larger
    assert horas[JUEVES] == 0.75  # only the run
    assert macros.franja_hidratos(horas[MARTES]) == macros.franja_hidratos(0)
    assert macros.horas_de_entreno(mundo.store, mundo.planes, MARTES) == 0


def test_horas_de_los_macros_lo_que_dice_andres_gana(mundo):  # R10
    mundo.store.save_activities([_act("b40", MARTES, "cycling", 40 * 60, 300, 15000, 130),
                                 _act("b65", JUEVES, "road_biking", 65 * 60, 500, 25000, 130),
                                 _act("rodillo", MIERCOLES, "indoor_cycling", 1800, 300, None, 130)])
    _andres(mundo, "b40", "entreno")
    _andres(mundo, "b65", "desplazamiento")
    horas = macros.horas_por_dia(mundo.store, mundo.planes, MARTES, JUEVES)
    assert horas[MARTES] == pytest.approx(40 / 60)
    assert horas[JUEVES] == 0
    assert horas[MIERCOLES] == 0.5


# -- R7: the sentence of where the expenditure comes from ----------------------------------------------------------

def _gasto(con_clase: bool) -> dict:
    hechos = [{"actividad_id": "ida2", "nombre": "Ida al gimnasio", "minutos": 25.0, "kcal": 160.0, "sin_kcal": False},
              {"actividad_id": "carrera", "nombre": "Carrera", "minutos": 45.0, "kcal": 520.0, "sin_kcal": False}]
    if con_clase:
        hechos[0].update(clase="desplazamiento", origen="regla")
        hechos[1].update(clase=None, origen=None)
    return {"kcal": 1600 + 316 + 680, "pasos": 7900,
            "desglose": {"basal_kcal": 1600, "kcal_por_paso": 0.04, "pasos_hechos": None, "pasos_supuestos": None,
                         "entreno_hecho": hechos, "entreno_hecho_kcal": 680.0, "previsto": None, "previsto_kcal": 0,
                         "previstos": []}}


def test_frase_del_gasto_con_el_desplazamiento(monkeypatch):  # R7 · R-462, C-583
    from tridata.nutricion.margen import _explicacion_completa

    texto = _explicacion_completa(_gasto(True), None, None, "(de Garmin)")
    assert "movimiento del día: bici 25 min 160 kcal (desplazamiento, Garmin)" in texto, texto
    assert "Carrera 520 kcal (hecho, Garmin)" in texto
    assert "Ida al gimnasio 160 kcal (hecho, Garmin)" not in texto


def test_frase_del_gasto_con_un_desglose_antiguo():  # R7: without `clase`, as today
    from tridata.nutricion.margen import _explicacion_completa

    texto = _explicacion_completa(_gasto(False), None, None, "(de Garmin)")
    assert "Ida al gimnasio 160 kcal (hecho, Garmin)" in texto and "Carrera 520 kcal (hecho, Garmin)" in texto
    assert "movimiento del día" not in texto


# -- R8: the clock of `bici_clase` ---------------------------------------------------------------------------------

def test_bici_clase_guarda_con_el_reloj_del_contexto(mundo):  # R8 · R-463
    from tridata.conversaciones.desde_pc import hacer_desde_pc, montar_equipo, preparar_desde_pc

    hoy = date(2026, 12, 14)
    ayer = hoy - timedelta(days=1)
    mundo.store.save_activities([_act("ayer-bici", ayer, "cycling", 25 * 60, 160)])
    equipo = montar_equipo(mundo.db, store=mundo.store, medicos_dir=mundo.db.parent / "medicos", hoy=lambda: hoy,
                           ahora=lambda: datetime(2026, 12, 14, 19, 0))
    entrada = {"accion": "bici_clase", "dia": ayer.isoformat(), "texto": "entreno"}
    texto = preparar_desde_pc(equipo, entrada, "la bici de ayer fue entrenamiento")
    huella = texto.rsplit("Huella:", 1)[1].strip()
    hecho = hacer_desde_pc(equipo, "entrenador", entrada, huella, "la bici de ayer fue entrenamiento")
    assert hecho.startswith("Hecho"), hecho
    assert decisiones(mundo.db)["ayer-bici"]["decidido_en"].startswith("2026-12-14")


# -- R9: «No hecha» only from `DESDE_HECHOS` (guard of the 159) ----------------------------------------------------

def test_no_hecha_solo_desde_desde_hechos():  # R9 · R-483
    from tridata.calendario import DESDE_HECHOS
    from tridata.calendario.sincronizar import NO_HECHA, _no_hechas

    antes, despues = date(2026, 7, 30), date(2026, 8, 2)
    assert antes < DESDE_HECHOS <= despues
    deseadas = {"s-antes": {"summary": "🏃 Rodaje en grupo", "start": {"date": antes.isoformat()}},
                "s-despues": {"summary": "🏃 Rodaje en grupo", "start": {"date": despues.isoformat()}},
                "s-marcada": {"summary": "🏃 Rodaje en grupo", "start": {"date": antes.isoformat()}}}
    _no_hechas(deseadas, {"s-marcada"}, date(2026, 12, 16), True)
    assert deseadas["s-antes"]["summary"] == "🏃 Rodaje en grupo"
    assert deseadas["s-despues"]["summary"] == f"🏃 {NO_HECHA} · Rodaje en grupo"
    assert deseadas["s-marcada"]["summary"] == f"🏃 {NO_HECHA} · Rodaje en grupo"
