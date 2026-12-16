// Unit 140 (REC-75, R-453, R-441..R-444): TriData on the computer, «Sesiones». The list of sessions with the drift of
// the HR in colour (GET /api/escritorio/sesiones), one session to the bottom (GET /api/escritorio/sesion/{id}) in
// three strips that move together (`escritorio-grafica.js`), the stretch chosen with the mouse
// (GET /api/escritorio/sesion/{id}/tramo), its laps and the blocks of the plan. Read only: nothing here writes.
// Unit 141 (R-454, R-455): over the strips the small view with the zoom window and the buttons from rep to rep; the
// table of repetitions and its short reading. The page (`escritorio.html`) is the 140's: these parts are built here.
// Unit 142 (REC-76): at /escritorio/tendencias the page shows «Tendencias» (`escritorio-tendencias.js`) instead; and
// /escritorio?sesion=ID[&dias=&deporte=] opens that session (a point of Tendencias leads here).
// Unit 143 (REC-77): at /escritorio/prediccion, «Predicción» (`escritorio-prediccion.js`).
// Unit 144 (REC-78): at /escritorio/nutricion, «Nutrición» (`escritorio-nutricion.js`).

import { diasLargos, mesesLargos } from "./formato.js";
import { coma, crearGrafica, crearVista, hms, marcaTiempo, mmss } from "./escritorio-grafica.js";
import { montarNutricion } from "./escritorio-nutricion.js";
import { montarPrediccion } from "./escritorio-prediccion.js";
import { montarTendencias } from "./escritorio-tendencias.js";
import { abrirFuerzaEscritorio } from "./escritorio-fuerza.js"; // unit 162: a session of strength

const DIAS = diasLargos();
const MESES = mesesLargos();
const SIN_DERIVA = "—";

const estado = {
  deporte: "correr", dias: 91, soloDeriva: false, sesiones: [], elegida: null, datos: null,
  eje: "tiempo", franjas: new Set(["pulso", "ritmo", "altura", "potencia"]), vueltas: "reloj", grafica: null,
  peticion: 0, peticionTramo: 0, vista: null, ventana: null, pedida: null,
};
const ANTES_S = 30; // a rep is shown with 30 s before it and 60 s after it
const DESPUES_S = 60;

const $ = (selector, raiz = document) => raiz.querySelector(selector);

function nuevo(etiqueta, clase, texto) {
  const e = document.createElement(etiqueta);
  if (clase) e.className = clase;
  if (texto != null) e.textContent = texto;
  return e;
}

async function pedir(url) {
  const r = await fetch(url, { headers: { Accept: "application/json" } });
  const cuerpo = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(cuerpo.error || `Error ${r.status}`);
  return cuerpo;
}

// -- words --------------------------------------------------------------------------------------------------------

function fecha(iso) {
  const [a, m, d] = iso.split("-").map(Number);
  return new Date(a, m - 1, d);
}

const fechaCorta = (iso) => {
  const f = fecha(iso);
  return `${DIAS[f.getDay()].slice(0, 3)} ${f.getDate()} ${MESES[f.getMonth()].slice(0, 3)}`;
};

const fechaLarga = (iso) => {
  const f = fecha(iso);
  const dia = DIAS[f.getDay()];
  return `${dia[0].toUpperCase()}${dia.slice(1)} ${f.getDate()} de ${MESES[f.getMonth()]}`;
};

const duracionCorta = (s) => (s >= 3600 ? marcaTiempo(s, true) : `${Math.round(s / 60)}′`);
const duracionLarga = (s) => (s >= 3600 ? hms(s) : mmss(s));
const pct = (d) => (d ? `${coma(d.pct, 1)} %` : SIN_DERIVA);
const km = (m) => (m ? `${coma(m / 1000, 1)} km` : "—");

function ritmo(ritmoSKm, kmh) {
  if (kmh != null) return `${coma(kmh, 1)} km/h`;
  return ritmoSKm != null ? `${mmss(ritmoSKm)} /km` : "—";
}

// -- the list (R2) ------------------------------------------------------------------------------------------------

async function cargarLista() {
  const lista = $("#lista-sesiones");
  lista.setAttribute("aria-busy", "true");
  try {
    const fuerza = estado.deporte === "fuerza"; // unit 162: «Fuerza» is «Todo» with only the strength
    const datos = await pedir(`/api/escritorio/sesiones?dias=${estado.dias}&deporte=${fuerza ? "todo" : estado.deporte}`);
    estado.sesiones = fuerza ? datos.sesiones.filter((s) => s.deporte === "fuerza") : datos.sesiones;
  } catch (e) {
    estado.sesiones = [];
    $(".lista-vacia").textContent = `No se han podido leer las sesiones: ${e.message}`;
  }
  lista.removeAttribute("aria-busy");
  pintarLista();
  if (estado.pedida) { // unit 142: the session asked in the address opens even outside the list
    const id = estado.pedida;
    estado.pedida = null;
    abrir(id);
    return;
  }
  const visibles = filtradas();
  if (!visibles.some((s) => s.actividad_id === estado.elegida)) {
    if (visibles.length) abrir(visibles[0].actividad_id);
    else vaciarSesion();
  }
}

const filtradas = () => estado.sesiones.filter((s) => !estado.soloDeriva || s.deriva);

function pintarLista() {
  const filas = $("#lista-sesiones .filas");
  const visibles = filtradas();
  filas.replaceChildren(...visibles.map((s) => {
    const b = nuevo("button", "sesion-fila");
    b.type = "button";
    b.dataset.id = s.actividad_id;
    b.setAttribute("role", "listitem");
    if (s.actividad_id === estado.elegida) b.classList.add("elegida");
    const arriba = nuevo("div", "fila-arriba");
    const nombre = nuevo("b", null, s.nombre);
    if (s.deporte === "fuerza") nombre.prepend(nuevo("span", "ico-fuerza", "F")); // unit 162: the purple «F»
    arriba.append(nombre, s.deporte === "fuerza" ? "" : nuevo("span", `chip-deriva deriva-${s.color}`, pct(s.deriva)));
    const partes = [fechaCorta(s.fecha)];
    if (s.km) partes.push(`${coma(s.km, 1)} km`);
    if (s.duracion_s) partes.push(duracionCorta(s.duracion_s));
    if (s.temperatura != null) partes.push(`${s.temperatura} °C`);
    if (s.del_plan) partes.push("del plan");
    b.append(arriba, nuevo("div", "fila-linea", partes.join(" · ")));
    b.addEventListener("click", () => abrir(s.actividad_id));
    return b;
  }));
  const vacia = $(".lista-vacia");
  if (!visibles.length && !vacia.textContent.startsWith("No se han podido")) {
    vacia.textContent = estado.soloDeriva && estado.sesiones.length
      ? "Ninguna sesión de este periodo tiene 20 minutos estables." : "No hay sesiones en este periodo.";
  }
  vacia.hidden = visibles.length > 0;
}

function marcarElegida() {
  for (const f of document.querySelectorAll(".sesion-fila")) {
    f.classList.toggle("elegida", f.dataset.id === estado.elegida);
  }
}

// -- one session (R3, R5, R6) -----------------------------------------------------------------------------------------

function vaciarSesion() {
  estado.elegida = null;
  $("#fuerza-escritorio").hidden = true; // unit 162
  $("#sesion").hidden = false;
  estado.datos = null;
  estado.grafica?.destruir();
  estado.grafica = null;
  $(".nombre-sesion").textContent = "Sin sesiones";
  $(".meta-sesion").textContent = "";
  $(".cifras").replaceChildren();
  $(".aviso-serie").hidden = true;
  $("#tramo").replaceChildren();
  $("#vueltas tbody").replaceChildren();
  $("#bloques").hidden = true;
  estado.vista?.destruir();
  estado.vista = null;
  $("#vista").hidden = true;
  $("#repeticiones").hidden = true;
}

async function abrir(id) {
  estado.elegida = id;
  marcarElegida();
  const yo = ++estado.peticion;
  // unit 162 (R10): a session of strength has its own view; the others, #sesion as always
  const fuerza = estado.sesiones.find((s) => s.actividad_id === id && s.deporte === "fuerza");
  $("#fuerza-escritorio").hidden = !fuerza;
  $("#sesion").hidden = Boolean(fuerza);
  if (fuerza) {
    abrirFuerzaEscritorio($("#fuerza-escritorio"), fuerza);
    return;
  }
  let datos;
  try {
    datos = await pedir(`/api/escritorio/sesion/${encodeURIComponent(id)}`);
  } catch (e) {
    if (yo !== estado.peticion) return;
    vaciarSesion();
    $(".nombre-sesion").textContent = "No se ha podido abrir";
    $(".meta-sesion").textContent = e.message;
    return;
  }
  if (yo !== estado.peticion) return;
  estado.datos = datos;
  pintarSesion();
}

function pintarSesion() {
  const d = estado.datos;
  const sesion = $("#sesion");
  const meta = [fechaLarga(d.fecha), d.deporte_nombre];
  if (d.del_plan) meta.push("del plan");
  if (d.temperatura != null) meta.push(`${d.temperatura} °C`);
  $(".meta-sesion", sesion).textContent = meta.join(" · ");
  $(".nombre-sesion", sesion).textContent = d.nombre;

  const c = d.cifras;
  const bici = d.deporte === "bici";
  const cifras = [
    ["Tiempo", c.duracion_s ? duracionLarga(c.duracion_s) : "—"],
    ["Distancia", km(c.distancia_m)],
    ["FC media", c.pulso_medio ? `${c.pulso_medio} ppm` : "—"],
    [bici ? "Velocidad media" : "Ritmo medio", ritmo(c.ritmo_s_km, c.velocidad_kmh)],
    ["Deriva del pulso", pct(c.deriva), `deriva-${c.deriva ? c.deriva.color : "gris"}`],
  ];
  $(".cifras", sesion).replaceChildren(...cifras.map(([nombre, valor, clase]) => {
    const caja = nuevo("div", `cifra ${clase || ""}`.trim());
    caja.append(nuevo("span", null, nombre), nuevo("b", null, valor));
    return caja;
  }));

  // the axis and the strips this session has
  const km1 = $('.eje button[data-eje="km"]', sesion);
  km1.disabled = !d.tiene.gps;
  if (!d.tiene.gps) estado.eje = "tiempo";
  for (const b of sesion.querySelectorAll(".eje button")) b.classList.toggle("elegido", b.dataset.eje === estado.eje);
  $(".nombre-ritmo", sesion).textContent = bici ? "Velocidad" : "Ritmo";
  $(".controles", sesion).hidden = !d.tiene.serie;
  $(".ayuda-grafica", sesion).hidden = !d.tiene.serie;

  estado.grafica?.destruir();
  estado.grafica = null;
  estado.vista?.destruir();
  estado.vista = null;
  estado.ventana = null;
  const aviso = $(".aviso-serie", sesion);
  $("#vista").hidden = !d.serie;
  if (d.serie) {
    aviso.hidden = true;
    const id = d.actividad_id;
    estado.vista = crearVista($("#vista .vista-grafica"), d, {
      alMover: (desde, hasta) => estado.grafica?.ponerVentana(desde, hasta),
    });
    estado.grafica = crearGrafica($("#grafica"), d, {
      eje: estado.eje, franjas: estado.franjas, alTramo: elegirTramo, alVentana: alVentana,
      pedirSerie: (desde, hasta) => pedir(`/api/escritorio/sesion/${encodeURIComponent(id)}?desde=${desde}&hasta=${hasta}`)
        .then((r) => (id === estado.elegida ? r.serie : null)),
    });
    for (const caja of sesion.querySelectorAll(".franjas-elegir input")) {
      caja.closest("label").hidden = !estado.grafica.disponibles.has(caja.dataset.franja);
      caja.checked = estado.franjas.has(caja.dataset.franja);
    }
  } else {
    aviso.textContent = d.aviso;
    aviso.hidden = false;
  }
  pintarTramo(null);
  pintarVueltas();
  pintarBloques();
  pintarRepeticiones();
}

// -- the window and the reps (unit 141, R-454, R-455) ---------------------------------------------------------------

function montar() {
  // the small view goes over the strips and the table under the session's card (the page is the 140's)
  const vista = nuevo("div", "vista");
  vista.id = "vista";
  vista.hidden = true;
  const cabeza = nuevo("div", "vista-cabecera");
  const titulo = nuevo("p", "vista-titulo");
  titulo.append(nuevo("b", null, "Toda la sesión"),
                document.createTextNode(" · arrastra la ventana azul para moverte, o tira de sus bordes para acercar"));
  const botones = nuevo("div", "reps-botones");
  botones.setAttribute("role", "group");
  botones.setAttribute("aria-label", "Repeticiones");
  const anterior = nuevo("button", "conmutador rep-anterior", "‹ Rep anterior");
  const actual = nuevo("span", "conmutador elegido reps-actual");
  const siguiente = nuevo("button", "conmutador rep-siguiente", "Rep siguiente ›");
  const toda = nuevo("button", "conmutador toda", "⟲ Toda");
  for (const b of [anterior, siguiente, toda]) b.type = "button";
  const reps = nuevo("div", "reps-solo");
  reps.append(anterior, actual, siguiente);
  botones.append(reps, toda);
  cabeza.append(titulo, botones);
  vista.append(cabeza, nuevo("div", "vista-grafica"), nuevo("p", "resolucion"));
  $("#grafica").before(vista);
  anterior.addEventListener("click", () => irA(Number(anterior.dataset.rep)));
  siguiente.addEventListener("click", () => irA(Number(siguiente.dataset.rep)));
  toda.addEventListener("click", () => {
    const fin = estado.datos?.ventana?.fin;
    if (fin) estado.grafica?.ponerVentana(0, fin);
  });

  const tabla = nuevo("section", "tarjeta");
  tabla.id = "repeticiones";
  tabla.hidden = true;
  const titulo2 = nuevo("div", "titulo-tarjeta");
  titulo2.append(nuevo("h3", null, "Repeticiones"));
  const t = nuevo("table");
  const tr = nuevo("tr");
  for (const [texto, clase] of [["Rep"], ["Ritmo", "cabeza-ritmo-rep"], ["FC media"], ["FC máx"], ["Baja en 1′"]]) {
    tr.append(nuevo("th", clase || null, texto));
  }
  const thead = nuevo("thead");
  thead.append(tr);
  t.append(thead, nuevo("tbody"));
  tabla.append(titulo2, t, nuevo("p", "lectura-reps"));
  $(".sesion-principal").after(tabla);
}

const repsDe = () => estado.datos?.repeticiones || [];

function irA(i) {
  const r = repsDe()[i];
  const fin = estado.datos?.ventana?.fin;
  if (!r || !fin) return;
  estado.grafica?.ponerVentana(Math.max(0, r.inicio_s - ANTES_S), Math.min(fin, r.fin_s + DESPUES_S));
}

function alVentana(desde, hasta, resolucion) {
  estado.ventana = [desde, hasta];
  estado.vista?.ponerVentana(desde, hasta);
  $("#vista .resolucion").textContent = resolucion == null ? ""
    : resolucion === 1 ? "Zoom: 1 punto por segundo" : `Zoom: 1 punto cada ${resolucion} s`;
  marcarReps();
}

function cubiertas() {
  // the reps whose middle is in the window
  const [d, h] = estado.ventana || [0, Infinity];
  return repsDe().map((r, i) => [r, i]).filter(([r]) => {
    const c = (r.inicio_s + r.fin_s) / 2;
    return c >= d && c <= h;
  }).map(([, i]) => i);
}

function marcarReps() {
  const reps = repsDe();
  const vista = $("#vista");
  const cub = cubiertas();
  const anterior = $(".rep-anterior", vista), siguiente = $(".rep-siguiente", vista);
  let antes, despues;
  if (cub.length === reps.length) { antes = reps.length - 1; despues = 0; } else if (cub.length) {
    antes = cub[0] - 1; despues = cub[cub.length - 1] + 1;
  } else {
    const [d, h] = estado.ventana || [0, 0];
    const centro = (d + h) / 2;
    despues = reps.findIndex((r) => (r.inicio_s + r.fin_s) / 2 > centro);
    antes = reps.map((r) => (r.inicio_s + r.fin_s) / 2 < centro).lastIndexOf(true);
  }
  anterior.dataset.rep = antes;
  siguiente.dataset.rep = despues;
  anterior.disabled = !(antes >= 0 && antes < reps.length);
  siguiente.disabled = !(despues >= 0 && despues < reps.length);
  $(".reps-actual", vista).textContent = !cub.length ? "Ninguna rep a la vista"
    : cub.length === 1 ? `Rep ${reps[cub[0]].n}` : `Reps ${reps[cub[0]].n} a ${reps[cub[cub.length - 1]].n}`;
  const dentro = new Set(cub);
  document.querySelectorAll("#repeticiones tbody tr").forEach((fila, i) => fila.classList.toggle("en-ventana", dentro.has(i)));
}

function baja(v) {
  if (v == null) return "—";
  return v > 0 ? `−${v}` : v < 0 ? `+${-v}` : "0";
}

function pintarRepeticiones() {
  const d = estado.datos;
  const reps = d.repeticiones || [];
  $("#vista .reps-solo").hidden = !reps.length;
  const tabla = $("#repeticiones");
  tabla.hidden = !reps.length;
  const bici = d.deporte === "bici";
  $(".cabeza-ritmo-rep", tabla).textContent = bici ? "Velocidad" : "Ritmo";
  $("tbody", tabla).replaceChildren(...reps.map((r, i) => {
    const tr = nuevo("tr");
    tr.tabIndex = 0;
    tr.title = "Llevar la ventana a esta repetición";
    const clase = r.dentro == null ? "" : r.dentro ? " dentro" : " fuera";
    const texto = bici ? (r.velocidad_kmh != null ? `${coma(r.velocidad_kmh, 1)}` : "—")
      : (r.ritmo_s_km != null ? mmss(r.ritmo_s_km) : "—");
    tr.append(nuevo("td", null, String(r.n)), nuevo("td", `ritmo-rep${clase}`, texto),
              nuevo("td", null, r.pulso_medio ?? "—"), nuevo("td", null, r.pulso_max ?? "—"),
              nuevo("td", null, baja(r.baja_1min)));
    tr.addEventListener("click", () => irA(i));
    tr.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); irA(i); } });
    return tr;
  }));
  const lectura = $(".lectura-reps", tabla);
  lectura.textContent = d.lectura || "";
  lectura.hidden = !d.lectura;
  marcarReps();
}

// -- the stretch (R4) --------------------------------------------------------------------------------------------

async function elegirTramo(desde, hasta) {
  const yo = ++estado.peticionTramo;
  if (desde == null) { pintarTramo(null); return; }
  const id = estado.elegida;
  try {
    const t = await pedir(`/api/escritorio/sesion/${encodeURIComponent(id)}/tramo?desde=${desde}&hasta=${hasta}`);
    if (yo === estado.peticionTramo && id === estado.elegida) pintarTramo(t);
  } catch (e) {
    if (yo === estado.peticionTramo) pintarTramo({ error: e.message });
  }
}

function pintarTramo(t) {
  const caja = $("#tramo");
  caja.classList.toggle("con-tramo", Boolean(t && !t.error));
  const cabeza = nuevo("div", "titulo-tarjeta");
  const h3 = nuevo("h3", null, "Tramo elegido");
  cabeza.append(h3);
  if (!t || t.error) {
    const texto = t?.error ? `No se ha podido leer el tramo: ${t.error}`
      : estado.datos?.tiene.serie ? "Arrastra sobre la gráfica para elegir un tramo y leer su deriva y su eficiencia."
        : "Sin la serie segundo a segundo no hay tramos que elegir.";
    caja.replaceChildren(cabeza, nuevo("p", "tramo-vacio", texto));
    return;
  }
  const larga = (estado.datos?.ventana?.fin ?? 0) >= 3600;
  h3.textContent = `Tramo elegido · ${marcaTiempo(t.desde, larga)} a ${marcaTiempo(t.hasta, larga)}`;
  const quitar = nuevo("button", "quitar", "Quitar");
  quitar.type = "button";
  quitar.addEventListener("click", () => { estado.grafica?.ponerTramo(null); pintarTramo(null); });
  cabeza.append(quitar);
  const bici = estado.datos?.deporte === "bici";
  const cifras = nuevo("div", "tramo-cifras");
  const filas = [
    ["Duración", t.duracion_s != null ? mmss(t.duracion_s) : "—"],
    ["Distancia", km(t.distancia_m)],
    ["FC media", t.pulso_medio ? `${t.pulso_medio} ppm` : "—"],
    [bici ? "Velocidad media" : "Ritmo medio", ritmo(t.ritmo_s_km, t.velocidad_kmh)],
    ["Eficiencia (EF)", t.eficiencia != null ? coma(t.eficiencia, 2) : "—"],
    ["Deriva del tramo", pct(t.deriva), `tramo-deriva deriva-${t.deriva ? t.deriva.color : "gris"}`],
  ];
  for (const [nombre, valor, clase] of filas) {
    const celda = nuevo("div");
    celda.append(nuevo("span", null, nombre), nuevo("b", clase || null, valor));
    cifras.append(celda);
  }
  const partes = [cabeza, cifras];
  if (t.frase) partes.push(nuevo("p", "tramo-frase", t.frase));
  if (t.aviso) partes.push(nuevo("p", "tramo-aviso", t.aviso === "hace falta un tramo de 20 minutos"
    ? "Sin deriva: hace falta un tramo de 20 minutos." : t.aviso));
  caja.replaceChildren(...partes);
}

// -- the laps (R5) -----------------------------------------------------------------------------------------------

function pintarVueltas() {
  const d = estado.datos;
  const caja = $("#vueltas");
  if (!d.tiene.gps) estado.vueltas = "reloj";
  for (const b of caja.querySelectorAll("button[data-vueltas]")) {
    b.disabled = b.dataset.vueltas !== "reloj" && !d.tiene.gps;
    b.classList.toggle("elegido", b.dataset.vueltas === estado.vueltas);
  }
  const bici = d.deporte === "bici";
  $(".cabeza-ritmo", caja).textContent = bici ? "Velocidad" : "Ritmo";
  const vueltas = d.vueltas[estado.vueltas] || [];
  $("tbody", caja).replaceChildren(...vueltas.map((v) => {
    const tr = nuevo("tr");
    for (const texto of [v.etiqueta, v.duracion_s != null ? duracionLarga(v.duracion_s) : "—",
      v.distancia_m ? `${coma(v.distancia_m / 1000, 2)} km` : "—", ritmo(v.ritmo_s_km, v.velocidad_kmh),
      v.pulso_medio ?? "—"]) {
      tr.append(nuevo("td", null, String(texto)));
    }
    return tr;
  }));
  const sin = $(".sin-vueltas", caja);
  sin.hidden = vueltas.length > 0;
  $("table", caja).hidden = vueltas.length === 0;
  sin.textContent = estado.vueltas === "reloj" ? "El reloj no guardó vueltas de esta sesión."
    : "Sin GPS no hay vueltas por kilómetro.";
}

// -- the blocks of the plan (R5) -------------------------------------------------------------------------------------

function pintarBloques() {
  const d = estado.datos;
  const caja = $("#bloques");
  const hay = Boolean(d.bloques?.length) || Boolean(d.aviso_bloques);
  caja.hidden = !hay;
  if (!hay) return;
  $(".fidelidad", caja).textContent = d.fidelidad != null ? `Fidelidad ${d.fidelidad} %` : "";
  const aviso = $(".aviso-bloques", caja);
  aviso.hidden = !d.aviso_bloques;
  aviso.textContent = d.aviso_bloques || "";
  $("ol", caja).replaceChildren(...(d.bloques || []).map((b) => {
    const li = nuevo("li");
    const estadoBloque = b.dentro == null ? nuevo("span", "estado", "sin medir")
      : nuevo("span", `estado ${b.dentro ? "dentro" : "fuera"}`, `${b.dentro ? "dentro" : "fuera"} · ${b.dentro_pct} %`);
    li.append(nuevo("b", null, b.nombre), nuevo("span", null, `pedido ${b.pedido}`),
              nuevo("span", null, `hecho ${b.hecho}${b.pulso_medio ? ` · ${b.pulso_medio} ppm` : ""}`), estadoBloque);
    return li;
  }));
}

// -- the controls ------------------------------------------------------------------------------------------------

function escuchar() {
  for (const b of document.querySelectorAll(".filtro-deporte button")) {
    b.addEventListener("click", () => {
      estado.deporte = b.dataset.deporte;
      for (const o of document.querySelectorAll(".filtro-deporte button")) o.classList.toggle("elegida", o === b);
      cargarLista();
    });
  }
  $("#periodo").addEventListener("change", (ev) => { estado.dias = Number(ev.target.value); cargarLista(); });
  $("#solo-deriva").addEventListener("change", (ev) => {
    estado.soloDeriva = ev.target.checked;
    pintarLista(); // the session open stays open: the box only filters the list
  });
  for (const b of document.querySelectorAll(".eje button")) {
    b.addEventListener("click", () => {
      if (b.disabled) return;
      estado.eje = b.dataset.eje;
      for (const o of document.querySelectorAll(".eje button")) o.classList.toggle("elegido", o === b);
      estado.grafica?.ponerEje(estado.eje);
    });
  }
  for (const caja of document.querySelectorAll(".franjas-elegir input")) {
    caja.addEventListener("change", () => {
      if (caja.checked) estado.franjas.add(caja.dataset.franja); else estado.franjas.delete(caja.dataset.franja);
      estado.grafica?.ponerFranjas(estado.franjas);
    });
  }
  for (const b of document.querySelectorAll("#vueltas button[data-vueltas]")) {
    b.addEventListener("click", () => { estado.vueltas = b.dataset.vueltas; if (estado.datos) pintarVueltas(); });
  }
}

// unit 142: the session of a link (`?sesion=ID&dias=&deporte=`), with the period and sport that show it in the list
function leerEnlace() {
  const q = new URLSearchParams(location.search);
  const dias = Number(q.get("dias"));
  if ([...$("#periodo").options].some((o) => Number(o.value) === dias)) {
    estado.dias = dias;
    $("#periodo").value = String(dias);
  }
  const deporte = q.get("deporte");
  if (["correr", "bici", "fuerza", "todo"].includes(deporte)) {
    estado.deporte = deporte;
    for (const o of document.querySelectorAll(".filtro-deporte button")) {
      o.classList.toggle("elegida", o.dataset.deporte === deporte);
    }
  }
  if (q.get("sesion")) {
    estado.pedida = q.get("sesion");
    estado.elegida = estado.pedida;
  }
}

const ruta = location.pathname.replace(/\/+$/, "");
if (ruta === "/escritorio/tendencias") {
  montarTendencias();
} else if (ruta === "/escritorio/prediccion") {
  montarPrediccion();
} else if (ruta === "/escritorio/nutricion") {
  montarNutricion();
} else {
  leerEnlace();
  montar();
  escuchar();
  cargarLista();
}
