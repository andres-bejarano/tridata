"""Bug 133 (R-405, C-511): with the real plan, a recovery written «2′», «2′ suave» or «1′» (without the word «rec»)
between two equal works still groups the repetitions. Every value is invented."""
from __future__ import annotations

from tridata.web.plan import lectura


def _textos(bloques: list[str]) -> list[str]:
    return [p["texto"] for p in lectura(bloques)["partes"]]


def test_recuperacion_sin_la_palabra_rec_se_agrupa():
    bloques = ["20' a 5:00-6:00", "8' a 4:00", "2'", "8' a 4:00", "2'", "8' a 4:00", "20' a 5:00-6:00"]
    assert _textos(bloques) == ["20' a 5:00-6:00", "3 × 8' a 4:00 (2')", "20' a 5:00-6:00"]


def test_recuperacion_suave_se_agrupa():
    bloques = ["20' a 5:00-6:00", "8' a 3:55-4:05", "2' suave", "8' a 3:55-4:05", "2' suave", "8' a 3:55-4:05",
               "20' a 5:00-6:00"]
    assert _textos(bloques)[1] == "3 × 8' a 3:55-4:05 (2' suave)"


def test_rectas_con_un_minuto_se_agrupan():
    bloques = ["20' a 5:00-6:00", *['15" a 3:50', "1'"] * 3, '15" a 3:50', "20' a 5:00-6:00"]
    assert _textos(bloques) == ["20' a 5:00-6:00", '4 × 15" a 3:50 (1\')', "20' a 5:00-6:00"]


def test_dos_bloques_distintos_seguidos_no_se_agrupan():
    bloques = ["5 km a 5:00", "5 km a 4:30", "5 km a 4:05-4:10", "3 km a 5:00"]
    assert _textos(bloques) == bloques


def test_la_tira_sigue_teniendo_un_tramo_por_bloque():
    bloques = ["20' a 5:00-6:00", "8' a 4:00", "2'", "8' a 4:00", "2'", "8' a 4:00", "20' a 5:00-6:00"]
    assert len(lectura(bloques)["tira"]) == len(bloques)


def test_calentamiento_y_vuelta_iguales_con_un_trabajo_en_medio_no_se_agrupan():  # revisión 133, hueco 1
    for bloques in (["15' a 5:30", "40' a 4:30", "15' a 5:30"], ["10 km a 5:00", "2 km a 4:00", "10 km a 5:00"]):
        assert _textos(bloques) == bloques


def test_dos_pares_sin_rec_si_se_agrupan():
    assert _textos(["8' a 4:00", "2'", "8' a 4:00", "2'"]) == ["2 × 8' a 4:00 (2')"]
