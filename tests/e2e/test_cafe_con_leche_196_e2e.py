"""E2E of unit 196 in a real Chromium at 390 px: a coffee with its milk, put, changed and deleted from its card in
Nutrición › Día › «Suplementación» (R5, R6, R7, R8).

The app of `conftest.py` over a temporary SQLite; invented data only. With `TRIDATA_CAPTURAS`, the card and the block
in light and dark. Plans: `apuntar-comida` R-594..R-598, C-772, C-773, C-775, C-776.
"""
from __future__ import annotations

import re
from datetime import date, datetime

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.nutricion import Alimento  # noqa: E402
from tridata.nutricion.suplementacion import Suplementacion  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py
AHORA = datetime(2026, 10, 21, 10, 0)
DOBLE = {"que": "cafe", "forma": "doble", "hora": "10:00", "mg": 130}


def _sin_desbordar(p) -> None:
    assert p.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")


def _nuevo_cafe(p):
    bloque = p.locator("#suplementacion")
    bloque.get_by_role("button", name="Añadir", exact=True).click()
    ficha = bloque.locator(".ficha-toma")
    ficha.get_by_label("Hora", exact=True).fill("10:00")
    return bloque, ficha


@pytest.mark.parametrize("oscuro", [False, True])
def test_poner_cambiar_y_borrar_un_cafe_con_leche(servidor, abrir, capturar, oscuro):  # R5, R6, R8 · C-772, C-773, C-776
    tema = "oscuro" if oscuro else "claro"
    servidor.dia_de_prueba()  # 760 kcal
    p = abrir(servidor, oscuro=oscuro)
    bloque, ficha = _nuevo_cafe(p)
    ficha.get_by_label("Leche", exact=True).select_option("leche semidesnatada")
    ficha.get_by_label("ml de leche", exact=True).fill("100")
    expect(ficha.get_by_label("kcal de la leche", exact=True)).to_have_value("46")
    _sin_desbordar(p)
    capturar(p, f"196-ficha-{tema}", completa=True)
    ficha.get_by_role("button", name="Guardar", exact=True).click()

    fila = bloque.locator(".toma", has_text="Café doble")
    expect(fila).to_contain_text(re.compile(r"\+100 ml · 46 kcal"))
    expect(bloque.locator(".sup-leche-kcal")).to_have_text("46 kcal de leche")
    expect(p.locator("#total")).to_have_text("806 kcal comidas")
    _sin_desbordar(p)
    capturar(p, f"196-bloque-{tema}", completa=True)

    fila.click()
    expect(ficha.get_by_label("ml de leche", exact=True)).to_have_value("100")
    ficha.get_by_label("ml de leche", exact=True).fill("150")
    expect(ficha.get_by_label("kcal de la leche", exact=True)).to_have_value("69")
    ficha.get_by_role("button", name="Guardar", exact=True).click()
    expect(p.locator("#total")).to_have_text("829 kcal comidas")
    assert len(Suplementacion(servidor.db).leches_del_dia(HOY)) == 1

    fila.click()
    ficha.get_by_role("button", name="Borrar", exact=True).click()
    expect(ficha.locator(".confirmar-borrado")).to_contain_text("su leche (69 kcal)")
    capturar(p, f"196-borrar-{tema}", completa=True)
    ficha.get_by_role("button", name="Sí, borrar", exact=True).click()
    expect(p.locator("#total")).to_have_text("760 kcal comidas")
    expect(bloque.locator(".toma")).to_have_count(0)


def test_corregir_las_kcal_otra_leche_y_vaciar_los_ml(servidor, abrir):  # R5 · R-594
    p = abrir(servidor)
    bloque, ficha = _nuevo_cafe(p)
    ficha.get_by_label("Leche", exact=True).select_option(label="Otra…")
    ficha.get_by_label("Qué leche", exact=True).fill("leche de avena")
    ficha.get_by_label("ml de leche", exact=True).fill("200")
    ficha.get_by_role("button", name="Guardar", exact=True).click()
    expect(ficha.locator(".aviso").first).to_contain_text("kcal")  # another one: he says them
    ficha.get_by_label("kcal de la leche", exact=True).fill("90")
    ficha.get_by_label("ml de leche", exact=True).fill("100")  # the correction is kept as its kcal per ml
    expect(ficha.get_by_label("kcal de la leche", exact=True)).to_have_value("45")
    ficha.get_by_role("button", name="Guardar", exact=True).click()
    expect(p.locator("#total")).to_have_text("45 kcal comidas")

    bloque.locator(".toma").click()
    expect(ficha.get_by_label("Leche", exact=True)).to_have_value("leche de avena")
    ficha.get_by_label("ml de leche", exact=True).fill("")
    ficha.get_by_role("button", name="Guardar", exact=True).click()
    expect(p.locator("#total")).to_have_text("0 kcal comidas")
    assert Suplementacion(servidor.db).leches_del_dia(HOY) == []


def test_marcar_solo_avisa_y_quita_su_leche(servidor, abrir, capturar):  # R8 · R-598
    sup = Suplementacion(servidor.db)
    sup.apuntar(HOY, {"que": "cafe", "forma": "soluble", "cucharadas": 1.5, "gramos": 2, "hora": "10:00", "mg": 75},
                hoy=HOY, ahora=AHORA, leche={"nombre": "leche entera", "ml": 100, "kcal": 64})
    p = abrir(servidor)
    bloque = p.locator("#suplementacion")
    capturar(p, "196-bloque-plegado-claro", completa=True)
    bloque.locator(".sup-abrir").click()
    bloque.locator(".toma").click()
    ficha = bloque.locator(".ficha-toma")
    ficha.get_by_label("Solo (sin leche)").check()
    expect(ficha.locator(".aviso-leche")).to_contain_text("su leche (64 kcal)")
    capturar(p, "196-solo-claro", completa=True)
    expect(ficha.get_by_label("ml de leche", exact=True)).to_be_hidden()
    ficha.get_by_role("button", name="Guardar", exact=True).click()
    expect(p.locator("#total")).to_have_text("0 kcal comidas")


def test_la_leche_dicha_al_equipo_se_dice_y_no_deja_poner_otra(servidor, abrir, capturar):  # R7 · R-597, C-775
    sup = Suplementacion(servidor.db)
    toma = sup.apuntar(HOY, DOBLE, hoy=HOY, ahora=AHORA)
    (soja,) = servidor.registro.guardar([Alimento(nombre="leche de soja", dia=HOY, cantidad=100, unidad="ml",
                                                  kcal=33)], hoy=HOY, texto="soja", sin_cambios=False)
    sup.marcar_leche(HOY, soja["id"], [toma["id"]])
    p = abrir(servidor)
    bloque = p.locator("#suplementacion")
    bloque.locator(".sup-abrir").click()
    bloque.locator(".toma").click()
    ficha = bloque.locator(".ficha-toma")
    expect(ficha.locator(".leche-equipo")).to_contain_text("leche de soja")
    expect(ficha.get_by_label("ml de leche", exact=True)).to_have_count(0)
    capturar(p, "196-leche-del-equipo-claro", completa=True)
    ficha.get_by_label("Hora", exact=True).fill("10:30")
    ficha.get_by_role("button", name="Guardar", exact=True).click()
    expect(bloque.locator(".toma .toma-hora")).to_have_text(["10:30"])
    assert [x["nombre"] for x in sup.leches_del_dia(HOY)] == ["leche de soja"]
