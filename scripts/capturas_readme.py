#!/usr/bin/env python3
"""Unit 126: the README screenshots, taken from the real app over an invented database.

Runs the app (`crear_app`) on a free port of 127.0.0.1 over a throwaway SQLite filled with made-up data — never
`~/.tridata`, never a running instance — and photographs seven screens in a 375 px phone with Playwright:

    today · nutrition · fitness · weeks · heart-rate · form · settings   →   docs/screenshots/<name>.png

Unit 152: `fitness` is «Tus semanas» in hours «por zonas», and `desktop` is the computer version (/escritorio, the
threshold session) in a 1440×900 window with a mouse, not a phone.

Every PNG stays under 400 KB (the scale goes down if one does not). Same server, clock and «today» as the E2E
tests (`tests/e2e/conftest.py`, «today» is Wednesday 2026-10-21). Run it from the root of the checkout:

    PYTHONPATH=src python scripts/capturas_readme.py [--salida docs/screenshots]

Needs the `e2e` extra (`python -m pip install -e ".[dev,e2e]"` and `python -m playwright install chromium`).
"""
from __future__ import annotations

import argparse
import importlib.util
import sqlite3
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ANCHO, ALTO = 375, 812
ANCHO_ESCRITORIO, ALTO_ESCRITORIO = 1440, 900  # unit 152: the desktop version
ESCALAS = (2, 1.5, 1)  # device scale factors, tried in order until the PNG fits
LIMITE = 400 * 1024
CLAVE_TEMA = "tridata.tema"
ZONAS = [[55, 120], [121, 140], [141, 155], [156, 168], [169, 180]]
PULSO = {"fc_max": 180, "fc_reposo": 55, "zonas_fc": ZONAS, "fc_origen": {"tipo": "prueba", "mes": "2025-11"}}
BLOQUES = ["15' calentar", "2x5' a 4:05 (2' rec)", "15' soltar"]


def _conftest():
    """The E2E `conftest.py` as a module: its `Servidor` (the app over a temporary SQLite) and its fixed «today»."""
    spec = importlib.util.spec_from_file_location("conftest_e2e", RAIZ / "tests" / "e2e" / "conftest.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("tests/e2e/conftest.py not found: run this from a full checkout")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


# -- the invented athlete -------------------------------------------------------------------------------------------

def _pulso_series(i: int) -> float:
    """42′ of threshold work: 15′ easy, 2 × 5′ hard with 2′ easy between them, 15′ easy."""
    tramos = ((900, 130), (960, 150), (1200, 162), (1260, 150), (1320, 135), (1620, 162), (1800, 150), (2520, 130))
    return float(next(p for fin, p in tramos if i < fin))


def _velocidad(i: int) -> float:
    return round(1000 / 245, 3) if 900 <= i < 1200 or 1320 <= i < 1620 else round(1000 / 330, 3)


def _vueltas(actividad: str, segundos: int, metros: int, fc: int) -> list:
    """Unit 152: a session in four laps — warm-up, steady, a harder part and a short push — each with its own HR."""
    from tridata.models import ActivityLap

    partes = ((0.2, -14), (0.55, 0), (0.18, 18), (0.07, 31))  # (share of the session, HR over its mean)
    return [ActivityLap(activity_id=actividad, lap_index=i, duration_seconds=round(segundos * parte),
                        distance_meters=round(metros * parte), avg_hr=fc + delta)
            for i, (parte, delta) in enumerate(partes)]


def sembrar(servidor, hoy: date) -> None:
    """Six months of a made-up triathlete: swims, rides, runs and gym; today's food, sleep, HRV and weight; a plan with
    an invented race, and one run with its heart rate second by second."""
    from tridata.models import Activity, DailyStats, HRVRecord, SleepRecord
    from tridata.nutricion import DESDE_SIEMPRE, Alimento
    from tridata.plan import Planes

    store = servidor.store
    servidor.ajustes.cambiar({**PULSO, "edad": 35, "altura_cm": 175, "limite_saludable_pct": 25},
                             desde=DESDE_SIEMPRE)
    with sqlite3.connect(servidor.db) as conn:  # the conftest's own swim: this athlete has their own
        conn.execute("DELETE FROM activities WHERE activity_id = 'e2e-natacion'")

    # a year: Mon swim · Tue ride · Wed run · Thu gym · Sat long ride · Sun long run, growing a little each month
    lunes_hoy = hoy - timedelta(days=hoy.weekday())
    actividades, vueltas = [], []
    for semana in range(53):
        lunes = lunes_hoy - timedelta(weeks=semana)
        f = 1.0 - semana * 0.006 + (0.08 if semana % 4 == 1 else 0) - (0.15 if semana % 4 == 3 else 0)
        semana_tipo = (
            (0, "lap_swimming", "Natación técnica", 3000, 2400, 128),
            (1, "road_biking", "Rodaje en bici", 5400, 45000, 126),
            (2, "running", "Rodaje suave", 3600, 10500, 138),
            (3, "strength_training", "Fuerza", 2700, None, 105),
            (5, "road_biking", "Bici larga", 12600, 100000, 130),
            (6, "running", "Tirada larga", 6300, 19000, 141),
        )
        for dia, tipo, nombre, segundos, metros, fc in semana_tipo:
            fecha = lunes + timedelta(days=dia)
            if fecha >= hoy or (semana == 1 and dia == 2):  # Wednesday of last week is the threshold session below
                continue
            actividades.append(Activity(
                activity_id=f"s{semana}-{dia}", activity_date=fecha, activity_type=tipo, name=nombre,
                duration_seconds=round(segundos * f), distance_meters=round(metros * f) if metros else None,
                avg_hr=fc + semana % 3, calories=round(segundos * f / 6),
                start_time_local=f"{fecha.isoformat()} 07:30:00"))
            if tipo != "strength_training":  # unit 152: laps at different HR, so «por zonas» has every colour
                vueltas.extend(_vueltas(f"s{semana}-{dia}", round(segundos * f), round(metros * f), fc + semana % 3))
    actividades.append(Activity(activity_id="hoy-rodaje", activity_date=hoy, activity_type="running",
                                name="Rodaje Z2", duration_seconds=3900, distance_meters=12000, avg_hr=136,
                                calories=650, start_time_local=f"{hoy.isoformat()} 07:30:00"))

    # the threshold session of last Wednesday, with its heart rate second by second
    umbral = lunes_hoy - timedelta(weeks=1) + timedelta(days=2)
    v = [_velocidad(i) for i in range(2520)]
    distancia, d = [], 0.0
    for x in v:
        distancia.append(round(d, 1))
        d += x
    actividades.append(Activity(activity_id="umbral", activity_date=umbral, activity_type="running",
                                name="Series de umbral", duration_seconds=2520, distance_meters=round(d), avg_hr=142,
                                calories=520, start_time_local=f"{umbral.isoformat()} 08:00:00"))
    store.save_activities(actividades)
    store.save_activity_laps(vueltas)
    store.guardar_detalle("umbral", {"t": [float(i) for i in range(2520)], "distancia": distancia,
                                     "pulso": [_pulso_series(i) for i in range(2520)], "velocidad": v,
                                     "altura": [None] * 2520, "potencia": [None] * 2520})

    # today: sleep, HRV, resting HR, steps and food in sections, with macros
    store.save_sleep(SleepRecord(sleep_date=hoy, total_sleep_seconds=27000, sleep_score=84))
    store.save_daily_stats(DailyStats(stat_date=hoy, steps=9800, resting_hr=47, total_calories=None))
    for i in range(7):
        store.save_hrv(HRVRecord(hrv_date=hoy - timedelta(days=i), last_night_avg=63 if i == 0 else 60 + i % 3))
    servidor.sync_de_prueba(datetime.combine(hoy, datetime.min.time()).replace(hour=9, minute=5))
    comidas = (
        ("desayuno", "Avena con plátano", 90, 380, 13, 68, 7),
        ("desayuno", "Café con leche", 250, 95, 6, 9, 4),
        ("media_manana", "Yogur natural", 125, 75, 5, 6, 3),
        ("comida", "Arroz con pollo", 380, 610, 42, 78, 13),
        ("comida", "Ensalada", 150, 90, 2, 6, 7),
        ("merienda", "Tostada con queso fresco", 120, 260, 14, 30, 8),
        ("cena", "Salmón con patata", 400, 640, 38, 52, 28),
    )
    for seccion, nombre, gramos, kcal, prot, hc, grasa in comidas:
        a = servidor.registro.anadir(Alimento(nombre=nombre, dia=hoy, cantidad=gramos, unidad="g", kcal=kcal,
                                              proteina_g=prot, hidratos_g=hc, grasa_g=grasa), hoy)
        servidor.registro.mover_seccion(a["id"], seccion)

    # weight: from 74,2 to 72,1 kg in the last two months
    for hace in range(0, 60, 2):
        servidor.pesos.apuntar(hoy - timedelta(days=hace), round(72.1 + hace * 0.035, 1), hoy=hoy)

    # the plan: an invented race in four days and this week's sessions
    carrera = hoy + timedelta(days=4)
    sesiones = [(lunes_hoy + timedelta(days=n)).isoformat() for n in range(7)]
    Planes(servidor.db).crear({
        "nombre": "Plan de ejemplo", "apartados": [{"titulo": "Sesiones", "parte": "sesiones_clave"}],
        "carreras": [{"apartado": 0, "nombre": "Triatlón de ejemplo", "fecha": carrera.isoformat(),
                      "objetivo": "5:30", "estado": "", "principal": True}],
        "sesiones": [{"apartado": 0, "fecha": umbral.isoformat(), "titulo": "Umbral 2×5′", "bloques": BLOQUES,
                      "clave": True}] + [
            {"apartado": 0, "fecha": f, "titulo": t, "bloques": [], "clave": False} for f, t in (
                (sesiones[0], "Natación técnica"), (sesiones[1], "Bici suave"), (sesiones[2], "Rodaje Z2"),
                (sesiones[3], "Fuerza"), (sesiones[5], "Activación"))]},
        datetime(2026, 10, 1, 9, 0))


# -- the seven screens ----------------------------------------------------------------------------------------------

def _hoy(p) -> str | None:
    p.goto(p.url_base + "/")
    p.locator("section#hoy").wait_for(state="visible")
    p.wait_for_function("() => (document.querySelector('#hoy-comida .cifra') || {}).textContent !== '—'")
    return None


def _nutricion(p) -> str | None:
    p.goto(p.url_base + "/#dia")
    p.wait_for_selector("body[data-dia]", state="attached")
    return None


def _fitness(p) -> str | None:
    _nutricion(p)
    p.locator("nav.pestanas .pestana", has_text="Fitness").click()
    p.locator("#fitness-grafica-semanas svg").wait_for(state="visible")
    p.wait_for_function("() => document.querySelector('#fitness-ctl').textContent !== '—'")
    return None


def _fitness_zonas(p) -> str | None:
    """Unit 152: «Tus semanas» in hours, «por zonas»."""
    _fitness(p)
    p.locator('#fitness-medidas button[data-medida="horas"]').click()
    p.locator("#fitness-por-zonas").click()
    p.wait_for_function("() => document.querySelector('#fitness-por-zonas').getAttribute('aria-pressed') === 'true'")
    p.locator("#fitness-grafica-semanas svg .barra-zona").first.wait_for(state="attached")
    return "#fitness-semanas"


def _semanas(p) -> str | None:
    _fitness(p)
    p.locator("#fitness-semanas-abrir").click()
    p.locator("#fitness-comparar-anterior").click()
    p.locator("#fitness-semanas-cifras").wait_for(state="visible")
    return "#fitness-semanas-cifras"


def _pulso(p) -> str | None:
    _fitness(p)
    lunes = p.evaluate("() => [...document.querySelectorAll('#fitness-grafica-semanas g.semana')]"
                       ".map((g) => g.dataset.lunes).filter(Boolean)")
    semana = sorted(lunes)[-2]  # last week: the threshold session
    p.locator(f'#fitness-grafica-semanas g.semana[data-lunes="{semana}"]').click()
    p.locator('#fitness-semana .actividad-semana[data-id="umbral"]').click()
    p.locator("#fitness-sesion .cabecera-analisis").wait_for(state="visible")
    return "#fitness-sesion"


def _forma(p) -> str | None:
    _fitness(p)
    p.locator("#fitness-analizar").click()
    p.locator("#fitness-tu-forma").wait_for(state="visible")
    p.locator("#forma-grafica-tsb svg polyline.linea-tsb").wait_for(state="attached")
    p.wait_for_function("() => document.querySelector('#forma-ctl').textContent.trim() !== '—'")
    return None


def _ajustes(p) -> str | None:
    p.goto(p.url_base + "/ajustes")
    p.locator("#cabecera-ajustes").wait_for(state="visible")
    return None


PANTALLAS = (  # (file, how to get there, dark theme)
    ("today", _hoy, False),
    ("nutrition", _nutricion, False),
    ("fitness", _fitness_zonas, False),
    ("weeks", _semanas, False),
    ("heart-rate", _pulso, True),
    ("form", _forma, False),
    ("settings", _ajustes, True),
)


def _escritorio(p) -> str | None:
    """Unit 152: the computer version, open on the threshold session of last week."""
    p.goto(p.url_base + "/escritorio?sesion=umbral&dias=42")
    p.locator('#lista-sesiones .sesion-fila[data-id="umbral"]').wait_for(state="visible")
    p.locator("#grafica svg.franjas").wait_for(state="visible")
    return None


ESCRITORIO = ("desktop", _escritorio, False)  # unit 152: (file, how to get there, dark theme)


def capturar(navegador, servidor, conftest, nombre: str, ir, oscuro: bool, salida: Path,
             movil: bool = True) -> tuple[int, float]:
    """Photographs one screen at the first scale whose PNG fits under `LIMITE`; returns (bytes, scale). `movil`
    False (unit 152): a computer window of 1440×900 with a mouse, at scale 1."""
    destino = salida / f"{nombre}.png"
    for escala in ESCALAS if movil else (1,):
        tamano = {"width": ANCHO, "height": ALTO} if movil else {"width": ANCHO_ESCRITORIO, "height": ALTO_ESCRITORIO}
        contexto = navegador.new_context(
            viewport=tamano, device_scale_factor=escala, has_touch=movil, is_mobile=movil,
            locale="es-ES", timezone_id="Europe/Madrid", color_scheme="dark" if oscuro else "light",
            service_workers="block")
        try:
            p = contexto.new_page()
            errores: list[str] = []
            p.on("pageerror", lambda e: errores.append(str(e)))  # noqa: B023 - one context per iteration
            p.clock.install(time=conftest.RELOJ_DEL_MOVIL)
            if oscuro:
                p.add_init_script(f"try {{ localStorage.setItem('{CLAVE_TEMA}', 'oscuro'); }} catch (e) {{}}")
            p.url_base = servidor.url
            arriba = ir(p)
            p.evaluate("(s) => window.scrollTo(0, s ? document.querySelector(s).getBoundingClientRect().top"
                       " + window.scrollY - 12 : 0)", arriba)
            p.wait_for_timeout(500)  # transitions end
            if errores:
                raise RuntimeError(f"{nombre}: JavaScript errors on the page: {errores}")
            p.screenshot(path=str(destino))
        finally:
            contexto.close()
        peso = destino.stat().st_size
        if peso < LIMITE:
            return peso, escala
    raise RuntimeError(f"{nombre}: {peso} bytes even at scale {ESCALAS[-1]} (limit {LIMITE})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--salida", type=Path, default=RAIZ / "docs" / "screenshots",
                        help="folder for the PNGs (default: docs/screenshots)")
    args = parser.parse_args(argv)
    args.salida.mkdir(parents=True, exist_ok=True)

    from playwright.sync_api import sync_playwright

    conftest = _conftest()
    with tempfile.TemporaryDirectory(prefix="tridata-capturas-") as tmp:
        servidor = conftest.Servidor(Path(tmp) / "base", conftest.AJUSTES_DE_PRUEBA)
        try:
            sembrar(servidor, conftest.HOY)
            with sync_playwright() as pw:
                navegador = pw.chromium.launch()
                try:
                    for nombre, ir, oscuro, movil in [(*p, True) for p in PANTALLAS] + [(*ESCRITORIO, False)]:
                        peso, escala = capturar(navegador, servidor, conftest, nombre, ir, oscuro, args.salida, movil)
                        tema = "oscuro" if oscuro else "claro"
                        print(f"{nombre}.png  {peso / 1024:6.1f} KB  escala {escala}  {tema}")
                finally:
                    navegador.close()
        finally:
            servidor.parar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
