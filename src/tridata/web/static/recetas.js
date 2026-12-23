// The Recetas tab (unit 011). Plain ES module, no build step. app.js only tells it when the tab is shown.
// Three sections, as in the 010 mockup: Recetas, Taras (the pots and tupperware, with their tare) and
// Ingredientes (unit 019: the screen name of what the code and the data call «fijo» / alimento_fijo). Tapping a row opens its card to change or delete it; «＋ Añadir …» opens an empty one.
// A recipe's ingredients are put and changed by hand, one line each («Añadir ingrediente»; unit 080: «Interpretar
// ingredientes» and dictating them are gone, the coach does that from the PC). The server does every sum that is
// saved (fixed foods with THEIR kcal, kcal/100 g); this only shows and sends. Without the PC nothing is saved here:
// it says so.
// Unit 013: a saved recipe or fixed food opens with «¿Cuánto has cogido?», its kcal at once (worked out
// here with what /api/recetas brought, only to show them) and «Apuntar en hoy», which sends just the
// quantity: the server works the kcal out again with what is saved. A recipe not weighed yet shows its
// kcal of the whole recipe on top and a big «Pesar ahora», which weighs the batch in use whenever.
// Unit 016: kcal are shown whole (calculator, «Apuntado en hoy», the whole recipe); kcal/100 g, kcal of a fixed
// food and every input keep their decimal (Q-9, C-65).
// Unit 019: the calculator of a recipe also goes by «Entera · ½ · ⅓ · ¼» (sent as `unidad: "receta"`), not weighed
// too (provisional); «Añadir ingrediente» opens an empty line, and the name of every line is the search box of
// buscador.js with only ingredients: choosing one leaves its grams or units and its kcal (the server recomputes
// them with what is saved). `cuenta()` lives in buscador.js, the same for every screen.
// Unit 098 (R-273): the card of an ingredient shows and changes its protein, carbs and fat (on the base of its kcal),
// marked «estimado», «de etiqueta» or «sin macros»; saved by hand they are «de etiqueta» (the server decides it). The
// card of a recipe says its macros per 100 g (or of the whole recipe, not weighed) or how many ingredients have none.

// Unit 131 (REC-66, R-399; `Recetas.dc.html`): on top, a search box that filters recipes, ingredients, tares and the
// common foods at once (by name and alias, without minding accents or capitals; «Nada con «…»» when nothing is found)
// and the filters «Recetas N · Ingredientes N · Taras N · Comunes N» (while searching, N is what is found): one tapped
// shows only its group, tapped again everything. Both are made here (index.html stays as it was). The recipes are
// cards in two columns: initials with a colour, the name, the kcal in big (per 100 g, or of the whole recipe while it is
// provisional) and «definitiva» / «provisional»; an open recipe takes the whole row with a head of its own (initials,
// name, kcal/100 g and the weight of the batch) and everything it had: portions, grams, «Apuntar en hoy», editing.

import { api as apiComun, el, ponerMensaje } from "./comun.js";
import { formatoFecha, formatoNumero, sinMiles } from "./formato.js";
import { buscador, cuenta, fracciones, ponerGuardado, textoReceta, unidadPropia } from "./buscador.js";

const numero = formatoNumero({ maximumFractionDigits: 1, useGrouping: "always" });
const enteras = formatoNumero({ maximumFractionDigits: 0, useGrouping: "always" });
const kcalEnteras = (n) => enteras.format(Math.round(n) === 0 ? 0 : n); // unit 016 (R8): only shown
const fechaCorta = formatoFecha({ day: "numeric", month: "short", year: "numeric" });
const SIN_PC = "No hay conexión con el PC: no se ha guardado nada.";

let seccion = null;
let datos = { recetas: [], fijos: [], ollas: [] };
let abierta = null; // { tipo: "receta" | "fijo" | "olla", id: number | null } — one card at a time
let comunesAbiertos = false; // unit 026: the group «Comunes» stays as he left it (folded at first)
let turno = 0;
let busqueda = ""; // unit 131: what is written in the search box
let filtro = null; // unit 131: null (everything) · "recetas" · "fijos" · "taras" · "comunes"

const $ = (sel) => seccion.querySelector(sel);
const plural = (n, uno, varios) => `${numero.format(n)} ${n === 1 ? uno : varios}`;
const comoNumero = (v) => (String(v ?? "").trim() === "" ? null : Number(String(v).replace(",", ".")));
const deFecha = (iso) => fechaCorta.format(new Date(`${iso}T12:00:00`));

const api = (ruta, cuerpo) => apiComun(ruta, cuerpo, { sinConexion: SIN_PC });

function mensaje(texto, tipo = "") {
  ponerMensaje($("#recetas-mensaje"), texto, tipo);
}

function campo(etiqueta, valor, tipo = "text", extra = {}) {
  const entrada = tipo === "textarea"
    ? el("textarea", { rows: 3, value: valor ?? "", ...extra })
    : el("input", { type: tipo, value: valor ?? "", ...extra });
  const texto = el("span", { textContent: etiqueta });
  const etiquetado = el("label", { className: `campo ${tipo}` }, texto, entrada);
  etiquetado.entrada = entrada;
  etiquetado.texto = texto;
  return etiquetado;
}

let selecciones = 0;

// A <label for> (not wrapping): a wrapping label would give the <select> its options' text as its name.
function seleccion(etiqueta, opciones, valor) {
  const id = `receta-sel-${++selecciones}`;
  const entrada = el("select", { id }, ...opciones.map(([v, t]) => el("option", { value: v, textContent: t })));
  entrada.value = valor ?? "";
  const etiquetado = el("div", { className: "campo select" }, el("label", { htmlFor: id, textContent: etiqueta }), entrada);
  etiquetado.entrada = entrada;
  return etiquetado;
}

const numerico = { inputMode: "decimal", autocomplete: "off" };

// -- drawing the tab ------------------------------------------------------------------------

export async function pintarRecetas(contenedor) {
  seccion = contenedor;
  const mio = ++turno;
  const { ok, datos: respuesta } = await api("/api/recetas");
  if (mio !== turno) return;
  if (!ok) { mensaje(respuesta.error ?? "No he podido cargar tus recetas.", "error"); return; }
  datos = respuesta;
  ponerGuardado(datos);
  pintar();
}

function poner(respuesta) {
  datos = { recetas: respuesta.recetas, fijos: respuesta.fijos, ollas: respuesta.ollas };
  ponerGuardado(datos);
}

// -- unit 131 (R-399): the search box and the filters -------------------------------------------------------------

const FILTROS = [["recetas", "Recetas"], ["fijos", "Ingredientes"], ["taras", "Taras"], ["comunes", "Comunes"]];
const plano = (t) => String(t ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const coincide = (cosa) => !busqueda || plano([cosa.nombre, ...(cosa.alias ?? [])].join(" ")).includes(plano(busqueda));
const abiertaEs = (tipo, cosa) => abierta && abierta.tipo === tipo && abierta.id === cosa.id;

function cabeza() {
  if (seccion.querySelector(".buscar-131")) return;
  const lupa = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  lupa.setAttribute("viewBox", "0 0 24 24");
  lupa.setAttribute("aria-hidden", "true");
  lupa.innerHTML = '<circle cx="11" cy="11" r="7"></circle><path d="M20 20l-4-4"></path>';
  const entrada = el("input", { type: "search", placeholder: "Buscar receta o ingrediente", autocomplete: "off",
    enterKeyHint: "search" });
  entrada.setAttribute("aria-label", "Buscar receta o ingrediente");
  entrada.addEventListener("input", () => { busqueda = entrada.value.trim(); pintar(); });
  const filtros = el("div", { className: "filtros-131" });
  filtros.setAttribute("role", "group");
  filtros.setAttribute("aria-label", "Filtrar");
  for (const [clave] of FILTROS) {
    const boton = el("button", { type: "button", className: "filtro-131" });
    boton.dataset.filtro = clave;
    boton.addEventListener("click", () => { filtro = filtro === clave ? null : clave; pintar(); });
    filtros.append(boton);
  }
  const nada = el("p", { className: "suave nada-131", hidden: true });
  nada.setAttribute("role", "status");
  $("#recetas-mensaje").before(el("label", { className: "buscar-131" }, lupa, entrada), filtros);
  $("#recetas-mensaje").after(nada);
}

function pintar() {
  cabeza();
  const propios = datos.fijos.filter((f) => !f.comun);
  const comunes = datos.fijos.filter((f) => f.comun);
  const listas = { recetas: datos.recetas.filter(coincide), fijos: propios.filter(coincide), taras: datos.ollas.filter(coincide),
    comunes: comunes.filter(coincide) };
  for (const boton of seccion.querySelectorAll(".filtro-131")) {
    const clave = boton.dataset.filtro;
    boton.textContent = `${FILTROS.find(([c]) => c === clave)[1]} ${listas[clave].length}`;
    boton.setAttribute("aria-pressed", String(filtro === clave));
  }
  const ver = (clave) => filtro === null || filtro === clave;
  // what is open stays in sight even if the search no longer finds it
  const conAbierta = (lista, todos, tipo) => todos.filter((c) => lista.includes(c) || abiertaEs(tipo, c));
  pintarApartado("recetas", conAbierta(listas.recetas, datos.recetas, "receta"), filaReceta, "receta", "Aún no hay recetas.", "＋ Añadir receta");
  pintarApartado("taras", conAbierta(listas.taras, datos.ollas, "olla"), filaOlla, "olla", "Aún no hay taras.", "＋ Añadir tara");
  pintarApartado("fijos", ver("fijos") ? conAbierta(listas.fijos, propios, "fijo") : [], filaFijo, "fijo",
    "Aún no hay ingredientes.", "＋ Añadir ingrediente", !ver("fijos"));
  if (ver("comunes")) pintarComunes(conAbierta(listas.comunes, comunes, "fijo"));
  const hay = (clave) => listas[clave].length > 0 || (abierta && abierta.id === null);
  $("#apartado-recetas").hidden = !ver("recetas") || (Boolean(busqueda) && !hay("recetas"));
  $("#apartado-taras").hidden = !ver("taras") || (Boolean(busqueda) && !hay("taras"));
  $("#apartado-fijos").hidden = !(ver("fijos") || ver("comunes"))
    || (Boolean(busqueda) && !hay(filtro === "comunes" ? "comunes" : "fijos") && !(filtro === null && hay("comunes")));
  const total = Object.values(listas).reduce((n, l) => n + l.length, 0);
  const nada = $(".nada-131");
  nada.hidden = !busqueda || total > 0;
  nada.textContent = nada.hidden ? "" : `Nada con «${busqueda}»`;
}

// Unit 026 (R6): the app's common foods, in a folded group of their own after his. Tapping one opens its card,
// as any ingredient: correcting it makes it his (it leaves the group), «Borrar» takes it out for good.
function pintarComunes(comunes) {
  if (!comunes.length) return;
  if (busqueda || filtro === "comunes") comunesAbiertos = true; // unit 131: what is found is in sight
  if (abierta && abierta.tipo === "fijo" && comunes.some((f) => f.id === abierta.id)) comunesAbiertos = true;
  const grupo = el("details", { className: "comunes", open: comunesAbiertos },
    el("summary", { textContent: `Comunes (${comunes.length})` }),
    ...comunes.map((f) => (abierta && abierta.tipo === "fijo" && abierta.id === f.id ? ficha("fijo", f) : filaFijo(f))));
  grupo.addEventListener("toggle", () => { comunesAbiertos = grupo.open; });
  $("#apartado-fijos .elementos").append(grupo);
}

// Unit 131: `soloComunes` (the filter «Comunes») leaves the box of the ingredients with only the group of the commons.
function pintarApartado(cual, lista, fila, tipo, vacio, textoAnadir, soloComunes = false) {
  const nodos = lista.map((cosa) => (abierta && abierta.tipo === tipo && abierta.id === cosa.id ? ficha(tipo, cosa) : fila(cosa)));
  const nueva = abierta && abierta.tipo === tipo && abierta.id === null;
  const caja = $(`#apartado-${cual} .elementos`);
  caja.classList.toggle("rejilla-131", cual === "recetas"); // unit 131 (R-399): the recipes, two columns
  if (soloComunes) { caja.replaceChildren(); return; }
  if (!lista.length && !nueva && !busqueda) nodos.push(el("p", { className: "suave vacio-apartado", textContent: vacio }));
  if (nueva) nodos.push(ficha(tipo, null));
  else {
    const anadir = el("button", { type: "button", className: "anadir", textContent: textoAnadir });
    anadir.addEventListener("click", () => abrir(tipo, null));
    nodos.push(anadir);
  }
  $(`#apartado-${cual} .elementos`).replaceChildren(...nodos);
}

function abrir(tipo, id) {
  abierta = { tipo, id };
  mensaje("");
  pintar();
  const primero = seccion.querySelector(".ficha input, .ficha textarea");
  if (primero && id === null) primero.focus();
}

function cerrar(texto = "") {
  abierta = null;
  pintar();
  if (texto) mensaje(texto, "bien");
}

function elemento(nombre, detalle, valor, alAbrir) {
  const boton = el("button", { type: "button", className: "elemento", title: "Toca para cambiarlo" },
    el("span", { className: "que" }, el("strong", { textContent: nombre }), el("span", { textContent: detalle })),
    valor ? el("span", { className: "valor num", textContent: valor }) : null,
    el("span", { className: "chev", textContent: "›", ariaHidden: "true" }));
  boton.addEventListener("click", alAbrir);
  return boton;
}

function textoEstado(v) {
  if (!v) return "";
  if (v.estado === "definitiva") return `${numero.format(v.kcal_100g)} kcal/100 g · definitiva`;
  if (v.estado === "provisional") {
    const aprox = v.kcal_100g_aprox !== null ? ` · ~${numero.format(v.kcal_100g_aprox)} kcal/100 g` : "";
    return `provisional · ${kcalEnteras(v.kcal_total)} kcal la receta entera${aprox}`;
  }
  return "sin kcal/100 g: corrige la receta";
}

// -- unit 131 (R-399): the card of a recipe ----------------------------------------------------------------------

const COLORES_INI = 6;
function iniciales(nombre, grande = false) {
  const limpio = String(nombre ?? "").trim();
  const letras = limpio.slice(0, 2);
  let suma = 0;
  for (const c of plano(limpio)) suma = (suma * 31 + c.charCodeAt(0)) % 9973;
  const ini = el("span", { className: `ini-131 color-${suma % COLORES_INI}${grande ? " grande" : ""}`,
    textContent: letras.charAt(0).toUpperCase() + letras.slice(1).toLowerCase() });
  ini.setAttribute("aria-hidden", "true");
  return ini;
}

// The big figure and what it is: «126 kcal/100 g» (definitive), «5.965 kcal entera» (provisional), «—» without either
function kcalDeReceta(v) {
  if (v && v.estado === "definitiva") return [numero.format(v.kcal_100g), " kcal/100 g"];
  if (v && v.estado === "provisional" && v.kcal_total) return [kcalEnteras(v.kcal_total), " kcal entera"];
  return ["—", " kcal"];
}

function filaReceta(r) {
  const v = r.en_uso;
  const estado = r.por_revisar ? ["revisar", "por revisar"] : v && v.estado === "definitiva" ? ["definitiva", "definitiva"]
    : v && v.estado === "provisional" ? ["provisional", "provisional"] : ["revisar", "sin kcal/100 g"];
  const [cifra, unidad] = kcalDeReceta(v);
  const extra = [];
  if (r.versiones.length > 1) extra.push(plural(r.versiones.length, "tanda", "tandas"));
  if (v && v.estimados) extra.push(plural(v.estimados, "estimado", "estimados"));
  const boton = el("button", { type: "button", className: "elemento receta-131", title: "Toca para abrirla" },
    el("span", { className: "arriba-131" }, iniciales(r.nombre), el("span", { className: `chip-131 ${estado[0]}`, textContent: estado[1] })),
    el("strong", { className: "nombre-131", textContent: r.nombre }),
    el("span", { className: "kcal-131" }, el("span", { className: "num-131", textContent: cifra }), unidad),
    extra.length ? el("span", { className: "extra-131", textContent: extra.join(" · ") }) : null);
  boton.addEventListener("click", () => abrir("receta", r.id));
  if (r.por_revisar) boton.classList.add("revisar");
  return boton;
}

// The head of an open recipe: initials, name and «126 kcal/100 g · olla de 2.340 g»
function cabezaReceta(r) {
  const v = r.en_uso;
  const [cifra, unidad] = kcalDeReceta(v);
  const partes = [`${cifra}${unidad}`];
  if (v && v.peso_neto_g) partes.push(`olla de ${numero.format(v.peso_neto_g)} g`);
  return el("div", { className: "cab-receta-131" }, iniciales(r.nombre, true),
    el("div", {}, el("strong", { textContent: r.nombre }), el("span", { className: "suave", textContent: partes.join(" · ") })));
}

const porTexto = (por) => (por === "100g" ? "100 g" : "unidad");

function filaFijo(f) {
  const partes = [`${numero.format(f.kcal)} kcal/${porTexto(f.por)}`];
  if (f.alias.length) partes.push(`«${f.alias.join("», «")}»`);
  if (f.nota) partes.push(f.nota);
  return elemento(f.nombre, partes.join(" · "), "", () => abrir("fijo", f.id));
}

function filaOlla(o) {
  return elemento(o.nombre, "tara (vacía)", `${numero.format(o.tara_g)} g`, () => abrir("olla", o.id));
}

// -- cards ------------------------------------------------------------------------------------

function ficha(tipo, cosa) {
  if (tipo === "fijo") return fichaFijo(cosa);
  if (tipo === "olla") return fichaOlla(cosa);
  return fichaReceta(cosa);
}

// The parts every card shares: a notice, Guardar / Cancelar and, for a saved thing, Borrar asking first.
function armazon({ clase, nodos, textoGuardar, guardar, borrar, nombre, aviso = el("p", { className: "aviso", hidden: true }) }) {
  const avisar = (texto) => { aviso.textContent = texto; aviso.hidden = !texto; };
  const boton = el("button", { type: "button", className: "principal", textContent: textoGuardar });
  const cancelar = el("button", { type: "button", textContent: "Cancelar" });
  cancelar.addEventListener("click", () => cerrar());
  boton.addEventListener("click", async () => {
    boton.disabled = true;
    avisar("");
    const error = await guardar(avisar);
    boton.disabled = false;
    if (error) avisar(error);
  });
  const acciones = el("div", { className: "acciones" }, boton, cancelar);
  const tarjeta = el("article", { className: `tarjeta nueva ficha ${clase}` }, ...nodos, aviso, acciones);
  if (borrar) tarjeta.append(...preguntaBorrar(nombre, borrar, acciones, avisar));
  return { tarjeta, acciones, avisar };
}

function preguntaBorrar(nombre, borrar, acciones, avisar, textoBoton = "Borrar", detalle = "") {
  const boton = el("button", { type: "button", className: "peligro", textContent: textoBoton });
  const pregunta = el("div", { className: "confirmar-borrado", hidden: true },
    el("p", { textContent: `¿Borrar ${nombre}?${detalle}` }));
  const si = el("button", { type: "button", className: "peligro principal", textContent: "Sí, borrar" });
  const no = el("button", { type: "button", textContent: "No" });
  pregunta.append(el("div", { className: "acciones" }, si, no));
  const preguntar = (abiertaPregunta) => { pregunta.hidden = !abiertaPregunta; acciones.hidden = abiertaPregunta; boton.hidden = abiertaPregunta; };
  boton.addEventListener("click", () => { avisar(""); preguntar(true); si.focus(); });
  no.addEventListener("click", () => preguntar(false)); // nothing is sent: nothing is deleted
  si.addEventListener("click", async () => {
    si.disabled = true;
    const error = await borrar();
    si.disabled = false;
    if (error) { preguntar(false); avisar(error); }
  });
  return [boton, pregunta];
}

async function enviar(ruta, cuerpo, texto) {
  const { ok, datos: r } = await api(ruta, cuerpo);
  if (!ok) return r.error ?? "No se ha podido guardar.";
  poner(r);
  cerrar(texto);
  return "";
}

const alias = (texto) => texto.split(",").map((a) => a.trim()).filter(Boolean);
const sinPuntos = (n) => (n === null || n === undefined ? "" : sinMiles(numero.format(n)));
const ORIGEN_MACROS = { estimado: "estimado", etiqueta: "de etiqueta" };

// Unit 098 (R-273): P · H · G of an ingredient on the base of its kcal, with where they come from.
function macrosFijo(f, por) {
  const tiene = Boolean(f && f.proteina !== null && f.proteina !== undefined);
  const marca = el("span", { className: "marca marca-macros", textContent: tiene ? ORIGEN_MACROS[f.macros_origen] ?? "estimado" : "sin macros" });
  const titulo = el("span");
  const pintarTitulo = () => { titulo.textContent = `Macros ${por.entrada.value === "unidad" ? "por unidad" : "por 100 g"} `; };
  pintarTitulo();
  por.entrada.addEventListener("change", pintarTitulo);
  const campos = [["Proteína (g)", "proteina"], ["Hidratos (g)", "hidratos"], ["Grasa (g)", "grasa"]]
    .map(([etiqueta, clave]) => [clave, campo(etiqueta, f ? sinPuntos(f[clave]) : "", "text", numerico)]);
  const caja = el("div", { className: "macros-fijo" }, el("p", { className: "titulo-pieza" }, titulo, marca),
    el("div", { className: "fila" }, ...campos.map(([, c]) => c)));
  const leer = () => Object.fromEntries(campos.map(([clave, c]) => [clave, comoNumero(c.entrada.value)]));
  return { caja, leer };
}

function fichaFijo(f) {
  const nombre = campo("Nombre", f ? f.nombre : "");
  const kcal = campo("kcal", f ? sinMiles(numero.format(f.kcal)) : "", "text", numerico);
  const por = seleccion("Por", [["100g", "por 100 g"], ["unidad", "por unidad"]], f ? f.por : "100g");
  const alias_ = campo("Alias (separa con comas)", f ? f.alias.join(", ") : "");
  const nota = campo("Nota", f ? f.nota : "", "text", { placeholder: "p. ej. «no la fruta»" });
  const macros = macrosFijo(f, por);
  const ruta = f ? `/api/fijos/${f.id}` : "/api/fijos";
  const { tarjeta } = armazon({
    clase: "ficha-fijo", nombre: f && f.nombre, textoGuardar: "Guardar",
    nodos: [nombre, el("div", { className: "fila dos" }, kcal, por), macros.caja, alias_, nota],
    guardar: () => {
      const valor = comoNumero(kcal.entrada.value);
      if (!nombre.entrada.value.trim()) return "Ponle nombre.";
      if (valor === null || Number.isNaN(valor)) return "Pon sus kcal.";
      const pgh = macros.leer();
      if (Object.values(pgh).some((n) => Number.isNaN(n))) return "Revisa los macros: hay un número que no vale.";
      return enviar(ruta, { nombre: nombre.entrada.value, kcal: valor, por: por.entrada.value,
        alias: alias(alias_.entrada.value), nota: nota.entrada.value, ...pgh }, `Guardado: ${nombre.entrada.value.trim()}.`);
    },
    borrar: f && (() => enviar(`/api/fijos/${f.id}/borrar`, { confirmado: true }, `Borrado: ${f.nombre}.`)),
  });
  if (f) tarjeta.prepend(calculadora("fijo", f));
  return tarjeta;
}

function fichaOlla(o) {
  const nombre = campo("Nombre", o ? o.nombre : "", "text", { placeholder: "p. ej. «olla grande»" });
  const tara = campo("Tara (g)", o ? String(o.tara_g) : "", "text", { ...numerico, placeholder: "lo que pesa vacía" });
  const ruta = o ? `/api/ollas/${o.id}` : "/api/ollas";
  return armazon({
    clase: "ficha-olla", nombre: o && o.nombre, textoGuardar: "Guardar",
    nodos: [nombre, tara],
    guardar: () => {
      const valor = comoNumero(tara.entrada.value);
      if (!nombre.entrada.value.trim()) return "Ponle nombre.";
      if (valor === null || Number.isNaN(valor)) return "Pon lo que pesa vacía, en gramos.";
      return enviar(ruta, { nombre: nombre.entrada.value, tara_g: valor }, `Guardada: ${nombre.entrada.value.trim()}.`);
    },
    borrar: o && (() => enviar(`/api/ollas/${o.id}/borrar`, { confirmado: true }, `Borrada: ${o.nombre}.`)),
  }).tarjeta;
}

// -- the recipe card ------------------------------------------------------------------------------

const MARCAS = { guardado: "ingrediente", estimado: "estimado", dudoso: "dudoso: corrígelo o quítalo" };

// Unit 192: `f` is the open card — the recipe `r` (null: a new one), its batch in use `v`, its lines (`ingredientes`)
// and the nodes that are read or painted again — and each function below takes it. The order in which the fields are
// made is kept: the ids of the drop-downs and of the search boxes count up.
function fichaReceta(r) {
  const f = camposReceta(r);
  f.anadirLinea.addEventListener("click", () => anadirIngrediente(f));
  f.olla.entrada.addEventListener("change", () => pintarCalculo(f));
  f.peso.entrada.addEventListener("input", () => pintarCalculo(f));
  const nodos = [f.nombre, el("p", { className: "titulo-ingredientes", textContent: "Ingredientes" }), f.lista, f.anadirLinea, f.total,
    f.macrosReceta, el("div", { className: "fila dos" }, f.olla, f.peso), f.aprox, f.calculo, f.alias, f.nota].filter(Boolean);
  const { tarjeta, acciones } = armazon({
    clase: "ficha-receta", aviso: f.aviso, textoGuardar: r ? "Guardar cambios" : "Guardar receta", nodos,
    guardar: () => (r ? guardarReceta(f, `/api/recetas/${r.id}`, {}, `Guardada: ${r.nombre}.`, true)
      : guardarReceta(f, "/api/recetas", {}, `Guardada: ${f.nombre.entrada.value.trim()}.`)),
  });
  if (r) completarGuardada(f, tarjeta, acciones);
  pintarIngredientes(f);
  return tarjeta;
}

function camposReceta(r) {
  const v = r ? r.en_uso : null;
  const nombre = campo("Nombre", r ? r.nombre : "", "text", { placeholder: "p. ej. «garbanzos de la abuela»" });
  const alias_ = campo("Alias (separa con comas)", r ? r.alias.join(", ") : "");
  const nota = campo("Nota", r ? r.nota : "");
  const { olla, peso } = camposPeso(v);
  const aviso = el("p", { className: "aviso", hidden: true });
  return {
    r, v, nombre, alias: alias_, nota, olla, peso, aviso,
    ingredientes: v ? v.ingredientes.map((i) => ({ ...i })) : [],
    teniaIngredientes: Boolean(v && v.ingredientes.length),
    pesoAlAbrir: [olla.entrada.value, peso.entrada.value], // unit 028 (R5): to know whether they were touched
    aprox: campo("kcal/100 g aproximadas (si no la pesas)", v && v.kcal_100g_aprox !== null ? String(v.kcal_100g_aprox) : "", "text", numerico),
    lista: el("div", { className: "ingredientes" }),
    anadirLinea: el("button", { type: "button", className: "anadir anadir-linea", textContent: "Añadir ingrediente" }),
    total: el("p", { className: "total-receta" }),
    macrosReceta: v ? el("p", { className: "suave macros-receta num", textContent: textoMacros(v) }) : null,
    calculo: el("p", { className: "suave calculo" }),
    avisar: (texto) => { aviso.textContent = texto; aviso.hidden = !texto; },
  };
}

// The pot and the weight as the batch has them: the full pot when its pot is still there, else the net weight.
function camposPeso(v) {
  const ollas = [["", "Sin olla: escribo el peso neto"], ...datos.ollas.map((o) => [String(o.id), `${o.nombre} (${numero.format(o.tara_g)} g)`])];
  const olla = seleccion("Olla", ollas, v && v.olla_id && datos.ollas.some((o) => o.id === v.olla_id) ? String(v.olla_id) : "");
  const peso = campo("Olla llena (g)", "", "text", numerico);
  if (v) peso.entrada.value = v.peso_lleno_g !== null && olla.entrada.value ? String(v.peso_lleno_g) : (v.peso_neto_g !== null ? String(v.peso_neto_g) : "");
  if (v && v.peso_lleno_g === null && v.peso_neto_g !== null) olla.entrada.value = "";
  return { olla, peso };
}

// What only a saved recipe has: another batch, its batches and «Borrar receta» below; on top, its head (unit 131),
// «Pesar ahora» if it is not weighed and the calculator.
function completarGuardada(f, tarjeta, acciones) {
  const { r, avisar } = f;
  const tanda = el("button", { type: "button", className: "ancho", textContent: "Guardar como otra tanda" });
  tanda.addEventListener("click", async () => {
    tanda.disabled = true;
    avisar(await guardarReceta(f, "/api/recetas", { nombre: r.nombre, otra_tanda: true }, `Guardada otra tanda de ${r.nombre}.`));
    tanda.disabled = false;
  });
  acciones.after(tanda);
  tarjeta.append(versiones(r, avisar));
  const detalle = r.versiones.length > 1 ? ` Se borran sus ${r.versiones.length} tandas; lo ya apuntado no cambia.` : " Lo ya apuntado no cambia.";
  tarjeta.append(...preguntaBorrar(r.nombre, () => enviar(`/api/recetas/${r.id}/borrar`, { confirmado: true }, `Borrada: ${r.nombre}.`),
    acciones, avisar, "Borrar receta", detalle));
  tarjeta.prepend(calculadora("receta", r));
  if (sinPesar(r)) tarjeta.prepend(pesarAhora(r));
  tarjeta.prepend(cabezaReceta(r)); // unit 131
}

// -- the recipe card: its sums --

const sumarKcal = (f) => f.ingredientes.reduce((s, i) => s + (i.estado !== "dudoso" && i.kcal !== null && !Number.isNaN(i.kcal) ? i.kcal : 0), 0);

function pintarTotal(f) {
  const { ingredientes, v, total } = f;
  const estimados = ingredientes.filter((i) => i.estado === "estimado").length;
  const dudosos = ingredientes.filter((i) => i.estado === "dudoso").length;
  const partes = [`Total: ${kcalEnteras(sumarKcal(f))} kcal la receta entera`];
  if (estimados) partes.push(plural(estimados, "ingrediente estimado", "ingredientes estimados"));
  if (dudosos) partes.push(`${plural(dudosos, "dudoso", "dudosos")}: sin kcal/100 g hasta corregirlo`);
  total.textContent = ingredientes.length || !v ? partes.join(" · ") : `Total: ${kcalEnteras(v.kcal_total ?? 0)} kcal la receta entera (de deficit.md)`;
  total.hidden = !ingredientes.length && !v;
  pintarCalculo(f);
}

function pintarCalculo(f) {
  const { olla, peso, calculo, v } = f;
  const conOlla = Boolean(olla.entrada.value);
  peso.texto.textContent = conOlla ? "Olla llena (g)" : "Peso neto (g)";
  const g = comoNumero(peso.entrada.value);
  const tara = conOlla ? datos.ollas.find((o) => String(o.id) === olla.entrada.value).tara_g : 0;
  const neto = g === null || Number.isNaN(g) ? null : g - tara;
  const kcal = f.ingredientes.length ? sumarKcal(f) : (v ? v.kcal_total : null);
  if (neto === null || !kcal) calculo.textContent = "Sin pesar queda provisional: se apunta por fracciones («un cuarto de …») o con las kcal/100 g aproximadas.";
  else if (neto <= 0) calculo.textContent = "La olla llena no puede pesar menos que su tara.";
  else calculo.textContent = `Saldrá a unas ${numero.format(Math.round(kcal / neto * 1000) / 10)} kcal/100 g (peso neto ${numero.format(neto)} g).`;
}

// -- the recipe card: its lines --

function anadirIngrediente(f) {
  f.ingredientes.push({ nombre: "", cantidad: null, unidad: null, kcal: null, estado: "dudoso", aMano: true });
  pintarIngredientes(f);
  f.lista.lastElementChild.querySelector("input").focus();
}

function pintarIngredientes(f) {
  f.lista.replaceChildren(...f.ingredientes.map((i, n) => lineaIngrediente(f, i, n)));
  pintarTotal(f);
}

function lineaIngrediente(f, i, n) {
  const nombreI = campo("Ingrediente", i.nombre);
  // unit 019: the name is the search box, only ingredients; choosing one leaves its grams or units
  const desplegable = buscador({ entrada: nombreI.entrada, solo: "fijo", alElegir: ({ cosa }) => elegirIngrediente(f, i, n, cosa) });
  const quitar = el("button", { type: "button", className: "quitar", textContent: "Quitar" });
  quitar.addEventListener("click", () => { f.ingredientes.splice(n, 1); pintarIngredientes(f); });
  return i.elegido ? lineaElegida(f, i, nombreI, desplegable, quitar) : lineaAMano(f, i, nombreI, desplegable, quitar);
}

function elegirIngrediente(f, i, n, cosa) {
  const propia = unidadPropia(cosa);
  const sirve = i.cantidad > 0 && i.unidad === propia;
  Object.assign(i, { nombre: cosa.nombre, elegido: cosa, estado: "guardado", aMano: false, unidad: propia,
    cantidad: sirve ? i.cantidad : null, kcal: sirve ? cuenta("fijo", cosa, i.cantidad).kcal : null });
  pintarIngredientes(f);
  const linea = f.lista.children[n]; // the new one: the list has just been made again
  if (linea) linea.querySelector(".cuanto-linea input").focus();
}

function lineaAMano(f, i, nombreI, desplegable, quitar) {
  const cant = campo("Cantidad", i.cantidad, "text", numerico);
  const unidad = campo("Unidad", i.unidad);
  const kcal = campo("kcal", i.kcal, "text", numerico);
  const leer = () => {
    const nuevo = comoNumero(kcal.entrada.value);
    if (i.aMano) i.estado = nuevo !== null && !Number.isNaN(nuevo) ? "estimado" : "dudoso";
    if (nuevo !== i.kcal && nuevo !== null && !Number.isNaN(nuevo) && i.estado === "dudoso") i.estado = "estimado";
    if (nombreI.entrada.value.trim() !== i.nombre && i.estado === "dudoso" && nuevo !== null) i.estado = "estimado";
    Object.assign(i, { nombre: nombreI.entrada.value.trim(), cantidad: comoNumero(cant.entrada.value), unidad: unidad.entrada.value.trim() || null, kcal: nuevo,
      proteina_g: null, hidratos_g: null, grasa_g: null }); // unit 098: touched by hand, its macros no longer hold
    pintarTotal(f);
  };
  for (const c of [nombreI, cant, unidad, kcal]) c.entrada.addEventListener("input", leer);
  kcal.entrada.addEventListener("change", () => pintarIngredientes(f));
  // a line written by hand without kcal yet is not «doubtful»: it says what it needs
  const sinKcal = i.aMano && i.estado === "dudoso";
  const marca = el("span", { className: `marca${i.estado === "dudoso" && !sinKcal ? " alerta" : ""}`,
    textContent: sinKcal ? "escribe sus kcal o elige uno guardado" : MARCAS[i.estado] });
  return el("div", { className: `ingrediente${i.estado === "dudoso" && !sinKcal ? " dudosa" : ""}` },
    el("div", { className: "marcas" }, marca), nombreI, desplegable, el("div", { className: "fila" }, cant, unidad, kcal), quitar);
}

// Unit 019 (R6): an ingredient chosen from the saved ones: its grams or units and its kcal, shown at once.
function lineaElegida(f, i, nombreI, desplegable, quitar) {
  nombreI.entrada.readOnly = true;
  const cant = campo(i.unidad === "unidad" ? "Unidades" : "Gramos", i.cantidad === null ? "" : String(i.cantidad), "text", numerico);
  const kcalLinea = el("p", { className: "kcal-linea num" });
  const pintarKcal = () => { kcalLinea.textContent = `${i.kcal === null ? "—" : kcalEnteras(i.kcal)} kcal · ingrediente`; };
  cant.entrada.addEventListener("input", () => {
    const n = comoNumero(cant.entrada.value);
    i.cantidad = n;
    i.kcal = n !== null && !Number.isNaN(n) && n > 0 ? cuenta("fijo", i.elegido, n).kcal : null;
    pintarKcal();
    pintarTotal(f);
  });
  pintarKcal();
  const cambiar = el("button", { type: "button", className: "cambiar", textContent: "Cambiar" });
  cambiar.addEventListener("click", () => {
    Object.assign(i, { elegido: null, aMano: true, estado: i.kcal === null ? "dudoso" : "estimado" });
    pintarIngredientes(f);
  });
  return el("div", { className: "ingrediente elegido" },
    el("div", { className: "marcas" }, el("span", { className: "marca", textContent: MARCAS.guardado })), nombreI, desplegable,
    el("div", { className: "fila dos cuanto-linea" }, cant, kcalLinea), el("div", { className: "acciones" }, cambiar, quitar));
}

// -- the recipe card: saving --

// What is sent: the server recomputes the fixed foods and the kcal/100 g. Correcting a recipe (`corregir`)
// without touching the pot or the weight sends neither, so the net weight it had stays even if the pot's tare
// changed since (unit 028, R5); another batch always sends them.
function cuerpoReceta(f, corregir) {
  const { olla, peso, ingredientes } = f;
  const c = { nombre: f.nombre.entrada.value, alias: alias(f.alias.entrada.value), nota: f.nota.entrada.value,
    kcal_100g_aprox: comoNumero(f.aprox.entrada.value) };
  if (!corregir || olla.entrada.value !== f.pesoAlAbrir[0] || peso.entrada.value !== f.pesoAlAbrir[1]) {
    c.olla_id = olla.entrada.value ? Number(olla.entrada.value) : null;
    const g = comoNumero(peso.entrada.value);
    if (olla.entrada.value) c.peso_lleno_g = g; else c.peso_neto_g = g;
  }
  if (ingredientes.length || f.teniaIngredientes || !f.r) {
    // unit 098: an estimated line keeps its macros (the server takes a saved one's from what is saved)
    c.ingredientes = ingredientes.map((i) => ({ nombre: i.nombre, cantidad: i.cantidad, unidad: i.unidad,
      kcal: i.kcal, dudoso: i.estado === "dudoso", guardado: i.estado === "guardado" ? i.nombre : null,
      ...(i.estado === "estimado" ? { proteina_g: i.proteina_g ?? null, hidratos_g: i.hidratos_g ?? null, grasa_g: i.grasa_g ?? null } : {}) }));
  }
  return c;
}

// Why it cannot be sent yet («»: it can).
function faltaReceta(c) {
  if (!c.nombre.trim()) return "Ponle nombre a la receta.";
  if ([c.peso_lleno_g, c.peso_neto_g, c.kcal_100g_aprox].some((n) => Number.isNaN(n))) return "Revisa los números del peso o de las kcal/100 g.";
  if (c.ingredientes && c.ingredientes.some((i) => !i.nombre || Number.isNaN(i.cantidad) || Number.isNaN(i.kcal))) return "Revisa los ingredientes: hay uno sin nombre o con un número que no vale.";
  return "";
}

async function guardarReceta(f, ruta, extra, texto, corregir = false) {
  const c = { ...cuerpoReceta(f, corregir), ...extra };
  const motivo = faltaReceta(c);
  if (motivo) return motivo;
  const { ok, estado, datos: respuesta } = await api(ruta, c);
  if (ok) { poner(respuesta); cerrar(texto); return ""; }
  if (estado === 409 && respuesta.otra_tanda) { // the name is a recipe already: offer another batch (R12)
    const tanda = el("button", { type: "button", textContent: "Guardar como otra tanda" });
    tanda.addEventListener("click", async () => { f.avisar(await guardarReceta(f, "/api/recetas", { otra_tanda: true }, `Guardada otra tanda de ${c.nombre.trim()}.`)); });
    f.avisar(respuesta.error);
    f.aviso.append(" ", tanda); // after `avisar`, which empties the notice
    return "";
  }
  return respuesta.error ?? "No se ha podido guardar.";
}

// Unit 098 (R-273): what the recipe in use carries, from its ingredients.
function textoMacros(v) {
  const pgh = (m) => `proteína ${numero.format(m.proteina_g)} · hidratos ${numero.format(m.hidratos_g)} · grasa ${numero.format(m.grasa_g)}`;
  if (v.macros_100g) return `Macros por 100 g: ${pgh(v.macros_100g)}`;
  if (v.macros_total) return `Macros de la receta entera: ${pgh(v.macros_total)}`;
  if (v.sin_macros) return `Sin macros: ${plural(v.sin_macros, "ingrediente sin macros", "ingredientes sin macros")}`;
  return "Sin macros: salen de sus ingredientes";
}

function versiones(r, avisar) {
  const filas = r.versiones.slice().reverse().map((v) => {
    const fila = el("div", { className: "version" },
      el("span", { className: "que" }, el("strong", { textContent: `Tanda ${v.numero}` }),
        el("span", { textContent: `${deFecha(v.fecha)} · ${textoEstado(v)}${v.olla ? ` · ${v.olla}` : ""}` })));
    if (v.en_uso) fila.append(el("span", { className: "marca", textContent: "en uso" }));
    else {
      const usar = el("button", { type: "button", className: "cambiar", textContent: "Usar esta" });
      usar.addEventListener("click", async () => {
        usar.disabled = true;
        const { ok, datos: respuesta } = await api(`/api/recetas/${r.id}/version`, { numero: v.numero });
        usar.disabled = false;
        if (!ok) { avisar(respuesta.error ?? "No se ha podido cambiar de tanda."); return; }
        poner(respuesta);
        cerrar(`Desde ahora se usa la tanda ${v.numero} de ${r.nombre}.`);
      });
      fila.append(usar);
    }
    return fila;
  });
  return el("div", { className: "versiones" }, el("p", { className: "titulo-pieza", textContent: "Tandas" }), ...filas);
}

// -- unit 013: how much was taken, logged today, and weighing later ---------------------------------

const sinPesar = (r) => !r.por_revisar && r.en_uso && r.en_uso.estado === "provisional";

function calculadora(tipo, cosa) {
  const porUnidad = tipo === "fijo" && cosa.por === "unidad";
  const cuanto = campo(`¿Cuánto has cogido? (${porUnidad ? "unidades" : "g"})`, "", "text", numerico);
  const resultado = el("p", { className: "resultado num", textContent: "— kcal" });
  resultado.setAttribute("aria-live", "polite");
  const aviso = el("p", { className: "aviso-calc", hidden: true });
  const apuntar = el("button", { type: "button", className: "principal", textContent: "Apuntar en hoy" });
  const avisar = (texto) => { aviso.textContent = texto; aviso.hidden = !texto; };
  let fraccion = null; // unit 019: «Entera · ½ · ⅓ · ¼» of a recipe, instead of grams
  const fr = tipo === "receta" ? fracciones((f) => { fraccion = f; cuanto.entrada.value = ""; pintarResultado(); }) : null;
  const leer = () => {
    if (fraccion !== null) return { n: fraccion, unidad: "receta", ...cuenta(tipo, cosa, fraccion, "receta") };
    const n = comoNumero(cuanto.entrada.value);
    if (n === null || Number.isNaN(n) || n <= 0) return { n, problema: "Escribe cuánto has cogido.", vacio: true };
    return { n, ...cuenta(tipo, cosa, n) };
  };
  function pintarResultado() {
    const c = leer();
    resultado.textContent = c.problema ? "— kcal" : `${kcalEnteras(c.kcal)} kcal${c.provisional ? " · provisional" : ""}`;
    avisar(c.problema && !c.vacio ? c.problema : "");
  }
  cuanto.entrada.addEventListener("input", () => { fraccion = null; if (fr) fr.marcar(null); pintarResultado(); });
  apuntar.addEventListener("click", async () => {
    const c = leer();
    if (c.problema) { avisar(c.problema); return; }
    apuntar.disabled = true;
    avisar("");
    const ruta = `/api/${tipo === "fijo" ? "fijos" : "recetas"}/${cosa.id}/apuntar`;
    const { ok, datos: r } = await api(ruta, c.unidad ? { cantidad: c.n, unidad: c.unidad } : { cantidad: c.n });
    apuntar.disabled = false;
    if (!ok) { avisar(r.error ?? "No se ha podido apuntar: no se ha guardado nada."); return; }
    const a = r.alimento;
    const unidad = a.unidad === "unidad" ? (a.cantidad === 1 ? "unidad" : "unidades") : a.unidad;
    const cuantoFue = a.unidad === "receta" ? textoReceta(a.cantidad) : `${numero.format(a.cantidad)} ${unidad}`;
    cerrar(`Apuntado en hoy: ${a.nombre}, ${cuantoFue}, ${kcalEnteras(a.kcal)} kcal${a.provisional ? " (provisional)" : ""}.`);
  });
  const caja = el("div", { className: "calculadora" });
  if (tipo === "receta" && cosa.en_uso && cosa.en_uso.estado === "definitiva") {
    caja.append(el("p", { className: "estado-receta num", textContent: textoEstado(cosa.en_uso) }));
  }
  if (fr) caja.append(fr.caja);
  caja.append(el("div", { className: "fila-calc" }, cuanto, resultado), aviso, apuntar);
  return caja;
}

// «Pesar ahora» (R-59): the pot and the full pot, or the net weight, sent ALONE to the route that corrects
// the batch in use, so its ingredients, its date and the rest stay as they are.
function pesarAhora(r) {
  const v = r.en_uso;
  const boton = el("button", { type: "button", className: "principal grande", textContent: "Pesar ahora" });
  const ollas = [["", "Sin olla: escribo el peso neto"], ...datos.ollas.map((o) => [String(o.id), `${o.nombre} (${numero.format(o.tara_g)} g)`])];
  const olla = seleccion("Olla", ollas, datos.ollas.length ? String(datos.ollas[0].id) : "");
  const peso = campo("Olla llena (g)", "", "text", numerico);
  const calculo = el("p", { className: "suave calculo" });
  const aviso = el("p", { className: "aviso-calc", hidden: true });
  const avisar = (texto) => { aviso.textContent = texto; aviso.hidden = !texto; };
  const guardar = el("button", { type: "button", className: "principal", textContent: "Guardar el peso" });
  const cancelar = el("button", { type: "button", textContent: "Cancelar" });
  const panel = el("div", { className: "pesar", hidden: true }, el("div", { className: "fila dos" }, olla, peso), calculo, aviso,
    el("div", { className: "acciones" }, guardar, cancelar));
  const pintarCalculo = () => {
    const conOlla = Boolean(olla.entrada.value);
    peso.texto.textContent = conOlla ? "Olla llena (g)" : "Peso neto (g)";
    const g = comoNumero(peso.entrada.value);
    const tara = conOlla ? datos.ollas.find((o) => String(o.id) === olla.entrada.value).tara_g : 0;
    const neto = g === null || Number.isNaN(g) ? null : g - tara;
    if (neto === null) calculo.textContent = "";
    else if (neto <= 0) calculo.textContent = "La olla llena no puede pesar menos que su tara.";
    else calculo.textContent = `Saldrá a unas ${numero.format(Math.round(v.kcal_total / neto * 1000) / 10)} kcal/100 g (peso neto ${numero.format(neto)} g).`;
  };
  olla.entrada.addEventListener("change", pintarCalculo);
  peso.entrada.addEventListener("input", pintarCalculo);
  pintarCalculo();
  boton.addEventListener("click", () => { panel.hidden = false; boton.hidden = true; avisar(""); peso.entrada.focus(); });
  cancelar.addEventListener("click", () => { panel.hidden = true; boton.hidden = false; avisar(""); });
  guardar.addEventListener("click", async () => {
    const g = comoNumero(peso.entrada.value);
    if (g === null || Number.isNaN(g)) { avisar(olla.entrada.value ? "Escribe lo que pesa la olla llena, en gramos." : "Escribe el peso neto, en gramos."); return; }
    const cuerpo = olla.entrada.value ? { olla_id: Number(olla.entrada.value), peso_lleno_g: g } : { olla_id: null, peso_neto_g: g };
    guardar.disabled = true;
    avisar("");
    const { ok, datos: respuesta } = await api(`/api/recetas/${r.id}`, cuerpo);
    guardar.disabled = false;
    if (!ok) { avisar(respuesta.error ?? "No se ha podido guardar el peso."); return; }
    poner(respuesta);
    pintar(); // the card stays open, now weighed
    const ahora = respuesta.receta.en_uso;
    mensaje(`Pesada: ${r.nombre}, ${textoEstado(ahora)}.`, "bien");
  });
  return el("div", { className: "pesar-ahora" },
    el("p", { className: "entera num", textContent: `${kcalEnteras(v.kcal_total)} kcal la receta entera · sin pesar` }),
    boton, panel);
}
