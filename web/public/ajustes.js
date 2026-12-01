// Las notas cambiadas a mano (modulos/datos/ajustar.py), leídas de
// log_envios.csv: a quién, en qué test o tarea, de qué nota a cuál, cuánto
// cambió y por qué. Resultados › Ajustes las muestra por alumno, en orden
// alfabético. Del mismo log, las dudas que respondió la tutoría a un alumno,
// para su ficha. La prueba es scripts/probar-ajustes.mjs.
import { leerCsv } from "./csv.js";

/**
 * Cuántas dudas le respondió la tutoría a un alumno (eventos `tutoria`), por
 * separado las de Tests y las de Tareas: { test, tarea }.
 */
export function dudasRespondidas(textoLog, correo) {
  const { columnas, filas } = leerCsv(textoLog || "");
  const [ev, co, fl] = ["Evento", "Correo", "Flujo"].map((c) => columnas.indexOf(c));
  const cuenta = { test: 0, tarea: 0 };
  if (ev < 0 || co < 0 || fl < 0) return cuenta;
  const buscado = String(correo ?? "").trim().toLowerCase();
  for (const f of filas) {
    const flujo = String(f[fl] ?? "").trim();
    if (String(f[ev] ?? "").trim() === "tutoria" && Object.hasOwn(cuenta, flujo)
      && String(f[co] ?? "").trim().toLowerCase() === buscado) cuenta[flujo] += 1;
  }
  return cuenta;
}

// Los eventos que dejan una nota: sirven para saber la nota anterior de los
// ajustes viejos, que no la anotaban en el detalle.
const DEJAN_NOTA = new Set(["evaluacion", "ajuste", "recalculo"]);

const aNumero = (t) => {
  const s = String(t ?? "").trim().replace(",", ".");
  return s && Number.isFinite(Number(s)) ? Number(s) : null;
};
const decimalesDe = (t) => (String(t).trim().split(/[.,]/)[1] || "").length;

/** "5,5" y "6,5" -> "+1,0"; con los decimales de la nota que más tenga. Sin una de las dos, "". */
export function textoCambio(antes, despues) {
  const a = aNumero(antes);
  const d = aNumero(despues);
  if (a === null || d === null) return "";
  const dec = Math.max(decimalesDe(antes), decimalesDe(despues));
  const dif = Math.round((d - a) * 10 ** dec) / 10 ** dec;
  if (dif === 0) return "0";
  return `${dif > 0 ? "+" : "-"}${Math.abs(dif).toFixed(dec).replace(".", ",")}`;
}

/**
 * El Detalle de un ajuste: "motivo (antes: 5,5; por x@y.cl; avisado por correo)".
 * Los primeros ajustes de 2026-2 se hicieron antes de ese formato y traen solo
 * el motivo: `antes` queda en null para buscarla en el log.
 */
export function leerDetalle(detalle) {
  const t = String(detalle ?? "").trim();
  // «por» puede traer paréntesis: «por claude-code (por marcelo)».
  const m = t.match(/^([\s\S]*?)\s*\(antes: ([^;]*); por ([^;]*?)(; avisado por correo)?\)$/);
  if (!m) return { motivo: t, antes: null, por: "", avisado: false };
  const antes = m[2].trim();
  return { motivo: m[1].trim(), antes: antes === "sin nota" ? "" : antes, por: m[3].trim(), avisado: Boolean(m[4]) };
}

/**
 * Los ajustes del log, uno por fila, ordenados por nombre y, para un mismo
 * alumno, por fecha. `nombres` es un Map correo -> nombre; quien no está en él
 * aparece con su correo.
 */
export function listaDeAjustes(textoLog, nombres = new Map()) {
  const { columnas, filas } = leerCsv(textoLog || "");
  const pos = Object.fromEntries(columnas.map((c, i) => [c, i]));
  if (pos.Evento === undefined) return [];
  const v = (f, c) => String((pos[c] === undefined ? "" : f[pos[c]]) ?? "").trim();
  const previa = new Map();
  const lista = [];
  for (const f of filas) {
    const evento = v(f, "Evento");
    if (!DEJAN_NOTA.has(evento)) continue;
    const correo = v(f, "Correo").toLowerCase();
    const clave = `${correo}|${v(f, "Flujo")}|${v(f, "Item")}`;
    const nota = v(f, "Nota");
    if (evento === "ajuste") {
      const d = leerDetalle(v(f, "Detalle"));
      const antes = d.antes ?? previa.get(clave) ?? "";
      lista.push({
        Nombre: nombres.get(correo) || correo, Correo: correo, Flujo: v(f, "Flujo"), Item: v(f, "Item"),
        Antes: antes, Despues: nota, Cambio: textoCambio(antes, nota),
        Motivo: d.motivo, Por: d.por, Avisado: d.avisado, Cuando: v(f, "Timestamp"),
      });
    }
    if (nota) previa.set(clave, nota);
  }
  const orden = new Intl.Collator("es", { sensitivity: "base" });
  return lista.sort((a, b) => orden.compare(a.Nombre, b.Nombre) || a.Cuando.localeCompare(b.Cuando));
}
