"""Unit 129 (REC-66 of `ver-dia-movil`, R-397 · C-501): «Comparar» a week of «Tus semanas» with another needs, per
week, what was eaten and spent on average (over the days that count, those with the food closed) and the weights of
that week (for the list of its days). `nutricion.balance.semanas` brings them; nothing is stored, no new route.

Pure functions over invented day summaries (the shape `resumen_completo` gives) and the web over a temporary
SQLite; every value is invented. «Today» is Wednesday 2026-10-21.
"""
from __future__ import annotations

from datetime import date, timedelta

from tridata.models import DailyStats
from tridata.nutricion.balance import semanas

from test_balance import HOY, resumen_de_prueba, semana_de_prueba
from test_balance_web import Web

DOCE = date(2026, 10, 12)  # the Monday of the week before «today»'s


def _semana_cerrada() -> dict[date, dict]:
    """The week of 12 Oct with its 7 days closed: eaten 2,000..2,600 against 2,400 spent (Sunday 2,300)."""
    datos = {}
    for i in range(7):
        dia = DOCE + timedelta(days=i)
        datos[dia] = resumen_de_prueba(dia, comido=2000 + i * 100, gasto=2300 if i == 6 else 2400,
                                       estado="comida_cerrada", semana_014={
                                           "desde": "2026-10-12", "hasta": "2026-10-18", "dias": 7,
                                           "balance_medio_kcal": -85.7, "balance_pct": -3.6, "texto": "…"})
    return datos


def test_semana_con_comido_y_gasto_medios_y_sus_pesos():  # R3 · R-397, C-501
    datos = _semana_cerrada()
    datos.update({k: v for k, v in semana_de_prueba().items() if k <= HOY})
    pesos = [{"dia": "2026-10-13", "kg": 72.6}, {"dia": "2026-10-15", "kg": 73.0}, {"dia": "2026-10-20", "kg": 72.4}]
    lista = semanas(DOCE, HOY, resumen=datos.get, pesos=pesos)
    doce = lista[1]
    assert doce["comido_medio_kcal"] == 2300  # (2,000 + … + 2,600) / 7
    assert doce["gasto_medio_kcal"] == 2385.7  # (6 × 2,400 + 2,300) / 7
    assert doce["pesos"] == [{"dia": "2026-10-13", "kg": 72.6}, {"dia": "2026-10-15", "kg": 73.0}]
    assert doce["peso_medio_kg"] == 72.8
    # this week: only Monday and Tuesday count (today's food is open)
    esta = lista[0]
    assert esta["comido_medio_kcal"] == 2400  # (2,650 + 2,150) / 2
    assert esta["gasto_medio_kcal"] == 2250  # (2,500 + 2,000) / 2
    assert esta["pesos"] == [{"dia": "2026-10-20", "kg": 72.4}]


def test_semana_sin_dias_cerrados_ni_pesos():  # R5 · R-397
    datos = {HOY: resumen_de_prueba(HOY, comido=760, gasto=2000, estado="abierto")}
    lista = semanas(DOCE, HOY, resumen=datos.get, pesos=[])
    vacia = lista[1]
    assert vacia["dias"] == 0
    assert vacia["comido_medio_kcal"] is None and vacia["gasto_medio_kcal"] is None
    assert vacia["pesos"] == [] and vacia["peso_medio_kg"] is None
    assert "alimentos" not in str(lista)  # only totals (Q-3)


def test_la_ruta_de_semanas_los_trae(tmp_path):  # R3 · R-397 over /api/balance/semanas
    w = Web(tmp_path)
    for i in range(5):  # the week of 12 Oct: 5 days closed with Garmin at 2,400, 1,980 eaten
        dia = DOCE + timedelta(days=i)
        w.comer(dia, 1980)
        w.store.save_daily_stats(DailyStats(stat_date=dia, steps=20000, total_calories=2400))
    w.pesos.apuntar(date(2026, 10, 13), 72.6, hoy=HOY)
    w.semana_de_prueba()
    doce = w.get("/api/balance/semanas")["semanas"][1]
    assert (doce["desde"], doce["dias"]) == ("2026-10-12", 5)
    assert doce["comido_medio_kcal"] == 1980 and doce["gasto_medio_kcal"] == 2400
    assert doce["pesos"] == [{"dia": "2026-10-13", "kg": 72.6}]
