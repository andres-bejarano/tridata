// Unit 040 (REC-22 of `llevar-plan`): Fitness › Plan (`#fitness/plan`). Plain ES module, no build step.
// Three views inside #fitness-plan, all painted from what the server computes:
// - the plan (GET /api/plan, or ?id= after «Cambiar»): its races with their date, target and state or result, and its
//   weeks with the planned time and key sessions next to what was done (running in time in movement and km, from
//   Garmin, or what was accepted from the plan), today's week marked; «Bajar .md»;
// - one week (GET /api/plan/semana/N): each day with its session by blocks and, below, what was done; a past day
//   without anything says «no hecho», never a 0. Tapping a done session opens its laps (unit 107: GET /api/actividad/ID,
//   the same detail as Fitness, with the cadence of its sport and the climb);
// Unit 080 (R-131 goes to the coach): importing a .md is gone from the app; the coach imports it from the PC.
// Unit 042 (REC-26): each session of today or a day to come has «Mandar a mi Garmin» (POST
// /api/plan/sesion/ID/garmin): the card «Voy a mandar a tu Garmin» with its blocks and their margin of pace, confirmed
// or discarded with /api/plan/sesion/ID/garmin/{confirmar,descartar} (unit 080; before, the routes of the assistant; nothing
// goes to Garmin before «Confirmar», G-55); confirmed,
// the session says «en tu Garmin». If Garmin fails, the card says so and offers «Bajar fichero»
// (GET /api/plan/sesion/ID.fit, the same session as a FIT file).
// Unit 048: a day with two or more sessions shows one row per session (its title, only its blocks and its «Mandar a
// mi Garmin»); with one, as before. An incident of the .md, whose state is not known, says «DEL PLAN · 23/9».
// Unit 044 (REC-24): «Incidencias» opens Fitness › Plan › Incidencias (GET /api/plan/incidencias): the open
// ones first, with since when, what happened, the visits to the physio or the doctor and the lesson; an open one is
// closed by hand with «Cerrar con lección…» (POST /api/plan/incidencia/ID/cerrar). Opening one or adding a visit is
// asked to the coach (unit 080). Each day of a week shows its notes («📝 FC alta para el ritmo»).
// Unit 059: a race that was run says its time and km from Garmin unless Andrés wrote his own, and tapping it opens, in
// its row, its name, date, target and time (POST /api/plan/carrera).
// Unit 063: plans by hand. «Nuevo plan» asks the name of the plan and its main race
// (POST /api/plan/nuevo); the plan is renamed (POST /api/plan/ID/renombrar) or deleted after a confirm()
// with its name (POST /api/plan/ID/borrar, then the current plan). «➕ Añadir carrera» under the races
// (POST /api/plan/carrera/anadir); the form of a race also has «Hacer principal», «Pasar a otro plan» (a select with
// the other plans) and «Quitar del plan» (with a confirm()): /api/plan/carrera/{principal,mover,quitar}. A plan
// without a main race says «Sin carrera principal».
// Unit 067 (REC-30): the plan by hand, saved at once (no card). In a week, each day of today or to come has
// «Añadir sesión» (title and blocks, one line per block: POST /api/plan/sesion/anadir); each session «Editar»
// (/sesion/cambiar), «Mover» (choose the day: /sesion/mover, the same session in its row, so Google Calendar keeps one
// event) and «Borrar» after a confirm() (/sesion/borrar; if it was in Garmin and Garmin fails, «… sigue en tu reloj»).
// A session of a day that is over only has «Mover» (to today or a day to come). The week has «Cambiar semana» and
// «Borrar semana» (its confirm() says how many sessions go with it); the plan «Añadir semana» (also an empty plan)
// and «Añadir fase» (name and weeks from–to, /api/plan/fase/*), and each phase is a header over its weeks with
// «Editar» (rename, other weeks, «Borrar fase»: its weeks stay).
// Unit 076 (R-218): adding or changing a session also takes its hour (optional, «HH:MM»; empty removes it), and a
// session with one is shown «20:00 · Rodaje»; the server says how it goes if it is not an hour («25:00»).
// Unit 130 (REC-68, R-403..R-406): the look of the approved mock-ups. The plan: a drop-down with every plan and «⋯»
// with its actions (Cambiar nombre, Bajar .md, Nuevo plan, Añadir semana, Añadir fase, Incidencias, Borrar plan in
// red); the card of the plan (the week in course, the days to the main race, the hours done of the planned); the races
// in compact rows; the weeks in a chart of planned against done and a short list (today's and 4 near, «Ver las N
// semanas»). A week: three figures, and one card per day with its date in a box, the strip of colours by zone and the
// blocks with their repetitions grouped (`lectura` of GET /api/plan/semana/N), its state and «⋯» with Mover, Editar,
// Mandar al Garmin, Borrar and Añadir sesión. «Mandar a mi Garmin» stays at sight too while it is not in the watch,
// and the open incidents too («⚠️ Incidencias (N)» on the card of the plan). Never a «null»: no empty child is added.
// Unit 132 (REC-69, R-407, C-514, C-519): the athlete's own events of a day (the trip to a race) in the card of the day,
// ordered by hour («📅 13:00–14:30 · Bus al aeropuerto», with its note and race below); «⋯ › Añadir evento» of a day
// of today or to come asks title, start and end (or «Todo el día»), note and race of the plan (POST
// /api/plan/evento/anadir); tapping an event opens the same form to change it (/evento/cambiar) or remove it after a
// confirm() (/evento/quitar). The server says why it does not save one (an end before the start, an empty title).
// Unit 175 (REC-90, R-546..R-549, R-478 changed): the plan simple. No card «En curso» (the race, its days and its target
// are in «Carreras»); a week without its three figures, its line «Prevista …» nor the legend of zones; each day ONE line,
// «Lun 14 · Rodaje Z2 · 5:45-6:15 ✓» (the short name of the session in Spanish, by the rule of Hoy, G-92, with the zone
// that lasts most in its strip and the pace of its first block with one; never its title), ✓ for what was done (also
// changed, also done without a session: «Bici 1h14 ✓»), nothing for what was not, «Descanso» for an empty day, today
// marked. Tapping the line unfolds the day: what was planned, the laps, the buttons, events and notes, and «Analizar
// entreno ›» (`#fitness/semanas/<lunes>/<id>`, the analysis of Fitness › Forma).

import { diasCortos, diasLargos, mesesCortos, formatoNumero, valorCampo } from "./formato.js";
import { filaVuelta } from "./fitness.js"; // unit 107: the laps painted as in Fitness
import { abrirFuerza } from "./fuerza.js"; // unit 162 (R5): the session of strength of a day

const $ = (id) => document.getElementById(id);
const enteras = formatoNumero({ maximumFractionDigits: 0, useGrouping: "always" });
const unDecimal = formatoNumero({ minimumFractionDigits: 1, maximumFractionDigits: 1 });
const DIAS = diasCortos({ mayuscula: true }); // «Dom»…«Sáb»
const DIAS_LARGOS = diasLargos();
const MESES = mesesCortos({ plan: true }); // «sept», as the Plan always wrote it
const SVG = "http://www.w3.org/2000/svg";
const CERCANAS = 5; // unit 130: the weeks of the short list, today's among them

let api = null; // app.js's `api` (it keeps the «sin conexión» notice)
let peticion = 0; // drops a late answer
let planVisto = null; // id of the plan on screen (null: the one of the current objective)
let ultimo = null; // the last answer of GET /api/plan
let semanaVista = null; // n of the week on screen (unit 042: repainted after sending a session)
let todasLasSemanas = false; // unit 130: «Ver las N semanas» pressed
const diasAbiertos = new Set(); // unit 175: the days unfolded in the week seen (a repaint after a change keeps them)

function el(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  Object.assign(nodo, props);
  for (const hijo of hijos) if (hijo !== null && hijo !== undefined && hijo !== false) nodo.append(hijo);
  return nodo;
}

function svg(etiqueta, atributos = {}, ...hijos) {
  const nodo = document.createElementNS(SVG, etiqueta);
  for (const [clave, valor] of Object.entries(atributos)) nodo.setAttribute(clave, String(valor));
  for (const hijo of hijos) if (hijo) nodo.append(hijo);
  return nodo;
}

// «48'», «2h05», «3h16»: as Andrés writes them
const hm = (s) => { const m = Math.round(s / 60); return m < 60 ? `${m}'` : `${Math.floor(m / 60)}h${String(m % 60).padStart(2, "0")}`; };
const mmss = (s) => { const r = Math.round(s); return `${Math.floor(r / 60)}:${String(r % 60).padStart(2, "0")}`; };
const km = (n) => `${unDecimal.format(n)} km`;
const fecha = (iso) => new Date(`${iso}T12:00:00Z`);
const diaMes = (iso) => { const d = fecha(iso); return `${d.getUTCDate()}/${d.getUTCMonth() + 1}`; };
function rango(desde, hasta) {
  const a = fecha(desde), b = fecha(hasta);
  return a.getUTCMonth() === b.getUTCMonth() ? `${a.getUTCDate()}–${diaMes(hasta)}` : `${diaMes(desde)}–${diaMes(hasta)}`;
}
// unit 130: «19 – 25 oct», «30 nov – 6 dic»
const diaYMes = (iso) => { const d = fecha(iso); return `${d.getUTCDate()} ${MESES[d.getUTCMonth()]}`; };
function rangoLargo(desde, hasta) {
  const a = fecha(desde), b = fecha(hasta);
  return a.getUTCMonth() === b.getUTCMonth() ? `${a.getUTCDate()} – ${diaYMes(hasta)}` : `${diaYMes(desde)} – ${diaYMes(hasta)}`;
}
const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
const unDia = 24 * 3600 * 1000;
const diasHasta = (iso) => Math.round((fecha(iso) - fecha(ultimo?.hoy ?? iso)) / unDia);

export function iniciarPlan(opciones) {
  ({ api } = opciones);
}

function aviso(texto, reintentar = null) {
  const caja = $("plan-aviso");
  caja.hidden = !texto;
  caja.className = texto ? "aviso" : "";
  caja.replaceChildren(texto ?? "");
  if (reintentar) {
    caja.append(" ", el("button", { type: "button", className: "enlace-boton", textContent: "Reintentar", onclick: reintentar }));
  }
}

function ver(cual) {
  cajaIncidencias();
  cerrarMenu();
  for (const v of ["vista", "semana", "incidencias"]) $(`plan-${v}`).hidden = v !== cual;
  window.scrollTo(0, 0);
}

// Unit 160 (R-493, C-619): `#fitness/plan/AAAA-MM-DD` (a day of «Semana del plan» of Hoy) opens the week of the plan in
// course that holds that day, with that day in sight; without a week that holds it, the plan as always.
const diaPedido = () => /^#fitness\/plan\/(\d{4}-\d{2}-\d{2})$/.exec(location.hash)?.[1] ?? null;

export async function cargarPlan() {
  const dia = diaPedido();
  if (dia) planVisto = null; // the plan in course, the one Hoy shows
  const mia = ++peticion;
  const { ok, datos } = await api(planVisto ? `/api/plan?id=${planVisto}` : "/api/plan");
  if (mia !== peticion) return;
  if (!ok) {
    if (planVisto) { planVisto = null; cargarPlan(); return; } // that plan is gone: the current one
    aviso(datos.error ?? "No he podido cargar tu plan.");
    return;
  }
  aviso("");
  pintarPlan(datos);
  ver("vista");
  if (dia) await abrirDia(datos, dia);
}

async function abrirDia(datos, dia) {
  history.replaceState(null, "", "#fitness/plan"); // the address of the plan: going back or reloading is the plan
  const semana = (datos.plan?.semanas ?? []).find((s) => s.desde <= dia && dia <= s.hasta);
  if (!semana) return;
  await abrirSemana(semana.n);
  if (semanaVista !== semana.n) return; // a later answer took the screen
  const fila = document.querySelector(`#plan-semana .dia-plan[data-fecha="${dia}"]`);
  const linea = fila?.querySelector(".linea-dia");
  if (linea?.getAttribute("aria-expanded") === "false") linea.click(); // unit 175: that day, unfolded
  fila?.scrollIntoView({ block: "start" });
}

// -- unit 130: «⋯» and its menu ------------------------------------------------------------------------------------
// One open at a time; tapping an item or anywhere outside closes it. `items`: {texto, alHacer, id, clase, peligro,
// enlace} (an `enlace` is a link that downloads); null ones are left out.

let menuAbierto = null;

function cerrarMenu() {
  if (!menuAbierto) return;
  menuAbierto.menu.hidden = true;
  menuAbierto.boton.setAttribute("aria-expanded", "false");
  menuAbierto = null;
}

document.addEventListener("click", (evento) => {
  if (menuAbierto && !menuAbierto.caja.contains(evento.target)) cerrarMenu();
});

function menuAcciones(etiqueta, items, id = null) {
  const menu = el("div", { className: "menu-acciones", hidden: true });
  if (id) menu.id = id;
  for (const item of items.filter(Boolean)) {
    const clase = `item-menu${item.clase ? ` ${item.clase}` : ""}${item.peligro ? " peligro" : ""}`;
    const nodo = item.enlace
      ? el("a", { className: clase, href: item.enlace, download: "", textContent: item.texto })
      : el("button", { type: "button", className: clase, textContent: item.texto });
    if (item.id) nodo.id = item.id;
    nodo.addEventListener("click", () => { cerrarMenu(); item.alHacer?.(); });
    menu.append(nodo);
  }
  const boton = el("button", { type: "button", className: "mas", textContent: "⋯", ariaLabel: etiqueta });
  boton.setAttribute("aria-haspopup", "true");
  boton.setAttribute("aria-expanded", "false");
  const caja = el("div", { className: "caja-menu" }, boton, menu);
  boton.addEventListener("click", () => {
    const abrir = menu.hidden;
    cerrarMenu();
    if (!abrir) return;
    menu.hidden = false;
    boton.setAttribute("aria-expanded", "true");
    menuAbierto = { menu, boton, caja };
  });
  return caja;
}

// a form toggled from a menu or a button: shown, its first field focused
function alternar(formulario, ...otros) {
  formulario.hidden = !formulario.hidden;
  for (const o of otros) if (o) o.hidden = true;
  if (!formulario.hidden) {
    formulario.querySelector("input, textarea")?.focus();
    formulario.scrollIntoView({ block: "nearest" });
  }
}

// -- unit 063: plans by hand -----------------------------------------------------------------------------------------

// a labelled input: [input, its label]
function campo(etiqueta, props) {
  const entrada = el("input", props);
  return [entrada, el("label", {}, el("small", { className: "suave", textContent: etiqueta }), entrada)];
}

const cajaError = () => el("p", { className: "aviso", role: "alert", hidden: true });

// a row of small actions (links as buttons), wrapping on a phone
function filaAcciones(...hijos) {
  const fila = el("div", { className: "acciones-carrera" }, ...hijos);
  Object.assign(fila.style, { display: "flex", flexWrap: "wrap", gap: "8px 16px", alignItems: "center" });
  return fila;
}

// POST `ruta` with `cuerpo`; ok: repaints with the answer (like GET /api/plan), else says why in `error`
async function enviar(ruta, cuerpo, error, boton, alAcabar = null) {
  if (boton) boton.disabled = true;
  const { ok, datos } = await api(ruta, cuerpo);
  if (boton) boton.disabled = false;
  if (!ok) { error.hidden = false; error.textContent = datos.error ?? "No he podido guardarlo."; return; }
  alAcabar?.(datos);
  pintarPlan(datos);
}

// «Nuevo plan»: its name and its main race (name, date, target); the plan is seen at once
function formNuevoPlan() {
  const [nombre, lNombre] = campo("Nombre del plan", { type: "text", required: true, name: "plan-nombre", placeholder: "Medio ironman 2027" });
  const [carrera, lCarrera] = campo("Carrera principal", { type: "text", required: true, name: "carrera-nombre" });
  const [dia, lDia] = campo("Fecha de la carrera", { type: "date", required: true, name: "carrera-fecha" });
  const [objetivo, lObjetivo] = campo("Objetivo", { type: "text", name: "carrera-objetivo", placeholder: "acabar" });
  const error = cajaError();
  const guardar = el("button", { type: "submit", className: "principal", textContent: "Crear plan" });
  const formulario = el("form", { id: "plan-nuevo-form", className: "tarjeta cerrar-incid", hidden: true },
    el("strong", { textContent: "Nuevo plan" }), lNombre, lCarrera, lDia, lObjetivo, error, guardar);
  formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enviar("/api/plan/nuevo", { nombre: nombre.value,
      carrera: { nombre: carrera.value, fecha: dia.value, objetivo: objetivo.value } }, error, guardar,
    (datos) => { planVisto = datos.plan?.id ?? null; });
  });
  return formulario;
}

// «Cambiar nombre» of the plan
function formRenombrar(plan) {
  const [nombre, lNombre] = campo("Nombre del plan", { type: "text", required: true, value: plan.nombre, name: "plan-nombre" });
  const error = cajaError();
  const guardar = el("button", { type: "submit", className: "principal", textContent: "Guardar nombre" });
  const formulario = el("form", { id: "plan-renombrar-form", className: "tarjeta cerrar-incid", hidden: true },
    lNombre, error, guardar);
  formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enviar(`/api/plan/${plan.id}/renombrar`, { nombre: nombre.value }, error, guardar);
  });
  return formulario;
}

// «Borrar plan», after a confirm() with its name
async function borrarPlan(plan, error) {
  const seguro = window.confirm(`¿Borrar el plan «${plan.nombre}» entero? Se borran sus carreras, semanas, sesiones, notas e incidencias, y no se puede deshacer: si quieres guardarlo, «Bajar .md» antes. Garmin y lo que ya has hecho no se tocan.`);
  if (!seguro) return;
  await enviar(`/api/plan/${plan.id}/borrar`, {}, error, null, () => { planVisto = null; });
}

// «➕ Añadir carrera» under the races of the plan seen
function anadirCarrera(plan) {
  const [nombre, lNombre] = campo("Nombre", { type: "text", required: true, name: "nombre" });
  const [dia, lDia] = campo("Fecha", { type: "date", name: "fecha" });
  const [objetivo, lObjetivo] = campo("Objetivo", { type: "text", name: "objetivo" });
  const error = cajaError();
  const guardar = el("button", { type: "submit", className: "principal", textContent: "Añadir carrera" });
  const formulario = el("form", { id: "plan-anadir-carrera-form", className: "cerrar-incid", hidden: true },
    lNombre, lDia, lObjetivo, error, guardar);
  formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enviar("/api/plan/carrera/anadir", { id: plan.id, nombre: nombre.value, fecha: dia.value, objetivo: objetivo.value },
      error, guardar);
  });
  const boton = el("button", { type: "button", className: "enlace-boton", id: "plan-anadir-carrera", textContent: "➕ Añadir carrera",
    onclick: () => alternar(formulario) });
  return el("div", { className: "anadir-carrera" }, boton, formulario);
}

// -- the plan (unit 130: drop-down, «⋯», its card, races and weeks) --------------------------------------------------

function pintarPlan(datos) {
  ultimo = datos;
  cerrarMenu();
  const caja = $("plan-vista");
  const plan = datos.plan;
  if (!plan) {
    const formulario = formNuevoPlan();
    caja.replaceChildren(
      el("p", { className: "tarjeta plan-vacio", textContent: "Aún no tienes plan. Crea uno con su carrera principal, o pásale tu .md al coach y lo importa él." }),
      el("div", { className: "acciones-plan" },
        el("button", { type: "button", id: "plan-nuevo-boton", textContent: "➕ Nuevo plan", onclick: () => alternar(formulario) }),
        formulario));
    return;
  }
  const renombrar = formRenombrar(plan);
  const nuevo = formNuevoPlan();
  const semanas = formsSemanas(plan);
  const error = cajaError();
  const formularios = [renombrar, nuevo, semanas.semana, semanas.fase];
  const abrir = (f) => () => alternar(f, ...formularios.filter((o) => o !== f));
  const menu = menuAcciones("Más acciones del plan", [
    { texto: "Cambiar nombre", id: "plan-renombrar", alHacer: abrir(renombrar) },
    { texto: "Bajar .md", id: "plan-bajar", enlace: `/api/plan/${plan.id}.md` },
    { texto: "Nuevo plan", id: "plan-nuevo-boton", alHacer: abrir(nuevo) },
    { texto: "Añadir semana", id: "plan-anadir-semana", alHacer: abrir(semanas.semana) },
    semanas.fase ? { texto: "Añadir fase", id: "plan-anadir-fase", alHacer: abrir(semanas.fase) } : null,
    { texto: plan.abiertas ? `Incidencias (${plan.abiertas})` : "Incidencias", id: "plan-menu-incidencias",
      alHacer: () => abrirIncidencias(plan.id) },
    { texto: "Borrar plan", id: "plan-borrar", peligro: true, alHacer: () => borrarPlan(plan, error) },
  ], "plan-menu");
  caja.replaceChildren(...[
    el("div", { className: "plan-elige" }, selectorPlan(datos), menu),
    el("div", { className: "formularios-plan" }, ...formularios.filter(Boolean), error),
    // unit 175 (R-546): no card «En curso»; the open incidents stay at sight, on their own (R-406)
    plan.abiertas ? el("button", { type: "button", id: "plan-incidencias-boton", className: "chip-incidencias",
      textContent: `⚠️ Incidencias (${plan.abiertas})`, onclick: () => abrirIncidencias(plan.id) }) : null,
    plan.carreras.some((c) => c.principal) ? null
      : el("p", { id: "plan-sin-principal", className: "tarjeta suave", textContent: "Sin carrera principal: este plan no cuenta para el plan en curso. Elige una con «Hacer principal»." }),
    tarjetaCarreras(plan),
    tarjetaSemanas(plan),
    el("p", { className: "suave nota-plan", textContent: "Lo hecho sale de Garmin: tiempo en movimiento y km de carrera a pie. Bici, natación y gimnasio, dentro de cada semana." }),
  ].filter(Boolean));
}

// the drop-down: the name of the plan seen at sight, the native list of every plan over it
function selectorPlan(datos) {
  const plan = datos.plan;
  const elegir = el("select", { id: "plan-elegir", ariaLabel: "Cambiar de plan" },
    ...datos.planes.map((p) => el("option", { value: String(p.id), textContent: p.nombre, selected: p.id === plan.id })));
  elegir.addEventListener("change", () => { planVisto = Number(elegir.value); cargarPlan(); });
  return el("label", { className: "selector-plan" },
    el("small", { className: "suave", textContent: datos.planes.find((p) => p.id === plan.id)?.en_curso ? "Plan en curso" : "Plan" }),
    el("span", { className: "nombre-plan" }, el("span", { id: "plan-nombre", textContent: plan.nombre }),
      el("span", { className: "flecha-select", ariaHidden: "true", textContent: "▾" })),
    elegir);
}

function tarjetaCarreras(plan) {
  return el("section", { className: "tarjeta tarjeta-plan tarjeta-carreras" },
    el("span", { className: "eb", textContent: "Carreras" }),
    plan.carreras.length
      ? el("ul", { id: "plan-carreras", className: "lista-carreras" }, ...plan.carreras.map(filaCarrera))
      : el("p", { className: "suave", textContent: "Este plan aún no tiene carreras." }),
    plan.carreras.length ? el("small", { className: "suave", textContent: "Toca una carrera para ver o cambiar su objetivo." }) : null,
    anadirCarrera(plan));
}

// «38:10» or «1:23:50» in seconds (null if it is not a time)
function segundosDe(tiempo) {
  const partes = String(tiempo ?? "").split(":").map(Number);
  if (partes.length < 2 || partes.some((n) => !Number.isFinite(n))) return null;
  return partes.reduce((t, n) => t * 60 + n, 0);
}

// bug 133: «✅ 36:14 (3:38/km). En 2025, mismo circuito: 38:44 (3:54)» → {tiempo: "36:14", resto: "(3:38/km). En 2025…"}:
// only the time goes to the right column, the rest small under the name, so a long result never squeezes the name
function partirResultado(c) {
  const partir = (texto) => {
    const m = String(texto ?? "").trim().match(/^(\d{1,2}(?::\d{2}){1,2})\s*[.·,]?\s*(.*)$/s);
    return m ? { tiempo: m[1], resto: m[2].trim() } : { tiempo: String(texto ?? "").trim(), resto: "" };
  };
  if (!c.estado.startsWith("✅")) return { tiempo: "", resto: "" };
  const delEstado = partir(c.estado.slice(1));  // the rest («(3:38/km). En 2025…») always from the written result
  return { tiempo: c.resultado?.tiempo ? partir(c.resultado.tiempo).tiempo : delEstado.tiempo, resto: delEstado.resto };
}

// the right of a race: its result (✓), the days to it (★ for the main one), or its state
function resultadoCarrera(c) {
  const caja = el("span", { className: "resultado-carrera" });
  const hoy = ultimo?.hoy ?? "";
  if (c.estado.startsWith("✅")) {
    const tiempo = partirResultado(c).tiempo;
    caja.classList.add("bien");
    caja.append(el("strong", { textContent: `✓ ${tiempo}` }));
    const distancia = c.resultado?.km;
    const s = segundosDe(tiempo);
    if (distancia) {
      caja.append(el("small", { className: "suave", textContent: s ? `${mmss(s / distancia)}/km` : km(distancia),
        title: c.resultado?.origen === "garmin" ? "Tiempo y km de tu Garmin" : "" }));
    }
  } else if (c.fecha && c.fecha >= hoy) {
    const dias = diasHasta(c.fecha);
    caja.append(el("strong", { textContent: `${c.principal ? "★ " : ""}${dias === 0 ? "hoy" : `en ${dias} d`}` }));
  } else {
    caja.append(el("strong", { textContent: c.estado && c.estado !== "pendiente" ? c.estado : "sin resultado" }));
  }
  return caja;
}

function filaCarrera(c) {
  const formulario = formCarrera(c);
  const d = c.fecha ? fecha(c.fecha) : null;
  const boton = el("button", { type: "button", className: "fila-carrera editar-carrera", ariaLabel: `Editar ${c.nombre}`,
    title: c.principal ? "Carrera principal" : "" },
    el("span", { className: "fecha-carrera", ariaHidden: "true" },
      el("b", { textContent: d ? String(d.getUTCDate()) : "—" }), d ? MESES[d.getUTCMonth()] : "sin fecha"),
    el("span", { className: "cuerpo-carrera" },
      el("strong", { textContent: c.nombre }),
      c.principal || c.objetivo
        ? el("small", { className: "suave", textContent: c.principal ? `principal${c.objetivo ? ` · ${c.objetivo}` : ""}` : `objetivo ${c.objetivo}` })
        : null,
      partirResultado(c).resto
        ? el("small", { className: "suave resto-resultado", textContent: partirResultado(c).resto }) : null),
    resultadoCarrera(c));
  boton.setAttribute("aria-expanded", "false");
  boton.addEventListener("click", () => {
    alternar(formulario);
    boton.setAttribute("aria-expanded", String(!formulario.hidden));
  });
  return el("li", { className: `carrera-plan${c.principal ? " principal" : ""}` },
    boton,
    c.estrategia?.length ? el("details", { className: "estrategia-carrera" },
      el("summary", { textContent: "Estrategia por tramos" }),
      el("ul", {}, ...c.estrategia.map((linea) => el("li", { textContent: linea })))) : null,
    formulario);
}

// Unit 059 (R3): name, date, target and time of a race, from its row (POST /api/plan/carrera). An empty time: the
// one of Garmin; the strategy stays with the race whatever its name. Unit 119: the answer's `aviso` (the same race
// changed in Ajustes) is shown at the top.
function formCarrera(c) {
  const [nombre, lNombre] = campo("Nombre", { type: "text", value: c.nombre, required: true, name: "nombre" });
  const [dia, lDia] = campo("Fecha", { type: "date", value: c.fecha ?? "", name: "fecha" });
  const [objetivo, lObjetivo] = campo("Objetivo", { type: "text", value: c.objetivo ?? "", name: "objetivo" });
  const [tiempo, lTiempo] = campo("Tu tiempo (vacío: el de Garmin)", { type: "text", name: "tiempo",
    value: c.resultado?.origen === "a mano" ? c.resultado.tiempo : "", placeholder: "1:12:30", inputMode: "text" });
  const error = el("p", { className: "aviso", role: "alert", hidden: true });
  const guardar = el("button", { type: "submit", className: "principal", textContent: "Guardar carrera" });
  const formulario = el("form", { className: "cerrar-incid form-carrera", hidden: true },
    lNombre, lDia, lObjetivo, lTiempo, error, guardar, accionesCarrera(c, error));
  formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    guardar.disabled = true;
    const { ok, datos } = await api("/api/plan/carrera", { id: ultimo.plan.id, carrera: c.nombre,
      nombre: nombre.value, fecha: dia.value, objetivo: objetivo.value, tiempo: tiempo.value });
    guardar.disabled = false;
    if (!ok) { error.hidden = false; error.textContent = datos.error ?? "No he podido guardar la carrera."; return; }
    pintarPlan(datos);
    if (datos.aviso) aviso(datos.aviso); // unit 119 (R-367): it changed in Ajustes too
  });
  return formulario;
}

// Unit 063 (R5, R6): «Hacer principal», «Pasar a otro plan» and «Quitar del plan» of a race, under its form
function accionesCarrera(c, error) {
  const plan = ultimo.plan;
  const cuerpo = { id: plan.id, carrera: c.nombre };
  const acciones = filaAcciones();
  if (!c.principal) {
    const principal = el("button", { type: "button", className: "enlace-boton hacer-principal", textContent: "⭐ Hacer principal" });
    principal.addEventListener("click", () => enviar("/api/plan/carrera/principal", cuerpo, error, principal));
    acciones.append(principal);
  }
  const otros = ultimo.planes.filter((p) => p.id !== plan.id);
  if (otros.length) {
    const destino = el("select", { className: "destino-carrera", ariaLabel: `Plan al que pasar ${c.nombre}` },
      ...otros.map((p) => el("option", { value: String(p.id), textContent: p.nombre })));
    const mover = el("button", { type: "button", className: "enlace-boton pasar-carrera", textContent: "Pasar a otro plan" });
    mover.addEventListener("click", () => enviar("/api/plan/carrera/mover", { ...cuerpo, destino: Number(destino.value) }, error, mover));
    acciones.append(el("span", { className: "pasar-a" }, mover, destino));
  }
  const quitar = el("button", { type: "button", className: "enlace-boton quitar-carrera", textContent: "Quitar del plan" });
  quitar.style.color = "var(--peligro)";
  quitar.addEventListener("click", () => {
    if (window.confirm(`¿Quitar «${c.nombre}» del plan «${plan.nombre}»? Se va con su objetivo, su tiempo y su estrategia.`)) {
      enviar("/api/plan/carrera/quitar", cuerpo, error, quitar);
    }
  });
  acciones.append(quitar);
  return acciones;
}

// -- unit 067: weeks and phases by hand ------------------------------------------------------------------------------

const masDias = (iso, n) => new Date(fecha(iso).getTime() + n * unDia).toISOString().slice(0, 10);
// «4:30» from seconds, as the week's planned time is typed
const hmm = (s) => (s ? `${Math.floor(s / 3600)}:${String(Math.round((s % 3600) / 60)).padStart(2, "0")}` : "");

// the weeks seen in the short list: today's (or the first, or the last) and the near ones, CERCANAS in all
function semanasCercanas(semanas) {
  if (todasLasSemanas || semanas.length <= CERCANAS) return new Set(semanas.map((s) => s.n));
  let i = semanas.findIndex((s) => s.hoy);
  if (i < 0) i = (ultimo?.hoy ?? "") < semanas[0].desde ? 0 : semanas.length - 1;
  const desde = Math.max(0, Math.min(i - Math.floor(CERCANAS / 2), semanas.length - CERCANAS));
  return new Set(semanas.slice(desde, desde + CERCANAS).map((s) => s.n));
}

// the weeks of the plan, each phase a header over its weeks; only the near ones until «Ver las N semanas»
function filasSemanas(plan) {
  const fases = plan.fases ?? [];
  const vistas = semanasCercanas(plan.semanas);
  const filas = [];
  for (const s of plan.semanas) {
    const fase = fases.find((f) => f.desde_n === s.n);
    if (fase) {
      const fila = filaFase(plan, fase);
      fila.hidden = !plan.semanas.some((x) => x.n >= fase.desde_n && x.n <= fase.hasta_n && vistas.has(x.n));
      filas.push(fila);
    }
    const fila = filaSemana(s);
    fila.hidden = !vistas.has(s.n);
    filas.push(fila);
  }
  return filas;
}

function filaFase(plan, f) {
  const [nombre, lNombre] = campo("Nombre de la fase", { type: "text", required: true, value: f.nombre, name: "fase-nombre" });
  const [desde, lDesde] = campo("Desde la semana", { type: "number", min: 1, required: true, value: String(f.desde_n), name: "fase-desde" });
  const [hasta, lHasta] = campo("Hasta la semana", { type: "number", min: 1, required: true, value: String(f.hasta_n), name: "fase-hasta" });
  const error = cajaError();
  const guardar = el("button", { type: "submit", className: "principal", textContent: "Guardar fase" });
  const borrar = el("button", { type: "button", className: "enlace-boton borrar-fase", textContent: "Borrar fase" });
  borrar.style.color = "var(--peligro)";
  borrar.addEventListener("click", () => {
    if (window.confirm(`¿Borrar la fase «${f.nombre}»? Sus semanas se quedan en el plan.`)) {
      enviar("/api/plan/fase/borrar", { id: plan.id, fase: f.id }, error, borrar);
    }
  });
  const formulario = el("form", { className: "cerrar-incid form-fase", hidden: true }, lNombre, lDesde, lHasta, error,
    filaAcciones(guardar, borrar));
  formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enviar("/api/plan/fase/cambiar", { id: plan.id, fase: f.id, nombre: nombre.value, desde: Number(desde.value),
      hasta: Number(hasta.value) }, error, guardar);
  });
  const editar = el("button", { type: "button", className: "enlace-boton editar-fase", textContent: "Editar",
    ariaLabel: `Editar la fase ${f.nombre}`, onclick: () => alternar(formulario) });
  const cab = el("div", { className: "cab-fase" }, el("strong", { className: "nombre-fase", textContent: f.nombre }),
    el("small", { className: "suave", textContent: ` · S${f.desde_n}–S${f.hasta_n}` }), " ", editar);
  return el("li", { className: "fase-plan" }, cab, formulario);
}

// the forms of «Añadir semana» and «Añadir fase» (opened from «⋯»); {semana, fase} (fase null without weeks)
function formsSemanas(plan) {
  const ultima = plan.semanas[plan.semanas.length - 1];
  const sigue = ultima ? masDias(ultima.hasta, 1) : (ultimo?.hoy ?? "");
  const [n, lN] = campo("Número", { type: "number", min: 1, required: true, name: "semana-n",
    value: String(ultima ? Math.max(...plan.semanas.map((s) => s.n)) + 1 : 1) });
  const [desde, lDesde] = campo("Desde", { type: "date", required: true, name: "semana-desde", value: sigue });
  const [hasta, lHasta] = campo("Hasta", { type: "date", required: true, name: "semana-hasta", value: sigue ? masDias(sigue, 6) : "" });
  desde.addEventListener("change", () => { if (desde.value) hasta.value = masDias(desde.value, 6); });
  const [previsto, lPrevisto] = campo("Previsto (h:mm)", { type: "text", name: "semana-previsto", placeholder: "4:30" });
  const [kmSemana, lKm] = campoKm("");
  const [clave, lClave] = campo("Sesiones clave", { type: "text", name: "semana-clave", placeholder: "series + tirada" });
  const error = cajaError();
  const guardar = el("button", { type: "submit", className: "principal", textContent: "Añadir semana" });
  const semana = el("form", { id: "plan-anadir-semana-form", className: "tarjeta cerrar-incid", hidden: true },
    el("strong", { textContent: "Añadir semana" }), lN, lDesde, lHasta, lPrevisto, lKm, lClave, error, guardar);
  semana.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enviar("/api/plan/semana/anadir", { id: plan.id, n: Number(n.value), desde: desde.value, hasta: hasta.value,
      previsto: previsto.value, km: kmSemana.value, clave: clave.value }, error, guardar);
  });
  if (!plan.semanas.length) return { semana, fase: null };

  const [nombre, lNombre] = campo("Nombre de la fase", { type: "text", required: true, name: "fase-nombre", placeholder: "Base" });
  const primera = Math.min(...plan.semanas.map((s) => s.n));
  const [faseDesde, lFaseDesde] = campo("Desde la semana", { type: "number", min: 1, required: true, name: "fase-desde", value: String(primera) });
  const [faseHasta, lFaseHasta] = campo("Hasta la semana", { type: "number", min: 1, required: true, name: "fase-hasta", value: String(primera) });
  const errorFase = cajaError();
  const guardarFase = el("button", { type: "submit", className: "principal", textContent: "Añadir fase" });
  const fase = el("form", { id: "plan-anadir-fase-form", className: "tarjeta cerrar-incid", hidden: true },
    el("strong", { textContent: "Añadir fase" }), lNombre, lFaseDesde, lFaseHasta, errorFase, guardarFase);
  fase.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enviar("/api/plan/fase/anadir", { id: plan.id, nombre: nombre.value, desde: Number(faseDesde.value),
      hasta: Number(faseHasta.value) }, errorFase, guardarFase);
  });
  return { semana, fase };
}

function hechoCorto(h) {
  if (!h) return el("span", { className: "hecho-semana suave", textContent: "—" });
  const c = h.carrera;
  return el("span", { className: "hecho-semana" },
    el("strong", { textContent: c.segundos ? hm(c.segundos) : "0'" }),
    el("small", { textContent: km(c.km) }));
}

// unit 115 (R5): the planned km of a week, in its two forms («45» or «45,5»; empty: none)
function campoKm(valor) {
  return campo("Km previstos", { type: "text", inputMode: "decimal", name: "semana-km", placeholder: "45", value: valor });
}
const kmCampo = (n) => valorCampo(n);
const hastaUnDecimal = formatoNumero({ maximumFractionDigits: 1 });
const kmPrevistos = (n) => `${hastaUnDecimal.format(n)} km`; // «45 km», «45,5 km»

function filaSemana(s) {
  const titulo = `${rangoLargo(s.desde, s.hasta)}${s.hoy ? " · esta semana" : ""}`;
  const previsto = [s.previsto_s ? `prev. ~${hm(s.previsto_s)}` : null,
    s.previsto_km !== undefined && s.previsto_km !== null ? kmPrevistos(s.previsto_km) : null, s.clave || null]
    .filter(Boolean).join(" · ");
  const marcas = [];
  if (s.hecho?.carrera.tiempo_total) marcas.push("con tiempo total en alguna");
  if (s.hecho?.fuente === "plan") marcas.push("según el plan");
  const nodo = el("button", { type: "button", className: `semana${s.hoy ? " hoy" : ""}` },
    el("span", { className: "n-semana", textContent: `S${s.n}` }),
    el("span", { className: "cuerpo-semana" },
      el("strong", { textContent: titulo }),
      previsto ? el("small", { className: "suave", textContent: previsto }) : null,
      marcas.length ? el("small", { className: "marca-semana", textContent: marcas.join(" · ") }) : null,
      barra(s)),
    hechoCorto(s.hecho));
  nodo.addEventListener("click", () => abrirSemana(s.n));
  return el("li", {}, nodo);
}

function barra(s) {
  if (!s.hecho || !s.previsto_s) return null;
  const parte = Math.min(1, s.hecho.carrera.segundos / s.previsto_s);
  const caja = el("span", { className: "barra-semana", ariaHidden: "true" });
  caja.append(el("span", { style: `width:${Math.round(parte * 100)}%` }));
  return caja;
}

// unit 130 (R-404): the hours of each week, planned (an outline) against done (filled); today's in orange
function graficaSemanas(semanas) {
  const ancho = 334, alto = 92, base = 76;
  const paso = ancho / semanas.length;
  const barra = Math.max(3, Math.min(16, paso * 0.7));
  const tope = Math.max(1, ...semanas.map((s) => Math.max(s.previsto_s ?? 0, s.hecho?.carrera.segundos ?? 0)));
  const alto_ = (seg) => Math.round((seg / tope) * (base - 6));
  const dibujo = svg("svg", { id: "plan-grafica", class: "grafica-plan", viewBox: `0 0 ${ancho} ${alto}`, width: "100%",
    role: "img", "aria-label": `Horas por semana, previstas frente a hechas, de la S${semanas[0].n} a la S${semanas[semanas.length - 1].n}` });
  dibujo.append(svg("line", { x1: 0, y1: base, x2: ancho, y2: base, class: "eje-plan" }));
  semanas.forEach((s, i) => {
    const x = i * paso + (paso - barra) / 2;
    const hoy = s.hoy ? " hoy" : "";
    if (s.hecho) {
      const h = alto_(s.hecho.carrera.segundos);
      dibujo.append(svg("rect", { x, y: base - h, width: barra, height: h, rx: 2, class: `barra-hecho${hoy}` }));
    }
    if (s.previsto_s) {
      const h = alto_(s.previsto_s);
      dibujo.append(svg("rect", { x, y: base - h, width: barra, height: h, rx: 2, class: `barra-previsto${hoy}` }));
    }
  });
  const centro = (i) => i * paso + paso / 2;
  const etiquetas = [[0, `S${semanas[0].n}`]];
  const i = semanas.findIndex((s) => s.hoy);
  if (semanas.length > 2) etiquetas.push([Math.floor(semanas.length / 2), `S${semanas[Math.floor(semanas.length / 2)].n}`]);
  if (semanas.length > 1) etiquetas.push([semanas.length - 1, `S${semanas[semanas.length - 1].n}`]);
  if (i >= 0) {
    for (let k = etiquetas.length - 1; k >= 0; k--) if (Math.abs(centro(etiquetas[k][0]) - centro(i)) < 26) etiquetas.splice(k, 1);
    etiquetas.push([i, "hoy"]);
  }
  for (const [k, texto] of etiquetas) {
    const x = Math.min(ancho - 10, Math.max(10, centro(k)));
    const t = svg("text", { x, y: alto - 2, "text-anchor": "middle", class: `etiqueta-plan${texto === "hoy" ? " hoy" : ""}` });
    t.textContent = texto;
    dibujo.append(t);
  }
  return dibujo;
}

function tarjetaSemanas(plan) {
  const caja = el("section", { className: "tarjeta tarjeta-plan tarjeta-semanas" },
    el("div", { className: "cab-tarjeta" }, el("span", { className: "eb", textContent: "Semanas" }),
      plan.semanas.length ? el("small", { className: "suave leyenda-plan" },
        el("i", { className: "muestra-previsto", ariaHidden: "true" }), " previsto · ",
        el("i", { className: "muestra-hecho", ariaHidden: "true" }), " hecho") : null));
  if (!plan.semanas.length) {
    caja.append(el("p", { className: "suave", textContent: "Este plan no tiene semanas." }));
    return caja;
  }
  const lista = el("ul", { id: "plan-semanas", className: "lista-semanas" }, ...filasSemanas(plan));
  caja.append(graficaSemanas(plan.semanas), lista);
  if (plan.semanas.length > CERCANAS) {
    caja.append(el("button", { type: "button", className: "ver-semanas-plan",
      textContent: todasLasSemanas ? "Ver menos semanas" : `Ver las ${plan.semanas.length} semanas`,
      onclick: () => { todasLasSemanas = !todasLasSemanas; pintarPlan(ultimo); } }));
  }
  return caja;
}

// -- one week ------------------------------------------------------------------------------------------------------

function cabecera(titulo, alVolver) {
  return el("div", { className: "plan-cabecera" },
    el("button", { type: "button", className: "flecha", ariaLabel: "Volver al plan", textContent: "‹", onclick: alVolver }),
    el("h2", { textContent: titulo }));
}

const volverAlPlan = () => { aviso(""); diasAbiertos.clear(); ver("vista"); }; // unit 175: the week again, folded

async function abrirSemana(n) {
  const id = ultimo?.plan?.id;
  const mia = ++peticion;
  const { ok, datos } = await api(`/api/plan/semana/${n}${id ? `?id=${id}` : ""}`);
  if (mia !== peticion) return;
  if (!ok) { aviso(datos.error ?? "No he podido cargar esa semana."); return; }
  aviso("");
  if (semanaVista !== n) diasAbiertos.clear(); // unit 175: another week opens with its days folded
  semanaVista = n;
  pintarSemana(datos);
  ver("semana");
}

// what was done, in the day unfolded: «✓ Rodaje · 6,7 km · 40' · 5:58 · FC 140», tapping it folds or unfolds its laps.
// Unit 175 (R-478 changed, R-548): never «fuera del plan». {nodos, vueltas: opens its laps (null for strength)}
function lineaHecha(a, dia) {
  const datos = [a.distancia_m ? (a.distancia_m >= 1000 ? km(a.distancia_m / 1000) : `${enteras.format(a.distancia_m)} m`) : null,
    a.segundos ? hm(a.segundos) : null, a.ritmo_s_km ? mmss(a.ritmo_s_km) : null,
    a.pulso_medio ? `FC ${enteras.format(Math.round(a.pulso_medio))}` : null].filter(Boolean);
  const boton = el("button", { type: "button", className: "hecha", ariaExpanded: "false" },
    el("span", { textContent: `✓ ${[a.nombre, ...datos].join(" · ")}` }), el("span", { className: "chev", textContent: "›" }));
  const detalle = el("div", { className: "detalle-sesion", hidden: true });
  if (a.deporte === "Fuerza") { // unit 162 (R5): its session of strength, not laps
    boton.addEventListener("click", () => irAFuerza(dia, a.actividad_id));
    return { nodos: [boton], vueltas: null };
  }
  boton.addEventListener("click", () => alternarDetalle(a.actividad_id, boton, detalle));
  // unit 175 (R-549): «Analizar entreno ›», the analysis of that activity as Fitness › Forma opens it
  const analizar = el("a", { className: "analizar-entreno", href: `#fitness/semanas/${lunesDe(dia)}/${encodeURIComponent(a.actividad_id)}`,
    textContent: "Analizar entreno ›" });
  return { nodos: [boton, detalle, analizar], vueltas: () => { if (detalle.hidden) alternarDetalle(a.actividad_id, boton, detalle); } };
}

// the Monday of the week of `iso` (the address of «Tus semanas» of Fitness)
const lunesDe = (iso) => masDias(iso, -((fecha(iso).getUTCDay() + 6) % 7));

// unit 130 (R-405, R-406): the strip of colours, one stretch per block as long as it lasts, and the blocks with their
// repetitions grouped (in bold); a block without pace nor zone is grey
function tira(lect) {
  if (!lect?.tira.length) return null;
  return el("div", { className: "tira", ariaHidden: "true" },
    ...lect.tira.map((t) => el("span", { className: t.zona ?? "sin", style: `flex-grow:${Math.max(1, t.s)}` })));
}

function bloques(s, lect) {
  const partes = lect?.partes ?? s.bloques.map((b) => ({ texto: b, grupo: false }));
  if (!partes.length) return null;
  return el("ul", { className: "bloques" },
    ...partes.map((p) => el("li", {}, p.grupo ? el("strong", { textContent: p.texto }) : p.texto)));
}

// -- unit 175 (R-548): the line of a day ------------------------------------------------------------------------------
// The short name of a session is the rule of Hoy (G-92, `plan/nombre_corto.py`: its sport, the one saved or read from
// its title as the calendar reads it; series; long by its minutes or its word; the race day), said in Spanish as the
// plan is written: Descanso, Natación, Gimnasio, Bici / Series bici / Bici larga, Carrera / Series / Tirada / Rodaje.

// lowercase without accents, «×» as «x» and the primes as «'» (`_texto` of `plan/nombre_corto.py`)
const plano = (t) => String(t ?? "").replace(/×/g, "x").replace(/″/g, "''").replace(/[′’]/g, "'")
  .normalize("NFKD").replace(/[^\x00-\x7f]/g, "").toLowerCase();
const DEPORTE_DEL_TITULO = [[/\b(bici|rodillo|ciclismo|btt|mtb|carretera en bici)\b/, "bici"],
  [/\b(natacion|nadar|piscina|aguas abiertas|crol)\b/, "natacion"], [/\b(fuerza|gimnasio|gym|pesas)\b/, "gimnasio"]];
const SERIES = /\d+\s*x\s*\d|\b(rectas?|fartlek|umbral|series?)\b/;

// the sport of a session (`hoy._deporte_sesion`): its type (unit 171) or its title; null for a rest day
function deporteSesion(s) {
  if (s.tipo === "descanso") return null;
  if (s.tipo) return s.tipo;
  const titulo = plano(s.titulo);
  if (/\bdescanso\b/.test(titulo)) return null;
  return DEPORTE_DEL_TITULO.find(([patron]) => patron.test(titulo))?.[1] ?? "carrera";
}

// «1 h 40» → 100, «65 min» → 65, «60′» → 60 (`minutos_del_titulo`); null without a duration
function minutosDelTitulo(titulo) {
  const t = plano(titulo);
  const h = /(?<![x\d])(\d+)\s*h\s*(\d{1,2})?\b/.exec(t);
  if (h) return Number(h[1]) * 60 + Number(h[2] ?? 0);
  const m = /(?<![x\d.,:])(\d+)\s*(?:min\b|')/.exec(t);
  return m ? Number(m[1]) : null;
}

function nombreCorto(s, lect, diaDeCarrera) {
  const deporte = deporteSesion(s);
  if (deporte === null) return "Descanso";
  if (deporte === "natacion") return "Natación";
  if (deporte === "gimnasio") return "Gimnasio";
  const titulo = plano(s.titulo);
  const todo = [titulo, ...s.bloques.map(plano)].join(" ");
  const duracion = minutosSesion(s, lect) ?? 0;
  const series = SERIES.test(todo);
  if (deporte === "bici") {
    if (series) return "Series bici";
    return duracion >= 120 || /\blarga\b/.test(titulo) ? "Bici larga" : "Bici";
  }
  if (diaDeCarrera) return "Carrera";
  if (series) return "Series";
  return duracion >= 75 || /\btirada\b/.test(titulo) ? "Tirada" : "Rodaje";
}

// the minutes of a session: the estimate of its blocks (its strip), else the ones of its title (`nombre_en_hoy`)
function minutosSesion(s, lect) {
  const segundos = (lect?.tira ?? []).reduce((t, x) => t + x.s, 0);
  return segundos ? Math.round(segundos / 60) : minutosDelTitulo(s.titulo);
}

// the zone that lasts most in the strip («Z2»; a recovery or a block without zone is no zone)
function zonaDominante(lect) {
  const por = {};
  for (const t of lect?.tira ?? []) if (/^z\d$/.test(t.zona ?? "")) por[t.zona] = (por[t.zona] ?? 0) + t.s;
  const [zona] = Object.entries(por).sort((a, b) => b[1] - a[1])[0] ?? [];
  return zona ? zona.toUpperCase() : null;
}

// the pace of the first block with one: «5:45-6:15», «3:55»
function ritmoSesion(s) {
  for (const b of s.bloques) {
    const m = /(?<![\d:])(\d{1,2}:\d{2})(?:\s*[-–]\s*(\d{1,2}:\d{2}))?(?![\d:])/.exec(String(b));
    if (m) return m[2] ? `${m[1]}-${m[2]}` : m[1];
  }
  return null;
}

// «Rodaje Z2 · 5:45-6:15»; without zone nor pace, its minutes when it has them («Gimnasio ~45′»); with its hour first
function textoSesion(s, lect, diaDeCarrera) {
  const nombre = nombreCorto(s, lect, diaDeCarrera);
  const zona = nombre === "Descanso" ? null : zonaDominante(lect);
  const ritmo = nombre === "Descanso" ? null : ritmoSesion(s);
  const minutos = nombre !== "Descanso" && !zona && !ritmo ? minutosSesion(s, lect) : null;
  const cabeza = [s.hora, `${nombre}${zona ? ` ${zona}` : ""}${minutos ? ` ~${minutos}′` : ""}`].filter(Boolean);
  return [...cabeza, ritmo].filter(Boolean).join(" · ");
}

// one piece of the line: its text and, done, its ✓ glued to it (a no-break space: never alone in another line, R8)
function piezaLinea(texto, hecha) {
  const pieza = el("span", { className: "pieza-dia" }, texto);
  if (hecha) pieza.append(" ", el("span", { className: "marca-hecha", textContent: "✓", title: "Hecho" }));
  return pieza;
}

// the pieces of a day: each session (✓ done, also changed; nothing not done), then what was done without a session of
// its sport («Bici 1h14 ✓»); «Descanso» when there is nothing
function piezasDia(d) {
  const lecturas = d.lectura ?? [];
  const carrera = (ultimo?.plan?.carreras ?? []).some((c) => c.fecha === d.fecha);
  const piezas = d.sesiones.map((s, i) => piezaLinea(textoSesion(s, lecturas[i], carrera), ["hecha", "cambiada"].includes(s.estado)));
  for (const a of d.actividades.filter((x) => x.fuera_del_plan)) {
    piezas.push(piezaLinea([a.deporte, a.segundos ? hm(a.segundos) : null].filter(Boolean).join(" "), true));
  }
  if (!piezas.length) piezas.push(piezaLinea("Descanso", false));
  return piezas.flatMap((p, i) => (i ? [el("span", { className: "sep-dia", textContent: " · " }), p] : [p]));
}

// the note of «No la hice» (unit 159), inside the day: never «✗ no hecha» nor struck through (R-478 changed)
const notaNoHecha = (s) => (s.marcada && s.nota ? el("p", { className: "nota-dia", textContent: `📝 ${s.nota}` }) : null);

function filaDia(d) {
  const dia = fecha(d.fecha);
  const nombre = DIAS[dia.getUTCDay()];
  const varias = d.sesiones.length > 1; // unit 048: one row per session, each with its blocks and its watch
  const reloj = d.reloj ?? [];
  const lecturas = d.lectura ?? [];
  const esHoy = d.fecha === ultimo?.hoy;
  const carrera = (ultimo?.plan?.carreras ?? []).some((c) => c.fecha === d.fecha);
  // unit 175 (R-548): the line, a button that unfolds the day (R5: everything else is in its body)
  const linea = el("button", { type: "button", className: "linea-dia" },
    el("span", { className: "fecha-linea", textContent: `${nombre} ${dia.getUTCDate()}` }),
    el("span", { className: "sep-dia", textContent: " · " }),
    el("span", { className: "texto-linea" }, ...piezasDia(d))); // its «›», drawn by the styles
  linea.setAttribute("aria-expanded", "false");
  if (esHoy) linea.setAttribute("aria-current", "date");
  const cuerpo = el("div", { className: "cuerpo-dia", hidden: true });
  const debajo = el("div", { className: "debajo-dia" }); // the forms, the width of the card
  const items = [];
  const vueltas = [];
  if (varias) {
    cuerpo.append(el("ul", { className: "sesiones-dia" }, ...d.sesiones.map((s, i) => {
      const fila = el("li", { className: "sesion-plan" });
      const acciones = reloj[i] ? accionesSesion(d, s, reloj[i]) : null;
      const relojCaja = reloj[i] ? filaReloj(d, reloj[i]) : null;
      fila.append(...[
        el("div", { className: "cab-sesion" }, el("span", { className: "titulo-sesion", textContent: textoSesion(s, lecturas[i], carrera) }),
          acciones ? menuAcciones(`Acciones de ${s.titulo}`, acciones.items(relojCaja)) : null),
        tira(lecturas[i]), bloques(s, lecturas[i]), notaNoHecha(s),
        relojCaja?.childElementCount ? el("div", { className: "estados-dia" }, relojCaja) : null,
        acciones?.caja].filter(Boolean));
      return fila;
    })));
  } else if (d.sesiones.length) {
    const s = d.sesiones[0];
    const relojCaja = reloj[0] ? filaReloj(d, reloj[0]) : null;
    cuerpo.append(...[tira(lecturas[0]), bloques(s, lecturas[0]), notaNoHecha(s)].filter(Boolean));
    if (relojCaja?.childElementCount) cuerpo.append(el("div", { className: "estados-dia" }, relojCaja));
    if (reloj[0]) {
      const acciones = accionesSesion(d, s, reloj[0]);
      items.push(...acciones.items(relojCaja));
      debajo.append(acciones.caja);
    }
  }
  const propios = (d.eventos ?? []).map((e) => filaEvento(d, e)); // unit 132: a row more of the day, by hour
  if (propios.length) {
    cuerpo.append(el("ul", { className: "sesiones-dia eventos-dia" }, ...propios.map((p) => p.fila)));
    debajo.append(...propios.map((p) => p.formulario));
  }
  for (const a of d.actividades) {
    const hecha = lineaHecha(a, d.fecha);
    cuerpo.append(...hecha.nodos);
    if (hecha.vueltas) vueltas.push(hecha.vueltas);
  }
  for (const n of d.notas ?? []) cuerpo.append(el("p", { className: "nota-dia", textContent: `📝 ${n}` }));
  if (diaQueViene(d)) {
    const anadir = anadirSesion(d);
    items.push(anadir.item);
    debajo.append(anadir.formulario);
    const evento = formEvento(d);
    items.push({ texto: "Añadir evento", clase: "anadir-evento", alHacer: () => alternar(evento.formulario) });
    debajo.append(evento.formulario);
  }
  if (items.length) cuerpo.append(el("div", { className: "acciones-dia" }, menuAcciones(`Acciones del ${DIAS_LARGOS[dia.getUTCDay()]}`, items)));
  if (debajo.childElementCount) cuerpo.append(debajo);
  if (!cuerpo.childElementCount) cuerpo.append(el("small", { className: "suave", textContent: "Nada previsto ni hecho este día." }));
  const desplegar = (abierto) => {
    cuerpo.hidden = !abierto;
    linea.setAttribute("aria-expanded", String(abierto));
    if (abierto) { diasAbiertos.add(d.fecha); for (const abrir of vueltas.splice(0)) abrir(); } // R-549: its laps, at once
    else diasAbiertos.delete(d.fecha);
  };
  linea.addEventListener("click", () => desplegar(cuerpo.hidden));
  if (diasAbiertos.has(d.fecha)) desplegar(true);
  const nodo = el("li", { className: `dia-plan ${d.estado}${esHoy ? " es-hoy" : ""}` }, linea, cuerpo);
  nodo.dataset.fecha = d.fecha; // unit 160: Hoy's «Semana del plan» brings that day into sight
  return nodo;
}

// -- unit 067: sessions and the week by hand -----------------------------------------------------------------------

const diaQueViene = (d) => !ultimo?.hoy || d.fecha >= ultimo.hoy; // today or a day to come: it can be changed

// POST `ruta` and, ok, repaint the plan and the week `n` (by default the one seen; null: back to the plan)
async function enSemana(ruta, cuerpo, error, boton, n = undefined) {
  if (boton) boton.disabled = true;
  const { ok, datos } = await api(ruta, cuerpo);
  if (boton) boton.disabled = false;
  if (!ok) { error.hidden = false; error.textContent = datos.error ?? "No he podido guardarlo."; return; }
  pintarPlan(datos);
  const destino = n === undefined ? semanaVista : n;
  if (destino === null) { volverAlPlan(); } else { await abrirSemana(destino); }
  const dicho = [datos.aviso, datos.previsto].filter(Boolean).join(" · "); // unit 159: `previsto` of «Quitar»
  if (dicho) aviso(dicho);
}

// unit 076: «20:00 · Rodaje» when the session has its hour; the title alone without one
const conHora = (s) => (s.hora ? `${s.hora} · ${s.titulo}` : s.titulo);

// unit 171 (R-521, G-98): the type of a session, «según el título» (empty) or one of the five
const TIPOS_SESION = [["", "según el título"], ["descanso", "descanso"], ["gimnasio", "gimnasio"], ["bici", "bici"],
  ["natacion", "natación"], ["carrera", "carrera"]];

// the selector «Tipo» with `tipo` chosen (the one the session has saved; empty: según el título): [select, its label]
function campoTipo(tipo = "") {
  const lista = el("select", { name: "sesion-tipo" },
    ...TIPOS_SESION.map(([valor, texto]) => el("option", { value: valor, textContent: texto, selected: valor === (tipo ?? "") })));
  lista.value = tipo ?? "";
  return [lista, el("label", {}, el("small", { className: "suave", textContent: "Tipo" }), lista)];
}

// title, blocks and hour of a session: [title input, blocks textarea, their labels, hour input, its label]
function camposSesion(titulo = "", bloquesSesion = [], hora = "") {
  const [entrada, lTitulo] = campo("Título", { type: "text", required: true, value: titulo, name: "sesion-titulo", placeholder: "Rodaje" });
  const texto = el("textarea", { rows: 3, name: "sesion-bloques", value: bloquesSesion.join("\n"), placeholder: "45' a 5:30" });
  texto.value = bloquesSesion.join("\n");
  const lBloques = el("label", {}, el("small", { className: "suave", textContent: "Bloques (uno por línea)" }), texto);
  // a text, not type=time: what is typed reaches the server, which says how it goes («25:00» is not saved)
  const [enHora, lHora] = campo("Hora (opcional, HH:MM)", { type: "text", value: hora ?? "", name: "sesion-hora",
    placeholder: "20:00", inputMode: "numeric", autocomplete: "off" });
  return [entrada, texto, lTitulo, lBloques, enHora, lHora];
}

// «Añadir sesión» of a day of today or to come: {item of «⋯», its form}
function anadirSesion(d) {
  const [titulo, bloquesSesion, lTitulo, lBloques, hora, lHora] = camposSesion();
  const [tipo, lTipo] = campoTipo();
  const error = cajaError();
  const guardar = el("button", { type: "submit", className: "principal", textContent: "Guardar sesión" });
  const formulario = el("form", { className: "cerrar-incid form-anadir-sesion", hidden: true },
    el("strong", { textContent: `Nueva sesión el ${diaMes(d.fecha)}` }), lTitulo, lTipo, lBloques, lHora, error, guardar);
  formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enSemana("/api/plan/sesion/anadir", { id: ultimo.plan.id, fecha: d.fecha, titulo: titulo.value, bloques: bloquesSesion.value,
      hora: hora.value, tipo: tipo.value }, error, guardar);
  });
  return { item: { texto: "Añadir sesión", clase: "anadir-sesion", alHacer: () => alternar(formulario) }, formulario };
}

// -- unit 132: the own events of a day ---------------------------------------------------------------------------

const horasEvento = (e) => (e.inicio && e.fin ? `${e.inicio}–${e.fin}` : "Todo el día");

// the form of an event: new on day `d` (`e` null) or that one, to change or remove; {formulario}
function formEvento(d, e = null) {
  const [titulo, lTitulo] = campo("Título", { type: "text", required: true, value: e?.titulo ?? "", name: "evento-titulo",
    placeholder: "Bus al aeropuerto" });
  const [dia, lDia] = campo("Día", { type: "date", required: true, value: d.fecha, name: "evento-dia" });
  const todo = el("input", { type: "checkbox", name: "evento-todo", checked: Boolean(e) && !e.inicio });
  const lTodo = el("label", { className: "evento-todo" }, todo, " Todo el día");
  Object.assign(lTodo.style, { display: "flex", alignItems: "center", justifyContent: "flex-start", gap: "10px", minHeight: "44px" });
  // the inputs of a form are the width of the card: a checkbox, its own size
  Object.assign(todo.style, { flex: "0 0 auto", width: "22px", height: "22px", minHeight: "0", margin: "0", padding: "0" });
  // texts, not type=time: what is typed reaches the server, which says how it goes (as the hour of a session)
  const [inicio, lInicio] = campo("Inicio (HH:MM)", { type: "text", value: e?.inicio ?? "", name: "evento-inicio",
    placeholder: "13:00", inputMode: "numeric", autocomplete: "off" });
  const [fin, lFin] = campo("Fin (HH:MM)", { type: "text", value: e?.fin ?? "", name: "evento-fin",
    placeholder: "14:30", inputMode: "numeric", autocomplete: "off" });
  const horas = el("div", { className: "horas-evento" }, lInicio, lFin);
  Object.assign(horas.style, { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" });
  const verHoras = () => { horas.style.display = todo.checked ? "none" : "grid"; }; // an inline display beats [hidden]
  todo.addEventListener("change", verHoras);
  verHoras();
  const [nota, lNota] = campo("Nota (opcional)", { type: "text", value: e?.nota ?? "", name: "evento-nota",
    placeholder: "asiento 12A" });
  const carreras = ultimo?.plan?.carreras ?? [];
  const carrera = el("select", { name: "evento-carrera" }, el("option", { value: "", textContent: "Ninguna" }),
    ...carreras.map((c) => el("option", { value: c.nombre, textContent: c.nombre, selected: c.nombre === e?.carrera })));
  const lCarrera = el("label", {}, el("small", { className: "suave", textContent: "Carrera (opcional)" }), carrera);
  const error = cajaError();
  const guardar = el("button", { type: "submit", className: "principal", textContent: e ? "Guardar evento" : "Añadir evento" });
  const quitar = e ? el("button", { type: "button", className: "enlace-boton quitar-evento", textContent: "Quitar evento" }) : null;
  const formulario = el("form", { className: `cerrar-incid form-evento${e ? " form-cambiar-evento" : " form-anadir-evento"}`, hidden: true },
    el("strong", { textContent: e ? `Evento «${e.titulo}»` : `Nuevo evento el ${diaMes(d.fecha)}` }),
    lTitulo, e ? lDia : null, lTodo, horas, lNota, carreras.length ? lCarrera : null, error,
    e ? filaAcciones(guardar, quitar) : guardar);
  formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    const cuerpo = { id: ultimo.plan.id, fecha: e ? dia.value : d.fecha, titulo: titulo.value,
      inicio: todo.checked ? "" : inicio.value, fin: todo.checked ? "" : fin.value, nota: nota.value, carrera: carrera.value };
    if (e) cuerpo.evento = e.id;
    enSemana(e ? "/api/plan/evento/cambiar" : "/api/plan/evento/anadir", cuerpo, error, guardar);
  });
  quitar?.addEventListener("click", () => {
    if (window.confirm(`¿Quitar «${e.titulo}» del ${DIAS[fecha(d.fecha).getUTCDay()]} ${diaMes(d.fecha)}? También se borra de tu calendario.`)) {
      enSemana("/api/plan/evento/quitar", { id: ultimo.plan.id, evento: e.id }, error, quitar);
    }
  });
  return { formulario };
}

// one event in the card of its day: its hours and title (tapping it opens its form), its note and race; {fila, formulario}
function filaEvento(d, e) {
  const { formulario } = formEvento(d, e);
  const boton = el("button", { type: "button", className: "evento-dia", textContent: `📅 ${horasEvento(e)} · ${e.titulo}` });
  Object.assign(boton.style, { minHeight: "44px", padding: "0", border: "0", background: "transparent", color: "inherit",
    font: "inherit", fontWeight: "600", textAlign: "left", overflowWrap: "anywhere", cursor: "pointer" });
  boton.setAttribute("aria-expanded", "false");
  boton.addEventListener("click", () => {
    alternar(formulario);
    boton.setAttribute("aria-expanded", String(!formulario.hidden));
  });
  const extra = [e.nota, e.carrera ? `Carrera: ${e.carrera}` : null].filter(Boolean).join(" · ");
  const fila = el("li", { className: "sesion-plan evento-plan" }, boton,
    extra ? el("small", { className: "suave", textContent: extra }) : null);
  return { fila, formulario };
}

// «Mover», «Editar», «Mandar al Garmin» and «Borrar» of a session (a day that is over: «Mover», to today or a day to
// come, and, unit 159, «No la hice» / «Deshacer no hecha» and «Quitar»): {items(relojCaja) of «⋯», caja with their forms and error}. No empty child: never a «null» (R-406).
function accionesSesion(d, s, r) {
  const error = cajaError();
  const viene = diaQueViene(d);
  let formCambiar = null;
  if (viene) {
    const [titulo, bloquesSesion, lTitulo, lBloques, hora, lHora] = camposSesion(s.titulo, s.bloques, s.hora);
    const [tipo, lTipo] = campoTipo(s.tipo);
    const guardar = el("button", { type: "submit", className: "principal", textContent: "Guardar cambios" });
    formCambiar = el("form", { className: "cerrar-incid form-cambiar-sesion", hidden: true },
      el("strong", { textContent: `Editar «${s.titulo}»` }), lTitulo, lTipo, lBloques, lHora, guardar);
    formCambiar.addEventListener("submit", (evento) => {
      evento.preventDefault();
      enSemana("/api/plan/sesion/cambiar", { sesion: r.id, titulo: titulo.value, bloques: bloquesSesion.value, hora: hora.value,
        tipo: tipo.value }, error, guardar);
    });
  }
  const [dia, lDia] = campo("Nuevo día", { type: "date", required: true, name: "sesion-dia", value: viene ? d.fecha : (ultimo?.hoy ?? ""),
    min: ultimo?.hoy ?? "" });
  const mover = el("button", { type: "submit", className: "principal", textContent: "Mover" });
  const formMover = el("form", { className: "cerrar-incid form-mover-sesion", hidden: true },
    el("strong", { textContent: `Mover «${s.titulo}»` }), lDia, mover);
  formMover.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enSemana("/api/plan/sesion/mover", { sesion: r.id, fecha: dia.value }, error, mover);
  });
  const borrar = () => {
    const garmin = r.estado ? " También se quita de tu Garmin." : "";
    if (window.confirm(`¿Borrar «${s.titulo}» del ${DIAS[fecha(d.fecha).getUTCDay()]} ${diaMes(d.fecha)}?${garmin}`)) {
      enSemana("/api/plan/sesion/borrar", { sesion: r.id }, error, null);
    }
  };
  // unit 159 (R-479, R-480): a session of a day that is over can be marked «no hecha» (with a note) or removed
  let formNoHecha = null;
  if (!viene) {
    const [nota, lNota] = campo("Nota (opcional)", { type: "text", name: "sesion-nota", placeholder: "resfriado" });
    const guardarNo = el("button", { type: "submit", className: "principal", textContent: "No la hice" });
    formNoHecha = el("form", { className: "cerrar-incid form-no-hecha", hidden: true },
      el("strong", { textContent: `«${s.titulo}»: no la hice` }), lNota, guardarNo);
    formNoHecha.addEventListener("submit", (evento) => {
      evento.preventDefault();
      enSemana("/api/plan/sesion/no_hecha", { sesion: r.id, nota: nota.value }, error, guardarNo);
    });
  }
  const deshacer = () => enSemana("/api/plan/sesion/no_hecha", { sesion: r.id, deshacer: true }, error, null);
  const quitarPasada = () => {
    const garmin = r.estado ? " También se quita de tu Garmin." : "";
    if (window.confirm(`¿Quitar «${s.titulo}» del ${DIAS[fecha(d.fecha).getUTCDay()]} ${diaMes(d.fecha)}? Deja de contar en lo previsto de la semana.${garmin}`)) {
      enSemana("/api/plan/sesion/quitar_pasada", { sesion: r.id }, error, null);
    }
  };
  const alGarmin = r.estado !== "al_dia" && (d.estado === "hoy" || d.estado === "pendiente");
  const items = (relojCaja) => [
    { texto: "Mover", clase: "mover-sesion", alHacer: () => alternar(formMover, formCambiar, formNoHecha) },
    viene ? { texto: "Editar", clase: "cambiar-sesion", alHacer: () => alternar(formCambiar, formMover) } : null,
    alGarmin && relojCaja ? { texto: "Mandar al Garmin", clase: "mandar-sesion",
      alHacer: () => pedirTarjeta(r.id, relojCaja, relojCaja.querySelector(".mandar-garmin")) } : null,
    viene ? { texto: "Borrar", clase: "borrar-sesion", peligro: true, alHacer: borrar } : null,
    !viene && !s.marcada ? { texto: "No la hice", clase: "no-hecha-sesion", alHacer: () => alternar(formNoHecha, formMover) } : null,
    !viene && s.marcada ? { texto: "Deshacer no hecha", clase: "deshacer-no-hecha", alHacer: deshacer } : null,
    !viene ? { texto: "Quitar", clase: "quitar-sesion", peligro: true, alHacer: quitarPasada } : null,
  ];
  const caja = el("div", { className: "acciones-sesion" }, ...[formCambiar, formMover, formNoHecha, error].filter(Boolean));
  return { items, caja };
}

// «Cambiar semana» (number, dates, planned time, km, key sessions) and «Borrar semana» of the week seen:
// {items of «⋯», caja with its form and error}
function gestionSemana(s) {
  const plan = ultimo.plan;
  const [n, lN] = campo("Número", { type: "number", min: 1, required: true, value: String(s.n), name: "semana-n" });
  const [desde, lDesde] = campo("Desde", { type: "date", required: true, value: s.desde, name: "semana-desde" });
  const [hasta, lHasta] = campo("Hasta", { type: "date", required: true, value: s.hasta, name: "semana-hasta" });
  const [previsto, lPrevisto] = campo("Previsto (h:mm)", { type: "text", value: hmm(s.previsto_s), name: "semana-previsto", placeholder: "4:30" });
  const [kmSemana, lKm] = campoKm(kmCampo(s.previsto_km));
  const [clave, lClave] = campo("Sesiones clave", { type: "text", value: s.clave ?? "", name: "semana-clave" });
  const error = cajaError();
  const guardar = el("button", { type: "submit", className: "principal", textContent: "Guardar semana" });
  const formulario = el("form", { id: "plan-cambiar-semana-form", className: "tarjeta cerrar-incid", hidden: true },
    el("strong", { textContent: "Cambiar semana" }), lN, lDesde, lHasta, lPrevisto, lKm, lClave, guardar);
  formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enSemana("/api/plan/semana/cambiar", { id: plan.id, semana: s.n, n: Number(n.value), desde: desde.value,
      hasta: hasta.value, previsto: previsto.value, km: kmSemana.value, clave: clave.value }, error, guardar,
      Number(n.value));
  });
  const borrar = () => {
    const sesiones = s.dias.reduce((total, d) => total + d.sesiones.length, 0);
    const con = sesiones ? ` Se van ${plural(sesiones, "sesión", "sesiones")} con ella.` : "";
    if (window.confirm(`¿Borrar la semana ${s.n} del plan «${plan.nombre}»?${con}`)) {
      enSemana("/api/plan/semana/borrar", { id: plan.id, semana: s.n }, error, null, null);
    }
  };
  return {
    items: [{ texto: "Cambiar semana", id: "plan-cambiar-semana", alHacer: () => alternar(formulario) },
      { texto: "Borrar semana", id: "plan-borrar-semana", peligro: true, alHacer: borrar }],
    caja: el("div", { className: "gestion-semana" }, formulario, error),
  };
}

// -- unit 042: the session to the watch -------------------------------------------------------------------------

function filaReloj(d, r) {
  const caja = el("div", { className: "reloj-sesion" });
  const fila = el("div", { className: "fila-reloj" });
  if (r.estado === "al_dia") fila.append(el("span", { className: "en-garmin", textContent: "⌚ en tu Garmin" }));
  if (r.estado === "cambiada") fila.append(el("span", { className: "garmin-cambiada", textContent: "⚠ Cambiada tras mandarla a tu Garmin" }));
  // unit 061: what the last pass with Garmin could not do on its own («Ya no está en tu Garmin», several that day)
  if (r.aviso) fila.append(el("span", { className: "garmin-cambiada garmin-aviso", textContent: `⚠️ ${r.aviso}` }));
  if (r.estado !== "al_dia" && (d.estado === "hoy" || d.estado === "pendiente")) {
    const boton = el("button", { type: "button", className: "enlace-boton mandar-garmin", textContent: "Mandar a mi Garmin" });
    boton.addEventListener("click", () => pedirTarjeta(r.id, caja, boton));
    fila.append(boton);
  }
  if (fila.childElementCount) caja.append(fila);
  return caja;
}

async function pedirTarjeta(id, caja, boton) {
  if (boton) boton.disabled = true;
  const { ok, datos } = await api(`/api/plan/sesion/${id}/garmin`, {});
  if (boton) boton.disabled = false;
  caja.querySelector(".tarjeta-reloj, .aviso")?.remove();
  if (!ok) { caja.append(el("p", { className: "aviso", textContent: datos.error ?? "No he podido preparar la tarjeta." })); return; }
  caja.append(tarjetaReloj(id, datos.tarjeta, caja));
}

function tarjetaReloj(id, t, caja, nota = null, fallo = null, fichero = true) {
  const confirmar = el("button", { type: "button", className: "principal", textContent: "Confirmar" });
  const descartar = el("button", { type: "button", textContent: "Descartar" });
  const poner = (...args) => tarjeta.replaceWith(tarjetaReloj(id, ...args));
  confirmar.addEventListener("click", async () => {
    confirmar.disabled = descartar.disabled = true;
    const { ok, estado, datos } = await api(`/api/plan/sesion/${id}/garmin/confirmar`, { tarjeta: t });
    if (ok) { if (semanaVista !== null) abrirSemana(semanaVista); return; }
    if (estado === 409 && datos.tarjeta) { poner(datos.tarjeta, caja, datos.error); return; }
    poner(t, caja, null, datos.error ?? "No ha llegado a tu Garmin.", datos.fichero !== false);
  });
  descartar.addEventListener("click", async () => {
    confirmar.disabled = descartar.disabled = true;
    await api(`/api/plan/sesion/${id}/garmin/descartar`, { tarjeta: t });
    tarjeta.remove();
  });
  const tarjeta = el("article", { className: `tarjeta tarjeta-cambio tarjeta-reloj${fallo ? " con-error" : ""}` },
    nota ? el("p", { className: "aviso", role: "status", textContent: nota }) : null,
    el("p", { className: "voy", textContent: t.texto }),
    t.donde ? el("p", { className: "suave", textContent: t.donde }) : null,
    el("ul", { className: "lineas" }, ...t.lineas.map((l) => el("li", { textContent: l }))),
    ...t.avisos.map((a) => el("p", { className: "suave aviso-cambio", textContent: a.charAt(0).toUpperCase() + a.slice(1) })),
    fallo ? el("p", { className: "aviso", role: "alert", textContent: fallo }) : null,
    // unit 172 (R7): the file is only for a run; a bike says why in `fallo`, with its blocks
    fallo && fichero ? el("a", { className: "bajar-fit", href: `/api/plan/sesion/${id}.fit`, download: "", textContent: "Bajar fichero" }) : null,
    el("div", { className: "acciones" }, confirmar, descartar));
  return tarjeta;
}

function pintarSemana(s) {
  cerrarMenu();
  const gestion = gestionSemana(s);
  const plan = ultimo?.plan;
  $("plan-semana").replaceChildren(...[
    el("div", { className: "cab-semana" },
      el("button", { type: "button", className: "flecha", ariaLabel: "Volver al plan", textContent: "‹", onclick: volverAlPlan }),
      el("div", { className: "titulo-semana" },
        el("span", { className: "eb", textContent: [`Semana ${s.n}`, plan?.nombre, s.fase].filter(Boolean).join(" · ") }),
        el("h2", { textContent: rangoLargo(s.desde, s.hasta) })),
      menuAcciones("Acciones de la semana", gestion.items)),
    gestion.caja,
    el("ul", { className: "dias-plan" }, ...s.dias.map(filaDia)), // unit 175 (R-547): the seven lines, nothing above
  ].filter(Boolean));
  pintarFuerza(s);
}

// -- unit 162 (R-475, R5 · C-596): what was done in the gym, under the sessions of each day --------------------------

// the week stays the address of «‹»: back from the session of strength, this week again with that day in sight
function irAFuerza(dia, actividad) {
  history.replaceState(null, "", `#fitness/plan/${dia}`);
  abrirFuerza(dia, actividad);
}

// «Lo hecho: Sentadilla 4 × 8 · 60 kg» (the skipped struck through), or «Apuntar lo hecho ›» on a day gone (or today)
// with gym in the plan and nothing written down; one call per week painted
async function pintarFuerza(s) {
  const n = semanaVista;
  const { ok, datos } = await api(`/api/fuerza/dias?desde=${s.desde}&hasta=${s.hasta}`);
  if (!ok || semanaVista !== n) return;
  for (const [dia, f] of Object.entries(datos.dias)) {
    const cuerpo = $("plan-semana").querySelector(`.dia-plan[data-fecha="${dia}"] .cuerpo-dia`);
    if (!cuerpo) continue;
    cuerpo.querySelector(".fuerza-plan")?.remove();
    let nodo = null;
    if (f.lineas.length) {
      nodo = el("button", { type: "button", className: "fuerza-plan fuerza-hecha" },
        el("span", { className: "lineas-fuerza" }, el("strong", { textContent: "Lo hecho:" }),
          ...f.lineas.map((l) => (l.no_hecho ? el("s", { textContent: l.texto }) : el("span", { textContent: l.texto })))),
        el("span", { className: "chev", textContent: "›" }));
    } else if (f.gimnasio && dia <= datos.hoy) {
      nodo = el("button", { type: "button", className: "fuerza-plan apuntar-fuerza", textContent: "Apuntar lo hecho ›" });
    }
    if (!nodo) continue;
    nodo.addEventListener("click", () => irAFuerza(dia, f.actividad));
    const hecha = cuerpo.querySelector(":scope > button.hecha");
    if (hecha) hecha.before(nodo);
    else cuerpo.append(nodo);
  }
}

async function alternarDetalle(id, boton, caja) {
  if (!caja.hidden) { caja.hidden = true; boton.setAttribute("aria-expanded", "false"); return; }
  boton.setAttribute("aria-expanded", "true");
  caja.hidden = false;
  caja.replaceChildren(el("p", { className: "suave", textContent: "Cargando las vueltas…" }));
  const { ok, datos } = await api(`/api/actividad/${encodeURIComponent(id)}`); // unit 107: Fitness's detail
  if (!ok) { caja.replaceChildren(el("p", { className: "aviso", textContent: datos.error ?? "No he podido cargarla." })); return; }
  pintarDetalle(caja, datos);
}

// Unit 107 (R-130): the laps of a done session are Fitness's (`filaVuelta`: the cadence of its sport, «rpm» on a ride,
// the stride and the climb), from the same GET /api/actividad/ID; above, the HR, cadence and climb of the activity.
function pintarDetalle(caja, d) {
  const a = d.actividad;
  const resumen = [a.pulso_medio ? `pulso medio ${enteras.format(Math.round(a.pulso_medio))}` : null,
    a.cadencia ? `cadencia ${enteras.format(a.cadencia)} ${a.cadencia_unidad}` : null,
    a.subida_m ? `subida +${enteras.format(a.subida_m)} m` : null].filter(Boolean).join(" · ");
  caja.replaceChildren(...[el("h3", { textContent: `Vueltas de ${a.nombre}` }),
    resumen ? el("p", { className: "suave", textContent: resumen }) : null,
    d.vueltas.length ? el("ol", { className: "vueltas" }, ...d.vueltas.map(filaVuelta))
      : el("p", { className: "suave", textContent: "Esta actividad no tiene vueltas." })].filter(Boolean));
}

// -- unit 044: Fitness › Plan › Incidencias --------------------------------------------------------------------------

function cajaIncidencias() {
  // its place lives next to the other views of the plan (index.html has the first three)
  if ($("plan-incidencias")) return;
  $("plan-semana").after(el("div", { id: "plan-incidencias", hidden: true }));
}

async function abrirIncidencias(id) {
  const mia = ++peticion;
  const { ok, datos } = await api(`/api/plan/incidencias${id ? `?id=${id}` : ""}`);
  if (mia !== peticion) return;
  if (!ok) { aviso(datos.error ?? "No he podido cargar tus incidencias."); return; }
  aviso("");
  pintarIncidencias(datos);
  ver("incidencias");
}

const mayusculaInicial = (t) => t.charAt(0).toUpperCase() + t.slice(1);

function cuandoIncidencia(i) {
  if (i.importada) return `DEL PLAN${i.desde ? ` · ${diaMes(i.desde)}` : ""}`; // unit 048: its state is not known
  if (i.estado === "abierta") return `ABIERTA · desde ${diaMes(i.desde)}`;
  if (i.desde && i.cerrada && i.cerrada !== i.desde) return `CERRADA · ${rango(i.desde, i.cerrada)}`;
  return `CERRADA${i.desde ? ` · ${diaMes(i.desde)}` : ""}`;
}

function filaIncidencia(i) {
  const nodo = el("li", { className: "incid" },
    el("span", { className: `estado ${i.importada ? "del-plan" : i.estado}`, textContent: cuandoIncidencia(i) }),
    el("strong", { textContent: mayusculaInicial(i.titulo) }),
    !i.importada && i.que_paso ? el("small", { textContent: mayusculaInicial(i.que_paso) }) : null,
    ...i.visitas.map((v) => el("small", { className: "visita", textContent: `${diaMes(v.fecha)} · ${mayusculaInicial(v.quien)}: ${v.que_dijo}` })));
  if (i.importada) return nodo; // from the .md: no lesson to show
  if (i.estado !== "abierta") {
    nodo.append(el("small", { className: "leccion", textContent: `Lección: ${i.leccion || "—"}` }));
    return nodo;
  }
  nodo.append(el("small", { textContent: "Mientras siga abierta, todo el equipo la tiene en cuenta." }));
  const abrir = el("button", { type: "button", textContent: "Cerrar con lección…" });
  const texto = el("textarea", { rows: 2, placeholder: "La lección que te llevas", ariaLabel: "Lección" });
  const cerrar = el("button", { type: "button", className: "principal", textContent: "Cerrar incidencia" });
  const error = el("p", { className: "aviso", role: "alert", hidden: true });
  const caja = el("div", { className: "cerrar-incid", hidden: true }, texto, error, cerrar);
  abrir.addEventListener("click", () => { abrir.hidden = true; caja.hidden = false; texto.focus(); });
  cerrar.addEventListener("click", async () => {
    cerrar.disabled = true;
    const { ok, datos } = await api(`/api/plan/incidencia/${i.id}/cerrar`, { leccion: texto.value });
    cerrar.disabled = false;
    if (!ok) { error.hidden = false; error.textContent = datos.error ?? "No he podido cerrarla."; return; }
    pintarIncidencias(datos);
  });
  nodo.append(abrir, caja);
  return nodo;
}

function pintarIncidencias(datos) {
  const lista = datos.incidencias;
  $("plan-incidencias").replaceChildren(
    cabecera("Incidencias", () => { volverAlPlan(); cargarPlan(); }),
    lista.length
      ? el("ul", { className: "tarjeta lista-plan incidencias" }, ...lista.map(filaIncidencia))
      : el("p", { className: "tarjeta suave", textContent: "No hay incidencias en tu plan. Si notas algo después de entrenar, díselo al coach y te propondrá abrir una." }),
    el("p", { className: "suave nota-plan", textContent: "Una incidencia se abre, y sus visitas se añaden, diciéndoselo al coach." }));
}
