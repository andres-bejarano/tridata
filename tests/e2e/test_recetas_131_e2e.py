"""Unit 131 (REC-66 of `ver-dia-movil`, R-399) in a real Chromium at 390 × 844, light and dark: Nutrición › Recetas
with the look of `Recetas.dc.html`.

- R1 (R-399, C-502): a search box that filters recipes, ingredients, tares and commons at once; filters with how many
  there are; the recipes as cards in two columns (initials with colour, name, kcal in big per 100 g or of the whole
  recipe when it is provisional, «definitiva» / «provisional»). Opening one: its head, the portions, the grams and
  «Apuntar en hoy», as before.
- R5: a search without results says «Nada con «…»».

Every value is invented.
"""
from __future__ import annotations

from datetime import date

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.nutricion.comunes import COMUNES  # noqa: E402
from tridata.nutricion.recetas import Recetario  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py

TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])


def _linea(nombre: str, gramos: float) -> dict:
    return {"nombre": nombre, "cantidad": gramos, "unidad": "g", "kcal": 1, "guardado": nombre}


def _recetario(servidor) -> None:
    rec = Recetario(servidor.db)
    for nombre, kcal in (("lenteja pardina de prueba", 330), ("chorizo de prueba", 380), ("arroz de prueba", 350),
                         ("queso de prueba", 300)):
        rec.crear_fijo({"nombre": nombre, "kcal": kcal, "por": "100g"})
    rec.crear_fijo({"nombre": "Lentejas cocidas bote", "kcal": 90, "por": "100g"})
    rec.crear_olla({"nombre": "Olla grande", "tara_g": 1450})
    rec.crear_receta({"nombre": "Lentejas de la abuela", "peso_neto_g": 2340, "ingredientes": [
        _linea("lenteja pardina de prueba", 400), _linea("chorizo de prueba", 100)]}, HOY)
    rec.crear_receta({"nombre": "Arroz al horno", "peso_neto_g": 1800, "ingredientes": [
        _linea("arroz de prueba", 400)]}, HOY)
    rec.crear_receta({"nombre": "Tarta de queso", "ingredientes": [_linea("queso de prueba", 600)]}, HOY)
    rec.cargar_comunes(COMUNES)


def _abrir(abrir, servidor, oscuro: bool):
    def _tema(pagina):
        if oscuro:
            pagina.add_init_script("try { localStorage.setItem('tridata.tema', 'oscuro'); } catch (e) {}")
    p = abrir(servidor, "/#recetas", oscuro=oscuro, antes=_tema)
    if oscuro:
        expect(p.locator("html")).to_have_attribute("data-tema", "oscuro")
    expect(p.locator("#apartado-recetas .elemento").first).to_be_visible()
    return p


def _ergonomia(p, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 390, f"{pantalla}: horizontal scroll ({ancho}px)"
    pequenos = p.evaluate("""() => [...document.querySelectorAll(
        '#recetas button, #recetas input, #recetas select, #recetas .elemento')]
      .filter((e) => { const r = e.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && !e.closest('[hidden]'); })
      .filter((e) => e.getBoundingClientRect().height < 44)
      .map((e) => `${e.tagName}.${e.className} ${e.getBoundingClientRect().height}`)""")
    assert pequenos == [], f"{pantalla}: touch targets under 44 px: {pequenos}"


def _visibles(locator) -> list[str]:
    return [t.strip() for t in locator.evaluate_all(
        "ns => ns.filter((n) => n.offsetParent !== null).map((n) => n.querySelector('strong').textContent)")]


@TEMAS
def test_tarjetas_en_dos_columnas_y_filtros_con_cuantas(servidor, abrir, capturar, oscuro):  # R1 · R-399, C-502
    _recetario(servidor)
    sufijo = "-oscuro" if oscuro else "-claro"
    p = _abrir(abrir, servidor, oscuro)

    buscar = p.get_by_role("searchbox", name="Buscar receta o ingrediente")
    expect(buscar).to_be_visible()
    filtros = p.locator("#recetas .filtros-131")
    expect(filtros.get_by_role("button")).to_have_text(
        ["Recetas 3", "Ingredientes 5", "Taras 1", f"Comunes {len(COMUNES)}"])

    tarjetas = p.locator("#apartado-recetas .elemento.receta-131")
    expect(tarjetas).to_have_count(3)
    lentejas = tarjetas.filter(has_text="Lentejas de la abuela")
    expect(lentejas.locator(".ini-131")).to_have_text("Le")
    expect(lentejas.locator(".chip-131")).to_have_text("definitiva")
    expect(lentejas.locator(".kcal-131")).to_contain_text("kcal/100 g")
    tarta = tarjetas.filter(has_text="Tarta de queso")
    expect(tarta.locator(".chip-131")).to_have_text("provisional")
    expect(tarta.locator(".kcal-131")).to_have_text("1.800 kcal entera")
    # two columns: the first two side by side, each about half the width
    a, b = tarjetas.nth(0).bounding_box(), tarjetas.nth(1).bounding_box()
    assert abs(a["y"] - b["y"]) < 2 and b["x"] > a["x"] + a["width"] - 1, (a, b)
    assert a["width"] < 190 and b["width"] < 190
    # the big figure is in the condensed letter of the figures
    letra = lentejas.locator(".kcal-131 .num-131").evaluate("e => getComputedStyle(e).fontFamily")
    assert "Barlow Condensed" in letra
    _ergonomia(p, "recetas" + sufijo)
    capturar(p, f"recetas-tarjetas{sufijo}")

    # a filter shows only its group; tapping it again shows everything
    filtros.get_by_role("button", name="Taras 1").click()
    expect(filtros.get_by_role("button", name="Taras 1")).to_have_attribute("aria-pressed", "true")
    expect(p.locator("#apartado-taras")).to_be_visible()
    expect(p.locator("#apartado-recetas")).to_be_hidden()
    expect(p.locator("#apartado-fijos")).to_be_hidden()
    filtros.get_by_role("button", name="Taras 1").click()
    expect(p.locator("#apartado-recetas")).to_be_visible()
    expect(p.locator("#apartado-fijos")).to_be_visible()


@TEMAS
def test_buscador_filtra_todo_a_la_vez(servidor, abrir, capturar, oscuro):  # R1, R5 · R-399
    _recetario(servidor)
    sufijo = "-oscuro" if oscuro else "-claro"
    p = _abrir(abrir, servidor, oscuro)
    buscar = p.get_by_role("searchbox", name="Buscar receta o ingrediente")

    buscar.fill("lent")
    assert _visibles(p.locator("#apartado-recetas .elemento")) == ["Lentejas de la abuela"]
    assert _visibles(p.locator("#apartado-fijos > .elementos > .elemento")) == [
        "lenteja pardina de prueba", "Lentejas cocidas bote"]  # his own; the commons «Lentejas …» too, in their group
    assert "Lentejas cocidas" in " ".join(_visibles(p.locator("#apartado-fijos details.comunes .elemento")))
    expect(p.locator("#apartado-taras")).to_be_hidden()
    filtros = p.locator("#recetas .filtros-131")
    con_lent = sum("lent" in c["nombre"].lower() or any("lent" in x.lower() for x in c.get("alias", []))
                   for c in COMUNES)
    expect(filtros.get_by_role("button")).to_have_text(["Recetas 1", "Ingredientes 2", "Taras 0", f"Comunes {con_lent}"])
    _ergonomia(p, "recetas-buscar" + sufijo)
    capturar(p, f"recetas-buscar-lent{sufijo}")

    # without accents and in capitals it finds the same; a common food is found too and its group opens
    buscar.fill("PLATANO")
    expect(p.locator("#apartado-fijos details.comunes")).to_have_attribute("open", "")
    assert "Plátano" in " ".join(_visibles(p.locator("#apartado-fijos details.comunes .elemento")))
    expect(p.locator("#apartado-recetas")).to_be_hidden()

    buscar.fill("olla")
    assert _visibles(p.locator("#apartado-taras .elemento")) == ["Olla grande"]

    buscar.fill("xyzzy")
    expect(p.locator("#recetas .nada-131")).to_have_text("Nada con «xyzzy»")
    for apartado in ("recetas", "taras", "fijos"):
        expect(p.locator(f"#apartado-{apartado}")).to_be_hidden()
    capturar(p, f"recetas-buscar-nada{sufijo}")

    buscar.fill("")
    expect(p.locator("#recetas .nada-131")).to_be_hidden()
    expect(p.locator("#apartado-recetas .elemento.receta-131")).to_have_count(3)


@TEMAS
def test_abrir_una_receta_sigue_apuntando_en_hoy(servidor, abrir, capturar, oscuro, ir_a):  # R1 · R-399
    _recetario(servidor)
    sufijo = "-oscuro" if oscuro else "-claro"
    p = _abrir(abrir, servidor, oscuro)
    p.locator("#apartado-recetas .elemento", has_text="Lentejas de la abuela").click()
    ficha = p.locator("#apartado-recetas .ficha")
    cabeza = ficha.locator(".cab-receta-131")
    expect(cabeza).to_contain_text("Lentejas de la abuela")
    expect(cabeza.locator(".ini-131")).to_have_text("Le")
    expect(cabeza).to_contain_text("kcal/100 g")
    # the card takes the whole row of the grid
    caja = ficha.bounding_box()
    assert caja["width"] > 300, caja
    calc = ficha.locator(".calculadora")
    for porcion in ("Entera", "½", "⅓", "¼"):
        expect(calc.get_by_role("button", name=porcion, exact=True)).to_be_visible()
    calc.get_by_label("¿Cuánto has cogido? (g)").fill("300")
    _ergonomia(p, "receta-abierta" + sufijo)
    capturar(p, f"recetas-abierta{sufijo}")
    calc.get_by_role("button", name="Apuntar en hoy").click()
    expect(p.locator("#recetas-mensaje")).to_contain_text("Apuntado en hoy: Lentejas de la abuela, 300 g")
    ir_a(p, "dia")
    expect(p.locator("#lista-dia .fila", has_text="Lentejas de la abuela")).to_have_count(1)
