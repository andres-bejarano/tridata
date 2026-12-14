// Unit 153: the ONE place where dates and numbers get their language. Every screen asks here for its formats; no
// other file of static/ builds an `Intl` formatter, names a locale or writes a list of day or month names
// (tests/test_formato_153.py guards it). Pure ES module: no DOM, no state beyond a cache of formatters.
// Each function takes an optional `idioma` last ("es" | "en"); an unknown one falls back to the default.
// For "es" every function gives, byte for byte, what the screens wrote by hand before this unit.

export const IDIOMA_POR_DEFECTO = "es";
// "en" → en-GB: day before month and metric units (provisional; the English unit may change it in this line)
const LOCALES = { es: "es-ES", en: "en-GB" };

const idiomaDe = (idioma) => (Object.hasOwn(LOCALES, idioma ?? "") ? idioma : IDIOMA_POR_DEFECTO);
export const locale = (idioma) => LOCALES[idiomaDe(idioma)];

const cache = new Map();
const formateador = (Clase, opciones, idioma) => {
  const clave = `${Clase.name}|${locale(idioma)}|${JSON.stringify(opciones)}`;
  if (!cache.has(clave)) cache.set(clave, new Clase(locale(idioma), opciones));
  return cache.get(clave);
};

// A number formatter with these `Intl.NumberFormat` options: `formatoNumero(opciones).format(n)`. The formatter itself is
// made once per language and options (cache) when it is first used.
export const formatoNumero = (opciones = {}, idioma) => ({
  format: (n) => formateador(Intl.NumberFormat, opciones, idioma).format(n),
});

// A date formatter with these `Intl.DateTimeFormat` options: `formatoFecha(opciones).format(date)`, like `formatoNumero`.
export const formatoFecha = (opciones = {}, idioma) => ({
  format: (d) => formateador(Intl.DateTimeFormat, opciones, idioma).format(d),
});

// the named date functions take a Date or a "YYYY-MM-DD": that day at noon (local time, so no zone moves it to another day); a Date stays as it is
export const comoFecha = (d) => (typeof d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(d) ? new Date(`${d}T12:00:00`) : d);

// -- numbers ------------------------------------------------------------------------------------------------------

// whole, with the thousands point always («1.040»: es-ES does not group 4 digits by default)
export const enteras = (n, idioma) => formatoNumero({ maximumFractionDigits: 0, useGrouping: "always" }, idioma).format(n);

// with between `min` and `max` decimals («72,4», «0,04»); `miles` groups always («1.040,5»)
export const decimales = (n, { min = 0, max = 1, miles = false } = {}, idioma) => formatoNumero({
  ...(min ? { minimumFractionDigits: min } : {}), maximumFractionDigits: max, ...(miles ? { useGrouping: "always" } : {}),
}, idioma).format(n);

const SEPARADOR = { es: { decimal: ",", miles: "." }, en: { decimal: ".", miles: "," } };
const separador = (idioma) => SEPARADOR[idiomaDe(idioma)];

// `toFixed(d)` with the decimal comma («1,3»; a negative keeps its «-»): the chart of the desk
export const coma = (x, d = 1, idioma) => x.toFixed(d).replace(".", separador(idioma).decimal);

// the same with the typographic minus «−» (the nutrition of the desk: «−1,3»)
export const comaConSigno = (x, d = 1, idioma) => (x < 0 ? "−" : "") + coma(Math.abs(x), d, idioma);

// the value of an input as it is saved, only with the decimal comma (12.5 → «12,5»; none → "")
export const valorCampo = (n, idioma) => (n === null || n === undefined ? ""
  : String(n).replace(".", separador(idioma).decimal));

// a formatted number without its thousands separators, for an input («1.040» → «1040»)
export const sinMiles = (texto, idioma) => texto.split(separador(idioma).miles).join("");

// -- dates --------------------------------------------------------------------------------------------------------

// an abbreviation without its point («oct.» → «oct»; only the first one, as the screens did)
export const sinPunto = (texto) => texto.replace(".", "");

// «miércoles, 21 de octubre»
export const fechaLarga = (d, idioma) => formatoFecha({ weekday: "long", day: "numeric", month: "long" }, idioma)
  .format(comoFecha(d));

// «21 oct», without the point of the abbreviation
export const diaMesCorto = (d, idioma) => sinPunto(formatoFecha({ day: "numeric", month: "short" }, idioma).format(comoFecha(d)));

// «mié 21»
export const diaSemanaCorto = (d, idioma) => formatoFecha({ weekday: "short", day: "numeric" }, idioma).format(comoFecha(d));

// -- lists of names (the Spanish ones as the screens wrote them; English from Intl) ---------------------------------

const ES = {
  diasLargos: ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"],
  diasCortos: ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"],
  diasCortosMayuscula: ["Dom", "Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"],
  letras: ["L", "M", "X", "J", "V", "S", "D"],
  mesesLargos: ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
    "noviembre", "diciembre"],
  // the desk says «sep» and the Plan «sept»: kept as they were (hallazgos.md: candidate to unify)
  mesesCortos: ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"],
  mesesCortosPlan: ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"],
};
const DOMINGOS = [0, 1, 2, 3, 4, 5, 6].map((i) => new Date(2026, 9, 18 + i, 12)); // 2026-10-18 is a Sunday
const MESES = [...Array(12).keys()].map((m) => new Date(2026, m, 15, 12));
const deIntl = (fechasDe, opciones, idioma) => fechasDe.map((d) => sinPunto(formatoFecha(opciones, idioma).format(d)));
const desdeLunes = (lista) => [...lista.slice(1), lista[0]];

// Sunday first (the index of `Date.getDay()`): «domingo»…«sábado»
export const diasLargos = (idioma) => (idiomaDe(idioma) === "es" ? [...ES.diasLargos]
  : deIntl(DOMINGOS, { weekday: "long" }, idioma));

// Sunday first: «dom»…«sáb»; `mayuscula` «Dom»…«Sáb»; `lunes` starts on Monday
export const diasCortos = ({ mayuscula = false, lunes = false } = {}, idioma) => {
  const lista = idiomaDe(idioma) === "es" ? [...(mayuscula ? ES.diasCortosMayuscula : ES.diasCortos)]
    : deIntl(DOMINGOS, { weekday: "short" }, idioma);
  return lunes ? desdeLunes(lista) : lista;
};

// Monday first: the letter of each day «L M X J V S D»
export const letrasDia = (idioma) => (idiomaDe(idioma) === "es" ? [...ES.letras]
  : desdeLunes(deIntl(DOMINGOS, { weekday: "narrow" }, idioma)));

// «enero»…«diciembre»
export const mesesLargos = (idioma) => (idiomaDe(idioma) === "es" ? [...ES.mesesLargos]
  : deIntl(MESES, { month: "long" }, idioma));

// «ene»…«dic» (the desk: «sep»); `plan` the list of the Plan («sept»)
export const mesesCortos = ({ plan = false } = {}, idioma) => (idiomaDe(idioma) === "es"
  ? [...(plan ? ES.mesesCortosPlan : ES.mesesCortos)] : deIntl(MESES, { month: "short" }, idioma));
