"""Unit 190: the small pieces every screen used to copy live in ONE place (`static/comun.js`).

R1: no JavaScript of `src/tridata/web/static/` but `comun.js` declares `el` (HTML), `nuevo`, `api`, `ponerMensaje` or
`conSigno` (the ± of a field), and none but `escritorio-grafica.js` declares `texto` (SVG) — the SVG `el` lives there
too. The screens that had a copy import it. It reads the files: no browser.
R3: without the PC `api` gives each screen its own message of before (Hoy and Ajustes «No hay conexión con el PC.
Inténtalo de nuevo.» and their connection notice; Recetas «No hay conexión con el PC: no se ha guardado nada.»). Run
with node when there is one (no browser); the options each screen passes are read from its file.
R4: `el` leaves out a child `null`, `undefined` or `false`.
R5: the offline shell (`sw.js`) keeps `comun.js`.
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

# the pieces and the only file that may declare each one (R1)
DUENO = {"el": "comun.js", "nuevo": "comun.js", "api": "comun.js", "ponerMensaje": "comun.js",
         "conSigno": "comun.js", "texto": "escritorio-grafica.js"}
# escritorio-grafica.js declares its own `el`, the SVG one (`texto` is built on it): that one is not a copy
PERMITIDO = {("escritorio-grafica.js", "el")}
# the screens that had a copy before this unit (measured on master 11468c5) and what they take from comun.js now
IMPORTAN = {
    "app.js": {"el", "api", "ponerMensaje", "conSigno"}, "ajustes.js": {"el", "api", "ponerMensaje", "conSigno"},
    "recetas.js": {"el", "api", "ponerMensaje"}, "balance.js": {"el"}, "buscador.js": {"el"}, "cafeina.js": {"el"},
    "fitness.js": {"el"}, "fuerza.js": {"el"}, "peso.js": {"el"}, "plan.js": {"el"}, "suplementacion.js": {"el"},
    "escritorio.js": {"nuevo"}, "escritorio-fuerza.js": {"nuevo"}, "escritorio-nutricion.js": {"nuevo"},
    "escritorio-prediccion.js": {"nuevo"}, "escritorio-tendencias.js": {"nuevo"},
}
DE_GRAFICA = ["escritorio-nutricion.js", "escritorio-prediccion.js", "escritorio-tendencias.js"]  # import `texto`


def _declara(texto: str, nombre: str) -> bool:
    """Whether the JavaScript declares a function `nombre` (any indentation, `export` / `async` or not)."""
    return re.search(rf"^\s*(?:export\s+)?(?:async\s+)?function\s+{re.escape(nombre)}\s*\(", texto, re.M) is not None


def _importa(texto: str, modulo: str) -> set[str]:
    """The names a file takes from `./<modulo>` (the original name when it is renamed with `as`)."""
    nombres: set[str] = set()
    for m in re.finditer(r"import\s*\{([^}]*)\}\s*from\s*[\"']\./" + re.escape(modulo) + r"[\"']", texto):
        nombres |= {n.split(" as ")[0].strip() for n in m.group(1).split(",") if n.strip()}
    return nombres


def _infractores(ruta: Path) -> list[str]:
    texto = ruta.read_text(encoding="utf-8")
    return [f"{ruta.name}: function {n}(" for n, dueno in DUENO.items()
            if ruta.name != dueno and (ruta.name, n) not in PERMITIDO and _declara(texto, n)]


# R1 ---------------------------------------------------------------------------------------------
def test_r1_cada_pieza_en_un_solo_sitio():  # R1
    js = sorted(ESTATICOS.glob("*.js"))
    assert len(js) > 10, "the static JavaScript is where this test expects it"
    infractores = [i for p in js for i in _infractores(p)]
    assert infractores == [], f"R1: copia de una pieza común fuera de su sitio: {infractores}"


def test_r1_comun_js_exporta_las_piezas():  # R1
    assert COMUN.exists(), "R1: static/comun.js no existe"
    texto = COMUN.read_text(encoding="utf-8")
    for nombre in ("el", "nuevo", "api", "ponerMensaje", "conSigno"):
        assert re.search(rf"^export\s+(?:async\s+)?function\s+{nombre}\s*\(", texto, re.M), f"R1: comun.js no exporta {nombre}"
    assert "document.getElementById" not in texto and "querySelector" not in texto, "R1: comun.js no busca nodos propios"
    grafica = (ESTATICOS / "escritorio-grafica.js").read_text(encoding="utf-8")
    assert re.search(r"^export\s+function\s+texto\s*\(", grafica, re.M), "R1: escritorio-grafica.js no exporta texto"


def test_r1_las_pantallas_importan():  # R1
    faltan = []
    for nombre, piezas in IMPORTAN.items():
        texto = (ESTATICOS / nombre).read_text(encoding="utf-8")
        if not piezas <= _importa(texto, "comun.js"):
            faltan.append(f"{nombre}: {sorted(piezas - _importa(texto, 'comun.js'))}")
    for nombre in DE_GRAFICA:
        if "texto" not in _importa((ESTATICOS / nombre).read_text(encoding="utf-8"), "escritorio-grafica.js"):
            faltan.append(f"{nombre}: texto de escritorio-grafica.js")
    assert faltan == [], f"R1: pantallas que no importan sus piezas: {faltan}"


def test_r1_el_guardian_muerde(tmp_path):  # R1: the guard sees a copy pasted back in, in any of its forms
    for muestra in ("function el(etiqueta, props = {}, ...hijos) {}", "  function nuevo(e, c, t) {}",
                    "async function api(ruta, cuerpo) {}", "export function ponerMensaje(n, t) {}",
                    "function conSigno(entrada) {}", "function texto(padre, x, y, contenido) {}"):
        ruta = tmp_path / "peso.js"
        ruta.write_text(muestra, encoding="utf-8")
        assert _infractores(ruta), f"the guard misses: {muestra}"
    ruta = tmp_path / "fitness.js"
    ruta.write_text("const conSigno = (n) => n;  // another thing: a number with its sign\nconst texto = 'a';",
                    encoding="utf-8")
    assert _infractores(ruta) == [], "a variable or another helper with the same name is not a copy"
    assert _importa('import { el, api as apiComun } from "./comun.js";', "comun.js") == {"el", "api"}


# R3 · R4 (node, no browser) ---------------------------------------------------------------------
# a document just big enough for `el`: what each node got appended
DOCUMENTO = """
globalThis.document = { createElement: (etiqueta) => ({ etiqueta, hijos: [], append(...h) { this.hijos.push(...h); } }) };
"""


def _node(codigo: str) -> dict:
    node = shutil.which("node")
    if node is None:
        pytest.skip("sin node en esta máquina: R3/R4 se comprueban en los E2E de las pantallas")
    programa = DOCUMENTO + f'const c = await import({json.dumps(COMUN.as_uri())});\n' + codigo
    r = subprocess.run([node, "--input-type=module", "-e", programa],  # noqa: S603 - our own code, node of PATH
                       capture_output=True, text=True, timeout=30, check=False)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_r3_api_sin_conexion_da_el_mensaje_de_cada_pantalla():  # R3
    salida = _node("""
globalThis.fetch = async () => { throw new TypeError("Failed to fetch"); };
const avisos = [];
const hoy = await c.api("/api/dia", undefined, { alConectar: (hay) => avisos.push(hay) });
const recetas = await c.api("/api/recetas", { a: 1 }, { sinConexion: "No hay conexión con el PC: no se ha guardado nada." });
console.log(JSON.stringify({ hoy, recetas, avisos }));
""")
    assert salida["hoy"] == {"ok": False, "estado": 0,
                             "datos": {"error": "No hay conexión con el PC. Inténtalo de nuevo."}}
    assert salida["avisos"] == [False], "R3: el aviso de conexión se entera de que no hay PC"
    assert salida["recetas"]["datos"] == {"error": "No hay conexión con el PC: no se ha guardado nada."}


def test_r3_api_con_conexion_avisa_y_devuelve_lo_de_siempre():  # R3: and the notice goes back on with the PC
    salida = _node("""
const pedidos = [];
let respuesta = { ok: false, status: 409, json: async () => ({ error: "falta el basal" }) };
globalThis.fetch = async (ruta, opciones) => { pedidos.push([ruta, opciones]); return respuesta; };
const avisos = [];
const conError = await c.api("/api/dia", { x: 1 }, { alConectar: (hay) => avisos.push(hay) });
respuesta = { ok: false, status: 502, json: async () => { throw new SyntaxError("html"); } };
const proxy = await c.api("/api/dia", undefined, { alConectar: (hay) => avisos.push(hay) });
console.log(JSON.stringify({ conError, proxy, avisos, pedidos }));
""")
    assert salida["conError"] == {"ok": False, "estado": 409, "datos": {"error": "falta el basal"}}
    assert salida["proxy"] == {"ok": False, "estado": 502, "datos": {}}
    assert salida["avisos"] == [True, False], "a server answer is the PC; a proxy page without JSON is not"
    assert salida["pedidos"][0][1] == {"method": "POST", "headers": {"Content-Type": "application/json"},
                                       "body": '{"x":1}'}
    assert salida["pedidos"][1][1] == {}


def test_r3_cada_pantalla_pasa_su_mensaje_y_su_aviso():  # R3: what each screen gives `api`
    recetas = (ESTATICOS / "recetas.js").read_text(encoding="utf-8")
    assert 'const SIN_PC = "No hay conexión con el PC: no se ha guardado nada.";' in recetas
    assert re.search(r"sinConexion:\s*SIN_PC", recetas), "R3: Recetas mantiene su mensaje sin PC"
    for nombre in ("app.js", "ajustes.js"):
        texto = (ESTATICOS / nombre).read_text(encoding="utf-8")
        assert re.search(r"alConectar:\s*ponerConexion", texto), f"R3: {nombre} pierde su aviso de conexión"
        assert "sinConexion" not in texto, f"R3: {nombre} usa el mensaje de siempre"


def test_r4_el_ignora_null_undefined_y_false():  # R4
    salida = _node("""
const nodo = c.el("p", { className: "x" }, "a", null, undefined, false, 0, "", "b");
console.log(JSON.stringify({ hijos: nodo.hijos, clase: nodo.className, etiqueta: nodo.etiqueta }));
""")
    assert salida == {"hijos": ["a", 0, "", "b"], "clase": "x", "etiqueta": "p"}


# R5 ---------------------------------------------------------------------------------------------
def test_r5_el_cascaron_guarda_comun_js():  # R5
    sw = (ESTATICOS / "sw.js").read_text(encoding="utf-8")
    assert '"/static/comun.js"' in sw, "R5: sw.js no guarda comun.js para abrir sin red"
