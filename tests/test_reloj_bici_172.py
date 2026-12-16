"""Unit 172 (REC-88 of `mandar-sesion-reloj`, G-99, G-100): a bike session with intervals goes to the watch as a guided
cycling workout of Garmin Connect, each interval by time with its target of power (W) or of heart rate (ppm, or the
range of its bike zone in force that day). A steady ride, a power in zones or in % of the FTP and a block it cannot
read are not sent, saying why; swimming and the gym neither. What is sent comes back the same in «Garmin manda».

R1-R10 of the unit. Garmin is always doubled (`test_plan_reloj.GarminDoble`): nothing here talks to Garmin nor touches
~/.tridata. Every session, zone and value is invented.
"""
from __future__ import annotations

from datetime import date, datetime

import pytest
from test_plan import plan_de_prueba
from test_plan_reloj import GarminDoble, _paso_leido, _repeticion_leida, entreno_leido

from tridata.garmin_client import GarminWorkoutError
from tridata.nutricion import DESDE_SIEMPRE, Ajustes, ObjetivosDia, RegistroComidas, RegistroPeso
from tridata.nutricion.asistente import Contexto, NoValida, Peticion, confirmar, proponer
from tridata.nutricion.recetas import Recetario
from tridata.plan import Planes, reloj, texto_sesion
from tridata.plan.acciones import OFRECER_RELOJ, tarjeta_garmin
from tridata.plan.desde_garmin import cambios, deporte_de_sesion, programado
from tridata.plan.reloj import NoTraducible, a_garmin, de_garmin, fit_local, lineas, mandar

HOY = date(2026, 10, 22)
AHORA = datetime(2026, 10, 22, 9, 0)
SABADO, DOMINGO = date(2026, 10, 31), date(2026, 11, 1)
# the bike zones of Ajustes in force (invented): Z3 141-152
ZONAS_BICI = ((50, 130), (131, 140), (141, 152), (153, 165), (166, 190))
PULSO = {"fc_max": 190, "fc_reposo": 50, "zonas_fc": [[50, 140], [141, 150], [151, 160], [161, 172], [173, 190]],
         "zonas_fc_bici": [list(z) for z in ZONAS_BICI]}

BICI = {"id": 21, "fecha": "2026-10-31", "titulo": "Bici 4×8'",
        "bloques": ["15' calentamiento", "4×8' a 220-240 W (3' rec)", "10' vuelta a la calma"]}
BICI_PULSO = {"id": 22, "fecha": "2026-11-01", "titulo": "Bici pulso", "bloques": ["3×10' en Z3 (5' rec)"]}
BICI_LARGA = {"id": 23, "fecha": "2026-10-30", "titulo": "Bici larga", "bloques": ["1h30 suave"]}
BICI_FTP = {"id": 24, "fecha": "2026-10-29", "titulo": "Bici FTP", "bloques": ["4×8' al 90% FTP"]}
LINEAS_BICI = ["Calentamiento: 15' sin objetivo", "4 × 8' a 220-240 W, con 3' de recuperación",
               "Vuelta a la calma: 10' sin objetivo"]


def zonas(dia: date) -> tuple | None:
    return ZONAS_BICI


def _sin_zonas(dia: date) -> tuple | None:
    return None


def _objetivo(paso: dict) -> tuple:
    return (paso["targetType"]["workoutTargetTypeKey"], paso["targetType"]["workoutTargetTypeId"],
            paso.get("targetValueOne"), paso.get("targetValueTwo"))


def _intervalo(entreno: dict) -> dict:
    grupo = next(p for p in entreno["workoutSegments"][0]["workoutSteps"] if p["type"] == "RepeatGroupDTO")
    return grupo["workoutSteps"][0]


# -- R1 · C-687: the card ---------------------------------------------------------------------------------------------

def test_la_tarjeta_de_bici_dice_cada_intervalo_con_sus_vatios():  # R1
    assert lineas(BICI) == LINEAS_BICI


@pytest.mark.parametrize(("bloque", "linea"), [
    ("3×10' pulso 150-160 (5' rec)", "3 × 10' a 150-160 ppm, con 5' de recuperación"),
    ("3×10' en Z3 (5' rec)", "3 × 10' en Z3 de pulso de bici (141-152 ppm), con 5' de recuperación"),
], ids=["ppm", "zona"])
def test_la_tarjeta_de_bici_con_pulso(bloque, linea):  # R1 · C-691
    assert lineas({**BICI_PULSO, "bloques": [bloque]}, zonas) == [linea]


# -- R2 · C-690: the cycling workout ------------------------------------------------------------------------------------

def test_la_bici_va_como_entreno_de_bici_con_su_potencia():  # R2 (portante) · C-690
    entreno = a_garmin(BICI)
    assert entreno["workoutName"] == "Bici 4×8'"
    assert entreno["sportType"]["sportTypeKey"] == "cycling" and entreno["sportType"]["sportTypeId"] == 2
    (segmento,) = entreno["workoutSegments"]
    assert segmento["sportType"]["sportTypeKey"] == "cycling" and segmento["sportType"]["sportTypeId"] == 2
    calentar, series, enfriar = segmento["workoutSteps"]
    assert calentar["stepType"]["stepTypeKey"] == "warmup"
    assert calentar["endCondition"]["conditionTypeId"] == 2 and calentar["endConditionValue"] == 900
    assert calentar["targetType"]["workoutTargetTypeId"] == 1  # no target
    assert series["type"] == "RepeatGroupDTO" and series["numberOfIterations"] == 4
    trabajo, recuperacion = series["workoutSteps"]
    assert trabajo["stepType"]["stepTypeKey"] == "interval"
    assert trabajo["endCondition"]["conditionTypeId"] == 2 and trabajo["endConditionValue"] == 480
    assert _objetivo(trabajo) == ("power.zone", 2, 220, 240)
    assert recuperacion["stepType"]["stepTypeKey"] == "recovery" and recuperacion["endConditionValue"] == 180
    assert recuperacion["targetType"]["workoutTargetTypeId"] == 1
    assert enfriar["stepType"]["stepTypeKey"] == "cooldown" and enfriar["endConditionValue"] == 600
    assert entreno["estimatedDurationInSecs"] == 900 + 4 * (480 + 180) + 600


def test_un_solo_valor_de_vatios_va_con_10_w_de_margen():  # R2
    assert _objetivo(_intervalo(a_garmin({**BICI, "bloques": ["4×8' a 220 W (3' rec)"]}))) == \
        ("power.zone", 2, 210, 230)


@pytest.mark.parametrize(("bloque", "bajo", "alto"), [
    ("3×10' pulso 150-160 (5' rec)", 150, 160),
    ("3×10' 150-160 ppm (5' rec)", 150, 160),
    ("3×10' fc 150-160 (5' rec)", 150, 160),
    ("3×10' a 150-160 ppm (5' rec)", 150, 160),
    ("3×10' pulso 150 (5' rec)", 145, 155),
    ("3×10' en Z3 (5' rec)", 141, 152),
    ("3×10' Z3 (5' rec)", 141, 152),
    ("3×10' pulso Z3 (5' rec)", 141, 152),
], ids=["pulso", "ppm", "fc", "a-ppm", "un-valor", "en-z3", "z3", "pulso-z3"])
def test_la_bici_con_pulso_va_con_objetivo_de_pulso(bloque, bajo, alto):  # R3 · C-691
    entreno = a_garmin({**BICI_PULSO, "bloques": [bloque]}, zonas)
    assert entreno["sportType"]["sportTypeKey"] == "cycling"
    assert _objetivo(_intervalo(entreno)) == ("heart.rate.zone", 4, bajo, alto)


@pytest.mark.parametrize("sin", [None, _sin_zonas], ids=["sin-zonas", "zonas-vacias"])
def test_sin_zonas_de_bici_una_zona_no_se_manda(sin):  # R3
    with pytest.raises(NoTraducible, match="zonas de pulso"):
        a_garmin(BICI_PULSO, sin)


def test_el_deporte_guardado_gana_al_titulo():  # the column `deporte`, else the title
    sesion = {**BICI, "titulo": "Series de potencia", "deporte": "bici"}
    assert a_garmin(sesion)["sportType"]["sportTypeKey"] == "cycling"
    assert reloj.deporte(sesion) == "bici" and reloj.deporte({"titulo": "Rodillo 1h"}) == "bici"
    assert reloj.deporte({"titulo": "Rodaje 40'"}) == "carrera"
    assert deporte_de_sesion("Rodillo de prueba") == "bici"  # still there, from `desde_garmin`


# -- R4, R5, R6, R10 · G-100: what is not sent -------------------------------------------------------------------------

@pytest.mark.parametrize(("titulo", "bloques", "dice"), [
    ("Bici larga", ["1h30 suave"], "rodaje a ritmo constante"),
    ("Bici larga", ["15' suave", "1h suave", "10' suave"], "rodaje a ritmo constante"),
    ("Bici Z2", ["1h30 en Z2"], "rodaje a ritmo constante"),
    ("Bici vatios", ["1h a 180 W"], "rodaje a ritmo constante"),
    ("Bici FTP", ["4×8' en Z3 de potencia"], "«4×8' en Z3 de potencia»"),
    ("Bici FTP", ["4×8' al 90% FTP"], "«4×8' al 90% FTP»"),
    ("Bici FTP", ["4×8' en zona 3 de potencia"], "FTP"),
    ("Bici FTP", ["4×8' al 90 % del FTP"], "vatios"),
    ("Bici rara", ["15' suave", "4×8' a 95 rpm", "10' suave"], "«4×8' a 95 rpm»"),
    ("Bici rara", ["15' suave", "20 km a 30 km/h", "10' suave"], "«20 km a 30 km/h»"),
    ("Bici rara", ["15' suave", "4×8' fuerte en subida", "10' suave"], "«4×8' fuerte en subida»"),
    ("Natación 2000", ["2000 m continuos"], "un rodaje a ritmo constante no se manda al reloj"),  # unit 173: swim intervals do go
    ("Gimnasio", ["40' fuerza"], "Las sesiones de gimnasio no van al reloj"),
    ("Rodaje", ["40' bici"], "«40' bici»"),  # a run with «bici» in a block is read as a run (R10)
], ids=["rodaje", "rodaje-3", "rodaje-z2", "rodaje-w", "z-potencia", "ftp", "zona-potencia", "ftp-del",
        "rpm", "km", "fuerte", "natacion", "gimnasio", "carrera-con-bici"])
def test_lo_que_no_se_manda_dice_por_que(titulo, bloques, dice):  # R4, R5, R6, R10 · C-697..C-699
    sesion = {"id": 30, "fecha": "2026-10-31", "titulo": titulo, "bloques": bloques}
    garmin = GarminDoble()
    with pytest.raises(NoTraducible) as exc:
        mandar(sesion, lambda: garmin, zonas=zonas)
    assert dice in str(exc.value), str(exc.value)
    with pytest.raises(NoTraducible):
        lineas(sesion, zonas)
    assert garmin.llamadas == []


def test_la_potencia_sin_vatios_dice_que_no_sabe_el_ftp():  # R5 · C-699
    with pytest.raises(NoTraducible) as exc:
        a_garmin(BICI_FTP)
    assert "vatios" in str(exc.value) and "FTP" in str(exc.value) and "«4×8' al 90% FTP»" in str(exc.value)


def test_una_carrera_suave_se_sigue_mandando():  # R4: only the bike's steady ride
    entreno = a_garmin({"id": 31, "fecha": "2026-10-31", "titulo": "Rodaje", "bloques": ["50' suave"]})
    assert entreno["sportType"]["sportTypeKey"] == "running"


# -- R7 · C-689: no file for a bike -------------------------------------------------------------------------------------

def test_el_fichero_es_solo_de_carrera():  # R7
    with pytest.raises(NoTraducible) as exc:
        fit_local(BICI)
    assert "no se puede bajar como fichero" in str(exc.value) and "carrera a pie" in str(exc.value)
    assert "4×8' a 220-240 W (3' rec)" in str(exc.value)


# -- R8 · S-158, C-702: there and back --------------------------------------------------------------------------------

@pytest.mark.parametrize("sesion", [
    BICI,
    {**BICI, "bloques": ["15' suave", "4×8' a 220 W (3' rec)", "10' suave"]},
    {**BICI_PULSO, "bloques": ["15' suave", "3×10' pulso 150-160 (5' rec)", "10' suave"]},
    {**BICI_PULSO, "bloques": ["3×10' pulso 150 (5' rec)"]},
    {**BICI_PULSO, "bloques": ["20' suave", "2×20' a 200-215 W (5' rec)", "3' rec", "30' a 180 W"]},
], ids=["vatios", "un-valor", "ppm", "ppm-un-valor", "varios"])
def test_ida_y_vuelta_de_una_bici_da_el_mismo_entreno(sesion):  # R8 · S-158
    ida = a_garmin(sesion)
    titulo, bloques = de_garmin(ida)
    assert titulo == sesion["titulo"]
    assert reloj._firma(a_garmin({"titulo": titulo, "bloques": bloques, "deporte": "bici"})) == reloj._firma(ida)


def test_las_series_de_bici_vuelven_como_las_escribe_el_entrenador():  # R8
    assert de_garmin(a_garmin(BICI)) == ("Bici 4×8'", ["15' suave", "4×8' a 220-240 W (3' rec)", "10' suave"])
    ida = a_garmin({**BICI_PULSO, "bloques": ["3×10' pulso 150-160 (5' rec)"]})
    assert de_garmin(ida) == ("Bici pulso", ["3×10' pulso 150-160 (5' rec)"])


def _vatios(paso: dict, bajo: int, alto: int) -> dict:
    return {**paso, "targetType": {"workoutTargetTypeId": 2, "workoutTargetTypeKey": "power.zone", "displayOrder": 2},
            "targetValueOne": float(bajo), "targetValueTwo": float(alto)}


def test_un_entreno_de_bici_cambiado_en_garmin_vuelve_dicho_como_el_entrenador():  # R8 · C-702
    leido = entreno_leido(
        "Bici cambiada", _paso_leido(1, "warmup", "time", 1200),
        _repeticion_leida(2, 5, _vatios(_paso_leido(3, "interval", "time", 360), 225, 245),
                          _paso_leido(4, "recovery", "time", 120)),
        _paso_leido(5, "cooldown", "time", 600), deporte="cycling")
    assert de_garmin(leido) == ("Bici cambiada", ["20' suave", "5×6' a 225-245 W (2' rec)", "10' suave"])


def test_un_objetivo_que_el_texto_no_sabe_decir_no_rompe_nada():  # R8: never breaks the pass
    raro = {**_paso_leido(1, "interval", "time", 3600),
            "targetType": {"workoutTargetTypeId": 3, "workoutTargetTypeKey": "cadence.zone", "displayOrder": 3},
            "targetValueOne": 85.0, "targetValueTwo": 95.0}
    leido = entreno_leido("Cadencia inventada", raro, deporte="cycling", descripcion="Cadencia alta", duracion=3600)
    assert de_garmin(leido) == ("Cadencia inventada", ["1h", "Cadencia alta"])
    assert reloj._firma(a_garmin(BICI))  # power targets have a signature


@pytest.mark.parametrize("bloques", [
    ["15' calentamiento", "4×8' a 220-240 W (3' rec)", "10' vuelta a la calma"],
    ["3×10' pulso 150-160 ppm (5' rec)"],
    ["3×10' en Z3 (5' rec)"],
], ids=["vatios", "ppm", "zona"])
def test_garmin_manda_no_reescribe_una_bici_mandada(bloques):  # R8 · S-158 (C-702)
    titulo = "Bici de prueba"
    sesion = {"id": 1, "fecha": "2026-10-31", "titulo": titulo, "bloques": bloques, "garmin_workout_id": 501,
              "garmin_schedule_id": 601, "garmin_actualizado": None, "deporte": "bici",
              "garmin_texto": texto_sesion(titulo, bloques)}
    detalle = {**a_garmin(sesion, zonas), "updatedDate": "2026-10-29T18:00:00.0"}
    item = {"programado": 601, "entreno": 501, "fecha": "2026-10-31", "deporte": "cycling", "titulo": titulo}
    c = cambios([sesion], [programado(item, detalle, "2026-10-30")], zonas=zonas)
    assert c.actualizar == {1: {"garmin_actualizado": "2026-10-29T18:00:00.0", "garmin_revisado": "2026-10-30"}}
    assert c.anadir == []


def test_garmin_manda_con_una_zona_y_sin_zonas_no_revienta():  # R8: never breaks the pass
    sesion = {"id": 1, "fecha": "2026-11-01", "titulo": "Bici pulso", "bloques": ["3×10' en Z3 (5' rec)"],
              "garmin_workout_id": 501, "garmin_schedule_id": 601, "garmin_actualizado": None, "deporte": "bici"}
    detalle = {**a_garmin(sesion, zonas), "updatedDate": "2026-10-29T18:00:00.0"}
    item = {"programado": 601, "entreno": 501, "fecha": "2026-11-01", "deporte": "cycling", "titulo": "Bici pulso"}
    c = cambios([sesion], [programado(item, detalle, "2026-10-30")])
    assert set(c.actualizar) == {1}  # Garmin wins, said as Garmin has it; nothing raised


# -- integration: the card, confirming, Garmin failing and the file, through the app ----------------------------------

def _ids(planes: Planes, plan_id: int) -> dict[str, int]:
    """{title: id} of the sessions of a plan."""
    return {planes.sesion(int(s["id"]))["titulo"]: int(s["id"]) for s in planes.sesiones_reloj(plan_id)}


class Mundo:
    def __init__(self, tmp_path) -> None:
        self.db = tmp_path / "data.sqlite3"
        self.ajustes = Ajustes(self.db)
        self.ajustes.cambiar({"basal_kcal": 1800, "kcal_por_paso": 0.04, "pasos_por_defecto": 9000},
                             desde=DESDE_SIEMPRE)
        self.ajustes.cambiar(PULSO, desde=DESDE_SIEMPRE)
        self.planes = Planes(self.db)
        sesiones = [{"apartado": 1, "fecha": s["fecha"], "titulo": s["titulo"], "bloques": s["bloques"],
                     "clave": False} for s in (BICI, BICI_PULSO, BICI_LARGA, BICI_FTP)]
        self.plan_id = self.planes.crear(plan_de_prueba(sesiones=[*plan_de_prueba()["sesiones"], *sesiones]), AHORA)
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


def test_la_tarjeta_y_confirmar_una_bici(mundo, garmin):  # R1, R2, R9 · C-687, C-690
    ident = mundo.ident("Bici 4×8'")
    t = tarjeta_garmin(mundo.planes, ident, HOY)
    assert t["tipo"] == "propuesta", t
    assert t["texto"] == "Voy a mandar a tu Garmin: Bici 4×8' (sáb 31/10)"
    assert t["lineas"] == LINEAS_BICI
    assert garmin.llamadas == []  # the card is not the sending (R-161)
    confirmar(t, mundo.ctx)
    (entreno,) = garmin.del_dia(SABADO)
    assert entreno["sportType"]["sportTypeKey"] == "cycling"
    assert _objetivo(_intervalo(entreno)) == ("power.zone", 2, 220, 240)
    guardada = mundo.planes.sesion(ident)
    assert guardada["garmin_workout_id"] in garmin.entrenos
    assert guardada["deporte"] == "bici"  # it keeps its sport (not «carrera» for being sent)
    # sent again: it replaces the one sent, one only that day (R9 · R-160)
    confirmar(tarjeta_garmin(mundo.planes, ident, HOY), mundo.ctx)
    assert len(garmin.del_dia(SABADO)) == 1 and len(garmin.entrenos) == 1


def test_la_tarjeta_de_la_zona_usa_las_zonas_de_ajustes(mundo, garmin):  # R3 · C-691
    t = tarjeta_garmin(mundo.planes, mundo.ident("Bici pulso"), HOY)
    assert t["lineas"] == ["3 × 10' en Z3 de pulso de bici (141-152 ppm), con 5' de recuperación"]
    confirmar(t, mundo.ctx)
    (entreno,) = garmin.del_dia(DOMINGO)
    assert _objetivo(_intervalo(entreno)) == ("heart.rate.zone", 4, 141, 152)


def test_sin_pulso_en_ajustes_la_zona_no_se_manda(tmp_path, garmin):  # R3
    m = Mundo(tmp_path)
    import sqlite3

    with sqlite3.connect(m.db) as conn:
        conn.execute("DELETE FROM ajuste WHERE clave IN ('fc_max', 'fc_reposo', 'zonas_fc', 'zonas_fc_bici')")
    t = tarjeta_garmin(m.planes, m.ident("Bici pulso"), HOY)
    assert t["tipo"] == "no" and "zonas de pulso" in t["texto"], t
    assert garmin.llamadas == []


@pytest.mark.parametrize(("titulo", "dice"), [
    ("Bici larga", "rodaje a ritmo constante no se manda al reloj"),
    ("Bici FTP", "FTP"),
], ids=["rodaje", "ftp"])
def test_lo_que_no_se_manda_no_saca_tarjeta(mundo, garmin, titulo, dice):  # R4, R5
    t = tarjeta_garmin(mundo.planes, mundo.ident(titulo), HOY)
    assert t["tipo"] == "no" and dice in t["texto"], t
    assert garmin.llamadas == []


def test_si_garmin_falla_con_una_bici_no_ofrece_el_fichero(mundo, garmin):  # R7 · C-689
    garmin.falla_en, garmin.error = "subir_entreno", GarminWorkoutError("no answer")
    ident = mundo.ident("Bici 4×8'")
    with pytest.raises(NoValida) as exc:
        confirmar(tarjeta_garmin(mundo.planes, ident, HOY), mundo.ctx)
    texto = str(exc.value)
    assert "No ha llegado a tu Garmin" in texto and "Bajar fichero" not in texto
    assert "no se puede bajar como fichero" in texto and "4×8' a 220-240 W (3' rec)" in texto
    assert mundo.planes.sesion(ident)["garmin_workout_id"] is None


def test_al_anadir_una_bici_que_sabe_guiar_ofrece_el_reloj(mundo, garmin):  # R9 (114)
    for texto, ofrece in (("Bici 4×8' | 15' suave | 4×8' a 220-240 W (3' rec) | 10' suave", True),
                          ("Bici 1h30 | 1h30 bici Z2", False)):
        from tridata.conversaciones.cambios import CambioInterpretado

        (t,) = proponer([CambioInterpretado(accion="plan_anadir_sesion", dia=date(2026, 10, 28), texto=texto)],
                        mundo.ctx, Peticion(texto="texto de prueba", fecha=HOY))
        assert t["tipo"] == "propuesta", t
        hecho = confirmar(t, mundo.ctx)["hecho"]
        assert (OFRECER_RELOJ in hecho) is ofrece, hecho
    assert garmin.llamadas == []


def test_marcar_garmin_guarda_el_deporte_de_lo_mandado(mundo):  # R2 · unit 113 unchanged for runs
    ident = mundo.ident("Bici 4×8'")
    mundo.planes.marcar_garmin(ident, 1, 2, AHORA, "texto", deporte="bici")
    assert mundo.planes.sesion(ident)["deporte"] == "bici"
    mundo.planes.marcar_garmin(ident, 1, 2, AHORA, "texto")
    assert mundo.planes.sesion(ident)["deporte"] == "carrera"


# -- the same through the web (Fitness › Plan) -------------------------------------------------------------------------

@pytest.fixture
def web(tmp_path, garmin):
    from test_conversaciones_web import Web

    w = Web(tmp_path)
    w.ajustes.cambiar(PULSO, desde=DESDE_SIEMPRE)
    planes = Planes(w.db)
    sesiones = [{"apartado": 1, "fecha": s["fecha"], "titulo": s["titulo"], "bloques": s["bloques"], "clave": False}
                for s in (BICI, BICI_PULSO)]
    plan_id = planes.crear(plan_de_prueba(sesiones=[*plan_de_prueba()["sesiones"], *sesiones]), AHORA)
    w.ids = _ids(planes, plan_id)
    return w


def test_desde_la_web_una_bici_fallida_dice_que_no_hay_fichero(web, garmin):  # R7 · C-689
    ident = web.ids["Bici 4×8'"]
    r = web.cliente.post(f"/api/plan/sesion/{ident}/garmin")
    assert r.status_code == 200, r.text
    tarjeta = r.json()["tarjeta"]
    assert tarjeta["lineas"] == LINEAS_BICI
    garmin.falla_en = "subir_entreno"
    r = web.cliente.post(f"/api/plan/sesion/{ident}/garmin/confirmar", json={"tarjeta": tarjeta})
    assert r.status_code == 422
    assert r.json()["fichero"] is False and "Bajar fichero" not in r.json()["error"]
    r = web.cliente.get(f"/api/plan/sesion/{ident}.fit")
    assert r.status_code == 422 and "no se puede bajar como fichero" in r.json()["error"]
    assert "4×8' a 220-240 W (3' rec)" in r.json()["error"]


def test_desde_la_web_la_zona_usa_las_zonas_de_ajustes(web, garmin):  # R3
    r = web.cliente.post(f"/api/plan/sesion/{web.ids['Bici pulso']}/garmin")
    assert r.status_code == 200, r.text
    assert r.json()["tarjeta"]["lineas"] == ["3 × 10' en Z3 de pulso de bici (141-152 ppm), con 5' de recuperación"]
