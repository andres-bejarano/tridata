"""E2E of unit 185 in a real Chromium at 390 px: «Cafeína» in the block «Suplementación» of Nutrición › Día opens the
chart of the caffeine of each day (coffee and gels stacked, 0 on the days without anything, its mean written and
dashed), «Todo · Café · Geles», «4 · 8 · 12 semanas», and tapping a column says that day (R1..R6).

The app of `conftest.py` («today» Wednesday 2026-10-21); the doses are written straight into its SQLite with
`Suplementacion`. Invented data only: 4 weeks with a 130 mg coffee every day but the week of 5 to 11 October
(nothing), gels on 27 September (240), 12 October (100) and 17 October (2 × 150), today 55 mg, two gels on Sunday 25
(a race, future) and a first coffee on 1 August. In the 27 full days: 2.600 mg of coffee + 640 of gels = 3.240 →
«Media: 120 mg/día». With `TRIDATA_CAPTURAS`, the chart with 4 and 12 weeks.
Plans: `apuntar-comida` R-569..R-574, C-740, C-743..C-745, C-747.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.nutricion.suplementacion import Suplementacion  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py, a Wednesday
AHORA = datetime(2026, 10, 21, 10, 0)
INICIO_4 = HOY - timedelta(days=27)  # Thursday 24 September
SIN_NADA = [date(2026, 10, 5) + timedelta(days=i) for i in range(7)]  # Monday 5 to Sunday 11 October
GELES = {date(2026, 9, 27): (240, 1), date(2026, 10, 12): (100, 1), date(2026, 10, 17): (150, 2)}


def _cuatro_semanas(servidor) -> Suplementacion:
    sup = Suplementacion(servidor.db)

    def apuntar(dia: date, **datos) -> None:
        sup.apuntar(dia, datos, hoy=HOY, ahora=AHORA)

    apuntar(date(2026, 8, 1), que="cafe", forma="doble", hora="09:00", mg=100)  # the first coffee ever
    for i in range(27):
        dia = INICIO_4 + timedelta(days=i)
        if dia not in SIN_NADA:
            apuntar(dia, que="cafe", forma="doble", hora="09:00", mg=130)
        if dia in GELES:
            mg, cantidad = GELES[dia]
            apuntar(dia, que="gel", producto="Gel de prueba", mg=mg, cantidad=cantidad, hora="11:00")
    apuntar(HOY, que="cafe", forma="expreso", hora="08:30", mg=55)
    apuntar(HOY + timedelta(days=4), que="gel", producto="Gel de prueba", mg=100, cantidad=2, minuto=60)
    return sup


def _columnas(grafica):
    return grafica.locator("g.dia-cafeina")


def _mg(grafica) -> dict[str, float]:
    col = _columnas(grafica)
    return {col.nth(i).get_attribute("data-dia"): float(col.nth(i).get_attribute("data-mg"))
            for i in range(col.count())}


def test_boton_plegado_y_sin_tomas_abre_y_pliega(servidor, abrir):  # R1 · R-569, C-740
    p = abrir(servidor)
    bloque = p.locator("#suplementacion")
    boton = bloque.get_by_role("button", name="Cafeína", exact=True)
    expect(boton).to_be_visible()
    expect(bloque.get_by_role("button", name="Añadir", exact=True)).to_be_visible()
    expect(boton).to_have_attribute("aria-expanded", "false")
    total = p.locator("#total").text_content()
    boton.click()
    grafica = bloque.locator(".cafeina")
    expect(grafica).to_be_visible()
    expect(boton).to_have_attribute("aria-expanded", "true")
    expect(grafica).to_contain_text("Aún no hay cafeína apuntada")
    boton.click()
    expect(bloque.locator(".cafeina")).to_have_count(0)
    expect(boton).to_have_attribute("aria-expanded", "false")
    expect(p.locator("#total")).to_have_text(total)  # R1: no kcal change
    assert Suplementacion(servidor.db).tomas_del_dia(HOY) == []


def test_grafica_de_cuatro_semanas(servidor, abrir, capturar):  # R2, R3, R4, R6 · C-741, C-743, C-744, C-747
    servidor.dia_de_prueba()
    sup = _cuatro_semanas(servidor)
    antes = sup.tomas_del_dia(HOY)
    p = abrir(servidor)
    bloque = p.locator("#suplementacion")
    expect(bloque).to_have_class(re.compile(r"\bplegado\b"))
    bloque.get_by_role("button", name="Cafeína", exact=True).click()  # also folded
    grafica = bloque.locator(".cafeina")
    expect(grafica.locator(".cafeina-media")).to_have_text("Media: 120 mg/día")
    expect(_columnas(grafica)).to_have_count(28)
    mg = _mg(grafica)
    assert list(mg)[0] == INICIO_4.isoformat() and list(mg)[-1] == HOY.isoformat()  # no Sunday 25
    assert mg[HOY.isoformat()] == 55
    assert all(mg[d.isoformat()] == 0 for d in SIN_NADA)  # C-743: seven columns at 0
    assert mg["2026-10-12"] == 230
    lunes = _columnas(grafica).and_(grafica.locator("[data-dia='2026-10-12']"))
    expect(lunes.locator("rect.barra-cafe")).to_have_count(1)
    expect(lunes.locator("rect.barra-geles")).to_have_count(1)  # stacked, of two colours
    expect(grafica.locator("line.linea-media-cafeina")).to_have_count(1)
    svg = grafica.locator("svg")
    expect(svg).to_have_attribute("aria-label", re.compile(r"Media: 120 mg/día"))
    expect(lunes).to_have_attribute("aria-label", "lun 12 oct · 230 mg (café 130 · geles 100)")
    capturar(p, "185-cafeina-4-semanas")
    lunes.click()
    expect(grafica.locator(".cafeina-detalle")).to_have_text("lun 12 oct · 230 mg (café 130 · geles 100)")
    grafica.locator("g.dia-cafeina[data-dia='2026-10-13']").click()
    expect(grafica.locator(".cafeina-detalle")).to_have_text("mar 13 oct · 130 mg")
    grafica.locator("g.dia-cafeina[data-dia='2026-10-07']").click()
    expect(grafica.locator(".cafeina-detalle")).to_have_text("mié 7 oct · sin cafeína")
    expect(bloque.locator(".sup-tomas")).to_be_hidden()  # the block itself stays folded
    assert sup.tomas_del_dia(HOY) == antes


def test_solo_geles_o_cafe(servidor, abrir):  # R5 · C-745
    _cuatro_semanas(servidor)
    p = abrir(servidor)
    bloque = p.locator("#suplementacion")
    bloque.get_by_role("button", name="Cafeína", exact=True).click()
    grafica = bloque.locator(".cafeina")
    expect(grafica.get_by_role("button", name="Todo", exact=True)).to_have_attribute("aria-pressed", "true")
    grafica.get_by_role("button", name="Geles", exact=True).click()
    expect(grafica.get_by_role("button", name="Geles", exact=True)).to_have_attribute("aria-pressed", "true")
    expect(grafica.locator(".cafeina-media")).to_have_text("Media: 24 mg/día")  # 640 ÷ 27
    mg = _mg(grafica)
    assert len(mg) == 28
    assert {d for d, v in mg.items() if v} == {"2026-09-27", "2026-10-12", "2026-10-17"}
    assert mg["2026-10-17"] == 300
    expect(grafica.locator("rect.barra-cafe")).to_have_count(0)
    grafica.get_by_role("button", name="Café", exact=True).click()
    expect(grafica.locator(".cafeina-media")).to_have_text("Media: 96 mg/día")  # 2.600 ÷ 27
    assert _mg(grafica)["2026-10-12"] == 130
    expect(grafica.locator("rect.barra-geles")).to_have_count(0)


def test_ocho_y_doce_semanas(servidor, abrir, capturar):  # R5 · R-573, R-570 (C-746)
    _cuatro_semanas(servidor)
    p = abrir(servidor)
    bloque = p.locator("#suplementacion")
    bloque.get_by_role("button", name="Cafeína", exact=True).click()
    grafica = bloque.locator(".cafeina")
    expect(_columnas(grafica)).to_have_count(28)
    grafica.get_by_role("button", name="8 semanas", exact=True).click()
    expect(_columnas(grafica)).to_have_count(56)
    expect(grafica.get_by_role("button", name="8 semanas", exact=True)).to_have_attribute("aria-pressed", "true")
    grafica.get_by_role("button", name="12 semanas", exact=True).click()
    expect(_columnas(grafica)).to_have_count(82)  # from 1 August, the first coffee: not 84 days
    assert list(_mg(grafica))[0] == "2026-08-01"
    expect(grafica.locator(".cafeina-media")).to_have_text("Media: 41 mg/día")  # 3.340 ÷ 81
    capturar(p, "185-cafeina-12-semanas")
    grafica.get_by_role("button", name="Geles", exact=True).click()  # the weeks stay
    expect(_columnas(grafica)).to_have_count(82)
    expect(grafica.locator(".cafeina-media")).to_have_text("Media: 8 mg/día")  # 640 ÷ 81


def test_sigue_abierta_al_apuntar_una_toma(servidor, abrir):  # R1, R7: the rest of the block as it was
    _cuatro_semanas(servidor)
    p = abrir(servidor)
    bloque = p.locator("#suplementacion")
    bloque.get_by_role("button", name="Cafeína", exact=True).click()
    expect(bloque.locator(".cafeina .cafeina-media")).to_have_text("Media: 120 mg/día")
    bloque.get_by_role("button", name="Añadir", exact=True).click()
    ficha = bloque.locator(".ficha-toma")
    expect(bloque.get_by_role("button", name="Cafeína", exact=True)).to_be_visible()  # also with the card open
    ficha.get_by_label("mg de cafeína", exact=True).fill("60")
    ficha.get_by_label("Hora", exact=True).fill("12:00")
    ficha.get_by_role("button", name="Guardar", exact=True).click()
    expect(bloque.locator(".sup-resumen")).to_have_text("115 mg de cafeína · última: 12:00")
    grafica = bloque.locator(".cafeina")
    expect(grafica.locator(f"g.dia-cafeina[data-dia='{HOY.isoformat()}']")).to_have_attribute("data-mg", "115")
    expect(grafica.locator(".cafeina-media")).to_have_text("Media: 120 mg/día")  # today does not count
