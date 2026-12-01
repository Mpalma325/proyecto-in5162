// Tests › Responder dudas, la ficha e Inicio (public/dudas.js): las dudas de los
// alumnos que salen de log_envios.csv, respondidas por la IA o esperando a una
// persona. Nombres y correos inventados. La corre pruebas/dudas.py:
//
//   node probar-dudas.mjs            # los casos de acá
//   node probar-dudas.mjs log.csv    # imprime en JSON lo que la página arma con ese log
import fs from "node:fs";

const dudas = await import(new URL("../public/dudas.js", import.meta.url));
const { listaDeDudas, dudasDe, resumenDudas, textoDesdeAyer, textoEsperan, textoFicha, ESPERA, RESPONDIDA } = dudas;

if (process.argv[2]) {
  const lista = listaDeDudas(fs.readFileSync(process.argv[2], "utf8"));
  process.stdout.write(JSON.stringify({ lista, resumen: resumenDudas(lista) }));
  process.exit(0);
}

const COLS = ["Timestamp", "Semestre", "Flujo", "Item", "Correo", "Evento", "MessageId", "RespondeA", "Ronda", "Modelo",
  "Versiones", "TokensEntrada", "TokensSalida", "Nota", "Originalidad", "Respuesta", "EvaluacionIA", "Detalle",
  "Puntajes", "Logro"];
const comillas = (v) => `"${String(v ?? "").replaceAll('"', '""')}"`;
const fila = (campos) => COLS.map((c) => comillas(campos[c] ?? (c === "Semestre" ? "2026-2" : ""))).join(",");
const LOG = [
  COLS.join(","),
  fila({ Timestamp: "2026-11-20T10:00:00-03:00", Flujo: "test", Item: "3", Correo: "ana@x.cl", Evento: "evaluacion",
    MessageId: "<ev-3-ana>", EvaluacionIA: "<p>Nota 6,0</p>" }),
  // Respondida: la repregunta y la tutoría, con la misma ronda.
  fila({ Timestamp: "2026-11-30T08:00:00-03:00", Flujo: "test", Item: "3", Correo: "Ana@X.cl", Evento: "repregunta",
    MessageId: "<a1@correo>", RespondeA: "<ev-3-ana>", Ronda: "1", Respuesta: "¿Por qué un 6?\nPensé que estaba completa, con todo." }),
  fila({ Timestamp: "2026-11-30T08:00:01-03:00", Flujo: "test", Item: "3", Correo: "ana@x.cl", Evento: "tutoria",
    MessageId: "<t1@curso>", RespondeA: "<a1@correo>", Ronda: "1", Modelo: "modelo-falso",
    EvaluacionIA: "<p>Hola Ana, faltó el índice.</p>" }),
  // Sin contexto en Tareas: espera, y el día siguiente se vuelve a ver (no debería anotarse, pero si pasa, una sola).
  fila({ Timestamp: "2026-11-29T18:00:00-03:00", Flujo: "tarea", Item: "T2", Correo: "beto@x.cl", Evento: "espera",
    MessageId: "<b1@correo>", Respuesta: "¿Y la parte 2?", Detalle: "su pregunta no está en feedback_T2.csv" }),
  fila({ Timestamp: "2026-11-30T18:00:00-03:00", Flujo: "tarea", Item: "T2", Correo: "beto@x.cl", Evento: "espera",
    MessageId: "b1@correo", Respuesta: "¿Y la parte 2?", Detalle: "otra vez sin su pregunta" }),
  // Error del modelo: espera, y al día siguiente se responde (la repregunta trae el mismo Message-ID).
  fila({ Timestamp: "2026-11-26T18:00:00-03:00", Flujo: "test", Item: "4", Correo: "caro@x.cl", Evento: "error",
    Ronda: "1", Detalle: "tutoria: sin cuota" }),
  fila({ Timestamp: "2026-11-26T18:00:00-03:00", Flujo: "test", Item: "4", Correo: "caro@x.cl", Evento: "espera",
    MessageId: "<c1@correo>", Respuesta: "¿Qué faltó?", Detalle: "error del modelo: sin cuota" }),
  fila({ Timestamp: "2026-11-27T18:00:00-03:00", Flujo: "test", Item: "4", Correo: "caro@x.cl", Evento: "repregunta",
    MessageId: "<c1@correo>", Ronda: "2", Respuesta: "¿Qué faltó?" }),
  fila({ Timestamp: "2026-11-27T18:00:00-03:00", Flujo: "test", Item: "4", Correo: "caro@x.cl", Evento: "tutoria",
    RespondeA: "<c1@correo>", Ronda: "2", EvaluacionIA: "<p>Faltó la conclusión.</p>" }),
  // Sin Message-ID: se reconoce por el texto. Una respondida con otro texto no la cierra.
  fila({ Timestamp: "2026-11-15T18:00:00-03:00", Flujo: "test", Item: "2", Correo: "zoe@x.cl", Evento: "espera",
    Respuesta: "hola", Detalle: "ya lleva 4 vueltas con la IA" }),
  fila({ Timestamp: "2026-11-16T18:00:00-03:00", Flujo: "test", Item: "2", Correo: "zoe@x.cl", Evento: "repregunta",
    Ronda: "3", Respuesta: "otra cosa" }),
  fila({ Timestamp: "2026-11-16T18:00:00-03:00", Flujo: "test", Item: "2", Correo: "zoe@x.cl", Evento: "tutoria",
    Ronda: "3", EvaluacionIA: "<p>ok</p>" }),
  // El correo sin texto también espera.
  fila({ Timestamp: "2026-11-30T09:00:00-03:00", Flujo: "test", Item: "4", Correo: "dani@x.cl", Evento: "espera",
    MessageId: "<d1@correo>", Detalle: "el correo no trae texto (puede venir solo un adjunto)" }),
].join("\r\n") + "\r\n";

const nombres = new Map([["ana@x.cl", "Ana Pérez"], ["caro@x.cl", "Caro Díaz"]]);
const lista = listaDeDudas(LOG, nombres);
const j = JSON.stringify;
const resumen = (d) => `${d.Correo}|${d.Flujo}|${d.Item}|${d.Estado}`;
const ahora = new Date("2026-11-30T19:00:00-03:00").getTime();

const casos = [
  ["una por duda: dos de Ana y Caro respondidas, la de Zoé respondida y su espera, la de Beto y la de Dani",
    lista.length === 6, lista.map(resumen)],
  ["de la más reciente a la más antigua", j(lista.map(resumen)) === j([
    "dani@x.cl|test|4|espera", "ana@x.cl|test|3|respondida", "beto@x.cl|tarea|T2|espera",
    "caro@x.cl|test|4|respondida", "zoe@x.cl|test|2|respondida", "zoe@x.cl|test|2|espera"]), lista.map(resumen)],
  ["la respondida junta lo que preguntó y lo que mandó la IA, con el modelo y la vuelta",
    lista[1].Duda === "¿Por qué un 6?\nPensé que estaba completa, con todo." && lista[1].Respuesta === "<p>Hola Ana, faltó el índice.</p>"
    && lista[1].Modelo === "modelo-falso" && lista[1].Ronda === "1" && lista[1].Estado === RESPONDIDA, lista[1]],
  ["el correo va en minúsculas y con el nombre de la nómina", lista[1].Correo === "ana@x.cl" && lista[1].Nombre === "Ana Pérez"],
  ["quien no está en la nómina aparece con su correo", lista[2].Nombre === "beto@x.cl"],
  ["la que espera dice por qué, con el último motivo, y la fecha de la primera vez",
    lista[2].Estado === ESPERA && lista[2].Motivo === "otra vez sin su pregunta"
    && lista[2].Cuando === "2026-11-29T18:00:00-03:00" && lista[2].Respuesta === "" && lista[2].Ronda === "", lista[2]],
  ["el mismo Message-ID con y sin ángulos es el mismo correo", lista.filter((d) => d.Correo === "beto@x.cl").length === 1],
  ["la que esperaba y se respondió después ya no espera",
    j(lista.filter((d) => d.Correo === "caro@x.cl").map((d) => d.Estado)) === j([RESPONDIDA])],
  ["sin Message-ID, una respondida con otro texto no cierra la que espera",
    j(lista.filter((d) => d.Correo === "zoe@x.cl").map((d) => d.Estado)) === j([RESPONDIDA, ESPERA])],
  ["el correo sin texto espera, con la duda vacía", lista[0].Estado === ESPERA && lista[0].Duda === ""],
  ["un error del log no es una duda", !lista.some((d) => d.Motivo === "tutoria: sin cuota")],
  ["dudasDe: las de un alumno", dudasDe(lista, "ZOE@x.cl").length === 2],
  ["dudasDe: las de una instancia", dudasDe(lista, "caro@x.cl", "test", 4).length === 1
    && dudasDe(lista, "caro@x.cl", "test", "3").length === 0 && dudasDe(lista, "beto@x.cl", "tarea", "T2").length === 1],
  ["resumen: respondidas desde ayer y las que esperan de la última semana (la de Zoé es más vieja)",
    j(resumenDudas(lista, ahora)) === j({ respondidasDesdeAyer: 1, esperan: 2 }), j(resumenDudas(lista, ahora))],
  ["resumen: una semana después, nada", j(resumenDudas(lista, ahora + 8 * 864e5)) === j({ respondidasDesdeAyer: 0, esperan: 0 })],
  ["Inicio en singular", textoDesdeAyer(1) === "La IA respondió 1 duda desde ayer."
    && textoEsperan(1) === "1 duda de los últimos 7 días espera a una persona."],
  ["Inicio en plural", textoDesdeAyer(3) === "La IA respondió 3 dudas desde ayer."
    && textoEsperan(2) === "2 dudas de los últimos 7 días esperan a una persona."],
  ["ficha: Tests, Tareas y las que esperan", textoFicha([
    { Estado: RESPONDIDA, Flujo: "test" }, { Estado: RESPONDIDA, Flujo: "test" }, { Estado: RESPONDIDA, Flujo: "tarea" },
    { Estado: ESPERA, Flujo: "tarea" }]) === "2 respondidas por la IA en Tests · 1 en Tareas · 1 espera a una persona"],
  ["ficha: solo Tareas", textoFicha([{ Estado: RESPONDIDA, Flujo: "tarea" }]) === "1 respondida por la IA en Tareas"],
  ["ficha: solo las que esperan", textoFicha([{ Estado: ESPERA, Flujo: "test" }, { Estado: ESPERA, Flujo: "test" }])
    === "2 esperan a una persona"],
  ["un log vacío o sin columnas no tiene dudas", listaDeDudas("").length === 0 && listaDeDudas("a,b\n1,2\n").length === 0],
];

// Las respuestas tardías de la ficha (public/llegadas.js): la misma marca que
// lee datos.log.es_tardia ("tardia; atraso_min=N" en el Detalle de la respuesta).
const { tardiasDelLog, textoTardia } = await import(new URL("../public/llegadas.js", import.meta.url));
const LOG_TARDIAS = [
  COLS.join(","),
  fila({ Flujo: "test", Item: "4", Correo: "Ana@X.cl", Evento: "respuesta", Detalle: "tardia; atraso_min=95" }),
  fila({ Flujo: "test", Item: "5", Correo: "ana@x.cl", Evento: "respuesta", Detalle: "tardia" }),
  fila({ Flujo: "test", Item: "6", Correo: "ana@x.cl", Evento: "respuesta", Detalle: "duplicado" }),
  fila({ Flujo: "test", Item: "7", Correo: "ana@x.cl", Evento: "respuesta", Detalle: "no tardia aun" }),
  fila({ Flujo: "tarea", Item: "T1", Correo: "ana@x.cl", Evento: "respuesta", Detalle: "tardia; atraso_min=5" }),
  fila({ Flujo: "test", Item: "4", Correo: "beto@x.cl", Evento: "evaluacion", Detalle: "tardia; atraso_min=5" }),
].join("\n");
const tardias = tardiasDelLog(LOG_TARDIAS);
casos.push(
  ["tardías: la de 95 minutos, con el correo en minúsculas", tardias.get("ana@x.cl|4") === 95, [...tardias]],
  ["tardías: sin atraso_min queda sin minutos", tardias.has("ana@x.cl|5") && tardias.get("ana@x.cl|5") === null],
  ["tardías: ni duplicados, ni «tardia» dentro de otra frase, ni Tareas, ni otros eventos", tardias.size === 2,
    [...tardias]],
  ["tardías: un log vacío no tiene", tardiasDelLog("").size === 0 && tardiasDelLog("a,b\n1,2\n").size === 0],
  ["tardías: el texto en minutos, horas y días", textoTardia(95) === "llegó 1 h 35 min después del cierre"
    && textoTardia(40) === "llegó 40 min después del cierre" && textoTardia(120) === "llegó 2 h después del cierre"
    && textoTardia(3 * 24 * 60) === "llegó 3 días después del cierre" && textoTardia(null) === "llegó después del cierre",
    [textoTardia(95), textoTardia(40), textoTardia(120), textoTardia(3 * 24 * 60), textoTardia(null)]],
);

let fallas = 0;
for (const [nombre, ok, extra] of casos) {
  if (!ok) fallas++;
  console.log(`${ok ? "OK" : "FALLA"}\t${nombre}${ok || extra === undefined ? "" : `\t${j(extra)}`}`);
}
process.exit(fallas ? 1 : 0);
