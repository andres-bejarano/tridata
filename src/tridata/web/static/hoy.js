// Unit 030 (REC-18 of `ver-dia-movil`): Hoy at a glance. Plain ES module, no build step.
// Three cards from ONE answer, GET /api/hoy: Comida (eaten and what is left at the marked level, the same figures as
// Nutrición › Día), Entreno (today's activities) and Cómo llegas (sleep, resting HR, HRV with its 7-day mean and TSB,
// plus the hour of the last good sync and «↻ Actualizar Garmin»). Unit 080 (S-27): the card of the Asistente is gone.
// A Garmin datum that has not arrived says «aún no ha llegado» and one Garmin gave half-done «⚠ incompleto»: never
// a 0 (G-47). Tapping a card goes to its place. The button reuses POST /api/garmin/actualizar: while it runs it
// says so (Q-13); a failure says why with the words of the routine's warning and leaves data and hour as they were.
// Unit 099 (REC-43): below Comida, the card «Macros» (`macros` of /api/hoy): today's protein, carbohydrates and fat
// with «llevas», their objective and a bar; yesterday's verdict; tapping it opens and closes its 8 weeks in place.
// Unit 101 (REC-45, R-277): below 80 % of the kcal eaten with macros, only the warning (the share and how many foods
// have none) and the objective of the day, without bars.
// Unit 102 (REC-46, R-289): above the cards, «👟 Zapatillas» only while a shoe has 50 km or less to its cap or is past
// it (`zapatillas` of /api/hoy): «Meta Speed Sky Tokyo 350 de 400 km, toca cambiarla pronto». Without any, nothing of
// shoes is in Hoy: the box is emptied and hidden. It is not a `.tarjeta-hoy`; its link goes to Fitness.
// Unit 103 (REC-47, R-294): in that same box, after the warnings, «¿Con qué zapatilla corriste el 26/11 (8,1 km)?» with
// a button per shoe for each run of Garmin without one (`pregunta` in `zapatillas`); answering it
// (POST /api/zapatillas/carrera/ID) repaints Hoy and the question goes.
// Unit 106 (REC-50, R-308): between the warnings and the questions, one line per run of today or yesterday
// (`carrera` in `zapatillas`): «25/11: 12,4 km con SonicBlast» · «Cambiar» (or «… · Sin zapatilla» · «Elegir»); tapping
// it shows a button per shoe in use and one tap gives it that shoe and repaints Hoy. That run is not asked again.
// Unit 120 (REC-61, R-371..R-376): «Hoy completa», with the look chosen on 2026-12-02. On top, «Cómo llegas» in three
// rings (sleep, HRV, form) with their state in words and the resting HR under them; then the training of today; the
// food in positive («A 640 kcal del objetivo», «120 kcal por encima del objetivo», `comida_frase`) with a bar and,
// unfolded, protein, carbohydrates and fat as «112 / 112-140 g» with a bar each (fat in grams, `grasa_objetivo_g`); the
// week by sport (`semana`) with «N de M» when the plan foresaw sessions of it; the next race (`proxima_carrera`) and
// the weight with its trend (`peso`), each only when there is something to say. The rings are SVG of their own.
// Unit 131 (REC-66, R-400; look B of `EntrenoB.dc.html`): «Entreno de hoy · previsto» with the session of the plan in
// course (`entreno_previsto`: its name, the strip of colours by zone and its blocks with the repetitions grouped, the
// `lectura` of Fitness › Plan, «~56′» and «⌚ en tu Garmin») until Garmin brings an activity of today; then «Entreno de
// hoy · hecho», each activity with sport, distance, pace, HR and kcal (`entreno_hecho`) and under them «Previsto» and
// «Hecho» side by side. Without a session foreseen (or a rest day), the card is as before.
// Unit 157 (REC-79, R-461, R-463): under the training, «Movimiento del día: 7.900 pasos + bici 25 min · 476 kcal»
// (`movimiento` of /api/hoy, the kcal of the line of Nutrición › Día; without Garmin's steps «aún no ha llegado»,
// never 0). The node is created here (index.html untouched). Unit 163 (R-461, R-463 of the plans v69): no row per
// commute and no buttons of class in Hoy (they took a lot of room); a ride is corrected in its detail in Fitness or
// with the team, and Hoy shows it the next time it loads.
// Unit 160 (REC-84, REC-85; R-489..R-498): under the training, «Semana del plan» (`semana_plan` of /api/hoy): a row
// per day L..D with the short name of each session (G-92, computed by the server), today marked, «—» a day without
// anything and, on the past days, «✓» on the done and struck through the not done (the state of Fitness › Plan, G-91).
// Each row is a link to `#fitness/plan/AAAA-MM-DD` (plan.js opens that week with that day in sight). Without a plan in
// course the card is hidden. The next race and the weight are one line each («Maratón de Valencia · en 23 días»,
// «78,4 kg · −0,6 en 14 días»), without a big figure nor a chart, still taking to their place.
// Unit 167 (REC-85, R-496..R-498, R-502..R-505; S-147): Hoy more compact. «Entreno de hoy» folded in one or two lines
// (`#hoy-entreno-resumen`: «Series 3×5′ · ~56′», «Carrera · 45′ · 420 kcal», «y N más», «Hoy aún no has entrenado»;
// kcal that did not arrive say «⚠ incompleto», never 0, G-93) and tapping it unfolds in place the detail of always
// (strip, blocks, foreseen/done, the button of strength); the card no longer navigates, its link does. The movement of
// the day in its line, also folded. «Ayer: Carrera · 45′ · 420 kcal» (`ayer` of /api/hoy; «Ayer: descanso») takes to
// that day in Fitness › Plan. The weight in one line inside «Cómo llegas», taking to Balance; the race folded at the
// end («Próxima carrera · en 23 días»). The macros, a row each: name · bar · «95 de 112–140 g», the bar up to 1,25 ×
// the top of the objective (fat: 1,5 × its minimum) with the band of the objective (fat: a mark on its minimum).
// Unit 168 (REC-84, REC-86; R-489, R-493, R-506..R-508, G-94): the week alive. Folded in one line («Semana 14–20 dic ·
// 3 de 5 hechas», «· 2 fuera del plan» without anything planned, «· sin entrenos» without anything) that opens and
// closes in place (closed on every load of the page, on this week). Open, ‹ › to the week before and after (only those:
// GET /api/hoy/semana?lunes=, the last request wins, the old days are cleared while it loads and a failure is said in
// one line) and each day with its sessions in four states — done «✓», changed «↻», not done struck through and «fuera
// del plan» —, each with its words for the screen reader; the states are the server's (those of Fitness › Plan). The
// day (its letter, its number, the room of the row) and a session without a training done take to that day in
// Fitness › Plan; a training done (a session done or changed, or one out of the plan) to its detail in Fitness:
// «Tus semanas» with that week and that activity open (`#fitness/semanas/LUNES/ID`), strength to its session (162).
// Unit 174 (REC-89; R-537..R-545, C-704..C-712, C-718): Hoy sencilla. «Cómo llegas»: the rings and ONE line «80,9 kg
// · +4,0 en 14 d · Pulso 59 ppm» (without weight only the pulse, without pulse only the weight), no hour of the sync
// and the warning of Garmin only while it is not syncing (`garmin_sync.aviso`/`texto`, the words of Nutrición › Día).
// No «Entreno de hoy» and no «Ayer» (their fields of /api/hoy are no longer painted). «Comida»: «X de Y kcal» with its
// bar and a row per macro with its grams and its bar always (also below 80 % with macros; without a weight, without
// the band); tapping the food opens in place its detail: the warnings, the objectives and the 8 weeks. «Esta semana»
// always open: «14–20 dic · N de M» (only the dates since P-20261217-b7d9b4a4) (N what was done, the sessions done and what was out of the plan; M
// the sessions planned), each day one line with its sessions by the short name and what was done with a ✓ («Bici
// 1h14 ✓»), never «cambiada» nor «fuera del plan»; not done, no mark and not struck through; nothing, «descanso». A day
// with a training done takes to its analysis (the first one; each piece done to its own); without, to Fitness › Plan.
// Under the days, this week only, the movement of the day and the totals by sport (R-541, R-373).
// Unit 178 (REC-91; R-550..R-554, C-719..C-724): Hoy más compacta. The weight and the resting HR go to the line of the
// title, «Cómo llegas · 80,9 kg · 59 ppm» (without the change in 14 days; without weight only the pulse, without pulse
// only the weight, without both only the title), and nothing under the rings but the button. Hoy no longer paints
// «Movimiento del día» nor «Próxima carrera» (`movimiento` and `proxima_carrera` are still in /api/hoy for others).
// Each sport of the week says its time and its km («Bici 1 h 14 · 32 km»; the gym its sessions, «1 sesión»), never
// «N de M»: the plan changes during the week. Its bar is measured against the sport with the most time that week
// (full on it, the others in proportion, the gym by its time); a week without anything, every bar empty.

import { formatoFecha, formatoNumero } from "./formato.js";
import { lineaZapatilla, preguntaZapatilla } from "./fitness.js";
import { abrirFuerza, rutaFuerza } from "./fuerza.js"; // unit 162 (R1): the row «Fuerza» and the gym foreseen open its session

const $ = (id) => document.getElementById(id);
const enteras = formatoNumero({ maximumFractionDigits: 0, useGrouping: "always" });
const fechaLarga = formatoFecha({ weekday: "long", day: "numeric", month: "long" });
const kcal = (n) => `${enteras.format(Math.round(Math.abs(n)))} kcal`;
const conSigno = (n) => { const r = Math.round(n); return (r > 0 ? "+" : r < 0 ? "−" : "") + enteras.format(Math.abs(r)); };
const NO_HA_LLEGADO = "aún no ha llegado";
const decimal = formatoNumero({ minimumFractionDigits: 1, maximumFractionDigits: 1 });
const MACROS = [["proteina", "proteína", "Proteína"], ["hidratos", "hidratos", "Hidratos"]];
const SVG = "http://www.w3.org/2000/svg";
const RADIO = 36;
const VUELTA = 2 * Math.PI * RADIO; // the length of a whole ring
const fechaCorta = formatoFecha({ day: "numeric", month: "short" });

let api = null; // app.js's `api` (it keeps the «sin conexión» notice)
let alActualizarDia = () => {}; // app.js repaints Nutrición › Día with the day the button brings back
let motivos = {}; // the routine's words for each failure of the button (from /api/hoy)
let enMarcha = false;
let peticion = 0; // drops a late answer
let fechaHoy = null; // unit 162: the day painted, for the session of strength
let lunesActual = null; // unit 168: the Monday of this week (from /api/hoy)
let desplazamiento = 0; // unit 168: the week on screen, −1 · 0 · +1 from this one
let peticionSemana = 0; // unit 168: drops a late answer of another week
let toquesSemana = 0; // unit 168: taps on the week (‹ ›): a late /api/hoy does not undo them
let semanaDeHoy = null; // unit 174 (R-541): the totals by sport of this week (`semana` of /api/hoy)
let deportesOtra = null; // unit 180 (R-568): the totals by sport of the week before (`deportes` of /api/hoy/semana)
let detalleMacros = null; // unit 174 (R-545): what the detail of the food paints when it is opened

export function iniciarHoy(opciones) {
  ({ api, alActualizarDia } = opciones);
  $("hoy-actualizar").addEventListener("click", actualizarGarmin);
  $("hoy-semana-plan-anterior").addEventListener("click", () => irASemana(-1));
  $("hoy-semana-plan-siguiente").addEventListener("click", () => irASemana(1));
  $("hoy-semana-plan-dias").addEventListener("click", (evento) => { // unit 162: strength opens its own session
    const fuerza = evento.target.closest("a[data-fuerza]");
    if (!fuerza) return;
    evento.preventDefault();
    abrirFuerza(fuerza.dataset.fecha, fuerza.dataset.fuerza);
  });
  const comida = $("hoy-comida"); // unit 174 (R-544): tapping the food opens its detail, its link goes to Día
  comida.addEventListener("click", (evento) => {
    if (evento.target.closest("a") || evento.target.closest("#hoy-macros-semanas")) return;
    alternarSemanas();
  });
  $("hoy-macros").addEventListener("keydown", (evento) => {
    if (evento.key === "Enter" || evento.key === " ") { evento.preventDefault(); alternarSemanas(); }
  });
  for (const tarjeta of document.querySelectorAll("#hoy [data-ir]")) {
    tarjeta.addEventListener("click", (evento) => {
      if (evento.target.closest("a, button")) return; // its links and the Garmin button do their own thing
      location.hash = tarjeta.dataset.ir;
    });
  }
}

export async function cargarHoy() {
  const mia = ++peticion;
  const toques = toquesSemana;
  const { ok, datos } = await api("/api/hoy");
  if (mia !== peticion) return;
  if (toques !== toquesSemana) datos.semana_plan = undefined; // unit 168: the week the athlete went to stays
  if (!ok) {
    $("hoy-comida-detalle").textContent = datos.error ?? "No he podido cargar el día.";
    $("hoy-comida-detalle").hidden = false;
    return;
  }
  pintarHoy(datos);
}

function pintarHoy(h) {
  fechaHoy = h.fecha;
  $("hoy-fecha").textContent = fechaLarga.format(new Date(`${h.fecha}T12:00:00`)).replace(",", "");
  $("hoy-comida-detalle").hidden = true;
  pintarComida(h.comida);
  if (h.macros) pintarMacros(h.macros, h.grasa_objetivo_g);
  semanaDeHoy = h.semana ?? null;
  if (h.semana_plan !== undefined) pintarSemanaPlan(h.semana_plan);
  else pintarPie();
  pintarComoLlegas(h.como_llegas, h.peso);
  pintarZapatillas(h.zapatillas ?? []);
  motivos = h.garmin_sync.motivos ?? {};
  pintarAvisoGarmin(h.garmin_sync);
}

// unit 174 (R-538): no hour when all goes well; while Garmin is not syncing, the warning of always (R-91)
function pintarAvisoGarmin(s) {
  const aviso = $("hoy-garmin-aviso");
  aviso.textContent = s?.aviso ? s.texto : "";
  aviso.hidden = !s?.aviso;
}

// unit 102: nothing at all without a shoe to change (C-367), not even an empty card
function pintarZapatillas(lista) {
  const caja = $("hoy-zapatillas");
  if (!lista.length) { caja.replaceChildren(); caja.hidden = true; return; }
  const cabeza = nodo("div", "cab-hoy");
  const ir = nodo("a", "ver-mas", "Ver Fitness ›");
  ir.href = "#fitness";
  cabeza.append(nodo("h2", "", "👟 Zapatillas"), ir);
  const avisos = lista.filter((z) => !z.pregunta && !z.carrera);
  const hijos = [cabeza];
  if (avisos.length) {
    const lineas = nodo("ul", "lineas-zapatillas");
    lineas.append(...avisos.map((z) => nodo("li", `zapatilla-hoy ${z.estado}`, z.texto)));
    hijos.push(lineas);
  }
  hijos.push(...lista.filter((z) => z.carrera).map((l) => lineaZapatilla(l, elegirZapatilla)));
  hijos.push(...lista.filter((z) => z.pregunta).map((p) => preguntaZapatilla(p, elegirZapatilla)));
  caja.replaceChildren(...hijos);
  caja.hidden = false;
}

// unit 103 (C-375): the shoe of a run, from Hoy; then Hoy again (the question goes, a warning may come)
async function elegirZapatilla(carrera, zapatilla) {
  const { ok, datos } = await api(`/api/zapatillas/carrera/${encodeURIComponent(carrera)}`, { zapatilla });
  if (!ok) return datos.error ?? "No se ha podido guardar.";
  await cargarHoy();
  return null;
}

// Unit 174 (R-544): «1.240 de 2.115 kcal» (the eaten in big) and its bar; past the objective, in red as always
function pintarComida(c) {
  const tarjeta = $("hoy-comida");
  tarjeta.querySelector(".cifra").textContent = enteras.format(Math.round(c.total_kcal));
  $("hoy-queda-texto").textContent = `de ${kcal(c.objetivo_kcal)}`;
  tarjeta.classList.toggle("pasado", Math.round(c.queda_kcal) < 0);
  $("hoy-comida-barra").style.width = `${Math.max(0, Math.min(100, c.pct ?? 0))}%`;
}

// -- unit 099: the card «Macros» ------------------------------------------------------------------------------------

function nodo(etiqueta, clase, texto) {
  const n = document.createElement(etiqueta);
  if (clase) n.className = clase;
  if (texto !== undefined) n.textContent = texto;
  return n;
}

// Unit 167 (R-502): the bar measures up to 1,25 × the top of the objective (fat: 1,5 × its minimum): what is eaten
// filled with the colour of its macro (past the end, full) and the band of the objective (a range) or a mark (one
// number, the fat's minimum) on it, so below, within and above read at a glance.
function barra(llevas, desde, hasta, color) {
  const escala = (desde === hasta ? 1.5 : 1.25) * hasta;
  const pct = (g) => `${Math.max(0, Math.min(100, (g / escala) * 100)).toFixed(2)}%`;
  const b = nodo("div", `barra-macro ${color}`);
  b.setAttribute("aria-hidden", "true");
  const objetivo = nodo("span", desde === hasta ? "marca-macro" : "franja-macro");
  objetivo.style.left = pct(desde);
  if (desde !== hasta) objetivo.style.width = pct(hasta - desde);
  const lleno = nodo("span", "lleno-macro");
  lleno.style.width = pct(llevas);
  b.append(objetivo, lleno); // the band behind what is eaten; the mark (z-index) on top
  return b;
}

const estadoMacro = (g, desde, hasta) => (g < desde ? "bajo" : g > hasta ? "encima" : "dentro");

// Unit 174 (R-544): «Proteína» · its thin bar · «95 g» in one row; without a bar (no objective in grams), the grams
function filaMacro(nombre, texto, laBarra, estado) {
  const fila = nodo("li", `macro-fila${laBarra ? "" : " sin-barra"}`);
  if (estado) fila.dataset.estado = estado;
  fila.append(nodo("span", "nombre-macro", nombre));
  if (laBarra) fila.append(laBarra);
  fila.append(nodo("span", "cifra-macro num", texto));
  return fila;
}

const COLORES = { proteina: "lima", hidratos: "acento" };
const gramos = (g) => `${enteras.format(Math.round(g))} g`;
const rangoG = (a, b) => (a === b ? `${a} g` : `${a}–${b} g`);
const rangoKg = (a, b) => `${decimal.format(a)}–${decimal.format(b)} g/kg`;
const objetivoGrasa = (g) => (g ? `≥ ${g} g` : "≥ 20 %");

// Unit 174 (R-544, R-545): the three rows always, whatever share of the kcal has macros (the warning goes to the
// detail); with a weight each bar with the band of its objective, the fat with the mark of its minimum (R-502);
// without a weight (no objective in grams) protein and carbohydrates only say their grams, without a band.
function pintarMacros(m, grasaG) {
  const d = m.hoy;
  const filas = MACROS.map(([clave, , titulo]) => {
    const x = d[clave];
    if (!x.objetivo_g) return filaMacro(titulo, gramos(x.g), null);
    const [a, b] = x.objetivo_g;
    return filaMacro(titulo, gramos(x.g), barra(x.g, a, b, COLORES[clave]), estadoMacro(x.g, a, b));
  });
  filas.push(filaMacro("Grasa", gramos(d.grasa.g), grasaG ? barra(d.grasa.g, grasaG, grasaG, "amarillo") : null,
    grasaG ? (d.grasa.g < grasaG ? "bajo" : "dentro") : null));
  $("hoy-macros-barras").replaceChildren(...filas);
  detalleMacros = { m, grasaG };
  pintarDetalle();
}

// the detail is in the page only while it is open: closed, nothing of it (no hidden «sin macros» nor «objetivo»)
function pintarDetalle() {
  const abierto = $("hoy-macros").getAttribute("aria-expanded") === "true";
  if (!abierto || !detalleMacros) {
    $("hoy-macros-aviso").replaceChildren();
    $("hoy-macros-aviso").hidden = true;
    $("hoy-macros-objetivos").replaceChildren();
    $("hoy-macros-lista").replaceChildren();
    return;
  }
  const { m, grasaG } = detalleMacros;
  pintarAvisos(m.hoy);
  pintarObjetivos(m.hoy, grasaG);
  pintarSemanas(m.semanas);
}

// the detail: the warning of the share with macros and the one of the weight (R-545)
function pintarAvisos(d) {
  const avisos = [d.estado === "completo" ? null : d.aviso, d.aviso_peso].filter(Boolean);
  $("hoy-macros-aviso").textContent = avisos.join(" · ");
  $("hoy-macros-aviso").hidden = !avisos.length;
}

// the detail: «Proteína: objetivo 112–140 g» (without a weight, in g/kg), «Grasa: objetivo ≥ 59 g» (R-545)
function pintarObjetivos(d, grasaG) {
  const filas = MACROS.map(([clave, , titulo]) => {
    const x = d[clave];
    return nodo("li", "", `${titulo}: objetivo ${x.objetivo_g ? rangoG(...x.objetivo_g) : rangoKg(...x.objetivo_g_kg)}`);
  });
  filas.push(nodo("li", "", `Grasa: objetivo ${objetivoGrasa(grasaG)}`));
  $("hoy-macros-objetivos").replaceChildren(...filas);
}

function pintarSemanas(semanas) {
  const filas = [...semanas].reverse().map((s) => { // the current week first
    const fila = nodo("div", "macro-semana");
    fila.append(nodo("strong", "", `Semana del ${fechaCorta.format(new Date(`${s.lunes}T12:00:00`))}`));
    if (s.sin_macros) {
      fila.append(nodo("span", "", "sin macros"));
      return fila;
    }
    const partes = MACROS.filter(([clave]) => s[clave])
      .map(([clave, nombre]) => `${nombre} ${decimal.format(s[clave].media_g_kg)} g/kg · ${s[clave].en_rango} de ${s[clave].dias} días`);
    if (s.grasa) partes.push(`grasa ${s.grasa.media_pct} % · ${s.grasa.en_rango} de ${s.grasa.dias} días`);
    for (const p of partes) fila.append(nodo("span", "", p));
    return fila;
  });
  $("hoy-macros-lista").replaceChildren(...filas);
}

function alternarSemanas() {
  const macros = $("hoy-macros");
  const abrir = macros.getAttribute("aria-expanded") !== "true";
  macros.setAttribute("aria-expanded", String(abrir));
  $("hoy-macros-semanas").hidden = !abrir;
  $("hoy-comida").classList.toggle("abierta", abrir);
  pintarDetalle();
}

function horas(segundos) {
  const minutos = Math.round(segundos / 60);
  return `${Math.floor(minutos / 60)} h ${String(minutos % 60).padStart(2, "0")}`;
}

// -- unit 120 (R-376): «Cómo llegas» in three rings ------------------------------------------------------------------

// A ring of its own (no library): the track, the arc filled to `parte` (0-1) with the colour of its state, the figure.
function anillo(cifra, parte, color, etiqueta) {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", "0 0 84 84");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", etiqueta);
  const circulo = (clase) => {
    const c = document.createElementNS(SVG, "circle");
    for (const [k, v] of [["cx", 42], ["cy", 42], ["r", RADIO], ["class", clase]]) c.setAttribute(k, v);
    return c;
  };
  const pista = circulo("pista-anillo");
  svg.append(pista);
  if (parte > 0) {
    const arco = circulo(`arco-anillo ${color}`);
    const largo = Math.max(0, Math.min(1, parte)) * VUELTA;
    arco.setAttribute("stroke-dasharray", `${largo.toFixed(1)} ${VUELTA.toFixed(1)}`);
    arco.setAttribute("transform", "rotate(-90 42 42)");
    svg.append(arco);
  }
  const texto = document.createElementNS(SVG, "text");
  for (const [k, v] of [["x", 42], ["y", 51], ["text-anchor", "middle"], ["class", "cifra-anillo"]]) texto.setAttribute(k, v);
  texto.textContent = cifra;
  svg.append(texto);
  return svg;
}

function pintarAnillo(id, { cifra, parte, color, nombre, estado, falta }) {
  const caja = $(id);
  caja.classList.toggle("falta", Boolean(falta));
  caja.replaceChildren(anillo(cifra, parte, color, `${nombre} ${cifra}, ${estado}`),
    nodo("span", "nombre-anillo", nombre), nodo("span", "estado-anillo", estado));
}

const FALTA = { cifra: "—", parte: 0, color: "", estado: NO_HA_LLEGADO, falta: true };

// Sleep: by its score (80 or more «bien», 60 or more «regular», else «flojo»); without a score, by its hours (7 h, 6 h).
function sueno(s) {
  if (s.estado === "no_ha_llegado") return { ...FALTA, nombre: "Sueño" };
  const h = s.segundos / 3600;
  const nivel = s.puntuacion ? (s.puntuacion >= 80 ? 2 : s.puntuacion >= 60 ? 1 : 0) : (h >= 7 ? 2 : h >= 6 ? 1 : 0);
  return { cifra: s.puntuacion ? String(s.puntuacion) : decimal.format(h), parte: s.puntuacion ? s.puntuacion / 100 : h / 8,
    color: ["peligro", "amarillo", "lima"][nivel], nombre: `Sueño · ${horas(s.segundos)}`,
    estado: ["flojo", "regular", "bien"][nivel] };
}

// HRV: against the mean of its 7 nights, within ±10 % «en rango», else «baja» or «alta».
function vfc(v) {
  const media = v.media_7d ? ` · media ${enteras.format(Math.round(v.media_7d))}` : "";
  if (v.estado === "no_ha_llegado") return { ...FALTA, nombre: `VFC${media}` };
  const valor = Math.round(v.valor);
  let estado = "en rango";
  if (v.media_7d && v.valor < v.media_7d * 0.9) estado = "baja";
  else if (v.media_7d && v.valor > v.media_7d * 1.1) estado = "alta";
  return { cifra: enteras.format(valor), parte: v.media_7d ? v.valor / (v.media_7d * 1.4) : 0.7,
    color: estado === "en rango" ? "acento" : "amarillo", nombre: `VFC ${enteras.format(valor)} ms${media}`, estado };
}

// Form (TSB): above +5 «fresco», from −5 «equilibrado», from −30 «cargado», below «muy cargado».
function forma(f) {
  if (f.estado === "no_ha_llegado") return { ...FALTA, nombre: "Forma" };
  const t = Math.round(f.valor);
  const [estado, color] = t > 5 ? ["fresco", "lima"] : t >= -5 ? ["equilibrado", "lima"]
    : t >= -30 ? ["cargado", "amarillo"] : ["muy cargado", "peligro"];
  return { cifra: conSigno(t) || "0", parte: Math.max(0.04, (t + 30) / 60), color, nombre: "Forma (TSB)", estado };
}

// Unit 178 (R-550): «Cómo llegas · 80,9 kg · 59 ppm» in the line of the title (without the weight only the pulse,
// without the pulse only the weight, without both only the title); the weight is a link to Nutrición › Balance
function pintarComoLlegas(c, p) {
  pintarAnillo("hoy-sueno", sueno(c.sueno));
  pintarAnillo("hoy-hrv", vfc(c.hrv));
  pintarAnillo("hoy-frescura", forma(c.frescura));
  const pulso = $("hoy-pulso");
  const r = c.pulso_reposo;
  const hayPulso = Boolean(r.estado !== "no_ha_llegado" && r.valor);
  pulso.textContent = hayPulso ? `${r.valor} ppm${r.estado === "incompleto" ? " ⚠ incompleto" : ""}` : ""; // G-47
  pulso.classList.toggle("incompleto", r.estado === "incompleto");
  pulso.hidden = !hayPulso;
  const peso = $("hoy-peso");
  peso.textContent = p ? `${decimal.format(p.kg)} kg` : "";
  peso.hidden = !p;
  $("hoy-peso-punto").textContent = p ? " · " : ""; // no hidden text: the title reads as it looks
  $("hoy-pulso-punto").textContent = hayPulso ? " · " : "";
}

// -- unit 120 (R-373): the week by sport; unit 174 (R-541): inside «Esta semana», under the days ------------------

const COLOR_DEPORTE = { natacion: "nado", bici: "acento", carrera: "lima", gimnasio: "amarillo" };

// «35 min», «1 h 14», «2 h» (as /api/hoy writes the hours of the bike, `hoy.py::_horas`)
function tiempo(segundos) {
  const minutos = Math.round(segundos / 60);
  if (minutos < 60) return `${minutos} min`;
  return minutos % 60 ? `${Math.floor(minutos / 60)} h ${String(minutos % 60).padStart(2, "0")}` : `${Math.floor(minutos / 60)} h`;
}

const unDecimal = formatoNumero({ maximumFractionDigits: 1 }); // «32», «6,6» (as `hoy.py::_coma`)

// unit 178 (R-552): «1 h 14 · 32 km», «0 min». Never «N de M». Unit 180 (R-566): the gym, its time and its sessions,
// «1 h 19 · 1 sesión», «2 h 05 · 2 sesiones»; without anything, «0 min»
function valorDeporte(d) {
  const otro = d.clave === "gimnasio"
    ? (d.sesiones > 0 ? `${d.sesiones} ${d.sesiones === 1 ? "sesión" : "sesiones"}` : null)
    : (d.km > 0 ? `${unDecimal.format(d.km)} km` : null);
  return [tiempo(d.segundos || 0), otro].filter(Boolean).join(" · ");
}

// unit 178 (R-553): each bar against the sport with the most time of the week (the gym by its time too); a week
// without anything, every bar empty
function pintarSemana(s) {
  if (!s) { $("hoy-semana-filas").replaceChildren(); return; }
  const tope = Math.max(0, ...s.deportes.map((d) => d.segundos || 0));
  $("hoy-semana-filas").replaceChildren(...s.deportes.map((d) => {
    const fila = nodo("div", "fila-deporte");
    const pista = nodo("div", `barra-deporte ${COLOR_DEPORTE[d.clave]}`);
    const lleno = nodo("span");
    lleno.style.width = tope ? `${((d.segundos || 0) / tope) * 100}%` : "0";
    pista.append(lleno);
    fila.append(nodo("span", "nombre-deporte", d.nombre), pista, nodo("span", "valor-deporte num", valorDeporte(d)));
    return fila;
  }));
  // unit 180 (R-567): «Total 3 h 13», the sum of the four with the same hours as each sport; nothing, «Total 0 min»
  const total = nodo("div", "fila-total");
  const suma = s.deportes.reduce((n, d) => n + (d.segundos || 0), 0);
  total.append(nodo("span", "nombre-deporte", "Total"), nodo("span"), nodo("span", "valor-deporte num", tiempo(suma)));
  $("hoy-semana-filas").append(total);
}

// unit 180 (R-568): the totals of the week on screen — this one (/api/hoy), the week before (its `deportes` of
// /api/hoy/semana, once they arrive); the one after, or a week that did not load, none (hidden)
function pintarPie() {
  const s = desplazamiento === 0 ? semanaDeHoy : (desplazamiento < 0 && deportesOtra ? { deportes: deportesOtra } : null);
  $("hoy-semana-pie").hidden = !s;
  pintarSemana(s);
}

// -- unit 160: «Semana del plan»; unit 168: the week alive; unit 174: always open, a ✓ on what was done -------------

const HECHAS = new Set(["hecha", "cambiada"]); // unit 174 (R-540): «cambiada» is done, and painted as done
const sumarDias = (iso, n) => { const d = new Date(`${iso}T12:00:00Z`); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };

// «40′», «1h14», «2h»: the minutes of a training done, short (R-540, «Bici 1h14 ✓»)
function minutosCortos(m) {
  if (m < 60) return `${m}′`;
  const resto = m % 60;
  return `${Math.floor(m / 60)}h${resto ? String(resto).padStart(2, "0") : ""}`;
}

// a piece of a day: «Easy Run ✓» (done, also changed), «Series» (not done or to come: no mark, never struck through)
// or «Bici 1h14 ✓» (done out of the plan, never said so); done, a link to its detail in Fitness (strength: its session)
function pieza(texto, entreno, dia, lunes) {
  const caja = nodo(entreno ? "a" : "span", `sesion-semana-plan${entreno ? " hecha" : ""}`, texto);
  if (!entreno) return caja;
  caja.append(" ", nodo("span", "marca", "✓"), nodo("span", "solo-lector", " hecho"));
  enlazarEntreno(caja, entreno.id, entreno.deporte, dia, lunes);
  return caja;
}

function piezasDelDia(d, lunes) {
  const sesiones = d.sesiones.map((s) => {
    const hecha = HECHAS.has(s.estado) && s.actividad;
    return { texto: s.nombre, entreno: hecha ? s.actividad : null };
  });
  const fuera = d.fuera_del_plan.map((a) => ({
    texto: `${a.texto.slice(0, a.texto.lastIndexOf(" "))} ${minutosCortos(a.minutos)}`,
    entreno: { id: a.actividad_id, deporte: a.deporte } }));
  return [...sesiones, ...fuera].map((x) => ({ ...x, nodo: pieza(x.texto, x.entreno, d.fecha, lunes) }));
}

function enlazarEntreno(enlace, id, deporte, dia, lunes) {
  delete enlace.dataset.fuerza;
  if (deporte === "fuerza") {
    enlace.href = rutaFuerza(dia, id);
    Object.assign(enlace.dataset, { fuerza: id, fecha: dia });
  } else enlace.href = `#fitness/semanas/${lunes}/${encodeURIComponent(id)}`;
}

// «14–20 dic · 2 de 3» (N: the sessions done and what was done out of the plan; M: the sessions
// planned); without anything planned «· 2 entrenos» or «· sin entrenos»; the other weeks, «Semana anterior» or
// «Semana siguiente»
function lineaSemana(semana) {
  const hecho = semana.hechas + semana.fuera;
  const cuenta = semana.planeadas ? `${hecho} de ${semana.planeadas}`
    : hecho ? `${hecho} ${hecho === 1 ? "entreno" : "entrenos"}` : "sin entrenos";
  const linea = $("hoy-semana-plan-linea");
  // P-20261217-b7d9b4a4 (Andrés, 17-12): only the dates, in one line — «Esta semana» was cut on the phone
  linea.querySelector(".fechas-semana").textContent = semana.titulo;
  linea.querySelector(".cuenta-semana").textContent = ` · ${cuenta}`;
}

function pintarFlechas() {
  $("hoy-semana-plan-anterior").disabled = desplazamiento <= -1;
  $("hoy-semana-plan-siguiente").disabled = desplazamiento >= 1;
}

function pintarDiasSemana(semana) {
  $("hoy-semana-plan-dias").replaceChildren(...semana.dias.map((d) => {
    const fila = nodo("li", `dia-semana-plan${d.hoy ? " hoy" : ""}${d.pasado ? " pasado" : ""}`);
    fila.dataset.fecha = d.fecha;
    const piezas = piezasDelDia(d, semana.lunes);
    // the whole row (letter, number, its room): the analysis of the first training done (R-542), else the plan
    const ir = nodo("a", "ir-dia");
    const primero = piezas.find((x) => x.entreno);
    if (primero) enlazarEntreno(ir, primero.entreno.id, primero.entreno.deporte, d.fecha, semana.lunes);
    else ir.href = `#fitness/plan/${d.fecha}`;
    if (d.hoy) ir.setAttribute("aria-current", "date");
    ir.append(nodo("span", "letra-dia", d.letra), nodo("span", "numero-dia", String(Number(d.fecha.slice(8)))));
    const sesiones = nodo("span", "sesiones-semana-plan");
    sesiones.append(...(piezas.length ? piezas.map((x) => x.nodo) : [nodo("span", "sesion-semana-plan descanso", "descanso")]));
    const chev = nodo("span", "chev", "›");
    chev.setAttribute("aria-hidden", "true");
    fila.append(ir, sesiones, chev);
    return fila;
  }));
}

function pintarSemanaViva(semana) {
  lineaSemana(semana);
  $("hoy-semana-plan-aviso").hidden = true;
  $("hoy-semana-plan-dias").removeAttribute("aria-busy");
  pintarDiasSemana(semana);
  pintarFlechas();
  pintarPie();
}

// from /api/hoy: this week, open (R-539)
function pintarSemanaPlan(semana) {
  $("hoy-semana-plan").hidden = !semana;
  if (!semana) { $("hoy-semana-plan-dias").replaceChildren(); return; }
  lunesActual = semana.lunes;
  desplazamiento = 0;
  peticionSemana++;
  pintarSemanaViva(semana);
}

// ‹ or ›: only the week before and the one after; the last request wins
async function irASemana(paso) {
  const otro = desplazamiento + paso;
  if (!lunesActual || otro < -1 || otro > 1) return;
  toquesSemana++;
  desplazamiento = otro;
  deportesOtra = null; // the old times never mix with the new week
  pintarFlechas();
  pintarPie();
  const mia = ++peticionSemana;
  const lunes = sumarDias(lunesActual, 7 * otro);
  $("hoy-semana-plan-aviso").hidden = true;
  $("hoy-semana-plan-dias").replaceChildren(); // the old days never mix with the new ones
  $("hoy-semana-plan-dias").setAttribute("aria-busy", "true");
  const { ok, datos } = await api(`/api/hoy/semana?lunes=${encodeURIComponent(lunes)}`);
  if (mia !== peticionSemana) return;
  if (!ok) {
    $("hoy-semana-plan-dias").removeAttribute("aria-busy");
    $("hoy-semana-plan-aviso").textContent = "No he podido cargar esa semana.";
    $("hoy-semana-plan-aviso").hidden = false;
    return;
  }
  deportesOtra = datos.deportes?.length ? datos.deportes : null;
  pintarSemanaViva(datos);
}

// The routine's words for the failure (R-101); «already running» and the rest say what the server says.
function textoDelFallo(datos) {
  const porque = motivos[datos.motivo];
  return porque ? `No se ha podido actualizar: ${porque}.` : (datos.error ?? "No se ha podido conectar con Garmin.");
}

async function actualizarGarmin() {
  if (enMarcha) return; // one at a time from this phone; the server says it for the routine (409)
  enMarcha = true;
  const boton = $("hoy-actualizar");
  boton.disabled = true;
  boton.textContent = "Actualizando Garmin…";
  $("hoy-garmin-error").hidden = true;
  const { ok, datos } = await api("/api/garmin/actualizar", {});
  enMarcha = false;
  boton.disabled = false;
  boton.textContent = "↻ Actualizar Garmin";
  if (!ok) { // the cards and the hour stay as they were
    $("hoy-garmin-error").textContent = textoDelFallo(datos);
    $("hoy-garmin-error").hidden = false;
    return;
  }
  alActualizarDia(datos.dia);
  await cargarHoy();
}
