// Unit 144 (REC-78, R-456..R-459, G-65, G-85): TriData on the computer, «Nutrición». From
// GET /api/escritorio/nutricion?desde=&vista=&dia= — the week (or the month, or 3 months by weeks) with its four
// figures, what was eaten by macros in stacked bars against the line of the expenditure with the training of each day
// on top (the weight as a line by weeks), the day chosen at the side (the two bars of the app, its macros against G-65
// and its meals by section) and «Comida y entreno, juntos». Drawn in our own SVG with `el` of
// `escritorio-grafica.js`; the page (`escritorio.html`) is the 140's. Read only: logging food stays in the app.

import { el } from "./escritorio-grafica.js";

const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const DIAS = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
const PARTES = [["proteina_kcal", "n-proteina"], ["hidratos_kcal", "n-hidratos"], ["grasa_kcal", "n-grasa"],
  ["sin_macros_kcal", "n-sin-macros"]];
const MARGEN = { izq: 52, der: 44, arriba: 34, abajo: 38 };
const ALTO = 360;
const MOVER = {
  semana: ["‹ Semana anterior", "Semana siguiente ›", "semana", "Balance de la semana", "Entreno de la semana", "en la semana"],
  mes: ["‹ Mes anterior", "Mes siguiente ›", "mes", "Balance del mes", "Entreno del mes", "en el mes"],
  "3m": ["‹ 3 meses antes", "3 meses después ›", "3 meses", "Balance de 3 meses", "Entreno de 3 meses", "en 3 meses"],
};
const SECCION_DEPORTE = { correr: "correr", bici: "bici" };
const DIAS_SESIONES = [14, 42, 91, 182, 365];

const n = { vista: "semana", desde: null, dia: null, datos: null, peticion: 0 };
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

// -- words --------------------------------------------------------------------------------------------------------

const miles = (x) => String(Math.abs(Math.round(x))).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
const conSigno = (x) => `${x < 0 ? "−" : x > 0 ? "+" : ""}${miles(x)}`;
const coma = (x, d = 1) => (x < 0 ? "−" : "") + Math.abs(x).toFixed(d).replace(".", ",");
const dia = (iso) => new Date(`${iso}T12:00:00`);
const corto = (iso) => { const f = dia(iso); return `${DIAS[f.getDay()]} ${f.getDate()}`; };
const conMes = (iso) => { const f = dia(iso); return `${DIAS[f.getDay()]} ${f.getDate()} ${MESES[f.getMonth()]}`; };
const semanaCorta = (c) => {
  const a = dia(c.desde);
  const b = dia(c.hasta);
  return a.getMonth() === b.getMonth() ? `${a.getDate()}-${b.getDate()} ${MESES[b.getMonth()]}`
    : `${a.getDate()} ${MESES[a.getMonth()]}-${b.getDate()} ${MESES[b.getMonth()]}`;
};

function enlaceSesion(fila) {
  const dias = Math.round((dia(n.datos.hoy) - dia(fila.fecha)) / 86400000) + 1;
  const periodo = DIAS_SESIONES.find((d) => d >= dias) || DIAS_SESIONES[DIAS_SESIONES.length - 1];
  return `/escritorio?${new URLSearchParams({ sesion: fila.actividad_id, dias: periodo,
    deporte: SECCION_DEPORTE[fila.deporte] || "todo" })}`;
}

// -- R1: the four figures -----------------------------------------------------------------------------------------

function cifra(id, numero, pie, clase = "") {
  const tarjeta = $(`#${id}`);
  const b = $(".n-numero", tarjeta);
  b.textContent = numero;
  b.className = `n-numero ${clase}`.trim();
  $(".n-pie", tarjeta).textContent = pie;
}

function pintarCifras() {
  const c = n.datos.cifras;
  const palabras = MOVER[n.vista];
  $("#n-balance .n-rotulo").textContent = palabras[3];
  $("#n-entreno .n-rotulo").textContent = palabras[4];
  const b = c.balance;
  cifra("n-balance", b.dias ? `${conSigno(b.kcal)} kcal` : "—",
    b.dias ? `media ${conSigno(b.media_kcal)} kcal/día · ${b.dias} ${b.dias === 1 ? "día cerrado" : "días cerrados"}`
      : "sin días cerrados", b.dias ? (b.kcal <= 0 ? "deficit" : "superavit") : "");
  const p = c.peso;
  const partes = [];
  if (p.cambio_kg != null) partes.push(`${p.cambio_kg > 0 ? "+" : ""}${coma(p.cambio_kg)} kg ${palabras[5]}`);
  if (p.objetivo_kg != null) partes.push(`objetivo ${coma(p.objetivo_kg)}`);
  cifra("n-peso", p.kg != null ? `${coma(p.kg)} kg` : "—", p.kg != null ? partes.join(" · ") : "sin peso apuntado");
  const pr = c.proteina;
  const objetivo = `objetivo ${coma(pr.objetivo_g_kg[0])}-${coma(pr.objetivo_g_kg[1])}`;
  cifra("n-proteina", pr.g_kg != null ? `${coma(pr.g_kg)} g/kg` : "—",
    pr.g_kg != null ? `al día de media · ${objetivo}` : (pr.aviso || `sin días con sus macros · ${objetivo}`));
  const e = c.entreno;
  cifra("n-entreno", e.texto, e.gasto_medio_kcal != null ? `gasto medio ${miles(e.gasto_medio_kcal)} kcal/día`
    : "sin días cerrados");
}

// -- R2: the chart (criterio portante) ------------------------------------------------------------------------------

function escalaKcal(cols, porSemana) {
  const tope = Math.max(1000, ...cols.map((c) => Math.max(c.comido_kcal || 0, c.gasto_kcal || 0)));
  const paso = tope > 4000 ? 1000 : 500;
  // by weeks the weight goes in its own band on top: the bars leave it free
  return { tope: Math.ceil((tope * (porSemana ? 1.4 : 1.08)) / paso) * paso, paso };
}

function pintarGrafica() {
  const caja = $("#n-grafica .n-svg");
  caja.replaceChildren();
  const g = n.datos.grafica;
  const cols = g.columnas;
  const porSemana = g.agrupado === "semana";
  $("#n-grafica .n-leyenda-peso").hidden = !porSemana;
  const ancho = Math.max(caja.clientWidth || 0, 560);
  const { tope, paso } = escalaKcal(cols, porSemana);
  const abajo = ALTO - MARGEN.abajo;
  const y = (k) => abajo - (k / tope) * (abajo - MARGEN.arriba);
  const hueco = (ancho - MARGEN.izq - MARGEN.der) / cols.length;
  const xc = (i) => MARGEN.izq + hueco * (i + 0.5);
  const barra = Math.min(46, hueco * 0.56);
  const svg = el("svg", { viewBox: `0 0 ${ancho} ${ALTO}`, width: ancho, height: ALTO, role: "img", class: "n-barras-svg",
    "data-agrupado": g.agrupado,
    "aria-label": "Lo que comiste por macros frente a lo que gastaste, con el entreno de cada día encima" }, caja);

  for (let k = 0; k <= tope; k += paso) {
    el("line", { x1: MARGEN.izq, x2: ancho - MARGEN.der, y1: y(k), y2: y(k) + 0.01, class: "n-rejilla" }, svg);
    texto(svg, MARGEN.izq - 8, y(k) + 4, miles(k), { "text-anchor": "end", class: "n-eje" });
  }

  cols.forEach((c, i) => {
    const elegida = !porSemana && n.datos.dia && c.dia === n.datos.dia.fecha;
    const grupo = el("g", { class: `n-col${c.futuro ? " futura" : ""}${elegida ? " elegida" : ""}`, "data-dia": c.dia,
      "data-comido": c.comido_kcal, "data-gasto": c.gasto_kcal ?? "" }, svg);
    el("rect", { x: xc(i) - hueco / 2 + 4, y: 6, width: hueco - 8, height: ALTO - 10, rx: 14, class: "n-fondo-col" }, grupo);
    let base = 0;
    for (const [clave, clase] of PARTES) {
      const v = c[clave] || 0;
      if (v <= 0) continue;
      el("rect", { x: xc(i) - barra / 2, y: y(base + v), width: barra, height: Math.max(y(base) - y(base + v), 0.5),
        class: `n-parte ${clase}`, "data-kcal": v }, grupo);
      base += v;
    }
    if (c.sin_comida) { // «sin comida apuntada» in two lines, so that narrow columns do not overlap
      const t = el("text", { x: xc(i), y: abajo - 22, "text-anchor": "middle", class: "n-sin-comida" }, grupo);
      ["sin comida", "apuntada"].forEach((linea, k) => {
        const ts = el("tspan", { x: xc(i), dy: k ? 12 : 0 }, t);
        ts.textContent = linea;
      });
    }
    if (c.entreno) texto(grupo, xc(i), 20, c.entreno, { "text-anchor": "middle", class: "n-entreno" });
    texto(grupo, xc(i), ALTO - 14, porSemana ? semanaCorta(c) : corto(c.dia), { "text-anchor": "middle", class: "n-eje-dia" });
    const titulo = el("title", {}, grupo);
    titulo.textContent = `${porSemana ? semanaCorta(c) : conMes(c.dia)}: comido ${miles(c.comido_kcal)} kcal`
      + (c.gasto_kcal != null ? ` · gasto ${miles(c.gasto_kcal)} kcal` : "");
    if (c.elegible) {
      grupo.setAttribute("tabindex", "0");
      grupo.setAttribute("role", "button");
      const elegir = () => (porSemana ? abrirSemana(c.desde) : elegirDia(c.dia));
      grupo.addEventListener("click", elegir);
      grupo.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); elegir(); } });
    }
  });

  const puntos = cols.map((c, i) => [c, i]).filter(([c]) => c.gasto_kcal != null);
  if (puntos.length) {
    const d = puntos.map(([c, i], k) => `${k ? "L" : "M"}${xc(i).toFixed(1)} ${y(c.gasto_kcal).toFixed(1)}`).join(" ");
    el("path", { d, class: "n-linea-gasto" }, svg);
    for (const [c, i] of puntos) el("circle", { cx: xc(i), cy: y(c.gasto_kcal), r: 4.5, class: "n-punto-gasto" }, svg);
  }

  if (porSemana) {
    const pesos = cols.map((c, i) => [c, i]).filter(([c]) => c.peso_kg != null);
    if (pesos.length) {
      const kgs = pesos.map(([c]) => c.peso_kg);
      const lo = Math.min(...kgs) - 0.5;
      const hi = Math.max(...kgs) + 0.5;
      const yp = (kg) => MARGEN.arriba + 14 + (1 - (kg - lo) / (hi - lo)) * (abajo - MARGEN.arriba) * 0.18;
      const d = pesos.map(([c, i], k) => `${k ? "L" : "M"}${xc(i).toFixed(1)} ${yp(c.peso_kg).toFixed(1)}`).join(" ");
      el("path", { d, class: "n-linea-peso" }, svg);
      for (const [c, i] of pesos) {
        el("circle", { cx: xc(i), cy: yp(c.peso_kg), r: 4, class: "n-punto-peso" }, svg);
        texto(svg, xc(i), yp(c.peso_kg) - 8, coma(c.peso_kg), { "text-anchor": "middle", class: "n-texto-peso" });
      }
    }
  }
}

// -- R3: the day chosen ---------------------------------------------------------------------------------------------

function filaBarra(padre, rotulo, objetivo, comido, planeado, escala, clase) {
  const fila = nuevo("div", `n-barra ${clase}`);
  fila.appendChild(nuevo("span", "n-barra-rotulo", rotulo));
  const pista = nuevo("div", "n-pista");
  const relleno = nuevo("div", "n-relleno");
  const valor = clase === "n-barra-objetivo" ? objetivo : comido;
  relleno.style.width = `${Math.min(100, (valor / escala) * 100)}%`;
  pista.appendChild(relleno);
  if (planeado > 0) {
    const p = nuevo("div", "n-planeado");
    p.style.left = `${Math.min(100, (comido / escala) * 100)}%`;
    p.style.width = `${Math.min(100 - (comido / escala) * 100, (planeado / escala) * 100)}%`;
    pista.appendChild(p);
  }
  if (clase !== "n-barra-objetivo") {
    const meta = nuevo("i", "n-meta-barra");
    meta.style.left = `${Math.min(100, (objetivo / escala) * 100)}%`;
    pista.appendChild(meta);
  }
  fila.appendChild(pista);
  fila.appendChild(nuevo("b", "n-barra-cifra", miles(valor)));
  padre.appendChild(fila);
}

function tarjetaMacro(padre, clase, nombre, m, objetivo) {
  const t = nuevo("div", `n-macro ${clase}${m.veredicto ? ` ${m.veredicto}` : ""}`);
  t.appendChild(nuevo("div", "n-macro-nombre", nombre));
  t.appendChild(nuevo("b", "n-macro-g", `${miles(m.g)} g`));
  t.appendChild(nuevo("div", "n-macro-de", objetivo));
  padre.appendChild(t);
}

function rango(m) {
  if (m.objetivo_g) return `de ${miles(m.objetivo_g[0])}-${miles(m.objetivo_g[1])} g`;
  return `${m.g_kg != null ? `${coma(m.g_kg)} g/kg · ` : ""}${coma(m.objetivo_g_kg[0])}-${coma(m.objetivo_g_kg[1])} g/kg`;
}

function pintarDia() {
  const d = n.datos.dia;
  const tarjeta = $("#n-dia");
  tarjeta.hidden = !d;
  if (!d) return;
  tarjeta.dataset.dia = d.fecha;
  $(".n-dia-titulo", tarjeta).textContent = d.titulo;
  const etiqueta = $(".n-etiqueta", tarjeta);
  etiqueta.hidden = !d.etiqueta;
  etiqueta.textContent = d.etiqueta || "";

  const ahora = d.hoy ? d.real : null; // «now», with only what is done: only today (a past day is what it was)
  const barras = $(".n-barras", tarjeta);
  barras.replaceChildren();
  if (d.objetivo_kcal != null) {
    const escala = Math.max(d.objetivo_kcal, d.comido_kcal + (d.planeado_kcal || 0), ahora ? ahora.objetivo_kcal : 0, 1);
    filaBarra(barras, "Objetivo", d.objetivo_kcal, d.comido_kcal, 0, escala, "n-barra-objetivo");
    filaBarra(barras, "Actual", d.objetivo_kcal, d.comido_kcal, d.planeado_kcal || 0, escala, "n-barra-actual");
    if (d.planeado_kcal > 0) barras.appendChild(nuevo("p", "n-nota-planeado", `+${miles(d.planeado_kcal)} kcal planeado (rayado)`));
    if (ahora) filaBarra(barras, "Ahora", ahora.objetivo_kcal, ahora.comido_kcal, 0, escala, "n-barra-ahora");
  }
  $(".n-objetivo-texto", tarjeta).textContent = ahora
    ? `${d.objetivo_texto || ""} «Ahora»: el objetivo con solo lo hecho según Garmin, ${miles(ahora.objetivo_kcal)} kcal.`
    : (d.objetivo_texto || "");

  const m = d.macros;
  const cajas = $(".n-macros", tarjeta);
  cajas.replaceChildren();
  tarjetaMacro(cajas, "n-macro-proteina", "Proteína", m.proteina, rango(m.proteina));
  tarjetaMacro(cajas, "n-macro-hidratos", "Hidratos", m.hidratos, rango(m.hidratos));
  const gr = m.grasa;
  tarjetaMacro(cajas, "n-macro-grasa", "Grasa", gr,
    gr.objetivo_g_min ? `al menos ${miles(gr.objetivo_g_min)} g (${gr.objetivo_pct_min} %)` : `al menos el ${gr.objetivo_pct_min} %`);
  const avisos = [m.aviso, m.aviso_peso].filter(Boolean);
  const aviso = $(".n-aviso-macros", tarjeta);
  aviso.hidden = !avisos.length || d.sin_comida;
  aviso.textContent = avisos.join(" · ");

  const comidas = $(".n-comidas", tarjeta);
  comidas.replaceChildren();
  if (d.sin_comida && !d.comidas.length) comidas.appendChild(nuevo("p", "n-sin-comida-dia", "Sin comida apuntada."));
  for (const s of d.comidas) {
    const bloque = nuevo("div", "n-comida");
    bloque.dataset.seccion = s.seccion || "";
    const arriba = nuevo("div", "n-comida-arriba");
    arriba.appendChild(nuevo("b", "n-comida-nombre", s.nombre));
    const cifras = nuevo("span", "n-comida-cifras", s.hora ? `${s.aproximada ? "~" : ""}${s.hora} · ` : "");
    cifras.appendChild(nuevo("b", null, `${miles(s.kcal)} kcal`));
    arriba.appendChild(cifras);
    bloque.appendChild(arriba);
    const cosas = nuevo("div", "n-comida-cosas");
    s.alimentos.forEach((a, k) => {
      if (k) cosas.appendChild(document.createTextNode(" · "));
      const extra = [a.sin_macros ? "sin macros" : null, a.planeado ? "planeado" : null].filter(Boolean);
      const span = nuevo("span", a.sin_macros ? "n-alimento sin-macros" : "n-alimento",
        `${a.nombre}${extra.length ? ` (${extra.join(", ")})` : ""}`);
      if (a.kcal != null) span.title = `${miles(a.kcal)} kcal`;
      cosas.appendChild(span);
    });
    bloque.appendChild(cosas);
    comidas.appendChild(bloque);
  }
}

// -- R4: food and training together ---------------------------------------------------------------------------------

function pintarCruce() {
  const c = n.datos.cruce;
  const cuerpo = $("#n-cruce tbody");
  cuerpo.replaceChildren();
  for (const f of c.filas) {
    const tr = nuevo("tr", "n-fila-cruce");
    tr.dataset.id = f.actividad_id;
    const sesion = nuevo("td");
    const a = nuevo("a", "n-sesion", f.nombre || "Sesión");
    a.href = enlaceSesion(f);
    sesion.appendChild(a);
    sesion.appendChild(nuevo("span", "n-fecha", ` ${conMes(f.fecha)}`));
    tr.appendChild(sesion);
    tr.appendChild(nuevo("td", "n-hidratos", f.hidratos_antes_g_kg != null ? `${coma(f.hidratos_antes_g_kg)} g/kg` : "—"));
    tr.appendChild(nuevo("td", "n-kcal", f.kcal_dia ? miles(f.kcal_dia) : "—"));
    tr.appendChild(nuevo("td", `n-deriva deriva-${f.color}`, f.deriva != null ? `${coma(f.deriva)} %` : "—"));
    tr.appendChild(nuevo("td", "n-fidelidad", f.fidelidad != null ? `${f.fidelidad} %` : "—"));
    cuerpo.appendChild(tr);
  }
  $("#n-cruce table").hidden = !c.filas.length;
  $("#n-cruce .n-frase").textContent = c.frase;
}

// -- loading and moving -------------------------------------------------------------------------------------------

function pintar() {
  const d = n.datos;
  $("#nutricion .n-titulo").textContent = d.titulo;
  $("#nutricion .n-vista-texto").textContent = MOVER[n.vista][2];
  const [antes, despues] = MOVER[n.vista];
  const botonAntes = $('#nutricion [data-mover="anterior"]');
  const botonDespues = $('#nutricion [data-mover="siguiente"]');
  botonAntes.textContent = antes;
  botonDespues.textContent = despues;
  botonDespues.disabled = !d.siguiente;
  for (const b of document.querySelectorAll("#nutricion .n-vistas button")) b.classList.toggle("elegida", b.dataset.vista === n.vista);
  pintarCifras();
  pintarGrafica();
  pintarDia();
  pintarCruce();
}

function recordar() {
  const q = new URLSearchParams();
  if (n.vista !== "semana") q.set("vista", n.vista);
  if (n.desde) q.set("desde", n.desde);
  if (n.dia) q.set("dia", n.dia);
  const busca = q.toString();
  history.replaceState(null, "", `/escritorio/nutricion${busca ? `?${busca}` : ""}`);
}

async function cargar() {
  const yo = ++n.peticion;
  const pantalla = $("#nutricion");
  pantalla.setAttribute("aria-busy", "true");
  const q = new URLSearchParams({ vista: n.vista });
  if (n.desde) q.set("desde", n.desde);
  if (n.dia) q.set("dia", n.dia);
  let datos;
  try {
    const r = await fetch(`/api/escritorio/nutricion?${q}`, { headers: { Accept: "application/json" } });
    datos = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(datos.error || `Error ${r.status}`);
  } catch (e) {
    if (yo !== n.peticion) return;
    pantalla.removeAttribute("aria-busy");
    $("#nutricion .n-titulo").textContent = `No se ha podido leer la nutrición: ${e.message}`;
    return;
  }
  if (yo !== n.peticion) return;
  pantalla.removeAttribute("aria-busy");
  n.datos = datos;
  recordar();
  pintar();
}

function elegirDia(iso) {
  n.dia = iso;
  cargar();
}

function abrirSemana(lunes) {
  n.vista = "semana";
  n.desde = lunes;
  n.dia = null;
  cargar();
}

function mover(hacia) {
  const destino = n.datos && n.datos[hacia];
  if (!destino) return;
  n.desde = destino;
  n.dia = null;
  cargar();
}

export function montarNutricion() {
  document.title = "TriData · Nutrición";
  $("#pantalla-sesiones").hidden = true;
  $("#nutricion").hidden = false;
  $("#menu-entreno").classList.remove("activo");
  $("#menu-nutricion").classList.add("activo");
  $("#submenu-entreno").hidden = true;
  $("#submenu-nutricion").hidden = false;
  for (const a of document.querySelectorAll("nav.menu .menu-sub")) {
    if (a.textContent === "Semana y balance") a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  const q = new URLSearchParams(location.search);
  if (["semana", "mes", "3m"].includes(q.get("vista"))) n.vista = q.get("vista");
  n.desde = q.get("desde") || null;
  n.dia = q.get("dia") || null;
  for (const b of document.querySelectorAll("#nutricion .n-vistas button")) {
    b.addEventListener("click", () => {
      if (b.dataset.vista === n.vista) return;
      n.vista = b.dataset.vista;
      n.desde = n.datos && n.datos.dia ? n.datos.dia.fecha : n.desde;
      cargar();
    });
  }
  for (const b of document.querySelectorAll("#nutricion .n-mover")) b.addEventListener("click", () => mover(b.dataset.mover));
  let espera = null;
  window.addEventListener("resize", () => {
    clearTimeout(espera);
    espera = setTimeout(() => { if (n.datos) pintarGrafica(); }, 120);
  });
  cargar();
}
