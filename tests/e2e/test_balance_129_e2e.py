"""Unit 129 (REC-66 of `ver-dia-movil`): Balance with the new look, in a real Chromium at 390 × 844, light and dark.

R1 (R-395, C-498) the card «Peso» · R2 (R-396, C-499) «Esta semana» in bars · R3 (R-397, C-500, C-501) «Tus semanas»
as in Fitness: chart, short table, the week tapped opened below and «Comparar» · R4 (R-398, C-513) «Tu evolución» and
the rest as they were · R5 the edge cases. Invented data only; «today» is Wednesday 2026-10-21; Claude, Whisper and
«Actualizar Garmin» are `MagicMock`s (conftest.py).
"""
from __future__ import annotations

import re
from datetime import date, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

HOY = date(2026, 10, 21)
ANCHO = 390
TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])
OBJETIVO = {"objetivo_peso": {"kg": 75.0, "fecha": "2026-12-04"}}
INICIO_HISTORIAL = date(2026, 7, 27)  # a Monday: 13 weeks up to this one
DOCE, CINCO = date(2026, 10, 12), date(2026, 10, 5)


def _texto(locator) -> str:
    return re.sub(r"\s+", " ", locator.inner_text()).strip()


def _textos(locator) -> list[str]:
    return [re.sub(r"\s+", " ", t).strip() for t in locator.all_inner_texts()]


def _sin_scroll(p, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= ANCHO, f"{pantalla}: horizontal scroll ({ancho}px)"


def _pequenos(p) -> list[str]:
    return p.evaluate("""() => [...document.querySelectorAll('#balance button, #balance select, #balance a[href]')]
      .filter((e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && !e.closest('[hidden]'); })
      .filter((e) => e.getBoundingClientRect().height < 44)
      .map((e) => `${e.tagName}#${e.id}.${e.className} ${e.getBoundingClientRect().height}`)""")


def _pesos_de_tres_meses(servidor) -> None:
    """81,5 kg 89 days ago (24 Jul), one a week going down to 76,9, and 76,7 yesterday; none today."""
    dias = list(range(89, 4, -7))  # 89, 82, …, 5: 13 weights
    for n, hace in enumerate(dias):
        servidor.pesos.apuntar(HOY - timedelta(days=hace), round(81.5 - n * (81.5 - 76.9) / (len(dias) - 1), 1), hoy=HOY)
    servidor.pesos.apuntar(HOY - timedelta(days=1), 76.7, hoy=HOY)


def _trece_semanas(servidor) -> None:
    """The history of conftest from Monday 27 Jul (each full week −60 kcal/day on 1,940 eaten and 2,000 spent) and
    700 kcal more each day of the week of 12 Oct; that Sunday conftest's swim spends 310 − 44.4 of the basal of its
    40 min (bug 181) = 265.6 more: +4.214 in the week, +602 kcal/day, 2,038 spent on average."""
    for i in range(7):
        servidor.apuntar("Extra de prueba", DOCE + timedelta(days=i), None, 700, hoy=HOY)
    servidor.historial_de_prueba(INICIO_HISTORIAL)


def _balance(abrir, servidor, oscuro: bool = False):
    """Balance on the phone; dark is «Tema oscuro» of Ajustes (unit 120), saved on the phone, not what it says."""
    tema = (lambda p: p.add_init_script("try { localStorage.setItem('tridata.tema', 'oscuro'); } catch (e) {}")) if oscuro else None
    return abrir(servidor, "/#balance", oscuro=oscuro, antes=tema)


def _barra(grafica, atributo: str, valor: str):
    return grafica.locator(f"g[{atributo}='{valor}']")


# -- R1 · R-395, C-498: the card «Peso» ---------------------------------------------------------------------------

@TEMAS
def test_tarjeta_de_peso(arrancar, abrir, capturar, oscuro):  # R1 · C-498
    servidor = arrancar(OBJETIVO)
    _pesos_de_tres_meses(servidor)
    servidor.semana_de_prueba()
    p = _balance(abrir, servidor, oscuro)
    tarjeta = p.locator("#peso-hoy")
    expect(tarjeta.locator("#peso-cifra")).to_have_text("76,7")
    expect(tarjeta.locator("#peso-fecha")).to_have_text("último: 20 oct")
    expect(tarjeta.locator("#peso-cambio")).to_have_text("▼ 4,8 kg desde el 24 jul")
    expect(tarjeta.locator("#peso-media")).to_contain_text("media 7 días:")
    linea = tarjeta.locator("svg#peso-linea")
    expect(linea).to_have_count(1)
    assert len(linea.locator("polyline.linea-peso-mini").get_attribute("points").split()) == 14
    objetivo_linea = linea.locator("line.objetivo-mini")
    expect(objetivo_linea).to_have_count(1)
    assert objetivo_linea.get_attribute("stroke-dasharray")
    objetivo = tarjeta.locator("#peso-objetivo")
    expect(objetivo).to_contain_text("Objetivo 75,0 kg el 4 dic")
    expect(objetivo).to_contain_text("faltan 1,7 kg")
    expect(objetivo).to_contain_text("74 % del camino desde 81,5 kg")
    relleno = objetivo.locator(".avance-relleno")
    ancho = relleno.evaluate("(e) => e.getBoundingClientRect().width / e.parentElement.getBoundingClientRect().width")
    assert abs(ancho - 0.74) < 0.02, ancho
    expect(tarjeta.locator("#peso-basal")).to_contain_text("basal")
    # no weight today: the button; the weight is said to the coach (S-74), never typed here
    apuntar = tarjeta.locator("#peso-apuntar")
    expect(apuntar).to_have_text("Apuntar el peso de hoy")
    expect(tarjeta.locator("#peso-apuntar-ayuda")).to_be_hidden()
    apuntar.click()
    expect(tarjeta.locator("#peso-apuntar-ayuda")).to_be_visible()
    expect(tarjeta.locator("#peso-apuntar-ayuda")).to_contain_text("díselo al coach")
    expect(tarjeta.locator("input")).to_have_count(0)
    _sin_scroll(p, "peso")
    assert _pequenos(p) == []
    capturar(p, "129-peso" + ("-oscuro" if oscuro else "-claro"))


def test_sin_objetivo_ni_linea_ni_avance(servidor, abrir):  # R5 · R-395
    servidor.pesos_de_prueba()  # 72,4 today
    servidor.semana_de_prueba()
    p = abrir(servidor, "/#balance")
    tarjeta = p.locator("#peso-hoy")
    expect(tarjeta.locator("#peso-cifra")).to_have_text("72,4")
    expect(tarjeta.locator("#peso-cabecera")).to_have_text("Peso de hoy · miércoles 21 oct")
    expect(tarjeta.locator("#peso-cambio")).to_have_text("▼ 1,7 kg desde el 11 sept")
    expect(tarjeta.locator("#peso-objetivo")).to_contain_text("Sin objetivo de peso")
    expect(tarjeta.locator("svg")).to_have_count(0)
    expect(tarjeta.locator(".avance")).to_have_count(0)
    expect(tarjeta.locator("#peso-apuntar")).to_have_count(0)  # today's is there: «Cambiar» instead
    expect(tarjeta.locator("#peso-cambiar")).to_be_visible()


# -- R2 · R-396, C-499: «Esta semana» in bars ----------------------------------------------------------------------

@TEMAS
def test_esta_semana_en_barras(servidor, abrir, capturar, oscuro):  # R2 · C-499
    servidor.semana_de_prueba()  # Monday +150, Tuesday +150 (closed), today −1.240 open
    p = _balance(abrir, servidor, oscuro)
    tarjeta = p.locator("#balance-semana")
    expect(tarjeta.locator("#balance-total")).to_have_text("+300")
    expect(tarjeta.locator("#balance-resumen")).to_contain_text("kcal · media +150/día (+6,7 %)")
    grafica = tarjeta.locator("svg#balance-semana-barras")
    dias = grafica.locator("g.bal-dia")
    expect(dias).to_have_count(7)
    assert [t.strip() for t in grafica.locator("text.etiqueta-dia").all_text_contents()] == ["L", "M", "hoy", "J", "V", "S", "D"]
    cero = float(grafica.locator("line.linea-cero").get_attribute("y1"))
    for i in (0, 1):  # surplus: orange, up from the zero line, full
        barra = dias.nth(i).locator("rect.barra")
        expect(barra).to_have_class(re.compile(r"\bsuperavit\b"))
        expect(barra).not_to_have_class(re.compile(r"\bprovisional\b"))
        assert float(barra.get_attribute("y")) + float(barra.get_attribute("height")) <= cero + 0.5
    hoy = dias.nth(2).locator("rect.barra")  # deficit: green, down, striped (provisional)
    expect(hoy).to_have_class(re.compile(r"\bdeficit\b"))
    expect(hoy).to_have_class(re.compile(r"\bprovisional\b"))
    assert float(hoy.get_attribute("y")) >= cero - 0.5
    for i in (3, 4, 5, 6):  # the days to come: empty
        expect(dias.nth(i).locator("rect.barra")).to_have_count(0)
        expect(dias.nth(i).locator("rect.vacia")).to_have_count(1)
    _sin_scroll(p, "esta semana")
    assert _pequenos(p) == []
    tarjeta.scroll_into_view_if_needed()
    capturar(p, "129-esta-semana" + ("-oscuro" if oscuro else "-claro"))
    # tapping a day opens it in Nutrición › Día
    dias.nth(0).click()
    expect(p.locator("section#dia")).to_be_visible()
    expect(p.locator("body")).to_have_attribute("data-dia", "2026-10-19")


# -- R3 · R-397, C-500, C-501: «Tus semanas» -----------------------------------------------------------------------

@TEMAS
def test_tus_semanas_abrir_y_comparar(servidor, abrir, capturar, oscuro, ir_a):  # R3 · C-500, C-501
    _trece_semanas(servidor)
    sufijo = "-oscuro" if oscuro else "-claro"
    p = _balance(abrir, servidor, oscuro)
    caja = p.locator("#balance-tus-semanas")
    grafica = caja.locator("svg#balance-semanas-grafica")
    expect(grafica.locator("g.bal-semana")).to_have_count(13)
    expect(grafica.locator("g.bal-semana.en-curso")).to_have_attribute("data-desde", "2026-10-19")
    expect(_barra(grafica, "data-desde", DOCE.isoformat()).locator("rect.barra")).to_have_class(re.compile(r"\bsuperavit\b"))
    expect(_barra(grafica, "data-desde", CINCO.isoformat()).locator("rect.barra")).to_have_class(re.compile(r"\bdeficit\b"))
    # the short table: week · kcal/day · weight, the 5 most recent
    filas = caja.locator("#balance-semanas button.semana")
    expect(filas).to_have_count(5)
    assert _texto(filas.nth(0).locator(".sem-fechas")) == "19 – 25 oct · 2 d"  # R5: 2 days, their mean
    assert _texto(filas.nth(0).locator(".sem-kcal")) == "−360"
    assert _texto(filas.nth(1).locator(".sem-fechas")) == "12 – 18 oct"
    assert _texto(filas.nth(1).locator(".sem-kcal")) == "+602"  # bug 181: was +596 with the gross swim
    assert re.fullmatch(r"\d\d,\d", _texto(filas.nth(1).locator(".sem-peso")))
    expect(caja).not_to_contain_text("Semana del")  # no long sentences any more
    todas = caja.locator("#balance-semanas-todas")
    expect(todas).to_have_text("Ver todas (13)")
    todas.click()
    expect(filas).to_have_count(13)
    assert _texto(filas.nth(12).locator(".sem-fechas")) == "27 jul – 2 ago"
    _sin_scroll(p, "tus semanas")
    assert _pequenos(p) == []
    caja.scroll_into_view_if_needed()
    capturar(p, "129-tus-semanas" + sufijo)

    # C-500: tapping the week of 12 Oct marks it and opens it below
    filas.nth(1).click()
    expect(filas.nth(1)).to_have_attribute("aria-pressed", "true")
    expect(grafica.locator("g.bal-semana.elegida")).to_have_count(1)
    expect(grafica.locator("g.bal-semana.elegida")).to_have_attribute("data-desde", DOCE.isoformat())
    abierta = caja.locator("#balance-semana-abierta")
    expect(abierta).to_be_visible()
    expect(abierta.locator("#abierta-titulo")).to_have_text("12 – 18 oct")
    expect(abierta.locator("#abierta-balance")).to_contain_text("+4.214")  # bug 181: +4.170 + 44.4 of basal
    expect(abierta.locator("#abierta-media")).to_contain_text("+602")
    expect(abierta.locator("#abierta-media")).to_contain_text("kcal/día · +29,5 %")
    expect(abierta.locator("#abierta-peso")).to_contain_text(re.compile(r"\d\d,\d"))
    expect(abierta.locator("#abierta-peso")).to_contain_text(re.compile(r"[▲▼] \d,\d kg|igual"))
    barras = abierta.locator("svg#abierta-barras g.bal-dia")
    expect(barras).to_have_count(7)
    expect(barras.locator("rect.barra.superavit")).to_have_count(7)  # Monday −420 + 700 … Sunday +300 + 700: all up
    dias = abierta.locator("button.dia-semana")
    expect(dias).to_have_count(7)
    assert _texto(dias.nth(0)) == "Lun comido 2.280 · gasto 2.000 +280"  # a weight every other day: not on Monday
    assert _texto(dias.nth(1)) == "Mar comido 2.400 · gasto 2.000 · 74,4 kg +400"
    _sin_scroll(p, "semana abierta")
    assert _pequenos(p) == []
    abierta.scroll_into_view_if_needed()
    capturar(p, "129-semana-abierta" + sufijo)

    # C-501: «Comparar» with the week before, by default
    comparar = abierta.locator("#balance-comparar")
    expect(abierta.locator("#balance-comparar-con")).to_have_value(CINCO.isoformat())
    assert _textos(comparar.locator("tr")) == [
        "esta 5 – 11 oct", "kcal/día +602 −60", "Comido de media 2.640 1.940", "Gasto de media 2.038 2.000",
        _textos(comparar.locator("tr"))[-1]]
    assert re.fullmatch(r"Peso \d\d,\d kg \d\d,\d kg", _textos(comparar.locator("tr"))[-1])
    abierta.locator("#balance-comparar-con").select_option("2026-10-19")
    expect(comparar.locator("tr").nth(1)).to_have_text(re.compile(r"kcal/día\s*\+602\s*−360"))
    comparar.scroll_into_view_if_needed()
    capturar(p, "129-comparar" + sufijo)

    # a bar of the chart opens its week too; a day of the list opens in Nutrición › Día
    _barra(grafica, "data-desde", CINCO.isoformat()).click()
    expect(abierta.locator("#abierta-titulo")).to_have_text("5 – 11 oct")
    expect(grafica.locator("g.bal-semana.elegida")).to_have_attribute("data-desde", CINCO.isoformat())
    expect(filas.nth(2)).to_have_attribute("aria-pressed", "true")
    abierta.locator("button.dia-semana").nth(2).click()
    expect(p.locator("section#dia")).to_be_visible()
    expect(p.locator("body")).to_have_attribute("data-dia", "2026-10-07")


def test_semana_sin_pesos_con_raya(servidor, abrir):  # R5 · R-397
    servidor.semana_de_prueba()  # no weights at all
    p = abrir(servidor, "/#balance")
    fila = p.locator("#balance-semanas button.semana")
    expect(fila).to_have_count(1)
    assert _texto(fila.locator(".sem-fechas")) == "19 – 25 oct · 2 d"
    assert _texto(fila.locator(".sem-kcal")) == "+150"
    assert _texto(fila.locator(".sem-peso")) == "—"
    expect(p.locator("#balance-semanas-todas")).to_have_count(0)  # 5 or fewer: nothing more to see
    fila.click()
    expect(p.locator("#abierta-peso")).to_contain_text("—")
    expect(p.locator("#balance-comparar")).to_have_count(0)  # no other week to compare with
    expect(p.locator("#balance-semana-abierta")).to_contain_text("No hay otra semana para comparar")


# -- R4 · R-398, C-513: «Tu evolución» and the rest as they were ------------------------------------------------

def test_tu_evolucion_y_el_resto_como_estaban(arrancar, abrir):  # R4 · C-513
    servidor = arrancar(OBJETIVO)
    servidor.historial_de_prueba(date(2026, 6, 1))
    p = abrir(servidor, "/#balance")
    contenido = p.locator("#balance-contenido")
    expect(contenido.locator("#balance-grafica svg")).to_have_count(1)
    bloques = ["#peso-hoy", "#balance-semana", "#balance-tus-semanas", "#balance-grafica", "#balance-ultimos-pesos"]
    alturas = [contenido.locator(b).bounding_box()["y"] for b in bloques]
    assert alturas == sorted(alturas), dict(zip(bloques, alturas, strict=True))
    assert _textos(p.locator("#grafica-vista button")) == ["Peso", "Las dos", "Déficit"]
    assert _textos(p.locator("#balance-rangos button")) == ["4 semanas", "3 meses", "Todo"]
    assert _textos(p.locator("#grafica-eje button")) == ["Déficit en kcal", "Déficit en %"]
    expect(p.locator("#balance-grafica svg .barra-kcal")).to_have_count(28)
    expect(p.locator("#balance-fechas-boton")).to_be_visible()
    expect(p.locator("#repartir, #reparto-motivo")).to_have_count(1)  # spread (or why not) is still under the week
    expect(p.locator("#balance-ultimos-pesos summary")).to_have_text("Últimos pesos")
