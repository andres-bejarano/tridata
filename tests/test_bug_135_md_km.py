"""Bug 135 (P-20261127-8efd9479): the .md of a plan («Bajar .md») writes the planned km of each week, so a plan downloaded
and imported again keeps them; a plan whose weeks have no planned km is written as before. Invented data only."""

from __future__ import annotations

from test_plan import HOY, _con_semanas
from tridata.plan.importar import _semana
from tridata.plan.markdown import escribir


def _filas_semana(md: str) -> list[list[str]]:
    filas = [linea for linea in md.splitlines() if linea.startswith("| ")]
    cabecera = next(i for i, f in enumerate(filas) if f.startswith("| Semana |"))
    celdas = [[c.strip() for c in f.strip("|").split("|")] for f in filas[cabecera:]]
    return [c for c in celdas if not set("".join(c)) <= set("-: ")]


def test_los_km_previstos_salen_en_el_md(tmp_path):
    planes, ident = _con_semanas(tmp_path, 3)
    planes.cambiar_semana(ident, 2, {"km": "82"})
    filas = _filas_semana(escribir(planes.leer(ident), None, HOY))
    cabecera, semanas = filas[0], filas[1:]
    assert "Km previstos" in cabecera
    columna = cabecera.index("Km previstos")
    assert [s[columna] for s in semanas] == ["", "82,0", ""]


def test_lo_que_se_baja_se_vuelve_a_leer_con_sus_km(tmp_path):
    planes, ident = _con_semanas(tmp_path, 2)
    planes.cambiar_semana(ident, 1, {"km": "45,5"})
    filas = _filas_semana(escribir(planes.leer(ident), None, HOY))
    cabecera, primera = filas[0], filas[1]
    # the import reads the 8 fields of a week in this order (importar._semana): the .md row gives them by name
    orden = ("Semana", "Desde", "Hasta", "Previsto", "Clave", "Hecho", "Km", "Km previstos")
    campos = [primera[cabecera.index(nombre)] for nombre in orden]
    assert _semana(campos)["previsto_km"] == 45.5


def test_sin_km_previstos_el_md_sale_como_antes(tmp_path):
    planes, ident = _con_semanas(tmp_path, 2)
    assert "| Semana | Desde | Hasta | Previsto | Clave | Hecho | Km |\n" in escribir(planes.leer(ident), None, HOY)
