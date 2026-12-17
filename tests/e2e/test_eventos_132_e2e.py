"""Unit 132 (REC-69 of `mandar-sesion-reloj`, R-407 · C-514, C-519) in a real Chromium at 390 × 844, light and dark:
«⋯ › Añadir evento» in a day of the open week of Fitness › Plan; the event shows in its day with its hours, ordered by
hour; tapping it changes it, or removes it after a confirm(). An end before the start is not saved and says why.

Every value is invented (the server's «today» is Wednesday 21/10/2026, `conftest.HOY`); Google Calendar is not
connected in these servers, so nothing talks to Google.
"""
from __future__ import annotations

from datetime import datetime

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402
from test_plan_130_e2e import _abrir_plan, _plan, _sin_scroll  # noqa: E402

from tridata.plan import Planes  # noqa: E402

TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])


@pytest.fixture
def planes(servidor):
    p = Planes(servidor.db)
    p.crear(_plan(), datetime(2026, 8, 30, 9, 0))
    return p


def _semana_8(p):
    p.locator("#plan-semanas .semana").filter(has_text="S8").click()
    semana = p.locator("#plan-semana")
    expect(semana.locator("h2")).to_have_text("19 – 25 oct")
    return semana


def _desplegar(dia) -> None:
    """Unit 175 (R-548): a day is one line; its «⋯» and its events are in the day unfolded."""
    linea = dia.locator(".linea-dia")
    if linea.get_attribute("aria-expanded") != "true":
        linea.click()


def _anadir(viernes, titulo: str, inicio: str, fin: str, carrera: str | None = None) -> None:
    _desplegar(viernes)
    viernes.get_by_role("button", name="Acciones del viernes").click()
    viernes.locator(".menu-acciones").get_by_role("button", name="Añadir evento").click()
    form = viernes.locator(".form-anadir-evento")
    expect(form).to_be_visible()
    form.locator("[name=evento-titulo]").fill(titulo)
    form.locator("[name=evento-inicio]").fill(inicio)
    form.locator("[name=evento-fin]").fill(fin)
    if carrera:
        form.locator("[name=evento-carrera]").select_option(carrera)
    form.get_by_role("button", name="Añadir evento").click()


@TEMAS
def test_anadir_cambiar_y_quitar_un_evento_desde_la_semana(servidor, planes, abrir, capturar, oscuro):  # R1 · C-514
    sufijo = "-oscuro" if oscuro else "-claro"
    p = _abrir_plan(abrir, servidor, oscuro)
    semana = _semana_8(p)
    dias = semana.locator(".dia-plan")
    viernes = dias.nth(4)
    expect(viernes.locator(".fecha-linea")).to_have_text("Vie 23")  # unit 175 (R-548): the date in its line
    _desplegar(viernes)
    _desplegar(dias.nth(0))

    # «⋯» of the day offers «Añadir evento»; a day that is over keeps only «Mover» (as the 130)
    viernes.get_by_role("button", name="Acciones del viernes").click()
    expect(viernes.locator(".menu-acciones .item-menu")).to_contain_text(["Añadir sesión", "Añadir evento"])
    capturar(p, f"132-menu-dia{sufijo}")
    viernes.get_by_role("button", name="Acciones del viernes").click()
    dias.nth(0).get_by_role("button", name="Acciones del lunes").click()
    expect(dias.nth(0).locator(".menu-acciones .item-menu")).to_have_text(["Mover", "No la hice", "Quitar"])  # + 159
    dias.nth(0).get_by_role("button", name="Acciones del lunes").click()

    # R5: an end before the start is not saved and says why
    _anadir(viernes, "Bus al aeropuerto", "14:30", "13:00")
    error = viernes.locator(".form-anadir-evento .aviso")
    expect(error).to_be_visible()
    expect(error).to_contain_text("fin")
    expect(viernes.locator(".evento-dia")).to_have_count(0)
    form = viernes.locator(".form-anadir-evento")
    form.locator("[name=evento-inicio]").fill("13:00")
    form.locator("[name=evento-fin]").fill("14:30")
    form.locator("[name=evento-carrera]").select_option("Maratón inventada")
    capturar(p, f"132-form-evento{sufijo}")
    form.get_by_role("button", name="Añadir evento").click()

    viernes = p.locator("#plan-semana .dia-plan").nth(4)
    expect(viernes.locator(".evento-dia")).to_have_text(["📅 13:00–14:30 · Bus al aeropuerto"])
    expect(viernes.locator(".evento-plan small")).to_have_text("Carrera: Maratón inventada")

    # a second one, earlier: ordered by hour
    _anadir(viernes, "Vuelo Bilbao-Valencia", "08:00", "09:10")
    viernes = p.locator("#plan-semana .dia-plan").nth(4)
    expect(viernes.locator(".evento-dia")).to_have_text(["📅 08:00–09:10 · Vuelo Bilbao-Valencia",
                                                         "📅 13:00–14:30 · Bus al aeropuerto"])
    texto = viernes.text_content()
    assert "null" not in texto and "undefined" not in texto, texto
    _sin_scroll(p, "semana con eventos")
    viernes.scroll_into_view_if_needed()
    capturar(p, f"132-dia-con-eventos{sufijo}")

    # tapping it: change the hour (C-514 → 13:15)
    viernes.locator(".evento-dia").filter(has_text="Bus al aeropuerto").click()
    editar = viernes.locator(".form-cambiar-evento").filter(has_text="Bus al aeropuerto")
    expect(editar).to_be_visible()
    expect(editar.locator("[name=evento-inicio]")).to_have_value("13:00")
    editar.locator("[name=evento-inicio]").fill("13:15")
    capturar(p, f"132-cambiar-evento{sufijo}")
    editar.get_by_role("button", name="Guardar evento").click()
    viernes = p.locator("#plan-semana .dia-plan").nth(4)
    expect(viernes.locator(".evento-dia").nth(1)).to_have_text("📅 13:15–14:30 · Bus al aeropuerto")

    # and remove it, after a confirm() (C-519)
    viernes.locator(".evento-dia").filter(has_text="Bus al aeropuerto").click()
    p.once("dialog", lambda d: d.accept())
    viernes.locator(".form-cambiar-evento").filter(has_text="Bus al aeropuerto").get_by_role(
        "button", name="Quitar evento").click()
    viernes = p.locator("#plan-semana .dia-plan").nth(4)
    expect(viernes.locator(".evento-dia")).to_have_text(["📅 08:00–09:10 · Vuelo Bilbao-Valencia"])


def test_un_evento_de_todo_el_dia(servidor, planes, abrir):  # R1: «o todo el día»
    p = _abrir_plan(abrir, servidor, False)
    viernes = _semana_8(p).locator(".dia-plan").nth(4)
    _desplegar(viernes)
    viernes.get_by_role("button", name="Acciones del viernes").click()
    viernes.locator(".menu-acciones").get_by_role("button", name="Añadir evento").click()
    form = viernes.locator(".form-anadir-evento")
    form.locator("[name=evento-titulo]").fill("Viaje a Valencia")
    form.locator("[name=evento-todo]").check()
    expect(form.locator("[name=evento-inicio]")).to_be_hidden()
    form.get_by_role("button", name="Añadir evento").click()
    viernes = p.locator("#plan-semana .dia-plan").nth(4)
    expect(viernes.locator(".evento-dia")).to_have_text(["📅 Todo el día · Viaje a Valencia"])
