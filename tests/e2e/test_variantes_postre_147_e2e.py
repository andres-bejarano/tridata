"""Unit 147: a variant cannot have «·» in its name (R1, unit: `datos_variante` through `Recetario`), and dropping a
food on the «Postre» header of a section marks it as dessert there (R2), while dropping it on the section's header
only moves it (R3); in a real Chromium at 390 × 844, dragged with the finger.

Uses the `conftest.py` of unit 010 as it is (temporary SQLite, every outside service doubled). Invented data only.
With `TRIDATA_CAPTURAS`, the screenshot of the food under «Postre». Plans: R-340, R-341, R-343 of apuntar-comida.
"""
from __future__ import annotations

from datetime import date

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.nutricion import Alimento  # noqa: E402
from tridata.nutricion.recetas import Recetario  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py
FRASE = "el nombre de la variante no puede llevar «·»: es lo que separa la receta de la variante"


# -- R1 · R-340, R-341: «·» is what separates the recipe from the variant -------------------------------------------

def _receta(db) -> tuple[Recetario, dict]:
    rec = Recetario(db)
    receta = rec.crear_receta({"nombre": "Garbanzos de la abuela", "peso_neto_g": 1000, "ingredientes": [
        {"nombre": "garbanzo cocido de prueba", "cantidad": 1000, "unidad": "g", "kcal": 1260}]}, HOY)
    return rec, receta


@pytest.mark.parametrize("nombre", ["sin · chorizo", "sin·chorizo", "·"])
def test_una_variante_con_punto_medio_no_se_guarda(tmp_path, nombre):  # R1
    rec, receta = _receta(tmp_path / "data.sqlite3")
    with pytest.raises(ValueError) as error:
        rec.crear_variante(receta["id"], {"nombre": nombre, "kcal_100g": 105})
    assert str(error.value) == FRASE
    assert rec.receta(receta["id"])["variantes"] == []


def test_cambiar_el_nombre_de_una_variante_a_uno_con_punto_medio_no_cambia(tmp_path):  # R1
    rec, receta = _receta(tmp_path / "data.sqlite3")
    variante = rec.crear_variante(receta["id"], {"nombre": "sin chorizo", "kcal_100g": 105})
    with pytest.raises(ValueError, match="no puede llevar «·»"):
        rec.cambiar_variante(variante["id"], {"nombre": "sin · chorizo"})
    assert rec.variante(variante["id"])["nombre"] == "sin chorizo"
    assert rec.cambiar_variante(variante["id"], {"kcal_100g": 110})["kcal_100g"] == 110  # without «·», as always


# -- R2, R3 · R-343: dropping on «Postre» marks it; dropping on the section only moves it ---------------------------

def _fila(p, nombre: str):
    return p.locator("#lista-dia .fila[data-seccion]", has=p.locator(".que strong", has_text=nombre))


def _desplegar(p) -> None:
    plegadas = p.locator("#lista-dia .seccion-abrir[aria-expanded='false']")
    for _ in range(plegadas.count()):
        plegadas.first.click()
    expect(plegadas).to_have_count(0)


def _arrastrar(p, nombre: str, destino) -> None:
    """Drags the row `nombre` from its handle ⠿ to `destino` with a finger (as in the E2E of unit 035)."""
    _desplegar(p)
    asa = _fila(p, nombre).locator(".asa")
    asa.scroll_into_view_if_needed()
    a, d = asa.bounding_box(), destino.bounding_box()
    x0, y0 = a["x"] + a["width"] / 2, a["y"] + a["height"] / 2
    x1, y1 = d["x"] + d["width"] / 2, d["y"] + d["height"] / 2
    cdp = p.context.new_cdp_session(p)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": y0}]})
    for i in range(1, 11):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            {"x": x0 + (x1 - x0) * i / 10, "y": y0 + (y1 - y0) * i / 10}]})
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    cdp.detach()


def _dia(servidor) -> dict[str, int]:
    """Dinner: merluza 180 and yogur 77 (dessert); lunch: ensalada 60. Their ids by name."""
    ids = {}
    for nombre, kcal, seccion in (("merluza de prueba", 180, "cena"), ("yogur de prueba", 77, "cena"),
                                  ("ensalada de prueba", 60, "comida")):
        a = servidor.registro.anadir(Alimento(nombre=nombre, dia=HOY, cantidad=100, unidad="g", kcal=kcal), HOY)
        servidor.registro.mover_seccion(a["id"], seccion)
        ids[nombre] = a["id"]
    servidor.registro.marcar_postre(ids["yogur de prueba"], True)
    return ids


def _postres_de_la_cena(p) -> list[str]:
    return p.evaluate("""() => { let dentro = false; const nombres = [];
      for (const n of document.querySelectorAll('#lista-dia > *')) {
        if (n.dataset.seccion !== 'cena') continue;
        if (n.classList.contains('postre-cab')) dentro = true;
        else if (dentro && n.classList.contains('fila')) nombres.push(n.querySelector('.que strong').textContent);
      } return nombres; }""")


def test_soltar_en_postre_de_otra_seccion_lo_mueve_y_lo_marca(servidor, abrir, capturar):  # R2
    ids = _dia(servidor)
    p = abrir(servidor)
    expect(p.locator("#queda-cifra")).not_to_have_text("—")
    cifra = p.locator("#queda-cifra").text_content()
    _desplegar(p)
    _arrastrar(p, "ensalada de prueba", p.locator("#lista-dia .postre-cab[data-seccion='cena']"))
    expect(_fila(p, "ensalada de prueba")).to_have_attribute("data-seccion", "cena")
    a = servidor.registro.alimento(ids["ensalada de prueba"])
    assert (a["seccion"], a["postre"]) == ("cena", True)
    assert _postres_de_la_cena(p) == ["yogur de prueba", "ensalada de prueba"]
    expect(p.locator("#lista-dia .seccion-cab[data-seccion='cena'] .seccion-kcal")).to_have_text("317 kcal")
    expect(p.locator("#queda-cifra")).to_have_text(cifra)  # its kcal do not change
    capturar(p, "147-soltado-en-postre")


def test_soltar_en_postre_de_su_propia_seccion_lo_marca(servidor, abrir):  # R2
    ids = _dia(servidor)
    p = abrir(servidor)
    expect(p.locator("#queda-cifra")).not_to_have_text("—")
    _desplegar(p)
    _arrastrar(p, "merluza de prueba", p.locator("#lista-dia .postre-cab[data-seccion='cena']"))
    expect(p.locator("#lista-dia .postre-cab[data-seccion='cena'] ~ .fila", has_text="merluza")).to_have_count(1)
    assert servidor.registro.alimento(ids["merluza de prueba"])["postre"] is True
    assert sorted(_postres_de_la_cena(p)) == ["merluza de prueba", "yogur de prueba"]


def test_soltar_en_la_cabecera_de_la_seccion_solo_la_cambia(servidor, abrir):  # R3
    ids = _dia(servidor)
    p = abrir(servidor)
    expect(p.locator("#queda-cifra")).not_to_have_text("—")
    _desplegar(p)
    _arrastrar(p, "ensalada de prueba", p.locator("#lista-dia .seccion-cab[data-seccion='cena']"))
    expect(_fila(p, "ensalada de prueba")).to_have_attribute("data-seccion", "cena")
    a = servidor.registro.alimento(ids["ensalada de prueba"])
    assert (a["seccion"], a["postre"]) == ("cena", False)
    assert _postres_de_la_cena(p) == ["yogur de prueba"]
