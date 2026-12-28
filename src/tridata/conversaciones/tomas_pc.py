"""Unit 196 (REC-98 of `apuntar-comida`: R-590..R-593, and R-598): a dose already logged, corrected or removed by the
team of the PC.

`preparar_toma_desde_pc` finds the dose of a day (by its hour, its minute of the race, its name, or its number) and
says, writing NOTHING, how it is and how it would be, or that it would be removed, with its fingerprint;
`corregir_toma_desde_pc` does it only with that fingerprint (the athlete's «sí») over that same dose, never another
one, and leaves the message of the `papel` in «Desde el PC». None like it, or more than one: nothing, and the doses of
that day with their number. Another coffee (form, grams, part, spoons) without its new mg: nothing (R-593). The milk
said only for a coffee goes with it, and is shown before (R-598). It lives apart from `desde_pc.py`, as `fuerza_pc.py`.
"""
from __future__ import annotations

import logging
import re
import sqlite3
from collections.abc import Callable
from datetime import date
from typing import Any

from ..fuerza import fecha_con_dia
from ..nutricion.asistente import numero as n_
from ..nutricion.recetas import normalizar
from ..nutricion.suplementacion import Suplementacion, describir, solo_suyas, validar_hora
from .desde_pc import CAMBIO_VISTO, NADA, PAPELES_PC, Equipo, _apuntar, _huella_de, _toma_dicha, papel_no_valido

log = logging.getLogger(__name__)

PREGUNTA_TOMA = ("Enséñaselo a Andrés tal cual y pregúntale; solo con su «sí», llama a corregir_toma con lo mismo que "
                 "diste a preparar_toma (dia, cual o numero, y cambios o quitar) y esta huella.")
# what can be changed of each kind of dose (R-590)
DEL_CAFE = ("forma", "gramos", "fraccion", "cucharadas")  # they change its caffeine: they need its new mg (R-593)
CAMPOS = {"cafe": ("hora", *DEL_CAFE, "mg", "solo"), "b12": ("hora", "dosis"),
          "gel": ("hora", "minuto", "producto", "cantidad", "mg", "sodio_mg"),
          "sal": ("hora", "minuto", "producto", "cantidad", "sodio_mg")}
_HORA = re.compile(r"\b\d{1,2}:\d{2}\b")
_MINUTO = re.compile(r"\bmin(?:uto)?\.?\s*(\d+)\b")
_DE_RELLENO = frozenset("a al con de del el en la las lo los un una y".split())
_CLASE = {"cafe": "cafe", "b12": "b12", "gel": "gel", "sal": "pastilla sal"}


class _NoSePuede(Exception):
    """Why nothing is prepared, in words for the team."""


def _dicha(t: dict) -> str:
    return _toma_dicha(t) + (", solo (sin leche)" if t["que"] == "cafe" and t.get("solo") else "")


def _lista(tomas: list[dict], dia: date) -> str:
    if not tomas:
        return f"El {fecha_con_dia(dia)} no hay ninguna toma apuntada."
    return (f"Las tomas del {fecha_con_dia(dia)}:\n" + "\n".join(f"- número {t['id']}: {_dicha(t)}" for t in tomas)
            + "\nPregunta a Andrés cuál es y prepárala otra vez con su numero.")


def _palabras(texto: str) -> set[str]:
    return set(re.findall(r"\w+", normalizar(texto)))


def _es_la_dicha(t: dict, cual: str) -> bool:
    """Whether everything said in `cual` (hours, minute of the race, words of its name) is of that dose."""
    resto = normalizar(cual)
    horas = _HORA.findall(resto)
    minutos = _MINUTO.findall(resto)
    for hora in horas:
        try:
            if t.get("hora") != validar_hora(hora):
                return False
        except ValueError:
            return False
    if any(t.get("minuto") != int(m) for m in minutos):
        return False
    palabras = _palabras(_MINUTO.sub(" ", _HORA.sub(" ", resto))) - _DE_RELLENO
    if not (horas or minutos or palabras):
        return False
    return palabras <= _palabras(f"{describir(t)} {_CLASE[t['que']]}")


def _elegida(tomas: list[dict], dia: date, cual: Any, numero: Any) -> dict:
    """R-592: the ONE dose he says; otherwise the doses of that day, with their number."""
    if numero is not None:
        halladas = [t for t in tomas if t["id"] == numero]
        que = f"con el número {numero}"
    elif isinstance(cual, str) and cual.strip():
        halladas = [t for t in tomas if _es_la_dicha(t, cual)]
        que = f"como «{cual.strip()}»"
    else:
        raise _NoSePuede(f"Falta cuál es (cual: su hora, su minuto de carrera o su nombre). {_lista(tomas, dia)}")
    if len(halladas) != 1:
        cuantas = "No hay ninguna toma" if not halladas else f"Hay {len(halladas)} tomas"
        raise _NoSePuede(f"{cuantas} {que} ese día. {_lista(tomas, dia)}")
    return halladas[0]


def _cambios_validos(sup: Suplementacion, toma: dict, cambios: Any) -> dict[str, Any]:
    """The changes as `Suplementacion.cambiar` takes them: only what that kind of dose has."""
    if not isinstance(cambios, dict) or not cambios:
        raise _NoSePuede("No dices qué cambia (cambios) ni que se quite (quitar).")
    campos = CAMPOS[toma["que"]]
    sobran = [k for k in cambios if k not in (*campos, "mg_estimado")]
    if sobran:
        raise _NoSePuede(f"De {describir(toma)} no se puede cambiar {', '.join(sobran)}: solo {', '.join(campos)}.")
    datos = dict(cambios)
    if "solo" in datos and not isinstance(datos["solo"], bool):
        raise _NoSePuede("solo tiene que ser true o false.")
    if toma["que"] == "cafe" and datos.get("mg") not in (None, ""):
        datos["mg_estimado"] = datos.get("mg_estimado") is not False  # S-81: the team's are estimated unless it says no
    else:
        datos.pop("mg_estimado", None)
    if isinstance(datos.get("producto"), str):  # a saved product brings its values, as when it is logged (109)
        guardado = sup.buscar_producto(datos["producto"])
        if guardado is not None:
            datos["producto_id"] = guardado["id"]
    return datos


def _prevista(sup: Suplementacion, toma: dict, cambios: Any) -> tuple[dict[str, Any], dict]:
    """(the changes checked, the dose as it would be). R-593: another coffee needs its new mg."""
    datos = _cambios_validos(sup, toma, cambios)
    try:
        despues = sup.prevista(toma["id"], datos)
    except ValueError as exc:
        raise _NoSePuede(f"No se puede: {exc}.") from None
    if toma["que"] == "cafe":
        otro = any(despues[k] != toma[k] for k in DEL_CAFE)
        if datos.get("mg") in (None, "") and (otro or "mg" in datos):
            raise _NoSePuede("No se puede: faltan los mg de cafeína nuevos de ese café: estímalos, ponlos en cambios "
                             "(mg) y enséñaselos a Andrés.")
    if despues == toma:
        raise _NoSePuede(f"Esa toma ya está así: {_dicha(toma)}.")
    return datos, despues


def _propuesta(equipo: Equipo, dia: Any, cual: Any, numero: Any, cambios: Any,
               quitar: Any) -> tuple[str, str, Callable[[], str]] | str:
    """(what would be done in words, its fingerprint, what does it), or why not. Reads only."""
    try:
        el_dia = date.fromisoformat(str(dia))
    except ValueError:
        return f"El día tiene que ser una fecha AAAA-MM-DD. {NADA}"
    if quitar and cambios:
        return f"O se cambia o se quita: di solo una de las dos (cambios o quitar). {NADA}"
    sup = Suplementacion(equipo.asistente.registro.db_path)
    despues: dict | None = None
    datos: dict[str, Any] = {}
    try:
        toma = _elegida(sup.tomas_del_dia(el_dia), el_dia, cual, numero)
        if not quitar:
            datos, despues = _prevista(sup, toma, cambios)
    except _NoSePuede as exc:
        return f"{exc} {NADA}"
    suyas = []
    if toma["que"] == "cafe" and (despues is None or (despues["solo"] and not toma["solo"])):
        suyas = solo_suyas(sup.leches_del_dia(el_dia), toma["id"])
    leche = "".join(f"\nSe quita también su leche: «{x['nombre']}», {n_(x['ml'])} ml, {n_(x['kcal'])} kcal, que dejan "
                    "de contar ese día." for x in suyas)
    de_que = f"Toma del {fecha_con_dia(el_dia)}"
    if despues is None:
        vista = f"{de_que}. Se quitaría: {_dicha(toma)}.{leche}"
    else:
        vista = f"{de_que}.\nEstá así: {_dicha(toma)}.\nQuedaría así: {_dicha(despues)}.{leche}"
    huella = _huella_de(accion="toma", antes=toma, despues=despues,
                        leches=[[x["alimento_id"], x["nombre"], x["ml"], x["kcal"]] for x in suyas])

    def hacer() -> str:
        if despues is None:
            sup.borrar(toma["id"])
            return f"Hecho: quitada la toma del {fecha_con_dia(el_dia)}: {_dicha(toma)}.{leche}"
        queda = sup.cambiar(toma["id"], datos, hoy=equipo.asistente.hoy())
        return (f"Hecho: corregida la toma del {fecha_con_dia(el_dia)}: estaba {_dicha(toma)} y queda {_dicha(queda)}."
                f"{leche}")

    return vista, huella, hacer


def preparar_toma_desde_pc(equipo: Equipo, dia: Any, cual: Any = None, numero: Any = None, cambios: Any = None,
                           quitar: Any = False) -> str:
    """R-590, R-591 (C-768, C-769): what `corregir_toma_desde_pc` would do and its fingerprint. Writes nothing."""
    propuesta = _propuesta(equipo, dia, cual, numero, cambios, quitar)
    if isinstance(propuesta, str):
        return propuesta
    vista, huella, _ = propuesta
    return f"Esto es lo que se haría (aún no se ha hecho nada):\n{vista}\n{PREGUNTA_TOMA}\nHuella: {huella}"


def corregir_toma_desde_pc(equipo: Equipo, papel: str, dia: Any, huella: Any, cual: Any = None, numero: Any = None,
                           cambios: Any = None, quitar: Any = False, texto: str = "") -> str:
    """R-590, R-591: what was shown, only if it is still that (`huella`, R-592); then the message of R-196."""
    if papel not in PAPELES_PC:
        return papel_no_valido(papel)
    propuesta = _propuesta(equipo, dia, cual, numero, cambios, quitar)
    if isinstance(propuesta, str):
        return propuesta
    vista, la_huella, hacer = propuesta
    if la_huella != str(huella or "").strip():
        return f"{CAMBIO_VISTO} {NADA} Lo que se haría ahora:\n{vista}\n{PREGUNTA_TOMA}\nHuella: {la_huella}"
    try:
        hecho = hacer()
    except (KeyError, ValueError, sqlite3.Error) as exc:
        log.warning("dose from the PC not corrected (%s)", type(exc).__name__)
        return f"No se ha podido corregir. {NADA}"
    log.info("dose corrected from the PC")
    _apuntar(equipo, papel, texto, hecho)
    return hecho


__all__ = ["corregir_toma_desde_pc", "preparar_toma_desde_pc"]
