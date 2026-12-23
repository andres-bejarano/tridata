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

import { coma } from "./formato.js";

const NS = "http://www.w3.org/2000/svg";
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

export function el(nombre, atributos = {}, padre = null) {
  const e = document.createElementNS(NS, nombre);
  for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
  if (padre) padre.appendChild(e);
  return e;
}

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
  const base = datos.serie;
  const bici = datos.deporte === "bici";
  const fin = datos.ventana.fin;
  const larga = fin >= 3600;
  const reps = datos.repeticiones || [];
  const aValor = (s) => ({
    pulso: s.pulso,
    ritmo: s.velocidad.map((v) => (v == null || v < PARADO ? null : bici ? v * 3.6 : 1000 / v)),
    altura: s.altura,
    potencia: s.potencia,
  });
  // the series drawn: the whole (maybe reduced) or, zoomed in, the stretch at 1 point per second
  let serie = base, n = base.t.length, valor = aValor(base);
  const reducida = base.t.length > 1 && fin / base.t.length > 1.05;
  let detalle = null; // {desde, hasta, serie}
  let pedido = 0, temporizador = null, emitido = "";
  const disponibles = new Set(ORDEN.filter((f) => {
    if (f === "altura" && !datos.tiene.altura) return false;
    if (f === "potencia" && !datos.tiene.potencia) return false;
    return valor[f].some((x) => x != null);
  }));
  const rangos = {
    pulso: rango(serie.pulso, { margen: 0.06, minimo: 20 }),
    ritmo: rango(valor.ritmo, { pct: true, minimo: bici ? 4 : 30 }),
    altura: rango(serie.altura, { margen: 0.1, minimo: 10 }),
    potencia: rango(serie.potencia, { pct: true, minimo: 40 }),
  };
  // the km of each point: only where there is one (a treadmill has none). `kmDe`/`tDe` convert the axis (over the
  // whole); `conKm`/`kmVista` find the nearest point of the series drawn
  const baseKm = [];
  for (let i = 0; i < n; i++) if (base.km[i] != null) baseKm.push(i);
  const kmDe = baseKm.map((i) => base.km[i]);
  const tDe = baseKm.map((i) => base.t[i]);
  let conKm = baseKm, kmVista = kmDe;

  function usar(s) {
    if (s === serie) return;
    serie = s;
    n = s.t.length;
    valor = aValor(s);
    conKm = [];
    for (let i = 0; i < n; i++) if (s.km[i] != null) conKm.push(i);
    kmVista = conKm.map((i) => s.km[i]);
  }

  let eje = opciones.eje === "km" && datos.tiene.gps ? "km" : "tiempo";
  let franjas = new Set(opciones.franjas ?? ORDEN);
  let ventana = null; // [desde, hasta] in units of the axis
  let tramo = null; // {desde, hasta} in seconds
  let arrastre = null;
  let svg = null, cursor = null, temporal = null, medidas = null;
  const etiqueta = document.createElement("div");
  etiqueta.className = "etiqueta-punto";
  etiqueta.hidden = true;

  const dominio = () => (eje === "km" ? [kmDe[0] ?? 0, kmDe[kmDe.length - 1] ?? 1] : [0, fin]);
  const xsDe = () => (eje === "km" ? serie.km : serie.t);
  const kmEn = (t) => (kmDe.length ? kmDe[buscar(tDe, t)] : null);
  const tEn = (km) => (kmDe.length ? tDe[buscar(kmDe, km)] : 0);
  const aEje = (t) => (eje === "km" ? kmEn(t) : t);
  const aSegundos = (x) => (eje === "km" ? tEn(x) : x);
  const enSegundos = () => [Math.round(aSegundos(ventana[0])), Math.round(aSegundos(ventana[1]))];

  function elegirSerie() {
    // the detail when it covers the window; else the whole, and the detail is asked when the window is short
    const [sd, sh] = enSegundos();
    const cubre = detalle && sd >= detalle.desde && sh <= detalle.hasta;
    usar(cubre ? detalle.serie : base);
    if (!cubre && reducida && sh - sd <= DETALLE_S && opciones.pedirSerie) {
      clearTimeout(temporizador);
      temporizador = setTimeout(() => pedirDetalle(sd, sh), 120);
    }
  }

  function pedirDetalle(sd, sh) {
    // the window with as much around it as still comes at 1 point per second: small moves need no new request
    const largo = Math.min(PEDIDO_MAX_S, fin);
    const margen = Math.max(0, Math.floor((largo - (sh - sd)) / 2));
    const hasta = Math.min(fin, Math.max(0, sd - margen) + largo);
    const desde = Math.max(0, hasta - largo);
    const yo = ++pedido;
    opciones.pedirSerie(desde, hasta).then((s) => {
      if (yo !== pedido || !s || !svg) return;
      detalle = { desde, hasta, serie: s };
      pintar();
    }).catch(() => {});
  }

  function resolucion() {
    const [sd, sh] = enSegundos();
    let cuantos = 0;
    for (const t of serie.t) if (t >= sd && t < sh) cuantos++;
    return cuantos ? Math.max(1, Math.round((sh - sd) / cuantos)) : null;
  }

  function avisarVentana(res) {
    const [sd, sh] = enSegundos();
    const clave = `${sd}-${sh}-${res}`;
    if (clave === emitido) return;
    emitido = clave;
    opciones.alVentana?.(sd, sh, res);
  }

  function escalaX() {
    const [d, h] = ventana;
    const { x0, x1 } = medidas;
    return { a: (v) => x0 + ((v - d) / (h - d)) * (x1 - x0), de: (x) => d + ((x - x0) / (x1 - x0)) * (h - d) };
  }

  function camino(xs, ys, escX, escY) {
    const [d, h] = ventana;
    let s = "", abierto = false;
    for (let i = 0; i < n; i++) {
      const x = xs[i], y = ys[i];
      if (x == null || y == null) { abierto = false; continue; }
      if (x < d && (xs[i + 1] == null || xs[i + 1] < d)) continue;
      if (x > h && (xs[i - 1] == null || xs[i - 1] > h)) { abierto = false; continue; }
      s += `${abierto ? "L" : "M"}${escX(x).toFixed(1)} ${escY(y).toFixed(1)}`;
      abierto = true;
    }
    return s;
  }

  function marcasY(g, lo, hi, escY, formato, paso) {
    const primero = Math.ceil(lo / paso) * paso;
    for (let v = primero; v <= hi; v += paso) {
      const y = escY(v);
      el("line", { class: "rejilla", x1: medidas.x0, x2: medidas.x1, y1: y, y2: y }, g);
      el("text", { class: "eje", x: IZQ - 6, y: y + 3, "text-anchor": "end" }, g).textContent = formato(v);
    }
  }

  function pintarFranja(g, f, top, alto, escX) {
    const [lo, hi] = rangos[f];
    const invertido = f === "ritmo" && !bici; // a faster pace, higher
    const escY = (v) => {
      const r = Math.min(1, Math.max(0, (v - lo) / (hi - lo)));
      return invertido ? top + r * alto : top + alto - r * alto;
    };
    const xs = xsDe();
    if (f === "pulso" && datos.zonas) {
      datos.zonas.forEach((z, i) => {
        const desde = i === 0 ? lo : Math.max(lo, z[0]);
        const hasta = i === 4 ? hi : Math.min(hi, datos.zonas[i + 1][0]);
        const y1 = escY(Math.min(hi, Math.max(lo, hasta))), y2 = escY(Math.max(lo, Math.min(hi, desde)));
        el("rect", { class: "banda-zona", x: medidas.x0, y: y1, width: medidas.x1 - medidas.x0,
                     height: Math.max(0, y2 - y1), fill: `var(${COLOR_ZONA[i]})`, "fill-opacity": i === 0 ? 0.12 : 0.14 }, g);
        if (y2 - y1 > 9) {
          el("text", { class: "nombre-zona", x: medidas.x1 + 6, y: (y1 + y2) / 2 + 3, fill: `var(${COLOR_ZONA[i]})` }, g)
            .textContent = `Z${i + 1}`;
        }
      });
    }
    const paso = {
      pulso: pasoBonito(hi - lo, [5, 10, 20, 40], 4),
      ritmo: bici ? pasoBonito(hi - lo, [1, 2, 5, 10], 3) : pasoBonito(hi - lo, [5, 10, 15, 30, 60, 120], 3),
      altura: pasoBonito(hi - lo, [1, 2, 5, 10, 20, 50, 100, 200, 500], 2),
      potencia: pasoBonito(hi - lo, [10, 20, 50, 100, 200], 3),
    }[f];
    const formato = {
      pulso: (v) => String(Math.round(v)),
      ritmo: (v) => (bici ? String(Math.round(v)) : mmss(v)),
      altura: (v) => `${Math.round(v)} m`,
      potencia: (v) => String(Math.round(v)),
    }[f];
    marcasY(g, lo, hi, escY, formato, paso);
    pintarCajas(g, f, escX, escY);
    const unidad = { pulso: "ppm", ritmo: bici ? "km/h" : "/km", altura: "", potencia: "W" }[f];
    if (unidad) el("text", { class: "unidad", x: 4, y: top + alto / 2 + 3 }, g).textContent = unidad;
    if (f === "altura") {
      const base = top + alto;
      const linea = camino(xs, valor.altura, escX, escY);
      if (linea) {
        const primeros = linea.match(/^M([\d.-]+)/);
        const ultimos = linea.match(/([\d.-]+) [\d.-]+$/);
        const relleno = `${linea}L${ultimos ? ultimos[1] : medidas.x1} ${base}L${primeros ? primeros[1] : medidas.x0} ${base}Z`;
        el("path", { class: "area-altura", d: relleno }, g);
      }
    } else {
      el("path", { class: `linea-${f}`, d: camino(xs, valor[f], escX, escY) }, g);
    }
  }

  function pintarCajas(g, f, escX, escY) {
    // what the plan asked, in dotted boxes: the range of pace (or speed) and the HR range when it asked a zone
    if (f !== "ritmo" && f !== "pulso") return;
    for (const r of reps) {
      const o = r.objetivo;
      const rango = f === "pulso" ? o?.pulso : o?.ritmo && (bici ? o.ritmo.map((s) => 3600 / s) : o.ritmo);
      if (!rango) continue;
      const a = Math.max(medidas.x0, escX(aEje(r.inicio_s)));
      const b = Math.min(medidas.x1, escX(aEje(r.fin_s)));
      if (b <= a) continue;
      const y1 = escY(rango[0]), y2 = escY(rango[1]);
      el("rect", { class: "caja-plan", x: a, y: Math.min(y1, y2), width: b - a, height: Math.max(2, Math.abs(y2 - y1)),
                   "data-rep": r.n }, g);
    }
  }

  function pintarReps(g, base, escX) {
    for (const r of reps) {
      const centro = escX(aEje((r.inicio_s + r.fin_s) / 2));
      if (centro < medidas.x0 || centro > medidas.x1 - 50) continue; // the right corner is the axis's title
      el("text", { class: "rep-nombre", x: centro, y: base + 26, "text-anchor": "middle" }, g).textContent = `Rep ${r.n}`;
    }
  }

  function pintarEjeX(g, base, escX) {
    const [d, h] = ventana;
    const span = h - d;
    let paso, formato;
    if (eje === "km") {
      paso = pasoBonito(span, [0.1, 0.2, 0.5, 1, 2, 5, 10, 20], 9);
      formato = (v) => (paso < 1 ? coma(v, 1) : String(Math.round(v)));
    } else {
      paso = pasoBonito(span, [30, 60, 120, 300, 600, 900, 1200, 1800, 3600, 7200], 9);
      formato = (v) => marcaTiempo(v, larga);
    }
    el("line", { class: "base-eje", x1: medidas.x0, x2: medidas.x1, y1: base, y2: base }, g);
    for (let v = Math.ceil(d / paso - 1e-9) * paso; v <= h + 1e-9; v += paso) {
      el("text", { class: "etiqueta-x", x: escX(v), y: base + 14, "text-anchor": "middle" }, g).textContent = formato(v);
    }
    el("text", { class: "titulo-eje-x", x: medidas.x1, y: base + 30, "text-anchor": "end" }, g)
      .textContent = eje === "km" ? "km" : "tiempo";
  }

  function pintarTramo(g, escX) {
    if (!tramo) return;
    const a = Math.max(medidas.x0, Math.min(medidas.x1, escX(aEje(tramo.desde))));
    const b = Math.max(medidas.x0, Math.min(medidas.x1, escX(aEje(tramo.hasta))));
    el("rect", { class: "tramo", x: Math.min(a, b), y: ARRIBA, width: Math.abs(b - a), height: medidas.base - ARRIBA }, g);
    for (const x of [a, b]) el("line", { class: "borde-tramo", x1: x, x2: x, y1: ARRIBA, y2: medidas.base }, g);
  }

  function pintar() {
    const ancho = Math.max(320, Math.round(contenedor.clientWidth || 900));
    const visibles = ORDEN.filter((f) => franjas.has(f) && disponibles.has(f) && rangos[f]);
    let y = ARRIBA;
    const sitios = visibles.map((f) => { const s = { f, top: y, alto: ALTO[f] }; y += ALTO[f] + HUECO; return s; });
    const base = visibles.length ? y - HUECO : ARRIBA + 40;
    const alto = base + PIE;
    if (!ventana) ventana = dominio();
    elegirSerie();
    const res = resolucion();
    medidas = { x0: IZQ, x1: ancho - DER, base };
    const nuevo = el("svg", { class: "franjas", width: ancho, height: alto, viewBox: `0 0 ${ancho} ${alto}`,
                              role: "img", "aria-label": "Pulso, ritmo y altura de la sesión, con un solo eje",
                              "data-x0": IZQ, "data-x1": ancho - DER, "data-eje": eje,
                              "data-desde": formatoVentana(ventana[0]), "data-hasta": formatoVentana(ventana[1]),
                              "data-resolucion": res ?? "" });
    const escX = escalaX().a;
    for (const s of sitios) pintarFranja(el("g", { class: "franja", "data-franja": s.f }, nuevo), s.f, s.top, s.alto, escX);
    pintarEjeX(el("g", { class: "eje-x" }, nuevo), base, escX);
    pintarReps(el("g", { class: "capa-reps" }, nuevo), base, escX);
    pintarTramo(el("g", { class: "capa-tramo" }, nuevo), escX);
    temporal = el("rect", { class: "arrastre", y: ARRIBA, height: base - ARRIBA, width: 0, x: 0, display: "none" }, nuevo);
    cursor = el("line", { class: "cursor", y1: ARRIBA, y2: base, x1: 0, x2: 0, display: "none" }, nuevo);
    if (svg) svg.replaceWith(nuevo); else contenedor.appendChild(nuevo);
    svg = nuevo;
    if (!etiqueta.isConnected) contenedor.appendChild(etiqueta);
    escuchar();
    avisarVentana(res);
  }

  function formatoVentana(v) {
    return eje === "km" ? String(Math.round(v * 1000) / 1000) : String(Math.round(v));
  }

  function xDelRaton(ev) {
    const caja = svg.getBoundingClientRect();
    return ((ev.clientX - caja.left) * Number(svg.getAttribute("width"))) / caja.width;
  }

  function leer(ev) {
    const x = xDelRaton(ev);
    if (x < medidas.x0 || x > medidas.x1) return null;
    const v = escalaX().de(x);
    const xs = xsDe();
    let mejor = -1, distancia = Infinity;
    // the nearest point of the axis (the series is sorted by time; km may have holes)
    if (eje === "km") {
      if (!kmVista.length) return null;
      mejor = conKm[buscar(kmVista, v)];
    } else {
      mejor = buscar(serie.t, v);
    }
    distancia = Math.abs(xs[mejor] - v);
    if (!Number.isFinite(distancia)) return null;
    // time is read where the mouse is (rounded to what a pixel can tell); the rest, from the nearest point
    const t = eje === "km" ? serie.t[mejor] : v;
    return { i: mejor, x: eje === "km" ? escalaX().a(xs[mejor]) : x, t };
  }

  function redondeoLectura() {
    const [d, h] = ventana;
    const span = eje === "km" ? aSegundos(h) - aSegundos(d) : h - d;
    return span > 1800 ? 10 : span > 600 ? 5 : 1;
  }

  function mostrarEtiqueta(i, x, t) {
    // x2 a hair off x1: a perfectly vertical line has a box 0 wide, and the browser counts it as not shown
    cursor.setAttribute("x1", x); cursor.setAttribute("x2", x + 0.01); cursor.removeAttribute("display");
    const zona = serie.zona[i] ? ` · Z${serie.zona[i]}` : "";
    const km = serie.km[i] != null ? ` · km ${coma(serie.km[i], 1)}` : "";
    const r = valor.ritmo[i];
    const ritmo = r == null ? "parado" : bici ? `${coma(r, 1)} km/h` : `${mmss(r)} /km`;
    const altura = serie.altura[i] != null ? ` · ${Math.round(serie.altura[i])} m` : "";
    const potencia = serie.potencia[i] != null ? ` · ${Math.round(serie.potencia[i])} W` : "";
    const paso = redondeoLectura();
    const segundo = Math.round(t / paso) * paso;
    const tiempo = larga ? hms(segundo) : mmss(segundo);
    const pulso = serie.pulso[i] != null ? `${Math.round(serie.pulso[i])} ppm${zona}` : "sin pulso";
    const enRep = reps.find((r) => t >= r.inicio_s && t < r.fin_s);
    const objetivo = enRep?.objetivo?.ritmo && enRep.objetivo.texto
      ? ` · objetivo ${enRep.objetivo.texto.replace(/^a /, "").replace(/ \/km$/, "")}` : "";
    etiqueta.replaceChildren();
    const b = document.createElement("b");
    b.textContent = enRep ? `Rep ${enRep.n} · segundo ${Math.round(t - enRep.inicio_s)} · ${tiempo}` : `${tiempo}${km}`;
    const p = document.createElement("span"); p.className = "e-pulso"; p.textContent = pulso;
    const rr = document.createElement("span"); rr.className = "e-ritmo"; rr.textContent = `${ritmo}${objetivo}`;
    etiqueta.append(b, document.createElement("br"), p, document.createElement("br"), rr,
                    document.createTextNode(`${altura}${potencia}`));
    etiqueta.hidden = false;
    const escala = svg.getBoundingClientRect().width / Number(svg.getAttribute("width"));
    const px = x * escala;
    const ancho = contenedor.clientWidth;
    if (px > ancho * 0.6) { etiqueta.style.left = ""; etiqueta.style.right = `${ancho - px + 12}px`; }
    else { etiqueta.style.right = ""; etiqueta.style.left = `${px + 12}px`; }
  }

  function esconder() {
    if (cursor) cursor.setAttribute("display", "none");
    etiqueta.hidden = true;
  }

  function ajustar(segundos) {
    // the stretch snaps to what the eye can choose at this zoom: 30 s, 10 s or 1 s
    const [d, h] = ventana;
    const span = eje === "km" ? aSegundos(h) - aSegundos(d) : h - d;
    const paso = span > 1800 ? 30 : span > 600 ? 10 : 1;
    return Math.max(0, Math.min(fin, Math.round(segundos / paso) * paso));
  }

  function escuchar() {
    svg.addEventListener("pointermove", (ev) => {
      const punto = leer(ev);
      if (arrastre) {
        const x = Math.max(medidas.x0, Math.min(medidas.x1, xDelRaton(ev)));
        arrastre.x1 = x;
        if (Math.abs(arrastre.x1 - arrastre.x0) > 4 * Number(svg.getAttribute("width")) / svg.getBoundingClientRect().width) {
          arrastre.movido = true;
          temporal.setAttribute("x", Math.min(arrastre.x0, x));
          temporal.setAttribute("width", Math.abs(x - arrastre.x0));
          temporal.removeAttribute("display");
        }
      }
      if (punto) mostrarEtiqueta(punto.i, punto.x, punto.t); else esconder();
    });
    svg.addEventListener("pointerleave", () => { if (!arrastre) esconder(); });
    svg.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0) return;
      const x = xDelRaton(ev);
      if (x < medidas.x0 || x > medidas.x1) return;
      arrastre = { x0: x, x1: x, movido: false };
      svg.setPointerCapture?.(ev.pointerId);
    });
    svg.addEventListener("pointerup", () => {
      const a = arrastre;
      arrastre = null;
      temporal.setAttribute("display", "none");
      if (!a || !a.movido) return;
      const esc = escalaX();
      const s0 = ajustar(aSegundos(esc.de(Math.min(a.x0, a.x1))));
      const s1 = ajustar(aSegundos(esc.de(Math.max(a.x0, a.x1))));
      if (s1 <= s0) return;
      tramo = { desde: s0, hasta: s1 };
      pintar();
      opciones.alTramo?.(s0, s1);
    });
    svg.addEventListener("dblclick", (ev) => {
      ev.preventDefault();
      ventana = dominio();
      const habia = tramo !== null;
      tramo = null;
      pintar();
      if (habia) opciones.alTramo?.(null, null);
    });
    svg.addEventListener("wheel", (ev) => {
      ev.preventDefault();
      const x = Math.max(medidas.x0, Math.min(medidas.x1, xDelRaton(ev)));
      const v = escalaX().de(x);
      const factor = ev.deltaY < 0 ? 0.75 : 1 / 0.75;
      const [dd, dh] = dominio();
      const minimo = eje === "km" ? 0.2 : 60;
      let [d, h] = ventana;
      d = v - (v - d) * factor;
      h = v + (h - v) * factor;
      if (h - d < minimo) { const c = (d + h) / 2; d = c - minimo / 2; h = c + minimo / 2; }
      if (h - d >= dh - dd) { d = dd; h = dh; }
      if (d < dd) { h += dd - d; d = dd; }
      if (h > dh) { d -= h - dh; h = dh; }
      ventana = [Math.max(dd, d), Math.min(dh, h)];
      pintar();
    }, { passive: false });
  }

  const observador = typeof ResizeObserver === "function" ? new ResizeObserver(() => {
    if (svg && Math.abs(Number(svg.getAttribute("width")) - Math.max(320, Math.round(contenedor.clientWidth))) > 2) pintar();
  }) : null;
  observador?.observe(contenedor);
  pintar();

  return {
    disponibles,
    ponerEje(nuevo) {
      eje = nuevo === "km" && datos.tiene.gps ? "km" : "tiempo";
      ventana = null;
      pintar();
    },
    ponerFranjas(nuevas) { franjas = new Set(nuevas); pintar(); },
    ponerTramo(desde, hasta) { tramo = desde == null ? null : { desde, hasta }; pintar(); },
    ponerVentana(desde, hasta) {
      // seconds of the timer, whatever the axis; the whole when it covers all of it
      if (desde <= 0 && hasta >= fin) ventana = dominio();
      else ventana = eje === "km" ? [kmEn(desde), kmEn(hasta)] : [desde, hasta];
      pintar();
    },
    destruir() { observador?.disconnect(); clearTimeout(temporizador); pedido++; svg?.remove(); svg = null; etiqueta.remove(); },
  };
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
  const serie = datos.serie;
  const fin = datos.ventana.fin;
  const larga = fin >= 3600;
  const reps = datos.repeticiones || [];
  const velocidad = serie.velocidad.map((v) => (v == null || v < PARADO ? null : v));
  const rangos = { pulso: rango(serie.pulso, { margen: 0.08, minimo: 20 }), ritmo: rango(velocidad, { pct: true, minimo: 0.5 }) };
  let ventana = [0, fin];
  let svg = null, caja = null, asas = [], medidas = null, arrastre = null;

  const aX = (t) => medidas.x0 + (t / fin) * (medidas.x1 - medidas.x0);
  const deX = (x) => ((x - medidas.x0) / (medidas.x1 - medidas.x0)) * fin;

  function linea(valores, [lo, hi], top, alto) {
    let d = "", abierto = false;
    for (let i = 0; i < serie.t.length; i++) {
      const v = valores[i];
      if (v == null) { abierto = false; continue; }
      const r = Math.min(1, Math.max(0, (v - lo) / (hi - lo)));
      d += `${abierto ? "L" : "M"}${aX(serie.t[i]).toFixed(1)} ${(top + alto - r * alto).toFixed(1)}`;
      abierto = true;
    }
    return d;
  }

  function colocar() {
    const a = aX(ventana[0]), b = aX(ventana[1]);
    caja.setAttribute("x", a);
    caja.setAttribute("width", Math.max(1, b - a));
    caja.setAttribute("data-desde", String(Math.round(ventana[0])));
    caja.setAttribute("data-hasta", String(Math.round(ventana[1])));
    asas[0].setAttribute("x", a - 3);
    asas[1].setAttribute("x", b - 3);
  }

  function pintar() {
    const ancho = Math.max(320, Math.round(contenedor.clientWidth || 900));
    medidas = { x0: IZQ, x1: ancho - DER, top: 6, alto: ALTO_VISTA - 26 };
    const { top, alto } = medidas;
    const nuevo = el("svg", { class: "vista-general", width: ancho, height: ALTO_VISTA, viewBox: `0 0 ${ancho} ${ALTO_VISTA}`,
                              role: "img", "aria-label": "Toda la sesión, con la ventana del zoom",
                              "data-x0": medidas.x0, "data-x1": medidas.x1, "data-fin": fin });
    for (const r of reps) {
      el("rect", { class: "rep-sombra", x: aX(r.inicio_s), y: top, width: Math.max(1, aX(r.fin_s) - aX(r.inicio_s)),
                   height: alto, "data-rep": r.n }, nuevo);
    }
    if (rangos.ritmo) el("path", { class: "vista-ritmo", d: linea(velocidad, rangos.ritmo, top, alto) }, nuevo);
    if (rangos.pulso) el("path", { class: "vista-pulso", d: linea(serie.pulso, rangos.pulso, top, alto) }, nuevo);
    el("line", { class: "base-eje", x1: medidas.x0, x2: medidas.x1, y1: top + alto, y2: top + alto }, nuevo);
    el("text", { class: "etiqueta-x", x: medidas.x0, y: ALTO_VISTA - 6 }, nuevo).textContent = larga ? "0:00:00" : "0:00";
    el("text", { class: "etiqueta-x", x: medidas.x1, y: ALTO_VISTA - 6, "text-anchor": "end" }, nuevo)
      .textContent = larga ? hms(fin) : mmss(fin);
    caja = el("rect", { class: "ventana", y: top - 3, height: alto + 6, rx: 6 }, nuevo);
    asas = ["izq", "der"].map((lado) => el("rect", { class: "asa", "data-asa": lado, y: top + alto / 2 - 10, width: 6,
                                                       height: 20, rx: 3 }, nuevo));
    if (svg) svg.replaceWith(nuevo); else contenedor.appendChild(nuevo);
    svg = nuevo;
    colocar();
    escuchar();
  }

  function xDelRaton(ev) {
    const r = svg.getBoundingClientRect();
    return ((ev.clientX - r.left) * Number(svg.getAttribute("width"))) / r.width;
  }

  function mover(d, h) {
    ventana = [Math.round(d), Math.round(h)];
    colocar();
    opciones.alMover?.(ventana[0], ventana[1]);
  }

  function escuchar() {
    svg.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0) return;
      ev.preventDefault();
      const x = xDelRaton(ev);
      const a = aX(ventana[0]), b = aX(ventana[1]);
      const escala = Number(svg.getAttribute("width")) / svg.getBoundingClientRect().width;
      const borde = BORDE_ASA * escala;
      let modo;
      if (Math.abs(x - a) <= borde && Math.abs(x - a) <= Math.abs(x - b)) modo = "izq";
      else if (Math.abs(x - b) <= borde) modo = "der";
      else if (x > a && x < b) modo = "mover";
      else {
        // pressing outside takes the window there, centred, and it can go on being dragged
        const largo = ventana[1] - ventana[0];
        const centro = Math.max(largo / 2, Math.min(fin - largo / 2, deX(x)));
        mover(centro - largo / 2, centro + largo / 2);
        modo = "mover";
      }
      arrastre = { modo, x0: x, ventana: [...ventana] };
      svg.setPointerCapture?.(ev.pointerId);
    });
    svg.addEventListener("pointermove", (ev) => {
      const x = xDelRaton(ev);
      const a = aX(ventana[0]), b = aX(ventana[1]);
      svg.style.cursor = arrastre ? (arrastre.modo === "mover" ? "grabbing" : "ew-resize")
        : Math.abs(x - a) <= BORDE_ASA || Math.abs(x - b) <= BORDE_ASA ? "ew-resize" : x > a && x < b ? "grab" : "pointer";
      if (!arrastre) return;
      const t = Math.max(0, Math.min(fin, deX(x)));
      const [d0, h0] = arrastre.ventana;
      if (arrastre.modo === "izq") mover(Math.min(t, h0 - MINIMO_VENTANA_S), h0);
      else if (arrastre.modo === "der") mover(d0, Math.max(t, d0 + MINIMO_VENTANA_S));
      else {
        const largo = h0 - d0;
        const d = Math.max(0, Math.min(fin - largo, d0 + deX(x) - deX(arrastre.x0)));
        mover(d, d + largo);
      }
    });
    const soltar = () => { arrastre = null; };
    svg.addEventListener("pointerup", soltar);
    svg.addEventListener("pointercancel", soltar);
  }

  const observador = typeof ResizeObserver === "function" ? new ResizeObserver(() => {
    if (svg && Math.abs(Number(svg.getAttribute("width")) - Math.max(320, Math.round(contenedor.clientWidth))) > 2) pintar();
  }) : null;
  observador?.observe(contenedor);
  pintar();

  return {
    ponerVentana(desde, hasta) {
      if (arrastre) return; // the window is in the hand: what it says is already this
      ventana = [Math.max(0, desde), Math.min(fin, hasta)];
      colocar();
    },
    destruir() { observador?.disconnect(); svg?.remove(); svg = null; },
  };
}
