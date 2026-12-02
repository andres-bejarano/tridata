"""Unit 126: the README in two languages, its links and its screenshots.

R1 · `README.md` (English) and `README.es.md` (Spanish), each linking to the other at the top.
R2 · No personal value in the READMEs nor in `scripts/capturas_readme.py`. The list of forbidden values is private
     and never enters this public repo: the test reads it from the file named by `TRIDATA_PROHIBIDOS` (one value per
     line, `#` for comments, case-insensitive) and is skipped without it.
R4 · Every relative link and image of both READMEs exists in the repo; every screenshot weighs < 400 KB; the seven
     screenshots of the gallery are there.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
README_EN = RAIZ / "README.md"
README_ES = RAIZ / "README.es.md"
SCRIPT = RAIZ / "scripts" / "capturas_readme.py"
CAPTURAS = RAIZ / "docs" / "screenshots"
GALERIA = ("today", "nutrition", "fitness", "weeks", "heart-rate", "form", "settings")
LIMITE = 400 * 1024
READMES = pytest.mark.parametrize("readme", [README_EN, README_ES], ids=["en", "es"])

# markdown links/images `](target)` and HTML `src="…"` / `href="…"`
_ENLACE = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)|(?:src|href)=\"([^\"]+)\"")


def _enlaces(texto: str) -> list[str]:
    return [a or b for a, b in _ENLACE.findall(texto)]


def _relativos(texto: str) -> list[str]:
    fuera = ("http://", "https://", "mailto:", "#")
    return [e for e in _enlaces(texto) if not e.startswith(fuera)]


# -- R1 ------------------------------------------------------------------------------------------------------------

def test_los_dos_readme_existen():  # R1
    assert README_EN.is_file(), "README.md is missing"
    assert README_ES.is_file(), "README.es.md is missing"


def test_enlace_cruzado_de_idiomas_arriba():  # R1
    en = README_EN.read_text(encoding="utf-8").splitlines()[:5]
    es = README_ES.read_text(encoding="utf-8").splitlines()[:5]
    assert any('href="README.es.md"' in linea and "Español" in linea and "English" in linea for linea in en), \
        "README.md does not link to README.es.md at the top"
    assert any('href="README.md"' in linea and "English" in linea and "Español" in linea for linea in es), \
        "README.es.md does not link to README.md at the top"


def test_ingles_y_castellano():  # R1: each one in its language
    en = README_EN.read_text(encoding="utf-8")
    es = README_ES.read_text(encoding="utf-8")
    assert "## What it is" in en and "## Install" in en, "README.md is not the English one"
    assert "## Qué es" in es and "## Instalación" in es, "README.es.md is not the Spanish one"


def test_mismas_secciones_en_los_dos():  # R1: same content, same shape
    def titulos(p: Path) -> int:
        return len(re.findall(r"^#{2,3} ", p.read_text(encoding="utf-8"), flags=re.M))
    assert titulos(README_EN) == titulos(README_ES), "the two READMEs do not have the same sections"
    def imagenes(p: Path) -> list[str]:
        return sorted(e for e in _relativos(p.read_text(encoding="utf-8")) if e.endswith(".png"))
    assert imagenes(README_EN) == imagenes(README_ES), "the two READMEs do not show the same screenshots"


# -- R2 ------------------------------------------------------------------------------------------------------------

def _prohibidos() -> list[str]:
    ruta = os.environ.get("TRIDATA_PROHIBIDOS")
    if not ruta:
        pytest.skip("TRIDATA_PROHIBIDOS is not set (the private list of forbidden values)")
    valores = [v.strip() for v in Path(ruta).read_text(encoding="utf-8").splitlines()]
    valores = [v for v in valores if v and not v.startswith("#")]
    assert valores, f"the list of forbidden values is empty: {ruta}"
    return valores


@pytest.mark.parametrize("fichero", [README_EN, README_ES, SCRIPT], ids=["README.md", "README.es.md", "script"])
def test_sin_datos_personales(fichero):  # R2
    valores = _prohibidos()
    assert fichero.is_file(), f"{fichero.name} is missing"
    texto = fichero.read_text(encoding="utf-8").casefold()
    encontrados = [i for i, v in enumerate(valores, 1) if v.casefold() in texto]
    # only the line numbers of the list: the values themselves never reach a log
    assert encontrados == [], f"{fichero.name} contains forbidden values (lines {encontrados} of the list)"


# -- R4 ------------------------------------------------------------------------------------------------------------

@READMES
def test_enlaces_relativos_existen(readme):  # R4
    relativos = _relativos(readme.read_text(encoding="utf-8"))
    assert relativos, f"{readme.name} has no relative links"
    rotos = [e for e in relativos if not (RAIZ / e.split("#")[0]).exists()]
    assert rotos == [], f"{readme.name}: broken relative links {rotos}"


@READMES
def test_galeria_de_siete_capturas(readme):  # R2, R4
    texto = readme.read_text(encoding="utf-8")
    for nombre in GALERIA:
        assert f"docs/screenshots/{nombre}.png" in texto, f"{readme.name} does not show {nombre}.png"


def test_capturas_pesan_poco():  # R4
    pngs = sorted(CAPTURAS.glob("*.png"))
    assert {p.stem for p in pngs} >= set(GALERIA), f"missing screenshots: {set(GALERIA) - {p.stem for p in pngs}}"
    pesados = [(p.name, p.stat().st_size) for p in pngs if p.stat().st_size >= LIMITE]
    assert pesados == [], f"screenshots of 400 KB or more: {pesados}"


@READMES
def test_enlaza_privacidad(readme):  # R4: the privacy page of the project
    assert "docs/privacy.html" in readme.read_text(encoding="utf-8")
