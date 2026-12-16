// Unit 162 (REC-81 of `apuntar-fuerza`, R10, C-630): a session of strength on the computer, inside Entreno ›
// Sesiones as the runs (escritorio.js calls `abrirFuerzaEscritorio` for a session of sport «fuerza» and hides #sesion).
// The heading with «Apuntar» (it opens the phone app at that session: writing is done there), the figures, the table
// of what was done (labels in colour and the mini chart of its last 6), a big chart of the exercise chosen (tabs; the
// heaviest series of each time, its volume in bars, the record in purple, a tooltip under the mouse) and, on the
// right, «Cómo vas este mes» and «Esta semana». Read only: GET /api/fuerza/sesion, /ejercicio and /resumen.

import { graficaProgresion, minigrafica } from "./fuerza-grafica.js";

const $ = (selector, raiz = document) => raiz.querySelector(selector);
let peticion = 0;
let elegido = null; // the exercise of the big chart
const progresiones = new Map(); // nombre → GET /api/fuerza/ejercicio (one session at a time)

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

function cifra(nombre, valor, unidad = null) {
  const caja = nuevo("div", "fe-cifra");
  const b = nuevo("b", null, valor);
  if (unidad) b.append(nuevo("i", null, unidad));
  caja.append(nuevo("small", null, nombre), b);
  return caja;
}

const etiqueta = (e) => nuevo("span", `etiqueta ${e.tipo}`, e.texto);

// `s`: the row of the list ({actividad_id, fecha}); `caja`: #fuerza-escritorio
export async function abrirFuerzaEscritorio(caja, s) {
  const yo = ++peticion;
  progresiones.clear();
  caja.setAttribute("aria-busy", "true");
  $(".fe-titulo", caja).textContent = "FUERZA";
  $(".fe-meta", caja).textContent = "";
  let d, resumen;
  try {
    [d, resumen] = await Promise.all([
      pedir(`/api/fuerza/sesion?dia=${s.fecha}&actividad=${encodeURIComponent(s.actividad_id)}`),
      pedir("/api/fuerza/resumen").catch(() => null),
    ]);
  } catch (e) {
    if (yo !== peticion) return;
    caja.removeAttribute("aria-busy");
    $(".fe-meta", caja).textContent = e.message;
    $(".fe-cuerpo", caja).hidden = true;
    return;
  }
  if (yo !== peticion) return;
  caja.removeAttribute("aria-busy");
  $(".fe-cuerpo", caja).hidden = false;
  pintarCabecera(caja, d);
  pintarTabla(caja, d);
  const hechos = d.ejercicios.filter((e) => !e.no_hecho).map((e) => e.nombre);
  if (!hechos.includes(elegido)) elegido = hechos[0] ?? null;
  pintarPestanas(caja, hechos);
  elegir(caja, elegido);
  pintarResumen(caja, resumen);
}

function pintarCabecera(caja, d) {
  $(".fe-meta", caja).textContent = [d.fecha_hora, d.garmin ? "ligada a Garmin" : "sin actividad de Garmin"].join(" · ");
  $(".fe-titulo", caja).textContent = d.titulo.toUpperCase();
  const apuntar = $("a.fe-apuntar", caja);
  apuntar.href = `/#fitness/fuerza/${d.dia}${d.actividad ? `/${encodeURIComponent(d.actividad)}` : ""}`;
  apuntar.textContent = d.registro ? "Editar en la app" : "Apuntar";
  const c = d.cifras, g = d.garmin, hay = Boolean(d.registro);
  $(".fe-cifras", caja).replaceChildren(
    cifra("Tiempo", g ? String(g.minutos) : "—", g ? "min" : null),
    cifra("Ejercicios", hay ? String(c.hechos) : "—", hay ? `/${c.apuntados}` : null),
    cifra("Series", hay ? String(c.series) : "—"),
    cifra("Volumen", hay ? c.volumen.valor : "—", hay ? c.volumen.unidad : null),
    cifra("Pulso medio", g?.pulso ? String(g.pulso) : "—"));
  $(".fe-fuente", caja).textContent = d.fuente;
  const aviso = $(".fe-aviso", caja);
  aviso.textContent = d.aviso_garmin ?? "";
  aviso.hidden = !d.aviso_garmin;
}

function pintarTabla(caja, d) {
  const cuerpo = $(".fe-tabla tbody", caja);
  $(".fe-vacio", caja).textContent = d.vacio ?? "";
  $(".fe-vacio", caja).hidden = Boolean(d.registro);
  $(".fe-tabla", caja).hidden = !d.registro;
  cuerpo.replaceChildren(...d.ejercicios.map((e) => {
    const tr = nuevo("tr", e.no_hecho ? "saltado" : null);
    tr.dataset.nombre = e.nombre;
    const nombre = nuevo("td", "fe-nombre", e.nombre);
    if (e.no_hecho) {
      const celda = nuevo("td");
      celda.colSpan = 3;
      celda.append(nuevo("span", "etiqueta no_hecho", e.nota ? `no lo hice · ${e.nota}` : "no lo hice"));
      tr.append(nombre, celda, nuevo("td"));
      return tr;
    }
    tr.tabIndex = 0;
    const kg = nuevo("td", e.peso_corporal ? "fe-kg fe-corporal" : "fe-kg", e.peso_corporal ? "peso corporal" : e.kg_texto.replace(/ kg$/, ""));
    const vs = nuevo("td");
    vs.append(etiqueta(e.comparado));
    const mini = nuevo("td");
    mini.append(minigrafica(e.mini));
    tr.append(nombre, nuevo("td", null, e.series_texto), kg, vs, mini);
    const ir = () => elegir(caja, e.nombre);
    tr.addEventListener("click", ir);
    tr.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); ir(); } });
    return tr;
  }));
}

function pintarPestanas(caja, hechos) {
  const pestanas = $(".fe-pestanas", caja);
  pestanas.replaceChildren(...hechos.map((nombre) => {
    const b = nuevo("button", "fe-pestana", nombre);
    b.type = "button";
    b.addEventListener("click", () => elegir(caja, nombre));
    return b;
  }));
  $(".fe-tarjeta-grafica", caja).hidden = !hechos.length;
}

async function elegir(caja, nombre) {
  elegido = nombre;
  for (const b of caja.querySelectorAll(".fe-pestana")) b.setAttribute("aria-pressed", String(b.textContent === nombre));
  for (const tr of caja.querySelectorAll(".fe-tabla tbody tr")) tr.classList.toggle("elegida", tr.dataset.nombre === nombre);
  const grafica = $(".fe-grafica", caja);
  if (!nombre) { grafica.replaceChildren(); return; }
  grafica.dataset.ejercicio = nombre;
  const yo = peticion;
  let p = progresiones.get(nombre);
  if (!p) {
    try {
      p = await pedir(`/api/fuerza/ejercicio?nombre=${encodeURIComponent(nombre)}`);
    } catch (e) {
      if (yo === peticion && elegido === nombre) grafica.replaceChildren(nuevo("p", "fe-aviso-grafica", e.message));
      return;
    }
    progresiones.set(nombre, p);
  }
  if (yo !== peticion || elegido !== nombre) return;
  pintarGrafica(caja, p);
}

function pintarGrafica(caja, p) {
  const grafica = $(".fe-grafica", caja);
  const unidad = p.unidad === "reps" ? "reps" : "kg";
  const ancho = Math.max(420, Math.round(grafica.clientWidth || 760)); // 1 unit = 1 px: the letters keep their size
  const tip = nuevo("div", "fe-tip");
  tip.setAttribute("role", "status");
  const mostrar = (i) => {
    const q = p.puntos[i];
    tip.replaceChildren(nuevo("b", null, `${q.fecha} · ${q.texto} ${unidad}`),
      nuevo("span", null, [q.series_texto, unidad === "kg" ? `volumen ${q.volumen.valor} ${q.volumen.unidad}` : null]
        .filter(Boolean).join(" · ")));
    const x = JSON.parse(svg.dataset.x)[i];
    tip.style.left = `${(x / ancho) * 100}%`;
    tip.classList.toggle("a-la-izquierda", x > ancho * 0.6);
    for (const c of svg.querySelectorAll("circle.punto")) c.classList.toggle("encima", Number(c.dataset.i) === i);
  };
  const svg = graficaProgresion(p.puntos, { ancho, alto: 250, unidad, record: p.record.indice,
    volumen: unidad === "kg", alElegir: mostrar });
  grafica.replaceChildren(svg, tip);
  if (p.puntos.length) mostrar(p.puntos.length - 1);
  const aviso = $(".fe-aviso-grafica", caja);
  aviso.textContent = p.aviso ?? "";
  aviso.hidden = !p.aviso;
  const leyenda = $(".fe-leyenda", caja);
  const linea = (clase, texto) => { const s = nuevo("span"); s.append(nuevo("i", clase), texto); return s; };
  leyenda.replaceChildren(...[linea("ley-linea", unidad === "kg" ? "Serie más pesada (kg)" : "Mejor serie (reps)"),
    unidad === "kg" ? linea("ley-volumen", "Volumen del ejercicio (kg × reps)") : null, linea("ley-record", "Récord")]
    .filter(Boolean));
}

function pintarResumen(caja, r) {
  const mes = $(".fe-mes", caja);
  const filas = r?.mes ?? [];
  mes.replaceChildren(nuevo("h3", null, "Cómo vas este mes"), ...filas.map((m) => {
    const fila = nuevo("div", "mini");
    const texto = nuevo("div");
    texto.append(nuevo("b", null, m.nombre), nuevo("small", null, m.texto));
    fila.append(texto, etiqueta(m.etiqueta));
    return fila;
  }));
  if (!filas.length) mes.append(nuevo("p", "fe-fuente", r?.aviso ?? "Este mes aún no hay nada de fuerza apuntado."));
  const semana = $(".fe-semana", caja);
  const s = r?.semana;
  semana.hidden = !s;
  if (!s) return;
  const cifras = nuevo("div", "fe-cifras-2");
  cifras.append(cifra("Sesiones de fuerza", String(s.sesiones), `/${s.previstas}`),
    cifra("Volumen", s.volumen.valor, s.volumen.unidad));
  semana.replaceChildren(nuevo("h3", null, "Esta semana"), cifras, nuevo("p", "fe-fuente", s.texto));
}
