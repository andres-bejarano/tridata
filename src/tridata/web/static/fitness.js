// Unit 031 (REC-19 of `ver-fitness`): the Fitness tab. Plain ES module, no build step.
// Three blocks from ONE answer, GET /api/fitness: the load (form, fatigue and freshness of today with the chart of the
// 14 days, grafica.js, and where today's HR comes from), the last activity, and the recovery (sleep, resting HR and
// HRV, each next to its 7-day mean). Tapping the activity opens its detail (GET /api/actividad/ID): every lap with
// its distance, time, pace or speed, mean HR and the zone of that HR, and the weather. A Garmin datum that has not
// arrived says «aún no ha llegado» and one given half-done «⚠ incompleto»: never a 0 (G-47). The server computes.
// Unit 090 (REC-35): the range of the load (14 días · 6 semanas · 3 meses · 1 año; it opens in 6 semanas) asks
// /api/fitness?dias= again, and «Tus semanas» draws its weeks stacked by sport, in hours, km, load or zones
// (approximated by laps). «¿Cómo se calcula?» is a <details> of index.html.
// Unit 091 (REC-36): a sport selector over «Tus semanas» (it opens in «Todos») filters the weeks already received,
// without asking the server again; the measure and the range keep it.
// Unit 093 (REC-37): tapping a week of «Tus semanas» (or Enter on it) marks it and opens under the chart its totals
// next to the mean of the 4 weeks before and its activities (GET /api/fitness/semana, of the sport chosen); tapping
// one opens its session, the same detail as the last activity (`abrirActividad`), whose laps now also carry cadence,
// stride, SWOLF and climb by sport («—» when Garmin gave none). The same week again, or «Cerrar», closes it.
// Unit 094 (REC-40): a session with its detail second by second shows, above its laps, the curve of its HR over the
// bands of its zones with each lap's segment in its zone's colour (grafica.js `graficaPulso`), and the minutes and %
// in each zone counted second by second; tapping a lap of the list (or Enter on it) highlights its segment. Without
// detail it says «sin curva de pulso para esta sesión». In «zonas», «aproximado por vueltas» only while a session of
// the range is still by laps (each week's `aproximado`).
// Unit 096 (REC-41): a session's laps, curve and time in zone come with the zones of ITS sport (the server says which,
// and «zonas de bici estimadas desde carrera» when they are). Above the load, each pending proposal of a new threshold
// (GET /api/umbral/propuestas): «tu umbral de carrera pasa de X a Y (…), ¿actualizo desde hoy?», the zones it would
// give, and Sí / No (POST /api/umbral/propuestas/N). Only «Sí» changes the zones, from today. `avisoPropuesta` is
// shared with Ajustes › Pulso y zonas.
// Unit 097 (REC-42): a fifth button of the range, «Elegir fechas», opens «desde», «hasta» and «Aplicar»
// (/api/fitness?desde=&hasta=): the chart and «Tus semanas» of that period. Dates that are not valid show the
// server's reason and nothing is repainted.
// Unit 108 (REC-51): «Tus semanas» is a line (grafica.js) in hours, km or load, and «Por zonas» (not with load) puts
// a bar of zones under each point. The week marked (the one tapped, or the one in course when Fitness opens) shows
// above the chart its dates and its distance, time and climb in large, and the panel of the week carries its bar of
// zones. «Comparar con…» asks for both periods (/api/fitness?…&otro_desde=&otro_hasta=; comparing, a «hasta» may be
// after today): two lines aligned by week number, one sentence with the total of each (the weeks still to come of
// one do not count in either) and, tapping a number, both weeks side by side with a sentence of what changes; tapping
// one opens its week. «Quitar comparación» goes back to one line. The table against the period before is gone.
// Unit 102 (REC-46): under «Recuperación», «Zapatillas» (GET /api/zapatillas): each shoe in use with its km, its cap,
// what is left (or gone over), «toca cambiarla pronto» / «pasada» and where the km come from with its date («de Strava,
// el 21/11» · «dicho por ti, hoy»), and why the last read of Strava failed if it did. «Cambiar km» and «Cambiar tope»
// open a small form in its row (POST /api/zapatillas/ID): the server checks it and says why when it does not go.
// Unit 103 (REC-47): «Dar de alta una zapatilla» (POST /api/zapatillas: name, km, cap and use) and «Retirar» in the
// rows of the shoes counted here; above the list, «¿Con qué zapatilla corriste el 26/11 (8,1 km)?» with a button per
// shoe for each run without one; and «Últimas carreras» with the shoe of each one, which a selector changes
// (POST /api/zapatillas/carrera/ID). Names always with `textContent`.
// Unit 106 (REC-50): the use «Trail» in the form; «Retirar» asks in its row («¿Retirar la Gel Nimbus 28?» Sí / No);
// the retired ones go folded into «Retiradas», each with «Volver a ponerla en activo» (POST /api/zapatillas/ID
// {activar}); and the detail of a run (`abrirActividad`) carries above its laps the line of its shoe
// (GET /api/zapatillas/carrera/ID: «25/11: 12,4 km con SonicBlast» · «Cambiar», a button per shoe), shared with Hoy
// (`lineaZapatilla`). Not a run counted here (404): no line.
// Unit 123 (REC-63, R-383..R-386): Fitness is four blocks under the period of all of it (14 días · 6 semanas · 3 meses
// · 1 año; it opens in 3 meses): «Tu forma» (form, fatigue and freshness of today with a short sentence; «Analizar ›»
// unfolds the chart of the load), «Tus semanas» (the chart of always and «Abrir ›»), the summary of the period (hours,
// km on foot and % in Z1–Z2) and «Zapatillas» (each with its bar of km against its cap). No last activity, recovery
// or last runs any more. «Abrir ›», or tapping a week, opens the screen of «Tus semanas» (`#fitness/semanas`): «desde»
// and «hasta», «comparar con» the period before, a year before or dates, its figures with their difference, the chart
// and the week tapped, whose activities are said by what they were (`nombre_contenido` and `linea` of the server,
// never Garmin's name). «‹» goes back to Fitness.
// Unit 125 (REC-65, R-391..R-394): «Analizar ›», or tapping the block «Tu forma», opens its screen (`#fitness/forma`,
// as Intervals.icu; the chart that unfolded in the block is gone): /api/fitness?dias=365 once, and its periods (14 d ·
// 6 sem · 3 m · 6 m · 1 año; 6 sem by default) are cut here. On top the day chosen (today when it opens): its state in
// large by its freshness (`estado` of the server, with its sentence) and its form, fatigue and freshness; the chart of
// form and fatigue and the one of freshness over its five bands (grafica.js); an «i» on each unfolds its formula with
// the numbers of that day (the load by HR with the HR max and rest of that day; form and fatigue from yesterday's;
// freshness = yesterday's form − yesterday's fatigue, as `metrics.compute_pmc`). Tapping (or dragging over) a day of
// either chart, or ← → on it, chooses it: below, its load and its activities (named by content, unit 123, each with
// its load) or «Día de descanso»; tapping one opens its analysis (unit 124, `abrirActividad`). With less history than
// the period the charts start where it does and say «desde el …»; a day of the first 42 says that the form is low.
// Unit 157 (REC-80, R-468): in the list of a week a commute by bike (a ride outdoors under 45 min, `desplazamiento`
// of the server) goes at the end, dimmed (`.suave`) and with «Desplazamiento»; the detail of a ride outdoors carries
// «Fue entrenamiento» (or «Fue desplazamiento»): POST /api/actividad/ID/clase, then Fitness and the week again. The
// piece of the button (`botonClaseBici`) is shared with Hoy, as `lineaZapatilla`.

import { formatoFecha, formatoNumero, sinMiles, sinPunto } from "./formato.js";
import { CAPAS_ZONA, conSignoForma, delDeporte, graficaFormaFatiga, graficaFrescura, graficaPulso, graficaSemanas,
  leyendaSemanas, marcarDia, valorSemana, zonasSemana } from "./grafica.js";
import { abrirFuerza, cargarFuerza, enFuerza, iniciarFuerza } from "./fuerza.js"; // unit 162: the session of strength

const $ = (id) => document.getElementById(id);
const enteras = formatoNumero({ maximumFractionDigits: 0, useGrouping: "always" });
const unDecimal = formatoNumero({ minimumFractionDigits: 1, maximumFractionDigits: 1 });
const dosDecimales = formatoNumero({ minimumFractionDigits: 2, maximumFractionDigits: 2 });
const hastaUnDecimal = formatoNumero({ maximumFractionDigits: 1 });
const diaMesCorto = formatoFecha({ day: "numeric", month: "short" });
const diaSemanaCorto = formatoFecha({ weekday: "short", day: "numeric" });
const ICONOS = { Carrera: "🏃", Bici: "🚴", Natación: "🏊", Fuerza: "🏋️" };

let api = null; // app.js's `api` (it keeps the «sin conexión» notice)
let peticion = 0; // drops a late answer
let hoyISO = null;
let dias = 91; // unit 090: the range on screen (unit 123: 3 months by default)
let medida = "horas"; // unit 090: what «Tus semanas» shows (unit 108: horas · km · carga)
let porZonas = false; // unit 108: «Por zonas» on (only with horas or km)
let comparando = null; // unit 108: {desde, hasta} of the second period on screen; null without comparing
let otraVista = null; // unit 108: the weeks of the second period of the last answer
let periodoOtro = null; // unit 108: its `periodo`
let historialDesde = null; // unit 108: the first activity, when a period on screen starts before it
let numeroElegido = null; // unit 108: comparing, the week number tapped
let deporte = "todos"; // unit 091: the sport of «Tus semanas» (todos · correr · bici · nadar · fuerza)
let semanasVistas = []; // the weeks of the last answer, to repaint without asking again
let semanaElegida = null; // unit 093: the Monday of the week open under the chart
let peticionSemana = 0; // drops a late answer of the week
let sesionAbierta = null; // id of the activity of the week whose session is open
let fechas = null; // unit 097: {desde, hasta} of the period chosen with dates on screen; null with a shortcut
let periodoVisto = null; // unit 097: the `periodo` of the last answer (to fill «desde» and «hasta»)
let zapatillasVistas = null; // unit 102: the last /api/zapatillas answer
let zapatillaAbierta = null; // unit 102: {id, que: "km" | "tope"} of the form open
let peticionZapatillas = 0; // unit 102: drops a late answer
let altaAbierta = false; // unit 103: the form «Dar de alta» open
let forma = null; // unit 125: {serie, estados, inicio, hoy} of the last answer of the screen of Tu forma
let formaDias = 42; // unit 125: the period of that screen (14 · 42 · 91 · 182 · 365 days)
let formaDia = null; // unit 125: the day chosen (ISO); null: today
let peticionForma = 0; // unit 125: drops a late answer
let sesionForma = null; // unit 125: id of the activity of the day whose analysis is open
let modoComparar = null; // unit 123: "anterior" · "ano" · "fechas" — how the period compared was chosen
let desdeFitness = false; // unit 123: the screen of «Tus semanas» was opened from Fitness (‹ goes back in history)
let retirarAbierta = null; // unit 106: the id of the shoe whose «¿Retirar…?» is open
const USOS = [["suave", "Rodaje y suave"], ["calidad", "Series, ritmo y tiradas"], ["competicion", "Competición"],
  ["trail", "Trail"]];
const PERIODOS = { 14: "últimos 14 días", 42: "últimas 6 semanas", 91: "últimos 3 meses", 365: "último año" };

function el(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  Object.assign(nodo, props);
  for (const hijo of hijos) if (hijo !== null && hijo !== undefined) nodo.append(hijo);
  return nodo;
}

const conSigno = (n) => { const r = Math.round(n); return (r > 0 ? "+" : r < 0 ? "−" : "") + enteras.format(Math.abs(r)); };
const minutos = (s) => { const m = Math.round(s / 60); return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60} min`; };
const mmss = (s) => { const r = Math.round(s); return `${Math.floor(r / 60)}:${String(r % 60).padStart(2, "0")}`; };
const distanciaVuelta = (m) => (m >= 1000 ? `${dosDecimales.format(m / 1000)} km` : `${enteras.format(m)} m`);
const sumarDias = (iso, n) => { const d = new Date(`${iso}T12:00:00Z`); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };

// Unit 090: a group of buttons with aria-pressed; `alElegir(valor)` with the data-* of the one pressed.
function selector(id, clave, alElegir) {
  const grupo = $(id);
  grupo.addEventListener("click", (evento) => {
    const boton = evento.target.closest("button");
    if (!boton || boton.getAttribute("aria-pressed") === "true") return;
    for (const b of grupo.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b === boton));
    alElegir(boton.dataset[clave]);
  });
}

export function iniciarFitness(opciones) {
  ({ api } = opciones);
  // unit 096: the proposals of a new threshold go above the load (a box of their own, created here)
  $("fitness-carga").before(el("div", { id: "fitness-propuestas", className: "propuestas-umbral solo-resumen", ariaLive: "polite" }));
  $("fitness-rango").addEventListener("click", alPulsarRango);
  // unit 123 (R-385): «Abrir ›» and «‹» go to and from «Tus semanas»; unit 125 (R-391): «Analizar ›», or the block
  // itself, opens the screen of Tu forma
  $("fitness-carga").addEventListener("click", abrirTuForma);
  iniciarTuForma();
  iniciarFuerza({ api }); // unit 162: `#fitness/fuerza/AAAA-MM-DD[/ID]`
  $("fitness-semanas-abrir").addEventListener("click", () => abrirTusSemanas());
  $("fitness-volver").addEventListener("click", volverAFitness);
  window.addEventListener("hashchange", pintarVista);
  pintarVista();
  $("fitness-comparar-anterior").addEventListener("click", () => compararCon("anterior"));
  $("fitness-comparar-ano").addEventListener("click", () => compararCon("ano"));
  $("fitness-fechas").noValidate = true; // the server says why a date does not go (R-268)
  $("fitness-fechas").addEventListener("submit", (evento) => { evento.preventDefault(); aplicarFechas(); });
  selector("fitness-medidas", "medida", (valor) => {
    medida = valor;
    if (medida === "carga") porZonas = false; // R-311: with load there is no view by zones
    pintarMedida();
    pintarSemanas(semanasVistas);
  });
  $("fitness-por-zonas").addEventListener("click", () => { porZonas = !porZonas; pintarMedida(); pintarSemanas(semanasVistas); });
  // unit 108 (R-313): «Comparar con…», «Quitar comparación» and the two weeks of a number
  $("fitness-comparar-abrir").addEventListener("click", () => mostrarComparar($("fitness-comparar-form").hidden));
  $("fitness-comparar-form").noValidate = true;
  $("fitness-comparar-form").addEventListener("submit", (evento) => { evento.preventDefault(); aplicarComparar(); });
  $("fitness-comparar-quitar").addEventListener("click", quitarComparacion);
  $("fitness-comparar-semana").addEventListener("click", (evento) => {
    const boton = evento.target.closest("button.semana-comparada");
    if (boton) abrirSemanaDe(boton.dataset.lunes);
  });
  selector("fitness-deporte", "deporte", (valor) => {
    deporte = valor;
    pintarSemanas(semanasVistas);
    if (semanaElegida && !$("fitness-semana").hidden) cargarSemana();
  });
  // unit 093: a tap on a week (its whole column), or Enter / Space on it. Unit 123 (R-385): in Fitness it opens the
  // screen of «Tus semanas» with that week; comparing, the two weeks of its number and the week of this period below
  const grafica = $("fitness-grafica-semanas");
  const tocar = (g) => {
    if (!enTusSemanas()) { abrirTusSemanas(g.dataset.lunes); return; }
    if (otraVista) alternarNumero(Number(g.dataset.n));
    else alternarSemana(g.dataset.lunes);
  };
  grafica.addEventListener("click", (evento) => {
    const g = evento.target.closest("g.semana");
    if (g) tocar(g);
  });
  grafica.addEventListener("keydown", (evento) => {
    const g = evento.target.closest("g.semana");
    if (!g || (evento.key !== "Enter" && evento.key !== " ")) return;
    evento.preventDefault();
    tocar(g);
  });
  $("fitness-semana-cerrar").addEventListener("click", cerrarSemana);
  // unit 107 (R2): ‹ › to the week before or after among those the chart paints, as tapping its bar
  $("fitness-semana-anterior").addEventListener("click", () => moverSemana(-1));
  $("fitness-semana-siguiente").addEventListener("click", () => moverSemana(1));
  $("fitness-semana-lista").addEventListener("click", (evento) => {
    const boton = evento.target.closest("button.actividad-semana");
    if (boton?.dataset.deporte === "Fuerza") abrirFuerza(boton.dataset.fecha, boton.dataset.id); // unit 162 (R1)
    else if (boton) alternarSesion(boton.dataset.id);
  });
}

// -- unit 123 (R-385): Fitness or the screen of «Tus semanas» (`#fitness/semanas`) ------------------------------------

const enTusSemanas = () => location.hash.startsWith("#fitness/semanas");
const enTuForma = () => location.hash.startsWith("#fitness/forma");

// Unit 168 (R-508): `#fitness/semanas/AAAA-MM-DD/ID`, from the week alive of Hoy: «Tus semanas» with that week chosen
// and that activity unfolded (the sport in «todos» so it is in the list); «‹» leaves in Fitness
const RUTA_ACTIVIDAD = /^#fitness\/semanas\/(\d{4}-\d{2}-\d{2})\/([^/]+)$/;
let rutaAbierta = null; // the address already opened (a repaint does not open it again)

async function abrirDesdeRuta() {
  const m = RUTA_ACTIVIDAD.exec(location.hash);
  if (!m) { rutaAbierta = null; return; }
  if (rutaAbierta === location.hash) return;
  rutaAbierta = location.hash;
  const [, lunes, id] = m;
  if (deporte !== "todos") {
    deporte = "todos";
    for (const b of $("fitness-deporte").querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.deporte === "todos"));
  }
  desdeFitness = false;
  semanaElegida = lunes;
  pintarSemanas(semanasVistas);
  await cargarSemana();
  if (semanaElegida !== lunes || rutaAbierta !== `#fitness/semanas/${lunes}/${id}`) return;
  const actividad = decodeURIComponent(id);
  if (sesionAbierta !== actividad) await alternarSesion(actividad);
}

function pintarVista() {
  const caja = $("fitness-forma");
  abrirDesdeRuta(); // unit 168
  if (enFuerza()) { // unit 162 (R1): the session of strength, a screen of its own like Tu forma
    caja.dataset.vista = "fuerza";
    cargarFuerza();
    return;
  }
  const vista = enTuForma() ? "forma" : enTusSemanas() ? "semanas" : "resumen";
  if (caja.dataset.vista === vista) return;
  caja.dataset.vista = vista;
  if (vista === "resumen") { mostrarComparar(false); desdeFitness = false; }
  if (vista === "forma") { formaDia = null; cargarTuForma(); return; } // unit 125: it opens on today
  pintarSemanas(semanasVistas); // the chart takes the width it has now
}

// «Abrir ›», or a week tapped in Fitness (`lunes`: it opens below, with its activities)
function abrirTusSemanas(lunes = null) {
  if (lunes) {
    semanaElegida = lunes;
    cargarSemana();
  }
  desdeFitness = true;
  location.hash = "#fitness/semanas";
}

function volverAFitness() {
  if (desdeFitness) history.back();
  else location.hash = "#fitness";
}

function abrirTuForma() {
  desdeFitness = true;
  location.hash = "#fitness/forma";
}

// -- unit 097: the range, a shortcut or dates of its own (R-263, R-268) ---------------------------------------------

function marcarRango(valor) {
  for (const b of $("fitness-rango").querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.dias === valor));
}

// Unit 123 (R-385): «desde» and «hasta» are always there in «Tus semanas», with the period on screen
function rellenarFechas() {
  $("fitness-fechas-error").hidden = true;
  if (hoyISO) { $("fitness-desde").max = hoyISO; $("fitness-hasta").max = comparando ? "" : hoyISO; } // R-316
  if (periodoVisto) { $("fitness-desde").value = periodoVisto.desde; $("fitness-hasta").value = periodoVisto.hasta; }
}

function alPulsarRango(evento) {
  const boton = evento.target.closest("button");
  if (!boton) return;
  if (boton.getAttribute("aria-pressed") === "true") return;
  marcarRango(boton.dataset.dias);
  dias = Number(boton.dataset.dias);
  fechas = null;
  cargarFitness();
}

function errorFechas(texto) {
  $("fitness-fechas-error").textContent = texto;
  $("fitness-fechas-error").hidden = false;
}

async function aplicarFechas() {
  const desde = $("fitness-desde").value, hasta = $("fitness-hasta").value;
  if (!desde || !hasta) { errorFechas("Elige el «desde» y el «hasta»."); return; }
  $("fitness-fechas-error").hidden = true;
  await cargarFitness({ desde, hasta });
}

// `candidatas` ({desde, hasta}): dates still to be accepted; a 400 says why and leaves the screen as it was (C-337).
// Unit 108: `otroCandidato` ({desde, hasta}) a second period still to be accepted (undefined: the one on screen).
export async function cargarFitness(candidatas = null, otroCandidato = undefined) {
  const mia = ++peticion;
  const elegidas = candidatas ?? fechas;
  const otro = otroCandidato === undefined ? comparando : otroCandidato;
  let consulta = elegidas ? `desde=${encodeURIComponent(elegidas.desde)}&hasta=${encodeURIComponent(elegidas.hasta)}` : `dias=${dias}`;
  if (otro) consulta += `&otro_desde=${encodeURIComponent(otro.desde)}&otro_hasta=${encodeURIComponent(otro.hasta)}`;
  const { ok, datos } = await api(`/api/fitness?${consulta}`);
  if (mia !== peticion) return false;
  if (!ok) {
    if (otroCandidato) { errorComparar(datos.error ?? "Esas fechas no valen."); return false; } // R-316: as it was
    if (candidatas) { errorFechas(datos.error ?? "Esas fechas no valen."); return false; }
    $("fitness-forma-frase").textContent = datos.error ?? "No he podido cargar Fitness.";
    return false;
  }
  if (candidatas) { fechas = candidatas; marcarRango("fechas"); }
  if (otroCandidato !== undefined) {
    comparando = otroCandidato;
    numeroElegido = null;
    if (comparando) mostrarComparar(false);
    if (!comparando) modoComparar = null;
  }
  hoyISO = datos.fecha;
  periodoVisto = datos.periodo ?? null;
  otraVista = datos.otro?.semanas ?? null;
  periodoOtro = datos.otro?.periodo ?? null;
  historialDesde = datos.historial_desde ?? datos.otro?.historial_desde ?? null;
  if (otraVista && numeroElegido && numeroElegido > Math.max(otraVista.length, (datos.semanas ?? []).length)) numeroElegido = null;
  $("fitness-comparar-quitar").hidden = !comparando;
  // unit 146 (R-315): comparing, tapping a week shows both of them side by side; the line under the chart says so
  document.querySelector(".toca-semana").textContent = comparando
    ? "Toca una semana para ver las dos, una al lado de la otra."
    : "Toca una semana para ver sus actividades.";
  pintarCarga(datos.carga);
  // unit 093: another range keeps the week open if it is still on the chart
  if (semanaElegida && !(datos.semanas ?? []).some((s) => s.lunes === semanaElegida)) cerrarSemana();
  pintarSemanas(datos.semanas ?? []);
  rellenarFechas();
  pintarModoComparar();
  cargarPropuestas();
  cargarZapatillas();
  return true;
}

// -- unit 102 (REC-46): the shoes in use (R-287..R-291) --------------------------------------------------------------

async function cargarZapatillas() {
  const mia = ++peticionZapatillas;
  const { ok, datos } = await api("/api/zapatillas");
  if (mia !== peticionZapatillas || !ok) return;
  pintarZapatillas(datos);
}

function pintarZapatillas(d) {
  zapatillasVistas = d;
  const aviso = $("fitness-zapatillas-aviso");
  aviso.textContent = d.aviso_lectura ?? "";
  aviso.hidden = !d.aviso_lectura;
  const vacio = $("fitness-zapatillas-vacio");
  vacio.hidden = d.zapatillas.length > 0;
  vacio.textContent = d.strava?.conectado ? "Strava no tiene ninguna zapatilla en activo."
    : "Aún no hay zapatillas: dalas de alta con los km que llevan y desde entonces se les suman las carreras de Garmin.";
  $("fitness-zapatillas-lista").replaceChildren(...d.zapatillas.map(filaZapatilla));
  pintarPreguntas($("fitness-zapatillas-pregunta"), d.pendientes ?? [], elegirCarrera);
  pintarAlta();
  pintarRetiradas(d.retiradas ?? []);
}

// unit 106 (R-305): the shoes here retired, folded; «Volver a ponerla en activo» brings it back with its km
function pintarRetiradas(retiradas) {
  $("fitness-retiradas").hidden = retiradas.length === 0;
  $("fitness-retiradas-lista").replaceChildren(...retiradas.map((z) => {
    const volver = el("button", { type: "button", textContent: "Volver a ponerla en activo" });
    const error = el("p", { className: "aviso", role: "alert", hidden: true });
    volver.addEventListener("click", async () => {
      volver.disabled = true;
      const { ok, datos } = await api(`/api/zapatillas/${encodeURIComponent(z.id)}`, { activar: true });
      if (ok) { pintarZapatillas(datos); return; }
      error.textContent = datos.error ?? "No se ha podido guardar.";
      error.hidden = false;
      volver.disabled = false;
    });
    const fila = el("li", { className: "zapatilla" },
      el("div", { className: "cab-zapatilla" }, el("strong", { textContent: z.nombre })),
      el("p", { className: "num cifras-zapatilla",
        textContent: `${enteras.format(Math.round(z.km))} de ${enteras.format(z.tope)} km · ${restoZapatilla(z)}` }),
      volver, error);
    fila.dataset.id = z.id;
    return fila;
  }));
}

// unit 106 (R-308, R-309): the line of a run with its shoe and «Cambiar» (or «Sin zapatilla» and «Elegir»); tapping
// it shows a button per shoe in use, and one tap gives it that shoe. `elegir(carrera, zapatilla)` saves it and returns
// an error text, or null (the caller repaints). Shared with Hoy.
export function lineaZapatilla(l, elegir) {
  const error = el("p", { className: "aviso", role: "alert", hidden: true });
  const opciones = el("div", { className: "opciones-zapatilla", hidden: true });
  const botones = l.opciones.map((o) => {
    const boton = el("button", { type: "button", textContent: o.nombre });
    boton.addEventListener("click", async () => {
      for (const b of botones) b.disabled = true;
      const fallo = await elegir(l.activity_id, o.id);
      if (fallo) { error.textContent = fallo; error.hidden = false; for (const b of botones) b.disabled = false; }
    });
    return boton;
  });
  opciones.append(...botones);
  const abrir = el("button", { type: "button", textContent: l.boton });
  abrir.setAttribute("aria-expanded", "false");
  abrir.addEventListener("click", () => {
    opciones.hidden = !opciones.hidden;
    abrir.setAttribute("aria-expanded", String(!opciones.hidden));
  });
  const linea = el("div", { className: `linea-zapatilla${l.zapatilla_id ? "" : " sin"}` },
    el("div", { className: "cab-linea-zapatilla" }, el("p", { className: "num", textContent: l.texto }), abrir),
    opciones, error);
  linea.dataset.carrera = l.activity_id;
  return linea;
}

// Unit 157 (R-463, R-468): «Desplazamiento · Fue entrenamiento» or «Entreno de bici · Fue desplazamiento» of one ride
// outdoors. `cambiar(actividad, clase)` saves it and returns an error text, or null (the caller repaints). Shared with Hoy
// (`etiqueta` false: only the button, its row already says what it is).
export function botonClaseBici(a, cambiar, { etiqueta = true } = {}) {
  const desplazamiento = a.clase === "desplazamiento";
  const otra = desplazamiento ? "entreno" : "desplazamiento";
  const error = el("p", { className: "aviso", role: "alert", hidden: true });
  const boton = el("button", { type: "button", className: "boton-clase-bici",
    textContent: desplazamiento ? "Fue entrenamiento" : "Fue desplazamiento" });
  boton.addEventListener("click", async () => {
    boton.disabled = true;
    const fallo = await cambiar(a.actividad_id, otra);
    if (fallo) { error.textContent = fallo; error.hidden = false; boton.disabled = false; }
  });
  // not `.linea-zapatilla` (that is a shoe's line, R7 of unit 103); same layout, inline: estilos.css is not this unit's
  const caja = el("div", { className: "clase-bici" },
    el("div", { className: "cab-linea-zapatilla" },
      etiqueta ? el("p", { className: "etiqueta-clase", textContent: desplazamiento ? "Desplazamiento" : "Entreno de bici" }) : null,
      boton),
    error);
  caja.style.cssText = "display: grid; gap: 6px; margin-bottom: 10px;";
  caja.dataset.actividad = a.actividad_id;
  return caja;
}

async function cambiarClase(actividad, clase) {
  const { ok, datos } = await api(`/api/actividad/${encodeURIComponent(actividad)}/clase`, { clase });
  if (!ok) return datos.error ?? "No se ha podido guardar.";
  await cargarFitness();
  if (semanaElegida && !$("fitness-semana").hidden) await cargarSemana();
  else if (enTuForma()) await cargarTuForma();
  return null;
}

// unit 103 (R-294): the shoe of a run, chosen by Andrés; the answer repaints the shoes, or the reason is returned
async function elegirCarrera(carrera, zapatilla) {
  const { ok, datos } = await api(`/api/zapatillas/carrera/${encodeURIComponent(carrera)}`, { zapatilla });
  if (!ok) return datos.error ?? "No se ha podido guardar.";
  pintarZapatillas(datos);
  return null;
}

// unit 103 (C-375): one question per run without a shoe, with a button per shoe here in use. Shared with Hoy.
export function pintarPreguntas(caja, pendientes, elegir) {
  caja.hidden = pendientes.length === 0;
  caja.replaceChildren(...pendientes.map((p) => preguntaZapatilla(p, elegir)));
}

export function preguntaZapatilla(p, elegir) {
  const error = el("p", { className: "aviso", role: "alert", hidden: true });
  const botones = p.opciones.map((o) => {
    const boton = el("button", { type: "button", textContent: o.nombre });
    boton.addEventListener("click", async () => {
      for (const b of botones) b.disabled = true;
      const fallo = await elegir(p.activity_id, o.id);
      if (fallo) { error.textContent = fallo; error.hidden = false; for (const b of botones) b.disabled = false; }
    });
    return boton;
  });
  return el("div", { className: "pregunta-zapatilla" }, el("p", { textContent: p.texto }),
    el("div", { className: "opciones-zapatilla" }, ...botones), error);
}

// unit 103 (R-292): «Dar de alta una zapatilla» opens its form; the server checks everything and says why
function pintarAlta() {
  const caja = $("fitness-zapatillas-alta");
  if (!altaAbierta) {
    const abrir = el("button", { type: "button", textContent: "Dar de alta una zapatilla" });
    abrir.addEventListener("click", () => { altaAbierta = true; pintarAlta(); });
    caja.replaceChildren(abrir);
    return;
  }
  const campo = (id, etiqueta, props) => {
    const input = el("input", { id, type: "text", autocomplete: "off", ...props });
    return [el("label", { htmlFor: id, textContent: etiqueta }), input];
  };
  const [lNombre, nombre] = campo("alta-zapatilla-nombre", "Nombre", { maxLength: 80 });
  const [lKm, km] = campo("alta-zapatilla-km", "Km que lleva", { inputMode: "decimal" });
  const [lTope, tope] = campo("alta-zapatilla-tope", "Tope en km", { inputMode: "numeric", value: "700" });
  const uso = el("select", { id: "alta-zapatilla-uso" },
    ...USOS.map(([valor, texto]) => el("option", { value: valor, textContent: texto })));
  const lUso = el("label", { htmlFor: uso.id, textContent: "Para qué la usas" });
  const error = el("p", { className: "aviso", role: "alert", hidden: true });
  const guardar = el("button", { type: "submit", className: "principal", textContent: "Guardar" });
  const cancelar = el("button", { type: "button", textContent: "Cancelar" });
  const form = el("form", { className: "editar-zapatilla alta-zapatilla", noValidate: true },
    lNombre, nombre, lKm, km, lTope, tope, lUso, uso, error, el("div", { className: "acciones" }, guardar, cancelar));
  cancelar.addEventListener("click", () => { altaAbierta = false; pintarAlta(); });
  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    guardar.disabled = true;
    const { ok, datos } = await api("/api/zapatillas", { nombre: nombre.value.trim(), km: km.value.trim(),
      tope: tope.value.trim(), uso: uso.value });
    guardar.disabled = false;
    if (!ok) { error.textContent = datos.error ?? "No se ha podido guardar."; error.hidden = false; return; }
    altaAbierta = false;
    pintarZapatillas(datos);
  });
  caja.replaceChildren(form);
  queueMicrotask(() => nombre.focus());
}

function restoZapatilla(z) {
  if (z.quedan > 0) return `quedan ${enteras.format(z.quedan)}`;
  return z.quedan < 0 ? `te has pasado ${enteras.format(-z.quedan)}` : "en el tope";
}

function filaZapatilla(z) {
  const fila = el("li", { className: `zapatilla ${z.estado}` });
  fila.dataset.id = z.id;
  const cabeza = el("div", { className: "cab-zapatilla" }, el("strong", { textContent: z.nombre }),
    el("span", { className: `marca-zapatilla ${z.estado}`, textContent: z.texto_estado ?? "bien" }));
  // unit 123 (R-383): its bar of km against its cap
  const relleno = el("span", { className: `relleno-zapatilla ${z.estado}` });
  relleno.style.width = `${Math.max(0, Math.min(100, z.tope ? (z.km / z.tope) * 100 : 0)).toFixed(1)}%`;
  const barra = el("span", { className: "barra-zapatilla", role: "img",
    ariaLabel: `${enteras.format(Math.round(z.km))} de ${enteras.format(z.tope)} km` }, relleno);
  const cifras = el("p", { className: "num cifras-zapatilla",
    textContent: `${enteras.format(Math.round(z.km))} de ${enteras.format(z.tope)} km · ${restoZapatilla(z)}` });
  const fuente = el("p", { className: "suave fuente-zapatilla",
    textContent: [z.texto_fuente, z.texto_lectura].filter(Boolean).join(" · ") });
  fila.append(cabeza, barra, cifras, fuente);
  if (zapatillaAbierta?.id === z.id) {
    fila.append(formZapatilla(z, zapatillaAbierta.que));
    return fila;
  }
  const abrir = (que) => { zapatillaAbierta = { id: z.id, que }; pintarZapatillas(zapatillasVistas); };
  const km = el("button", { type: "button", textContent: "Cambiar km" });
  const tope = el("button", { type: "button", textContent: "Cambiar tope" });
  km.addEventListener("click", () => abrir("km"));
  tope.addEventListener("click", () => abrir("tope"));
  const acciones = el("div", { className: "acciones acciones-zapatilla" }, km, tope);
  if (z.fuente === "aqui" && retirarAbierta === z.id) { // unit 106 (R-305): it asks first, in its row
    fila.append(confirmarRetirar(z));
    return fila;
  }
  if (z.fuente === "aqui") { // unit 103 (R-292): out of the list; what it counted stays with it
    const retirar = el("button", { type: "button", textContent: "Retirar" });
    retirar.addEventListener("click", () => { retirarAbierta = z.id; pintarZapatillas(zapatillasVistas); });
    acciones.append(retirar);
  }
  fila.append(acciones);
  return fila;
}

// unit 106 (R-305, C-388): «¿Retirar la Gel Nimbus 28?» Sí / No; «No» changes nothing
function confirmarRetirar(z) {
  const si = el("button", { type: "button", className: "principal", textContent: "Sí" });
  const no = el("button", { type: "button", textContent: "No" });
  const error = el("p", { className: "aviso", role: "alert", hidden: true });
  no.addEventListener("click", () => { retirarAbierta = null; pintarZapatillas(zapatillasVistas); });
  si.addEventListener("click", async () => {
    si.disabled = no.disabled = true;
    const { ok, datos } = await api(`/api/zapatillas/${encodeURIComponent(z.id)}`, { retirar: true });
    if (!ok) {
      error.textContent = datos.error ?? "No se ha podido retirar.";
      error.hidden = false;
      si.disabled = no.disabled = false;
      return;
    }
    retirarAbierta = null;
    pintarZapatillas(datos);
  });
  queueMicrotask(() => no.focus());
  return el("div", { className: "confirmar-retirar", role: "group" },
    el("p", { textContent: `¿Retirar la ${z.nombre}?` }), el("div", { className: "acciones" }, si, no), error);
}

// R-288: the cap, a whole number from 50 to 3000; R-291: the km he says, «dicho por ti» (the server checks both)
function formZapatilla(z, que) {
  const campo = el("input", { type: "text", inputMode: que === "km" ? "decimal" : "numeric", autocomplete: "off",
    id: `zapatilla-${que}-${z.id}`, value: que === "km" ? sinMiles(unDecimal.format(z.km)) : String(z.tope) });
  const etiqueta = el("label", { htmlFor: campo.id, textContent: que === "km" ? "Km que lleva" : "Tope en km" });
  const error = el("p", { className: "aviso", role: "alert", hidden: true });
  const guardar = el("button", { type: "submit", className: "principal", textContent: "Guardar" });
  const cancelar = el("button", { type: "button", textContent: "Cancelar" });
  const form = el("form", { className: "editar-zapatilla", noValidate: true },
    etiqueta, campo, error, el("div", { className: "acciones" }, guardar, cancelar));
  cancelar.addEventListener("click", () => { zapatillaAbierta = null; pintarZapatillas(zapatillasVistas); });
  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    guardar.disabled = true;
    const { ok, datos } = await api(`/api/zapatillas/${encodeURIComponent(z.id)}`, { [que]: campo.value.trim() });
    guardar.disabled = false;
    if (!ok) { error.textContent = datos.error ?? "No se ha podido guardar."; error.hidden = false; return; }
    zapatillaAbierta = null;
    pintarZapatillas(datos);
  });
  queueMicrotask(() => campo.focus());
  return form;
}

// -- unit 096: the proposals of a new threshold (R-260, R-261) -------------------------------------------------------

const textoZona = (z, i) => (i === 4 ? `Z5 desde ${z[0]}` : `Z${i + 1} ${z[0]}–${z[1]}`);

// One proposal: what it says, the zones it would give and Sí / No. `responder(id, respuesta)` answers it and returns
// an error text, or null when it went well (the caller repaints).
export function avisoPropuesta(p, responder) {
  const si = el("button", { type: "button", className: "principal", textContent: "Sí" });
  const no = el("button", { type: "button", textContent: "No" });
  const error = el("p", { className: "aviso", hidden: true });
  const pulsar = async (respuesta) => {
    si.disabled = no.disabled = true;
    const fallo = await responder(p.id, respuesta);
    if (fallo) { error.textContent = fallo; error.hidden = false; si.disabled = no.disabled = false; }
  };
  si.addEventListener("click", () => pulsar("si"));
  no.addEventListener("click", () => pulsar("no"));
  return el("article", { className: "tarjeta propuesta-umbral" },
    el("p", { className: "fuerte" }, el("span", { className: "etiqueta-propuesta", textContent: "Propuesta: " }), p.texto),
    el("p", { className: "suave zonas-propuesta", textContent: `Zonas de ${p.nombre} que saldrían: ${p.zonas.map(textoZona).join(" · ")}` }),
    error, el("div", { className: "acciones" }, si, no));
}

async function cargarPropuestas() {
  const { ok, datos } = await api("/api/umbral/propuestas");
  if (ok) pintarPropuestas(datos.propuestas ?? []);
}

function pintarPropuestas(lista) {
  $("fitness-propuestas").replaceChildren(...lista.map((p) => avisoPropuesta(p, async (id, respuesta) => {
    const { ok, datos } = await api(`/api/umbral/propuestas/${id}`, { respuesta });
    if (!ok) return datos.error ?? "No se ha podido responder.";
    pintarPropuestas(datos.propuestas ?? []);
    return null;
  })));
}

const zonasActivas = () => porZonas && medida !== "carga";

// Unit 108: «Por zonas» only with hours or km, pressed or not
function pintarMedida() {
  const boton = $("fitness-por-zonas");
  boton.hidden = medida === "carga";
  boton.setAttribute("aria-pressed", String(zonasActivas()));
}

function pintarSemanas(semanas) {
  semanasVistas = semanas;
  const caja = $("fitness-grafica-semanas");
  const enfocada = caja.contains(document.activeElement)
    ? (otraVista ? `[data-n="${document.activeElement.dataset?.n}"]` : `[data-lunes="${document.activeElement.dataset?.lunes}"]`) : null;
  // R-312: the week marked is the one open, or the one in course
  const marcada = otraVista ? null : semanaElegida ?? semanas.find((s) => s.en_curso)?.lunes ?? semanas.at(-1)?.lunes ?? null;
  const largo = Math.max(periodoVisto?.semanas ?? 0, periodoOtro?.semanas ?? 0);
  const aproximado = semanas.some((s) => s.aproximado) || (otraVista ?? []).some((s) => s.aproximado);
  caja.replaceChildren(graficaSemanas(semanas, medida, caja.clientWidth - 8, deporte, semanaElegida,
    { porZonas: zonasActivas(), otra: otraVista, largo, marcada, numero: numeroElegido }),
  leyendaSemanas(medida, deporte, aproximado,
    { porZonas: zonasActivas(), periodos: otraVista ? [periodoCorto(periodoVisto), periodoCorto(periodoOtro)] : null }));
  if (enfocada) caja.querySelector(`g.semana${enfocada}`)?.focus(); // the keyboard keeps its place
  pintarCabecera(marcada);
  pintarFrase();
  pintarDoble();
  pintarFlechas();
  pintarResumen();
  pintarCifrasPeriodo();
}

// -- unit 123 (R-383, R-385): the summary of the period and its figures against the one compared --------------------

const SIN_ZONAS = ["z1", "z2", "z3", "z4", "z5"];

// Hours (of the sport chosen), km on foot (running's) and % of the time with HR in Z1–Z2 of a list of weeks
function cifrasDelPeriodo(lista, deporteVisto) {
  let h = 0, km = 0, z12 = 0, zonas = 0;
  for (const s of lista) {
    const d = delDeporte(s, deporteVisto);
    h += d.horas ?? 0;
    km += s.deportes?.correr?.km ?? 0;
    const z = d.zonas ?? {};
    z12 += (z.z1 ?? 0) + (z.z2 ?? 0);
    zonas += SIN_ZONAS.reduce((a, k) => a + (z[k] ?? 0), 0);
  }
  return { horas: h, km, pct: zonas ? (z12 / zonas) * 100 : null };
}

const cifraPeriodo = (titulo, valor, diferencia = null) => el("div", { className: "cifra-periodo" },
  el("span", { textContent: titulo }),
  el("strong", { className: "num" }, valor,
    diferencia === null ? null : el("small", { className: "diferencia", textContent: ` ${diferencia}` })));

const textoHoras = (v) => unDecimal.format(v);
const textoKm = (v) => enteras.format(Math.round(v));
const textoPct = (v) => (v === null ? "—" : `${enteras.format(Math.round(v))} %`);

function tituloResumen() {
  if (fechas && periodoVisto) return `Del ${periodoCorto(periodoVisto)}`;
  const texto = PERIODOS[dias] ?? "";
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

// R-383: «Últimos 3 meses» · Horas · Km a pie · En Z1–Z2; a period without activities says so in one line (R5)
function pintarResumen() {
  $("fitness-resumen-titulo").textContent = tituloResumen();
  const c = cifrasDelPeriodo(semanasVistas, "todos");
  const caja = $("fitness-resumen-cifras");
  if (!c.horas) {
    caja.replaceChildren(el("p", { className: "suave vacio-periodo", textContent: "Sin actividades en este periodo." }));
    return;
  }
  caja.replaceChildren(cifraPeriodo("Horas", textoHoras(c.horas)), cifraPeriodo("Km a pie", textoKm(c.km)),
    cifraPeriodo("En Z1–Z2", textoPct(c.pct)));
}

// «+12 %» of a figure against the same of the other period; «—» when the other has nothing to compare with
function pctDiferencia(a, b) {
  if (!b) return "—";
  const pct = Math.round(((a - b) / b) * 100);
  return `${pct > 0 ? "+" : pct < 0 ? "−" : ""}${enteras.format(Math.abs(pct))} %`;
}

// R-385: in «Tus semanas», the figures of the period; comparing, each with its difference («Horas 78,4 +12 %»;
// the % in Z1–Z2 in points). The weeks still to come of one period do not count in either (as `pintarFrase`).
function pintarCifrasPeriodo() {
  const caja = $("fitness-semanas-cifras");
  const [cuentaA, cuentaB] = cuentas();
  const a = cifrasDelPeriodo(semanasVistas.slice(0, cuentaA), deporte);
  const nodos = [];
  if (!otraVista) {
    nodos.push(cifraPeriodo("Horas", textoHoras(a.horas)), cifraPeriodo("Km a pie", textoKm(a.km)),
      cifraPeriodo("En Z1–Z2", textoPct(a.pct)));
  } else {
    const b = cifrasDelPeriodo(otraVista.slice(0, cuentaB), deporte);
    const puntos = a.pct === null || b.pct === null ? "—" : conSigno(a.pct - b.pct);
    nodos.push(cifraPeriodo("Horas", textoHoras(a.horas), pctDiferencia(a.horas, b.horas)),
      cifraPeriodo("Km a pie", textoKm(a.km), pctDiferencia(a.km, b.km)),
      cifraPeriodo("En Z1–Z2", textoPct(a.pct), puntos));
  }
  const frente = { anterior: "Frente al periodo anterior", ano: "Frente a hace un año", fechas: `Frente a ${periodoCorto(periodoOtro)}` };
  const nota = otraVista ? `${frente[modoComparar ?? "fechas"]}.` : "";
  const fila = el("div", { className: "cifras-periodo-fila" }, ...nodos);
  // replaceChildren turns a null into the text «null» (bug 127): pass the note only when there is one
  if (nota) caja.replaceChildren(fila, el("small", { className: "suave nota-periodo", textContent: nota }));
  else caja.replaceChildren(fila);
}

// -- unit 108: the week marked in large, the comparison of two periods (R-312..R-316) -------------------------------

const diaMesSinPunto = (iso) => sinPunto(diaMesCorto.format(new Date(`${iso}T12:00:00`)));

// «9 nov – 15 nov 2026» (with both years when the week goes from one to the other)
function rangoSemana(lunes, domingo) {
  const [a1, a2] = [lunes.slice(0, 4), domingo.slice(0, 4)];
  return a1 === a2 ? `${diaMesSinPunto(lunes)} – ${diaMesSinPunto(domingo)} ${a2}`
    : `${diaMesSinPunto(lunes)} ${a1} – ${diaMesSinPunto(domingo)} ${a2}`;
}

// «6h 45min», as Strava
function tiempoStrava(horasSemana) {
  const m = Math.round((horasSemana ?? 0) * 60);
  return m < 60 ? `${m}min` : `${Math.floor(m / 60)}h ${m % 60}min`;
}

// Distance (2 decimals), time and climb of a week for the sport chosen; «—» where there is nothing to say
function cifrasDe(s) {
  const d = delDeporte(s, deporte);
  return [["Distancia", d.km === null || d.km === undefined ? "—" : `${dosDecimales.format(d.km)} km`],
    ["Tiempo", tiempoStrava(d.horas)],
    ["Desnivel", d.subida_m === null || d.subida_m === undefined ? "—" : `${enteras.format(d.subida_m)} m`]];
}

const datosCabecera = (s) => el("div", { className: "datos-cabecera" }, ...cifrasDe(s).map(([titulo, valor]) =>
  el("div", { className: "dato-cabecera" }, el("span", { textContent: titulo }), el("strong", { className: "num", textContent: valor }))));

function pintarCabecera(lunes) {
  const caja = $("fitness-semana-cabecera");
  const s = lunes ? semanasVistas.find((x) => x.lunes === lunes) : null;
  caja.hidden = !s;
  if (!s) { caja.replaceChildren(); return; }
  caja.replaceChildren(
    el("p", { className: "fechas-cabecera" }, rangoSemana(s.lunes, s.domingo),
      s.en_curso ? el("span", { className: "suave", textContent: " · en curso" }) : null),
    datosCabecera(s));
}

// R-312: the bar of zones of a week, in the measure (load: hours), with its figures in text
function barraZonasPanel(s) {
  const en = medida === "km" ? "km" : "horas";
  const partes = zonasSemana(s, en, deporte);
  if (!partes.length) return el("p", { className: "suave sin-zonas-semana", textContent: "Sin zonas esta semana." });
  const total = partes.reduce((a, [, v]) => a + v, 0);
  const texto = (v) => (en === "km" ? `${unDecimal.format(v)} km` : minutos(v * 3600));
  const nombre = (clave) => CAPAS_ZONA.find(([c]) => c === clave)[1];
  const barra = el("div", { className: "barra-zona-panel", role: "img",
    ariaLabel: `Por zonas: ${partes.map(([c, v]) => `${nombre(c)} ${texto(v)}`).join(", ")}` },
  ...partes.map(([clave, v]) => {
    const trozo = el("span", { className: `trozo-zona capa-${clave}`, title: `${nombre(clave)}: ${texto(v)}` });
    trozo.style.flexGrow = String(v / total);
    return trozo;
  }));
  return el("div", { className: "zonas-semana-panel" }, barra,
    el("small", { className: "suave", textContent: `${partes.map(([c, v]) => `${nombre(c)} ${texto(v)}`).join(" · ")} · aproximado por vueltas` }));
}

// «1/9–6/12/2026» (each end with its year when they are of different years)
function periodoCorto(p) {
  if (!p) return "";
  const [a1, m1, d1] = p.desde.split("-").map(Number), [a2, m2, d2] = p.hasta.split("-").map(Number);
  return a1 === a2 ? `${d1}/${m1}–${d2}/${m2}/${a2}` : `${d1}/${m1}/${a1}–${d2}/${m2}/${a2}`;
}

// How the first period is called in the sentences: «este año» against another year, else «este periodo»
function nombreEste() {
  const a = periodoVisto?.desde.slice(0, 4), b = periodoOtro?.desde.slice(0, 4);
  if (a === b) return "este periodo";
  return a === hoyISO?.slice(0, 4) ? "este año" : `en ${a}`;
}

const UNIDAD = { horas: "h", km: "km", carga: "de carga" };
const cantidad = (v) => `${medida === "carga" ? enteras.format(Math.round(v)) : hastaUnDecimal.format(v)} ${UNIDAD[medida]}`;
function conSignoMedida(v) {
  const texto = cantidad(Math.abs(v));
  return cantidad(0) === texto ? texto : `${v > 0 ? "+" : "−"}${texto}`;
}

function minutosConSigno(segundos) {
  const m = Math.round(Math.abs(segundos) / 60);
  const texto = m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60} min`;
  return `${segundos > 0 ? "+" : "−"}${texto}`;
}

// R-314: the total of each period and the difference in one sentence; the weeks still to come of one period do not
// count in either (the two are compared up to the same week). R-316: the history warning.
function pintarFrase() {
  const frase = $("fitness-comparar-frase"), aviso = $("fitness-comparar-aviso");
  aviso.hidden = !(otraVista && historialDesde);
  aviso.textContent = otraVista && historialDesde
    ? `Ojo: tu historial empieza el ${fechaLarga(historialDesde)}; antes no hay datos que comparar.` : "";
  frase.hidden = !otraVista;
  if (!otraVista) { frase.textContent = ""; return; }
  if (deporte === "fuerza" && medida === "km") { frase.textContent = "La fuerza no suma km."; return; }
  const [cuentaA, cuentaB] = cuentas();
  const suma = (lista, k) => lista.slice(0, k).reduce((a, s) => a + valorSemana(s, medida, deporte), 0);
  const a = suma(semanasVistas, cuentaA), b = suma(otraVista, cuentaB);
  const semanasTexto = (k) => `${k} ${k === 1 ? "semana" : "semanas"}`;
  const pct = b ? Math.round(((a - b) / b) * 100) : null;
  const pctTexto = pct === null ? "—" : `${pct > 0 ? "+" : pct < 0 ? "−" : ""}${enteras.format(Math.abs(pct))} %`;
  frase.textContent = `${periodoCorto(periodoVisto)}: ${cantidad(a)} en ${semanasTexto(cuentaA)} · `
    + `${periodoCorto(periodoOtro)}: ${cantidad(b)} en ${semanasTexto(cuentaB)} → ${nombreEste()} ${conSignoMedida(a - b)} (${pctTexto})`;
}

// How many weeks of each period count: comparing, both up to the same week when one has weeks still to come
function cuentas() {
  const nA = semanasVistas.length, nB = otraVista?.length ?? 0;
  if (!otraVista) return [nA, 0];
  const corte = Math.min(nA < (periodoVisto?.semanas ?? nA) ? nA : Infinity, nB < (periodoOtro?.semanas ?? nB) ? nB : Infinity);
  return [Math.min(nA, corte), Math.min(nB, corte)];
}

function alternarNumero(n) {
  if (!n) return;
  numeroElegido = numeroElegido === n ? null : n;
  // unit 123 (R-385): the week of this period with that number opens below, with its activities
  const propia = numeroElegido ? semanasVistas[numeroElegido - 1] : null;
  if (propia) {
    semanaElegida = propia.lunes;
    cargarSemana();
  } else if (semanaElegida) {
    semanaElegida = null;
    peticionSemana++;
    cerrarSesion();
    $("fitness-semana").hidden = true;
  }
  pintarSemanas(semanasVistas);
  if (numeroElegido) $("fitness-comparar-semana").scrollIntoView({ block: "nearest" });
}

function tarjetaComparada(s, etiqueta, serie) {
  const boton = el("button", { type: "button", className: `semana-comparada serie-${serie}` },
    el("span", { className: "periodo-comparado", textContent: etiqueta }),
    el("strong", { className: "fechas-cabecera", textContent: rangoSemana(s.lunes, s.domingo) }),
    datosCabecera(s), barraZonasPanel(s),
    el("span", { className: "ver-semana-comparada", textContent: "Ver sus actividades ›" }));
  boton.dataset.lunes = s.lunes;
  return boton;
}

// R-315, R-316: the two weeks of the number tapped side by side, and a sentence: the difference in the measure and
// the zone whose time changed most; a period without that week says why.
function pintarDoble() {
  const caja = $("fitness-comparar-semana");
  if (!otraVista || !numeroElegido) { caja.hidden = true; caja.replaceChildren(); return; }
  const n = numeroElegido, a = semanasVistas[n - 1], b = otraVista[n - 1];
  const falta = (p, propio) => (n > (p?.semanas ?? 0)
    ? (propio ? `tu periodo no llega a la sem ${n}` : `el otro periodo no llega a la sem ${n}`)
    : `la sem ${n} ${propio ? "de tu periodo" : "del otro periodo"} aún no ha llegado`);
  const nodos = [];
  if (a && b) {
    const dif = valorSemana(a, medida, deporte) - valorSemana(b, medida, deporte);
    let texto = `sem ${n}: ${nombreEste()} ${deporte === "fuerza" && medida === "km" ? "la fuerza no suma km" : conSignoMedida(dif)}`;
    const za = delDeporte(a, deporte).zonas ?? {}, zb = delDeporte(b, deporte).zonas ?? {};
    const [clave, cambio] = CAPAS_ZONA.slice(0, 5).map(([c]) => [c, (za[c] ?? 0) - (zb[c] ?? 0)])
      .reduce((m, x) => (Math.abs(x[1]) > Math.abs(m[1]) ? x : m), ["z1", 0]);
    if (Math.abs(cambio) >= 60) texto += ` y ${minutosConSigno(cambio)} en ${clave.toUpperCase()}`;
    nodos.push(el("p", { className: "frase-semana-comparada", textContent: texto }));
  } else {
    nodos.push(el("p", { className: "suave falta-semana-comparada", textContent: !a ? falta(periodoVisto, true) : falta(periodoOtro, false) }));
  }
  nodos.push(el("div", { className: "semanas-comparadas" },
    a ? tarjetaComparada(a, periodoCorto(periodoVisto), "a") : null,
    b ? tarjetaComparada(b, periodoCorto(periodoOtro), "b") : null));
  caja.replaceChildren(...nodos);
  caja.hidden = false;
}

// Tapping one of the two weeks opens its panel, as tapping a point (R-312)
function abrirSemanaDe(lunes) {
  if (!lunes) return;
  semanaElegida = lunes;
  pintarFlechas();
  cargarSemana();
  $("fitness-semana").scrollIntoView({ block: "nearest" });
}

function mostrarComparar(abierto) {
  $("fitness-comparar-form").hidden = !abierto;
  $("fitness-comparar-abrir").setAttribute("aria-expanded", String(abierto));
  $("fitness-comparar-error").hidden = true;
  if (!abierto || !periodoVisto) return;
  $("fitness-este-desde").value = periodoVisto.desde;
  $("fitness-este-hasta").value = periodoVisto.hasta;
  $("fitness-otro-desde").value = comparando?.desde ?? unAnoAntes(periodoVisto.desde);
  $("fitness-otro-hasta").value = comparando?.hasta ?? unAnoAntes(periodoVisto.hasta);
}

function errorComparar(texto) {
  $("fitness-comparar-error").textContent = texto;
  $("fitness-comparar-error").hidden = false;
}

async function aplicarComparar() {
  const valor = (id) => $(id).value;
  const este = { desde: valor("fitness-este-desde"), hasta: valor("fitness-este-hasta") };
  const otro = { desde: valor("fitness-otro-desde"), hasta: valor("fitness-otro-hasta") };
  if (!este.desde || !este.hasta || !otro.desde || !otro.hasta) { errorComparar("Elige las cuatro fechas."); return; }
  $("fitness-comparar-error").hidden = true;
  const previo = modoComparar;
  modoComparar = "fechas";
  if (!(await cargarFitness(este, otro))) { modoComparar = previo; pintarModoComparar(); }
}

// Unit 123 (R-385): «comparar con» the period before (as long, ending the day before it starts) or a year before
const unAnoAntes = (iso) => `${Number(iso.slice(0, 4)) - 1}${iso.slice(4)}`.replace("-02-29", "-02-28");

async function compararCon(modo) {
  if (!periodoVisto) return;
  if (modoComparar === modo) { await quitarComparacion(); return; } // pressed again: back to one period
  const { desde, hasta } = periodoVisto;
  const largo = Math.round((new Date(`${hasta}T12:00:00Z`) - new Date(`${desde}T12:00:00Z`)) / 86_400_000) + 1;
  const otro = modo === "anterior" ? { desde: sumarDias(desde, -largo), hasta: sumarDias(desde, -1) }
    : { desde: unAnoAntes(desde), hasta: unAnoAntes(hasta) };
  mostrarComparar(false);
  const previo = modoComparar;
  modoComparar = modo;
  if (!(await cargarFitness(null, otro))) { modoComparar = previo; pintarModoComparar(); }
}

function pintarModoComparar() {
  const modo = comparando ? modoComparar ?? "fechas" : null;
  $("fitness-comparar-anterior").setAttribute("aria-pressed", String(modo === "anterior"));
  $("fitness-comparar-ano").setAttribute("aria-pressed", String(modo === "ano"));
  $("fitness-comparar-abrir").setAttribute("aria-pressed", String(modo === "fechas"));
  pintarCifrasPeriodo();
}

// R-313: back to one line; a «hasta» after today goes back to today (without comparing it cannot pass it)
async function quitarComparacion() {
  numeroElegido = null;
  if (fechas && hoyISO && fechas.hasta > hoyISO) {
    const largo = Math.round((new Date(`${hoyISO}T12:00:00Z`) - new Date(`${fechas.desde}T12:00:00Z`)) / 86_400_000) + 1;
    if (largo >= 7) {
      fechas = { desde: fechas.desde, hasta: hoyISO };
    } else {
      fechas = null;
      dias = 91;
      marcarRango("91");
    }
  }
  mostrarComparar(false);
  modoComparar = null;
  await cargarFitness(null, null);
}

// -- unit 093: the week tapped, its activities and the session of one ------------------------------------------------

function alternarSemana(lunes) {
  if (!lunes) return;
  if (semanaElegida === lunes) { cerrarSemana(); return; }
  semanaElegida = lunes;
  pintarSemanas(semanasVistas);
  cargarSemana();
}

// Unit 107 (R2): the week `paso` places away from the open one, among `semanasVistas`; at an end, nothing.
function moverSemana(paso) {
  const i = semanasVistas.findIndex((s) => s.lunes === semanaElegida);
  const otra = i < 0 ? null : semanasVistas[i + paso];
  if (!otra) return;
  semanaElegida = otra.lunes;
  pintarSemanas(semanasVistas);
  cargarSemana();
}

// ‹ off on the first week of the range, › on the last (the one in course)
function pintarFlechas() {
  const i = semanasVistas.findIndex((s) => s.lunes === semanaElegida);
  $("fitness-semana-anterior").disabled = i <= 0;
  $("fitness-semana-siguiente").disabled = i < 0 || i >= semanasVistas.length - 1;
}

function cerrarSemana() {
  if (!semanaElegida && $("fitness-semana").hidden) return;
  semanaElegida = null;
  peticionSemana++;
  cerrarSesion();
  $("fitness-semana").hidden = true;
  pintarSemanas(semanasVistas);
}

async function cargarSemana() {
  const mia = ++peticionSemana, lunes = semanaElegida;
  cerrarSesion();
  const panel = $("fitness-semana");
  panel.hidden = false;
  $("fitness-semana-titulo").textContent = tituloSemana(lunes, sumarDias(lunes, 6), false);
  $("fitness-semana-totales").replaceChildren();
  // unit 108 (R-312): its bar of zones, from the weeks already on screen (of either period)
  const semana = [...semanasVistas, ...(otraVista ?? [])].find((s) => s.lunes === lunes);
  $("fitness-semana-zonas").replaceChildren(...(semana ? [barraZonasPanel(semana)] : []));
  $("fitness-semana-lista").replaceChildren(el("p", { className: "suave", textContent: "Cargando la semana…" }));
  const { ok, datos } = await api(`/api/fitness/semana?lunes=${encodeURIComponent(lunes)}&deporte=${encodeURIComponent(deporte)}`);
  if (mia !== peticionSemana) return;
  if (!ok) {
    $("fitness-semana-lista").replaceChildren(el("p", { className: "aviso", textContent: datos.error ?? "No he podido cargar la semana." }));
    return;
  }
  pintarSemana(datos);
}

const fechaCorta = (iso) => sinPunto(diaMesCorto.format(new Date(`${iso}T12:00:00`)));
const tituloSemana = (lunes, domingo, enCurso) => `Semana del ${fechaCorta(lunes)} al ${fechaCorta(domingo)}${enCurso ? " · en curso" : ""}`;

function textoMedia(n) {
  if (n === 4) return "media 4 semanas";
  return `media de ${n} ${n === 1 ? "semana" : "semanas"}`;
}

// R-240: each figure next to the mean of the weeks before, in plain text (no alarm colours)
function cifraSemana(titulo, valor, media, formato, semanasMedia) {
  const caja = el("div", { className: "cifra-semana" },
    el("span", { textContent: titulo }),
    el("strong", { className: "num", textContent: valor === null ? "—" : formato(valor) }));
  const detalle = semanasMedia ? `${textoMedia(semanasMedia)}: ${media === null ? "—" : formato(media)}` : "sin semanas antes";
  caja.append(el("small", { textContent: detalle }));
  return caja;
}

function pintarSemana(s) {
  $("fitness-semana-titulo").textContent = tituloSemana(s.lunes, s.domingo, s.en_curso);
  const t = s.totales, m = s.media ?? {}, k = s.semanas_media;
  const de = (clave) => (s.media ? m[clave] : null);
  $("fitness-semana-totales").replaceChildren(
    cifraSemana("Horas", t.horas, de("horas"), (v) => `${unDecimal.format(v)} h`, k),
    cifraSemana("Km", t.km, de("km"), (v) => `${unDecimal.format(v)} km`, k),
    cifraSemana("Carga", t.carga, de("carga"), (v) => enteras.format(Math.round(v)), k),
    cifraSemana("Nº de sesiones", t.sesiones, de("sesiones"), (v) => hastaUnDecimal.format(v), k));
  const lista = $("fitness-semana-lista");
  if (!s.actividades.length) {
    lista.replaceChildren(el("p", { className: "suave vacia-semana", textContent: "sin actividades esta semana" }));
    return;
  }
  lista.replaceChildren(el("ul", { className: "lista-semana" }, ...s.actividades.map(filaActividad)));
}

// Unit 123 (R-386, C-486, C-487): what it was — the plan's title or the type deduced —, its day and what it was in
// one line, and its duration; never Garmin's name. Tapping it opens its detail (unit 093).
const diaCorto = (iso) => diaSemanaCorto.format(new Date(`${iso}T12:00:00`)).replace(/[.,]/g, "");
function duracionCorta(segundos) {
  const m = Math.round(segundos / 60);
  return m < 60 ? `${m}′` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}′`;
}

function filaActividad(a) {
  const apagada = a.desplazamiento ? "suave " : ""; // unit 157 (R-468): a commute, dimmed and said
  const boton = el("button", { type: "button", className: "actividad-semana", ariaExpanded: "false" },
    el("span", { className: "icono-actividad", textContent: ICONOS[a.deporte] ?? "⏱️", ariaHidden: "true" }),
    el("span", { className: "texto-actividad-semana" },
      el("strong", { className: apagada.trim(), textContent: a.nombre_contenido }),
      el("span", { className: "suave linea-actividad",
        textContent: [diaCorto(a.fecha), a.desplazamiento ? "Desplazamiento" : null, a.linea].filter(Boolean).join(" · ") })),
    el("span", { className: `${apagada}num duracion-actividad`, textContent: a.duracion_s ? duracionCorta(a.duracion_s) : "" }),
    el("span", { className: "chev", textContent: "›", ariaHidden: "true" }));
  boton.dataset.id = a.actividad_id;
  Object.assign(boton.dataset, { deporte: a.deporte, fecha: a.fecha }); // unit 162: strength opens its own session
  boton.setAttribute("aria-controls", "fitness-sesion");
  const li = el("li", {}, boton);
  if (a.desplazamiento) li.classList.add("desplazamiento");
  return li;
}

function cerrarSesion() {
  sesionAbierta = null;
  $("fitness-sesion").hidden = true;
  for (const b of document.querySelectorAll("#fitness-semana-lista button.actividad-semana")) b.setAttribute("aria-expanded", "false");
}

async function alternarSesion(id) {
  if (!id) return;
  if (sesionAbierta === id) { cerrarSesion(); return; }
  cerrarSesion();
  sesionAbierta = id;
  const boton = [...document.querySelectorAll("#fitness-semana-lista button.actividad-semana")].find((b) => b.dataset.id === id);
  boton?.setAttribute("aria-expanded", "true");
  const caja = $("fitness-sesion");
  await abrirActividad(id, caja, () => sesionAbierta === id);
  if (sesionAbierta === id) caja.scrollIntoView({ block: "nearest" });
}

// «1/9/2026»
const fechaLarga = (iso) => { const [a, m, d] = iso.split("-").map(Number); return `${d}/${m}/${a}`; };

// Unit 123 (R-383): what the freshness of today means, in one short sentence
function fraseForma(h) {
  if (!h) return "Aún no hay actividades para calcular tu forma.";
  const tsb = Math.round(h.tsb);
  if (tsb < -20) return "Vas muy cargado: conviene aflojar unos días.";
  if (tsb < -10) return "Vas cargado, normal en semana fuerte.";
  if (tsb <= 5) return "Equilibrado: entrenas y asimilas.";
  if (tsb <= 15) return "Fresco: buen momento para competir.";
  return "Muy fresco: llevas unos días entrenando poco.";
}

function pintarCarga(c) {
  const h = c.hoy;
  $("fitness-ctl").textContent = h ? enteras.format(Math.round(h.ctl)) : "—";
  // unit 123: the form against a week ago, when the series has that day
  const antes = h ? c.serie.find((p) => p.fecha === sumarDias(h.fecha, -7)) : null;
  const cambio = antes ? Math.round(h.ctl) - Math.round(antes.ctl) : 0;
  if (cambio) {
    $("fitness-ctl").append(el("small", { className: `cambio-forma${cambio > 0 ? " sube" : ""}`,
      textContent: ` ${cambio > 0 ? "▲" : "▼"} ${enteras.format(Math.abs(cambio))}`, title: "frente a hace una semana" }));
  }
  $("fitness-atl").textContent = h ? enteras.format(Math.round(h.atl)) : "—";
  $("fitness-tsb").textContent = h ? conSigno(h.tsb) : "—";
  $("fitness-tsb").classList.toggle("bien", Boolean(h) && Math.round(h.tsb) > 0);
  $("fitness-forma-frase").textContent = fraseForma(h);
  $("fitness-pulso").textContent = `Tu FC y tus zonas: ${c.pulso.texto}.`;
  $("fitness-pulso").classList.toggle("aviso", !c.pulso.confirmada);
}

// -- unit 125 (REC-65, R-391..R-394): the screen of Tu forma (`#fitness/forma`) ---------------------------------------

const diaForma = formatoFecha({ weekday: "short", day: "numeric", month: "short" });
const fechaForma = (iso) => diaForma.format(new Date(`${iso}T12:00:00`)).replace(/[.,]/g, "");
const diaMesForma = (iso) => sinPunto(diaMesCorto.format(new Date(`${iso}T12:00:00`)));
const PRIMEROS_DIAS = 42; // R5: the form is low while its 42-day mean fills

function iniciarTuForma() {
  $("forma-volver").addEventListener("click", volverAFitness);
  selector("forma-periodo", "dias", (valor) => { formaDias = Number(valor); pintarTuForma(); });
  for (const clave of ["ctl", "tsb"]) {
    $(`forma-info-${clave}`).addEventListener("click", (evento) => {
      const boton = evento.currentTarget, caja = $(`forma-formula-${clave}`);
      caja.hidden = !caja.hidden;
      boton.setAttribute("aria-expanded", String(!caja.hidden));
    });
    // R-394: a tap, or a finger (or a mouse pressed) going over the chart, chooses the day under it
    const grafica = $(`forma-grafica-${clave}`);
    const elegirEn = (evento) => {
      const columna = document.elementFromPoint(evento.clientX, evento.clientY)?.closest?.("rect.toque-dia");
      if (columna && grafica.contains(columna)) elegirDia(columna.dataset.dia);
    };
    grafica.addEventListener("pointerdown", elegirEn);
    grafica.addEventListener("pointermove", (evento) => { if (evento.buttons) elegirEn(evento); });
    grafica.addEventListener("keydown", (evento) => {
      const paso = { ArrowLeft: -1, ArrowRight: 1 }[evento.key];
      if (!paso || !forma) return;
      evento.preventDefault();
      const dias = diasDelPeriodo().map((p) => p.fecha);
      const i = dias.indexOf(diaElegido());
      elegirDia(dias[Math.min(Math.max(i + paso, 0), dias.length - 1)]);
    });
  }
  $("forma-actividades").addEventListener("click", (evento) => {
    const boton = evento.target.closest("button.actividad-forma");
    if (boton?.dataset.deporte === "Fuerza") abrirFuerza(boton.dataset.fecha, boton.dataset.id); // unit 162 (R1)
    else if (boton) alternarSesionForma(boton.dataset.id);
  });
}

async function cargarTuForma() {
  const mia = ++peticionForma;
  const { ok, datos } = await api("/api/fitness?dias=365");
  if (mia !== peticionForma || !enTuForma()) return;
  if (!ok) { $("forma-frase").textContent = datos.error ?? "No he podido cargar tu forma."; return; }
  const c = datos.carga;
  forma = { serie: c.serie, estados: c.estados ?? [], inicio: c.inicio ?? null, hoy: datos.fecha };
  pintarTuForma();
}

const diasDelPeriodo = () => forma.serie.slice(-formaDias);
const diaElegido = () => formaDia ?? forma.serie.at(-1)?.fecha ?? null;

function pintarTuForma() {
  if (!forma) return;
  const vistos = diasDelPeriodo();
  if (!vistos.some((p) => p.fecha === formaDia)) formaDia = null; // a shorter period: back to today
  // R5: less history than the period — the charts start where it does, and say so
  const corto = vistos.length > 0 && forma.serie.length < formaDias;
  $("forma-desde").hidden = !corto;
  $("forma-desde").textContent = corto ? `desde el ${diaMesForma(vistos[0].fecha)}` : "";
  $("forma-bandas").replaceChildren(...forma.estados.map((e) =>
    el("span", { className: `ley-banda banda-${e.clave}`, textContent: e.nombre })));
  const ctl = $("forma-grafica-ctl"), tsb = $("forma-grafica-tsb");
  ctl.replaceChildren(graficaFormaFatiga(vistos, ctl.clientWidth, diaElegido()));
  tsb.replaceChildren(graficaFrescura(vistos, forma.estados, tsb.clientWidth, diaElegido()));
  pintarDiaForma();
}

function elegirDia(dia) {
  if (!dia || dia === diaElegido()) return;
  formaDia = dia;
  for (const svg of document.querySelectorAll("#fitness-tu-forma .grafica-forma-dias svg")) marcarDia(svg, dia);
  pintarDiaForma();
}

// The day before `i` in the series: the one there; the first day of the history, 0 and 0 (the means start at 0);
// the first of the year received, undone from its own day (CTL = CTL ayer + (carga − CTL ayer) ÷ 42).
function vispera(i) {
  if (i > 0) return forma.serie[i - 1];
  const p = forma.serie[i];
  if (p.fecha === forma.inicio) return { ctl: 0, atl: 0 };
  return { ctl: (42 * p.ctl - p.tss) / 41, atl: (7 * p.atl - p.tss) / 6 };
}

function pintarDiaForma() {
  cerrarSesionForma();
  const dia = diaElegido();
  const i = forma.serie.findIndex((p) => p.fecha === dia);
  const p = forma.serie[i];
  const cifra = (id, texto) => { $(id).textContent = texto; };
  if (!p) {
    for (const id of ["forma-fecha", "forma-estado", "forma-dia-titulo"]) cifra(id, "");
    cifra("forma-frase", "Aún no hay actividades para calcular tu forma.");
    for (const id of ["forma-ctl", "forma-atl", "forma-tsb"]) cifra(id, "—");
    $("forma-aviso").hidden = true;
    $("forma-actividades").replaceChildren();
    return;
  }
  const estado = forma.estados.find((e) => e.clave === p.estado) ?? { nombre: "", frase: "" };
  const esHoy = p.fecha === forma.hoy;
  cifra("forma-fecha", `${esHoy ? "Hoy, " : ""}${fechaForma(p.fecha)}`);
  cifra("forma-estado", estado.nombre);
  $("forma-estado").className = `estado-grande ${p.estado}`;
  cifra("forma-frase", estado.frase);
  cifra("forma-ctl", enteras.format(Math.round(p.ctl)));
  cifra("forma-atl", enteras.format(Math.round(p.atl)));
  cifra("forma-tsb", conSigno(p.tsb));
  $("forma-tsb").className = `num ${p.estado}`;
  const temprano = forma.inicio && p.fecha < sumarDias(forma.inicio, PRIMEROS_DIAS);
  $("forma-aviso").hidden = !temprano;
  $("forma-aviso").textContent = temprano
    ? "En los primeros 42 días de historial la forma física sale más baja de lo real: su media aún se está llenando." : "";
  // R-394: the load of the day and its activities, each with its load
  cifra("forma-dia-titulo", `${fechaForma(p.fecha)} · carga del día ${enteras.format(Math.round(p.tss))}`);
  $("forma-actividades").replaceChildren(p.actividades.length
    ? el("ul", { className: "lista-semana" }, ...p.actividades.map(filaActividadForma))
    : el("p", { className: "suave", textContent: "Día de descanso" }));
  pintarFormulas(p, vispera(i), esHoy ? "Hoy" : diaMesForma(p.fecha));
}

function filaActividadForma(a) {
  const boton = el("button", { type: "button", className: "actividad-semana actividad-forma", ariaExpanded: "false" },
    el("span", { className: "icono-actividad", textContent: ICONOS[a.deporte] ?? "⏱️", ariaHidden: "true" }),
    el("span", { className: "texto-actividad-semana" },
      el("strong", { textContent: a.nombre }),
      el("span", { className: "suave linea-actividad", textContent: a.linea })),
    el("span", { className: "num carga-actividad", textContent: `carga ${enteras.format(Math.round(a.carga))}` }),
    el("span", { className: "chev", textContent: "›", ariaHidden: "true" }));
  boton.dataset.id = a.actividad_id;
  Object.assign(boton.dataset, { deporte: a.deporte, fecha: a.fecha ?? diaElegido() }); // unit 162
  boton.setAttribute("aria-controls", "forma-sesion");
  return el("li", {}, boton);
}

function cerrarSesionForma() {
  sesionForma = null;
  $("forma-sesion").hidden = true;
  for (const b of document.querySelectorAll("#forma-actividades button.actividad-forma")) b.setAttribute("aria-expanded", "false");
}

async function alternarSesionForma(id) {
  if (sesionForma === id) { cerrarSesionForma(); return; }
  cerrarSesionForma();
  sesionForma = id;
  const boton = [...document.querySelectorAll("#forma-actividades button.actividad-forma")].find((b) => b.dataset.id === id);
  boton?.setAttribute("aria-expanded", "true");
  const caja = $("forma-sesion");
  await abrirActividad(id, caja, () => sesionForma === id);
  if (sesionForma === id) caja.scrollIntoView({ block: "nearest" });
}

// R-393: the formula of each chart with the numbers of the day chosen (`dia`: «Hoy» or «17 oct»)
function pintarFormulas(p, ayer, dia) {
  const cuenta = (texto) => el("p", { className: "cuenta-forma", textContent: texto });
  const fc = p.fc;
  $("forma-formula-ctl").replaceChildren(
    el("p", {}, el("strong", { textContent: "Carga de un entreno" }),
      " (TRIMP, por pulso) = minutos × intensidad × 0,64 × e^(1,92 × intensidad), con intensidad = (FC media − FC en reposo) ÷ (FC máxima − FC en reposo): pesa más cuanto más cerca vas de tu FC máxima. ",
      fc ? `${dia}: FC máxima ${fc.max} y en reposo ${fc.reposo}${fc.confirmada ? "" : " (de la configuración: confírmala en Ajustes)"}.` : ""),
    cuenta("Forma = forma de ayer + (carga − forma de ayer) ÷ 42"),
    cuenta(`${dia}: ${unDecimal.format(ayer.ctl)} + (${unDecimal.format(p.tss)} − ${unDecimal.format(ayer.ctl)}) ÷ 42 = ${unDecimal.format(p.ctl)}`),
    cuenta("Fatiga = fatiga de ayer + (carga − fatiga de ayer) ÷ 7"),
    cuenta(`${dia}: ${unDecimal.format(ayer.atl)} + (${unDecimal.format(p.tss)} − ${unDecimal.format(ayer.atl)}) ÷ 7 = ${unDecimal.format(p.atl)}`),
    el("p", {}, "Es decir: la ", el("strong", { textContent: "forma física" }),
      " es la media de tu carga de unas 6 semanas (42 días: cambia despacio) y la ", el("strong", { textContent: "fatiga" }),
      ", la de 1 semana (7 días: cambia rápido). El área morada es cuánto va la fatiga por encima de tu forma."),
    // unit 090 (R-233, C-290): what «¿Cómo se calcula?» said, here now
    el("p", { textContent: "Es el TRIMP de Banister: no es el TSS de potencia, aunque a veces se le llame «TSS». Es una tendencia, no una medida exacta: se queda corta en fuerza y en natación por series, donde el pulso dice poco del esfuerzo." }));
  // whole numbers when they add up as written; else one decimal (the rounding would not add up)
  const [a, b, t] = [ayer.ctl, ayer.atl, p.tsb].map(Math.round);
  const resta = a - b === t ? `${enteras.format(a)} − ${enteras.format(b)} = ${conSignoForma(t)}`
    : `${unDecimal.format(ayer.ctl)} − ${unDecimal.format(ayer.atl)} = ${p.tsb < 0 ? "−" : p.tsb > 0 ? "+" : ""}${unDecimal.format(Math.abs(p.tsb))}`;
  const borde = (e) => (e.hasta === null ? `Por encima de ${conSignoForma(e.desde)}` : e.desde === null
    ? `Por debajo de ${conSignoForma(e.hasta)}` : `De ${conSignoForma(e.desde)} a ${conSignoForma(e.hasta)}`);
  $("forma-formula-tsb").replaceChildren(
    cuenta("Frescura = forma física − fatiga"),
    el("p", { textContent: `Las de ayer: lo que traías antes de entrenar ese día. ${dia}: ${resta}.` }),
    el("ul", { className: "bandas-formula" }, ...forma.estados.map((e) => el("li", {},
      el("span", { className: `muestra-banda banda-${e.clave}`, ariaHidden: "true" }),
      el("strong", { textContent: `${borde(e)} · ${e.nombre}: ` }), e.frase.charAt(0).toLowerCase() + e.frase.slice(1)))));
}

// Unit 093 (R-241): the detail of any activity by its id, in `caja` (the last activity's or the week's session);
// `sigue()` says whether it is still wanted when the answer comes.
// Unit 106 (R-309): above everything, the line of its shoe when it is a run counted here (a 404 says it is not).
async function abrirActividad(id, caja, sigue) {
  caja.replaceChildren(el("p", { className: "suave", textContent: "Cargando las vueltas…" }));
  caja.hidden = false;
  const [{ ok, datos }, zapatilla] = await Promise.all([api(`/api/actividad/${encodeURIComponent(id)}`),
    api(`/api/zapatillas/carrera/${encodeURIComponent(id)}`)]);
  if (!sigue()) return;
  if (!ok) { caja.replaceChildren(el("p", { className: "aviso", textContent: datos.error ?? "No he podido cargarla." })); return; }
  pintarDetalle(datos, caja);
  if (zapatilla.ok) caja.prepend(lineaDeCarrera(zapatilla.datos, caja, sigue));
  // unit 157 (R-468): a ride outdoors, «Fue entrenamiento» / «Fue desplazamiento»
  if (datos.clase?.corregible) caja.prepend(botonClaseBici({ actividad_id: id, clase: datos.clase.clase }, cambiarClase));
}

// The line of the detail: choosing repaints it (and the shoes above), in its place
function lineaDeCarrera(linea, caja, sigue) {
  const nodo = lineaZapatilla(linea, async (carrera, zapatilla) => {
    const { ok, datos } = await api(`/api/zapatillas/carrera/${encodeURIComponent(carrera)}`, { zapatilla });
    if (!ok) return datos.error ?? "No se ha podido guardar.";
    pintarZapatillas(datos);
    const otra = await api(`/api/zapatillas/carrera/${encodeURIComponent(carrera)}`);
    if (otra.ok && sigue() && nodo.isConnected) nodo.replaceWith(lineaDeCarrera(otra.datos, caja, sigue));
    return null;
  });
  return nodo;
}

function ritmo(v) {
  if (v.velocidad_kmh !== null) return `${unDecimal.format(v.velocidad_kmh)} km/h`;
  if (v.ritmo_s_100m !== null) return `${mmss(v.ritmo_s_100m)} /100 m`;
  if (v.ritmo_s_km !== null) return `${mmss(v.ritmo_s_km)} /km`;
  return null;
}

// Unit 093 (R-242): only what the lap's sport carries (the server sends only those keys); «—» if Garmin gave none.
function extrasVuelta(v) {
  const partes = [];
  const falta = (titulo) => `${titulo} —`;
  if ("cadencia" in v) {
    const unidad = v.cadencia_unidad ?? ("swolf" in v ? "brazadas/min" : "ppm"); // unit 107: a ride's is «rpm»
    partes.push(v.cadencia !== null ? `cadencia ${enteras.format(v.cadencia)} ${unidad}` : falta("cadencia"));
  }
  if ("zancada_m" in v) partes.push(v.zancada_m !== null ? `zancada ${dosDecimales.format(v.zancada_m)} m` : falta("zancada"));
  if ("swolf" in v) partes.push(v.swolf !== null ? `SWOLF ${enteras.format(v.swolf)}` : falta("SWOLF"));
  if ("subida_m" in v) partes.push(v.subida_m !== null ? `subida +${enteras.format(v.subida_m)} m` : falta("subida"));
  return partes.length ? el("small", { className: "extra-vuelta", textContent: partes.join(" · ") }) : null;
}

export function filaVuelta(v) {
  const datos = [v.distancia_m ? distanciaVuelta(v.distancia_m) : null, v.duracion_s ? mmss(v.duracion_s) : null, ritmo(v),
    v.pulso_medio ? `❤ ${enteras.format(Math.round(v.pulso_medio))}` : "sin pulso"].filter(Boolean);
  const fila = el("li", { className: "vuelta" },
    el("span", { className: "n-vuelta", textContent: String(v.n) }),
    el("span", { className: "datos-vuelta" }, datos.join(" · "), extrasVuelta(v)),
    el("span", { className: `zona-vuelta${v.zona ? ` z${v.zona}` : ""}`, textContent: v.zona ? `Z${v.zona}` : "—" }));
  fila.dataset.n = String(v.n);
  return fila;
}

// -- unit 094: the curve of the HR of the session and its time in each zone ----------------------------------------

const ZONAS_SESION = [["z1", "Z1"], ["z2", "Z2"], ["z3", "Z3"], ["z4", "Z4"], ["z5", "Z5"], ["sin_pulso", "sin pulso"]];

// R-252: minutes and % of the session in each zone, counted second by second; «sin pulso» only if there is any.
function zonasSesion(zonasS) {
  const total = Object.values(zonasS).reduce((a, b) => a + b, 0) || 1;
  const filas = ZONAS_SESION.filter(([clave]) => clave !== "sin_pulso" || zonasS.sin_pulso > 0).map(([clave, nombre]) => {
    const segundos = zonasS[clave] ?? 0;
    return el("li", {},
      el("span", { className: `ley-capa capa-${clave}`, textContent: "■", ariaHidden: "true" }),
      ` ${nombre} ${enteras.format(Math.round(segundos / 60))}\u00a0min · ${enteras.format(Math.round((segundos / total) * 100))}\u00a0%`);
  });
  return el("ul", { className: "zonas-sesion", ariaLabel: "Tiempo en cada zona, segundo a segundo" }, ...filas);
}

// R-250, R-251: the curve over the laps; tapping a lap (or Enter / Space on it) highlights its segment, again unmarks it.
// Unit 124 (R-387, R-388): with the analysis, a switch Tiempo/Km (only with GPS) over the curve and, above it, the
// reading of the point under the finger: the time or the km, the HR, the pace (km/h on a ride) and the zone.
const diaLargo = formatoFecha({ weekday: "long", day: "numeric", month: "short" });

function textoRitmo(valor, unidad) {
  if (valor === null || valor === undefined || !unidad) return "—";
  return unidad === "km/h" ? `${unDecimal.format(valor)} km/h` : `${tiempoLargo(valor)} ${unidad}`;
}

// «17:00», «1:05:12» from an hour
function tiempoLargo(segundos) {
  const r = Math.round(segundos);
  return r >= 3600 ? `${Math.floor(r / 3600)}:${String(Math.floor(r / 60) % 60).padStart(2, "0")}:${String(r % 60).padStart(2, "0")}` : mmss(r);
}

// Unit 162 (decision of Andrés, 16-12): the session of strength paints the same curve of the HR as Tus semanas, with
// this same code; false when Garmin gave no series second by second (the screen then leaves the card out)
export async function pulsoDeSesion(id, caja) {
  const { ok, datos } = await api(`/api/actividad/${encodeURIComponent(id)}`);
  if (!ok || !datos.curva || !caja.isConnected) return false;
  caja.replaceChildren(curvaPulso(datos.curva, caja.clientWidth - 30, null, datos.analisis, { sinVueltas: true, sinRitmo: true }));
  return true;
}

function curvaPulso(curva, ancho, lista, analisis = null, { sinVueltas = false, sinRitmo = false } = {}) {
  const grafica = el("div", { className: "grafica grafica-pulso" });
  let elegida = null, eje = "t", cursor = null;
  const serie = analisis?.serie ?? null;
  const campos = {};
  const lectura = serie ? el("dl", { className: "lectura-pulso", ariaLive: "polite" },
    ...[["x", "Minuto"], ["pulso", "Pulso"], ["ritmo", analisis.unidad_ritmo === "km/h" ? "Velocidad" : "Ritmo"], ["zona", "Zona"]]
      .filter(([clave]) => !(sinRitmo && clave === "ritmo")) // unit 162: strength has no pace
      .map(([clave, titulo]) => {
        const dt = el("dt", { textContent: titulo });
        campos[clave] = el("dd", { textContent: "—" });
        campos[clave].dataset.campo = clave;
        if (clave === "x") campos.titulo = dt;
        return el("div", {}, dt, campos[clave]);
      })) : null;
  const leer = (i) => {
    cursor = i;
    const km = serie.km[i], p = serie.pulso[i], z = serie.zona[i];
    campos.titulo.textContent = eje === "km" ? "Km" : "Minuto";
    campos.x.textContent = eje === "km" && km !== null ? `${dosDecimales.format(km)} km` : tiempoLargo(serie.t[i]);
    campos.pulso.textContent = p === null ? "—" : `${enteras.format(Math.round(p))} ppm`;
    if (campos.ritmo) campos.ritmo.textContent = textoRitmo(serie.ritmo[i], analisis.unidad_ritmo);
    campos.zona.textContent = z ? `Z${z}` : "—";
    campos.zona.className = z ? `zona-vuelta z${z}` : "";
  };
  const pintar = () => {
    grafica.replaceChildren(graficaPulso(curva, ancho, elegida, serie ? { analisis, eje, cursor, alLeer: leer } : {}));
    for (const li of lista?.querySelectorAll("li.vuelta") ?? []) {
      if (Number(li.dataset.n) === elegida) { li.setAttribute("aria-current", "true"); li.classList.add("vuelta-marcada"); }
      else { li.removeAttribute("aria-current"); li.classList.remove("vuelta-marcada"); }
    }
  };
  const elegir = (li) => { if (!li) return; const n = Number(li.dataset.n); elegida = elegida === n ? null : n; pintar(); };
  if (lista) {
    for (const li of lista.querySelectorAll("li.vuelta")) {
      li.tabIndex = 0;
      li.title = "Toca para verla en la curva";
      li.classList.add("vuelta-tocable");
    }
    lista.addEventListener("click", (evento) => elegir(evento.target.closest("li.vuelta")));
    lista.addEventListener("keydown", (evento) => {
      if (evento.key !== "Enter" && evento.key !== " ") return;
      const li = evento.target.closest("li.vuelta");
      if (!li) return;
      evento.preventDefault();
      elegir(li);
    });
  }
  const titulo = el("div", { className: "titulo-curva" }, el("h3", { textContent: "Pulso" }));
  if (serie && analisis.eje_km) {
    const botones = [["t", "Tiempo"], ["km", "Km"]].map(([valor, texto]) => {
      const b = el("button", { type: "button", textContent: texto, ariaPressed: String(valor === eje) });
      b.addEventListener("click", () => {
        if (eje === valor) return;
        eje = valor;
        for (const otro of botones) otro.setAttribute("aria-pressed", String(otro === b));
        pintar();
        if (cursor === null) campos.titulo.textContent = eje === "km" ? "Km" : "Minuto";
      });
      return b;
    });
    titulo.append(el("div", { className: "segmentado eje-pulso", role: "group", ariaLabel: "Eje de abajo" }, ...botones));
  }
  pintar();
  const nodos = [titulo];
  if (lectura) nodos.push(lectura);
  nodos.push(grafica);
  if (serie) {
    nodos.push(el("p", { className: "suave pista-curva",
      textContent: `Toca o arrastra sobre la curva.${analisis.bloques ? " Las cajas punteadas son lo que pedía el plan en cada bloque." : ""}` }));
  }
  // unit 162: a session of strength has no laps worth reading, so its legend says only the bands
  nodos.push(el("p", { className: "leyenda-grafica leyenda-pulso", textContent: sinVueltas ? "Bandas: tus zonas de ese día"
    : "Bandas: tus zonas de ese día · franja de abajo: cada vuelta en el color de su zona" }));
  nodos.push(curva.limites ? zonasSesion(curva.zonas_s)
    : el("p", { className: "suave", textContent: "Sin zonas confirmadas ese día: el tiempo en cada zona sale al confirmarlas en Ajustes." }));
  return el("section", { className: "curva-pulso" }, ...nodos);
}

// Unit 124 (R-387): what it was (by content, unit 123), its day, sport and «del plan»; its figures and the fidelity.
function cabeceraAnalisis(a) {
  const dia = diaLargo.format(new Date(`${a.fecha}T12:00:00`)).replace(/[.,]/g, "");
  return el("header", { className: "cabecera-analisis" },
    el("h3", { textContent: a.nombre }),
    el("p", { className: "suave", textContent: [dia, a.deporte.toLowerCase(), a.del_plan ? "del plan" : null].filter(Boolean).join(" · ") }));
}

function cifrasAnalisis(a) {
  const c = a.cifras;
  const cifra = (titulo, valor) => el("li", {}, el("small", { textContent: titulo }), " ", el("strong", { className: "num", textContent: valor }));
  const filas = [];
  if (c.duracion_s) filas.push(cifra("Tiempo", duracionCorta(c.duracion_s)));
  if (c.distancia_m) filas.push(cifra("Distancia", `${unDecimal.format(c.distancia_m / 1000)} km`));
  if (c.pulso_medio) filas.push(cifra("FC media", enteras.format(c.pulso_medio)));
  if (c.fidelidad !== null && c.fidelidad !== undefined) filas.push(cifra("Fidelidad", `${enteras.format(c.fidelidad)} %`));
  return el("ul", { className: "cifras-analisis" }, ...filas);
}

// Unit 124 (R-389): each block of the plan, what it asked and what was done, and whether it went inside
function bloquesPlan(bloques) {
  const filas = bloques.map((b) => {
    const estado = b.dentro === null ? "sin medir" : b.dentro ? `dentro · ${b.dentro_pct} %` : `fuera · ${b.dentro_pct} % dentro`;
    return el("li", { className: `bloque-plan${b.dentro === null ? "" : b.dentro ? " dentro" : " fuera"}` },
      el("strong", { textContent: b.nombre }),
      el("span", { className: "pedido-hecho", textContent: `pedido ${b.pedido} · hecho ${b.hecho}` }),
      el("span", { className: "fc-bloque num", textContent: b.pulso_medio ? `FC ${enteras.format(b.pulso_medio)}` : "FC —" }),
      el("span", { className: "estado-bloque", textContent: estado }));
  });
  return el("section", { className: "bloques-plan" }, el("h3", { textContent: "Bloques del plan" }), el("ol", {}, ...filas));
}

// Unit 124 (R-390): the drift of the HR in a steady stretch, with its reading
function textoDeriva(d) {
  return `Deriva del pulso${d.zona ? ` en ${d.zona}` : ""} ${unDecimal.format(d.pct)} % · ${d.texto}`;
}

function textoClima(c) {
  const partes = [];
  if (c.temp_c !== null && c.temp_c !== undefined) partes.push(`${enteras.format(Math.round(c.temp_c))} °C`);
  if (c.condition) partes.push(c.condition);
  if (c.humidity_pct !== null && c.humidity_pct !== undefined) partes.push(`humedad ${enteras.format(Math.round(c.humidity_pct))} %`);
  if (c.wind_speed_kmh !== null && c.wind_speed_kmh !== undefined) partes.push(`viento ${enteras.format(Math.round(c.wind_speed_kmh))} km/h`);
  return partes.join(" · ");
}

function pintarDetalle(d, caja) {
  const lista = d.vueltas.length ? el("ol", { className: "vueltas" }, ...d.vueltas.map(filaVuelta)) : null;
  const a = d.analisis;
  // unit 124 (R-387): the analysis of the HR on top — what it was, its figures —, then (unit 094, R-250, R-254) the
  // curve of the HR, or (R5) that Garmin gave no series second by second
  const nodos = a ? [cabeceraAnalisis(a), cifrasAnalisis(a)] : [];
  // unit 110 (R7, C-420): one imported from Strava's export says so
  if (d.actividad.fuente === "strava") nodos.push(el("p", { className: "suave fuente-sesion", textContent: "de Strava" }));
  nodos.push(d.curva ? curvaPulso(d.curva, caja.clientWidth - 30, lista, a)
    : el("p", { className: "suave sin-curva", textContent: "Sin pulso segundo a segundo de Garmin para esta sesión" }));
  if (a?.aviso_bloques) nodos.push(el("p", { className: "aviso aviso-bloques", textContent: a.aviso_bloques }));
  if (a?.bloques && d.curva) nodos.push(bloquesPlan(a.bloques));
  if (a?.deriva) nodos.push(el("p", { className: `deriva-pulso ${a.deriva.lectura === "bien" ? "bien" : "alta"}`, textContent: textoDeriva(a.deriva) }));
  nodos.push(el("h3", { textContent: `Vueltas de ${d.actividad.nombre}` }));
  // unit 096 (C-329): which sport's zones colour this session, and whether they are estimated from the run
  if (d.zonas && d.zonas_deporte) {
    nodos.push(el("p", { className: `suave zonas-de-sesion${d.zonas_deporte.estimadas ? " estimadas" : ""}`,
      textContent: `Con tus ${d.zonas_deporte.texto} (umbral ${d.zonas_deporte.umbral}).` }));
  }
  if (lista) {
    if (!d.zonas) nodos.push(el("p", { className: "aviso", textContent: "Sin zonas confirmadas para ese día: confírmalas en Ajustes › Pulso y zonas." }));
    nodos.push(lista);
  } else {
    nodos.push(el("p", { className: "suave", textContent: "Esta actividad no tiene vueltas." }));
  }
  nodos.push(el("h3", { textContent: "Clima" }),
    el("p", { className: d.clima ? "clima" : "suave", textContent: d.clima ? textoClima(d.clima) : "Sin clima para esta actividad." }));
  caja.replaceChildren(...nodos);
}
