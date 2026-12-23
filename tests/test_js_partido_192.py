"""Unit 192: the long functions of the desktop charts and of the recipe card, split into short ones with a name.

R1: in `escritorio-grafica.js` and `recetas.js` nothing declared at the top level is longer than 90 lines: a function
(`export` / `async` or not), and also a `const x = (…) => {` or an object, so the long one cannot hide there.
R2: `pedir(url)` and the SVG maker (`svg`) that the Plan and the desktop charts use live only in `static/comun.js`.
R5: `pedir` throws the text the server gives or, without one, «Error 500» (run with node when there is one).
It reads the files: no browser.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
ESTATICOS = RAIZ / "src" / "tridata" / "web" / "static"
COMUN = ESTATICOS / "comun.js"
PARTIDOS = ("escritorio-grafica.js", "recetas.js")
MAXIMO = 90


def _piezas(texto: str) -> list[tuple[str, int]]:
    """Each top-level statement, `(its first line, how many lines it takes)`. The code of `static/` is indented, so a
    statement starts at a line with code in column 0 and reaches its last line before the next one (a line that only
    closes, `}` or `} = {}) {`, goes on with it; the comments and blank lines in between are nobody's)."""
    piezas: list[tuple[str, int]] = []
    inicio, fin, nombre = 0, 0, ""
    en_comentario = False
    for i, linea in enumerate(texto.splitlines(), start=1):
        if en_comentario or linea.startswith("/*"):
            en_comentario = "*/" not in linea
            continue
        if not linea.strip() or linea.startswith("//"):
            continue
        if linea[0] not in " \t})]":
            if nombre:
                piezas.append((nombre, fin - inicio + 1))
            inicio, nombre = i, linea.strip()
        fin = i
    if nombre:
        piezas.append((nombre, fin - inicio + 1))
    return piezas


def _largas(texto: str) -> list[str]:
    return [f"{nombre[:70]} ({lineas} líneas)" for nombre, lineas in _piezas(texto) if lineas > MAXIMO]


def _importa(texto: str, modulo: str) -> set[str]:
    """The names a file takes from `./<modulo>` (the original name when it is renamed with `as`)."""
    nombres: set[str] = set()
    for m in re.finditer(r"import\s*\{([^}]*)\}\s*from\s*[\"']\./" + re.escape(modulo) + r"[\"']", texto):
        nombres |= {n.split(" as ")[0].strip() for n in m.group(1).split(",") if n.strip()}
    return nombres


def _leer(nombre: str) -> str:
    return (ESTATICOS / nombre).read_text(encoding="utf-8")


# R1 ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nombre", PARTIDOS)
def test_r1_ninguna_funcion_larga(nombre):  # R1
    texto = _leer(nombre)
    assert len(_piezas(texto)) > 10, "R1: the guard no longer understands this file"
    assert _largas(texto) == [], f"R1: funciones de más de {MAXIMO} líneas en {nombre}: {_largas(texto)}"


@pytest.mark.parametrize("abre, cierra", [
    ("function f(a) {", "}"), ("export function f(a) {", "}"), ("async function f(a) {", "}"),
    ("export async function f(a, {\n  b = 1,\n} = {}) {", "}"), ("const f = (a) => {", "};"),
    ("export const f = async (a) => {", "};"), ("const f = function (a) {", "};"), ("const o = {\n  f() {", "  },\n};"),
])
def test_r1_el_guardian_muerde(abre, cierra):  # R1: in every form a long function can take
    def pieza(total: int) -> str:
        relleno = total - len(abre.splitlines()) - len(cierra.splitlines())
        # a blank line and comments inside count; the comment between two functions does not
        return "\n".join(["const antes = 1;", "// about f", abre, "", "  // why", *["  x();"] * (relleno - 2), cierra,
                          "", "// about g", "function g() {}"])
    assert _largas(pieza(MAXIMO)) == []
    assert len(_largas(pieza(MAXIMO + 1))) == 1, f"the guard misses: {abre}"


# R2 ---------------------------------------------------------------------------------------------
def test_r2_pedir_solo_en_comun():  # R2 (`pedir(ruta, cuerpo)` of balance.js is another one)
    declara = re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+pedir\s*\(\s*url\s*\)"
                         r"|^\s*(?:export\s+)?(?:const|let)\s+pedir\s*=", re.M)
    assert [p.name for p in sorted(ESTATICOS.glob("*.js")) if declara.search(p.read_text(encoding="utf-8"))] == ["comun.js"]
    for nombre in ("escritorio.js", "escritorio-fuerza.js"):
        assert "pedir" in _importa(_leer(nombre), "comun.js"), f"R2: {nombre} no importa pedir de comun.js"


def test_r2_svg_solo_en_comun():  # R2 (balance.js, peso.js and fuerza-grafica.js have others, with other signatures)
    assert re.search(r"^export\s+function\s+svg\s*\(", _leer("comun.js"), re.M), "R2: comun.js no exporta svg"
    assert "svg" in _importa(_leer("plan.js"), "comun.js"), "R2: plan.js no importa svg de comun.js"
    assert "svg" in _importa(_leer("escritorio-grafica.js"), "comun.js"), "R2: la gráfica no usa el svg de comun.js"
    copias = [n for n in ("plan.js", *(p.name for p in sorted(ESTATICOS.glob("escritorio*.js"))))
              if "createElementNS" in _leer(n)]
    assert copias == [], f"R2: crean SVG por su cuenta: {copias}"


# R5 (node, no browser) --------------------------------------------------------------------------
def test_r5_pedir_da_el_error_del_servidor():  # R5
    node = shutil.which("node")
    if node is None:
        pytest.skip("sin node en esta máquina: R5 lo cubren los E2E del escritorio")
    programa = f"const c = await import({json.dumps(COMUN.as_uri())});" + """
const pedidos = [];
let respuesta;
globalThis.fetch = async (url, opciones) => { pedidos.push([url, opciones]); return respuesta; };
const pide = async (r) => { respuesta = r; try { return await c.pedir("/api/x"); } catch (e) { return `! ${e.message}`; } };
const sinJson = async () => { throw new SyntaxError("html"); };
console.log(JSON.stringify({
  bien: await pide({ ok: true, status: 200, json: async () => ({ a: 1 }) }),
  texto: await pide({ ok: false, status: 409, json: async () => ({ error: "Faltan las zonas." }) }),
  roto: await pide({ ok: false, status: 500, json: sinJson }),
  pedido: pedidos[0],
}));
"""
    r = subprocess.run([node, "--input-type=module", "-e", programa],  # noqa: S603 - our own code, node of PATH
                       capture_output=True, text=True, timeout=30, check=False)
    assert r.returncode == 0, f"R5: {r.stderr}"
    assert json.loads(r.stdout) == {"bien": {"a": 1}, "texto": "! Faltan las zonas.", "roto": "! Error 500",
                                    "pedido": ["/api/x", {"headers": {"Accept": "application/json"}}]}
