"""Unit 131 (REC-67 of `apuntar-comida`, R-401, R-402) in a real Chromium at 390 × 844, light and dark: the menu of a
food in Nutrición › Día, with the look of `Duplicar.dc.html`.

- R2 (R-401, C-506..C-508): tapping a logged food opens its menu: «Cambiar cantidad o nombre» (the card of always),
  «Duplicar», «Mover a…» (the sections of the day) and «Quitar».
- R3 (R-402) — the load-bearing one: «Duplicar» puts right under it an identical copy (name, quantity, kcal, origin) in
  the same section, marked «copia» for a moment; it adds up to the day and moves like any other.
- R5: moving the copy does not change the total.

Every value is invented.
"""
from __future__ import annotations

import re
from datetime import date

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.nutricion import Alimento  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py
TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])


def _dia(servidor) -> None:
    """Comida: arroz 232, lentejas 379, pan 168 (779); cena: tortilla 300. 1.079 eaten."""
    for seccion, nombre, cantidad, unidad, kcal, origen in (
            ("comida", "Arroz cocido", 180, "g", 232, None),
            ("comida", "Lentejas de la abuela", 300, "g", 379, "de tu receta «Lentejas de la abuela»"),
            ("comida", "Pan de molde", 2, "unidades", 168, None),
            ("cena", "Tortilla francesa", 2, "huevos", 300, None)):
        servidor.registro.guardar([Alimento(nombre=nombre, dia=HOY, cantidad=cantidad, unidad=unidad, kcal=kcal,
                                            origen=origen)], hoy=HOY, texto=nombre, sin_cambios=True, seccion=seccion)


def _abrir(abrir, servidor, oscuro: bool):
    def _tema(pagina):
        if oscuro:
            pagina.add_init_script("try { localStorage.setItem('tridata.tema', 'oscuro'); } catch (e) {}")
    p = abrir(servidor, "/#dia", oscuro=oscuro, antes=_tema)
    if oscuro:
        expect(p.locator("html")).to_have_attribute("data-tema", "oscuro")
    return p


def _ergonomia(p, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 390, f"{pantalla}: horizontal scroll ({ancho}px)"
    pequenos = p.evaluate("""() => [...document.querySelectorAll('#lista-dia button, #lista-dia input')]
      .filter((e) => { const r = e.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && !e.closest('[hidden]'); })
      .filter((e) => e.getBoundingClientRect().height < 44)
      .map((e) => `${e.tagName}.${e.className} ${e.getBoundingClientRect().height}`)""")
    assert pequenos == [], f"{pantalla}: touch targets under 44 px: {pequenos}"


def _nombres(p, seccion: str) -> list[str]:
    return p.locator(f"#lista-dia > .fila[data-seccion='{seccion}'] .que strong").all_text_contents()


@TEMAS
def test_menu_duplicar_y_mover_la_copia(servidor, abrir, capturar, oscuro):  # R2, R3, R5 · R-401, R-402
    _dia(servidor)
    sufijo = "-oscuro" if oscuro else "-claro"
    p = _abrir(abrir, servidor, oscuro)
    expect(p.locator("#total")).to_have_text("1.079 kcal comidas")
    p.locator("#lista-dia .seccion-abrir", has_text="Comida").click()

    # R2: tapping the rice opens its menu with the four options, on top of the card of always
    p.locator("#lista-dia .fila", has_text="Arroz cocido").click()
    ficha = p.locator("#lista-dia .tarjeta")
    menu = ficha.locator(".menu-131")
    expect(menu.locator(".menu-131-titulo")).to_have_text("Arroz cocido")
    expect(menu.locator(".menu-131-resumen")).to_have_text("180 g · 232 kcal · Comida")
    expect(menu.get_by_role("button")).to_have_text(
        ["Cambiar cantidad o nombre", "Duplicar", re.compile(r"^Mover a…"), "Quitar"])
    expect(menu.locator(".op-mover-131 .op-131-pista")).to_have_text("Desayuno · Media mañana · Merienda")
    expect(ficha.get_by_label("Cantidad")).to_be_visible()  # the card of always, as it was
    _ergonomia(p, "menu" + sufijo)
    capturar(p, f"duplicar-menu{sufijo}")

    # «Quitar» asks first, as «Borrar» always did; «No» keeps it
    menu.get_by_role("button", name="Quitar").click()
    expect(ficha).to_contain_text("¿Borrar Arroz cocido?")
    ficha.get_by_role("button", name="No", exact=True).click()

    # R3: «Duplicar» — the copy right under the rice, identical, marked «copia»; the total goes up by 232
    menu.get_by_role("button", name="Duplicar").click()
    expect(p.locator("#total")).to_have_text("1.311 kcal comidas")
    assert _nombres(p, "comida") == ["Arroz cocido", "Arroz cocido", "Lentejas de la abuela", "Pan de molde"]
    filas = p.locator("#lista-dia > .fila[data-seccion='comida']")
    original, copia = filas.nth(0), filas.nth(1)
    expect(copia).to_have_class("fila copia-131")
    expect(copia.locator(".marca-copia-131")).to_have_text("copia")
    expect(copia.locator(".kcal")).to_have_text("232")
    expect(copia.locator(".cant")).to_have_text("180 g")
    expect(original).not_to_have_class("fila copia-131")
    expect(p.locator("#lista-dia .seccion-cab[data-seccion='comida'] .seccion-kcal")).to_have_text("1.011 kcal")
    expect(p.locator("#mensaje")).to_contain_text("Duplicado: Arroz cocido")
    _ergonomia(p, "copia" + sufijo)
    capturar(p, f"duplicar-copia{sufijo}")

    # R5: the copy «Mover a… Cena»: it goes to dinner, the total stays
    copia.click()
    menu = p.locator("#lista-dia .tarjeta .menu-131")
    menu.get_by_role("button", name="Mover a…").click()
    destinos = menu.locator(".destinos-131")
    expect(destinos.get_by_role("button")).to_have_text(
        ["Desayuno", "Media mañana", "Merienda", "Cena", "Nutrición en carrera", "Sin sección"])
    _ergonomia(p, "mover" + sufijo)
    capturar(p, f"duplicar-mover{sufijo}")
    destinos.get_by_role("button", name="Cena", exact=True).click()
    expect(p.locator("#mensaje")).to_contain_text("Movido a Cena: Arroz cocido")
    expect(p.locator("#total")).to_have_text("1.311 kcal comidas")
    assert _nombres(p, "comida") == ["Arroz cocido", "Lentejas de la abuela", "Pan de molde"]
    assert _nombres(p, "cena") == ["Tortilla francesa", "Arroz cocido"]
    expect(p.locator("#lista-dia > .fila[data-seccion='cena']", has_text="Arroz cocido")).to_be_visible()


def test_la_copia_se_arrastra_como_cualquiera(servidor, abrir):  # R3 · R-402: a copy is a food like any other
    _dia(servidor)
    p = _abrir(abrir, servidor, False)
    p.locator("#lista-dia .seccion-abrir", has_text="Cena").click()
    p.locator("#lista-dia .fila", has_text="Tortilla francesa").click()
    p.locator("#lista-dia .tarjeta .menu-131").get_by_role("button", name="Duplicar").click()
    expect(p.locator("#total")).to_have_text("1.379 kcal comidas")
    copia = p.locator("#lista-dia > .fila.copia-131")
    expect(copia).to_have_count(1)
    expect(copia.locator(".asa")).to_be_visible()  # its handle ⠿, to drag it
    # «Cambiar cantidad o nombre» on the copy changes only the copy
    copia.click()
    ficha = p.locator("#lista-dia .tarjeta")
    ficha.locator(".menu-131").get_by_role("button", name="Cambiar cantidad o nombre").click()
    expect(ficha.get_by_label("Cantidad")).to_be_focused()
    ficha.get_by_label("Cantidad").fill("1")
    ficha.get_by_label("kcal").fill("150")
    ficha.get_by_role("button", name="Guardar cambios").click()
    expect(p.locator("#total")).to_have_text("1.229 kcal comidas")
    assert _nombres(p, "cena") == ["Tortilla francesa", "Tortilla francesa"]
