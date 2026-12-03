"""Unit 139 · R1: the public `plan.reloj.duracion` reads how long the blocks of a session last exactly as
`calendario.sincronizar.duracion` read them before (unit 076, C-269, C-270), and `sincronizar` no longer reaches into
the private pieces of the watch (`reloj._…`).

The expected seconds were measured on master 9c144e0 with the old `sincronizar.duracion` (the one that used
`reloj._bloque` / `reloj._segundos`), for the forms of session that `tests/test_calendario.py` covers."""

from __future__ import annotations

import ast
import inspect
from datetime import timedelta

import pytest

from tridata.calendario import sincronizar
from tridata.plan import reloj

UNA_HORA = timedelta(hours=1)

# (blocks, seconds the old `sincronizar.duracion` gave; None where it fell back to one hour)
FORMAS = [
    (["45' a 5:40"], 2700),  # RODAJE_20H, C-269
    (["20' suave", "4×12' a 4:00 (2' rec)", "10' vuelta a la calma"], 5160),  # SERIES with their recoveries
    (["10 km a 5:00"], 3000),  # a distance with its pace
    (["45' a 5:40", "técnica inventada sin medida"], None),  # C-270: a block it cannot read
    (["10 km"], None),  # a distance without pace says no duration
    ([], None),  # without blocks
    (["40' a 5:40"], 2400),  # RODAJE
    (["1h30 a 5:20"], 5400),  # TIRADA
    (["35' suave"], 2100),  # PASADA
    (["20' suave", "4×12' a 4:00", "10' suave"], 4680),  # SERIES once `_sin_pulso` took its HR out
    (["4×(1 km a 4:10 + 2' suave)"], 1480),  # unit 134: the work and its recovery as the athlete says it
    (["6×400 a 3:50 (200 a 5:30)"], 948),  # a recovery by distance at its own pace
]


@pytest.mark.parametrize("bloques, segundos", FORMAS)
def test_reloj_duracion_es_la_de_siempre(bloques, segundos):  # R1 (criterio portante)
    assert reloj.duracion(bloques) == segundos


@pytest.mark.parametrize("bloques, segundos", FORMAS)
def test_el_calendario_pone_la_misma_duracion_que_antes(bloques, segundos):  # R1: what Andrés sees does not move
    assert sincronizar.duracion(bloques) == (timedelta(seconds=segundos) if segundos is not None else UNA_HORA)


def test_sincronizar_no_usa_nada_privado_del_reloj():  # R1
    arbol = ast.parse(inspect.getsource(sincronizar))
    privados = sorted({n.attr for n in ast.walk(arbol)
                       if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "reloj"
                       and n.attr.startswith("_")})
    assert privados == []
