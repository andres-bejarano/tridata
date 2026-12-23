"""The routes of the foods of a day (/api/alimento…), mounted by `crear_app`.

    POST /api/alimento            add a food by hand (no AI, no interpretation); body with `dia`; unit 019:
                                  or chosen from the saved ones (`guardado`, see below)
    POST /api/alimento/N          change a saved food (name, quantity, unit, kcal; `dia` optional
                                  moves it, with the planned/eaten rule); unit 074: or into one chosen
                                  from the saved ones (`guardado`, see below), same row and section
    POST /api/alimento/N/borrar   delete a saved food; only with {"confirmado": true} (R-11)
    POST /api/alimento/N/comido   mark a planned food as eaten (today or a past day only)
    POST /api/alimento/N/duplicar unit 131 (R-402, C-506): a copy of the food with ALL its fields (name, quantity, unit,
                                  kcal, macros, origin, provisional, estimated, dessert, state) on the same day and in
                                  the same section; it adds up to the day as any food. The answer's `alimento` carries
                                  `copia_de` (the original's id), only so the screen can put the copy right under it
    POST /api/alimento/N/postre   unit 112 (R-343, S-116): {"postre": true|false} marks (or unmarks) it as dessert; only
                                  the mark changes (its section, kcal and state stay). Anything but true or false is a
                                  422 and nothing changes

Unit 013 (R-8): a food without a quantity but with kcal counts («kcal a mano»); only one with neither is
pending. A food sent with estimated kcal and no quantity loses those kcal, so an estimate never passes for
hand-written kcal.

Unit 011: a food that comes from a saved recipe or fixed food keeps `origen` («de tu receta …») and `provisional`
in its row, and /api/dia shows them.

Unit 019 (R-93, R-57): a food of /api/alimento or /api/alimento/N (unit 074) chosen from the saved ones carries
`guardado: {"tipo": "receta"|"fijo", "id": N}` with its `cantidad` and `unidad` ("g", "unidad", or "receta" for a
fraction of a recipe). It goes through `Recetario.para_apuntar` before anything else: its name,
quantity, unit, kcal, origin and provisional are the server's (never the page's kcal), not estimated nor doubtful;
its day stays (and, in a change, its row and section).
Gone is 422 «"…" ya no está guardado», one that cannot be worked out is 422 with why, a malformed one is 400, and
nothing is saved. A `guardado` that is not an object is not a choice and is ignored as before.

Unit 112 (R-341): `guardado` may also be {"tipo": "variante", "id": N}, a variant of a recipe, only by grams: the food
is «Receta · variante» with ITS kcal/100 g. A food may carry `postre` (true or false) when it is added.

Every /api/alimento route answers {"alimento": ..., "dia": ...}, where `dia` is the day the food
was in BEFORE the action (the screen being looked at; for an added food, its day).
404 if the food does not exist, 400 malformed data, 422 a business rule.

Unit 191: moved here from `web/app.py`.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..nutricion import Alimento, Recetario
from ..nutricion.recetas import ErrorDatos, _numero
from .comun import cuerpo as _cuerpo, error as _error
from .pantalla import Pantalla

NO_ESTA = "Ese alimento ya no está apuntado."


class NoSeGuarda(Exception):
    """Unit 019: a chosen saved thing that cannot be logged; `estado` 400 (malformed) or 422, and why."""

    def __init__(self, mensaje: str, estado: int) -> None:
        super().__init__(mensaje)
        self.estado = estado


def _con_lo_guardado(recetario: Recetario, crudo: Any) -> Any:
    """Unit 019 (R-93, R-57): a food chosen from the saved ones with the server's kcal, origin and name.

    Unit 098 (R-271): and its macros for that quantity (`para_apuntar`; none if what is saved has none).
    Anything without `guardado` as an object goes back as it came. Raises `NoSeGuarda`.
    """
    if not isinstance(crudo, dict) or not isinstance(crudo.get("guardado"), dict):
        return crudo
    elegido = crudo["guardado"]
    tipo, ident = elegido.get("tipo"), elegido.get("id")
    nombre = crudo.get("nombre") if isinstance(crudo.get("nombre"), str) and crudo["nombre"].strip() else "lo elegido"
    try:
        if tipo not in ("receta", "fijo", "variante") or isinstance(ident, bool) or not isinstance(ident, int):
            raise ErrorDatos(f"«{nombre}» no es una receta, una variante ni un ingrediente guardado")
        unidad = crudo.get("unidad")
        if unidad is not None and not isinstance(unidad, str):
            raise ErrorDatos(f"{nombre}: unidad no válida")
        datos = recetario.para_apuntar(tipo, ident, _numero(crudo, "cantidad", f"{nombre}: cantidad"), unidad or None)
    except KeyError:
        raise NoSeGuarda(f"«{nombre}» ya no está guardado: no se ha guardado nada.", 422) from None
    except ErrorDatos as exc:
        raise NoSeGuarda(f"{exc}: no se ha guardado nada.", 400) from None
    except ValueError as exc:
        raise NoSeGuarda(f"«{nombre}»: {exc}; no se ha guardado nada.", 422) from None
    return {**crudo, **datos, "estimado": False, "dudoso": False, "supuestos": []}


def _sin_estimacion_suelta(alimento: dict) -> dict:
    """R-8 (unit 013): estimated kcal without a quantity are not kcal by hand: the food stays pending."""
    if alimento.get("cantidad") is None and alimento.get("estimado") and alimento.get("kcal") is not None:
        return {**alimento, "kcal": None}
    return alimento


def rutas(pantalla: Pantalla) -> list[Route]:
    registro, recetario, hoy = pantalla.registro, pantalla.recetario, pantalla.hoy

    async def anadir(request: Request) -> Response:
        try:  # unit 019: chosen from the saved ones, the kcal are the server's
            cuerpo = _con_lo_guardado(recetario, await _cuerpo(request) or {})
        except NoSeGuarda as exc:
            return _error(str(exc), exc.estado)
        # unit 028 (R6): estimated kcal without a quantity do not count here either (R-8); it looks at the
        # `estimado` that came, before it is set to False
        cuerpo = _sin_estimacion_suelta(cuerpo)
        try:
            alimento = Alimento.desde_dict({**cuerpo, "estimado": False, "dudoso": False, "supuestos": []})
        except ValueError as exc:
            return _error(str(exc), 400)
        try:
            anadido = registro.anadir(alimento, hoy=hoy())
        except ValueError as exc:
            return _error(str(exc), 422)
        return JSONResponse({"alimento": anadido, "dia": pantalla.dia(alimento.dia)})

    async def cambiar(request: Request) -> Response:
        cuerpo = await _cuerpo(request) or {}
        # unit 074 (R-213): a saved recipe or ingredient chosen on the change card, worked out as in the add
        de_lo_guardado = isinstance(cuerpo, dict) and isinstance(cuerpo.get("guardado"), dict)
        try:
            cuerpo = _con_lo_guardado(recetario, cuerpo)
        except NoSeGuarda as exc:
            return _error(str(exc), exc.estado)
        try:
            Alimento.desde_dict({**cuerpo, "dia": cuerpo.get("dia") or hoy().isoformat()})
        except ValueError as exc:
            return _error(str(exc), 400)
        try:
            origen = registro.alimento(request.path_params["id"])
            cambiado = registro.cambiar(request.path_params["id"], cuerpo, hoy=hoy(), de_lo_guardado=de_lo_guardado)
        except KeyError:
            return _error(NO_ESTA, 404)
        except ValueError as exc:
            return _error(str(exc), 422)
        return JSONResponse({"alimento": cambiado, "dia": pantalla.dia(date.fromisoformat(origen["dia"]))})

    async def borrar(request: Request) -> Response:
        if (await _cuerpo(request) or {}).get("confirmado") is not True:
            return _error("Hay que confirmar antes de borrar: no se ha borrado nada.", 400)
        try:
            borrado = registro.borrar(request.path_params["id"])
        except KeyError:
            return _error(NO_ESTA, 404)
        return JSONResponse({"alimento": borrado, "dia": pantalla.dia(date.fromisoformat(borrado["dia"]))})

    async def comido(request: Request) -> Response:
        try:
            marcado = registro.marcar_comido(request.path_params["id"], hoy=hoy())
        except KeyError:
            return _error(NO_ESTA, 404)
        except ValueError as exc:
            return _error(str(exc), 422)
        return JSONResponse({"alimento": marcado, "dia": pantalla.dia(date.fromisoformat(marcado["dia"]))})

    async def seccion(request: Request) -> Response:
        """Unit 035 (R-123, G-52): only the section of a food changes; the day goes back recomputed."""
        cuerpo = await _cuerpo(request)
        if cuerpo is None or "seccion" not in cuerpo:
            return _error("No se ha cambiado nada: falta la sección a la que va el alimento.", 422)
        try:
            movido = registro.mover_seccion(request.path_params["id"], cuerpo["seccion"])
        except KeyError:
            return _error(f"No se ha cambiado nada: {NO_ESTA[0].lower()}{NO_ESTA[1:]}", 404)
        except ValueError as exc:
            return _error(f"No se ha cambiado nada: {exc}.", 422)
        return JSONResponse({"alimento": movido, "dia": pantalla.dia(date.fromisoformat(movido["dia"]))})

    def _duplicar(alimento_id: int) -> dict:
        """Unit 131 (R-402, C-506): the copy, saved as any confirmed food in its section; the state is the original's
        (a planned food stays planned: `guardar` decides it by its day against the «today» it is given)."""
        o = registro.alimento(alimento_id)
        dia = date.fromisoformat(o["dia"])
        copia = Alimento(nombre=o["nombre"], dia=dia, cantidad=o["cantidad"], unidad=o["unidad"], kcal=o["kcal"],
                         proteina_g=o["proteina_g"], hidratos_g=o["hidratos_g"], grasa_g=o["grasa_g"],
                         estimado=o["estimado"], supuestos=list(o["supuestos"]), origen=o["origen"],
                         provisional=o["provisional"], postre=o["postre"])
        como_si_hoy = dia - timedelta(days=1) if o["estado"] == "planeado" else dia
        (guardada,) = registro.guardar([copia], hoy=como_si_hoy, texto=f"copia de {o['nombre']}", sin_cambios=True,
                                       seccion=o["seccion"])
        return {"alimento": {**guardada, "copia_de": o["id"]}, "dia": pantalla.dia(dia)}

    async def duplicar(request: Request) -> Response:
        try:
            return JSONResponse(await run_in_threadpool(_duplicar, request.path_params["id"]))
        except KeyError:
            return _error(f"No se ha duplicado nada: {NO_ESTA[0].lower()}{NO_ESTA[1:]}", 404)
        except ValueError as exc:
            return _error(f"No se ha duplicado nada: {exc}.", 422)

    async def postre(request: Request) -> Response:
        """Unit 112 (R-343, S-116): only the mark of dessert of a food changes; the day goes back recomputed."""
        cuerpo = await _cuerpo(request)
        if cuerpo is None or "postre" not in cuerpo:
            return _error("No se ha cambiado nada: falta si es postre (true o false).", 422)
        try:
            marcado = registro.marcar_postre(request.path_params["id"], cuerpo["postre"])
        except KeyError:
            return _error(f"No se ha cambiado nada: {NO_ESTA[0].lower()}{NO_ESTA[1:]}", 404)
        except ValueError as exc:
            return _error(f"No se ha cambiado nada: {exc}.", 422)
        return JSONResponse({"alimento": marcado, "dia": pantalla.dia(date.fromisoformat(marcado["dia"]))})

    return [
        Route("/api/alimento", anadir, methods=["POST"]),
        Route("/api/alimento/{id:int}", cambiar, methods=["POST"]),
        Route("/api/alimento/{id:int}/borrar", borrar, methods=["POST"]),
        Route("/api/alimento/{id:int}/comido", comido, methods=["POST"]),
        Route("/api/alimento/{id:int}/seccion", seccion, methods=["POST"]),
        Route("/api/alimento/{id:int}/postre", postre, methods=["POST"]),
        Route("/api/alimento/{id:int}/duplicar", duplicar, methods=["POST"]),
    ]
