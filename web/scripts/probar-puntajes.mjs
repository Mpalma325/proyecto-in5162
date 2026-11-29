// Tareas › Puntajes (public/puntajes.js): el puntaje de cada alumno en una
// tarea, en orden alfabético, y su CSV. Nombres y correos inventados. La corre
// pruebas/web.py.
const { csvDePuntajes, puntajesDeTarea, textoPuntaje } = await import(new URL("../public/puntajes.js", import.meta.url));

const COLS = "Correo,Flujo,Item,Enviado,Respondio,Nota,Originalidad,Corregido,Logro,Descartada";
const NOTAS = [
  COLS,
  "zoe@x.cl,tarea,T2,2026-11-13T10:00,2026-11-13T10:20,0.3,,2026-11-13T10:30,,",
  "ana@x.cl,tarea,T2,2026-11-13T10:00,2026-11-13T10:21,-0.1,,2026-11-13T10:30,,",
  "beto@x.cl,tarea,T2,2026-11-13T10:00,,,,,,",
  "Ceci@X.cl,tarea,T2,2026-11-13T10:00,2026-11-13T10:22,0.0,,2026-11-13T10:30,,",
  "dani@x.cl,tarea,T2,2026-11-13T10:00,2026-11-13T10:22,,,2026-11-13T10:30,,",
  "eva@x.cl,tarea,T2,2026-11-13T10:00,2026-11-13T10:22,,,,,",
  "fede@x.cl,tarea,T2,2026-11-13T10:00,2026-11-13T10:22,,,2026-11-13T10:30,,2026-11-13T11:00",
  "zoe@x.cl,tarea,T1,2026-10-01T10:00,2026-10-01T10:20,0.2,,,,",
  "zoe@x.cl,test,2,2026-10-01T10:00,2026-10-01T10:20,6.5,,,,",
  "gabi@x.cl,tarea,T3,2026-12-01T10:00,,,,,,",
].join("\n") + "\n";
const nombres = new Map([["zoe@x.cl", "Zoé Álvarez"], ["ana@x.cl", "Ana Pérez"], ["beto@x.cl", "Ángel Ruiz"],
  ["ceci@x.cl", "Cecilia Díaz"], ["eva@x.cl", "Eva Soto"], ["fede@x.cl", "Federico Lagos"]]);
const t2 = puntajesDeTarea(NOTAS, "T2", { nombres, minimo: -0.3 });
const por = (correo) => t2.find((a) => a.Correo === correo);
const csv = csvDePuntajes(t2, "T2");

const casos = [
  ["textoPuntaje pone el signo y la coma", textoPuntaje("0.2") === "+0,2" && textoPuntaje("-0.1") === "-0,1"],
  ["textoPuntaje del cero va sin signo", textoPuntaje("0.0") === "0,0"],
  ["textoPuntaje acepta coma y número", textoPuntaje("0,3") === "+0,3" && textoPuntaje(-0.3) === "-0,3"],
  ["textoPuntaje de algo vacío queda vacío", textoPuntaje("") === "" && textoPuntaje("abc") === ""],
  ["solo la tarea pedida, sin Tests ni otras tareas", t2.length === 7],
  ["en orden alfabético, sin importar tildes", t2.map((a) => a.Nombre).join("|")
    === "Ana Pérez|Ángel Ruiz|Cecilia Díaz|dani@x.cl|Eva Soto|Federico Lagos|Zoé Álvarez"],
  ["con nota: su puntaje con signo", por("zoe@x.cl").Puntaje === "+0,3" && por("ana@x.cl").Puntaje === "-0,1"],
  ["no respondió con la tarea cerrada: el mínimo de la escala", por("beto@x.cl").Puntaje === "-0,3"
    && por("beto@x.cl").Estado === "sin_respuesta"],
  ["corregida sin mandar: espera revisión, sin puntaje", por("dani@x.cl").Estado === "por_revisar" && !por("dani@x.cl").Puntaje],
  ["respondió y no se corrigió: sin puntaje", por("eva@x.cl").Estado === "por_corregir" && !por("eva@x.cl").Puntaje],
  ["descartada: sin puntaje", por("fede@x.cl").Estado === "descartada" && !por("fede@x.cl").Puntaje],
  ["el correo se compara sin mayúsculas", por("ceci@x.cl").Nombre === "Cecilia Díaz"],
  ["quien no está en la lista aparece con su correo", por("dani@x.cl").Nombre === "dani@x.cl"],
  ["con la tarea abierta, el que no respondió no tiene puntaje todavía",
    puntajesDeTarea(NOTAS, "T3", { minimo: -0.3 })[0].Estado === "en_plazo"
    && puntajesDeTarea(NOTAS, "T3", { minimo: -0.3 })[0].Puntaje === ""],
  ["sin escala, el que no respondió queda sin puntaje", puntajesDeTarea(NOTAS, "T2", { nombres })
    .find((a) => a.Correo === "beto@x.cl").Puntaje === ""],
  ["la tarea se busca sin mayúsculas", puntajesDeTarea(NOTAS, "t2").length === 7],
  ["el CSV empieza con BOM y la cabecera «Nombre;T2»", csv.startsWith("﻿Nombre;T2\r\n")],
  ["el CSV trae nombre y puntaje separados por punto y coma", csv.includes("\r\nÁngel Ruiz;-0,3\r\n")
    && csv.includes("\r\nZoé Álvarez;+0,3\r\n")],
  ["sin puntaje, el CSV dice en qué quedó", csv.includes("Eva Soto;respondió, sin corregir")],
  ["un notas.csv vacío no tiene alumnos", puntajesDeTarea("", "T2").length === 0],
];
let fallas = 0;
for (const [nombre, ok] of casos) {
  if (!ok) fallas++;
  console.log(`${ok ? "OK" : "FALLA"}\t${nombre}`);
}
process.exit(fallas ? 1 : 0);
