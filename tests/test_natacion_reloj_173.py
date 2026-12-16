"""Unit 173 (`mandar-sesion-reloj`, G-99, G-100): a swimming session of series in metres goes to the watch as a guided
swimming workout of Garmin Connect — one step per block, the stroke of each series, the rest between repetitions (by
time if the coach says it, else until the lap button) and the pool length of Ajustes in force on the day of the
session. A steady swim, a pace per 100 m, a rest by distance and a block it cannot read are not sent, saying why. What
is sent comes back the same in «Garmin manda», and the file stays only for a run.

R1-R13 of the unit. The swimming ids are the community's hypothesis (S-160) and are checked by their **id**, never by
their key (lesson of 068). Garmin is always doubled (`test_plan_reloj.GarminDoble`): nothing here talks to Garmin nor
touches ~/.tridata. Every session and value is invented.
"""
from __future__ import annotations

import re
from datetime import date, datetime

import pytest
from test_plan import plan_de_prueba
from test_plan_reloj import GarminDoble, _paso_leido, entreno_leido

from tridata.garmin_client import GarminWorkoutError
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.nutricion.asistente import Contexto, NoValida, confirmar
from tridata.nutricion.recetas import Recetario
from tridata.plan import Planes, acciones, reloj, texto_sesion
from tridata.plan.acciones import tarjeta_garmin
from tridata.plan.desde_garmin import cambios, deporte_de_sesion, programado
from tridata.plan.reloj import NoTraducible, a_garmin, de_garmin, duracion, fit_local, lineas, mandar

HOY = date(2026, 12, 16)
AHORA = datetime(2026, 12, 16, 9, 0)
JUEVES = date(2026, 12, 17)
BLOQUES = ["300 m calentamiento", "8×100 m crol (20\" rec)", "300 m vuelta a la calma"]
NADO = {"id": 41, "fecha": "2026-12-17", "titulo": "Natación 300-8×100-300", "bloques": BLOQUES}
NADO_BOTON = {"id": 42, "fecha": "2026-12-18", "titulo": "Natación 4×200",
              "bloques": ["200 m calentamiento", "4×200 m crol", "200 m vuelta a la calma"]}
NADO_LARGO = {"id": 43, "fecha": "2026-12-19", "titulo": "Natación continua", "bloques": ["2000 m continuos"]}
NADO_RARO = {"id": 44, "fecha": "2026-12-20", "titulo": "Natación con material",
             "bloques": ["200 m suave", "4×50 m con aletas y palas a tope", "200 m suave"]}
LINEAS_NADO = ["Calentamiento · 300 m", "8× 100 m crol · descanso 20\"", "Vuelta a la calma · 300 m"]


def _pasos(entreno: dict) -> list[dict]:
    return entreno["workoutSegments"][0]["workoutSteps"]


def _nado(*bloques: str, **mas) -> dict:
    return {"id": 50, "fecha": "2026-12-17", "titulo": "Natación de prueba", "bloques": list(bloques), **mas}


def _serie(entreno: dict) -> dict:
    return next(p for p in _pasos(entreno) if p["type"] == "RepeatGroupDTO")


# -- R1 · C-692: the swimming workout (portante) -----------------------------------------------------------------------

def test_la_natacion_va_como_entreno_de_natacion_con_su_piscina():  # R1 (portante) · R-531, C-692
    entreno = a_garmin(NADO)
    assert entreno["workoutName"] == "Natación 300-8×100-300"
    for donde in (entreno, entreno["workoutSegments"][0]):  # the sport and the pool: workout and segment
        assert donde["sportType"]["sportTypeId"] == 4 and donde["sportType"]["sportTypeKey"] == "swimming"
        assert donde["poolLength"] == 25
        assert donde["poolLengthUnit"]["unitId"] == 1 and donde["poolLengthUnit"]["unitKey"] == "meter"
    calentar, grupo, calma = _pasos(entreno)
    assert calentar["stepType"]["stepTypeId"] == 1  # warm-up
    assert (calentar["endCondition"]["conditionTypeId"], calentar["endConditionValue"]) == (3, 300)
    assert grupo["type"] == "RepeatGroupDTO" and grupo["endCondition"]["conditionTypeId"] == 7
    assert grupo["numberOfIterations"] == 8
    serie, descanso = grupo["workoutSteps"]
    assert serie["stepType"]["stepTypeId"] == 3
    assert (serie["endCondition"]["conditionTypeId"], serie["endConditionValue"]) == (3, 100)
    assert serie["strokeType"]["strokeTypeId"] == 6  # crol
    assert descanso["stepType"]["stepTypeId"] == 5 and descanso["stepType"]["stepTypeKey"] == "rest"
    assert (descanso["endCondition"]["conditionTypeId"], descanso["endConditionValue"]) == (2, 20)
    assert calma["stepType"]["stepTypeId"] == 2
    assert (calma["endCondition"]["conditionTypeId"], calma["endConditionValue"]) == (3, 300)
    todos = [calentar, serie, descanso, calma]
    assert all(p["targetType"]["workoutTargetTypeKey"] == "no.target" for p in todos)  # no pace (S-159)
    assert all(p["targetType"]["workoutTargetTypeId"] == 1 for p in todos)


def test_la_piscina_de_50_va_en_el_entreno_y_en_el_segmento():  # R5 · C-696
    entreno = a_garmin(NADO, piscina_m=50)
    assert entreno["poolLength"] == 50 and entreno["workoutSegments"][0]["poolLength"] == 50


def test_la_carrera_y_la_bici_no_llevan_piscina_ni_estilo():  # R1: only swimming
    carrera = a_garmin({"titulo": "Series", "bloques": ["20' suave", "4×1 km a 4:00 (2' rec)", "10' suave"]},
                       piscina_m=50)
    assert "poolLength" not in carrera and carrera["sportType"]["sportTypeId"] == 1
    assert all("strokeType" not in p for p in _pasos(carrera))


# -- R2 · C-693: the stroke ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("palabra", "ident"), [
    ("crol", 6), ("libre", 6), ("espalda", 2), ("braza", 3), ("mariposa", 5), ("", 0),
], ids=["crol", "libre", "espalda", "braza", "mariposa", "sin-estilo"])
def test_cada_serie_lleva_su_estilo(palabra, ident):  # R2 · C-693
    entreno = a_garmin(_nado("200 m suave", f"4×50 m {palabra} (15\" rec)".replace("  ", " "), "200 m suave"))
    assert _serie(entreno)["workoutSteps"][0]["strokeType"]["strokeTypeId"] == ident
    assert _pasos(entreno)[0]["strokeType"]["strokeTypeId"] == 0  # «200 m suave»: free choice


def test_en_carrera_crol_sigue_siendo_una_palabra_rara():  # R2: the swimming words are only for swimming
    with pytest.raises(NoTraducible) as exc:
        a_garmin({"titulo": "Series", "deporte": "carrera", "bloques": ["20' suave", "4×100 m crol (20\" rec)"]})
    assert "«4×100 m crol (20\" rec)»" in str(exc.value)


def test_una_sesion_en_metros_con_estilo_es_de_natacion_aunque_su_titulo_no_lo_diga():  # «sesión de natación»
    entreno = a_garmin({"titulo": "Series del jueves", "bloques": BLOQUES})
    assert entreno["sportType"]["sportTypeId"] == 4


# -- R3 · C-694: the rest -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("bloque", "segundos"), [
    ("6×100 m crol (15\" rec)", 15),
    ("8×100 m crol descanso 20\"", 20),
    ("8×100 m crol con 30\" de descanso", 30),
    ("4×200 m crol (1' rec)", 60),
], ids=["parentesis", "descanso", "con-de-descanso", "minuto"])
def test_el_descanso_dicho_es_por_tiempo(bloque, segundos):  # R3 · C-694
    descanso = _serie(a_garmin(_nado("200 m suave", bloque, "200 m suave")))["workoutSteps"][1]
    assert descanso["stepType"]["stepTypeId"] == 5
    assert (descanso["endCondition"]["conditionTypeId"], descanso["endConditionValue"]) == (2, segundos)


def test_sin_descanso_dicho_espera_al_boton():  # R3 · C-694
    descanso = _serie(a_garmin(NADO_BOTON))["workoutSteps"][1]
    assert descanso["stepType"]["stepTypeId"] == 5
    assert descanso["endCondition"]["conditionTypeId"] == 1
    assert descanso["endCondition"]["conditionTypeKey"] == "lap.button"
    assert descanso.get("endConditionValue") is None


def test_un_descanso_por_distancia_no_existe():  # R3
    with pytest.raises(NoTraducible) as exc:
        a_garmin(_nado("200 m suave", "8×100 m crol (50 m rec)", "200 m suave"))
    assert "«8×100 m crol (50 m rec)»" in str(exc.value)
    assert "por tiempo o hasta el botón" in str(exc.value)


# -- R6, R7, R13 · C-697, C-698, C-700: what is not sent ----------------------------------------------------------------

@pytest.mark.parametrize(("titulo", "bloques", "dice"), [
    ("Natación continua", ["2000 m continuos"], "un rodaje a ritmo constante no se manda al reloj"),
    ("Natación suave 40'", ["40' suave"], "un rodaje a ritmo constante no se manda al reloj"),
    ("Natación con material", ["200 m suave", "4×50 m con aletas y palas a tope", "200 m suave"],
     "No sé leer el bloque «4×50 m con aletas y palas a tope»"),
    ("Natación sin metros", ["200 m suave", "4× crol", "200 m suave"], "«4× crol»"),
    ("Natación con ritmo", ["200 m suave", "8×100 m crol a 1:40 (20\" rec)", "200 m suave"], "ritmo"),
    ("Natación compuesta", ["300 m calentamiento", "4×(100 m crol + 50 m piernas)"],
     "«4×(100 m crol + 50 m piernas)»"),
    ("Natación alterna", ["200 m suave", "5×100 m (alternando estilos)", "200 m suave"],
     "«5×100 m (alternando estilos)»"),
    ("Natación dos estilos", ["200 m suave", "4×100 m crol espalda", "200 m suave"], "«4×100 m crol espalda»"),
    ("Natación por tiempo", ["200 m suave", "4×2' crol (20\" rec)", "200 m suave"], "«4×2' crol (20\" rec)»"),
], ids=["continuos", "por-tiempo-suave", "material", "sin-metros", "ritmo", "compuesta", "alterna", "dos-estilos",
        "series-por-tiempo"])
def test_lo_que_no_se_manda_dice_por_que(titulo, bloques, dice):  # R6, R7, R13 · C-697, C-698, C-700
    sesion = {"id": 60, "fecha": "2026-12-17", "titulo": titulo, "bloques": bloques}
    garmin = GarminDoble()
    with pytest.raises(NoTraducible) as exc:
        mandar(sesion, lambda: garmin)
    assert dice in str(exc.value), str(exc.value)
    with pytest.raises(NoTraducible):
        lineas(sesion)
    assert garmin.llamadas == []  # nothing half sent


def test_un_rodaje_de_carrera_se_sigue_mandando():  # R6: the steady rule is only for the bike and swimming
    entreno = a_garmin({"titulo": "Rodaje", "bloques": ["50' suave"]})
    assert entreno["sportType"]["sportTypeKey"] == "running"


def test_un_kilometro_y_medio_son_1500_m():  # R13
    entreno = a_garmin(_nado("300 m calentamiento", "4×100 m crol (20\" rec)", "1,5 km", "300 m vuelta a la calma"))
    tercero = _pasos(entreno)[2]
    assert (tercero["endCondition"]["conditionTypeId"], tercero["endConditionValue"]) == (3, 1500)
    assert lineas(_nado("300 m calentamiento", "4×100 m crol (20\" rec)", "1,5 km", "300 m"))[2] == "Bloque · 1500 m"


# -- R8 · C-686: the card and the duration ------------------------------------------------------------------------------

def test_la_tarjeta_dice_cada_bloque_en_metros_con_estilo_y_descanso():  # R8 · C-686
    assert lineas(NADO) == LINEAS_NADO
    assert lineas(NADO_BOTON)[1] == "4× 200 m crol · descanso hasta pulsar el botón"
    for linea in lineas(NADO) + lineas(NADO_BOTON):
        assert "/km" not in linea and "sin ritmo" not in linea


def test_la_duracion_de_la_natacion_se_estima():  # R8: 2:00/100 m plus the rests said
    assert duracion(BLOQUES) == 300 * 1.2 + 8 * (100 * 1.2 + 20) + 300 * 1.2
    assert a_garmin(NADO)["estimatedDurationInSecs"] == duracion(BLOQUES)
    assert duracion(["10 km suave"]) is None  # a run by distance without pace: as before (C-270)


# -- R10 · C-703: there and back -------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("sesion", "vuelven"), [
    (NADO, BLOQUES),
    (NADO_BOTON, NADO_BOTON["bloques"]),
    (_nado("200 m suave", "4×50 m espalda (15\" rec)", "6×100 m (30\" rec)", "200 m suave"),
     ["200 m calentamiento", "4×50 m espalda (15\" rec)", "6×100 m (30\" rec)", "200 m vuelta a la calma"]),
    (_nado("200 m calentamiento", "4×100 m libre descanso 20\"", "1,5 km braza", "200 m vuelta a la calma"),
     ["200 m calentamiento", "4×100 m crol (20\" rec)", "1500 m braza", "200 m vuelta a la calma"]),
], ids=["r1", "boton", "espalda-y-sin-estilo", "libre-y-km"])
def test_ida_y_vuelta_de_una_natacion_da_el_mismo_entreno(sesion, vuelven):  # R10 · C-703
    ida = a_garmin(sesion)
    titulo, bloques = de_garmin(ida)
    assert (titulo, bloques) == (sesion["titulo"], vuelven)
    otra_vez = a_garmin({"titulo": titulo, "bloques": bloques, "deporte": "natacion"})
    assert reloj._firma(otra_vez) == reloj._firma(ida)


def test_la_firma_mira_el_estilo_y_el_descanso():  # R10: a change of stroke or rest is a change
    firma = reloj._firma(a_garmin(NADO))
    assert reloj._firma(a_garmin({**NADO, "bloques": [BLOQUES[0], "8×100 m espalda (20\" rec)", BLOQUES[2]]})) != firma
    assert reloj._firma(a_garmin({**NADO, "bloques": [BLOQUES[0], "8×100 m crol", BLOQUES[2]]})) != firma
    assert reloj._firma(a_garmin({**NADO, "bloques": [BLOQUES[0], "8×100 m crol (30\" rec)", BLOQUES[2]]})) != firma


def test_la_firma_de_una_carrera_no_cambia_por_el_estilo_vacio_que_devuelve_garmin():  # R10: runs as before
    leido = entreno_leido("Rodaje inventado", _paso_leido(1, "interval", "time", 2400))  # strokeType 0, as Garmin
    assert reloj._firma(leido) == reloj._firma(a_garmin({"titulo": "Rodaje inventado", "bloques": ["40'"]}))


@pytest.mark.parametrize("bloques", [BLOQUES, NADO_BOTON["bloques"]], ids=["r1", "boton"])
def test_garmin_manda_no_reescribe_una_natacion_mandada(bloques):  # R10 · C-703
    titulo = "Natación de prueba"
    sesion = {"id": 1, "fecha": "2026-12-17", "titulo": titulo, "bloques": bloques, "garmin_workout_id": 501,
              "garmin_schedule_id": 601, "garmin_actualizado": None, "deporte": "natacion",
              "garmin_texto": texto_sesion(titulo, bloques)}
    detalle = {**a_garmin(sesion), "updatedDate": "2026-12-16T18:00:00.0"}
    item = {"programado": 601, "entreno": 501, "fecha": "2026-12-17", "deporte": "lap_swimming", "titulo": titulo}
    c = cambios([sesion], [programado(item, detalle, "2026-12-16")])
    assert c.actualizar == {1: {"garmin_actualizado": "2026-12-16T18:00:00.0", "garmin_revisado": "2026-12-16"}}
    assert c.anadir == []


def test_una_natacion_hecha_a_mano_en_garmin_es_duracion_y_descripcion():  # R10
    leido = entreno_leido("Natación técnica inventada", _paso_leido(1, "interval", "lap.button", 0),
                          deporte="swimming", descripcion="Técnica de patada inventada", duracion=2400)
    titulo, bloques = de_garmin(leido)
    assert (titulo, bloques) == ("Natación técnica inventada", ["40'", "Técnica de patada inventada"])
    assert deporte_de_sesion(titulo) == "natacion"


# -- R11 · C-688: the file is only for a run -------------------------------------------------------------------------------

def test_el_fichero_de_una_natacion_dice_que_solo_es_de_carrera():  # R11 · C-688
    with pytest.raises(NoTraducible) as exc:
        fit_local(NADO)
    texto = str(exc.value)
    assert "el fichero solo se puede bajar de sesiones de carrera a pie" in texto.lower()
    assert "natación" in texto and "8×100 m crol (20\" rec)" in texto


# -- R12: what the coach reads -----------------------------------------------------------------------------------------------

def test_la_accion_dice_como_se_escribe_la_natacion():  # R12 · G-99
    (accion,) = [a for a in acciones.ACCIONES if a.id == "mandar_a_garmin"]
    texto = accion.linea_para_claude
    assert "carrera a pie" in texto and "bici" in texto and "natación" in texto
    for palabra in ("metros", "crol", "espalda", "«rec»", "botón", "ritmo por cada cien metros", "piscina"):
        assert palabra in texto, palabra
    assert "la natación ni el gimnasio" not in texto
    assert not re.search(r"\d", texto)  # G-38: never a figure in what the coach reads


# -- integration: Ajustes, the card, confirming, Garmin failing ------------------------------------------------------------

def _ids(planes: Planes, plan_id: int) -> dict[str, int]:
    return {planes.sesion(int(s["id"]))["titulo"]: int(s["id"]) for s in planes.sesiones_reloj(plan_id)}


class Mundo:
    def __init__(self, tmp_path) -> None:
        self.db = tmp_path / "data.sqlite3"
        self.ajustes = Ajustes(self.db)
        self.ajustes.cambiar({"basal_kcal": 1800, "kcal_por_paso": 0.04, "pasos_por_defecto": 9000},
                             desde=DESDE_SIEMPRE)
        self.planes = Planes(self.db)
        semanas = [{"apartado": 1, "n": 1, "desde": "2026-12-14", "hasta": "2026-12-20", "previsto_s": 18000,
                    "clave": "agua", "hecho_plan_s": None, "hecho_plan_km": None}]
        sesiones = [{"apartado": 1, "fecha": s["fecha"], "titulo": s["titulo"], "bloques": s["bloques"],
                     "clave": False} for s in (NADO, NADO_BOTON, NADO_LARGO, NADO_RARO)]
        self.plan_id = self.planes.crear(plan_de_prueba(semanas=semanas, sesiones=sesiones), AHORA)
        self.ctx = Contexto(registro=RegistroComidas(self.db), objetivos=ObjetivosDia(self.db), ajustes=self.ajustes,
                            pesos=RegistroPeso(self.db), recetario=Recetario(self.db), hoy=lambda: HOY,
                            planes=self.planes)

    def ident(self, titulo: str) -> int:
        return _ids(self.planes, self.plan_id)[titulo]


@pytest.fixture
def mundo(tmp_path) -> Mundo:
    return Mundo(tmp_path)


@pytest.fixture
def garmin(monkeypatch):
    doble = GarminDoble()
    monkeypatch.setattr(reloj, "cliente_garmin", lambda entorno=None: doble)
    return doble


def test_la_tarjeta_y_confirmar_una_natacion_con_la_piscina_de_ajustes(mundo, garmin):  # R1, R4, R8, R9
    ident = mundo.ident(NADO["titulo"])
    t = tarjeta_garmin(mundo.planes, ident, HOY)
    assert t["tipo"] == "propuesta", t
    assert t["texto"] == "Voy a mandar a tu Garmin: Natación 300-8×100-300 (jue 17/12)"
    assert t["lineas"] == LINEAS_NADO
    assert garmin.llamadas == []  # proposing does not talk to Garmin (R-161)
    confirmar(t, mundo.ctx)
    (entreno,) = garmin.del_dia(JUEVES)
    assert entreno["sportType"]["sportTypeId"] == 4 and entreno["poolLength"] == 25  # nothing saved: 25 m
    guardada = mundo.planes.sesion(ident)
    assert guardada["garmin_workout_id"] in garmin.entrenos and guardada["deporte"] == "natacion"
    # the coach changes it to 6×100 and it is sent again: it replaces the old one, one only that day (R9 · R-160)
    mundo.planes.cambiar_sesion(ident, NADO["titulo"], [BLOQUES[0], "6×100 m crol (20\" rec)", BLOQUES[2]], HOY)
    confirmar(tarjeta_garmin(mundo.planes, ident, HOY), mundo.ctx)
    (nuevo,) = garmin.del_dia(JUEVES)
    assert len(garmin.entrenos) == 1 and _serie(nuevo)["numberOfIterations"] == 6
    assert ("borrar_entreno", guardada["garmin_workout_id"]) in garmin.llamadas


def test_la_piscina_es_la_vigente_el_dia_de_la_sesion(mundo, garmin):  # R5 · C-696
    mundo.ajustes.cambiar({"piscina_m": 50}, desde=HOY)
    mundo.ajustes.cambiar({"piscina_m": 25}, desde=date(2026, 12, 20))  # later than the session: it does not count
    confirmar(tarjeta_garmin(mundo.planes, mundo.ident(NADO["titulo"]), HOY), mundo.ctx)
    (entreno,) = garmin.del_dia(JUEVES)
    assert entreno["poolLength"] == 50 and entreno["workoutSegments"][0]["poolLength"] == 50


@pytest.mark.parametrize(("titulo", "dice"), [
    (NADO_LARGO["titulo"], "un rodaje a ritmo constante no se manda al reloj"),
    (NADO_RARO["titulo"], "«4×50 m con aletas y palas a tope»"),
], ids=["rodaje", "raro"])
def test_lo_que_no_se_manda_no_saca_tarjeta(mundo, garmin, titulo, dice):  # R6, R7 · C-697, C-700
    t = tarjeta_garmin(mundo.planes, mundo.ident(titulo), HOY)
    assert t["tipo"] == "no" and dice in t["texto"], t
    assert garmin.llamadas == []


def test_si_garmin_falla_con_una_natacion_no_ofrece_el_fichero(mundo, garmin):  # R11 · C-688
    garmin.falla_en, garmin.error = "subir_entreno", GarminWorkoutError("no answer")
    ident = mundo.ident(NADO["titulo"])
    with pytest.raises(NoValida) as exc:
        confirmar(tarjeta_garmin(mundo.planes, ident, HOY), mundo.ctx)
    texto = str(exc.value)
    assert "No ha llegado a tu Garmin" in texto and "Bajar fichero" not in texto
    assert "no se puede bajar como fichero" in texto and "8×100 m crol (20\" rec)" in texto
    assert mundo.planes.sesion(ident)["garmin_workout_id"] is None


def test_sin_ajustes_en_el_contexto_la_piscina_es_de_25(mundo, garmin):  # R4: never breaks for a missing Ajustes
    sesion = mundo.planes.sesion(mundo.ident(NADO["titulo"]))
    mandar(sesion, lambda: garmin)
    (entreno,) = garmin.del_dia(JUEVES)
    assert entreno["poolLength"] == 25


# -- the same through the web -------------------------------------------------------------------------------------------------

@pytest.fixture
def web(tmp_path, garmin):
    from test_conversaciones_web import Web

    w = Web(tmp_path)
    planes = Planes(w.db)
    semanas = [{"apartado": 1, "n": 1, "desde": "2026-10-19", "hasta": "2026-11-08", "previsto_s": 18000,
                "clave": "agua", "hecho_plan_s": None, "hecho_plan_km": None}]
    sesiones = [{"apartado": 1, "fecha": "2026-10-29", "titulo": NADO["titulo"], "bloques": BLOQUES, "clave": False},
                {"apartado": 1, "fecha": "2026-10-30", "titulo": "Series 4×1000",
                 "bloques": ["20' a 5:30", "4×1000 a 4:00 (2' rec)", "20' a 5:30"], "clave": False}]
    plan_id = planes.crear(plan_de_prueba(semanas=semanas, sesiones=sesiones), AHORA)
    w.ids = _ids(planes, plan_id)
    return w


def test_desde_la_web_una_natacion_fallida_no_tiene_fichero(web, garmin):  # R11 · C-688
    ident = web.ids[NADO["titulo"]]
    r = web.cliente.post(f"/api/plan/sesion/{ident}/garmin")
    assert r.status_code == 200, r.text
    tarjeta = r.json()["tarjeta"]
    assert tarjeta["lineas"] == LINEAS_NADO
    garmin.falla_en = "subir_entreno"
    r = web.cliente.post(f"/api/plan/sesion/{ident}/garmin/confirmar", json={"tarjeta": tarjeta})
    assert r.status_code == 422
    assert r.json()["fichero"] is False and "Bajar fichero" not in r.json()["error"]
    assert "8×100 m crol (20\" rec)" in r.json()["error"]
    r = web.cliente.get(f"/api/plan/sesion/{ident}.fit")
    assert r.status_code == 422
    assert "el fichero solo se puede bajar de sesiones de carrera a pie" in r.json()["error"].lower()
    assert "natación" in r.json()["error"] and "8×100 m crol (20\" rec)" in r.json()["error"]


def test_desde_la_web_el_fichero_de_carrera_sigue_bajando(web):  # R11: the plan B of a run is kept
    r = web.cliente.get(f"/api/plan/sesion/{web.ids['Series 4×1000']}.fit")
    assert r.status_code == 200 and r.content[8:12] == b".FIT"
