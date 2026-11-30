// Tests › Evaluar respuestas, «Respuestas fuera de la evaluación» (public/fuera.js),
// sin navegador: un DOM mínimo y un fetch falso con los archivos del semestre.
// La corre pruebas/respuestas_fuera.py, que le pasa un JSON para comprobar que
// el CSV que escribe la página es el que lee modulos/tests/asignados.py:
//
//   node probar-fuera.mjs cruce.json
import fs from "node:fs";

class Nodo {
  constructor(t) { this.tag = t; this.hijos = []; this.attrs = {}; this.className = ""; this.oyentes = {}; }
  append(...xs) { this.hijos.push(...xs); }
  replaceChildren(...xs) { this.hijos = xs; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k] ?? null; }
  addEventListener(ev, f) { (this.oyentes[ev] ||= []).push(f); }
  // Un <select> vale lo de su opción marcada (o la primera), hasta que alguien elige otra.
  get value() {
    if (this._valor !== undefined) return this._valor;
    if (this.tag !== "select") return this.attrs.value ?? "";
    const opciones = todos(this).filter((x) => x.tag === "option");
    const elegida = opciones.find((o) => "selected" in o.attrs) || opciones[0];
    return elegida ? elegida.attrs.value ?? "" : "";
  }
  set value(v) { this._valor = v; }
}
class Texto { constructor(s) { this.texto = s; } }
globalThis.Node = Nodo;
globalThis.document = { createElement: (t) => new Nodo(t), createTextNode: (s) => new Texto(s) };

function todos(n) { return [n, ...(n.hijos || []).flatMap(todos)]; }
const de = (n, tag) => todos(n).filter((x) => x.tag === tag);
const conClase = (n, c) => todos(n).filter((x) => (x.className || "").split(" ").includes(c));
const texto = (n) => todos(n).filter((x) => x instanceof Texto).map((x) => x.texto).join("");
const boton = (n, t) => de(n, "button").find((b) => texto(b) === t);
const clic = async (b) => { for (const f of b.oyentes.click || []) await f(); };
const pausa = () => new Promise((r) => setTimeout(r, 20));

const F = await import(new URL("../public/fuera.js", import.meta.url));

let fallas = 0;
const check = (nombre, ok, detalle = "") => {
  if (!ok) fallas++;
  console.log(`${ok ? "OK" : "FALLA"}\t${nombre}${ok || !detalle ? "" : ` → ${detalle}`}`);
};
const j = JSON.stringify;

// ---------------------------------------------------------------- el CSV
const previo = "﻿Instancia,MessageId,Remitente,Alumno\r\n"
  + "7,<a@x>,a@otro.test,Ana@Alumnos.test\r\n"
  + "7,b@x,b@otro.test,ninguno\r\n"
  + "7,c@x,c@otro.test,cualquier cosa\r\n"
  + "8,<a@x>,a@otro.test,bruno@alumnos.test\r\n";
const leidos = F.leerAsignados(previo, 7);
check("leerAsignados: por instancia, sin ángulos y en minúsculas; ignora lo que no es correo ni «ninguno»",
  j([...leidos]) === j([["a@x", "ana@alumnos.test"], ["b@x", "ninguno"]]), j([...leidos]));
check("leerAsignados: otra instancia, lo suyo", j([...F.leerAsignados(previo, 8)]) === j([["a@x", "bruno@alumnos.test"]]));
check("leerAsignados: sin archivo, nada", F.leerAsignados("", 7).size === 0);

const nuevo = F.asignacionesNuevas(previo, 7, [
  { messageId: "a@x", remitente: "a@otro.test", alumno: "carla@alumnos.test" },
  { messageId: "<b@x>", remitente: "b@otro.test", alumno: "" },
  { messageId: "<d@x>", remitente: "d, con coma@otro.test", alumno: "diego@alumnos.test" },
]);
const releido = F.leerAsignados(nuevo, 7);
check("asignacionesNuevas: cambia una, quita otra y agrega la nueva (con ángulos o sin ellos)",
  j([...releido]) === j([["a@x", "carla@alumnos.test"], ["d@x", "diego@alumnos.test"]]), j([...releido]));
check("asignacionesNuevas: no toca lo de otras instancias", F.leerAsignados(nuevo, 8).get("a@x") === "bruno@alumnos.test");
check("asignacionesNuevas: cabecera fija y saltos \\r\\n", nuevo.startsWith("Instancia,MessageId,Remitente,Alumno\r\n"),
  j(nuevo.slice(0, 50)));
check("asignacionesNuevas: el remitente con coma va entre comillas", nuevo.includes('"d, con coma@otro.test"'), nuevo);
check("asignacionesNuevas: desde un archivo vacío", F.leerAsignados(F.asignacionesNuevas("", 3,
  [{ messageId: "<z@x>", remitente: "", alumno: "ninguno" }]), 3).get("z@x") === "ninguno");

// ---------------------------------------------------------------- el panel, con un fetch falso
const archivos = new Map();
const puts = [];
let version = 0;
const poner = (ruta, contenido) => archivos.set(ruta, { texto: contenido, etag: `e${++version}` });
globalThis.fetch = async (url, op = {}) => {
  const ruta = decodeURIComponent(String(url).replace(/^\/api\/archivo\/[^/]+\//, ""));
  const a = archivos.get(ruta);
  if (op.method === "PUT") {
    puts.push({ ruta, cuerpo: op.body, cabeceras: op.headers });
    const h = op.headers || {};
    if ((h["if-match"] && (!a || a.etag !== h["if-match"])) || (h["if-none-match"] && a)) {
      return new Response(JSON.stringify({ error: "El archivo cambió en la nube." }), { status: 412 });
    }
    poner(ruta, op.body);
    return new Response("{}", { status: 200 });
  }
  if (!a) return new Response("", { status: 404 });
  return new Response(a.texto, { status: 200, headers: { etag: `"${a.etag}"` } });
};

poner("alumnos.csv", "Nombre,Correo,Grupo\nCarla Ruiz,carla@alumnos.test,control\nAna Soto,ana@alumnos.test,control\n"
  + "Gabriel Paz,gabriel@alumnos.test,tratamiento\nFabián Díaz,fabian@alumnos.test,control\n");
const abrir = async () => {
  const nodo = F.panelFuera({ semestre: "_tmp", instancia: 7, nombre: "Control 2", argumentos: { instancia: 7 } });
  await pausa();
  return nodo;
};

let panel = await abrir();
check("sin revisar todavía: lo explica y ofrece «Revisar el buzón»",
  Boolean(boton(panel, "Revisar el buzón")) && texto(panel).includes("abrió en Gmail antes de evaluar"), texto(panel));

poner("tests_semanales/cache/fuera_7.json", j({ instancia: 7, revisado: "2026-11-30T10:00:00-03:00", leidas: "revisadas",
  fuera: [] }));
panel = await abrir();
check("revisado y sin nada fuera: lo dice", texto(panel).includes("Nada fuera: todas las respuestas a Control 2 calzaron"),
  texto(panel));
check("y se puede volver a revisar", Boolean(boton(panel, "Volver a revisar")));

poner("tests_semanales/cache/fuera_7.json", j({ instancia: 7, revisado: "2026-11-30T10:00:00-03:00",
  leidas: "no se pudieron revisar: TimeoutError: lento", fuera: [] }));
panel = await abrir();
check("si no se pudieron revisar las leídas, se avisa", texto(panel).includes("No pude revisar las respuestas leídas en Gmail"),
  texto(panel));

const fuera = [
  { message_id: "<ana-1@otro.test>", remitente: "ana@alumnos.test", asunto: "Re: Control 2: Tema", leida: true,
    fecha: "2026-11-24T09:00:00-03:00", alumno: "ana@alumnos.test", nombre: "Ana Soto", respuesta: "Mi respuesta." },
  { message_id: "<pepe-1@otro.test>", remitente: "pepe@otro.test", asunto: "Control 2", leida: false,
    fecha: "2026-11-24T10:00:00-03:00", alumno: "", nombre: "", respuesta: "Soy Gabriel." },
  { message_id: "<fab-1@otro.test>", remitente: "fabian.casa@otro.test", asunto: "respuesta", leida: true,
    fecha: "2026-11-24T11:00:00-03:00", alumno: "", nombre: "", respuesta: "" },
  { message_id: "", remitente: "raro@otro.test", asunto: "sin id", leida: false, fecha: "", alumno: "", nombre: "" },
];
poner("tests_semanales/cache/fuera_7.json", j({ instancia: 7, revisado: "2026-11-30T10:00:00-03:00", leidas: "revisadas", fuera }));
poner(F.RUTA_ASIGNADOS, "Instancia,MessageId,Remitente,Alumno\r\n7,<pepe-1@otro.test>,pepe@otro.test,gabriel@alumnos.test\r\n"
  + "9,<otra@x>,o@otro.test,carla@alumnos.test\r\n");
panel = await abrir();
const filas = conClase(panel, "fuera-fila");
check("una fila por respuesta fuera", filas.length === 4, filas.length);
check("remitente, asunto y fecha a la vista", texto(filas[1]).includes("pepe@otro.test")
  && texto(filas[1]).includes("«Control 2»") && /\d\d\/11/.test(texto(filas[1])), texto(filas[1]));
check("la leída de un alumno se nombra y dice por qué quedó fuera",
  texto(filas[0]).startsWith("Ana Soto") && texto(filas[0]).includes("leída en Gmail, sin evaluar"), texto(filas[0]));
check("la sin alumno lo dice, y si además estaba leída también",
  texto(filas[1]).includes("sin alumno") && !texto(filas[1]).includes("leída")
  && texto(filas[2]).includes("sin alumno · leída en Gmail"), `${texto(filas[1])} | ${texto(filas[2])}`);
check("sin Message-ID no hay cómo asignarla", de(filas[3], "select").length === 0
  && texto(filas[3]).includes("Sin Message-ID"), texto(filas[3]));
const [selAna, selPepe, selFab] = filas.slice(0, 3).map((f) => de(f, "select")[0]);
check("lo ya asignado viene elegido", selPepe.value === "gabriel@alumnos.test", selPepe.value);
check("la leída de un alumno ofrece primero ese alumno (según el hilo)",
  de(selAna, "optgroup")[0]?.attrs.label === "Según el hilo"
  && de(de(selAna, "optgroup")[0], "option")[0]?.attrs.value === "ana@alumnos.test", j(de(selAna, "optgroup").map((g) => g.attrs)));
check("sin elegir nada, queda como estaba", selAna.value === "" && selFab.value === "");
check("todos los alumnos, por nombre", j(de(de(selFab, "optgroup")[0], "option").map((o) => o.attrs.value))
  === j(["ana@alumnos.test", "carla@alumnos.test", "fabian@alumnos.test", "gabriel@alumnos.test"]));
check("la respuesta se puede leer", texto(filas[0]).includes("Mi respuesta.") && de(filas[2], "details").length === 0);

// Alguien más asigna otra cosa mientras el panel está abierto: no se pisa.
poner(F.RUTA_ASIGNADOS, `${archivos.get(F.RUTA_ASIGNADOS).texto}7,<otro-1@x>,o@otro.test,carla@alumnos.test\r\n`);
const etagAntes = archivos.get(F.RUTA_ASIGNADOS).etag;
selAna.value = "ana@alumnos.test";
selFab.value = "fabian@alumnos.test";
await clic(boton(panel, "Guardar lo asignado"));
const guardado = puts.at(-1);
const asignado = F.leerAsignados(archivos.get(F.RUTA_ASIGNADOS).texto, 7);
check("guardar escribe correos_asignados.csv una vez, con el etag que acaba de leer",
  puts.length === 1 && guardado.ruta === F.RUTA_ASIGNADOS && guardado.cabeceras["if-match"] === etagAntes, j(puts.map((p) => p.cabeceras)));
check("queda lo nuevo, lo de antes y lo que asignó otro mientras tanto",
  j([...asignado].sort()) === j([["ana-1@otro.test", "ana@alumnos.test"], ["fab-1@otro.test", "fabian@alumnos.test"],
    ["otro-1@x", "carla@alumnos.test"], ["pepe-1@otro.test", "gabriel@alumnos.test"]]), j([...asignado]));
check("y lo de otra instancia", F.leerAsignados(archivos.get(F.RUTA_ASIGNADOS).texto, 9).get("otra@x") === "carla@alumnos.test");
check("el registro dice qué se hizo", decodeURIComponent(guardado.cabeceras["x-in5162-detalle"] || "")
  === "Asignó a mano 2 respuesta(s) de Control 2", j(guardado.cabeceras));
check("el aviso cuenta las que entran", texto(panel).includes("3 respuestas entran en la próxima evaluación de Control 2."),
  texto(panel).slice(-200));

await clic(boton(panel, "Guardar lo asignado"));
check("guardar sin cambios no escribe", puts.length === 1 && texto(panel).includes("No había nada nuevo que guardar."));

selPepe.value = "ninguno";
selFab.value = "";
await clic(boton(panel, "Guardar lo asignado"));
const despues = F.leerAsignados(archivos.get(F.RUTA_ASIGNADOS).texto, 7);
check("«No es de un alumno» queda como «ninguno», y desasignar quita la fila",
  despues.get("pepe-1@otro.test") === "ninguno" && !despues.has("fab-1@otro.test") && despues.get("ana-1@otro.test") === "ana@alumnos.test",
  j([...despues]));
check("el aviso lo dice", texto(panel).includes("1 respuesta entra") && texto(panel).includes("1 no es de un alumno"),
  texto(panel).slice(-200));

// Si la nube rechaza el guardado (otro lo cambió entre la lectura y el PUT), se avisa y no se da por hecho.
const fetchBueno = globalThis.fetch;
globalThis.fetch = async (url, op = {}) => (op.method === "PUT"
  ? new Response(JSON.stringify({ error: "El archivo cambió en la nube." }), { status: 412 }) : fetchBueno(url, op));
selFab.value = "carla@alumnos.test";
await clic(boton(panel, "Guardar lo asignado"));
check("un rechazo se avisa", texto(panel).includes("No pude guardar: El archivo cambió en la nube."), texto(panel).slice(-200));
globalThis.fetch = fetchBueno;
await clic(boton(panel, "Guardar lo asignado"));
check("y al reintentar se guarda", F.leerAsignados(archivos.get(F.RUTA_ASIGNADOS).texto, 7).get("fab-1@otro.test")
  === "carla@alumnos.test");

// ---------------------------------------------------------------- el cruce con Python
if (process.argv[2]) {
  const cruce = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const js = Object.fromEntries(F.leerAsignados(cruce.previo, cruce.instancia));
  check("la página lee el CSV de asignados.escribir igual que asignados.leer", j(js) === j(cruce.leido_python),
    `${j(js)} ≠ ${j(cruce.leido_python)}`);
  fs.writeFileSync(cruce.salida, F.asignacionesNuevas(cruce.previo, cruce.instancia, cruce.cambios), "utf8");
}

process.exit(fallas ? 1 : 0);
