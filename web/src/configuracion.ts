/**
 * Lo que el Worker revisa de configuracion.json antes de guardarlo: las
 * opciones del semestre (las que la página cambia en sus pantallas), con la
 * misma regla que opcionesDe (public/configuracion.js) y opciones_de
 * (modulos/semestre/configuracion.py). Las demás claves (revision, grupos,
 * horario…) no se miran aquí: las validan la página y los trabajos al leerlas.
 * scripts/probar-opciones.mjs compara esto con la página.
 *
 * Un archivo que no es JSON o no es un objeto tampoco se rechaza: así se
 * guardaba antes, y los trabajos lo tratan como revisión.
 */

export const ARCHIVO = "configuracion.json";

// clave -> [por defecto, mínimo, máximo]
export const OPCIONES: Record<string, [number, number, number]> = {
  preguntas_por_test: [3, 1, 9],
  limite_respuestas_tutoria: [4, 1, 20],
  tareas_atraso_tolerado: [5, 0, 60],
  tareas_minimo_caracteres: [8000, 0, 100000],
};
export const PARTES = ["titulo", "respuesta", "evaluacion", "justificacion", "puntaje_total", "originalidad",
  "justificacion_originalidad", "retroalimentacion"];
const MAX_ROTULO = 60;
const NUMERO_TEXTO = /^\s*\d{1,6}\s*$/;

/** Los problemas de las opciones de configuracion.json; vacío si se puede guardar. */
export function problemasOpciones(texto: string): string[] {
  let datos: unknown;
  try {
    datos = JSON.parse(texto.replace(/^﻿/, "") || "{}");
  } catch {
    return [];
  }
  if (!datos || typeof datos !== "object" || Array.isArray(datos)) return [];
  const d = datos as Record<string, unknown>;
  const problemas: string[] = [];
  for (const [clave, [, minimo, maximo]] of Object.entries(OPCIONES)) {
    const valor = d[clave];
    if (valor === null || valor === undefined) continue;
    const n = typeof valor === "number" && Number.isInteger(valor) ? valor
      : typeof valor === "string" && NUMERO_TEXTO.test(valor) ? Number(valor) : null;
    if (n === null || n < minimo || n > maximo) problemas.push(`${clave} debe ser un entero de ${minimo} a ${maximo}`);
  }
  const partes = d.correo_partes;
  if (partes !== null && partes !== undefined) {
    if (typeof partes !== "object" || Array.isArray(partes)) {
      problemas.push("correo_partes debe ser un objeto");
    } else {
      for (const [parte, valor] of Object.entries(partes as Record<string, unknown>)) {
        if (!PARTES.includes(parte)) { problemas.push(`correo_partes: «${parte}» no es una parte del correo`); continue; }
        if (!valor || typeof valor !== "object" || Array.isArray(valor)) {
          problemas.push(`correo_partes.${parte} debe ser un objeto`);
          continue;
        }
        const v = valor as Record<string, unknown>;
        if ("mostrar" in v && typeof v.mostrar !== "boolean") problemas.push(`correo_partes.${parte}.mostrar debe ser true o false`);
        const rotulo = v.rotulo ?? "";
        const limpio = typeof rotulo === "string" ? rotulo.split(/\s+/).filter(Boolean).join(" ") : null;
        // eslint-disable-next-line no-control-regex
        if (limpio === null || [...limpio].length > MAX_ROTULO || /[<>\u0000-\u001f]/.test(limpio)) {
          problemas.push(`correo_partes.${parte}.rotulo debe ser un texto de hasta ${MAX_ROTULO} caracteres, sin < ni >`);
        }
      }
    }
  }
  return problemas;
}
