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
const VEREDICTO = { bajo: "bajo", en_rango: "en rango", alto: "alto", bien: "bien" };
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
let semanaAbierta = false; // unit 168: the week alive open (closed on every load of the page)
let lunesActual = null; // unit 168: the Monday of this week (from /api/hoy)
let desplazamiento = 0; // unit 168: the week on screen, −1 · 0 · +1 from this one
let peticionSemana = 0; // unit 168: drops a late answer of another week
let toquesSemana = 0; // unit 168: taps on the week (open, close, ‹ ›): a late /api/hoy does not undo them

export function iniciarHoy(opciones) {
  ({ api, alActualizarDia } = opciones);
  $("hoy-actualizar").addEventListener("click", actualizarGarmin);
  $("hoy-entreno-resumen").addEventListener("click", alternarEntreno); // unit 167: it unfolds, it does not navigate
  $("hoy-semana-plan-linea").addEventListener("click", alternarSemanaViva); // unit 168: it unfolds in place
  $("hoy-semana-plan-anterior").addEventListener("click", () => irASemana(-1));
  $("hoy-semana-plan-siguiente").addEventListener("click", () => irASemana(1));
  $("hoy-semana-plan-dias").addEventListener("click", (evento) => { // unit 162: strength opens its own session
    const fuerza = evento.target.closest("a[data-fuerza]");
    if (!fuerza) return;
    evento.preventDefault();
    abrirFuerza(fuerza.dataset.fecha, fuerza.dataset.fuerza);
  });
  const macros = $("hoy-macros"); // unit 099: it opens its weeks, it does not navigate
  macros.addEventListener("click", alternarSemanas);
  macros.addEventListener("keydown", (evento) => {
    if (evento.key === "Enter" || evento.key === " ") { evento.preventDefault(); alternarSemanas(); }
  });
  for (const tarjeta of document.querySelectorAll("#hoy .tarjeta-hoy, #hoy .tarjeta-ir")) {
    tarjeta.addEventListener("click", (evento) => {
      // its link, the Garmin button and the macros (they open their weeks) do their own thing
      if (evento.target.closest("a, button, #hoy-macros")) return;
      location.hash = tarjeta.dataset.ir;
    });
  }
}

export async function cargarHoy() {
  const mia = ++peticion;
  if (lunesActual) abrirSemanaViva(false); // unit 168 (R-489): closed every time Hoy loads, before any tap
  const toques = toquesSemana;
  const { ok, datos } = await api("/api/hoy");
  if (mia !== peticion) return;
  if (toques !== toquesSemana) datos.semana_plan = undefined; // unit 168: the week as the athlete left it
  if (!ok) {
    $("hoy-comida-detalle").textContent = datos.error ?? "No he podido cargar el día.";
    return;
  }
  pintarHoy(datos);
}

function pintarHoy(h) {
  fechaHoy = h.fecha;
  $("hoy-fecha").textContent = fechaLarga.format(new Date(`${h.fecha}T12:00:00`)).replace(",", "");
  pintarComida(h.comida, h.comida_frase);
  if (h.macros) pintarMacros(h.macros, h.grasa_objetivo_g);
  pintarAyer(h.ayer ?? null);
  pintarEntreno(h.entreno_hecho ?? h.entreno, h.entreno_previsto ?? []);
  if (h.semana_plan !== undefined) pintarSemanaPlan(h.semana_plan);
  pintarMovimiento(h.movimiento ?? null);
  pintarComoLlegas(h.como_llegas);
  pintarSemana(h.semana);
  pintarCarrera(h.proxima_carrera);
  pintarPeso(h.peso);
  pintarZapatillas(h.zapatillas ?? []);
  motivos = h.garmin_sync.motivos ?? {};
  $("hoy-garmin-hora").textContent = h.garmin_sync.texto_hora;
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

// Unit 120 (R-371): in positive, the figure in big between «A» and «kcal del objetivo» (or «… por encima del objetivo»)
function pintarComida(c, frase) {
  const f = frase ?? { antes: "A", cifra: enteras.format(Math.round(Math.abs(c.queda_kcal))), despues: "kcal del objetivo",
    encima: Math.round(c.queda_kcal) < 0 };
  const tarjeta = $("hoy-comida");
  tarjeta.querySelector(".antes").textContent = f.antes;
  tarjeta.querySelector(".cifra").textContent = f.cifra;
  $("hoy-queda-texto").textContent = f.despues;
  tarjeta.classList.toggle("pasado", f.encima);
  $("hoy-comida-barra").style.width = `${Math.max(0, Math.min(100, c.pct ?? 0))}%`;
  const nivel = c.nivel === 0 ? "mantenimiento" : `nivel ${conSigno(c.nivel)} %`;
  const partes = [`${enteras.format(Math.round(c.total_kcal))} de ${kcal(c.objetivo_kcal)} comidas`, nivel];
  if (c.planeado_kcal > 0) partes.push(`${kcal(c.planeado_kcal)} planeadas`);
  $("hoy-comida-detalle").textContent = partes.join(" · ");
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

// «Proteína» · its bar · «95 de 112–140 g» in one row (R-372); without a bar, the figure takes its place
function filaMacro(nombre, texto, laBarra, estado) {
  const fila = nodo("li", `macro-fila${laBarra ? "" : " sin-barra"}`);
  if (estado) fila.dataset.estado = estado;
  fila.append(nodo("span", "nombre-macro", nombre));
  const cifra = nodo("span", "cifra-macro num");
  if (laBarra) { // «95» stands out, « de 112–140 g» quieter
    const corte = texto.indexOf(" ");
    cifra.append(texto.slice(0, corte), nodo("small", "", texto.slice(corte)));
    fila.append(laBarra);
  } else {
    cifra.textContent = texto;
  }
  fila.append(cifra);
  return fila;
}

const COLORES = { proteina: "lima", hidratos: "acento" };
const gramos = (g) => enteras.format(Math.round(g));
const rangoG = (a, b) => (a === b ? `${a} g` : `${a}–${b} g`);
const rangoKg = (a, b) => `${decimal.format(a)}–${decimal.format(b)} g/kg`;
const objetivoGrasa = (g) => (g ? `≥ ${g} g` : "≥ 20 %");

// Unit 101 (R-277, C-341): below 80 % of what is eaten with macros, only its objective: no bars, no grams eaten, no
// verdict (the warning above says the share and how many foods to ask the team for).
function soloObjetivo(d, grasaG) {
  const filas = MACROS.map(([clave, , titulo]) => {
    const x = d[clave];
    const texto = x.objetivo_g ? rangoG(...x.objetivo_g) : rangoKg(...x.objetivo_g_kg);
    return filaMacro(titulo, `objetivo ${texto}`, null);
  });
  filas.push(filaMacro("Grasa", `objetivo ${objetivoGrasa(grasaG)}`, null));
  return filas;
}

function pintarMacros(m, grasaG) {
  const d = m.hoy;
  if (d.estado !== "completo") {
    $("hoy-macros-barras").replaceChildren(...soloObjetivo(d, grasaG));
    pintarAvisos(d);
    $("hoy-macros-ayer").textContent = `Ayer: ${textoVeredicto(m.ayer)}`;
    pintarSemanas(m.semanas);
    return;
  }
  const filas = MACROS.map(([clave, , titulo]) => {
    const x = d[clave];
    if (x.objetivo_g) {
      const [a, b] = x.objetivo_g;
      return filaMacro(titulo, `${gramos(x.g)} de ${rangoG(a, b)}`, barra(x.g, a, b, COLORES[clave]),
        estadoMacro(x.g, a, b));
    }
    // without a weight: only g/kg and no bar (R-274, C-347)
    return filaMacro(titulo, `${gramos(x.g)} g · ${rangoKg(...x.objetivo_g_kg)}`, null);
  });
  filas.push(grasaG
    ? filaMacro("Grasa", `${gramos(d.grasa.g)} de ${grasaG} g`, barra(d.grasa.g, grasaG, grasaG, "amarillo"),
      d.grasa.g < grasaG ? "bajo" : "dentro")
    : filaMacro("Grasa", `${gramos(d.grasa.g)} g · ${objetivoGrasa(grasaG)}`, null));
  $("hoy-macros-barras").replaceChildren(...filas);
  pintarAvisos(d);
  $("hoy-macros-ayer").textContent = `Ayer: ${textoVeredicto(m.ayer)}`;
  pintarSemanas(m.semanas);
}

function pintarAvisos(d) {
  const avisos = [d.estado === "completo" ? null : d.aviso, d.aviso_peso].filter(Boolean);
  $("hoy-macros-aviso").textContent = avisos.join(" · ");
  $("hoy-macros-aviso").hidden = !avisos.length;
}

// «proteína alto · hidratos bajo · grasa bien»; a day without verdict says why (R-276, R-277).
function textoVeredicto(d) {
  if (d.estado !== "completo") return d.aviso;
  const partes = [...MACROS.map(([clave, nombre]) => [nombre, d[clave].veredicto]), ["grasa", d.grasa.veredicto]]
    .filter(([, v]) => v).map(([nombre, v]) => `${nombre} ${VEREDICTO[v]}`);
  if (d.aviso_peso) partes.push("sin peso: sin veredicto de proteína ni hidratos");
  return partes.join(" · ");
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
  $("hoy-macros-semanas").replaceChildren(...filas);
}

function alternarSemanas() {
  const tarjeta = $("hoy-macros");
  const abrir = tarjeta.getAttribute("aria-expanded") !== "true";
  tarjeta.setAttribute("aria-expanded", String(abrir));
  $("hoy-macros-semanas").hidden = !abrir;
}

// Unit 131 (R-400): the head of the card says which of the two it is, and its link goes where that one is looked at
function cabezaEntreno(modo) {
  const tarjeta = $("hoy-entreno");
  tarjeta.querySelector(".cab-hoy h2").textContent = modo ? `Entreno de hoy · ${modo}` : "Entreno de hoy";
  const ir = tarjeta.querySelector(".cab-hoy .ver-mas");
  const alPlan = modo === "previsto";
  ir.textContent = alPlan ? "Ver plan ›" : "Ver Fitness ›";
  ir.setAttribute("href", alPlan ? "#fitness/plan" : "#fitness");
}

const minutosPrevistos = (p) => (p.minutos ? `~${p.minutos}′` : null);

// The strip of colours by zone of a session, the same as Fitness › Plan (`.tira`, unit 130)
function tiraPrevista(p) {
  const tira = nodo("div", "tira");
  tira.setAttribute("aria-hidden", "true");
  for (const t of p.tira) {
    const tramo = nodo("span", t.zona ?? "sin");
    tramo.style.flexGrow = String(Math.max(1, t.s));
    tira.append(tramo);
  }
  return tira;
}

// «Series 3×5′ a 4:05», its strip and «20′ suave · 3 × 5′ a 4:05 (2′ rec) · 15′ suave · ~56′ · ⌚ en tu Garmin»
function sesionPrevista(p) {
  const caja = nodo("div", "previsto-131");
  const lineas = nodo("p", "bloques-131");
  const trozos = p.partes.map((parte) => nodo(parte.grupo ? "strong" : "span", parte.grupo ? "grupo-131" : "", parte.texto));
  const minutos = minutosPrevistos(p);
  if (minutos) trozos.push(nodo("span", "", minutos));
  if (p.en_garmin) trozos.push(nodo("span", "garmin-131", "⌚ en tu Garmin"));
  trozos.forEach((t, i) => { if (i) lineas.append(" · "); lineas.append(t); });
  caja.append(nodo("strong", "titulo-131 num", p.titulo));
  if (p.tira.length) caja.append(tiraPrevista(p));
  caja.append(lineas);
  if (p.deporte === "gimnasio" && fechaHoy) { // unit 162 (R1): the day of the gym, before Garmin brings it
    const abrir = nodo("button", "abrir-fuerza enlace-boton", "Abrir la sesión de fuerza ›");
    abrir.type = "button";
    abrir.addEventListener("click", () => abrirFuerza(fechaHoy));
    caja.append(abrir);
  }
  return caja;
}

const kmTexto = (km) => `${decimal.format(km)} km`;
// unit 167 (G-93, G-47): kcal Garmin did not give say so, never a 0 nor nothing
const kcalOIncompleto = (n) => (n === null || n === undefined ? "⚠ incompleto" : kcal(n));

// with a session foreseen, also distance, pace and HR; without one, as it always was (sport and kcal)
function filaHecha(a, completa) {
  const fuerza = a.deporte === "Fuerza" && fechaHoy; // unit 162 (R1): a button that opens its session of strength
  const fila = nodo(fuerza ? "button" : "div", fuerza ? "actividad-hoy fila-fuerza" : "actividad-hoy");
  if (fuerza) {
    fila.type = "button";
    fila.addEventListener("click", () => abrirFuerza(fechaHoy, a.actividad_id));
  }
  const extra = completa ? [a.km ? kmTexto(a.km) : null, a.ritmo ?? null, a.pulso ? `FC ${a.pulso}` : null] : [];
  const detalle = [a.deporte, ...extra,
    kcalOIncompleto(a.kcal)].filter(Boolean).join(" · ");
  fila.append(nodo("strong", "", `${a.nombre} · ${a.minutos} min`), nodo("span", "", detalle));
  return fila;
}

// Unit 157 (R-461): «Movimiento del día», inside the card of the training; unit 163: only the line
function pintarMovimiento(m) {
  const caja = $("hoy-movimiento"); // unit 167: in index.html, after the detail (so it shows folded too)
  if (!m) { caja.replaceChildren(); caja.hidden = true; return; }
  const linea = nodo("p", "linea-movimiento");
  linea.append(nodo("strong", "", "Movimiento del día: "), m.texto);
  if (m.kcal !== null && m.kcal !== undefined) linea.append(` · ${kcal(m.kcal)}`);
  caja.replaceChildren(linea);
  caja.hidden = false;
}

// «Previsto  Series 3×5′ a 4:05 · ~56′» and «Hecho  8,4 km · 42′», side by side to compare
function comparar(actividades, previstos) {
  const fila = (etiqueta, texto, clase = "") => {
    const f = nodo("div", "fila-131");
    f.append(nodo("span", "etiqueta-131", etiqueta), " ", nodo(clase ? "strong" : "span", clase, texto));
    return f;
  };
  const caja = nodo("div", "comparar-131");
  for (const p of previstos) caja.append(fila("Previsto", [p.titulo, minutosPrevistos(p)].filter(Boolean).join(" · ")));
  const km = actividades.reduce((s, a) => s + (a.km ?? 0), 0);
  const minutos = actividades.reduce((s, a) => s + a.minutos, 0);
  caja.append(fila("Hecho", [km ? kmTexto(Math.round(km * 10) / 10) : null, `${minutos}′`].filter(Boolean).join(" · "),
    "hecho-131"));
  return caja;
}

// Unit 167 (R-503): a line of the summary, «principal · resto»: a long principal is cut with «…», the rest never
function lineaEntreno(principal, resto) {
  const linea = nodo("span", "linea-entreno");
  linea.append(nodo("span", "nombre-linea", principal));
  if (resto) linea.append(nodo("span", "resto-linea", ` · ${resto}`));
  return linea;
}

// two lines at most: with more, the second says «y N más»
const dosComoMucho = (lista, linea) => (lista.length <= 2 ? lista.map(linea)
  : [linea(lista[0]), lineaEntreno(`y ${lista.length - 1} más`)]);

const lineaPrevista = (p) => lineaEntreno(p.titulo, minutosPrevistos(p));
const lineaHecha = (a) => lineaEntreno(a.deporte, `${a.minutos}′ · ${kcalOIncompleto(a.kcal)}`);

function ponerEntreno(abierto) {
  $("hoy-entreno-resumen").setAttribute("aria-expanded", String(abierto));
  $("hoy-actividades").hidden = !abierto;
  $("hoy-entreno").classList.toggle("abierta", abierto);
}

function alternarEntreno() {
  const resumen = $("hoy-entreno-resumen");
  if (resumen.dataset.vacio === "si") return; // R3: nothing to unfold
  ponerEntreno(resumen.getAttribute("aria-expanded") !== "true");
}

// The summary (folded) and the detail of always (unit 131, unchanged), which a tap unfolds; a repaint keeps it as it was
function pintarEntreno(actividades, previstos) {
  const resumen = $("hoy-entreno-resumen");
  const abierto = resumen.getAttribute("aria-expanded") === "true";
  const lineas = nodo("span", "lineas-entreno");
  const chev = nodo("span", "chev", "›");
  chev.setAttribute("aria-hidden", "true");
  let detalle = [];
  if (!actividades.length && previstos.length) { // R-400: before training, what the plan foresees
    cabezaEntreno("previsto");
    lineas.append(...dosComoMucho(previstos, lineaPrevista));
    detalle = previstos.map(sesionPrevista);
  } else if (actividades.length) {
    cabezaEntreno(previstos.length ? "hecho" : null);
    lineas.append(...dosComoMucho(actividades, lineaHecha));
    detalle = actividades.map((a) => filaHecha(a, previstos.length > 0));
    if (previstos.length) detalle.push(comparar(actividades, previstos));
  } else {
    cabezaEntreno(null);
    lineas.append(lineaEntreno("Hoy aún no has entrenado."));
  }
  $("hoy-actividades").replaceChildren(...detalle);
  if (detalle.length) {
    delete resumen.dataset.vacio;
    resumen.setAttribute("aria-controls", "hoy-actividades");
    resumen.replaceChildren(lineas, chev);
    ponerEntreno(abierto);
  } else {
    resumen.replaceChildren(lineas);
    ponerEntreno(false);
    resumen.removeAttribute("aria-expanded");
    resumen.removeAttribute("aria-controls");
    resumen.dataset.vacio = "si";
  }
}

// Unit 167 (R-505, G-88, G-47): «Ayer: Carrera · 45′ · 420 kcal · Fuerza · 50′ · 300 kcal», «Ayer: descanso»; the
// kcal that did not arrive are left out (never 0). Without Garmin data in the app (`ayer` null), no line.
function pintarAyer(a) {
  const linea = $("hoy-ayer");
  linea.hidden = !a;
  if (!a) return;
  linea.setAttribute("href", `#fitness/plan/${a.fecha}`);
  const partes = a.entreno.map((e) => [e.deporte, `${e.minutos}′`,
    e.kcal === null || e.kcal === undefined ? null : kcal(e.kcal)].filter(Boolean).join(" · "));
  linea.querySelector(".texto-ayer").replaceChildren(nodo("strong", "", "Ayer:"),
    ` ${partes.length ? partes.join(" · ") : "descanso"}`);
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

function pintarComoLlegas(c) {
  pintarAnillo("hoy-sueno", sueno(c.sueno));
  pintarAnillo("hoy-hrv", vfc(c.hrv));
  pintarAnillo("hoy-frescura", forma(c.frescura));
  const p = c.pulso_reposo;
  const pulso = $("hoy-pulso");
  pulso.textContent = p.estado === "no_ha_llegado" ? `Pulso en reposo: ${NO_HA_LLEGADO}`
    : `Pulso en reposo ${p.valor} ppm${p.estado === "incompleto" ? " ⚠ incompleto" : ""}`;
  pulso.classList.toggle("falta", p.estado === "no_ha_llegado");
  pulso.classList.toggle("incompleto", p.estado === "incompleto");
}

// -- unit 120 (R-373..R-375): the week by sport, the next race and the weight -------------------------------------

const COLOR_DEPORTE = { natacion: "nado", bici: "acento", carrera: "lima", gimnasio: "amarillo" };

function pintarSemana(s) {
  if (!s) return;
  $("hoy-semana-sesiones").textContent = s.sesiones ? `${s.sesiones.hechas} de ${s.sesiones.previstas} sesiones` : "";
  $("hoy-semana-filas").replaceChildren(...s.deportes.map((d) => {
    const fila = nodo("div", "fila-deporte");
    const pista = nodo("div", `barra-deporte ${COLOR_DEPORTE[d.clave]}`);
    const lleno = nodo("span");
    lleno.style.width = d.previstas ? `${Math.min(100, (d.sesiones / d.previstas) * 100)}%` : "0";
    pista.append(lleno);
    pista.classList.toggle("sin-plan", !d.previstas);
    const valor = nodo("span", "valor-deporte num", d.texto);
    if (d.previstas) valor.append(nodo("small", "", ` · ${d.sesiones} de ${d.previstas}`));
    fila.append(nodo("span", "nombre-deporte", d.nombre), pista, valor);
    return fila;
  }));
}

// unit 160 (R-496, R-497): «nombre» and « · lo demás» in two pieces, so a long name is cut and the rest never
function pintarLinea(id, principal, resto) {
  $(id).replaceChildren(nodo("span", "nombre-linea", principal), nodo("span", "resto-linea", ` · ${resto}`));
}

// unit 167 (R-496): folded, «Próxima carrera · en 23 días»; open, «Maratón de Valencia · en 23 días»
function pintarCarrera(c) {
  $("hoy-carrera").hidden = !c;
  if (!c) return;
  const corte = c.texto.lastIndexOf(" · ");
  const cuando = c.texto.slice(corte + 3);
  $("hoy-carrera-cuando").textContent = ` · ${cuando}`;
  pintarLinea("hoy-carrera-texto", c.texto.slice(0, corte), cuando);
}

function pintarPeso(p) {
  $("hoy-peso").hidden = !p;
  if (!p) return;
  const dia = p.dia === undefined || p.dia === null ? "" : fechaCorta.format(new Date(`${p.dia}T12:00:00`));
  pintarLinea("hoy-peso-texto", `${decimal.format(p.kg)} kg`, p.texto ?? `último, ${dia}`);
}

// -- unit 160: «Semana del plan»; unit 168: the week alive ----------------------------------------------------------

const ESTADOS_SEMANA = { hecha: ["✓", "hecha"], cambiada: ["↻", "cambiada"], no_hecha: [null, "no hecha"] };
const sumarDias = (iso, n) => { const d = new Date(`${iso}T12:00:00Z`); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };

// «Easy Run ✓», «Series ↻», «Easy Bike» struck through or «Easy Run» (no mark), each with its words for the reader;
// done or changed, a link to its detail in Fitness (strength: its session)
function sesionSemana(s, dia, lunes) {
  const marca = ESTADOS_SEMANA[s.estado];
  const hecho = (s.estado === "hecha" || s.estado === "cambiada") && s.actividad;
  const caja = nodo(hecho ? "a" : "span", `sesion-semana-plan${s.estado ? ` ${s.estado}` : ""}`);
  if (s.estado === "no_hecha") caja.append(nodo("s", "", s.nombre));
  else caja.append(s.nombre);
  if (marca?.[0]) caja.append(" ", nodo("span", "marca", marca[0]));
  if (marca) caja.append(nodo("span", "solo-lector", ` ${marca[1]}`));
  if (hecho) enlazarEntreno(caja, s.actividad.id, s.actividad.deporte, dia, lunes);
  return caja;
}

// «Carrera 40′ · fuera del plan», a link to its detail in Fitness
function fueraSemana(a, dia, lunes) {
  const caja = nodo("a", "sesion-semana-plan fuera", a.texto);
  caja.append(nodo("span", "etiqueta-fuera", " · fuera del plan"));
  enlazarEntreno(caja, a.actividad_id, a.deporte, dia, lunes);
  return caja;
}

function enlazarEntreno(enlace, id, deporte, dia, lunes) {
  if (deporte === "fuerza") {
    enlace.href = rutaFuerza(dia, id);
    Object.assign(enlace.dataset, { fuerza: id, fecha: dia });
  } else enlace.href = `#fitness/semanas/${lunes}/${encodeURIComponent(id)}`;
}

// «Semana 14–20 dic» · «3 de 5 hechas» (or «2 fuera del plan», «sin entrenos»), in pieces: a long text is cut by the
// word «Semana», never the dates nor «N de M»
function lineaSemana(semana) {
  const cuenta = semana.planeadas ? `${semana.hechas} de ${semana.planeadas} hechas`
    : semana.fuera ? `${semana.fuera} fuera del plan` : "sin entrenos";
  const linea = $("hoy-semana-plan-linea");
  linea.querySelector(".fechas-semana").textContent = ` ${semana.titulo}`;
  linea.querySelector(".cuenta-semana").textContent = ` · ${cuenta}`;
}

function pintarFlechas() {
  const anterior = $("hoy-semana-plan-anterior"), siguiente = $("hoy-semana-plan-siguiente");
  anterior.hidden = siguiente.hidden = !semanaAbierta;
  anterior.disabled = desplazamiento <= -1;
  siguiente.disabled = desplazamiento >= 1;
}

function pintarDiasSemana(semana) {
  $("hoy-semana-plan-dias").replaceChildren(...semana.dias.map((d) => {
    const fila = nodo("li", `dia-semana-plan${d.hoy ? " hoy" : ""}${d.pasado ? " pasado" : ""}`);
    fila.dataset.fecha = d.fecha;
    const ir = nodo("a", "ir-dia"); // the whole row (letter, number, its room) takes to the day in Fitness › Plan
    ir.href = `#fitness/plan/${d.fecha}`;
    if (d.hoy) ir.setAttribute("aria-current", "date");
    ir.append(nodo("span", "letra-dia", d.letra), nodo("span", "numero-dia", String(Number(d.fecha.slice(8)))));
    const sesiones = nodo("span", "sesiones-semana-plan");
    const piezas = [...d.sesiones.map((s) => sesionSemana(s, d.fecha, semana.lunes)),
      ...d.fuera_del_plan.map((a) => fueraSemana(a, d.fecha, semana.lunes))];
    sesiones.append(...(piezas.length ? piezas : [nodo("span", "sesion-semana-plan vacia", "—")]));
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
}

// from /api/hoy: this week, closed (every time Hoy loads, R-489)
function pintarSemanaPlan(semana) {
  $("hoy-semana-plan").hidden = !semana;
  if (!semana) { $("hoy-semana-plan-dias").replaceChildren(); return; }
  lunesActual = semana.lunes;
  desplazamiento = 0;
  peticionSemana++;
  abrirSemanaViva(false);
  pintarSemanaViva(semana);
}

function alternarSemanaViva() {
  toquesSemana++;
  abrirSemanaViva(!semanaAbierta);
}

function abrirSemanaViva(abierta) {
  semanaAbierta = abierta;
  $("hoy-semana-plan-linea").setAttribute("aria-expanded", String(semanaAbierta));
  $("hoy-semana-plan-cuerpo").hidden = !semanaAbierta;
  $("hoy-semana-plan").classList.toggle("abierta", semanaAbierta);
  pintarFlechas();
}

// ‹ or ›: only the week before and the one after; the last request wins
async function irASemana(paso) {
  const otro = desplazamiento + paso;
  if (!lunesActual || otro < -1 || otro > 1) return;
  toquesSemana++;
  desplazamiento = otro;
  pintarFlechas();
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
