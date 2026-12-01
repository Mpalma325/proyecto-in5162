// Configuración: la misma página de Streamlit, sobre los archivos del
// semestre en R2 y los parámetros guardados en D1.
//
// Lo que se edita acá es lo mismo que se editaba en el PC: la lista de alumnos,
// las preguntas, los prompts y las entregas. El resto de los archivos solo los
// escriben los trabajos, y el Worker rechaza cualquier otra ruta.
//
// Los grupos de pestañas de un módulo apagado en MODULOS (modulos.js) no se
// muestran; los módulos se prenden y apagan en General › Módulos activos.
// Probar criterio y Rúbricas van con la corrección del semestre (Tests ›
// Corrección): con pauta se ve la primera; con rúbrica, la segunda.

import {
  api, avisoApagado, barraPestanas, caja, conDetalle, confirmar, conTestEnviado, el, fechaCorta, gruposCambiados,
  mostrarSegunModulos, navegacion, pedirTrabajo, problemasAlumnos, resumenCsv, seguirTrabajo, tareasConocidas,
  textoEdicion, textoGruposCambiados,
} from "./comun.js";
import { filasDe } from "./avisos.js";
import {
  contarCambios, diffLineas, filasDelLog, huella, ordenarVersiones, textoUsos, usosPorHuella, versionesDe,
} from "./historial-prompts.js";
import { escribirCsv, leerCsv, textoDeArchivo } from "./csv.js";
import {
  cambiosProhibidos, editorPreguntas, enviosDeNotas, fechasDelHorario, instanciasConPregunta, maxPreguntasUsadas, textoFecha,
} from "./preguntas.js";
import {
  cargarConfiguracion, conOpcion, leerConfiguracion, MAX_PREGUNTAS_POR_TEST, MAX_ROTULO, OPCIONES, PARTES_CORREO,
  partesParaGuardar, rotuloLimpio, RUTA_CONFIGURACION,
} from "./configuracion.js";
import { armarHtml, correccionDeEjemplo } from "./correccion.js";
import {
  esLegado, gruposDe, LEGADO, MAX_GRUPOS, MAX_NOMBRE, nombresDe, problemasCambioGrupos, resolverGrupo,
} from "./grupos.js";
import { DIAS_EN_ORDEN, leerHorario, mismoHorario, textoHorario } from "./horario.js";
import { PROMPTS, problemasDePrompt } from "./prompts.js";
import {
  ARCHIVO as ARCHIVO_ESCALA, confirmacionEscala, DOS_TRAMOS, escalaDelFormulario, fr, fraccion, idConfirmado, leerEscala,
  LOGROS_DE_MUESTRA, mismaEscala, NOTA, nota as notaDeLogro, numCorto, PORCENTAJE, por, PUNTAJE, rango,
  resumenSimulacion, texto as textoNota,
} from "./escala.js";
import { leerPrecios } from "./consumo.js";
import {
  comoCelda, decidirFila, enlaceSeguro, fechaConsulta, NOMBRE_MODELO, resumenDecisiones, textoOrigen, textoPrecio,
} from "./precios.js";
import { vistaProbarCriterio } from "./probar.js";
import { vistaRubricas } from "./rubricas.js";
import { vistaCriterios } from "./criterios-rubrica.js";
import {
  conCorreccion, faltaBase, INTERRUPTORES, leerModulos, moduloDePestana, pestanaVisible, seccionesConfiguracion,
  seccionesParametros, seMuestra, textoOtraCorreccion, valorInterruptores,
} from "./modulos.js";

document.getElementById("nav").replaceWith(navegacion());
const app = document.getElementById("app");

const RUTAS = {
  alumnos: "alumnos.csv",
  preguntas: "tests_semanales/data/preguntas.csv",
  entregas: "tareas/data/entregas/",
  salidas: "tareas/data/salidas/",
};

// Los valores que usa config.py cuando nadie los cambió desde la página.
const DEFECTO = {
  MODELO: "gpt-5.4-mini", TEMPERATURA: "0.2", MAX_TOKENS: "3000",
  NOTA_MIN: "4.0", NOTA_MAX: "7.0", TAREA_DEFAULT: "T1",
  GRUPO_CONTROL_TRATAMIENTO: "true", GRUPO_SEED: "19", PRECIOS_API: "{}",
  TUTORIA_AUTOMATICA: "true", TUTORIA_HORA: "18:00", MODULOS: "", NOMBRE_REMITENTE: "",
};
// Las horas que se pueden elegir para la tutoría automática: en punto, de 00:00 a 23:00.
const HORAS_TUTORIA = Array.from({ length: 24 }, (_, h) => `${String(h).padStart(2, "0")}:00`);
const MODELOS_CONOCIDOS = ["gpt-5.4-mini", "gpt-5.5", "gpt-5.4", "gpt-5.4-nano", "gpt-5-mini",
  "gpt-4o-mini", "gpt-4o"];

let semestres = [];
let semestre = null; // el activo
let archivos = []; // [{ ruta, bytes, etag }] del semestre activo
let parametros = {}; // clave -> { valor, actualizado, por }
let correccion = "pauta"; // con qué corrige Tests el semestre activo (configuracion.json)
let sinGuardar = false; // hay un editor con cambios que no se guardaron

// La dirección es #datos/<pestaña>[/<semana>]: la semana (o instancia) de
// Preguntas o de Rúbricas, que comparten la elegida. "#parametros" era la de
// Parámetros (hoy General) cuando estaba aparte; sigue funcionando.
const [pestanaInicial, subInicial, semanaInicial] = location.hash.slice(1).split("/");
// Tareas › Alumnos ya no existe: Tareas usa la misma lista que los tests (alumnos.csv).
const pestanaDeHash = (p, s) => (p === "parametros" ? "parametros" : s === "alumnos-tareas" ? "alumnos" : s || "alumnos");
let sub = pestanaDeHash(pestanaInicial, subInicial);
// En Preguntas y Rúbricas: qué semana se está viendo (#datos/preguntas/10); en
// Preguntas, además, si se edita por semana o el archivo entero como tabla.
let semanaPreguntas = Number(semanaInicial) || null;
const conInstancia = (id) => id === "preguntas" || id === "rubricas";
let modoPreguntas = "semana";

addEventListener("beforeunload", (e) => { if (sinGuardar) e.preventDefault(); });

async function descartarCambios() {
  if (!sinGuardar) return true;
  if (!await confirmar("Hay cambios sin guardar. ¿Descartarlos?", "Descartar", "peligro")) return false;
  sinGuardar = false;
  return true;
}

// ---------------------------------------------------------------- archivos

const rutaUrl = (ruta) => ruta.split("/").map(encodeURIComponent).join("/");
const urlArchivo = (ruta) => `/api/archivo/${encodeURIComponent(semestre)}/${rutaUrl(ruta)}`;
const existe = (ruta) => archivos.some((a) => a.ruta === ruta);
const nombre = (ruta) => ruta.split("/").pop();

async function leerTexto(ruta) {
  const r = await fetch(urlArchivo(ruta), { cache: "no-store" });
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return r.text();
}

/**
 * Guarda un archivo sin pisar cambios ajenos: manda el etag de la versión que
 * se cargó. Si alguien lo cambió mientras tanto, el sitio responde 409 y la
 * edición no se pierde: queda en pantalla para copiarla y recargar.
 */
async function guardarArchivo(ruta, cuerpo, tipo, detalle) {
  const previo = archivos.find((a) => a.ruta === ruta);
  const condicion = previo ? { "if-match": previo.etag } : { "if-none-match": "*" };
  await api(urlArchivo(ruta), {
    method: "PUT", headers: { "content-type": tipo, ...condicion, ...conDetalle(detalle) }, body: cuerpo,
  });
  archivos = await api(`/api/archivos/${encodeURIComponent(semestre)}`);
}

function bajarComo(nombreArchivo, texto) {
  const a = el("a", { href: URL.createObjectURL(new Blob([texto], { type: "text/csv" })),
    download: nombreArchivo });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

/** Un botón "Subir ..." que entrega el texto del archivo elegido. */
function botonSubir(texto, aceptar, alElegir) {
  const input = el("input", { type: "file", accept: aceptar });
  input.addEventListener("change", async () => {
    if (input.files[0]) alElegir(textoDeArchivo(await input.files[0].arrayBuffer()), input.files[0].name);
    input.value = "";
  });
  return el("label", { class: "descarga" }, texto, input);
}

// ---------------------------------------------------------------- recalcular la reportería

// La reportería se calcula en el motor con reportes.panel(). Si cambia la lista
// de alumnos o las preguntas, se pide un recálculo: no manda correos ni llama
// al modelo, y tarda unos segundos.
async function recalcularReporteria(destino) {
  destino.replaceChildren(caja("info", "Actualizando los resultados…"));
  try {
    const { id } = await api("/api/trabajos", {
      method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ semestre, flujo: "datos.panel", argumentos: {} }),
    });
    for (let i = 0; i < 120; i++) {
      await new Promise((ok) => setTimeout(ok, 1500));
      const t = await api(`/api/trabajos/${id}`);
      if (t.estado === "terminado") {
        destino.replaceChildren(caja("exito", "Guardado. Los resultados ya muestran los cambios."));
        return;
      }
      if (t.estado === "fallido") {
        destino.replaceChildren(caja("aviso",
          "Guardado. Los resultados se actualizan con el próximo trabajo."));
        return;
      }
    }
    destino.replaceChildren(caja("info", "Guardado. Los resultados se siguen actualizando."));
  } catch (e) {
    destino.replaceChildren(caja("aviso", `Guardado, pero no se pudo solicitar el recálculo: ${e.message}`));
  }
}

// ---------------------------------------------------------------- editor de CSV

/**
 * Una grilla editable, como st.data_editor: se edita cada celda, se agregan y
 * quitan filas, y se guarda el archivo completo. Guardar sin tocar nada deja
 * el archivo igual, byte a byte (csv.js respeta su formato).
 *
 * `bloqueo()` dice qué celdas no se editan: { columna, correos, motivo, aviso }.
 * La celda de esa columna en las filas cuyo Correo está en `correos` queda de
 * solo lectura, con el `motivo` al pasar el mouse y el `aviso` sobre la tabla.
 * Es solo la grilla: `revisar` es lo que de verdad impide guardar.
 */
function editorCsv(ruta, { alGuardar, revisar, bloqueo: pedirBloqueo } = {}) {
  const contenedor = el("div", {}, el("p", { class: "cargando" }, "Cargando…"));
  let bloqueo = null;

  function montar(datos, desdeArchivo) {
    // Cómo estaba al cargarse: para anotar en el registro qué filas cambiaron.
    let base = desdeArchivo ? datos.filas.map((f) => [...f]) : [];
    const mensaje = el("div");
    const guardar = el("button", { class: "primario", type: "button", disabled: !desdeArchivo },
      "Guardar cambios");
    const pie = el("p", { class: "nota-pie" });
    const cuerpo = el("tbody");

    const marcarCambio = () => {
      sinGuardar = true;
      guardar.disabled = false;
      mensaje.replaceChildren();
    };
    const actualizarPie = () => {
      pie.textContent = `${datos.filas.length} filas · ${datos.columnas.length} columnas · ${nombre(ruta)}`;
    };

    const limpia = (c) => String(c).replace(/﻿/g, "").trim();
    const jBloqueada = bloqueo ? datos.columnas.findIndex((c) => limpia(c) === bloqueo.columna) : -1;
    const jCorreo = datos.columnas.findIndex((c) => limpia(c) === "Correo");
    const bloqueada = (fila, j) => j === jBloqueada && jCorreo >= 0
      && bloqueo.correos.has(String(fila[jCorreo] ?? "").trim().toLowerCase());
    const avisoBloqueo = el("p", { class: "nota-pie" });
    const actualizarBloqueo = () => {
      const n = jBloqueada < 0 ? 0 : datos.filas.filter((f) => bloqueada(f, jBloqueada)).length;
      avisoBloqueo.textContent = n ? bloqueo.aviso(n) : "";
      avisoBloqueo.hidden = !n;
    };

    const dibujarFilas = () => {
      cuerpo.replaceChildren(...datos.filas.map((fila, i) => el("tr", {},
        el("td", { class: "num" }, i + 1),
        fila.map((valor, j) => {
          if (bloqueada(fila, j)) {
            return el("td", {}, el("div", { class: "celda celda-bloqueada", title: bloqueo.motivo }, valor));
          }
          const celda = el("div", { class: "celda", contenteditable: "plaintext-only" }, valor);
          celda.addEventListener("input", () => {
            datos.filas[i][j] = celda.innerText.replace(/\n$/, "");
            celda.parentElement.classList.add("cambiado");
            marcarCambio();
          });
          return el("td", {}, celda);
        }),
        el("td", {}, el("button", {
          class: "quitar", type: "button", title: "Quitar fila", "aria-label": `Quitar fila ${i + 1}`,
          onclick: () => { datos.filas.splice(i, 1); dibujarFilas(); marcarCambio(); },
        }, "×")))));
      actualizarPie();
      actualizarBloqueo();
    };

    guardar.addEventListener("click", async () => {
      guardar.disabled = true;
      try {
        // `revisar(datos)` -> lo que impide guardar ([] si nada), contra lo que hay en la nube.
        const problemas = revisar ? await revisar(datos) : [];
        if (problemas.length) {
          guardar.disabled = false;
          mensaje.replaceChildren(caja("aviso", `No se guardó. ${problemas.join(" ")}`));
          return;
        }
        await guardarArchivo(ruta, escribirCsv(datos), "text/csv; charset=utf-8",
          `${nombre(ruta)}: ${resumenCsv(datos.columnas, base, datos.filas)}`);
        base = datos.filas.map((f) => [...f]);
        sinGuardar = false;
        for (const c of cuerpo.querySelectorAll(".cambiado")) c.classList.remove("cambiado");
        mensaje.replaceChildren(caja("exito", "Guardado."));
        if (alGuardar) await alGuardar(mensaje);
      } catch (e) {
        guardar.disabled = false;
        mensaje.replaceChildren(caja("aviso", `No se pudo guardar: ${e.message}`));
      }
    });

    dibujarFilas();
    contenedor.replaceChildren(
      desdeArchivo ? caja("info", "Cargado desde su archivo. Revíselo y guarde para aplicarlo.") : "",
      avisoBloqueo,
      el("div", { class: "tabla-envoltura editor-envoltura" }, el("table", { class: "editor" },
        el("thead", {}, el("tr", {}, el("th", { class: "num" }, "#"),
          datos.columnas.map((c) => el("th", {}, c)), el("th", {}))),
        cuerpo)),
      pie,
      el("div", { class: "acciones" },
        guardar,
        el("button", { class: "descarga", type: "button", onclick: () => {
          datos.filas.push(datos.columnas.map(() => ""));
          dibujarFilas();
          marcarCambio();
          cuerpo.lastElementChild?.querySelector(".celda")?.focus();
        } }, "+ Agregar fila"),
        el("button", { class: "descarga", type: "button",
          onclick: () => bajarComo(nombre(ruta), escribirCsv(datos)) }, "Descargar CSV"),
        botonSubir("Reemplazar con un CSV…", ".csv,text/csv", async (texto) => {
          if (!await descartarCambios()) return;
          montar(leerCsv(texto), true);
          sinGuardar = true;
        })),
      mensaje);
  }

  (async () => {
    // Sin poder leer lo que se bloquea, la grilla queda editable: igual lo frena `revisar` al guardar.
    bloqueo = pedirBloqueo ? await pedirBloqueo().catch(() => null) : null;
    if (!existe(ruta)) {
      contenedor.replaceChildren(
        caja("aviso", `Archivo no encontrado: ${nombre(ruta)}`),
        el("div", { class: "acciones" }, botonSubir(`Subir ${nombre(ruta)}`, ".csv,text/csv", (texto) => {
          montar(leerCsv(texto), true);
          sinGuardar = true;
        })));
      return;
    }
    montar(leerCsv(await leerTexto(ruta)), false);
  })().catch((e) => contenedor.replaceChildren(caja("aviso", `No se pudo leer ${nombre(ruta)}: ${e.message}`)));
  return contenedor;
}

// ---------------------------------------------------------------- el grupo de cada alumno

const comoObjetos = (texto) => (texto.trim() ? filasDe(leerCsv(texto)) : []);

/** Quiénes ya recibieron un test (notas.csv): su grupo queda fijo. */
async function conTest() {
  return conTestEnviado(existe("notas.csv") ? comoObjetos(await leerTexto("notas.csv")) : []);
}

/** En Alumnos, la columna Grupo de quien ya recibió un test es de solo lectura. Antes del primer envío, no. */
async function bloqueoDeGrupos() {
  return {
    columna: "Grupo", correos: await conTest(),
    motivo: "Ya recibió un test: su grupo no se cambia.",
    aviso: (n) => (n === 1
      ? "Grupo bloqueado en 1 alumno: ya recibió un test, y Resultados lo contaría en el grupo nuevo también "
        + "en los tests pasados."
      : `Grupo bloqueado en ${n} alumnos: ya recibieron un test, y Resultados los contaría en el grupo nuevo `
        + "también en los tests pasados."),
  };
}

/**
 * Lo que impide guardar alumnos.csv: lo de problemasAlumnos y cambiar el grupo
 * de quien ya recibió un test, comparado con lo que hay en la nube. Cubre
 * también «Reemplazar con un CSV…», que no pasa por la grilla.
 */
async function revisarAlumnos(datos) {
  const problemas = problemasAlumnos(datos);
  if (!existe(RUTAS.alumnos)) return problemas;
  const [antes, fijos, conf] = await Promise.all([leerTexto(RUTAS.alumnos),
    existe("notas.csv") ? leerTexto("notas.csv") : "", cargarConfiguracion(semestre).catch(() => null)]);
  const cambiados = gruposCambiados(comoObjetos(antes), filasDe(datos), comoObjetos(fijos), conf?.grupos ?? LEGADO);
  return cambiados.length ? [...problemas, textoGruposCambiados(cambiados)] : problemas;
}

/** Una tabla de solo lectura, para los CSV que escriben los scripts. */
function tablaCsv(ruta) {
  const contenedor = el("div", {}, el("p", { class: "cargando" }, "Cargando…"));
  leerTexto(ruta).then((texto) => {
    const { columnas, filas } = leerCsv(texto);
    contenedor.replaceChildren(
      el("p", { class: "nota-pie" }, `${filas.length} filas · ${columnas.length} columnas`),
      el("div", { class: "tabla-envoltura editor-envoltura" }, el("table", {},
        el("thead", {}, el("tr", {}, columnas.map((c) => el("th", {}, c)))),
        el("tbody", {}, filas.map((f) => el("tr", {}, f.map((v) => el("td", {},
          el("div", { class: "celda-lectura" }, v)))))))),
      el("div", { class: "acciones" },
        el("a", { class: "descarga", href: `${urlArchivo(ruta)}?descargar` }, "Descargar CSV")));
  }).catch((e) => contenedor.replaceChildren(caja("aviso", `No se pudo leer ${nombre(ruta)}: ${e.message}`)));
  return contenedor;
}

// ---------------------------------------------------------------- entregas

// Las entregas de U-Cursos vienen en un .zip general con un .zip por grupo
// adentro. Se abren acá, en el navegador, con las mismas reglas que
// extraer_entregas() de Streamlit: mismos nombres, mismos omitidos.
let jszip = null;
function cargarJsZip() {
  jszip ??= new Promise((ok, mal) => {
    // Con integrity, como los de resultados.html: si el archivo del CDN cambiara, no se ejecuta.
    const s = el("script", {
      src: "https://cdnjs.cloudflare.com/ajax/libs/jszip/3.10.1/jszip.min.js",
      integrity: "sha384-+mbV2IY1Zk/X1p/nWllGySJSUN8uMs+gUAN10Or95UBH0fpj6GfKgPmgC5EXieXG", crossorigin: "anonymous",
    });
    s.onload = () => ok(window.JSZip);
    s.onerror = () => { jszip = null; mal(new Error("no se pudo cargar el lector de .zip")); };
    document.head.append(s);
  });
  return jszip;
}

// Además de la metadata de macOS, hay grupos que suben su repositorio con la carpeta .git.
const esBasuraMac = (m) => m.split("/").some((p) => p === "__MACOSX" || p === ".git")
  || nombre(m).startsWith("._") || nombre(m) === ".DS_Store";
const miembroValido = (m) => !(m.includes("..") || m.startsWith("/") || m.startsWith("\\"));
const sinExtension = (m) => m.replace(/\.[^./]*$/, "");
// Algunos grupos incluyen el enunciado renderizado junto a su entrega (T2 de 2026-2).
const esEnunciado = (m) => /enunciado/i.test(m);
// El navegador no abre los .rar: se suben tal cual, con el nombre que tendrá su
// HTML (Grupo1.rar -> Grupo1.html), y los abre el chequeo de Tareas en el motor
// (modulos/tareas/desempacar.py).
const esRar = (n) => /\.rar$/i.test(n);

// `nombreZip`: el nombre del zip subido, sin .zip. Si trae una sola entrega (un
// HTML y nada anidado), es el zip individual de U-Cursos y su nombre pasa a ser
// el de la entrega, igual que cuando viene dentro del zip general.
async function extraerZip(zip, lote, prefijo = "", profundidad = 0, nombreZip = "") {
  if (profundidad > 3) return;
  const JSZip = await cargarJsZip();
  const nombres = Object.keys(zip.files).filter((m) => !esBasuraMac(m));
  const con = (ext) => nombres.filter((m) => m.toLowerCase().endsWith(ext));
  const enunciados = [...con(".html"), ...con(".rmd")].filter(esEnunciado);
  const [htmls, rmds, zips, rars] = [con(".html"), con(".rmd"), con(".zip"), con(".rar")]
    .map((l) => l.filter((m) => !esEnunciado(m)));
  const reconocidos = new Set([...htmls, ...rmds, ...zips, ...rars, ...enunciados]);
  const multiple = htmls.length > 1;
  if (!prefijo && nombreZip && htmls.length === 1 && !zips.length && !rars.length) prefijo = nombreZip;
  for (const m of enunciados) lote.omitidos.push(`${prefijo ? `${prefijo}/` : ""}${m} (es el enunciado)`);

  for (const m of htmls) {
    if (!miembroValido(m)) { lote.omitidos.push(`${m} (ruta inválida dentro del zip)`); continue; }
    // Un solo HTML en el zip de un grupo: toma el nombre del zip (Grupo1.zip -> Grupo1.html).
    const destino = prefijo && !multiple ? `${prefijo}.html` : prefijo ? `${prefijo}__${nombre(m)}` : nombre(m);
    lote.archivos.push([destino, await zip.file(m).async("uint8array")]);
    // El .Rmd viaja con el nombre base de su HTML. Con un solo HTML sirve cualquier
    // .Rmd (se prefiere el de igual nombre); con varios, solo el de igual nombre.
    const base = sinExtension(m).toLowerCase();
    const rmd = rmds.find((r) => sinExtension(r).toLowerCase() === base) ?? (multiple ? null : rmds[0]);
    if (rmd && prefijo && miembroValido(rmd)) {
      lote.archivos.push([`${sinExtension(destino)}.Rmd`, await zip.file(rmd).async("uint8array")]);
    }
  }
  for (const m of rars) {
    if (!miembroValido(m)) { lote.omitidos.push(`${m} (ruta inválida dentro del zip)`); continue; }
    const base = sinExtension(m).replaceAll("/", "_");
    lote.archivos.push([`${prefijo ? `${prefijo}__${base}` : base}.rar`, await zip.file(m).async("uint8array")]);
  }
  for (const m of zips) {
    if (!miembroValido(m)) { lote.omitidos.push(`${m} (ruta inválida dentro del zip)`); continue; }
    const anidado = sinExtension(m).replaceAll("/", "_");
    try {
      const interior = await JSZip.loadAsync(await zip.file(m).async("uint8array"));
      await extraerZip(interior, lote, prefijo ? `${prefijo}__${anidado}` : anidado, profundidad + 1);
    } catch {
      lote.omitidos.push(`${m} (no se pudo abrir el zip)`);
    }
  }
  for (const m of nombres) {
    if (reconocidos.has(m) || m.endsWith("/") || !nombre(m)) continue;
    lote.omitidos.push(`${prefijo ? `${prefijo}/` : ""}${m} (formato no soportado — no es .html, .Rmd, .zip ni .rar)`);
  }
}

// El Worker acepta letras, números, espacios y . _ - ( ). Lo demás se cambia
// por "_" para que un nombre raro de U-Cursos no haga fallar la subida.
function nombreSeguro(n) {
  const ext = /\.rmd$/i.test(n) ? ".Rmd" : esRar(n) ? ".rar" : ".html";
  const base = sinExtension(n).replace(/[^\p{L}\p{N} ._\-()]/gu, "_").replace(/\.{2,}/g, "_");
  return base + ext;
}

async function procesarEntregas(tarea, ficheros, destino) {
  const lote = { archivos: [], omitidos: [] };
  destino.replaceChildren(caja("info", "Abriendo los archivos…"));
  for (const f of ficheros) {
    if (esBasuraMac(f.name)) continue;
    const n = f.name.toLowerCase();
    if (n.endsWith(".html")) lote.archivos.push([f.name, new Uint8Array(await f.arrayBuffer())]);
    else if (n.endsWith(".zip")) {
      try {
        const JSZip = await cargarJsZip();
        await extraerZip(await JSZip.loadAsync(await f.arrayBuffer()), lote, "", 0, sinExtension(nombre(f.name)));
      } catch (e) {
        lote.omitidos.push(`${f.name} (${e.message.includes("lector") ? e.message : "no se pudo abrir el zip"})`);
      }
    } else if (esRar(n)) lote.archivos.push([f.name, new Uint8Array(await f.arrayBuffer())]);
  }

  const agregados = [];
  const carpeta = `${RUTAS.entregas}${tarea}/`;
  for (const [i, [n, datos]] of lote.archivos.entries()) {
    const seguro = nombreSeguro(n);
    destino.replaceChildren(caja("info", `Subiendo ${i + 1} de ${lote.archivos.length}: ${seguro}`));
    if (existe(carpeta + seguro) || agregados.includes(seguro)) { lote.omitidos.push(`${seguro} (ya existía)`); continue; }
    try {
      await api(urlArchivo(carpeta + seguro), {
        method: "PUT", body: datos,
        // Una entrega ya subida no se reemplaza (el sitio responde 409).
        headers: { "content-type": seguro.endsWith(".html") ? "text/html" : esRar(seguro) ? "application/vnd.rar" : "text/plain",
          ...conDetalle(`Subió la entrega ${seguro} de ${tarea}`) },
      });
      agregados.push(seguro);
    } catch (e) {
      lote.omitidos.push(`${seguro} (no se pudo subir: ${e.message})`);
    }
  }
  archivos = await api(`/api/archivos/${encodeURIComponent(semestre)}`);

  const partes = [];
  const rars = agregados.filter(esRar).length;
  if (agregados.length) {
    partes.push(caja("exito", `${agregados.length - rars} archivo(s) agregados a entregas/${tarea}/`
      + (rars ? `, y ${rars} .rar que se abren al revisar las entregas en Tareas › 1 · Generar preguntas.` : ".")));
  }
  if (lote.omitidos.length) {
    const mas = lote.omitidos.length > 10 ? ` y ${lote.omitidos.length - 10} más` : "";
    partes.push(caja("aviso", `${lote.omitidos.length} archivo(s) omitidos: ${lote.omitidos.slice(0, 10).join(", ")}${mas}.`));
  }
  if (!partes.length) partes.push(caja("info", "No se encontraron archivos .html para procesar."));
  destino.replaceChildren(...partes);
}

function vistaEntregas() {
  const porDefecto = valor("TAREA_DEFAULT");
  const conocidas = tareasConocidas(archivos);
  if (!conocidas.includes(porDefecto)) conocidas.push(porDefecto);
  const tarea = el("input", { type: "text", list: "tareas-conocidas", value: porDefecto, size: 6,
    pattern: "T\\d{1,2}" });
  const ficheros = el("input", { type: "file", multiple: true, accept: ".zip,.html,.rar" });
  const resultado = el("div");
  const listado = el("div");
  const boton = el("button", { class: "primario", type: "button" }, "Procesar entregas");

  const dibujarListado = () => {
    const t = tarea.value.trim();
    const htmls = archivos.filter((a) => a.ruta.startsWith(`${RUTAS.entregas}${t}/`) && a.ruta.endsWith(".html"));
    // Un .rar ya abierto deja su HTML con el mismo nombre: solo se cuentan los que faltan.
    const sinAbrir = archivos.filter((a) => a.ruta.startsWith(`${RUTAS.entregas}${t}/`) && esRar(a.ruta)
      && !htmls.some((h) => sinExtension(h.ruta) === sinExtension(a.ruta) || h.ruta.startsWith(`${sinExtension(a.ruta)}__`)));
    listado.replaceChildren(
      el("p", { class: "nota-pie" }, `${htmls.length} HTML(s) actualmente en entregas/${t}/.`
        + (sinAbrir.length ? ` ${sinAbrir.length} .rar sin abrir todavía: se abren al revisar las entregas en Tareas.` : "")),
      htmls.length ? el("div", { class: "tabla-envoltura editor-envoltura" }, el("table", {},
        el("thead", {}, el("tr", {}, el("th", {}, "Archivo"))),
        el("tbody", {}, htmls.map((a) => el("tr", {}, el("td", {}, nombre(a.ruta))))))) : "");
  };
  tarea.addEventListener("input", dibujarListado);

  boton.addEventListener("click", async () => {
    const t = tarea.value.trim();
    if (!/^T\d{1,2}$/.test(t)) {
      resultado.replaceChildren(caja("aviso", "La tarea se escribe como T1, T2…"));
      return;
    }
    if (!ficheros.files.length) {
      resultado.replaceChildren(caja("aviso", "Elija primero los archivos."));
      return;
    }
    boton.disabled = true;
    try {
      await procesarEntregas(t, [...ficheros.files], resultado);
      ficheros.value = "";
      dibujarListado();
    } catch (e) {
      resultado.replaceChildren(caja("aviso", `No se pudieron procesar las entregas: ${e.message}`));
    } finally {
      boton.disabled = false;
    }
  });

  dibujarListado();
  return [
    el("p", {}, "El .zip de U-Cursos tal como viene, o los .html sueltos."),
    el("datalist", { id: "tareas-conocidas" }, conocidas.map((t) => el("option", { value: t }))),
    el("div", { class: "fila-campos" },
      el("label", { class: "campo" }, "Tarea", tarea),
      el("label", { class: "campo" }, "Entregas (.zip, .html o .rar)", ficheros),
      boton),
    el("p", { class: "nota-pie" }, "Una entrega que ya está no se reemplaza."),
    resultado,
    listado,
  ];
}

// ---------------------------------------------------------------- feedback y prompts

function vistaFeedback() {
  const csvs = archivos.map((a) => a.ruta)
    .filter((r) => r.startsWith(RUTAS.salidas) && /^feedback_[^/]+\.csv$/.test(r.slice(RUTAS.salidas.length)))
    .sort();
  if (!csvs.length) {
    return [caja("info", "Sin registros. Se crean al generar las preguntas de una tarea.")];
  }
  const destino = el("div");
  const sel = el("select", {}, csvs.map((r) => el("option", { value: r }, nombre(r))));
  sel.addEventListener("change", () => destino.replaceChildren(tablaCsv(sel.value)));
  destino.replaceChildren(tablaCsv(csvs[0]));
  return [
    el("label", { class: "campo" }, "Tarea", sel),
    destino,
  ];
}

// ---------------------------------------------------------------- versiones anteriores de un prompt

// En el diff, de un tramo largo de líneas iguales se ven solo las que rodean
// cada cambio; el resto se abre con un botón.
const CONTEXTO_DIFF = 3;
const lineasTexto = (n) => `${n} ${n === 1 ? "línea" : "líneas"}`;

/** Lo que cambia en `version` respecto de `vigente`, con + y − además del color. */
function vistaDiff(vigente, version) {
  const { bloques, aviso } = diffLineas(vigente, version);
  const { agregadas, quitadas } = contarCambios(bloques);
  if (!agregadas && !quitadas) {
    return caja("info", "Igual a la vigente, salvo espacios o saltos en los bordes.");
  }
  const linea = (tipo, texto) => el("div", { class: `linea-diff ${tipo}` },
    el("span", { class: "signo" }, tipo === "agrega" ? "+" : tipo === "quita" ? "−" : " "),
    el("span", { class: "texto-linea" }, texto));
  const iguales = (lineas, i) => {
    const antes = i === 0 ? 0 : CONTEXTO_DIFF; // al principio del texto no hace falta contexto previo
    const despues = i === bloques.length - 1 ? 0 : CONTEXTO_DIFF;
    if (lineas.length <= antes + despues + 1) return lineas.map((l) => linea("igual", l));
    const ocultas = lineas.slice(antes, lineas.length - despues);
    const abrir = el("button", { class: "enlace", type: "button" }, `Mostrar ${lineasTexto(ocultas.length)} sin cambios`);
    const hueco = el("div", { class: "linea-diff omitidas" }, abrir);
    abrir.addEventListener("click", () => {
      // Un fragmento y no replaceWith(...lista): con muchas líneas el spread revienta la pila.
      const frag = document.createDocumentFragment();
      for (const l of ocultas) frag.append(linea("igual", l));
      hueco.replaceWith(frag);
    });
    return [...lineas.slice(0, antes).map((l) => linea("igual", l)), hueco,
      ...lineas.slice(lineas.length - despues).map((l) => linea("igual", l))];
  };
  return el("div", { class: "diff" },
    el("p", { class: "leyenda-diff" },
      agregadas ? el("span", { class: "linea-diff agrega" }, `+ ${lineasTexto(agregadas)} solo en esta versión`) : null,
      quitadas ? el("span", { class: "linea-diff quita" }, `− ${lineasTexto(quitadas)} solo en la vigente`) : null),
    aviso ? caja("aviso", aviso) : null,
    el("div", { class: "lineas-diff" }, bloques.map((b, i) => (b.tipo === "igual" ? iguales(b.lineas, i)
      : b.lineas.map((l) => linea(b.tipo, l))))));
}

/**
 * Una versión guardada: plegada, su huella y dónde se usó; abierta, el texto
 * de solo lectura, el diff con la vigente, copiarla y cargarla en el editor.
 */
function filaVersion(v, { uso, conUsos, esVigente, guardado, cargar }) {
  const cuerpo = el("div", { class: "contenido" });
  const d = el("details", { class: "version-prompt" },
    el("summary", {}, el("span", { class: "huella" }, `Versión ${v.huella}`), conUsos ? ` · ${textoUsos(uso)}` : "",
      esVigente ? el("strong", { class: "marca-vigente" }, " (la vigente)") : null),
    cuerpo);
  let cargada = null;
  d.addEventListener("toggle", () => {
    if (!d.open || cargada) return;
    cuerpo.replaceChildren(el("p", { class: "cargando" }, "Cargando…"));
    cargada = leerTexto(v.ruta).then((texto) => {
      const mensaje = el("div");
      const diff = el("div");
      const verDiff = el("button", { class: "secundario", type: "button", "aria-expanded": "false" },
        "Qué cambia respecto de la vigente");
      verDiff.addEventListener("click", () => {
        const abrir = !diff.childElementCount;
        // Contra lo guardado ahora: si se guardó otra cosa desde que se abrió, cuenta esa.
        diff.replaceChildren(...(abrir ? [vistaDiff(guardado(), texto)] : []));
        verDiff.textContent = abrir ? "Ocultar los cambios" : "Qué cambia respecto de la vigente";
        verDiff.setAttribute("aria-expanded", String(abrir));
      });
      const copiar = el("button", { class: "secundario", type: "button" }, "Copiar");
      copiar.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(texto);
          mensaje.replaceChildren(caja("exito", "Copiado."));
        } catch {
          // Sin permiso para el portapapeles (o una página sin https).
          mensaje.replaceChildren(caja("aviso", "El navegador no dejó copiar: seleccione el texto y cópielo manualmente."));
        }
      });
      const usar = el("button", { class: "secundario", type: "button" }, "Cargar en el editor");
      usar.addEventListener("click", async () => { if (await descartarCambios()) cargar(texto, v.huella); });
      const fecha = (t) => fechaCorta(new Date(t));
      const cuando = !uso?.primero ? "" : uso.primero === uso.ultimo ? `, el ${fecha(uso.primero)}`
        : `, del ${fecha(uso.primero)} al ${fecha(uso.ultimo)}`;
      cuerpo.replaceChildren(...[
        uso?.eventos ? el("p", { class: "nota-pie" }, `Aparece en ${uso.eventos} ${uso.eventos === 1 ? "registro" : "registros"} `
          + `del log${cuando}.`) : null,
        el("pre", { class: "texto-version", tabindex: "0", "aria-label": `Texto de la versión ${v.huella}` }, texto),
        el("div", { class: "acciones" }, esVigente ? null : verDiff, copiar, esVigente ? null : usar),
        mensaje,
        diff].filter(Boolean));
    }).catch((e) => {
      cargada = null; // al volver a abrirla se intenta de nuevo
      cuerpo.replaceChildren(caja("aviso", `No se pudo leer esta versión: ${e.message}`));
    });
  });
  return d;
}

/**
 * "Versiones anteriores (N)" debajo del editor: el archivo de las versiones
 * de este prompt que corrigieron de verdad. El log y los textos se leen recién
 * al abrirla. `guardado()` es el texto guardado ahora (la vigente) y
 * `cargar(texto, huella)` lo pone en el editor como cambio sin guardar.
 */
function versionesAnteriores(ruta, versiones, { guardado, cargar }) {
  const lista = el("div", { class: "lista-versiones" }, el("p", { class: "cargando" }, "Cargando…"));
  const nodo = el("details", { class: "versiones-prompt" },
    el("summary", {}, `Versiones anteriores (${versiones.length})`),
    el("div", { class: "contenido" },
      el("p", { class: "nota-pie" }, "Para volver a una versión, cárguela en el editor y guarde."),
      lista));
  let usos = null; // { huella: uso }, o null si el log no se pudo leer
  let leido = null;

  async function dibujar() {
    let vigente = null;
    try { vigente = await huella(guardado()); } catch { /* sin crypto.subtle: ninguna se marca */ }
    const orden = ordenarVersiones(versiones, usos || {});
    lista.replaceChildren(...[
      usos ? null : caja("aviso", "No se pudo leer el registro de envíos: las versiones aparecen sin fechas de uso."),
      vigente && !versiones.some((v) => v.huella === vigente) ? el("p", { class: "nota-pie" },
        "El texto guardado todavía no se usó para corregir.") : null,
      ...orden.map((v) => filaVersion(v, { uso: usos?.[v.huella], conUsos: Boolean(usos), esVigente: v.huella === vigente,
        guardado, cargar }))].filter(Boolean));
  }

  nodo.addEventListener("toggle", () => {
    if (!nodo.open || leido) return;
    // Sin log todavía no hubo envíos: ninguna tiene usos, pero no es un error.
    const log = existe("log_envios.csv") ? leerTexto("log_envios.csv").then(filasDelLog) : Promise.resolve([]);
    leido = log.then((filas) => { usos = usosPorHuella(ruta, filas); }, () => { usos = null; }).then(dibujar);
  });
  // Al guardar cambia cuál es la vigente.
  return { nodo, alGuardar: () => { if (leido) leido = leido.then(dibujar); } };
}

function editorPrompt(ruta) {
  const info = PROMPTS[ruta];
  const contenedor = el("div", {}, el("p", { class: "cargando" }, "Cargando…"));
  leerTexto(ruta).then((texto) => {
    const area = el("textarea", { class: "prompt", spellcheck: "false" });
    area.value = texto;
    const mensaje = el("div");
    const guardar = el("button", { class: "primario", type: "button", disabled: true }, "Guardar cambios");
    const estadoTexto = el("span", { class: "estado-guardado" }, "Sin cambios");
    area.addEventListener("input", () => {
      sinGuardar = area.value !== texto;
      guardar.disabled = !sinGuardar;
      estadoTexto.textContent = sinGuardar ? "Cambios sin guardar" : "Sin cambios";
      estadoTexto.classList.toggle("pendiente", sinGuardar);
      mensaje.replaceChildren();
    });
    guardar.addEventListener("click", async () => {
      const problemas = problemasDePrompt(info, area.value);
      if (problemas.length && !await confirmar(`${problemas.join("\n\n")}\n\n¿Guardar de todos modos?`, "Guardar de todos modos")) return;
      guardar.disabled = true;
      try {
        await guardarArchivo(ruta, area.value, "text/markdown; charset=utf-8",
          `Editó «${info?.titulo || nombre(ruta)}»`);
        texto = area.value;
        sinGuardar = false;
        estadoTexto.textContent = "Sin cambios";
        estadoTexto.classList.remove("pendiente");
        mensaje.replaceChildren(caja("exito", "Guardado. Vale desde el próximo envío o corrección."));
        historial?.alGuardar();
      } catch (e) {
        guardar.disabled = false;
        mensaje.replaceChildren(caja("aviso", `No se pudo guardar: ${e.message}`));
      }
    });
    // Las variables se insertan donde está el cursor.
    const insertar = (v) => {
      const [a, b] = [area.selectionStart, area.selectionEnd];
      area.setRangeText(v, a, b, "end");
      area.focus();
      area.dispatchEvent(new Event("input"));
    };
    // Las versiones que ya corrigieron, si hay alguna. Cargar una deja su texto
    // como cambio sin guardar: se guarda con el mismo botón de siempre.
    const versiones = versionesDe(ruta, archivos);
    const historial = versiones.length ? versionesAnteriores(ruta, versiones, {
      guardado: () => texto,
      cargar: (otro, h) => {
        area.value = otro;
        area.dispatchEvent(new Event("input"));
        // Puede coincidir con lo guardado si solo difiere en espacios al principio o al final (la huella los ignora).
        mensaje.replaceChildren(area.value !== texto
          ? caja("info", `Se cargó la versión ${h}. Guarde para usarla.`)
          : caja("info", "Es el mismo texto que está guardado ahora."));
        area.scrollIntoView({ behavior: "smooth", block: "center" });
      },
    }) : null;
    // replaceChildren, a diferencia de el(), escribe "null" si recibe null: se filtran.
    contenedor.replaceChildren(...[
      info?.uso ? el("p", {}, info.uso) : null,
      info?.variables?.length ? el("div", { class: "variables" },
        el("span", { class: "tenue" }, "Variables:"),
        info.variables.map((v) => el("button", { class: "chip", type: "button", onclick: () => insertar(v) }, v))) : null,
      info?.obligatorias ? el("p", { class: "nota-pie" }, `Tiene que conservar `
        + `${(typeof info.obligatorias === "function" ? info.obligatorias(texto) : info.obligatorias)
          .map((o) => `«${o}»`).join(" y ")}: de ahí se lee la nota.`) : null,
      info?.formato ? el("p", { class: "nota-pie" }, "Una llave literal se escribe doble: {{ o }}.") : null,
      area,
      el("div", { class: "barra-guardar" }, estadoTexto, el("span", { class: "espacio" }), guardar),
      mensaje,
      historial?.nodo].filter(Boolean));
  }).catch((e) => contenedor.replaceChildren(caja("aviso", `No se pudo leer ${nombre(ruta)}: ${e.message}`)));
  return contenedor;
}

// ---------------------------------------------------------------- contexto del curso

const CARPETA_CONTEXTO = "tareas/data/clases/";
const EXT_CONTEXTO = /\.(html|md|txt|r|py)$/i;

/**
 * El material del curso que el modelo recibe como contexto al generar las
 * preguntas de tareas: clases renderizadas, apuntes, código. Sirve para
 * cualquier curso, no solo uno con R.
 */
function vistaContexto() {
  const lista = archivos.filter((a) => a.ruta.startsWith(CARPETA_CONTEXTO) && EXT_CONTEXTO.test(a.ruta))
    .sort((a, b) => a.ruta.localeCompare(b.ruta));
  const mensaje = el("div");
  const ficheros = el("input", { type: "file", multiple: true, accept: ".html,.md,.txt,.R,.py" });
  const subir = el("button", { class: "primario", type: "button" }, "Subir");

  subir.addEventListener("click", async () => {
    const elegidos = [...ficheros.files];
    if (!elegidos.length) { mensaje.replaceChildren(caja("aviso", "Elija primero los archivos.")); return; }
    const malos = elegidos.filter((f) => !EXT_CONTEXTO.test(f.name));
    if (malos.length) {
      mensaje.replaceChildren(caja("aviso", `Formato no admitido: ${malos.map((f) => f.name).join(", ")}. `
        + "Se aceptan .html, .md, .txt, .R y .py."));
      return;
    }
    const reemplazos = elegidos.filter((f) => existe(CARPETA_CONTEXTO + nombreContexto(f.name)));
    if (reemplazos.length && !await confirmar(`Ya existen y se van a reemplazar: ${reemplazos.map((f) => f.name).join(", ")}.`
      + "\nLa versión anterior queda en el historial. ¿Seguir?", "Reemplazar")) return;
    subir.disabled = true;
    const listos = [];
    try {
      for (const f of elegidos) {
        mensaje.replaceChildren(caja("info", `Subiendo ${f.name}…`));
        const rutaNueva = CARPETA_CONTEXTO + nombreContexto(f.name);
        await guardarArchivo(rutaNueva, await f.arrayBuffer(), f.type || "application/octet-stream",
          `${existe(rutaNueva) ? "Reemplazó" : "Subió"} material del curso: ${f.name}`);
        listos.push(f.name);
      }
      dibujar();
    } catch (e) {
      mensaje.replaceChildren(caja("aviso", `Subí ${listos.length}; falló ${elegidos[listos.length]?.name}: ${e.message}`));
    } finally {
      subir.disabled = false;
    }
  });

  const borrar = async (ruta) => {
    if (!await confirmar(`¿Borrar ${nombre(ruta)} del contexto? Queda una copia en el historial.`, "Borrar", "peligro")) return;
    try {
      await api(urlArchivo(ruta), { method: "DELETE", headers: conDetalle(`Borró material del curso: ${nombre(ruta)}`) });
      archivos = await api(`/api/archivos/${encodeURIComponent(semestre)}`);
      dibujar();
    } catch (e) {
      mensaje.replaceChildren(caja("aviso", `No se pudo eliminar: ${e.message}`));
    }
  };

  return [
    el("p", {}, "Material opcional que la IA lee al generar las preguntas de tareas (.html, .md, .txt, .R o .py)."),
    el("div", { class: "fila-campos" }, el("label", { class: "campo" }, "Archivos", ficheros), subir),
    el("p", { class: "nota-pie" }, "Un archivo con el mismo nombre reemplaza al anterior. Hasta 40 mil caracteres "
      + "por archivo."),
    mensaje,
    lista.length ? el("div", { class: "tabla-envoltura" }, el("table", {},
      el("thead", {}, el("tr", {}, ["Archivo", "Tamaño", "Subido", ""].map((c) => el("th", {}, c)))),
      el("tbody", {}, lista.map((a) => el("tr", {},
        el("td", {}, nombre(a.ruta)),
        el("td", {}, tamano(a.bytes)),
        el("td", {}, a.subido ? new Date(a.subido).toLocaleString("es-CL", { dateStyle: "short", timeStyle: "short" }) : ""),
        el("td", {}, el("button", { class: "enlace", type: "button", onclick: () => borrar(a.ruta) }, "Borrar"))))))) : null,
  ];
}

// El Worker acepta casi cualquier nombre, pero sin \ : * ? " < > | ni "..".
function nombreContexto(n) {
  return n.replace(/[\\:*?"<>|]/g, "_").replace(/\.{2,}/g, ".");
}

// ---------------------------------------------------------------- historial

const tamano = (b) => (b == null ? "—" : b < 1024 ? `${b} B`
  : b < 1048576 ? `${(b / 1024).toFixed(1)} KB` : `${(b / 1048576).toFixed(1)} MB`);

/** Quién cambió qué archivo y cuándo, con la versión que había antes para bajarla. */
function vistaHistorial() {
  const destino = el("div", {}, el("p", { class: "cargando" }, "Cargando…"));
  const filtro = el("select", {}, el("option", { value: "" }, "Todos los archivos"));
  const dibujarTabla = (ediciones) => {
    const lista = filtro.value ? ediciones.filter((e) => e.ruta === filtro.value) : ediciones;
    destino.replaceChildren(lista.length ? el("div", { class: "tabla-envoltura editor-envoltura" }, el("table", {},
      el("thead", {}, el("tr", {}, ["Cuándo", "Qué", "Archivo", "Quién", "Antes", "Después", ""]
        .map((c) => el("th", {}, c)))),
      el("tbody", {}, lista.map((e) => el("tr", {},
        el("td", {}, new Date(e.cuando).toLocaleString("es-CL", { dateStyle: "short", timeStyle: "short" })),
        el("td", {}, textoEdicion(e) || el("span", { class: "tenue" }, "—")),
        el("td", {}, el("code", {}, e.ruta)),
        el("td", {}, e.quien),
        el("td", {}, tamano(e.bytes_antes)),
        el("td", {}, tamano(e.bytes_despues)),
        el("td", {}, e.hay_anterior
          ? el("a", { class: "descarga", href: `/api/version/${e.id}` }, "Bajar versión anterior")
          : el("span", { class: "tenue" }, e.ruta.includes("/") || e.ruta.includes(".") ? "archivo nuevo" : ""))))))) : caja("info", "Sin ediciones registradas."));
  };
  api(`/api/historial/${encodeURIComponent(semestre)}`).then((ediciones) => {
    const rutas = [...new Set(ediciones.map((e) => e.ruta))].sort();
    filtro.append(...rutas.map((r) => el("option", { value: r }, r)));
    filtro.addEventListener("change", () => dibujarTabla(ediciones));
    dibujarTabla(ediciones);
  }).catch((e) => destino.replaceChildren(caja("aviso", `No se pudo leer el historial: ${e.message}`)));
  return [
    el("label", { class: "campo" }, "Archivo", filtro),
    destino,
  ];
}

// Qué prompt se está viendo, entre redibujos de la página.
let promptElegido = null;

function vistaPrompts() {
  const grupos = [["Tests", "tests_semanales/prompts/"], ["Tareas", "tareas/prompts/"]]
    .map(([proyecto, carpeta]) => [proyecto, archivos.map((a) => a.ruta)
      .filter((r) => r.startsWith(carpeta) && /^[A-Za-z0-9_-]+\.md$/.test(r.slice(carpeta.length))).sort()])
    .filter(([, mds]) => mds.length);
  const todas = grupos.flatMap(([, mds]) => mds);
  if (!todas.length) return [caja("info", "Este semestre no tiene prompts.")];
  // Sin elegir, el que más se revisa: cómo corrige la IA.
  if (!todas.includes(promptElegido)) {
    promptElegido = todas.find((r) => r.endsWith("/evaluar_respuesta.md")) ?? todas[0];
  }

  const destino = el("div", {}, editorPrompt(promptElegido));
  // Un solo selector, con el nombre de lo que hace cada prompt y su archivo entre paréntesis.
  const sel = el("select", { class: "selector-prompt" }, grupos.map(([proyecto, mds]) => el("optgroup", { label: proyecto },
    mds.map((r) => el("option", { value: r, selected: r === promptElegido },
      PROMPTS[r] ? `${PROMPTS[r].titulo} (${nombre(r)})` : nombre(r))))));
  sel.addEventListener("change", async () => {
    if (!await descartarCambios()) { sel.value = promptElegido; return; }
    promptElegido = sel.value;
    destino.replaceChildren(editorPrompt(sel.value));
  });
  return [
    el("label", { class: "campo" }, "Prompt", sel),
    destino,
  ];
}

// ---------------------------------------------------------------- parámetros

const valor = (k) => parametros[k]?.valor ?? DEFECTO[k];

function quienCambio(claves) {
  const ultimos = claves.map((k) => parametros[k]).filter(Boolean)
    .sort((a, b) => b.actualizado.localeCompare(a.actualizado));
  if (!ultimos.length) return el("p", { class: "guardado-por" }, "Valores por defecto.");
  const u = ultimos[0];
  const cuando = new Date(u.actualizado).toLocaleString("es-CL", { dateStyle: "short", timeStyle: "short" });
  return el("p", { class: "guardado-por" }, `Último cambio: ${u.por}, ${cuando}`);
}

// Secciones de parámetros con cambios sin guardar; sinGuardar es verdadero si hay alguna.
const parametrosSinGuardar = new Set();

/**
 * Una sección con sus campos y su propio botón Guardar, como los st.form.
 * Avisa en la sección misma si hay cambios sin guardar, y los suma al aviso
 * de la página para que cambiar de pestaña no los pierda en silencio.
 */
function formulario(titulo, texto, campos, leer, exito, alGuardar) {
  const mensaje = el("div");
  const claves = Object.keys(leer());
  const pie = el("div", {}, quienCambio(claves));
  const boton = el("button", { class: "primario", type: "button", disabled: true }, "Guardar");
  const estado = el("span", { class: "estado-guardado" }, "Sin cambios");
  let guardado = JSON.stringify(leer());
  const revisar = () => {
    const hay = JSON.stringify(leer()) !== guardado;
    if (hay) parametrosSinGuardar.add(titulo); else parametrosSinGuardar.delete(titulo);
    sinGuardar = parametrosSinGuardar.size > 0;
    // Con un campo inválido, Guardar sigue activo: al pulsarlo dice qué corregir.
    const malo = [...seccion.querySelectorAll("input")].find((i) => !i.checkValidity());
    const invalido = Boolean(malo);
    estado.textContent = !invalido ? (hay ? "Cambios sin guardar" : "Sin cambios")
      : malo.validity.customError ? malo.validationMessage : "Hay un valor fuera de rango";
    estado.classList.toggle("pendiente", hay || invalido);
    boton.disabled = !hay && !invalido;
  };
  boton.addEventListener("click", async () => {
    // Un valor fuera de rango se dice junto al campo, en vez de guardarse ajustado en silencio.
    const malo = [...seccion.querySelectorAll("input")].find((i) => !i.checkValidity());
    if (malo) { malo.reportValidity(); return; }
    const datos = leer();
    boton.disabled = true;
    try {
      await api("/api/parametros", {
        method: "PUT", headers: { "content-type": "application/json" }, body: JSON.stringify(datos),
      });
      parametros = Object.fromEntries((await api("/api/parametros")).map((p) => [p.clave, p]));
      guardado = JSON.stringify(datos);
      mensaje.replaceChildren(caja("exito", exito));
      pie.replaceChildren(quienCambio(claves));
      alGuardar?.();
    } catch (e) {
      mensaje.replaceChildren(caja("aviso", `No se pudo guardar: ${e.message}`));
    } finally {
      revisar();
    }
  });
  const seccion = el("fieldset", { class: "seccion" }, el("legend", {}, titulo),
    texto ? el("p", { class: "nota-pie" }, texto) : null,
    el("div", { class: "fila-campos" }, campos),
    el("div", { class: "acciones" }, boton, estado),
    mensaje, pie);
  seccion.addEventListener("input", revisar);
  seccion.addEventListener("change", revisar);
  return seccion;
}

/** Un campo con su explicación debajo, a la vista (en celular no hay "pasar el mouse"). */
function campoExplicado(etiqueta, control, explicacion) {
  return el("label", { class: "campo campo-explicado" }, etiqueta, control,
    el("span", { class: "explicacion" }, explicacion));
}

function numero(atributos) {
  return el("input", { type: "number", ...atributos });
}

/**
 * Los precios de la API por modelo, para mostrar cuánto cuesta cada trabajo.
 * Una fila por modelo conocido, más las que se agreguen; las vacías no se guardan. Devuelve [tabla, leer].
 */
function camposPrecios() {
  const actuales = leerPrecios(valor("PRECIOS_API"));
  const modelos = [...new Set([valor("MODELO"), ...Object.keys(actuales), ...MODELOS_CONOCIDOS])];
  const nuevaFila = (m) => {
    // step "any": hay precios de cuatro decimales (0.0375) y con step 0.001 el navegador no deja guardarlos.
    // La caché es opcional: vacía, se cobra como entrada.
    const [entrada, salida, cache] = [0, 1, 2].map((i) => actuales[m]?.[i] ?? "").map((x) => el("input", {
      type: "number", min: "0", step: "any", value: x === "" ? "" : String(x), "aria-label": m }));
    // Una fila a medias no se guarda: se avisa en vez de descartarla callada.
    const revisarFila = () => {
      const medias = (entrada.value === "") !== (salida.value === "")
        || (cache.value !== "" && (entrada.value === "" || salida.value === ""));
      for (const x of [entrada, salida]) {
        x.setCustomValidity(medias && x.value === "" ? `Complete Entrada y Salida de ${m}, o deje la fila vacía.` : "");
      }
    };
    for (const x of [entrada, salida, cache]) x.addEventListener("input", revisarFila);
    // Debajo de la fila, lo que sugiere «Traer precios». Oculta hasta entonces.
    const nota = el("td", { colspan: "4" });
    const filaNota = el("tr", { class: "nota-precio", hidden: true }, nota);
    return { m, entrada, salida, cache, nota, filaNota };
  };
  const filas = modelos.map(nuevaFila);
  const enTabla = (f) => [el("tr", {}, el("td", {}, el("code", {}, f.m)), el("td", {}, f.entrada),
    el("td", {}, f.salida), el("td", {}, f.cache)), f.filaNota];
  const cuerpo = el("tbody", {}, filas.map(enTabla));
  const tabla = el("div", { class: "tabla-envoltura precios" }, el("table", {},
    el("thead", {}, el("tr", {}, ["Modelo", "Entrada", "Salida", "En caché"].map((c) => el("th", {}, c)))), cuerpo));
  // Sin caché se guardan dos valores, como antes; con ella, tres.
  const leer = () => ({ PRECIOS_API: JSON.stringify(Object.fromEntries(filas
    .filter((f) => f.entrada.value !== "" && f.salida.value !== "")
    .map((f) => [f.m, [f.entrada.value, f.salida.value, ...(f.cache.value !== "" ? [f.cache.value] : [])].map(Number)]))) });
  const agregar = (m) => {
    const f = nuevaFila(m);
    filas.push(f);
    cuerpo.append(...enTabla(f));
    return f;
  };
  return [el("div", { class: "campos-precios" }, botonTraerPrecios(filas), tabla, agregarModelo(filas, agregar)), leer];
}

/**
 * Una fila para un modelo que no está en la tabla (al cambiar de proveedor, o
 * uno que Inicio dice que falta). Vacía no se guarda, como las demás.
 */
function agregarModelo(filas, agregar) {
  const nombre = el("input", { type: "text", list: "modelos", size: 22, "aria-label": "Modelo para agregar",
    placeholder: "otro modelo" });
  const boton = el("button", { class: "secundario", type: "button" }, "Agregar fila");
  const mensaje = el("span", { class: "nota-pie" });
  const sumar = () => {
    const m = nombre.value.trim();
    if (!NOMBRE_MODELO.test(m)) {
      mensaje.textContent = "Ese nombre no sirve: de 2 a 60 letras, números, punto, guion, dos puntos o barra.";
      nombre.focus();
      return;
    }
    mensaje.textContent = "";
    nombre.value = "";
    (filas.find((f) => f.m === m) || agregar(m)).entrada.focus();
  };
  boton.addEventListener("click", sumar);
  nombre.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); sumar(); } });
  return el("div", { class: "acciones" }, nombre, boton, mensaje);
}

/** Escribe en una celda como si lo hubiera tecleado: así el formulario ve el cambio. */
function escribir(input, texto) {
  input.value = texto;
  input.dispatchEvent(new Event("input", { bubbles: true }));
}

/**
 * «Traer precios»: pide al sitio los de cada modelo de la tabla y llena solo
 * las celdas vacías (public/precios.js decide fila por fila). No guarda nada.
 */
function botonTraerPrecios(filas) {
  const boton = el("button", { class: "secundario", type: "button" }, "Obtener precios");
  const mensaje = el("div");
  boton.addEventListener("click", async () => {
    boton.disabled = true;
    boton.textContent = "Buscando…";
    // Lo de una consulta anterior se borra: si esta falla, no queda a la vista como si fuera nuevo.
    for (const f of filas) f.filaNota.hidden = true;
    mensaje.replaceChildren();
    try {
      const r = await api(`/api/precios-sugeridos?modelos=${encodeURIComponent(filas.map((f) => f.m).join(","))}`);
      // Lo guardado se lee ahora: después de un Guardar la vista no se rearma.
      const guardados = leerPrecios(valor("PRECIOS_API"));
      const decisiones = filas.map((f) => mostrarSugerencia(f, guardados[f.m], r.modelos?.[f.m] ?? null,
        r.dudas?.[f.m] ?? null));
      mensaje.replaceChildren(el("div", { class: "info" }, origenDeLosPrecios(r), " ", resumenDecisiones(decisiones)),
        ...(r.avisos || []).map((a) => caja("aviso", a)));
    } catch (e) {
      mensaje.replaceChildren(caja("aviso", `No se pudieron obtener los precios: ${e.message} La tabla quedó como estaba.`));
    } finally {
      boton.disabled = false;
      boton.textContent = "Obtener precios";
      // Al deshabilitarlo el foco se fue al body: vuelve para quien usa el teclado.
      boton.focus();
    }
  });
  return el("div", {}, el("div", { class: "acciones" }, boton,
    el("span", { class: "nota-pie" }, "Los busca en listas públicas; revíselos antes de guardar.")), mensaje);
}

/** "Según genai-prices, consultado el 02-11-2026." con el enlace a cada fuente. */
function origenDeLosPrecios(r) {
  const fuentes = r.fuentes || [];
  if (!fuentes.length) return "Ninguna fuente respondió.";
  const enlaces = fuentes.map((f) => {
    const href = enlaceSeguro(f.enlace);
    return href ? el("a", { href, target: "_blank", rel: "noopener" }, f.nombre) : f.nombre;
  });
  const unidos = enlaces.flatMap((x, i) => (i === 0 ? [x] : [i === enlaces.length - 1 ? " y " : ", ", x]));
  return el("span", {}, "Según ", unidos, `, consultado el ${fechaConsulta(fuentes[0].consultado)}.`);
}

/** La sugerencia de una fila, debajo de ella. Devuelve lo que se decidió. */
function mostrarSugerencia(f, guardado, sugerido, duda) {
  const d = decidirFila({ entrada: f.entrada.value, salida: f.salida.value, cache: f.cache.value }, guardado, sugerido,
    duda);
  f.filaNota.hidden = false;
  if (d.accion === "sin-dato" || d.accion === "ambiguo") {
    f.nota.replaceChildren(d.accion === "ambiguo" ? "La fuente trae varios precios (ver aviso de arriba): queda como está."
      : "La fuente no trae este modelo: queda como está.");
    return d;
  }
  if (d.accion === "llenar") {
    if (f.entrada.value === "") escribir(f.entrada, d.entrada);
    if (f.salida.value === "") escribir(f.salida, d.salida);
    if (f.cache.value === "" && d.cache) escribir(f.cache, d.cache);
  }
  const href = enlaceSeguro(sugerido.enlace);
  const origen = href ? el("a", { href, target: "_blank", rel: "noopener" }, textoOrigen(sugerido)) : textoOrigen(sugerido);
  const usar = el("button", { class: "enlace", type: "button" }, "Usar");
  usar.addEventListener("click", () => {
    escribir(f.entrada, comoCelda(sugerido.entrada));
    escribir(f.salida, comoCelda(sugerido.salida));
    // Sin caché en la fuente, la celda se vacía (se cobra como entrada, como
    // dice elegir()): la de la tarifa anterior no corresponde a la nueva.
    if (typeof sugerido.cache === "number" && Number.isFinite(sugerido.cache)) escribir(f.cache, comoCelda(sugerido.cache));
    else if (f.cache.value !== "") escribir(f.cache, "");
    // El botón desaparece: el foco pasa a la fila en vez de caer al body.
    f.entrada.focus();
    usar.replaceWith(el("span", {}, "usado"));
  });
  const que = { llenar: "Sugerido", igual: "Coincide con", distinta: "Sugerido" }[d.accion];
  // Por el(): replaceChildren escribiría "null" y las listas como texto.
  f.nota.replaceChildren(el("span", {},
    d.accion === "igual" ? `${que} ` : `${que}: ${textoPrecio(sugerido)} · `, origen,
    d.accion === "distinta" ? [" · ", usar] : null,
    d.revisar ? el("span", { class: "revisar" }, ` ⚠ ${d.revisar}`) : null));
  return d;
}

// Los parámetros (tabla `parametros` de D1) valen para todos los semestres y
// van con su tema: Módulos activos, el remitente y los grupos en General
// (#datos/parametros, la dirección de siempre); el modelo, la tutoría y los
// precios en IA › Modelo y tutoría; la escala de Tareas en Tareas › Escala y
// tolerancias. Cada sección dice que vale para todos los semestres.
const entre = (input, min, max) => Math.min(max, Math.max(min, Number(input.value)));

/** Configuración › Todos los semestres › General: módulos activos, remitente, grupos y credenciales. */
function vistaGeneral() {
  const grupos = el("input", { type: "checkbox", checked: valor("GRUPO_CONTROL_TRATAMIENTO") === "true" });
  const semilla = numero({ min: "0", max: "99999", step: "1", value: valor("GRUPO_SEED") });
  // Lo mismo que acepta el Worker: va en el encabezado From. Los bordes se recortan al guardar.
  const remitente = el("input", { type: "text", value: valor("NOMBRE_REMITENTE"), size: 32, maxlength: "80",
    pattern: '[^<>"]*', placeholder: "Coordinación del curso", title: "Hasta 80 caracteres, sin < > ni comillas" });
  const [modulos, leerModulos_] = camposModulos();

  const seccionGrupos = formulario("Grupos", "Cada alumno recibe la versión de la pregunta de su grupo. Cuántos grupos "
    + "hay y cómo se llaman se elige en cada semestre, aquí abajo.", [
    el("label", { class: "campo interruptor" }, grupos, "Repartir a los alumnos en grupos"),
    campoExplicado("Semilla del sorteo", semilla, "Solo afecta a quienes aún no tienen grupo."),
  ], () => ({
    GRUPO_CONTROL_TRATAMIENTO: grupos.checked ? "true" : "false",
    GRUPO_SEED: String(Math.round(entre(semilla, 0, 99999))),
  }), "Guardado.", () => avisarGrupos());
  // Un interruptor encendido se ve aunque su módulo esté apagado, para poder
  // apagarlo (seccionesParametros). Al apagarlo la sección sigue a la vista
  // hasta volver a la pestaña.
  const avisoGrupos = el("p", { class: "nota-pie" },
    "El experimento con grupos está desactivado, pero el reparto en grupos sigue activo.");
  seccionGrupos.insertBefore(avisoGrupos, seccionGrupos.querySelector(".fila-campos"));
  const avisarGrupos = () => {
    avisoGrupos.hidden = seMuestra(activosAhora(), "experimento") || valor("GRUPO_CONTROL_TRATAMIENTO") === "false";
  };
  // La lista del semestre va con la sección de los grupos: se ve y se oculta con ella.
  const gruposSemestre = seccionGruposSemestre();
  const ajustarGrupos = () => {
    const ver = seccionesParametros(activosAhora(), valor).grupos;
    seccionGrupos.hidden = !ver;
    gruposSemestre.hidden = !ver;
    avisarGrupos();
  };
  ajustarGrupos();
  return [
    el("p", { class: "nota-pie" }, "Valen para todos los semestres, desde el próximo trabajo."),
    formulario("Módulos activos", "Los módulos desactivados se ocultan del menú y de las pestañas. No se elimina ningún dato.",
      [modulos], leerModulos_,
    "Guardado. El menú y las pestañas ya muestran solo lo activo.", () => {
      mostrarSegunModulos(activosAhora());
      const nueva = pestanasDatos();
      barraDatos?.replaceWith(nueva);
      barraDatos = nueva;
      ajustarGrupos();
    }),
    formulario("Remitente de los correos", "El nombre que ve el alumno en los correos. La dirección no cambia.", [
      campoExplicado("Nombre del remitente", remitente, "Por ejemplo, «Coordinación IN5162». Vacío: solo la dirección."),
    ], () => ({ NOMBRE_REMITENTE: remitente.value.trim() }), "Guardado."),
    seccionGrupos,
    gruposSemestre,
    el("details", { class: "para-admin" },
      el("summary", {}, "Credenciales"),
      el("div", { class: "contenido" },
        el("p", {}, "La clave de OpenAI y la contraseña del correo están en el motor (Secret Manager de Google "
          + "Cloud), fuera de esta página."),
        el("p", { class: "nota-pie" }, "Para cambiarlas, en Cloud Shell, en la carpeta del proyecto: "
          + "python3 instalar.py credenciales. Sin instalar.py: actualice el .env y ejecute motor/desplegar.ps1."))),
  ];
}

/** Configuración › IA › Modelo y tutoría: el modelo de la IA, la tutoría automática y los precios de la API. */
function vistaModelo() {
  const modelo = el("input", { type: "text", list: "modelos", value: valor("MODELO"), size: 18 });
  const temperatura = el("input", { type: "range", min: "0", max: "1", step: "0.05", value: valor("TEMPERATURA") });
  const tempTexto = el("span", {}, Number(valor("TEMPERATURA")).toFixed(2));
  temperatura.addEventListener("input", () => { tempTexto.textContent = Number(temperatura.value).toFixed(2); });
  const maxTokens = numero({ min: "500", max: "8000", step: "100", value: valor("MAX_TOKENS") });
  // Sin valor guardado está prendida (DEFECTO): solo "false" la apaga, igual que en el Worker.
  const tutoria = el("input", { type: "checkbox", checked: valor("TUTORIA_AUTOMATICA") !== "false" });
  // Horas en punto, como las valida el Worker (el cron corre cada hora). Lo que no
  // se entienda se muestra como las 18:00, que es lo que hace el Worker con ello.
  const horaGuardada = HORAS_TUTORIA.includes(valor("TUTORIA_HORA")) ? valor("TUTORIA_HORA") : DEFECTO.TUTORIA_HORA;
  const horaTutoria = el("select", { "aria-label": "Hora de la tutoría" },
    HORAS_TUTORIA.map((h) => el("option", { value: h, selected: h === horaGuardada }, h)));
  const [precios, leerPrecios_] = camposPrecios();
  // La tutoría responde dudas de Tests y de Tareas; encendida se ve siempre, para poder apagarla.
  const verTutoria = seccionesParametros(activosAhora(), valor).tutoria;
  return [
    el("p", { class: "nota-pie" }, verTutoria
      ? "Valen para todos los semestres, desde el próximo trabajo, salvo el límite de respuestas, que es del semestre elegido arriba."
      : "Valen para todos los semestres, desde el próximo trabajo."),
    el("datalist", { id: "modelos" }, MODELOS_CONOCIDOS.map((m) => el("option", { value: m }))),
    formulario("Modelo", null, [
      campoExplicado("Modelo", modelo, `Por defecto, ${DEFECTO.MODELO}.`),
      campoExplicado(el("span", {}, "Temperatura: ", tempTexto), temperatura,
        `Más baja, más pareja. Por defecto, ${DEFECTO.TEMPERATURA}.`),
      campoExplicado("Máximo de tokens por respuesta", maxTokens,
        `Auméntelo si el feedback llega cortado. Por defecto, ${DEFECTO.MAX_TOKENS}.`),
    ], () => ({
      MODELO: modelo.value.trim(),
      TEMPERATURA: String(Number(temperatura.value)),
      MAX_TOKENS: String(Math.round(entre(maxTokens, 500, 8000))),
    }), "Guardado."),
    verTutoria ? formulario("Tutoría automática", "Cada día, a la hora elegida (Santiago), responde por correo las dudas "
      + "de los alumnos sobre su corrección. Envía correos reales.", [
      el("label", { class: "campo interruptor" }, tutoria, "Responder dudas todos los días"),
      el("label", { class: "campo" }, "Hora", horaTutoria),
    ], () => ({ TUTORIA_AUTOMATICA: tutoria.checked ? "true" : "false", TUTORIA_HORA: horaTutoria.value }), "Guardado.")
      : null,
    // El límite de respuestas del semestre, con la tutoría.
    verTutoria ? seccionLimiteRespuestas() : null,
    formulario("Precios de la API", "US$ por millón de tokens, para mostrar cuánto costó cada trabajo. "
      + "«En caché» es la entrada reutilizada (cached input); vacía, se cobra como entrada.",
      [precios], leerPrecios_,
      "Guardado."),
  ];
}

/** Tareas › Escala y tolerancias, la escala: nota mínima y máxima de las tareas, para todos los semestres. */
function seccionEscalaTareas() {
  const notaMin = numero({ min: "1", max: "6.9", step: "0.1", value: Number(valor("NOTA_MIN")).toFixed(1) });
  const notaMax = numero({ min: "1.1", max: "10", step: "0.1", value: Number(valor("NOTA_MAX")).toFixed(1) });
  const tareaDef = el("input", { type: "text", value: valor("TAREA_DEFAULT"), size: 6, pattern: "T\\d{1,2}" });
  return formulario("Escala de las tareas", "Vale para todos los semestres. Es aparte de la escala de Tests.", [
    el("label", { class: "campo" }, "Nota mínima", notaMin),
    el("label", { class: "campo" }, "Nota máxima", notaMax),
    el("label", { class: "campo" }, "Tarea por defecto", tareaDef),
  ], () => ({
    NOTA_MIN: entre(notaMin, 1, 6.9).toFixed(1),
    NOTA_MAX: entre(notaMax, 1.1, 10).toFixed(1),
    TAREA_DEFAULT: tareaDef.value.trim(),
  }), "Guardado.");
}

/**
 * General › Grupos, la lista del semestre elegido: cuántos grupos hay y
 * cómo se llaman (configuracion.json, `grupos`; grupos.js). Los alumnos y las
 * preguntas van por el número del grupo (g3, «G3 P1»), así que el nombre se
 * cambia cuando se quiera. Se agregan y se quitan al final, y no se quita un
 * grupo con alumnos o con su versión de alguna pregunta. Un semestre sin la
 * lista (2026-2 y antes) sigue con Control y Tratamiento y no se convierte
 * desde aquí: su preguntas.csv y su alumnos.csv dicen esos nombres.
 */
function seccionGruposSemestre() {
  const cuerpo = el("div", {}, el("p", { class: "cargando" }, "Leyendo configuracion.json…"));
  const seccion = el("fieldset", { class: "seccion" },
    el("legend", {}, semestre ? `Grupos de ${semestre}` : "Grupos del semestre"), cuerpo);
  if (!semestre) {
    cuerpo.replaceChildren(el("p", { class: "nota-pie" }, "Elija un semestre arriba para ver sus grupos."));
    return seccion;
  }
  const textoSiExiste = (ruta) => (existe(ruta) ? leerTexto(ruta) : Promise.resolve(""));
  Promise.all([confDelSemestre(), textoSiExiste(RUTAS.alumnos), textoSiExiste(RUTAS.preguntas)])
    .then(([conf, textoAlumnos, textoPreguntas]) => {
      if (conf.ilegible) {
        cuerpo.replaceChildren(caja("aviso", "configuracion.json no se puede leer. Se arregla en Tests › Notas y "
          + "correo; mientras tanto el semestre usa Control y Tratamiento."));
        return;
      }
      if (esLegado(conf.grupos)) {
        cuerpo.replaceChildren(
          el("p", {}, `${semestre} usa los dos grupos de antes, Control y Tratamiento.`),
          el("p", { class: "nota-pie" }, "Los semestres nuevos traen su lista de grupos: ahí se elige cuántos son "
            + `(hasta ${MAX_GRUPOS}) y cómo se llaman.`));
        return;
      }
      const alumnos = comoObjetos(textoAlumnos);
      const preguntas = textoPreguntas.trim() ? leerCsv(textoPreguntas) : null;
      const CLAVE = "Grupos del semestre";
      let antes = conf.grupos;
      const enGrupo = (g) => alumnos.filter((a) => resolverGrupo(a.Grupo, antes) === g).length;
      const campo = (nombre) => el("input", { type: "text", value: nombre, maxlength: String(MAX_NOMBRE), size: 24 });
      let campos = antes.map((g) => campo(g.nombre));
      const lista = el("ol", { class: "lista-grupos" });
      const dibujarLista = () => lista.replaceChildren(...campos.map((c, k) => {
        c.setAttribute("aria-label", `Nombre del grupo ${k + 1}`);
        const n = antes[k] ? enGrupo(antes[k]) : 0;
        return el("li", {}, c, el("span", { class: "clave-grupo" }, `g${k + 1} · ${n === 1 ? "1 alumno" : `${n} alumnos`}`));
      }));
      const cuantos = numero({ min: "1", max: String(MAX_GRUPOS), step: "1", value: String(antes.length) });
      const guardar = el("button", { class: "primario", type: "button", disabled: true }, "Guardar");
      const estado = el("span", { class: "estado-guardado" }, "Sin cambios");
      const avisos = el("div");
      const mensaje = el("div");
      const limpio = (t) => t.split(/\s+/).filter(Boolean).join(" ");
      const nombres = () => campos.map((c) => limpio(c.value));
      const revisar = () => {
        const hay = JSON.stringify(nombres()) !== JSON.stringify(antes.map((g) => g.nombre));
        const problemas = hay ? problemasCambioGrupos(antes, nombres(), alumnos, preguntas) : [];
        avisos.replaceChildren(...(problemas.length
          ? [caja("aviso", el("ul", {}, problemas.map((p) => el("li", {}, p))))] : []));
        guardar.disabled = !hay || problemas.length > 0;
        estado.textContent = problemas.length ? "No se puede guardar" : hay ? "Cambios sin guardar" : "Sin cambios";
        estado.classList.toggle("pendiente", hay);
        if (hay) parametrosSinGuardar.add(CLAVE); else parametrosSinGuardar.delete(CLAVE);
        sinGuardar = parametrosSinGuardar.size > 0;
      };
      cuantos.addEventListener("change", () => {
        const n = Math.min(MAX_GRUPOS, Math.max(1, Math.round(Number(cuantos.value)) || campos.length));
        cuantos.value = String(n);
        // Al volver a subir, un grupo guardado vuelve con su nombre; uno nuevo parte como «Grupo N».
        while (campos.length < n) campos.push(campo(antes[campos.length]?.nombre ?? `Grupo ${campos.length + 1}`));
        campos = campos.slice(0, n);
        dibujarLista();
        mensaje.replaceChildren();
        revisar();
      });
      lista.addEventListener("input", () => { mensaje.replaceChildren(); revisar(); });
      guardar.addEventListener("click", async () => {
        const nuevos = nombres();
        if (problemasCambioGrupos(antes, nuevos, alumnos, preguntas).length) return;
        guardar.disabled = true;
        const nuevo = { ...conf.datos, grupos: nuevos };
        const quedan = gruposDe(nuevo);
        try {
          await guardarArchivo(RUTA_CONFIGURACION, `${JSON.stringify(nuevo, null, 2)}\n`, "application/json; charset=utf-8",
            `Grupos del semestre: ${quedan.length} (${nombresDe(quedan, true)})`);
          actualizarConf(conf, nuevo);
          antes = quedan;
          campos.forEach((c, k) => { c.value = quedan[k].nombre; });
          dibujarLista();
          mensaje.replaceChildren(caja("exito", "Guardado."));
        } catch (e) {
          mensaje.replaceChildren(caja("aviso", `No se pudo guardar: ${e.message}`));
        }
        revisar();
      });
      dibujarLista();
      cuerpo.replaceChildren(
        el("p", { class: "nota-pie" }, "Un grupo sin versión propia de una pregunta recibe la del primero. El nombre "
          + "se puede cambiar en cualquier momento: los alumnos y las preguntas van por el número del grupo (g1, g2…)."),
        el("div", { class: "fila-campos" }, campoExplicado("Número de grupos", cuantos,
          `De 1 a ${MAX_GRUPOS}. Se agregan y se quitan al final.`)),
        lista,
        el("p", { class: "nota-pie" }, "El primer envío real reparte a los alumnos sin grupo, parejo y al azar. "
          + "Si se agrega un grupo después, los que lleguen irán primero a él, hasta emparejar. No se quita un grupo "
          + "que ya tiene alumnos o su versión de alguna pregunta."),
        avisos,
        el("div", { class: "acciones" }, guardar, estado), mensaje);
    })
    .catch((e) => cuerpo.replaceChildren(caja("aviso", `No se pudieron leer los grupos del semestre: ${e.message}`)));
  return seccion;
}

/**
 * Módulos activos: una casilla por módulo (modulos.js), con lo que muestra.
 * Los que trabajan sobre Tests quedan sin efecto mientras Tests esté apagado.
 * Sin Tests ni Tareas no se puede guardar. Afinar la pauta y Rúbricas no
 * tienen casilla: van con la corrección (Tests › Corrección). Devuelve [lista, leer].
 */
function camposModulos() {
  const marcados = activosAhora();
  const casillas = new Map(INTERRUPTORES.map((m) => [m.id, el("input", { type: "checkbox", checked: marcados.has(m.id) })]));
  const elegidos = () => INTERRUPTORES.filter((m) => casillas.get(m.id).checked).map((m) => m.id);
  const revisar = () => {
    casillas.get("tests").setCustomValidity(faltaBase(elegidos()) || "");
    for (const m of INTERRUPTORES) if (m.requiere) casillas.get(m.id).disabled = !casillas.get(m.requiere).checked;
  };
  for (const c of casillas.values()) c.addEventListener("change", revisar);
  revisar();
  const lista = el("div", { class: "lista-modulos" }, ...INTERRUPTORES.map((m) => el("label", { class: "interruptor" },
    casillas.get(m.id),
    el("span", {}, el("strong", {}, m.nombre),
      el("span", { class: "explicacion" }, `${m.muestra}${m.requiere ? " Necesita Tests." : ""}`)))),
  el("p", { class: "nota-pie" }, "Afinar la pauta y Rúbricas van con la forma de corregir los Tests, que se elige en ",
    el("a", { href: "#datos/correccion" }, "Tests › Corrección"), "."));
  return [lista, () => ({ MODULOS: valorInterruptores(elegidos(), marcados) })];
}

// ---------------------------------------------------------------- semestre y estado

async function cambiarSemestre(cuerpo, mensaje) {
  try {
    await api("/api/semestres", {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(cuerpo),
    });
    await cargar();
  } catch (e) {
    mensaje.replaceChildren(caja("aviso", e.message));
  }
}

/** Ir a una pestaña, sin perder en silencio lo que no se guardó. */
async function irA(id) {
  if (id === sub || !await descartarCambios()) return;
  sub = id;
  dibujar();
}

// Cambiar solo el # (un marcador, la barra de direcciones) también cambia de
// pestaña. Si se queda donde estaba por cambios sin guardar, el # vuelve.
addEventListener("hashchange", async () => {
  const [p, s, sem] = location.hash.slice(1).split("/");
  const id = pestanaDeHash(p, s);
  const semana = conInstancia(id) && Number(sem) ? Number(sem) : semanaPreguntas;
  if (id === sub && semana === semanaPreguntas) return;
  if (!PESTANAS.some(([x]) => x === id) || !await descartarCambios()) {
    history.replaceState(null, "", `#datos/${sub}`);
    return;
  }
  sub = id;
  semanaPreguntas = semana;
  dibujar();
});

/** Arriba de todo, en una línea: el semestre activo, si le falta algo, y crear otro. */
function cabecera() {
  const mensaje = el("div");
  const sel = el("select", {}, semestres.map((s) => el("option", { value: s.id, selected: s.id === semestre }, s.id)));
  sel.addEventListener("change", async () => {
    if (!await descartarCambios()) { sel.value = semestre; return; }
    // El semestre activo es uno para todos, también para las tareas programadas.
    if (!await confirmar(`${sel.value} pasa a ser el semestre activo para todos, también para las tareas `
      + "programadas. ¿Activarlo?", "Activar")) { sel.value = semestre; return; }
    cambiarSemestre({ id: sel.value, activo: true }, mensaje);
  });
  const nuevo = el("input", { type: "text", placeholder: "2027-1", size: 12 });
  const crear = el("button", { class: "secundario", type: "button" }, "Crear y activar");
  crear.addEventListener("click", async () => {
    const id = nuevo.value.trim();
    if (!/^[A-Za-z0-9._-]{1,32}$/.test(id) || id.startsWith("_")) {
      mensaje.replaceChildren(caja("aviso", "Use un identificador como 2027-1: letras, números, punto o guion."));
      return;
    }
    if (!await descartarCambios()) return;
    if (semestre && !await confirmar(`Se crea ${id} desde la plantilla y reemplaza a ${semestre} como activo para `
      + "todos, también para las tareas programadas. ¿Crear y activar?", "Crear y activar")) return;
    // Mientras copia la plantilla, el botón no se puede volver a apretar.
    crear.disabled = true;
    crear.textContent = "Creando…";
    cambiarSemestre({ id, crear: true, activo: true }, mensaje).finally(() => {
      crear.disabled = false;
      crear.textContent = "Crear y activar";
    });
  });
  const nuevoSemestre = el("details", { class: "nuevo-semestre", open: !semestres.length },
    el("summary", {}, "Nuevo semestre…"),
    el("div", { class: "contenido" },
      el("div", { class: "fila-campos" }, el("label", { class: "campo" }, "Identificador (ej. 2027-1)", nuevo), crear),
      el("p", { class: "nota-pie" }, "Se crea desde la plantilla y queda activo para todos.")));
  return [
    el("div", { class: "barra-semestre" },
      semestres.length ? el("label", { class: "campo-en-linea" }, "Semestre activo", sel)
        : caja("aviso", "Todavía no hay ningún semestre: cree el primero."),
      estadoDelSemestre(),
      nuevoSemestre),
    mensaje,
  ];
}

/** Si al semestre le falta algo para operar, dicho en una línea y con enlace a dónde se arregla. */
function estadoDelSemestre() {
  if (!semestre) return null;
  const htmls = archivos.filter((a) => a.ruta.startsWith(RUTAS.entregas) && a.ruta.endsWith(".html"));
  const nTareas = new Set(htmls.map((a) => a.ruta.split("/")[3])).size;
  // Las preguntas son de Tests y las entregas de Tareas: sin el módulo, no se reclaman.
  const conTests = seMuestra(activosAhora(), "tests");
  const faltan = [["alumnos", "falta la lista de alumnos", existe(RUTAS.alumnos)],
    ...(conTests ? [["preguntas", "faltan las preguntas", existe(RUTAS.preguntas)]] : [])].filter(([, , ok]) => !ok);
  const enlace = (id, texto) => el("a", { class: "marca-estado falta", href: `#datos/${id}`,
    onclick: (e) => { e.preventDefault(); irA(id); } }, `⚠ ${texto}`);
  return el("div", { class: "estado-semestre" },
    faltan.length ? faltan.map(([id, texto]) => enlace(id, texto))
      : el("span", { class: "marca-estado ok" }, conTests ? "✓ Alumnos y preguntas cargados" : "✓ Alumnos cargados"),
    !seMuestra(activosAhora(), "tareas") ? null : el("span", { class: "marca-estado" }, htmls.length
      ? `Tareas: ${htmls.length} entrega${htmls.length === 1 ? "" : "s"} en ${nTareas} tarea${nTareas === 1 ? "" : "s"}`
      : "Tareas: sin entregas"));
}

// ---------------------------------------------------------------- preguntas

/** En «Tabla completa»: no deja guardar cambios que rompan una instancia ya enviada (cambiosProhibidos). */
async function revisarPreguntas(despues) {
  const [antes, notas] = await Promise.all([existe(RUTAS.preguntas) ? leerTexto(RUTAS.preguntas) : "",
    leerTexto("notas.csv").catch(() => "")]);
  return antes.trim() ? cambiosProhibidos(leerCsv(antes), despues, enviosDeNotas(notas).enviados) : [];
}

function vistaPreguntas() {
  const modos = el("div", { class: "chips modos" }, [["semana", "Por semana"], ["tabla", "Tabla completa"]]
    .map(([id, texto]) => el("button", {
      type: "button", class: "chip", "aria-pressed": String(id === modoPreguntas), "data-modo": id,
      onclick: async () => { if (id !== modoPreguntas && await descartarCambios()) { modoPreguntas = id; dibujar(); } },
    }, texto)));
  if (modoPreguntas === "tabla") {
    return [modos,
      editorCsv(RUTAS.preguntas, { alGuardar: recalcularReporteria, revisar: revisarPreguntas })];
  }
  return [modos,
    editorPreguntas({
      semestre, semana: semanaPreguntas,
      usaGrupos: valor("GRUPO_CONTROL_TRATAMIENTO") !== "false",
      // En un semestre nuevo (preguntas.csv con Instancia) no hay semanas.
      alLeer: ({ legado }) => {
        if (!legado) modos.querySelector('[data-modo="semana"]').textContent = "Por instancia";
      },
      alCambiarSemana: (n) => { semanaPreguntas = n; history.replaceState(null, "", `#datos/preguntas/${n}`); },
      alCambiar: (hay) => { sinGuardar = hay; },
      // La reportería no lee preguntas.csv: no hay nada que recalcular. Sí se
      // refresca la lista de archivos, porque la tabla completa guarda con su
      // etag y sin esto chocaría con el guardado que se acaba de hacer.
      alGuardar: async () => { archivos = await api(`/api/archivos/${encodeURIComponent(semestre)}`); },
    })];
}

// ---------------------------------------------------------------- opciones del semestre

// configuracion.json leído una vez por pestaña dibujada: las secciones de una
// misma pestaña que lo escriben (Notas y correo) comparten el
// objeto, y cada Guardar parte de lo que guardó la otra. dibujar() lo olvida.
let confVista = null;
const confDelSemestre = () => {
  confVista ??= cargarConfiguracion(semestre);
  return confVista;
};

/**
 * Deja `conf` (el de cargarConfiguracion) como quedó configuracion.json al
 * guardar `nuevo`. El objeto `conf.datos` es el mismo de antes, con las claves
 * de `nuevo`: otra sección que lo tenga a mano ve el cambio.
 */
function actualizarConf(conf, nuevo) {
  const datos = conf.datos && typeof conf.datos === "object" ? conf.datos : {};
  for (const k of Object.keys(datos)) if (!(k in nuevo)) delete datos[k];
  Object.assign(datos, nuevo);
  Object.assign(conf, leerConfiguracion(JSON.stringify(datos)), { datos });
}

const unirY = (xs) => (xs.length > 1 ? `${xs.slice(0, -1).join(", ")} y ${xs.at(-1)}` : xs[0] ?? "");

/**
 * Una sección con opciones enteras del semestre (configuracion.json; OPCIONES
 * en configuracion.js), con su propio Guardar. Lo que no se entiende rige con
 * el valor por defecto, y se avisa: Guardar lo deja escrito bien. Sin el
 * archivo, el primer Guardar lo crea con lo que regía sin él (conOpcion). Un
 * valor igual al de defecto no se escribe: sin la clave, todo como siempre.
 * `campos` (o una función que los promete): [{ clave, etiqueta, explicacion(defecto),
 * minimo?, detalle(valor) }]. `minimo` sube el mínimo de OPCIONES.
 */
function seccionOpciones(titulo, texto, campos, { alGuardar } = {}) {
  const cuerpo = el("div", {}, el("p", { class: "cargando" }, "Leyendo configuracion.json…"));
  const seccion = el("fieldset", { class: "seccion" }, el("legend", {}, titulo), cuerpo);
  if (!semestre) {
    cuerpo.replaceChildren(el("p", { class: "nota-pie" }, "Elija un semestre arriba."));
    return seccion;
  }
  Promise.all([confDelSemestre(), typeof campos === "function" ? campos() : campos]).then(([conf, lista]) => {
    const entradas = lista.map((c) => {
      const [defecto, minimo, maximo] = OPCIONES[c.clave];
      const desde = Math.min(maximo, Math.max(minimo, c.minimo ?? minimo));
      const input = numero({ min: String(desde), max: String(maximo), step: "1", required: true,
        value: String(conf.opciones[c.clave]) });
      return { ...c, input, defecto, desde, maximo };
    });
    const claves = entradas.map((e) => e.clave);
    const problemas = conf.problemasOpciones.filter((x) => claves.some((k) => x.startsWith(`${k} `)));
    // Un valor guardado que no se entiende, o un archivo ilegible: Guardar lo arregla aunque no se cambie nada.
    let arreglar = problemas.length > 0 || conf.ilegible;
    const guardar = el("button", { class: "primario", type: "button", disabled: true }, "Guardar");
    const estado = el("span", { class: "estado-guardado" }, "Sin cambios");
    const avisos = el("div");
    const mensaje = el("div");
    const cambiadas = () => entradas.filter((e) => Number(e.input.value) !== conf.opciones[e.clave]);
    const revisar = () => {
      const malo = entradas.find((e) => !e.input.checkValidity());
      const hay = cambiadas().length > 0 || arreglar;
      guardar.disabled = !hay && !malo;
      estado.textContent = malo ? `${malo.etiqueta}: un entero de ${malo.desde} a ${malo.maximo}`
        : hay ? "Cambios sin guardar" : "Sin cambios";
      estado.classList.toggle("pendiente", hay || Boolean(malo));
      if (hay) parametrosSinGuardar.add(titulo); else parametrosSinGuardar.delete(titulo);
      sinGuardar = parametrosSinGuardar.size > 0;
    };
    guardar.addEventListener("click", async () => {
      const malo = entradas.find((e) => !e.input.checkValidity());
      if (malo) { malo.input.reportValidity(); return; }
      guardar.disabled = true;
      const valores = Object.fromEntries(entradas.map((e) => [e.clave, Number(e.input.value)]));
      const nuevo = conOpcion(conf, valores);
      for (const e of entradas) if (nuevo[e.clave] === e.defecto) delete nuevo[e.clave];
      const dichas = cambiadas().length ? cambiadas() : entradas;
      try {
        await guardarArchivo(RUTA_CONFIGURACION, `${JSON.stringify(nuevo, null, 2)}\n`, "application/json; charset=utf-8",
          `${titulo}: ${dichas.map((e) => e.detalle(Number(e.input.value))).join("; ")}`);
        actualizarConf(conf, nuevo);
        arreglar = false;
        avisos.replaceChildren();
        mensaje.replaceChildren(caja("exito", "Guardado."));
        alGuardar?.(conf);
      } catch (e) {
        mensaje.replaceChildren(caja("aviso", `No se pudo guardar: ${e.message}`));
      }
      revisar();
    });
    avisos.replaceChildren(...[
      conf.ilegible ? caja("aviso", "configuracion.json no se puede leer. Guardar lo reemplaza, y las instancias sin "
        + "modo elegido esperan revisión.") : null,
      problemas.length ? caja("aviso", el("span", {}, `En configuracion.json: ${problemas.join("; ")}. `
        + "Guardar lo deja escrito bien.")) : null].filter(Boolean));
    cuerpo.replaceChildren(...[
      texto ? el("p", { class: "nota-pie" }, texto) : null,
      avisos,
      el("div", { class: "fila-campos" }, entradas.map((e) => campoExplicado(e.etiqueta, e.input, e.explicacion(e.defecto)))),
      el("div", { class: "acciones" }, guardar, estado), mensaje].filter(Boolean));
    cuerpo.addEventListener("input", () => { mensaje.replaceChildren(); revisar(); });
    revisar();
  }).catch((e) => cuerpo.replaceChildren(caja("aviso", `No se pudo leer configuracion.json: ${e.message}`)));
  return seccion;
}

/**
 * Cuántas preguntas puede tener cada instancia de Tests (preguntas_por_test;
 * de 1 a 9, por defecto 3). No baja de la más alta que ya usa alguna
 * instancia: esas preguntas dejarían de enviarse.
 */
function seccionPreguntasPorTest() {
  return seccionOpciones("Preguntas por test", "Cuántas preguntas puede tener cada instancia, en cada grupo. "
    + "Al subirlo, el editor de Preguntas deja agregar más; cada una lleva su pauta y, si se corrige con rúbrica, su rúbrica.",
  async () => {
    const texto = existe(RUTAS.preguntas) ? await leerTexto(RUTAS.preguntas) : "";
    const datos = texto.trim() ? leerCsv(texto) : null;
    const usadas = maxPreguntasUsadas(datos);
    const quienes = usadas > 1 ? instanciasConPregunta(datos, usadas) : [];
    const nombres = quienes.length > 4 ? [...quienes.slice(0, 3), `${quienes.length - 3} más`] : quienes;
    return [{
      clave: "preguntas_por_test", etiqueta: "Preguntas por instancia", minimo: usadas,
      explicacion: (d) => `De ${Math.max(1, usadas)} a ${MAX_PREGUNTAS_POR_TEST}. Por defecto, ${d}.`
        + (usadas > 1 ? ` No baja de ${usadas}: ${unirY(nombres)} ${quienes.length === 1 ? "tiene" : "tienen"} `
          + `la pregunta ${usadas}.` : ""),
      detalle: (v) => `${v} ${v === 1 ? "pregunta" : "preguntas"} por instancia`,
    }];
  });
}

/**
 * Qué partes del correo de corrección se ven y con qué rótulo (correo_partes).
 * Vale para las correcciones con pauta o con rúbrica en JSON (las de 2026-2,
 * en HTML, salen como siempre), desde el próximo correo que se arme. La vista
 * previa usa una corrección inventada y la escala del semestre.
 */
function seccionPartesCorreo() {
  const cuerpo = el("div", {}, el("p", { class: "cargando" }, "Leyendo configuracion.json…"));
  const seccion = el("fieldset", { class: "seccion" }, el("legend", {}, "Partes del correo de corrección"), cuerpo);
  const textoEscala_ = existe(ARCHIVO_ESCALA) ? leerTexto(ARCHIVO_ESCALA).catch(() => null) : Promise.resolve(null);
  Promise.all([confDelSemestre(), textoEscala_]).then(([conf, textoEscalaNotas]) => {
    const escala = leerEscala(textoEscalaNotas).escala || undefined;
    const filas = PARTES_CORREO.map((p) => {
      const actual = conf.opciones.correo_partes[p.id];
      const mostrar = el("input", { type: "checkbox", checked: actual.mostrar,
        "aria-label": `Mostrar ${p.nombre.toLowerCase()}` });
      // El del título depende de con qué corrige el semestre.
      const deSiempre = p.rotulo || (conf.correccion === "rubrica" ? "EVALUACIÓN SEGÚN RÚBRICA" : "EVALUACIÓN SEGÚN PAUTA");
      const rotulo = el("input", { type: "text", value: actual.rotulo, size: 28, maxlength: String(MAX_ROTULO),
        placeholder: deSiempre, pattern: "[^<>]*", title: `Hasta ${MAX_ROTULO} caracteres, sin < ni >`,
        "aria-label": `Rótulo de ${p.nombre.toLowerCase()}` });
      return { ...p, mostrar, rotulo };
    });
    const leidas = () => Object.fromEntries(filas.map((f) => [f.id, { mostrar: f.mostrar.checked,
      rotulo: rotuloLimpio(f.rotulo.value) ?? "" }]));
    const guardadas = () => JSON.stringify(partesParaGuardar(conf.opciones.correo_partes));
    const problemas = conf.problemasOpciones.filter((x) => x.startsWith("correo_partes"));
    let arreglar = problemas.length > 0 || conf.ilegible;
    const guardar = el("button", { class: "primario", type: "button", disabled: true }, "Guardar");
    const estado = el("span", { class: "estado-guardado" }, "Sin cambios");
    const avisos = el("div");
    const mensaje = el("div");
    const metodo = el("select", { "aria-label": "Vista previa" },
      el("option", { value: "pauta", selected: conf.correccion !== "rubrica" }, "con pauta"),
      el("option", { value: "rubrica", selected: conf.correccion === "rubrica" }, "con rúbrica"));
    const previa = el("div", { class: "previa-correo" });
    const dibujarPrevia = () => {
      const c = correccionDeEjemplo(metodo.value, escala);
      previa.innerHTML = armarHtml(c, conf.muestra, escala, leidas());
    };
    const CLAVE = "Partes del correo de corrección";
    const revisar = () => {
      const malo = filas.find((f) => !f.rotulo.checkValidity() || rotuloLimpio(f.rotulo.value) === null);
      const hay = JSON.stringify(partesParaGuardar(leidas())) !== guardadas() || arreglar;
      guardar.disabled = !hay || Boolean(malo);
      estado.textContent = malo ? `${malo.nombre}: hasta ${MAX_ROTULO} caracteres, sin < ni >`
        : hay ? "Cambios sin guardar" : "Sin cambios";
      estado.classList.toggle("pendiente", hay || Boolean(malo));
      if (hay) parametrosSinGuardar.add(CLAVE); else parametrosSinGuardar.delete(CLAVE);
      sinGuardar = parametrosSinGuardar.size > 0;
      dibujarPrevia();
    };
    guardar.addEventListener("click", async () => {
      guardar.disabled = true;
      const partes = partesParaGuardar(leidas());
      const nuevo = conOpcion(conf, { correo_partes: partes });
      if (!Object.keys(partes).length) delete nuevo.correo_partes;
      const ocultas = filas.filter((f) => !f.mostrar.checked).map((f) => f.nombre.toLowerCase());
      const renombradas = filas.filter((f) => f.mostrar.checked && rotuloLimpio(f.rotulo.value))
        .map((f) => `${f.nombre.toLowerCase()} «${rotuloLimpio(f.rotulo.value)}»`);
      const detalle = [ocultas.length ? `sin ${unirY(ocultas)}` : "", renombradas.length ? `rótulos: ${renombradas.join(", ")}` : ""]
        .filter(Boolean).join("; ") || "todas las partes, con sus rótulos de siempre";
      try {
        await guardarArchivo(RUTA_CONFIGURACION, `${JSON.stringify(nuevo, null, 2)}\n`, "application/json; charset=utf-8",
          `Partes del correo de corrección: ${detalle}`);
        actualizarConf(conf, nuevo);
        arreglar = false;
        avisos.replaceChildren();
        mensaje.replaceChildren(caja("exito", "Guardado. Vale para los correos que se generen desde ahora."));
      } catch (e) {
        mensaje.replaceChildren(caja("aviso", `No se pudo guardar: ${e.message}`));
      }
      revisar();
    });
    avisos.replaceChildren(...[
      conf.ilegible ? caja("aviso", "configuracion.json no se puede leer. Guardar lo reemplaza, y las instancias sin "
        + "modo elegido esperan revisión.") : null,
      problemas.length ? caja("aviso", `En configuracion.json: ${problemas.join("; ")}. Guardar lo deja escrito bien.`)
        : null].filter(Boolean));
    const tabla = el("table", { class: "partes-correo" },
      el("thead", {}, el("tr", {}, el("th", {}, "Mostrar"), el("th", {}, "Parte"), el("th", {}, "Rótulo"))),
      el("tbody", {}, filas.map((f) => el("tr", {},
        el("td", {}, f.mostrar),
        el("td", {}, f.nombre, f.con.length === 1 ? el("span", { class: "explicacion" }, " solo con pauta") : null),
        el("td", {}, f.rotulo)))));
    metodo.addEventListener("change", dibujarPrevia);
    cuerpo.replaceChildren(
      el("p", { class: "nota-pie" }, "Qué ve el alumno en el bloque de su corrección. Un rótulo vacío usa el de siempre "
        + "(el que se ve en gris). Lo que el semestre oculta con «En el correo de corrección, mostrar» sigue oculto."),
      avisos,
      el("div", { class: "tabla-envoltura" }, tabla),
      el("div", { class: "acciones" }, guardar, estado), mensaje,
      el("details", { class: "vista-previa", open: true },
        el("summary", {}, "Vista previa"),
        el("p", { class: "nota-pie" }, el("label", { class: "campo-en-linea" }, "Corrección de ejemplo", metodo),
          " Con la escala y los números que muestra el semestre."),
        previa),
      el("p", { class: "nota-pie" }, "Las correcciones de 2026-2 (en HTML) salen como siempre. La nota final no se "
        + "oculta aquí: se elige arriba."));
    cuerpo.addEventListener("input", () => { mensaje.replaceChildren(); revisar(); });
    cuerpo.addEventListener("change", () => { mensaje.replaceChildren(); revisar(); });
    revisar();
  }).catch((e) => cuerpo.replaceChildren(caja("aviso", `No se pudo leer configuracion.json: ${e.message}`)));
  return seccion;
}

/** IA › Modelo y tutoría, en el semestre elegido: cuántas veces responde la IA en una conversación. */
function seccionLimiteRespuestas() {
  return seccionOpciones(semestre ? `Límite de respuestas por conversación en ${semestre}` : "Límite de respuestas por conversación",
    "Cuántas veces responde la tutoría a un alumno sobre una misma instancia de Tests o tarea. Al llegar al límite "
    + "deja de responderle: su correo queda sin leer y espera a alguien del equipo, como las dudas que la tutoría no "
    + "responde.",
  [{
    clave: "limite_respuestas_tutoria", etiqueta: "Límite de respuestas por conversación",
    explicacion: (d) => `De ${OPCIONES.limite_respuestas_tutoria[1]} a ${OPCIONES.limite_respuestas_tutoria[2]}. `
      + `Por defecto, ${d}.`,
    detalle: (v) => `${v}`,
  }]);
}

/**
 * Tareas › Escala y tolerancias: la escala de las tareas (seccionEscalaTareas,
 * para todos los semestres) y, en el semestre, cuánto puede atrasarse un
 * envío programado de las preguntas de una tarea y seguir contando el plazo
 * desde la hora programada (tareas_atraso_tolerado), y bajo cuántos
 * caracteres una entrega cuenta como casi vacía y no se le hacen preguntas
 * (tareas_minimo_caracteres).
 */
function vistaTolerancias() {
  return [
    el("p", { class: "uso-pestana" }, "La escala de las tareas vale para todos los semestres; las tolerancias, para el "
      + "semestre elegido. Valen desde el próximo trabajo."),
    seccionEscalaTareas(),
    seccionOpciones("Tolerancias de Tareas", null, [
      {
        clave: "tareas_atraso_tolerado", etiqueta: "Atraso tolerado del envío (minutos)",
        explicacion: (d) => `Si el envío programado de las preguntas sale con más atraso que esto, el plazo para `
          + `responder se cuenta desde que salió y no desde la hora programada. De 0 a `
          + `${OPCIONES.tareas_atraso_tolerado[2]}. Por defecto, ${d}.`,
        detalle: (v) => `atraso tolerado ${v} min`,
      },
      {
        clave: "tareas_minimo_caracteres", etiqueta: "Mínimo de caracteres de una entrega",
        explicacion: (d) => `Sumando las cuatro preguntas. Una entrega más corta cuenta como casi vacía: la revisión de entregas la `
          + `marca y no se le hacen preguntas. Con 0 no se mira el largo. Por defecto, ${d.toLocaleString("es-CL")}.`,
        detalle: (v) => `mínimo ${v.toLocaleString("es-CL")} caracteres`,
      },
    ]),
  ];
}

// ---------------------------------------------------------------- semestre

// Qué números puede mostrar el correo de corrección (correo_muestra). La nota
// se calcula y se guarda igual; esto decide solo qué ve el alumno.
const MUESTRAS = [["nota", "Puntajes y nota"], ["puntajes", "Solo puntajes"], ["nada", "Ningún número"]];

// Con qué se corrigen los Tests (correccion): una u otra, nunca las dos.
const CORRECCIONES = [
  ["pauta", "Con pauta", "La IA puntúa cada respuesta de 0 a 3 según la pauta de la pregunta. "
    + "Probar criterio queda en IA."],
  ["rubrica", "Con rúbrica", "La IA califica cada criterio en cinco niveles con la rúbrica de la pregunta. Cada "
    + "pregunta necesita su rúbrica aprobada: mientras falte una, esa instancia no se corrige ni se envía."],
];

// Las pasadas extra de la corrección con rúbrica (configuracion.json, modulos/tests/pasadas.py).
const PASADAS_RUBRICA = [
  ["verificar_correccion", "Revisar cada corrección",
    "El sistema comprueba que las citas de cada racional estén tal cual en la respuesta y que el nivel que "
    + "nombra sea el que asigna. Si algo falla, pide otra corrección con el problema; si sigue, la corrección "
    + "espera su revisión con un aviso, aunque la instancia esté en automático. Una llamada más solo cuando "
    + "hay un problema."],
  ["comentario_enfocado", "Comentario enfocado",
    "Otra pasada escribe un comentario corto para cada alumno, con una fortaleza y una mejora elegidas entre "
    + "sus propios criterios más altos y más bajos, y citas de su respuesta que el sistema comprueba. Va al "
    + "final del correo. Una llamada más por respuesta."],
];

const DECIMALES = [[0, "sin decimales"], [1, "un decimal"], [2, "dos decimales"]];

// Cómo ve el alumno el número (calificacion en escala_notas.json): las cuentas
// son las mismas, cambia el rótulo del correo y del sitio.
const CALIFICACIONES = [
  [NOTA, "Nota", "NOTA FINAL: 6,0", "Nota"],
  [PORCENTAJE, "Porcentaje", "LOGRO: 67 %", "Porcentaje"],
  [PUNTAJE, "Puntaje", "PUNTAJE: 6,5 / 10", "Puntaje"],
];

/** "4,0 a 7,0, un decimal" y, en la de dos tramos, "; se aprueba con 4,0 al 60 %". */
function textoEscala(e) {
  const base = `${rango(e)}, ${DECIMALES.find(([d]) => d === e.decimales)?.[1] || ""}`;
  return e.tipo === DOS_TRAMOS
    ? `${base}; se aprueba con ${textoNota(e, e.aprobacion)} al ${numCorto(por(fraccion(e.exigencia), fr(100n)))} %`
    : base;
}

/**
 * La escala de notas de Tests (escala_notas.json). La página no la escribe:
 * «Ver qué cambia» corre datos.escala en prueba y «Guardar y recalcular» lo
 * corre en real, que guarda la escala y recalcula notas.csv en la misma corrida.
 * Si alguna nota que cambia ya le llegó al alumno con número, además de
 * confirmar hay que escribir el id del semestre (escala.js, confirmacionEscala).
 */
function seccionEscala() {
  const nodo = el("div", { class: "escala-notas" }, el("p", { class: "cargando" }, `Leyendo ${ARCHIVO_ESCALA}…`));
  (existe(ARCHIVO_ESCALA) ? leerTexto(ARCHIVO_ESCALA) : Promise.resolve(null)).then((texto) => {
    let { escala: actual, error } = leerEscala(texto);
    const campo = (valor, etiqueta) => el("input", { type: "text", size: 6, "aria-label": etiqueta,
      value: valor === null || valor === undefined ? "" : String(valor) });
    const minima = campo(textoNota(actual, actual.minima), "Mínimo");
    const maxima = campo(textoNota(actual, actual.maxima), "Máximo");
    const calificacion = el("select", { "aria-label": "Cómo ve el alumno el número" },
      CALIFICACIONES.map(([v, nombre, ejemplo]) =>
        el("option", { value: v, selected: (actual.calificacion ?? NOTA) === v }, `${nombre} («${ejemplo}»)`)));
    const rotuloMinima = el("span", {});
    const rotuloMaxima = el("span", {});
    const decimales = el("select", { "aria-label": "Decimales" }, DECIMALES.map(([d, t]) =>
      el("option", { value: d, selected: actual.decimales === d }, t)));
    const conAprobacion = el("input", { type: "checkbox", checked: actual.tipo === DOS_TRAMOS });
    const aprobacion = campo(actual.aprobacion === null ? "4,0" : textoNota(actual, actual.aprobacion), "Nota de aprobación");
    const exigencia = campo(actual.exigencia === null ? "60" : numCorto(por(fraccion(actual.exigencia), fr(100n))),
      "Exigencia en porcentaje");
    const tramos = el("div", { class: "fila-campos" },
      el("label", { class: "campo" }, "Nota de aprobación", aprobacion),
      el("label", { class: "campo" }, "Exigencia (%)", exigencia));
    const ahora = el("p", {}, `Ahora: ${textoEscala(actual)}.`);
    const tabla = el("div");
    const ver = el("button", { class: "secundario", type: "button" }, "Ver qué cambia");
    const guardar = el("button", { class: "primario real", type: "button", disabled: true }, "Guardar y recalcular");
    const idSemestre = el("input", { type: "text", size: 10, "aria-label": "Id del semestre", autocomplete: "off" });
    const pideId = el("label", { class: "campo", hidden: true }, `Escriba ${semestre} para confirmar`, idSemestre);
    const salida = el("div");
    // El resumen de la última simulación, mientras lo escrito sea la escala que se simuló.
    let simulada = null;
    let corriendo = false;

    const leida = () => escalaDelFormulario({
      conAprobacion: conAprobacion.checked, minima: minima.value, maxima: maxima.value, decimales: decimales.value,
      aprobacion: aprobacion.value, exigencia: exigencia.value, puntajeMaximo: actual.puntaje_maximo_pregunta,
      calificacion: calificacion.value,
    });
    const pintar = () => {
      tramos.hidden = !conAprobacion.checked;
      const nombre = CALIFICACIONES.find(([v]) => v === calificacion.value)?.[3] ?? "Nota";
      rotuloMinima.textContent = `${nombre} mínim${nombre === "Nota" ? "a" : "o"}`;
      rotuloMaxima.textContent = `${nombre} máxim${nombre === "Nota" ? "a" : "o"}`;
      const { escala, error: problema } = leida();
      if (escala) {
        tabla.replaceChildren(el("div", { class: "tabla-envoltura" }, el("table", {},
          el("thead", {}, el("tr", {}, el("th", {}, "Logro"), ...LOGROS_DE_MUESTRA.map((p) => el("th", {}, `${p} %`)))),
          el("tbody", {}, el("tr", {}, el("th", {}, CALIFICACIONES.find(([v]) => v === escala.calificacion)?.[3] ?? "Nota"),
            ...LOGROS_DE_MUESTRA.map((p) => el("td", {}, notaDeLogro(escala, fr(BigInt(p), 100n)))))))));
      } else {
        tabla.replaceChildren(caja("aviso", problema));
      }
      if (simulada && !(escala && mismaEscala(simulada.escala, escala))) simulada = null;
      const pide = Boolean(simulada) && confirmacionEscala(simulada, semestre).pideId;
      pideId.hidden = !pide;
      ver.disabled = corriendo || !escala;
      guardar.disabled = corriendo || !simulada || (pide && !idConfirmado(idSemestre.value, semestre));
    };
    [minima, maxima, aprobacion, exigencia, idSemestre].forEach((x) => x.addEventListener("input", pintar));
    [decimales, conAprobacion, calificacion].forEach((x) => x.addEventListener("change", pintar));

    const correr = async (prueba) => {
      const { escala } = leida();
      if (!escala) return;
      corriendo = true;
      pintar();
      const terminar = async (t) => {
        corriendo = false;
        idSemestre.value = "";
        if (prueba) {
          const r = t.estado === "terminado" ? resumenSimulacion(t.salida) : null;
          simulada = r && mismaEscala(r.escala, leida().escala) ? r : null;
        } else {
          simulada = null;
          if (t.estado === "terminado") {
            actual = escala;
            error = "";
            ahora.textContent = `Ahora: ${textoEscala(actual)}.`;
            archivos = await api(`/api/archivos/${encodeURIComponent(semestre)}`).catch(() => archivos);
            salida.append(caja("exito", "Escala guardada y notas recalculadas. Si tiene Resultados abierto, "
              + "recárguelo."));
          }
        }
        pintar();
      };
      try {
        const id = await pedirTrabajo(semestre, "datos.escala", { escala, prueba });
        await seguirTrabajo(id, salida, { alTerminar: terminar });
      } catch (e) {
        corriendo = false;
        salida.replaceChildren(caja("aviso", `No se pudo pedir el trabajo: ${e.message}`));
        pintar();
      }
    };
    ver.addEventListener("click", () => correr(true));
    guardar.addEventListener("click", async () => {
      if (!simulada) return;
      const { texto: confirmacion, pideId: pide } = confirmacionEscala(simulada, semestre);
      if (pide && !idConfirmado(idSemestre.value, semestre)) return;
      if (!await confirmar(confirmacion, "Guardar y recalcular", "real")) return;
      correr(false);
    });
    nodo.replaceChildren(...[
      error ? caja("aviso", `${error}. Mientras tanto rige ${rango(actual)}.`) : null,
      ahora,
      el("label", { class: "campo" }, "El alumno ve", calificacion),
      el("div", { class: "fila-campos" },
        el("label", { class: "campo" }, rotuloMinima, minima),
        el("label", { class: "campo" }, rotuloMaxima, maxima),
        el("label", { class: "campo" }, "Decimales", decimales)),
      el("label", { class: "interruptor" }, conAprobacion, "Escala con nota de aprobación (exigencia)"),
      tramos,
      tabla,
      el("p", { class: "nota-pie" }, "Cambiarla recalcula todas las notas de Tests, también las que el alumno ya "
        + "vio, sin avisarle. Los ajustes fuera de la escala no cambian. «Ver qué cambia» no guarda nada."),
      el("div", { class: "acciones" }, ver, pideId, guardar),
      salida].filter(Boolean));
    pintar();
  }).catch((e) => nodo.replaceChildren(caja("aviso", `No se pudo leer ${ARCHIVO_ESCALA}: ${e.message}`)));
  return nodo;
}

// Lo que se propone al pasar a «Con horario» en un semestre que no tiene uno.
const HORARIO_PROPUESTO = { envio: { dia: "viernes", hora: "12:00" }, cierre: { dia: "lunes", hora: "10:15" } };

/**
 * El horario por defecto de los Tests (horario.js): con qué Envío y Cierre
 * parte cada instancia nueva. `actual` es el guardado (o null) y
 * `alCambiar()` corre con cada cambio. Devuelve { nodo, leido() -> { horario, error } }.
 */
function camposHorario(actual, alCambiar) {
  const sin = el("input", { type: "radio", name: "horario-tests", checked: !actual });
  const con = el("input", { type: "radio", name: "horario-tests", checked: Boolean(actual) });
  const base = actual || HORARIO_PROPUESTO;
  const dia = (valor, etiqueta) => el("select", { "aria-label": etiqueta }, DIAS_EN_ORDEN.map((d) =>
    el("option", { value: d, selected: d === valor }, d[0].toUpperCase() + d.slice(1))));
  const hora = (valor, etiqueta) => el("input", { type: "time", value: valor, "aria-label": etiqueta });
  const envioDia = dia(base.envio.dia, "Día de envío");
  const envioHora = hora(base.envio.hora, "Hora de envío");
  const cierreDia = dia(base.cierre.dia, "Día de cierre");
  const cierreHora = hora(base.cierre.hora, "Hora de cierre");
  const campos = el("div", { class: "fila-campos horario-tests" },
    el("label", { class: "campo" }, "Envío", el("span", { class: "dia-hora" }, envioDia, envioHora)),
    el("label", { class: "campo" }, "Cierre", el("span", { class: "dia-hora" }, cierreDia, cierreHora)));
  const nota = el("div");
  const leido = () => (sin.checked ? { horario: null, error: "" } : leerHorario({
    envio: { dia: envioDia.value, hora: envioHora.value }, cierre: { dia: cierreDia.value, hora: cierreHora.value } }));
  const pintar = (avisar = true) => {
    for (const x of [envioDia, envioHora, cierreDia, cierreHora]) x.disabled = sin.checked;
    const { horario, error } = leido();
    if (error) {
      nota.replaceChildren(caja("aviso", error));
    } else if (!horario) {
      nota.replaceChildren(el("p", { class: "nota-pie" }, "Cada instancia nueva parte con el envío y el cierre vacíos."));
    } else {
      const { envio, cierre } = fechasDelHorario(horario);
      nota.replaceChildren(el("p", { class: "nota-pie" }, `Cada instancia nueva toma el envío y cierre siguientes. `
        + `Si hoy se crea la primera: sale el ${textoFecha(envio)} y cierra el ${textoFecha(cierre)}. Nada se programa `
        + "hasta confirmarla."));
    }
    if (avisar) alCambiar();
  };
  [sin, con, envioDia, cierreDia].forEach((x) => x.addEventListener("change", () => pintar()));
  [envioHora, cierreHora].forEach((x) => x.addEventListener("input", () => pintar()));
  pintar(false);
  return {
    leido,
    nodo: el("div", { class: "horario-por-defecto" },
      el("label", { class: "interruptor" }, sin, "Sin horario por defecto"),
      el("label", { class: "interruptor" }, con, "Con horario"),
      campos, nota),
  };
}

/**
 * configuracion.json: el horario de los Tests, qué muestra el correo y la
 * escala de notas. Con qué se corrigen va aparte (vistaCorreccion), y se
 * guarda tal cual. Si las correcciones se revisan antes de enviarlas se elige
 * en cada instancia (Configuración › Preguntas, o Tests › Evaluar y Revisar);
 * la clave `revision` del archivo queda de respaldo y se guarda tal cual. Un
 * semestre sin el archivo (2026-2 y anteriores) usa la configuración de antes
 * y no se le ofrece cambiarla: así ningún semestre en curso cambia por un clic.
 */
function vistaSemestre() {
  const nodo = el("div", {}, el("p", { class: "cargando" }, "Leyendo configuracion.json…"));
  // Las opciones del semestre se pueden elegir también sin configuracion.json:
  // el primer Guardar lo crea con lo que regía sin él.
  const opciones = () => [seccionPreguntasPorTest(), seccionPartesCorreo()];
  confDelSemestre().then((conf) => {
    if (!conf.existe) {
      nodo.replaceChildren(
        el("p", {}, `${semestre} usa la configuración de antes: cada corrección de Tests sale al alumno apenas `
          + "queda lista, con puntajes y nota."),
        el("p", { class: "nota-pie" }, "Los semestres nuevos traen configuracion.json, con horario, contenido del "
          + "correo y escala de notas."),
        ...opciones());
      return;
    }
    const muestra = el("select", {}, MUESTRAS.map(([v, t]) => el("option", { value: v, selected: conf.muestra === v }, t)));
    // Un archivo o un horario que no se entienden se pueden reemplazar sin cambiar nada antes.
    const guardar = el("button", { class: "primario", type: "button",
      disabled: !(conf.ilegible || conf.errorHorario) }, "Guardar");
    const mensaje = el("div");
    const cambiaMuestra = () => muestra.value !== conf.muestra || conf.ilegible;
    // Un horario que no se entendía también cuenta como cambio: Guardar lo reemplaza.
    const cambiaHorario = (h) => !mismoHorario(h, conf.horario) || Boolean(conf.errorHorario);
    let horario = null;
    const cambio = () => {
      const { horario: h, error } = horario.leido();
      const hay = cambiaMuestra() || cambiaHorario(h);
      guardar.disabled = !hay || Boolean(error);
      sinGuardar = Boolean(hay);
    };
    horario = camposHorario(conf.horario, cambio);
    muestra.addEventListener("change", cambio);
    guardar.addEventListener("click", async () => {
      const { horario: h, error } = horario.leido();
      if (error) return;
      guardar.disabled = true;
      const partes = [];
      if (cambiaMuestra()) partes.push(`el correo muestra ${MUESTRAS.find(([v]) => v === muestra.value)?.[1] ?? muestra.value}`);
      if (cambiaHorario(h)) partes.push(h ? `horario: ${textoHorario(h)}` : "sin horario por defecto");
      // Lo de ahora, con lo que hayan guardado las otras secciones de esta pestaña.
      const datos = conf.datos || {};
      try {
        // Las demás claves (también `revision`, el respaldo de las instancias) se guardan como estaban.
        const nuevo = { ...datos, ...(conf.ilegible ? { revision: conf.modo } : {}), correo_muestra: muestra.value };
        // Sin horario: la clave no se agrega, y si estaba queda en null.
        if (h || "horario" in datos) nuevo.horario = h;
        await guardarArchivo(RUTA_CONFIGURACION, `${JSON.stringify(nuevo, null, 2)}\n`, "application/json; charset=utf-8",
          `Configuración del semestre: ${partes.join("; ")}`);
        sinGuardar = false;
        actualizarConf(conf, nuevo);
        mensaje.replaceChildren(caja("exito", "Guardado."));
      } catch (e) {
        mensaje.replaceChildren(caja("aviso", `No se pudo guardar: ${e.message}`));
        guardar.disabled = false;
      }
    });
    // replaceChildren escribe un null como el texto "null": se filtra.
    nodo.replaceChildren(...[
      conf.ilegible ? caja("aviso", "configuracion.json no se puede leer: las instancias sin modo elegido esperan "
        + "revisión. Guardar lo reemplaza.") : null,
      conf.errorHorario ? caja("aviso", `El horario de configuracion.json no se entiende: ${conf.errorHorario} `
        + "Las instancias nuevas parten sin fechas. Guardar lo reemplaza.") : null,
      el("p", { class: "nota-pie" }, "La revisión antes de enviar se elige en cada instancia (Configuración › "
        + "Preguntas o Tests › Evaluar)."),
      el("h4", {}, "Horario de los tests"),
      horario.nodo,
      el("h4", {}, "En el correo de corrección, mostrar"),
      el("label", { class: "campo" }, muestra),
      el("p", { class: "nota-pie" }, "La nota se guarda de todos modos. «Solo puntajes»: puntaje por pregunta, sin nota. "
        + "«Ningún número»: solo comentarios."),
      el("div", { class: "acciones" }, guardar), mensaje,
      el("h4", {}, "Escala de notas de Tests"),
      seccionEscala(),
      ...opciones()].filter(Boolean));
  }).catch((e) => nodo.replaceChildren(caja("aviso", `No se pudo leer configuracion.json: ${e.message}`)));
  return [nodo];
}

/**
 * Configuración › Tests › Corrección: con qué se corrigen los Tests del
 * semestre, pauta o rúbrica (configuracion.json, «correccion»). Con rúbrica no
 * hay respaldo con la pauta: una instancia a la que le falta alguna rúbrica
 * aprobada no se corrige (modulos/tests/corregir_rubrica.py). Un semestre sin
 * el archivo lo crea con lo que regía sin él (sin revisión y con la nota en el
 * correo), así nada más cambia. Las demás claves se guardan como estaban.
 */
function vistaCorreccion() {
  const nodo = el("div", {}, el("p", { class: "cargando" }, "Leyendo configuracion.json…"));
  cargarConfiguracion(semestre).then((conf) => {
    const radios = new Map(CORRECCIONES.map(([v]) => [v, el("input", { type: "radio", name: "correccion-tests",
      value: v, checked: conf.correccion === v })]));
    const elegida = () => [...radios].find(([, r]) => r.checked)?.[0] ?? conf.correccion;
    const casillas = new Map(PASADAS_RUBRICA.map(([p]) => [p, el("input", { type: "checkbox",
      checked: Boolean(conf.pasadas?.[p]) })]));
    const pasadas = () => Object.fromEntries([...casillas].map(([p, c]) => [p, c.checked]));
    const cajaPasadas = el("fieldset", { class: "pasadas-rubrica" },
      el("legend", {}, "Con rúbrica, pasadas extra de la IA"),
      el("div", { class: "lista-modulos" }, PASADAS_RUBRICA.map(([p, titulo, explicacion]) => el("label",
        { class: "interruptor" }, casillas.get(p),
        el("span", {}, el("strong", {}, titulo), el("span", { class: "explicacion" }, explicacion))))));
    const guardar = el("button", { class: "primario", type: "button", disabled: true }, "Guardar");
    const mensaje = el("div");
    const cambio = () => {
      const conRubrica = elegida() === "rubrica";
      for (const c of casillas.values()) c.disabled = !conRubrica;
      cajaPasadas.classList.toggle("apagada", !conRubrica);
      sinGuardar = elegida() !== conf.correccion
        || PASADAS_RUBRICA.some(([p]) => casillas.get(p).checked !== Boolean(conf.pasadas?.[p]));
      guardar.disabled = !sinGuardar;
      mensaje.replaceChildren();
    };
    for (const r of radios.values()) r.addEventListener("change", cambio);
    for (const c of casillas.values()) c.addEventListener("change", cambio);
    cambio();
    guardar.addEventListener("click", async () => {
      const valor = elegida();
      guardar.disabled = true;
      const base = conf.existe && !conf.ilegible ? conf.datos : { revision: conf.modo, correo_muestra: conf.muestra };
      const nuevo = { ...base, correccion: valor };
      // Apagada no se escribe: sin la clave es lo de siempre.
      for (const [p, prendida] of Object.entries(pasadas())) {
        if (prendida) nuevo[p] = true; else delete nuevo[p];
      }
      try {
        await guardarArchivo(RUTA_CONFIGURACION, `${JSON.stringify(nuevo, null, 2)}\n`, "application/json; charset=utf-8",
          `Corrección de Tests: ${valor === "rubrica" ? "con rúbrica" : "con pauta"}`);
        sinGuardar = false;
        Object.assign(conf, { existe: true, ilegible: false, datos: nuevo, correccion: valor, pasadas: pasadas() });
        correccion = valor;
        const barra = pestanasDatos();
        barraDatos?.replaceWith(barra);
        barraDatos = barra;
        mensaje.replaceChildren(caja("exito", valor === "rubrica"
          ? el("span", {}, "Guardado. Revise que cada instancia tenga sus rúbricas aprobadas en ",
            el("a", { href: "#datos/rubricas" }, "Rúbricas"), ".")
          : "Guardado."));
      } catch (e) {
        mensaje.replaceChildren(caja("aviso", `No se pudo guardar: ${e.message}`));
        guardar.disabled = false;
      }
    });
    nodo.replaceChildren(...[
      el("p", { class: "uso-pestana" }, "Cómo corrige la IA los Tests de este semestre: con la pauta o con la "
        + "rúbrica de cada pregunta."),
      conf.ilegible ? caja("aviso", "configuracion.json no se puede leer. Guardar lo reemplaza, y las instancias "
        + "sin modo elegido esperan revisión.") : null,
      el("div", { class: "lista-modulos" }, CORRECCIONES.map(([v, titulo, explicacion]) => el("label",
        { class: "interruptor" }, radios.get(v),
        el("span", {}, el("strong", {}, titulo), el("span", { class: "explicacion" }, explicacion))))),
      cajaPasadas,
      el("p", { class: "nota-pie" }, "Vale para lo que se corrija desde ahora. Lo ya corregido no cambia."),
      el("div", { class: "acciones" }, guardar), mensaje].filter(Boolean));
  }).catch((e) => nodo.replaceChildren(caja("aviso", `No se pudo leer configuracion.json: ${e.message}`)));
  return [nodo];
}

// ---------------------------------------------------------------- pantalla

// Las pestañas, agrupadas por nivel: lo del semestre, lo de Tests, lo de
// Tareas, lo de la IA y lo que vale para todos los semestres. Los ids son los
// de siempre: van en la dirección (#datos/<id>) y otras páginas enlazan a ellos.
const SECCIONES = [
  ["Semestre", [
    ["alumnos", "Alumnos", () => [editorCsv(RUTAS.alumnos,
      { alGuardar: recalcularReporteria, revisar: revisarAlumnos, bloqueo: bloqueoDeGrupos })]],
    ["historial", "Historial", vistaHistorial],
  ]],
  ["Tests", [
    ["preguntas", "Preguntas", vistaPreguntas],
    ["correccion", "Corrección", vistaCorreccion],
    ["rubricas", "Rúbricas", () => vistaRubricas({ semestre, instancia: semanaPreguntas,
      alElegir: (n) => { semanaPreguntas = n; history.replaceState(null, "", `#datos/rubricas/${n}`); },
      alCambiar: (hay) => { sinGuardar = hay; } })],
    ["criterios", "Criterios", () => [vistaCriterios({ semestre,
      alCambiar: (hay) => { sinGuardar = hay; },
      alGuardar: async () => { archivos = await api(`/api/archivos/${encodeURIComponent(semestre)}`); } })]],
    ["semestre", "Notas y correo", vistaSemestre],
  ]],
  ["Tareas", [
    ["entregas", "Entregas", vistaEntregas],
    ["feedback", "Feedback", vistaFeedback],
    ["contexto", "Contexto", vistaContexto],
    ["tolerancias", "Escala y tolerancias", vistaTolerancias],
  ]],
  ["IA", [
    ["prompts", "Prompts", vistaPrompts],
    ["probar", "Probar criterio", () => vistaProbarCriterio({ semestre, archivos, alCambiar: (hay) => { sinGuardar = hay; } })],
    ["modelo", "Modelo y tutoría", vistaModelo],
  ]],
  ["Todos los semestres", [
    ["parametros", "General", vistaGeneral],
  ]],
];
// Las que no dependen del semestre elegido: se ven aunque no haya ninguno.
const SIN_SEMESTRE = new Set(["parametros", "modelo"]);
// Todas, también las de un módulo apagado: una dirección directa a una de esas muestra el aviso.
const PESTANAS = SECCIONES.flatMap(([, ps]) => ps);

/** Los módulos encendidos, según los parámetros cargados (modulos.js). */
const activosAhora = () => leerModulos(valor("MODULOS"));
/** Los que se ven en Configuración: los encendidos, con Probar criterio o Rúbricas según la corrección. */
const activosVista = () => conCorreccion(activosAhora(), correccion);

/**
 * En lugar de una pestaña que no se ve: el módulo apagado o, si es de la
 * otra forma de corregir, eso y dónde se cambia.
 */
function avisoOculta(id) {
  const modulo = moduloDePestana("datos", id);
  const otra = textoOtraCorreccion(modulo);
  if (!otra) return avisoApagado(modulo);
  if (!seMuestra(activosAhora(), "tests")) return avisoApagado("tests");
  return caja("info", el("span", {}, `${otra} `, el("a", { href: "#datos/correccion" }, "Se cambia en Tests › Corrección"), "."));
}

// La barra dibujada: al guardar Módulos activos se reemplaza sin redibujar la página.
let barraDatos = null;
function pestanasDatos() {
  return barraPestanas({
    etiqueta: "Secciones de datos", actual: sub, alElegir: irA,
    grupos: seccionesConfiguracion(SECCIONES, activosVista())
      .map(([rotulo, ps]) => ({ rotulo, pestanas: ps.map(([id, titulo]) => ({ id, titulo })) })),
  });
}

function dibujar() {
  // Cada pestaña lee configuracion.json de nuevo y parte sin cambios pendientes.
  confVista = null;
  parametrosSinGuardar.clear();
  const actual = PESTANAS.find(([id]) => id === sub) || PESTANAS[0];
  sub = actual[0];
  const [, , vista] = actual;
  const conSemana = conInstancia(sub) && (sub !== "preguntas" || modoPreguntas === "semana") && semanaPreguntas
    ? `/${semanaPreguntas}` : "";
  history.replaceState(null, "", `#datos/${sub}${conSemana}`);
  const sinSemestre = !semestre && !SIN_SEMESTRE.has(sub);
  const apagada = !pestanaVisible(activosVista(), "datos", sub);
  barraDatos = pestanasDatos();
  app.replaceChildren(
    ...cabecera(),
    barraDatos,
    ...(apagada ? [avisoOculta(sub)]
      : sinSemestre ? [caja("info", "Cree o elija un semestre arriba para cargar sus datos.")]
        : vista().filter(Boolean)));
}

async function cargar() {
  try {
    const [lista, params] = await Promise.all([api("/api/semestres"), api("/api/parametros")]);
    semestres = lista;
    parametros = Object.fromEntries(params.map((p) => [p.clave, p]));
    semestre = semestres.find((s) => s.activo)?.id ?? null;
    archivos = semestre ? await api(`/api/archivos/${encodeURIComponent(semestre)}`) : [];
    // Sin poder leerla, como si no estuviera: con pauta.
    correccion = semestre ? (await cargarConfiguracion(semestre).catch(() => null))?.correccion || "pauta" : "pauta";
    sinGuardar = false;
    dibujar();
  } catch (e) {
    app.replaceChildren(caja("aviso", `No se pudo cargar la página: ${e.message}`));
  }
}

cargar();
