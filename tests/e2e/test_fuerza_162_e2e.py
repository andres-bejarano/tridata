"""Unit 162 (REC-81 of `apuntar-fuerza`, E2E-36, C-591, C-593, C-596, C-598, C-628..C-630) in a real Chromium.

The phone at 390 × 844, light and dark: the session of strength opened from Hoy, Fitness and the plan; «Repetir la
última», 62,5 and «no lo hice» with its note, «Guardar», the labels, the sheet of the progression (Sentadilla in kg,
Dominadas in reps), the suggestion «sent» and the plan with «Lo hecho». The computer at 1440 and 1280, light and dark:
the filter «Fuerza», its mark «F», the table with labels and mini charts, the tabs that change the big chart, «Cómo
vas este mes» and «Esta semana»; a run still opens with its strips. Uses the `conftest.py` of unit 010 («today» is
Wednesday 2026-10-21). Every value is invented. Unit 174 (R-539, R-542): from Hoy, the session opens from today's line
in «Esta semana» (there is no «Entreno de hoy» any more).
"""
from __future__ import annotations

import math
from datetime import date, datetime

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402
from test_hoy_completa_120_e2e import _CONTRASTE, _abrir_hoy, _sin_scroll  # noqa: E402

from tridata.fuerza import Fuerza  # noqa: E402
from tridata.models import Activity  # noqa: E402
from tridata.plan import Planes  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py, a Wednesday
RELOJ = datetime(2026, 10, 21, 10, 0, 0)
TEMAS = pytest.mark.parametrize("tema", ["claro", "oscuro"])
CAPTURA = "fuerza-162"


def _gym(ident: str, dia: str, nombre: str, minutos: int, hora: str, pulso: float, kcal: float | None = None):
    return Activity(activity_id=ident, activity_date=date.fromisoformat(dia), activity_type="strength_training",
                    name=nombre, duration_seconds=minutos * 60, avg_hr=pulso, calories=kcal,
                    start_time_local=f"{dia}T{hora}:00")


def _sembrar(servidor, *, hoy_apuntado: bool = False) -> None:
    """Four sessions written down (Thursday 8, Monday 12, Thursday 15 and Monday 19: Sentadilla 55 → 57,5 → 60, Dominadas at
    body weight, Peso muerto, Remo), today a «Fuerza» of Garmin of 55 min not written down, and a plan with the gym."""
    servidor.store.save_activities([
        _gym("g-12", "2026-10-12", "Fuerza pierna", 50, "19:00", 104),
        _gym("g-15", "2026-10-15", "Fuerza torso", 45, "18:30", 108),
        _gym("g-19", "2026-10-19", "Fuerza pierna", 55, "18:45", 110),
        _gym("g-hoy", "2026-10-21", "Fuerza", 55, "18:40", 112, 310),
    ])
    # today's HR second by second (invented: sets and rests around 112) for the card «Pulso» (decision of 16-12)
    n = 55 * 60
    servidor.store.guardar_detalle("g-hoy", {
        "t": [float(i) for i in range(n)], "distancia": [None] * n, "velocidad": [None] * n, "altura": [None] * n,
        "potencia": [None] * n, "pulso": [round(112 + 16 * math.sin(i / 38) + i / 300, 1) for i in range(n)]})
    f = Fuerza(servidor.db)
    f.guardar(date(2026, 10, 8), None, [  # «sin actividad de Garmin»: the best Dominadas so far (7)
        {"nombre": "Dominadas", "series": [{"reps": 7}, {"reps": 6}, {"reps": 5}], "peso_corporal": True}],
        RELOJ, origen="andres")
    f.guardar(date(2026, 10, 12), "g-12", [
        {"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 55},
        {"nombre": "Dominadas", "series": [{"reps": 6}, {"reps": 5}, {"reps": 5}], "peso_corporal": True}],
        RELOJ, origen="andres")
    f.guardar(date(2026, 10, 15), "g-15", [
        {"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 57.5},
        {"nombre": "Dominadas", "series": [{"reps": 7}, {"reps": 6}, {"reps": 5}], "peso_corporal": True},
        {"nombre": "Peso muerto", "series": 3, "reps": 6, "kg": 75}], RELOJ, origen="andres")
    f.guardar(date(2026, 10, 19), "g-19", [
        {"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 60},
        {"nombre": "Peso muerto", "series": 3, "reps": 6, "kg": 80},
        {"nombre": "Remo con barra", "series": 3, "reps": 10, "kg": 40}], RELOJ, origen="andres")
    if hoy_apuntado:
        f.guardar(HOY, "g-hoy", [
            {"nombre": "Sentadilla", "series": 4, "reps": 8, "kg": 62.5},
            {"nombre": "Peso muerto", "series": 3, "reps": 6, "kg": 80},
            {"nombre": "Remo con barra", "no_hecho": True, "nota": "molestia en el hombro"}], RELOJ, origen="andres")
    Planes(servidor.db).crear({
        "nombre": "plan inventado",
        "apartados": [{"titulo": "Objetivos", "parte": "objetivos"}, {"titulo": "Semanas", "parte": "previsto"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón inventado", "fecha": "2026-12-06", "objetivo": "",
                      "estado": "", "principal": True}],
        "semanas": [{"apartado": 1, "n": n, "desde": d, "hasta": h, "previsto_s": 5 * 3600, "clave": "",
                     "hecho_plan_s": None, "hecho_plan_km": None}
                    for n, d, h in ((1, "2026-10-12", "2026-10-18"), (2, "2026-10-19", "2026-10-25"))],
        "sesiones": [{"apartado": 1, "fecha": f, "titulo": t, "bloques": b, "clave": False} for f, t, b in (
            ("2026-10-15", "Gimnasio · torso", ["Sentadilla, peso muerto y dominadas"]),
            ("2026-10-19", "Gimnasio · pierna", ["Sentadilla, peso muerto y remo"]),
            ("2026-10-21", "Gimnasio · pierna", ["Sentadilla, peso muerto y remo"]))]},
        datetime(2026, 10, 1, 9, 0))


def _botones_44(p, raiz: str) -> None:
    bajos = p.evaluate("""(raiz) => [...document.querySelectorAll(raiz + ' button')]
      .filter((b) => b.offsetParent !== null && !b.closest('dialog:not([open])'))
      .map((b) => [b.textContent.trim(), b.getBoundingClientRect().height]).filter(([, h]) => h < 44)""", raiz)
    assert bajos == [], f"buttons under 44 px in {raiz}: {bajos}"


def _bien(p, pantalla: str) -> None:
    _sin_scroll(p, pantalla)
    malos = p.evaluate(_CONTRASTE)
    assert malos == [], f"{pantalla}: texts under 4,5:1: {malos}"


# -- the phone --------------------------------------------------------------------------------------------------------

@TEMAS
def test_movil_de_hoy_a_apuntar_y_la_progresion(servidor, abrir, capturar, tema):  # E2E-36 · R1-R4, R6, R8, R9, R11
    _sembrar(servidor)
    p = _abrir_hoy(abrir, servidor, tema=tema)

    # R1 · C-591: the row «Fuerza» of today's training opens its session — unit 174 (R-539, R-542): today's training
    # is its line in «Esta semana» (the gym session of the plan, done, with its ✓), and it opens the same session
    fila = p.locator("#hoy-semana-plan .dia-semana-plan.hoy a.sesion-semana-plan")
    expect(fila).to_have_text("Gym ✓ hecho")
    fila.click()
    expect(p).to_have_url(f"{servidor.url}/#fitness/fuerza/2026-10-21/g-hoy")
    pantalla = p.locator("#fitness-fuerza")
    expect(pantalla).to_be_visible()
    expect(pantalla.locator("#fuerza-volver")).to_have_text("‹ Fitness")
    expect(pantalla.locator("#fuerza-fecha")).to_have_text("Miércoles 21 de octubre · 18:40")
    expect(pantalla.locator("#fuerza-titulo")).to_have_text("Fuerza")
    cifras = pantalla.locator("#fuerza-cifras .cifra-fuerza")
    expect(cifras).to_have_count(4)
    expect(cifras.nth(0)).to_contain_text("Tiempo")
    expect(cifras.nth(0)).to_contain_text("55")
    expect(cifras.nth(3)).to_contain_text("112")
    expect(pantalla.locator("#fuerza-fuente")).to_contain_text("310 kcal, de Garmin")
    expect(pantalla.locator("#fuerza-vacio")).to_have_text("Aún no has apuntado nada de esta sesión.")
    expect(pantalla.locator("#fuerza-previsto")).to_contain_text("Gimnasio · pierna")
    expect(pantalla.locator("#fuerza-repetir")).to_be_visible()
    expect(pantalla.locator("#fuerza-apuntar")).to_be_visible()
    _bien(p, "sesión vacía")
    _botones_44(p, "#fitness-fuerza")
    capturar(p, f"{CAPTURA}-movil-1-sesion-vacia-{tema}", completa=True)

    # R3 · C-593: «Repetir la última» fills the form with Monday 19, each with «‹ última», nothing saved yet
    pantalla.locator("#fuerza-repetir").click()
    form = p.locator("#fuerza-form")
    expect(form).to_be_visible()
    expect(form.locator("#fuerza-copiado")).to_have_text("Copiado de la última (lunes 19): cambia solo lo distinto.")
    tarjetas = form.locator(".ej-form")
    expect(tarjetas).to_have_count(3)
    expect(tarjetas.nth(0).locator(".ej-nombre")).to_have_value("Sentadilla")
    expect(tarjetas.nth(0).locator(".ej-ultima")).to_have_text("‹ última: 4 × 8 · 60")
    expect(tarjetas.nth(0).locator(".ej-kg")).to_have_value("60")
    _bien(p, "apuntar")
    _botones_44(p, "#fuerza-form")
    capturar(p, f"{CAPTURA}-movil-2-apuntar-{tema}", completa=True)

    # R2 · R9: 62,5 and the row «no lo hice» with its note; «Guardar» goes back to the session with what was saved
    tarjetas.nth(0).locator(".ej-kg").fill("62,5")
    tarjetas.nth(2).locator(".ej-no-hecho").click()
    tarjetas.nth(2).locator(".ej-nota").fill("molestia en el hombro")
    form.locator("#fuerza-guardar").click()
    expect(form).to_be_hidden()
    filas = pantalla.locator("#fuerza-hecho .ej")
    expect(filas).to_have_count(3)
    expect(filas.nth(0).locator(".nom")).to_have_text("Sentadilla")
    expect(filas.nth(0).locator(".delta b")).to_have_text("62,5")
    expect(filas.nth(0).locator(".etiqueta.record")).to_have_text("récord")
    expect(filas.nth(1).locator(".etiqueta.igual")).to_have_text("igual")
    expect(filas.nth(2)).to_have_class("ej saltado")
    expect(filas.nth(2).locator(".etiqueta.no_hecho")).to_have_text("no lo hice")
    expect(filas.nth(2).locator(".nota")).to_have_text("molestia en el hombro")
    expect(cifras.nth(1)).to_contain_text("7")  # series: 4 + 3
    expect(pantalla.locator("#fuerza-vacio")).to_be_hidden()
    expect(pantalla.locator("#fuerza-repetir")).to_be_hidden()  # written down: «Editar» instead
    # the card «Pulso»: the same curve of the HR as Tus semanas, time axis only (no GPS)
    pulso = pantalla.locator("#fuerza-caja-pulso")
    expect(pulso.locator(".curva-pulso svg")).to_be_visible()
    expect(pulso.get_by_role("button", name="Km")).to_have_count(0)
    _bien(p, "sesión apuntada")
    capturar(p, f"{CAPTURA}-movil-3-sesion-{tema}", completa=True)

    # R8 · C-598: a new exercise, «sent» proposes «Sentadilla»; leaving without «Guardar» saves nothing
    pantalla.locator("#fuerza-apuntar").click()
    expect(form).to_be_visible()
    expect(form.locator(".ej-form")).to_have_count(3)
    form.locator("#fuerza-mas").click()
    nueva = form.locator(".ej-form").last
    nueva.locator(".ej-nombre").fill("sent")
    sugerencia = nueva.locator(".sugerencias button")
    expect(sugerencia).to_have_count(1)
    expect(sugerencia).to_have_text("Sentadilla")
    capturar(p, f"{CAPTURA}-movil-4-sugerencia-{tema}")
    sugerencia.click()
    expect(nueva.locator(".ej-nombre")).to_have_value("Sentadilla")
    form.locator("#fuerza-cancelar").click()
    expect(form).to_be_hidden()
    expect(filas).to_have_count(3)

    # R6 · C-597 · C-628: Sentadilla opens the sheet with the line up to 62,5 (purple) and its last times
    filas.nth(0).click()
    hoja = p.locator("#fuerza-hoja")
    expect(hoja).to_be_visible()
    expect(hoja.locator("#fh-titulo")).to_have_text("Sentadilla")
    expect(hoja.locator("#fh-grande")).to_have_text("62,5 kg")
    expect(hoja.locator("#fh-cambio")).to_have_text("+7,5 kg en 9 días")
    expect(hoja.locator("#fh-grafica svg circle.punto-record")).to_have_count(1)
    expect(hoja.locator("#fh-grafica svg path.relleno")).to_have_count(1)
    veces = hoja.locator("#fh-veces tr")
    expect(veces).to_have_count(4)
    expect(veces.first).to_contain_text("Mié 21/10")
    expect(veces.first).to_contain_text("62,5 kg")
    _sin_scroll(p, "hoja")
    capturar(p, f"{CAPTURA}-movil-5-hoja-sentadilla-{tema}")
    hoja.locator("#fh-cerrar").click()
    expect(hoja).to_be_hidden()

    # R7 · C-629: Dominadas (Thursday 15) by repetitions, with its axis «reps»
    p.evaluate("location.hash = '#fitness/fuerza/2026-10-15/g-15'")
    expect(pantalla.locator("#fuerza-titulo")).to_have_text("Fuerza · Fuerza torso")
    expect(pantalla.locator("#fuerza-caja-pulso")).to_be_hidden()  # no HR second by second: no card
    dominadas = pantalla.locator("#fuerza-hecho .ej", has_text="Dominadas")
    expect(dominadas.locator(".etiqueta.sube")).to_have_text("+1 rep")
    dominadas.click()
    expect(hoja).to_be_visible()
    expect(hoja.locator("#fh-grande")).to_have_text("7 reps")
    expect(hoja.locator("#fh-aviso")).to_have_text("A peso corporal se sigue por repeticiones: tu mejor serie")
    expect(hoja.locator("#fh-grafica svg .eje-unidad")).to_have_text("reps")
    capturar(p, f"{CAPTURA}-movil-6-hoja-dominadas-{tema}")
    p.keyboard.press("Escape")
    expect(hoja).to_be_hidden()

    # «‹ Fitness» goes back to where it was
    pantalla.locator("#fuerza-volver").click()
    expect(p).to_have_url(f"{servidor.url}/#fitness/fuerza/2026-10-21/g-hoy")


@TEMAS
def test_movil_plan_con_lo_hecho_y_fitness(servidor, abrir, capturar, tema):  # R1 · R5 · C-596
    _sembrar(servidor)
    p = _abrir_hoy(abrir, servidor, tema=tema)
    # today, gym in the plan and nothing written down: «Apuntar lo hecho ›»
    p.evaluate("location.hash = '#fitness/plan/2026-10-21'")
    hoy = p.locator('.dia-plan[data-fecha="2026-10-21"]')
    expect(hoy.locator(".apuntar-fuerza")).to_have_text("Apuntar lo hecho ›")
    p.evaluate("location.hash = '#hoy'")  # a new day of the plan is opened from Hoy (unit 160), as Andrés does
    expect(p.locator("section#hoy")).to_be_visible()
    p.evaluate("location.hash = '#fitness/plan/2026-10-15'")
    jueves = p.locator('.dia-plan[data-fecha="2026-10-15"]')
    expect(jueves).to_be_visible()
    hecho = jueves.locator(".fuerza-hecha")
    expect(hecho).to_contain_text("Lo hecho:")
    expect(hecho).to_contain_text("Sentadilla 4 × 8 · 57,5 kg")
    _bien(p, "plan")
    hecho.scroll_into_view_if_needed()
    capturar(p, f"{CAPTURA}-movil-7-plan-{tema}")
    hecho.click()
    expect(p).to_have_url(f"{servidor.url}/#fitness/fuerza/2026-10-15/g-15")
    expect(p.locator("#fuerza-hecho .ej")).to_have_count(3)
    p.locator("#fuerza-volver").click()  # back to the week of the plan, where it was
    expect(jueves.locator(".fuerza-hecha")).to_be_visible()
    expect(p.locator("#fitness-fuerza")).to_be_hidden()

    # Fitness › Tus semanas: the strength session of the week opens its session, not the laps
    p.evaluate("location.hash = '#fitness'")
    p.locator("#fitness-semanas-abrir").click()
    p.locator('#fitness-grafica-semanas g.semana[data-lunes="2026-10-19"]').click()
    fuerza = p.locator('#fitness-semana-lista button.actividad-semana[data-deporte="Fuerza"]').first
    expect(fuerza).to_be_visible()
    fuerza.click()
    expect(p).to_have_url(f"{servidor.url}/#fitness/fuerza/2026-10-21/g-hoy")
    expect(p.locator("#fitness-fuerza")).to_be_visible()


# -- the computer ---------------------------------------------------------------------------------------------------

@pytest.fixture
def escritorio(navegador):
    """`escritorio(servidor, ancho=1440, oscuro=False)` -> a page of a computer at /escritorio (mouse, es-ES)."""
    contextos, errores = [], []

    def _abrir(servidor, ancho: int = 1440, *, oscuro: bool = False):
        contexto = navegador.new_context(viewport={"width": ancho, "height": 900}, locale="es-ES",
                                         timezone_id="Europe/Madrid", color_scheme="dark" if oscuro else "light",
                                         service_workers="block")
        contextos.append(contexto)
        pagina = contexto.new_page()
        pagina.on("pageerror", lambda e: errores.append(str(e)))
        pagina.clock.install(time=RELOJ)
        pagina.goto(servidor.url + "/escritorio")
        return pagina

    yield _abrir
    for c in contextos:
        c.close()
    assert errores == [], f"JavaScript errors on the page: {errores}"


@pytest.mark.parametrize(("ancho", "tema"), [(1440, "claro"), (1440, "oscuro"), (1280, "claro"), (1280, "oscuro")])
def test_escritorio_sesion_de_fuerza(servidor, escritorio, capturar, ancho, tema):  # R10 · R11 · C-630
    _sembrar(servidor, hoy_apuntado=True)
    servidor.store.save_activities([Activity(
        activity_id="rodaje", activity_date=date(2026, 10, 20), activity_type="running", name="Rodaje inventado",
        duration_seconds=2400, distance_meters=8000, avg_hr=140, start_time_local="2026-10-20T08:00:00")])
    p = escritorio(servidor, ancho, oscuro=tema == "oscuro")
    expect(p.locator("#lista-sesiones .sesion-fila").first).to_be_visible()

    # the filter «Fuerza» and the purple «F»
    p.locator('.filtro-deporte button[data-deporte="fuerza"]').click()
    filas = p.locator("#lista-sesiones .sesion-fila")
    expect(filas).to_have_count(4)
    expect(filas.locator(".ico-fuerza")).to_have_count(4)
    expect(filas.first.locator(".ico-fuerza")).to_have_text("F")
    caja = p.locator("#fuerza-escritorio")
    expect(caja).to_be_visible()
    expect(p.locator("#sesion")).to_be_hidden()
    expect(caja.locator(".fe-meta")).to_have_text("Miércoles 21 de octubre · 18:40 · ligada a Garmin")
    expect(caja.locator(".fe-titulo")).to_have_text("FUERZA")
    expect(caja.locator("a.fe-apuntar")).to_have_attribute("href", "/#fitness/fuerza/2026-10-21/g-hoy")
    cifras = caja.locator(".fe-cifras .fe-cifra")
    expect(cifras).to_have_count(5)
    expect(cifras.nth(1)).to_contain_text("2/3")
    expect(cifras.nth(4)).to_contain_text("112")

    # the table: labels in colour and a mini chart each
    filas_tabla = caja.locator(".fe-tabla tbody tr")
    expect(filas_tabla).to_have_count(3)
    expect(filas_tabla.nth(0).locator(".etiqueta.record")).to_have_text("récord")
    expect(filas_tabla.nth(1).locator(".etiqueta.igual")).to_have_text("igual")
    expect(filas_tabla.nth(2).locator(".etiqueta.no_hecho")).to_contain_text("no lo hice")
    expect(filas_tabla.nth(0).locator("svg.mini polyline")).to_have_count(1)
    expect(filas_tabla.nth(0).locator("svg.mini circle.punto-record")).to_have_count(1)

    # the big chart: tabs, line, volume bars, purple record, tooltip, legend
    pestanas = caja.locator(".fe-pestanas button")
    expect(pestanas).to_have_count(2)
    grafica = caja.locator(".fe-grafica")
    expect(grafica).to_have_attribute("data-ejercicio", "Sentadilla")
    expect(grafica.locator("rect.volumen")).to_have_count(4)
    expect(grafica.locator("circle.punto-record")).to_have_count(1)
    expect(caja.locator(".fe-leyenda")).to_contain_text("Volumen")
    grafica.locator("circle.punto").last.hover()
    expect(grafica.locator(".fe-tip")).to_contain_text("62,5 kg")
    expect(grafica.locator(".fe-tip")).to_contain_text("volumen 2,0 t")
    pestanas.filter(has_text="Peso muerto").click()
    expect(grafica).to_have_attribute("data-ejercicio", "Peso muerto")
    filas_tabla.nth(0).click()
    expect(grafica).to_have_attribute("data-ejercicio", "Sentadilla")

    # the column: the month and the week
    mes = caja.locator(".fe-mes .mini")
    expect(mes.filter(has_text="Sentadilla")).to_contain_text("55 → 62,5 kg")
    expect(mes.filter(has_text="Sentadilla").locator(".etiqueta.sube")).to_have_text("+14 %")
    expect(mes.filter(has_text="Remo con barra")).to_contain_text("1 sesión sin hacer")
    expect(caja.locator(".fe-semana")).to_contain_text("2/2")
    _sin_scroll_escritorio(p, ancho)
    capturar(p, f"{CAPTURA}-escritorio-{ancho}-{tema}", completa=True)

    # a run still opens with its own view
    p.locator('.filtro-deporte button[data-deporte="todo"]').click()
    p.locator('#lista-sesiones .sesion-fila[data-id="rodaje"]').click()
    expect(p.locator("#sesion")).to_be_visible()
    expect(caja).to_be_hidden()
    expect(p.locator("#sesion .nombre-sesion")).not_to_have_text("Cargando…")
    expect(p.locator("#vueltas")).to_be_visible()


def _sin_scroll_escritorio(p, ancho: int) -> None:
    real = p.evaluate("document.documentElement.scrollWidth")
    assert real <= ancho, f"horizontal scroll ({real}px)"
