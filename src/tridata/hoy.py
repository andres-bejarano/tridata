"""«Hoy de un vistazo» (unit 030, REC-18 of `ver-dia-movil`): what the cards Entreno and «Cómo llegas» read.

Read only: nothing here writes. Every Garmin datum of «Cómo llegas» carries its state (G-47, never an invented 0):

- `ok`: it is there;
- `no_ha_llegado`: Garmin has not given it yet (no row, or a row without that value);
- `incompleto`: today's daily totals were cached by Garmin half-done (the rule of `exporters.py`: the day's steps
  or calories are lower than what its activities alone add up), so the resting HR of that day is not final.

Unit 102 (REC-46, R-289): `zapatillas`, the shoes Hoy warns of (50 km or less to their cap, or past it); none, none.
Unit 103 (REC-47, R-294): and after them, the runs of Garmin without a shoe, each with its question.
Unit 106 (REC-50, R-308): and the line of each run of today and yesterday with its shoe, to change it.

Unit 120 (REC-61, R-371, R-373..R-375): «Hoy completa». `frase_kcal`, the kcal of the food said in positive («A 640
kcal del objetivo», «120 kcal por encima del objetivo»); `semana`, this Monday-to-Sunday week by sport (swimming and
running in km, bike in hours, gym in sessions, `plan/semanas.py::hecho`) with how many sessions of each sport the plan
in course foresaw that week (by the sport saved in each session or, without one, by its title, as Google Calendar
reads it; a «Descanso» is not a session); `proxima_carrera`, the first race of the plan in course from today on, with
the days left and its objective; and `peso`, the last weight with the change of its 7-day mean against 14 days before.
Unit 160 (REC-85, R-496, R-497): those two say one line each («Maratón de Valencia · en 23 días», «−0,6 en 14 días»),
without the objective in the text nor the series of the weight.

Unit 157 (REC-79, R-461, R-469): the training of today and the load leave out the commutes by bike
(`movimiento.de_entreno`); each ride outdoors of the training carries its `clase` and whether Andrés may change it
(`corregible`), for «Fue desplazamiento».
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any

from .exporters import MarkdownExporter
from .metrics import LimitesDelDia, compute_pmc, daily_tss, pmc_hasta
from .movimiento import clasificar, de_entreno
from .storage import DataStore
from .sync import ALL_SPORT_TYPES, CYCLING_TYPES, GYM_TYPES, RUNNING_TYPES, SWIMMING_TYPES, _cuando
from .zapatillas import Zapatillas, aviso_hoy, contar_sin_cortar

if TYPE_CHECKING:  # only for the types: `plan` imports this module (plan/semanas.py, `_deporte`)
    from .nutricion.peso import RegistroPeso
    from .plan import Planes

OK, NO_HA_LLEGADO, INCOMPLETO = "ok", "no_ha_llegado", "incompleto"
NOCHES_MEDIA_HRV = 7
DEPORTES = ((RUNNING_TYPES, "Carrera"), (CYCLING_TYPES, "Bici"), (SWIMMING_TYPES, "Natación"), (GYM_TYPES, "Fuerza"))


def _por_dia(filas: list[dict], clave: str) -> dict[str, dict]:
    return {f[clave]: f for f in filas if f.get(clave)}


def _sueno(noches: dict[str, dict], dia: date) -> dict[str, Any]:
    """Last night's sleep: the record of `dia` (Garmin dates a night by the morning it ends)."""
    s = noches.get(dia.isoformat()) or {}
    segundos = s.get("total_sleep_seconds")
    if not segundos:
        return {"estado": NO_HA_LLEGADO, "segundos": None, "puntuacion": None}
    return {"estado": OK, "segundos": round(segundos), "puntuacion": s.get("sleep_score") or None}


def _hrv(noches: dict[str, dict], dia: date) -> dict[str, Any]:
    """Last night's HRV and the mean of the nights there are among the 7 that end last night."""
    valores = [(noches.get((dia - timedelta(days=i)).isoformat()) or {}).get("last_night_avg")
               for i in range(NOCHES_MEDIA_HRV)]
    hay = [v for v in valores if v]
    media = round(sum(hay) / len(hay), 1) if hay else None
    if not valores[0]:
        return {"estado": NO_HA_LLEGADO, "valor": None, "media_7d": media}
    return {"estado": OK, "valor": valores[0], "media_7d": media}


def dia_a_medias(stats: dict, actividades: list[dict]) -> bool:
    """The rule of `exporters.py` (MarkdownExporter._render_daily_stats): the day's steps are fewer than the runs
    alone estimate, or its calories fewer than the exercise alone: Garmin cached it before finishing it."""
    suma = MarkdownExporter._daily_activity_aggregates(actividades).get(stats.get("stat_date") or "", {})
    pasos, kcal = stats.get("steps"), stats.get("total_calories")
    corriendo, ejercicio = round(suma.get("running_steps_est") or 0), suma.get("exercise_calories") or 0
    return bool((pasos is not None and corriendo and corriendo > pasos)
                or (kcal is not None and ejercicio and ejercicio > kcal))


def _pulso(store: DataStore, dia: date, actividades: list[dict]) -> dict[str, Any]:
    stats = store.daily_stats_on(dia) or {}
    valor = stats.get("resting_hr")
    if not valor:
        return {"estado": NO_HA_LLEGADO, "valor": None}
    return {"estado": INCOMPLETO if dia_a_medias(stats, actividades) else OK, "valor": valor}


def _frescura(store: DataStore, dia: date, limites: LimitesDelDia | None = None) -> dict[str, Any]:
    """TSB of `dia` with `metrics.compute_pmc` over the whole history (the EMAs need it), carried over the rest days
    up to `dia` (`metrics.pmc_hasta`, the same as Fitness and the MCP). Unit 031: each day with the HR in force that
    day (`limites`, from Ajustes)."""
    actividades = de_entreno(store, store.get_activities_with_laps(ALL_SPORT_TYPES))  # unit 157 (R-469)
    serie = pmc_hasta(compute_pmc(daily_tss(actividades, limites)), dia)
    if not serie:
        return {"estado": NO_HA_LLEGADO, "valor": None}
    return {"estado": OK, "valor": round(serie[-1]["tsb"], 1)}


def como_llegas(store: DataStore, dia: date, limites: LimitesDelDia | None = None) -> dict[str, dict[str, Any]]:
    """`{sueno, pulso_reposo, hrv, frescura}` of `dia`, each with its `estado` (R-97, R-102); unit 031: the TSB with
    the HR of each day (`limites`)."""
    datos = store.export_all()
    actividades = store.activities_between(dia, dia)
    return {
        "sueno": _sueno(_por_dia(datos["sleep"], "sleep_date"), dia),
        "pulso_reposo": _pulso(store, dia, actividades),
        "hrv": _hrv(_por_dia(datos["hrv"], "hrv_date"), dia),
        "frescura": _frescura(store, dia, limites),
    }


def _deporte(tipo: str | None) -> str:
    for tipos, nombre in DEPORTES:
        if tipo in tipos:
            return nombre
    return (tipo or "entreno").replace("_", " ").capitalize()


def entrenos_del_dia(store: DataStore, dia: date) -> tuple[list[dict], dict[str, dict[str, Any]]]:
    """Unit 157: the activities of `dia` that are training (the commutes out) and the class of its bikes."""
    actividades = store.activities_between(dia, dia)
    clases = clasificar(store, actividades)
    return de_entreno(store, actividades, clases), clases


def entreno(store: DataStore, dia: date) -> list[dict[str, Any]]:
    """The activities of `dia` that are training, oldest first: sport, minutes and kcal (None when Garmin gave none,
    never 0). Unit 157: a bike with its `clase` and `corregible` (none for the other sports)."""
    actividades, clases = entrenos_del_dia(store, dia)
    salida = []
    for a in actividades:
        fila = {"actividad_id": a.get("activity_id"), "nombre": a.get("name") or _deporte(a.get("activity_type")),
                "deporte": _deporte(a.get("activity_type")),
                "minutos": round(float(a.get("duration_seconds") or 0) / 60), "kcal": a.get("calories") or None}
        clase = clases.get(str(a.get("activity_id")))
        if clase is not None:
            fila.update(clase=clase["clase"], corregible=clase["corregible"])
        salida.append(fila)
    return salida


def texto_sync(ok_en: str | None, ahora: datetime) -> str:
    """R-99: «Garmin: sincronizado a las 9:05» (another day: «el martes 20 a las 8:01»), or that there is none."""
    if not ok_en:
        return "Garmin: aún no se ha sincronizado"
    momento = datetime.fromisoformat(ok_en)
    hora = f"{momento.hour}:{momento.minute:02d}"
    if momento.date() == ahora.date():
        return f"Garmin: sincronizado a las {hora}"
    dia = _cuando(momento, ahora).rsplit(" a las ", 1)[0]
    return f"Garmin: sincronizado {dia} a las {hora}"


def zapatillas(repo: Zapatillas, dia: date) -> list[dict[str, Any]]:
    """Unit 102 (R-289, C-366, C-367): «Meta Speed Sky Tokyo 350 de 400 km, toca cambiarla pronto» for each shoe with
    50 km or less to its cap (or past it); [] when none, and Hoy shows nothing of shoes.

    Unit 103 (R3, C-375): the new runs of Garmin counted first, and after the warnings one question per run without a
    shoe, `{"pregunta": True, activity_id, fecha, km, texto, opciones}` («¿Con qué zapatilla corriste el 26/11 (8,1
    km)?», a button per shoe here in use). Both go in the box `.aviso-zapatillas`, never a `.tarjeta-hoy`.

    Unit 106 (R6, R-308, S-104): between them, one line per counted run of today or yesterday, `{"carrera": True,
    activity_id, texto, boton, opciones, …}` («25/11: 12,4 km con SonicBlast» · «Cambiar», or «… · Sin zapatilla» ·
    «Elegir»); a run that is a line is not asked again (the older ones still are)."""
    contar_sin_cortar(repo)
    recientes = repo.recientes(dia)
    en_linea = {r["activity_id"] for r in recientes}
    return [*aviso_hoy(repo.lista(dia)), *({**r, "carrera": True} for r in recientes),
            *({**p, "pregunta": True} for p in repo.pendientes(dia) if p["activity_id"] not in en_linea)]


# -- unit 120 (REC-61): «Hoy completa» ----------------------------------------------------------------------------------

DIAS_TENDENCIA_PESO = 14  # R-375: the 7-day mean of today against the one of 14 days before
_SEMANA = (("natacion", "Natación"), ("bici", "Bici"), ("carrera", "Carrera"), ("gimnasio", "Gimnasio"))
_CLAVE_SESION = {"carrera": "carrera", "bici": "bici", "natacion": "natacion", "fuerza": "gimnasio"}
_DESCANSO = re.compile(r"\bdescanso\b")


def _miles(n: float) -> str:
    """«1.040»: a whole number with the thousands point always (es-ES), never «−0»."""
    return f"{abs(round(n)):,}".replace(",", ".")


def _coma(n: float, decimales: int = 1) -> str:
    """«2,4», and «24» when it is whole."""
    texto = f"{round(n, decimales):.{decimales}f}".replace(".", ",")
    return texto[:-(decimales + 1)] if texto.endswith("," + "0" * decimales) else texto


def frase_kcal(queda_kcal: float) -> dict[str, Any]:
    """R-371 (C-470, C-471): what is left to the objective said in positive. Short of it, «A 640 kcal del objetivo»;
    past it, «120 kcal por encima del objetivo». `antes`, `cifra` and `despues` are the three pieces the screen paints
    (the figure in big); `texto`, the whole sentence."""
    encima = round(queda_kcal) < 0
    antes, cifra = ("" if encima else "A"), _miles(queda_kcal)
    despues = "kcal por encima del objetivo" if encima else "kcal del objetivo"
    return {"antes": antes, "cifra": cifra, "despues": despues,
            "texto": " ".join(t for t in (antes, cifra, despues) if t), "encima": encima}


def _horas(segundos: float) -> str:
    """«3 h 10», «45 min»."""
    minutos = round(segundos / 60)
    if minutos < 60:
        return f"{minutos} min"
    return f"{minutos // 60} h {minutos % 60:02d}" if minutos % 60 else f"{minutos // 60} h"


def _deporte_sesion(sesion: dict[str, Any]) -> str | None:
    """The sport of a session of the plan (R-373): the one saved in it (unit 113) or, without one, its title as the
    calendar reads it (`calendario/sincronizar.py`); None for a rest day."""
    from .calendario.sincronizar import _DEPORTES, _icono, _plano

    guardado = sesion.get("deporte")
    if guardado == "descanso":  # unit 171 (G-98): the type chosen, whatever its title says («Rest» in Hoy)
        return None
    if guardado in _CLAVE_SESION:
        return _CLAVE_SESION[guardado]
    titulo = str(sesion.get("titulo") or "")
    if _DESCANSO.search(_plano(titulo)):
        return None
    icono = _icono(titulo)
    return next((_CLAVE_SESION[clave] for _, ico, clave in _DEPORTES if ico == icono), "carrera")


def _previstas(planes: Planes | None, lunes: date, domingo: date, hoy: date) -> dict[str, int]:
    """How many sessions of each sport the plan in course has from `lunes` to `domingo`."""
    ident = planes.en_curso(hoy) if planes is not None else None
    if planes is None or ident is None:
        return {}
    cuenta: dict[str, int] = {}
    for sesion in planes.sesiones_garmin(ident, lunes, domingo):
        clave = _deporte_sesion(sesion)
        if clave is not None:
            cuenta[clave] = cuenta.get(clave, 0) + 1
    return cuenta


def semana(store: DataStore | None, planes: Planes | None, hoy: date, lunes: date | None = None) -> dict[str, Any]:
    """R-373 (C-473): this Monday-to-Sunday week by sport — `{lunes, domingo, deportes, sesiones}`. Each sport
    `{clave, nombre, sesiones, km, segundos, texto, previstas}`: swimming and running say km, bike hours, gym sessions;
    `previstas` is how many sessions of it the plan in course has this week (None without any). `sesiones` is
    `{hechas, previstas}` of the four sports when the plan foresees any this week, else None. Unit 180 (R-568): the
    same count for the week of `lunes` (by default, today's), so the week before says its times as this one."""
    from .plan.semanas import hecho

    lunes = lunes or hoy - timedelta(days=hoy.weekday())
    domingo = lunes + timedelta(days=6)
    h = hecho(store, lunes, domingo, hoy) or {}
    previstas = _previstas(planes, lunes, domingo, hoy)
    deportes: list[dict[str, Any]] = []
    for clave, nombre in _SEMANA:
        d: dict[str, Any] = h.get(clave) or {"n": 0, "segundos": 0}
        metros = float(d.get("km") or 0) * 1000 if clave == "carrera" else float(d.get("distancia_m") or 0)
        km = round(metros / 1000, 1)
        n = int(d.get("n") or 0)
        texto = {"natacion": f"{_coma(km)} km", "carrera": f"{_coma(km)} km", "bici": _horas(d.get("segundos") or 0),
                 "gimnasio": f"{n} {'sesión' if n == 1 else 'sesiones'}"}[clave]
        deportes.append({"clave": clave, "nombre": nombre, "sesiones": n, "km": km, "segundos": d.get("segundos") or 0,
                         "texto": texto, "previstas": previstas.get(clave) or None})
    sesiones = ({"hechas": sum(int(d["sesiones"]) for d in deportes), "previstas": sum(previstas.values())}
                if previstas else None)
    return {"lunes": lunes.isoformat(), "domingo": domingo.isoformat(), "deportes": deportes, "sesiones": sesiones}


def proxima_carrera(planes: Planes | None, hoy: date) -> dict[str, Any] | None:
    """R-374 (C-474), unit 160 (R-496, C-622, C-623): the first race of the plan in course from today on, in one line
    «Maratón de Valencia · en 23 días» (tomorrow «· mañana», today «· hoy»; no objective in it); None without a plan in
    course or without races ahead (or today's, already done)."""
    from .plan import HECHA

    ident = planes.en_curso(hoy) if planes is not None else None
    plan = planes.leer(ident) if planes is not None and ident is not None else None
    if not plan:
        return None
    por_delante = sorted((c for c in plan["carreras"] if c.get("fecha") and c["fecha"] >= hoy.isoformat()
                          and not c.get("resultado") and not str(c.get("estado") or "").startswith(HECHA)),
                         key=lambda c: c["fecha"])
    if not por_delante:
        return None
    c = por_delante[0]
    dias = (date.fromisoformat(c["fecha"]) - hoy).days
    cuando = "hoy" if dias == 0 else ("mañana" if dias == 1 else f"en {dias} días")
    return {"nombre": c["nombre"], "fecha": c["fecha"], "dias": dias, "objetivo": c.get("objetivo") or None,
            "texto": f"{c['nombre']} · {cuando}"}


def peso(pesos: RegistroPeso | None, hoy: date) -> dict[str, Any] | None:
    """R-375 (C-475), unit 160 (R-497, C-624, C-625): the last weight up to today and the change of its 7-day mean
    against 14 days before, «−0,6 en 14 días» (`texto`, without «kg»: the line says «78,4 kg · −0,6 en 14 días»);
    without both means, `texto` None (the line says «último, 12 dic»). No series: the line has no chart. None without
    any weight."""
    from .nutricion.peso import media_7_dias

    ultimo = pesos.ultimo_hasta(hoy) if pesos is not None else None
    if pesos is None or not ultimo:
        return None
    lista = pesos.entre(hoy - timedelta(days=DIAS_TENDENCIA_PESO + 6), hoy)
    ahora, antes = media_7_dias(lista, hoy), media_7_dias(lista, hoy - timedelta(days=DIAS_TENDENCIA_PESO))
    cambio = round(ahora.kg - antes.kg, 1) if ahora and antes else None
    texto = None
    if cambio is not None:
        signo = "+" if cambio > 0 else ("−" if cambio < 0 else "")
        texto = f"{signo}{abs(cambio):.1f}".replace(".", ",") + f" en {DIAS_TENDENCIA_PESO} días"
    return {"kg": float(ultimo["kg"]), "dia": str(ultimo["dia"])[:10], "cambio_kg": cambio, "texto": texto}
