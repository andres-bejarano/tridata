"""Unit 153: `static/formato.js` gives dates and numbers their language, in ONE place.

R2: with the default language, each format the screens use gives today's exact string (imported in Chromium).
R3: with the browser in English (`locale="en-US"`) Hoy and Nutrición › Día still show Spanish dates and figures
(until the English unit replaces this criterion on purpose). This file is the one exception of the R5 guard.
R4: the language is a parameter: `en` gives English, an unknown one falls back to Spanish without an error.
Invented data; «today» is the 2026-10-21 of conftest.py (a Wednesday).
"""
from __future__ import annotations

import re

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from conftest import ALTO, ANCHO, LOCALE_E2E, RELOJ_DEL_MOVIL, TOPE_MS  # noqa: E402

MIERCOLES = "2026-10-21"


def _formatos(pagina, idioma=None) -> dict:
    """Each format of formato.js, computed in the page; `idioma` None = the default one."""
    return pagina.evaluate(
        """async (idioma) => {
          const f = await import("/static/formato.js");
          const i = idioma === null ? undefined : idioma;
          const d = new Date("2026-10-21T12:00:00");
          const lunes = new Date("2026-10-19T12:00:00");
          return {
            kcal: f.enteras(1040, i),
            porPaso: f.decimales(0.04, { max: 3 }, i),
            kg: f.decimales(72.4, { min: 1, max: 2 }, i),
            kg2: f.decimales(72.45, { min: 1, max: 2 }, i),
            ritmo: f.decimales(0.13, { max: 2 }, i),
            uno5: f.decimales(1.5, { max: 1 }, i),
            fechaLarga: f.fechaLarga(d, i),
            fechaLargaIso: f.fechaLarga("2026-10-21", i),
            diaMesCorto: f.diaMesCorto(d, i),
            diaSemanaCorto: f.diaSemanaCorto(d, i),
            mesesPlan: f.mesesCortos({ plan: true }, i),
            mesesEscritorio: f.mesesCortos({}, i),
            mesesLargos: f.mesesLargos(i),
            diasLargos: f.diasLargos(i),
            letraLunes: f.letrasDia(i)[(lunes.getDay() + 6) % 7],
            letraMiercoles: f.letrasDia(i)[(d.getDay() + 6) % 7],
            campoKm: f.valorCampo(12.5, i),
            comaConSigno: f.comaConSigno(-1.25, 1, i),
            coma: f.coma(1.25, 1, i),
          };
        }""",
        idioma,
    )


def test_r2_mismas_cadenas_que_hoy(servidor, abrir):  # R2
    p = abrir(servidor)
    f = _formatos(p)
    assert f["kcal"] == "1.040"
    assert f["porPaso"] == "0,04"
    assert f["kg"] == "72,4"
    assert f["kg2"] == "72,45"
    assert f["ritmo"] == "0,13"
    assert f["fechaLarga"] == f["fechaLargaIso"] == "miércoles, 21 de octubre"
    assert f["diaMesCorto"] == "21 oct"
    assert f["diaSemanaCorto"] == "mié 21"
    assert f["mesesPlan"][8] == "sept" and f["mesesEscritorio"][8] == "sep"
    assert f["mesesEscritorio"][9] == "oct" and f["mesesLargos"][9] == "octubre"
    assert f["diasLargos"][3] == "miércoles"
    assert f["letraLunes"] == "L" and f["letraMiercoles"] == "X"
    assert f["campoKm"] == "12,5"
    assert f["comaConSigno"] == "−1,3"
    assert f["coma"] == "1,3"


def test_r4_el_idioma_es_un_parametro(servidor, abrir):  # R4
    p = abrir(servidor)
    en = _formatos(p, "en")
    assert "October" in en["fechaLarga"] and "Wednesday" in en["fechaLarga"]
    assert en["uno5"] == "1.5"
    assert en["mesesLargos"][9] == "October"
    desconocido = _formatos(p, "xx")
    assert desconocido == _formatos(p)  # an unknown language falls back to Spanish, no error


def _abrir_con_idioma(navegador, servidor, locale: str, ruta: str):
    contexto = navegador.new_context(
        viewport={"width": ANCHO, "height": ALTO}, device_scale_factor=2, has_touch=True, is_mobile=True,
        locale=locale, timezone_id="Europe/Madrid", service_workers="block")
    contexto.set_default_timeout(TOPE_MS)
    pagina = contexto.new_page()
    errores = []
    pagina.on("pageerror", lambda e: errores.append(str(e)))
    pagina.clock.install(time=RELOJ_DEL_MOVIL)
    pagina.goto(servidor.url + ruta)
    return contexto, pagina, errores


def _lo_que_se_ve(navegador, servidor, locale: str) -> dict:
    contexto, p, errores = _abrir_con_idioma(navegador, servidor, locale, "/#dia")
    try:
        p.wait_for_selector("body[data-dia]", state="attached")
        expect(p.locator("#queda-cifra")).not_to_have_text("—")
        dia = {"fecha": p.locator("#fecha").inner_text().strip(),
               "queda": re.sub(r"\s+", " ", p.locator("#queda .cifra").inner_text()).strip()}
        p.locator("nav.pestanas .pestana", has_text="Hoy").click()
        expect(p.locator("#hoy-fecha")).not_to_have_text("")
        expect(p.locator("#hoy-comida .grande-hoy")).not_to_have_text("")
        hoy = {"fecha": p.locator("#hoy-fecha").inner_text().strip(),
               "comida": re.sub(r"\s+", " ", p.locator("#hoy-comida .grande-hoy").inner_text()).strip()}
        assert errores == [], f"JavaScript errors on the page: {errores}"
        return {"dia": dia, "hoy": hoy}
    finally:
        contexto.close()


def test_r3_navegador_en_ingles_sigue_en_castellano(servidor, navegador):  # R3
    servidor.dia_de_prueba()
    ingles = _lo_que_se_ve(navegador, servidor, "en-US")
    castellano = _lo_que_se_ve(navegador, servidor, LOCALE_E2E)
    assert ingles == castellano
    assert ingles["dia"]["fecha"] == "miércoles 21 de octubre"
    assert ingles["dia"]["queda"] == "A 1.040 kcal del objetivo"
    assert ingles["hoy"]["fecha"] == "miércoles 21 de octubre"
    # unit 174 (R-544): Hoy says what was eaten of the objective; «1.800» still shows the Spanish thousands separator
    assert ingles["hoy"]["comida"] == "760 de 1.800 kcal"
