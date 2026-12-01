// Resultados › Ajustes (public/ajustes.js): los ajustes de nota que salen de
// log_envios.csv, con la nota anterior y cuánto cambió. Nombres y correos
// inventados. La corre pruebas/web.py.
const { dudasRespondidas, listaDeAjustes, leerDetalle, textoCambio } = await import(
  new URL("../public/ajustes.js", import.meta.url));

const COLS = "Timestamp,Semestre,Flujo,Item,Correo,Evento,MessageId,RespondeA,Ronda,Modelo,Versiones,"
  + "TokensEntrada,TokensSalida,Nota,Originalidad,Respuesta,EvaluacionIA,Detalle,Puntajes,Logro";
const fila = (t, flujo, item, correo, evento, nota, detalle = "") =>
  `${t},2026-2,${flujo},${item},${correo},${evento},,,,,,,,"${nota}",,,,"${detalle}",,`;
const LOG = [
  COLS,
  fila("2026-09-20T10:00:00", "test", "3", "zoe@x.cl", "evaluacion", "4,0"),
  fila("2026-09-20T10:00:00", "test", "3", "ana@x.cl", "evaluacion", "5,5"),
  fila("2026-09-20T10:05:00", "test", "3", "ana@x.cl", "envio", ""),
  // El formato viejo: solo el motivo. La nota anterior sale de la evaluación.
  fila("2026-09-29T15:08:00", "test", "3", "zoe@x.cl", "ajuste", "6,5", "el modelo castigó la cita"),
  fila("2026-10-22T11:32:00", "test", "3", "ana@x.cl", "ajuste", "6,5", "Se portó bien (antes: 5,5; por profe@x.cl)"),
  fila("2026-10-23T09:00:00", "test", "3", "ana@x.cl", "ajuste", "6,0",
    "lo revisamos otra vez (antes: 6,5; por profe@x.cl; avisado por correo)"),
  fila("2026-11-13T21:00:00", "tarea", "T2", "Beto@X.cl", "ajuste", "1.0", "sin motivo indicado (antes: sin nota; por profe@x.cl)"),
  fila("2026-11-14T09:00:00", "test", "4", "zoe@x.cl", "recalculo", "5,0", "cambió la escala"),
].join("\n") + "\n";

const nombres = new Map([["zoe@x.cl", "Zoé Álvarez"], ["ana@x.cl", "Ana Pérez"], ["beto@x.cl", "Ébano Ruiz"]]);
const lista = listaDeAjustes(LOG, nombres);

const casos = [
  ["textoCambio suma con signo y coma", textoCambio("5,5", "6,5") === "+1,0"],
  ["textoCambio resta", textoCambio("6,5", "6,0") === "-0,5"],
  ["textoCambio usa los decimales de la nota con más", textoCambio("4,25", "5") === "+0,75"],
  ["textoCambio sin cambio dice 0", textoCambio("6,0", "6,0") === "0"],
  ["textoCambio sin nota anterior queda vacío", textoCambio("", "6,0") === ""],
  ["leerDetalle separa motivo, nota anterior y quién", JSON.stringify(leerDetalle("Se portó bien (antes: 5,5; por p@x.cl)"))
    === JSON.stringify({ motivo: "Se portó bien", antes: "5,5", por: "p@x.cl", avisado: false })],
  ["leerDetalle reconoce el aviso", leerDetalle("x (antes: 5,5; por p@x.cl; avisado por correo)").avisado === true],
  ["leerDetalle con paréntesis en «por»", JSON.stringify(leerDetalle("limpia (antes: 4,0; por bot (por ana))"))
    === JSON.stringify({ motivo: "limpia", antes: "4,0", por: "bot (por ana)", avisado: false })],
  ["leerDetalle del formato viejo deja la nota anterior por buscar", leerDetalle("solo el motivo").antes === null],
  ["solo cuenta los ajustes (no la evaluación, el envío ni el recálculo)", lista.length === 4],
  ["en orden alfabético por nombre, sin importar tildes", lista.map((a) => a.Nombre).join("|")
    === "Ana Pérez|Ana Pérez|Ébano Ruiz|Zoé Álvarez"],
  ["el mismo alumno, por fecha", lista[0].Despues === "6,5" && lista[1].Despues === "6,0"],
  ["el ajuste viejo toma la nota anterior de la evaluación", lista[3].Antes === "4,0" && lista[3].Cambio === "+2,5"],
  ["un ajuste sobre otro parte de la nota del primero", lista[1].Antes === "6,5" && lista[1].Cambio === "-0,5"],
  ["guarda motivo y quién lo pidió", lista[0].Motivo === "Se portó bien" && lista[0].Por === "profe@x.cl"],
  ["el aviso por correo queda marcado", lista[1].Avisado === true && lista[0].Avisado === false],
  ["«sin nota» queda vacío y sin cambio", lista[2].Antes === "" && lista[2].Cambio === ""],
  ["el correo se compara sin mayúsculas", lista[2].Nombre === "Ébano Ruiz" && lista[2].Correo === "beto@x.cl"],
  ["quien no está en la nómina aparece con su correo", listaDeAjustes(LOG)[0].Nombre === "ana@x.cl"],
  ["un log vacío o sin columnas no tiene ajustes", listaDeAjustes("").length === 0 && listaDeAjustes("a,b\n1,2\n").length === 0],
];

// Las dudas que respondió la tutoría, para la ficha: las de Tests y las de Tareas por separado.
const DUDAS = [
  COLS,
  fila("2026-10-01T18:00:00", "test", "3", "ana@x.cl", "repregunta", ""),
  fila("2026-10-01T18:00:01", "test", "3", "ana@x.cl", "tutoria", ""),
  fila("2026-10-02T18:00:01", "test", "4", "ana@x.cl", "tutoria", ""),
  fila("2026-11-20T18:00:01", "tarea", "T2", "Ana@X.cl", "tutoria", ""),
  fila("2026-11-20T18:00:01", "tarea", "T2", "zoe@x.cl", "tutoria", ""),
  fila("2026-11-20T18:00:01", "constructor", "T2", "ana@x.cl", "tutoria", ""),
].join("\n") + "\n";
casos.push(
  ["dudas: cuenta las tutorías de Tests y de Tareas por separado, sin mayúsculas en el correo",
    JSON.stringify(dudasRespondidas(DUDAS, "ana@x.cl")) === JSON.stringify({ test: 2, tarea: 1 })],
  ["dudas: quien no tiene, cero y cero", JSON.stringify(dudasRespondidas(DUDAS, "beto@x.cl"))
    === JSON.stringify({ test: 0, tarea: 0 })],
  ["dudas: un log vacío no falla", JSON.stringify(dudasRespondidas("", "ana@x.cl")) === JSON.stringify({ test: 0, tarea: 0 })],
);
let fallas = 0;
for (const [nombre, ok] of casos) {
  if (!ok) fallas++;
  console.log(`${ok ? "OK" : "FALLA"}\t${nombre}`);
}
process.exit(fallas ? 1 : 0);
