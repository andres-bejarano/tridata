"""Unit 120 in a real Chromium at 390 × 844: «Hoy completa» with the look chosen on 2026-12-02, light and dark.

Plans `ver-dia-movil` REC-61: R-370..R-376 · C-469..C-476. R1, R2, R3, R4, R5, R6, R7 and R8 of the unit. Without a
theme chosen the app is light even with the phone in dark; the switch «Tema oscuro» of Ajustes turns it black at once
on every screen and the phone remembers it. The figures are Barlow Condensed and the text Inter, served by the app
itself (nothing asked to any other host) and kept for the app to open without network. Hoy shows the three rings, the
training, the food «a N kcal del objetivo» with its three macros, the week by sport, the next race and the weight.
Uses the `conftest.py` of unit 010 («today» is Wednesday 2026-10-21; Garmin is a `MagicMock`). Invented data only.

Unit 174 (REC-89; R-99, R-373, R-503 changed on 2026-12-17; R-537..R-544): no hour of Garmin, no «Entreno de hoy» (today
is its line in «Esta semana»), the food as «1.300 de 1.800 kcal» with the grams of each macro, the totals by sport
inside «Esta semana» and the weight in the line of the pulse. The checks stay, where those things are now.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity, DailyStats, HRVRecord, SleepRecord  # noqa: E402
from tridata.nutricion import Alimento  # noqa: E402
from tridata.plan import Planes  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py, a Wednesday
LUNES = HOY - timedelta(days=2)
ANCHO = 390
CLARO, NEGRO = "rgb(243, 245, 249)", "rgb(0, 0, 0)"  # the background of each theme (#F3F5F9, #000000)
TEMAS = pytest.mark.parametrize("tema", ["claro", "oscuro"])
CLAVE_TEMA = "tridata.tema"

# WCAG 2.x: the contrast of each visible text against the first opaque background behind it (R1: 4,5:1)
_CONTRASTE = """() => {
  const canales = (c) => (c.match(/[\\d.]+/g) || []).map(Number);
  const lum = (c) => { const [r, g, b] = canales(c).slice(0, 3).map((v) => { v /= 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const opaco = (c) => { const k = canales(c); return k.length < 4 || k[3] > 0.5; };
  const fondo = (e) => { for (let n = e; n; n = n.parentElement) { const b = getComputedStyle(n).backgroundColor;
    if (opaco(b) && !/^rgba\\(0, 0, 0, 0\\)$/.test(b)) return b; } return getComputedStyle(document.documentElement).backgroundColor; };
  const tenue = (e) => { for (let n = e; n; n = n.parentElement) if (parseFloat(getComputedStyle(n).opacity) < 1) return true; return false; };
  const malos = [];
  for (const e of document.querySelectorAll("body *")) {
    if (e.closest("svg, [hidden], [aria-hidden='true'], dialog:not([open]), script, style")) continue;
    const texto = [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent.trim()).join("");
    if (!texto) continue;
    const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    if (!r.width || !r.height || s.visibility === "hidden" || tenue(e)) continue;
    const a = lum(s.color), b = lum(fondo(e));
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    if (ratio < 4.5) malos.push(`${e.tagName}#${e.id}.${e.className} «${texto.slice(0, 24)}» ${ratio.toFixed(2)}`);
  }
  return malos;
}"""


def _con_tema(tema: str):
    """`antes` for `abrir`: the phone already chose this theme (what the switch of Ajustes leaves)."""
    def antes(pagina) -> None:
        if tema == "oscuro":
            pagina.add_init_script(f"try {{ localStorage.setItem('{CLAVE_TEMA}', 'oscuro'); }} catch (e) {{}}")
    return antes


def _abrir_hoy(abrir, servidor, *, tema: str = "claro", **k):
    p = abrir(servidor, "/", esperar=False, oscuro=tema == "oscuro", antes=_con_tema(tema), **k)
    expect(p.locator("section#hoy")).to_be_visible()
    expect(p.locator("#hoy-comida .cifra")).not_to_have_text("—")
    return p


def _fondo(p) -> str:
    return p.evaluate("getComputedStyle(document.body).backgroundColor")


def _sin_scroll(p, pantalla: str) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= ANCHO, f"{pantalla}: horizontal scroll ({ancho}px)"


def _contraste(p, pantalla: str) -> None:
    malos = p.evaluate(_CONTRASTE)
    assert malos == [], f"{pantalla}: texts under 4,5:1: {malos}"


def _hoy_completa_de_prueba(servidor) -> None:
    """C-470..C-476 with invented data: 72 → 71,4 kg in three weeks; 1.300 kcal eaten today with their macros; the
    week with 2,4 km swum, 3 h 10 of bike, 24 km run and one gym session; the plan with «Maratón de Valencia» on Sunday
    25 (in 4 days, objective 2:59) and 2 gym sessions this week; sleep 82, HRV 61 in its range and a good sync at 9:05."""
    for hace in range(21):
        kg = 72.0 if hace >= 14 else (71.7 if hace >= 7 else 71.4)
        servidor.pesos.apuntar(HOY - timedelta(days=hace), kg, hoy=HOY)
    servidor.registro.guardar([Alimento(nombre="Comida inventada", dia=HOY, cantidad=1, unidad="ración", kcal=1300,
                                        proteina_g=112, hidratos_g=150, grasa_g=40)],
                              hoy=HOY, texto="comida inventada", sin_cambios=True)
    servidor.store.save_activities([
        Activity(activity_id="nado", activity_date=LUNES, activity_type="lap_swimming", name="Natación inventada",
                 duration_seconds=3000, distance_meters=2400),
        Activity(activity_id="bici", activity_date=LUNES + timedelta(days=1), activity_type="road_biking",
                 name="Bici inventada", duration_seconds=11400, distance_meters=95000),
        Activity(activity_id="correr-1", activity_date=LUNES, activity_type="running", name="Rodaje inventado",
                 duration_seconds=3000, distance_meters=10000),
        Activity(activity_id="correr-2", activity_date=HOY, activity_type="running", name="Rodaje Z2",
                 duration_seconds=4200, distance_meters=14000, calories=700),
        Activity(activity_id="gimnasio", activity_date=LUNES + timedelta(days=1), activity_type="strength_training",
                 name="Fuerza inventada", duration_seconds=3600)])
    servidor.store.save_sleep(SleepRecord(sleep_date=HOY, total_sleep_seconds=27600, sleep_score=82))
    servidor.store.save_daily_stats(DailyStats(stat_date=HOY, steps=11000, resting_hr=48, total_calories=2900))
    for i in range(7):
        servidor.store.save_hrv(HRVRecord(hrv_date=HOY - timedelta(days=i), last_night_avg=61 if i == 0 else 60))
    servidor.sync_de_prueba(datetime(2026, 10, 21, 9, 5))
    dia = lambda n: (LUNES + timedelta(days=n)).isoformat()  # noqa: E731
    Planes(servidor.db).crear({
        "nombre": "plan inventado", "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón de Valencia", "fecha": (HOY + timedelta(days=4)).isoformat(),
                      "objetivo": "2:59", "estado": "", "principal": True}],
        "sesiones": [{"apartado": 0, "fecha": f, "titulo": t, "bloques": [], "clave": False} for f, t in (
            (dia(0), "Natación técnica"), (dia(1), "Gimnasio: fuerza"), (dia(2), "Rodaje Z2"),
            (dia(3), "Gimnasio: core"), (dia(5), "Bici larga"), (dia(6), "Tirada larga"))]},
        datetime(2026, 10, 1, 9, 0))


# -- R1 · R-370, C-469: light by default, the switch and the phone remembering it ------------------------------------

def test_claro_por_defecto_y_el_interruptor_lo_recuerda(servidor, abrir, capturar):  # R1 · C-469 (portante)
    servidor.dia_de_prueba()
    p = abrir(servidor, "/", esperar=False, telefono_oscuro=True)  # the phone in dark, the app never told anything
    expect(p.locator("section#hoy")).to_be_visible()
    assert p.evaluate("document.documentElement.dataset.tema || ''") != "oscuro"
    assert _fondo(p) == CLARO, "without a theme chosen the app is light even with the phone in dark"

    p.locator("nav.pestanas .pestana", has_text="Ajustes").click()
    interruptor = p.get_by_role("switch", name="Tema oscuro")
    expect(interruptor).to_have_attribute("aria-checked", "false")
    assert _fondo(p) == CLARO
    interruptor.click()
    expect(interruptor).to_have_attribute("aria-checked", "true")
    expect(p.locator("html")).to_have_attribute("data-tema", "oscuro")
    assert _fondo(p) == NEGRO, "the switch turns it black at once"
    capturar(p, "120-ajustes-interruptor-oscuro")

    p.reload()  # reopening: as it was left
    expect(p.get_by_role("switch", name="Tema oscuro")).to_have_attribute("aria-checked", "true")
    assert _fondo(p) == NEGRO
    for sitio in ("Hoy", "Nutrición", "Fitness"):  # every screen
        p.locator("nav.pestanas .pestana", has_text=sitio).click()
        expect(p.locator("html")).to_have_attribute("data-tema", "oscuro")
        assert _fondo(p) == NEGRO, sitio
    p.reload()
    assert _fondo(p) == NEGRO

    p.locator("nav.pestanas .pestana", has_text="Ajustes").click()
    p.get_by_role("switch", name="Tema oscuro").click()  # and back to light
    expect(p.get_by_role("switch", name="Tema oscuro")).to_have_attribute("aria-checked", "false")
    assert _fondo(p) == CLARO
    p.reload()
    assert _fondo(p) == CLARO


def test_abrir_oscuro_es_la_app_en_oscuro_de_verdad(servidor, abrir):  # unit 137 · R1 (portante), R2
    """`abrir(oscuro=True)` alone, with no theme set by the test: the app in dark from the first paint, on every
    screen and after a reload; `telefono_oscuro=True` alone keeps the app in light."""
    servidor.dia_de_prueba()
    p = abrir(servidor, oscuro=True)
    expect(p.locator("html")).to_have_attribute("data-tema", "oscuro")
    assert _fondo(p) == NEGRO, "oscuro=True must show the app in dark, not only the phone"
    p.locator("nav.pestanas .pestana", has_text="Ajustes").click()
    expect(p.get_by_role("switch", name="Tema oscuro")).to_have_attribute("aria-checked", "true")
    p.reload()
    expect(p.locator("html")).to_have_attribute("data-tema", "oscuro")
    assert _fondo(p) == NEGRO

    q = abrir(servidor, telefono_oscuro=True)  # waits for the day painted (body[data-dia])
    assert q.evaluate("document.documentElement.dataset.tema || ''") != "oscuro"
    assert _fondo(q) == CLARO, "telefono_oscuro=True alone: the app never told anything, light"


@TEMAS
def test_contraste_en_los_dos_temas(servidor, abrir, ir_a, tema):  # R1 · R-370: 4,5:1, the lime never as text on white
    _hoy_completa_de_prueba(servidor)
    p = _abrir_hoy(abrir, servidor, tema=tema)
    expect(p.locator("#hoy-semana-plan .fila-deporte")).to_have_count(4)  # unit 174 (R-541): inside the week
    _contraste(p, f"hoy-{tema}")
    ir_a(p, "dia")
    expect(p.locator("#queda-cifra")).not_to_have_text("—")
    _contraste(p, f"dia-{tema}")
    ir_a(p, "ajustes")
    expect(p.get_by_role("switch", name="Tema oscuro")).to_be_visible()
    _contraste(p, f"ajustes-{tema}")


# -- R2 · R-370: the letters, served by the app and there without network --------------------------------------------

def test_letras_de_la_app_sin_pedir_fuera_y_sin_red(servidor, abrir):  # R2
    servidor.dia_de_prueba()
    pedidas: list[str] = []
    p = abrir(servidor, "/", esperar=False, service_worker=True,
              antes=lambda pg: pg.on("request", lambda r: pedidas.append(r.url)))
    expect(p.locator("#hoy-comida .cifra")).not_to_have_text("—")
    familias = p.evaluate("""async () => { await document.fonts.ready;
        return [...document.fonts].filter((f) => f.status === "loaded").map((f) => `${f.family.replace(/"/g, "")} ${f.weight}`); }""")
    assert any(f.startswith("Barlow Condensed") for f in familias), familias
    assert any(f.startswith("Inter") for f in familias), familias
    assert p.evaluate("getComputedStyle(document.body).fontFamily").startswith("Inter")
    assert p.locator("#hoy-comida .cifra").evaluate("e => getComputedStyle(e).fontFamily").startswith(
        '"Barlow Condensed"')
    fuera = [u for u in pedidas if not u.startswith(servidor.url) and not u.startswith(("data:", "blob:"))]
    assert fuera == [], f"asked outside the app: {fuera}"
    assert any("/static/fuentes/" in u and u.endswith(".woff2") for u in pedidas)

    p.wait_for_function("navigator.serviceWorker.controller !== null")
    p.context.set_offline(True)
    p.reload()
    expect(p.locator("nav.pestanas")).to_be_visible()
    sin_red = p.evaluate("""async () => { await document.fonts.ready;
        return [document.fonts.check('700 40px "Barlow Condensed"'), document.fonts.check('400 17px "Inter"'),
                [...document.fonts].filter((f) => f.status === "loaded").map((f) => f.family.replace(/"/g, ""))]; }""")
    assert sin_red[0] and sin_red[1], sin_red
    assert {"Barlow Condensed", "Inter"} <= set(sin_red[2]), sin_red


# -- R3..R7 · C-470..C-476: Hoy completa ---------------------------------------------------------------------------

@TEMAS
def test_hoy_completa(servidor, abrir, capturar, tema):  # R3, R4, R5, R6, R7 · C-470..C-476
    _hoy_completa_de_prueba(servidor)
    p = _abrir_hoy(abrir, servidor, tema=tema)
    assert _fondo(p) == (NEGRO if tema == "oscuro" else CLARO)
    api = p.request.get(servidor.url + "/api/hoy").json()

    # R7 · C-476: on top, the three rings with their state in words; the button stays (unit 174, R-537: no hour)
    llegas = p.locator("#hoy-como-llegas")
    assert llegas.bounding_box()["y"] < p.locator("#hoy-comida").bounding_box()["y"]
    expect(llegas.locator(".anillo svg")).to_have_count(3)
    expect(p.locator("#hoy-sueno")).to_contain_text("Sueño")
    expect(p.locator("#hoy-sueno")).to_contain_text("82")
    expect(p.locator("#hoy-sueno")).to_contain_text("bien")
    expect(p.locator("#hoy-hrv")).to_contain_text("VFC")
    expect(p.locator("#hoy-hrv")).to_contain_text("61")
    expect(p.locator("#hoy-hrv")).to_contain_text("en rango")
    expect(p.locator("#hoy-frescura")).to_contain_text("Forma")
    expect(p.locator("#hoy-frescura .estado-anillo")).not_to_be_empty()
    expect(p.locator("#hoy-garmin-hora")).to_have_count(0)
    expect(llegas).not_to_contain_text("sincronizado")
    expect(p.locator("#hoy-actualizar")).to_have_text("↻ Actualizar Garmin")
    expect(p.locator("#hoy-pulso")).to_have_text("Pulso 48 ppm")  # unit 174: in the line of the weight

    # the training of today (unit 174, R-540: its line in «Esta semana», the session done with a ✓)
    expect(p.locator("#hoy-semana-plan .dia-semana-plan.hoy .sesion-semana-plan")).to_have_text(["Easy Run ✓ hecho"])

    # R3 · C-470 → unit 174 (R-544): «1.300 de N kcal», what is eaten of the objective
    objetivo = f"{round(api['comida']['objetivo_kcal']):,}".replace(",", ".")
    assert round(api["comida"]["queda_kcal"]) > 0
    expect(p.locator("#hoy-comida .grande-hoy")).to_have_text(f"1.300 de {objetivo} kcal")
    expect(p.locator("#hoy-comida")).not_to_contain_text("quedan")

    # R4 · C-472: protein, carbohydrates and fat with what was eaten and a bar, unfolded (unit 174, R-544: the grams
    # eaten in the row; their objective in grams, in the detail)
    macros = p.locator("#hoy-macros-barras .macro-fila")
    expect(macros).to_have_count(3)
    expect(macros.nth(0)).to_contain_text("Proteína")
    expect(macros.nth(0).locator(".cifra-macro")).to_have_text("112 g")
    expect(macros.nth(1)).to_contain_text("Hidratos")
    expect(macros.nth(1).locator(".cifra-macro")).to_have_text("150 g")
    expect(macros.nth(2)).to_contain_text("Grasa")
    expect(macros.nth(2).locator(".cifra-macro")).to_have_text("40 g")
    expect(p.locator("#hoy-macros-barras .barra-macro")).to_have_count(3)
    expect(p.locator("#hoy-macros-semanas")).to_be_hidden()
    p.locator("#hoy-macros").click()  # the 8 weeks, one tap away
    expect(p.locator("#hoy-macros-semanas")).to_be_visible()
    objetivo_p = api["macros"]["hoy"]["proteina"]["objetivo_g"]
    expect(p.locator("#hoy-macros-semanas")).to_contain_text(f"Proteína: objetivo {objetivo_p[0]}–{objetivo_p[1]} g")
    expect(p.locator("#hoy-macros-semanas")).to_contain_text(f"Grasa: objetivo ≥ {api['grasa_objetivo_g']} g")
    expect(p.locator("section#hoy")).to_be_visible()
    p.locator("#hoy-macros").click()

    # R5 · C-473: this week by sport, with «1 de 2» in gym (unit 174, R-541: inside «Esta semana», under the days)
    semana = p.locator("#hoy-semana-plan .semana-hoy")
    expect(semana.locator(".fila-deporte")).to_have_count(4)
    expect(semana.locator(".fila-deporte").nth(0)).to_contain_text("Natación")
    expect(semana.locator(".fila-deporte").nth(0)).to_contain_text("2,4 km")
    expect(semana.locator(".fila-deporte").nth(1)).to_contain_text("Bici")
    expect(semana.locator(".fila-deporte").nth(1)).to_contain_text("3 h 10")
    expect(semana.locator(".fila-deporte").nth(2)).to_contain_text("Carrera")
    expect(semana.locator(".fila-deporte").nth(2)).to_contain_text("24 km")
    expect(semana.locator(".fila-deporte").nth(3)).to_contain_text("Gimnasio")
    expect(semana.locator(".fila-deporte").nth(3)).to_contain_text("1 de 2")
    # unit 174 (R-539): the «N de M» of the week is its header now (what was done of the sessions planned)
    expect(p.locator("#hoy-semana-plan-linea")).to_have_text("19–25 oct · 5 de 6")  # P-20261217-b7d9b4a4: only the dates

    # R6 · C-474, C-475: the next race and the weight with its trend
    expect(p.locator("#hoy-carrera")).to_be_visible()
    # unit 160 (R-496, R-497): one line each, without the big figure, the objective nor the chart
    expect(p.locator("#hoy-carrera")).to_contain_text("Maratón de Valencia · en 4 días")
    expect(p.locator("#hoy-carrera")).not_to_contain_text("objetivo")
    expect(p.locator("#hoy-peso")).to_contain_text("71,4 kg · −0,6 en 14 d")
    expect(p.locator("#hoy-peso svg")).to_have_count(0)

    # unit 167 (R-98, C-139) → unit 174: no «Entreno de hoy»; «Cómo llegas» navigates and Comida opens its detail
    expect(p.locator("section#hoy .tarjeta-hoy")).to_have_count(2)
    expect(p.locator("#hoy-entreno")).to_have_count(0)
    _sin_scroll(p, f"hoy-{tema}")
    capturar(p, f"120-hoy-{tema}", completa=True)
    capturar(p, f"120-hoy-arriba-{tema}")


def test_kcal_por_encima_y_sin_carrera_ni_peso(servidor, abrir):  # R3 · C-471; R6: without a race nor a weight
    servidor.apuntar("Paella", HOY, 900, 2300)
    p = _abrir_hoy(abrir, servidor)
    api = p.request.get(servidor.url + "/api/hoy").json()
    encima = -round(api["comida"]["queda_kcal"])
    assert encima > 0
    # unit 174 (R-544): «2.300 de N kcal», in red past the objective
    expect(p.locator("#hoy-comida .grande-hoy")).to_have_text(
        f"2.300 de {round(api['comida']['objetivo_kcal']):,} kcal".replace(",", "."))
    expect(p.locator("#hoy-comida")).to_have_class(re.compile(r"\bpasado\b"))
    expect(p.locator("#hoy-carrera")).to_be_hidden()  # no plan: no card
    expect(p.locator("#hoy-peso")).to_be_hidden()  # no weight: no card
    expect(p.locator("#hoy-semana-plan .fila-deporte")).to_have_count(4)
    expect(p.locator("#hoy-semana-plan .semana-hoy")).not_to_contain_text(" de ")  # nothing foreseen: no «N de M»


def test_la_cifra_grande_de_nutricion_en_positivo(servidor, abrir):  # R3 · C-470, C-471 (Nutrición › Día)
    servidor.dia_de_prueba()
    p = abrir(servidor)
    expect(p.locator("#queda .cifra")).to_have_text("A 1.040 kcal del objetivo")
    for parte in ("#queda .etiqueta", "#queda .cifra"):  # the figure (the bar's «con lo hecho» line is out of scope)
        expect(p.locator(parte)).not_to_contain_text("quedan")
    servidor.apuntar("Paella", HOY, 900, 2300)  # 760 + 2.300 = 3.060 of 1.800: 1.260 above
    p.reload()
    expect(p.locator("#queda .cifra")).to_have_text("1.260 kcal por encima del objetivo")
    expect(p.locator("#queda")).to_have_class(__import__("re").compile(r"\bpasado\b"))


# -- R8: the rest of the app in the two themes, and the cards of Hoy taking to their place --------------------------

@TEMAS
def test_lo_de_al_lado_en_los_dos_temas(servidor, abrir, ir_a, capturar, tema):  # R8
    _hoy_completa_de_prueba(servidor)
    p = _abrir_hoy(abrir, servidor, tema=tema)
    for sitio in ("dia", "balance", "recetas", "fitness"):
        ir_a(p, sitio)
        expect(p.locator(f"section#{sitio}")).to_be_visible()
        assert _fondo(p) == (NEGRO if tema == "oscuro" else CLARO), sitio
        p.wait_for_timeout(300)
        _sin_scroll(p, f"{sitio}-{tema}")
        capturar(p, f"120-{sitio}-{tema}", completa=True)
    p.locator("#fitness-partes a", has_text="Plan").click()
    expect(p.locator("#fitness-plan")).to_be_visible()
    _sin_scroll(p, f"plan-{tema}")
    capturar(p, f"120-plan-{tema}", completa=True)
    ir_a(p, "ajustes")
    expect(p.get_by_role("switch", name="Tema oscuro")).to_have_attribute(
        "aria-checked", "true" if tema == "oscuro" else "false")
    _sin_scroll(p, f"ajustes-{tema}")
    capturar(p, f"120-ajustes-{tema}", completa=True)


def test_las_tarjetas_de_hoy_llevan_a_su_sitio(servidor, abrir):  # R8
    _hoy_completa_de_prueba(servidor)
    p = _abrir_hoy(abrir, servidor)
    # unit 167 (R-98, C-139, R-496..R-498): the race is opened before tapping its line, and the weight is its own
    # line inside «Cómo llegas». Unit 174: the food goes to Día by «Ver Nutrición ›» (tapping it opens its detail,
    # R-544) and «Esta semana» by its days (R-542: a day without anything done, that day in Fitness › Plan)
    for tarjeta, url, visible in (("#hoy-comida .ver-mas", "#dia", "section#dia"),
                                  ("#hoy-como-llegas h2", "#fitness", "section#fitness"),
                                  ("#hoy-semana-plan .dia-semana-plan[data-fecha='2026-10-25'] .letra-dia",
                                   "#fitness/plan", "#fitness-plan"),
                                  ("#hoy-carrera-linea", "#fitness/plan", "#fitness-plan"),
                                  ("#hoy-peso", "#balance", "section#balance")):
        if tarjeta == "#hoy-carrera-linea":
            p.locator("#hoy-carrera summary").click()
        p.locator(tarjeta).first.click()
        expect(p).to_have_url(f"{servidor.url}/{url}")
        expect(p.locator(visible)).to_be_visible()
        p.locator("nav.pestanas .pestana", has_text="Hoy").click()
        expect(p.locator("section#hoy")).to_be_visible()
