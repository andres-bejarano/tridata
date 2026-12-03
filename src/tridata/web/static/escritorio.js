// Unit 140 (REC-75, R-453, R-441..R-444): TriData on the computer, «Sesiones». The list of sessions with the drift of
// the HR in colour (GET /api/escritorio/sesiones), one session to the bottom (GET /api/escritorio/sesion/{id}) in
// three strips that move together (`escritorio-grafica.js`), the stretch chosen with the mouse
// (GET /api/escritorio/sesion/{id}/tramo), its laps and the blocks of the plan. Read only: nothing here writes.

import { coma, crearGrafica, hms, marcaTiempo, mmss } from "./escritorio-grafica.js";

const DIAS = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
  "noviembre", "diciembre"];
const SIN_DERIVA = "—";

const estado = {
  deporte: "correr", dias: 91, soloDeriva: false, sesiones: [], elegida: null, datos: null,
  eje: "tiempo", franjas: new Set(["pulso", "ritmo", "altura", "potencia"]), vueltas: "reloj", grafica: null,
  peticion: 0, peticionTramo: 0,
};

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
    const datos = await pedir(`/api/escritorio/sesiones?dias=${estado.dias}&deporte=${estado.deporte}`);
    estado.sesiones = datos.sesiones;
  } catch (e) {
    estado.sesiones = [];
    $(".lista-vacia").textContent = `No se han podido leer las sesiones: ${e.message}`;
  }
  lista.removeAttribute("aria-busy");
  pintarLista();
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
    arriba.append(nuevo("b", null, s.nombre), nuevo("span", `chip-deriva deriva-${s.color}`, pct(s.deriva)));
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
}

async function abrir(id) {
  estado.elegida = id;
  marcarElegida();
  const yo = ++estado.peticion;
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
  const aviso = $(".aviso-serie", sesion);
  if (d.serie) {
    aviso.hidden = true;
    estado.grafica = crearGrafica($("#grafica"), d, { eje: estado.eje, franjas: estado.franjas, alTramo: elegirTramo });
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

escuchar();
cargarLista();
