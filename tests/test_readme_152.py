"""Unit 152: a shorter README, Fitness by zones, the desktop version and each README in its own language.

R1 · At the top of both READMEs, the desktop screenshot (`docs/screenshots/desktop.png`, a wide 1440 px page); the
     gallery's `fitness.png` is «Tus semanas» in hours by zones. Both made by `scripts/capturas_readme.py`.
R2 · Each README has at most 170 lines; both have the same sections in the same order; what was there (install by
     hand, Tailscale, Google Calendar, apps with MCP, the team's tools, commands, development, privacy, license) is
     still there, the long parts folded in `<details>`.
R3 · No Spanish in the English README outside proper names and commands, and no English sentences in the Spanish
     one; one single sentence of the English says the app speaks Spanish for now.
R4 · The new screenshots weigh < 400 KB; no home path of anyone in the READMEs nor in the script.
"""
from __future__ import annotations

import re
import struct
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
README_EN = RAIZ / "README.md"
README_ES = RAIZ / "README.es.md"
SCRIPT = RAIZ / "scripts" / "capturas_readme.py"
CAPTURAS = RAIZ / "docs" / "screenshots"
LIMITE = 400 * 1024
MAX_LINEAS = 170
READMES = pytest.mark.parametrize("readme", [README_EN, README_ES], ids=["en", "es"])

# the sections, in this order, in each language
SECCIONES = (
    ("What it is", "Qué es"),
    ("Screenshots", "Capturas"),
    ("Is it for me?", "¿Es para mí?"),
    ("Install", "Instalación"),
    ("Use it with your AI", "Úsalo con tu IA"),
    ("What's in the app", "Qué hay en la app"),
    ("Privacy", "Privacidad"),
    ("Roadmap", "Lo que viene"),
    ("License", "Licencia"),
)
# the folded blocks: (English summary, Spanish summary, what must be inside both)
PLEGADOS = (
    ("Install by hand", "Instalar a mano", ("instalar.py comprobar", "instalar.py entorno", "GARMIN_EMAIL",
                                            "TRIDATA_DOCS", "sync --since", "instalar.py servicios",
                                            "--reemplazar", "daily_update.sh", "127.0.0.1:8765")),
    ("Tailscale", "Tailscale", ("tailscale serve --bg 8765", "Safari", "Chrome")),
    ("Google Calendar", "Google Calendar", ("console.cloud.google.com", "TRIDATA_GOOGLE_CLIENTE",
                                            "google-token.json", "7")),
    ("MCP", "MCP", ("claude mcp add", "claude_desktop_config.json", "Secure MCP Tunnel", "gemini mcp add",
                    "MCP: Add Server", "instalar.py mcp")),
    ("Your team", "Tu equipo", ("~/coach", "AGENTS.md", "@AGENTS.md", "Remote Control", "get_contexto",
                                "hacer_cambio", "guardar_transcripcion")),
    ("Commands", "Comandos", ("tridata web", "tridata sync", "tridata backup", "export-*", "tridata show-laps",
                              "tridata comprobar-privados", "tridata-mcp")),
    ("Development", "Para desarrollar", ("scripts/check.sh", "tests/e2e", "capturas_readme.py", "mcp_server.py")),
)
# words of the app's Spanish UI (and of the old Spanish team example) that must not be in the English README
CASTELLANO = ("Ajustes", "Hoy", "Nutrición", "Conectar", "Desconectar", "sin conectar", "Lo que ha hecho",
              "Tus semanas", "Tu forma", "Mi equipo", "Entrenador", "Nutricionista", "Fisio", "Sobre mí",
              "Respuestas", "según", "Aquí", "que", "con", "las", "los", "del", "para", "una", "tu", "mi",
              "Prueba", "Desarrollo", "Biblioteca", "«", "»")
# plain English words that do not belong in a Spanish sentence
INGLES = ("the", "and", "your", "you", "with", "is", "it", "of", "for", "by hand", "Highlights", "Screenshots")


def _texto(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def _prosa(texto: str) -> str:
    """The text a person reads as prose: without the language switch (line 1), fenced code, inline code, URLs and
    HTML attributes that are paths."""
    texto = "\n".join(texto.splitlines()[1:])
    texto = re.sub(r"```.*?```", " ", texto, flags=re.S)
    texto = re.sub(r"`[^`]*`", " ", texto)
    texto = re.sub(r"<https?://[^>]+>|\(https?://[^)]+\)|https?://\S+", " ", texto)
    texto = re.sub(r'\b(?:src|href|width|align)="[^"]*"', " ", texto)
    texto = re.sub(r"\]\([^)]*\)", "]", texto)  # relative link targets
    return texto


def _forma(texto: str) -> list[str]:
    """The shape of a README: each `##`/`###` heading and each `<details>`, in order."""
    return re.findall(r"^#{2,3} |<details>", texto, flags=re.M)


def _plegados(texto: str) -> list[tuple[str, str]]:
    """`(summary, body)` of each `<details>` block."""
    return [(m.group(1), m.group(2)) for m in
            re.finditer(r"<details>\s*<summary>(.*?)</summary>(.*?)</details>", texto, flags=re.S)]


def _png(p: Path) -> tuple[int, int]:
    cabecera = p.read_bytes()[:24]
    assert cabecera[:8] == b"\x89PNG\r\n\x1a\n", f"{p.name} is not a PNG"
    return struct.unpack(">II", cabecera[16:24])


# -- R1 ------------------------------------------------------------------------------------------------------------

@READMES
def test_captura_de_escritorio_arriba(readme):  # R1
    texto = _texto(readme)
    primera = texto.index("\n## ")
    assert "docs/screenshots/desktop.png" in texto[:primera], f"{readme.name}: desktop.png is not at the top"


def test_captura_de_escritorio_ancha():  # R1: the desktop version, a wide page
    desktop = CAPTURAS / "desktop.png"
    assert desktop.is_file(), "docs/screenshots/desktop.png is missing"
    ancho, alto = _png(desktop)
    assert ancho >= 1440 and ancho > alto, f"desktop.png is {ancho}×{alto}: not a 1440 px wide page"


def test_el_script_hace_escritorio_y_zonas():  # R1: made by the script, fitness.png by zones in hours
    texto = _texto(SCRIPT)
    assert '"desktop"' in texto and "/escritorio" in texto, "the script does not photograph /escritorio"
    assert "1440" in texto, "the script does not use a 1440 px wide window for the desktop"
    assert "#fitness-por-zonas" in texto, "the script does not turn on «Por zonas» for fitness.png"
    assert 'data-medida="horas"' in texto, "the script does not pick hours for fitness.png"


# -- R2 ------------------------------------------------------------------------------------------------------------

@READMES
def test_corto(readme):  # R2
    lineas = len(_texto(readme).splitlines())
    assert lineas <= MAX_LINEAS, f"{readme.name} has {lineas} lines (max {MAX_LINEAS})"


def test_mismas_secciones_en_el_mismo_orden():  # R2
    en, es = _texto(README_EN), _texto(README_ES)
    assert re.findall(r"^## (.+)$", en, flags=re.M) == [a for a, _ in SECCIONES], "README.md: sections differ"
    assert re.findall(r"^## (.+)$", es, flags=re.M) == [b for _, b in SECCIONES], "README.es.md: sections differ"
    assert _forma(en) == _forma(es), "the two READMEs do not have the same headings and folds in the same order"


def test_lo_largo_plegado_sin_perder_nada():  # R2
    for readme, lado in ((README_EN, 0), (README_ES, 1)):
        plegados = _plegados(_texto(readme))
        assert len(plegados) >= len(PLEGADOS), f"{readme.name}: only {len(plegados)} <details> blocks"
        for bloque in PLEGADOS:
            resumen = bloque[lado]
            cuerpos = [cuerpo for s, cuerpo in plegados if resumen in s]
            assert cuerpos, f"{readme.name}: no <details> whose summary says «{resumen}»"
            faltan = [t for t in bloque[2] if t not in cuerpos[0]]
            assert faltan == [], f"{readme.name}: «{resumen}» lost {faltan}"


@READMES
def test_privacidad_y_licencia_siguen(readme):  # R2
    texto = _texto(readme)
    for cosa in ("~/.tridata/data.sqlite3", "tridata comprobar-privados", "docs/privacy.html", "LICENSE", "MIT"):
        assert cosa in texto, f"{readme.name} lost «{cosa}»"


# -- R3 ------------------------------------------------------------------------------------------------------------

def test_ingles_sin_castellano():  # R3
    prosa = _prosa(_texto(README_EN))
    vistas = [p for p in CASTELLANO if re.search(rf"(?<!\w){re.escape(p)}(?!\w)", prosa)]
    assert vistas == [], f"README.md has Spanish in its prose: {vistas}"


def test_una_frase_dice_que_la_app_habla_castellano():  # R3
    prosa = _prosa(_texto(README_EN))
    assert len(re.findall(r"speaks Spanish", prosa)) == 1, "README.md must say once that the app speaks Spanish"


def test_castellano_sin_ingles():  # R3
    prosa = _prosa(_texto(README_ES))
    vistas = [p for p in INGLES if re.search(rf"(?<!\w){re.escape(p)}(?!\w)", prosa)]
    assert vistas == [], f"README.es.md has English in its prose: {vistas}"


# -- R4 ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("nombre", ["desktop", "fitness"])
def test_capturas_nuevas_ligeras_y_enlazadas(nombre):  # R4
    png = CAPTURAS / f"{nombre}.png"
    assert png.is_file(), f"{png.name} is missing"
    assert png.stat().st_size < LIMITE, f"{png.name} weighs {png.stat().st_size} bytes (limit {LIMITE})"
    for readme in (README_EN, README_ES):
        assert f"docs/screenshots/{nombre}.png" in _texto(readme), f"{readme.name} does not show {png.name}"


@pytest.mark.parametrize("fichero", [README_EN, README_ES, SCRIPT], ids=["README.md", "README.es.md", "script"])
def test_sin_rutas_de_casa(fichero):  # R4
    assert not re.search(r"/home/\w|/Users/\w", _texto(fichero)), f"{fichero.name} has a home path"
