// Unit 162 (REC-81 of `apuntar-fuerza`: R-470..R-477, R-499, G-89, G-90): the session of strength in the phone, a
// screen of Fitness at `#fitness/fuerza/AAAA-MM-DD[/ID]` (data-vista="fuerza" of #fitness-forma, like Tu forma).
// Hoy, Fitness and the plan lead here (`abrirFuerza`). On top what Garmin brought (time and HR), then what was done
// exercise by exercise with its label against the time before (green up, grey equal, orange down or skipped, purple
// record), what the plan foresaw, and «Repetir la última» / «Apuntar». «Apuntar» is a form of cards (series, reps
// and kg in big figures; distinct series; body weight; «no lo hice» with a note; the names already used proposed
// under the field); «Guardar» keeps it at once (POST /api/fuerza/sesion, origin «tú»). A tap on an exercise opens
// from the bottom its progression (a <dialog>: the chart of fuerza-grafica.js and its last times). The server
// writes every text and number; this only paints.

import { valorCampo } from "./formato.js"; // unit 153: every number through formato.js
import { pulsoDeSesion } from "./fitness.js"; // unit 162: the curve of the HR, the one of Tus semanas
import { graficaProgresion } from "./fuerza-grafica.js";

const $ = (id) => document.getElementById(id);
let api = null; // app.js's `api` (it keeps the «sin conexión» notice)
let datos = null; // the last answer of GET /api/fuerza/sesion
let ruta = null; // {dia, actividad} on screen
let peticion = 0; // drops a late answer
let desdeLaApp = false; // the screen was opened from Hoy, Fitness or the plan: «‹» goes back in history
let nombres = []; // [{nombre, ultima}] for the suggestions and «‹ última»
let copiado = null; // «Copiado de la última (lunes 19)…» while the form shows what «Repetir» brought
let confirmandoQuitar = false;

function el(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  Object.assign(nodo, props);
  for (const hijo of hijos) if (hijo !== null && hijo !== undefined && hijo !== false) nodo.append(hijo);
  return nodo;
}

const boton = (clase, texto, alPulsar, props = {}) => {
  const b = el("button", { type: "button", className: clase, textContent: texto, ...props });
  if (alPulsar) b.addEventListener("click", alPulsar);
  return b;
};

// G-90 on the phone: lower case, no accents, single spaces
const normal = (t) => t.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().split(/\s+/).filter(Boolean).join(" ");

export const enFuerza = () => location.hash.startsWith("#fitness/fuerza/");
export const rutaFuerza = (dia, actividad = null) => `#fitness/fuerza/${dia}${actividad ? `/${encodeURIComponent(actividad)}` : ""}`;

// From Hoy, Fitness or the plan: the session of strength of that day (and of that activity of Garmin, if known)
export function abrirFuerza(dia, actividad = null) {
  desdeLaApp = true;
  location.hash = rutaFuerza(dia, actividad);
}

function leerRuta() {
  const m = /^#fitness\/fuerza\/(\d{4}-\d{2}-\d{2})(?:\/([^/]+))?$/.exec(location.hash);
  return m ? { dia: m[1], actividad: m[2] ? decodeURIComponent(m[2]) : null } : null;
}

export function iniciarFuerza(opciones) {
  ({ api } = opciones);
  $("fuerza-volver").addEventListener("click", volver);
  $("fuerza-repetir").addEventListener("click", repetirLaUltima);
  $("fuerza-apuntar").addEventListener("click", () => abrirFormulario(datos.ejercicios.map(deLaSesion)));
  $("fuerza-lista").addEventListener("click", (evento) => {
    const fila = evento.target.closest("button.ej");
    if (fila) abrirHoja(fila.dataset.nombre);
  });
  const form = $("fuerza-form");
  form.noValidate = true;
  form.addEventListener("submit", (evento) => { evento.preventDefault(); guardar(); });
  $("fuerza-cancelar").addEventListener("click", cerrarFormulario);
  $("fuerza-quitar-si").addEventListener("click", () => { confirmandoQuitar = true; guardar(); });
  $("fuerza-mas").addEventListener("click", () => {
    const tarjeta = tarjetaEjercicio({ nombre: "", series: [], peso_corporal: false, no_hecho: false, nota: "" });
    $("fuerza-ejercicios").append(tarjeta);
    tarjeta.querySelector(".ej-nombre").focus();
  });
  const hoja = $("fuerza-hoja");
  $("fh-cerrar").addEventListener("click", () => hoja.close());
  hoja.querySelector(".asa").addEventListener("click", () => hoja.close());
  hoja.addEventListener("click", (evento) => { if (evento.target === hoja) hoja.close(); }); // a tap outside
  window.addEventListener("hashchange", () => { if (!enFuerza() && hoja.open) hoja.close(); }); // it lives outside the screen
}

function volver() {
  if ($("fuerza-hoja").open) $("fuerza-hoja").close();
  if (desdeLaApp && history.length > 1) history.back();
  else location.hash = "#fitness";
}

// fitness.js calls it whenever the address is a session of strength
export async function cargarFuerza() {
  const pedida = leerRuta();
  if (!pedida) return;
  if (ruta && ruta.dia === pedida.dia && ruta.actividad === pedida.actividad && datos) return;
  ruta = pedida;
  cerrarFormulario();
  if ($("fuerza-hoja").open) $("fuerza-hoja").close();
  $("fuerza-sesion").setAttribute("aria-busy", "true");
  $("fuerza-titulo").textContent = "Fuerza";
  $("fuerza-fecha").textContent = "";
  const mia = ++peticion;
  const q = `dia=${pedida.dia}${pedida.actividad ? `&actividad=${encodeURIComponent(pedida.actividad)}` : ""}`;
  const [sesion, usados] = await Promise.all([api(`/api/fuerza/sesion?${q}`), api(`/api/fuerza/nombres?antes=${pedida.dia}`)]);
  if (mia !== peticion) return;
  $("fuerza-sesion").removeAttribute("aria-busy");
  nombres = usados.ok ? usados.datos.nombres : [];
  if (!sesion.ok) {
    datos = null;
    pintarError(sesion.datos.error ?? "No he podido abrir esta sesión.");
    return;
  }
  pintar(sesion.datos);
  window.scrollTo(0, 0);
}

function pintarError(texto) {
  $("fuerza-aviso").textContent = texto;
  $("fuerza-aviso").hidden = false;
  for (const id of ["fuerza-elegir", "fuerza-caja-sesion", "fuerza-caja-pulso", "fuerza-hecho", "fuerza-caja-previsto", "fuerza-botones"]) $(id).hidden = true;
}

// -- the session (R1, R9) ----------------------------------------------------------------------------------------------

function cifra(nombre, valor, unidad = null) {
  return el("div", { className: "cifra-fuerza" }, el("small", { textContent: nombre }),
    el("b", { className: "num" }, valor, unidad ? el("i", { textContent: unidad }) : null));
}

function pintar(d) {
  datos = d;
  ruta = { dia: d.dia, actividad: leerRuta()?.actividad ?? null };
  $("fuerza-fecha").textContent = d.fecha_hora;
  $("fuerza-titulo").textContent = d.titulo;
  const aviso = $("fuerza-aviso");
  aviso.textContent = d.aviso_garmin ?? "";
  aviso.hidden = !d.aviso_garmin;
  aviso.className = d.sin_garmin ? "nota-garmin" : "aviso";
  // two sessions of strength that day and none chosen: which one is it (R4)
  const elegir = $("fuerza-elegir");
  elegir.hidden = !(d.actividad === null && d.sesiones.length > 1);
  elegir.replaceChildren(...d.sesiones.map((s) => boton("opcion-fuerza", textoSesion(s),
    () => { location.hash = rutaFuerza(d.dia, s.actividad_id); })));
  $("fuerza-caja-sesion").hidden = false;
  const c = d.cifras, g = d.garmin;
  const hay = Boolean(d.registro);
  $("fuerza-cifras").replaceChildren(
    cifra("Tiempo", g ? String(g.minutos) : "—", g ? "min" : null),
    cifra("Series", hay ? String(c.series) : "—"),
    cifra("Volumen", hay ? c.volumen.valor : "—", hay ? c.volumen.unidad : null),
    cifra("Pulso", g?.pulso ? String(g.pulso) : "—"));
  $("fuerza-fuente").textContent = d.fuente;
  pintarPulso(d.garmin?.actividad_id ?? null);
  $("fuerza-hecho").hidden = false;
  $("fuerza-quien").textContent = d.quien ?? "";
  $("fuerza-vacio").textContent = d.vacio ?? "";
  $("fuerza-vacio").hidden = hay;
  $("fuerza-lista").replaceChildren(...d.ejercicios.map(filaEjercicio));
  $("fuerza-caja-previsto").hidden = !d.previsto.length;
  $("fuerza-previsto").replaceChildren(...d.previsto.map((p) => el("p", { className: "previsto-fuerza" },
    el("b", { textContent: `${p.titulo}.` }), p.texto ? ` ${p.texto}` : "")));
  $("fuerza-botones").hidden = false;
  $("fuerza-repetir").hidden = hay || !d.hay_ultima;
  $("fuerza-apuntar").textContent = hay ? "Editar" : "Apuntar";
}

// the card «Pulso» under «La sesión»: the curve of Garmin's HR of that session, if it has one
async function pintarPulso(actividad) {
  const tarjeta = $("fuerza-caja-pulso");
  const caja = $("fuerza-pulso");
  if (tarjeta.dataset.actividad === actividad && !tarjeta.hidden) return; // already painted (after «Guardar»)
  tarjeta.dataset.actividad = actividad ?? "";
  caja.replaceChildren();
  tarjeta.hidden = !actividad;
  if (!actividad) return;
  const mia = peticion;
  const hay = await pulsoDeSesion(actividad, caja);
  if (mia !== peticion || tarjeta.dataset.actividad !== actividad) return;
  tarjeta.hidden = !hay;
}

const textoSesion = (s) => [s.nombre, s.hora, `${s.minutos} min`].filter(Boolean).join(" · ");

function filaEjercicio(e) {
  const fila = el("button", { type: "button", className: e.no_hecho ? "ej saltado" : "ej" });
  fila.dataset.nombre = e.nombre;
  fila.setAttribute("aria-label", `${e.texto}. ${e.comparado.texto}. Ver su progresión`);
  const etiqueta = el("span", { className: `etiqueta ${e.comparado.tipo}`, textContent: e.comparado.texto });
  fila.append(el("span", { className: "nom", textContent: e.nombre }),
    el("span", { className: "delta" }, e.carga ? el("b", { className: "num", textContent: e.carga.texto }) : null, etiqueta));
  if (!e.no_hecho) {
    fila.append(el("span", { className: "series" }, el("span", { className: "chip", textContent: e.series_texto }),
      el("span", { className: `chip${e.peso_corporal ? "" : " kg"}`, textContent: e.kg_texto })));
  }
  if (e.nota) fila.append(el("span", { className: "nota", textContent: e.nota }));
  return fila;
}

// -- «Repetir la última» and «Apuntar» (R2, R3, R4, R8) ---------------------------------------------------------------

const deLaSesion = (e) => ({ nombre: e.nombre, series: e.series, peso_corporal: e.peso_corporal, no_hecho: e.no_hecho,
  nota: e.nota ?? "", ultima: e.ultima });

async function repetirLaUltima() {
  const b = $("fuerza-repetir");
  b.disabled = true;
  const { ok, datos: ultima } = await api(`/api/fuerza/ultima?antes=${datos.dia}`);
  b.disabled = false;
  if (!ok || !ultima) { pintarError("No hay ninguna sesión apuntada antes para copiar."); return; }
  copiado = `Copiado de la última (${ultima.dia_texto}): cambia solo lo distinto.`;
  abrirFormulario(ultima.ejercicios);
}

function abrirFormulario(ejercicios) {
  confirmandoQuitar = false;
  const g = datos.garmin;
  $("fuerza-ligado").textContent = g
    ? `Ligado a «${g.nombre} ${g.minutos} min» de Garmin, ${datos.dia_texto.toLowerCase()}`
    : `${datos.dia_texto} · ${datos.sesiones.length > 1 ? "elegirás la sesión al guardar" : "sin actividad de Garmin"}`;
  $("fuerza-copiado").textContent = copiado ?? "";
  $("fuerza-copiado").hidden = !copiado;
  $("fuerza-form-error").hidden = true;
  $("fuerza-elegir-form").hidden = true;
  $("fuerza-confirmar").hidden = true;
  $("fuerza-ejercicios").replaceChildren(...(ejercicios.length ? ejercicios
    : [{ nombre: "", series: [], peso_corporal: false, no_hecho: false, nota: "" }]).map(tarjetaEjercicio));
  $("fuerza-sesion").hidden = true;
  $("fuerza-form").hidden = false;
  window.scrollTo(0, 0);
}

function cerrarFormulario() {
  copiado = null;
  $("fuerza-form").hidden = true;
  $("fuerza-sesion").hidden = false;
}

const ultimaDe = (nombre) => nombres.find((n) => normal(n.nombre) === normal(nombre))?.ultima ?? null;
const textoNumero = (n) => valorCampo(n); // 57.5 → «57,5» (unit 153: formato.js)

function campoGrande(clase, etiqueta, valor, modo = "numeric") {
  const entrada = el("input", { className: `${clase} entrada-grande num`, value: valor, inputMode: modo,
    autocomplete: "off", ariaLabel: etiqueta });
  return [el("label", { className: "campo-grande" }, el("small", { textContent: etiqueta }), entrada), entrada];
}

function filaSerie(reps = "", kg = "") {
  const [cReps] = campoGrande("serie-reps", "Reps", textoNumero(reps));
  const [cKg] = campoGrande("serie-kg", "Kg", textoNumero(kg), "decimal");
  const quitar = boton("quitar-serie", "×", (ev) => ev.currentTarget.closest(".serie-fila").remove(),
    { ariaLabel: "Quitar esta serie" });
  return el("div", { className: "serie-fila" }, cReps, cKg, quitar);
}

// One card per exercise: name, Series × Reps × Kg (or one row per series), body weight, «no lo hice» and its note
function tarjetaEjercicio(e) {
  const tarjeta = el("div", { className: "tarjeta ej-form" });
  const nombre = el("input", { className: "ej-nombre", value: e.nombre ?? "", placeholder: "Ejercicio", autocomplete: "off",
    ariaLabel: "Nombre del ejercicio", enterKeyHint: "next" });
  const recuerdo = el("span", { className: "chip ej-ultima" });
  const sugerencias = el("div", { className: "sugerencias", role: "listbox", ariaLabel: "Ejercicios ya usados" });
  const quitar = boton("ej-quitar", "×", () => tarjeta.remove(), { ariaLabel: "Quitar este ejercicio" });
  const ponerRecuerdo = () => {
    const u = e.ultima && normal(nombre.value) === normal(e.nombre ?? "") ? e.ultima : ultimaDe(nombre.value);
    recuerdo.textContent = u ? `‹ última: ${u}` : "";
    recuerdo.hidden = !u;
  };
  const proponer = () => {
    const clave = normal(nombre.value);
    const hay = clave ? nombres.filter((n) => normal(n.nombre).includes(clave) && normal(n.nombre) !== clave).slice(0, 4) : [];
    sugerencias.replaceChildren(...hay.map((n) => boton("sugerencia", n.nombre, () => {
      nombre.value = n.nombre;
      sugerencias.replaceChildren();
      ponerRecuerdo();
    }, { role: "option" })));
  };
  nombre.addEventListener("input", () => { proponer(); ponerRecuerdo(); });
  nombre.addEventListener("blur", () => setTimeout(() => { if (!tarjeta.contains(document.activeElement)) sugerencias.replaceChildren(); }, 150));

  const series = e.series ?? [];
  const iguales = series.length > 0 && series.every((s) => s.reps === series[0].reps && s.kg === series[0].kg);
  const [cSeries] = campoGrande("ej-series", "Series", series.length ? String(series.length) : "");
  const [cReps] = campoGrande("ej-reps", "Reps", series.length ? String(series[0].reps) : "");
  const [cKg] = campoGrande("ej-kg", "Kg", series.length ? textoNumero(series[0].kg) : "", "decimal");
  const rejilla = el("div", { className: "ej-iguales" }, cSeries, cReps, cKg);
  const filas = el("div", { className: "ej-filas" }, ...(iguales ? [] : series.map((s) => filaSerie(s.reps, s.kg))));
  const otraSerie = boton("otra-serie", "+ Serie", () => filas.append(filaSerie()));
  const distintasCaja = el("div", { className: "ej-distintas-caja" }, filas, otraSerie);
  const distintas = boton("ej-distintas enlace-fuerza", "Series distintas (10 / 8 / 6)", () => {
    const n = Math.max(1, Math.min(20, Number(tarjeta.querySelector(".ej-series").value) || 3));
    const reps = tarjeta.querySelector(".ej-reps").value, kg = tarjeta.querySelector(".ej-kg").value;
    filas.replaceChildren(...Array.from({ length: n }, () => filaSerie(reps, kg)));
    modo("distintas");
  });
  const iguala = boton("ej-iguales-boton enlace-fuerza", "Todas iguales", () => modo("iguales"));
  const corporal = boton("ej-corporal interruptor-fuerza", "peso corporal", () => {
    corporal.setAttribute("aria-pressed", String(corporal.getAttribute("aria-pressed") !== "true"));
    pintarEstado();
  }, { ariaPressed: String(Boolean(e.peso_corporal)) });
  const noHecho = boton("ej-no-hecho interruptor-fuerza", "no lo hice", () => {
    noHecho.setAttribute("aria-pressed", String(noHecho.getAttribute("aria-pressed") !== "true"));
    pintarEstado();
  }, { ariaPressed: String(Boolean(e.no_hecho)) });
  const nota = el("input", { className: "ej-nota", value: e.nota ?? "", placeholder: "Nota (opcional)", autocomplete: "off",
    ariaLabel: "Nota del ejercicio" });
  const error = el("p", { className: "aviso ej-error", role: "alert", hidden: true });
  const cuerpo = el("div", { className: "ej-cuerpo" }, rejilla, distintasCaja);
  const opciones = el("div", { className: "ej-opciones" }, distintas, iguala, corporal, noHecho);

  function modo(cual) {
    tarjeta.dataset.modo = cual;
    pintarEstado();
  }
  function pintarEstado() {
    const saltado = noHecho.getAttribute("aria-pressed") === "true";
    const sinKg = corporal.getAttribute("aria-pressed") === "true";
    const distintasOn = tarjeta.dataset.modo === "distintas";
    tarjeta.classList.toggle("saltado", saltado);
    tarjeta.classList.toggle("sin-kg", sinKg);
    cuerpo.hidden = saltado;
    rejilla.hidden = distintasOn;
    distintasCaja.hidden = !distintasOn;
    distintas.hidden = saltado || distintasOn;
    iguala.hidden = saltado || !distintasOn;
    corporal.hidden = saltado;
  }
  tarjeta.dataset.modo = iguales || !series.length ? "iguales" : "distintas";
  tarjeta.append(el("div", { className: "cab-ej-form" }, nombre, quitar), recuerdo, sugerencias, cuerpo, opciones, nota, error);
  ponerRecuerdo();
  pintarEstado();
  return tarjeta;
}

// The card as the server wants it; null for an empty card (nothing written in it)
function leerTarjeta(t) {
  const valor = (sel) => t.querySelector(sel).value.trim();
  const nombre = valor(".ej-nombre");
  const nota = valor(".ej-nota") || null;
  if (t.classList.contains("saltado")) return nombre || nota ? { nombre, no_hecho: true, nota } : null;
  const corporal = t.classList.contains("sin-kg");
  if (t.dataset.modo === "distintas") {
    const series = [...t.querySelectorAll(".serie-fila")].map((f) => {
      const s = { reps: f.querySelector(".serie-reps").value.trim() };
      if (!corporal) s.kg = f.querySelector(".serie-kg").value.trim() || null;
      return s;
    });
    if (!nombre && !series.some((s) => s.reps || s.kg)) return null;
    return { nombre, series, peso_corporal: corporal, nota };
  }
  const series = valor(".ej-series"), reps = valor(".ej-reps"), kg = valor(".ej-kg");
  if (!nombre && !series && !reps && !kg) return null;
  const fila = { nombre, series: series || null, reps: reps || null, peso_corporal: corporal, nota };
  if (!corporal) fila.kg = kg || null;
  return fila;
}

async function guardar(actividad = undefined) {
  const tarjetas = [...$("fuerza-ejercicios").querySelectorAll(".ej-form")];
  const enviadas = [], ejercicios = [];
  for (const t of tarjetas) {
    t.querySelector(".ej-error").hidden = true;
    const fila = leerTarjeta(t);
    if (fila) { enviadas.push(t); ejercicios.push(fila); }
  }
  const error = $("fuerza-form-error");
  error.hidden = true;
  if (!ejercicios.length && datos.registro && !confirmandoQuitar) { // emptying it removes it: say so first
    $("fuerza-confirmar").hidden = false;
    return;
  }
  if (!ejercicios.length && !datos.registro) {
    error.textContent = "Escribe al menos un ejercicio.";
    error.hidden = false;
    return;
  }
  const cuerpo = { dia: datos.dia, ejercicios };
  const elegida = actividad ?? datos.actividad;
  if (elegida) cuerpo.actividad = elegida;
  const b = $("fuerza-guardar");
  b.disabled = true;
  const { ok, estado, datos: respuesta } = await api("/api/fuerza/sesion", cuerpo);
  b.disabled = false;
  if (estado === 409 && respuesta.elegir) { // R4: two sessions of Garmin that day — which one
    const caja = $("fuerza-elegir-form");
    caja.replaceChildren(el("p", { className: "fuerte", textContent: respuesta.error }),
      ...respuesta.elegir.map((s) => boton("opcion-fuerza", textoSesion(s), () => guardar(s.actividad_id))));
    caja.hidden = false;
    caja.scrollIntoView({ block: "center" });
    return;
  }
  if (!ok) { // the reason next to its exercise; what was written stays
    const donde = Number.isInteger(respuesta.indice) ? enviadas[respuesta.indice] : null;
    const caja = donde ? donde.querySelector(".ej-error") : error;
    caja.textContent = respuesta.error ?? "No se ha podido guardar.";
    caja.hidden = false;
    (donde ?? caja).scrollIntoView({ block: "center" });
    return;
  }
  confirmandoQuitar = false;
  cerrarFormulario();
  if (respuesta.actividad && respuesta.actividad !== ruta.actividad) { // saved in the session chosen: its address
    ruta = { dia: respuesta.dia, actividad: respuesta.actividad };
    history.replaceState(null, "", rutaFuerza(respuesta.dia, respuesta.actividad));
  }
  pintar(respuesta);
  const usados = await api(`/api/fuerza/nombres?antes=${respuesta.dia}`);
  if (usados.ok) nombres = usados.datos.nombres;
}

// -- the sheet of the progression (R6, R7) -----------------------------------------------------------------------------

async function abrirHoja(nombre) {
  const hoja = $("fuerza-hoja");
  $("fh-titulo").textContent = nombre;
  for (const id of ["fh-record", "fh-cambio"]) $(id).hidden = true;
  $("fh-grande").textContent = "";
  $("fh-sub").textContent = "";
  $("fh-grafica").replaceChildren(el("p", { className: "suave", textContent: "Cargando…" }));
  $("fh-grafica").hidden = false;
  $("fh-aviso").hidden = true;
  $("fh-veces").replaceChildren();
  $("fh-veces-caja").hidden = true;
  if (!hoja.open) hoja.showModal();
  const { ok, datos: p } = await api(`/api/fuerza/ejercicio?nombre=${encodeURIComponent(nombre)}`);
  if (!hoja.open || $("fh-titulo").textContent !== nombre) return;
  if (!ok) {
    $("fh-grafica").hidden = true;
    $("fh-aviso").textContent = p.error ?? "No he podido leer su progresión.";
    $("fh-aviso").hidden = false;
    return;
  }
  pintarHoja(p);
}

function pintarHoja(p) {
  const unidad = p.unidad === "reps" ? "reps" : "kg";
  $("fh-titulo").textContent = p.nombre;
  $("fh-record").textContent = `récord ${p.record.texto.replace(/ (kg|reps)$/, "")}`;
  $("fh-record").hidden = p.puntos.length < 2;
  $("fh-grande").replaceChildren(p.ultima.texto, el("i", { textContent: ` ${unidad}` }));
  if (p.cambio) {
    $("fh-cambio").textContent = p.cambio.texto;
    $("fh-cambio").className = `etiqueta ${p.cambio.tipo}`;
  }
  $("fh-cambio").hidden = !p.cambio;
  $("fh-sub").textContent = unidad === "reps" ? "Las repeticiones de tu mejor serie, cada vez" : "La serie más pesada de cada vez";
  const caja = $("fh-grafica");
  const conGrafica = p.grafica || (p.puntos.length === 1 && unidad === "kg"); // R7: one time with kg, one point
  caja.hidden = !conGrafica;
  if (conGrafica) {
    caja.replaceChildren(graficaProgresion(p.puntos, { ancho: 330, alto: 176, unidad, record: p.record.indice }));
  }
  $("fh-aviso").textContent = p.aviso ?? "";
  $("fh-aviso").hidden = !p.aviso;
  $("fh-veces").replaceChildren(...p.ultimas.map((u) => el("tr", {},
    el("td", { textContent: u.fecha }), el("td", { textContent: u.series_texto }), el("td", { textContent: u.kg_texto }))));
  $("fh-veces-caja").hidden = false;
}
