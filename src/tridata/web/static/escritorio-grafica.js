// Unit 140 (REC-75, R-442, R-443): the strips of one session on the computer — HR over the bands of its zones, pace
// (speed on a ride), height and power — drawn in our own SVG (no library: the tests read the SVG, as `grafica.js`)
// with ONE axis for all of them. The mouse reads every strip at once (a vertical line and a label), dragging chooses a
// stretch, the wheel zooms over the mouse and double click shows the whole session again. Units 141-144 reuse
// `crearGrafica` (and its helpers) for the series with zoom, trends and the prediction.
//
// Unit 141 (R-454, R-455): `crearVista` draws the small view of the whole session with the blue window (drag it to
// move the zoom, pull its edges to narrow or widen it); the strips show only what the window covers and, when it is
// 20 minutes or less of a reduced series, ask the API for that stretch at 1 point per second (`pedirSerie`). The reps
// of the session (`datos.repeticiones`) are named under the strips and what the plan asked goes in dotted boxes.

import { svg as el } from "./comun.js";
import { coma } from "./formato.js";

export const IZQ = 56;
export const DER = 34;
const ARRIBA = 8;
const HUECO = 16;
const PIE = 36;
export const ALTO = { pulso: 170, ritmo: 110, altura: 70, potencia: 80 };
export const ORDEN = ["pulso", "ritmo", "altura", "potencia"];
const COLOR_ZONA = ["--z1", "--z2", "--z3", "--z4", "--z5"];
const PARADO = 0.3; // m/s: under this, stopped (no pace), as `analisis_pulso.PARADO`
export const DETALLE_S = 1200; // a window of 20 minutes or less: 1 point per second
const PEDIDO_MAX_S = 1990; // what the API gives at 1 point per second (its `MAX_PUNTOS` is 2.000)
const MINIMO_VENTANA_S = 60;

// -- small helpers, exported for the pages to come ---------------------------------------------------------------

export { el }; // unit 192: the SVG maker is `svg` of comun.js; the desktop pages take it from here as `el`

// A text of a chart at (x, y) in `padre` (unit 190: the desktop pages had a copy each).
export function texto(padre, x, y, contenido, atributos = {}) {
  const e = el("text", { x, y, ...atributos }, padre);
  e.textContent = contenido;
  return e;
}

export { coma }; // unit 153: it lives in formato.js; escritorio.js and escritorio-tendencias.js take it from here

export function mmss(segundos) {
  const s = Math.round(segundos);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export function hms(segundos) {
  const s = Math.round(segundos);
  return `${Math.floor(s / 3600)}:${String(Math.floor(s / 60) % 60).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

/** «0:30» (hours:minutes) in a session of an hour or more, «12:30» (minutes:seconds) in a shorter one. */
export function marcaTiempo(segundos, larga) {
  if (!larga) return mmss(segundos);
  const m = Math.round(segundos / 60);
  return `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`;
}

function percentil(valores, p) {
  const orden = [...valores].sort((a, b) => a - b);
  return orden[Math.min(orden.length - 1, Math.max(0, Math.round((orden.length - 1) * p)))];
}

function rango(valores, { pct = false, margen = 0.08, minimo = 1 } = {}) {
  const v = valores.filter((x) => x != null && Number.isFinite(x));
  if (!v.length) return null;
  let lo = pct ? percentil(v, 0.02) : Math.min(...v);
  let hi = pct ? percentil(v, 0.98) : Math.max(...v);
  if (hi - lo < minimo) { const c = (hi + lo) / 2; lo = c - minimo / 2; hi = c + minimo / 2; }
  const pad = (hi - lo) * margen;
  return [lo - pad, hi + pad];
}

function pasoBonito(span, candidatos, maximo) {
  return candidatos.find((c) => span / c <= maximo) ?? candidatos[candidatos.length - 1];
}

function buscar(xs, valor) {
  // index of the nearest value of the sorted `xs`
  let lo = 0, hi = xs.length - 1;
  while (hi - lo > 1) {
    const m = (lo + hi) >> 1;
    if (xs[m] < valor) lo = m; else hi = m;
  }
  return Math.abs(xs[lo] - valor) <= Math.abs(xs[hi] - valor) ? lo : hi;
}

// -- what the chart and the small view share (unit 192) ------------------------------------------------------------
//
// Each one keeps all that changes in ONE object, `g`, made by `estadoGrafica` / `estadoVista`; the functions below take
// it and read `g.svg`, `g.medidas`, `g.serie`… when they need them: every painting changes them, so none is kept.

/** The x of the mouse in units of the SVG drawn, whatever width the browser gives it. */
function xDelRaton(g, ev) {
  const caja = g.svg.getBoundingClientRect();
  return ((ev.clientX - caja.left) * Number(g.svg.getAttribute("width"))) / caja.width;
}

/** Paints again when the width of the container changes. Answers the observer, to disconnect it (null without one). */
function observarAncho(g, pintar) {
  const observador = typeof ResizeObserver === "function" ? new ResizeObserver(() => {
    if (g.svg && Math.abs(Number(g.svg.getAttribute("width")) - Math.max(320, Math.round(g.contenedor.clientWidth))) > 2) pintar(g);
  }) : null;
  observador?.observe(g.contenedor);
  return observador;
}

/** Puts the SVG just painted in the place of the one before (or in the container, the first time). */
function ponerSvg(g, nuevo) {
  if (g.svg) g.svg.replaceWith(nuevo); else g.contenedor.appendChild(nuevo);
  g.svg = nuevo;
}

// -- the chart ---------------------------------------------------------------------------------------------------

/**
 * `crearGrafica(contenedor, datos, opciones)`.
 * datos: the answer of GET /api/escritorio/sesion/{id} (`serie`, `zonas`, `deporte`, `tiene`, `ventana`).
 * opciones: `eje` ("tiempo" | "km"), `franjas` (Set of the strips to show), `alTramo(desde, hasta)` (seconds; null
 * when the stretch is removed), `alVentana(desde, hasta, resolucion)` (seconds, each time the window or its detail
 * changes) and `pedirSerie(desde, hasta)` (a Promise of the `serie` of that stretch, for the detail).
 * Answers `{ponerEje, ponerFranjas, ponerTramo, ponerVentana, disponibles, destruir}`.
 */
export function crearGrafica(contenedor, datos, opciones = {}) {
  const g = estadoGrafica(contenedor, datos, opciones);
  const observador = observarAncho(g, pintarGrafica);
  pintarGrafica(g);
  return {
    disponibles: g.disponibles,
    ponerEje(nuevo) {
      g.eje = ejePosible(datos, nuevo);
      g.ventana = null;
      pintarGrafica(g);
    },
    ponerFranjas(nuevas) { g.franjas = new Set(nuevas); pintarGrafica(g); },
    ponerTramo(desde, hasta) { g.tramo = desde == null ? null : { desde, hasta }; pintarGrafica(g); },
    ponerVentana(desde, hasta) {
      // seconds of the timer, whatever the axis; the whole when it covers all of it
      if (desde <= 0 && hasta >= g.fin) g.ventana = dominio(g);
      else g.ventana = g.eje === "km" ? [kmEn(g, desde), kmEn(g, hasta)] : [desde, hasta];
      pintarGrafica(g);
    },
    destruir() {
      observador?.disconnect();
      clearTimeout(g.temporizador);
      g.pedido++; // a detail still on its way is dropped
      g.svg?.remove();
      g.svg = null;
      g.etiqueta.remove();
    },
  };
}

/** All the chart knows: what comes from the session and never changes, and what each gesture or painting changes. */
function estadoGrafica(contenedor, datos, opciones) {
  const base = datos.serie;
  const bici = datos.deporte === "bici";
  const fin = datos.ventana.fin;
  const valor = valoresDe(base, bici);
  const km = kmConocidos(base);
  const kmDe = km.map((i) => base.km[i]);
  return {
    contenedor, datos, opciones, base, bici, fin,
    larga: fin >= 3600,
    reps: datos.repeticiones || [],
    reducida: base.t.length > 1 && fin / base.t.length > 1.05,
    disponibles: franjasDisponibles(datos, valor),
    rangos: rangosDe(base, valor, bici),
    // `kmDe`/`tDe` convert the axis (over the whole); `conKm`/`kmVista` find the nearest point of the series drawn
    kmDe, tDe: km.map((i) => base.t[i]),
    // the series drawn: the whole (maybe reduced) or, zoomed in, the stretch at 1 point per second
    serie: base, n: base.t.length, valor, conKm: km, kmVista: kmDe,
    detalle: null, // {desde, hasta, serie}
    pedido: 0, temporizador: null, emitido: "",
    eje: ejePosible(datos, opciones.eje),
    franjas: new Set(opciones.franjas ?? ORDEN),
    ventana: null, // [desde, hasta] in units of the axis
    tramo: null, // {desde, hasta} in seconds
    arrastre: null,
    svg: null, cursor: null, temporal: null, medidas: null,
    etiqueta: crearEtiqueta(),
  };
}

function crearEtiqueta() {
  const etiqueta = document.createElement("div");
  etiqueta.className = "etiqueta-punto";
  etiqueta.hidden = true;
  return etiqueta;
}

// -- the chart: the series and its axes --

const ejePosible = (datos, eje) => (eje === "km" && datos.tiene.gps ? "km" : "tiempo");

/** What each strip draws of a series: the pace in s/km (km/h on a ride), without the points where one is stopped. */
function valoresDe(s, bici) {
  return {
    pulso: s.pulso,
    ritmo: s.velocidad.map((v) => (v == null || v < PARADO ? null : bici ? v * 3.6 : 1000 / v)),
    altura: s.altura,
    potencia: s.potencia,
  };
}

/** The indexes of the points with a km: only where there is one (a treadmill has none). */
function kmConocidos(s) {
  const indices = [];
  for (let i = 0; i < s.t.length; i++) if (s.km[i] != null) indices.push(i);
  return indices;
}

function franjasDisponibles(datos, valor) {
  return new Set(ORDEN.filter((f) => {
    if (f === "altura" && !datos.tiene.altura) return false;
    if (f === "potencia" && !datos.tiene.potencia) return false;
    return valor[f].some((x) => x != null);
  }));
}

function rangosDe(serie, valor, bici) {
  return {
    pulso: rango(serie.pulso, { margen: 0.06, minimo: 20 }),
    ritmo: rango(valor.ritmo, { pct: true, minimo: bici ? 4 : 30 }),
    altura: rango(serie.altura, { margen: 0.1, minimo: 10 }),
    potencia: rango(serie.potencia, { pct: true, minimo: 40 }),
  };
}

function usarSerie(g, s) {
  if (s === g.serie) return;
  g.serie = s;
  g.n = s.t.length;
  g.valor = valoresDe(s, g.bici);
  g.conKm = kmConocidos(s);
  g.kmVista = g.conKm.map((i) => s.km[i]);
}

const dominio = (g) => (g.eje === "km" ? [g.kmDe[0] ?? 0, g.kmDe[g.kmDe.length - 1] ?? 1] : [0, g.fin]);
const xsDe = (g) => (g.eje === "km" ? g.serie.km : g.serie.t);
const kmEn = (g, t) => (g.kmDe.length ? g.kmDe[buscar(g.tDe, t)] : null);
const tEn = (g, km) => (g.kmDe.length ? g.tDe[buscar(g.kmDe, km)] : 0);
const aEje = (g, t) => (g.eje === "km" ? kmEn(g, t) : t);
const aSegundos = (g, x) => (g.eje === "km" ? tEn(g, x) : x);
const enSegundos = (g) => [Math.round(aSegundos(g, g.ventana[0])), Math.round(aSegundos(g, g.ventana[1]))];

/** How many seconds the window covers. */
function spanSegundos(g) {
  const [d, h] = g.ventana;
  return g.eje === "km" ? aSegundos(g, h) - aSegundos(g, d) : h - d;
}

function escalaX(g) {
  const [d, h] = g.ventana;
  const { x0, x1 } = g.medidas;
  return { a: (v) => x0 + ((v - d) / (h - d)) * (x1 - x0), de: (x) => d + ((x - x0) / (x1 - x0)) * (h - d) };
}

const dentroDeX = (g, x) => Math.max(g.medidas.x0, Math.min(g.medidas.x1, x));

// -- the chart: the detail at 1 point per second --

function elegirSerie(g) {
  // the detail when it covers the window; else the whole, and the detail is asked when the window is short
  const [sd, sh] = enSegundos(g);
  const cubre = g.detalle && sd >= g.detalle.desde && sh <= g.detalle.hasta;
  usarSerie(g, cubre ? g.detalle.serie : g.base);
  if (!cubre && g.reducida && sh - sd <= DETALLE_S && g.opciones.pedirSerie) {
    clearTimeout(g.temporizador);
    g.temporizador = setTimeout(() => pedirDetalle(g, sd, sh), 120);
  }
}

function pedirDetalle(g, sd, sh) {
  // the window with as much around it as still comes at 1 point per second: small moves need no new request
  const largo = Math.min(PEDIDO_MAX_S, g.fin);
  const margen = Math.max(0, Math.floor((largo - (sh - sd)) / 2));
  const hasta = Math.min(g.fin, Math.max(0, sd - margen) + largo);
  const desde = Math.max(0, hasta - largo);
  const yo = ++g.pedido;
  g.opciones.pedirSerie(desde, hasta).then((s) => {
    if (yo !== g.pedido || !s || !g.svg) return; // a late answer, or the chart is gone
    g.detalle = { desde, hasta, serie: s };
    pintarGrafica(g);
  }).catch(() => {});
}

/** Seconds between two points of what the window shows (null without points). */
function resolucion(g) {
  const [sd, sh] = enSegundos(g);
  let cuantos = 0;
  for (const t of g.serie.t) if (t >= sd && t < sh) cuantos++;
  return cuantos ? Math.max(1, Math.round((sh - sd) / cuantos)) : null;
}

function avisarVentana(g, res) {
  const [sd, sh] = enSegundos(g);
  const clave = `${sd}-${sh}-${res}`;
  if (clave === g.emitido) return;
  g.emitido = clave;
  g.opciones.alVentana?.(sd, sh, res);
}

// -- the chart: painting, one function per layer (`capa` is the <g> where it draws) --

function pintarGrafica(g) {
  const ancho = Math.max(320, Math.round(g.contenedor.clientWidth || 900));
  const visibles = ORDEN.filter((f) => g.franjas.has(f) && g.disponibles.has(f) && g.rangos[f]);
  let y = ARRIBA;
  const sitios = visibles.map((f) => { const s = { f, top: y, alto: ALTO[f] }; y += ALTO[f] + HUECO; return s; });
  const base = visibles.length ? y - HUECO : ARRIBA + 40;
  if (!g.ventana) g.ventana = dominio(g);
  elegirSerie(g);
  const res = resolucion(g);
  g.medidas = { x0: IZQ, x1: ancho - DER, base };
  const nuevo = lienzo(g, ancho, base + PIE, res);
  const escX = escalaX(g).a;
  for (const s of sitios) pintarFranja(g, el("g", { class: "franja", "data-franja": s.f }, nuevo), s, escX);
  pintarEjeX(g, el("g", { class: "eje-x" }, nuevo), escX);
  pintarReps(g, el("g", { class: "capa-reps" }, nuevo), escX);
  pintarTramo(g, el("g", { class: "capa-tramo" }, nuevo), escX);
  g.temporal = el("rect", { class: "arrastre", y: ARRIBA, height: base - ARRIBA, width: 0, x: 0, display: "none" }, nuevo);
  g.cursor = el("line", { class: "cursor", y1: ARRIBA, y2: base, x1: 0, x2: 0, display: "none" }, nuevo);
  ponerSvg(g, nuevo);
  if (!g.etiqueta.isConnected) g.contenedor.appendChild(g.etiqueta);
  escucharGrafica(g);
  avisarVentana(g, res);
}

/** The empty <svg>; its `data-` say what it shows (the tests read them). */
function lienzo(g, ancho, alto, res) {
  return el("svg", { class: "franjas", width: ancho, height: alto, viewBox: `0 0 ${ancho} ${alto}`,
                     role: "img", "aria-label": "Pulso, ritmo y altura de la sesión, con un solo eje",
                     "data-x0": IZQ, "data-x1": ancho - DER, "data-eje": g.eje,
                     "data-desde": formatoVentana(g, g.ventana[0]), "data-hasta": formatoVentana(g, g.ventana[1]),
                     "data-resolucion": res ?? "" });
}

function formatoVentana(g, v) {
  return g.eje === "km" ? String(Math.round(v * 1000) / 1000) : String(Math.round(v));
}

function pintarFranja(g, capa, { f, top, alto }, escX) {
  const [lo, hi] = g.rangos[f];
  const invertido = f === "ritmo" && !g.bici; // a faster pace, higher
  const escY = (v) => {
    const r = Math.min(1, Math.max(0, (v - lo) / (hi - lo)));
    return invertido ? top + r * alto : top + alto - r * alto;
  };
  if (f === "pulso" && g.datos.zonas) pintarZonas(g, capa, escY);
  pintarMarcasY(g, capa, f, escY);
  pintarCajas(g, capa, f, escX, escY);
  const unidad = { pulso: "ppm", ritmo: g.bici ? "km/h" : "/km", altura: "", potencia: "W" }[f];
  if (unidad) el("text", { class: "unidad", x: 4, y: top + alto / 2 + 3 }, capa).textContent = unidad;
  const linea = camino(g, g.valor[f], escX, escY);
  if (f === "altura") pintarArea(g, capa, linea, top + alto);
  else el("path", { class: `linea-${f}`, d: linea }, capa);
}

function pintarZonas(g, capa, escY) {
  const { zonas } = g.datos;
  const { x0, x1 } = g.medidas;
  const [lo, hi] = g.rangos.pulso;
  zonas.forEach((z, i) => {
    const desde = i === 0 ? lo : Math.max(lo, z[0]);
    const hasta = i === 4 ? hi : Math.min(hi, zonas[i + 1][0]);
    const y1 = escY(Math.min(hi, Math.max(lo, hasta))), y2 = escY(Math.max(lo, Math.min(hi, desde)));
    el("rect", { class: "banda-zona", x: x0, y: y1, width: x1 - x0,
                 height: Math.max(0, y2 - y1), fill: `var(${COLOR_ZONA[i]})`, "fill-opacity": i === 0 ? 0.12 : 0.14 }, capa);
    if (y2 - y1 > 9) {
      el("text", { class: "nombre-zona", x: x1 + 6, y: (y1 + y2) / 2 + 3, fill: `var(${COLOR_ZONA[i]})` }, capa)
        .textContent = `Z${i + 1}`;
    }
  });
}

function pintarMarcasY(g, capa, f, escY) {
  const [lo, hi] = g.rangos[f];
  const paso = pasoY(f, hi - lo, g.bici);
  const primero = Math.ceil(lo / paso) * paso;
  for (let v = primero; v <= hi; v += paso) {
    const y = escY(v);
    el("line", { class: "rejilla", x1: g.medidas.x0, x2: g.medidas.x1, y1: y, y2: y }, capa);
    el("text", { class: "eje", x: IZQ - 6, y: y + 3, "text-anchor": "end" }, capa).textContent = formatoY(f, v, g.bici);
  }
}

function pasoY(f, span, bici) {
  if (f === "pulso") return pasoBonito(span, [5, 10, 20, 40], 4);
  if (f === "ritmo") return bici ? pasoBonito(span, [1, 2, 5, 10], 3) : pasoBonito(span, [5, 10, 15, 30, 60, 120], 3);
  if (f === "altura") return pasoBonito(span, [1, 2, 5, 10, 20, 50, 100, 200, 500], 2);
  return pasoBonito(span, [10, 20, 50, 100, 200], 3); // potencia
}

function formatoY(f, v, bici) {
  if (f === "ritmo" && !bici) return mmss(v);
  return f === "altura" ? `${Math.round(v)} m` : String(Math.round(v));
}

function pintarCajas(g, capa, f, escX, escY) {
  // what the plan asked, in dotted boxes: the range of pace (or speed) and the HR range when it asked a zone
  if (f !== "ritmo" && f !== "pulso") return;
  for (const r of g.reps) {
    const o = r.objetivo;
    const pedido = f === "pulso" ? o?.pulso : o?.ritmo && (g.bici ? o.ritmo.map((s) => 3600 / s) : o.ritmo);
    if (!pedido) continue;
    const a = Math.max(g.medidas.x0, escX(aEje(g, r.inicio_s)));
    const b = Math.min(g.medidas.x1, escX(aEje(g, r.fin_s)));
    if (b <= a) continue;
    const y1 = escY(pedido[0]), y2 = escY(pedido[1]);
    el("rect", { class: "caja-plan", x: a, y: Math.min(y1, y2), width: b - a, height: Math.max(2, Math.abs(y2 - y1)),
                 "data-rep": r.n }, capa);
  }
}

/** The `d` of the line of these values: broken where one is missing, and only what the window shows. */
function camino(g, ys, escX, escY) {
  const xs = xsDe(g);
  const [d, h] = g.ventana;
  let s = "", abierto = false;
  for (let i = 0; i < g.n; i++) {
    const x = xs[i], y = ys[i];
    if (x == null || y == null) { abierto = false; continue; }
    if (x < d && (xs[i + 1] == null || xs[i + 1] < d)) continue;
    if (x > h && (xs[i - 1] == null || xs[i - 1] > h)) { abierto = false; continue; }
    s += `${abierto ? "L" : "M"}${escX(x).toFixed(1)} ${escY(y).toFixed(1)}`;
    abierto = true;
  }
  return s;
}

/** The height is filled: its line, closed down to the foot of its strip. */
function pintarArea(g, capa, linea, base) {
  if (!linea) return;
  const primeros = linea.match(/^M([\d.-]+)/);
  const ultimos = linea.match(/([\d.-]+) [\d.-]+$/);
  const relleno = `${linea}L${ultimos ? ultimos[1] : g.medidas.x1} ${base}L${primeros ? primeros[1] : g.medidas.x0} ${base}Z`;
  el("path", { class: "area-altura", d: relleno }, capa);
}

function pintarEjeX(g, capa, escX) {
  const { x0, x1, base } = g.medidas;
  const [d, h] = g.ventana;
  const span = h - d;
  let paso, formato;
  if (g.eje === "km") {
    paso = pasoBonito(span, [0.1, 0.2, 0.5, 1, 2, 5, 10, 20], 9);
    formato = (v) => (paso < 1 ? coma(v, 1) : String(Math.round(v)));
  } else {
    paso = pasoBonito(span, [30, 60, 120, 300, 600, 900, 1200, 1800, 3600, 7200], 9);
    formato = (v) => marcaTiempo(v, g.larga);
  }
  el("line", { class: "base-eje", x1: x0, x2: x1, y1: base, y2: base }, capa);
  for (let v = Math.ceil(d / paso - 1e-9) * paso; v <= h + 1e-9; v += paso) {
    el("text", { class: "etiqueta-x", x: escX(v), y: base + 14, "text-anchor": "middle" }, capa).textContent = formato(v);
  }
  el("text", { class: "titulo-eje-x", x: x1, y: base + 30, "text-anchor": "end" }, capa)
    .textContent = g.eje === "km" ? "km" : "tiempo";
}

function pintarReps(g, capa, escX) {
  const { x0, x1, base } = g.medidas;
  for (const r of g.reps) {
    const centro = escX(aEje(g, (r.inicio_s + r.fin_s) / 2));
    if (centro < x0 || centro > x1 - 50) continue; // the right corner is the axis's title
    el("text", { class: "rep-nombre", x: centro, y: base + 26, "text-anchor": "middle" }, capa).textContent = `Rep ${r.n}`;
  }
}

function pintarTramo(g, capa, escX) {
  if (!g.tramo) return;
  const { base } = g.medidas;
  const a = dentroDeX(g, escX(aEje(g, g.tramo.desde)));
  const b = dentroDeX(g, escX(aEje(g, g.tramo.hasta)));
  el("rect", { class: "tramo", x: Math.min(a, b), y: ARRIBA, width: Math.abs(b - a), height: base - ARRIBA }, capa);
  for (const x of [a, b]) el("line", { class: "borde-tramo", x1: x, x2: x, y1: ARRIBA, y2: base }, capa);
}

// -- the chart: reading a point, and its label --

function leerPunto(g, ev) {
  const x = xDelRaton(g, ev);
  if (x < g.medidas.x0 || x > g.medidas.x1) return null;
  const v = escalaX(g).de(x);
  const xs = xsDe(g);
  let mejor = -1;
  // the nearest point of the axis (the series is sorted by time; km may have holes)
  if (g.eje === "km") {
    if (!g.kmVista.length) return null;
    mejor = g.conKm[buscar(g.kmVista, v)];
  } else {
    mejor = buscar(g.serie.t, v);
  }
  if (!Number.isFinite(Math.abs(xs[mejor] - v))) return null;
  // time is read where the mouse is (rounded to what a pixel can tell); the rest, from the nearest point
  const t = g.eje === "km" ? g.serie.t[mejor] : v;
  return { i: mejor, x: g.eje === "km" ? escalaX(g).a(xs[mejor]) : x, t };
}

function redondeoLectura(g) {
  const span = spanSegundos(g);
  return span > 1800 ? 10 : span > 600 ? 5 : 1;
}

function mostrarEtiqueta(g, { i, x, t }) {
  // x2 a hair off x1: a perfectly vertical line has a box 0 wide, and the browser counts it as not shown
  g.cursor.setAttribute("x1", x); g.cursor.setAttribute("x2", x + 0.01); g.cursor.removeAttribute("display");
  const { titulo, pulso, ritmo, resto } = textosDelPunto(g, i, t);
  g.etiqueta.replaceChildren();
  const b = document.createElement("b");
  b.textContent = titulo;
  const p = document.createElement("span"); p.className = "e-pulso"; p.textContent = pulso;
  const rr = document.createElement("span"); rr.className = "e-ritmo"; rr.textContent = ritmo;
  g.etiqueta.append(b, document.createElement("br"), p, document.createElement("br"), rr, document.createTextNode(resto));
  g.etiqueta.hidden = false;
  colocarEtiqueta(g, x);
}

/** What the label says of the point `i` at the second `t`; inside a rep, its number, its second and its target. */
function textosDelPunto(g, i, t) {
  const { serie } = g;
  const zona = serie.zona[i] ? ` · Z${serie.zona[i]}` : "";
  const km = serie.km[i] != null ? ` · km ${coma(serie.km[i], 1)}` : "";
  const r = g.valor.ritmo[i];
  const ritmo = r == null ? "parado" : g.bici ? `${coma(r, 1)} km/h` : `${mmss(r)} /km`;
  const altura = serie.altura[i] != null ? ` · ${Math.round(serie.altura[i])} m` : "";
  const potencia = serie.potencia[i] != null ? ` · ${Math.round(serie.potencia[i])} W` : "";
  const paso = redondeoLectura(g);
  const segundo = Math.round(t / paso) * paso;
  const tiempo = g.larga ? hms(segundo) : mmss(segundo);
  const enRep = g.reps.find((rep) => t >= rep.inicio_s && t < rep.fin_s);
  const objetivo = enRep?.objetivo?.ritmo && enRep.objetivo.texto
    ? ` · objetivo ${enRep.objetivo.texto.replace(/^a /, "").replace(/ \/km$/, "")}` : "";
  return {
    titulo: enRep ? `Rep ${enRep.n} · segundo ${Math.round(t - enRep.inicio_s)} · ${tiempo}` : `${tiempo}${km}`,
    pulso: serie.pulso[i] != null ? `${Math.round(serie.pulso[i])} ppm${zona}` : "sin pulso",
    ritmo: `${ritmo}${objetivo}`,
    resto: `${altura}${potencia}`,
  };
}

/** The label at the right of the point; past the 60 % of the width, at its left. */
function colocarEtiqueta(g, x) {
  const escala = g.svg.getBoundingClientRect().width / Number(g.svg.getAttribute("width"));
  const px = x * escala;
  const ancho = g.contenedor.clientWidth;
  const { style } = g.etiqueta;
  if (px > ancho * 0.6) { style.left = ""; style.right = `${ancho - px + 12}px`; }
  else { style.right = ""; style.left = `${px + 12}px`; }
}

function esconderEtiqueta(g) {
  if (g.cursor) g.cursor.setAttribute("display", "none");
  g.etiqueta.hidden = true;
}

// -- the chart: the mouse, one function per gesture --

function escucharGrafica(g) {
  g.svg.addEventListener("pointermove", (ev) => moverRaton(g, ev));
  g.svg.addEventListener("pointerleave", () => { if (!g.arrastre) esconderEtiqueta(g); });
  g.svg.addEventListener("pointerdown", (ev) => empezarTramo(g, ev));
  g.svg.addEventListener("pointerup", () => soltarTramo(g));
  g.svg.addEventListener("dblclick", (ev) => verTodo(g, ev));
  g.svg.addEventListener("wheel", (ev) => zoomConRueda(g, ev), { passive: false });
}

function moverRaton(g, ev) {
  const punto = leerPunto(g, ev);
  if (g.arrastre) estirarTramo(g, dentroDeX(g, xDelRaton(g, ev)));
  if (punto) mostrarEtiqueta(g, punto); else esconderEtiqueta(g);
}

function empezarTramo(g, ev) {
  if (ev.button !== 0) return;
  const x = xDelRaton(g, ev);
  if (x < g.medidas.x0 || x > g.medidas.x1) return;
  g.arrastre = { x0: x, x1: x, movido: false };
  g.svg.setPointerCapture?.(ev.pointerId);
}

function estirarTramo(g, x) {
  const { arrastre, temporal } = g;
  arrastre.x1 = x;
  // under 4 px of the screen it is still a click
  if (Math.abs(arrastre.x1 - arrastre.x0) > 4 * Number(g.svg.getAttribute("width")) / g.svg.getBoundingClientRect().width) {
    arrastre.movido = true;
    temporal.setAttribute("x", Math.min(arrastre.x0, x));
    temporal.setAttribute("width", Math.abs(x - arrastre.x0));
    temporal.removeAttribute("display");
  }
}

function soltarTramo(g) {
  const a = g.arrastre;
  g.arrastre = null;
  g.temporal.setAttribute("display", "none");
  if (!a || !a.movido) return;
  const esc = escalaX(g);
  const s0 = ajustarSegundos(g, aSegundos(g, esc.de(Math.min(a.x0, a.x1))));
  const s1 = ajustarSegundos(g, aSegundos(g, esc.de(Math.max(a.x0, a.x1))));
  if (s1 <= s0) return;
  g.tramo = { desde: s0, hasta: s1 };
  pintarGrafica(g);
  g.opciones.alTramo?.(s0, s1);
}

function ajustarSegundos(g, segundos) {
  // the stretch snaps to what the eye can choose at this zoom: 30 s, 10 s or 1 s
  const span = spanSegundos(g);
  const paso = span > 1800 ? 30 : span > 600 ? 10 : 1;
  return Math.max(0, Math.min(g.fin, Math.round(segundos / paso) * paso));
}

function verTodo(g, ev) {
  ev.preventDefault();
  g.ventana = dominio(g);
  const habia = g.tramo !== null;
  g.tramo = null;
  pintarGrafica(g);
  if (habia) g.opciones.alTramo?.(null, null);
}

function zoomConRueda(g, ev) {
  ev.preventDefault();
  const v = escalaX(g).de(dentroDeX(g, xDelRaton(g, ev)));
  const factor = ev.deltaY < 0 ? 0.75 : 1 / 0.75;
  const [dd, dh] = dominio(g);
  const minimo = g.eje === "km" ? 0.2 : 60;
  let [d, h] = g.ventana;
  d = v - (v - d) * factor;
  h = v + (h - v) * factor;
  if (h - d < minimo) { const c = (d + h) / 2; d = c - minimo / 2; h = c + minimo / 2; }
  if (h - d >= dh - dd) { d = dd; h = dh; }
  if (d < dd) { h += dd - d; d = dd; }
  if (h > dh) { d -= h - dh; h = dh; }
  g.ventana = [Math.max(dd, d), Math.min(dh, h)];
  pintarGrafica(g);
}

// -- the small view of the whole session (unit 141, R-454) ---------------------------------------------------------

const ALTO_VISTA = 78;
const BORDE_ASA = 9; // px around an edge of the window that pull it

/**
 * `crearVista(contenedor, datos, opciones)`: HR and pace of the whole session, its reps shaded and the blue window.
 * Dragging the window moves it, pulling its edges narrows or widens it (at least a minute), pressing outside it takes
 * it there. opciones: `alMover(desde, hasta)` (whole seconds, while it moves). Answers `{ponerVentana, destruir}`.
 */
export function crearVista(contenedor, datos, opciones = {}) {
  const g = estadoVista(contenedor, datos, opciones);
  const observador = observarAncho(g, pintarVista);
  pintarVista(g);
  return {
    ponerVentana(desde, hasta) {
      if (g.arrastre) return; // the window is in the hand: what it says is already this
      g.ventana = [Math.max(0, desde), Math.min(g.fin, hasta)];
      colocarVentana(g);
    },
    destruir() { observador?.disconnect(); g.svg?.remove(); g.svg = null; },
  };
}

function estadoVista(contenedor, datos, opciones) {
  const { serie } = datos;
  const fin = datos.ventana.fin;
  const velocidad = serie.velocidad.map((v) => (v == null || v < PARADO ? null : v));
  return {
    contenedor, opciones, serie, fin, velocidad,
    larga: fin >= 3600,
    reps: datos.repeticiones || [],
    rangos: { pulso: rango(serie.pulso, { margen: 0.08, minimo: 20 }), ritmo: rango(velocidad, { pct: true, minimo: 0.5 }) },
    ventana: [0, fin], // seconds
    arrastre: null, // {modo: "izq" | "der" | "mover", x0, ventana}
    svg: null, caja: null, asas: [], medidas: null,
  };
}

const vistaAX = (g, t) => g.medidas.x0 + (t / g.fin) * (g.medidas.x1 - g.medidas.x0);
const vistaDeX = (g, x) => ((x - g.medidas.x0) / (g.medidas.x1 - g.medidas.x0)) * g.fin;

function pintarVista(g) {
  const ancho = Math.max(320, Math.round(g.contenedor.clientWidth || 900));
  g.medidas = { x0: IZQ, x1: ancho - DER, top: 6, alto: ALTO_VISTA - 26 };
  const { x0, x1, top, alto } = g.medidas;
  const nuevo = el("svg", { class: "vista-general", width: ancho, height: ALTO_VISTA, viewBox: `0 0 ${ancho} ${ALTO_VISTA}`,
                            role: "img", "aria-label": "Toda la sesión, con la ventana del zoom",
                            "data-x0": x0, "data-x1": x1, "data-fin": g.fin });
  for (const r of g.reps) {
    el("rect", { class: "rep-sombra", x: vistaAX(g, r.inicio_s), y: top,
                 width: Math.max(1, vistaAX(g, r.fin_s) - vistaAX(g, r.inicio_s)), height: alto, "data-rep": r.n }, nuevo);
  }
  if (g.rangos.ritmo) el("path", { class: "vista-ritmo", d: lineaVista(g, g.velocidad, g.rangos.ritmo) }, nuevo);
  if (g.rangos.pulso) el("path", { class: "vista-pulso", d: lineaVista(g, g.serie.pulso, g.rangos.pulso) }, nuevo);
  el("line", { class: "base-eje", x1: x0, x2: x1, y1: top + alto, y2: top + alto }, nuevo);
  el("text", { class: "etiqueta-x", x: x0, y: ALTO_VISTA - 6 }, nuevo).textContent = g.larga ? "0:00:00" : "0:00";
  el("text", { class: "etiqueta-x", x: x1, y: ALTO_VISTA - 6, "text-anchor": "end" }, nuevo)
    .textContent = g.larga ? hms(g.fin) : mmss(g.fin);
  g.caja = el("rect", { class: "ventana", y: top - 3, height: alto + 6, rx: 6 }, nuevo);
  g.asas = ["izq", "der"].map((lado) => el("rect", { class: "asa", "data-asa": lado, y: top + alto / 2 - 10, width: 6,
                                                     height: 20, rx: 3 }, nuevo));
  ponerSvg(g, nuevo);
  colocarVentana(g);
  escucharVista(g);
}

function lineaVista(g, valores, [lo, hi]) {
  const { top, alto } = g.medidas;
  let d = "", abierto = false;
  for (let i = 0; i < g.serie.t.length; i++) {
    const v = valores[i];
    if (v == null) { abierto = false; continue; }
    const r = Math.min(1, Math.max(0, (v - lo) / (hi - lo)));
    d += `${abierto ? "L" : "M"}${vistaAX(g, g.serie.t[i]).toFixed(1)} ${(top + alto - r * alto).toFixed(1)}`;
    abierto = true;
  }
  return d;
}

function colocarVentana(g) {
  const { caja, asas, ventana } = g;
  const a = vistaAX(g, ventana[0]), b = vistaAX(g, ventana[1]);
  caja.setAttribute("x", a);
  caja.setAttribute("width", Math.max(1, b - a));
  caja.setAttribute("data-desde", String(Math.round(ventana[0])));
  caja.setAttribute("data-hasta", String(Math.round(ventana[1])));
  asas[0].setAttribute("x", a - 3);
  asas[1].setAttribute("x", b - 3);
}

function moverVentana(g, d, h) {
  g.ventana = [Math.round(d), Math.round(h)];
  colocarVentana(g);
  g.opciones.alMover?.(g.ventana[0], g.ventana[1]);
}

function escucharVista(g) {
  g.svg.addEventListener("pointerdown", (ev) => cogerVentana(g, ev));
  g.svg.addEventListener("pointermove", (ev) => arrastrarVentana(g, ev));
  const soltar = () => { g.arrastre = null; };
  g.svg.addEventListener("pointerup", soltar);
  g.svg.addEventListener("pointercancel", soltar);
}

function cogerVentana(g, ev) {
  if (ev.button !== 0) return;
  ev.preventDefault();
  const x = xDelRaton(g, ev);
  const a = vistaAX(g, g.ventana[0]), b = vistaAX(g, g.ventana[1]);
  const escala = Number(g.svg.getAttribute("width")) / g.svg.getBoundingClientRect().width;
  const borde = BORDE_ASA * escala;
  let modo;
  if (Math.abs(x - a) <= borde && Math.abs(x - a) <= Math.abs(x - b)) modo = "izq";
  else if (Math.abs(x - b) <= borde) modo = "der";
  else if (x > a && x < b) modo = "mover";
  else {
    // pressing outside takes the window there, centred, and it can go on being dragged
    const largo = g.ventana[1] - g.ventana[0];
    const centro = Math.max(largo / 2, Math.min(g.fin - largo / 2, vistaDeX(g, x)));
    moverVentana(g, centro - largo / 2, centro + largo / 2);
    modo = "mover";
  }
  g.arrastre = { modo, x0: x, ventana: [...g.ventana] };
  g.svg.setPointerCapture?.(ev.pointerId);
}

function arrastrarVentana(g, ev) {
  const { arrastre } = g;
  const x = xDelRaton(g, ev);
  g.svg.style.cursor = cursorVista(g, x);
  if (!arrastre) return;
  const t = Math.max(0, Math.min(g.fin, vistaDeX(g, x)));
  const [d0, h0] = arrastre.ventana;
  if (arrastre.modo === "izq") moverVentana(g, Math.min(t, h0 - MINIMO_VENTANA_S), h0);
  else if (arrastre.modo === "der") moverVentana(g, d0, Math.max(t, d0 + MINIMO_VENTANA_S));
  else {
    const largo = h0 - d0;
    const d = Math.max(0, Math.min(g.fin - largo, d0 + vistaDeX(g, x) - vistaDeX(g, arrastre.x0)));
    moverVentana(g, d, d + largo);
  }
}

/** The pointer says what pressing there would do: pull an edge, move the window or take it there. */
function cursorVista(g, x) {
  if (g.arrastre) return g.arrastre.modo === "mover" ? "grabbing" : "ew-resize";
  const a = vistaAX(g, g.ventana[0]), b = vistaAX(g, g.ventana[1]);
  if (Math.abs(x - a) <= BORDE_ASA || Math.abs(x - b) <= BORDE_ASA) return "ew-resize";
  return x > a && x < b ? "grab" : "pointer";
}
