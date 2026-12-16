"""The actions on a day (units 021 and 022): what was logged and the plan of today or a day to come.

Unit 021:
`pasos_dia` (R-76, the steps part): before = the steps set for that day or the default ones of Ajustes; the check is
the one of the screen of the day (`pasos_validos`); its effect on the expenditure and on the maintenance margin is
the day recomputed as `GET /api/dia` does. A past day is not changed: Garmin brings its steps.
`quitar_alimento` (R-74, the removing part): the food of the day of the request (or the day said), found by name;
the card is the confirmation (G-37) and it is removed with `RegistroComidas.borrar`, as the screen by hand does.

Unit 022 (REC-13):
`cambiar_alimento` (R-74): substitute a logged food by another or correct its quantity, as ONE action and ONE write
(G-40). What comes in is computed as when it is logged: something saved takes the kcal and the origin of the base
(`Recetario.para_apuntar`); a new quantity of the same thing not saved scales its kcal; anything else takes Claude's
`kcal_estimadas`, marked «estimado» on the card and in the row.
`mover_alimento` (R-75): to another day with the rule of the screen by hand (`RegistroComidas.cambiar`): a day to
come → planeado, today or a past day → comido. Its kcal do not change, so its origin stays.
`niveles_dia`, `objetivo_dia` (with the delay of the weight target, as the sheet «Cambiar %», R-18) and
`entreno_previsto` (scaled from an activity of the last 14 days, `kcal_previstas`), applied with
`ObjetivosDia.cambiar`: today or a day that has not come («ese día ya pasó»; a past day is spread in Balance).
The warning «tenías X, no Y» (R-77) in every action with a before, `pasos_dia` included: what the athlete said of the
before (`antes_dicho`) against what the base has.

Unit 075 (R-215, C-265, C-266): `seccion_alimento` puts a logged food in another section of Nutrición › día (the six
of `SECCIONES`, or «Sin sección») in its same row with `RegistroComidas.mover_seccion`: kcal, quantity and state stay.

Unit 047: a day may have several planned trainings. `entreno_previsto` ADDS one; it only replaces the one of the same
activity (Garmin's `tipo`; without it, the same `actividad_id`), and the card says which. At most `PREVISTOS_MAX`.

Bug 085: when a name is logged more than once that day, each candidate carries its number (its id) and its section,
and the change says which one with `eleccion` (as R-210 with the activities); a number that is not one of them is a
`no`, never another food.

Unit 111 (REC-54, R-334..R-339, G-74, S-113, S-114): `niveles_dia` and `objetivo_dia` with `hasta` prepare ONE card
for several days in a row (from today or a day to come, at most `RANGO_MAX`): the days that change with what they
had and where their objective came from, and apart the ones that do not (they already have it, or they are
maintenance for a race: those are asked one by one, as before). One «sí» saves them all with
`ObjetivosDia.cambiar_varios`, or none. Every card of the levels or the % says where the objective of the day comes
from (`margen.origen_del_objetivo`). Without `hasta`, or with `hasta` the same day, the card of one day as before.

Unit 171 (R-524..R-526): `entreno_previsto` also takes a sport («gimnasio», «bici», «natación», «carrera» and their
synonyms) when `objeto` is not the id of an activity and no day is said: minutes × the median kcal/min of that sport in
90 days (`plan.previsto_sesion.kcal_por_minuto`), saved with `deporte` instead of an activity. Gym or bike with a plan
in course that covers the day offer its session in the same card (field «Crear también la sesión en el plan»: sí, only
the session is created and its planned training comes from it; no, only the planned training). A sport that already
has its session that day is a «no» that says to change the session, also when named by an activity of that sport.

Bug 086 (R-229): `hora_seccion` puts the hour of a section of a day that has food (the same `poner_hora_seccion` as
the app); kcal, foods and margin do not change. «Sin sección» has no hour; a section with nothing that day is a `no`.
"""
from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable
from contextlib import closing
from datetime import date, timedelta
from typing import Any

from ..dia import DIAS_RETRASO_MAX, _retraso, plan_del_dia
from ..gasto import kcal_previstas
from ..margen import (
    NIVELES_POR_DEFECTO, PASOS_POR_DEFECTO, dias_de_retraso, objetivo_del_dia, origen_del_objetivo, texto_retraso,
)
from ..objetivo_dia import PREVISTOS_MAX, _porcentaje, niveles_validos, pasos_validos
from ..recetas import normalizar
from ..registro import MACROS, SECCIONES, Alimento, RegistroComidas, macros_al_cambiar
from ..suplementacion import Suplementacion, validar_hora
from . import (
    Accion, Contexto, Peticion, TarjetaMal, buscar_apuntado, campo, corta, descripcion_alimento, elegir, fecha_de, no,
    numero, tarjeta,
)

YA_PASO = "ese día ya pasó: sus pasos los trae Garmin"
YA_PASO_PLAN = "ese día ya pasó: un día pasado se reparte en Balance"
NO_ESTA = "Ese alimento ya no está apuntado."
NO_ENCUENTRO = "no encuentro ese entreno en los últimos 14 días"
RANGO_MAX = 60  # S-114: a change of several days spans at most 60 days in a row


# -- R-77: what the athlete says of the before ------------------------------------------------------------------------------

_CIFRA = re.compile(r"(\d{1,3}(?:\.\d{3})+(?![\d,])|\d+(?:[.,]\d+)?)\s*(mil\b)?", re.IGNORECASE)


def cifra_dicha(texto: Any) -> float | None:
    """The number in what was said of the before: «8 mil» 8000, «8.000» 8000, «71,8» 71.8; None if there is none."""
    if not isinstance(texto, str):
        return None
    m = _CIFRA.search(texto)
    if m is None:
        return None
    crudo = m.group(1)
    n = float(crudo.replace(".", "")) if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", crudo) else float(crudo.replace(",", "."))
    return n * 1000 if m.group(2) else n


def aviso_antes(antes_dicho: Any, antes: Any, como: Callable[[float], str]) -> list[str]:
    """«tenías 10.000, no 8.000» when what he said of the before is not what the base has (R-77); else nothing."""
    dicho = cifra_dicha(antes_dicho)
    if dicho is None or antes is None or isinstance(antes, bool):
        return []
    try:
        guardado = float(antes)
    except (TypeError, ValueError):
        return []
    return [] if abs(guardado - dicho) < 1e-9 else [f"tenías {como(guardado)}, no {como(dicho)}"]


def _con_dicho(parametros: dict, antes_dicho: Any) -> dict:
    return {**parametros, "antes_dicho": antes_dicho} if antes_dicho else parametros


# -- the effect of a change of the plan of a day on its expenditure ------------------------------------------------------

class _ConCambios:
    """The objectives of the day as they would be with other values on `dia` (to show the effect)."""

    def __init__(self, objetivos: Any, dia: date, **campos: Any) -> None:
        self._objetivos, self._dia, self._campos = objetivos, dia, campos

    def del_dia(self, dia: date) -> dict | None:
        actual = self._objetivos.del_dia(dia)
        if dia != self._dia:
            return actual
        base = actual or {"dia": dia.isoformat(), "tipo": None, "porcentaje": None, "niveles": None, "entreno": None,
                          "pasos": None, "previsto": None, "previstos": [], "repartido": False, "creado": None}
        return {**base, **self._campos}

    def __getattr__(self, nombre: str) -> Any:
        return getattr(self._objetivos, nombre)


def _mantenimiento(resumen: dict) -> float | None:
    return next((m["kcal"] for m in resumen.get("margenes", []) if m.get("nivel") == 0), None)


def _efecto(ctx: Contexto, dia: date, **campos: Any) -> list[str]:
    """The expenditure and the maintenance margin before and after, computed on the PC (R-67, R-76)."""
    antes = ctx.resumen(dia)
    despues = ctx.resumen(dia, objetivos=_ConCambios(ctx.objetivos, dia, **campos))
    if antes is None or despues is None:
        return []
    lineas = []
    g0, g1 = round(antes["gasto"]["kcal"]), round(despues["gasto"]["kcal"])
    if g0 != g1:
        lineas.append(f"Gasto estimado del {corta(dia)}: {numero(g0)} → {numero(g1)} kcal")
    m0, m1 = _mantenimiento(antes), _mantenimiento(despues)
    if m0 is not None and m1 is not None and round(m1 - m0):
        diferencia = round(m1 - m0)
        lineas.append(f"En mantenimiento te quedan {numero(abs(diferencia))} kcal {'más' if diferencia > 0 else 'menos'}")
    return lineas


def _dia_corregido(parametros: dict, valores: dict) -> tuple[date, str | None]:
    """The day of the card, or the one corrected on it (a corrected day that is not a date keeps the card's)."""
    try:
        return fecha_de(valores.get("dia", parametros["dia"])), None
    except TarjetaMal:
        if "dia" not in valores:
            raise
        return fecha_de(parametros["dia"]), "el día no es una fecha"


# -- pasos_dia ------------------------------------------------------------------------------------------------------

def _por_defecto(ctx: Contexto, dia: date) -> int:
    valor = ctx.ajustes.vigentes(dia).pasos_por_defecto
    return PASOS_POR_DEFECTO if valor is None else int(valor)


def _pasos_de(ctx: Contexto, dia: date) -> int:
    objetivo = ctx.objetivos.del_dia(dia)
    return int(objetivo["pasos"]) if objetivo and objetivo.get("pasos") is not None else _por_defecto(ctx, dia)


def _proponer_pasos(cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
    if cambio.valor is None:
        return no("No sé cuántos pasos quieres para ese día")
    dia = cambio.dia or peticion.fecha
    return _rehacer_pasos(_con_dicho({"dia": dia.isoformat(), "pasos": cambio.valor}, cambio.antes_dicho), {}, ctx,
                          peticion)


def _rehacer_pasos(parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
    dia, error = _dia_corregido(parametros, valores)
    crudo = valores.get("pasos", parametros["pasos"])
    try:
        pasos: Any = pasos_validos(crudo)
        if pasos is None:
            pasos, error = crudo, error or "faltan los pasos previstos"
    except ValueError as exc:
        pasos, error = crudo, error or str(exc)
    if dia < peticion.fecha:  # resolved with the day it was said, so a card confirmed after midnight still applies
        error = YA_PASO
    antes, defecto = _pasos_de(ctx, dia), _por_defecto(ctx, dia)
    if error is None and pasos == antes:
        return no(f"Los pasos previstos del {corta(dia)} ya son {numero(antes)}")
    return tarjeta(
        accion="pasos_dia", parametros=_con_dicho({"dia": dia.isoformat(), "pasos": pasos}, parametros.get("antes_dicho")),
        peticion=peticion, texto=f"Voy a cambiar los pasos previstos del {corta(dia)}: {numero(antes)} → {numero(pasos)}",
        antes=numero(antes), despues=numero(pasos), dia=dia,
        donde=f"solo ese día, los pasos por defecto siguen en {numero(defecto)}",
        avisos=aviso_antes(parametros.get("antes_dicho"), antes, numero),
        lineas=_efecto(ctx, dia, pasos=pasos) if error is None else [],
        campos=[campo("pasos", "Pasos previstos", "numero", pasos), campo("dia", "Día", "fecha", dia.isoformat())],
        error=error)


def _aplicar_pasos(parametros: dict, ctx: Contexto) -> str:
    dia = fecha_de(parametros["dia"])
    guardado = ctx.objetivos.cambiar(dia, pasos=parametros["pasos"])  # the same method as the screen by hand
    return f"los pasos previstos del {corta(dia)} son {numero(guardado['pasos'])}"


# -- finding a logged food (quitar, cambiar, mover) ------------------------------------------------------------------

def _buscar(cambio: Any, ctx: Contexto, peticion: Peticion, accion: str, que: str,
            parametros: dict) -> dict | list[dict]:
    """The rows logged with that name on the day said (or of the request); a `no` or an `elegir` if not one."""
    dia = cambio.dia or peticion.fecha
    encontrados = buscar_apuntado(ctx, dia, cambio.objeto)
    if not encontrados:
        cuando = "Hoy" if dia == ctx.hoy() else f"El {corta(dia)}"
        return no(f"{cuando} no tienes ningún {cambio.objeto} apuntado")
    eleccion = getattr(cambio, "eleccion", None)
    if eleccion is not None:  # bug 085: the one said by its number, only among those of that name and day
        if isinstance(eleccion, bool) or not isinstance(eleccion, int):  # unit 111 (R-339): a whole number only
            return no("la elección tiene que ser un número entero: el número de uno de los que te he enseñado")
        elegido = [a for a in encontrados if a["id"] == eleccion]
        return elegido or no(f"el número {eleccion} no es ningún {cambio.objeto} del {corta(dia)}: elige uno de "
                             f"los que te he enseñado")
    if len(encontrados) == 1:
        return encontrados
    return elegir(accion=accion, parametros={**parametros, "dia": dia.isoformat(),
                                             "candidatos": [a["id"] for a in encontrados]},
                  peticion=peticion, texto=f"¿Cuál quieres {que} del {corta(dia)}?",
                  candidatos=[{"eleccion": a["id"], "texto": descripcion_alimento(a),
                               "seccion": NOMBRE_SECCION.get(a.get("seccion"), NOMBRE_SECCION[None])}
                              for a in encontrados])


def _fila_elegida(parametros: dict, valores: dict, ctx: Contexto) -> dict:
    """The row of the card (or the candidate chosen); a `no` dict if it is no longer logged."""
    ident = parametros.get("id")
    if "eleccion" in valores:
        if valores["eleccion"] not in parametros.get("candidatos", []):
            return no("Elige uno de los que te he enseñado")
        ident = valores["eleccion"]
    if isinstance(ident, bool) or not isinstance(ident, int):
        raise TarjetaMal("la tarjeta no dice qué alimento")
    try:
        return ctx.registro.alimento(ident)
    except KeyError:
        return no(NO_ESTA)


def _que(fila: dict) -> str:
    """«yogur natural de prueba 125 g (75 kcal)»: the food without its hour."""
    return descripcion_alimento({**fila, "creado": None})


def _cuanto(fila: dict) -> str:
    """«100 g (360 kcal)»: the quantity and the kcal, without the name."""
    return descripcion_alimento({**fila, "nombre": "", "creado": None}).strip()


# -- quitar_alimento --------------------------------------------------------------------------------------------------

def _tarjeta_quitar(fila: dict, peticion: Peticion) -> dict:
    dia = date.fromisoformat(fila["dia"])
    que = descripcion_alimento(fila)
    return tarjeta(accion="quitar_alimento", parametros={"id": fila["id"], "dia": fila["dia"]}, peticion=peticion,
                   texto=f"Voy a quitar del {corta(dia)}: {que}", antes=que, dia=dia,
                   donde=f"en Nutrición › Día, el {corta(dia)}; lo demás del día no cambia")


def _proponer_quitar(cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
    if not cambio.objeto:
        return no("No sé qué quieres quitar")
    encontrados = _buscar(cambio, ctx, peticion, "quitar_alimento", "quitar", {})
    if isinstance(encontrados, dict):
        return encontrados
    return _tarjeta_quitar(encontrados[0], peticion)


def _rehacer_quitar(parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
    fila = _fila_elegida(parametros, valores, ctx)
    return fila if fila.get("tipo") == "no" else _tarjeta_quitar(fila, peticion)


def _aplicar_quitar(parametros: dict, ctx: Contexto) -> str:
    borrado = ctx.registro.borrar(parametros["id"])  # the card was the confirmation (G-37, R-11)
    return f"he quitado {borrado['nombre']} del {corta(date.fromisoformat(borrado['dia']))}"


# -- cambiar_alimento -------------------------------------------------------------------------------------------------

def _unidad(texto: Any) -> str | None:
    u = normalizar(texto if isinstance(texto, str) else None).replace(" ", "")
    if u in ("g", "gr", "gramo", "gramos"):
        return "g"
    if u in ("unidad", "unidades", "ud", "uds", "u"):
        return "unidad"
    return (texto.strip() or None) if isinstance(texto, str) else None


def _como_numero(valor: Any) -> Any:
    if isinstance(valor, str):
        try:
            return float(valor.strip().replace(",", "."))
        except ValueError:
            return valor
    return valor


def _origen_corto(origen: str) -> str:
    """«de tu ingrediente «manzana de prueba»» → «de tu ingrediente» (the name is already on the card)."""
    return re.sub(r"\s*«[^»]*»", "", origen).strip()


def _lo_nuevo(ctx: Contexto, fila: dict, nombre: str, cantidad: Any, unidad: str | None,
              kcal_estimadas: Any) -> tuple[dict | None, str | None]:
    """What comes in, computed as when it is logged; (None, why) if it cannot be worked out."""
    sustituye = normalizar(nombre) != normalizar(fila["nombre"])
    guardado = ctx.recetario._objetivo(nombre)  # noqa: SLF001 - the same lookup as logging a dictated food (G-31)
    if cantidad is None and not sustituye:
        cantidad = fila["cantidad"]
    if unidad is None and not sustituye:
        unidad = fila["unidad"]
    if cantidad is None and guardado and guardado[0] == "fijo" and guardado[1]["por"] == "unidad":
        cantidad = 1
    if cantidad is not None and (isinstance(cantidad, bool) or not isinstance(cantidad, (int, float)) or cantidad <= 0):
        return None, f"{nombre}: la cantidad tiene que ser mayor que 0"
    if guardado is not None:
        tipo, cosa = guardado
        try:
            calculado = ctx.recetario.para_apuntar(tipo, cosa["id"], cantidad, unidad)
        except (KeyError, ValueError) as exc:
            return None, str(exc)
        return {"nombre": calculado["nombre"], "cantidad": calculado["cantidad"], "unidad": calculado["unidad"],
                "kcal": calculado["kcal"], "origen": calculado["origen"], "provisional": calculado["provisional"],
                "estimado": False, **{k: calculado[k] for k in MACROS}}, None
    if (not sustituye and kcal_estimadas is None and fila["kcal"] is not None and fila["cantidad"]
            and cantidad is not None and unidad == fila["unidad"]):
        return {"nombre": fila["nombre"], "cantidad": cantidad, "unidad": unidad,
                "kcal": round(fila["kcal"] * cantidad / fila["cantidad"], 1), "origen": fila["origen"],
                "provisional": fila["provisional"], "estimado": fila["estimado"]}, None
    if kcal_estimadas is None:
        return None, f"No sé cuántas kcal tiene {nombre}: dímelo o guárdalo en Recetas"
    if isinstance(kcal_estimadas, bool) or not isinstance(kcal_estimadas, (int, float)) or kcal_estimadas < 0:
        return None, f"{nombre}: las kcal no valen"
    return {"nombre": nombre, "cantidad": cantidad, "unidad": unidad, "kcal": kcal_estimadas, "origen": None,
            "provisional": False, "estimado": True}, None


def _proponer_cambiar(cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
    if not cambio.objeto:
        return no("No sé qué alimento quieres cambiar")
    nombre = " ".join((cambio.texto or "").split()) or None
    if nombre is None and cambio.cantidad is None:
        return no(f"No sé qué quieres cambiar de {cambio.objeto}")
    parametros = _con_dicho({"nombre": nombre, "cantidad": cambio.cantidad, "unidad": _unidad(cambio.unidad),
                             "kcal_estimadas": cambio.kcal_estimadas}, cambio.antes_dicho)
    encontrados = _buscar(cambio, ctx, peticion, "cambiar_alimento", "cambiar", parametros)
    if isinstance(encontrados, dict):
        return encontrados
    return _rehacer_cambiar({**parametros, "id": encontrados[0]["id"]}, {}, ctx, peticion)


def _rehacer_cambiar(parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
    fila = _fila_elegida(parametros, valores, ctx)
    if fila.get("tipo") == "no":
        return fila
    dia = date.fromisoformat(fila["dia"])
    nombre = parametros.get("nombre") or fila["nombre"]
    if not isinstance(nombre, str):
        raise TarjetaMal("la tarjeta no dice qué alimento entra")
    cantidad = _como_numero(valores.get("cantidad", parametros.get("cantidad")))
    estimadas = _como_numero(valores.get("kcal", parametros.get("kcal_estimadas")))
    nuevo, error = _lo_nuevo(ctx, fila, nombre, cantidad, parametros.get("unidad"), estimadas)
    salida = {k: v for k, v in parametros.items() if k not in ("eleccion", "candidatos")}
    salida.update(id=fila["id"], dia=fila["dia"], cantidad=cantidad,
                  kcal_estimadas=estimadas if "kcal" in valores else parametros.get("kcal_estimadas"))
    if nuevo is None:
        return tarjeta(accion="cambiar_alimento", parametros=salida, peticion=peticion,
                       texto=f"Voy a cambiar en el {corta(dia)}: {_que(fila)} → {nombre}", antes=_que(fila), dia=dia,
                       campos=[campo("cantidad", "Cantidad", "numero", cantidad)], error=error)
    if all(nuevo[k] == fila[k] for k in ("nombre", "cantidad", "unidad", "kcal")):
        return no(f"{fila['nombre']} del {corta(dia)} ya es {_cuanto(fila)}")
    salida["nuevo"] = nuevo
    de = f", {_origen_corto(nuevo['origen'])}" if nuevo["origen"] else (", estimado" if nuevo["estimado"] else "")
    if normalizar(nuevo["nombre"]) != normalizar(fila["nombre"]):
        texto = f"Voy a cambiar en el {corta(dia)}: {_que(fila)} → {_que(nuevo)}{de}"
    else:
        texto = f"Voy a cambiar {fila['nombre']} del {corta(dia)}: {_cuanto(fila)} → {_cuanto(nuevo)}{de}"
    campos = [campo("cantidad", "Cantidad", "numero", nuevo["cantidad"])]
    if nuevo["estimado"] and nuevo["origen"] is None and nuevo["nombre"] != fila["nombre"]:
        campos.append(campo("kcal", "kcal (estimado)", "numero", nuevo["kcal"]))
    unidad = fila["unidad"] or "g"
    return tarjeta(accion="cambiar_alimento", parametros=salida, peticion=peticion, texto=texto, antes=_que(fila),
                   despues=_que(nuevo), dia=dia, donde=f"en Nutrición › Día, el {corta(dia)}; lo demás del día no cambia",
                   avisos=aviso_antes(parametros.get("antes_dicho"), fila["cantidad"],
                                      lambda n: f"{numero(n)} {unidad}"),
                   campos=campos)


def _aplicar_cambiar(parametros: dict, ctx: Contexto) -> str:
    """ONE write (G-40): name, quantity, unit and kcal with their origin, checked as `RegistroComidas.cambiar` does.

    `RegistroComidas.cambiar` drops the origin of new kcal (unit 016, kcal by hand); here they come from what is
    saved (or are Claude's estimate), so they keep it, in the same UPDATE. Unit 098 (R-271, R5): the macros as
    `macros_al_cambiar` says (a saved one's; none for another food; the same food's scaled as its kcal)."""
    nuevo, ident = parametros["nuevo"], parametros["id"]
    with closing(sqlite3.connect(ctx.registro.db_path)) as conn:
        conn.row_factory = sqlite3.Row
        with conn:
            fila = RegistroComidas._leer(conn, ident)  # noqa: SLF001 - the same store and row as the screen by hand
            limpio = Alimento.desde_dict({**nuevo, "dia": fila["dia"]})
            if limpio.cantidad is not None and limpio.kcal is None:
                raise ValueError(f"«{limpio.nombre}» tiene cantidad pero no kcal")
            otro = normalizar(limpio.nombre) != normalizar(fila["nombre"])
            macros = macros_al_cambiar(fila, {k: nuevo.get(k) for k in MACROS}, limpio.kcal, otro)
            conn.execute(
                "UPDATE alimento_apuntado SET nombre = ?, cantidad = ?, unidad = ?, kcal = ?, estimado = ?, "
                "pendiente_cantidad = ?, origen = ?, provisional = ?, proteina_g = ?, hidratos_g = ?, grasa_g = ? "
                "WHERE id = ?",
                (limpio.nombre, limpio.cantidad, limpio.unidad, limpio.kcal, int(bool(nuevo["estimado"])),
                 int(limpio.pendiente_cantidad), nuevo["origen"], int(bool(nuevo["provisional"])),
                 *(macros[k] for k in MACROS), ident))
            guardado = RegistroComidas._fila(RegistroComidas._leer(conn, ident))  # noqa: SLF001
    return f"en el {corta(date.fromisoformat(guardado['dia']))} queda {_que(guardado)}"


# -- mover_alimento ---------------------------------------------------------------------------------------------------

def _proponer_mover(cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
    if not cambio.objeto:
        return no("No sé qué alimento quieres pasar a otro día")
    if cambio.fecha is None:
        return no(f"No sé a qué día quieres pasar {cambio.objeto}")
    parametros = {"destino": cambio.fecha.isoformat()}
    encontrados = _buscar(cambio, ctx, peticion, "mover_alimento", "pasar a otro día", parametros)
    if isinstance(encontrados, dict):
        return encontrados
    return _rehacer_mover({**parametros, "id": encontrados[0]["id"]}, {}, ctx, peticion)


def _rehacer_mover(parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
    fila = _fila_elegida(parametros, valores, ctx)
    if fila.get("tipo") == "no":
        return fila
    origen = date.fromisoformat(fila["dia"])
    error = None
    try:
        destino = fecha_de(valores.get("fecha", parametros["destino"]))
    except TarjetaMal:
        if "fecha" not in valores:
            raise
        destino, error = fecha_de(parametros["destino"]), "el día no es una fecha"
    if error is None and destino == origen:
        return no(f"{fila['nombre']} ya está en el {corta(origen)}")
    estado = "planeado" if destino > ctx.hoy() else "comido"  # the rule of `RegistroComidas.cambiar` (`_estado`)
    return tarjeta(accion="mover_alimento", parametros={"id": fila["id"], "destino": destino.isoformat()},
                   peticion=peticion,
                   texto=f"Voy a mover {_que(fila)} del {corta(origen)} al {corta(destino)}, como {estado}",
                   antes=corta(origen), despues=corta(destino), dia=origen,
                   donde=f"en Nutrición › Día: sale del {corta(origen)} y entra en el {corta(destino)}",
                   campos=[campo("fecha", "Pasar al día", "fecha", destino.isoformat())], error=error)


def _aplicar_mover(parametros: dict, ctx: Contexto) -> str:
    fila = ctx.registro.alimento(parametros["id"])
    movido = ctx.registro.cambiar(fila["id"], {"nombre": fila["nombre"], "cantidad": fila["cantidad"],
                                               "unidad": fila["unidad"], "kcal": fila["kcal"],
                                               "dia": parametros["destino"]}, hoy=ctx.hoy())
    return f"{movido['nombre']} está en el {corta(date.fromisoformat(movido['dia']))}, {movido['estado']}"


# -- seccion_alimento (unit 075) ----------------------------------------------------------------------------------------

NOMBRE_SECCION = {"desayuno": "Desayuno", "media_manana": "Media mañana", "comida": "Comida", "merienda": "Merienda",
                  "cena": "Cena", "carrera": "Nutrición en carrera", None: "Sin sección"}
_SIN = "sin"  # the key of «Sin sección» in the card (JSON has no None key we can compare against a text)


def _clave_seccion(texto: Any) -> str | None:
    """The key of the section said (its key or the name seen, any case and accents), `_SIN`, or None if not one."""
    if not isinstance(texto, str):
        return None
    dicho = normalizar(texto.replace("_", " ")).strip()
    for clave, nombre in NOMBRE_SECCION.items():
        if dicho in {normalizar(nombre), normalizar((clave or "").replace("_", " "))} - {""}:
            return clave if clave is not None else _SIN
    return _SIN if dicho in {"sin seccion", "ninguna"} else None


def _secciones_validas() -> str:
    return ", ".join(NOMBRE_SECCION.values())


def _proponer_seccion(cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
    if not cambio.objeto:
        return no("No sé qué alimento quieres pasar de sección")
    clave = _clave_seccion(cambio.texto)
    if clave is None:
        dicho = f"«{cambio.texto}» no es una sección" if cambio.texto else "No sé a qué sección quieres pasarlo"
        return no(f"{dicho} de Nutrición › día: tiene que ser una de {_secciones_validas()}")
    parametros = {"seccion": clave}
    encontrados = _buscar(cambio, ctx, peticion, "seccion_alimento", "pasar de sección", parametros)
    if isinstance(encontrados, dict):
        return encontrados
    return _rehacer_seccion({**parametros, "id": encontrados[0]["id"]}, {}, ctx, peticion)


def _rehacer_seccion(parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
    fila = _fila_elegida(parametros, valores, ctx)
    if fila.get("tipo") == "no":
        return fila
    clave = parametros.get("seccion")
    seccion = None if clave == _SIN else clave
    if seccion is not None and seccion not in SECCIONES:
        raise TarjetaMal("la tarjeta no dice una sección")
    dia = date.fromisoformat(fila["dia"])
    nombre = NOMBRE_SECCION[seccion]
    if fila.get("seccion") == seccion:
        return no(f"{fila['nombre']} ya está en {nombre} el {corta(dia)}")
    return tarjeta(accion="seccion_alimento", parametros={"id": fila["id"], "seccion": clave}, peticion=peticion,
                   texto=f"Voy a pasar {_que(fila)} del {corta(dia)} a {nombre}",
                   antes=NOMBRE_SECCION.get(fila.get("seccion"), "Sin sección"), despues=nombre, dia=dia,
                   donde=f"en Nutrición › Día, el {corta(dia)}: el mismo alimento, con sus kcal, en otra sección")


def _aplicar_seccion(parametros: dict, ctx: Contexto) -> str:
    seccion = None if parametros["seccion"] == _SIN else parametros["seccion"]
    movido = ctx.registro.mover_seccion(parametros["id"], seccion)
    return f"{movido['nombre']} está en {NOMBRE_SECCION[seccion]} el {corta(date.fromisoformat(movido['dia']))}"


# -- hora_seccion (bug 086, R-229) -------------------------------------------------------------------------------------

def _proponer_hora_seccion(cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
    clave = _clave_seccion(cambio.texto)
    if clave is None or clave == _SIN:
        dicho = f"«{cambio.texto}» no es una sección con hora" if cambio.texto else "No sé de qué sección es la hora"
        return no(f"{dicho}: tiene que ser una de {', '.join(NOMBRE_SECCION[s] for s in SECCIONES)}")
    dia = cambio.dia or peticion.fecha
    return _rehacer_hora_seccion({"dia": dia.isoformat(), "seccion": clave, "hora": cambio.hora}, {}, ctx, peticion)


def _rehacer_hora_seccion(parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
    dia = fecha_de(parametros["dia"])
    seccion = parametros.get("seccion")
    if seccion not in SECCIONES:
        raise TarjetaMal("la tarjeta no dice una sección con hora")
    nombre = NOMBRE_SECCION[seccion]
    try:
        hora = validar_hora(valores.get("hora", parametros.get("hora")))
    except ValueError:
        return no(f"No sé a qué hora fue la {nombre} del {corta(dia)}: dímela como HH:MM (p. ej. 16:00)")
    if not any(a.get("seccion") == seccion for a in ctx.registro.apuntes_del_dia(dia)):
        return no(f"No hay nada en la {nombre} del {corta(dia)}: la hora va con una sección que tiene comida")
    antes = Suplementacion(ctx.registro.db_path).horas_del_dia(dia)[seccion]
    if not antes["aproximada"] and antes["hora"] == hora:
        return no(f"La {nombre} del {corta(dia)} ya está a las {hora}")
    de_antes = f"~{antes['hora']}" if antes["aproximada"] else antes["hora"]
    return tarjeta(accion="hora_seccion", parametros={"dia": dia.isoformat(), "seccion": seccion, "hora": hora},
                   peticion=peticion, texto=f"Voy a poner la {nombre} del {corta(dia)} a las {hora}",
                   antes=de_antes, despues=hora, dia=dia,
                   donde=f"en Nutrición › Día, el {corta(dia)}: solo la hora de la {nombre}; los alimentos y las "
                         "kcal no cambian")


def _aplicar_hora_seccion(parametros: dict, ctx: Contexto) -> str:
    dia = fecha_de(parametros["dia"])
    Suplementacion(ctx.registro.db_path).poner_hora_seccion(dia, parametros["seccion"], parametros["hora"])
    return f"la {NOMBRE_SECCION[parametros['seccion']]} del {corta(dia)} está a las {parametros['hora']}"


# -- niveles_dia, objetivo_dia: the texts ---------------------------------------------------------------------------------

def _pct(n: float) -> str:
    """«−20», «0», «+10»: a level with its sign."""
    return "0" if n == 0 else f"{'+' if n > 0 else '−'}{numero(abs(n))}"


def _niveles_texto(niveles: list) -> str:
    return " / ".join(_pct(n) for n in niveles) + " %"


def _niveles_crudos(valor: Any) -> Any:
    """The levels as said or as corrected on the card («-25, -10»)."""
    if isinstance(valor, str):
        return [p.replace("%", "").strip() for p in re.split(r"[,;/]", valor) if p.replace("%", "").strip()]
    return valor


# -- where the objective of a day comes from, and a range of days (unit 111) -------------------------------------------

def _del_dia(ctx: Contexto, dia: date, vigentes: Any = None) -> dict:
    """What a card of the levels or the % needs of one day: its row, its %, where it comes from and its race."""
    objetivo = ctx.objetivos.del_dia(dia) or {}
    vigentes = vigentes if vigentes is not None else ctx.ajustes.vigentes(dia)
    plan = plan_del_dia(vigentes)
    del_dia = objetivo_del_dia(objetivo, plan)
    motivo = plan.get("motivo") or ""
    carrera = motivo[len("carrera "):] if del_dia["origen"] == "plan" and motivo.startswith("carrera ") else None
    return {"dia": dia, "objetivo": objetivo, "vigentes": vigentes, "pct": del_dia["porcentaje"],
            "origen": origen_del_objetivo(objetivo, plan), "carrera": carrera}


def _dias_texto(dias: list[date]) -> str:
    """«el 07-12», «del 01-12 al 06-12, del 08-12 al 13-12 y el 15-12»: days in a row go together."""
    tramos: list[list[date]] = []
    for d in sorted(dias):
        if tramos and d - tramos[-1][1] == timedelta(days=1):
            tramos[-1][1] = d
        else:
            tramos.append([d, d])
    partes = [f"el {corta(a)}" if a == b else f"del {corta(a)} al {corta(b)}" for a, b in tramos]
    return partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " y " + partes[-1]


def _por_grupos(pares: list[tuple[date, str]]) -> str:
    """What each day had: «A» if all the same, else «A: del 01-12 al 02-12; B: el 03-12»."""
    grupos: dict[str, list[date]] = {}
    for d, texto in pares:
        grupos.setdefault(texto, []).append(d)
    if len(grupos) == 1:
        return next(iter(grupos))
    return "; ".join(f"{texto}: {_dias_texto(dias)}" for texto, dias in grupos.items())


def _rango(parametros: dict, valores: dict, peticion: Peticion) -> tuple[date, date | None, str | None]:
    """The first day, the last one (None: one day, as before) and why the range does not pass (R-338, S-114)."""
    desde, error = _dia_corregido(parametros, valores)
    crudo = valores.get("hasta", parametros.get("hasta"))
    if crudo is None:
        return desde, None, error
    try:
        hasta = fecha_de(crudo)
    except TarjetaMal:
        if "hasta" not in valores or parametros.get("hasta") is None:
            raise
        hasta, error = fecha_de(parametros["hasta"]), error or "el último día no es una fecha"
    if hasta == desde:
        return desde, None, error
    if desde < peticion.fecha:  # resolved with the day it was said, as one day
        return desde, hasta, f"el rango no puede empezar antes de hoy (empieza el {corta(desde)})"
    if hasta < desde:
        return desde, hasta, f"el rango acaba antes de empezar (del {corta(desde)} al {corta(hasta)})"
    n = (hasta - desde).days + 1
    if n > RANGO_MAX:
        return desde, hasta, (f"el rango pasa de {RANGO_MAX} días (del {corta(desde)} al {corta(hasta)} son {n}): "
                              f"pídelo en trozos de {RANGO_MAX} días como mucho")
    return desde, hasta, error


def _dias_del_rango(ctx: Contexto, desde: date, hasta: date) -> list[dict]:
    return [_del_dia(ctx, desde + timedelta(days=i)) for i in range((hasta - desde).days + 1)]


def _no_cambian(ya: list[date], carreras: list[tuple[date, str]]) -> list[str]:
    """G-74, S-113: the days of the range left as they are, and why («el 07-12 ya lo tiene; el 14-12 es …»)."""
    partes = []
    if ya:
        partes.append(f"{_dias_texto(ya)} ya lo {'tiene' if len(ya) == 1 else 'tienen'}")
    por_carrera: dict[str, list[date]] = {}
    for d, nombre in carreras:
        por_carrera.setdefault(nombre, []).append(d)
    for nombre, dias in por_carrera.items():
        partes.append(f"{_dias_texto(dias)} {'es' if len(dias) == 1 else 'son'} mantenimiento por la carrera {nombre}")
    return partes


def _avisos_no_cambian(partes: list[str], con_carrera: bool) -> list[str]:
    if not partes:
        return []
    solo = " (un día de carrera se cambia pidiéndolo él solo)" if con_carrera else ""
    return [f"No cambian: {'; '.join(partes)}{solo}"]


def _cuantos(desde: date, hasta: date, n: int) -> str:
    total = (hasta - desde).days + 1
    return f"del {corta(desde)} al {corta(hasta)} ({n} días)" if n == total else \
        f"del {corta(desde)} al {corta(hasta)} ({n} de {total} días)"


def _separar(infos: list[dict], ya_lo_tiene: Any) -> tuple[list[dict], list[date], list[tuple[date, str]]]:
    """The days that change, the ones that already have it and the race ones (G-74: never changed in a range)."""
    cambian, ya, carreras = [], [], []
    for info in infos:
        if info["carrera"]:
            carreras.append((info["dia"], info["carrera"]))
        elif ya_lo_tiene(info):
            ya.append(info["dia"])
        else:
            cambian.append(info)
    return cambian, ya, carreras


def _rango_mal(accion: str, parametros: dict, peticion: Peticion, desde: date, hasta: date, error: str) -> dict:
    """A range that does not pass (R-338): shown with its fields, never proposed (`proponer` turns it into a `no`)."""
    return tarjeta(accion=accion, parametros={**parametros, "dia": desde.isoformat(), "hasta": hasta.isoformat()},
                   peticion=peticion, texto=f"Voy a cambiar del {corta(desde)} al {corta(hasta)}", dia=desde,
                   campos=[campo("dia", "Desde", "fecha", desde.isoformat()),
                           campo("hasta", "Hasta", "fecha", hasta.isoformat())],
                   error=error)


def _retraso_del_rango(ctx: Contexto, infos: list[dict], porcentaje: float) -> str | None:
    """R-18 over the range: the days of delay of each day changed (the same computation as one day), added up."""
    plan: dict[date, float | None] = {}

    def del_plan(d: date) -> float | None:
        if d not in plan:
            plan[d] = ctx.ajustes.vigentes(d).objetivo_pct
        return plan[d]

    total, alguno = 0.0, False
    for info in infos:
        dia, meta = info["dia"], info["vigentes"].objetivo_peso
        if meta is None or meta.fecha < dia:
            continue
        hasta = min(meta.fecha, dia + timedelta(days=DIAS_RETRASO_MAX))
        dias = dias_de_retraso({dia + timedelta(days=i): del_plan(dia + timedelta(days=i))
                                for i in range((hasta - dia).days + 1)}, dia, porcentaje)
        if dias is not None:
            total, alguno = total + dias, True
    total = round(total, 2)
    if not alguno or total == 0:
        return None
    return texto_retraso(total).replace("al objetivo", "a tu objetivo de peso", 1)


# -- niveles_dia, objetivo_dia ------------------------------------------------------------------------------------------

def _primer_dia(cambio: Any, peticion: Peticion) -> date:
    """The day said; with `hasta`, the first of the range (`dia`, or `desde`), and without one, today (R-338)."""
    return cambio.dia or (cambio.desde if getattr(cambio, "hasta", None) else None) or peticion.fecha


def _con_hasta(parametros: dict, cambio: Any) -> dict:
    hasta = getattr(cambio, "hasta", None)
    return {**parametros, "hasta": hasta.isoformat()} if hasta else parametros


def _proponer_niveles(cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
    if not cambio.valores:
        return no("No sé qué niveles quieres para ese día")
    dia = _primer_dia(cambio, peticion)
    return _rehacer_niveles(_con_hasta({"dia": dia.isoformat(), "niveles": list(cambio.valores)}, cambio), {}, ctx,
                            peticion)


def _sufijo(limpios: list | None) -> str:
    if limpios and all(n < 0 for n in limpios):
        return " (déficit)"
    if limpios and all(n > 0 for n in limpios):
        return " (superávit)"
    return ""


def _niveles_de(info: dict) -> list:
    return sorted(info["objetivo"].get("niveles") or NIVELES_POR_DEFECTO)


def _antes_niveles(info: dict) -> str:
    """«−10 / 0 / +10 % (objetivo −15 %, de Ajustes)»: the levels of the day and where its objective comes from."""
    return f"{_niveles_texto(_niveles_de(info))} (objetivo {_pct_objetivo(info['pct'])}, {info['origen']})"


def _rehacer_niveles(parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
    dia, hasta, error = _rango(parametros, valores, peticion)
    crudos = _niveles_crudos(valores.get("niveles", parametros["niveles"]))
    limpios: list | None = None
    try:
        limpios = niveles_validos(crudos)
    except ValueError as exc:
        error = error or str(exc)
    nuevos = limpios if limpios is not None else (crudos if isinstance(crudos, list) else [])
    despues = _niveles_texto(limpios) if limpios is not None else ", ".join(str(n) for n in nuevos)
    campo_niveles = campo("niveles", "Niveles (%)", "texto", ", ".join(numero(n) if isinstance(n, (int, float))
                                                                       else str(n) for n in nuevos))
    if hasta is not None:
        return _niveles_rango(dia, hasta, error, limpios, nuevos, despues, campo_niveles, ctx, peticion)
    if dia < peticion.fecha:
        error = YA_PASO_PLAN
    info = _del_dia(ctx, dia)
    antes = _niveles_de(info)
    if error is None and limpios == antes:
        return no(f"Los niveles del {corta(dia)} ya son {_niveles_texto(antes)}")
    return tarjeta(accion="niveles_dia", parametros={"dia": dia.isoformat(), "niveles": nuevos}, peticion=peticion,
                   texto=f"Voy a cambiar los niveles del {corta(dia)}: {_niveles_texto(antes)} → {despues}"
                         f"{_sufijo(limpios)}",
                   antes=_antes_niveles(info), despues=despues, dia=dia,
                   donde="solo ese día, en sus márgenes de Hoy y Nutrición › Día",
                   campos=[campo_niveles, campo("dia", "Día", "fecha", dia.isoformat())],
                   error=error)


def _niveles_rango(desde: date, hasta: date, error: str | None, limpios: list | None, nuevos: list, despues: str,
                   campo_niveles: dict, ctx: Contexto, peticion: Peticion) -> dict:
    """R-334, R-337: ONE card for the range; the days that already have those levels and the race ones apart."""
    if error is not None and (desde < peticion.fecha or hasta < desde or (hasta - desde).days >= RANGO_MAX):
        return _rango_mal("niveles_dia", {"niveles": nuevos}, peticion, desde, hasta, error)
    cambian, ya, carreras = _separar(_dias_del_rango(ctx, desde, hasta),
                                     lambda info: limpios is not None and _niveles_de(info) == limpios)
    partes = _no_cambian(ya, carreras)
    if error is None and not cambian:
        return no(f"No cambia ningún día del {corta(desde)} al {corta(hasta)}: {'; '.join(partes)}")
    distintos = {_niveles_texto(_niveles_de(i)) for i in cambian}
    antes_corto = next(iter(distintos)) if len(distintos) == 1 else "lo de cada día"
    return tarjeta(accion="niveles_dia",
                   parametros={"dia": desde.isoformat(), "hasta": hasta.isoformat(), "niveles": nuevos,
                               "dias": [i["dia"].isoformat() for i in cambian]},
                   peticion=peticion,
                   texto=f"Voy a cambiar los niveles {_cuantos(desde, hasta, len(cambian))}: {antes_corto} → "
                         f"{despues}{_sufijo(limpios)}",
                   antes=_por_grupos([(i["dia"], _antes_niveles(i)) for i in cambian]) or None, despues=despues,
                   dia=desde, donde=f"esos {len(cambian)} días, en sus márgenes de Hoy y Nutrición › Día",
                   avisos=_avisos_no_cambian(partes, bool(carreras)),
                   campos=[campo_niveles, campo("dia", "Desde", "fecha", desde.isoformat()),
                           campo("hasta", "Hasta", "fecha", hasta.isoformat())],
                   error=error)


def _dias_a_cambiar(parametros: dict) -> list[date]:
    dias = parametros.get("dias")
    if not isinstance(dias, list) or not dias:
        raise TarjetaMal("la tarjeta no dice qué días cambian")
    return [fecha_de(d) for d in dias]


def _aplicar_niveles(parametros: dict, ctx: Contexto) -> str:
    dia = fecha_de(parametros["dia"])
    if parametros.get("hasta") is not None:  # unit 111: all the days of the range in one transaction, or none
        guardados = ctx.objetivos.cambiar_varios(_dias_a_cambiar(parametros), niveles=parametros["niveles"])
        return (f"los niveles de {len(guardados)} días del {corta(dia)} al {corta(fecha_de(parametros['hasta']))} "
                f"son {_niveles_texto(guardados[0]['niveles'])}")
    guardado = ctx.objetivos.cambiar(dia, niveles=parametros["niveles"])  # the same method as «Ajustar el día»
    return f"los niveles del {corta(dia)} son {_niveles_texto(guardado['niveles'])}"


def _pct_objetivo(n: float) -> str:
    return f"{_pct(n)} %"


def _proponer_objetivo(cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
    if cambio.valor is None:
        return no("No sé qué % quieres para ese día")
    dia = _primer_dia(cambio, peticion)
    return _rehacer_objetivo(_con_hasta({"dia": dia.isoformat(), "porcentaje": cambio.valor}, cambio), {}, ctx,
                             peticion)


def _antes_objetivo(info: dict) -> str:
    """«−20 % (de Ajustes)»: the % of the day and where it comes from (R-336)."""
    return f"{_pct_objetivo(info['pct'])} ({info['origen']})"


def _rehacer_objetivo(parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
    dia, hasta, error = _rango(parametros, valores, peticion)
    crudo = valores.get("porcentaje", parametros["porcentaje"])
    porcentaje: Any = crudo
    try:
        porcentaje = _porcentaje(crudo, "el % del objetivo del día")
        if porcentaje is None:
            porcentaje, error = crudo, error or "falta el % del objetivo del día"
    except ValueError as exc:
        error = error or str(exc)
    despues = _pct_objetivo(porcentaje) if error is None else str(porcentaje)
    if hasta is not None:
        return _objetivo_rango(dia, hasta, error, porcentaje, despues, ctx, peticion)
    if dia < peticion.fecha:
        error = YA_PASO_PLAN
    info = _del_dia(ctx, dia)
    antes = info["pct"]
    if error is None and porcentaje == antes:
        return no(f"El objetivo del {corta(dia)} ya es {_pct_objetivo(antes)}")
    avisos = []
    if error is None:
        retraso = _retraso(ctx.ajustes, dia, info["vigentes"], porcentaje)  # the same as the sheet «Cambiar %» (R-18)
        if retraso is not None and retraso["dias"] != 0:
            avisos.append(retraso["texto"].replace("al objetivo", "a tu objetivo de peso", 1))
    despues = _pct_objetivo(porcentaje) if error is None else str(porcentaje)
    return tarjeta(accion="objetivo_dia", parametros={"dia": dia.isoformat(), "porcentaje": porcentaje},
                   peticion=peticion, texto=f"Voy a cambiar el objetivo del {corta(dia)}: {_pct_objetivo(antes)} → {despues}",
                   antes=_antes_objetivo(info), despues=despues, dia=dia,
                   donde="solo ese día; el plan de Ajustes no cambia", avisos=avisos,
                   campos=[campo("porcentaje", "Objetivo (%)", "numero", porcentaje),
                           campo("dia", "Día", "fecha", dia.isoformat())],
                   error=error)


def _objetivo_rango(desde: date, hasta: date, error: str | None, porcentaje: Any, despues: str, ctx: Contexto,
                    peticion: Peticion) -> dict:
    """R-335, R-337: ONE card for the range, with the delay of the weight target over the days that change."""
    if error is not None and (desde < peticion.fecha or hasta < desde or (hasta - desde).days >= RANGO_MAX):
        return _rango_mal("objetivo_dia", {"porcentaje": porcentaje}, peticion, desde, hasta, error)
    cambian, ya, carreras = _separar(_dias_del_rango(ctx, desde, hasta),
                                     lambda info: error is None and info["pct"] == porcentaje)
    partes = _no_cambian(ya, carreras)
    if error is None and not cambian:
        return no(f"No cambia ningún día del {corta(desde)} al {corta(hasta)}: {'; '.join(partes)}")
    avisos = []
    if error is None:
        retraso = _retraso_del_rango(ctx, cambian, porcentaje)
        if retraso is not None:
            avisos.append(retraso)
    avisos += _avisos_no_cambian(partes, bool(carreras))
    distintos = {_pct_objetivo(i["pct"]) for i in cambian}
    antes_corto = next(iter(distintos)) if len(distintos) == 1 else "lo de cada día"
    return tarjeta(accion="objetivo_dia",
                   parametros={"dia": desde.isoformat(), "hasta": hasta.isoformat(), "porcentaje": porcentaje,
                               "dias": [i["dia"].isoformat() for i in cambian]},
                   peticion=peticion,
                   texto=f"Voy a cambiar el objetivo {_cuantos(desde, hasta, len(cambian))}: {antes_corto} → {despues}",
                   antes=_por_grupos([(i["dia"], _antes_objetivo(i)) for i in cambian]) or None, despues=despues,
                   dia=desde, donde=f"esos {len(cambian)} días; el plan de Ajustes no cambia", avisos=avisos,
                   campos=[campo("porcentaje", "Objetivo (%)", "numero", porcentaje),
                           campo("dia", "Desde", "fecha", desde.isoformat()),
                           campo("hasta", "Hasta", "fecha", hasta.isoformat())],
                   error=error)


def _aplicar_objetivo(parametros: dict, ctx: Contexto) -> str:
    dia = fecha_de(parametros["dia"])
    if parametros.get("hasta") is not None:  # unit 111: all the days of the range in one transaction, or none
        guardados = ctx.objetivos.cambiar_varios(_dias_a_cambiar(parametros), porcentaje=parametros["porcentaje"])
        return (f"el objetivo de {len(guardados)} días del {corta(dia)} al {corta(fecha_de(parametros['hasta']))} "
                f"es {_pct_objetivo(guardados[0]['porcentaje'])}, cambiado a mano")
    guardado = ctx.objetivos.cambiar(dia, porcentaje=parametros["porcentaje"])  # as «Cambiar %»
    return f"el objetivo del {corta(dia)} es {_pct_objetivo(guardado['porcentaje'])}"


# -- entreno_previsto -------------------------------------------------------------------------------------------------

def _actividad_corta(a: dict) -> dict:
    """The activity as the planned training keeps it (the same fields as `web/app.py` `_actividad_corta`)."""
    return {"actividad_id": a.get("activity_id"), "fecha": a.get("activity_date"),
            "nombre": a.get("name") or a.get("activity_type"), "tipo": a.get("activity_type")}


def _parecida(cambio: Any, ctx: Contexto) -> dict | None:
    """The activity of the last 14 days like the one he names (its kind and/or its day); the latest if several.
    Unit 070: `objeto` may be the id of one of them (the team sees it in its context), and then it is that one, even
    if another of the same day has the same name."""
    candidatas = list(ctx.recientes())
    por_id = next((a for a in candidatas if cambio.objeto and str(a.get("activity_id")) == cambio.objeto.strip()), None)
    if por_id is not None:
        return por_id
    if cambio.fecha is not None:
        candidatas = [a for a in candidatas if a.get("activity_date") == cambio.fecha.isoformat()]
    buscado = normalizar(cambio.objeto)
    if buscado:
        def parece(a: dict) -> bool:
            nombres = [normalizar(a.get("name")), normalizar(a.get("activity_type"))]
            return any(n and (buscado in n or n in buscado) for n in nombres)
        candidatas = [a for a in candidatas if parece(a)]
    elif cambio.fecha is None:
        return None
    return candidatas[-1] if candidatas else None


def _previsto_texto(previsto: dict | None) -> str:
    if not previsto:
        return "ninguno"
    return f"{numero(previsto['minutos'])} min de {previsto.get('nombre') or 'entreno'} ({numero(round(previsto['kcal']))} kcal)"


def _previstos_texto(previstos: list[dict]) -> str:
    return " + ".join(_previsto_texto(p) for p in previstos) if previstos else "ninguno"


def _misma_actividad(a: dict, b: dict) -> bool:
    """Unit 047: the same activity is Garmin's same `tipo` (a run and a run); without a `tipo`, the same activity.
    Unit 171: a planned training by sport (`deporte`, no activity) is the same as another of its sport."""
    from ...plan.previsto_sesion import deporte_de_previsto

    if a.get("tipo") and b.get("tipo"):
        return bool(a["tipo"] == b["tipo"])
    if not a.get("actividad_id") or not b.get("actividad_id"):
        deporte = deporte_de_previsto(a)
        return deporte is not None and deporte == deporte_de_previsto(b)
    return bool(a.get("actividad_id") == b.get("actividad_id"))


def _con_el_nuevo(previstos: list[dict], previsto: dict) -> tuple[list[dict], dict | None]:
    """The planned trainings with `previsto`: in place of the one of its same activity (returned), else added.
    Unit 171: the ones of the sessions of the plan are never replaced (they go by themselves with their session)."""
    for i, p in enumerate(previstos):
        if p.get("origen") != "plan" and _misma_actividad(p, previsto):
            return [*previstos[:i], previsto, *previstos[i + 1:]], p
    return [*previstos, previsto], None


# -- unit 171 (R-524, R-525, R-526): a planned training by sport, and the session it may bring ------------------------

_NOMBRE_DEPORTE = {"carrera": "Carrera", "bici": "Bici", "natacion": "Natación", "fuerza": "Gimnasio"}
_DE_LA_MEDIANA = {"carrera": "tus carreras", "bici": "tus bicis", "natacion": "tus nados",
                  "fuerza": "tus sesiones de fuerza"}
_OFRECE_SESION = ("fuerza", "bici")  # R-525: only gym and bike offer to create the session
CREAR_SESION = "Crear también la sesión en el plan"


def _el_dia(dia: date, hoy: date) -> str:
    """«Hoy», «Mañana» or «El 18-12», to start a sentence."""
    return "Hoy" if dia == hoy else "Mañana" if dia == hoy + timedelta(days=1) else f"El {corta(dia)}"


def _sesion_del_deporte(ctx: Contexto, dia: date, deporte: str | None) -> dict | None:
    """The session of that sport that day in the plan in course (today or after), or None (R-526)."""
    from ...plan.previsto_sesion import sesiones_del_dia
    from ...plan.estado_sesiones import deporte_de_sesion

    if deporte is None:
        return None
    return next((s for s in sesiones_del_dia(ctx.planes, dia, ctx.hoy()) if deporte_de_sesion(dict(s)) == deporte),
                None)


def _ya_tiene_sesion(ctx: Contexto, dia: date, deporte: str | None) -> dict | None:
    """R9 (R-526, C-678): the «no» when that sport already has its session that day, with what it counts; or None."""
    from ...plan.previsto_sesion import previsto_de

    sesion = _sesion_del_deporte(ctx, dia, deporte)
    if sesion is None:
        return None
    previsto = previsto_de(sesion, ctx.store, ctx.hoy()) or {"minutos": 0, "kcal": 0}
    return no(f"{_el_dia(dia, ctx.hoy())} ya tiene «{sesion['titulo']}» en el plan, que cuenta su entreno previsto "
              f"({numero(previsto['minutos'])} min, ~{numero(round(previsto['kcal']))} kcal): para cambiarlo, cambia la "
              "sesión")


def _plan_que_cubre(ctx: Contexto, dia: date) -> int | None:
    """The plan in course if one of its weeks covers `dia` (R-525), else None."""
    if ctx.planes is None:
        return None
    ident = ctx.planes.en_curso(ctx.hoy())
    plan = ctx.planes.leer(ident) if ident is not None else None
    if plan is None:
        return None
    iso = dia.isoformat()
    return int(ident) if any(s["desde"] <= iso <= s["hasta"] for s in plan["semanas"]) else None


def _si_o_no(valor: Any) -> str | None:
    texto = normalizar(valor) if isinstance(valor, str) else ""
    return "sí" if texto in ("si", "s", "vale", "yes") else "no" if texto in ("no", "n") else None


def _rehacer_por_deporte(parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
    """R7, R8, R9: the planned training of a sport (no activity of Garmin), with the offer of its session."""
    from ...plan.acciones import dia_corto
    from ...plan.previsto_sesion import kcal_por_minuto

    dia, error = _dia_corregido(parametros, valores)
    deporte = parametros["deporte"]
    if deporte not in _NOMBRE_DEPORTE:
        return no(NO_ENCUENTRO)
    ya = _ya_tiene_sesion(ctx, dia, deporte)
    if ya is not None:
        return ya
    minutos = _como_numero(valores.get("minutos", parametros["minutos"]))
    por_minuto, sin_historial = kcal_por_minuto(ctx.store, deporte, ctx.hoy())
    kcal = 0.0
    if isinstance(minutos, bool) or not isinstance(minutos, (int, float)) or not 1 <= minutos <= 600:
        error = error or "los minutos del entreno previsto tienen que estar entre 1 y 600"
    else:
        kcal = round(por_minuto * minutos, 1)
    if dia < peticion.fecha:
        error = YA_PASO_PLAN
    nombre = _NOMBRE_DEPORTE[deporte]
    previsto: dict[str, Any] = {"deporte": deporte, "nombre": nombre, "minutos": minutos, "kcal": kcal}
    if sin_historial:
        previsto["estimado"] = "sin historial"
    antes = (ctx.objetivos.del_dia(dia) or {}).get("previstos") or []
    lista, sustituido = _con_el_nuevo(antes, previsto)
    if error is None and len([p for p in lista if p.get("origen") != "plan"]) > PREVISTOS_MAX:
        return no(f"El {corta(dia)} ya tiene {PREVISTOS_MAX} entrenos previstos, que es el máximo de un día")
    nuevos = {**parametros, "dia": dia.isoformat(), "minutos": minutos, "previsto": previsto}
    campos = [campo("minutos", "Minutos", "numero", minutos), campo("dia", "Día", "fecha", dia.isoformat())]
    plan_id = _plan_que_cubre(ctx, dia) if deporte in _OFRECE_SESION else None
    crear = None
    if plan_id is not None:  # R8 (R-525): the session of that sport, with one «sí»
        crear = _si_o_no(valores.get("crear_sesion", parametros.get("crear_sesion", "sí")))
        if crear is None:
            error = error or f"«{CREAR_SESION}» es sí o no"
            crear = "sí"
        titulo = f"{nombre} {numero(minutos)}′"
        nuevos.update(crear_sesion=crear, sesion={"plan_id": plan_id, "titulo": titulo})
        campos.append(campo("crear_sesion", CREAR_SESION, "texto", crear))
    else:
        nuevos.pop("crear_sesion", None)
        nuevos.pop("sesion", None)
    como = ("estimado sin historial" if sin_historial
            else f"estimadas con la mediana de {_DE_LA_MEDIANA[deporte]}")
    verbo = "sumar al" if antes and sustituido is None else "poner de"
    texto = (f"Voy a {verbo} entreno previsto del {corta(dia)}: {numero(minutos)} min de {nombre} "
             f"({numero(round(kcal))} kcal, {como})")
    if crear == "sí":
        texto += f" y añadir en el plan: {dia_corto(dia)} · {nuevos['sesion']['titulo']}"
    if sustituido is not None:
        avisos = [f"sustituye al previsto del mismo deporte que tenías: {_previsto_texto(sustituido)}"]
    elif antes:
        avisos = [f"se suma a lo que ya tenías previsto: {_previstos_texto(antes)}"]
    else:
        avisos = []
    return tarjeta(accion="entreno_previsto", parametros=nuevos, peticion=peticion, texto=texto,
                   antes=_previstos_texto(antes), despues=_previstos_texto(lista) if error is None else None, dia=dia,
                   donde="solo ese día; suma al gasto estimado" + ("; la sesión, en Fitness › Plan" if crear == "sí"
                                                                     else ""),
                   avisos=avisos, lineas=_efecto(ctx, dia, previstos=lista, previsto=lista[0]) if error is None else [],
                   campos=campos, error=error)


def _proponer_entreno(cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
    """Unit 171 (R7, R-210): the id of an activity, or one that matches what he names, is that activity, as before;
    if none does, a word that names a sport («gimnasio», «bici»…) is a planned training of that sport."""
    from ...plan.previsto_sesion import deporte_de_texto

    if cambio.cantidad is None:
        return no("No sé cuántos minutos quieres de entreno previsto")
    dia = cambio.dia or peticion.fecha
    actividad = _parecida(cambio, ctx)
    deporte = deporte_de_texto(cambio.objeto) if actividad is None else None
    if deporte is not None:
        parametros = {"dia": dia.isoformat(), "deporte": deporte, "minutos": cambio.cantidad}
        if _si_o_no(cambio.texto) == "no":  # said from the PC: the planned training only, no session
            parametros["crear_sesion"] = "no"
        return _rehacer_por_deporte(parametros, {}, ctx, peticion)
    if actividad is None:
        return no(NO_ENCUENTRO)
    return _rehacer_entreno({"dia": dia.isoformat(), "actividad_id": actividad.get("activity_id"),
                             "minutos": cambio.cantidad}, {}, ctx, peticion)


def _rehacer_entreno(parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
    from ...plan.previsto_sesion import deporte_de_previsto

    if "deporte" in parametros and "actividad_id" not in parametros:  # unit 171: by sport
        return _rehacer_por_deporte(parametros, valores, ctx, peticion)
    dia, error = _dia_corregido(parametros, valores)
    actividad = next((a for a in ctx.recientes() if a.get("activity_id") == parametros["actividad_id"]), None)
    if actividad is None:
        return no(NO_ENCUENTRO)
    ya = _ya_tiene_sesion(ctx, dia, deporte_de_previsto({"tipo": actividad.get("activity_type")}))
    if ya is not None:  # unit 171 (R-526): that sport already counts by its session
        return ya
    minutos = _como_numero(valores.get("minutos", parametros["minutos"]))
    kcal = 0.0
    try:
        kcal = kcal_previstas(actividad, minutos)
    except ValueError as exc:
        error = error or str(exc)
    if dia < peticion.fecha:
        error = YA_PASO_PLAN
    previsto = {**_actividad_corta(actividad), "minutos": minutos, "kcal": kcal}
    antes = (ctx.objetivos.del_dia(dia) or {}).get("previstos") or []
    lista, sustituido = _con_el_nuevo(antes, previsto)
    if error is None and sustituido and sustituido.get("actividad_id") == previsto["actividad_id"] \
            and sustituido.get("minutos") == minutos and sustituido.get("kcal") == kcal:
        return no(f"El entreno previsto del {corta(dia)} ya es {_previsto_texto(sustituido)}")
    if error is None and len([p for p in lista if p.get("origen") != "plan"]) > PREVISTOS_MAX:
        return no(f"El {corta(dia)} ya tiene {PREVISTOS_MAX} entrenos previstos, que es el máximo de un día")
    de = corta(date.fromisoformat(actividad["activity_date"])) if actividad.get("activity_date") else "reciente"
    despues = _previstos_texto(lista) if error is None else f"{minutos} min de {previsto['nombre']}"
    verbo = "sumar al" if antes and sustituido is None else "poner de"
    texto = (f"Voy a {verbo} entreno previsto del {corta(dia)}: {numero(minutos) if error is None else minutos} min "
             f"de {previsto['nombre']} ({numero(round(kcal))} kcal, estimadas desde el del {de})")
    if sustituido is not None:
        avisos = [f"sustituye al previsto de la misma actividad que tenías: {_previsto_texto(sustituido)}"]
    elif antes:
        avisos = [f"se suma a lo que ya tenías previsto: {_previstos_texto(antes)}"]
    else:
        avisos = []
    return tarjeta(accion="entreno_previsto",
                   parametros={"dia": dia.isoformat(), "actividad_id": previsto["actividad_id"], "minutos": minutos,
                               "previsto": previsto},
                   peticion=peticion, texto=texto, antes=_previstos_texto(antes), despues=despues, dia=dia,
                   donde="solo ese día; suma al gasto estimado", avisos=avisos,
                   lineas=_efecto(ctx, dia, previstos=lista, previsto=lista[0]) if error is None else [],
                   campos=[campo("minutos", "Minutos", "numero", minutos), campo("dia", "Día", "fecha", dia.isoformat())],
                   error=error)


def _aplicar_entreno(parametros: dict, ctx: Contexto) -> str:
    dia = fecha_de(parametros["dia"])
    if parametros.get("crear_sesion") == "sí" and isinstance(parametros.get("sesion"), dict):
        # unit 171 (R8, R-525): only the session; its planned training comes from it (nothing in Nutrición)
        if ctx.planes is None:
            raise TarjetaMal("no hay planes")
        sesion = parametros["sesion"]
        ctx.planes.sesion_de_tarjeta(int(sesion["plan_id"]), dia.isoformat(), str(sesion["titulo"]), [],
                                     deporte=parametros["deporte"])
        return (f"el {corta(dia)} tienes en el plan «{sesion['titulo']}», y su entreno previsto "
                f"({_previsto_texto(parametros['previsto'])}) cuenta en el gasto")
    antes = (ctx.objetivos.del_dia(dia) or {}).get("previstos") or []
    lista, _ = _con_el_nuevo(antes, parametros["previsto"])  # unit 047: added, or in place of its same activity
    guardado = ctx.objetivos.cambiar(dia, previstos=lista)
    if len(guardado["previstos"]) == 1:
        return f"el entreno previsto del {corta(dia)} es {_previsto_texto(guardado['previsto'])}"
    return f"los entrenos previstos del {corta(dia)} son {_previstos_texto(guardado['previstos'])}"


_HASTA = ("hasta: el último día si habla de varios días seguidos (como mucho dos meses, desde hoy o un día que "
          "aún no ha llegado), o null; con hasta, dia es el primero (o null: hoy) y se prepara UN cambio para todos "
          "esos días; los que ya lo tienen y los de mantenimiento por una carrera no cambian (esos se piden de uno en "
          "uno).")

ACCIONES = [
    Accion("pasos_dia", "cambiar los pasos previstos de hoy o de un día que aún no ha llegado. valor: los pasos "
           "nuevos, como número entero; dia: el día del que habla, o null; antes_dicho: los de antes, solo si los dice.",
           _proponer_pasos, _rehacer_pasos, _aplicar_pasos),
    Accion("quitar_alimento", "quitar un alimento apuntado. objeto: su nombre, como lo dice o como está en lo "
           "apuntado; dia: el día en que está apuntado si lo dice, o null.",
           _proponer_quitar, _rehacer_quitar, _aplicar_quitar),
    Accion("cambiar_alimento", "sustituir un alimento apuntado por otro («quita el yogur, al final fue una manzana») "
           "o corregir su cantidad («la pasta eran tantos gramos»), en un solo cambio. objeto: el apuntado, como lo "
           "dice; texto: lo que entra en su lugar si lo sustituye, o null si solo cambia la cantidad; cantidad y "
           "unidad: la cantidad nueva si la dice; kcal_estimadas: solo si lo que entra es nuevo; dia: el día en que "
           "está apuntado si lo dice, o null; antes_dicho: la cantidad de antes, solo si la dice.",
           _proponer_cambiar, _rehacer_cambiar, _aplicar_cambiar),
    Accion("mover_alimento", "pasar un alimento apuntado a otro día («el plátano pásalo a mañana»). objeto: su "
           "nombre; dia: el día en que está apuntado si lo dice, o null; fecha: el día al que lo pasa.",
           _proponer_mover, _rehacer_mover, _aplicar_mover),
    Accion("seccion_alimento", "pasar un alimento ya apuntado a otra sección de Nutrición › día, en su misma fila "
           "(«los geles del domingo ponlos en nutrición en carrera»); no borra ni vuelve a apuntar. Las secciones son "
           "las de Nutrición › día, no la estrategia de nutrición del plan: desayuno, media_manana (media mañana), "
           "comida, merienda, cena, carrera («Nutrición en carrera») o «sin sección». objeto: su nombre; dia: el día "
           "en que está apuntado si lo dice, o null; texto: la sección, como la dice.",
           _proponer_seccion, _rehacer_seccion, _aplicar_seccion),
    Accion("hora_seccion", "cambiar la hora de una sección de Nutrición › día que ya tiene comida («la merienda "
           "fue a las cuatro, la cena a las siete y media»); no toca alimentos ni kcal. Una sección por cambio. "
           "texto: la sección (desayuno, media_manana, comida, merienda, cena o carrera); hora: la hora como HH:MM; "
           "dia: el día si lo dice, o null.",
           _proponer_hora_seccion, _rehacer_hora_seccion, _aplicar_hora_seccion),
    Accion("niveles_dia", "cambiar los niveles del margen de hoy o de un día que aún no ha llegado (como mucho "
           "cinco). valores: los % de cada nivel con su signo, negativo si es déficit y positivo si es superávit; "
           "dia: el día del que habla, o null; " + _HASTA,
           _proponer_niveles, _rehacer_niveles, _aplicar_niveles),
    Accion("objetivo_dia", "cambiar el % del objetivo de hoy o de un día que aún no ha llegado («hoy "
           "mantenimiento»). valor: el % con su signo, negativo si es déficit, cero si es mantenimiento; dia: el día "
           "del que habla, o null; " + _HASTA,
           _proponer_objetivo, _rehacer_objetivo, _aplicar_objetivo),
    Accion("entreno_previsto", "poner un entreno previsto de hoy o de un día que aún no ha llegado (se suma a los que "
           "ya haya; solo sustituye al de la misma actividad) como uno de los últimos días («hoy además tantos minutos de bici como el del domingo»). objeto: qué entreno es, como lo "
           "dice, o el id de la actividad si hay dos que se llaman igual, o el tipo de deporte (gimnasio, bici, natación "
           "o carrera) aunque ninguna actividad reciente se llame así; cantidad: los minutos; fecha: el día del entreno "
           "parecido si lo dice; dia: el día del que habla, o null. Si ese día ya tiene una sesión de ese deporte en el "
           "plan, su entreno previsto ya cuenta: se cambia cambiando la sesión (plan_cambiar_sesion). Con gimnasio o "
           "bici y un plan que cubre ese día, lo que se prepara ofrece también crear la sesión («Crear también la sesión en el "
           "plan: sí»); texto: «no» si solo quiere el entreno previsto, sin la sesión.",
           _proponer_entreno, _rehacer_entreno, _aplicar_entreno),
]
