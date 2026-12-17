"""Unit 030 in a real Chromium at 390 × 844, light and dark: «Hoy de un vistazo» (recorrido E2E-3).

The app opens in Hoy with four cards (Comida, Entreno, Cómo llegas, Asistente); each card takes to its place;
«↻ Actualizar Garmin» says it is running, brings the new activity and the new hour, or says why it failed; a
datum that has not arrived says so. Unit 080 (S-27): three cards (Comida, Entreno, Cómo llegas), no card of the
Asistente and no box to dictate (R8 of the unit, C-145, went with the box).
Plans `ver-dia-movil` REC-18: C-138, C-139, C-141..C-145. R1-R9 of the unit. Uses the `conftest.py` of unit 010:
Claude, Whisper and «Actualizar Garmin» are `MagicMock`s; «today» is Wednesday 2026-10-21. Invented data only.
Unit 174 (REC-89; R-99, R-503 changed on 2026-12-17): no hour of the sync in «Cómo llegas» and no card «Entreno de
hoy»: the training of today is its line in «Esta semana» («Carrera 45′ ✓»), the food says «760 de 1.800 kcal» and the
pulse «Pulso 48 ppm». The button, its failures and the routine running are checked as before.
"""
from __future__ import annotations

import re
import threading
from datetime import date, datetime, timedelta

import pytest

pytest.importorskip("playwright", reason="E2E needs the `e2e` extra: python -m pip install -e '.[dev,e2e]'")

from playwright.sync_api import expect  # noqa: E402

from tridata.garmin_client import GarminAuthError  # noqa: E402
from tridata.models import Activity, DailyStats, HRVRecord, SleepRecord  # noqa: E402
from tridata.sync import MOTIVOS, cerrojo_sync  # noqa: E402

HOY = date(2026, 10, 21)  # the `HOY` of conftest.py
TEMAS = pytest.mark.parametrize("oscuro", [False, True], ids=["claro", "oscuro"])
EN_MARCHA = "Ya estoy actualizando Garmin: espera a que acabe."


def _garmin_de_prueba(servidor, *, hrv_de_anoche: bool = True, carrera: bool = True) -> None:
    """A run of 45 min today, last night's sleep, 7 nights of HRV, resting HR and a good sync at 9:05."""
    if carrera:
        servidor.store.save_activities([Activity(
            activity_id="e2e-carrera", activity_date=HOY, activity_type="running", name="Carrera suave",
            duration_seconds=2700, avg_hr=142, calories=520)])
    servidor.store.save_sleep(SleepRecord(sleep_date=HOY, total_sleep_seconds=25920, sleep_score=82))
    servidor.store.save_daily_stats(DailyStats(stat_date=HOY, steps=11000, resting_hr=48, total_calories=2700))
    for i in range(7):
        if i or hrv_de_anoche:
            servidor.store.save_hrv(HRVRecord(hrv_date=HOY - timedelta(days=i), last_night_avg=60 + i % 3))
    servidor.sync_de_prueba(datetime(2026, 10, 21, 9, 5))


def _abrir_hoy(abrir, servidor, ruta="/", **k):
    p = abrir(servidor, ruta, esperar=False, **k)
    expect(p.locator("section#hoy")).to_be_visible()
    expect(p.locator("#hoy-comida .cifra")).not_to_have_text("—")
    return p


def _marcada(p) -> str:
    return p.locator('nav.pestanas .pestana[aria-current="page"]').inner_text().strip()


def _hoy(p):
    """Unit 174: what was done today, its line in «Esta semana»."""
    return p.locator("#hoy-semana-plan .dia-semana-plan.hoy .sesion-semana-plan")


def _sin_scroll(p) -> None:
    ancho = p.evaluate("document.documentElement.scrollWidth")
    assert ancho <= 390, f"horizontal scroll ({ancho}px)"


# -- R1 · C-138: the app opens in Hoy with its cards (three since unit 080) ------------------------------------------------------

@TEMAS
def test_abre_en_hoy_con_sus_tarjetas(servidor, abrir, capturar, oscuro):  # R1, R3, R9 · C-138, C-140
    servidor.dia_de_prueba()
    _garmin_de_prueba(servidor)
    p = _abrir_hoy(abrir, servidor, oscuro=oscuro)
    assert _marcada(p) == "Hoy"
    expect(p.locator("section#dia")).to_be_hidden()
    expect(p.locator("#hoy-comida .grande-hoy")).to_have_text(re.compile(r"^760 de [\d.]+ kcal$"))  # unit 174 (R-544)
    # unit 174 (R-539, R-540): no «Entreno de hoy»; the run is today's line in «Esta semana», with its ✓
    expect(p.locator("#hoy-entreno")).to_have_count(0)
    expect(_hoy(p)).to_have_text(["Carrera 45′ ✓ hecho"])
    llegas = p.locator("#hoy-como-llegas")
    # unit 120 (R-376): the three rings (sleep, HRV as «VFC», form) with the mean of the 7 nights, and the resting HR
    expect(llegas).to_contain_text("Sueño · 7 h 12")
    expect(llegas.locator(".cab-hoy h2")).to_contain_text("48 ppm")  # unit 178 (R-550): in the line of the title
    expect(llegas).to_contain_text("VFC 60 ms")
    expect(llegas).to_contain_text("media 61")
    expect(llegas).to_contain_text("Forma")
    expect(p.locator("#hoy-garmin-hora")).to_have_count(0)  # unit 174 (R-537): no hour of the sync
    expect(llegas).not_to_contain_text("sincronizado")
    expect(p.locator("#hoy-actualizar")).to_have_text("↻ Actualizar Garmin")
    expect(p.locator("#hoy-asistente")).to_have_count(0)  # unit 080 (S-27): three cards
    # unit 174: «Cómo llegas» and Comida are the `.tarjeta-hoy` (one navigates, the other opens its detail)
    expect(p.locator("section#hoy .tarjeta-hoy")).to_have_count(2)
    expect(p.locator("#entrada")).to_have_count(0)  # unit 080 (S-6): no box nor microphone
    expect(p.locator("#grabar")).to_have_count(0)
    for t in p.locator("section#hoy .tarjeta-hoy, #hoy-semana-plan .dia-semana-plan").all():
        assert t.bounding_box()["height"] >= 44
    _sin_scroll(p)
    capturar(p, f"hoy-con-datos-{'oscuro' if oscuro else 'claro'}", completa=True)

    # R1: the same figures as Nutrición › Día (unit 174, R-544: what was eaten, «760», as the total of Día)
    comido_hoy = p.locator("#hoy-comida .cifra").inner_text()
    assert comido_hoy == "760"
    p.locator("#hoy-comida .ver-mas").click()  # unit 174: tapping the food opens its detail; its link goes to Día
    expect(p.locator("section#dia")).to_be_visible()
    expect(p.locator("#total")).to_contain_text(comido_hoy)


def test_hoy_sin_entreno_y_sin_hrv(servidor, abrir, capturar):  # R1, R6 · C-143, G-47
    _garmin_de_prueba(servidor, hrv_de_anoche=False, carrera=False)
    p = _abrir_hoy(abrir, servidor)
    expect(_hoy(p)).to_have_text(["descanso"])  # unit 174 (R-540): nothing today, «descanso»
    expect(p.locator("#hoy-hrv")).to_contain_text("aún no ha llegado")
    assert "HRV 0" not in p.locator("#hoy-como-llegas").inner_text()
    capturar(p, "hoy-sin-hrv-claro", completa=True)
    p2 = _abrir_hoy(abrir, servidor, oscuro=True)
    expect(p2.locator("#hoy-hrv")).to_contain_text("aún no ha llegado")
    capturar(p2, "hoy-sin-hrv-oscuro", completa=True)


# -- R2 · C-139: each card takes to its place ------------------------------------------------------------------

def test_cada_tarjeta_lleva_a_su_sitio(servidor, abrir):  # R2 · C-139
    _garmin_de_prueba(servidor)
    p = _abrir_hoy(abrir, servidor)
    # unit 174 (R-542): the training of today takes to its analysis in Fitness from its line in «Esta semana»
    for enlace, sitio, pestana in (("#hoy-comida .ver-mas", "dia", "Nutrición"),
                                   ("#hoy-semana-plan .dia-semana-plan.hoy .sesion-semana-plan",
                                    "fitness/semanas/2026-10-19/e2e-carrera", "Fitness"),
                                   ("#hoy-como-llegas .ver-mas", "fitness", "Fitness")):
        p.locator(enlace).click()
        expect(p).to_have_url(f"{servidor.url}/#{sitio}")
        sitio = sitio.split("/")[0]
        expect(p.locator(f"section#{sitio}")).to_be_visible()
        assert _marcada(p) == pestana
        p.locator("nav.pestanas .pestana", has_text="Hoy").click()
        expect(p.locator("section#hoy")).to_be_visible()


# -- R4 · C-141, Q-13: the button runs, then the activity and the new hour show --------------------------------

@TEMAS
def test_actualizar_garmin_desde_hoy(servidor, abrir, capturar, oscuro):  # R4 · C-141, Q-13
    _garmin_de_prueba(servidor)
    dentro, soltar = threading.Event(), threading.Event()

    def traer(dia):
        dentro.set()
        assert soltar.wait(10)
        servidor.store.save_activities([Activity(activity_id="e2e-bici", activity_date=dia, activity_type="road_biking",
                                                 name="Bici por la tarde", duration_seconds=3600, calories=700)])

    servidor.actualizar_garmin.side_effect = traer
    p = _abrir_hoy(abrir, servidor, oscuro=oscuro)
    servidor.ahora = datetime(2026, 10, 21, 18, 42)
    try:
        p.locator("#hoy-actualizar").click()
        expect(p.locator("#hoy-actualizar")).to_have_text("Actualizando Garmin…")
        expect(p.locator("#hoy-actualizar")).to_be_disabled()
        assert dentro.wait(10)
        capturar(p, f"hoy-boton-en-marcha-{'oscuro' if oscuro else 'claro'}", completa=True)
    finally:
        soltar.set()
    expect(_hoy(p)).to_have_text(["Bici 1h ✓ hecho", "Carrera 45′ ✓ hecho"])  # unit 174: the ride, in today's line
    expect(p.locator("#hoy-garmin-hora")).to_have_count(0)  # unit 174 (R-537): no hour, also after updating
    expect(p.locator("#hoy-actualizar")).to_have_text("↻ Actualizar Garmin")
    servidor.actualizar_garmin.assert_called_once_with(HOY)


# -- R5 · C-142: a failure, with the routine's words; the hour stays -------------------------------------------

def test_actualizar_que_falla(servidor, abrir):  # R5 · C-142
    _garmin_de_prueba(servidor)
    servidor.actualizar_garmin.side_effect = GarminAuthError("token caducado")
    p = _abrir_hoy(abrir, servidor)
    p.locator("#hoy-actualizar").click()
    expect(p.locator("#hoy-garmin-error")).to_contain_text(MOTIVOS["sesion"])
    expect(p.locator("#hoy-garmin-error")).to_be_visible()
    expect(_hoy(p)).to_have_text(["Carrera 45′ ✓ hecho"])  # the data stay as they were


# -- R7 · C-144: the routine is syncing ------------------------------------------------------------------------

def test_con_la_rutina_en_marcha(servidor, abrir):  # R7 · C-144
    _garmin_de_prueba(servidor)
    p = _abrir_hoy(abrir, servidor)
    with cerrojo_sync(servidor.db.parent):
        p.locator("#hoy-actualizar").click()
        expect(p.locator("#hoy-garmin-error")).to_have_text(EN_MARCHA)
    servidor.actualizar_garmin.assert_not_called()
    expect(_hoy(p)).to_have_text(["Carrera 45′ ✓ hecho"])  # unit 174: no hour; the data stay as they were


# -- R1: the addresses that open Hoy (decision of 2026-10-24) and reloading in Hoy ----------------------------

@pytest.mark.parametrize("ruta", ["/", "/#hoy", "/?ir=hoy#hoy"], ids=["nada", "hoy", "desde-ajustes"])
def test_direcciones_que_abren_hoy(servidor, abrir, ruta):  # R1 · decision 2026-10-24
    p = _abrir_hoy(abrir, servidor, ruta)
    assert _marcada(p) == "Hoy"
    expect(p).to_have_url(servidor.url + "/#hoy")
    p.reload()
    expect(p.locator("section#hoy")).to_be_visible()
    expect(p.locator("section#dia")).to_be_hidden()
    assert _marcada(p) == "Hoy"
