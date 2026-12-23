// Unit 190: the ONE place of the small pieces every screen used to copy — making an element, calling the PC, showing a
// message and the ± of a signed field. Every screen imports them from here; no other file of static/ declares
// `el` (HTML), `nuevo`, `api`, `ponerMensaje` or `conSigno` (tests/test_js_comun_190.py guards it; `texto` of the SVG
// lives in escritorio-grafica.js). Unit 192: also `svg` (an SVG element, for the Plan and the desktop charts) and
// `pedir` (the reads of the desktop pages), guarded by tests/test_js_partido_192.py. Pure ES module: no state and no node of its own — each screen says which
// node and what to do when it knows whether the PC answered.

// An HTML element with these properties and children; a child null, undefined or false is left out (so
// `cond && el(…)` adds nothing when the condition fails).
export function el(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  Object.assign(nodo, props);
  for (const hijo of hijos) if (hijo !== null && hijo !== undefined && hijo !== false) nodo.append(hijo);
  return nodo;
}

// An element with a class and a text, each only if given (the desktop pages).
export function nuevo(etiqueta, clase, texto) {
  const e = document.createElement(etiqueta);
  if (clase) e.className = clase;
  if (texto != null) e.textContent = texto;
  return e;
}

// An SVG element with these attributes, put in `padre` if given.
export function svg(etiqueta, atributos = {}, padre = null) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", etiqueta);
  for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
  if (padre) padre.appendChild(e);
  return e;
}

// A read of the desktop pages: the JSON of the answer, or an Error with the text of the server (else «Error 500»).
export async function pedir(url) {
  const r = await fetch(url, { headers: { Accept: "application/json" } });
  const cuerpo = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(cuerpo.error || `Error ${r.status}`);
  return cuerpo;
}

// A call to the PC: GET without `cuerpo`, POST of JSON with it. Always answers `{ok, estado, datos}`; without the PC
// `estado` is 0 and `datos.error` is `sinConexion`. `alConectar(hay)` hears whether the PC answered: an answer of the
// server is the PC, a page without JSON and not ok (a proxy, the PC off behind tailscale) is not.
export async function api(ruta, cuerpo, {
  alConectar = null, sinConexion = "No hay conexión con el PC. Inténtalo de nuevo.",
} = {}) {
  const opciones = cuerpo === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo),
  };
  try {
    const r = await fetch(ruta, opciones);
    const datos = await r.json().catch(() => ({}));
    alConectar?.(r.ok || Boolean(datos.error));
    return { ok: r.ok, estado: r.status, datos };
  } catch {
    alConectar?.(false);
    return { ok: false, estado: 0, datos: { error: sinConexion } };
  }
}

// The message of a screen in its node: the text, and `tipo` ("error", "ok"… or nothing) as its class.
export function ponerMensaje(nodo, texto, tipo = "") {
  nodo.textContent = texto;
  nodo.className = tipo;
}

// iPhone's decimal keypad has no minus key: a ± button next to every signed % field flips the sign.
export function conSigno(entrada) {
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
