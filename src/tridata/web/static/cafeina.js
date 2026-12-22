// Unit 185 (REC-94, R-569..R-574): the chart of the caffeine, opened with «Cafeína» in the block «Suplementación» of
// Nutrición › Día. A column per day of the last 4, 8 or 12 weeks up to today (/api/cafeina: from the first day with
// caffeine if it is later), coffee and gels stacked, each of its colour; a day without anything is 0 (a thin mark at
// the bottom, never a gap). «Media: N mg/día» on top and a dashed line at that height: the mean of the full days the
// server gives (today is in its column, not in the mean). «Todo · Café · Geles» and «4 · 8 · 12 semanas» change what
// the columns and the mean count. Tapping a column (or Enter on it) says that day under the chart: «lun 15 dic · 230 mg
// (café 130 · geles 100)», «lun 15 dic · 130 mg» or «lun 15 dic · sin cafeína». The <svg> is named with the mean and
// each column with its day, for a screen reader.
//
// Plain ES module, own SVG like grafica.js (no library: it would not be in the service worker and the E2E could not
// read it). The server does every sum; this only draws. `api(ruta)` is app.js's (a GET without a body).

import { comoFecha, diaMesCorto, diasCortos, formatoNumero, mesesCortos } from "./formato.js";

const ORIGENES = [["todo", "Todo"], ["cafe", "Café"], ["geles", "Geles"]];
const SEMANAS = [4, 8, 12];
const PASOS = [25, 50, 100, 200, 250, 500, 1000];
const SEPARACION_MIN = 44; // px between two labels of the X axis, as in grafica.js
const ANCHO_POR_DEFECTO = 320;
const mgTexto = formatoNumero({ maximumFractionDigits: 0 });
const f1 = (n) => n.toFixed(1);
// what is chosen stays while the screen lives (closing and opening the chart again keeps it)
let origen = "todo";
let semanas = 4;

function el(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  Object.assign(nodo, props);
  for (const hijo of hijos) if (hijo !== null && hijo !== undefined) nodo.append(hijo);
  return nodo;
}

const diasEntre = (desde, hasta) => Math.round((comoFecha(hasta) - comoFecha(desde)) / 86_400_000);
const sumar = (iso, n) => {
  const d = comoFecha(iso);
  d.setDate(d.getDate() + n);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

// «lun 15 dic»
export function fechaCorta(iso) {
  const d = comoFecha(iso);
  return `${diasCortos()[d.getDay()]} ${d.getDate()} ${mesesCortos()[d.getMonth()]}`;
}

// «lun 15 dic · 230 mg (café 130 · geles 100)» · «lun 15 dic · 130 mg» · «lun 15 dic · sin cafeína»
export function textoDia(d) {
  const total = d.cafe_mg + d.geles_mg;
  let mg = "sin cafeína";
  if (total > 0) {
    mg = `${mgTexto.format(total)} mg`;
    if (d.geles_mg > 0) mg += ` (café ${mgTexto.format(d.cafe_mg)} · geles ${mgTexto.format(d.geles_mg)})`;
  }
  return `${fechaCorta(d.dia)} · ${mg}`;
}

const valores = (d) => ({ cafe: origen === "geles" ? 0 : d.cafe_mg, geles: origen === "cafe" ? 0 : d.geles_mg });
const textoMedia = (media) => (media === null || media === undefined ? "Media: — (aún no hay un día completo)"
  : `Media: ${mgTexto.format(Math.round(media))} mg/día`);

function rango(maximo) {
  const max = Math.max(maximo, 50);
  const paso = PASOS.find((p) => Math.ceil(max / p) <= 4) ?? 2000;
  return { max: Math.ceil(max / paso) * paso, paso };
}

function svg(datos, ancho, media) {
  const W = Math.max(260, Math.round(ancho || ANCHO_POR_DEFECTO));
  const x0 = 38, x1 = W - 6, arriba = 10, abajo = 160, H = abajo + 28;
  const n = datos.dias.length;
  const hueco = (x1 - x0) / n;
  const totales = datos.dias.map((d) => { const v = valores(d); return v.cafe + v.geles; });
  const r = rango(Math.max(...totales, media ?? 0));
  const y = (v) => abajo - (v / r.max) * (abajo - arriba);
  const partes = [];
  for (let v = 0; v <= r.max; v += r.paso) {
    if (v) partes.push(`<line class="rejilla" x1="${x0}" y1="${f1(y(v))}" x2="${x1}" y2="${f1(y(v))}"/>`);
    partes.push(`<text class="eje" x="${x0 - 6}" y="${f1(y(v) + 4)}" text-anchor="end">${mgTexto.format(v)}</text>`);
  }
  const w = Math.max(1.5, hueco * 0.7);
  datos.dias.forEach((d, i) => {
    const v = valores(d);
    const x = x0 + i * hueco;
    const xb = x + (hueco - w) / 2;
    const hoy = d.dia === datos.hasta;
    const trozos = [`<rect class="toque" x="${f1(x)}" y="${arriba}" width="${f1(hueco)}" height="${abajo - arriba}"/>`];
    if (v.cafe > 0) {
      trozos.push(`<rect class="barra-cafe" x="${f1(xb)}" y="${f1(y(v.cafe))}" width="${f1(w)}" height="${f1(abajo - y(v.cafe))}"/>`);
    }
    if (v.geles > 0) {
      const base = y(v.cafe);
      trozos.push(`<rect class="barra-geles" x="${f1(xb)}" y="${f1(base - (abajo - y(v.geles)))}" width="${f1(w)}" height="${f1(abajo - y(v.geles))}"/>`);
    }
    if (v.cafe + v.geles === 0) trozos.push(`<rect class="barra-cero" x="${f1(xb)}" y="${abajo - 1.5}" width="${f1(w)}" height="1.5"/>`);
    partes.push(`<g class="dia-cafeina${hoy ? " hoy" : ""}" data-dia="${d.dia}" data-mg="${v.cafe + v.geles}" role="button" tabindex="0" aria-label="${textoDia(d)}${hoy ? " (hoy, no cuenta en la media)" : ""}">${trozos.join("")}</g>`);
  });
  if (media !== null && media !== undefined) {
    partes.push(`<line class="linea-media-cafeina" x1="${x0}" y1="${f1(y(media))}" x2="${x1}" y2="${f1(y(media))}"/>`);
  }
  // the X axis: a mark every Monday, a label every 1, 2 or 4 weeks (never two closer than 44 px)
  partes.push(`<line class="eje-x" x1="${x0}" y1="${abajo}" x2="${x1}" y2="${abajo}"/>`);
  const cada = [1, 2, 4].find((k) => 7 * k * hueco >= SEPARACION_MIN) ?? 8;
  let lunes = 0;
  for (let i = 0; i < n; i++) {
    const iso = sumar(datos.desde, i);
    if (comoFecha(iso).getDay() !== 1) continue;
    const x = x0 + i * hueco;
    partes.push(`<line class="marca-x" x1="${f1(x)}" y1="${abajo}" x2="${f1(x)}" y2="${abajo + 5}"/>`);
    if (lunes++ % cada === 0) {
      const xt = Math.min(Math.max(x, 18), W - 18);
      partes.push(`<text class="etiqueta-x" x="${f1(xt)}" y="${abajo + 18}" text-anchor="middle">${diaMesCorto(iso)}</text>`);
    }
  }
  const que = origen === "todo" ? "café y geles" : origen === "cafe" ? "solo café" : "solo geles";
  const nombre = `Cafeína por día (${que}), ${datos.semanas} semanas hasta hoy. ${textoMedia(media)}`;
  const lienzo = document.createElement("div");
  lienzo.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="group" aria-label="${nombre}">${partes.join("")}</svg>`;
  return lienzo.firstChild;
}

function segmentado(etiqueta, opciones, actual, alElegir) {
  const grupo = el("div", { className: "segmentado cafeina-selector", role: "group" });
  grupo.setAttribute("aria-label", etiqueta);
  for (const [clave, texto, nombre] of opciones) {
    const b = el("button", { type: "button", textContent: texto });
    if (nombre) b.setAttribute("aria-label", nombre);
    b.setAttribute("aria-pressed", String(clave === actual));
    b.addEventListener("click", () => alElegir(clave));
    grupo.append(b);
  }
  return grupo;
}

function leyenda() {
  const p = el("p", { className: "leyenda-grafica cafeina-leyenda" });
  const trozos = [];
  if (origen !== "geles") trozos.push(["ley-cafe", "▮", "café"]);
  if (origen !== "cafe") trozos.push(["ley-geles", "▮", "geles"]);
  trozos.push(["ley-media-cafeina", "┄", "media"]);
  trozos.forEach(([clase, marca, texto], i) => {
    if (i) p.append(" · ");
    p.append(el("span", { className: clase, textContent: marca }), ` ${texto}`);
  });
  return p;
}

// Paints the chart into `nodo` (a <div class="cafeina">) and asks /api/cafeina. Returns `{ recargar }`: the same
// weeks asked again (a dose was logged, changed or deleted).
export function pintarCafeina(nodo, { api }) {
  let datos = null;
  let error = "";
  let elegido = null; // the day tapped (AAAA-MM-DD)
  let peticion = 0; // only the last answer is painted

  async function cargar() {
    const mia = ++peticion;
    const r = await api(`/api/cafeina?semanas=${semanas}`);
    if (mia !== peticion) return;
    if (r.ok) { datos = r.datos; error = ""; } else { error = `No se ha podido cargar la cafeína. ${r.datos.error ?? ""}`.trim(); }
    pintar();
  }

  function pintar() {
    const selectores = [
      segmentado("Qué contar", ORIGENES, origen, (v) => { origen = v; pintar(); }),
      segmentado("Semanas", SEMANAS.map((s) => [s, `${s} sem`, `${s} semanas`]), semanas, (v) => { semanas = v; cargar(); }),
    ];
    if (error) { nodo.replaceChildren(...selectores, el("p", { className: "aviso", textContent: error })); return; }
    if (!datos) { nodo.replaceChildren(...selectores, el("p", { className: "suave", textContent: "Cargando…" })); return; }
    if (!datos.dias.length) {
      nodo.replaceChildren(...selectores, el("p", { className: "suave", textContent: "Aún no hay cafeína apuntada." }));
      return;
    }
    const media = datos.media[origen];
    const ancho = nodo.getBoundingClientRect().width;
    const dibujo = svg(datos, ancho, media);
    const detalle = el("p", { className: "cafeina-detalle num" });
    detalle.setAttribute("aria-live", "polite");
    const elegir = (g) => {
      elegido = g.dataset.dia;
      for (const otro of dibujo.querySelectorAll("g.dia-cafeina.elegida")) otro.classList.remove("elegida");
      g.classList.add("elegida");
      const d = datos.dias.find((x) => x.dia === elegido);
      detalle.textContent = d ? textoDia(d) : "";
    };
    for (const g of dibujo.querySelectorAll("g.dia-cafeina")) {
      g.addEventListener("click", () => elegir(g));
      g.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); elegir(g); }
      });
    }
    const previo = elegido && dibujo.querySelector(`g.dia-cafeina[data-dia="${elegido}"]`);
    if (previo) elegir(previo); else detalle.textContent = "Toca una columna para ver ese día.";
    nodo.replaceChildren(...selectores, el("p", { className: "cafeina-media num", textContent: textoMedia(media) }),
      el("div", { className: "grafica grafica-cafeina" }, dibujo), leyenda(), detalle);
  }

  pintar();
  cargar();
  return { recargar: cargar };
}
