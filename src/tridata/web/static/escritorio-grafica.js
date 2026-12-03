// Unit 140 (REC-75, R-442, R-443): the strips of one session on the computer — HR over the bands of its zones, pace
// (speed on a ride), height and power — drawn in our own SVG (no library: the tests read the SVG, as `grafica.js`)
// with ONE axis for all of them. The mouse reads every strip at once (a vertical line and a label), dragging chooses a
// stretch, the wheel zooms over the mouse and double click shows the whole session again. Units 141-144 reuse
// `crearGrafica` (and its helpers) for the series with zoom, trends and the prediction.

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

// -- small helpers, exported for the pages to come ---------------------------------------------------------------

export function el(nombre, atributos = {}, padre = null) {
  const e = document.createElementNS(NS, nombre);
  for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
  if (padre) padre.appendChild(e);
  return e;
}

export const coma = (x, d = 1) => x.toFixed(d).replace(".", ",");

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
 * when the stretch is removed).
 * Answers `{ponerEje, ponerFranjas, ponerTramo, disponibles, destruir}`.
 */
export function crearGrafica(contenedor, datos, opciones = {}) {
  const serie = datos.serie;
  const bici = datos.deporte === "bici";
  const fin = datos.ventana.fin;
  const larga = fin >= 3600;
  const n = serie.t.length;
  const valor = {
    pulso: serie.pulso,
    ritmo: serie.velocidad.map((v) => (v == null || v < PARADO ? null : bici ? v * 3.6 : 1000 / v)),
    altura: serie.altura,
    potencia: serie.potencia,
  };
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
  // the km of each point: only where there is one (a treadmill has none)
  const conKm = [];
  for (let i = 0; i < n; i++) if (serie.km[i] != null) conKm.push(i);
  const kmDe = conKm.map((i) => serie.km[i]);
  const tDe = conKm.map((i) => serie.t[i]);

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
    medidas = { x0: IZQ, x1: ancho - DER, base };
    const nuevo = el("svg", { class: "franjas", width: ancho, height: alto, viewBox: `0 0 ${ancho} ${alto}`,
                              role: "img", "aria-label": "Pulso, ritmo y altura de la sesión, con un solo eje",
                              "data-x0": IZQ, "data-x1": ancho - DER, "data-eje": eje,
                              "data-desde": formatoVentana(ventana[0]), "data-hasta": formatoVentana(ventana[1]) });
    const escX = escalaX().a;
    for (const s of sitios) pintarFranja(el("g", { class: "franja", "data-franja": s.f }, nuevo), s.f, s.top, s.alto, escX);
    pintarEjeX(el("g", { class: "eje-x" }, nuevo), base, escX);
    pintarTramo(el("g", { class: "capa-tramo" }, nuevo), escX);
    temporal = el("rect", { class: "arrastre", y: ARRIBA, height: base - ARRIBA, width: 0, x: 0, display: "none" }, nuevo);
    cursor = el("line", { class: "cursor", y1: ARRIBA, y2: base, x1: 0, x2: 0, display: "none" }, nuevo);
    if (svg) svg.replaceWith(nuevo); else contenedor.appendChild(nuevo);
    svg = nuevo;
    if (!etiqueta.isConnected) contenedor.appendChild(etiqueta);
    escuchar();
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
      if (!kmDe.length) return null;
      mejor = conKm[buscar(kmDe, v)];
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
    etiqueta.replaceChildren();
    const b = document.createElement("b"); b.textContent = `${tiempo}${km}`;
    const p = document.createElement("span"); p.className = "e-pulso"; p.textContent = pulso;
    const rr = document.createElement("span"); rr.className = "e-ritmo"; rr.textContent = ritmo;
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
    destruir() { observador?.disconnect(); svg?.remove(); etiqueta.remove(); },
  };
}
