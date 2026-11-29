// Los puntajes de una tarea, alumno por alumno (Tareas › Puntajes): lo que
// queda en notas.csv al mandar el feedback, con el nombre de la lista de
// alumnos y en orden alfabético. Quien recibió la pregunta y no respondió,
// con la tarea ya cerrada, queda con el mínimo de la escala de Tareas.
// La prueba es scripts/probar-puntajes.mjs.
import { leerCsv } from "./csv.js";

export const ESTADOS = {
  nota: "con nota",
  sin_respuesta: "no respondió",
  en_plazo: "no ha respondido (la tarea sigue abierta)",
  por_corregir: "respondió, sin corregir",
  por_revisar: "corregida, esperando revisión",
  descartada: "descartada, sin feedback",
};

/** "0.2" -> "+0,2"; "-0.1" -> "-0,1"; "0.0" -> "0,0". Con los decimales que trae. */
export function textoPuntaje(valor) {
  const t = String(valor ?? "").trim().replace(",", ".");
  if (!t || !Number.isFinite(Number(t))) return "";
  const n = Number(t);
  const decimales = (t.split(".")[1] || "").length;
  const cuerpo = Math.abs(n).toFixed(decimales).replace(".", ",");
  return n > 0 ? `+${cuerpo}` : n < 0 ? `-${cuerpo}` : cuerpo;
}

const sinTildes = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

/**
 * Una fila por alumno de la tarea: { Nombre, Correo, Puntaje, Estado }.
 * - `nombres`: Map correo -> nombre (la lista de alumnos y, de respaldo, el
 *   nombre que trae feedback_<T>.csv). Quien no está aparece con su correo.
 * - `minimo`: el mínimo de la escala de Tareas (escala.json), para quien no
 *   respondió. Sin escala, queda sin puntaje.
 * La tarea está cerrada cuando alguien ya tiene corrección: desde ahí, el que
 * no respondió no alcanza a hacerlo (el plazo de Tareas se cuenta en minutos).
 */
export function puntajesDeTarea(textoNotas, tarea, { nombres = new Map(), minimo = null } = {}) {
  const { columnas, filas } = leerCsv(textoNotas || "");
  const pos = Object.fromEntries(columnas.map((c, i) => [c, i]));
  if (pos.Flujo === undefined || pos.Item === undefined) return [];
  const v = (f, c) => String((pos[c] === undefined ? "" : f[pos[c]]) ?? "").trim();
  const t = String(tarea).trim().toUpperCase();
  const deLaTarea = filas.filter((f) => v(f, "Flujo") === "tarea" && v(f, "Item").toUpperCase() === t);
  const cerrada = deLaTarea.some((f) => v(f, "Nota") || v(f, "Corregido") || v(f, "Descartada"));
  const lista = deLaTarea.map((f) => {
    const correo = v(f, "Correo").toLowerCase();
    let estado;
    if (v(f, "Nota")) estado = "nota";
    else if (v(f, "Descartada")) estado = "descartada";
    else if (v(f, "Corregido")) estado = "por_revisar";
    else if (v(f, "Respondio")) estado = "por_corregir";
    else estado = cerrada ? "sin_respuesta" : "en_plazo";
    const puntaje = estado === "nota" ? textoPuntaje(v(f, "Nota"))
      : estado === "sin_respuesta" && minimo !== null ? textoPuntaje(minimo) : "";
    return { Nombre: nombres.get(correo) || correo, Correo: correo, Puntaje: puntaje, Estado: estado };
  });
  return lista.sort((a, b) => sinTildes(a.Nombre).localeCompare(sinTildes(b.Nombre), "es") || a.Correo.localeCompare(b.Correo));
}

/** El CSV para Excel en Chile: «Nombre;T2», punto y coma (el puntaje lleva coma decimal). */
export function csvDePuntajes(lista, tarea) {
  const campo = (x) => (/[";\r\n]/.test(x) ? `"${x.replaceAll('"', '""')}"` : x);
  const valor = (a) => a.Puntaje || (a.Estado === "nota" ? "" : ESTADOS[a.Estado]);
  return "﻿" + [`Nombre;${tarea}`, ...lista.map((a) => `${campo(a.Nombre)};${campo(valor(a))}`)].join("\r\n") + "\r\n";
}
