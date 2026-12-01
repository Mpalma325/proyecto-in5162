// Prueba programado() de src/index.ts (el cron de la tutoría y de la revisión
// de respuestas tardías) sin Worker: saca la función del archivo, le quita los
// tipos con esbuild y le pasa una base y un R2 de mentira. La corre pruebas/web.py.
import fs from "node:fs";
import { transformSync } from "esbuild";

const fuente = fs.readFileSync(new URL("../src/index.ts", import.meta.url), "utf-8");
const desde = fuente.indexOf("const HORA_RESPONDER_DUDAS");
const hasta = fuente.indexOf("// Detener un trabajo.");
if (desde < 0 || hasta < 0) {
  console.log("FALLA\tse encuentra programado en index.ts");
  process.exit(1);
}
const js = transformSync(fuente.slice(desde, hasta), { loader: "ts" }).code;

const CON_CIERRE = "﻿Instancia,Tipo,Numero,Estado,Envio,Cierre,Tema\r\n7,Control,2,confirmada,,,\r\n";
const LEGADO = "Semana,Tema,Fecha de Entrega\n1,Logit,\n";

// `tutoria`, `hora` y `modulos` son los valores de TUTORIA_AUTOMATICA,
// TUTORIA_HORA y MODULOS en D1 (undefined: el parámetro no está). `preguntas`
// es el preguntas.csv del semestre en R2 (null: no existe; un Error: R2 falla).
async function correr(tutoria, cuando, encolarFalla = false, hora = undefined,
  { modulos, preguntas = CON_CIERRE } = {}) {
  const pedidos = [];
  const encolados = [];
  const leidos = [];
  const db = {
    prepare: (sql) => ({
      bind: () => db.prepare(sql),
      first: async () => {
        if (sql.includes("TUTORIA_AUTOMATICA")) return tutoria === undefined ? null : { valor: tutoria };
        if (sql.includes("TUTORIA_HORA")) return hora === undefined ? null : { valor: hora };
        if (sql.includes("'MODULOS'")) return modulos === undefined ? null : { valor: modulos };
        if (sql.includes("FROM semestres")) return { id: "2099-1" };
        return null;
      },
    }),
  };
  const archivos = {
    get: async (k) => {
      leidos.push(k);
      if (preguntas instanceof Error) throw preguntas;
      return preguntas === null ? null : { text: async () => preguntas };
    },
  };
  const crearTrabajo = async (_env, semestre, flujo, args, por) => { pedidos.push({ semestre, flujo, args, por }); };
  // encolarLosQueEsperan vive fuera del tramo que se extrae; su prueba es probar-programados.mjs.
  const encolarLosQueEsperan = async (_env, c) => {
    encolados.push(c);
    if (encolarFalla) throw new Error("D1 caída");
  };
  // clave() también vive fuera: es la misma de index.ts.
  const clave = (semestre, ruta) => `semestres/${semestre}/${ruta}`;
  const programado = new Function("crearTrabajo", "encolarLosQueEsperan", "clave",
    `${js}\nreturn programado;`)(crearTrabajo, encolarLosQueEsperan, clave);
  const errorOriginal = console.error;
  console.error = () => {};
  try {
    await programado({ DB: db, ARCHIVOS: archivos }, Date.parse(cuando));
  } finally {
    console.error = errorOriginal;
  }
  pedidos.encolados = encolados;
  pedidos.leidos = leidos;
  return pedidos;
}
const tutorias = (p) => p.filter((x) => x.flujo === "tests.tutoria");
const tardias = (p) => p.filter((x) => x.flujo === "tests.tardias");

// En noviembre Santiago está en UTC-3: las 21:00 UTC son las 18:00. En julio,
// en UTC-4, las 18:00 son las 22:00 UTC.
const A_LAS_18 = "2026-11-19T21:00:00Z";
const A_LAS_19 = "2026-11-19T22:00:00Z";
const A_LAS_20 = "2026-11-19T23:00:00Z";
const A_MEDIANOCHE = "2026-11-20T03:00:00Z";
const A_LAS_18_EN_JULIO = "2026-07-15T22:00:00Z";
const casos = [];
const probar = (nombre, ok, detalle) => casos.push([ok, nombre, detalle]);
const j = JSON.stringify;

let p = await correr(undefined, A_LAS_18);
probar("sin el parámetro, la tutoría corre (como siempre en IN5162)",
  tutorias(p).length === 1 && tutorias(p)[0].args.prueba === false, j(p));
probar("sin TUTORIA_HORA corre a las 18:00 y lo dice", tutorias(p)[0]?.por === "programado (18:00)", j(p));
probar("a esa hora también se piden las respuestas tardías, del semestre activo y sin argumentos",
  tardias(p).length === 1 && tardias(p)[0].semestre === "2099-1" && j(tardias(p)[0].args) === "{}"
  && tardias(p)[0].por === "programado (18:00)" && p.length === 2, j(p));
probar("mira el preguntas.csv del semestre activo en R2",
  j(p.leidos) === j(["semestres/2099-1/tests_semanales/data/preguntas.csv"]), j(p.leidos));
p = await correr("false", A_LAS_18);
probar("con TUTORIA_AUTOMATICA = false no se pide la tutoría", tutorias(p).length === 0, j(p));
probar("pero sí las tardías: solo leen el buzón", tardias(p).length === 1, j(p));
p = await correr("true", A_LAS_18);
probar("con TUTORIA_AUTOMATICA = true corre", tutorias(p).length === 1 && tutorias(p)[0].semestre === "2099-1", j(p));
p = await correr(undefined, A_LAS_19);
probar("fuera de las 18:00 de Santiago no se pide nada", p.length === 0 && p.leidos.length === 0, j(p));
probar("a cualquier hora del cron se encolan los programados", p.encolados.length === 1, j(p.encolados));
p = await correr(undefined, A_LAS_18_EN_JULIO);
probar("en invierno (UTC-4) corre igual a las 18:00 de Santiago", tutorias(p).length === 1 && tardias(p).length === 1, j(p));
p = await correr(undefined, A_LAS_18, true);
probar("si encolar falla, la tutoría de las 18:00 igual corre", tutorias(p).length === 1, j(p));
p = await correr("true", A_LAS_20, false, "20:00");
probar("con TUTORIA_HORA = 20:00 corre a las 20:00 de Santiago",
  tutorias(p).length === 1 && tutorias(p)[0].por === "programado (20:00)", j(p));
probar("y las tardías también", tardias(p).length === 1 && tardias(p)[0].por === "programado (20:00)", j(p));
p = await correr("true", A_LAS_18, false, "20:00");
probar("con TUTORIA_HORA = 20:00 no corre a las 18:00", p.length === 0, j(p));
p = await correr("false", A_LAS_20, false, "20:00");
probar("TUTORIA_HORA no prende la tutoría apagada", tutorias(p).length === 0, j(p));
p = await correr(undefined, A_MEDIANOCHE, false, "00:00");
probar("con TUTORIA_HORA = 00:00 corre a medianoche", tutorias(p).length === 1, j(p));
p = await correr(undefined, A_LAS_18, false, "8pm");
probar("un TUTORIA_HORA que no se entiende cuenta como las 18:00",
  tutorias(p).length === 1 && tutorias(p)[0].por === "programado (18:00)", j(p));

// Cuándo no se piden las tardías.
p = await correr(undefined, A_LAS_18, false, undefined, { modulos: "tareas,seguimiento" });
probar("un curso sin el módulo Tests no revisa tardías", tardias(p).length === 0 && tutorias(p).length === 1, j(p));
p = await correr(undefined, A_LAS_18, false, undefined, { modulos: "tests,tareas" });
probar("con Tests encendido, sí", tardias(p).length === 1, j(p));
p = await correr(undefined, A_LAS_18, false, undefined, { modulos: "" });
probar("MODULOS vacío es todo encendido", tardias(p).length === 1, j(p));
p = await correr(undefined, A_LAS_18, false, undefined, { preguntas: LEGADO });
probar("el formato antiguo (sin Cierre) no tiene tardías", tardias(p).length === 0 && tutorias(p).length === 1, j(p));
p = await correr(undefined, A_LAS_18, false, undefined, { preguntas: null });
probar("sin preguntas.csv no se pide", tardias(p).length === 0 && tutorias(p).length === 1, j(p));
p = await correr(undefined, A_LAS_18, false, undefined, { preguntas: new Error("R2 caído") });
probar("si R2 falla, la tutoría igual corre", tardias(p).length === 0 && tutorias(p).length === 1, j(p));
p = await correr(undefined, A_LAS_18, false, undefined, { preguntas: 'Instancia;Tipo;"Cierre";Tema\n' });
probar("la cabecera con punto y coma o comillas también cuenta", tardias(p).length === 1, j(p));

for (const [ok, nombre, detalle] of casos) console.log(`${ok ? "OK" : "FALLA"}\t${nombre}${ok ? "" : "\t" + detalle}`);
process.exit(casos.every(([ok]) => ok) ? 0 : 1);
