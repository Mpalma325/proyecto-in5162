/**
 * Un semestre nuevo parte con dos grupos con nombre aunque la plantilla sea de
 * antes (sin la clave `grupos` en configuracion.json, con las columnas Control
 * y Tratamiento en preguntas.csv). Lo usa el Worker al crear un semestre desde
 * la plantilla (cambiarSemestre). Gemela de con_grupos_al_crear
 * (modulos/semestre/gestion.py); pruebas/grupos.py compara las dos.
 *
 * configuracion.json recibe "grupos": ["Grupo 1", "Grupo 2"] si no la tiene,
 * y las columnas Control y Tratamiento de preguntas.csv (y su ejemplo) pasan a
 * ser las de G1 y G2. Un configuracion.json que no se puede leer queda igual.
 */

export const ARCHIVO_CONFIGURACION = "configuracion.json";
export const CON_GRUPOS = [ARCHIVO_CONFIGURACION, "tests_semanales/data/preguntas.csv",
  "tests_semanales/data/preguntas.example.csv"];
export const GRUPOS_AL_CREAR = 2;
const DE_ANTES = /^(Control|Tratamiento)( Pauta)? P([1-9])$/;

/** «Control P1» → «G1 P1», «Tratamiento Pauta P2» → «G2 Pauta P2». Con las del grupo 1 ya puestas, igual. */
export function cabeceraConGrupos(columnas: string[]): string[] {
  if (columnas.some((c) => c.trim() === "G1 P1" || c.trim() === "G1 Pauta P1")) return [...columnas];
  return columnas.map((c) => {
    const m = c.trim().match(DE_ANTES);
    return m ? `G${m[1] === "Control" ? 1 : 2}${m[2] ?? ""} P${m[3]}` : c;
  });
}

/** Las celdas de una línea de CSV (comillas dobles, como csv.reader). */
function celdas(linea: string): string[] {
  const salida: string[] = [];
  let actual = "";
  let entre = false;
  for (let i = 0; i < linea.length; i++) {
    const ch = linea[i];
    if (entre) {
      if (ch === '"' && linea[i + 1] === '"') { actual += '"'; i++; } else if (ch === '"') entre = false; else actual += ch;
    } else if (ch === '"') entre = true;
    else if (ch === ",") { salida.push(actual); actual = ""; } else actual += ch;
  }
  salida.push(actual);
  return salida;
}

/** Una línea de CSV con comillas solo donde hacen falta (como csv.writer). */
const linea = (valores: string[]) => valores
  .map((v) => (/[",\r\n]/.test(v) ? `"${v.replaceAll('"', '""')}"` : v)).join(",");

/** El texto de un archivo de la plantilla como queda en el semestre nuevo. */
export function conGruposAlCrear(ruta: string, texto: string): string {
  const limpio = texto.replace(/^﻿/, "");
  if (ruta === ARCHIVO_CONFIGURACION) {
    let datos: unknown;
    try {
      datos = JSON.parse(limpio || "{}");
    } catch {
      return texto;
    }
    if (!datos || typeof datos !== "object" || Array.isArray(datos) || "grupos" in datos) return texto;
    const grupos = Array.from({ length: GRUPOS_AL_CREAR }, (_, i) => `Grupo ${i + 1}`);
    return `${JSON.stringify({ ...(datos as Record<string, unknown>), grupos })}\n`;
  }
  if (!CON_GRUPOS.includes(ruta)) return texto;
  const corte = limpio.indexOf("\n");
  const primera = corte < 0 ? limpio : limpio.slice(0, corte);
  const resto = corte < 0 ? "" : limpio.slice(corte);
  const fin = primera.endsWith("\r") ? "\r" : "";
  const columnas = celdas(primera.replace(/\r$/, ""));
  const nuevas = cabeceraConGrupos(columnas);
  if (nuevas.every((c, i) => c === columnas[i])) return texto;
  return linea(nuevas) + fin + resto;
}
