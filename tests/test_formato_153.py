"""Unit 153: dates and numbers are given their language in ONE place (`static/formato.js`).

R1: no JavaScript of `src/tridata/web/static/` but `formato.js` builds its own `Intl` formatter, names
"es-ES", calls `toLocaleString`, writes a list of Spanish day or month names, or fixes a decimal comma /
a thousands point by hand with `.replace(".", …)`. It reads the files: no browser.
R5: every browser of `tests/e2e/` declares the language of the tests (`LOCALE_E2E` or "es-ES"), so a new
test cannot forget it; the one exception is the test of R3, which opens the app in English on purpose.
"""
from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ESTATICOS = RAIZ / "src" / "tridata" / "web" / "static"
E2E = RAIZ / "tests" / "e2e"

# what only formato.js may write (R1)
PROHIBIDO = {
    '"es-ES"': re.compile(r"""["']es-ES["']"""),
    "new Intl.NumberFormat": re.compile(r"new\s+Intl\.NumberFormat"),
    "new Intl.DateTimeFormat": re.compile(r"new\s+Intl\.DateTimeFormat"),
    "toLocaleString(": re.compile(r"\.toLocale(?:Date|Time)?String\("),
    '.replace(".", ",") / .replace(".", "")': re.compile(r"""\.replace\(\s*["']\.["']\s*,\s*["'],?["']\s*\)"""),
    '.replace(/\\./g, "")': re.compile(r"""\.replace\(\s*/\\\./g\s*,\s*["']["']\s*\)"""),
    '["L", "M", "X", …]': re.compile(r"""["']L["']\s*,\s*["']M["']\s*,\s*["']X["']"""),
}
NOMBRES = ["enero", "febrero", "marzo", "abril", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre",
           "diciembre", "ene", "feb", "abr", "ago", "sep", "sept", "dic",
           "domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado",
           "dom", "lun", "mié", "jue", "vie", "sáb"]
NOMBRE = re.compile(r"""["'](""" + "|".join(NOMBRES) + r""")["']""", re.IGNORECASE)


def _infractores(ruta: Path) -> list[str]:
    texto = ruta.read_text(encoding="utf-8")
    fuera = [f"{ruta.name}: {que}" for que, patron in PROHIBIDO.items() if patron.search(texto)]
    # a literal list of day or month names: two or more names in the same line (a lone word in a
    # sentence is not a list)
    for n, linea in enumerate(texto.splitlines(), 1):
        if len(NOMBRE.findall(linea)) >= 2:
            fuera.append(f"{ruta.name}:{n}: lista de días o meses")
    return fuera


def test_r1_el_idioma_solo_en_formato_js():  # R1
    js = sorted(p for p in ESTATICOS.glob("*.js") if p.name != "formato.js")
    assert js, "the static JavaScript is where this test expects it"
    infractores = [i for p in js for i in _infractores(p)]
    assert infractores == [], f"R1: formato de idioma fuera de formato.js: {infractores}"


def test_r1_formato_js_existe_y_declara_el_idioma_una_vez():  # R1
    texto = (ESTATICOS / "formato.js").read_text(encoding="utf-8")
    assert len(re.findall(r"""["']es-ES["']""", texto)) == 1, "R1: «es-ES» declared once, in formato.js"
    assert re.search(r"""IDIOMA_POR_DEFECTO\s*=\s*["']es["']""", texto)


def test_r1_el_guardian_muerde():  # R1: the guard itself sees each kind of offence
    muestras = ['const n = new Intl.NumberFormat("es-ES", {});', 'x.toLocaleString("es-ES")',
                'String(n).replace(".", ",")', 's.replace(".", "")', 's.replace(/\\./g, "")',
                'const L = ["L", "M", "X", "J"];', 'const M = ["ene", "feb"];', 'const D = ["Lun", "Mar", "Mié"];']
    for m in muestras:
        tmp = Path(__file__).with_name("_muestra_153.js")
        try:
            tmp.write_text(m, encoding="utf-8")
            assert _infractores(tmp), f"the guard misses: {m}"
        finally:
            tmp.unlink(missing_ok=True)


# R5 ---------------------------------------------------------------------------------------------
EXCEPCION_R3 = "test_formato_153_e2e.py"  # opens the app with locale="en-US" on purpose (R3)


def _llamadas_new_context(texto: str) -> list[str]:
    """The text of each `new_context(...)` call, balanced parentheses."""
    llamadas = []
    for m in re.finditer(r"new_context\(", texto):
        nivel, i = 1, m.end()
        while nivel and i < len(texto):
            nivel += {"(": 1, ")": -1}.get(texto[i], 0)
            i += 1
        llamadas.append(texto[m.end():i - 1])
    return llamadas


def test_r5_conftest_declara_el_idioma_en_una_constante():  # R5
    texto = (E2E / "conftest.py").read_text(encoding="utf-8")
    assert re.search(r"""^LOCALE_E2E\s*=\s*["']es-ES["']""", texto, re.M), "R5: LOCALE_E2E = \"es-ES\""
    assert all("locale=LOCALE_E2E" in c for c in _llamadas_new_context(texto)), "R5: abrir uses LOCALE_E2E"


def test_r5_todo_navegador_de_e2e_lleva_el_idioma():  # R5
    sin_idioma = []
    for ruta in sorted(E2E.glob("*.py")):
        if ruta.name == EXCEPCION_R3:
            continue
        for n, llamada in enumerate(_llamadas_new_context(ruta.read_text(encoding="utf-8")), 1):
            if not re.search(r"""locale\s*=\s*(LOCALE_E2E\b|["']es-ES["'])""", llamada):
                sin_idioma.append(f"{ruta.name} (new_context nº {n})")
    assert sin_idioma == [], f"R5: navegadores de E2E sin locale es-ES / LOCALE_E2E: {sin_idioma}"


def test_r5_el_guardian_muerde():  # R5: a browser without a locale is seen
    assert _llamadas_new_context('navegador.new_context(viewport={"width": 1}, locale="en-US")') == [
        'viewport={"width": 1}, locale="en-US"']
    llamada = _llamadas_new_context("navegador.new_context(viewport={'width': 1})")[0]
    assert not re.search(r"""locale\s*=\s*(LOCALE_E2E\b|["']es-ES["'])""", llamada)
