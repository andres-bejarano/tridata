// Settings page: profile and plan, each value with the date from which it applies.
// Plain ES module, no build step. The server validates and keeps the history; nothing is
// overwritten: a change is a new value "desde" a date (by default today).
// Unit 010: iOS-style rows (name, value in force, ›); tapping a row opens the same change card as
// before. A «Conexión» row says whether the PC answered. The tabs at the bottom go back to /#….
// Unit 031: «Pulso y zonas» is ONE row (HR max / rest and where they come from); its card saves the HR max, the HR
// rest, the five zones and their origin together, from a date (the server checks they hang together, R7).
// Unit 043: «Google Calendar» says whether it is connected (and to «TriData»), when it was last updated and why it
// failed; «Conectar Google Calendar» opens Google's permission in the browser of the PC, «Sincronizar ahora» a pass.
// Unit 096 (REC-41): under the HR row, one block per sport — carrera, bici, natación — with its threshold and its five
// zones; ride and swim say «estimado desde carrera» while they have none of their own (the run's minus 7). The run's
// opens the same card as the HR (its zones are `zonas_fc`); ride and swim open a card of their five zones, saved from a
// date. Above them, the pending proposals of a new threshold with Sí / No (`avisoPropuesta`, shared with Fitness).
// Unit 102 (REC-46, S-96): «Strava» says «Sin conectar» or «Conectado · última lectura …» and why the last read failed;
// «Conectar Strava» opens Strava's permission in the browser of the PC and reads the shoes at once. Without
// TRIDATA_STRAVA_CLIENTE in .env it says what is missing.
// Unit 120 (REC-61, R-370): «Pantalla › Tema oscuro», a switch that turns the whole app black at once and leaves it in
// localStorage (`tridata.tema`, a preference of this phone, like `tridata.nivel-que-miras`): the <head> of each page
// reads it before painting. Without it, light.
// Unit 122 (REC-62, R-382): the look of the mockup — a header with the app's illustration and Andrés's data (age, height,
// last weight from /api/peso, the next race with the days left), the theme switch first and each group with a coloured
// icon. Every setting of before is still here and works the same.
// Unit 173 (R-533): «Piscina» in Perfil, 25 m until changed (the server says 25 with no date); its card saves 25 or 50
// from a date, like every other setting, and the server says why for anything else.

import { formatoFecha, formatoNumero, sinPunto } from "./formato.js";
import { avisoPropuesta } from "./fitness.js";

const $ = (id) => document.getElementById(id);
const numero = formatoNumero({ maximumFractionDigits: 2, useGrouping: "always" });
const diaMes = formatoFecha({ day: "numeric", month: "long" });
const diaMesAno = formatoFecha({ day: "numeric", month: "long", year: "numeric" });
const kilos = formatoNumero({ minimumFractionDigits: 1, maximumFractionDigits: 2 });
const diaMesCorto = formatoFecha({ day: "numeric", month: "short" });
const SIEMPRE = "0001-01-01";

// One row per setting. `peso` is the weight goal (kg + target date).
const DATOS = [
  { seccion: "perfil", clave: "edad", etiqueta: "Edad", unidad: "años", modo: "numeric" },
  { seccion: "perfil", clave: "altura_cm", etiqueta: "Altura", unidad: "cm", modo: "decimal" },
  { seccion: "perfil", clave: "pasos_por_defecto", etiqueta: "Actividad por defecto", unidad: "pasos", modo: "numeric" },
  { seccion: "perfil", clave: "basal_kcal", etiqueta: "Basal a mano", unidad: "kcal", modo: "decimal",
    nota: "Vale mientras no hayas apuntado ningún peso." },
  { seccion: "perfil", clave: "kcal_por_paso", etiqueta: "kcal por paso", unidad: "kcal/paso", modo: "decimal" },
  { seccion: "perfil", clave: "limite_saludable_pct", etiqueta: "Límite saludable", unidad: "%", modo: "decimal",
    nota: "El mismo para déficit y para superávit." },
  { seccion: "plan", clave: "objetivo_pct", etiqueta: "Objetivo del plan", unidad: "%", modo: "decimal", signo: true,
    nota: "Respecto al mantenimiento: negativo es déficit, positivo superávit." },
  { seccion: "plan", clave: "objetivo_peso", etiqueta: "Objetivo de peso", peso: true },
  // unit 173 (R-533): the pool length of the swimming workouts sent to the watch; 25 m until changed
  { seccion: "perfil", clave: "piscina_m", etiqueta: "Piscina", unidad: "m", modo: "numeric",
    nota: "Largo de tu piscina para la natación que va al reloj: 25 o 50 m." },
];

let vista = null; // last /api/ajustes answer
let hoyISO = null;
let abierto = null; // key of the setting whose change card is open
let carreraAbierta = null; // id of the race being changed, or "nueva"
let preguntaLimite = null; // { desde } while the healthy-limit question is shown
let ultimoPeso = null; // unit 122: the last weight written down (kg), for the header
const PULSO = "pulso"; // `abierto` when the «Pulso y zonas» card is open (unit 031)
// unit 096: the sports with zones of their own, and the key each one saves
const DEPORTES = { carrera: { nombre: "Carrera", clave: "zonas_fc" }, bici: { nombre: "Bici", clave: "zonas_fc_bici" },
  natacion: { nombre: "Natación", clave: "zonas_fc_natacion" } };

function el(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  Object.assign(nodo, props);
  for (const hijo of hijos) if (hijo !== null && hijo !== undefined) nodo.append(hijo);
  return nodo;
}

async function api(ruta, cuerpo) {
  const opciones = cuerpo === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo),
  };
  try {
    const r = await fetch(ruta, opciones);
    const datos = await r.json().catch(() => ({}));
    ponerConexion(r.ok || Boolean(datos.error));
    return { ok: r.ok, datos };
  } catch {
    ponerConexion(false);
    return { ok: false, datos: { error: "No hay conexión con el PC. Inténtalo de nuevo." } };
  }
}

// The «Conexión» row: whether /api/… answered the last time.
function ponerConexion(hay) {
  $("conexion-valor").textContent = hay ? "conectado" : "sin conexión";
  $("conexion-punto").classList.toggle("apagado", !hay);
}

function mensaje(texto, tipo = "") {
  $("mensaje").textContent = texto;
  $("mensaje").className = tipo;
}

const fecha = (iso) => {
  const d = new Date(`${iso}T12:00:00`);
  return (iso.slice(0, 4) === hoyISO.slice(0, 4) ? diaMes : diaMesAno).format(d);
};
// «28 feb», and the year only when it is not this one («28 feb 2027»): it fits in a row
const fechaCorta = (iso) => {
  const corta = sinPunto(diaMesCorto.format(new Date(`${iso}T12:00:00`)));
  return iso.slice(0, 4) === hoyISO.slice(0, 4) ? corta : `${corta} ${iso.slice(0, 4)}`;
};
const desdeTexto = (iso) => (iso === SIEMPRE ? "desde siempre" : `desde el ${fecha(iso)}`);
const pct = (n, signo) => `${signo && n > 0 ? "+" : ""}${numero.format(n).replace("-", "−")} %`;

function valorTexto(dato, valor) {
  if (valor === null || valor === undefined) return "sin fijar";
  if (dato.peso) return `${kilos.format(valor.kg)} kg · ${fechaCorta(valor.fecha)}`;
  if (dato.unidad === "%") return pct(valor, dato.signo);
  return `${numero.format(valor)} ${dato.unidad}`;
}

function campo(etiqueta, valor, tipo, extra = {}) {
  const entrada = el("input", { type: tipo, value: valor ?? "", ...extra });
  const etiquetado = el("label", { className: `campo ${tipo}` }, el("span", { textContent: etiqueta }), entrada);
  etiquetado.entrada = entrada;
  return etiquetado;
}

// iPhone's decimal keypad has no minus key: a ± button next to every signed % field flips the sign.
function conSigno(entrada) {
  const boton = el("button", { type: "button", className: "signo", textContent: "±", title: "Cambiar el signo (déficit / superávit)" });
  boton.addEventListener("click", () => {
    const v = entrada.value.trim();
    entrada.value = /^[-−]/.test(v) ? v.replace(/^[-−]\s*/, "") : `-${v}`;
    entrada.dispatchEvent(new Event("change"));
    entrada.focus();
  });
  const caja = el("div", { className: "con-signo" });
  entrada.replaceWith(caja);
  caja.append(entrada, boton);
  return entrada;
}

const numerico = (modo) => ({ type: "text", inputMode: modo, autocomplete: "off" });
const crudo = (entrada) => entrada.value.trim();

// -- one setting --------------------------------------------------------------------

// One row per setting; tapping it opens (or closes) its change card under it.
function filaDato(dato) {
  const { valor, desde } = vista.vigentes[dato.clave];
  const futuros = vista.futuros.filter((f) => f.clave === dato.clave);
  const notas = [];
  if (desde && desde !== SIEMPRE) notas.push(desdeTexto(desde));
  if (dato.nota) notas.push(dato.nota);
  const que = el("span", { className: "que" }, dato.etiqueta,
    notas.length ? el("span", { textContent: notas.join(" · ") }) : null,
    ...futuros.map((f) => el("span", { className: "futuro", textContent: `${valorTexto(dato, f.valor)} a partir del ${fecha(f.desde)}` })));
  const fila = el("button", { type: "button", className: "ajuste" }, que,
    el("span", { className: "valor num", textContent: valorTexto(dato, valor) }), el("span", { className: "chev", textContent: "›" }));
  fila.setAttribute("aria-expanded", String(abierto === dato.clave));
  fila.addEventListener("click", () => {
    abierto = abierto === dato.clave ? null : dato.clave;
    carreraAbierta = null;
    mensaje("");
    pintar();
  });
  if (abierto !== dato.clave) return [fila];
  return [fila, el("article", { className: "tarjeta nueva" }, ...fichaCambio(dato, valor))];
}

function fichaCambio(dato, valor) {
  const nodos = [];
  let leer;
  if (dato.peso) {
    const kg = campo("Peso objetivo (kg)", valor?.kg, "text", numerico("decimal"));
    const para = campo("Para el día", valor?.fecha, "date");
    nodos.push(el("div", { className: "fila dos" }, kg, para));
    leer = () => ({ kg: crudo(kg.entrada) || null, fecha: para.entrada.value || null });
  } else {
    const nuevo = campo(`${dato.etiqueta} (${dato.unidad})`, valor, "text", numerico(dato.modo));
    nodos.push(nuevo);
    if (dato.signo) conSigno(nuevo.entrada);
    leer = () => crudo(nuevo.entrada) || null;
    setTimeout(() => nuevo.entrada.focus(), 0);
  }
  const desde = campo("Desde", hoyISO, "date");
  nodos.push(desde);
  const aviso = el("p", { className: "aviso", hidden: true });
  const guardar = el("button", { type: "button", className: "principal", textContent: "Guardar" });
  const cancelar = el("button", { type: "button", textContent: "Cancelar" });
  cancelar.addEventListener("click", () => { abierto = null; mensaje(""); pintar(); });
  guardar.addEventListener("click", async () => {
    if (!desde.entrada.value) { aviso.textContent = "Di desde qué día vale."; aviso.hidden = false; return; }
    guardar.disabled = true;
    const { ok, datos } = await api("/api/ajustes", { datos: { [dato.clave]: leer() }, desde: desde.entrada.value });
    guardar.disabled = false;
    if (!ok) { aviso.textContent = datos.error ?? "No se ha podido guardar."; aviso.hidden = false; return; }
    abierto = null;
    vista = datos.ajustes;
    preguntaLimite = datos.preguntar_limite ? { desde: datos.desde } : null;
    mensaje(`Guardado: ${dato.etiqueta.toLowerCase()} ${desdeTexto(datos.desde)}.`, "bien");
    pintar();
  });
  nodos.push(aviso, el("div", { className: "acciones" }, guardar, cancelar));
  return nodos;
}

// A non-zero plan target and no healthy limit: ask; a blank answer assumes nothing (R6).
function fichaLimite() {
  const limite = campo("Límite saludable (%)", "", "text", numerico("decimal"));
  const desde = campo("Desde", preguntaLimite.desde, "date");
  const aviso = el("p", { className: "aviso", hidden: true });
  const guardar = el("button", { type: "button", className: "principal", textContent: "Guardar límite" });
  const ahoraNo = el("button", { type: "button", textContent: "Ahora no" });
  const cerrar = (texto) => { preguntaLimite = null; mensaje(texto, "bien"); pintar(); };
  ahoraNo.addEventListener("click", () => cerrar("Objetivo guardado, sin límite saludable."));
  guardar.addEventListener("click", async () => {
    const valor = crudo(limite.entrada);
    if (!valor) { cerrar("Objetivo guardado, sin límite saludable."); return; }
    guardar.disabled = true;
    const { ok, datos } = await api("/api/ajustes", {
      datos: { limite_saludable_pct: valor }, desde: desde.entrada.value || preguntaLimite.desde,
    });
    guardar.disabled = false;
    if (!ok) { aviso.textContent = datos.error ?? "No se ha podido guardar."; aviso.hidden = false; return; }
    vista = datos.ajustes;
    cerrar(`Guardado: límite saludable ${desdeTexto(datos.desde)}.`);
  });
  setTimeout(() => limite.entrada.focus(), 0);
  return el("article", { className: "tarjeta pregunta" },
    el("p", { className: "fuerte", textContent: "No tienes límite saludable. ¿Hasta qué % de déficit o de superávit te parece saludable?" }),
    el("p", { className: "suave nota", textContent: "Si lo dejas en blanco, el objetivo queda guardado sin límite: no se supone ninguno." }),
    el("div", { className: "fila dos" }, limite, desde), aviso, el("div", { className: "acciones" }, guardar, ahoraNo));
}

// -- unit 031: «Pulso y zonas» --------------------------------------------------------

function textoOrigen(origen) {
  if (!origen) return null;
  return origen.tipo === "prueba" ? `de tu prueba de esfuerzo de ${origen.mes}` : "de la configuración";
}

function filasPulso() {
  const v = vista.vigentes;
  const max = v.fc_max?.valor ?? null, reposo = v.fc_reposo?.valor ?? null;
  const notas = [];
  if (max !== null) {
    const origen = textoOrigen(v.fc_origen?.valor);
    if (origen) notas.push(origen);
    if (v.fc_max.desde && v.fc_max.desde !== SIEMPRE) notas.push(desdeTexto(v.fc_max.desde));
    if (v.zonas_fc?.valor) notas.push(v.zonas_fc.valor.map((z, i) => `Z${i + 1} ${z[0]}–${z[1]}`).join(" · "));
  } else {
    notas.push("tu carga usa la configuración hasta que la confirmes");
  }
  const futuros = vista.futuros.filter((f) => f.clave === "fc_max")
    .map((f) => el("span", { className: "futuro", textContent: `FC máxima ${f.valor} a partir del ${fecha(f.desde)}` }));
  const fila = el("button", { type: "button", className: "ajuste" },
    el("span", { className: "que" }, "FC máxima / en reposo", el("span", { textContent: notas.join(" · ") }), ...futuros),
    el("span", { className: "valor num", textContent: max === null ? "sin confirmar" : `${max} / ${reposo} ppm` }),
    el("span", { className: "chev", textContent: "›" }));
  fila.setAttribute("aria-expanded", String(abierto === PULSO));
  fila.addEventListener("click", () => {
    abierto = abierto === PULSO ? null : PULSO;
    carreraAbierta = null;
    mensaje("");
    pintar();
  });
  const propuestas = (vista.propuestas ?? []).map((p) => avisoPropuesta(p, responderPropuesta));
  const bloques = (vista.zonas_deporte ?? []).flatMap(filaZonas);
  return [...propuestas, fila, ...(abierto === PULSO ? [fichaPulso()] : []), ...bloques];
}

// -- unit 096: the zones of each sport and the proposals of a new threshold ------------------------------------------

const textoZonas = (zonas) => zonas.map((z, i) => `Z${i + 1} ${z[0]}–${z[1]}`).join(" · ");

async function responderPropuesta(id, respuesta) {
  const { ok, datos } = await api(`/api/umbral/propuestas/${id}`, { respuesta });
  if (!ok) return datos.error ?? "No se ha podido responder.";
  vista = datos.ajustes;
  mensaje(respuesta === "si" ? `Guardado: umbral de ${datos.propuesta.deporte === "natacion" ? "natación" : datos.propuesta.deporte} ${datos.propuesta.estimado} desde hoy.` : "Propuesta descartada: no volverá a salir.", "bien");
  pintar();
  return null;
}

function filaZonas(b) {
  const deporte = DEPORTES[b.deporte];
  const notas = [];
  if (b.estimadas) notas.push("estimado desde carrera");
  else if (b.desde && b.desde !== SIEMPRE) notas.push(desdeTexto(b.desde));
  notas.push(b.zonas ? textoZonas(b.zonas) : "sin zonas: confirma antes tu FC y las zonas de carrera");
  const clave = `zonas-${b.deporte}`;
  const fila = el("button", { type: "button", className: `ajuste bloque-deporte${b.estimadas ? " estimadas" : ""}` },
    el("span", { className: "que" }, deporte.nombre, el("span", { textContent: notas.join(" · ") })),
    el("span", { className: "valor num", textContent: b.umbral === null ? "—" : `umbral ${b.umbral}` }),
    el("span", { className: "chev", textContent: "›" }));
  fila.dataset.deporte = b.deporte;
  // the run's zones live in the HR card (they are checked with it); ride and swim, in their own
  const propio = b.deporte === "carrera" ? PULSO : clave;
  fila.setAttribute("aria-expanded", String(abierto === propio));
  fila.addEventListener("click", () => {
    abierto = abierto === propio ? null : propio;
    carreraAbierta = null;
    mensaje("");
    pintar();
  });
  return abierto === clave && b.deporte !== "carrera" ? [fila, fichaZonas(b)] : [fila];
}

function fichaZonas(b) {
  const deporte = DEPORTES[b.deporte];
  const zonas = (b.zonas ?? [[], [], [], [], []]).map((z, i) => [
    campo(`Zona ${i + 1} desde`, z[0], "text", numerico("numeric")),
    campo(`Zona ${i + 1} hasta`, z[1], "text", numerico("numeric")),
  ]);
  const desde = campo("Desde", hoyISO, "date");
  const aviso = el("p", { className: "aviso", hidden: true });
  const guardar = el("button", { type: "button", className: "principal", textContent: "Guardar" });
  const cancelar = el("button", { type: "button", textContent: "Cancelar" });
  cancelar.addEventListener("click", () => { abierto = null; mensaje(""); pintar(); });
  guardar.addEventListener("click", async () => {
    if (!desde.entrada.value) { aviso.textContent = "Di desde qué día vale."; aviso.hidden = false; return; }
    const datos = { [deporte.clave]: zonas.map(([d, h]) => [crudo(d.entrada) || null, crudo(h.entrada) || null]) };
    guardar.disabled = true;
    const { ok, datos: r } = await api("/api/ajustes", { datos, desde: desde.entrada.value });
    guardar.disabled = false;
    if (!ok) { aviso.textContent = r.error ?? "No se ha podido guardar."; aviso.hidden = false; return; }
    abierto = null;
    vista = r.ajustes;
    mensaje(`Guardado: zonas de ${deporte.nombre.toLowerCase()} ${desdeTexto(r.desde)}.`, "bien");
    pintar();
  });
  setTimeout(() => zonas[0][1].entrada.focus(), 0);
  const nota = b.estimadas
    ? "Ahora son las estimadas desde carrera (su umbral menos 7). Si las guardas, pasan a ser tuyas y dejan de seguir a las de carrera."
    : "Cinco zonas seguidas, sin huecos: la 1 empieza en tu FC en reposo y la 5 acaba en tu FC máxima.";
  return el("article", { className: "tarjeta nueva" },
    el("p", { className: "suave nota", textContent: nota }),
    el("div", { className: "zonas-pulso" }, ...zonas.map(([d, h]) => el("div", { className: "fila dos" }, d, h))),
    desde, aviso, el("div", { className: "acciones" }, guardar, cancelar));
}

function fichaPulso() {
  const v = vista.vigentes;
  const max = campo("FC máxima (ppm)", v.fc_max?.valor, "text", numerico("numeric"));
  const reposo = campo("FC en reposo (ppm)", v.fc_reposo?.valor, "text", numerico("numeric"));
  const zonas = (v.zonas_fc?.valor ?? [[], [], [], [], []]).map((z, i) => [
    campo(`Zona ${i + 1} desde`, z[0], "text", numerico("numeric")),
    campo(`Zona ${i + 1} hasta`, z[1], "text", numerico("numeric")),
  ]);
  const origen = v.fc_origen?.valor;
  const tipo = el("select", {},
    el("option", { value: "prueba", textContent: "Prueba de esfuerzo" }),
    el("option", { value: "configuracion", textContent: "Configuración (reloj o a mano)" }));
  tipo.value = origen?.tipo ?? "prueba";
  const deDonde = el("label", { className: "campo" }, el("span", { textContent: "De dónde salen" }), tipo);
  const mes = campo("Mes de la prueba", origen?.mes ?? "", "month");
  const verMes = () => { mes.hidden = tipo.value !== "prueba"; };
  tipo.addEventListener("change", verMes);
  verMes();
  const desde = campo("Desde", hoyISO, "date");
  const aviso = el("p", { className: "aviso", hidden: true });
  const guardar = el("button", { type: "button", className: "principal", textContent: "Guardar" });
  const cancelar = el("button", { type: "button", textContent: "Cancelar" });
  cancelar.addEventListener("click", () => { abierto = null; mensaje(""); pintar(); });
  guardar.addEventListener("click", async () => {
    if (!desde.entrada.value) { aviso.textContent = "Di desde qué día vale."; aviso.hidden = false; return; }
    const datos = {
      fc_max: crudo(max.entrada) || null,
      fc_reposo: crudo(reposo.entrada) || null,
      zonas_fc: zonas.map(([d, h]) => [crudo(d.entrada) || null, crudo(h.entrada) || null]),
      fc_origen: tipo.value === "prueba" ? { tipo: "prueba", mes: mes.entrada.value || null } : { tipo: "configuracion" },
    };
    guardar.disabled = true;
    const { ok, datos: r } = await api("/api/ajustes", { datos, desde: desde.entrada.value });
    guardar.disabled = false;
    if (!ok) { aviso.textContent = r.error ?? "No se ha podido guardar."; aviso.hidden = false; return; }
    abierto = null;
    vista = r.ajustes;
    mensaje(`Guardado: pulso y zonas ${desdeTexto(r.desde)}.`, "bien");
    pintar();
  });
  setTimeout(() => max.entrada.focus(), 0);
  return el("article", { className: "tarjeta nueva" },
    el("div", { className: "fila dos" }, max, reposo),
    el("p", { className: "suave nota", textContent: "Cinco zonas seguidas, sin huecos: la 1 empieza en tu FC en reposo y la 5 acaba en tu FC máxima." }),
    el("div", { className: "zonas-pulso" }, ...zonas.map(([d, h]) => el("div", { className: "fila dos" }, d, h))),
    el("div", { className: "fila dos" }, deDonde, mes), desde, aviso, el("div", { className: "acciones" }, guardar, cancelar));
}

// -- races ----------------------------------------------------------------------------

function fichaCarrera(c) {
  const nombre = campo("Carrera", c?.nombre, "text");
  const dia = campo("Fecha", c?.fecha, "date");
  const dias = campo("Días de mantenimiento antes", c?.dias_mantenimiento ?? 2, "text", numerico("numeric"));
  const aviso = el("p", { className: "aviso", hidden: true });
  const avisar = (t) => { aviso.textContent = t; aviso.hidden = !t; };
  const guardar = el("button", { type: "button", className: "principal", textContent: "Guardar" });
  const cancelar = el("button", { type: "button", textContent: "Cancelar" });
  const acciones = el("div", { className: "acciones" }, guardar, cancelar);
  cancelar.addEventListener("click", () => { carreraAbierta = null; mensaje(""); pintar(); });
  guardar.addEventListener("click", async () => {
    guardar.disabled = true;
    const cuerpo = { nombre: nombre.entrada.value, fecha: dia.entrada.value, dias_mantenimiento: crudo(dias.entrada) };
    const { ok, datos } = await api(c ? `/api/carrera/${c.id}` : "/api/carrera", cuerpo);
    guardar.disabled = false;
    if (!ok) { avisar(datos.error ?? "No se ha podido guardar."); return; }
    carreraAbierta = null;
    vista = datos.ajustes;
    mensaje(`${c ? "Cambiada" : "Añadida"}: ${datos.carrera.nombre}, el ${fecha(datos.carrera.fecha)}.`, "bien");
    pintar();
  });
  const tarjeta = el("article", { className: "tarjeta nueva" }, nombre, el("div", { className: "fila dos" }, dia, dias),
    aviso, acciones);
  if (c) { // removing asks first
    const quitar = el("button", { type: "button", className: "peligro", textContent: "Quitar carrera" });
    const pregunta = el("div", { className: "confirmar-borrado", hidden: true },
      el("p", { textContent: `¿Quitar ${c.nombre}?` }));
    const si = el("button", { type: "button", className: "peligro principal", textContent: "Sí, quitar" });
    const no = el("button", { type: "button", textContent: "No" });
    pregunta.append(el("div", { className: "acciones" }, si, no));
    const preguntar = (abierta) => { pregunta.hidden = !abierta; acciones.hidden = abierta; quitar.hidden = abierta; };
    quitar.addEventListener("click", () => { avisar(""); preguntar(true); si.focus(); });
    no.addEventListener("click", () => preguntar(false));
    si.addEventListener("click", async () => {
      si.disabled = true;
      const { ok, datos } = await api(`/api/carrera/${c.id}/quitar`, { confirmado: true });
      si.disabled = false;
      if (!ok) { preguntar(false); avisar(datos.error ?? "No se ha podido quitar."); return; }
      carreraAbierta = null;
      vista = datos.ajustes;
      mensaje(`Quitada: ${datos.carrera.nombre}.`, "bien");
      pintar();
    });
    tarjeta.append(quitar, pregunta);
  } else {
    setTimeout(() => nombre.entrada.focus(), 0);
  }
  return tarjeta;
}

function filaCarrera(c) {
  const antes = c.dias_mantenimiento === 1 ? "1 día" : `${c.dias_mantenimiento} días`;
  const fila = el("button", { type: "button", className: "ajuste" },
    el("span", { className: "que" }, c.nombre, el("span", { textContent: `${fecha(c.fecha)} · ${antes} de mantenimiento antes` })),
    el("span", { className: "chev", textContent: "›" }));
  fila.setAttribute("aria-expanded", String(carreraAbierta === c.id));
  fila.addEventListener("click", () => {
    carreraAbierta = carreraAbierta === c.id ? null : c.id;
    abierto = null;
    mensaje("");
    pintar();
  });
  return carreraAbierta === c.id ? [fila, fichaCarrera(c)] : [fila];
}

// -- the page -------------------------------------------------------------------------

function planDeHoy(plan) {
  if (plan.objetivo_pct === null) return "Hoy: sin plan fijado.";
  const motivo = plan.motivo.startsWith("carrera ") ? ` (mantenimiento por la ${plan.motivo})` : "";
  const limite = plan.limite_saludable_pct === null ? "sin límite saludable" : `límite saludable ${pct(plan.limite_saludable_pct)}`;
  return `Hoy: ${plan.objetivo_pct === 0 ? "mantenimiento, 0 %" : pct(plan.objetivo_pct, true)}${motivo} · ${limite}.`;
}

// Unit 122 (R-382): «38 años · 1,78 m · 71,4 kg» and «Maratón de Valencia en 4 días» (what is known of it).
const metros = formatoNumero({ minimumFractionDigits: 2, maximumFractionDigits: 2 });
function pintarCabecera() {
  const edad = vista.vigentes.edad?.valor;
  const altura = vista.vigentes.altura_cm?.valor;
  const datos = [];
  if (edad !== null && edad !== undefined) datos.push(`${numero.format(edad)} años`);
  if (altura !== null && altura !== undefined) datos.push(`${metros.format(altura / 100)} m`);
  if (ultimoPeso !== null) datos.push(`${kilos.format(ultimoPeso)} kg`);
  $("cabecera-datos").textContent = datos.length ? datos.join(" · ") : "Pon tu edad y tu altura en Perfil";
  const dias = (iso) => Math.round((new Date(`${iso}T12:00:00`) - new Date(`${hoyISO}T12:00:00`)) / 86_400_000);
  const proxima = vista.carreras.filter((c) => c.fecha >= hoyISO).sort((a, b) => a.fecha.localeCompare(b.fecha))[0];
  $("cabecera-carrera").hidden = !proxima;
  if (!proxima) return;
  const n = dias(proxima.fecha);
  $("cabecera-carrera").textContent = n === 0 ? `${proxima.nombre} hoy` : n === 1 ? `${proxima.nombre} mañana`
    : `${proxima.nombre} en ${n} días`;
}

async function cargarPeso() {
  const { ok, datos } = await api(`/api/peso?hasta=${hoyISO}`);
  if (!ok || !datos.pesos.length) return;
  ultimoPeso = [...datos.pesos].sort((a, b) => a.dia.localeCompare(b.dia)).at(-1).kg;
  pintarCabecera();
}

function pintar() {
  pintarCabecera();
  for (const seccion of ["perfil", "plan"]) {
    $(seccion).replaceChildren(...DATOS.filter((d) => d.seccion === seccion).flatMap(filaDato));
  }
  $("pulso").replaceChildren(...filasPulso());
  $("plan-hoy").textContent = planDeHoy(vista.plan);
  $("pregunta-limite").replaceChildren(...(preguntaLimite ? [fichaLimite()] : []));
  $("carreras").replaceChildren(...vista.carreras.flatMap(filaCarrera));
  $("sin-carreras").hidden = vista.carreras.length > 0 || carreraAbierta === "nueva";
  $("carrera-nueva").replaceChildren(...(carreraAbierta === "nueva" ? [fichaCarrera(null)] : []));
  $("anadir-carrera").hidden = carreraAbierta === "nueva";
}

async function cargar() {
  const { ok, datos } = await api("/api/ajustes");
  if (!ok) { mensaje(datos.error ?? "No he podido cargar los ajustes.", "error"); return; }
  vista = datos;
  hoyISO = datos.fecha;
  pintar();
  cargarPeso(); // unit 122: the header
  cargarCalendario(); // unit 043
  cargarStrava(); // unit 102
  cargarCoach(); // unit 080
}

// -- unit 102 (REC-46, S-96): Ajustes › Strava ------------------------------------------------------------------------

let strava = null; // last /api/strava answer
let stravaOcupado = false;

function pintarStrava(nuevo) {
  if (nuevo) strava = nuevo;
  if (!strava) return;
  const s = strava;
  const filas = [el("div", { id: "strava-estado", className: "ajuste estado" },
    el("span", { className: "que", textContent: s.texto.charAt(0).toUpperCase() + s.texto.slice(1) }))];
  if (s.error) filas.push(el("p", { id: "strava-error", className: "aviso", role: "alert", textContent: s.error }));
  if (s.falta) filas.push(el("p", { className: "suave nota-grupo", textContent: s.falta }));
  if (!s.conectado || (s.error && s.error.includes("vuelve a conectar"))) {
    const texto = s.conectado ? "Volver a conectar" : "Conectar Strava";
    const boton = el("button", { type: "button", className: "ajuste accion" },
      el("span", { className: "que", textContent: stravaOcupado ? "Di que sí en Strava, en el navegador del PC…" : texto }));
    boton.disabled = stravaOcupado || !s.configurado;
    boton.addEventListener("click", async () => {
      stravaOcupado = true;
      mensaje("");
      pintarStrava(null);
      const { ok, datos } = await api("/api/strava/conectar", {});
      stravaOcupado = false;
      if (!ok) mensaje(datos.error ?? "No se ha podido hablar con Strava.", "error");
      else if (datos.error) mensaje(`Conectado, pero no se pudieron leer tus zapatillas: ${datos.error}.`, "error");
      else mensaje("Conectado: tus zapatillas ya están en Fitness.", "bien");
      cargarStrava();
    });
    filas.push(boton);
  }
  $("strava").replaceChildren(...filas);
}

async function cargarStrava() {
  const { ok, datos } = await api("/api/strava");
  if (ok) pintarStrava(datos);
}

// -- unit 043: Ajustes › Google Calendar (R1, R4, R6); unit 062: «Desconectar» ---------------------------------

const hora = formatoFecha({ hour: "2-digit", minute: "2-digit" });
let calendarioOcupado = ""; // the text of the button while a request is on its way

function actualizado(iso) {
  if (!iso) return "aún sin actualizar";
  const cuando = new Date(iso);
  const dia = iso.slice(0, 10) === hoyISO ? "hoy" : `el ${diaMesCorto.format(cuando)}`;
  return `actualizado ${dia} a las ${hora.format(cuando)}`;
}

const HECHO_CALENDARIO = {
  conectar: "Conectado: tus sesiones van al calendario TriData.",
  sincronizar: "Calendario al día.",
  desconectar: "Desconectado: el calendario TriData se queda en tu Google, pero ya no se actualiza.",
};

// unit 062 (R4): «Desconectar» asks first (`pregunta`); its `aviso` says if Google did not withdraw the permission
function botonCalendario(texto, ruta, espera, pregunta = "") {
  const boton = el("button", { type: "button", className: "ajuste accion" },
    el("span", { className: "que", textContent: calendarioOcupado === texto ? espera : texto }));
  boton.dataset.calendario = ruta;
  boton.disabled = Boolean(calendarioOcupado);
  boton.addEventListener("click", async () => {
    if (pregunta && !confirm(pregunta)) return;
    calendarioOcupado = texto;
    mensaje("");
    pintarCalendario(null);
    const { ok, datos } = await api(`/api/calendario/${ruta}`, {});
    calendarioOcupado = "";
    if (!ok) mensaje(datos.error ?? "No se ha podido hablar con Google Calendar.", "error");
    else if (datos.aviso) mensaje(datos.aviso, "error");
    else if (!datos.error) mensaje(HECHO_CALENDARIO[ruta], "bien");
    cargarCalendario();
  });
  return boton;
}

let calendario = null; // last /api/calendario answer

function pintarCalendario(nuevo) {
  if (nuevo) calendario = nuevo;
  if (!calendario) return;
  const c = calendario;
  const fila = el("div", { id: "calendario-estado", className: "ajuste estado" },
    el("span", { className: "que" }, c.texto.charAt(0).toUpperCase() + c.texto.slice(1),
      c.conectado ? el("span", { textContent: actualizado(c.ultima) }) : null));
  const filas = [fila];
  if (c.error) filas.push(el("p", { id: "calendario-error", className: "aviso", role: "alert", textContent: c.error }));
  if (!c.conectado && !c.configurado) {
    filas.push(el("p", { className: "suave nota-grupo",
      textContent: "Para conectarlo, pon en .env TRIDATA_GOOGLE_CLIENTE con la ruta del JSON del cliente de Google." }));
  }
  if (!c.conectado || (c.error && c.error.includes("vuelve a conectar"))) {
    filas.push(botonCalendario(c.conectado ? "Volver a conectar" : "Conectar Google Calendar", "conectar",
      "Entra con tu cuenta en el navegador del PC…"));
  }
  if (c.conectado) {
    filas.push(botonCalendario("Sincronizar ahora", "sincronizar", "Sincronizando…"));
    filas.push(botonCalendario("Desconectar", "desconectar", "Desconectando…",
      "El calendario TriData se queda en tu Google, pero dejará de actualizarse. ¿Desconectar Google Calendar?"));
  }
  $("calendario").replaceChildren(...filas);
}

async function cargarCalendario() {
  const { ok, datos } = await api("/api/calendario");
  if (ok) pintarCalendario(datos);
}

// -- unit 080 (R-224 · C-278, C-279): «Lo que ha hecho el coach», only to look at ----------------------------------

const cuando = formatoFecha({ weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const PAPEL = { entrenador: "Entrenador", nutricionista: "Nutricionista", fisio: "Fisio", psicologo: "Psicólogo",
  asistente: "Asistente" };

// unit 179 (R-563, R-564 · C-732): each row signed by its name (Watt, Joule, Hooke, Pascal: `quien`, from the server),
// «nota» when it is a note of the team, then the role and when; a row of before the four keeps only its role
function filaCoach(c) {
  const firma = [c.quien, c.nota ? "nota" : null, PAPEL[c.papel] ?? "Coach", cuando.format(new Date(c.hora))];
  return el("div", { className: `ajuste estado cambio-coach${c.nota ? " nota-equipo" : ""}` },
    el("span", { className: "que" }, c.texto, el("span", { className: "firma", textContent: firma.filter(Boolean).join(" · ") })));
}

async function cargarCoach() {
  const { ok, datos } = await api("/api/coach");
  if (!ok) {
    $("coach").replaceChildren(el("p", { className: "suave nota-grupo", textContent: "No he podido cargar lo que ha hecho el coach." }));
    return;
  }
  $("coach").replaceChildren(...(datos.cambios.length ? datos.cambios.map(filaCoach)
    : [el("p", { id: "coach-vacio", className: "suave nota-grupo", textContent: "El coach aún no ha hecho ningún cambio desde el PC." })]));
}

$("anadir-carrera").addEventListener("click", () => { carreraAbierta = "nueva"; abierto = null; mensaje(""); pintar(); });

// -- unit 120 (R-370 · C-469): the theme of this phone -----------------------------------------------------------------

const CLAVE_TEMA = "tridata.tema";

function ponerTema(oscuro) {
  if (oscuro) document.documentElement.dataset.tema = "oscuro";
  else delete document.documentElement.dataset.tema;
  document.querySelector('meta[name="color-scheme"]')?.setAttribute("content", oscuro ? "dark" : "light");
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", oscuro ? "#000000" : "#f3f5f9");
  $("tema-oscuro").setAttribute("aria-checked", String(oscuro));
}

$("tema-oscuro").addEventListener("click", () => {
  const oscuro = document.documentElement.dataset.tema !== "oscuro";
  ponerTema(oscuro);
  try { localStorage.setItem(CLAVE_TEMA, oscuro ? "oscuro" : "claro"); } catch { /* private mode: only for this visit */ }
});
ponerTema(document.documentElement.dataset.tema === "oscuro");
window.addEventListener("pageshow", () => {
  let oscuro = false;
  try { oscuro = localStorage.getItem(CLAVE_TEMA) === "oscuro"; } catch { /* private mode: light */ }
  ponerTema(oscuro);
});
cargar();
