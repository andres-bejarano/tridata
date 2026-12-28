"""The routes of the block «Suplementación» and the hour of each section, mounted by `crear_app`.

    POST /api/toma                unit 082 (R-227): a dose by hand {"dia", "que" (cafe|b12), "forma"?, "hora"?, "mg"?,
                                  "solo"?, "gramos"?, "fraccion"?, "cucharadas"?, "dosis"?}; today without an hour
                                  takes the hour it is now (R-231), another day without one is 422. Its mg are by
                                  hand (not estimated). Answers {"toma", "dia"}; no kcal change (G-60)
    POST /api/toma/N              unit 082: changes its hour, form, details, mg or «solo»; 404 / 422, nothing changes
    DELETE /api/toma/N            unit 082: deletes it, only with {"confirmado": true} (400 otherwise, nothing deleted)
                                  Unit 109 (REC-52, R-317..R-321): also {"que": "gel"|"sal", "producto"?,
                                  "producto_id"? (a saved one: its kind, name and values), "mg"? and "sodio_mg"? (per
                                  unit), "cantidad"?, "hora"? or "minuto"?} (one of the two: 422 «falta la hora o el
                                  minuto»); a change takes the same fields. The day's `suplementacion` also carries
                                  `en_carrera` (by minute), `cafeina_cafe_mg` / `cafeina_geles_mg` (with gels) and
                                  `sodio_mg` (with sodium); the day carries `productos` (the saved ones)
                                  Unit 196 (REC-99, R-594..R-598): adding or changing a coffee also takes "leche"
                                  {"nombre", "ml", "kcal"?}: its milk, a food of the day only for that coffee, saved
                                  with it or neither (422); in a change, null or without ml takes it away and not
                                  saying it leaves it. A coffee with a milk said to the team for it is 422. Deleting a
                                  coffee, or marking it «solo», takes away the milk said only for it: the page warns
                                  before. `suplementacion` carries `leche_kcal` in each dose and `origen` in each milk
    GET  /api/cafeina             unit 185 (REC-94, R-570..R-573): `?semanas=4|8|12` (4 by default; another value is
                                  422) the caffeine of each day from the first day with caffeine or the start of the
                                  weeks (the later) up to today, never a day to come: {desde, hasta, semanas, dias:
                                  [{dia, cafe_mg, geles_mg}] (0 without anything; the mg of the block of that day),
                                  media: {todo, cafe, geles} of the full days (without today; None without any),
                                  dias_completos} (`nutricion.cafeina`); read only
    GET  /api/producto            unit 109 (R-319): {"productos"}: the saved gels and salts
    GET  /api/leche               unit 196 (R-594): {"leches": [{nombre, kcal_100ml}]}: the milks to choose from in the
                                  card of a coffee: the ones used (last use first, with its kcal) and the usual three
    POST /api/producto[/N]        unit 109: saves / changes one {"nombre", "tipo" (gel|sal), "mg_cafeina", "sodio_mg"}
                                  (per unit); 422 if it does not pass or the name is already saved; the doses already
                                  logged never change (G-70). Answers {"producto", "productos"}
    DELETE /api/producto/N        unit 109: deletes it, only with {"confirmado": true}; answers {"producto", "productos"}
    POST /api/dia/AAAA-MM-DD/hora unit 082 (R-229): {"seccion", "hora" (HH:MM, or null: the typical one again)}: the
                                  hour of that section that day; kcal and margin untouched. Every day (/api/dia and
                                  the answers above) carries `suplementacion` (the doses by hour with their share of
                                  the milk, `cafeina_mg`, `ultima`, `leche`) and `horas` (each section's hour, S-79)

Unit 191: moved here from `web/app.py`.
"""
from __future__ import annotations

from datetime import date

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..nutricion.cafeina import (SEMANAS as SEMANAS_CAFEINA, SEMANAS_POR_DEFECTO as SEMANAS_CAFEINA_DEFECTO,
                                 cafeina_por_dia)
from .comun import cuerpo as _cuerpo, error as _error
from .pantalla import Pantalla


def rutas(pantalla: Pantalla) -> list[Route]:
    suplementacion, hoy, ahora = pantalla.suplementacion, pantalla.hoy, pantalla.ahora

    # -- unit 082: the block «Suplementación» and the hour of each section ---------------------------------------------

    async def anadir_toma(request: Request) -> Response:
        cuerpo = await _cuerpo(request) or {}
        try:
            fecha = date.fromisoformat(str(cuerpo.get("dia")))
        except ValueError:
            return _error(f"No se ha apuntado nada: día {cuerpo.get('dia')!r} no válido.", 400)
        datos = {k: v for k, v in cuerpo.items() if k not in ("dia", "leche")}
        if datos.get("mg") not in (None, ""):
            datos["mg_estimado"] = False  # by hand
        try:
            toma = suplementacion.apuntar(fecha, datos, hoy=hoy(), ahora=ahora(),
                                          leche=cuerpo.get("leche"))
        except ValueError as exc:
            return _error(f"No se ha apuntado nada: {exc}.", 422)
        return JSONResponse({"toma": toma, "dia": pantalla.dia(fecha)})

    async def cambiar_toma(request: Request) -> Response:
        cuerpo = {k: v for k, v in (await _cuerpo(request) or {}).items() if k not in ("dia", "que", "mg_estimado")}
        la_leche = {"leche": cuerpo.pop("leche")} if "leche" in cuerpo else {}  # unit 196: not said, it stays
        try:
            toma = suplementacion.cambiar(request.path_params["id"], cuerpo, hoy=hoy(), **la_leche)
        except KeyError:
            return _error("Esa toma ya no está.", 404)
        except ValueError as exc:
            return _error(f"No se ha cambiado nada: {exc}.", 422)
        return JSONResponse({"toma": toma, "dia": pantalla.dia(date.fromisoformat(toma["dia"]))})

    async def borrar_toma(request: Request) -> Response:
        if (await _cuerpo(request) or {}).get("confirmado") is not True:
            return _error("Hay que confirmar antes de borrar: no se ha borrado nada.", 400)
        try:
            toma = suplementacion.borrar(request.path_params["id"])
        except KeyError:
            return _error("Esa toma ya no está.", 404)
        return JSONResponse({"toma": toma, "dia": pantalla.dia(date.fromisoformat(toma["dia"]))})

    # -- unit 185 (REC-94): the caffeine of each day of the last weeks, read only -----------------------------------------

    async def ver_cafeina(request: Request) -> Response:
        texto = request.query_params.get("semanas")
        semanas = SEMANAS_CAFEINA_DEFECTO if texto is None else int(texto) if texto.isdigit() else None
        if semanas not in SEMANAS_CAFEINA:
            return _error(f"Semanas no válidas: {texto!r} (tienen que ser 4, 8 o 12).", 422)
        return JSONResponse(await run_in_threadpool(cafeina_por_dia, suplementacion, hoy(), semanas))

    # -- unit 109 (R-319, S-107): the saved gels and salts ---------------------------------------------------------------

    def _productos(producto: dict) -> JSONResponse:
        return JSONResponse({"producto": producto, "productos": suplementacion.productos()})

    async def ver_productos(request: Request) -> Response:
        return JSONResponse({"productos": suplementacion.productos()})

    async def ver_leches(request: Request) -> Response:  # unit 196 (R-594)
        return JSONResponse({"leches": suplementacion.leches_conocidas()})

    async def guardar_producto(request: Request) -> Response:
        try:
            producto = suplementacion.guardar_producto(await _cuerpo(request) or {}, ahora=ahora())
        except ValueError as exc:
            return _error(f"No se ha guardado el producto: {exc}.", 422)
        return _productos(producto)

    async def cambiar_producto(request: Request) -> Response:
        try:
            producto = suplementacion.cambiar_producto(request.path_params["id"], await _cuerpo(request) or {})
        except KeyError:
            return _error("Ese producto ya no está.", 404)
        except ValueError as exc:
            return _error(f"No se ha cambiado el producto: {exc}.", 422)
        return _productos(producto)

    async def borrar_producto(request: Request) -> Response:
        if (await _cuerpo(request) or {}).get("confirmado") is not True:
            return _error("Hay que confirmar antes de borrar: no se ha borrado nada.", 400)
        try:
            producto = suplementacion.borrar_producto(request.path_params["id"])
        except KeyError:
            return _error("Ese producto ya no está.", 404)
        return _productos(producto)

    async def hora_seccion(request: Request) -> Response:
        texto = request.path_params["dia"]
        try:
            fecha = date.fromisoformat(texto)
        except ValueError:
            return _error(f"Fecha no válida: {texto!r}", 400)
        cuerpo = await _cuerpo(request) or {}
        try:
            suplementacion.poner_hora_seccion(fecha, cuerpo.get("seccion"), cuerpo.get("hora"))
        except ValueError as exc:
            return _error(f"No se ha cambiado nada: {exc}.", 422)
        return JSONResponse({"dia": pantalla.dia(fecha)})

    return [
        Route("/api/toma", anadir_toma, methods=["POST"]),
        Route("/api/toma/{id:int}", cambiar_toma, methods=["POST"]),
        Route("/api/toma/{id:int}", borrar_toma, methods=["DELETE"]),
        Route("/api/cafeina", ver_cafeina),
        Route("/api/leche", ver_leches),
        Route("/api/producto", ver_productos),
        Route("/api/producto", guardar_producto, methods=["POST"]),
        Route("/api/producto/{id:int}", cambiar_producto, methods=["POST"]),
        Route("/api/producto/{id:int}", borrar_producto, methods=["DELETE"]),
        Route("/api/dia/{dia}/hora", hora_seccion, methods=["POST"]),
    ]
