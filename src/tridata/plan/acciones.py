"""The cards that change the training plan (unit 041, R5 · R-140, C-182, G-55): a family of the catalogue of the 021
(`nutricion.asistente.catalogo`), proposed by any role of the team with `proponer_cambio`.

`plan_cambiar_sesion`, `plan_anadir_sesion` and `plan_quitar_sesion` (a planned session of one day, with its blocks),
`plan_objetivo_carrera` (the target of a race of the plan) and `plan_nota` (a note of the plan), always on the plan of
the current objective (`Planes.en_curso`). A card says «Voy a cambiar en el plan: mié 28/10 · Series 3×1000» with the
before and the after; nothing is written until the athlete confirms it. Confirming redoes it with what is in the plan NOW:
if the session was changed by hand in between, the card is redone and nothing is applied (G-41).

The blocks travel flat in `texto` (bug 036): «título | bloque | bloque…». A day that is over is not changed (it is
history: what was done comes from Garmin; since unit 159 it can only be removed or marked «no hecha»). Nothing here logs a text of the plan.

Unit 042 (REC-26, R-157..R-161): `mandar_a_garmin`, «Voy a mandar a tu Garmin: Series 4×12' (mié 28/10)» with its
blocks as the watch will follow them (`plan.reloj.lineas`, with the margin of pace) and its day, from a conversation
or from the session in Fitness › Plan (`tarjeta_garmin`). Proposing never talks to Garmin (G-55); confirming uploads
it and schedules it on its day, replacing the one sent before (R-160), and the plan marks it «en tu Garmin». If
Garmin fails, nothing is marked and the card says so and where to download the file (R-159).

Unit 044 (REC-24, R-145..R-148, R-150): the incidents. `abrir_incidencia` «Voy a abrir una incidencia: tobillo
derecho, lateral, desde el 24/9» (zone, side, since when, what happened), `anadir_visita` «Voy a añadir a la
incidencia: visita al fisio del 30/9 · alta para correr», `cerrar_incidencia` with its lesson and `nota_del_dia` «Voy
a apuntar en lo hecho del mié 21/10: …». The visit and the closing go to an OPEN incident (of any plan): named by its
zone, or the only one open. Confirming redoes it (G-41): an incident already open with that name, a visit added or an
incident closed in between, a note added that day, and the card is redone.

Unit 048: a session to change or remove goes by its id (`Planes.sesiones_reloj`, the same as «Mandar a mi Garmin»),
paired with the session of `leer` by its position, never by its title: two sessions with the same title the same day
are two. `objeto` can name it by its id («#12» or «12»), which the context of the team gives. Confirming a card whose
session is gone says so and touches no other one; one whose id now has another day or title (since unit 138 a deleted
id is never given again, but the check stays) is redone with what is there now and nothing is applied. A card from before (by title) is
still confirmed if its title is unique that day.

Unit 114 (R-206, R-157..R-161): removing a session from the coach removes from Garmin what was sent of it
(`reloj.quitar`, as Fitness › Plan does); if Garmin fails, it is removed from the plan anyway and the «Hecho» says it
is still in the watch. Adding a session the watch can follow (`a_garmin` translates it) ends its «Hecho» with
`OFRECER_RELOJ`, so the coach offers `mandar_a_garmin`.

Unit 076 (R-217, C-267): `plan_anadir_sesion` and `plan_cambiar_sesion` take the hour the athlete says in `hora` («HH:MM»):
the card shows it («Voy a añadir en el plan: vie 30/10 · 20:00 · Rodaje») and confirming saves it in the session.
Changing a session without saying an hour keeps the one it had; an hour that is not «HH:MM» (00:00 to 23:59) is a
«no» that says how it goes. Removing the hour is only by hand, in Fitness › Plan.

Unit 045 (REC-25, R-155, R-156): `guardar_estrategia`, «Voy a guardar en el plan: estrategia de Behobia (6 tramos, 2
geles)», the strategy by stretches the coach answered with a route attached, one line per stretch (its km, terrain,
pace or effort and time of passage) and one per gel, in that race of the plan in course; it replaces the one it had
(the card says it). Confirming redoes it (G-41): another strategy saved in between, and the card is redone.

Unit 115 (REC-56, REC-57; R-348, R-349, R-353..R-357): every action of the plan takes the plan it speaks of (`plan`:
its name or its id, `plan_dicho`); not said, the one in course, as before. `plan_anadir_semana`,
`plan_cambiar_semana` and `plan_quitar_semana` (dates, planned time and km, key sessions; checked as Fitness › Plan
checks them, `Planes.semana_propuesta`; removing one says how many sessions go with it and removes from Garmin the ones
sent, as the web does), `plan_anadir_fase`, `plan_cambiar_fase` and `plan_quitar_fase` (a name over weeks).
`estrategia_al_reloj` turns the strategy saved in a race into a session of the plan on the day of the race,
«‹carrera› · estrategia», a step per stretch, every x km or every x minutes (`plan.estrategia_reloj`), shown whole on
its card; confirming sends it to the watch first (`reloj.mandar`, the one sent before replaced) and only then saves it
in the plan (the one of before, replaced in its row): if Garmin fails, nothing is saved.

Unit 159 (REC-82, R-481, R-207 v67, C-604, C-605): `plan_quitar_sesion` also takes a session of a day that is over
(confirming it lowers the planned time of its week by what it lasted, `Planes.quitar_sesion_pasada`, and the «Hecho»
says so), and `plan_no_hecha` marks one «no hecha» with its note, «Voy a marcar como no hecha: lun 24/11 · Rodaje ·
resfriado» (only a day that is over). Changing or adding a session on a day that is over is still `YA_PASO`.

Unit 166 (R-494, R-490, C-620): `plan_nombre_corto`, the short name a session of the plan shows in the week of Hoy,
«Voy a cambiar el nombre corto en Hoy: sáb 20/12 · Social run» with before the one Hoy shows now
(`plan.nombre_corto.nombre_en_hoy`, the same count) and after the new one, or «el de la app (Easy Run)» with `texto`
null (removing it). Any day of the plan, also one that is over: it does not change the training. Cleaned to one space
between words, at most 20 characters; the same as Hoy shows, or removing one that is not set, is a «no». Confirming
writes only that column of its row (`Planes.poner_nombre_corto`, only if it is still that session with the same name
set: G-41); title, blocks, the watch and Google Calendar do not change.

Unit 132 (REC-69, R-409, C-517): `evento_anadir`, `evento_cambiar` and `evento_quitar`, the athlete's own events of a
day (`plan.eventos`: the trip to a race), «Voy a añadir un evento: vie 30/10 · 15:45–16:55 · Vuelo» with its note and
race; the start in `hora`, the end in `campo` (both «HH:MM»; neither, all day), «título | nota | carrera» in `texto`
(the race, one of the plan said or the one in course). Changing one says only what changes (the rest stays) and
`fecha` moves it to another day; the event is named in `objeto` by its id («#3») or its title, `dia` narrowing it.
Confirming redoes the card with the event as it is NOW (G-41): changed in between, nothing is applied. Google Calendar
gets it in the pass that follows the «Hecho» (`desde_pc._calendario`).

Unit 171 (R-523, C-673, C-674): the cards `plan_anadir_sesion` and `plan_cambiar_sesion` of today or a day to come say
in their warnings the planned training the session puts («Entreno previsto: natación 45 min, ~405 kcal», changing «bici
60 → 90 min, ~480 → ~720 kcal») and its effect on the expenditure; a rest day says none. Applying writes only the
session: its planned training is read from it (`plan.previsto_sesion`).

Unit 188 (REC-96, R-580, R-581, R-584): `plan_anadir_sesion` and `plan_cambiar_sesion` take a `descripcion` (several
lines: who organises, the booking…) and a `lugar` (one line), optional. The card shows them («· Descripción: … · Lugar:
…», before → after when changing) and they are in its parameters, so in its fingerprint. Changing without saying them
keeps the ones it had; said empty («»), they are removed; a `plan_cambiar_sesion` with only them (no `texto`) changes
only that: title, blocks and hour stay. They do not go to the watch, so changing them never offers it.

Unit 194: every action is one class here, with its `id`, its `linea` (what it is and which fields it takes, for the
coach) and its three steps together: `proponer` (what was said -> the card), `rehacer` (the card with what is there
NOW) and `aplicar` (writes it, and says what was done). To add one: write its class, from `_Accion` or from the mother
of its family (`_Sesion`, `_Semana`, `_Fase`, `_Evento`: what its verbs share), and put it in `REGISTRO`, at the end of
the file, in the place it has in the list the coach reads. `ACCIONES`, what the catalogue takes, comes from there.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from typing import Any

from ..nutricion.asistente import Accion, Contexto, NoValida, Peticion, TarjetaMal, campo, fecha_de, no, tarjeta
from ..nutricion.recetas import normalizar
from . import (
    ABIERTA, CONSERVA, NO_HECHA_SOLO_PASADO, con_hora, descripcion_de, eventos, hora_de, lugar_de, orden_nuevo_de_sesion,
    texto_sesion, titulo_incidencia,
)
from .estrategia_reloj import COMO, EstrategiaMal, pasos
from .reloj import (
    PISCINA_M, GarminNoLlega, NoTraducible, a_garmin, deporte, lineas, mandar, quitar, sin_fichero, zonas_bici,
)

SIN_PLAN = "No tienes ningún plan de entrenamiento: impórtalo en Fitness › Plan"
YA_PASO = "Ese día ya pasó: lo hecho lo trae Garmin"
NO_ESTA = "Esa sesión ya no está en el plan"
OFRECER_RELOJ = "¿Te la mando al reloj?"  # unit 114 (R2): the end of the «Hecho» of a session the watch can follow
_DIAS = ("lun", "mar", "mié", "jue", "vie", "sáb", "dom")
SEPARADOR = "|"


def dia_corto(dia: date) -> str:
    """«mié 28/10», as the cards of the plan say the day."""
    return f"{_DIAS[dia.weekday()]} {dia.day}/{dia.month}"


def plan_dicho(planes: Any, dicho: Any) -> int | str:
    """Unit 115 (R-349): the id of the plan named by its name (whole, or a piece of it, without capitals or accents)
    or by its id («#3», «3»); else what to say, with the plans there are."""
    lista = planes.lista()
    nombres = ", ".join(f"«{p['nombre']}» (id {p['id']})" for p in lista) or "ninguno"
    texto = " ".join(str(dicho).split())
    buscado = normalizar(texto)
    iguales = [p for p in lista if normalizar(p["nombre"]) == buscado]
    if not iguales:
        ident = _id_de(texto)
        iguales = [p for p in lista if ident is not None and p["id"] == ident]
    if not iguales:
        iguales = [p for p in lista if buscado and buscado in normalizar(p["nombre"])]
    if len(iguales) == 1:
        return int(iguales[0]["id"])
    if not iguales:
        return f"No hay ningún plan «{texto}»: tus planes son {nombres}"
    return f"Hay varios planes que se llaman así ({', '.join(p['nombre'] for p in iguales)}): dime cuál por su id"


def _plan(ctx: Contexto, peticion: Peticion, cambio: Any = None) -> dict | str:
    """The plan a change speaks of: the one it names (`plan`, unit 115, R-349), else the one in course, as before; or
    why there is none."""
    if ctx.planes is None:
        return SIN_PLAN
    dicho = getattr(cambio, "plan", None)
    if isinstance(dicho, str) and dicho.strip():
        ident: int | str | None = plan_dicho(ctx.planes, dicho)
        if isinstance(ident, str):
            return ident
    else:
        ident = ctx.planes.en_curso(peticion.fecha)
    plan = ctx.planes.leer(ident) if ident is not None else None
    return plan if plan is not None else SIN_PLAN


def _partes(texto: Any) -> tuple[str, list[str]] | None:
    """«Series 3×1000 | 20' a 5:30 | 3×1000 a 4:05» -> (title, blocks); None without a title."""
    if not isinstance(texto, str):
        return None
    trozos = [" ".join(t.split()) for t in texto.split(SEPARADOR)]
    titulo, bloques = trozos[0], [t for t in trozos[1:] if t]
    return (titulo, bloques) if titulo else None


_sesion_texto = texto_sesion


_ID = re.compile(r"^#?\s*(\d+)$")


def _id_de(objeto: Any) -> int | None:
    """«#12» or «12» -> 12; anything else, None."""
    if isinstance(objeto, int) and not isinstance(objeto, bool):
        return objeto
    encontrado = _ID.match(objeto.strip()) if isinstance(objeto, str) else None
    return int(encontrado.group(1)) if encontrado else None


def _con_ids(ctx: Contexto, plan: dict) -> list[tuple[dict, int]]:
    """Each session of `leer` with its id: `sesiones_reloj` gives them in the same order (paired by position)."""
    reloj = ctx.planes.sesiones_reloj(plan["id"]) if ctx.planes is not None else []
    return [(s, int(r["id"])) for s, r in zip(plan["sesiones"], reloj, strict=False)
            if (s["fecha"], s["titulo"]) == (r["fecha"], r["titulo"])]


def _la_sesion(cambio: Any, ctx: Contexto, plan: dict, dia: date) -> tuple[dict, int] | str:
    """The one session of that day (named by its id, or by its title if there are several) and its id, or why not."""
    del_dia = [(s, i) for s, i in _con_ids(ctx, plan) if s["fecha"] == dia.isoformat()]
    ident = _id_de(cambio.objeto)
    if ident is not None:
        elegida = [(s, i) for s, i in del_dia if i == ident]
        return elegida[0] if elegida else f"El {dia_corto(dia)} no hay ninguna sesión #{ident} en tu plan"
    buscado = normalizar(cambio.objeto) if isinstance(cambio.objeto, str) else ""
    sesiones = [(s, i) for s, i in del_dia if buscado and buscado in normalizar(s["titulo"])] or del_dia
    if not sesiones:
        return f"El {dia_corto(dia)} no hay ninguna sesión en tu plan"
    if len(sesiones) > 1:
        cuales = ", ".join(f"#{i} {s['titulo']}" for s, i in sesiones)
        return (f"El {dia_corto(dia)} hay {len(sesiones)} sesiones en tu plan: dime cuál por su nombre o su id "
                f"({cuales})")
    return sesiones[0]


# -- what every action has (unit 194) --------------------------------------------------------------------------------

class _Accion:
    """One action of the catalogue: its `id`, its line for Claude and its three steps."""

    id: str
    linea: str  # what it is and which fields of `CambioInterpretado` it uses; never a figure (G-38)

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        """The card of what was said, or a `no` with why there is none. Writes nothing."""
        raise NotImplementedError

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        """The card of those parameters with what is there NOW (G-41), or a `no`. Writes nothing."""
        raise NotImplementedError

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        """Writes it; what was done, for «Hecho: …»."""
        raise NotImplementedError

    @staticmethod
    def _leer(parametros: dict, ctx: Contexto) -> dict | None:
        """The plan of the card as it is now; None if it is gone or there are no plans."""
        return ctx.planes.leer(parametros["plan_id"]) if ctx.planes is not None else None

    @staticmethod
    def _planes(ctx: Contexto) -> Any:
        """The plans, to write in them."""
        if ctx.planes is None:
            raise TarjetaMal("no hay planes")
        return ctx.planes


def _en_fitness(plan: dict) -> str:
    return f"en tu plan {plan['nombre']}, en Fitness › Plan"


# no figure in a line for Claude (G-38): the example goes in words
# bug 055: the blocks as the watch reads them (`plan.reloj`), told in words because the list carries no figure (G-38)
_SESION = ("texto: «título | bloque | bloque…», cada bloque como lo lee su reloj: su tiempo en minutos con apóstrofo "
           "o su distancia, «a» y su ritmo en minutos y segundos por kilómetro separados por dos puntos (un rango, "
           "con guion), o su esfuerzo, y en las series su recuperación entre paréntesis con «rec»; el ritmo va "
           "siempre dentro de su bloque, nunca en valor")

# unit 048: two sessions the same day can have the same title, so the one meant goes by its id
# unit 076: the hour the athlete says, in words (G-38)
_HORA = ("hora: la hora de empezar solo si el atleta la dice, en HH:MM de veinticuatro horas (las ocho de la tarde son "
         "las veinte, dos puntos, cero cero); si no la dice, null, y al cambiar una sesión se queda la que tenía")

# unit 188 (R-580, R-581): the description and the place of a session, in words (G-38)
_DESCRIPCION_LUGAR = ("descripcion: un resumen corto y fácil de leer para el atleta de lo que cuenta de la sesión que "
                      "no es el título (quién la organiza, dónde se queda, la reserva…), en pocas líneas, sin pulsaciones "
                      "ni otros datos de salud; lugar: dónde se sale, en una línea; los dos solo si los "
                      "dice, si no null")
_DESCRIPCION_LUGAR_CAMBIAR = (f"{_DESCRIPCION_LUGAR}, y se quedan los que tenía; vacío para quitarlos; para cambiar "
                              "solo la descripción o el lugar, texto null y el título y los bloques siguen igual")

_OBJETO = ("objeto: si ese día hay varias sesiones, su id tal como viene en esa sesión de \"plan\" (con # delante) o "
           "su título; si solo hay una, null")

# unit 115 (R-349): every action of the plan takes the plan it speaks of; not said, the one in course
_PLAN = ("plan: el plan del que habla si no es el que está en curso, por su nombre o su id de get_plan; si no lo dice, "
         "null y es el plan en curso")
# unit 115 (R-348): the fields of a week, in words (G-38)
_SEMANA = ("valor: el número de la semana en el plan; desde y hasta: su primer y su último día; campo: su tiempo "
           "previsto en horas y minutos separados por dos puntos; cantidad: sus km previstos; texto: sus sesiones "
           "clave en pocas palabras")

# unit 132 (R-409): the own events, in words (G-38)
_EVENTO = ("hora: su hora de inicio y campo: su hora de fin, las dos en HH:MM de veinticuatro horas, solo si las dice "
           "(sin ninguna, es de todo el día); texto: «título | nota | carrera», la nota y la carrera de su plan a la "
           "que va solo si las dice (si no, vacías)")


# -- plan_cambiar_sesion, plan_anadir_sesion, plan_quitar_sesion ------------------------------------------------

def _con_extras(texto: str, descripcion: str | None, lugar: str | None) -> str:
    """Unit 188: a session as the card says it, with its description (its lines joined by « / ») and its place."""
    if descripcion:
        texto += " · Descripción: " + " / ".join(descripcion.split("\n"))
    if lugar:
        texto += f" · Lugar: {lugar}"
    return texto


def _sesion_de(parametros: dict, ctx: Contexto) -> dict | str:
    """The session the card speaks of, as it is NOW: by its id (unit 048) or, a card from before, by its title if it
    is the only one with it that day; else why not. Its day and title are the ones it has now (R9: if they are not
    the ones the card showed, the redone card shows them and nothing is applied)."""
    if "sesion" in parametros:
        sesion = ctx.planes.sesion(int(parametros["sesion"]))
        if sesion is None or sesion["plan_id"] != parametros["plan_id"]:
            return NO_ESTA
        return sesion
    iguales = [s for s in ctx.planes.sesiones_reloj(parametros["plan_id"])
               if s["fecha"] == parametros["fecha"] and s["titulo"] == parametros["titulo"]]
    if not iguales:
        return NO_ESTA
    if len(iguales) > 1:
        return f"Hay {len(iguales)} sesiones «{parametros['titulo']}» ese día: pídemelo otra vez y dime cuál"
    return ctx.planes.sesion(int(iguales[0]["id"])) or NO_ESTA


_DEPORTE_EN_TEXTO = {"carrera": "carrera", "bici": "bici", "natacion": "natación", "fuerza": "gimnasio"}


def _previsto_de_la_tarjeta(ctx: Contexto, parametros: dict, sesion: dict | None, titulo: str, bloques: list[str],
                            dia: date) -> list[str]:
    """Unit 171 (R6, R-523, C-673, C-674): the planned training the session puts (changing: before → after) and its
    effect on the expenditure. Nothing for a rest day; the session of a day that is over has no card here."""
    from ..nutricion.asistente.dia import _efecto
    from .previsto_sesion import deporte_de_previsto, previsto_de

    hoy = ctx.hoy()
    nueva = {"id": parametros.get("sesion"), "titulo": titulo, "bloques": bloques,
             "deporte": sesion.get("deporte") if sesion else None}
    despues = previsto_de(nueva, ctx.store, hoy)
    antes = previsto_de(sesion, ctx.store, hoy) if sesion is not None else None
    if despues is None and antes is None:
        return []
    actuales = (ctx.objetivos.del_dia(dia) or {}).get("previstos") or []
    a_mano = {deporte_de_previsto(p) for p in actuales if p.get("origen") != "plan"}
    if despues is not None and despues["deporte"] in a_mano:  # R-526: the one by hand counts, the session adds none
        return [f"Entreno previsto: cuenta el de {_DEPORTE_EN_TEXTO[despues['deporte']]} que ya tienes apuntado ese día"]
    if despues is None:
        lineas = ["Entreno previsto: ya no tiene (es un día de descanso)"]
    else:
        que = _DEPORTE_EN_TEXTO[despues["deporte"]]
        if antes is not None and antes["deporte"] == despues["deporte"]:
            linea = (f"Entreno previsto: {que} {antes['minutos']} → {despues['minutos']} min, "
                     f"~{round(antes['kcal'])} → ~{round(despues['kcal'])} kcal")
        else:
            linea = f"Entreno previsto: {que} {despues['minutos']} min, ~{round(despues['kcal'])} kcal"
        if despues.get("estimado"):
            linea += f" (estimado {despues['estimado']})"
        lineas = [linea]
    sin_esta = [p for p in actuales if not (sesion is not None and p.get("sesion_id") == sesion["id"])]
    nuevos = [*sin_esta, *([despues] if despues is not None else [])]
    return lineas + _efecto(ctx, dia, previstos=nuevos, previsto=nuevos[0] if nuevos else None)


def _minutos(segundos: int) -> str:
    """«1 h 30′», «45′»: how long a session lasted, in the «Hecho» of a past one removed (unit 159)."""
    minutos = round(segundos / 60)
    return f"{minutos // 60} h {minutos % 60:02d}′" if minutos >= 60 else f"{minutos}′"


class _Sesion(_Accion):
    """What the actions that change, add or remove a session of a day share."""

    @staticmethod
    def _entreno_dicho(partes: tuple[str, list[str]], cambio: Any) -> dict[str, Any] | str:
        """The title, the blocks and the hour said, as parameters; or why that hour is wrong."""
        dicho: dict[str, Any] = {"nuevo_titulo": partes[0], "bloques": partes[1]}
        try:  # unit 076: the hour the athlete says; not said, none (or, changing, the one it had)
            hora = hora_de(cambio.hora)
        except ValueError as exc:
            return str(exc)
        if hora is not None:
            dicho["hora"] = hora
        return dicho

    @staticmethod
    def _descripcion_y_lugar(cambio: Any) -> dict[str, str]:
        """Unit 188 (R-580, R-581): the description and the place said, cleaned (`descripcion_de`, `lugar_de`). Not
        said (null), not there; said empty, «»."""
        dichos: dict[str, str] = {}
        for clave, limpiar in (("descripcion", descripcion_de), ("lugar", lugar_de)):
            valor = getattr(cambio, clave, None)
            if valor is not None:
                dichos[clave] = limpiar(valor) or ""
        return dichos

    @staticmethod
    def _clave(parametros: dict) -> tuple[int, int, str, str]:
        """(id, plan, day, title): a session is written by its id, and only if it is still the one of the card (the
        redone card always carries it)."""
        plan_id, fecha = parametros["plan_id"], parametros["fecha"]
        return int(parametros["sesion"]), plan_id, fecha, parametros["titulo"]


class CambiarSesion(_Sesion):
    id = "plan_cambiar_sesion"
    linea = ("cambiar una sesión prevista de un plan, de hoy o de un día que aún no ha "
             f"llegado. dia: el día de la sesión; {_OBJETO}; {_SESION}; {_HORA}; {_DESCRIPCION_LUGAR_CAMBIAR}; {_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        if cambio.dia is None:
            return no("No sé qué día del plan es")
        partes = _partes(cambio.texto)
        extras = self._descripcion_y_lugar(cambio)  # said empty: remove it
        if partes is None and not extras:  # unit 188: only them can change
            return no("No sé qué sesión quieres poner")
        entreno = self._entreno_dicho(partes, cambio) if partes is not None else {}
        if isinstance(entreno, str):
            return no(entreno)
        elegida = _la_sesion(cambio, ctx, plan, cambio.dia)
        if isinstance(elegida, str):
            return no(elegida)
        return self.rehacer({"plan_id": plan["id"], "fecha": cambio.dia.isoformat(), **entreno, **extras,
                             "titulo": elegida[0]["titulo"], "sesion": elegida[1]}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        sesion = _sesion_de(parametros, ctx)
        if isinstance(sesion, str):
            return no(sesion)
        parametros = {**parametros, "fecha": sesion["fecha"], "titulo": sesion["titulo"], "sesion": sesion["id"]}
        dia = fecha_de(parametros["fecha"])
        if dia < peticion.fecha:
            return no(YA_PASO)
        antes = _con_extras(con_hora(sesion.get("hora"), _sesion_texto(sesion["titulo"], sesion["bloques"])),
                            sesion.get("descripcion"), sesion.get("lugar"))
        titulo = parametros.get("nuevo_titulo") or parametros["titulo"]
        # unit 188: only the description or the place change: its blocks stay
        bloques = list((parametros["bloques"] or []) if "bloques" in parametros else sesion["bloques"])
        hora = parametros.get("hora")
        if hora is None:  # unit 076: not said, the one it had stays
            hora = sesion.get("hora")
        despues = _con_extras(con_hora(hora, _sesion_texto(titulo, bloques)),
                              parametros.get("descripcion", sesion.get("descripcion")),
                              parametros.get("lugar", sesion.get("lugar")))
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a cambiar en el plan: {dia_corto(dia)} · {con_hora(hora, titulo)}",
                       antes=antes, despues=despues, dia=dia, donde=_en_fitness(plan), lineas=bloques,
                       avisos=_previsto_de_la_tarjeta(ctx, parametros, sesion, titulo, bloques, dia))

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes = self._planes(ctx)
        clave = self._clave(parametros)
        dia = dia_corto(fecha_de(parametros["fecha"]))
        nueva = "nuevo_titulo" in parametros  # unit 188: without it, only the description or the place change
        if not planes.reescribir_sesion(clave[0], parametros["bloques"] if nueva else None,
                                        titulo=parametros.get("nuevo_titulo"), hora=parametros.get("hora"),
                                        solo_si=clave[1:], descripcion=parametros.get("descripcion", CONSERVA),
                                        lugar=parametros.get("lugar", CONSERVA)):
            raise TarjetaMal(NO_ESTA.lower())
        return f"el {dia} tienes en el plan «{parametros.get('nuevo_titulo') or parametros['titulo']}»"


class AnadirSesion(_Sesion):
    id = "plan_anadir_sesion"
    linea = ("añadir una sesión a un plan, hoy o un día que aún no ha llegado (su entreno previsto "
             "se pone solo: sale de la sesión, y lo que se prepara dice cuál es). dia: el día; "
             f"{_SESION}; {_HORA}; {_DESCRIPCION_LUGAR}; {_PLAN}. Si el «Hecho» termina con «{OFRECER_RELOJ}», ofrécele mandarla a su reloj y, "
             "si dice que sí, prepárala con mandar_a_garmin.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        if cambio.dia is None:
            return no("No sé qué día del plan es")
        partes = _partes(cambio.texto)
        extras = {k: v for k, v in self._descripcion_y_lugar(cambio).items() if v}  # said empty: nothing
        if partes is None:
            return no("No sé qué sesión quieres poner")
        entreno = self._entreno_dicho(partes, cambio)
        if isinstance(entreno, str):
            return no(entreno)
        return self.rehacer({"plan_id": plan["id"], "fecha": cambio.dia.isoformat(), **entreno, **extras}, {}, ctx,
                            peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        dia = fecha_de(parametros["fecha"])
        if dia < peticion.fecha:
            return no(YA_PASO)
        titulo, bloques = parametros.get("nuevo_titulo") or "", list(parametros.get("bloques") or [])
        hora = parametros.get("hora")
        despues = _con_extras(con_hora(hora, _sesion_texto(titulo, bloques)), parametros.get("descripcion"),
                              parametros.get("lugar"))
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a añadir en el plan: {dia_corto(dia)} · {con_hora(hora, titulo)}",
                       despues=despues, dia=dia, donde=_en_fitness(plan), lineas=bloques,
                       avisos=_previsto_de_la_tarjeta(ctx, parametros, None, titulo, bloques, dia))

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes = self._planes(ctx)
        plan_id, fecha = parametros["plan_id"], parametros["fecha"]
        dia = dia_corto(fecha_de(fecha))
        planes.sesion_de_tarjeta(plan_id, fecha, parametros["nuevo_titulo"], parametros["bloques"],
                                 hora=parametros.get("hora"), descripcion=parametros.get("descripcion"),
                                 lugar=parametros.get("lugar"))
        hecho = f"el {dia} tienes en el plan «{parametros['nuevo_titulo']}»"
        return f"{hecho}. {OFRECER_RELOJ}" if _sabe_guiarla(parametros, ctx) else hecho


class QuitarSesion(_Sesion):
    id = "plan_quitar_sesion"
    linea = ("quitar una sesión prevista de un plan, también de un día pasado que ya no era el plan "
             "(entonces lo previsto de su semana baja en lo que dura). dia: el día de la sesión; "
             f"{_OBJETO}; {_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        if cambio.dia is None:
            return no("No sé qué día del plan es")
        elegida = _la_sesion(cambio, ctx, plan, cambio.dia)
        if isinstance(elegida, str):
            return no(elegida)
        return self.rehacer({"plan_id": plan["id"], "fecha": cambio.dia.isoformat(), "titulo": elegida[0]["titulo"],
                             "sesion": elegida[1]}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        sesion = _sesion_de(parametros, ctx)
        if isinstance(sesion, str):
            return no(sesion)
        parametros = {**parametros, "fecha": sesion["fecha"], "titulo": sesion["titulo"], "sesion": sesion["id"]}
        dia = fecha_de(parametros["fecha"])  # unit 159 (R-207 v67): a past session can be removed
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a quitar del plan: {dia_corto(dia)} · {sesion['titulo']}",
                       antes=con_hora(sesion.get("hora"), _sesion_texto(sesion["titulo"], sesion["bloques"])),
                       dia=dia, donde=_en_fitness(plan))

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes = self._planes(ctx)
        clave = self._clave(parametros)
        dia = fecha_de(parametros["fecha"])
        sesion = planes.sesion(clave[0])
        if sesion is None or (sesion["plan_id"], sesion["fecha"], sesion["titulo"]) != clave[1:]:
            raise TarjetaMal(NO_ESTA.lower())
        aviso = _quitar_del_reloj(planes, sesion)  # unit 114 (R-206): as Fitness › Plan, Garmin first
        hecho = f"el {dia_corto(dia)} ya no tienes «{parametros['titulo']}» en el plan"
        if dia < ctx.hoy():  # unit 159 (R-480): a past one lowers the planned time of its week
            try:
                bajado = planes.quitar_sesion_pasada(clave[0], ctx.hoy(), solo_si=clave[1:])["previsto_bajado_s"]
            except LookupError:
                raise TarjetaMal(NO_ESTA.lower()) from None
            hecho += (f"; lo previsto de su semana baja {_minutos(bajado)}" if bajado is not None
                      else "; lo previsto de su semana no cambia: no sé cuánto duraba")
        else:
            planes.quitar_sesion_si(*clave)
        return f"{hecho}. {aviso}" if aviso else hecho


# -- unit 159 (R-479, R-481, C-605): plan_no_hecha -------------------------------------------------------------------

class NoHecha(_Accion):
    id = "plan_no_hecha"
    linea = ("marcar como no hecha una sesión de un día que ya pasó (se queda en el plan y en lo previsto, "
             f"tachada). dia: el día de la sesión; {_OBJETO}; texto: por qué no la hizo, en sus palabras, o null; "
             f"{_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        if cambio.dia is None:
            return no("No sé qué día del plan es")
        elegida = _la_sesion(cambio, ctx, plan, cambio.dia)
        if isinstance(elegida, str):
            return no(elegida)
        nota = " ".join(cambio.texto.split()) if isinstance(cambio.texto, str) else ""
        return self.rehacer({"plan_id": plan["id"], "fecha": cambio.dia.isoformat(), "titulo": elegida[0]["titulo"],
                             "sesion": elegida[1], "nota": nota or None}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        sesion = _sesion_de(parametros, ctx)
        if isinstance(sesion, str):
            return no(sesion)
        parametros = {**parametros, "fecha": sesion["fecha"], "titulo": sesion["titulo"], "sesion": sesion["id"]}
        dia = fecha_de(parametros["fecha"])
        if dia >= peticion.fecha:
            return no(f"{NO_HECHA_SOLO_PASADO}: la del {dia_corto(dia)} aún puede hacerse")
        nota = parametros.get("nota")
        texto = f"Voy a marcar como no hecha: {dia_corto(dia)} · {sesion['titulo']}" + (f" · {nota}" if nota else "")
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion, texto=texto,
                       antes=_sesion_texto(sesion["titulo"], sesion["bloques"]), dia=dia, donde=_en_fitness(plan))

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes = self._planes(ctx)
        clave = (int(parametros["sesion"]), parametros["plan_id"], parametros["fecha"], parametros["titulo"])
        try:
            hecho = planes.marcar_no_hecha(clave[0], parametros.get("nota"), ctx.hoy(), solo_si=clave[1:])
        except (LookupError, ValueError):
            hecho = False
        if not hecho:
            raise TarjetaMal(NO_ESTA.lower())
        return f"el {dia_corto(fecha_de(parametros['fecha']))} «{parametros['titulo']}» queda como no hecha"


# -- unit 166 (R-494, C-620): plan_nombre_corto ---------------------------------------------------------------------

MAXIMO_NOMBRE_CORTO = 20
NOMBRE_LARGO = f"Un nombre corto tiene como mucho {MAXIMO_NOMBRE_CORTO} caracteres"


class NombreCorto(_Accion):
    id = "plan_nombre_corto"
    linea = ("cambiar el nombre corto con el que sale una sesión del plan en la semana de Hoy "
             "(Easy Run, Long Run…; el título y los bloques no cambian), de cualquier día. dia: el día de la sesión; "
             f"{_OBJETO}; texto: el nombre corto nuevo, de pocas letras, o null para volver al que pone la app; "
             f"{_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        if cambio.dia is None:
            return no("No sé qué día del plan es")
        nombre = " ".join(cambio.texto.split()) if isinstance(cambio.texto, str) else ""
        if len(nombre) > MAXIMO_NOMBRE_CORTO:
            return no(f"{NOMBRE_LARGO}: «{nombre}» tiene {len(nombre)}")
        elegida = _la_sesion(cambio, ctx, plan, cambio.dia)
        if isinstance(elegida, str):
            return no(elegida)
        return self.rehacer({"plan_id": plan["id"], "fecha": cambio.dia.isoformat(), "titulo": elegida[0]["titulo"],
                             "sesion": elegida[1], "nombre": nombre or None}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        from .nombre_corto import nombre_en_hoy

        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        sesion = _sesion_de(parametros, ctx)
        if isinstance(sesion, str):
            return no(sesion)
        nombre = parametros.get("nombre") or None
        if nombre is not None and len(nombre) > MAXIMO_NOMBRE_CORTO:
            return no(NOMBRE_LARGO)
        parametros = {**parametros, "fecha": sesion["fecha"], "titulo": sesion["titulo"], "sesion": sesion["id"],
                      "puesto": sesion.get("nombre_corto")}
        carreras = {c["fecha"] for c in plan.get("carreras") or [] if c.get("fecha")}
        ahora = nombre_en_hoy(sesion, carreras)  # what Hoy shows now
        de_la_app = nombre_en_hoy(sesion, carreras, regla=True)
        if nombre is None and not sesion.get("nombre_corto"):
            return no(f"Ya sale el de la app: {ahora}")
        if nombre == ahora:
            return no(f"Ya se llama así: {ahora}")
        dia = fecha_de(parametros["fecha"])
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a cambiar el nombre corto en Hoy: {dia_corto(dia)} · {sesion['titulo']}",
                       antes=ahora, despues=nombre if nombre is not None else f"el de la app ({de_la_app})", dia=dia,
                       donde="en Hoy › Semana del plan")

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes = self._planes(ctx)
        clave = (parametros["plan_id"], parametros["fecha"], parametros["titulo"], parametros.get("puesto"))
        if not planes.poner_nombre_corto(int(parametros["sesion"]), parametros.get("nombre"), solo_si=clave):
            raise TarjetaMal(NO_ESTA.lower())
        dia = dia_corto(fecha_de(parametros["fecha"]))
        if parametros.get("nombre"):
            return f"el {dia} «{parametros['titulo']}» sale en Hoy como «{parametros['nombre']}»"
        return f"el {dia} «{parametros['titulo']}» sale en Hoy con el nombre de la app"


def _zonas(ctx: Any) -> Any:
    """Unit 172 (R3): the heart-rate zones of the bike by day, from the database of the plans (as other modules read
    it, `planes._db_path`)."""
    return zonas_bici(getattr(ctx.planes, "_db_path", None))


def _piscina(ctx: Any, sesion: dict) -> int:
    """Unit 173 (R-533): the pool length of Ajustes in force on the day of a swimming session (not today's); 25 for any
    other session or without Ajustes."""
    ajustes = getattr(ctx, "ajustes", None)
    if ajustes is None or deporte(sesion) != "natacion":
        return PISCINA_M
    return int(ajustes.vigentes(fecha_de(sesion["fecha"])).piscina_m)


def _sabe_guiarla(parametros: dict, ctx: Contexto) -> bool:
    """Whether the watch can follow the session added (unit 114, R2): `a_garmin` translates it (a run or, unit 172, a
    bike with intervals). Never talks to Garmin."""
    try:
        a_garmin({"titulo": parametros["nuevo_titulo"], "bloques": list(parametros.get("bloques") or []),
                  "fecha": parametros.get("fecha")}, _zonas(ctx))
    except NoTraducible:
        return False
    return True


def _quitar_del_reloj(planes: Any, sesion: dict) -> str | None:
    """Removes from Garmin what was sent of that session (unit 114, R-206: never sent, Garmin is not called); the
    warning if Garmin failed, the same as Fitness › Plan says, else None."""
    try:
        quitar(sesion, planes.garmin)
    except GarminNoLlega as exc:
        return f"«{sesion['titulo']}» sigue en tu reloj: bórrala allí ({exc})"
    return None


def _sitio(conn: Any, tabla: str, plan_id: int, fecha: str | None = None) -> tuple[int, int]:
    """(section, order) of a new row: the section of the session closest before it (else the last section of that
    table, else the last one of the plan) and the next order."""
    apartado = None
    if fecha is not None:
        fila = conn.execute(f"SELECT apartado FROM {tabla} WHERE plan_id = ? AND fecha <= ? "  # noqa: S608
                            "ORDER BY fecha DESC, orden DESC LIMIT 1", (plan_id, fecha)).fetchone()
        apartado = fila[0] if fila else None
    if apartado is None:
        fila = conn.execute(f"SELECT MAX(apartado) FROM {tabla} WHERE plan_id = ?", (plan_id,)).fetchone()  # noqa: S608
        apartado = fila[0]
    if apartado is None:
        (apartados,) = conn.execute("SELECT apartados FROM plan WHERE id = ?", (plan_id,)).fetchone()
        apartado = max(len(json.loads(apartados)) - 1, 0)
    if tabla == "plan_sesion":  # unit 119 (R2): never the `orden` of a deleted session (its event of Google)
        return int(apartado), orden_nuevo_de_sesion(conn, plan_id)
    (orden,) = conn.execute(f"SELECT COALESCE(MAX(orden), -1) + 1 FROM {tabla} WHERE plan_id = ?",  # noqa: S608
                            (plan_id,)).fetchone()
    return int(apartado), int(orden)


# -- plan_objetivo_carrera ------------------------------------------------------------------------------------------

def _carrera_de(plan: dict | None, parametros: dict) -> dict | None:
    """The race of the card in the plan as it is now; None if one of the two is gone."""
    return next((c for c in plan["carreras"] if c["nombre"] == parametros["carrera"]), None) if plan else None


class ObjetivoCarrera(_Accion):
    id = "plan_objetivo_carrera"
    linea = ("cambiar el objetivo de una carrera de un plan (p. ej. un tiempo). objeto: "
             f"el nombre de la carrera; texto: el objetivo nuevo; {_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        buscado = normalizar(cambio.objeto) if isinstance(cambio.objeto, str) else ""
        carreras = [c for c in plan["carreras"] if buscado and buscado in normalizar(c["nombre"])]
        if len(carreras) != 1:
            return no("Esa carrera no está en tu plan" if not carreras
                      else "Hay varias carreras con ese nombre en tu plan")
        if not isinstance(cambio.texto, str) or not cambio.texto.strip():
            return no("No sé qué objetivo quieres para esa carrera")
        return self.rehacer({"plan_id": plan["id"], "carrera": carreras[0]["nombre"],
                             "objetivo": " ".join(cambio.texto.split())}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        carrera = _carrera_de(plan, parametros)
        if plan is None or carrera is None:
            return no("Esa carrera ya no está en tu plan")
        if carrera["objetivo"] == parametros["objetivo"]:
            return no(f"El objetivo de {carrera['nombre']} ya es {carrera['objetivo']}")
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=(f"Voy a cambiar en el plan el objetivo de {carrera['nombre']}: {carrera['objetivo']} → "
                              f"{parametros['objetivo']}"),
                       antes=carrera["objetivo"], despues=parametros["objetivo"], donde=_en_fitness(plan))

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        self._planes(ctx).cambiar_objetivo(parametros["plan_id"], parametros["carrera"], parametros["objetivo"])
        return f"el objetivo de {parametros['carrera']} es {parametros['objetivo']}"


# -- plan_nota ----------------------------------------------------------------------------------------------------

class NotaDelPlan(_Accion):
    id = "plan_nota"
    linea = f"añadir una nota a un plan. texto: la nota; {_PLAN}."

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        if not isinstance(cambio.texto, str) or not cambio.texto.strip():
            return no("No sé qué nota quieres añadir")
        return self.rehacer({"plan_id": plan["id"], "texto": cambio.texto.strip()}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a añadir en el plan una nota: {parametros['texto']}", despues=parametros["texto"],
                       donde=_en_fitness(plan))

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        self._planes(ctx).anadir_nota(parametros["plan_id"], parametros["texto"])
        return "la nota está en tu plan"


# -- mandar_a_garmin (unit 042) --------------------------------------------------------------------------------

class MandarAGarmin(_Accion):
    id = "mandar_a_garmin"
    linea = ("mandar a su reloj Garmin una sesión de un plan, de hoy o de un día que aún no ha "
             "llegado, para que el reloj le guíe bloque a bloque (si la cambias, primero la cambias en el plan). Se "
             "mandan carrera a pie (por tiempo o distancia, con su ritmo o sin ritmo); bici con intervalos por "
             "tiempo, cada intervalo con sus vatios (un valor o un rango en W) o su pulso (un rango en ppm, o su zona "
             "de pulso de bici) y la recuperación entre paréntesis; y natación por series en metros, cada serie con su "
             "estilo (crol o libre, espalda, braza, mariposa; sin decirlo, libre elección) y su descanso por tiempo "
             "entre paréntesis con «rec», en segundos o minutos (sin descanso dicho, el reloj espera al botón), en la "
             "piscina de sus Ajustes. No se mandan: un rodaje de bici o de natación a ritmo constante (un solo bloque o "
             "sin series), la potencia en zonas o en porcentaje del FTP (pide los vatios), la bici por distancia, el "
             "ritmo por cada cien metros en natación, el descanso por distancia, las series compuestas o con estilos "
             "alternos, ni el "
             f"gimnasio. dia: el día de la sesión; {_OBJETO}; {_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        if cambio.dia is None:
            return no("No sé qué día del plan es")
        if cambio.dia < peticion.fecha:
            return no(YA_PASO)
        elegida = _la_sesion(cambio, ctx, plan, cambio.dia)
        if isinstance(elegida, str):
            return no(elegida)
        return self.rehacer({"sesion": elegida[1]}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        sesion = ctx.planes.sesion(int(parametros["sesion"])) if ctx.planes is not None else None
        if sesion is None:
            return no(NO_ESTA)
        dia = fecha_de(sesion["fecha"])
        if dia < peticion.fecha:
            return no(YA_PASO)
        try:
            bloques = lineas(sesion, _zonas(ctx))
        except NoTraducible as exc:
            return no(f"No puedo mandarla a tu Garmin: {exc}")
        avisos = []
        if sesion["garmin_workout_id"] is not None:
            avisos.append("ya la mandaste a tu Garmin: esta la sustituye, allí queda una sola")
        return tarjeta(accion=self.id, parametros={"sesion": sesion["id"]}, peticion=peticion,
                       texto=f"Voy a mandar a tu Garmin: {sesion['titulo']} ({dia_corto(dia)})",
                       despues=texto_sesion(sesion["titulo"], sesion["bloques"]), dia=dia,
                       donde=f"a tu Garmin Connect, programada el {dia_corto(dia)}: el reloj la coge al sincronizar",
                       avisos=avisos, lineas=bloques)

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes = self._planes(ctx)
        sesion = planes.sesion(int(parametros["sesion"]))
        if sesion is None:
            raise TarjetaMal(NO_ESTA.lower())
        dia = dia_corto(fecha_de(sesion["fecha"]))
        try:
            workout_id, schedule_id = mandar(sesion, planes.garmin,
                                             al_quitar=lambda: planes.marcar_garmin(sesion["id"], None, None),
                                             zonas=_zonas(ctx), piscina_m=_piscina(ctx, sesion))
        except (GarminNoLlega, NoTraducible) as exc:
            motivo = sin_fichero(sesion)  # unit 172 (R7), unit 173 (R11): the file is only for a run
            if motivo is not None:
                raise NoValida(f"No ha llegado a tu Garmin: {exc}. {motivo}") from None
            raise NoValida(f"No ha llegado a tu Garmin: {exc}. Puedes bajarla como fichero e importarla a mano: "
                           f"Fitness › Plan, la sesión del {dia}, «Bajar fichero».") from None
        planes.marcar_garmin(sesion["id"], workout_id, schedule_id, datetime.now(),
                             texto_sesion(sesion["titulo"], sesion["bloques"]), deporte=deporte(sesion))
        return f"la sesión del {dia} está en tu Garmin: el reloj la coge al sincronizar"


def tarjeta_garmin(planes: Any, ident: int, hoy: date) -> dict:
    """The card of `mandar_a_garmin` for one session of Fitness › Plan (or a `no` saying why there is none)."""
    contexto = _SoloPlanes(planes)
    return MandarAGarmin().rehacer({"sesion": ident}, {}, contexto,  # type: ignore[arg-type]
                                   Peticion(texto="Mandar a mi Garmin, desde Fitness › Plan", fecha=hoy))


class _SoloPlanes:
    """What `MandarAGarmin.rehacer` reads of a `Contexto`: only the plans."""

    def __init__(self, planes: Any) -> None:
        self.planes = planes


# -- unit 044: the incidents and the notes of a day ------------------------------------------------------------------

AUN_NO = "Ese día aún no ha llegado"
NO_ESTA_INCIDENCIA = "Esa incidencia ya no está en tu plan"
YA_CERRADA = "Esa incidencia ya está cerrada"
EN_INCIDENCIAS = "en Fitness › Plan › Incidencias"


def _texto(valor: Any) -> str | None:
    """The text said, with its spaces tidied; None if nothing."""
    return (" ".join(valor.split()) or None) if isinstance(valor, str) else None


def _dm(iso: str | date) -> str:
    dia = fecha_de(iso)
    return f"{dia.day}/{dia.month}"


def _el_dia(cambio: Any, peticion: Peticion) -> date:
    """The day it speaks of; none said, the day it was said."""
    return cambio.dia or cambio.fecha or peticion.fecha


def _la_abierta(ctx: Contexto, objeto: Any) -> dict | str:
    """The open incident named by its zone (or the only one open), or why not."""
    abiertas = ctx.planes.abiertas() if ctx.planes is not None else []
    if not abiertas:
        return "No tienes ninguna incidencia abierta: cuéntame la molestia y te propongo abrirla"
    nombre = _texto(objeto)
    if nombre:
        buscado = normalizar(nombre)
        abiertas = [i for i in abiertas if buscado in normalizar(i["titulo"])
                    or (i["zona"] and normalizar(i["zona"]) in buscado)]
        if not abiertas:
            return f"No tienes abierta ninguna incidencia de {nombre}"
    if len(abiertas) > 1:
        return f"Tienes {len(abiertas)} incidencias abiertas: dime de cuál hablas"
    return abiertas[0]


def _abierta_por_id(ctx: Contexto, ident: Any) -> dict | str:
    incidencia = ctx.planes.incidencia(int(ident)) if ctx.planes is not None else None
    if incidencia is None:
        return NO_ESTA_INCIDENCIA
    return incidencia if incidencia["estado"] == ABIERTA else YA_CERRADA


def _visita(v: dict) -> str:
    return f"{_dm(v['fecha'])} · {v['quien'][:1].upper()}{v['quien'][1:]}: {v['que_dijo']}"


class AbrirIncidencia(_Accion):
    id = "abrir_incidencia"
    linea = ("abrir una incidencia en el plan en curso cuando el atleta cuenta una molestia, un dolor o "
             "un problema físico (sobrecarga, rampas…); pregúntale antes lo que falte. objeto: la zona (p. ej. tobillo); "
             "campo: el lado y la parte (p. ej. derecho, lateral), o null; desde: desde qué día lo nota, o null si es de "
             f"hoy; texto: qué pasó, en sus palabras; {_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        zona, que_paso = _texto(cambio.objeto), _texto(cambio.texto)
        if not zona:
            return no("No sé dónde lo notas: dime la zona (el tobillo, el gemelo…)")
        if not que_paso:
            return no("No sé qué pasó: cuéntame cuándo lo notas y cómo")
        desde = cambio.desde or cambio.dia or cambio.fecha or peticion.fecha
        return self.rehacer({"plan_id": plan["id"], "zona": zona, "lado": _texto(cambio.campo),
                             "desde": desde.isoformat(), "que_paso": que_paso}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        corregidos = {k: _texto(v) for k, v in valores.items() if k in ("desde", "que_paso") and _texto(v)}
        parametros = {**parametros, **corregidos}
        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        desde = fecha_de(parametros["desde"])
        if desde > peticion.fecha:
            return no(f"{AUN_NO}: dime desde qué día lo notas")
        titulo = titulo_incidencia(parametros["zona"], parametros["lado"])
        if any(normalizar(i["titulo"]) == normalizar(titulo) for i in ctx.planes.abiertas()):
            return no(f"Ya tienes abierta una incidencia de {titulo}: cuéntame lo nuevo y lo añado")
        que_paso = parametros["que_paso"]
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a abrir una incidencia: {titulo}, desde el {_dm(desde)}",
                       despues=f"{titulo} · desde el {_dm(desde)} · {que_paso}", lineas=[f"Qué pasó: {que_paso}"],
                       donde=(f"en tu plan {plan['nombre']}, {EN_INCIDENCIAS}: mientras siga abierta, todo el equipo "
                              "la tiene en cuenta"),
                       campos=[campo("desde", "Desde", "fecha", desde.isoformat()),
                               campo("que_paso", "Qué pasó", "texto", que_paso)])

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        self._planes(ctx).abrir_incidencia(parametros["plan_id"], parametros["zona"], parametros["lado"],
                                           fecha_de(parametros["desde"]), parametros["que_paso"], datetime.now())
        titulo = titulo_incidencia(parametros["zona"], parametros["lado"])
        return f"la incidencia «{titulo}» está abierta en tu plan: todo el equipo la tiene en cuenta"


class AnadirVisita(_Accion):
    id = "anadir_visita"
    linea = ("añadir a una incidencia abierta lo que le dijo el fisio o el médico en una visita. objeto: "
             "la zona de la incidencia, o null si solo hay una abierta; campo: quién (fisio, médico…); dia: el día de la "
             "visita, o null si es hoy; texto: qué le dijo.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        incidencia = _la_abierta(ctx, cambio.objeto)
        if isinstance(incidencia, str):
            return no(incidencia)
        quien, que_dijo = _texto(cambio.campo), _texto(cambio.texto)
        if not quien:
            return no("No sé quién te vio: ¿el fisio o el médico?")
        if not que_dijo:
            return no("No sé qué te dijo: cuéntamelo y lo añado")
        return self.rehacer({"incidencia": incidencia["id"], "fecha": _el_dia(cambio, peticion).isoformat(),
                             "quien": quien.lower(), "que_dijo": que_dijo}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        incidencia = _abierta_por_id(ctx, parametros["incidencia"])
        if isinstance(incidencia, str):
            return no(incidencia)
        if fecha_de(parametros["fecha"]) > peticion.fecha:
            return no(f"{AUN_NO}: dime el día de la visita")
        nueva = {k: parametros[k] for k in ("fecha", "quien", "que_dijo")}
        visitas = sorted([*incidencia["visitas"], nueva], key=lambda v: v["fecha"])
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=(f"Voy a añadir a la incidencia: visita al {nueva['quien']} del {_dm(nueva['fecha'])} · "
                              f"{nueva['que_dijo']}"),
                       antes="; ".join(_visita(v) for v in incidencia["visitas"]) or "sin visitas",
                       despues="; ".join(_visita(v) for v in visitas),
                       donde=f"en la incidencia «{incidencia['titulo']}» de tu plan, {EN_INCIDENCIAS}")

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        self._planes(ctx).anadir_visita(int(parametros["incidencia"]), fecha_de(parametros["fecha"]),
                                        parametros["quien"], parametros["que_dijo"], datetime.now())
        return f"la visita al {parametros['quien']} del {_dm(parametros['fecha'])} está en la incidencia"


class CerrarIncidencia(_Accion):
    id = "cerrar_incidencia"
    linea = ("cerrar una incidencia abierta cuando el atleta dice que ya está bien, con la lección que "
             "se lleva. objeto: la zona de la incidencia, o null si solo hay una abierta; texto: la lección.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        incidencia = _la_abierta(ctx, cambio.objeto)
        if isinstance(incidencia, str):
            return no(incidencia)
        leccion = _texto(cambio.texto)
        if not leccion:
            return no("No sé qué lección te llevas: dímela y la cierro con ella")
        return self.rehacer({"incidencia": incidencia["id"], "leccion": leccion}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        incidencia = _abierta_por_id(ctx, parametros["incidencia"])
        if isinstance(incidencia, str):
            return no(incidencia)
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a cerrar la incidencia: {incidencia['titulo']} · lección: {parametros['leccion']}",
                       antes=f"abierta desde el {_dm(incidencia['desde'])}",
                       despues=f"cerrada · lección: {parametros['leccion']}",
                       donde=f"en tu plan, {EN_INCIDENCIAS}: el equipo deja de tratarla como abierta")

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        self._planes(ctx).cerrar_incidencia(int(parametros["incidencia"]), parametros["leccion"], ctx.hoy())
        return "la incidencia está cerrada con su lección"


class NotaDelDia(_Accion):
    id = "nota_del_dia"
    linea = ("apuntar cómo fue un entreno o un día (sensaciones, pulso alto para el ritmo, piernas "
             "cargadas) como nota de ese día en lo hecho del plan en curso; si es una molestia, abrir_incidencia. dia: "
             "el día, o null si es hoy; texto: la nota, en sus palabras.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        texto = _texto(cambio.texto)
        if not texto:
            return no("No sé qué nota quieres apuntar")
        return self.rehacer({"plan_id": plan["id"], "fecha": _el_dia(cambio, peticion).isoformat(), "texto": texto},
                            {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        dia = fecha_de(parametros["fecha"])
        if dia > peticion.fecha:
            return no(f"{AUN_NO}: lo hecho se apunta el día que lo haces")
        ya = ctx.planes.notas_del_dia(plan["id"]).get(dia.isoformat(), [])
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a apuntar en lo hecho del {dia_corto(dia)}: {parametros['texto']}",
                       antes=" · ".join(ya) or None, despues=" · ".join([*ya, parametros["texto"]]), dia=dia,
                       donde=f"{_en_fitness(plan)}, en la semana de ese día")

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes = self._planes(ctx)
        dia = fecha_de(parametros["fecha"])
        planes.nota_del_dia(parametros["plan_id"], dia, parametros["texto"], datetime.now())
        return f"la nota está en lo hecho del {dia_corto(dia)}"


# -- unit 045: guardar_estrategia ---------------------------------------------------------------------------------

def _lineas(texto: Any) -> list[str]:
    """«tramo | tramo | gel: …» -> its lines, tidied; [] if nothing."""
    return [x for x in (_texto(t) for t in texto.split(SEPARADOR)) if x] if isinstance(texto, str) else []


def _es_gel(linea: str) -> bool:
    return normalizar(linea).startswith("gel")


class GuardarEstrategia(_Accion):
    id = "guardar_estrategia"
    linea = ("guardar en una carrera de un plan la estrategia por tramos que le has "
             "propuesto con una ruta adjunta, cuando el atleta la quiere. objeto: el nombre de la carrera; texto: «tramo | "
             "tramo | gel: …», cada tramo empezando por sus km («km», el primero, un guion y el último), su terreno, su "
             "ritmo («a» y los minutos y segundos por km separados por dos puntos) o «por esfuerzo», y su tiempo de "
             "paso («paso» y el tiempo desde la salida), para que luego pueda ir a su reloj con estrategia_al_reloj, y "
             f"una línea por gel que empiece por gel, con su km; {_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        nombre = _texto(cambio.objeto)
        if not nombre:
            return no("No sé de qué carrera del plan es la estrategia: dime cuál")
        buscado = normalizar(nombre)
        carreras = [c for c in plan["carreras"] if buscado in normalizar(c["nombre"])]
        if len(carreras) != 1:
            return no("Esa carrera no está en tu plan" if not carreras
                      else "Hay varias carreras con ese nombre en tu plan")
        lineas = _lineas(cambio.texto)
        if not [x for x in lineas if not _es_gel(x)]:
            return no("No sé qué estrategia quieres guardar: dime sus tramos")
        return self.rehacer({"plan_id": plan["id"], "carrera": carreras[0]["nombre"], "lineas": lineas}, {}, ctx,
                            peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        carrera = _carrera_de(plan, parametros)
        if plan is None or carrera is None:
            return no("Esa carrera ya no está en tu plan")
        lineas = [str(x) for x in parametros["lineas"]]
        ya = ctx.planes.estrategia(plan["id"], carrera["nombre"])
        if ya == lineas:
            return no(f"La estrategia de {carrera['nombre']} ya es esa")
        geles = len([x for x in lineas if _es_gel(x)])
        tramos = len(lineas) - geles
        cuenta = f"{tramos} {'tramo' if tramos == 1 else 'tramos'}" + (
            f", {geles} {'gel' if geles == 1 else 'geles'}" if geles else "")
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a guardar en el plan: estrategia de {carrera['nombre']} ({cuenta})",
                       antes=" | ".join(ya) or None, despues=" | ".join(lineas), lineas=lineas,
                       avisos=["sustituye a la estrategia que tenía"] if ya else [],
                       donde=f"en tu plan {plan['nombre']}, en la carrera {carrera['nombre']}, en Fitness › Plan")

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        self._planes(ctx).guardar_estrategia(parametros["plan_id"], parametros["carrera"],
                                             [str(x) for x in parametros["lineas"]])
        return f"la estrategia de {parametros['carrera']} está en tu plan"


# -- unit 115: the weeks and the phases of any plan (R-348) ---------------------------------------------------------

def _hm(segundos: Any) -> str:
    return f"{int(segundos) // 3600}:{int(segundos) % 3600 // 60:02d}"


def _coma(x: Any) -> str:
    return f"{float(x):g}".replace(".", ",")


def _texto_semana(s: dict) -> str:
    """«15/3–21/3 · prev. ~5:00 · 45 km · tirada»: a week as its card says it."""
    partes = [f"{_dm(s['desde'])}–{_dm(s['hasta'])}"]
    partes += [f"prev. ~{_hm(s['previsto_s'])}"] if s.get("previsto_s") is not None else []
    partes += [f"{_coma(s['previsto_km'])} km"] if s.get("previsto_km") is not None else []
    partes += [s["clave"]] if s.get("clave") else []
    return " · ".join(partes)


def _entero(valor: Any) -> int | None:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or float(valor) != int(valor):
        return None
    return int(valor)


def _cambios_semana(cambio: Any) -> dict[str, Any]:
    """What the coach says of a week: its days, its planned time (`campo`), its km (`cantidad`), its key sessions."""
    cambios: dict[str, Any] = {}
    if cambio.desde is not None:
        cambios["desde"] = cambio.desde.isoformat()
    if cambio.hasta is not None:
        cambios["hasta"] = cambio.hasta.isoformat()
    if _texto(cambio.campo):
        cambios["previsto"] = _texto(cambio.campo)
    if cambio.cantidad is not None:
        cambios["km"] = cambio.cantidad
    if _texto(cambio.texto):
        cambios["clave"] = _texto(cambio.texto)
    return cambios


def _mandadas(planes: Any, plan_id: int, semana: dict) -> list[dict]:
    """The sessions of that week sent to the watch (what removing it removes from Garmin, as the web does)."""
    return [s for s in planes.sesiones_garmin(plan_id, fecha_de(semana["desde"]), fecha_de(semana["hasta"]))
            if s["garmin_workout_id"] is not None or s["garmin_schedule_id"] is not None]


class _Semana(_Accion):
    """What the actions of a week share: it goes by its number in its plan."""

    @staticmethod
    def _dicha(cambio: Any, ctx: Contexto, peticion: Peticion) -> tuple[dict, int] | str:
        """(the plan, the number of the week said), or why not."""
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return plan
        n = _entero(cambio.valor)
        return (plan, n) if n is not None else "No sé qué semana del plan es: dime su número"

    @staticmethod
    def _la_semana(plan: dict, n: int) -> dict | None:
        return next((s for s in plan["semanas"] if s["n"] == n), None)


class AnadirSemana(_Semana):
    id = "plan_anadir_semana"
    linea = f"añadir una semana a un plan. {_SEMANA}; {_PLAN}."

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        dicha = self._dicha(cambio, ctx, peticion)
        if isinstance(dicha, str):
            return no(dicha)
        plan, n = dicha
        return self.rehacer({"plan_id": plan["id"], "n": n, "cambios": _cambios_semana(cambio)}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        n, cambios = int(parametros["n"]), dict(parametros.get("cambios") or {})
        if self._la_semana(plan, n) is not None:
            return no(f"Ya hay una semana {n} en el plan {plan['nombre']}")
        try:
            nueva = ctx.planes.semana_propuesta(plan["id"], None, {**cambios, "n": n})
        except (ValueError, LookupError) as exc:
            return no(str(exc) or f"El plan {plan['nombre']} no tiene semana {n}")
        despues = _texto_semana(nueva)
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a añadir en el plan la semana {n}: {despues}", despues=despues,
                       donde=_en_fitness(plan))

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes, plan_id, n = self._planes(ctx), int(parametros["plan_id"]), int(parametros["n"])
        try:
            planes.anadir_semana(plan_id, {**(parametros.get("cambios") or {}), "n": n})
        except (ValueError, LookupError) as exc:
            raise NoValida(f"No se ha podido: {exc}") from None
        return f"la semana {n} está en tu plan"


class CambiarSemana(_Semana):
    id = "plan_cambiar_semana"
    linea = ("cambiar una semana de un plan: sus días, su tiempo previsto, sus km previstos o sus "
             f"sesiones clave; solo lo que cambia, lo demás null. {_SEMANA}; {_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        dicha = self._dicha(cambio, ctx, peticion)
        if isinstance(dicha, str):
            return no(dicha)
        plan, n = dicha
        cambios = _cambios_semana(cambio)
        if not cambios:
            return no(f"No sé qué quieres cambiar de la semana {n}")
        return self.rehacer({"plan_id": plan["id"], "n": n, "cambios": cambios}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        n, cambios = int(parametros["n"]), dict(parametros.get("cambios") or {})
        actual = self._la_semana(plan, n)
        if actual is None:
            return no(f"El plan {plan['nombre']} no tiene semana {n}")
        try:
            nueva = ctx.planes.semana_propuesta(plan["id"], n, cambios)
        except (ValueError, LookupError) as exc:
            return no(str(exc) or f"El plan {plan['nombre']} no tiene semana {n}")
        antes, despues = _texto_semana(actual), _texto_semana(nueva)
        if antes == despues and (nueva["clave"] or "") == (actual.get("clave") or ""):
            return no(f"La semana {n} ya es así")
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a cambiar en el plan la semana {n}: {antes} → {despues}", antes=antes,
                       despues=despues, donde=_en_fitness(plan))

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes, plan_id, n = self._planes(ctx), int(parametros["plan_id"]), int(parametros["n"])
        try:
            planes.cambiar_semana(plan_id, n, dict(parametros.get("cambios") or {}))
        except (ValueError, LookupError) as exc:
            raise NoValida(f"No se ha podido: {exc}") from None
        return f"la semana {n} de tu plan ha cambiado"


class QuitarSemana(_Semana):
    id = "plan_quitar_semana"
    linea = ("quitar una semana de un plan con sus sesiones (las que están en su reloj se quitan "
             f"también de Garmin). valor: el número de la semana; {_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        dicha = self._dicha(cambio, ctx, peticion)
        if isinstance(dicha, str):
            return no(dicha)
        plan, n = dicha
        return self.rehacer({"plan_id": plan["id"], "n": n, "cambios": {}}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        n = int(parametros["n"])
        actual = self._la_semana(plan, n)
        if actual is None:
            return no(f"El plan {plan['nombre']} no tiene semana {n}")
        antes = _texto_semana(actual)
        avisos = []
        cuantas = ctx.planes.sesiones_de_semana(plan["id"], n)
        if cuantas:
            avisos.append(f"se van con ella {cuantas} {'sesión' if cuantas == 1 else 'sesiones'}")
        if _mandadas(ctx.planes, plan["id"], actual):
            avisos.append("las que están en tu reloj se quitan también de tu Garmin")
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a quitar del plan la semana {n}: {antes}", antes=antes, avisos=avisos,
                       donde=_en_fitness(plan))

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes, plan_id, n = self._planes(ctx), int(parametros["plan_id"]), int(parametros["n"])
        try:
            plan = planes.leer(plan_id)
            semana = self._la_semana(plan, n) if plan else None
            if semana is None:
                raise LookupError(n)
            fallos = [aviso for s in _mandadas(planes, plan_id, semana) if (aviso := _quitar_del_reloj(planes, s))]
            borradas = planes.borrar_semana(plan_id, n)
        except (ValueError, LookupError) as exc:
            raise NoValida(f"No se ha podido: {exc}") from None
        hecho = f"la semana {n} ya no está en tu plan" + (
            f" (se han ido con ella {borradas} {'sesión' if borradas == 1 else 'sesiones'})" if borradas else "")
        return ". ".join([hecho, *fallos])


def _la_fase(plan: dict, nombre: Any) -> dict | str:
    fases = plan.get("fases") or []
    buscado = normalizar(nombre) if isinstance(nombre, str) else ""
    if not buscado:
        return "No sé de qué fase hablas: dime su nombre"
    elegidas = [f for f in fases if normalizar(f["nombre"]) == buscado] or [
        f for f in fases if buscado in normalizar(f["nombre"])]
    if len(elegidas) != 1:
        return (f"El plan {plan['nombre']} no tiene ninguna fase «{nombre}»" if not elegidas
                else f"Hay varias fases que se llaman así en el plan {plan['nombre']}: dime cuál")
    return elegidas[0]


def _tramo_fase(valores: Any) -> tuple[int, int] | None:
    numeros = [_entero(v) for v in valores or []]
    if not numeros or None in numeros or len(numeros) > 2:
        return None
    return int(numeros[0]), int(numeros[-1])  # type: ignore[arg-type]


def _texto_fase(nombre: str, desde_n: int, hasta_n: int) -> str:
    return f"{nombre}: semanas {desde_n}-{hasta_n}" if desde_n != hasta_n else f"{nombre}: semana {desde_n}"


class _Fase(_Accion):
    """What the actions of a phase share: once in the plan, it goes by its id."""

    @staticmethod
    def _actual(parametros: dict, plan: dict) -> dict | str:
        """The phase of the card as it is now, or that it is gone."""
        actual = next((f for f in plan.get("fases") or [] if f["id"] == parametros["fase"]), None)
        return actual if actual is not None else f"La fase {parametros['era']} ya no está en el plan {plan['nombre']}"

    @staticmethod
    def _como_quedaria(parametros: dict, plan: dict, ctx: Contexto) -> str:
        """The phase as it would be, with the check of Fitness › Plan (`ValueError`), writing nothing."""
        return _texto_fase(*ctx.planes.fase_propuesta(plan["id"], parametros["nombre"], parametros["desde_n"],
                                                      parametros["hasta_n"], parametros.get("fase")))


class AnadirFase(_Fase):
    id = "plan_anadir_fase"
    linea = ("poner nombre a un tramo de semanas de un plan (p. ej. Base de la primera a la cuarta). "
             f"objeto: el nombre de la fase; valores: el número de su primera semana y el de la última; {_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        tramo = _tramo_fase(cambio.valores)
        nombre = _texto(cambio.objeto)
        if not nombre:
            return no("No sé cómo se llama la fase: dime su nombre")
        if tramo is None:
            return no("No sé qué semanas abarca la fase: dime la primera y la última")
        return self.rehacer({"plan_id": plan["id"], "nombre": nombre, "desde_n": tramo[0], "hasta_n": tramo[1]}, {},
                            ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        try:
            despues = self._como_quedaria(parametros, plan, ctx)
        except ValueError as exc:
            return no(str(exc))
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a añadir en el plan la fase {despues}", despues=despues, donde=_en_fitness(plan))

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes = self._planes(ctx)
        try:
            planes.anadir_fase(int(parametros["plan_id"]), parametros["nombre"], parametros["desde_n"],
                               parametros["hasta_n"])
        except (ValueError, LookupError) as exc:
            raise NoValida(f"No se ha podido: {exc}") from None
        return f"la fase {parametros['nombre']} está en tu plan"


class CambiarFase(_Fase):
    id = "plan_cambiar_fase"
    linea = ("cambiar el nombre o las semanas de una fase de un plan. objeto: el nombre que tiene; "
             "texto: su nombre nuevo, o null; valores: el número de su primera semana y el de la última, o null; "
             f"{_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        tramo = _tramo_fase(cambio.valores)
        fase = _la_fase(plan, cambio.objeto)
        if isinstance(fase, str):
            return no(fase)
        nuevo = _texto(cambio.texto) or fase["nombre"]
        desde_n, hasta_n = tramo if tramo is not None else (fase["desde_n"], fase["hasta_n"])
        if (nuevo, desde_n, hasta_n) == (fase["nombre"], fase["desde_n"], fase["hasta_n"]):
            return no(f"La fase {fase['nombre']} ya es así")
        return self.rehacer({"plan_id": plan["id"], "fase": fase["id"], "era": fase["nombre"], "nombre": nuevo,
                             "desde_n": desde_n, "hasta_n": hasta_n}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        actual = self._actual(parametros, plan)
        if isinstance(actual, str):
            return no(actual)
        antes = _texto_fase(actual["nombre"], actual["desde_n"], actual["hasta_n"])
        try:
            despues = self._como_quedaria(parametros, plan, ctx)
        except ValueError as exc:
            return no(str(exc))
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a cambiar en el plan la fase {antes} → {despues}", antes=antes, despues=despues,
                       donde=_en_fitness(plan))

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes = self._planes(ctx)
        try:
            planes.cambiar_fase(int(parametros["fase"]), parametros["nombre"], parametros["desde_n"],
                                parametros["hasta_n"])
        except (ValueError, LookupError) as exc:
            raise NoValida(f"No se ha podido: {exc}") from None
        return f"la fase {parametros['nombre']} ha cambiado"


class QuitarFase(_Fase):
    id = "plan_quitar_fase"
    linea = ("quitar una fase de un plan (sus semanas se quedan). objeto: el nombre de la fase; "
             f"{_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        fase = _la_fase(plan, cambio.objeto)
        if isinstance(fase, str):
            return no(fase)
        return self.rehacer({"plan_id": plan["id"], "fase": fase["id"], "era": fase["nombre"]}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        plan = self._leer(parametros, ctx)
        if plan is None:
            return no(SIN_PLAN)
        actual = self._actual(parametros, plan)
        if isinstance(actual, str):
            return no(actual)
        antes = _texto_fase(actual["nombre"], actual["desde_n"], actual["hasta_n"])
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a quitar del plan la fase {antes} (sus semanas se quedan)", antes=antes,
                       donde=_en_fitness(plan))

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes = self._planes(ctx)
        try:
            planes.borrar_fase(int(parametros["fase"]))
        except (ValueError, LookupError) as exc:
            raise NoValida(f"No se ha podido: {exc}") from None
        return f"la fase {parametros.get('era')} ya no está en tu plan; sus semanas se quedan"


# -- unit 115: the strategy of a race to the watch (R-353..R-357) ---------------------------------------------------

def _titulo_estrategia(carrera: str) -> str:
    return f"{carrera} · estrategia"


def _la_carrera(plan: dict, objeto: Any) -> dict | str:
    nombre = _texto(objeto)
    if not nombre:
        return "No sé de qué carrera del plan hablas: dime cuál"
    buscado = normalizar(nombre)
    carreras = [c for c in plan["carreras"] if normalizar(c["nombre"]) == buscado] or [
        c for c in plan["carreras"] if buscado in normalizar(c["nombre"])]
    if len(carreras) != 1:
        return "Esa carrera no está en tu plan" if not carreras else "Hay varias carreras con ese nombre en tu plan"
    return carreras[0]


def _la_de_estrategia(planes: Any, plan_id: int, fecha: str, titulo: str) -> dict | None:
    """The session of the strategy already in the plan that day (the one to replace), as `Planes.sesion` gives it."""
    ya = next((s for s in planes.sesiones_reloj(plan_id) if s["fecha"] == fecha and s["titulo"] == titulo), None)
    return planes.sesion(int(ya["id"])) if ya is not None else None


class EstrategiaAlReloj(_Accion):
    id = "estrategia_al_reloj"
    linea = ("mandar a su reloj Garmin la estrategia por tramos guardada en una carrera de un plan, "
             "como un entreno con un paso por tramo, guardado en el plan el día de la carrera (si ya la mandó, la "
             "sustituye); la app parte la estrategia y pone a cada paso el ritmo de su parte (un tramo por esfuerzo va "
             "sin ritmo). Si no tiene estrategia guardada, propón hacerla antes sobre su ruta. objeto: el nombre de la "
             "carrera; campo: cómo partirla, tramos (los de la estrategia, y si no lo dice), km o minutos; valor: cada "
             f"cuántos km o minutos, o null con tramos; {_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        plan = _plan(ctx, peticion, cambio)
        if isinstance(plan, str):
            return no(plan)
        carrera = _la_carrera(plan, cambio.objeto)
        if isinstance(carrera, str):
            return no(carrera)
        como = COMO.get(normalizar(_texto(cambio.campo) or "tramos"))
        if como is None:
            return no(f"No sé partirla «{cambio.campo}»: por los tramos de la estrategia, cada tantos km o cada tantos "
                      "minutos")
        cada = cambio.valor if como != "tramos" else None
        return self.rehacer({"plan_id": plan["id"], "carrera": carrera["nombre"], "como": como, "cada": cada}, {},
                            ctx, peticion)

    def _sesion(self, parametros: dict, ctx: Contexto, peticion: Peticion) -> tuple[dict, dict, dict] | str:
        """(the plan, the race, the session as it would be: titulo, fecha, bloques), or why not."""
        plan = self._leer(parametros, ctx)
        carrera = _carrera_de(plan, parametros)
        if plan is None or carrera is None:
            return "Esa carrera ya no está en tu plan"
        if not carrera.get("fecha"):
            return f"La carrera {carrera['nombre']} no tiene fecha en el plan: pónsela antes"
        if fecha_de(carrera["fecha"]) < peticion.fecha:
            return YA_PASO
        try:
            bloques = pasos(ctx.planes.estrategia(plan["id"], carrera["nombre"]), parametros["como"],
                            parametros["cada"])
        except EstrategiaMal as exc:
            return str(exc)
        return plan, carrera, {"titulo": _titulo_estrategia(carrera["nombre"]), "fecha": carrera["fecha"],
                               "bloques": bloques}

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        hecho = self._sesion(parametros, ctx, peticion)
        if isinstance(hecho, str):
            return no(hecho)
        plan, carrera, sesion = hecho
        try:
            al_reloj = lineas(sesion)
        except NoTraducible as exc:
            return no(f"No puedo mandarla a tu Garmin: {exc}")
        dia = fecha_de(sesion["fecha"])
        ya = _la_de_estrategia(ctx.planes, plan["id"], sesion["fecha"], sesion["titulo"])
        avisos = []
        if ya is not None:
            donde_ya = " y en tu Garmin" if ya["garmin_workout_id"] is not None else ""
            avisos.append(f"ya tienes «{ya['titulo']}» ese día: esta la sustituye en el plan{donde_ya}, queda una sola")
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a mandar a tu Garmin la estrategia de {carrera['nombre']}: {sesion['titulo']} "
                             f"({dia_corto(dia)}, {len(sesion['bloques'])} pasos)",
                       antes=texto_sesion(ya["titulo"], ya["bloques"]) if ya is not None else None,
                       despues=texto_sesion(sesion["titulo"], sesion["bloques"]), dia=dia,
                       donde=(f"en tu plan {plan['nombre']} el {dia_corto(dia)} y en tu Garmin Connect, programada ese "
                              "día: el reloj la coge al sincronizar"),
                       avisos=avisos, lineas=al_reloj)

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        planes = self._planes(ctx)
        hecho = self._sesion(parametros, ctx, Peticion(texto="", fecha=ctx.hoy()))
        if isinstance(hecho, str):
            raise NoValida(hecho)
        plan, carrera, sesion = hecho
        ya = _la_de_estrategia(planes, plan["id"], sesion["fecha"], sesion["titulo"])
        a_mandar = {**sesion, "garmin_workout_id": ya["garmin_workout_id"] if ya else None,
                    "garmin_schedule_id": ya["garmin_schedule_id"] if ya else None}
        try:  # Garmin first: if it fails, the plan is not touched (nothing half done)
            workout_id, schedule_id = mandar(
                a_mandar, planes.garmin,
                al_quitar=lambda: planes.marcar_garmin(ya["id"], None, None) if ya else None)
        except (GarminNoLlega, NoTraducible) as exc:
            raise NoValida(f"No ha llegado a tu Garmin: {exc}. No se ha guardado en el plan.") from None
        if ya is not None:  # replaced in its row: its `orden` stays (Google Calendar keeps it as the same session)
            planes.reescribir_sesion(int(ya["id"]), sesion["bloques"])
            ident = int(ya["id"])
        else:
            ident = planes.sesion_de_tarjeta(plan["id"], sesion["fecha"], sesion["titulo"], sesion["bloques"],
                                             clave=True)
        planes.marcar_garmin(ident, workout_id, schedule_id, datetime.now(),
                             texto_sesion(sesion["titulo"], sesion["bloques"]))
        dia = dia_corto(fecha_de(sesion["fecha"]))
        return (f"la estrategia de {carrera['nombre']} está en tu plan el {dia} («{sesion['titulo']}») y en tu Garmin: "
                "el reloj la coge al sincronizar")


# -- unit 132: evento_anadir, evento_cambiar, evento_quitar --------------------------------------------------------

DONDE_EVENTO = "en Fitness › Plan, en su día, y en tu calendario TriData"


def _partes_evento(texto: Any) -> tuple[str, str | None, str | None]:
    """«título | nota | carrera» -> (title, note or None, race or None): an empty part is not said."""
    trozos = [" ".join(t.split()) for t in texto.split(SEPARADOR)] if isinstance(texto, str) else []
    trozos += ["", "", ""]
    return trozos[0], trozos[1] or None, trozos[2] or None


def _linea_evento(e: dict) -> str:
    """«vie 30/10 · 15:45–16:55 · Vuelo · nota: asiento 12A · carrera: Maratón», what the card shows of an event."""
    partes = [dia_corto(fecha_de(e["fecha"])), eventos.texto(e)]
    if e.get("nota"):
        partes.append(f"nota: {e['nota']}")
    if e.get("carrera"):
        partes.append(f"carrera: {e['carrera']}")
    return " · ".join(partes)


def _carrera_dicha(ctx: Contexto, peticion: Peticion, cambio: Any, dicha: str) -> tuple[int, str] | str:
    """(plan id, the name of the race as the plan has it) of the race said, in the plan said or the one in course."""
    plan = _plan(ctx, peticion, cambio)
    if isinstance(plan, str):
        return plan
    buscado = normalizar(dicha)
    carreras = [c["nombre"] for c in plan["carreras"]]
    iguales = [c for c in carreras if normalizar(c) == buscado] or [c for c in carreras if buscado and buscado in
                                                                      normalizar(c)]
    if len(iguales) != 1:
        cuales = ", ".join(carreras) or "ninguna"
        return f"No sé qué carrera de tu plan {plan['nombre']} es «{dicha}» (tiene: {cuales})"
    return int(plan["id"]), iguales[0]


def _el_evento(cambio: Any, ctx: Contexto) -> dict | str:
    """The one event named in `objeto` (its id, or its title, on `dia` if said), or why not."""
    ruta = ctx.registro.db_path
    ident = _id_de(cambio.objeto)
    if ident is not None:
        e = eventos.evento(ruta, ident)
        return e if e is not None else f"No hay ningún evento #{ident}"
    todos = eventos.leer(ruta, cambio.dia, cambio.dia) if cambio.dia is not None else eventos.leer(ruta)
    buscado = normalizar(cambio.objeto) if isinstance(cambio.objeto, str) else ""
    elegidos = [e for e in todos if buscado and buscado in normalizar(e["titulo"])] if buscado else todos
    if cambio.dia is None and not buscado:
        return "Dime qué evento: su título o su id"
    if not elegidos:
        donde = f"el {dia_corto(cambio.dia)}" if cambio.dia is not None else "en tu plan"
        return f"No hay ningún evento «{cambio.objeto or ''}» {donde}".replace("«» ", "")
    if len(elegidos) > 1:
        cuales = ", ".join(f"#{e['id']} {_linea_evento(e)}" for e in elegidos)
        return f"Hay {len(elegidos)} eventos así: dime cuál por su id ({cuales})"
    return elegidos[0]


class _Evento(_Accion):
    """What the actions of an own event share. They go to the database of the app (`ctx.registro`), not to the plans."""

    @staticmethod
    def _nuevo(partes: tuple[str, str | None, str | None], dia: date | None, cambio: Any, ctx: Contexto,
               peticion: Peticion) -> dict[str, Any] | str:
        """What was said of the event (only that), as `eventos` takes it; or why its race is not known."""
        titulo, nota, carrera = partes
        nuevo: dict[str, Any] = {"titulo": titulo or None, "nota": nota, "inicio": cambio.hora, "fin": cambio.campo,
                                 "fecha": dia.isoformat() if dia is not None else None}
        if carrera:
            de_plan = _carrera_dicha(ctx, peticion, cambio, carrera)
            if isinstance(de_plan, str):
                return de_plan
            nuevo["plan_id"], nuevo["carrera"] = de_plan
        return {k: v for k, v in nuevo.items() if v is not None}


class AnadirEvento(_Evento):
    id = "evento_anadir"
    linea = ("apuntar un evento propio del atleta en un día (el viaje a una carrera: un bus, el "
             "embarque, un vuelo; lo que no es una sesión de entreno): sale en ese día de su plan y en su calendario "
             f"TriData. dia: el día; {_EVENTO}; {_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        if cambio.dia is None:
            return no("No sé qué día es el evento")
        partes = _partes_evento(cambio.texto)
        if not partes[0]:
            return no(eventos.SIN_TITULO)
        nuevo = self._nuevo(partes, cambio.dia, cambio, ctx, peticion)
        if isinstance(nuevo, str):
            return no(nuevo)
        return self.rehacer({"nuevo": nuevo}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        vacio = {"nota": "", "plan_id": None, "carrera": None, "inicio": None, "fin": None}
        try:
            limpio = eventos.comprobar(ctx.registro.db_path, {**vacio, **(parametros.get("nuevo") or {})})
        except ValueError as exc:
            return no(str(exc))
        dia = fecha_de(limpio["fecha"])
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a añadir un evento: {dia_corto(dia)} · {eventos.texto(limpio)}",
                       despues=_linea_evento(limpio), dia=dia, donde=DONDE_EVENTO)

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        ruta = ctx.registro.db_path
        limpio = eventos.comprobar(ruta, {"nota": "", **(parametros.get("nuevo") or {})})
        eventos.anadir(ruta, limpio, datetime.now())
        return f"el {dia_corto(fecha_de(limpio['fecha']))} tienes el evento «{eventos.texto(limpio)}»"


class CambiarEvento(_Evento):
    id = "evento_cambiar"
    linea = ("cambiar un evento propio del atleta: solo lo que cambia, lo demás null y se queda como "
             "estaba. objeto: su id tal como viene en \"eventos\" (con # delante) o su título; dia: el día que tiene, "
             f"o null; fecha: su día nuevo si lo cambia, o null; {_EVENTO}; {_PLAN}.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        elegido = _el_evento(cambio, ctx)
        if isinstance(elegido, str):
            return no(elegido)
        nuevo = self._nuevo(_partes_evento(cambio.texto), cambio.fecha, cambio, ctx, peticion)
        if isinstance(nuevo, str):
            return no(nuevo)
        return self.rehacer({"evento": elegido["id"], "nuevo": nuevo}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        ruta = ctx.registro.db_path
        actual = eventos.evento(ruta, parametros.get("evento"))
        if actual is None:
            return no(eventos.NO_ESTA)
        dicho = dict(parametros.get("nuevo") or {})
        if "inicio" in dicho and "fin" not in dicho and actual.get("inicio") and actual.get("fin"):
            dicho["fin"] = actual["fin"] if actual["fin"] > dicho["inicio"] else None
        try:
            limpio = eventos.comprobar(ruta, {**actual, **dicho})
        except ValueError as exc:
            return no(str(exc))
        antes, despues = _linea_evento(actual), _linea_evento(limpio)
        if despues == antes:
            return no("Eso ya es lo que dice el evento: no hay nada que cambiar")
        dia = fecha_de(limpio["fecha"])
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a cambiar el evento: {dia_corto(dia)} · {eventos.texto(limpio)}",
                       antes=antes, despues=despues, dia=dia, donde=DONDE_EVENTO)

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        ruta = ctx.registro.db_path
        actual = eventos.evento(ruta, parametros.get("evento"))
        if actual is None:
            raise TarjetaMal(eventos.NO_ESTA.lower())
        dicho = dict(parametros.get("nuevo") or {})
        if "inicio" in dicho and "fin" not in dicho and actual.get("fin"):
            dicho["fin"] = actual["fin"] if actual["fin"] > dicho["inicio"] else None
        nuevo = {**actual, **dicho}
        eventos.cambiar(ruta, actual["id"], nuevo)
        hecho = eventos.evento(ruta, actual["id"]) or nuevo
        return f"el {dia_corto(fecha_de(hecho['fecha']))} tienes el evento «{eventos.texto(hecho)}»"


class QuitarEvento(_Evento):
    id = "evento_quitar"
    linea = ("quitar un evento propio del atleta (se borra también de su calendario TriData). objeto: "
             "su id tal como viene en \"eventos\" (con # delante) o su título; dia: el día que tiene, o null.")

    def proponer(self, cambio: Any, ctx: Contexto, peticion: Peticion) -> dict:
        elegido = _el_evento(cambio, ctx)
        if isinstance(elegido, str):
            return no(elegido)
        return self.rehacer({"evento": elegido["id"]}, {}, ctx, peticion)

    def rehacer(self, parametros: dict, valores: dict, ctx: Contexto, peticion: Peticion) -> dict:
        actual = eventos.evento(ctx.registro.db_path, parametros.get("evento"))
        if actual is None:
            return no(eventos.NO_ESTA)
        antes = _linea_evento(actual)
        return tarjeta(accion=self.id, parametros=parametros, peticion=peticion,
                       texto=f"Voy a quitar el evento: {antes.split(' · nota: ')[0]}", antes=antes,
                       dia=fecha_de(actual["fecha"]), donde=DONDE_EVENTO)

    def aplicar(self, parametros: dict, ctx: Contexto) -> str:
        ruta = ctx.registro.db_path
        actual = eventos.evento(ruta, parametros.get("evento"))
        if actual is None:
            raise TarjetaMal(eventos.NO_ESTA.lower())
        eventos.quitar(ruta, actual["id"])
        return f"ya no tienes el evento «{eventos.texto(actual)}» del {dia_corto(fecha_de(actual['fecha']))}"


# -- the registry (unit 194) ------------------------------------------------------------------------------------------

# every action of the plan, in the order the coach reads them
REGISTRO: tuple[_Accion, ...] = (
    CambiarSesion(), AnadirSesion(), QuitarSesion(), NoHecha(), NombreCorto(),
    ObjetivoCarrera(), NotaDelPlan(),
    AnadirSemana(), CambiarSemana(), QuitarSemana(),
    AnadirFase(), CambiarFase(), QuitarFase(),
    MandarAGarmin(), EstrategiaAlReloj(),
    AbrirIncidencia(), AnadirVisita(), CerrarIncidencia(), NotaDelDia(),
    GuardarEstrategia(),
    AnadirEvento(), CambiarEvento(), QuitarEvento(),
)

ACCIONES = [Accion(a.id, a.linea, a.proponer, a.rehacer, a.aplicar) for a in REGISTRO]

__all__ = ["ACCIONES", "OFRECER_RELOJ", "dia_corto", "plan_dicho", "tarjeta_garmin"]
