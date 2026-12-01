// Tests › Evaluar respuestas, «Respuestas tardías» (public/tardias.js), sin
// navegador: un DOM mínimo y un fetch falso con los archivos del semestre y la
// API de trabajos. La corre pruebas/tardias.py, que le pasa un JSON para
// comprobar que el CSV que escribe la página es el que lee modulos/tests/tardias.py:
//
//   node probar-tardias.mjs cruce.json
import fs from "node:fs";

class Nodo {
  constructor(t) { this.tag = t; this.hijos = []; this.attrs = {}; this.className = ""; this.oyentes = {}; }
  append(...xs) { this.hijos.push(...xs); }
  replaceChildren(...xs) { this.hijos = xs; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k] ?? null; }
  addEventListener(ev, f) { (this.oyentes[ev] ||= []).push(f); }
  remove() {}
  focus() {}
  querySelector() { return null; }
  querySelectorAll() { return []; }
  get value() { return this._valor !== undefined ? this._valor : this.attrs.value ?? ""; }
  set value(v) { this._valor = v; }
  get checked() { return this._marcada !== undefined ? this._marcada : "checked" in this.attrs; }
  set checked(v) { this._marcada = v; }
  get disabled() { return this._apagado !== undefined ? this._apagado : "disabled" in this.attrs; }
  set disabled(v) { this._apagado = v; }
  // El <dialog> de confirmar(): contesta lo que diga `respuesta` y anota lo que preguntó.
  showModal() {
    preguntas.push(texto(this));
    this.returnValue = respuesta ? "si" : "no";
    for (const f of this.oyentes.close || []) f();
  }
}
class Texto { constructor(s) { this.texto = s; } }
globalThis.Node = Nodo;
globalThis.document = { createElement: (t) => new Nodo(t), createTextNode: (s) => new Texto(s), body: new Nodo("body") };
let respuesta = true;
const preguntas = [];

function todos(n) { return [n, ...(n.hijos || []).flatMap(todos)]; }
const de = (n, tag) => todos(n).filter((x) => x.tag === tag);
const conClase = (n, c) => todos(n).filter((x) => (x.className || "").split(" ").includes(c));
const texto = (n) => todos(n).filter((x) => x instanceof Texto).map((x) => x.texto).join("");
const boton = (n, t) => de(n, "button").find((b) => texto(b) === t);
const clic = async (b) => { for (const f of b.oyentes.click || []) await f(); };
const pausa = () => new Promise((r) => setTimeout(r, 20));
const casilla = (fila) => de(fila, "input").find((x) => x.attrs.type === "checkbox");
const marcar = (fila) => { const c = casilla(fila); c.checked = true; for (const f of c.oyentes.change || []) f(); };

const T = await import(new URL("../public/tardias.js", import.meta.url));

let fallas = 0;
const check = (nombre, ok, detalle = "") => {
  if (!ok) fallas++;
  console.log(`${ok ? "OK" : "FALLA"}\t${nombre}${ok || !detalle ? "" : ` → ${detalle}`}`);
};
const j = JSON.stringify;

// ---------------------------------------------------------------- las decisiones
const previo = "﻿Instancia,Alumno,Decision\r\n7,Eva@Alumnos.test,No corregir\r\n7,carla@alumnos.test,otra cosa\r\n"
  + "8,bruno@alumnos.test,no corregir\r\n7,sin-arroba,no corregir\r\n";
check("leerDecisiones: los de esa instancia con «no corregir», en minúsculas",
  j([...T.leerDecisiones(previo, 7)]) === j(["eva@alumnos.test"]), j([...T.leerDecisiones(previo, 7)]));
check("leerDecisiones: otra instancia, lo suyo; sin archivo, nada",
  j([...T.leerDecisiones(previo, 8)]) === j(["bruno@alumnos.test"]) && T.leerDecisiones("", 7).size === 0);
const nuevo = T.decisionesNuevas(previo, 7, [{ alumno: "eva@alumnos.test", decision: "" },
  { alumno: "Diego@Alumnos.test", decision: T.NO_CORREGIR }]);
check("decisionesNuevas: quita una, agrega otra", j([...T.leerDecisiones(nuevo, 7)]) === j(["diego@alumnos.test"]), nuevo);
check("decisionesNuevas: no toca lo de otras instancias", T.leerDecisiones(nuevo, 8).has("bruno@alumnos.test"));
check("decisionesNuevas: cabecera fija y saltos \\r\\n", nuevo.startsWith("Instancia,Alumno,Decision\r\n"), j(nuevo.slice(0, 40)));
check("decisionesNuevas: desde un archivo vacío",
  T.leerDecisiones(T.decisionesNuevas("", 3, [{ alumno: "a@x.cl", decision: T.NO_CORREGIR }]), 3).has("a@x.cl"));

// ---------------------------------------------------------------- las programadas
const futuro = new Date(Date.now() + 2 * 86_400_000);
futuro.setMinutes(0, 0, 0);
const trabajos = [
  { id: "p1", flujo: "tests.evaluar", prueba: 0, estado: "pendiente",
    argumentos: { instancia: 7, prueba: false, tardias: true, solo: ["carla@alumnos.test"], a_las: futuro.toISOString() } },
  { id: "p2", flujo: "tests.evaluar", prueba: 0, estado: "pendiente", argumentos: { instancia: 7, prueba: false, a_las: futuro.toISOString() } },
  { id: "p3", flujo: "tests.evaluar", prueba: 0, estado: "pendiente", argumentos: { instancia: 8, tardias: true, solo: ["bruno@alumnos.test"] } },
  { id: "p4", flujo: "tests.evaluar", prueba: 1, estado: "pendiente", argumentos: { instancia: 7, tardias: true, solo: ["bruno@alumnos.test"] } },
  { id: "p5", flujo: "tests.evaluar", prueba: 0, estado: "terminado", argumentos: { instancia: 7, tardias: true, solo: ["eva@alumnos.test"] } },
];
const prog = T.programadas(trabajos, 7);
check("programadas: solo las correcciones de tardías reales, pendientes y de esa instancia",
  j([...prog.keys()]) === j(["carla@alumnos.test"]) && prog.get("carla@alumnos.test").id === "p1", j([...prog.keys()]));
check("programadas: sin elegidos, vale para todas («*»)",
  T.programadas([{ ...trabajos[0], argumentos: { instancia: 7, tardias: true } }], 7).has("*"));

// ---------------------------------------------------------------- el panel, con un fetch falso
const archivos = new Map();
const puts = [];
const posts = [];
let version = 0;
let pendientes = trabajos;
const poner = (ruta, contenido) => archivos.set(ruta, { texto: contenido, etag: `e${++version}` });
const respuestaJson = (x, status = 200) => new Response(JSON.stringify(x), { status, headers: { "content-type": "application/json" } });
globalThis.fetch = async (url, op = {}) => {
  url = String(url);
  if (url.startsWith("/api/archivo/")) {
    const ruta = decodeURIComponent(url.replace(/^\/api\/archivo\/[^/]+\//, ""));
    const a = archivos.get(ruta);
    if (op.method === "PUT") {
      puts.push({ ruta, cuerpo: op.body, cabeceras: op.headers });
      const h = op.headers || {};
      if ((h["if-match"] && (!a || a.etag !== h["if-match"])) || (h["if-none-match"] && a)) {
        return respuestaJson({ error: "El archivo cambió en la nube." }, 412);
      }
      poner(ruta, op.body);
      return respuestaJson({});
    }
    if (!a) return new Response("", { status: 404 });
    return new Response(a.texto, { status: 200, headers: { etag: `"${a.etag}"` } });
  }
  if (url.startsWith("/api/trabajos?")) return respuestaJson(pendientes);
  if (op.method === "POST") {
    posts.push({ url, cuerpo: op.body ? JSON.parse(op.body) : null });
    return respuestaJson(url === "/api/trabajos" ? { id: `nuevo${posts.length}` } : { estado: "cancelado" });
  }
  return respuestaJson({ error: "no existe" }, 404);
};

const RUTA = "tests_semanales/cache/tardias_7.json";
const cerrado = new Date(Date.now() - 20 * 3_600_000).toISOString();
const pedidos = [];
const abrir = async (extra = {}) => {
  const nodo = T.panelTardias({ semestre: "_tmp", instancia: 7, nombre: "Control 2", cierre: cerrado,
    alPedir: async (id) => { pedidos.push(id); }, ...extra });
  await pausa();
  return nodo;
};

let panel = await abrir();
check("sin revisar todavía: lo explica y ofrece «Revisar ahora»",
  texto(panel).includes("Lo que llegue a Control 2 después del cierre") && texto(panel).includes("Se revisa solo una vez al día")
  && Boolean(boton(panel, "Revisar ahora")), texto(panel));
await clic(boton(panel, "Revisar ahora"));
check("«Revisar ahora» pide un tests.tardias de esa instancia",
  posts.at(-1)?.url === "/api/trabajos" && posts.at(-1).cuerpo.flujo === "tests.tardias"
  && j(posts.at(-1).cuerpo.argumentos) === j({ instancia: 7 }), j(posts.at(-1)));
panel = await abrir({ cierre: futuro.toISOString() });
check("si todavía no cierra, no ofrece revisar", !boton(panel, "Revisar ahora") && texto(panel).includes("después del cierre"),
  texto(panel));

poner(RUTA, j({ instancia: 7, cierre: cerrado, revisado: new Date().toISOString(), leidas: "revisadas", tardias: [] }));
panel = await abrir();
check("revisado y sin tardías: lo dice", texto(panel).includes("Ninguna respuesta tardía pendiente.")
  && Boolean(boton(panel, "Volver a revisar")), texto(panel));

const lista = [
  { message_id: "<b@x>", alumno: "bruno@alumnos.test", nombre: "Bruno Díaz", fecha: "2026-11-29T15:40:00-03:00",
    atraso_min: 25, atraso: "25 min", leida: false, respuesta: "Respuesta de Bruno." },
  { message_id: "<e@x>", alumno: "eva@alumnos.test", nombre: "Eva Lagos", fecha: "2026-11-29T16:15:00-03:00",
    atraso_min: 60, atraso: "1 h", leida: false, respuesta: "Respuesta de Eva." },
  { message_id: "<c@x>", alumno: "carla@alumnos.test", nombre: "Carla Ruiz", fecha: "2026-11-29T18:25:00-03:00",
    atraso_min: 190, atraso: "3 h 10 min", leida: true, respuesta: "" },
];
poner(RUTA, j({ instancia: 7, cierre: cerrado, revisado: new Date().toISOString(), leidas: "revisadas", tardias: lista }));
poner(T.RUTA_DECISIONES, "Instancia,Alumno,Decision\r\n7,eva@alumnos.test,no corregir\r\n8,ana@alumnos.test,no corregir\r\n");
panel = await abrir();
let filas = conClase(panel, "fuera-fila");
check("una fila por tardía", filas.length === 3, filas.length);
check("alumno, hora de llegada y cuánto tarde", texto(filas[0]).includes("Bruno Díaz") && texto(filas[0]).includes("25 min tarde")
  && /29\/11/.test(texto(filas[0])), texto(filas[0]));
check("la leída en Gmail lo dice", texto(filas[2]).includes("3 h 10 min tarde · leída en Gmail"), texto(filas[2]));
check("la programada lo dice, con «Cancelar», y no se puede elegir",
  texto(filas[2]).includes("programada · ") && Boolean(boton(filas[2], "Cancelar")) && casilla(filas[2]).disabled, texto(filas[2]));
check("la que no se corrige lo dice, con «Deshacer»", texto(filas[1]).includes("no se corrige")
  && Boolean(boton(filas[1], "Deshacer")) && !casilla(filas[1]).disabled, texto(filas[1]));
check("la cuenta", texto(panel).includes("3 tardías · 1 programada · 1 no se corrige"), texto(panel));
check("la respuesta se puede leer", texto(filas[0]).includes("Respuesta de Bruno.") && de(filas[2], "details").length === 0);
const botones = () => ["Corregir ahora", "No corregir", "Programar"].map((t) => boton(panel, t));
check("sin elegir nada, los botones no hacen nada", botones().every((b) => b.disabled));
marcar(filas[0]);
check("al elegir una, se pueden usar", botones().every((b) => !b.disabled));

// Corregir ahora.
respuesta = false;
let n = posts.length;
await clic(boton(panel, "Corregir ahora"));
check("si no se confirma, no pide nada", posts.length === n && pedidos.length === 0);
check("la confirmación nombra al alumno y dice qué sale", preguntas.at(-1).includes("Bruno Díaz")
  && preguntas.at(-1).includes("Cada alumno recibe el feedback por correo."), preguntas.at(-1));
respuesta = true;
await clic(boton(panel, "Corregir ahora"));
const pedido = posts.at(-1).cuerpo;
check("«Corregir ahora» pide un tests.evaluar real solo de tardías, con los elegidos",
  posts.length === n + 1 && pedido.flujo === "tests.evaluar" && pedido.semestre === "_tmp"
  && j(pedido.argumentos) === j({ instancia: 7, prueba: false, tardias: true, solo: ["bruno@alumnos.test"] }), j(pedido));
check("y muestra el trabajo", pedidos.length === 1 && pedidos[0] === `nuevo${posts.length}`, j(pedidos));

// Programar.
const campoHora = () => de(panel, "input").find((x) => x.attrs.type === "datetime-local");
check("la hora parte mañana a las 9:00", /T09:00$/.test(campoHora().value), campoHora().value);
const local = (d) => {
  const dos = (x) => String(x).padStart(2, "0");
  return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}T${dos(d.getHours())}:${dos(d.getMinutes())}`;
};
n = posts.length;
campoHora().value = local(new Date(Date.now() - 3_600_000));
await clic(boton(panel, "Programar"));
check("una hora pasada se rechaza", posts.length === n && texto(panel).includes("Esa hora ya pasó"), texto(panel).slice(-200));
const cuando = new Date(futuro.getTime() + 86_400_000);
campoHora().value = local(cuando);
await clic(boton(panel, "Programar"));
const programado = posts.at(-1).cuerpo;
check("«Programar» pide el mismo trabajo con a_las",
  posts.length === n + 1 && j(programado.argumentos) === j({ instancia: 7, prueba: false, tardias: true,
    solo: ["bruno@alumnos.test"], a_las: new Date(local(cuando)).toISOString() }), j(programado));
check("la confirmación dice que se puede cancelar", preguntas.at(-1).includes("Hasta esa hora se puede cancelar aquí"),
  preguntas.at(-1));
check("y avisa", texto(panel).includes("Programada para"), texto(panel).slice(-200));
await pausa();

// No corregir.
panel = await abrir();
filas = conClase(panel, "fuera-fila");
marcar(filas[0]);
const etagAntes = archivos.get(T.RUTA_DECISIONES).etag;
n = puts.length;
await clic(boton(panel, "No corregir"));
const guardado = puts.at(-1);
check("«No corregir» escribe tardias.csv una vez, con el etag que acaba de leer",
  puts.length === n + 1 && guardado.ruta === T.RUTA_DECISIONES && guardado.cabeceras["if-match"] === etagAntes,
  j(puts.map((p) => p.cabeceras)));
check("quedan Eva y Bruno, y lo de otra instancia",
  j([...T.leerDecisiones(archivos.get(T.RUTA_DECISIONES).texto, 7)].sort()) === j(["bruno@alumnos.test", "eva@alumnos.test"])
  && T.leerDecisiones(archivos.get(T.RUTA_DECISIONES).texto, 8).has("ana@alumnos.test"), archivos.get(T.RUTA_DECISIONES).texto);
check("el registro dice qué se hizo", decodeURIComponent(guardado.cabeceras["x-in5162-detalle"] || "")
  === "Control 2: no se corrigen 1 respuesta(s) tardía(s)", j(guardado.cabeceras));
check("y avisa", texto(panel).includes("Queda sin corregir: Bruno Díaz."), texto(panel).slice(-200));
await pausa();
check("la fila queda como «no se corrige»", texto(conClase(panel, "fuera-fila")[0]).includes("no se corrige"),
  texto(conClase(panel, "fuera-fila")[0]));

// Deshacer.
await clic(boton(conClase(panel, "fuera-fila")[1], "Deshacer"));
check("«Deshacer» quita a Eva de tardias.csv", !T.leerDecisiones(archivos.get(T.RUTA_DECISIONES).texto, 7).has("eva@alumnos.test")
  && T.leerDecisiones(archivos.get(T.RUTA_DECISIONES).texto, 7).has("bruno@alumnos.test"), archivos.get(T.RUTA_DECISIONES).texto);
check("y lo dice", texto(panel).includes("La de Eva Lagos vuelve a quedar pendiente."), texto(panel).slice(-200));
await pausa();

// Cancelar una programada.
n = posts.length;
respuesta = false;
await clic(boton(conClase(panel, "fuera-fila")[2], "Cancelar"));
check("cancelar pide confirmación", posts.length === n && preguntas.at(-1).includes("¿Cancelar la corrección programada para"),
  preguntas.at(-1));
respuesta = true;
await clic(boton(conClase(panel, "fuera-fila")[2], "Cancelar"));
check("y cancela ese trabajo", posts.at(-1).url === "/api/trabajos/p1/cancelar", j(posts.at(-1)));
check("avisa", texto(panel).includes("Corrección cancelada"), texto(panel).slice(-200));

// Una corrección pedida para todas: todas las filas la muestran.
pendientes = [{ id: "p9", flujo: "tests.evaluar", prueba: 0, estado: "pendiente", argumentos: { instancia: 7, tardias: true } }];
panel = await abrir({ revisar: true });
filas = conClase(panel, "fuera-fila");
check("una corrección sin elegidos vale para todas", filas.every((f) => texto(f).includes("en cola")), filas.map(texto).join(" | "));
check("al cancelarla, avisa que también era la de los demás", await (async () => {
  respuesta = false;
  await clic(boton(filas[0], "Cancelar"));
  return preguntas.at(-1).includes("También era la de Eva Lagos y Carla Ruiz.");
})(), preguntas.at(-1));
pendientes = [];
panel = await abrir({ revisar: true });
marcar(conClase(panel, "fuera-fila")[0]);
respuesta = false;
await clic(boton(panel, "Corregir ahora"));
check("si la instancia se revisa, la confirmación lo dice", preguntas.at(-1).includes("Quedan en Tests › Revisar, sin feedback."),
  preguntas.at(-1));

// Un rechazo de la nube se avisa.
const fetchBueno = globalThis.fetch;
globalThis.fetch = async (url, op = {}) => (op.method === "PUT"
  ? respuestaJson({ error: "El archivo cambió en la nube." }, 412) : fetchBueno(url, op));
await clic(boton(panel, "No corregir"));
check("si la nube rechaza el guardado, se avisa", texto(panel).includes("No se pudo guardar: El archivo cambió en la nube."),
  texto(panel).slice(-200));
globalThis.fetch = fetchBueno;

poner(RUTA, j({ instancia: 7, cierre: cerrado, revisado: new Date().toISOString(),
  leidas: "no se pudieron revisar: TimeoutError: lento", tardias: [] }));
panel = await abrir();
check("si no se pudieron revisar las leídas, se avisa", texto(panel).includes("No se pudieron revisar las respuestas leídas en Gmail"),
  texto(panel));

// ---------------------------------------------------------------- el cruce con Python
if (process.argv[2]) {
  const cruce = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  check("la página lee el CSV de tardias.escribir_decisiones igual que tardias.no_corregir",
    j([...T.leerDecisiones(cruce.previo, cruce.instancia)].sort()) === j(cruce.leido_python)
    && j([...T.leerDecisiones(cruce.previo, 3)].sort()) === j(cruce.leido_python_3),
    `${j([...T.leerDecisiones(cruce.previo, cruce.instancia)])} ≠ ${j(cruce.leido_python)}`);
  fs.writeFileSync(cruce.salida, T.decisionesNuevas(cruce.previo, cruce.instancia, cruce.cambios), "utf8");
}

process.exit(fallas ? 1 : 0);
