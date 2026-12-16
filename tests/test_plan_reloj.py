"""Unit 042 · R1, R2, R3, R4, R6 (R-157..R-160, C-199..C-202): a session of the plan as a guided running workout of
Garmin (`plan/reloj.py`), without AI: its blocks of text («20' a 5:45», «4×12' a 4:00 (2' rec)», «10 km a 4:20»)
become the warm-up, the work, the repeats with their recovery and the cool-down; the end by time or by distance; the
target of pace as a range of speed (±5" per km over the pace of the block, in m/s); «suave» or «por esfuerzo»,
without a target. A block it cannot read is never sent half done: it says which one.

The same blocks go to a local FIT file (the plan B when Garmin fails, R-159), checked here with a small reader of
the FIT protocol written for the test. Sending replaces the one sent before (R-160), with Garmin doubled: no call to
Garmin ever leaves a test. Every session is invented.
"""
from __future__ import annotations

import struct
from datetime import date

import pytest

from tridata.garmin_client import GarminRateLimitError, GarminWorkoutError
from tridata.plan import reloj
from tridata.plan.reloj import GarminNoLlega, NoTraducible, a_garmin, fit_local, lineas, mandar

SERIES = {"id": 7, "fecha": "2026-10-28", "titulo": "Series 4×12'",
          "bloques": ["20' a 5:45", "4×12' a 4:00 (2' rec)", "10' suave"]}


def _rapido(ritmo_s_km: int) -> float:
    return 1000 / ritmo_s_km


class GarminDoble:
    """What `plan/reloj.py` uses of `GarminClient`, in memory: what is in the library and what is scheduled."""

    def __init__(self, *, falla_en: str | None = None, error: Exception | None = None) -> None:
        self.llamadas: list[tuple] = []
        self.entrenos: dict[int, dict] = {}
        self.programados: dict[int, tuple[int, date]] = {}
        self._siguiente = 100
        self.falla_en, self.error = falla_en, error

    def _quizas_falla(self, que: str) -> None:
        if self.falla_en == que:
            raise self.error or GarminWorkoutError("Garmin Connect did not answer")

    def subir_entreno(self, entreno: dict) -> int:
        self.llamadas.append(("subir_entreno", entreno["workoutName"]))
        self._quizas_falla("subir_entreno")
        self._siguiente += 1
        self.entrenos[self._siguiente] = entreno
        return self._siguiente

    def programar(self, workout_id: int, dia: date) -> int:
        self.llamadas.append(("programar", workout_id, dia))
        self._quizas_falla("programar")
        self._siguiente += 1
        self.programados[self._siguiente] = (workout_id, dia)
        return self._siguiente

    def quitar_programado(self, schedule_id: int) -> None:
        self.llamadas.append(("quitar_programado", schedule_id))
        self._quizas_falla("quitar_programado")
        self.programados.pop(schedule_id, None)

    def borrar_entreno(self, workout_id: int) -> None:
        self.llamadas.append(("borrar_entreno", workout_id))
        self._quizas_falla("borrar_entreno")
        self.entrenos.pop(workout_id, None)

    def del_dia(self, dia: date) -> list[dict]:
        """The workouts scheduled that day, as the calendar of Garmin Connect shows them."""
        return [self.entrenos[w] for w, d in self.programados.values() if d == dia and w in self.entrenos]


# -- R1, R6 · C-199: the blocks as a guided workout ---------------------------------------------------------------

def test_las_series_son_calentamiento_repeticion_y_vuelta_a_la_calma():  # R1 · C-199
    entreno = a_garmin(SERIES)
    assert entreno["workoutName"] == "Series 4×12'"
    assert entreno["sportType"]["sportTypeKey"] == "running" and entreno["sportType"]["sportTypeId"] == 1
    (segmento,) = entreno["workoutSegments"]
    assert segmento["sportType"]["sportTypeKey"] == "running"
    calentar, series, enfriar = segmento["workoutSteps"]

    assert calentar["type"] == "ExecutableStepDTO" and calentar["stepType"]["stepTypeKey"] == "warmup"
    assert calentar["endCondition"]["conditionTypeKey"] == "time" and calentar["endConditionValue"] == 1200
    assert calentar["targetType"]["workoutTargetTypeKey"] == "pace.zone"
    # 5:45 ± 5": from 5:50 (slower, less m/s) to 5:40 (faster)
    assert calentar["targetValueOne"] == pytest.approx(_rapido(350))
    assert calentar["targetValueTwo"] == pytest.approx(_rapido(340))

    assert series["type"] == "RepeatGroupDTO" and series["numberOfIterations"] == 4
    assert series["stepType"]["stepTypeKey"] == "repeat"
    trabajo, recuperacion = series["workoutSteps"]
    assert trabajo["stepType"]["stepTypeKey"] == "interval" and trabajo["endConditionValue"] == 720
    assert trabajo["targetValueOne"] == pytest.approx(_rapido(245))  # 4:05
    assert trabajo["targetValueTwo"] == pytest.approx(_rapido(235))  # 3:55
    assert recuperacion["stepType"]["stepTypeKey"] == "recovery"
    assert recuperacion["endCondition"]["conditionTypeKey"] == "time" and recuperacion["endConditionValue"] == 120
    assert recuperacion["targetType"]["workoutTargetTypeKey"] == "no.target"

    assert enfriar["stepType"]["stepTypeKey"] == "cooldown" and enfriar["endConditionValue"] == 600
    assert enfriar["targetType"]["workoutTargetTypeKey"] == "no.target"  # «suave»: no target

    orden = [calentar["stepOrder"], series["stepOrder"], trabajo["stepOrder"], recuperacion["stepOrder"],
             enfriar["stepOrder"]]
    assert orden == [1, 2, 3, 4, 5]  # the steps of Garmin are numbered one after the other, the repeated inside
    assert entreno["estimatedDurationInSecs"] == 1200 + 4 * (720 + 120) + 600


def test_por_distancia_y_por_tiempo_en_horas():  # R1 · C-199
    sesion = {"id": 8, "fecha": "2026-10-31", "titulo": "Tirada de prueba",
              "bloques": ["1h30 a 5:30", "10 km a 4:20", "3×1000 a 4:05 (90\" rec)", "2,5 km por esfuerzo"]}
    rodaje, ritmo, series, esfuerzo = a_garmin(sesion)["workoutSegments"][0]["workoutSteps"]
    assert rodaje["stepType"]["stepTypeKey"] == "warmup" and rodaje["endConditionValue"] == 5400
    assert ritmo["stepType"]["stepTypeKey"] == "interval"
    assert ritmo["endCondition"]["conditionTypeKey"] == "distance" and ritmo["endConditionValue"] == 10000
    assert ritmo["targetValueOne"] == pytest.approx(_rapido(265))  # 4:25
    assert ritmo["targetValueTwo"] == pytest.approx(_rapido(255))  # 4:15
    assert series["numberOfIterations"] == 3
    trabajo, recuperacion = series["workoutSteps"]
    assert trabajo["endCondition"]["conditionTypeKey"] == "distance" and trabajo["endConditionValue"] == 1000
    assert recuperacion["endConditionValue"] == 90
    assert esfuerzo["stepType"]["stepTypeKey"] == "cooldown"
    assert esfuerzo["endCondition"]["conditionTypeKey"] == "distance" and esfuerzo["endConditionValue"] == 2500
    assert esfuerzo["targetType"]["workoutTargetTypeKey"] == "no.target"  # «por esfuerzo»: no target


# Garmin Connect keeps the id of an end condition and drops the key: 1 is the lap button, 2 time, 3 distance, 7 the
# iterations of a repeat. A step sent with the id of the lap button waits on the watch until it is pressed.
_ID_DE_GARMIN = {"lap.button": 1, "time": 2, "distance": 3, "iterations": 7}


def _todos_los_pasos(pasos: list[dict]) -> list[dict]:
    salida = []
    for paso in pasos:
        salida.append(paso)
        salida += _todos_los_pasos(paso.get("workoutSteps") or [])
    return salida


def test_cada_paso_acaba_solo_por_su_tiempo_o_su_distancia():  # bug 068 · R1, R2
    sesion = {"id": 9, "fecha": "2026-11-05", "titulo": "Series de prueba",
              "bloques": ["20' a 5:30", "4×1000 a 3:50 (2' rec)", "5 km a 4:30", "400 m suave", "20' a 5:30"]}
    pasos = _todos_los_pasos(a_garmin(sesion)["workoutSegments"][0]["workoutSteps"])
    fines = [p["endCondition"] for p in pasos]
    assert [f["conditionTypeKey"] for f in fines] == ["time", "iterations", "distance", "time", "distance",
                                                      "distance", "time"]
    for fin in fines:  # R1, R2: the id is the one of its key, so Garmin keeps it
        assert fin["conditionTypeId"] == _ID_DE_GARMIN[fin["conditionTypeKey"]]
        assert fin["displayOrder"] == fin["conditionTypeId"]
    assert _ID_DE_GARMIN["lap.button"] not in [f["conditionTypeId"] for f in fines]  # R2: no step waits for a lap


def test_una_sola_linea_es_un_bloque_de_trabajo():  # R1
    (bloque,) = a_garmin({"id": 9, "fecha": "2026-10-29", "titulo": "Rodaje", "bloques": ["40' a 5:40"]}
                         )["workoutSegments"][0]["workoutSteps"]
    assert bloque["stepType"]["stepTypeKey"] == "interval" and bloque["endConditionValue"] == 2400


@pytest.mark.parametrize("raro", ["texto raro", "geles min 45", "20' a 5:30 con cambios de ritmo", "4×12' a 4:00 (rec)"])
def test_un_bloque_que_no_sabe_leer_no_se_manda_a_medias(raro):  # R6
    sesion = {**SERIES, "bloques": ["20' a 5:45", raro, "10' suave"]}
    with pytest.raises(NoTraducible) as exc:
        a_garmin(sesion)
    assert f"«{raro}»" in str(exc.value)  # it says which block
    with pytest.raises(NoTraducible):
        fit_local(sesion)
    with pytest.raises(NoTraducible):
        lineas(sesion)


def test_sin_bloques_o_que_no_es_carrera_no_se_manda():  # R6; unit 172: the bike goes; unit 173: swimming too
    with pytest.raises(NoTraducible):
        a_garmin({**SERIES, "bloques": []})
    with pytest.raises(NoTraducible) as exc:  # unit 173 (R6): a swim without series is a steady swim
        a_garmin({**SERIES, "titulo": "Natación de prueba", "bloques": ["2000 m continuos"]})
    assert "rodaje a ritmo constante" in str(exc.value)
    with pytest.raises(NoTraducible) as exc:
        a_garmin({**SERIES, "titulo": "Gimnasio de prueba", "bloques": ["40' fuerza"]})
    assert "gimnasio" in str(exc.value)
    with pytest.raises(NoTraducible) as exc:  # unit 172 (R6): a bike block it cannot read, named
        a_garmin({**SERIES, "titulo": "Rodillo de bici", "bloques": ["1h a 30 km/h"]})
    assert "«1h a 30 km/h»" in str(exc.value)


@pytest.mark.parametrize("guion", ["-", "–", "—", " – "])
def test_un_rango_de_ritmo_con_guion_largo_se_lee_igual(guion):  # bug 050 · R1, R2
    sesion = {"id": 10, "fecha": "2026-10-28", "titulo": "Tempo 2×15'",
              "bloques": [f"15' a 5:00{guion}6:00", f"2×15' a 4:00{guion}4:15 (3' rec)"]}
    calentar, series = a_garmin(sesion)["workoutSegments"][0]["workoutSteps"]
    assert calentar["targetValueOne"] == pytest.approx(_rapido(360))  # 6:00, the slowest
    assert calentar["targetValueTwo"] == pytest.approx(_rapido(300))  # 5:00, the fastest
    trabajo, _ = series["workoutSteps"]
    assert trabajo["targetValueOne"] == pytest.approx(_rapido(255))
    assert trabajo["targetValueTwo"] == pytest.approx(_rapido(240))
    assert lineas(sesion) == ["Calentamiento: 15' a 5:00-6:00 /km",
                              "2 × 15' a 4:00-4:15 /km, con 3' de recuperación"]
    assert fit_local(sesion)


# -- bug 053: the blocks as the coach writes them -------------------------------------------------------------------

@pytest.mark.parametrize("bloque", ["40' a 5:00-6:00 por km", "40' a 5:00-6:00 min/km", "40' a 5:00-6:00 el km",
                                    "40' continuos a 5:00–6:00 por km, esfuerzo cómodo",
                                    "40' seguidos a 5:00-6:00, esfuerzo cómodo, pulso por debajo de 150"])
def test_el_ritmo_por_km_y_lo_que_no_cambia_el_paso_se_leen(bloque):  # bug 053 · R1, R2
    sesion = {"id": 11, "fecha": "2026-10-29", "titulo": "Rodaje de prueba", "bloques": [bloque]}
    (paso,) = a_garmin(sesion)["workoutSegments"][0]["workoutSteps"]
    assert paso["stepType"]["stepTypeKey"] == "interval" and paso["endConditionValue"] == 2400
    assert paso["targetValueOne"] == pytest.approx(_rapido(360))
    assert paso["targetValueTwo"] == pytest.approx(_rapido(300))
    assert lineas(sesion) == ["Bloque: 40' a 5:00-6:00 /km"]
    assert fit_local(sesion)


def test_la_recuperacion_sin_parentesis_es_la_misma():  # bug 053 · R3
    escrita = {"id": 12, "fecha": "2026-10-28", "titulo": "Tempo de prueba",
               "bloques": ["20' a 5:00–6:00", "2×15' a 4:00–4:15 con 3' de recuperación suave", "20' suave"]}
    entre_parentesis = {**escrita, "bloques": ["20' a 5:00-6:00", "2×15' a 4:00-4:15 (3' rec)", "20' suave"]}
    assert a_garmin(escrita) == a_garmin(entre_parentesis)
    assert lineas(escrita)[1] == "2 × 15' a 4:00-4:15 /km, con 3' de recuperación"


def test_una_recuperacion_suelta_es_un_paso_de_recuperacion():  # bug 053 · R4
    sesion = {"id": 13, "fecha": "2026-11-01", "titulo": "Tirada de prueba",
              "bloques": ["15' a 5:30", "20' a 4:45", "3' rec", "20' a 4:45", "20' a 5:45"]}
    pasos = a_garmin(sesion)["workoutSegments"][0]["workoutSteps"]
    assert [p["stepType"]["stepTypeKey"] for p in pasos] == ["warmup", "interval", "recovery", "interval", "cooldown"]
    assert pasos[2]["endConditionValue"] == 180 and pasos[2]["targetType"]["workoutTargetTypeKey"] == "no.target"
    assert lineas(sesion)[2] == "Recuperación: 3' sin ritmo"
    assert fit_local(sesion)


def test_una_recuperacion_con_ritmo_lleva_su_ritmo():  # bug 053 · R5
    sesion = {"id": 14, "fecha": "2026-11-15", "titulo": "Tirada clave de prueba",
              "bloques": ["30' a 5:30", "2×30' a 4:05–4:10 (5' a 4:50)", "30' a 5:15"]}
    _, series, _ = a_garmin(sesion)["workoutSegments"][0]["workoutSteps"]
    trabajo, recuperacion = series["workoutSteps"]
    assert recuperacion["stepType"]["stepTypeKey"] == "recovery" and recuperacion["endConditionValue"] == 300
    assert recuperacion["targetType"]["workoutTargetTypeKey"] == "pace.zone"
    assert recuperacion["targetValueOne"] == pytest.approx(_rapido(295))  # 4:55
    assert recuperacion["targetValueTwo"] == pytest.approx(_rapido(285))  # 4:45
    assert lineas(sesion)[1] == "2 × 30' a 4:05-4:10 /km, con 5' de recuperación a 4:45-4:55 /km"
    assert fit_local(sesion)


@pytest.mark.parametrize("raro", ["40' a 5:30 por la playa", "40' a 5:30, pulso alto", "2×15' a 4:00 con 3' rápidos",
                                  "3' rec a tope"])
def test_lo_que_sigue_sin_entenderse_no_se_manda(raro):  # bug 053 · R6 (R6 of 042: nothing half sent)
    with pytest.raises(NoTraducible) as exc:
        a_garmin({**SERIES, "bloques": ["20' a 5:45", raro, "10' suave"]})
    assert f"«{raro}»" in str(exc.value)


def test_las_lineas_de_la_tarjeta_dicen_el_margen_de_ritmo():  # R1 · C-199
    assert lineas(SERIES) == [
        "Calentamiento: 20' a 5:40-5:50 /km",
        "4 × 12' a 3:55-4:05 /km, con 2' de recuperación",
        "Vuelta a la calma: 10' sin ritmo",
    ]


# -- R3 · C-201: the same session as a FIT file --------------------------------------------------------------------

def _crc(datos: bytes) -> int:
    tabla = [0x0000, 0xCC01, 0xD801, 0x1400, 0xF001, 0x3C00, 0x2800, 0xE401,
             0xA001, 0x6C00, 0x7800, 0xB401, 0x5000, 0x9C01, 0x8801, 0x4400]
    crc = 0
    for byte in datos:
        for nibble in (byte & 0xF, byte >> 4):
            tmp = tabla[crc & 0xF]
            crc = (crc >> 4) & 0x0FFF
            crc = crc ^ tmp ^ tabla[nibble]
    return crc


def _leer_fit(datos: bytes) -> list[tuple[int, dict[int, object]]]:
    """[(global message number, {field: value})] of a FIT file (normal headers, little endian, no developer data)."""
    assert datos[0] == 14 and datos[8:12] == b".FIT"
    assert struct.unpack_from("<H", datos, 12)[0] == _crc(datos[:12])  # the CRC of the header
    tamano = struct.unpack_from("<I", datos, 4)[0]
    assert len(datos) == 14 + tamano + 2
    assert _crc(datos) == 0  # the CRC of the whole file, its last two bytes included
    formatos = {0x00: "B", 0x02: "B", 0x84: "H", 0x86: "I", 0x8C: "I"}
    definiciones: dict[int, tuple[int, list[tuple[int, int, int]]]] = {}
    mensajes = []
    i = 14
    while i < 14 + tamano:
        cabecera = datos[i]
        i += 1
        local = cabecera & 0x0F
        if cabecera & 0x40:
            assert datos[i + 1] == 0  # little endian
            global_, n = struct.unpack_from("<HB", datos, i + 2)
            campos = [tuple(datos[i + 5 + 3 * k: i + 8 + 3 * k]) for k in range(n)]
            definiciones[local] = (global_, campos)  # type: ignore[assignment]
            i += 5 + 3 * n
            continue
        global_, campos = definiciones[local]
        valores: dict[int, object] = {}
        for numero, tam, base in campos:
            crudo = datos[i: i + tam]
            i += tam
            valores[numero] = (crudo.split(b"\0")[0].decode() if base == 0x07
                               else struct.unpack("<" + formatos[base], crudo)[0])
        mensajes.append((global_, valores))
    return mensajes


def test_el_fichero_lleva_los_mismos_bloques():  # R3 · C-201
    mensajes = _leer_fit(fit_local(SERIES))
    (fichero,) = [v for g, v in mensajes if g == 0]
    assert fichero[0] == 5  # file_id.type: workout
    (entreno,) = [v for g, v in mensajes if g == 26]
    assert entreno[4] == 1 and entreno[8] == "Series 4×12'"  # sport running, its name
    pasos = [v for g, v in mensajes if g == 27]
    assert entreno[6] == len(pasos) == 5
    assert [p[254] for p in pasos] == [0, 1, 2, 3, 4]  # message_index
    calentar, trabajo, recuperacion, repetir, enfriar = pasos
    assert (calentar[7], calentar[1], calentar[2], calentar[3]) == (2, 0, 1_200_000, 0)  # warmup, time in ms, speed
    assert (calentar[5], calentar[6]) == (round(_rapido(350) * 1000), round(_rapido(340) * 1000))  # in mm/s
    assert (trabajo[7], trabajo[2], trabajo[5], trabajo[6]) == (0, 720_000, round(_rapido(245) * 1000),
                                                                round(_rapido(235) * 1000))
    assert (recuperacion[7], recuperacion[2], recuperacion[3]) == (4, 120_000, 2)  # recovery, open target
    assert (repetir[1], repetir[2], repetir[4]) == (6, 1, 4)  # repeat from step 1, four times
    assert (enfriar[7], enfriar[2], enfriar[3]) == (3, 600_000, 2)  # cooldown, open target


def test_el_fichero_por_distancia_va_en_centimetros():  # R3
    sesion = {"id": 8, "fecha": "2026-10-31", "titulo": "Ritmo", "bloques": ["10 km a 4:20"]}
    (paso,) = [v for g, v in _leer_fit(fit_local(sesion)) if g == 27]
    assert (paso[1], paso[2]) == (1, 1_000_000)


# -- R2, R4 · C-200, C-202: sending, and sending again ------------------------------------------------------------

def test_mandar_sube_y_programa_en_su_dia():  # R2 · C-200
    garmin = GarminDoble()
    workout_id, schedule_id = mandar(SERIES, lambda: garmin)
    assert garmin.llamadas == [("subir_entreno", "Series 4×12'"), ("programar", workout_id, date(2026, 10, 28))]
    assert garmin.programados[schedule_id] == (workout_id, date(2026, 10, 28))
    assert garmin.entrenos[workout_id] == a_garmin(SERIES)


def test_mandarla_otra_vez_sustituye_la_anterior():  # R4 · C-202
    garmin = GarminDoble()
    viejo, viejo_programado = mandar(SERIES, lambda: garmin)
    olvidadas = []
    tres = {**SERIES, "titulo": "Series 3×10'", "bloques": ["20' a 5:45", "3×10' a 4:00 (2' rec)", "10' suave"],
            "garmin_workout_id": viejo, "garmin_schedule_id": viejo_programado}
    nuevo, _ = mandar(tres, lambda: garmin, al_quitar=lambda: olvidadas.append(True))
    assert garmin.llamadas[2:4] == [("quitar_programado", viejo_programado), ("borrar_entreno", viejo)]
    assert [e["workoutName"] for e in garmin.del_dia(date(2026, 10, 28))] == ["Series 3×10'"]  # one, the new one
    assert viejo not in garmin.entrenos and nuevo in garmin.entrenos
    assert olvidadas == [True]  # the old ids are forgotten as soon as Garmin no longer has it


@pytest.mark.parametrize(("error", "dice"), [
    (GarminRateLimitError("429"), "limitando"),
    (GarminWorkoutError("no answer"), "no la ha aceptado o no responde"),
    (ConnectionError("sin red"), "no la ha aceptado o no responde"),
], ids=["429", "rechazo", "sin-conexion"])
def test_si_garmin_falla_lo_dice(error, dice):  # R3 · C-201
    garmin = GarminDoble(falla_en="subir_entreno", error=error)
    with pytest.raises(GarminNoLlega) as exc:
        mandar(SERIES, lambda: garmin)
    assert dice in str(exc.value)
    assert garmin.entrenos == {} and garmin.programados == {}


def test_si_falla_al_programar_no_deja_el_entreno_suelto():  # R3, R4: nothing half sent
    garmin = GarminDoble(falla_en="programar")
    with pytest.raises(GarminNoLlega):
        mandar(SERIES, lambda: garmin)
    assert garmin.llamadas[-1][0] == "borrar_entreno"
    assert garmin.entrenos == {} and garmin.programados == {}


def test_un_bloque_raro_no_llama_a_garmin():  # R6
    garmin = GarminDoble()
    with pytest.raises(NoTraducible):
        mandar({**SERIES, "bloques": ["texto raro"]}, lambda: garmin)
    assert garmin.llamadas == []


def test_sin_credenciales_no_entra():  # R3: without GARMIN_EMAIL / GARMIN_PASSWORD it says so
    with pytest.raises(GarminNoLlega) as exc:
        reloj.mandar(SERIES, lambda: reloj.cliente_garmin({}))
    assert "Garmin" in str(exc.value)


# -- unit 061 · R4: a workout of Garmin back to the text of a session (`de_garmin`, the inverse of `a_garmin`) ----------
# The workouts below have the shape Garmin Connect gives when it is read (`get_workout_by_id`): the extra keys of each
# step, a `stepId`, `updatedDate`… Every name, value and id is invented.

def _paso_leido(orden: int, tipo: str, fin: str, valor: float, ritmo: tuple[int, int] | None = None, *,
                objetivo: str | None = None) -> dict:
    tipos = {"warmup": 1, "cooldown": 2, "interval": 3, "recovery": 4}
    fines = {"time": 2, "distance": 3, "lap.button": 1}
    paso = {"type": "ExecutableStepDTO", "stepId": 9000 + orden, "stepOrder": orden,
            "stepType": {"stepTypeId": tipos[tipo], "stepTypeKey": tipo, "displayOrder": tipos[tipo]},
            "childStepId": None, "description": None,
            "endCondition": {"conditionTypeId": fines[fin], "conditionTypeKey": fin, "displayOrder": fines[fin],
                             "displayable": True},
            "endConditionValue": float(valor), "preferredEndConditionUnit": None, "endConditionCompare": None,
            "targetType": {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target", "displayOrder": 1},
            "targetValueOne": None, "targetValueTwo": None, "targetValueUnit": None, "zoneNumber": None,
            "secondaryTargetType": None, "strokeType": {"strokeTypeId": 0, "strokeTypeKey": None, "displayOrder": 0},
            "equipmentType": {"equipmentTypeId": 0, "equipmentTypeKey": None, "displayOrder": 0}}
    if ritmo is not None:
        paso.update(targetType={"workoutTargetTypeId": 6, "workoutTargetTypeKey": "pace.zone", "displayOrder": 6},
                    targetValueOne=1000 / ritmo[1], targetValueTwo=1000 / ritmo[0])
    if objetivo is not None:
        paso.update(targetType={"workoutTargetTypeId": 4, "workoutTargetTypeKey": objetivo, "displayOrder": 4},
                    targetValueOne=140.0, targetValueTwo=150.0)
    return paso


def _repeticion_leida(orden: int, veces: int, *pasos: dict) -> dict:
    return {"type": "RepeatGroupDTO", "stepId": 9500 + orden, "stepOrder": orden,
            "stepType": {"stepTypeId": 6, "stepTypeKey": "repeat", "displayOrder": 6}, "childStepId": 1,
            "numberOfIterations": veces, "smartRepeat": False,
            "endCondition": {"conditionTypeId": 7, "conditionTypeKey": "iterations", "displayOrder": 7,
                             "displayable": False},
            "endConditionValue": float(veces), "workoutSteps": list(pasos)}


def entreno_leido(nombre: str, *pasos: dict, deporte: str = "running", descripcion: str | None = None,
                  duracion: int | None = 3000, actualizado: str = "2026-10-29T18:20:00.0") -> dict:
    """A workout as `get_workout_by_id` gives it (invented)."""
    ids = {"running": 1, "cycling": 2, "swimming": 4, "strength_training": 5}
    tipo = {"sportTypeId": ids.get(deporte, 9), "sportTypeKey": deporte, "displayOrder": 1}
    return {"workoutId": 777001, "ownerId": 555, "workoutName": nombre, "description": descripcion,
            "updatedDate": actualizado, "createdDate": "2026-10-20T07:00:00.0", "sportType": tipo,
            "subSportType": None, "trainingPlanId": None, "estimatedDurationInSecs": duracion,
            "estimatedDistanceInMeters": None,
            "workoutSegments": [{"segmentOrder": 1, "sportType": tipo, "poolLengthUnit": None, "poolLength": None,
                                 "description": None, "workoutSteps": list(pasos)}],
            "avgTrainingSpeed": 2.9, "shared": False}


def _pasos(entreno: dict) -> list[tuple]:
    """What makes two workouts the same one for the watch: the type, the end and the target (in s/km) of each step."""
    def uno(p: dict) -> tuple:
        if p["type"] == "RepeatGroupDTO":
            return ("repeat", p["numberOfIterations"], tuple(uno(h) for h in p["workoutSteps"]))
        ritmo = None
        if p["targetType"]["workoutTargetTypeKey"] == "pace.zone":
            ritmo = tuple(sorted(round(1000 / v) for v in (p["targetValueOne"], p["targetValueTwo"])))
        return (p["stepType"]["stepTypeKey"], p["endCondition"]["conditionTypeKey"], round(p["endConditionValue"]),
                ritmo)
    return [uno(p) for s in entreno["workoutSegments"] for p in s["workoutSteps"]]


def test_un_entreno_de_garmin_vuelve_al_texto_del_entrenador():  # 061 · R4
    leido = entreno_leido(
        "Cambios inventados",
        _paso_leido(1, "warmup", "time", 900, (340, 350)),
        _repeticion_leida(2, 4, _paso_leido(3, "interval", "distance", 1000, (245, 255)),
                          _paso_leido(4, "recovery", "time", 120)),
        _paso_leido(5, "cooldown", "time", 600))
    titulo, bloques = reloj.de_garmin(leido)
    assert titulo == "Cambios inventados"
    assert bloques == ["15' a 5:45", "4×1 km a 4:10 (2' rec)", "10' suave"]
    # sending it again gives the same workout (R4)
    assert _pasos(a_garmin({"titulo": titulo, "bloques": bloques})) == _pasos(leido)


@pytest.mark.parametrize("sesion", [
    SERIES,
    {"titulo": "Tirada de prueba", "bloques": ["1h30 a 5:30", "10 km a 4:20", "3×1000 a 4:05 (90\" rec)",
                                               "2,5 km por esfuerzo"]},
    {"titulo": "Rodaje", "bloques": ["40' a 5:40"]},
    {"titulo": "Fartlek de prueba", "bloques": ["12'30\" suave", "6×400 m a 3:50-4:00 (200 m rec)", "3' rec",
                                                "5×2' a 4:00 (1' a 5:30)", "8' suave"]},
], ids=["series", "tirada", "rodaje", "fartlek"])
def test_ida_y_vuelta_da_el_mismo_entreno(sesion):  # 061 · R4: text → Garmin → text → Garmin
    ida = a_garmin(sesion)
    titulo, bloques = reloj.de_garmin(ida)
    assert titulo == sesion["titulo"]
    assert _pasos(a_garmin({"titulo": titulo, "bloques": bloques})) == _pasos(ida)


def test_las_series_vuelven_con_su_mismo_texto():  # 061 · R4
    assert reloj.de_garmin(a_garmin(SERIES)) == (SERIES["titulo"], SERIES["bloques"])


def test_un_rango_que_no_es_de_mas_menos_5_se_escribe_entero():  # 061 · R4
    leido = entreno_leido("Rango inventado", _paso_leido(1, "interval", "time", 1800, (240, 260)))
    assert reloj.de_garmin(leido) == ("Rango inventado", ["30' a 4:00-4:20"])


def test_un_paso_suelto_que_por_su_sitio_se_leeria_de_otro_tipo_lleva_su_etiqueta():  # 061 · R4
    leido = entreno_leido("Solo calentar", _paso_leido(1, "warmup", "time", 1200))
    titulo, bloques = reloj.de_garmin(leido)
    assert _pasos(a_garmin({"titulo": titulo, "bloques": bloques})) == _pasos(leido)


@pytest.mark.parametrize("leido", [
    entreno_leido("Bici inventada", _paso_leido(1, "interval", "time", 3600), deporte="cycling",
                  descripcion="Z2 llano inventado", duracion=3600),
    entreno_leido("Pulso inventado", _paso_leido(1, "interval", "time", 3600, objetivo="heart.rate.zone"),
                  descripcion="Z2 llano inventado", duracion=3600),
    entreno_leido("Botón inventado", _paso_leido(1, "interval", "lap.button", 0), descripcion="Z2 llano inventado",
                  duracion=3600),
], ids=["bici", "pulso", "boton"])
def test_lo_que_el_texto_no_sabe_decir_es_titulo_duracion_y_descripcion(leido):  # 061 · R4
    assert reloj.de_garmin(leido) == (leido["workoutName"], ["1h", "Z2 llano inventado"])


def test_sin_descripcion_ni_duracion_queda_el_titulo():  # 061 · R4
    leido = entreno_leido("Fuerza inventada", deporte="strength_training", duracion=None)
    assert reloj.de_garmin(leido) == ("Fuerza inventada", [])


# -- unit 067 · R8 (R-206, C-255): a session deleted by hand leaves Garmin too (`quitar`, the first half of `mandar`) --

def test_quitar_desprograma_y_borra_su_entreno():  # R8
    garmin = GarminDoble()
    workout_id, schedule_id = mandar(SERIES, lambda: garmin)
    reloj.quitar({**SERIES, "garmin_workout_id": workout_id, "garmin_schedule_id": schedule_id}, lambda: garmin)
    assert garmin.llamadas[2:] == [("quitar_programado", schedule_id), ("borrar_entreno", workout_id)]
    assert garmin.entrenos == {} and garmin.programados == {}


def test_quitar_una_que_nunca_se_mando_no_llama_a_garmin():  # R8
    garmin = GarminDoble()
    reloj.quitar({**SERIES, "garmin_workout_id": None, "garmin_schedule_id": None}, lambda: garmin)
    reloj.quitar(SERIES, lambda: garmin)
    assert garmin.llamadas == []


@pytest.mark.parametrize(("error", "dice"), [
    (GarminRateLimitError("429"), "limitando"),
    (GarminWorkoutError("no answer"), "no responde"),
], ids=["429", "sin-respuesta"])
def test_si_garmin_falla_al_quitar_lo_dice(error, dice):  # R8
    garmin = GarminDoble(falla_en="quitar_programado", error=error)
    with pytest.raises(GarminNoLlega) as exc:
        reloj.quitar({**SERIES, "garmin_workout_id": 5, "garmin_schedule_id": 6}, lambda: garmin)
    assert dice in str(exc.value)
    with pytest.raises(GarminNoLlega, match="GARMIN_EMAIL"):
        reloj.quitar({**SERIES, "garmin_workout_id": 5, "garmin_schedule_id": 6}, lambda: reloj.cliente_garmin({}))


def test_la_hora_de_la_sesion_no_cambia_lo_que_va_al_reloj():  # 076 · R5 (R-220): Garmin sigue por día
    con_hora = {**SERIES, "hora": "20:00"}
    assert a_garmin(con_hora) == a_garmin(SERIES)
    assert lineas(con_hora) == lineas(SERIES)
    assert fit_local(con_hora) == fit_local(SERIES)
