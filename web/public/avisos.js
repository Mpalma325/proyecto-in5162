// Los avisos sobre los correos de los alumnos que Inicio pone en «Requiere
// atención»: los que rebotan (modulos/rebotes.py) y los repetidos, en la lista
// de alumnos o en una tarea (modulos/tareas/alumnos.py). El chequeo de Tareas
// usa los mismos textos. Sin pantalla: scripts/probar-avisos.mjs prueba las
// gemelas contra el Python (pruebas/avisos.py).

const limpio = (v) => String(v || "").trim();
const minusculas = (v) => limpio(v).toLowerCase();

/** "a", "a y b", "a, b y c". */
const enumerar = (xs) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} y ${xs.at(-1)}`);

/** Las filas de un CSV leído con leerCsv como objetos, con las columnas recortadas como en el Python (_csv.py). */
export function filasDe({ columnas, filas }) {
  const nombres = columnas.map((c) => String(c).replace(/﻿/g, "").trim());
  return filas.map((f) => Object.fromEntries(nombres.map((c, i) => [c, f[i] ?? ""])));
}

/**
 * Los rebotes cuya dirección sigue en alumnos.csv: uno por dirección, el
 * último, con el nombre de hoy. Del más reciente al más antiguo y, con la misma
 * fecha, por dirección. Así el aviso se va apenas se corrige la dirección.
 * Gemela de modulos/rebotes.py (vigentes).
 */
export function rebotesVigentes(rebotes, alumnos) {
  const nombres = new Map();
  for (const f of alumnos) {
    const correo = minusculas(f.Correo);
    if (correo) nombres.set(correo, limpio(f.Nombre));
  }
  const ultimo = new Map();
  for (const r of rebotes) {
    const correo = minusculas(r?.correo);
    if (!nombres.has(correo)) continue;
    if (!ultimo.has(correo) || String(r.fecha || "") > String(ultimo.get(correo).fecha || "")) ultimo.set(correo, r);
  }
  return [...ultimo].map(([correo, r]) => ({
    correo, nombre: nombres.get(correo) || correo, fecha: String(r.fecha || ""),
    asunto: String(r.asunto || ""), motivo: String(r.motivo || ""),
  })).sort((a, b) => (a.fecha !== b.fecha ? (a.fecha < b.fecha ? 1 : -1)
    : a.correo < b.correo ? -1 : a.correo > b.correo ? 1 : 0));
}

/**
 * Los correos que están en más de una fila de alumnos.csv, sin mayúsculas ni
 * espacios en los bordes, en el orden en que se repiten. Gemela de
 * una_por_correo (modulos/tareas/alumnos.py).
 */
export function correosRepetidos(alumnos) {
  const vistos = new Set();
  const repetidos = [];
  for (const f of alumnos) {
    const correo = minusculas(f.Correo);
    if (!correo) continue;
    if (vistos.has(correo) && !repetidos.includes(correo)) repetidos.push(correo);
    vistos.add(correo);
  }
  return repetidos;
}

/** Lo que sigue a «Atención:» cuando hay correos repetidos en la lista de alumnos. */
export function textoRepetidos(correos) {
  return correos.length === 1
    ? `${correos[0]} está repetido en la lista de alumnos: cuenta una vez, con la última fila.`
    : `${enumerar(correos)} están repetidos en la lista de alumnos: cada uno cuenta una vez, con la última fila.`;
}

/** Lo que sigue a «Atención:» cuando un alumno tiene dos correos en una tarea (dos_correos del chequeo). */
export function textoDosCorreos(tarea, d) {
  const n = d.correos.length;
  const archivos = d.archivos?.length ? ` (${enumerar(d.archivos)})` : "";
  return `En ${tarea}, ${d.nombre} tiene ${n === 2 ? "dos" : n} correos: ${enumerar(d.correos)}${archivos}.`;
}

/**
 * El chequeo de Tareas más reciente ({ ruta, tarea }), de la lista de archivos
 * del semestre, o null. Inicio muestra solo ese: el de una tarea ya cerrada no
 * se arregla.
 */
export function ultimoChequeo(archivos) {
  let elegido = null;
  for (const a of archivos) {
    const m = a.ruta.match(/^tareas\/cache\/chequeo_(T\d{1,2})\.json$/);
    if (m && (!elegido || String(a.subido || "") > String(elegido.subido || ""))) elegido = { ...a, tarea: m[1] };
  }
  return elegido && { ruta: elegido.ruta, tarea: elegido.tarea };
}
