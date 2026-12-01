// El horario por defecto de los Tests, en configuracion.json del semestre:
//
//   "horario": {"envio": {"dia": "viernes", "hora": "12:00"}, "cierre": {"dia": "lunes", "hora": "10:15"}}
//
// Sin la clave, o con null, no hay horario y cada instancia nueva parte con
// Envío y Cierre vacíos. Con horario, parte con las fechas que le tocan
// (fechasDelHorario en preguntas.js), que se cambian a mano solo para ella.
// Es una sugerencia para el borrador: nada se programa hasta confirmar, y los
// trabajos no la leen (modulos/semestre/configuracion.py ignora la clave).
//
// La regla de la próxima fecha:
// - Sin instancia anterior, o si la anterior no tiene Envío: el primer envío
//   del horario después de ahora.
// - Con anterior: el envío del horario de la semana siguiente a la de la
//   anterior. La semana de la anterior es la del envío del horario más cercano
//   al suyo, así que mover una instancia de su viernes al jueves (o al sábado)
//   no corre a las que siguen: la próxima sigue en su viernes normal.
// - Si esa fecha ya cerró (su cierre pasó), la primera que todavía no cierra.
// - El cierre es el primer cierre del horario después del envío: de un envío
//   el viernes a un cierre el lunes, el lunes siguiente. Un cierre con el
//   mismo día y hora del envío queda una semana después.
//
// Las cuentas se hacen en hora de pared de Santiago ("2026-11-27T12:00"), día
// por día y sin pasar por instantes, para que el cambio de hora de septiembre
// y abril no corra la hora del envío. preguntas.js las pasa a ISO con su zona.

/** Los días como se guardan, con el índice de Date.getDay (0 = domingo). */
export const DIAS = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];
/** El orden en que se ofrecen: de lunes a domingo. */
export const DIAS_EN_ORDEN = [...DIAS.slice(1), DIAS[0]];

const MIN_DIA = 1440;
const SEMANA = 7 * MIN_DIA;
const sinTildes = (s) => String(s ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").trim().toLowerCase();
const QUE = { envio: "envío", cierre: "cierre" };

/** "9:05" o "09:05" -> "09:05"; null si no es una hora del día. */
export function horaValida(texto) {
  const m = /^(\d{1,2}):(\d{2})$/.exec(String(texto ?? "").trim());
  if (!m || Number(m[1]) > 23 || Number(m[2]) > 59) return null;
  return `${m[1].padStart(2, "0")}:${m[2]}`;
}

/**
 * El valor de la clave `horario` -> { horario, error }. `horario` queda con
 * los días como en DIAS y las horas en HH:MM, o null si no hay (sin clave o
 * null). Algo que no se entiende da null y el error, dicho para el docente.
 */
export function leerHorario(valor) {
  if (valor === null || valor === undefined) return { horario: null, error: "" };
  if (typeof valor !== "object" || Array.isArray(valor)) return { horario: null, error: "El horario no se entiende." };
  const horario = {};
  for (const parte of ["envio", "cierre"]) {
    const p = valor[parte];
    if (!p || typeof p !== "object") return { horario: null, error: `Falta el día y la hora de ${QUE[parte]}.` };
    const dia = DIAS.find((d) => sinTildes(d) === sinTildes(p.dia));
    if (!dia) return { horario: null, error: `Elija el día de ${QUE[parte]}.` };
    if (!String(p.hora ?? "").trim()) return { horario: null, error: `Falta la hora de ${QUE[parte]}.` };
    const hora = horaValida(p.hora);
    if (!hora) return { horario: null, error: `La hora de ${QUE[parte]} («${String(p.hora).trim()}») no es válida.` };
    horario[parte] = { dia, hora };
  }
  return { horario, error: "" };
}

/** Si dos horarios (ya leídos, o null) son el mismo. */
export const mismoHorario = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

/** «sale el viernes a las 12:00 y cierra el lunes a las 10:15». */
export const textoHorario = (h) => `sale el ${h.envio.dia} a las ${h.envio.hora} y cierra el ${h.cierre.dia} a las `
  + `${h.cierre.hora}`;

// ---------------------------------------------------------------- las cuentas, en hora de pared

/** "2026-11-27T12:00" -> minutos desde 1970 contando la hora de pared como si fuera UTC; null si no es fecha. */
function aMinutos(local) {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(String(local || ""));
  return m ? Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4]), Number(m[5])) / 60_000 : null;
}
const aLocal = (min) => new Date(min * 60_000).toISOString().slice(0, 16);

const regla = (p) => {
  const [h, m] = p.hora.split(":").map(Number);
  return { dia: DIAS.indexOf(p.dia), minutos: h * 60 + m };
};

/** La primera vez que toca la regla estrictamente después de `t` (minutos de pared). */
function siguiente(r, t) {
  const dia = Math.floor(t / MIN_DIA);
  const diaSemana = new Date(dia * 864e5).getUTCDay();
  const vez = (dia + ((r.dia - diaSemana + 7) % 7)) * MIN_DIA + r.minutos;
  return vez > t ? vez : vez + SEMANA;
}

/** La vez de la regla más cercana a `t`, antes o después (a igual distancia, la de antes). */
function masCercana(r, t) {
  const despues = siguiente(r, t);
  const antes = despues - SEMANA;
  return t - antes <= despues - t ? antes : despues;
}

/**
 * El envío que le toca a una instancia nueva, en hora de pared de Santiago.
 * `anterior` es el Envío de la instancia anterior ("" si no hay o no tiene) y
 * `ahora` la hora de pared de este momento, los dos "AAAA-MM-DDTHH:MM".
 */
export function envioDelHorario(horario, { anterior = "", ahora }) {
  const e = regla(horario.envio);
  const hoy = aMinutos(ahora);
  const previo = aMinutos(anterior);
  if (previo === null) return aLocal(siguiente(e, hoy));
  const envio = masCercana(e, previo) + SEMANA;
  // Cuánto dura abierta cada instancia: es la misma para todas las del horario.
  const abierta = siguiente(regla(horario.cierre), envio) - envio;
  // La primera que todavía no cierra; si la siguiente a la anterior ya cerró, esa.
  return aLocal(Math.max(envio, siguiente(e, hoy - abierta)));
}

/** El cierre que le sigue a un envío (hora de pared): el primero del horario después de él. */
export function cierreDelHorario(horario, envio) {
  const t = aMinutos(envio);
  return t === null ? "" : aLocal(siguiente(regla(horario.cierre), t));
}
