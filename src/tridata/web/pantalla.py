"""What the screens share (unit 191): the repositories `crear_app` builds and what several domains do with them.

No routes here: each module of `web/` with its `rutas(pantalla, ...)` takes from this object what it needs.
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from ..nutricion import Ajustes, Cierres, Recetario, RegistroComidas, RegistroPeso
from ..nutricion.dia import FaltanAjustes, resumen_completo
from ..nutricion.suplementacion import Suplementacion
from ..plan import Planes
from ..plan.previsto_sesion import ObjetivosConPlan
from ..storage import DataStore
from ..sync import aviso_sync
from ..zapatillas import Zapatillas

log = logging.getLogger(__name__)

DIAS_RECIENTES = 14  # the planned training is chosen among the activities of the last 14 days (R-15)


@dataclass
class Pantalla:
    registro: RegistroComidas
    pesos: RegistroPeso
    ajustes: Ajustes
    objetivos: ObjetivosConPlan
    store: DataStore | None
    recetario: Recetario
    cierres: Cierres
    suplementacion: Suplementacion
    planes: Planes
    zapatillas: Zapatillas
    hoy: Callable[[], date]
    ahora: Callable[[], datetime]

    def recientes(self) -> list[dict]:
        if self.store is None:
            return []
        dia_hoy = self.hoy()  # today's own activities already count as done: they are not offered
        return self.store.activities_between(dia_hoy - timedelta(days=DIAS_RECIENTES), dia_hoy - timedelta(days=1))

    def dia(self, fecha: date) -> dict:
        """The day as the screen shows it: `nutricion.dia.resumen_completo` (unit 015), the same nutricion.md uses."""
        dia_hoy = self.hoy()
        resumen = resumen_completo(fecha, registro=self.registro, pesos=self.pesos, ajustes=self.ajustes,
                                   objetivos=self.objetivos, store=self.store, cierres=self.cierres, hoy=dia_hoy)
        # unit 018 (R-91): only today says whether Garmin is behind
        garmin_sync = (aviso_sync(self.store.estado_sync() if self.store is not None else None, self.ahora())
                       if fecha == dia_hoy else None)
        return {**resumen, "hoy": dia_hoy.isoformat(), "garmin_sync": garmin_sync,  # unit 016 (R3): midnight
                "suplementacion": self.suplementacion.resumen(fecha),
                "horas": self.suplementacion.horas_del_dia(fecha),
                "productos": self.suplementacion.productos()}  # unit 109: for «Añadir» of the block

    def al_dia(self) -> None:
        """Today's screen first brings the days up to date (unit 014); a failure there never hides the day."""
        try:
            self.cierres.al_dia(self.hoy())
        except Exception:  # noqa: BLE001 - logged, and the day is shown as it is
            log.exception("could not bring the closed days up to date")

    def resumenes(self) -> Callable[[date], dict | None]:
        """`fecha -> resumen_completo` (None without settings that day), each day computed ONCE per request."""
        hechos: dict[date, dict | None] = {}
        de_la_semana: dict = {}  # the week of unit 014 of each Monday, once per request (Cierres.bloque_del_dia)
        dia_hoy = self.hoy()

        def resumen(fecha: date) -> dict | None:
            if fecha not in hechos:
                try:
                    hechos[fecha] = resumen_completo(fecha, registro=self.registro, pesos=self.pesos,
                                                     ajustes=self.ajustes, objetivos=self.objetivos, store=self.store,
                                                     cierres=self.cierres, hoy=dia_hoy, semanas=de_la_semana)
                except FaltanAjustes:
                    hechos[fecha] = None
            return hechos[fecha]

        return resumen
