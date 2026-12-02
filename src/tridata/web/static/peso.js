// The weight of today (unit 010; since unit 027 at the top of the Balance tab, which calls this module).
// Plain ES module, no build step. It ALWAYS shows today (decided by Andrés on 2026-10-21): the weight of today,
// its 7-day mean, the basal and the projection come from /api/dia without a date, and the weights of the 30 days
// that end today from /api/peso without `hasta`. It never follows the day looked at in Hoy.
// The server does every sum; this only draws.
// Unit 080 (R-223, S-74): a new weight is said to the coach («peso 72,4»), never written here; one already written
// down (today's, or one of «Últimos pesos») is changed with «Cambiar»: POST /api/peso/AAAA-MM-DD {kg}. «abc» or an
// impossible weight is not saved and the server says why; a good one fires `peso-cambiado` on `document`, so the
// Balance tab is painted again with the 7-day mean and the projection recomputed.
// Unit 017: the basal is in whole kcal. Unit 027: the Peso tab is gone; its chart is the one of Balance
// (grafica.js), so here only the card of today (with the weight goal) and «Últimos pesos» are left.
// Unit 129 (REC-66, R-395): that card has the new look (`tarjetaPeso`); «Cambiar» and «Últimos pesos» stay as they were.

const numero = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 0, useGrouping: "always" }); // whole kcal (R13)
const kilos = new Intl.NumberFormat("es-ES", { minimumFractionDigits: 1, maximumFractionDigits: 2 });
const ritmo = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 2 }); // 0,13 kg/semana must not read 0,1
const cabecera = new Intl.DateTimeFormat("es-ES", { weekday: "long", day: "numeric", month: "short" });
const diaMes = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "long" });
const semana = new Intl.DateTimeFormat("es-ES", { weekday: "long", day: "numeric" });
const diaCorto = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "short" }); // unit 129: «24 jul»
const DIAS_LINEA = 90; // unit 129: the line of the card «Peso», the last 3 months

function el(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  Object.assign(nodo, props);
  for (const hijo of hijos) if (hijo !== null && hijo !== undefined) nodo.append(hijo);
  return nodo;
}

const comoFecha = (iso) => new Date(`${iso}T12:00:00`);
const mayuscula = (t) => t.charAt(0).toUpperCase() + t.slice(1);
const sinComa = (t) => t.replace(",", "");
const diasEntre = (desde, hasta) => Math.round((comoFecha(hasta) - comoFecha(desde)) / 86_400_000);

async function leer(ruta) {
  try {
    const r = await fetch(ruta);
    return r.ok ? await r.json() : null;
  } catch {
    return null;
  }
}

// What Balance shows of the weight: `{ tarjeta, ultimos }` (`ultimos` null without any weight in 30 days), or
// `{ tarjeta }` with the warning when the PC does not answer. Today, always.
// Unit 129 (R-395): the card «Peso» of the new look — the last weight in large with its date, what it moved since the
// first weight of the last 3 months, the 7-day mean, a small line of those 3 months with the goal dashed and the bar
// of the way to the goal. The 3 months are the 30 days of /api/peso and the 60 before (two more /api/peso with `hasta`).
export async function cargarPeso() {
  const [dia, serie] = await Promise.all([leer("/api/dia"), leer("/api/peso")]);
  if (!serie) {
    return { tarjeta: el("p", { id: "peso-hoy", className: "aviso", textContent: "No he podido cargar tus pesos: no hay conexión con el PC." }), ultimos: null };
  }
  const hoy = serie.hasta;
  const antes = await Promise.all([30, 60].map((n) => leer(`/api/peso?hasta=${sumarDias(hoy, -n)}`)));
  const p = dia ? dia.peso : null;
  const delDia = serie.pesos.find((x) => x.dia === hoy) || null;
  return {
    tarjeta: tarjetaPeso(hoy, delDia, tresMeses(hoy, serie, antes), p, serie.objetivo),
    ultimos: serie.pesos.length ? ultimosDias(hoy, serie.pesos) : null,
  };
}

const sumarDias = (iso, n) => { const d = comoFecha(iso); d.setDate(d.getDate() + n); return d.toISOString().slice(0, 10); };
const corta = (iso) => diaCorto.format(comoFecha(iso)).replace(".", "");

// The weights of the 90 days that end today, oldest first, one per day.
function tresMeses(hoy, serie, antes) {
  const desde = sumarDias(hoy, -(DIAS_LINEA - 1));
  const porDia = new Map();
  for (const s of [...antes.filter(Boolean).reverse(), serie]) {
    for (const x of s.pesos) if (x.dia >= desde && x.dia <= hoy) porDia.set(x.dia, x);
  }
  return [...porDia.values()].sort((a, b) => (a.dia < b.dia ? -1 : 1));
}

function tarjetaPeso(hoy, delDia, pesos, p, objetivo) {
  const ultimo = pesos.at(-1) ?? null;
  const ejemplo = `«peso ${kilos.format(delDia ? delDia.kg : (ultimo?.kg ?? 72.4))}»`;
  const cab = el("div", { className: "peso-cab" },
    el("span", { id: "peso-cabecera", className: "cejilla", textContent: delDia ? `Peso de hoy · ${sinComa(cabecera.format(comoFecha(hoy)))}` : "Peso" }),
    ultimo && !delDia ? el("span", { id: "peso-fecha", className: "suave", textContent: `último: ${corta(ultimo.dia)}` }) : null);
  const lado = el("div", { className: "peso-lado" }, cambio(pesos), mediaSiete(p));
  const tarjeta = el("article", { id: "peso-hoy", className: "tarjeta peso-hoy peso-nuevo" }, cab,
    el("div", { className: "peso-cifras" },
      el("div", { className: "cifra num" }, el("span", { id: "peso-cifra", textContent: ultimo ? kilos.format(ultimo.kg) : "—" }),
        el("small", { textContent: " kg" })),
      lado));
  if (delDia) {
    tarjeta.append(el("div", { className: "peso-corregir" },
      el("span", { className: "suave ayuda-peso", textContent: "Si te has equivocado, cámbialo aquí." }),
      botonCambiar(delDia, "peso-cambiar", "Cambiar el peso de hoy")));
  }
  const kg = objetivo ? objetivo.kg : null;
  if (kg !== null && pesos.length) tarjeta.append(linea(hoy, pesos, kg));
  tarjeta.append(avance(pesos, p, objetivo), el("p", { className: "suave pie-peso" }, basal(p)));
  if (!delDia) tarjeta.append(...apuntar(pesos, ejemplo));
  return tarjeta;
}

// «▼ 4,8 kg desde el 24 jul»: the last weight against the first of the 3 months.
function cambio(pesos) {
  if (pesos.length < 2) return null;
  const primero = pesos[0], ultimo = pesos.at(-1);
  const kg = Math.round((ultimo.kg - primero.kg) * 10) / 10;
  const flecha = kg < 0 ? "▼" : kg > 0 ? "▲" : "=";
  return el("span", { id: "peso-cambio", className: kg < 0 ? "baja" : kg > 0 ? "sube" : "",
    textContent: `${flecha} ${kilos.format(Math.abs(kg))} kg desde el ${corta(primero.dia)}` });
}

function mediaSiete(p) {
  const media = p && p.media_7_dias;
  const dias = media ? ` · ${media.dias_con_peso} ${media.dias_con_peso === 1 ? "día" : "días"} con peso` : " · sin pesos en 7 días";
  return el("span", { id: "peso-media", className: "suave", textContent: `media 7 días: ${media ? `${kilos.format(media.kg)} kg` : "—"}${dias}` });
}

function basal(p) {
  const b = p && p.basal;
  const texto = !b || b.kcal === null ? "basal: sin dato"
    : `basal ${numero.format(b.kcal)} kcal${b.origen === "peso" ? ", con tu peso" : ", el de Ajustes"}`;
  return el("span", { id: "peso-basal", textContent: texto });
}

// The small line of the 3 months, with the goal dashed (only with a goal: R5).
function linea(hoy, pesos, kg) {
  const W = 300, H = 72, arriba = 6, abajo = 16;
  const desde = sumarDias(hoy, -(DIAS_LINEA - 1));
  const valores = [...pesos.map((x) => x.kg), kg];
  let min = Math.min(...valores), max = Math.max(...valores);
  if (max - min < 1) { min -= 0.5; max += 0.5; }
  const x = (iso) => Math.round((diasEntre(desde, iso) / (DIAS_LINEA - 1)) * (W - 8) * 10) / 10 + 4;
  const y = (v) => Math.round((arriba + (max - v) / (max - min) * (H - arriba - abajo)) * 10) / 10;
  const svg = svgEl("svg", { id: "peso-linea", class: "linea-peso", viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Peso de los últimos 3 meses: de ${kilos.format(pesos[0].kg)} a ${kilos.format(pesos.at(-1).kg)} kg; objetivo ${kilos.format(kg)} kg` });
  svg.append(
    svgEl("line", { class: "objetivo-mini", x1: 0, x2: W, y1: y(kg), y2: y(kg), "stroke-dasharray": "4 4" }),
    svgEl("text", { class: "texto-objetivo-mini", x: W, y: Math.min(H - 2, y(kg) + 12), "text-anchor": "end" }, `objetivo ${kilos.format(kg)} kg`),
    svgEl("polyline", { class: "linea-peso-mini", points: pesos.map((p) => `${x(p.dia)},${y(p.kg)}`).join(" ") }),
    svgEl("circle", { class: "punto-peso-mini", cx: x(pesos.at(-1).dia), cy: y(pesos.at(-1).kg), r: 4.5 }));
  return svg;
}

function svgEl(etiqueta, atributos, texto) {
  const nodo = document.createElementNS("http://www.w3.org/2000/svg", etiqueta);
  for (const [k, v] of Object.entries(atributos)) nodo.setAttribute(k, v);
  if (texto !== undefined) nodo.textContent = texto;
  return nodo;
}

// The goal: «Objetivo 75,0 kg el 4 dic · faltan 1,7 kg», the bar and «74 % del camino desde 81,5 kg».
function avance(pesos, p, objetivo) {
  const y = p && p.proyeccion;
  if (!objetivo) {
    return el("div", { id: "peso-objetivo", className: "objetivo-peso" },
      el("p", { className: "linea-objetivo-peso", textContent: "Sin objetivo de peso" }),
      el("p", { className: "suave", textContent: "Ponlo en la pestaña Ajustes." }));
  }
  const caja = el("div", { id: "peso-objetivo", className: "objetivo-peso" });
  const titulo = el("p", { className: "linea-objetivo-peso" }, el("b", { textContent: `Objetivo ${kilos.format(objetivo.kg)} kg` }),
    ` el ${corta(objetivo.fecha)}`);
  if (!pesos.length) {
    caja.append(el("div", { className: "dato-fila" }, titulo));
    return caja;
  }
  const inicio = pesos[0].kg, ultimo = pesos.at(-1).kg;
  const falta = Math.round((objetivo.kg - ultimo) * 10) / 10;
  const camino = objetivo.kg - inicio;
  const alcanzado = falta === 0 || (camino !== 0 && Math.sign(falta) !== Math.sign(camino));
  const pct = alcanzado ? 100 : camino === 0 ? 0 : Math.max(0, Math.min(100, Math.round((ultimo - inicio) / camino * 100)));
  const relleno = el("div", { className: "avance-relleno" });
  relleno.style.width = `${pct}%`;
  let ritmoTexto = "";
  if (y && y.kg_por_semana !== null && y.kg_por_semana !== undefined && !alcanzado) {
    ritmoTexto = ` · hace falta ${ritmo.format(Math.abs(y.kg_por_semana))} kg por semana`;
  } else if (y && y.faltan_kg !== null && y.kg_por_semana === null) {
    ritmoTexto = " · la fecha ya ha pasado";
  }
  caja.append(
    el("div", { className: "dato-fila" }, titulo,
      el("span", { className: "suave faltan", textContent: alcanzado ? "objetivo alcanzado" : `faltan ${kilos.format(Math.abs(falta))} kg` })),
    el("div", { className: "avance", role: "img", ariaLabel: `${pct} % del camino` }, relleno),
    el("p", { className: "suave camino", textContent: `${pct} % del camino desde ${kilos.format(inicio)} kg${ritmoTexto}` }));
  return caja;
}

// R-395: without a weight today, «Apuntar el peso de hoy». The weight is said to the coach (S-74): the button only
// says how; there is no field here. Without any weight yet, how is said from the start.
function apuntar(pesos, ejemplo) {
  const ayuda = el("p", { id: "peso-apuntar-ayuda", className: "suave ayuda-peso",
    textContent: pesos.length ? `Para apuntarlo, díselo al coach: ${ejemplo}. Lo apunta con tu «sí».`
      : `Aún no hay pesos. Para apuntar el de hoy, díselo al coach: ${ejemplo}.` });
  const boton = el("button", { type: "button", id: "peso-apuntar", className: "boton-peso", textContent: "Apuntar el peso de hoy" });
  ayuda.hidden = pesos.length > 0;
  boton.setAttribute("aria-expanded", String(!ayuda.hidden));
  boton.addEventListener("click", () => {
    ayuda.hidden = !ayuda.hidden;
    boton.setAttribute("aria-expanded", String(!ayuda.hidden));
  });
  return [boton, ayuda];
}

// -- unit 080 (R-223): change a weight already written down ------------------------------------------------------

// «Cambiar» opens, right after itself, the box to type the new value; only one box at a time.
function botonCambiar(peso, id, etiqueta) {
  const boton = el("button", { type: "button", className: "enlace-boton cambiar-peso", textContent: "Cambiar" });
  if (id) boton.id = id;
  boton.setAttribute("aria-label", etiqueta);
  boton.addEventListener("click", () => {
    document.querySelector(".editor-peso")?.remove();
    boton.after(editorPeso(peso));
  });
  return boton;
}

function editorPeso(peso) {
  const entrada = el("input", { type: "text", inputMode: "decimal", autocomplete: "off", value: kilos.format(peso.kg) });
  const aviso = el("p", { className: "aviso", role: "alert", hidden: true });
  const guardar = el("button", { type: "button", className: "principal", textContent: "Guardar" });
  const cancelar = el("button", { type: "button", textContent: "Cancelar" });
  const caja = el("div", { className: "editor-peso" },
    el("label", { className: "campo" }, el("span", { textContent: `Peso del ${diaMes.format(comoFecha(peso.dia))} (kg)` }), entrada),
    aviso, el("div", { className: "acciones" }, guardar, cancelar));
  cancelar.addEventListener("click", () => caja.remove());
  guardar.addEventListener("click", async () => {
    guardar.disabled = true;
    aviso.hidden = true;
    let r = null;
    let respuesta = {};
    try {
      r = await fetch(`/api/peso/${peso.dia}`, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ kg: entrada.value.trim() }) });
      respuesta = await r.json().catch(() => ({}));
    } catch { /* the PC is off */ }
    guardar.disabled = false;
    if (!r || !r.ok) {
      aviso.textContent = r ? (respuesta.error ?? "No se ha podido cambiar el peso.") : "No hay conexión con el PC: no se ha cambiado nada.";
      aviso.hidden = false;
      entrada.focus();
      return;
    }
    caja.remove();
    document.dispatchEvent(new CustomEvent("peso-cambiado", { detail: respuesta.peso }));
  });
  setTimeout(() => { entrada.focus(); entrada.select(); }, 0);
  return caja;
}

// The 7 most recent weights of those 30 days, newest first.
function ultimosDias(hoy, pesos) {
  const nombre = (iso) => {
    const atras = diasEntre(iso, hoy);
    if (atras === 0) return "Hoy";
    if (atras === 1) return "Ayer";
    return mayuscula(semana.format(comoFecha(iso)));
  };
  return el("article", { id: "peso-ultimos", className: "tarjeta lista" }, ...pesos.slice(-7).reverse().map((p) => el("div", { className: "fila-peso" },
    el("div", { className: "fila" },
      el("div", { className: "que" }, el("strong", { textContent: nombre(p.dia) }), p.nota ? el("span", { textContent: p.nota }) : null),
      el("div", { className: "kcal num", textContent: `${kilos.format(p.kg)} kg` })),
    botonCambiar(p, null, `Cambiar el peso de ${nombre(p.dia).toLowerCase()}`))));
}
