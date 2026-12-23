"""Unit 195: four leftovers of the code (findings C10, C14 and C15).

R3: `cosaGuardada` (and `variantes`, only used by it) of `buscador.js` and `pulso_a_ritmo` of `prediccion.py`, which
nothing of the app called, are gone; `comoVariante` stays, the list of the search box uses it.
R4: no image of `docs/*.html` that points at this repository names a file that is not there.
R5: when Garmin fails to give the weather of an activity, None as before and one warning with the type of the error,
never its text. Every value is invented; Garmin is always a double.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from unittest.mock import MagicMock, patch

from tridata import prediccion
from tridata.garmin_client import GarminClient

RAIZ = Path(__file__).resolve().parent.parent
BUSCADOR = RAIZ / "src" / "tridata" / "web" / "static" / "buscador.js"
IMAGEN = re.compile(r'(?:src|href)="([^"]+\.(?:png|svg|jpe?g|gif|webp|ico))"')
DE_ESTE_REPO = re.compile(r"https://(?:raw\.githubusercontent\.com/[^/]+/tridata|github\.com/[^/]+/tridata/(?:raw|blob))"
                          r"/master/(.+)")


def test_r3_el_codigo_que_nadie_usaba_ya_no_esta():
    js = BUSCADOR.read_text(encoding="utf-8")
    assert "cosaGuardada" not in js
    assert not re.search(r"\b(?:const|let|function)\s+variantes\b", js)
    assert js.count("comoVariante(") == 2  # declared, and used by the list
    assert not hasattr(prediccion, "pulso_a_ritmo")


def test_r4_las_imagenes_de_las_paginas_publicas_existen():
    vistas, faltan = 0, []
    for pagina in sorted((RAIZ / "docs").glob("*.html")):
        for direccion in IMAGEN.findall(pagina.read_text(encoding="utf-8")):
            propia = DE_ESTE_REPO.fullmatch(direccion)
            if propia:
                fichero = RAIZ / propia[1]
            elif "://" not in direccion:
                fichero = pagina.parent / direccion
            else:
                continue  # an image of another site
            vistas += 1
            if not fichero.is_file():
                faltan.append(f"{pagina.name}: {direccion}")
    assert faltan == [], f"R4: images that are not in the repository: {faltan}"
    assert vistas >= 3  # the two of index.html and the one of privacy.html: the pattern still finds them


def test_r5_si_garmin_no_da_el_tiempo_queda_un_aviso_sin_el_texto_del_error(tmp_path, caplog):
    api = MagicMock()
    api.get_activity_weather.side_effect = ConnectionError("texto-privado user@example.com")
    with patch("tridata.garmin_client.Garmin", return_value=api):
        cliente = GarminClient("user@example.com", "secret", token_dir=tmp_path)
        cliente.login()
    caplog.clear()
    with caplog.at_level(logging.DEBUG):
        assert cliente.get_activity_weather("act-001") is None
    avisos = [r for r in caplog.records if r.name == "tridata.garmin_client"]
    assert [r.levelno for r in avisos] == [logging.WARNING], "R5: one warning when Garmin fails"
    assert "ConnectionError" in avisos[0].getMessage()
    assert "texto-privado" not in caplog.text and "user@example.com" not in caplog.text
