"""Unit 151 in a real Chromium (R-453 of `ver-fitness`): on a computer (big screen and a mouse) `/` opens the
desktop version by itself; «Ver versión móvil» at the bottom of its side menu goes back to the phone app and this
browser remembers it; «Ver versión de ordenador» in Ajustes (only on a big screen with a mouse) undoes it. On a
phone `/` never jumps and Ajustes has no such button. The links of the side menu that open the phone app (`/#hoy`,
`/#dia`…) still open it. Uses the `conftest.py` of unit 010 (its server); every value is invented.
"""
from __future__ import annotations

import re
from datetime import datetime

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

RELOJ = datetime(2026, 10, 21, 10, 0, 0)
ESCRITORIO = re.compile(r"/escritorio$")


@pytest.fixture
def contexto(navegador):
    """`contexto(ordenador=True)` -> a new browser: 1440 × 900 with a mouse, or a phone 390 × 844 with touch."""
    abiertos, errores = [], []

    def _nuevo(ordenador: bool = True):
        if ordenador:
            c = navegador.new_context(viewport={"width": 1440, "height": 900}, locale="es-ES",
                                      timezone_id="Europe/Madrid", service_workers="block")
        else:
            c = navegador.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True,
                                      is_mobile=True, locale="es-ES", timezone_id="Europe/Madrid",
                                      service_workers="block")
        abiertos.append(c)
        pagina = c.new_page()
        pagina.on("pageerror", lambda e: errores.append(str(e)))
        pagina.clock.install(time=RELOJ)
        return pagina

    yield _nuevo
    for c in abiertos:
        c.close()
    assert errores == [], f"JavaScript errors on the page: {errores}"


def test_el_ordenador_entra_en_escritorio_y_recuerda_la_eleccion(servidor, contexto, capturar):  # R1, R2
    p = contexto(ordenador=True)
    p.goto(servidor.url + "/")
    p.wait_for_url(ESCRITORIO)  # R1: nothing chosen, big screen with a mouse -> the desktop version
    expect(p.get_by_role("navigation", name="Menú")).to_be_visible()
    capturar(p, "151-ordenador-entra")

    # the links of the side menu that open the phone app still open it (they carry a #)
    p.goto(servidor.url + "/#hoy")
    p.wait_for_timeout(300)
    assert not ESCRITORIO.search(p.url), f"/#hoy jumped to {p.url}"

    # «Abrir la app ›» of the header opens the phone app once (it does not bounce back here)
    p.goto(servidor.url + "/escritorio")
    p.locator("a.abrir-app").click()
    p.wait_for_url(re.compile(r"/#hoy$"))

    # R2: «Ver versión móvil» at the bottom of the side menu -> / and it stays there after reloading
    p.goto(servidor.url + "/escritorio")
    movil = p.get_by_role("link", name="Ver versión móvil")
    expect(movil).to_be_visible()
    movil.click()
    p.wait_for_url(re.compile(r"/(#.*)?$"))
    p.reload()
    p.wait_for_timeout(300)
    assert not ESCRITORIO.search(p.url), f"after choosing the phone version / still jumped to {p.url}"
    p.goto(servidor.url + "/")
    p.wait_for_timeout(300)
    assert not ESCRITORIO.search(p.url)

    # R2: «Ver versión de ordenador» in Ajustes takes back to /escritorio and forgets the choice
    p.goto(servidor.url + "/ajustes")
    ordenador = p.get_by_role("link", name="Ver versión de ordenador")
    expect(ordenador).to_be_visible()
    capturar(p, "151-ajustes-ordenador")
    ordenador.click()
    p.wait_for_url(ESCRITORIO)
    p.goto(servidor.url + "/")
    p.wait_for_url(ESCRITORIO)


def test_el_telefono_nunca_salta_ni_ve_el_boton(servidor, contexto, capturar):  # R1, R3
    p = contexto(ordenador=False)
    p.goto(servidor.url + "/")
    p.wait_for_timeout(500)
    assert not ESCRITORIO.search(p.url), f"the phone jumped to {p.url}"
    # R3: even if this browser once chose the desktop version (nothing saved = desktop on a computer)
    p.evaluate("try { localStorage.removeItem('tridata-version') } catch (e) {}")
    p.goto(servidor.url + "/")
    p.wait_for_timeout(500)
    assert not ESCRITORIO.search(p.url)
    p.goto(servidor.url + "/ajustes")
    expect(p.locator("#tema-oscuro")).to_be_visible()
    expect(p.get_by_role("link", name="Ver versión de ordenador")).to_be_hidden()
    capturar(p, "151-telefono-ajustes")


def test_sin_memoria_del_navegador_no_falla(servidor, contexto):  # R2: blocked storage, it just does not remember
    p = contexto(ordenador=True)
    p.context.add_init_script("Object.defineProperty(window, 'localStorage', "
                              "{get() { throw new DOMException('blocked', 'SecurityError'); }});")
    p.goto(servidor.url + "/")
    p.wait_for_url(ESCRITORIO)
    p.get_by_role("link", name="Ver versión móvil").click()
    p.wait_for_url(re.compile(r"/(#.*)?$"))
