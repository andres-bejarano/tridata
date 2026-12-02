"""Unit 122 in a real Chromium at 390 × 844: Nutrición › Día and Ajustes with the look of 2026-12-02.

Plans `ver-dia-movil` REC-62: R-377..R-382 · C-477..C-482. R1..R7 of the unit. On top, «Objetivo del día» with two
bars: the day's (it supposes 10.000 steps and the planned training) and «Ahora, sin suponer» (only what is done), with
no paragraph under them and no −30/−20/−10; tapping them opens «ajustar el día», which reads top to bottom (the
expenditure as a sum, the objective, the planned training, the levels with what is left, and folded «cómo se
calcula»). Each section of the day and the supplements come folded with how many things and their kcal; the balance
reads «Balance de hoy …» and «Media de la semana …»; each food is a row (name, then quantity and origin small, kcal on
the right). Ajustes gets a header with the app's illustration and its data, the theme switch and groups with a
coloured icon. Uses the `conftest.py` of unit 010 («today» is Wednesday 2026-10-21; Garmin is a `MagicMock`).
Invented data only.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import DailyStats  # noqa: E402
from tridata.nutricion import Alimento  # noqa: E402
from tridata.nutricion.suplementacion import Suplementacion  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py, a Wednesday
AHORA = datetime(2026, 10, 21, 10, 0)
TEMAS = pytest.mark.parametrize("tema", ["claro", "oscuro"])
CLAVE_TEMA = "tridata.tema"

# WCAG 2.x, the same check as unit 120: each visible text against the first opaque background behind it (4,5:1)
_CONTRASTE = """(raiz) => {
  const canales = (c) => (c.match(/[\\d.]+/g) || []).map(Number);
  const lum = (c) => { const [r, g, b] = canales(c).slice(0, 3).map((v) => { v /= 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const opaco = (c) => { const k = canales(c); return k.length < 4 || k[3] > 0.5; };
  const fondo = (e) => { for (let n = e; n; n = n.parentElement) { const b = getComputedStyle(n).backgroundColor;
    if (opaco(b) && !/^rgba\\(0, 0, 0, 0\\)$/.test(b)) return b; } return getComputedStyle(document.documentElement).backgroundColor; };
  const tenue = (e) => { for (let n = e; n; n = n.parentElement) if (parseFloat(getComputedStyle(n).opacity) < 1) return true; return false; };
  const malos = [];
  for (const e of document.querySelectorAll(`${raiz} *`)) {
    if (e.closest("svg, [hidden], [aria-hidden='true'], script, style")) continue;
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
    def antes(pagina) -> None:
        if tema == "oscuro":
            pagina.add_init_script(f"try {{ localStorage.setItem('{CLAVE_TEMA}', 'oscuro'); }} catch (e) {{}}")
    return antes


def _kcal(n: float) -> str:
    """kcal as the app writes them: whole, with the thousands dot."""
    return f"{abs(round(n)):,}".replace(",", ".")


def _pct(p: float) -> str:
    numero = f"{round(abs(p), 1):g}".replace(".", ",")
    return ("+" if p > 0 else "−" if p < 0 else "") + numero


def _signo(n: float) -> str:
    return ("+" if round(n) > 0 else "−" if round(n) < 0 else "") + _kcal(n)


def _cifra(objetivo: float, comido: float) -> str:  # P-20261202-bd4a6935: «a N» short of it, «+N» past it
    resto = round(objetivo - comido)
    return f"+{_kcal(-resto)}" if resto < 0 else f"a {_kcal(resto)}"


def _frase(objetivo: float, comido: float, *, del_objetivo: bool) -> str:
    resto = round(objetivo - comido)
    cola = " del objetivo" if del_objetivo else ""
    return f"{_kcal(-resto)} kcal por encima{cola}" if resto < 0 else f"A {_kcal(resto)} kcal{cola}"


def _dia(p) -> dict:
    return p.evaluate("() => fetch('/api/dia').then((r) => r.json())")


def _anadir(servidor, nombre: str, gramos: float, kcal: float, seccion: str, *, postre: bool = False) -> dict:
    a = servidor.registro.anadir(Alimento(nombre=nombre, dia=HOY, cantidad=gramos, unidad="g", kcal=kcal), HOY)
    servidor.registro.mover_seccion(a["id"], seccion)
    if postre:
        servidor.registro.marcar_postre(a["id"], True)
    return a


def _dia_de_r1(servidor) -> None:
    """The day of R1: 3.248 steps of Garmin, a planned swim of 400 kcal and 2.100 kcal eaten."""
    servidor.hoy_con_garmin(3248, 400)
    _anadir(servidor, "Avena de prueba", 100, 800, "desayuno")
    _anadir(servidor, "Arroz de prueba", 300, 1300, "comida")


# -- R1 · R-377, C-477: two bars, no paragraph -------------------------------------------------------------------

@TEMAS
def test_dos_barras_sin_parrafo(servidor, abrir, capturar, tema):  # R1 · R-377, C-477
    _dia_de_r1(servidor)
    p = abrir(servidor, antes=_con_tema(tema))
    expect(p.locator("#queda-cifra")).not_to_have_text("—")
    d = _dia(p)
    b, r = d["barra"], d["barra"]["real"]
    assert r is not None and r["objetivo_kcal"] < b["objetivo_kcal"]
    tarjeta = p.locator("#queda")
    expect(tarjeta.locator("#queda-texto")).to_have_text("Objetivo del día")
    # the bar of the day: what it supposes (10.000 steps and the swim) and how far from it
    expect(p.locator("#barra")).to_be_visible()
    expect(p.locator("#barra .barra-nombre")).to_have_text("Objetivo")
    expect(p.locator("#barra-titulo")).to_have_text(_cifra(b["objetivo_kcal"], 2100))
    # under it, the bar of now: only what is done; 2.100 eaten are past it
    expect(p.locator("#barra-ahora")).to_be_visible()
    ahora = _cifra(r["objetivo_kcal"], 2100)
    assert ahora.startswith("+")
    expect(p.locator("#barra-ahora .barra-nombre")).to_have_text("Actual")
    expect(p.locator("#barra-ahora-titulo")).to_have_text(ahora)
    expect(p.locator("#barra-ahora")).to_have_class(re.compile(r"\bpasada\b"))
    assert p.locator("#barra-ahora").bounding_box()["y"] > p.locator("#barra").bounding_box()["y"]
    # no paragraph, no −30/−20/−10 under the bars, no «Te quedan para comer»
    texto = tarjeta.inner_text()
    for viejo in ("Con lo hecho", "si cumples el plan", "Te quedan para comer"):
        assert viejo not in texto, viejo
    expect(tarjeta.locator(".otro")).to_have_count(0)
    capturar(p, f"122-nutricion-barras-{tema}")


# -- R2 · R-378, C-478: «ajustar el día», top to bottom --------------------------------------------------------------

def test_ajustar_el_dia_se_lee_de_arriba_abajo(servidor, abrir, capturar):  # R2 · R-378, C-478
    _dia_de_r1(servidor)
    p = abrir(servidor)
    expect(p.locator("#queda-cifra")).not_to_have_text("—")
    p.locator("#barras").click()  # tapping the bars opens it
    hoja = p.locator("#hoja")
    expect(hoja).to_be_visible()
    ys = [hoja.locator(s).bounding_box()["y"] for s in ("#bloque-gasto", "#objetivo-hoy", "#previsto", "#bloque-nivel",
                                                          "#como-se-calcula", "#bloque-garmin")]
    assert ys == sorted(ys), ys
    # the expenditure as a sum: one line per part and the total, which adds up
    lineas = hoja.locator("#desglose .linea")
    etiquetas = [t.strip() for t in lineas.locator("span:first-child").all_inner_texts()]
    assert etiquetas[0].startswith("Basal"), etiquetas
    assert any(e.startswith("Pasos hechos") for e in etiquetas), etiquetas
    assert any(e.startswith("Pasos supuestos") for e in etiquetas), etiquetas
    assert any(e.startswith("Entreno previsto") for e in etiquetas), etiquetas
    assert etiquetas[-1] == "Total", etiquetas
    cifras = [int(t.replace(".", "").replace("+", "").strip()) for t in lineas.locator("span:last-child").all_inner_texts()]
    assert abs(sum(cifras[:-1]) - cifras[-1]) <= 2, cifras
    assert cifras[-1] == round(_dia(p)["gasto"]["kcal"])
    # the levels with what is left in each
    niveles = hoja.locator("#segmentado button")
    expect(niveles).to_have_count(3)
    for i in range(3):
        expect(niveles.nth(i)).to_contain_text("kcal")
    expect(hoja.locator("#abrir-niveles")).to_be_visible()
    # folded at the end: how it is computed (the basal formula, the kcal per step)
    como = hoja.locator("#como-se-calcula")
    assert como.evaluate("(e) => e.open") is False
    como.locator("summary").click()
    expect(como).to_contain_text("kcal por paso")
    expect(hoja.locator("#actualizar-garmin")).to_be_visible()
    capturar(p, "122-ajustar-el-dia-claro")
    # what could be done there still works: look at another level, and «Ya hecho» of the planned swim
    niveles.nth(0).click()
    expect(niveles.nth(0)).to_have_attribute("aria-pressed", "true")
    hoja.locator("#previsto-quitar").click()
    expect(hoja.locator("#previsto-lista li")).to_have_count(0)
    expect(hoja.locator("#desglose")).not_to_contain_text("Entreno previsto")


# -- R3, R5 · R-379, R-381, C-479, C-481: folded sections and rows ------------------------------------------------

@TEMAS
def test_secciones_plegadas_con_cuantas_y_kcal(servidor, abrir, capturar, tema):  # R3, R5 · R-379, R-381
    for i, (nombre, kcal) in enumerate((("pan", 120), ("aceite", 90), ("tomate", 20), ("jamón", 110), ("café", 40),
                                         ("zumo", 84), ("kiwi", 40))):
        _anadir(servidor, f"{nombre} de prueba", 53 if i == 0 else 30, kcal, "desayuno")
    _anadir(servidor, "lentejas de prueba", 300, 450, "comida")
    _anadir(servidor, "flan de prueba", 100, 130, "comida", postre=True)
    Suplementacion(servidor.db).apuntar(HOY, {"que": "cafe", "forma": "doble", "hora": "10:00", "mg": 130},
                                        hoy=HOY, ahora=AHORA)
    p = abrir(servidor, antes=_con_tema(tema))
    expect(p.locator("#queda-cifra")).not_to_have_text("—")
    desayuno = p.locator("#lista-dia .seccion-cab[data-seccion='desayuno']")
    expect(desayuno.locator(".seccion-nombre")).to_have_text("Desayuno")
    expect(desayuno.locator(".seccion-cuantas")).to_have_text("7 cosas")
    expect(desayuno.locator(".seccion-kcal")).to_have_text("504 kcal")
    expect(desayuno.locator(".seccion-abrir")).to_have_attribute("aria-expanded", "false")
    filas = p.locator("#lista-dia .fila[data-seccion='desayuno']")
    expect(filas).to_have_count(7)
    for i in range(7):
        expect(filas.nth(i)).to_be_hidden()
    comida = p.locator("#lista-dia .seccion-cab[data-seccion='comida']")
    expect(comida.locator(".seccion-cuantas")).to_have_text("2 cosas")
    expect(p.locator("#lista-dia .postre-cab")).to_be_hidden()
    # the supplements, folded too, with how many
    sup = p.locator("#suplementacion")
    expect(sup.locator(".sup-abrir")).to_have_attribute("aria-expanded", "false")
    expect(sup.locator(".sup-cuantas")).to_have_text("1 cosa")
    expect(sup.locator(".toma")).to_be_hidden()
    # «Añadir» and «Cerrar el día» still at hand
    expect(p.locator("#anadir")).to_be_visible()
    expect(p.locator("#cerrar-dia")).to_be_visible()
    capturar(p, f"122-nutricion-plegada-{tema}", completa=True)
    # tapping a section opens it with its foods; the dessert inside its meal
    desayuno.locator(".seccion-abrir").click()
    expect(desayuno.locator(".seccion-abrir")).to_have_attribute("aria-expanded", "true")
    for i in range(7):
        expect(filas.nth(i)).to_be_visible()
    comida.locator(".seccion-abrir").click()
    expect(p.locator("#lista-dia .postre-cab[data-seccion='comida']")).to_be_visible()
    expect(p.locator("#lista-dia .fila[data-seccion='comida']", has_text="flan de prueba")).to_be_visible()
    sup.locator(".sup-abrir").click()
    expect(sup.locator(".toma")).to_be_visible()
    # R5: name on top, quantity small under it, kcal on the right, a thin line between rows
    pan = filas.nth(0)
    expect(pan.locator(".que strong")).to_have_text("pan de prueba")
    expect(pan.locator(".que .detalle")).to_contain_text("53 g")
    expect(pan.locator(".kcal")).to_have_text("120")
    nombre_y, detalle_y = pan.locator(".que strong").bounding_box()["y"], pan.locator(".que .detalle").bounding_box()["y"]
    assert detalle_y > nombre_y
    assert pan.locator(".kcal").bounding_box()["x"] > pan.locator(".que").bounding_box()["x"]
    assert filas.nth(1).evaluate("(e) => getComputedStyle(e).borderTopWidth") == "1px"
    capturar(p, f"122-nutricion-abierta-{tema}", completa=True)
    # tapping a food does what it did: its card
    pan.click()
    expect(p.locator("#lista-dia .tarjeta")).to_be_visible()
    expect(p.locator("#lista-dia .tarjeta").get_by_role("button", name="Guardar cambios")).to_be_visible()


# -- R4 · R-380, C-480: the balance said plainly ---------------------------------------------------------------------

def test_balance_en_claro(servidor, abrir, capturar):  # R4 · R-380, C-480
    servidor.semana_de_prueba()
    p = abrir(servidor)
    expect(p.locator("#queda-cifra")).not_to_have_text("—")
    c = _dia(p)["cierre"]
    cierre = p.locator("#cierre")
    expect(cierre.locator("#cierre-balance")).to_have_text(
        f"Balance de hoy {_signo(c['balance_kcal'])} kcal ({_pct(c['balance_pct'])} %)")
    expect(cierre.locator("#cierre-balance-nota")).to_have_text("según el gasto estimado")
    s = c["semana"]
    assert s["dias"] == 2
    expect(cierre.locator("#cierre-semana")).to_have_text(f"Media de la semana {_signo(s['balance_medio_kcal'])} kcal/día (2 días)")
    texto = p.locator("#dia").inner_text()
    for viejo in ("Tu día", "balance hasta ahora", "Abierto"):
        assert viejo not in texto, viejo
    cierre.scroll_into_view_if_needed()
    capturar(p, "122-balance-de-hoy")
    # Monday, closed with Garmin: the balance of the day with the real expenditure
    p.locator("#anterior").click()
    expect(p.locator("body")).to_have_attribute("data-dia", (HOY - timedelta(days=1)).isoformat())
    p.locator("#anterior").click()
    expect(p.locator("body")).to_have_attribute("data-dia", (HOY - timedelta(days=2)).isoformat())
    expect(cierre.locator("#cierre-balance")).to_contain_text("Balance del día")
    expect(cierre.locator("#cierre-balance-nota")).to_have_text("con el gasto real de Garmin")


# -- R6 · R-382, C-482: Ajustes ------------------------------------------------------------------------------------

@TEMAS
def test_ajustes_con_cabecera_tema_y_grupos(arrancar, abrir, capturar, tema):  # R6 · R-382, C-482
    servidor = arrancar({"edad": 38, "altura_cm": 178})
    servidor.pesos.apuntar(HOY, 72.4, hoy=HOY)
    servidor.ajustes.anadir_carrera("Triatlón de prueba", (HOY + timedelta(days=4)).isoformat(), 1)
    p = abrir(servidor, "/ajustes", antes=_con_tema(tema))
    cabecera = p.locator("#cabecera-ajustes")
    expect(cabecera).to_be_visible()
    assert "icono-app" in cabecera.locator("img").get_attribute("src")
    expect(cabecera.locator("#cabecera-datos")).to_have_text("38 años · 1,78 m · 72,4 kg")
    expect(cabecera.locator("#cabecera-carrera")).to_have_text("Triatlón de prueba en 4 días")
    iconos = p.locator(".icono-grupo")
    assert iconos.count() >= 6
    fondos = {iconos.nth(i).evaluate("(e) => getComputedStyle(e).backgroundColor") for i in range(iconos.count())}
    assert "rgba(0, 0, 0, 0)" not in fondos and len(fondos) >= 4, fondos
    assert p.evaluate(_CONTRASTE, "main") == []
    capturar(p, f"122-ajustes-{tema}", completa=True)
    # every setting is still there and works: the age, changed from today
    p.locator("#perfil .ajuste", has_text="Edad").click()
    p.locator("#perfil .tarjeta input").first.fill("39")
    p.locator("#perfil .tarjeta").get_by_role("button", name="Guardar").click()
    expect(p.locator("#mensaje")).to_contain_text("Guardado")
    expect(cabecera.locator("#cabecera-datos")).to_have_text("39 años · 1,78 m · 72,4 kg")
    # the theme switch turns the app the other colour at once
    interruptor = p.locator("#tema-oscuro")
    antes = p.evaluate("() => document.documentElement.dataset.tema || 'claro'")
    interruptor.click()
    despues = p.evaluate("() => document.documentElement.dataset.tema || 'claro'")
    assert antes != despues


# -- R7: the limits --------------------------------------------------------------------------------------------------

@TEMAS
def test_dia_vacio_futuro_y_temas(servidor, abrir, capturar, tema):  # R7 · R-370
    p = abrir(servidor, antes=_con_tema(tema))
    expect(p.locator("#queda-cifra")).not_to_have_text("—")
    # nothing eaten and no steps yet: both bars at zero, no errors
    expect(p.locator("#barra-ahora")).to_be_visible()
    for relleno in ("#barra-relleno", "#barra-ahora-relleno"):
        assert p.locator(relleno).evaluate("(e) => e.getBoundingClientRect().width") == 0, relleno
    assert p.evaluate(_CONTRASTE, "#dia") == []
    p.locator("#barras").click()
    expect(p.locator("#hoja")).to_be_visible()
    assert p.evaluate(_CONTRASTE, "#hoja") == []
    capturar(p, f"122-ajustar-el-dia-{tema}")
    p.locator("#cerrar-hoja").click()
    # a day to come: only the bar of the day's objective (there is no «now»)
    p.locator("#siguiente").click()
    expect(p.locator("body")).to_have_attribute("data-dia", (HOY + timedelta(days=1)).isoformat())
    expect(p.locator("#barra")).to_be_visible()
    expect(p.locator("#barra-ahora")).to_be_hidden()
    capturar(p, f"122-dia-futuro-{tema}")


def test_dia_con_garmin_sin_pasos_ni_comida(servidor, abrir):  # R7: steps at zero from Garmin, nothing eaten
    servidor.store.save_daily_stats(DailyStats(stat_date=HOY, steps=0, total_calories=None))
    p = abrir(servidor)
    expect(p.locator("#barra-ahora-titulo")).to_contain_text("a ")
    assert p.locator("#barra-ahora-relleno").evaluate("(e) => e.getBoundingClientRect().width") == 0


# -- unit 128 (P-20261202-bd4a6935; R-371, R-377, R-378 of map v60) ----------------------------------------------

def test_128_dos_filas_sin_cifra_grande(servidor, abrir):  # R1 (128) · R-377, R-371, C-477
    _dia_de_r1(servidor)
    p = abrir(servidor)
    expect(p.locator("#queda-cifra")).not_to_have_text("—")
    # the big figure and «comido» stay only for screen readers: no visible box
    for oculto in ("#queda .cifra", "#barras > .barra-pie"):
        caja = p.locator(oculto).evaluate("(e) => { const r = e.getBoundingClientRect(); return [r.width, r.height]; }")
        assert max(caja) <= 1, (oculto, caja)
    # two rows glued together: word, bar and figure on one line each
    o, a = p.locator("#barra").bounding_box(), p.locator("#barra-ahora").bounding_box()
    assert 0 <= a["y"] - (o["y"] + o["height"]) <= 12, (o, a)
    for fila in ("#barra", "#barra-ahora"):
        nombre = p.locator(f"{fila} .barra-nombre").bounding_box()
        cifra = p.locator(f"{fila} .barra-cifra").bounding_box()
        assert abs((nombre["y"] + nombre["height"] / 2) - (cifra["y"] + cifra["height"] / 2)) < 8, fila
    # past it: the figure turns red, like its bar
    rojo = p.locator("#barra-ahora .barra-cifra").evaluate("(e) => getComputedStyle(e).color")
    peligro = p.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--peligro').trim()")
    muestra = p.evaluate("(c) => { const d = document.createElement('i'); d.style.color = c; document.body.append(d); "
                         "const v = getComputedStyle(d).color; d.remove(); return v; }", peligro)
    assert rojo == muestra


def test_128_objetivo_compacto_con_su_i(servidor, abrir):  # R2, R3 (128) · R-378
    p = abrir(servidor)
    p.set_viewport_size({"width": 375, "height": 812})
    expect(p.locator("#queda-cifra")).not_to_have_text("—")
    p.locator("#barras").click()
    expect(p.locator("#hoja")).to_be_visible()
    # the three actions in one row
    ys = [p.locator(f"#{b}").bounding_box()["y"] for b in ("abrir-pct", "objetivo-mantenimiento", "objetivo-plan")
          if p.locator(f"#{b}").is_visible()]
    assert len(ys) >= 2 and max(ys) - min(ys) < 2, ys
    # the explanations fold behind the «i»
    expect(p.locator("#objetivo-notas")).to_be_hidden()
    p.locator("#objetivo-info").click()
    expect(p.locator("#objetivo-notas")).to_be_visible()
    expect(p.locator("#objetivo-info")).to_have_attribute("aria-expanded", "true")
    p.locator("#objetivo-info").click()
    expect(p.locator("#objetivo-notas")).to_be_hidden()
    # the same actions as before: −15 % for today
    p.locator("#abrir-pct").click()
    p.locator("#objetivo-pct").fill("-15")
    p.locator("#objetivo-guardar").click()
    expect(p.locator("#objetivo-valor")).to_have_text("−15 % · hoy")
