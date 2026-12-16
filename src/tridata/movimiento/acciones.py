"""The card that changes the class of a ride (unit 157, R6 · R-463, G-88): a family of the catalogue of the 021
(`nutricion.asistente.catalogo`), proposed by the team with `preparar_cambio` and applied with `hacer_cambio`.

`bici_clase`: «Voy a marcar la bici del 20-10 (25 min, 160 kcal) como entreno», with how it is now (before) and how it
stays (after). Proposing writes nothing; confirming saves Andrés' word as the buttons of Hoy and Fitness do
(`movimiento.ClasesBici`, «lo decidió Andrés»). Fields: `dia` (the day of the ride; not said, the day it was said),
`objeto` (its id or a piece of its name, when there are several that day), `texto` («entreno» or «desplazamiento»)
and `eleccion` (the number of which, when the team was asked to choose). Two rides that day and none said: the team
gets the choice; no ride outdoors that may be changed: it says so and proposes nothing.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from ..nutricion.asistente import Accion, Contexto, Peticion, corta, elegir, fecha_de, no, numero, tarjeta
from ..nutricion.recetas import normalizar
from . import ANDRES, DESPLAZAMIENTO, ENTRENO, TEXTO_ORIGEN, ClasesBici, clasificar, corregible, minutos

ACCION = "bici_clase"
DI_CLASE = "No sé si fue entreno o desplazamiento: dímelo"
SIN_GARMIN = "No tengo los datos de Garmin a mano: no puedo ver sus salidas en bici"


def _clase_dicha(texto: Any) -> str | None:
    plano = normalizar(texto) if isinstance(texto, str) else ""
    if "despla" in plano:
        return DESPLAZAMIENTO
    if "entren" in plano:
        return ENTRENO
    return None


def _bicis(ctx: Contexto, dia: date) -> list[dict]:
    return [a for a in ctx.store.activities_between(dia, dia) if corregible(a)] if ctx.store is not None else []


def _linea(a: dict) -> str:
    kcal = f", {numero(round(float(a['calories'])))} kcal" if a.get("calories") is not None else ""
    return f"{a.get('name') or 'bici'} ({minutos(a)} min{kcal})"


def _proponer(cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
    if ctx.store is None:
        return no(SIN_GARMIN)
    clase = _clase_dicha(cambio.texto)
    if clase is None:
        return no(DI_CLASE)
    dia = cambio.dia or cambio.fecha or peticion.fecha
    bicis = _bicis(ctx, dia)
    if not bicis:
        return no(f"El {corta(dia)} no hay ninguna salida en bici al aire libre que se pueda cambiar")
    dicho = cambio.objeto.strip() if isinstance(cambio.objeto, str) else ""
    if dicho:
        por_id = [a for a in bicis if str(a["activity_id"]) == dicho]
        buscado = normalizar(dicho)
        bicis = por_id or [a for a in bicis if buscado and buscado in normalizar(a.get("name") or "")]
        if not bicis:
            return no(f"El {corta(dia)} no hay ninguna salida en bici «{dicho}» que se pueda cambiar")
    parametros = {"dia": dia.isoformat(), "clase": clase, "ids": [str(a["activity_id"]) for a in bicis]}
    if cambio.eleccion is not None:
        return _rehacer(parametros, {"eleccion": cambio.eleccion}, ctx, peticion)
    if len(bicis) > 1:
        return elegir(accion=ACCION, parametros=parametros, peticion=peticion,
                      texto=f"el {corta(dia)} hay {len(bicis)} salidas en bici",
                      candidatos=[{"texto": f"número {i}: {_linea(a)}, id {a['activity_id']}", "eleccion": i}
                                  for i, a in enumerate(bicis, start=1)])
    return _rehacer({"actividad_id": str(bicis[0]["activity_id"]), "dia": dia.isoformat(), "clase": clase}, {}, ctx,
                    peticion)


def _rehacer(parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
    if ctx.store is None:
        return no(SIN_GARMIN)
    if "actividad_id" not in parametros:  # a choice: the number said
        ids = list(parametros.get("ids") or [])
        n = valores.get("eleccion")
        if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= len(ids):
            return no(f"Elige un número del 1 al {len(ids)}")
        parametros = {"actividad_id": ids[n - 1], "dia": parametros["dia"], "clase": parametros["clase"]}
    actividad = ctx.store.get_activity(parametros["actividad_id"])
    if actividad is None or not corregible(actividad):
        return no("Esa salida en bici ya no está entre las que se pueden cambiar")
    dia = fecha_de(str(actividad["activity_date"])[:10])
    clase = parametros["clase"]
    ahora = clasificar(ctx.store, [actividad])[str(actividad["activity_id"])]
    if ahora["origen"] == ANDRES and ahora["clase"] == clase:
        return no(f"Esa bici ya está marcada como {clase}: lo dijiste tú")
    texto = f"Voy a marcar la bici del {corta(dia)} ({_linea(actividad)}) como {clase}"
    return tarjeta(accion=ACCION, parametros={"actividad_id": str(actividad["activity_id"]), "dia": dia.isoformat(),
                                              "clase": clase},
                   peticion=peticion, texto=texto, antes=f"{ahora['clase']} ({TEXTO_ORIGEN[ahora['origen']]})",
                   despues=f"{clase} ({TEXTO_ORIGEN[ANDRES]})", dia=dia,
                   donde="en Hoy, el gasto de Nutrición › Día, Fitness y lo hecho del plan")


def _aplicar(parametros: dict, ctx: Contexto) -> str:
    # unit 164 (R-463): the day comes from the clock of the context, the hour from the system's
    ahora = datetime.combine(ctx.hoy(), datetime.now().time())
    ClasesBici(ctx.store.db_path).guardar(parametros["actividad_id"], parametros["clase"], ahora)
    return f"la bici del {corta(fecha_de(parametros['dia']))} queda como {parametros['clase']}"


ACCIONES = [
    Accion(ACCION, "marcar una salida en bici al aire libre como entreno o como desplazamiento (ir al gimnasio: "
           "suma al movimiento del día y no cuenta como entreno); lo que diga el atleta gana a la regla de los "
           "cincuenta minutos y no se pierde al sincronizar. dia: el día de la bici; objeto: su id o su nombre, si ese día "
           "hay más de una; texto: entreno o desplazamiento; eleccion: el número de cuál, si se lo has preguntado.",
           _proponer, _rehacer, _aplicar),
]

__all__ = ["ACCION", "ACCIONES"]
