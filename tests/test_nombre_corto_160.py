"""Unit 160 (REC-84 of `ver-dia-movil`, G-92): the short name of a session of the plan.

Plans: R-490, R-491, G-92 · C-613..C-616. R3, R4, R5 and R6 of the unit. The rule is pure (`plan/nombre_corto.py`):
invented sessions only.
"""
from __future__ import annotations

import pytest

from tridata.plan.nombre_corto import minutos_del_titulo, nombre_corto


def _s(titulo: str, bloques: list[str] | None = None, deporte: str | None = None, **k) -> dict:
    return {"titulo": titulo, "bloques": bloques or [], "deporte": deporte, **k}


TABLA = [  # (session, minutes of its blocks, expected) — R3 · C-613, C-615, C-616
    (_s("Social run"), 65, "Easy Run"),  # C-614: 65 min, under 75
    (_s("Rodaje suave 40′ con el perro"), None, "Easy Run"),
    (_s("Rodaje 45′"), None, "Easy Run"),
    (_s("Tirada 1 h 40"), None, "Long Run"),  # «tirada» and 100 min from its title
    (_s("Rodaje largo", ["80'"]), 80, "Long Run"),  # 80 min of its blocks: 75 or more
    (_s("Rodaje", ["75'"]), 75, "Long Run"),  # the threshold itself
    (_s("Rodaje", ["74'"]), 74, "Easy Run"),
    (_s("Series 3×2 km"), None, "Series"),
    (_s("Calidad", ["15' suave", "6x1000 a 4:00 (2' rec)", "10' suave"]), 90, "Series"),  # series before long
    (_s("Rodaje con rectas", ["40'", "6 rectas"]), 46, "Series"),
    (_s("Fartlek 45'"), None, "Series"),
    (_s("Umbral 2 × 15'"), None, "Series"),
    (_s("Bici larga 2 h 30"), None, "Long Bike"),
    (_s("Bici", ["2 h"]), 120, "Long Bike"),  # the threshold: 2 h
    (_s("Bici suave 60′"), None, "Easy Bike"),
    (_s("Bici", ["119'"]), 119, "Easy Bike"),
    (_s("Bici 4×5′ fuerte"), None, "Bike Series"),
    (_s("Bici larga con series", ["4×10' Z4"]), 150, "Bike Series"),  # series before long
    (_s("Natación técnica"), None, "Swim"),
    (_s("Piscina 2000 m"), None, "Swim"),
    (_s("Fuerza: nórdicos, peso muerto rumano, hip thrust"), None, "Gym"),  # R6
    (_s("Gimnasio"), None, "Gym"),
    (_s("Gym core"), None, "Gym"),
    (_s("Pesas"), None, "Gym"),
    (_s("Circuito", deporte="fuerza"), None, "Gym"),  # R6: its saved sport
    (_s("Descanso"), None, "Rest"),
    (_s("Movilidad libre", deporte="otro"), None, "Run"),  # does not fit: its sport (a title without icon runs)
    (_s("Rodillo", deporte="bici"), None, "Easy Bike"),
    (_s("Sesión del club", deporte="bici"), None, "Bike"),  # does not fit: its sport
]


@pytest.mark.parametrize(("sesion", "minutos", "esperado"), TABLA, ids=[t[0]["titulo"] for t in TABLA])
def test_regla_g92(sesion, minutos, esperado):  # R3, R6 · G-92
    nombre = nombre_corto(sesion, minutos=minutos)
    assert nombre == esperado
    assert nombre.strip()


def test_nunca_vacio_y_siempre_en_ingles():  # R3: the names are English always; never empty
    nombres = {nombre_corto(s, minutos=m) for s, m, _ in TABLA}
    assert nombres <= {"Easy Run", "Series", "Long Run", "Easy Bike", "Long Bike", "Bike Series", "Swim", "Gym",
                       "Rest", "Race", "Run", "Bike"}
    assert nombre_corto(_s("")) == "Run"


def test_nombre_puesto_gana_y_no_toca_la_sesion():  # R4 · C-614
    sesion = _s("Social run", ["65'"], nombre_corto="Long Run")
    antes = dict(sesion)
    assert nombre_corto(sesion, minutos=65) == "Long Run"
    assert nombre_corto(sesion, minutos=65, dia_de_carrera=True) == "Long Run"  # what the team set wins
    assert sesion == antes  # the long title and the blocks do not change
    assert nombre_corto(_s("Social run", nombre_corto="  "), minutos=65) == "Easy Run"  # blank: the rule


def test_dia_de_carrera():  # R5 · G-92
    assert nombre_corto(_s("Maratón de Valencia"), dia_de_carrera=True) == "Race"
    assert nombre_corto(_s("Series 3×2 km"), dia_de_carrera=True) == "Race"
    assert nombre_corto(_s("Bici suave 60′"), dia_de_carrera=True) == "Easy Bike"  # only the run is the race


@pytest.mark.parametrize(("titulo", "minutos"), [
    ("Tirada 1 h 40", 100), ("Bici larga 2 h 30", 150), ("Bici 2 h", 120), ("Social run 65 min", 65),
    ("Bici suave 60′", 60), ("Rodaje 45'", 45), ("Series 3×2 km", None), ("Bici 4×5′", None), ("Descanso", None)])
def test_minutos_del_titulo(titulo, minutos):  # R3: without blocks, the duration of its title
    assert minutos_del_titulo(titulo) == minutos
