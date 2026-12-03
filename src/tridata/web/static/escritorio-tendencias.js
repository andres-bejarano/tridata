// Unit 142 (REC-76, R-445..R-449): TriData on the computer, «Tendencias». Four charts in a grid of 2 × 2 from
// GET /api/escritorio/tendencias?meses=&deporte=&comparar= — the efficiency of the easy runs with the mean of 4 weeks,
// the pace each week at half of the Z2 (G-86), the drift of each session over the temperature of its day (a point
// opens that session in Sesiones) and the best paces (or HRs) sustained against the period compared. Drawn in our own
// SVG with the helpers of `escritorio-grafica.js`; the page (`escritorio.html`) is the 140's. Read only.

import { coma, el, mmss } from "./escritorio-grafica.js";

const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const PERIODO = { 3: "3 meses", 6: "6 meses", 12: "1 año" };
const AHORA = { 3: "Últimos 3 meses", 6: "Últimos 6 meses", 12: "Último año" };
const DURACION = ["1′", "5′", "10′", "20′", "60′", "2 h"];
const DIAS_SESIONES = [14, 42, 91, 182, 365]; // the periods of Sesiones
const ALTO = 250;
const MARGEN = { izq: 46, der: 16, arriba: 12, abajo: 28 };
const PASOS = {
  ef: [0.01, 0.02, 0.05, 0.1, 0.2, 0.5],
  ritmo: [5, 10, 15, 20, 30, 60, 120, 300],
  kmh: [0.5, 1, 2, 5, 10],
  pct: [1, 2, 5, 10, 20],
  ppm: [2, 5, 10, 20, 50],
};

const t = { deporte: "correr", meses: 6, comparar: "anio", curva: "ritmo", datos: null, peticion: 0 };
const $ = (selector, raiz = document) => raiz.querySelector(selector);

function nuevo(etiqueta, clase, texto) {
  const e = document.createElement(etiqueta);
  if (clase) e.className = clase;
  if (texto != null) e.textContent = texto;
  return e;
}

function texto(padre, x, y, contenido, atributos = {}) {
  const e = el("text", { x, y, ...atributos }, padre);
  e.textContent = contenido;
  return e;
}

function titulo(padre, contenido) {
  el("title", {}, padre).textContent = contenido;
}

const dia = (iso) => new Date(`${iso}T12:00:00`);
const fechaCorta = (iso) => { const f = dia(iso); return `${f.getDate()} ${MESES[f.getMonth()]}`; };
const unRitmo = (v) => (t.datos?.deporte === "bici" ? `${coma(v, 1)} km/h` : `${mmss(v)} /km`);

// -- scales ------------------------------------------------------------------------------------------------------

function escalaY(valores, pasos, { invertida = false, minimo = null, maximo = null } = {}) {
  let lo = Math.min(...valores, ...(minimo != null ? [minimo] : []));
  let hi = Math.max(...valores, ...(maximo != null ? [maximo] : []));
  const paso = pasos.find((p) => (hi - lo) / p <= 4) || pasos[pasos.length - 1];
  lo = Math.floor(lo / paso) * paso;
  hi = Math.ceil(hi / paso) * paso;
  if (hi - lo < paso) hi = lo + paso;
  const ticks = [];
  for (let v = lo; v <= hi + paso / 1000; v += paso) ticks.push(Math.round(v * 1000) / 1000);
  const y0 = MARGEN.arriba;
  const y1 = ALTO - MARGEN.abajo;
  const y = (v) => {
    const f = (v - lo) / (hi - lo);
    return invertida ? y0 + f * (y1 - y0) : y1 - f * (y1 - y0);
  };
  return { y, ticks, lo, hi, base: invertida ? y0 : y1 };
}

function lienzo(caja, etiqueta) {
  const ancho = Math.max(320, Math.round(caja.clientWidth || 560));
  const svg = el("svg", { width: ancho, height: ALTO, viewBox: `0 0 ${ancho} ${ALTO}`, role: "img",
    "aria-label": etiqueta });
  caja.replaceChildren(svg);
  return { svg, x0: MARGEN.izq, x1: ancho - MARGEN.der, y0: MARGEN.arriba, y1: ALTO - MARGEN.abajo };
}

function rejilla(l, escala, formato) {
  const g = el("g", { class: "rejilla-t" }, l.svg);
  for (const v of escala.ticks) {
    const y = escala.y(v);
    el("line", { x1: l.x0, x2: l.x1, y1: y, y2: y, class: "linea-rejilla" }, g);
    texto(g, l.x0 - 6, y + 3.5, formato(v), { class: "eje-y", "text-anchor": "end" });
  }
}

function ejeFechas(l) {
  const desde = dia(t.datos.desde).getTime();
  const hasta = dia(t.datos.hasta).getTime();
  const x = (iso) => l.x0 + ((dia(iso).getTime() - desde) / Math.max(1, hasta - desde)) * (l.x1 - l.x0);
  const meses = [];
  const f = dia(t.datos.desde);
  f.setDate(1);
  f.setMonth(f.getMonth() + 1);
  while (f.getTime() <= hasta) {
    meses.push(new Date(f));
    f.setMonth(f.getMonth() + 1);
  }
  const salto = meses.length > 7 ? 2 : 1;
  const g = el("g", { class: "eje-x" }, l.svg);
  meses.forEach((m, i) => {
    if (i % salto) return;
    const iso = `${m.getFullYear()}-${String(m.getMonth() + 1).padStart(2, "0")}-01`;
    const xx = x(iso);
    el("line", { x1: xx, x2: xx, y1: l.y1, y2: l.y1 + 4, class: "marca-x" }, g);
    texto(g, xx, ALTO - 8, MESES[m.getMonth()], { "text-anchor": "middle" });
  });
  return x;
}

function aviso(tarjeta, mensaje) {
  const caja = $(".grafica-t", tarjeta);
  caja.replaceChildren(nuevo("p", "aviso-t", mensaje));
}

// -- R2: efficiency -----------------------------------------------------------------------------------------------

function pintarEficiencia() {
  const tarjeta = $("#t-eficiencia");
  const ef = t.datos.eficiencia;
  const cambio = $(".cambio", tarjeta);
  cambio.textContent = ef.texto ? `${ef.texto} en ${PERIODO[t.datos.meses]}` : "";
  cambio.className = `cambio ${ef.cambio_pct != null && ef.cambio_pct < 0 ? "peor" : "mejor"}`;
  if (ef.aviso) { aviso(tarjeta, ef.aviso); return; }
  const l = lienzo($(".grafica-t", tarjeta), "Eficiencia de los rodajes suaves y su media de 4 semanas");
  const valores = ef.puntos.map((p) => p.valor);
  const escala = escalaY(valores, PASOS.ef);
  rejilla(l, escala, (v) => coma(v, 2));
  const x = ejeFechas(l);
  const g = el("g", { class: "puntos-ef" }, l.svg);
  for (const p of ef.puntos) {
    const c = el("circle", { cx: x(p.fecha), cy: escala.y(p.valor), r: 4.5, class: "punto-ef" }, g);
    titulo(c, `${fechaCorta(p.fecha)} · eficiencia ${coma(p.valor, 2)}`);
  }
  const d = ef.media.map((m, i) => `${i ? "L" : "M"}${x(m.fecha).toFixed(1)} ${escala.y(m.valor).toFixed(1)}`);
  el("path", { d: d.join(" "), class: "linea-media" }, l.svg);
}

// -- R3: the pace at a fixed HR ------------------------------------------------------------------------------------

function pintarFijo() {
  const tarjeta = $("#t-fijo");
  const f = t.datos.pulso_fijo;
  const bici = t.datos.deporte === "bici";
  $("h2", tarjeta).textContent = f.ppm ? `${bici ? "Velocidad" : "Ritmo"} a ${f.ppm} ppm (mitad de tu Z2)`
    : `${bici ? "Velocidad" : "Ritmo"} a pulso fijo (mitad de tu Z2)`;
  $(".cambio", tarjeta).textContent = f.texto || "";
  const mejora = f.primero != null && (bici ? f.ultimo >= f.primero : f.ultimo <= f.primero);
  $(".cambio", tarjeta).className = `cambio ${mejora ? "mejor" : "peor"}`;
  $(".explica", tarjeta).textContent = f.ppm
    ? `Cada semana, a qué ${bici ? "velocidad" : "ritmo"} ibas cuando tu pulso estaba en ${f.ppm} ± 3 ppm (solo `
      + "minutos estables, sin los 10 primeros). Una semana con menos de 10 minutos así no tiene barra."
    : `Cada semana, a qué ${bici ? "velocidad" : "ritmo"} ibas con el pulso en la mitad de tu Z2.`;
  if (f.aviso) { aviso(tarjeta, f.aviso); return; }
  const clave = bici ? "velocidad_kmh" : "ritmo_s_km";
  const con = f.semanas.filter((s) => s[clave] != null);
  const l = lienzo($(".grafica-t", tarjeta), `${bici ? "Velocidad" : "Ritmo"} por semana a ${f.ppm} ppm`);
  const escala = escalaY(con.map((s) => s[clave]), bici ? PASOS.kmh : PASOS.ritmo, { invertida: !bici });
  rejilla(l, escala, bici ? (v) => coma(v, 1) : mmss);
  const x = ejeFechas(l);
  const hueco = (l.x1 - l.x0) / Math.max(1, f.semanas.length);
  const ancho = Math.max(3, Math.min(14, hueco * 0.62));
  const g = el("g", { class: "barras-fijo" }, l.svg);
  for (const s of con) {
    const centro = Math.min(l.x1 - ancho / 2, Math.max(l.x0 + ancho / 2,
      x(s.desde < t.datos.desde ? t.datos.desde : s.desde) + hueco / 2));
    const arriba = escala.y(s[clave]);
    const fondo = l.y1; // the slowest pace (or the lowest speed) is the floor: faster, taller
    const r = el("rect", { x: centro - ancho / 2, y: Math.min(arriba, fondo), width: ancho,
      height: Math.max(2, Math.abs(fondo - arriba)), rx: 2, class: "barra-fijo" }, g);
    titulo(r, `Semana del ${fechaCorta(s.desde)}: ${unRitmo(s[clave])} · ${s.minutos} min a ${f.ppm} ppm`);
  }
}

// -- R4: drift and temperature --------------------------------------------------------------------------------------

function diasParaSesiones(fecha) {
  const dias = Math.round((dia(t.datos.hasta) - dia(fecha)) / 86400000) + 1;
  return DIAS_SESIONES.find((d) => d >= dias) || DIAS_SESIONES[DIAS_SESIONES.length - 1];
}

function abrirSesion(p) {
  const q = new URLSearchParams({ sesion: p.actividad_id, dias: diasParaSesiones(p.fecha), deporte: t.datos.deporte });
  location.href = `/escritorio?${q}`;
}

function pintarDeriva() {
  const tarjeta = $("#t-deriva");
  const d = t.datos.derivas;
  $(".nota-t", tarjeta).hidden = Boolean(d.aviso);
  if (d.aviso) { aviso(tarjeta, d.aviso); return; }
  const l = lienzo($(".grafica-t", tarjeta), "Deriva del pulso de cada sesión con la temperatura de su día");
  l.x1 -= 22; // room for the °C on the right
  const pcts = d.puntos.map((p) => p.pct);
  const escala = escalaY(pcts, PASOS.pct, { minimo: 0, maximo: 10 });
  // the band of «bien» and the lines of 5 and 10 %
  el("rect", { x: l.x0, y: escala.y(5), width: l.x1 - l.x0, height: Math.max(0, escala.y(0) - escala.y(5)),
    class: "banda-bien" }, l.svg);
  rejilla(l, escala, (v) => `${v} %`);
  el("line", { x1: l.x0, x2: l.x1, y1: escala.y(5), y2: escala.y(5), class: "corte-verde" }, l.svg);
  el("line", { x1: l.x0, x2: l.x1, y1: escala.y(10), y2: escala.y(10), class: "corte-rojo" }, l.svg);
  const x = ejeFechas(l);
  // the temperature behind, on its own scale (right)
  const temps = d.puntos.map((p) => p.temperatura).filter((v) => v != null);
  const tope = Math.max(30, Math.ceil(Math.max(0, ...temps) / 10) * 10);
  const yT = (v) => l.y1 - (Math.max(0, v) / tope) * (l.y1 - l.y0);
  const gT = el("g", { class: "temperaturas" }, l.svg);
  for (const v of [0, tope / 2, tope]) texto(gT, l.x1 + 6, yT(v) + 3.5, `${v}°`, { class: "eje-t" });
  for (const p of d.puntos) {
    if (p.temperatura == null) continue;
    const r = el("rect", { x: x(p.fecha) - 3, y: yT(p.temperatura), width: 6,
      height: Math.max(1, l.y1 - yT(p.temperatura)), rx: 1.5, class: "barra-temperatura" }, gT);
    titulo(r, `${fechaCorta(p.fecha)}: ${p.temperatura} °C`);
  }
  const g = el("g", { class: "puntos-deriva" }, l.svg);
  for (const p of d.puntos) {
    const c = el("circle", { cx: x(p.fecha), cy: escala.y(p.pct), r: 6, tabindex: 0, role: "link",
      class: `punto-deriva deriva-${p.color}`,
      "aria-label": `${fechaCorta(p.fecha)}: deriva ${coma(p.pct, 1)} %, abrir la sesión`, "data-id": p.actividad_id },
    g);
    const temp = p.temperatura != null ? ` · ${p.temperatura} °C` : "";
    titulo(c, `${fechaCorta(p.fecha)}: deriva ${coma(p.pct, 1)} %${temp} · clic para abrirla`);
    c.addEventListener("click", () => abrirSesion(p));
    c.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); abrirSesion(p); } });
  }
}

// -- R5: the best sustained ----------------------------------------------------------------------------------------

function pintarMejores() {
  const tarjeta = $("#t-mejores");
  const m = t.datos.mejores;
  const ritmo = t.curva === "ritmo";
  const bici = t.datos.deporte === "bici";
  const serie = ritmo ? m.ritmo : m.pulso;
  const nombreAntes = t.datos.comparado.nombre;
  const leyenda = $(".leyenda-t", tarjeta);
  const que = ritmo ? (bici ? "Mejor velocidad media" : "Mejor ritmo medio") : "Mejor pulso medio";
  const hayAntes = serie.antes.some((v) => v != null);
  const muestra = (clase, nombre) => {
    const s = nuevo("span", clase);
    s.append(nuevo("i"), nombre);
    return s;
  };
  leyenda.replaceChildren(muestra("serie-ahora", AHORA[t.datos.meses]),
    muestra("serie-antes", hayAntes ? nombreAntes : `${nombreAntes} (sin sesiones)`),
    nuevo("span", "que-t", `${que} que aguantaste 1′, 5′, 10′, 20′, 60′ y 2 h`));
  const formato = ritmo ? (bici ? (v) => coma(v, 1) : mmss) : (v) => String(Math.round(v));
  const unidad = ritmo ? (bici ? " km/h" : " /km") : " ppm";
  const a20 = $(".a-20", tarjeta);
  const valor = (v) => (v == null ? "—" : `${formato(v)}${unidad}`);
  a20.textContent = m.aviso ? "" : `A 20′: ${valor(serie.ahora[3])} ahora · ${valor(serie.antes[3])} `
    + `${nombreAntes.toLowerCase().replace("periodo", "el periodo")}`;
  if (m.aviso) { aviso(tarjeta, m.aviso); return; }
  const l = lienzo($(".grafica-t", tarjeta), `${que} sostenido de 1 minuto a 2 horas, ahora y ${nombreAntes}`);
  const todos = [...serie.ahora, ...serie.antes].filter((v) => v != null);
  const escala = escalaY(todos, ritmo ? (bici ? PASOS.kmh : PASOS.ritmo) : PASOS.ppm, { invertida: ritmo && !bici });
  rejilla(l, escala, formato);
  const x = (i) => l.x0 + 10 + (i / (DURACION.length - 1)) * (l.x1 - l.x0 - 20);
  const gx = el("g", { class: "eje-x" }, l.svg);
  DURACION.forEach((n, i) => texto(gx, x(i), ALTO - 8, n, { "text-anchor": "middle" }));
  for (const [clave, clase] of [["antes", "linea-antes"], ["ahora", "linea-ahora"]]) {
    const valores = serie[clave];
    if (!valores.some((v) => v != null)) continue;
    let d = "";
    let corte = true;
    valores.forEach((v, i) => {
      if (v == null) { corte = true; return; }
      d += `${corte ? "M" : "L"}${x(i).toFixed(1)} ${escala.y(v).toFixed(1)} `;
      corte = false;
    });
    el("path", { d: d.trim(), class: clase }, l.svg);
    const g = el("g", { class: `puntos-${clave}` }, l.svg);
    valores.forEach((v, i) => {
      if (v == null) return;
      const c = el("circle", { cx: x(i), cy: escala.y(v), r: 4, class: `punto-${clave}` }, g);
      titulo(c, `${DURACION[i]}: ${formato(v)}${unidad} · ${clave === "ahora" ? AHORA[t.datos.meses] : nombreAntes}`);
    });
  }
}

// -- the whole screen ----------------------------------------------------------------------------------------------

function pintar() {
  if (!t.datos) return;
  pintarEficiencia();
  pintarFijo();
  pintarDeriva();
  pintarMejores();
}

async function cargar() {
  const yo = ++t.peticion;
  const pantalla = $("#tendencias");
  pantalla.setAttribute("aria-busy", "true");
  const q = new URLSearchParams({ meses: t.meses, deporte: t.deporte, comparar: t.comparar });
  let datos;
  try {
    const r = await fetch(`/api/escritorio/tendencias?${q}`, { headers: { Accept: "application/json" } });
    datos = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(datos.error || `Error ${r.status}`);
  } catch (e) {
    if (yo !== t.peticion) return;
    pantalla.removeAttribute("aria-busy");
    for (const id of ["#t-eficiencia", "#t-fijo", "#t-deriva", "#t-mejores"]) {
      aviso($(id), `No se han podido leer las tendencias: ${e.message}`);
    }
    return;
  }
  if (yo !== t.peticion) return;
  pantalla.removeAttribute("aria-busy");
  t.datos = datos;
  pintar();
}

export function montarTendencias() {
  document.title = "TriData · Tendencias";
  $("#pantalla-sesiones").hidden = true;
  $("#tendencias").hidden = false;
  for (const a of document.querySelectorAll("nav.menu .menu-sub")) {
    if (a.getAttribute("href") === "/escritorio/tendencias") a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  for (const b of document.querySelectorAll(".t-deporte button")) {
    b.addEventListener("click", () => {
      t.deporte = b.dataset.deporte;
      for (const o of document.querySelectorAll(".t-deporte button")) o.classList.toggle("elegida", o === b);
      cargar();
    });
  }
  $("#t-meses").addEventListener("change", (ev) => { t.meses = Number(ev.target.value); cargar(); });
  $("#t-comparar").addEventListener("change", (ev) => { t.comparar = ev.target.value; cargar(); });
  for (const b of document.querySelectorAll("#t-mejores [data-curva]")) {
    b.addEventListener("click", () => {
      t.curva = b.dataset.curva;
      for (const o of document.querySelectorAll("#t-mejores [data-curva]")) o.classList.toggle("elegido", o === b);
      if (t.datos) pintarMejores();
    });
  }
  let espera = null;
  window.addEventListener("resize", () => {
    clearTimeout(espera);
    espera = setTimeout(pintar, 120);
  });
  cargar();
}
