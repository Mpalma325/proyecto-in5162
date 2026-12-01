// Prueba public/modulos.js (qué partes del sitio se muestran según MODULOS) y
// la validación del parámetro en src/index.ts, sin navegador ni Worker: la
// del Worker se saca del archivo y se le quitan los tipos con esbuild. La
// corre pruebas/web.py.
import fs from "node:fs";
import { transformSync } from "esbuild";

const m = await import(new URL("../public/modulos.js", import.meta.url));
const { mostrarSegunModulos } = await import(new URL("../public/comun.js", import.meta.url));

const casos = [];
const probar = (nombre, ok, detalle = "") => casos.push([Boolean(ok), nombre, detalle]);
const ids = (s) => [...s].join(",");

// ---------------------------------------------------------------- el Worker valida igual que la página
const fuente = fs.readFileSync(new URL("../src/index.ts", import.meta.url), "utf-8");
const desde = fuente.indexOf("const MODULOS = [");
const hasta = fuente.indexOf("// Los parámetros que se pueden cambiar desde la página");
let worker = null;
if (desde < 0 || hasta < desde) {
  probar("se encuentra la validación de MODULOS en index.ts", false);
} else {
  const js = transformSync(fuente.slice(desde, hasta), { loader: "ts" }).code;
  worker = new Function(`${js}\nreturn { MODULOS, modulosValidos };`)();
  probar("el Worker y la página tienen los mismos módulos, en el mismo orden",
    worker.MODULOS.join(",") === m.IDS.join(","), `${worker.MODULOS} vs ${m.IDS}`);
}
probar("PARAMETROS del Worker valida MODULOS con esa función",
  /^\s+MODULOS: \(v\) => modulosValidos\(v\),$/m.test(fuente));

const VALIDOS = ["", "tests", "tareas", "tests,tareas", "tareas,tests", "tests,rubricas",
  "tests,tareas,seguimiento,analisis,experimento,criterio,rubricas"];
const INVALIDOS = ["tests,tests", "foros", "tests,", ",tests", " tests", "Tests", "tests;tareas", "tests,,tareas",
  "rubrica", "tests,rubricas,rubricas"];
for (const v of VALIDOS) {
  probar(`se acepta «${v}»`, m.modulosValidos(v) && (!worker || worker.modulosValidos(v)));
}
for (const v of INVALIDOS) {
  probar(`se rechaza «${v}» (página y Worker)`, !m.modulosValidos(v) && (!worker || !worker.modulosValidos(v)));
}

// ---------------------------------------------------------------- leer y guardar
probar("sin el parámetro, o vacío, se ve todo (así sigue IN5162)",
  ids(m.leerModulos(undefined)) === m.IDS.join(",") && ids(m.leerModulos("")) === m.IDS.join(",")
  && ids(m.leerModulos(" , ")) === m.IDS.join(","));
probar("lee la lista y deja fuera un nombre que no conoce", ids(m.leerModulos("tareas,foros")) === "tareas");
probar("guarda en el orden de la lista, sin repetir", m.valorModulos(["criterio", "tests", "tests"]) === "tests,criterio");
probar("sin Tests ni Tareas no se puede guardar", m.faltaBase(["analisis"]) && !m.faltaBase(["tareas"])
  && !m.faltaBase(["tests", "criterio"]));

// ---------------------------------------------------------------- qué se muestra
const todos = m.leerModulos("");
const soloTests = m.leerModulos("tests");
const soloTareas = m.leerModulos("tareas");
const tareasYAnalisis = m.leerModulos("tareas,analisis,criterio");
probar("lo que no es de un módulo se ve siempre", m.seMuestra(soloTareas, undefined) && m.seMuestra(soloTareas, ""));
probar("lo que trabaja sobre Tests no se ve sin Tests, aunque esté marcado",
  !m.seMuestra(tareasYAnalisis, "analisis") && !m.seMuestra(tareasYAnalisis, "criterio")
  && m.seMuestra(m.leerModulos("tests,analisis"), "analisis"));
probar("las rúbricas necesitan Tests y no se ven sin marcarlas",
  !m.seMuestra(m.leerModulos("tareas,rubricas"), "rubricas") && !m.seMuestra(m.leerModulos("tests"), "rubricas")
  && m.seMuestra(m.leerModulos("tests,rubricas"), "rubricas") && m.seMuestra(m.leerModulos(""), "rubricas"));

const menu = (activos) => m.PAGINAS.filter(([, , mod]) => m.seMuestra(activos, mod)).map(([, nombre]) => nombre).join(",");
probar("menú con todo", menu(todos) === "Inicio,Tests,Tareas,Resultados,Configuración", menu(todos));
probar("menú solo con Tests: sin Tareas", menu(soloTests) === "Inicio,Tests,Resultados,Configuración", menu(soloTests));
probar("menú solo con Tareas: sin Tests", menu(soloTareas) === "Inicio,Tareas,Resultados,Configuración", menu(soloTareas));

// Las mismas pestañas que SECCIONES de datos.js (sin las vistas).
const SECCIONES = [
  ["Tests", [["alumnos", "Alumnos"], ["preguntas", "Preguntas"], ["correccion", "Corrección"], ["rubricas", "Rúbricas"], ["criterios", "Criterios"]]],
  ["Tareas", [["entregas", "Entregas"], ["feedback", "Feedback"], ["contexto", "Contexto"], ["tolerancias", "Tolerancias"]]],
  ["La IA", [["prompts", "Prompts"], ["probar", "Probar criterio"], ["parametros", "Parámetros"]]],
  ["Semestre", [["semestre", "Notas y correo"]]],
  ["Registro", [["historial", "Historial"]]],
];
const config = (activos) => m.seccionesConfiguracion(SECCIONES, activos)
  .map(([rotulo, ps]) => `${rotulo}:${ps.map(([id]) => id).join("+")}`).join(" ");
probar("Configuración con todo queda igual que antes",
  config(todos) === "Tests:alumnos+preguntas+correccion+rubricas+criterios Tareas:entregas+feedback+contexto+tolerancias "
  + "La IA:prompts+probar+parametros Semestre:semestre Registro:historial", config(todos));
probar("Configuración solo con Tests: sin el grupo Tareas, Probar criterio ni Rúbricas",
  config(soloTests) === "Tests:alumnos+preguntas+correccion La IA:prompts+parametros Semestre:semestre Registro:historial",
  config(soloTests));
probar("Configuración solo con Tareas: Alumnos queda (la usan las tareas) bajo «Semestre», sin Notas y correo",
  config(soloTareas) === "Semestre:alumnos Tareas:entregas+feedback+contexto+tolerancias La IA:prompts+parametros Registro:historial",
  config(soloTareas));
probar("Configuración con Tests y rúbricas: Rúbricas junto a Preguntas y Corrección",
  config(m.leerModulos("tests,rubricas")).startsWith("Tests:alumnos+preguntas+correccion+rubricas+criterios "),
  config(m.leerModulos("tests,rubricas")));
probar("Configuración con Tareas y rúbricas marcadas, sin Tests: no aparecen",
  !config(m.leerModulos("tareas,rubricas")).includes("rubricas"), config(m.leerModulos("tareas,rubricas")));
// ---------------------------------------------------------------- pauta o rúbrica
const conPauta = (activos) => config(m.conCorreccion(activos, "pauta"));
const conRubrica = (activos) => config(m.conCorreccion(activos, "rubrica"));
probar("con pauta: Probar criterio y no Rúbricas, aunque estén marcados los dos",
  conPauta(todos) === "Tests:alumnos+preguntas+correccion Tareas:entregas+feedback+contexto+tolerancias "
  + "La IA:prompts+probar+parametros Semestre:semestre Registro:historial", conPauta(todos));
probar("con rúbrica: Rúbricas y no Probar criterio, aunque estén marcados los dos",
  conRubrica(todos) === "Tests:alumnos+preguntas+correccion+rubricas+criterios Tareas:entregas+feedback+contexto+tolerancias "
  + "La IA:prompts+parametros Semestre:semestre Registro:historial", conRubrica(todos));
probar("la corrección prende su herramienta aunque no esté marcada (solo Tests)",
  conRubrica(soloTests).startsWith("Tests:alumnos+preguntas+correccion+rubricas+criterios ")
  && conPauta(soloTests).includes("La IA:prompts+probar+parametros"), `${conRubrica(soloTests)} | ${conPauta(soloTests)}`);
probar("sin Tests, ni Corrección ni las herramientas de corregir",
  !/correccion|rubricas|probar/.test(conRubrica(soloTareas)) && !/correccion|rubricas|probar/.test(conPauta(soloTareas)),
  conRubrica(soloTareas));
probar("una corrección que no se entiende (o sin archivo) cuenta como pauta",
  [undefined, null, "", "Rubrica", "otra"].every((c) => config(m.conCorreccion(todos, c)) === conPauta(todos)));
probar("conCorreccion no cambia la lista que recibe", ids(soloTests) === "tests"
  && (m.conCorreccion(soloTests, "rubrica"), ids(soloTests) === "tests"));
probar("Módulos activos no tiene casilla para Afinar la pauta ni Rúbricas",
  m.INTERRUPTORES.map((x) => x.id).join(",") === "tests,tareas,seguimiento,analisis,experimento",
  m.INTERRUPTORES.map((x) => x.id).join(","));
probar("y al guardar las casillas, criterio y rubricas quedan como estaban",
  m.valorInterruptores(["tests", "analisis"], m.leerModulos("tests,criterio")) === "tests,analisis,criterio"
  && m.valorInterruptores(["tests"], m.leerModulos("tests,tareas")) === "tests"
  && m.valorInterruptores(["tareas"], todos) === "tareas,criterio,rubricas");
probar("el aviso de una pestaña de la otra corrección dice por qué no está",
  m.textoOtraCorreccion("rubricas") === "Rúbricas por criterio es para corregir con rúbrica, y este semestre corrige con pauta."
  && m.textoOtraCorreccion("criterio") === "Afinar la pauta es para corregir con pauta, y este semestre corrige con rúbrica."
  && m.textoOtraCorreccion("tests") === null && m.textoOtraCorreccion(undefined) === null);

probar("Parámetros y Alumnos se ven siempre",
  [soloTests, soloTareas].every((a) => m.pestanaVisible(a, "datos", "parametros") && m.pestanaVisible(a, "datos", "alumnos")));

const resultados = (activos) => ["Alumnos", "Curso", "Originalidad", "Grupos", "Correlaciones", "Pendientes", "Ajustes",
  "Descargar"].filter((id) => m.pestanaVisible(activos, "resultados", id)).join(",");
probar("Resultados con todo: las ocho pestañas",
  resultados(todos) === "Alumnos,Curso,Originalidad,Grupos,Correlaciones,Pendientes,Ajustes,Descargar");
probar("Resultados solo con Tests: alumnos, pendientes, ajustes y la descarga",
  resultados(soloTests) === "Alumnos,Pendientes,Ajustes,Descargar", resultados(soloTests));
probar("Resultados con el análisis: Originalidad y Correlaciones",
  resultados(m.leerModulos("tests,analisis")) === "Alumnos,Originalidad,Correlaciones,Pendientes,Ajustes,Descargar");
probar("Resultados con el experimento: Grupos; con el seguimiento: Curso",
  resultados(m.leerModulos("tests,experimento")).includes("Grupos")
  && resultados(m.leerModulos("tests,seguimiento")).includes("Curso"));
probar("Tests: el paso Resumen es del seguimiento",
  !m.pestanaVisible(soloTests, "tests", "resumen") && m.pestanaVisible(soloTests, "tests", "revisar")
  && m.pestanaVisible(m.leerModulos("tests,seguimiento"), "tests", "resumen"));

probar("cada trabajo es del módulo de su página",
  m.moduloDeFlujo("tests.evaluar") === "tests" && m.moduloDeFlujo("tareas.corregir") === "tareas"
  && m.moduloDeFlujo("tests.experimento") === "criterio" && m.moduloDeFlujo("tests.resumen") === "seguimiento"
  && m.moduloDeFlujo("tests.rubrica") === "rubricas" && m.moduloDeFlujo("tests.probar_rubrica") === "rubricas"
  && m.moduloDeFlujo("datos.sabana") === undefined);

const valores = (v) => (k) => v[k] ?? { GRUPO_CONTROL_TRATAMIENTO: "true", TUTORIA_AUTOMATICA: "true" }[k];
let s = m.seccionesParametros(soloTests, valores({ GRUPO_CONTROL_TRATAMIENTO: "false" }));
probar("Parámetros solo con Tests: sin la escala de Tareas ni los grupos apagados", !s.tareas && !s.grupos && s.tutoria,
  JSON.stringify(s));
s = m.seccionesParametros(soloTareas, valores({ GRUPO_CONTROL_TRATAMIENTO: "false", TUTORIA_AUTOMATICA: "false" }));
probar("Parámetros solo con Tareas: la escala de Tareas y la tutoría (responde el feedback de Tareas), sin grupos",
  s.tareas && !s.grupos && s.tutoria, JSON.stringify(s));
s = m.seccionesParametros(m.leerModulos("seguimiento"), valores({ TUTORIA_AUTOMATICA: "false" }));
probar("sin Tests ni Tareas, y apagada, la tutoría no se ve", !s.tutoria, JSON.stringify(s));
s = m.seccionesParametros(soloTareas, valores({}));
probar("un interruptor encendido se ve aunque su módulo esté apagado (para poder apagarlo)",
  s.grupos && s.tutoria, JSON.stringify(s));

// ---------------------------------------------------------------- el menú en la página
const nodos = m.PAGINAS.map(([ruta, , modulo]) => ({ ruta, hidden: false, dataset: modulo ? { modulo } : {} }));
const raiz = { querySelectorAll: () => nodos.filter((n) => n.dataset.modulo) };
mostrarSegunModulos(soloTareas, raiz);
probar("el menú oculta Tests y deja el resto", nodos.filter((n) => n.hidden).map((n) => n.ruta).join(",") === "/tests");
mostrarSegunModulos(todos, raiz);
probar("al prender Tests de nuevo, vuelve", nodos.every((n) => !n.hidden));

for (const [ok, nombre, detalle] of casos) console.log(`${ok ? "OK" : "FALLA"}\t${nombre}${ok || !detalle ? "" : `\t${detalle}`}`);
process.exit(casos.every(([ok]) => ok) ? 0 : 1);
