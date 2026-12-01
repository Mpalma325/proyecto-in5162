// Las respuestas de Tests que llegaron después del cierre y se corrigieron
// aparte (modulos/tests/tardias.py). Al corregirla, su 'respuesta' en
// log_envios.csv lleva en el Detalle "tardia; atraso_min=95": la misma marca
// que lee datos.log.es_tardia en Python. La ficha de Resultados la usa para
// decir que esa instancia llegó tarde y cuánto.
import { leerCsv } from "./csv.js";

const TARDIA = "tardia";

/**
 * Map "correo|instancia" -> minutos de atraso (null si el log no los dice),
 * de las respuestas de Tests marcadas como tardías. Si un alumno tiene varias
 * en la misma instancia, vale la última.
 */
export function tardiasDelLog(textoLog) {
  const { columnas, filas } = leerCsv(textoLog || "");
  const pos = Object.fromEntries(columnas.map((c, i) => [c, i]));
  const tardias = new Map();
  if (pos.Evento === undefined || pos.Detalle === undefined) return tardias;
  const v = (f, c) => String((pos[c] === undefined ? "" : f[pos[c]]) ?? "").trim();
  for (const f of filas) {
    if (v(f, "Evento") !== "respuesta" || v(f, "Flujo") !== "test") continue;
    const partes = v(f, "Detalle").split(";").map((p) => p.trim());
    if (!partes.includes(TARDIA)) continue;
    const atraso = partes.find((p) => p.startsWith("atraso_min="));
    const minutos = atraso ? Number(atraso.slice("atraso_min=".length)) : NaN;
    tardias.set(`${v(f, "Correo").toLowerCase()}|${v(f, "Item")}`, Number.isFinite(minutos) ? minutos : null);
  }
  return tardias;
}

/** «llegó 95 min después del cierre», «llegó 3 h 5 min…», «llegó 2 días…»; sin minutos, «llegó después del cierre». */
export function textoTardia(minutos) {
  if (minutos === null || minutos === undefined || !Number.isFinite(minutos) || minutos < 0) {
    return "llegó después del cierre";
  }
  const m = Math.round(minutos);
  let cuanto;
  if (m < 60) cuanto = `${m} min`;
  else if (m < 48 * 60) {
    const h = Math.floor(m / 60);
    cuanto = m % 60 ? `${h} h ${m % 60} min` : `${h} h`;
  } else cuanto = `${Math.round(m / (24 * 60))} días`;
  return `llegó ${cuanto} después del cierre`;
}
