// La configuración del semestre: configuracion.json, en su raíz.
//
//   {"revision": "revisar", "correo_muestra": "nota"}
//
// La misma lectura que modulos/semestre/configuracion.py: sin archivo rige lo
// de antes (automático); un archivo que no se entiende cuenta como revisión,
// para que ante la duda nada salga sin que el docente lo vea. La escribe solo
// Configuración › Tests › Notas y correo; los trabajos la leen al correr.
//
// El modo de revisión se elige en cada instancia (columna Revision de
// preguntas.csv, modoInstancia). El de configuracion.json queda de respaldo
// para las filas que no dicen el suyo.
//
// `horario` (opcional) es el horario por defecto de los Tests: con qué Envío y
// Cierre parte una instancia nueva (horario.js). Solo lo usa la página.
//
// `correccion` (opcional, módulo de rúbricas): "pauta" o "rubrica". Con
// "rubrica", la corrección usa la rúbrica en las instancias con todas sus
// rúbricas aprobadas (Configuración › Tests › Rúbricas). Sin la clave, o con
// otro valor, la pauta: así siguen los semestres de antes.
//
// `grupos` (opcional): los nombres de los grupos del semestre, en orden
// (grupos.js). Sin la clave, control y tratamiento, como siempre. Se edita en
// Configuración › General › Grupos.
//
// Las opciones del semestre (OPCIONES, opcionesDe), cada una con su valor por
// defecto igual a lo de siempre: `preguntas_por_test` (3), `limite_respuestas_tutoria`
// (4), `tareas_atraso_tolerado` (5 minutos), `tareas_minimo_caracteres` (8000) y
// `correo_partes` (qué partes del correo de corrección se ven y con qué
// rótulo). La misma lectura que configuracion.opciones_de (Python); el Worker
// valida lo mismo al guardar (src/configuracion.ts).

import { gruposDe, LEGADO } from "./grupos.js";
import { leerHorario } from "./horario.js";

export const RUTA_CONFIGURACION = "configuracion.json";
export const AUTO = "auto";
export const REVISAR = "revisar";
export const MUESTRAS = ["nota", "puntajes", "nada"];
export const CORRECCIONES = ["pauta", "rubrica"];

// ---------------------------------------------------------------- las opciones del semestre

/** clave -> [por defecto, mínimo, máximo]. El de defecto es lo de siempre. Gemela de configuracion.OPCIONES. */
export const OPCIONES = {
  preguntas_por_test: [3, 1, 9],
  limite_respuestas_tutoria: [4, 1, 20],
  tareas_atraso_tolerado: [5, 0, 60],
  tareas_minimo_caracteres: [8000, 0, 100000],
};
export const MAX_PREGUNTAS_POR_TEST = OPCIONES.preguntas_por_test[2];

/**
 * Las partes del correo de corrección, con su rótulo de siempre (el del título
 * depende de con qué se corrige) y con qué corrección aparecen. Gemela de
 * configuracion.PARTES_CORREO.
 */
export const PARTES_CORREO = [
  { id: "titulo", rotulo: "", nombre: "Título", ejemplo: "EVALUACIÓN SEGÚN PAUTA (o RÚBRICA)", con: ["pauta", "rubrica"] },
  { id: "respuesta", rotulo: "RESPUESTA", nombre: "La respuesta del alumno", con: ["pauta"] },
  { id: "evaluacion", rotulo: "EVALUACIÓN", nombre: "Puntaje de cada pregunta", con: ["pauta"], numero: true },
  { id: "justificacion", rotulo: "JUSTIFICACIÓN", nombre: "Justificación del puntaje", con: ["pauta"] },
  { id: "puntaje_total", rotulo: "PUNTAJE TOTAL", nombre: "Puntaje total", con: ["pauta"], numero: true },
  { id: "originalidad", rotulo: "ORIGINALIDAD", nombre: "Originalidad", con: ["pauta", "rubrica"] },
  { id: "justificacion_originalidad", rotulo: "JUSTIFICACIÓN ORIGINALIDAD", nombre: "Justificación de la originalidad",
    con: ["pauta", "rubrica"] },
  { id: "retroalimentacion", rotulo: "RETROALIMENTACIÓN", nombre: "Retroalimentación", con: ["pauta", "rubrica"] },
];
export const MAX_ROTULO = 60;

const NUMERO_TEXTO = /^\s*\d{1,6}\s*$/;

/** Un valor del JSON escrito como lo escribe str() de Python, para que el aviso sea el mismo. */
function comoPython(v, dentro = false) {
  if (v === null || v === undefined) return "None";
  if (typeof v === "boolean") return v ? "True" : "False";
  if (typeof v === "string") return dentro ? `'${v}'` : v;
  if (Array.isArray(v)) return `[${v.map((x) => comoPython(x, true)).join(", ")}]`;
  if (typeof v === "object") return `{${Object.entries(v).map(([k, x]) => `'${k}': ${comoPython(x, true)}`).join(", ")}}`;
  return String(v);
}

/** El valor de una opción entera, o el de defecto (con el problema anotado) si no está o no se entiende. */
function entero(datos, clave, problemas) {
  const [defecto, minimo, maximo] = OPCIONES[clave];
  const valor = datos[clave];
  if (valor === null || valor === undefined) return defecto;
  const n = typeof valor === "number" && Number.isInteger(valor) ? valor
    : typeof valor === "string" && NUMERO_TEXTO.test(valor) ? Number(valor) : null;
  if (n === null || n < minimo || n > maximo) {
    problemas.push(`${clave} «${comoPython(valor)}» no es un número `
      + `entero de ${minimo} a ${maximo}: rige ${defecto}`);
    return defecto;
  }
  return n;
}

/** Un rótulo limpio (espacios de más fuera), o null si no sirve: más de MAX_ROTULO, < > o caracteres de control. */
export function rotuloLimpio(valor) {
  if (typeof valor !== "string") return null;
  const texto = valor.split(/\s+/).filter(Boolean).join(" ");
  // eslint-disable-next-line no-control-regex
  return [...texto].length <= MAX_ROTULO && !/[<>\u0000-\u001f]/.test(texto) ? texto : null;
}

/** { parte: { mostrar, rotulo } } con todas las partes; "" es el rótulo de siempre. */
function partesDe(crudo, problemas) {
  const salida = Object.fromEntries(PARTES_CORREO.map((p) => [p.id, { mostrar: true, rotulo: "" }]));
  if (crudo === null || crudo === undefined) return salida;
  if (typeof crudo !== "object" || Array.isArray(crudo)) {
    problemas.push("correo_partes no es un objeto: el correo sale con todas sus partes");
    return salida;
  }
  for (const [parte, valor] of Object.entries(crudo)) {
    if (!(parte in salida)) { problemas.push(`correo_partes: «${parte}» no es una parte del correo`); continue; }
    if (!valor || typeof valor !== "object" || Array.isArray(valor)) {
      problemas.push(`correo_partes.${parte} no es un objeto: se muestra como siempre`);
      continue;
    }
    let mostrar = "mostrar" in valor ? valor.mostrar : true;
    if (typeof mostrar !== "boolean") {
      problemas.push(`correo_partes.${parte}.mostrar no es true ni false: se muestra`);
      mostrar = true;
    }
    let rotulo = rotuloLimpio(valor.rotulo ?? "");
    if (rotulo === null) {
      problemas.push(`correo_partes.${parte}.rotulo no sirve (texto de hasta ${MAX_ROTULO} caracteres, sin < ni >): `
        + "va el de siempre");
      rotulo = "";
    }
    salida[parte] = { mostrar, rotulo };
  }
  return salida;
}

/**
 * Las opciones según el contenido de configuracion.json (el objeto, o null sin
 * archivo): { valores, problemas }. Lo que falta o no se entiende toma el
 * valor por defecto. Gemela de configuracion.opciones_de.
 */
export function opcionesDe(datos) {
  const d = datos && typeof datos === "object" && !Array.isArray(datos) ? datos : {};
  const problemas = [];
  const valores = Object.fromEntries(Object.keys(OPCIONES).map((k) => [k, entero(d, k, problemas)]));
  valores.correo_partes = partesDe(d.correo_partes, problemas);
  return { valores, problemas };
}

/**
 * Lo que la página guarda en configuracion.json con una opción cambiada. Un
 * semestre sin el archivo (2026-2) lo recibe con lo que regía sin él
 * (automático y la nota en el correo): así nada más cambia. Las demás claves
 * se guardan como estaban. `conf` es lo que devuelve cargarConfiguracion.
 */
export function conOpcion(conf, cambios) {
  const base = { ...(conf.existe && !conf.ilegible ? conf.datos : { revision: conf.modo, correo_muestra: conf.muestra }) };
  // Una opción escrita a mano que no se entiende ya rige como la de defecto
  // (y la pantalla lo avisa): se guarda limpia, para que el Worker no rechace
  // el archivo por algo que no se está cambiando.
  const { valores, problemas } = opcionesDe(base);
  for (const clave of Object.keys(OPCIONES)) {
    if (problemas.some((p) => p.startsWith(`${clave} `))) delete base[clave];
  }
  if (problemas.some((p) => p.startsWith("correo_partes"))) {
    const limpias = partesParaGuardar(valores.correo_partes);
    if (Object.keys(limpias).length) base.correo_partes = limpias; else delete base.correo_partes;
  }
  return { ...base, ...cambios };
}

/**
 * correo_partes como se guarda: solo lo que no es lo de siempre ({ mostrar:
 * false } y los rótulos propios). `partes` es { parte: { mostrar, rotulo } }.
 */
export function partesParaGuardar(partes) {
  const salida = {};
  for (const { id } of PARTES_CORREO) {
    const p = partes?.[id] || {};
    const rotulo = rotuloLimpio(p.rotulo ?? "") || "";
    const cambio = { ...(p.mostrar === false ? { mostrar: false } : {}), ...(rotulo ? { rotulo } : {}) };
    if (Object.keys(cambio).length) salida[id] = cambio;
  }
  return salida;
}

/** Si una opción entera está bien: un entero dentro de su rango. Para validar el campo antes de guardar. */
export function opcionValida(clave, valor) {
  const [, minimo, maximo] = OPCIONES[clave];
  const n = typeof valor === "number" ? valor : NUMERO_TEXTO.test(String(valor ?? "")) ? Number(valor) : NaN;
  return Number.isInteger(n) && n >= minimo && n <= maximo;
}

/** "pauta" o "rubrica"; sin valor o con uno que no se entiende, la pauta. */
export function correccionDe(valor) {
  const texto = String(valor ?? "").trim().toLowerCase();
  return CORRECCIONES.includes(texto) ? texto : "pauta";
}

// Las pasadas extra de la corrección con rúbrica (configuracion.PASADAS, modulos/tests/pasadas.py).
export const PASADAS = ["verificar_correccion", "comentario_enfocado"];

/** { pasada: prendida }: solo `true` la prende (configuracion.pasadas_de). */
export function pasadasDe(datos) {
  const d = datos && typeof datos === "object" && !Array.isArray(datos) ? datos : {};
  return Object.fromEntries(PASADAS.map((p) => [p, d[p] === true]));
}

/**
 * El texto del archivo (o null si no existe) → { existe, modo, muestra, correccion, pasadas, horario, grupos, datos }.
 * `modo` es el de respaldo del semestre. `horario` es el horario por defecto
 * ya leído, o null; si la clave no se entiende, null y `errorHorario` dice por
 * qué. `datos` es el objeto tal cual, para guardarlo sin perder claves que la
 * página no conoce (también `revision`, que la página ya no cambia); null si
 * el archivo no se pudo leer.
 */
export function leerConfiguracion(texto) {
  // Las opciones de siempre: sin archivo o sin poder leerlo, los valores por defecto.
  const sinHorario = { horario: null, errorHorario: "", grupos: LEGADO, opciones: opcionesDe(null).valores,
    problemasOpciones: [], pasadas: pasadasDe(null) };
  if (texto === null || texto === undefined) {
    return { existe: false, modo: AUTO, muestra: "nota", correccion: "pauta", ...sinHorario, datos: null };
  }
  let datos;
  try {
    datos = JSON.parse(String(texto).replace(/^﻿/, "") || "{}");
  } catch {
    return { existe: true, modo: REVISAR, muestra: "nota", correccion: "pauta", ...sinHorario, datos: null, ilegible: true };
  }
  if (!datos || typeof datos !== "object" || Array.isArray(datos)) {
    return { existe: true, modo: REVISAR, muestra: "nota", correccion: "pauta", ...sinHorario, datos: null, ilegible: true };
  }
  // Con archivo pero sin la clave: revisión, igual que en Python.
  const valor = String(datos.revision || REVISAR).trim().toLowerCase();
  const modo = [AUTO, REVISAR].includes(valor) ? valor : REVISAR;
  const muestra = String(datos.correo_muestra || "nota").trim().toLowerCase();
  const { horario, error } = leerHorario(datos.horario);
  const { valores: opciones, problemas: problemasOpciones } = opcionesDe(datos);
  return { existe: true, modo, muestra: MUESTRAS.includes(muestra) ? muestra : "nota",
    correccion: correccionDe(datos.correccion), horario, errorHorario: error, grupos: gruposDe(datos),
    opciones, problemasOpciones, pasadas: pasadasDe(datos), datos };
}

/**
 * El modo de una instancia a partir de su columna Revision: `auto` o
 * `revisar` (sin importar mayúsculas ni espacios); vacía, `respaldo` (el de
 * configuracion.json; sin archivo, automático). Un valor que no se entiende
 * cuenta como revisión. Gemela de configuracion.modo_instancia (Python).
 */
export function modoInstancia(valor, respaldo) {
  const texto = String(valor || "").split(/\s+/).filter(Boolean).join(" ").toLowerCase();
  if (!texto) return respaldo;
  return [AUTO, REVISAR].includes(texto) ? texto : REVISAR;
}

/** Lee configuracion.json del semestre, con su etag para guardarlo. Sin archivo: { existe: false, … }. */
export async function cargarConfiguracion(semestre) {
  const r = await fetch(`/api/archivo/${encodeURIComponent(semestre)}/${RUTA_CONFIGURACION}`, { cache: "no-store" });
  if (r.status === 404) return { ...leerConfiguracion(null), etag: null };
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return { ...leerConfiguracion(await r.text()), etag: r.headers.get("etag") };
}

/** Lo que pasa con una corrección según el modo, dicho para el docente. */
export const describirModo = (modo) => (modo === AUTO
  ? "cada corrección sale al alumno apenas queda lista"
  : "las correcciones esperan en Tests › Revisar hasta que se aprueban");

// ---------------------------------------------------------------- el interruptor de cada instancia

/** El rótulo del interruptor: encendido es revisar, apagado es automático. */
export const ROTULO_REVISION = "Revisar las correcciones antes de enviarlas";

/** Lo que pasa en cada posición del interruptor, en una línea. */
export const AYUDA_REVISION = "Activado: cada corrección espera su aprobación en Tests › Revisar. "
  + "Desactivado: se envía apenas queda lista.";
