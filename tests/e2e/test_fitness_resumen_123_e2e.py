"""Unit 123 in a real Chromium at 390 × 844, light and dark (REC-63 of `ver-fitness`): Fitness with four blocks — Tu
forma, Tus semanas, the summary of the period and Zapatillas —, the zone colours of the Garmin watch, the screen of
«Tus semanas» (period, «comparar con», the figures with their difference, the chart and the week tapped, its
activities named by what they were) and the limits. Uses the `conftest.py` of unit 010 («today» is Wednesday
2026-10-21). Every value is invented (C-483, C-484, C-485, C-486, C-487).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity  # noqa: E402
from tridata.nutricion import DESDE_SIEMPRE  # noqa: E402
from tridata.plan import Planes  # noqa: E402
from tridata.zapatillas import Zapatillas  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py (a Wednesday)
EN_CURSO = date(2026, 10, 19)
ANTES = date(2026, 10, 12)
TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])
ZONAS = [[55, 120], [121, 140], [141, 155], [156, 168], [169, 180]]
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
GARMIN = ["#9E9E9E", "#3FA9F5", "#43B02A", "#FF8A00", "#E5252A"]
BLOQUES = ["15' calentar", "2x5' a 4:05 (2' rec)", "15' soltar"]


def _sembrar(servidor) -> None:
    """The last 3 months: 56 runs of 1 h 24 (78,4 h, 14 km each, Z2), one a day back from today; the 3 months before:
    50 runs of 1 h 24 (70 h). Today's run was the session «Umbral 2×5′» of the plan; Garmin calls all of them
    «San Sebastián Carrera». Two shoes. The swim that `conftest.py` puts 3 days ago is taken out: these figures are
    only the runs."""
    import sqlite3

    servidor.ajustes.cambiar(PULSO, desde=DESDE_SIEMPRE)
    with sqlite3.connect(servidor.db) as conn:
        conn.execute("DELETE FROM activities WHERE activity_id = 'e2e-natacion'")
    actividades = [Activity(activity_id=f"a{i:02d}", activity_date=HOY - timedelta(days=i), activity_type="running",
                            name="San Sebastián Carrera", duration_seconds=5040, distance_meters=14000, avg_hr=130,
                            start_time_local=f"{(HOY - timedelta(days=i)).isoformat()}T08:00:00")
                   for i in range(56)]
    inicio = date(2026, 4, 24)
    actividades += [Activity(activity_id=f"b{i:02d}", activity_date=inicio + timedelta(days=i),
                             activity_type="running", name="San Sebastián Carrera", duration_seconds=5040,
                             distance_meters=12000, avg_hr=130) for i in range(50)]
    servidor.store.save_activities(actividades)
    Planes(servidor.db).crear({
        "nombre": "Plan de prueba", "apartados": [{"titulo": "Sesiones", "parte": "sesiones_clave"}],
        "carreras": [{"apartado": 0, "nombre": "Maratón de prueba", "fecha": "2026-12-06", "objetivo": "",
                      "estado": "", "principal": True}],
        "sesiones": [{"apartado": 0, "fecha": HOY.isoformat(), "titulo": "Umbral 2×5′", "bloques": BLOQUES,
                      "clave": False}]}, datetime(2026, 10, 1, 9, 0))
    repo = Zapatillas(servidor.db)
    alta = datetime(2026, 10, 21, 9, 0)  # after today's run: no run is added to them
    repo.dar_de_alta("Zapatilla de prueba A", 560, 700, "calidad", alta)
    repo.dar_de_alta("Zapatilla de prueba B", 120, 700, "suave", alta)


def _fitness(servidor, abrir, ir_a, oscuro: bool):
    p = abrir(servidor, "/#dia", oscuro=oscuro)
    ir_a(p, "fitness")
    expect(p.locator("#fitness-grafica-semanas svg")).to_be_visible()
    return p


def _y(p, selector: str) -> float:
    caja = p.locator(selector).bounding_box()
    assert caja is not None, selector
    return caja["y"]


# -- R1 · R-383, C-483: four blocks, in this order, and nothing else -----------------------------------------------

@TEMAS
def test_fitness_ensena_cuatro_bloques_y_nada_mas(servidor, abrir, ir_a, capturar, oscuro):  # R1 · C-483
    _sembrar(servidor)
    p = _fitness(servidor, abrir, ir_a, oscuro)
    forma, semanas = p.locator("#fitness-carga"), p.locator("#fitness-semanas")
    resumen, zapatillas = p.locator("#fitness-resumen"), p.locator("#fitness-zapatillas")
    for bloque in (forma, semanas, resumen, zapatillas):
        expect(bloque).to_be_visible()
    assert _y(p, "#fitness-carga") < _y(p, "#fitness-semanas") < _y(p, "#fitness-resumen") < _y(p, "#fitness-zapatillas")
    for texto in ("Tu forma", "Forma física", "Fatiga", "Frescura", "Analizar"):
        expect(forma).to_contain_text(texto)
    expect(p.locator("#fitness-forma-frase")).not_to_be_empty()
    expect(semanas).to_contain_text("Tus semanas")
    expect(p.locator("#fitness-semanas-abrir")).to_be_visible()
    # 3 months by default: the 13 weeks of the chart
    expect(p.locator('#fitness-rango button[data-dias="91"]')).to_have_attribute("aria-pressed", "true")
    expect(p.locator("#fitness-grafica-semanas g.semana")).to_have_count(13)
    for texto in ("Últimos 3 meses", "Horas", "78,4", "Km a pie", "784", "En Z1–Z2", "100 %"):
        expect(resumen).to_contain_text(texto)
    # each pair with its bar of km against its cap and its state
    expect(zapatillas.locator(".barra-zapatilla")).to_have_count(2)
    expect(zapatillas.locator(".zapatilla", has_text="Zapatilla de prueba A")).to_contain_text("560 de 700 km")
    # no last activity, no recovery, no last runs
    for retirado in ("#fitness-ultima", "#fitness-detalle", "#fitness-recuperacion", "#fitness-carreras"):
        expect(p.locator(retirado)).to_have_count(0)
    expect(p.locator("section#fitness")).not_to_contain_text("Última actividad")
    expect(p.locator("section#fitness")).not_to_contain_text("Recuperación")
    capturar(p, f"fitness-123-{'oscuro' if oscuro else 'claro'}", completa=True)
    # «Analizar ›» opens the screen of Tu forma (unit 125, R-391): its charts and their «i»
    expect(p.locator("#fitness-tu-forma")).to_be_hidden()
    p.locator("#fitness-analizar").click()
    expect(p.locator("#fitness-tu-forma")).to_be_visible()
    expect(p.locator("#forma-grafica-ctl svg")).to_be_visible()
    expect(p.locator("#forma-info-ctl")).to_be_visible()


# -- R2 · R-384, C-484: the zones in the colours of the watch --------------------------------------------------------

@TEMAS
def test_las_zonas_con_los_colores_de_garmin(servidor, abrir, ir_a, capturar, oscuro):  # R2 · C-484
    _sembrar(servidor)
    p = _fitness(servidor, abrir, ir_a, oscuro)
    p.locator("#fitness-por-zonas").click()
    expect(p.locator("#fitness-grafica-semanas .capa-z2").first).to_be_visible()
    colores = p.evaluate("""() => [1, 2, 3, 4, 5].map(i =>
        getComputedStyle(document.documentElement).getPropertyValue(`--zona-${i}`).trim().toUpperCase())""")
    if oscuro:
        assert all(colores) and len(set(colores)) == 5, colores
    else:
        assert colores == GARMIN
    relleno = p.locator("#fitness-grafica-semanas .capa-z2").first.evaluate("e => getComputedStyle(e).fill")
    z2 = p.evaluate("""() => { const s = document.createElement('span'); s.style.color = 'var(--zona-2)';
        document.body.append(s); const c = getComputedStyle(s).color; s.remove(); return c; }""")
    assert relleno == z2
    capturar(p, f"fitness-123-zonas-{'oscuro' if oscuro else 'claro'}")


# -- R3 · R-385, C-485 and R4 · R-386, C-486, C-487: the screen of «Tus semanas» -------------------------------------

@TEMAS
def test_tus_semanas_compara_y_ensena_la_semana(servidor, abrir, ir_a, capturar, oscuro):  # R3, R4 · C-485, C-486
    _sembrar(servidor)
    tema = "oscuro" if oscuro else "claro"
    p = _fitness(servidor, abrir, ir_a, oscuro)
    p.locator("#fitness-semanas-abrir").click()
    expect(p).to_have_url(f"{servidor.url}/#fitness/semanas")
    for oculto in ("#fitness-carga", "#fitness-resumen", "#fitness-zapatillas"):
        expect(p.locator(oculto)).to_be_hidden()
    expect(p.locator("#fitness-volver")).to_be_visible()
    expect(p.locator("#fitness-desde")).to_be_visible()
    expect(p.locator("#fitness-hasta")).to_be_visible()
    expect(p.locator("#fitness-rango")).to_be_visible()
    for boton in ("#fitness-comparar-anterior", "#fitness-comparar-ano", "#fitness-comparar-abrir"):
        expect(p.locator(boton)).to_be_visible()
    p.locator("#fitness-comparar-anterior").click()
    cifras = p.locator("#fitness-semanas-cifras")
    expect(cifras).to_contain_text("Horas")
    expect(cifras).to_contain_text("78,4")
    expect(cifras).to_contain_text("+12 %")
    expect(p.locator("#fitness-comparar-anterior")).to_have_attribute("aria-pressed", "true")
    capturar(p, f"fitness-123-tus-semanas-{tema}", completa=True)
    # the week tapped, its activities below: the plan's title and blocks, never Garmin's name
    p.locator('#fitness-grafica-semanas g.semana[data-n="13"]').click()
    lista = p.locator("#fitness-semana-lista")
    expect(lista).to_contain_text("Umbral 2×5′")
    expect(lista).to_contain_text("15′ calentar · 2×5′ a 4:05 · 15′ soltar")
    expect(lista).not_to_contain_text("San Sebastián")
    capturar(p, f"fitness-123-semana-{tema}", completa=True)
    # tapping it opens its detail, as before
    lista.locator(".actividad-semana", has_text="Umbral").click()
    expect(p.locator("#fitness-sesion")).to_be_visible()
    expect(p.locator("#fitness-sesion")).to_contain_text("Clima")
    # «‹» back to Fitness
    p.locator("#fitness-volver").click()
    expect(p.locator("#fitness-carga")).to_be_visible()
    expect(p.locator("#fitness-resumen")).to_be_visible()


def test_tus_semanas_sin_comparar_no_pinta_null(servidor, abrir, ir_a):  # bug 127 · R-385
    _sembrar(servidor)
    p = _fitness(servidor, abrir, ir_a, False)
    p.locator("#fitness-semanas-abrir").click()
    cifras = p.locator("#fitness-semanas-cifras")
    expect(cifras).to_contain_text("Horas")
    expect(cifras).not_to_contain_text("null")
    expect(cifras.locator(".nota-periodo")).to_have_count(0)
    # comparing, the note is still there
    p.locator("#fitness-comparar-anterior").click()
    expect(cifras.locator(".nota-periodo")).to_have_text("Frente al periodo anterior.")
    expect(cifras).not_to_contain_text("null")


def test_tocar_una_semana_en_fitness_abre_su_pantalla(servidor, abrir, ir_a):  # R3, R4 · C-487
    _sembrar(servidor)
    p = _fitness(servidor, abrir, ir_a, False)
    p.locator(f'#fitness-grafica-semanas g.semana[data-lunes="{ANTES.isoformat()}"]').click()
    expect(p).to_have_url(f"{servidor.url}/#fitness/semanas")
    expect(p.locator("#fitness-carga")).to_be_hidden()
    lista = p.locator("#fitness-semana-lista")
    expect(lista.locator(".actividad-semana")).to_have_count(7)
    expect(lista.locator(".actividad-semana", has_text="Rodaje Z2")).to_have_count(7)
    expect(lista).to_contain_text("14,0 km a 6:00 /km · FC media 130")
    expect(lista).to_contain_text("1 h 24′")  # its duration
    expect(lista).not_to_contain_text("San Sebastián")


# -- R5: without activities, shoes or plan, each block says so in one line ------------------------------------------

@TEMAS
def test_sin_datos_cada_bloque_lo_dice(servidor, abrir, ir_a, capturar, oscuro):  # R5
    import sqlite3

    with sqlite3.connect(servidor.db) as conn:  # without the swim of `conftest.py`: no activity at all
        conn.execute("DELETE FROM activities WHERE activity_id = 'e2e-natacion'")
    p = _fitness(servidor, abrir, ir_a, oscuro)
    expect(p.locator("#fitness-resumen")).to_contain_text("Sin actividades en este periodo")
    expect(p.locator("#fitness-zapatillas-vacio")).to_be_visible()
    expect(p.locator("#fitness-ctl")).to_have_text("—")
    expect(p.locator("#fitness-forma-frase")).not_to_be_empty()
    capturar(p, f"fitness-123-vacio-{'oscuro' if oscuro else 'claro'}", completa=True)
    p.locator("#fitness-semanas-abrir").click()
    p.locator("#fitness-comparar-ano").click()
    expect(p.locator("#fitness-semanas-cifras")).to_contain_text("—")
    p.locator('#fitness-grafica-semanas g.semana[data-n="13"]').click()
    expect(p.locator("#fitness-semana-lista")).to_contain_text("sin actividades esta semana")
