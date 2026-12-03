"""Unit 144 in a real Chromium at 1440 × 900 (REC-78 of `ver-fitness`, E2E-33): «Nutrición» on the computer — the
menu opens it on the week of today with its four figures, seven bars by macros with the line of the expenditure and
«Bici 1 h 30» over Monday, today chosen at the side; touching Monday shows its objective, macros and meals with their
hour; «Semana anterior» goes back a week; «Mes» shows it by weeks with the weight; and «Comida y entreno, juntos»
shows the ride with the carbohydrates of the day before. Uses the `conftest.py` of unit 010 (its server; its own
desktop context). Every value is invented (C-576, C-578).
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.models import Activity  # noqa: E402
from tridata.nutricion import Alimento  # noqa: E402
from tridata.nutricion.suplementacion import Suplementacion  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py, a Wednesday: the week from Monday 19 to Sunday 25
LUNES = date(2026, 10, 19)
RELOJ = datetime(2026, 10, 21, 10, 0, 0)


def _comer(servidor, dia: date, nombre: str, kcal: float, p: float | None, c: float | None, g: float | None,
           seccion: str) -> None:
    alimento = Alimento(nombre=nombre, dia=dia, cantidad=100, unidad="g", kcal=kcal, proteina_g=p, hidratos_g=c,
                        grasa_g=g)
    servidor.registro.guardar([alimento], hoy=HOY, texto=nombre, sin_cambios=True, seccion=seccion)


def _sembrar(servidor) -> None:
    """Sunday 18 to Wednesday 21 eaten (Sunday to Tuesday closed); a ride of 1 h 30 on Monday; weights 75,0 and 74,6."""
    servidor.ajustes.cambiar({"objetivo_peso": {"kg": 72.0, "fecha": "2027-03-01"}}, desde="2000-01-01")
    for dia in (LUNES - timedelta(days=1), LUNES, LUNES + timedelta(days=1), HOY):
        _comer(servidor, dia, "Avena con plátano", 640, 24, 104, 14, "desayuno")
        _comer(servidor, dia, "Arroz con pollo", 980, 60, 130, 25, "comida")
        _comer(servidor, dia, "Pasta con atún", 830, 40, 115, 22, "cena")
    _comer(servidor, LUNES, "Geles de prueba", 420, 0, 105, 0, "carrera")
    _comer(servidor, LUNES, "Bollo sin macros", 300, None, None, None, "merienda")
    supl = Suplementacion(servidor.db)
    supl.poner_hora_seccion(LUNES, "desayuno", "07:30")
    supl.poner_hora_seccion(LUNES, "carrera", "10:15")
    servidor.store.save_activities([Activity(
        activity_id="bici", activity_date=LUNES, activity_type="road_biking", name="Bici", duration_seconds=5400,
        distance_meters=45000, avg_hr=135, calories=900, start_time_local=f"{LUNES.isoformat()} 09:30:00")])
    servidor.pesos.apuntar(LUNES - timedelta(days=7), 75.0, hoy=HOY)
    servidor.pesos.apuntar(HOY, 74.6, hoy=HOY)
    for dia in (LUNES - timedelta(days=1), LUNES, LUNES + timedelta(days=1)):
        servidor.cierres.cerrar_comida(dia)


@pytest.fixture
def escritorio(navegador):
    """`escritorio(servidor, ruta, ancho)` -> a page of a computer (mouse, es-ES)."""
    contextos, errores = [], []

    def _abrir(servidor, ruta: str = "/escritorio/nutricion", ancho: int = 1440):
        contexto = navegador.new_context(viewport={"width": ancho, "height": 900}, locale="es-ES",
                                         timezone_id="Europe/Madrid", service_workers="block")
        contextos.append(contexto)
        pagina = contexto.new_page()
        pagina.set_default_timeout(15_000)
        pagina.on("pageerror", lambda e: errores.append(str(e)))
        pagina.clock.install(time=RELOJ)
        pagina.goto(servidor.url + ruta)
        return pagina

    yield _abrir
    for c in contextos:
        c.close()
    assert errores == [], f"JavaScript errors on the page: {errores}"


def test_nutricion_en_el_ordenador(servidor, escritorio, capturar):  # R1-R4 · E2E-33 · C-576..C-578
    _sembrar(servidor)
    p = escritorio(servidor, "/escritorio")

    # the menu takes «Nutrición» to its desktop page, on the week of today
    p.locator("nav.menu").get_by_text("Nutrición", exact=True).click()
    expect(p).to_have_url(re.compile(r"/escritorio/nutricion$"))
    expect(p.locator("#nutricion")).to_be_visible()
    expect(p.locator("#pantalla-sesiones")).to_be_hidden()
    expect(p.locator("#menu-nutricion")).to_have_class(re.compile("activo"))
    expect(p.locator('nav.menu a[aria-current="page"]')).to_have_text("Semana y balance")
    expect(p.locator("#nutricion h1")).to_have_text("Del 19 al 25 de octubre")

    # R1 · C-576: the four figures
    expect(p.locator("#n-balance .n-pie")).to_contain_text("2 días cerrados")
    expect(p.locator("#n-peso .n-numero")).to_have_text("74,6 kg")
    expect(p.locator("#n-peso .n-pie")).to_have_text("−0,4 kg en la semana · objetivo 72,0")
    expect(p.locator("#n-proteina .n-numero")).to_have_text(re.compile(r"^\d,\d g/kg$"))
    expect(p.locator("#n-entreno .n-numero")).to_have_text("1 h 30")
    expect(p.locator("#n-entreno .n-pie")).to_contain_text("gasto medio")

    # R2 · C-577: seven bars by macros, the line of the expenditure, the training on top — criterio portante
    svg = p.locator("#n-grafica svg.n-barras-svg")
    expect(svg).to_have_attribute("data-agrupado", "dia")
    cols = svg.locator("g.n-col")
    expect(cols).to_have_count(7)
    lunes = svg.locator(f'g.n-col[data-dia="{LUNES.isoformat()}"]')
    expect(lunes.locator(".n-entreno")).to_have_text("Bici 1 h 30")
    expect(lunes.locator("rect.n-proteina")).to_have_count(1)
    expect(lunes.locator("rect.n-hidratos")).to_have_count(1)
    expect(lunes.locator("rect.n-grasa")).to_have_count(1)
    expect(lunes.locator("rect.n-sin-macros")).to_have_count(1)
    expect(svg.locator(f'g.n-col[data-dia="{(LUNES + timedelta(days=1)).isoformat()}"] .n-entreno')).to_have_text("Descanso")
    expect(svg.locator("path.n-linea-gasto")).to_have_count(1)
    expect(svg.locator("circle.n-punto-gasto")).to_have_count(3)  # Monday to Wednesday: the rest still to come
    expect(svg.locator("g.n-col.futura")).to_have_count(4)
    expect(svg.locator(f'g.n-col[data-dia="{HOY.isoformat()}"]')).to_have_class(re.compile("elegida"))
    expect(p.locator("#n-dia .n-dia-titulo")).to_have_text("Miércoles 21")
    p.wait_for_timeout(300)
    capturar(p, "nutricion-1440-semana", completa=True)

    # R3 · C-578: touching Monday shows it at the side
    lunes.click()
    dia = p.locator("#n-dia")
    expect(dia.locator(".n-dia-titulo")).to_have_text("Lunes 19")
    expect(dia.locator(".n-etiqueta")).to_have_text("Bici 1 h 30")
    expect(dia.locator(".n-barra")).to_have_count(2)  # objective and eaten (closed: no «now»)
    expect(dia.locator(".n-barra-actual .n-barra-cifra")).to_have_text("3.170")
    expect(dia.locator(".n-macro-proteina .n-macro-g")).to_have_text("124 g")
    expect(dia.locator(".n-macro-proteina .n-macro-de")).to_have_text("de 120-150 g")
    expect(dia.locator(".n-macro-hidratos .n-macro-de")).to_have_text("de 450-750 g")
    comidas = dia.locator(".n-comida")
    expect(comidas).to_have_count(5)
    expect(comidas.nth(0)).to_contain_text("Desayuno")
    expect(comidas.nth(0)).to_contain_text("07:30 · 640 kcal")
    expect(comidas.nth(0)).to_contain_text("Avena con plátano")
    expect(comidas.nth(1)).to_contain_text("~14:30")  # the typical hour of the section
    expect(dia.locator(".n-alimento.sin-macros")).to_have_text("Bollo sin macros (sin macros)")
    expect(svg.locator(f'g.n-col[data-dia="{LUNES.isoformat()}"]')).to_have_class(re.compile("elegida"))
    expect(p).to_have_url(re.compile(r"dia=2026-10-19"))
    # a day still to come cannot be chosen
    expect(svg.locator(f'g.n-col[data-dia="{(HOY + timedelta(days=1)).isoformat()}"]')).not_to_have_attribute(
        "role", "button")

    # R4 · C-579: food and training together
    cruce = p.locator("#n-cruce")
    expect(cruce.locator("tr.n-fila-cruce")).to_have_count(1)
    fila = cruce.locator('tr.n-fila-cruce[data-id="bici"]')
    expect(fila.locator(".n-hidratos")).to_have_text(re.compile(r"^\d,\d g/kg$"))
    expect(fila.locator(".n-kcal")).to_have_text("3.170")
    expect(fila.locator("a.n-sesion")).to_have_attribute("href", re.compile(r"/escritorio\?sesion=bici"))
    expect(cruce.locator(".n-frase")).to_contain_text("pocas para sacar conclusiones")
    p.wait_for_timeout(300)
    capturar(p, "nutricion-1440-lunes", completa=True)

    # R1: «Semana anterior»; there is no week after today's
    expect(p.locator('#nutricion [data-mover="siguiente"]')).to_be_disabled()
    p.locator('#nutricion [data-mover="anterior"]').click()
    expect(p.locator("#nutricion h1")).to_have_text("Del 12 al 18 de octubre")
    expect(dia.locator(".n-dia-titulo")).to_have_text("Domingo 18")  # its last day with something eaten

    # R2: «Mes» by weeks, with the weight; touching a week opens it
    p.locator('#nutricion [data-vista="mes"]').click()
    expect(svg).to_have_attribute("data-agrupado", "semana")
    expect(svg.locator("g.n-col")).to_have_count(4)
    expect(p.locator('#nutricion [data-mover="anterior"]')).to_have_text("‹ Mes anterior")
    p.wait_for_timeout(300)
    capturar(p, "nutricion-1440-mes", completa=True)
    p.locator('#nutricion [data-vista="semana"]').click()
    expect(svg.locator("g.n-col")).to_have_count(7)


def test_nutricion_sin_datos_y_estrecha(servidor, escritorio, capturar):  # R5: nothing logged, under 1100 px
    p = escritorio(servidor, ancho=1000)
    expect(p.locator("#nutricion h1")).to_have_text("Del 19 al 25 de octubre")
    svg = p.locator("#n-grafica svg.n-barras-svg")
    expect(svg.locator(".n-sin-comida")).to_have_count(3)  # Monday to Wednesday
    expect(svg.locator("rect.n-parte")).to_have_count(0)
    expect(p.locator("#n-dia .n-sin-comida-dia")).to_have_text("Sin comida apuntada.")
    expect(p.locator("#n-balance .n-numero")).to_have_text("—")
    expect(p.locator("#n-cruce .n-frase")).to_have_text("No hay sesiones de 75′ o más ni series del plan en este periodo.")
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 1000, ancho
    capturar(p, "nutricion-1000-vacia", completa=True)
