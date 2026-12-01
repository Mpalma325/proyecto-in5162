// Las gemelas de los avisos sobre alumnos y preguntas: avisos.js (rebotes y
// correos repetidos), gruposCambiados de comun.js y preguntasRepetidas de
// preguntas.js. La corre pruebas/avisos.py, que le pasa una lista de llamadas
// y compara lo que devuelven con el Python (modulos/rebotes.py,
// modulos/tareas/alumnos.py, modulos/datos/alumnos.py, modulos/tests/preguntas.py):
//
//   node probar-avisos.mjs llamadas.json
//
// Cada llamada es {"f": "avisos.rebotesVigentes", "args": [...]}. Imprime un
// JSON con el resultado de cada una ({"ok": valor} o {"error": mensaje}). Las
// que reciben un CSV («preguntas.repetidas», «avisos.filasCsv») lo reciben como texto.
import fs from "node:fs";

const avisos = await import(new URL("../public/avisos.js", import.meta.url));
const comun = await import(new URL("../public/comun.js", import.meta.url));
const preguntas = await import(new URL("../public/preguntas.js", import.meta.url));
const grupos = await import(new URL("../public/grupos.js", import.meta.url));
const { leerCsv } = await import(new URL("../public/csv.js", import.meta.url));

const FUNCIONES = {
  "avisos.rebotesVigentes": avisos.rebotesVigentes,
  "avisos.correosRepetidos": avisos.correosRepetidos,
  "avisos.textoDosCorreos": avisos.textoDosCorreos,
  "avisos.textoRepetidos": avisos.textoRepetidos,
  "avisos.ultimoChequeo": avisos.ultimoChequeo,
  "avisos.filasCsv": (texto) => avisos.filasDe(leerCsv(texto)),
  "comun.gruposCambiados": comun.gruposCambiados,
  // Con la lista de grupos: recibe el contenido de configuracion.json.
  "comun.gruposCambiadosConLista": (antes, despues, notas, conf) =>
    comun.gruposCambiados(antes, despues, notas, grupos.gruposDe(conf)),
  "grupos.gruposDe": grupos.gruposDe,
  "grupos.resolver": (valor, conf) => grupos.resolverGrupo(valor, grupos.gruposDe(conf))?.clave ?? null,
  "comun.textoGruposCambiados": comun.textoGruposCambiados,
  "comun.conTestEnviado": (notas) => [...comun.conTestEnviado(notas)].sort(),
  "preguntas.repetidas": (texto) => preguntas.preguntasRepetidas(leerCsv(texto)),
  "preguntas.otrasConLaPregunta": (texto, numero, enunciado) =>
    preguntas.otrasConLaPregunta(leerCsv(texto), numero, enunciado),
  "preguntas.etiquetas": (texto) => preguntas.semanasDe(leerCsv(texto)).map((s) => [s.numero, s.avisos]),
};

const llamadas = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const salida = llamadas.map(({ f, args }) => {
  const funcion = FUNCIONES[f];
  if (typeof funcion !== "function") return { error: `no existe ${f}` };
  try {
    const v = funcion(...args);
    return { ok: v === undefined ? null : v };
  } catch (e) {
    return { error: e.message };
  }
});
process.stdout.write(JSON.stringify(salida));
