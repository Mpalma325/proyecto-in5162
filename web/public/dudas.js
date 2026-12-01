// Las dudas que los alumnos mandan sobre su corrección y lo que les respondió
// la tutoría (modulos/tests/tutoria.py), leídas de log_envios.csv. Una duda
// respondida deja dos filas con la misma Ronda: 'repregunta' (lo que escribió
// el alumno) y 'tutoria' (el HTML que mandó la IA). La que la IA no respondió
// deja una 'espera' con el motivo en Detalle, y espera a una persona hasta que
// una corrida posterior la responda: entonces queda su 'repregunta' con el
// mismo Message-ID. Tests › Responder dudas las lista (vista-dudas.js), la ficha del alumno muestra
// las suyas e Inicio las cuenta. Sin pantalla: scripts/probar-dudas.mjs.
import { leerCsv } from "./csv.js";

export const RESPONDIDA = "respondida";
export const ESPERA = "espera";

const HORA = 36e5;
// Inicio cuenta las que esperan de la última semana: nadie las marca como
// atendidas, así que sin un plazo el aviso quedaría para siempre.
export const DIAS_ESPERA = 7;

const sinAngulos = (v) => String(v ?? "").trim().replace(/^<+|>+$/g, "");
const instante = (iso) => {
  const t = new Date(String(iso ?? "").trim()).getTime();
  return Number.isNaN(t) ? 0 : t;
};

/**
 * Una entrada por duda, de la más reciente a la más antigua:
 * { Correo, Nombre, Flujo, Item, Estado, Cuando, Duda, Respuesta, Motivo, Ronda, Modelo }.
 * `Respuesta` es el HTML que mandó la IA (vacío si espera) y `Motivo`, por qué
 * no la respondió. `Cuando` es cuándo la atendió la tutoría o, si espera, la
 * primera vez que la vio. `nombres` es un Map correo -> nombre; quien no está
 * en él aparece con su correo.
 */
export function listaDeDudas(textoLog, nombres = new Map()) {
  const { columnas, filas } = leerCsv(textoLog || "");
  const pos = Object.fromEntries(columnas.map((c, i) => [c, i]));
  if (pos.Evento === undefined) return [];
  const v = (f, c) => String((pos[c] === undefined ? "" : f[pos[c]]) ?? "").trim();
  const respondidas = new Map(); // correo|flujo|item|ronda -> duda
  const esperas = new Map(); // Message-ID del correo (o correo|flujo|item|texto) -> duda
  const yaRespondidas = new Set(); // lo mismo, de las que la IA respondió
  for (const f of filas) {
    const evento = v(f, "Evento");
    if (evento !== "repregunta" && evento !== "tutoria" && evento !== ESPERA) continue;
    const correo = v(f, "Correo").toLowerCase();
    const [flujo, item] = [v(f, "Flujo"), v(f, "Item")];
    const lugar = `${correo}|${flujo}|${item}`;
    const nueva = (estado) => ({
      Correo: correo, Nombre: nombres.get(correo) || correo, Flujo: flujo, Item: item, Estado: estado,
      Cuando: v(f, "Timestamp"), Duda: "", Respuesta: "", Motivo: "", Ronda: v(f, "Ronda"), Modelo: "",
    });
    if (evento === ESPERA) {
      // Una vez por correo; si el mismo se anotó de nuevo, vale el último motivo.
      const id = sinAngulos(v(f, "MessageId")) || `${lugar}|${v(f, "Respuesta")}`;
      const duda = esperas.get(id) || { ...nueva(ESPERA), Duda: v(f, "Respuesta"), Ronda: "" };
      duda.Motivo = v(f, "Detalle") || duda.Motivo;
      esperas.set(id, duda);
      continue;
    }
    const clave = `${lugar}|${v(f, "Ronda")}`;
    if (!respondidas.has(clave)) respondidas.set(clave, nueva(RESPONDIDA));
    const duda = respondidas.get(clave);
    if (evento === "repregunta") {
      duda.Duda = v(f, "Respuesta");
      duda.Cuando = v(f, "Timestamp");
      yaRespondidas.add(sinAngulos(v(f, "MessageId")) || `${lugar}|${duda.Duda}`);
    } else {
      duda.Respuesta = v(f, "EvaluacionIA");
      duda.Modelo = v(f, "Modelo");
    }
  }
  const pendientes = [...esperas].filter(([id]) => !yaRespondidas.has(id)).map(([, d]) => d);
  return [...respondidas.values(), ...pendientes].sort((a, b) => instante(b.Cuando) - instante(a.Cuando));
}

/** Las de un alumno; con `flujo` e `item`, solo las de esa instancia o tarea. */
export function dudasDe(lista, correo, flujo = null, item = null) {
  const buscado = String(correo ?? "").trim().toLowerCase();
  return lista.filter((d) => d.Correo === buscado && (flujo === null || d.Flujo === flujo)
    && (item === null || d.Item === String(item)));
}

/**
 * Lo que dice Inicio: cuántas respondió la IA en las últimas 24 horas y
 * cuántas de los últimos DIAS_ESPERA días esperan a una persona.
 */
export function resumenDudas(lista, ahora = Date.now()) {
  const desde = (horas) => (d) => { const t = instante(d.Cuando); return t && ahora - t <= horas * HORA; };
  return {
    respondidasDesdeAyer: lista.filter((d) => d.Estado === RESPONDIDA).filter(desde(24)).length,
    esperan: lista.filter((d) => d.Estado === ESPERA).filter(desde(24 * DIAS_ESPERA)).length,
  };
}

/** «La IA respondió 3 dudas desde ayer.» */
export const textoDesdeAyer = (n) => `La IA respondió ${n} ${n === 1 ? "duda" : "dudas"} desde ayer.`;

/** «2 dudas de los últimos 7 días esperan a una persona.» */
export const textoEsperan = (n) => `${n} ${n === 1 ? "duda" : "dudas"} de los últimos ${DIAS_ESPERA} días `
  + `${n === 1 ? "espera" : "esperan"} a una persona.`;

/** Para la ficha: «2 respondidas por la IA en Tests · 1 en Tareas · 1 espera a una persona». */
export function textoFicha(suyas) {
  const respondidas = (flujo) => suyas.filter((d) => d.Estado === RESPONDIDA && d.Flujo === flujo).length;
  const [test, tarea] = [respondidas("test"), respondidas("tarea")];
  const esperan = suyas.filter((d) => d.Estado === ESPERA).length;
  const partes = [];
  if (test || tarea) {
    partes.push(`${test || tarea} ${(test || tarea) === 1 ? "respondida" : "respondidas"} por la IA `
      + `en ${test ? "Tests" : "Tareas"}`);
    if (test && tarea) partes.push(`${tarea} en Tareas`);
  }
  if (esperan) partes.push(`${esperan} ${esperan === 1 ? "espera" : "esperan"} a una persona`);
  return partes.join(" · ");
}
