// Los grupos del semestre: configuracion.json, clave `grupos`, con sus nombres
// en orden (de 1 a 50). El lugar en la lista es lo que no cambia: el grupo 3
// se escribe `g3` en la columna Grupo de alumnos.csv y sus preguntas van en
// las columnas `G3 P1`, `G3 Pauta P1`… de preguntas.csv. El nombre se puede
// cambiar cuando se quiera.
//
// Sin la clave (2026-2 y antes) son los dos grupos de antes, control y
// tratamiento, con sus columnas Control P1 y Tratamiento P1.
//
// Gemela de modulos/semestre/configuracion.py (grupos_de, resolver,
// grupo_efectivo); pruebas/avisos.py compara las dos.

export const MAX_GRUPOS = 50;
export const MAX_NOMBRE = 40;

/** Los dos grupos de un semestre sin la lista. */
export const LEGADO = Object.freeze([
  Object.freeze({ clave: "control", prefijo: "Control", nombre: "Control" }),
  Object.freeze({ clave: "tratamiento", prefijo: "Tratamiento", nombre: "Tratamiento" }),
]);

/** «Grupo 1», «Grupo 2»…: los nombres con que parte una lista de n grupos. */
export const nombresPorDefecto = (n) => Array.from({ length: n }, (_, i) => `Grupo ${i + 1}`);

const espacios = (t) => String(t ?? "").split(/\s+/).filter(Boolean).join(" ");

function nombreDe(valor, i) {
  const texto = typeof valor === "string" || typeof valor === "number" ? espacios(valor) : "";
  return [...texto].slice(0, MAX_NOMBRE).join("") || `Grupo ${i}`;
}

/**
 * Los grupos según el contenido de configuracion.json (el objeto, o null sin
 * archivo): [{ clave, prefijo, nombre }]. Sin la clave, LEGADO. Una lista
 * vacía o que no es lista da un grupo; un nombre vacío queda «Grupo N»;
 * pasado el 50 no se leen más.
 */
export function gruposDe(datos) {
  if (!datos || typeof datos !== "object" || Array.isArray(datos) || !("grupos" in datos)) return LEGADO;
  const lista = Array.isArray(datos.grupos) && datos.grupos.length ? datos.grupos : ["Grupo 1"];
  return lista.slice(0, MAX_GRUPOS).map((n, k) => ({ clave: `g${k + 1}`, prefijo: `G${k + 1}`, nombre: nombreDe(n, k + 1) }));
}

/** Si son los dos grupos de antes (sin la clave `grupos` en configuracion.json). */
export const esLegado = (grupos) => grupos.length === 2 && grupos[0].clave === "control"
  && grupos[1].clave === "tratamiento";

const DE_ANTES = /^(Control|Tratamiento)( Pauta)? P([1-9])$/;

/**
 * La cabecera de preguntas.csv con las columnas de antes renombradas:
 * «Control P1» → «G1 P1», «Tratamiento Pauta P2» → «G2 Pauta P2». Si ya tiene
 * las del grupo 1, igual. Gemela de cabecera_con_grupos (configuracion.py) y
 * de cabeceraConGrupos del Worker (src/grupos.ts).
 */
export function cabeceraConGrupos(columnas) {
  if (columnas.some((c) => ["G1 P1", "G1 Pauta P1"].includes(String(c).trim()))) return [...columnas];
  return columnas.map((c) => {
    const m = String(c).trim().match(DE_ANTES);
    return m ? `G${m[1] === "Control" ? 1 : 2}${m[2] ?? ""} P${m[3]}` : c;
  });
}

const comparable = (t) => espacios(t).toLowerCase();

/**
 * El grupo que dice la columna Grupo de alumnos.csv, o null si está vacía o no
 * es ninguno. Vale la clave (g3, G3; control, tratamiento) o el nombre, sin
 * importar mayúsculas ni espacios de más.
 */
export function resolverGrupo(valor, grupos) {
  const texto = comparable(valor);
  if (!texto) return null;
  return grupos.find((g) => g.clave === texto) || grupos.find((g) => comparable(g.nombre) === texto) || null;
}

/** El grupo con que se le envía: el suyo o, si no tiene uno que exista, el primero. */
export const grupoEfectivo = (valor, grupos) => resolverGrupo(valor, grupos) || grupos[0];

/** Cómo se muestra un valor de la columna Grupo: el nombre de su grupo, o el valor tal cual. */
export function nombreGrupo(valor, grupos) {
  if (esLegado(grupos)) return String(valor ?? "");
  return resolverGrupo(valor, grupos)?.nombre ?? String(valor ?? "");
}

/** «Azul», «Azul y Rojo», «Azul, Rojo y Gris»; con `corto`, pasados tres, «Azul y 33 más». */
export function nombresDe(grupos, corto = false) {
  const nombres = grupos.map((g) => g.nombre);
  if (corto && nombres.length > 3) return `${nombres[0]} y ${nombres.length - 1} más`;
  return nombres.length === 1 ? nombres[0] : `${nombres.slice(0, -1).join(", ")} y ${nombres.at(-1)}`;
}

/**
 * Lo que impide guardar una lista de nombres: vacía, más de 50, un nombre
 * vacío, largo o repetido (sin mayúsculas ni espacios de más), o uno que se
 * confunde con la clave de otro grupo («g3»). [] si se puede.
 */
export function problemasGrupos(nombres) {
  const problemas = [];
  if (!nombres.length) problemas.push("Tiene que haber al menos un grupo.");
  if (nombres.length > MAX_GRUPOS) problemas.push(`El máximo es ${MAX_GRUPOS} grupos.`);
  const vistos = new Map();
  nombres.forEach((n, k) => {
    const limpio = espacios(n);
    const cual = `El grupo ${k + 1}`;
    if (!limpio) problemas.push(`${cual} no tiene nombre.`);
    else if ([...limpio].length > MAX_NOMBRE) problemas.push(`${cual} tiene un nombre de más de ${MAX_NOMBRE} letras.`);
    else if (/^g\d+$/i.test(limpio)) problemas.push(`${cual} no puede llamarse «${limpio}»: se confunde con la clave de un grupo.`);
    const clave = limpio.toLowerCase();
    if (limpio && vistos.has(clave)) problemas.push(`«${limpio}» está repetido (grupos ${vistos.get(clave)} y ${k + 1}).`);
    else if (limpio) vistos.set(clave, k + 1);
  });
  return problemas;
}

const lleno = (t) => String(t ?? "").trim() !== "";

/**
 * Lo que impide guardar la lista nueva de un semestre (Parámetros › Grupos),
 * además de problemasGrupos: quitar un grupo que tiene alumnos o su versión de
 * alguna pregunta, y cambiarle el nombre a un grupo que alumnos.csv escribe con
 * su nombre en vez de su clave (esos alumnos quedarían sin grupo, o en otro).
 * `antes`: los grupos guardados; `alumnos`: las filas de alumnos.csv como
 * objetos; `preguntas`: { columnas, filas } de preguntas.csv, o null.
 */
export function problemasCambioGrupos(antes, nombres, alumnos = [], preguntas = null) {
  const problemas = problemasGrupos(nombres);
  const cuantos = (n, uno, varios) => (n === 1 ? `1 ${uno}` : `${n} ${varios}`);
  for (const g of antes.slice(nombres.length)) {
    const n = alumnos.filter((a) => resolverGrupo(a.Grupo, antes) === g).length;
    if (n) problemas.push(`No se puede quitar «${g.nombre}»: ${cuantos(n, "alumno está", "alumnos están")} en ese grupo.`);
    const columnas = preguntas?.columnas ?? [];
    const propias = columnas.some((c, i) => c.startsWith(`${g.prefijo} `)
      && (preguntas.filas ?? []).some((f) => lleno(f[i])));
    if (propias) problemas.push(`No se puede quitar «${g.nombre}»: tiene su versión de alguna pregunta en Preguntas.`);
  }
  antes.slice(0, nombres.length).forEach((g, k) => {
    if (comparable(nombres[k]) === comparable(g.nombre)) return;
    const n = alumnos.filter((a) => comparable(a.Grupo) === comparable(g.nombre) && comparable(a.Grupo) !== g.clave).length;
    if (n) {
      problemas.push(`${cuantos(n, "alumno tiene", "alumnos tienen")} «${g.nombre}» escrito en la columna Grupo: `
        + `cámbielo por ${g.clave} en Alumnos antes de cambiarle el nombre al grupo.`);
    }
  });
  return problemas;
}
