// Las rúbricas de Tests, sin pantalla: la gemela de modulos/tests/rubrica.py
// en lo que necesita la página (qué preguntas tiene una instancia, las
// huellas, el estado de cada rúbrica y la validación al editarla) y el
// resumen de una prueba de probar_rubrica.py. La vista está en rubricas.js;
// esto se prueba sin navegador (web/scripts/probar-rubricas.mjs, desde
// pruebas/web.py, contra el Python).
//
// <semestre>/tests_semanales/rubricas/<instancia>.json:
//   {"instancia": 3, "rubricas": {"P1": {estado, grupos, pregunta, pauta, huellas, referentes, criterios, …}}}
// La clave es «P1» si todos los grupos reciben la misma pregunta; si no, cada
// texto distinto va con el prefijo del primer grupo que lo recibe: «Control P1»
// y «Tratamiento P1», o «G1 P1» y «G3 P1» con la lista de grupos (grupos.js).
// Un criterio con «condicion» puede venir
// {"id", "aplica": false, "motivo"}: no se evalúa ni entra a la nota.

import { huella } from "./criterio.js";

export const NIVELES = ["1", "2", "3", "4", "5"];
/** Los prefijos de un semestre de antes. Uno con la lista de grupos usa los suyos: G1, G2… */
export const GRUPOS = ["Control", "Tratamiento"];
export const rutaRubricas = (instancia) => `tests_semanales/rubricas/${instancia}.json`;
/** Los criterios propios del semestre; sin el archivo, los de la base. */
export const RUTA_CRITERIOS = "tests_semanales/criterios.json";
/** Copia de modulos/tests/rubrica_base/criterios.json que deja `npm run preparar` (scripts/copiar-py.mjs). */
export const CRITERIOS_BASE = "/py/criterios.json";
/** Lo que deja probar_rubrica.py: probar_rubrica_<instancia>_<AAAAMMDD-HHMMSS>.csv. */
export const PRUEBA = /^tests_semanales\/data\/probar_rubrica_([1-9]\d{0,2})_(\d{8}-\d{6})\.csv$/;

// Los largos mínimos de validar_salida (rubrica.py).
const MINIMO = { nucleo: 10, respuesta: 20, nivel: 15, motivo: 10 };

const ID = /^[1-9]\d{0,2}$/;
const largo = (s) => [...String(s ?? "").trim()].length;

// ---------------------------------------------------------------- las preguntas de una instancia

/**
 * La fila de esa instancia, con encabezados y valores recortados, como la lee
 * preguntas.py (leer_archivo). De un id repetido vale la primera fila.
 * `tabla` es lo que devuelve leerCsv.
 */
function filaDe(tabla, instancia) {
  const columnas = tabla.columnas.map((c) => String(c ?? "").replace(/^﻿/, "").trim());
  const id = columnas.includes("Instancia") ? "Instancia" : columnas.includes("Semana") ? "Semana" : null;
  if (!id) return null;
  const j = columnas.indexOf(id);
  const fila = tabla.filas.find((f) => ID.test(String(f[j] ?? "").trim()) && Number(String(f[j]).trim()) === Number(instancia));
  return fila ? Object.fromEntries(columnas.map((c, i) => [c, String(fila[i] ?? "").trim()])) : null;
}

/**
 * Los prefijos de columna de los grupos: los del semestre (`grupos`, de
 * configuracion.json); sin ellos, los que dicen las columnas del archivo
 * (G1, G2…) o, si no tiene, Control y Tratamiento.
 */
export function prefijosDe(tabla, grupos = null) {
  if (grupos?.length) return grupos.map((g) => g.prefijo);
  const n = Math.max(0, ...tabla.columnas.map((c) =>
    Number(String(c ?? "").trim().match(/^G(\d{1,2}) (?:Pauta )?P[1-9]$/)?.[1] || 0)));
  return n ? Array.from({ length: n }, (_, k) => `G${k + 1}`) : [...GRUPOS];
}

/**
 * Cuántas preguntas se leen de una instancia: preguntas_por_test del semestre
 * si se conoce; si no, tres o las que digan las columnas, si son más
 * (preguntasDelArchivo en preguntas.js).
 */
export function preguntasPorTestDe(tabla, n = null) {
  if (n) return n;
  const mayor = Math.max(0, ...tabla.columnas.map((c) =>
    Number(String(c ?? "").trim().match(/ (?:Pauta )?P([1-9])$/)?.[1] || 0)));
  return Math.max(3, mayor);
}

/**
 * {clave: {grupos, pregunta, pauta}}, la gemela de rubrica.preguntas_de. El
 * grupo sin ninguna pregunta propia recibe las del primero. Si todos reciben
 * la misma pregunta con la misma pauta, la clave es «P1»; si no, cada texto
 * distinto va con el prefijo del primer grupo que lo recibe. `grupos`: los del
 * semestre (grupos.js); `n`: preguntas_por_test (preguntasPorTestDe). null si
 * la instancia no está en el archivo.
 */
export function preguntasDe(tabla, instancia, grupos = null, n = null) {
  const fila = filaDe(tabla, instancia);
  if (!fila) return null;
  const v = (c) => fila[c] ?? "";
  const prefijos = prefijosDe(tabla, grupos);
  const numeros = Array.from({ length: preguntasPorTestDe(tabla, n) }, (_, k) => k + 1);
  const propia = Object.fromEntries(prefijos.map((g) => [g, numeros.some((i) => v(`${g} P${i}`))]));
  const salida = {};
  for (const i of numeros) {
    const textos = [];
    for (const g of prefijos) {
      const fuente = g === prefijos[0] || propia[g] ? g : prefijos[0];
      const p = v(`${fuente} P${i}`);
      if (p) textos.push([g, p, v(`${fuente} Pauta P${i}`)]);
    }
    const distintos = [];
    for (const [g, p, pa] of textos) {
      const d = distintos.find((x) => x.pregunta === p && x.pauta === pa);
      if (d) d.grupos.push(g); else distintos.push({ grupos: [g], pregunta: p, pauta: pa });
    }
    if (distintos.length === 1 && textos.length === prefijos.length) {
      salida[`P${i}`] = { grupos: [...prefijos], pregunta: distintos[0].pregunta, pauta: distintos[0].pauta };
    } else {
      for (const d of distintos) salida[`${d.grupos[0]} P${i}`] = d;
    }
  }
  return salida;
}

/** El número de la pregunta de una clave: «Control P2» -> 2. */
export const numeroDe = (clave) => Number(String(clave).slice(-1));

/** El grupo de una clave: «Tratamiento P2» -> "Tratamiento", «G3 P2» -> "G3"; «P2», que es de todos, -> null. */
export const grupoDe = (clave) => String(clave).match(/^(.+) P[1-9]$/)?.[1] ?? null;

/**
 * Cómo se muestra una clave: tal cual en un semestre de antes («Control P1»);
 * con la lista de grupos, la pregunta y los grupos que la reciben
 * («P1 · Azul, Rojo y Gris»).
 */
export function rotuloClave(clave, item, grupos = null) {
  if (!grupos?.length || grupos[0].clave === "control" || !grupoDe(clave)) return clave;
  const nombres = (item?.grupos || []).map((p) => grupos.find((g) => g.prefijo === p)?.nombre ?? p);
  const lista = nombres.length > 3 ? `${nombres[0]} y ${nombres.length - 1} más`
    : nombres.length === 1 ? nombres[0] : `${nombres.slice(0, -1).join(", ")} y ${nombres.at(-1)}`;
  return `P${numeroDe(clave)} · ${lista}`;
}

// ---------------------------------------------------------------- huellas

/**
 * Un valor como json.dumps(valor, ensure_ascii=False, sort_keys=True) de
 * Python: «, » y «: » entre elementos y las claves ordenadas en cada nivel.
 * Los textos se escapan igual en los dos.
 */
export function jsonComoPython(v) {
  if (v === null || v === undefined) return "null";
  if (Array.isArray(v)) return `[${v.map(jsonComoPython).join(", ")}]`;
  if (typeof v === "object") {
    return `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}: ${jsonComoPython(v[k])}`).join(", ")}}`;
  }
  return JSON.stringify(v);
}

/** Los criterios como los deja leer_criterios: con «extension» si no venía. */
const conExtension = (criterios) => ("extension" in criterios ? criterios : { ...criterios, extension: "parrafo" });

/** La huella de los criterios, como rubrica.huella_criterios: solo lo que cambia la rúbrica. */
export function huellaCriterios(criterios) {
  const c = conExtension(criterios);
  const campo = (x, k) => (x && k in x ? x[k] : null);
  const util = {
    extension: c.extension,
    criterios: c.criterios.map((x) => Object.fromEntries(
      ["id", "descripcion", "niveles", "guia", "condicion"].map((k) => [k, campo(x, k)]))),
  };
  return huella(jsonComoPython(util));
}

/** {pregunta, pauta, criterios}, como rubrica.huellas. Sin criterios, la de criterios es null. */
export async function huellas(item, criterios) {
  return { pregunta: await huella(item.pregunta), pauta: await huella(item.pauta),
    criterios: criterios ? await huellaCriterios(criterios) : null };
}

// ---------------------------------------------------------------- estado

/** Aprobada o editada: el docente la vio. Las dos se usan para corregir; ninguna se regenera sola. */
export const revisada = (estado) => estado === "aprobada" || estado === "editada";

/**
 * El estado de una pregunta: { estado: "sin" | "propuesta" | "aprobada" | "editada", cambios }.
 * `cambios` dice qué cambió desde que se generó (pregunta, pauta, criterios),
 * como rubrica.desactualizada; si no se conocen los criterios (null), esos no cuentan.
 */
export function estadoDe(guardada, ahora) {
  if (!guardada) return { estado: "sin", cambios: [] };
  const antes = guardada.huellas || {};
  const cambios = ["pregunta", "pauta", "criterios"].filter((k) => ahora[k] !== null && antes[k] !== ahora[k]);
  const estado = revisada(guardada.estado) ? guardada.estado : "propuesta";
  return { estado, cambios };
}

const ROTULOS = { sin: "sin rúbrica", propuesta: "propuesta", aprobada: "aprobada", editada: "editada" };
export const textoEstado = (estado) => ROTULOS[estado] ?? estado;

/** «cambió la pauta», «cambiaron la pregunta y la pauta», «cambiaron los criterios». */
export function textoCambios(cambios) {
  const nombres = { pregunta: "la pregunta", pauta: "la pauta", criterios: "los criterios" };
  const lista = cambios.map((c) => nombres[c]);
  if (!lista.length) return "";
  const juntos = lista.length > 1 ? `${lista.slice(0, -1).join(", ")} y ${lista.at(-1)}` : lista[0];
  return `${lista.length > 1 || cambios[0] === "criterios" ? "cambiaron" : "cambió"} ${juntos}`;
}

/**
 * Lo que puede hacer el docente con una pregunta: aprobar una propuesta, o
 * una rúbrica cuya pregunta o pauta cambió (la adopta tal como está). Si
 * cambiaron los criterios, solo generarla de nuevo.
 */
export function sePuedeAprobar({ estado, cambios }) {
  if (estado === "sin" || cambios.includes("criterios")) return false;
  return estado === "propuesta" || cambios.length > 0;
}

/**
 * Lo que impide corregir una instancia con rúbrica, en corto: «P1 sin
 * rúbrica», «P2 propuesta», «Control P3 desactualizada». Vacío si está lista.
 * `estados` es { clave: estadoDe(...) }. La misma regla que
 * corregir_rubrica.faltantes: aprobada o editada, y al día.
 */
export function faltasCortas(estados) {
  return Object.entries(estados).sort(([a], [b]) => numeroDe(a) - numeroDe(b) || a.localeCompare(b))
    .map(([clave, e]) => (e.estado === "sin" ? `${clave} sin rúbrica`
      : !revisada(e.estado) ? `${clave} propuesta`
        : e.cambios.length ? `${clave} desactualizada` : null))
    .filter(Boolean);
}

/**
 * Para Inicio: las instancias de `instancias` a las que les falta algo para
 * corregirse con rúbrica, como [[n, faltasCortas], …]. `tabla` es preguntas.csv
 * leído; `leer(ruta)` trae el texto de un archivo del semestre (null si no
 * existe). Los criterios son los del semestre o, sin ellos, los de la base.
 * `grupos`: los del semestre; sin ellos, los que dicen las columnas (prefijosDe).
 */
export async function faltasDeInstancias(tabla, instancias, leer, grupos = null, preguntasPorTest = null) {
  const propios = await leer(RUTA_CRITERIOS).catch(() => null);
  let criterios = null;
  try {
    criterios = propios ? JSON.parse(propios.replace(/^\uFEFF/, ""))
      : await fetch(CRITERIOS_BASE, { cache: "no-store" }).then((r) => (r.ok ? r.json() : null));
  } catch { criterios = null; }
  if (!Array.isArray(criterios?.criterios)) criterios = null;
  const salida = [];
  for (const n of instancias) {
    const items = preguntasDe(tabla, n, grupos, preguntasPorTest);
    if (!items || !Object.keys(items).length) continue;
    let guardadas = {};
    try {
      const texto = await leer(rutaRubricas(n));
      guardadas = texto ? JSON.parse(texto.replace(/^\uFEFF/, "")).rubricas || {} : {};
    } catch { guardadas = {}; }
    const estados = {};
    for (const [clave, item] of Object.entries(items)) estados[clave] = estadoDe(guardadas[clave], await huellas(item, criterios));
    // Con la lista de grupos, «P1 · Verde sin rúbrica» en vez de «G3 P1 sin rúbrica».
    const faltas = faltasCortas(estados).map((texto) => {
      const clave = Object.keys(items).find((k) => texto.startsWith(`${k} `));
      return clave ? `${rotuloClave(clave, items[clave], grupos)}${texto.slice(clave.length)}` : texto;
    });
    if (faltas.length) salida.push([n, faltas]);
  }
  return salida;
}

/**
 * Una rúbrica en blanco para escribirla a mano: los criterios de ahora con
 * los niveles vacíos y los referentes por llenar. Al guardarla queda
 * «editada», que cuenta como aprobada (conEdicion). Las huellas son las de
 * ahora: está al día con la pregunta, la pauta y los criterios.
 */
export function enBlanco(item, ahora, criterios) {
  return {
    estado: "propuesta", grupos: item.grupos, pregunta: item.pregunta, pauta: item.pauta,
    huellas: { ...ahora }, origen: "a mano",
    referentes: { nucleo: "", elementos_requeridos: [], respuesta_canonica: "", respuesta_modal_ia: "" },
    criterios: criterios.criterios.map((c) => ({ id: c.id, ...(condicional(c) ? { aplica: true } : {}),
      niveles: Object.fromEntries(NIVELES.map((n) => [n, ""])) })),
  };
}

/**
 * El resumen de una instancia: «3 preguntas · 1 aprobada · 1 propuesta · 1 sin
 * rúbrica · 1 desactualizada», y si está lista para corregir con la rúbrica
 * (todas aprobadas o editadas, ninguna desactualizada).
 */
export function resumenInstancia(estados) {
  const n = estados.length;
  const cuenta = (f) => estados.filter(f).length;
  const partes = [`${n} ${n === 1 ? "pregunta" : "preguntas"}`];
  for (const [e, uno, varios] of [["aprobada", "aprobada", "aprobadas"], ["editada", "editada", "editadas"],
    ["propuesta", "propuesta", "propuestas"], ["sin", "sin rúbrica", "sin rúbrica"]]) {
    const k = cuenta((x) => x.estado === e);
    if (k) partes.push(`${k} ${k === 1 ? uno : varios}`);
  }
  const viejas = cuenta((x) => x.cambios.length > 0);
  if (viejas) partes.push(`${viejas} ${viejas === 1 ? "desactualizada" : "desactualizadas"}`);
  return { texto: partes.join(" · "), lista: n > 0 && estados.every((x) => revisada(x.estado) && !x.cambios.length) };
}

// ---------------------------------------------------------------- editar y aprobar

/** Si un criterio de criterios.json puede no aplicar a una pregunta (tiene «condicion»). */
export const condicional = (definicion) => Boolean(String(definicion?.condicion ?? "").trim());

/**
 * Lo que impide guardar una rúbrica editada, con los mismos mínimos con que
 * rubrica.py acepta la del modelo. `definiciones` es {id: criterio} de
 * criterios.json, o null si no se pudo leer: entonces puede no aplicar el que
 * ya traía «aplica».
 */
export function problemasRubrica(rubrica, definiciones) {
  const p = [];
  const r = rubrica.referentes || {};
  if (largo(r.nucleo) < MINIMO.nucleo) p.push("El núcleo está vacío o es muy corto.");
  if (!(r.elementos_requeridos || []).some((e) => largo(e))) p.push("Falta al menos un elemento requerido.");
  if (largo(r.respuesta_canonica) < MINIMO.respuesta) p.push("La respuesta esperada está vacía o es muy corta.");
  if (largo(r.respuesta_modal_ia) < MINIMO.respuesta) p.push("La respuesta típica de IA está vacía o es muy corta.");
  for (const c of rubrica.criterios || []) {
    const d = definiciones?.[c.id];
    const nombre = d?.nombre || c.id;
    if (c.aplica === false) {
      const puede = definiciones ? condicional(d) : true;
      if (!puede) p.push(`${nombre}: siempre aplica.`);
      else if (largo(c.motivo) < MINIMO.motivo) p.push(`${nombre}: falta el motivo de por qué no aplica.`);
      continue;
    }
    const cortos = NIVELES.filter((n) => largo(c.niveles?.[n]) < MINIMO.nivel);
    if (cortos.length) {
      p.push(`${nombre}: ${cortos.length === 1 ? `el nivel ${cortos[0]} está vacío o es muy corto`
        : `los niveles ${cortos.join(", ")} están vacíos o son muy cortos`}.`);
    }
  }
  return p;
}

/** Un criterio como lo guarda rubrica.py: los niveles, o «aplica»: false con su motivo. */
export function criterioGuardado({ id, aplica, motivo, niveles }, esCondicional) {
  if (aplica === false) return { id, aplica: false, motivo: String(motivo ?? "").trim() };
  return { id, ...(esCondicional ? { aplica: true } : {}),
    niveles: Object.fromEntries(NIVELES.map((n) => [n, String(niveles?.[n] ?? "").trim()])) };
}

/**
 * La rúbrica después de editarla: «editada», con lo escrito. Toma la pregunta
 * y la pauta de ahora, como al aprobar; la huella de los criterios queda la
 * de cuando se generó.
 */
export function conEdicion(guardada, { referentes, criterios }, item, ahora) {
  return { ...adoptar(guardada, item, ahora), estado: "editada",
    referentes: {
      nucleo: String(referentes.nucleo ?? "").trim(),
      elementos_requeridos: (referentes.elementos_requeridos || []).map((e) => String(e).trim()).filter(Boolean),
      respuesta_canonica: String(referentes.respuesta_canonica ?? "").trim(),
      respuesta_modal_ia: String(referentes.respuesta_modal_ia ?? "").trim(),
    },
    criterios };
}

/** Aprobada (una editada sigue editada), con la pregunta y la pauta de ahora. */
export function aprobada(guardada, item, ahora) {
  return { ...adoptar(guardada, item, ahora), estado: guardada.estado === "editada" ? "editada" : "aprobada" };
}

function adoptar(guardada, item, ahora) {
  return { ...guardada, grupos: item.grupos, pregunta: item.pregunta, pauta: item.pauta,
    huellas: { ...guardada.huellas, pregunta: ahora.pregunta, pauta: ahora.pauta } };
}

// ---------------------------------------------------------------- la prueba

/** La última prueba de una instancia entre los archivos del semestre: { ruta, fecha } o null. */
export function ultimaPrueba(archivos, instancia) {
  const suyas = archivos.map((a) => a.ruta.match(PRUEBA)).filter((m) => m && Number(m[1]) === Number(instancia));
  if (!suyas.length) return null;
  const m = suyas.sort((a, b) => a[2].localeCompare(b[2])).at(-1);
  return { ruta: m[0], fecha: m[2] };
}

/** «20261130-101500» -> «30/11 10:15». */
export const textoFechaPrueba = (f) => `${f.slice(6, 8)}/${f.slice(4, 6)} ${f.slice(9, 11)}:${f.slice(11, 13)}`;

/**
 * Un número con un decimal y signo, como f"{x:+.1f}" de Python. toFixed
 * redondea los empates exactos (0,25) hacia arriba y Python al par: se corrigen.
 */
export function unDecimal(x) {
  const abs = Math.abs(x);
  let decimas;
  // Un empate exacto en binario solo puede ser x,25 o x,75: abs * 4 es impar.
  if (Number.isInteger(abs * 4) && (abs * 4) % 2 === 1) {
    const piso = Math.floor(abs * 10);
    decimas = piso % 2 === 0 ? piso : piso + 1;
  } else {
    decimas = Math.round(Number(abs.toFixed(1)) * 10);
  }
  const negativo = x < 0 || Object.is(x, -0);
  return `${negativo ? "-" : "+"}${Math.floor(decimas / 10)},${decimas % 10}`;
}

const numero = (t) => {
  const s = String(t ?? "").trim().replace(",", ".");
  return s === "" || Number.isNaN(Number(s)) ? null : Number(s);
};

/**
 * Lo que imprime probar_rubrica.py al terminar: «10 probadas · Δ medio +0,2 ·
 * 7 a ±0,5 de la nota anterior». `filas` son las del CSV como objetos.
 */
export function resumenPrueba(filas) {
  const deltas = filas.map((f) => numero(f.Delta)).filter((d) => d !== null);
  const base = `${filas.length} ${filas.length === 1 ? "probada" : "probadas"}`;
  if (!deltas.length) return { texto: base, medio: null, cerca: 0 };
  const medio = deltas.reduce((a, d) => a + d, 0) / deltas.length;
  const cerca = deltas.filter((d) => Math.abs(d) <= 0.5).length;
  return { texto: `${base} · Δ medio ${unDecimal(medio)} · ${cerca} a ±0,5 de la nota anterior`, medio, cerca };
}

/**
 * Los niveles de una respuesta, por pregunta: de «P1 3/4/2/2 · P2 4/–/3/2» y
 * los racionales del CSV, [{ pregunta: "P1", criterios: [{ id, nivel, racional }] }].
 * Un criterio que no aplica a esa pregunta no viene.
 */
export function nivelesDe(fila) {
  let racionales = [];
  try { racionales = JSON.parse(fila.Racionales || "[]"); } catch { racionales = []; }
  const nombres = String(fila.Niveles || "").split(" · ").map((p) => p.split(" ")[0]);
  return (Array.isArray(racionales) ? racionales : []).map((r, i) => ({
    pregunta: nombres[i] || `P${i + 1}`,
    criterios: Object.entries(r || {}).map(([id, x]) => ({ id, nivel: x?.nivel, racional: x?.racional || "" })),
  }));
}

// ---------------------------------------------------------------- editar los criterios

/** Los largos esperados de una respuesta (rubrica.EXTENSIONES), en el orden de Python. */
export const EXTENSIONES = {
  lineas: "tres a cinco líneas de texto",
  parrafo: "un párrafo de unas ocho a doce líneas",
  parrafos: "dos a cuatro párrafos",
};
/** El criterio que da la originalidad del correo con rúbrica (correccion.CRITERIO_ORIGINALIDAD). */
export const CRITERIO_ORIGINALIDAD = "originalidad";

const esObjeto = (x) => Boolean(x) && typeof x === "object" && !Array.isArray(x);
// str() de Python sobre lo que venga en el JSON: lo que cuenta es el largo.
const comoTexto = (x) => (x === null || x === undefined ? "None" : typeof x === "boolean" ? (x ? "True" : "False")
  : typeof x === "object" ? JSON.stringify(x) : String(x));

/**
 * Lo que impide usar unos criterios: la gemela de rubrica.validar_criterios,
 * con los mismos mensajes y en el mismo orden. Vacío si sirven.
 */
export function validarCriterios(datos) {
  const lista = esObjeto(datos) ? datos.criterios : null;
  if (!Array.isArray(lista) || !lista.length) return ["no hay criterios"];
  const problemas = [];
  const extension = "extension" in datos ? datos.extension : "parrafo";
  if (!(typeof extension === "string" && Object.hasOwn(EXTENSIONES, extension))) {
    problemas.push(`extension debe ser ${Object.keys(EXTENSIONES).join(", ")}`);
  }
  const vistos = new Set();
  lista.forEach((c, i) => {
    const cid = esObjeto(c) && "id" in c ? comoTexto(c.id).trim() : "";
    const nombre = cid || `criterio ${i + 1}`;
    if (!cid) problemas.push(`${nombre}: falta el id`);
    else if (vistos.has(cid)) problemas.push(`${nombre}: id repetido`);
    vistos.add(cid);
    if (!esObjeto(c)) return;
    if (largo("descripcion" in c ? comoTexto(c.descripcion) : "") < 15) problemas.push(`${nombre}: la descripción es muy corta`);
    const niveles = c.niveles;
    const claves = esObjeto(niveles) ? Object.keys(niveles) : null;
    if (!claves || claves.length !== NIVELES.length || !NIVELES.every((n) => claves.includes(n))) {
      problemas.push(`${nombre}: necesita los niveles 1 a 5`);
    } else if (NIVELES.some((n) => largo(comoTexto(niveles[n])) < 10)) {
      problemas.push(`${nombre}: algún nivel está vacío o muy corto`);
    }
    if ("condicion" in c && largo(comoTexto(c.condicion)) < 15) problemas.push(`${nombre}: la condición está vacía o es muy corta`);
  });
  return problemas;
}

/**
 * El id de un criterio nuevo a partir de su nombre: minúsculas, sin tildes y
 * con guiones bajos («Uso de evidencia» → uso_de_evidencia), sin repetir uno
 * de `existentes`. El id no cambia después: las rúbricas guardadas van por él.
 */
export function idNuevo(nombre, existentes = []) {
  const base = String(nombre ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
    .replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40).replace(/_+$/, "") || "criterio";
  const usados = new Set(existentes);
  if (!usados.has(base)) return base;
  let k = 2;
  while (usados.has(`${base}_${k}`)) k += 1;
  return `${base}_${k}`;
}

/**
 * Qué cambió entre dos versiones de los criterios, en palabras, para el
 * historial: «agregado Uso de evidencia; quitado Originalidad; cambiado
 * Precisión conceptual (niveles, condición)». Vacío si no cambió nada.
 */
export function textoCambiosCriterios(antes, despues) {
  const lista = (d) => (Array.isArray(d?.criterios) ? d.criterios.filter(esObjeto) : []);
  const porId = (d) => new Map(lista(d).map((c) => [c.id, c]));
  const a = porId(antes);
  const b = porId(despues);
  const nombreDe = (c) => c?.nombre || c?.id;
  const partes = [];
  const agregados = lista(despues).filter((c) => !a.has(c.id)).map(nombreDe);
  const quitados = lista(antes).filter((c) => !b.has(c.id)).map(nombreDe);
  if (agregados.length) partes.push(`agregado ${agregados.join(", ")}`);
  if (quitados.length) partes.push(`quitado ${quitados.join(", ")}`);
  const CAMPOS = [["nombre", "nombre"], ["descripcion", "descripción"], ["niveles", "niveles"],
    ["condicion", "condición"], ["guia", "guía"]];
  for (const c of lista(despues)) {
    const previo = a.get(c.id);
    if (!previo) continue;
    const cambiados = CAMPOS.filter(([k]) => jsonComoPython(previo[k] ?? null) !== jsonComoPython(c[k] ?? null))
      .map(([, t]) => t);
    if (cambiados.length) partes.push(`cambiado ${nombreDe(c)} (${cambiados.join(", ")})`);
  }
  const ordenAntes = lista(antes).filter((c) => b.has(c.id)).map((c) => c.id).join();
  const ordenDespues = lista(despues).filter((c) => a.has(c.id)).map((c) => c.id).join();
  if (ordenAntes !== ordenDespues) partes.push("cambió el orden");
  if ((antes?.extension ?? "parrafo") !== (despues?.extension ?? "parrafo")) {
    partes.push(`largo esperado: ${EXTENSIONES[despues?.extension] ?? despues?.extension}`);
  }
  return partes.join("; ");
}

/**
 * «Ver qué cambia» al guardar criterios: las rúbricas guardadas que hoy están
 * al día con los criterios y quedarían desactualizadas (`quedanViejas`), y las
 * desactualizadas que vuelven a quedar al día (`vuelven`). `guardadas` es
 * [[instancia, { clave: rúbrica guardada }], …]; `antes` y `despues` son las
 * huellas de los criterios (huellaCriterios). Una rúbrica sin huella de
 * criterios no cuenta.
 */
export function rubricasQueCambian(guardadas, antes, despues) {
  const quedanViejas = [];
  const vuelven = [];
  if (antes === despues) return { quedanViejas, vuelven };
  for (const [instancia, rubricas] of guardadas) {
    for (const [clave, r] of Object.entries(rubricas || {})) {
      const h = r?.huellas?.criterios;
      if (!h) continue;
      const fila = { instancia, clave, estado: revisada(r.estado) ? r.estado : "propuesta" };
      if (h === antes) quedanViejas.push(fila);
      else if (h === despues) vuelven.push(fila);
    }
  }
  const orden = (x, y) => x.instancia - y.instancia || numeroDe(x.clave) - numeroDe(y.clave) || x.clave.localeCompare(y.clave);
  return { quedanViejas: quedanViejas.sort(orden), vuelven: vuelven.sort(orden) };
}
