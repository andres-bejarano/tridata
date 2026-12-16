// Unit 162 (REC-81 of `apuntar-fuerza`, R-476, R-499, R-500): the charts of strength, in plain SVG (no library, as
// grafica.js), shared by the phone (fuerza.js, the sheet of the progression) and the computer (escritorio-fuerza.js).
// `graficaProgresion` draws the heaviest series of each time (at body weight, the reps of the best series) as a line
// with a soft fill under it, the best one in purple with its figure and, on the computer, the volume of each time as
// bars at the bottom. `minigrafica` is the small line of «Últimas 6». The colours are the app's variables (classes in
// estilos.css / escritorio.css), so light and dark come by themselves. The server does every number; this only draws.

import { decimales } from "./formato.js";

const SVG = "http://www.w3.org/2000/svg";

function nodo(etiqueta, atributos = {}, texto = null) {
  const e = document.createElementNS(SVG, etiqueta);
  for (const [k, v] of Object.entries(atributos)) if (v !== null && v !== undefined) e.setAttribute(k, String(v));
  if (texto !== null) e.textContent = texto;
  return e;
}

const coma = (n) => decimales(n, { max: 2 }); // «62,5», «57,5», «7» (unit 153: formato.js)
const diaMes = (iso) => { const [, m, d] = iso.split("-").map(Number); return `${d}/${m}`; };

// a tidy scale: from a bit under the smallest to a bit over the biggest, in steps of 1, 2, 2,5, 5, 10, 20…
function escalaY(valores, unidad) {
  const min = Math.min(...valores), max = Math.max(...valores);
  const pasos = unidad === "reps" ? [1, 2, 5, 10] : [2.5, 5, 10, 20, 25, 50, 100];
  const rango = Math.max(max - min, unidad === "reps" ? 2 : 5);
  const paso = pasos.find((p) => rango / p <= 3) ?? pasos.at(-1);
  let abajo = Math.floor(min / paso) * paso - paso;
  if (abajo < 0) abajo = 0;
  const arriba = Math.ceil(max / paso) * paso + (max % paso === 0 ? paso : 0);
  const marcas = [];
  for (let v = abajo; v <= arriba + 1e-9; v += paso) marcas.push(Math.round(v * 100) / 100);
  return { abajo, arriba, marcas };
}

// `puntos`: [{dia, valor, volumen_kg, series_texto, kg_texto, fecha}] old → new. Options: `ancho` and `alto` of the
// viewBox, `unidad` "kg" | "reps", `record` the index of the best one, `volumen` (bars of volume), `alElegir(i)` (the
// computer: the mouse over a point). Returns the <svg>.
export function graficaProgresion(puntos, { ancho = 330, alto = 176, unidad = "kg", record = null, volumen = false,
  alElegir = null } = {}) {
  const izq = 34, der = 14, arribaPx = volumen ? 30 : 26, abajoPx = 22;
  const svg = nodo("svg", { viewBox: `0 0 ${ancho} ${alto}`, width: "100%", class: "grafica-fuerza",
    role: "img", "aria-label": `Progresión: ${puntos.map((p) => `${p.fecha ?? diaMes(p.dia)} ${coma(p.valor)} ${unidad}`).join(", ")}` });
  if (!puntos.length) return svg;
  const { abajo, arriba, marcas } = escalaY(puntos.map((p) => p.valor), unidad);
  const y0 = alto - abajoPx, y1 = arribaPx;
  const y = (v) => y0 - ((v - abajo) / (arriba - abajo || 1)) * (y0 - y1);
  const n = puntos.length;
  const margenX = volumen ? 26 : 12;
  const x = (i) => (n === 1 ? (izq + ancho - der) / 2 : izq + margenX + (i * (ancho - der - izq - 2 * margenX)) / (n - 1));

  const rejilla = nodo("g", { class: "rejilla" });
  const ejes = nodo("g", { class: "eje-y" });
  for (const m of marcas) {
    rejilla.append(nodo("line", { x1: izq, y1: y(m), x2: ancho - der, y2: y(m) }));
    ejes.append(nodo("text", { x: izq - 6, y: y(m) + 3.5, "text-anchor": "end" }, coma(m)));
  }
  svg.append(rejilla, ejes, nodo("text", { x: 2, y: 11, class: "eje-unidad" }, unidad));

  if (volumen) { // the volume of each time, bars at the bottom up to 45 % of the height
    const maxVol = Math.max(...puntos.map((p) => p.volumen_kg || 0));
    const barras = nodo("g", { class: "barras-volumen" });
    const anchoBarra = Math.min(26, ((ancho - izq - der) / n) * 0.45);
    puntos.forEach((p, i) => {
      const alto_ = maxVol ? Math.max(2, ((p.volumen_kg || 0) / maxVol) * (y0 - y1) * 0.45) : 0;
      if (!alto_) return;
      barras.append(nodo("rect", { class: "volumen", x: x(i) - anchoBarra / 2, y: y0 - alto_, width: anchoBarra,
        height: alto_, rx: 5 }));
    });
    svg.append(barras);
  }

  const coords = puntos.map((p, i) => [x(i), y(p.valor)]);
  if (n > 1) {
    const d = `M${coords.map(([a, b]) => `${a.toFixed(1)} ${b.toFixed(1)}`).join(" L")} L${coords.at(-1)[0].toFixed(1)} ${y0} L${coords[0][0].toFixed(1)} ${y0}Z`;
    svg.append(nodo("path", { d, class: "relleno" }));
    svg.append(nodo("polyline", { points: coords.map(([a, b]) => `${a.toFixed(1)},${b.toFixed(1)}`).join(" "),
      class: `linea${unidad === "reps" ? " linea-reps" : ""}`, fill: "none" }));
  }

  // the dates: the first, the last and those in between that leave 46 px or more
  const fechas = nodo("g", { class: "eje-x" });
  let ultimaX = -Infinity;
  puntos.forEach((p, i) => {
    const xi = x(i);
    const final = i === n - 1;
    if (!final && (xi - ultimaX < 46 || x(n - 1) - xi < 46)) return;
    fechas.append(nodo("text", { x: xi, y: alto - 6, "text-anchor": "middle" }, diaMes(p.dia)));
    ultimaX = xi;
  });
  svg.append(fechas);

  const grupo = nodo("g", { class: "puntos" });
  coords.forEach(([a, b], i) => {
    const esRecord = i === record && n > 1;
    const c = nodo("circle", { cx: a.toFixed(1), cy: b.toFixed(1), r: esRecord ? 6 : 4.2,
      class: esRecord ? "punto punto-record" : "punto", "data-i": i, tabindex: alElegir ? 0 : null });
    if (alElegir) {
      c.addEventListener("mouseenter", () => alElegir(i));
      c.addEventListener("focus", () => alElegir(i));
    }
    grupo.append(c);
  });
  svg.append(grupo);

  if (record !== null && n > 1) { // the figure of the best one, in a dark label over it
    const [a, b] = coords[record];
    const texto = `${coma(puntos[record].valor)} ${unidad}`;
    const w = texto.length * 6.6 + 14;
    const lx = Math.min(Math.max(a - w / 2, izq), ancho - der - w);
    const ly = Math.max(2, b - 30);
    const g = nodo("g", { class: "etiqueta-record" });
    g.append(nodo("rect", { x: lx, y: ly, width: w, height: 19, rx: 6 }),
      nodo("text", { x: lx + w / 2, y: ly + 13.5, "text-anchor": "middle" }, texto));
    svg.append(g);
  }
  if (alElegir) {
    const cuerpo = nodo("rect", { x: izq, y: y1, width: ancho - izq - der, height: y0 - y1, class: "zona-raton" });
    cuerpo.addEventListener("mousemove", (ev) => {
      const caja = svg.getBoundingClientRect();
      const xv = ((ev.clientX - caja.left) / caja.width) * ancho;
      let mejor = 0;
      coords.forEach(([a], i) => { if (Math.abs(a - xv) < Math.abs(coords[mejor][0] - xv)) mejor = i; });
      alElegir(mejor);
    });
    svg.insertBefore(cuerpo, grupo);
  }
  svg.dataset.x = JSON.stringify(coords.map(([a]) => Math.round(a)));
  return svg;
}

// «Últimas 6» of the computer: {puntos, unidad, record}; dashed and purple at body weight
export function minigrafica(mini, { ancho = 90, alto = 26 } = {}) {
  const svg = nodo("svg", { viewBox: `0 0 ${ancho} ${alto}`, width: ancho, height: alto,
    class: `mini${mini?.unidad === "reps" ? " mini-reps" : ""}`, "aria-hidden": "true" });
  const puntos = mini?.puntos ?? [];
  if (!puntos.length) return svg;
  const min = Math.min(...puntos), max = Math.max(...puntos);
  const x = (i) => (puntos.length === 1 ? ancho / 2 : 3 + (i * (ancho - 6)) / (puntos.length - 1));
  const y = (v) => (max === min ? alto / 2 : alto - 4 - ((v - min) / (max - min)) * (alto - 8));
  svg.append(nodo("polyline", { points: puntos.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" "),
    fill: "none", class: "linea-mini" }));
  if (mini.record !== null && mini.record !== undefined) {
    svg.append(nodo("circle", { cx: x(mini.record).toFixed(1), cy: y(puntos[mini.record]).toFixed(1), r: 2.8,
      class: "punto-record" }));
  }
  return svg;
}
