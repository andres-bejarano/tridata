// The Balance tab (unit 017). Plain ES module like peso.js, no build step, no chart library.
// The week from Monday to Sunday (◀ ▶ by weeks), what is above the objective and «Repartir lo que llevo»
// (saves nothing until «Aplicar»), the weight-and-deficit chart of grafica.js with its three ranges and the
// list of every week. The server does every sum (nutricion/balance.py); this only draws and asks.
// Unit 018: a fourth button, «Fechas…», draws the same chart between two dates (/api/balance?desde=&hasta=), with
// its form (`formularioFechas`). «repartido» only on the days of the spread.
// Unit 027: the Peso tab lives here. In this order: the weight of today (peso.js), the week, ONE chart with what to
// show (Peso · Las dos · Déficit) and the axis of the deficit (kcal · %) next to its range, «Tus semanas» (open)
// and «Últimos pesos» (folded). What to show and the axis are remembered on this phone (`localStorage`, in a try).
// Unit 129 (REC-66, R-395..R-398): the new look. «Peso» (peso.js), «Esta semana» in bars (green down the deficit,
// orange up the surplus, today striped while open; tapping a day opens it in Día) with its days under them, «Tus
// semanas» as in Fitness (a bar per week of its mean per day, a short table of the last 5 and «Ver todas»; tapping a
// week, bar or row, marks it and opens it below: its total, mean, weight, day by day and «Comparar» with another week)
// and «Tu evolución» as it was, under «Tus semanas». The bars are drawn here in SVG (`barras`); grafica.js is untouched.

import { graficaPesoDeficit, leyendaPesoDeficit } from "./grafica.js";
import { cargarPeso } from "./peso.js";

const enteras = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 0, useGrouping: "always" });
const unDecimal = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 1 });
const kilos = new Intl.NumberFormat("es-ES", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const nombreDia = new Intl.DateTimeFormat("es-ES", { weekday: "long", day: "numeric" });
const mesLargo = new Intl.DateTimeFormat("es-ES", { month: "long" });
const mesCorto = new Intl.DateTimeFormat("es-ES", { month: "short" });
const RANGOS = [["4s", "4 semanas"], ["3m", "3 meses"], ["todo", "Todo"]];
const VISTAS = [["peso", "Peso"], ["dos", "Las dos"], ["deficit", "Déficit"]];
const EJES = [["kcal", "Déficit en kcal"], ["pct", "Déficit en %"]];
const CLAVE_VISTA = "tridata.grafica-ver"; // unit 027: screen preferences of this phone, like the level of Hoy
const CLAVE_EJE = "tridata.grafica-eje";

let turno = 0; // drops a late answer when the tab is painted twice quickly
let semanaVista = null; // the Monday on screen (ISO), null = this week
let rango = "4s"; // the pressed button: "4s" | "3m" | "todo" | "fechas"
let ultimo = null; // { contenedor, irADia }
let fechas = null; // unit 018: { desde, hasta } last drawn between dates (kept in this module, never saved)
let enElFormulario = null; // unit 018: { desde, hasta } as typed, kept when going to another range and back
let hoyBalance = null;
let datosGrafica = null; // what the chart shows now
let vista = recordado(CLAVE_VISTA, VISTAS, "dos"); // unit 027: "peso" | "dos" | "deficit"
let eje = recordado(CLAVE_EJE, EJES, "kcal"); // unit 027: "kcal" | "pct"
let semanaAbierta = null; // unit 129: the Monday (ISO) of the week opened in «Tus semanas», null = none
let todasLasSemanas = false; // unit 129: «Ver todas» pressed
let compararCon = null; // unit 129: the Monday of the week «Comparar» shows next to the open one (null = the one before)
let diasDeSemana = new Map(); // unit 129: /api/balance/semana of each week opened, while the tab is not painted again
let turnoAbierta = 0;
const SEMANAS_EN_TABLA = 5;
const SEMANAS_EN_GRAFICA = 13;
const DIA_CORTO = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];
const LETRA_DIA = ["L", "M", "X", "J", "V", "S", "D"];
const SVG = "http://www.w3.org/2000/svg";

// A remembered choice, only if it is one of `opciones`; without storage (private mode, blocked) the default.
function recordado(clave, opciones, porDefecto) {
  try {
    const v = localStorage.getItem(clave);
    return opciones.some(([o]) => o === v) ? v : porDefecto;
  } catch {
    return porDefecto;
  }
}

function recordar(clave, valor) {
  try { localStorage.setItem(clave, valor); } catch { /* no storage: it holds until the page is closed */ }
}

function el(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  Object.assign(nodo, props);
  for (const hijo of hijos) if (hijo !== null && hijo !== undefined && hijo !== false) nodo.append(hijo);
  return nodo;
}

const comoFecha = (iso) => new Date(`${iso}T12:00:00`);
const sumarDias = (iso, n) => { const d = comoFecha(iso); d.setDate(d.getDate() + n); return d.toISOString().slice(0, 10); };
const mayuscula = (t) => t.charAt(0).toUpperCase() + t.slice(1);
const signo = (n) => (Math.round(n) > 0 ? "+" : Math.round(n) < 0 ? "−" : "");
const kcalSigno = (n) => `${signo(n)}${enteras.format(Math.abs(Math.round(n)))}`; // whole kcal, never «−0»
const pctSigno = (n) => (n === null || n === undefined ? "—"
  : `${n > 0 ? "+" : n < 0 ? "−" : ""}${unDecimal.format(Math.abs(n))} %`);
const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
const mes = (iso, fmt) => fmt.format(comoFecha(iso)).replace(".", "");

// «del 19 al 25 de octubre» / «del 28 de septiembre al 4 de octubre»; short: «del 12 al 18 oct».
export function delAl(desde, hasta, corto = false) {
  const fmt = corto ? mesCorto : mesLargo;
  const de = corto ? " " : " de ";
  const d1 = comoFecha(desde).getDate(), d2 = comoFecha(hasta).getDate();
  if (mes(desde, fmt) === mes(hasta, fmt)) return `del ${d1} al ${d2}${de}${mes(hasta, fmt)}`;
  return `del ${d1}${de}${mes(desde, fmt)} al ${d2}${de}${mes(hasta, fmt)}`;
}

async function pedir(ruta, cuerpo) {
  try {
    const r = await fetch(ruta, cuerpo === undefined ? undefined
      : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo) });
    let datos = {};
    try { datos = await r.json(); } catch { datos = {}; }
    return { ok: r.ok, estado: r.status, datos };
  } catch {
    return { ok: false, estado: 0, datos: { error: "No hay conexión con el PC." } };
  }
}

// Draws the whole tab into `contenedor`; `irADia(fecha)` opens that day in Hoy.
export async function pintarBalance(contenedor, irADia) {
  ultimo = { contenedor, irADia };
  const yo = ++turno;
  // unit 018 (the R12 family): while the tab is asked again, what it showed before cannot be tapped
  for (const b of contenedor.querySelectorAll("button")) b.disabled = true;
  const ruta = semanaVista ? `/api/balance/semana?fecha=${semanaVista}` : "/api/balance/semana";
  const [s, g, l, peso] = await Promise.all([pedir(ruta), pedir(rutaGrafica()), pedir("/api/balance/semanas"), cargarPeso()]);
  if (yo !== turno) return;
  const ultimos = peso.ultimos ? plegable("balance-ultimos-pesos", "Últimos pesos", false, peso.ultimos) : null;
  if (!s.ok || !g.ok || !l.ok) {
    contenedor.replaceChildren(peso.tarjeta, el("p", { className: "aviso", textContent: "No he podido cargar tu balance: no hay conexión con el PC." }));
    return;
  }
  if (s.datos.vacio) {
    contenedor.replaceChildren(...[peso.tarjeta, el("p", { className: "suave vacio-balance", textContent: "Aún no hay días con comida para enseñar." }), ultimos].filter(Boolean));
    return;
  }
  const tarjetaSemana = el("article", { id: "balance-semana", className: "tarjeta semana-balance" });
  pintarSemana(tarjetaSemana, s.datos, irADia);
  hoyBalance = s.datos.hoy;
  diasDeSemana = new Map();
  const tarjetaGrafica = el("article", { id: "balance-grafica", className: "tarjeta grafica" });
  // unit 129 (R-397, R-398): «Tus semanas» is a card of its own, and «Tu evolución» goes under it
  const tusSemanas = el("article", { id: "balance-tus-semanas", className: "tarjeta tus-semanas-balance" });
  contenedor.replaceChildren(...[peso.tarjeta, tarjetaSemana, tusSemanas, tarjetaGrafica, ultimos].filter(Boolean));
  pintarTusSemanas(tusSemanas, l.datos, irADia);
  pintarGrafica(tarjetaGrafica, g.datos);
}

// Unit 027: a list that folds (<details>), open or not when the tab is painted.
function plegable(id, titulo, abierto, contenido) {
  const caja = el("details", { id, className: "plegable", open: abierto }, el("summary", { textContent: titulo }), contenido);
  return caja;
}

function rutaGrafica() {
  if (rango === "fechas" && fechas) return `/api/balance?desde=${fechas.desde}&hasta=${fechas.hasta}`;
  return `/api/balance?rango=${rango === "fechas" ? "4s" : rango}`;
}

function repintar() {
  if (ultimo) pintarBalance(ultimo.contenedor, ultimo.irADia);
}

// -- the week ----------------------------------------------------------------------------------------

function textoObjetivo(f) {
  if (f.objetivo_pct === undefined) return "";
  if (f.repartido) return `${pctSigno(f.objetivo_pct)} · repartido`; // unit 018: only the days of the spread
  if (f.motivo && f.motivo.startsWith("carrera ")) return `${pctSigno(f.objetivo_pct)} · carrera`;
  return pctSigno(f.objetivo_pct);
}

const lado = (n) => (n < 0 ? "deficit" : n > 0 ? "superavit" : "");
const kcalCorto = (n) => kcalSigno(n); // «+1.047», «−499»: whole kcal, never «−0»

// «19 – 25 oct» / «27 jul – 2 ago» (unit 129: the weeks of «Tus semanas»).
function fechasCortas(desde, hasta) {
  const d1 = comoFecha(desde).getDate(), d2 = comoFecha(hasta).getDate();
  const m1 = mes(desde, mesCorto), m2 = mes(hasta, mesCorto);
  return m1 === m2 ? `${d1} – ${d2} ${m2}` : `${d1} ${m1} – ${d2} ${m2}`;
}

// Unit 129: what counts of a day (its food closed) or what is drawn striped (today with food, still open).
const provisionalHoy = (f, hoyISO) => !f.cuenta && f.dia === hoyISO && f.estado !== "sin_ajustes" && f.comido_kcal > 0;

// A row of a day (unit 129: one line, as in the week opened in «Tus semanas»): its name, eaten and spent (or its
// objective while it has not come), and its balance. `conObjetivo`: the days from today on say their objective
// («−22,5 % · repartido», «0 % · carrera»), which is what «Repartir» and «Volver al plan» change; `conOrigen`: the
// expenditure says whether it is real (Garmin) or estimated and a closed day its balance in % (as before unit 129).
function filaDia(f, hoyISO, irADia, { clase = "fila-dia", nombre, peso = null, conObjetivo = false, conOrigen = false } = {}) {
  const esHoy = f.dia === hoyISO;
  const boton = el("button", { type: "button", className: clase });
  boton.dataset.dia = f.dia;
  const partes = [];
  let cifra = "—";
  if (f.estado === "sin_ajustes") {
    partes.push("faltan ajustes ese día");
  } else if (f.cuenta || provisionalHoy(f, hoyISO)) {
    const origen = conOrigen ? ` ${f.gasto_origen === "garmin" ? "real" : "estimado"}` : "";
    partes.push(`comido ${enteras.format(Math.round(f.comido_kcal))}`, `gasto ${enteras.format(Math.round(f.gasto_kcal))}${origen}`);
    cifra = kcalCorto(f.balance_kcal);
    boton.classList.add(f.cuenta ? lado(f.balance_kcal) : "provisional");
    if (!f.cuenta) partes.push("provisional");
  } else if (f.dia < hoyISO) {
    partes.push(f.comido_kcal > 0 ? "sin la comida cerrada" : "sin comida apuntada");
  } else if (!conObjetivo) {
    partes.push("aún no ha llegado");
  }
  if (peso) partes.push(`${kilos.format(peso)} kg`);
  if (conObjetivo && f.dia >= hoyISO && f.estado !== "sin_ajustes" && textoObjetivo(f)) partes.push(`objetivo ${textoObjetivo(f)}`);
  boton.append(
    el("strong", { className: "nombre-dia", textContent: nombre ?? (esHoy ? "Hoy" : `${DIA_CORTO[comoFecha(f.dia).getDay() === 0 ? 6 : comoFecha(f.dia).getDay() - 1]} ${comoFecha(f.dia).getDate()}`) }),
    el("span", { className: "detalle-dia", textContent: partes.join(" · ") }),
    el("span", { className: "cifra-dia num" }, el("b", { textContent: cifra }),
      conOrigen && f.cuenta && f.balance_pct !== null && f.balance_pct !== undefined ? el("small", { textContent: ` (${pctSigno(f.balance_pct)})` }) : null));
  boton.addEventListener("click", () => irADia(f.dia));
  return boton;
}

// The total of the week in large and its mean per day (R-396: «−997 kcal · media −499/día (−20,8 %)»).
function resumenSemana(s) {
  const m = s.semana;
  if (!m || !m.dias) return el("p", { id: "balance-resumen", className: "resumen-semana suave", textContent: "Aún no hay ningún día con la comida cerrada esta semana." });
  return el("p", { id: "balance-resumen", className: "resumen-semana num" },
    el("span", { id: "balance-total", className: `cifra-grande ${lado(s.acumulado_kcal)}`, textContent: kcalCorto(s.acumulado_kcal) }),
    el("span", { textContent: ` kcal · media ${kcalCorto(m.balance_medio_kcal)}/día (${pctSigno(m.balance_pct)}) · ${plural(m.dias, "día", "días")}` }));
}

function pintarSemana(tarjeta, s, irADia) {
  const hoyISO = s.hoy;
  const anterior = el("button", { type: "button", id: "semana-anterior", className: "flecha", ariaLabel: "Semana anterior", textContent: "◀" });
  const siguiente = el("button", { type: "button", id: "semana-siguiente", className: "flecha", ariaLabel: "Semana siguiente", textContent: "▶" });
  anterior.disabled = Boolean(s.primer_dia) && s.desde <= s.primer_dia;
  siguiente.disabled = s.es_actual;
  anterior.addEventListener("click", () => { semanaVista = sumarDias(s.desde, -7); repintar(); });
  siguiente.addEventListener("click", () => { const sig = sumarDias(s.desde, 7); semanaVista = sig > hoyISO ? null : sig; repintar(); });
  const items = s.filas.map((f, i) => {
    const provisional = provisionalHoy(f, hoyISO);
    const cuenta = f.cuenta || provisional;
    return {
      clave: f.dia, dato: { dia: f.dia }, valor: cuenta ? f.balance_kcal : null, provisional,
      etiqueta: f.dia === hoyISO ? "hoy" : LETRA_DIA[i], hoy: f.dia === hoyISO,
      texto: cuenta ? kcalCorto(f.balance_kcal) : "",
      titulo: `${mayuscula(nombreDia.format(comoFecha(f.dia)).replace(",", ""))}: ${cuenta ? `${kcalCorto(f.balance_kcal)} kcal${provisional ? ", provisional" : ""}` : "sin balance"}`,
    };
  });
  const hayProvisional = items.some((x) => x.provisional);
  const nodos = [
    el("nav", { className: "semana-cab", ariaLabel: "Cambiar de semana" }, anterior,
      el("div", { className: "titulo-semana" },
        el("h2", { id: "balance-titulo", className: "cejilla", textContent: s.es_actual ? "Esta semana" : "Semana" }),
        el("span", { id: "balance-fechas", className: "suave", textContent: fechasCortas(s.desde, s.hasta) })),
      siguiente),
    resumenSemana(s),
    barras({ id: "balance-semana-barras", clase: "bal-dia", items, alto: 132, conValores: true,
      etiqueta: `Balance de cada día ${delAl(s.desde, s.hasta)}`, alTocar: (x) => irADia(x.clave) }),
    el("p", { className: "suave nota-semana", textContent: hayProvisional
      ? "Hoy va rayado: es provisional hasta que cierres el día. Toca un día para abrirlo." : "Toca un día para abrirlo." }),
    el("div", { className: "filas-semana" }, ...s.filas.map((f) => filaDia(f, hoyISO, irADia, { conObjetivo: true, conOrigen: true }))),
  ];
  if (!s.es_actual) {
    const volver = el("button", { type: "button", id: "volver-a-esta", className: "boton ancho", textContent: "Volver a esta semana" });
    volver.addEventListener("click", () => { semanaVista = null; repintar(); });
    nodos.push(volver);
  } else {
    nodos.push(...reparto(s));
  }
  tarjeta.replaceChildren(...nodos);
}

// -- unit 129: the bars, in SVG of its own ------------------------------------------------------------------------

function svg(etiqueta, atributos = {}, texto) {
  const nodo = document.createElementNS(SVG, etiqueta);
  for (const [k, v] of Object.entries(atributos)) if (v !== null && v !== undefined) nodo.setAttribute(k, v);
  if (texto !== undefined) nodo.textContent = texto;
  return nodo;
}

const r1 = (n) => Math.round(n * 10) / 10;

// A bar per item (`valor` null = empty), up from the zero line the surplus (orange) and down the deficit (green);
// `provisional` striped, `marcada` with a border, `enCurso` the week of today. Each bar is a `g.<clase>` that is
// tapped (or Enter) → `alTocar(item)`; under it its `etiqueta` (a day; some of the weeks), over or under it its `texto`.
function barras({ id, clase, items, alto = 130, conValores = false, etiqueta, alTocar }) {
  const W = 334, abajo = 18, arriba = conValores ? 16 : 6;
  const n = Math.max(1, items.length);
  const hueco = W / n;
  const ancho = Math.max(4, Math.min(32, hueco * 0.66));
  const valores = items.map((x) => x.valor).filter((v) => v !== null && v !== undefined);
  const sube = Math.max(0, ...valores), baja = Math.max(0, ...valores.map((v) => -v));
  const util = alto - arriba - abajo - (conValores ? 14 : 0);
  const escala = util / Math.max(300, sube + baja); // a small week is not blown up to the whole height
  const sobra = util - (sube + baja) * escala;
  // the zero line: in proportion to what goes up and down; in the middle with nothing yet
  const cero = r1(arriba + sube * escala + (sube + baja === 0 || (sube > 0 && baja > 0) ? sobra / 2 : sube > 0 ? sobra : 0));
  const dibujo = svg("svg", { id, class: `barras-balance ${clase}-barras`, viewBox: `0 0 ${W} ${alto}`, role: "group", "aria-label": etiqueta });
  dibujo.append(svg("line", { class: "linea-cero", x1: 0, x2: W, y1: cero, y2: cero }));
  items.forEach((x, i) => {
    const cx = r1(hueco * i + hueco / 2);
    const g = svg("g", { class: [clase, x.marcada ? "elegida" : "", x.enCurso ? "en-curso" : ""].filter(Boolean).join(" "),
      tabindex: "0", role: "button", "aria-label": x.titulo, "aria-pressed": x.marcada === undefined ? null : String(Boolean(x.marcada)) });
    for (const [k, v] of Object.entries(x.dato ?? {})) g.setAttribute(`data-${k}`, v);
    g.append(svg("title", {}, x.titulo));
    g.append(svg("rect", { class: "toque", x: r1(hueco * i), y: 0, width: r1(hueco), height: alto, fill: "transparent" }));
    if (x.valor === null || x.valor === undefined) {
      g.append(svg("rect", { class: "vacia", x: r1(cx - ancho / 2), y: r1(cero - 2), width: r1(ancho), height: 4, rx: 2 }));
    } else {
      const h = Math.max(3, r1(Math.abs(x.valor) * escala));
      const y = x.valor >= 0 ? r1(cero - h) : cero;
      g.append(svg("rect", { class: ["barra", lado(x.valor) || "superavit", x.provisional ? "provisional" : ""].filter(Boolean).join(" "),
        x: r1(cx - ancho / 2), y, width: r1(ancho), height: h, rx: Math.min(5, ancho / 3) }));
      if (conValores && x.texto) {
        const ty = x.valor >= 0 ? r1(y - 4) : r1(y + h + 11);
        g.append(svg("text", { class: "valor-barra", x: cx, y: ty, "text-anchor": "middle" }, x.texto));
      }
    }
    if (x.etiqueta) g.append(svg("text", { class: `etiqueta-dia${x.hoy ? " hoy" : ""}`, x: cx, y: alto - 4, "text-anchor": "middle" }, x.etiqueta));
    const tocar = () => alTocar(x);
    g.addEventListener("click", tocar);
    g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); tocar(); } });
    dibujo.append(g);
  });
  return dibujo;
}

// -- «Repartir lo que llevo» (R-20): propose, saving nothing; apply only on «Aplicar» -----------------

function reparto(s) {
  const nodos = [];
  const mensaje = el("p", { id: "reparto-mensaje", className: "aviso", role: "status", hidden: true });
  if (s.reparto_posible === true) {
    const boton = el("button", { type: "button", id: "repartir", className: "principal ancho", textContent: "Repartir lo que llevo" });
    const caja = el("div", { id: "reparto", className: "reparto desplegable", hidden: true });
    let propuesta = null;
    const pintarPropuesta = (p) => {
      propuesta = p;
      const aplicar = el("button", { type: "button", id: "reparto-aplicar", className: "principal", textContent: "Aplicar" });
      const no = el("button", { type: "button", id: "reparto-no", textContent: p.dias.length ? "No, déjalo" : "Entendido" });
      aplicar.disabled = !p.dias.length;
      no.addEventListener("click", () => { caja.hidden = true; boton.hidden = false; mensaje.hidden = true; });
      aplicar.addEventListener("click", async () => {
        aplicar.disabled = true;
        const r = await pedir("/api/balance/repartir", { aplicar: true, propuesta });
        if (r.estado === 409 && r.datos.propuesta) {
          pintarPropuesta(r.datos.propuesta);
          mensaje.textContent = "La semana ha cambiado desde la propuesta: mírala otra vez antes de aplicarla.";
          mensaje.hidden = false;
          return;
        }
        if (!r.ok) { aplicar.disabled = false; mensaje.textContent = r.datos.error ?? "No se ha podido aplicar."; mensaje.hidden = false; return; }
        repintar();
      });
      // unit 018: nothing to propose (already spread): only the reason, nothing to apply
      caja.replaceChildren(el("p", { id: "reparto-texto", textContent: p.texto }),
        p.dias.length ? el("p", { className: "suave", textContent: "Aún no se ha cambiado nada: solo si lo aplicas." }) : null,
        el("div", { className: "acciones" }, p.dias.length ? aplicar : null, no));
    };
    boton.addEventListener("click", async () => {
      boton.disabled = true;
      const r = await pedir("/api/balance/repartir", { aplicar: false });
      boton.disabled = false;
      if (!r.ok) { mensaje.textContent = r.datos.error ?? "No he podido calcular el reparto."; mensaje.hidden = false; return; }
      pintarPropuesta(r.datos.propuesta);
      mensaje.hidden = true;
      caja.hidden = false;
      boton.hidden = true;
      caja.scrollIntoView?.({ block: "center" }); // the proposal is below the week: bring it into sight
    });
    nodos.push(boton, caja);
  } else if (typeof s.reparto_posible === "string") {
    nodos.push(el("p", { id: "reparto-motivo", className: "suave", textContent: s.reparto_posible }));
  }
  if (s.volver_al_plan) {
    const volver = el("button", { type: "button", id: "volver-al-plan", className: "boton ancho", textContent: "Volver al plan" });
    const si = el("button", { type: "button", id: "volver-si", className: "principal", textContent: "Sí, volver al plan" });
    const no = el("button", { type: "button", id: "volver-no", textContent: "No" });
    const confirmar = el("div", { id: "volver-confirmar", className: "confirmar-borrado", hidden: true },
      el("p", { textContent: "Los días que quedan de esta semana vuelven al % de tu plan: también quita un % puesto a mano en esos días. Los días de mantenimiento antes de una carrera se quedan como están." }),
      el("div", { className: "acciones" }, si, no));
    volver.addEventListener("click", () => { confirmar.hidden = false; volver.hidden = true; });
    no.addEventListener("click", () => { confirmar.hidden = true; volver.hidden = false; });
    si.addEventListener("click", async () => {
      si.disabled = true;
      const r = await pedir("/api/balance/volver-al-plan", { confirmado: true });
      if (!r.ok) { si.disabled = false; mensaje.textContent = r.datos.error ?? "No se ha podido volver al plan."; mensaje.hidden = false; return; }
      repintar();
    });
    nodos.push(volver, confirmar);
  }
  nodos.push(mensaje);
  return nodos;
}

// -- the chart and its ranges ----------------------------------------------------------------------

const fechaLarga = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "long" });

// Unit 018: «Desde», «Hasta» (type=date, between `min` and `max`) and «Ver». «Ver» with
// the start after the end only says so: nothing is asked and the chart stays. `alVer(desde, hasta)` asks.
function formularioFechas({ prefijo, desde, hasta, min, max, alVer, alEscribir }) {
  const campo = (id, texto, valor) => {
    const entrada = el("input", { type: "date", id: `${prefijo}-${id}`, value: valor ?? "" });
    if (min) entrada.min = min;
    if (max) entrada.max = max;
    entrada.addEventListener("input", () => alEscribir?.({ desde: inicio.value, hasta: fin.value }));
    return [entrada, el("label", { className: "campo-fecha", htmlFor: `${prefijo}-${id}` }, el("span", { textContent: texto }), entrada)];
  };
  const [inicio, etiquetaInicio] = campo("desde", "Desde", desde);
  const [fin, etiquetaFin] = campo("hasta", "Hasta", hasta);
  const ver = el("button", { type: "button", id: `${prefijo}-ver`, className: "principal", textContent: "Ver" });
  const error = el("p", { id: `${prefijo}-fechas-error`, className: "aviso", role: "alert", hidden: true });
  ver.addEventListener("click", () => {
    error.hidden = true;
    if (!inicio.value || !fin.value) { error.textContent = "Elige las dos fechas."; error.hidden = false; return; }
    if (inicio.value > fin.value) { error.textContent = "La fecha de inicio tiene que ser anterior o igual a la de fin"; error.hidden = false; return; }
    alVer(inicio.value, fin.value, error);
  });
  return el("div", { id: `${prefijo}-fechas`, className: "fechas-grafica" },
    el("div", { className: "fechas-campos" }, etiquetaInicio, etiquetaFin, ver), error);
}

// Unit 018: under the chart, what a range between dates needs to say (the data start later, or there are none).
function notaFechas(prefijo, pedido, datos) {
  if (datos.vacio) return el("p", { id: `${prefijo}-fechas-nota`, className: "suave", textContent: "No hay días con datos entre esas fechas" });
  if (pedido && datos.desde && pedido.desde < datos.desde) {
    return el("p", { id: `${prefijo}-fechas-nota`, className: "suave", textContent: `Tus datos empiezan el ${fechaLarga.format(comoFecha(datos.desde))}` });
  }
  return null;
}

async function verEntreFechas(tarjeta, desde, hasta, error) {
  const r = await pedir(`/api/balance?desde=${desde}&hasta=${hasta}`);
  if (!r.ok) { error.textContent = r.datos.error ?? "No he podido cargar esas fechas."; error.hidden = false; return; }
  if (rango !== "fechas") return;
  fechas = { desde, hasta };
  pintarGrafica(tarjeta, r.datos);
}

function pintarGrafica(tarjeta, datos) {
  datosGrafica = datos;
  if (datos.hasta && !hoyBalance) hoyBalance = datos.hasta;
  const botones = RANGOS.map(([clave, texto]) => {
    const b = el("button", { type: "button", textContent: texto });
    b.setAttribute("aria-pressed", String(clave === rango));
    b.addEventListener("click", async () => {
      if (clave === rango) return;
      rango = clave;
      const r = await pedir(`/api/balance?rango=${clave}`);
      if (r.ok && rango === clave) pintarGrafica(tarjeta, r.datos);
    });
    return b;
  });
  const deFechas = el("button", { type: "button", id: "balance-fechas-boton", textContent: "Fechas…" });
  deFechas.setAttribute("aria-pressed", String(rango === "fechas"));
  deFechas.addEventListener("click", async () => {
    if (rango === "fechas") return;
    rango = "fechas";
    if (fechas) {
      const r = await pedir(rutaGrafica());
      if (r.ok && rango === "fechas") { pintarGrafica(tarjeta, r.datos); return; }
    }
    pintarGrafica(tarjeta, datosGrafica);
  });
  const ancho = tarjeta.clientWidth ? tarjeta.clientWidth - 10 : undefined;
  const que = datos.agrupado === "semana" ? "media diaria de cada semana" : "un día por barra";
  const entreFechas = rango === "fechas" && fechas && !datos.rango;
  const nodos = [
    el("div", { className: "dato-fila cabeza-grafica" }, el("strong", { textContent: "Tu evolución" }),
      entreFechas && datos.desde ? el("span", { id: "balance-periodo", className: "periodo", textContent: delAl(datos.desde, datos.hasta, true) }) : null,
      el("span", { className: "suave leyenda", textContent: que })),
    segmentado("grafica-vista", "Qué ver", VISTAS, vista, (v) => { vista = v; recordar(CLAVE_VISTA, v); pintarGrafica(tarjeta, datosGrafica); }),
    el("div", { id: "balance-selector", className: "segmentado rangos", role: "group", ariaLabel: "Rango de la gráfica" },
      el("div", { id: "balance-rangos", className: "rangos-fijos" }, ...botones), deFechas),
    segmentado("grafica-eje", "Eje del déficit", EJES, eje, (v) => { eje = v; recordar(CLAVE_EJE, v); pintarGrafica(tarjeta, datosGrafica); }),
  ];
  nodos.at(-1).hidden = vista === "peso"; // the axis is only that of the deficit
  if (rango === "fechas") {
    const valores = enElFormulario ?? fechas ?? { desde: datos.desde, hasta: datos.hasta };
    nodos.push(formularioFechas({
      prefijo: "balance", desde: valores.desde, hasta: valores.hasta, min: datos.primer_dia, max: hoyBalance,
      alEscribir: (v) => { enElFormulario = v; },
      alVer: (desde, hasta, error) => { enElFormulario = { desde, hasta }; verEntreFechas(tarjeta, desde, hasta, error); },
    }));
    if (entreFechas) nodos.push(notaFechas("balance", fechas, datos));
  }
  if (!(entreFechas && datos.vacio)) {
    nodos.push(graficaPesoDeficit(datos, ancho, { ver: vista, eje }), leyendaPesoDeficit(datos.objetivo, { ver: vista, eje }));
  }
  tarjeta.replaceChildren(...nodos.filter(Boolean));
}

// Unit 027: «Qué ver» and «Eje del déficit», buttons with aria-pressed like the range.
function segmentado(id, etiqueta, opciones, actual, alElegir) {
  const grupo = el("div", { id, className: `segmentado ${id}`, role: "group", ariaLabel: etiqueta });
  for (const [clave, texto] of opciones) {
    const b = el("button", { type: "button", textContent: texto });
    b.dataset.valor = clave;
    b.setAttribute("aria-pressed", String(clave === actual));
    b.addEventListener("click", () => { if (clave !== actual) alElegir(clave); });
    grupo.append(b);
  }
  return grupo;
}

// -- unit 129 (R-397): «Tus semanas» as in Fitness ----------------------------------------------------------------

function pintarTusSemanas(caja, datos, irADia) {
  const lista = datos.semanas; // newest first
  const hoyISO = datos.hoy;
  const lunesHoy = lista.length ? lista[0].desde : null;
  if (semanaAbierta && !lista.some((w) => w.desde === semanaAbierta)) semanaAbierta = null;
  const enGrafica = (todasLasSemanas ? lista : lista.slice(0, SEMANAS_EN_GRAFICA)).slice().reverse();
  const cada = Math.max(1, Math.round(enGrafica.length / 4));
  const items = enGrafica.map((w, i) => {
    const desdeFin = enGrafica.length - 1 - i;
    return {
      clave: w.desde, dato: { desde: w.desde }, valor: w.dias ? w.balance_medio_kcal : null,
      provisional: w.desde === lunesHoy, enCurso: w.desde === lunesHoy, marcada: w.desde === semanaAbierta,
      etiqueta: desdeFin % cada === 0 ? (w.desde === lunesHoy ? "esta" : `${comoFecha(w.desde).getDate()} ${mes(w.desde, mesCorto)}`) : "",
      hoy: w.desde === lunesHoy,
      titulo: `${fechasCortas(w.desde, w.hasta)}: ${w.dias ? `${kcalCorto(w.balance_medio_kcal)} kcal/día` : "sin días cerrados"}`,
    };
  });
  const abrir = (desde) => {
    semanaAbierta = semanaAbierta === desde ? null : desde;
    compararCon = null;
    pintarTusSemanas(caja, datos, irADia);
    caja.querySelector("#balance-semana-abierta")?.scrollIntoView?.({ block: "nearest" });
  };
  const nodos = [
    el("div", { className: "cab-tarjeta" }, el("h2", { className: "cejilla", textContent: "Tus semanas" }),
      el("span", { className: "suave", textContent: "kcal/día de media" })),
  ];
  if (!lista.length) {
    nodos.push(el("p", { className: "suave", textContent: "Aún no hay semanas con comida." }));
    caja.replaceChildren(...nodos);
    return;
  }
  nodos.push(barras({ id: "balance-semanas-grafica", clase: "bal-semana", items, alto: 150,
    etiqueta: "Balance medio por día de cada semana", alTocar: (x) => abrir(x.clave) }));
  nodos.push(tablaSemanas(lista, abrir));
  if (lista.length > SEMANAS_EN_TABLA) {
    const todas = el("button", { type: "button", id: "balance-semanas-todas", className: "boton ancho",
      textContent: todasLasSemanas ? "Ver solo las 5 últimas" : `Ver todas (${lista.length})` });
    todas.addEventListener("click", () => { todasLasSemanas = !todasLasSemanas; pintarTusSemanas(caja, datos, irADia); });
    nodos.push(todas);
  }
  if (semanaAbierta) nodos.push(semanaAbiertaCaja(lista, hoyISO, irADia, () => pintarTusSemanas(caja, datos, irADia), abrir));
  caja.replaceChildren(...nodos);
}

function tablaSemanas(lista, abrir) {
  const tabla = el("div", { id: "balance-semanas", className: "tabla-semanas", role: "list" },
    el("div", { className: "cab-tabla suave", ariaHidden: "true" },
      el("span", { textContent: "Semana" }), el("span", { textContent: "kcal/día" }), el("span", { textContent: "Peso" })));
  for (const w of (todasLasSemanas ? lista : lista.slice(0, SEMANAS_EN_TABLA))) {
    const dias = w.dias && w.dias < 7 ? ` · ${w.dias} d` : !w.dias ? " · sin días" : "";
    const b = el("button", { type: "button", className: "semana", role: "listitem" },
      el("span", { className: "sem-fechas", textContent: `${fechasCortas(w.desde, w.hasta)}${dias}` }),
      el("span", { className: `sem-kcal num ${w.dias ? lado(w.balance_medio_kcal) : ""}`, textContent: w.dias ? kcalCorto(w.balance_medio_kcal) : "—" }),
      el("span", { className: "sem-peso-celda num" }, el("span", { className: "sem-peso", textContent: w.peso_medio_kg === null ? "—" : kilos.format(w.peso_medio_kg) }),
        w.peso_medio_kg === null ? null : el("small", { className: "suave", textContent: " kg" })));
    b.dataset.desde = w.desde;
    b.setAttribute("aria-pressed", String(w.desde === semanaAbierta));
    b.addEventListener("click", () => abrir(w.desde));
    tabla.append(b);
  }
  return tabla;
}

// The week tapped, opened under the table: its figures, its days (bars and list) and «Comparar».
function semanaAbiertaCaja(lista, hoyISO, irADia, repintarCaja, abrir) {
  const i = lista.findIndex((w) => w.desde === semanaAbierta);
  const w = lista[i];
  const anterior = lista[i + 1] ?? null; // older
  const caja = el("section", { id: "balance-semana-abierta", className: "semana-abierta", ariaLabel: `Semana ${delAl(w.desde, w.hasta)}` });
  const mas = el("button", { type: "button", id: "abierta-anterior", className: "flecha", ariaLabel: "Semana anterior", textContent: "◀" });
  const menos = el("button", { type: "button", id: "abierta-siguiente", className: "flecha", ariaLabel: "Semana siguiente", textContent: "▶" });
  const cerrar = el("button", { type: "button", id: "abierta-cerrar", className: "flecha", ariaLabel: "Cerrar la semana", textContent: "✕" });
  mas.disabled = !anterior;
  menos.disabled = i === 0;
  mas.addEventListener("click", () => anterior && abrir(anterior.desde));
  menos.addEventListener("click", () => i > 0 && abrir(lista[i - 1].desde));
  cerrar.addEventListener("click", () => abrir(w.desde));
  const cambioPeso = w.peso_medio_kg !== null && anterior && anterior.peso_medio_kg !== null
    ? Math.round((w.peso_medio_kg - anterior.peso_medio_kg) * 10) / 10 : null;
  const dato = (id, titulo, valor, nota, claseValor = "") => el("div", { id, className: "dato-semana" },
    el("span", { className: "suave", textContent: titulo }), el("strong", { className: `cifra-grande num ${claseValor}`, textContent: valor }),
    el("span", { className: `suave nota-dato ${nota.clase ?? ""}`, textContent: nota.texto }));
  const dias = el("div", { className: "dias-abierta" }, el("p", { className: "suave", textContent: "Cargando sus días…" }));
  const grafica = el("div", { className: "grafica-abierta" });
  caja.append(
    el("div", { className: "abierta-cab" },
      el("div", { className: "titulo-semana" }, el("span", { className: "cejilla", textContent: "Semana" }),
        el("h3", { id: "abierta-titulo", textContent: fechasCortas(w.desde, w.hasta) })),
      el("div", { className: "flechas" }, mas, menos, cerrar)),
    el("div", { className: "datos-semana" },
      dato("abierta-balance", "Balance", w.dias ? kcalCorto(w.acumulado_kcal) : "—",
        { texto: w.dias ? `kcal en ${plural(w.dias, "día", "días")}` : "sin días cerrados" }, lado(w.acumulado_kcal)),
      dato("abierta-media", "Media", w.dias ? kcalCorto(w.balance_medio_kcal) : "—",
        { texto: w.dias ? `kcal/día · ${pctSigno(w.balance_pct)}` : "" }, w.dias ? lado(w.balance_medio_kcal) : ""),
      dato("abierta-peso", "Peso", w.peso_medio_kg === null ? "—" : `${kilos.format(w.peso_medio_kg)} kg`,
        cambioPeso === null ? { texto: "" } : cambioPeso === 0 ? { texto: "igual" }
          : { texto: `${cambioPeso < 0 ? "▼" : "▲"} ${kilos.format(Math.abs(cambioPeso))} kg`, clase: cambioPeso < 0 ? "baja" : "sube" })),
    el("h4", { className: "cejilla", textContent: "Día a día" }), grafica, dias,
    el("p", { className: "suave", textContent: "Toca un día para abrirlo en Día." }),
    comparar(lista, w));
  cargarDias(w, hoyISO, irADia, grafica, dias);
  return caja;
}

async function cargarDias(w, hoyISO, irADia, grafica, dias) {
  const yo = ++turnoAbierta;
  let datos = diasDeSemana.get(w.desde);
  if (!datos) {
    const r = await pedir(`/api/balance/semana?fecha=${w.desde}`);
    if (yo !== turnoAbierta) return;
    if (!r.ok) { dias.replaceChildren(el("p", { className: "aviso", textContent: "No he podido cargar los días de esa semana." })); return; }
    datos = r.datos;
    diasDeSemana.set(w.desde, datos);
  }
  const filas = datos.filas ?? [];
  const pesoDe = new Map((w.pesos ?? []).map((p) => [p.dia, p.kg]));
  grafica.replaceChildren(barras({ id: "abierta-barras", clase: "bal-dia", alto: 122, conValores: true,
    etiqueta: `Balance de cada día ${delAl(w.desde, w.hasta)}`, alTocar: (x) => irADia(x.clave),
    items: filas.map((f, i) => {
      const provisional = provisionalHoy(f, hoyISO);
      const cuenta = f.cuenta || provisional;
      return { clave: f.dia, dato: { dia: f.dia }, valor: cuenta ? f.balance_kcal : null, provisional,
        etiqueta: LETRA_DIA[i], texto: cuenta ? kcalCorto(f.balance_kcal) : "",
        titulo: `${DIA_CORTO[i]} ${comoFecha(f.dia).getDate()}: ${cuenta ? `${kcalCorto(f.balance_kcal)} kcal` : "sin balance"}` };
    }) }));
  dias.replaceChildren(...filas.map((f, i) => filaDia(f, hoyISO, irADia,
    { clase: "dia-semana", nombre: DIA_CORTO[i], peso: pesoDe.get(f.dia) ?? null })));
}

// «Comparar» with another week (the one before, by default): kcal/día, eaten and spent on average and weight.
function comparar(lista, w) {
  const otras = lista.filter((x) => x.desde !== w.desde);
  const caja = el("div", { className: "comparar-semanas" });
  if (!otras.length) {
    caja.append(el("h4", { className: "cejilla", textContent: "Comparar" }),
      el("p", { className: "suave", textContent: "No hay otra semana para comparar." }));
    return caja;
  }
  const i = lista.findIndex((x) => x.desde === w.desde);
  const porDefecto = (lista[i + 1] ?? lista[i - 1]).desde;
  const elegida = otras.find((x) => x.desde === compararCon) ?? otras.find((x) => x.desde === porDefecto);
  const selector = el("select", { id: "balance-comparar-con", className: "selector-comparar" },
    ...otras.map((x) => el("option", { value: x.desde, textContent: `con ${fechasCortas(x.desde, x.hasta)}`, selected: x.desde === elegida.desde })));
  selector.value = elegida.desde;
  const tabla = el("table", { id: "balance-comparar", className: "tabla-comparar num" });
  const pintar = (otra) => {
    const kcal = (x) => (x.dias ? kcalCorto(x.balance_medio_kcal) : "—");
    const entero = (v) => (v === null || v === undefined ? "—" : enteras.format(Math.round(v)));
    const kg = (v) => (v === null || v === undefined ? "—" : `${kilos.format(v)} kg`); // R6 of unit 027: a decimal says what it is
    const fila = (titulo, a, b, claseA = "") => el("tr", {}, el("th", { scope: "row", textContent: titulo }),
      el("td", { className: `esta ${claseA}`, textContent: a }), el("td", { className: "otra suave", textContent: b }));
    tabla.replaceChildren(
      el("thead", {}, el("tr", {}, el("th", { textContent: "" }), el("th", { scope: "col", className: "esta", textContent: "esta" }),
        el("th", { scope: "col", className: "otra suave", textContent: fechasCortas(otra.desde, otra.hasta) }))),
      el("tbody", {},
        fila("kcal/día", kcal(w), kcal(otra), w.dias ? lado(w.balance_medio_kcal) : ""),
        fila("Comido de media", entero(w.comido_medio_kcal), entero(otra.comido_medio_kcal)),
        fila("Gasto de media", entero(w.gasto_medio_kcal), entero(otra.gasto_medio_kcal)),
        fila("Peso", kg(w.peso_medio_kg), kg(otra.peso_medio_kg))));
  };
  selector.addEventListener("change", () => {
    compararCon = selector.value;
    pintar(otras.find((x) => x.desde === selector.value));
  });
  pintar(elegida);
  caja.append(el("div", { className: "cab-comparar" }, el("h4", { className: "cejilla", textContent: "Comparar" }),
    el("label", { className: "oculto", htmlFor: "balance-comparar-con", textContent: "Comparar con la semana" }), selector), tabla);
  return caja;
}
