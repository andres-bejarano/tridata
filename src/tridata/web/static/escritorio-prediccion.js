// Unit 143 (REC-77, R-450..R-452, G-87): TriData on the computer, «Predicción». From
// GET /api/escritorio/prediccion?distancia= — the range «entre A y B» with the most likely and its pace, each method
// as a point on a timeline (touching it explains where it comes from: the mark it starts from with its session, the
// formula), whether the km are there (weekly km and long runs against what the distance asks) and the HR at that pace
// in the recent long sessions, each linked to its session. Drawn in our own SVG with the helpers of
// `escritorio-grafica.js`; the page (`escritorio.html`) is the 140's. Read only.

import { el } from "./escritorio-grafica.js";

const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const DIAS_SESIONES = [14, 42, 91, 182, 365]; // the periods of Sesiones
const PASOS = [30, 60, 120, 300, 600, 720, 900, 1200, 1800, 3600]; // seconds between the marks of the timeline
const FILA = 34;
const MARGEN = { izq: 90, der: 90, arriba: 22, abajo: 34 };

const p = { distancia: "maraton", datos: null, peticion: 0, abierto: null };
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

/** «3:12» (hours:minutes) from an hour on, «21:30» (minutes:seconds) under it — as `prediccion.texto_tiempo`. */
function tiempo(segundos) {
  const m = Math.floor(segundos / 60 + 0.5);
  if (m >= 60) return `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`;
  const s = Math.floor(segundos + 0.5);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

const dia = (iso) => new Date(`${iso}T12:00:00`);
const fechaCorta = (iso) => { const f = dia(iso); return `${f.getDate()} ${MESES[f.getMonth()]}`; };
const kmTexto = (m) => (m / 1000).toLocaleString("es-ES", { maximumFractionDigits: 3 });

function enlaceSesion(s) {
  const dias = Math.round((dia(p.datos.hoy) - dia(s.fecha)) / 86400000) + 1;
  const n = DIAS_SESIONES.find((d) => d >= dias) || DIAS_SESIONES[DIAS_SESIONES.length - 1];
  return `/escritorio?${new URLSearchParams({ sesion: s.actividad_id, dias: n, deporte: "correr" })}`;
}

// -- R1: the range and its timeline -------------------------------------------------------------------------------

function pintarHorquilla() {
  const d = p.datos;
  const tarjeta = $("#p-horquilla");
  const h = d.horquilla;
  $(".p-meta", tarjeta).textContent = `Predicción · ${kmTexto(d.metros)} km`;
  $("h2", tarjeta).textContent = h ? `${d.nombre}: ${h.texto}` : d.nombre;
  $(".p-mas-probable", tarjeta).hidden = !h;
  $(".p-probable", tarjeta).textContent = h ? `${h.probable} · ${h.ritmo}` : "";
  const avisos = [d.sin_marca, d.aviso].filter(Boolean);
  const aviso = $(".p-aviso", tarjeta);
  aviso.hidden = !avisos.length;
  aviso.textContent = avisos.join(" ");
  $(".p-nota", tarjeta).textContent = h ? d.nota : "";
  cerrarExplica();
  pintarLinea();
}

function pintarLinea() {
  const caja = $("#p-horquilla .p-linea");
  caja.replaceChildren();
  const d = p.datos;
  const h = d.horquilla;
  if (!h || !d.metodos.length) return;
  const ancho = Math.max(caja.clientWidth || 0, 480);
  const alto = MARGEN.arriba + FILA * d.metodos.length + MARGEN.abajo;
  const svg = el("svg", { viewBox: `0 0 ${ancho} ${alto}`, width: ancho, height: alto, role: "img",
    "aria-label": `${d.nombre}: ${h.texto}` }, caja);

  // the axis: from a little before the range to a little after it, in round steps
  const lo0 = h.desde_s - (h.hasta_s - h.desde_s) * 0.6 - 60;
  const hi0 = h.hasta_s + (h.hasta_s - h.desde_s) * 0.6 + 60;
  const paso = PASOS.find((s) => (hi0 - lo0) / s <= 6) || PASOS[PASOS.length - 1];
  const lo = Math.floor(lo0 / paso) * paso;
  const hi = Math.ceil(hi0 / paso) * paso;
  const x = (s) => MARGEN.izq + ((s - lo) / (hi - lo)) * (ancho - MARGEN.izq - MARGEN.der);
  const yEje = alto - MARGEN.abajo + 6;

  el("rect", { x: x(h.desde_s), y: 6, width: Math.max(2, x(h.hasta_s) - x(h.desde_s)), height: yEje - 12,
    rx: 6, class: "banda-horquilla" }, svg);
  for (const s of [h.desde_s, h.hasta_s]) {
    el("line", { x1: x(s), x2: x(s) + 0.01, y1: 6, y2: yEje - 6, class: "borde-horquilla" }, svg);
  }
  el("line", { x1: MARGEN.izq, x2: ancho - MARGEN.der, y1: yEje, y2: yEje + 0.01, class: "eje-p" }, svg);
  for (let s = lo; s <= hi + 1; s += paso) {
    texto(svg, x(s), yEje + 20, tiempo(s), { "text-anchor": "middle", class: "marca-p" });
  }

  d.metodos.forEach((m, k) => {
    const y = MARGEN.arriba + FILA * k;
    const g = el("g", { class: `metodo metodo-${m.id}`, "data-metodo": m.id, tabindex: "0", role: "button",
      "aria-label": `${m.texto} · ${m.etiqueta}: ver de dónde sale` }, svg);
    const cx = x(m.segundos);
    el("circle", { cx, cy: y, r: 9, class: "punto-metodo" }, g);
    const etiqueta = `${m.texto} · ${m.etiqueta}`;
    const derecha = cx + 16 + etiqueta.length * 7.4 < ancho;
    texto(g, derecha ? cx + 16 : cx - 16, y + 5, etiqueta,
      { "text-anchor": derecha ? "start" : "end", class: "texto-metodo" });
    g.addEventListener("click", () => explicar(m.id));
    g.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); explicar(m.id); }
    });
  });
}

// -- R3: where a method comes from ----------------------------------------------------------------------------------

function cerrarExplica() {
  p.abierto = null;
  const caja = $("#p-horquilla .p-explica");
  caja.hidden = true;
  caja.replaceChildren();
  for (const g of document.querySelectorAll("#p-horquilla .metodo")) g.classList.remove("elegido");
}

function explicar(id) {
  const m = p.datos.metodos.find((x) => x.id === id);
  if (!m) return;
  p.abierto = id;
  for (const g of document.querySelectorAll("#p-horquilla .metodo")) g.classList.toggle("elegido", g.dataset.metodo === id);
  const caja = $("#p-horquilla .p-explica");
  caja.replaceChildren();
  caja.className = `p-explica explica-${id}`;
  caja.appendChild(nuevo("h3", null, `${m.texto} · ${m.explica.titulo}`));
  caja.appendChild(nuevo("p", null, m.explica.texto));
  if (m.explica.formula) caja.appendChild(nuevo("p", "p-formula", m.explica.formula));
  if (m.explica.sesion) {
    const a = nuevo("a", "p-abrir", `Abrir «${m.explica.sesion.nombre || "la sesión"}» del ${fechaCorta(m.explica.sesion.fecha)} ›`);
    a.href = enlaceSesion(m.explica.sesion);
    caja.appendChild(a);
  }
  const cerrar = nuevo("button", "p-cerrar", "×");
  cerrar.type = "button";
  cerrar.setAttribute("aria-label", "Cerrar");
  cerrar.addEventListener("click", cerrarExplica);
  caja.appendChild(cerrar);
  caja.hidden = false;
}

// -- R2: the km and the HR at that pace -----------------------------------------------------------------------------

function barra(padre, rotulo, cifra, valor, objetivo) {
  const fila = nuevo("div", "p-barra");
  const arriba = nuevo("div", "p-barra-arriba");
  arriba.appendChild(nuevo("span", null, rotulo));
  arriba.appendChild(nuevo("b", "p-cifra", cifra));
  fila.appendChild(arriba);
  const fondo = nuevo("div", "p-barra-fondo");
  const lleno = nuevo("div", `p-barra-lleno ${objetivo && valor >= objetivo ? "llega" : "falta"}`);
  lleno.style.width = `${objetivo ? Math.min(100, (valor / objetivo) * 100) : 100}%`;
  if (!objetivo) lleno.classList.add("sin-objetivo");
  fondo.appendChild(lleno);
  fila.appendChild(fondo);
  padre.appendChild(fila);
}

function pintarKm() {
  const d = p.datos;
  const km = d.km;
  const barras = $("#p-km .p-barras");
  barras.replaceChildren();
  barra(barras, "Km por semana (media de 6 meses)", km.texto_semana, km.semana, km.pide);
  if (km.pide != null) {
    barra(barras, `Tiradas de ${km.larga_km} km o más (últimas 8 semanas)`, km.texto_largas, km.largas, km.largas_pide);
  }
  const metodo = d.metodos.find((m) => m.id === "km");
  const nota = $("#p-km .p-runalyze");
  nota.textContent = metodo ? metodo.explica.texto : (km.nota || "Sin marca de partida, no hay corrección por km que aplicar.");
}

function pintarPulso() {
  const pulso = p.datos.pulso;
  $("#p-pulso .p-frase").textContent = pulso.texto || "Sin predicción, no hay ritmo al que mirar tu pulso.";
  const lista = $("#p-pulso .p-sesiones");
  lista.replaceChildren();
  for (const s of pulso.sesiones) {
    const a = nuevo("a", "p-sesion");
    a.href = enlaceSesion(s);
    a.appendChild(nuevo("span", "p-sesion-que", `${fechaCorta(s.fecha)} · ${s.nombre || "Sesión"} · ${String(s.km).replace(".", ",")} km`));
    const deriva = s.deriva_pct != null ? ` · deriva ${String(s.deriva_pct).replace(".", ",")} %` : "";
    a.appendChild(nuevo("b", "p-sesion-cifras", `${s.pulso} ppm${deriva} · ${s.minutos} min a ese ritmo`));
    lista.appendChild(a);
  }
}

// -- loading ------------------------------------------------------------------------------------------------------

async function cargar() {
  const yo = ++p.peticion;
  const pantalla = $("#prediccion");
  pantalla.setAttribute("aria-busy", "true");
  let datos;
  try {
    const r = await fetch(`/api/escritorio/prediccion?${new URLSearchParams({ distancia: p.distancia })}`,
      { headers: { Accept: "application/json" } });
    datos = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(datos.error || `Error ${r.status}`);
  } catch (e) {
    if (yo !== p.peticion) return;
    pantalla.removeAttribute("aria-busy");
    const aviso = $("#p-horquilla .p-aviso");
    aviso.hidden = false;
    aviso.textContent = `No se ha podido leer la predicción: ${e.message}`;
    return;
  }
  if (yo !== p.peticion) return;
  pantalla.removeAttribute("aria-busy");
  p.datos = datos;
  pintarHorquilla();
  pintarKm();
  pintarPulso();
}

export function montarPrediccion() {
  document.title = "TriData · Predicción";
  $("#pantalla-sesiones").hidden = true;
  $("#prediccion").hidden = false;
  for (const a of document.querySelectorAll("nav.menu .menu-sub")) {
    if (a.getAttribute("href") === "/escritorio/prediccion") a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  for (const b of document.querySelectorAll(".p-distancia button")) {
    b.addEventListener("click", () => {
      p.distancia = b.dataset.distancia;
      for (const o of document.querySelectorAll(".p-distancia button")) o.classList.toggle("elegida", o === b);
      cargar();
    });
  }
  let espera = null;
  window.addEventListener("resize", () => {
    clearTimeout(espera);
    espera = setTimeout(() => {
      if (!p.datos) return;
      const abierto = p.abierto;
      pintarLinea();
      if (abierto) explicar(abierto);
    }, 120);
  });
  cargar();
}
