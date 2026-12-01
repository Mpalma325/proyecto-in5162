// Reportería del curso: la misma pantalla de inicio de Streamlit, en web.
//
// Los cálculos no están acá. La página carga modulos/datos/agregaciones.py y lo
// corre con Pyodide, así que cada número sale de la misma función de Python que
// usa Streamlit. Este archivo solo trae datos, pide cálculos y dibuja.
// La excepción es la franja de la semana en curso, que es solo contar filas de
// la última semana enviada y no existe en Streamlit (ver semanaActual()).
//
// Las pestañas de un módulo apagado en MODULOS (modulos.js) no aparecen: sin
// «Analizar las respuestas», Originalidad y Correlaciones; sin el experimento,
// Grupos y su filtro; sin «Seguir el avance», Curso.
//
// Dudas (dudas.js) no depende de ningún módulo: lista lo que los alumnos
// preguntaron sobre su corrección, de Tests y de Tareas, y lo que les respondió
// la IA, o que espera a una persona. Sale de log_envios.csv, como Ajustes.

import {
  api, avisoApagado, barraPestanas, caja, confirmar, el, esOscuro, evaluacionDeTexto, modulosActivos, navegacion,
  normalizar, pedirTrabajo, respuestaLegible, seguirTrabajo, textoHtml, vistaCorreo,
} from "./comun.js";
import { ajustesDe, listaDeAjustes, textoAjuste } from "./ajustes.js";
import { descargar, exportarCsv, leerCsv } from "./csv.js";
import { dudasDe, ESPERA, listaDeDudas, RESPONDIDA, textoFicha } from "./dudas.js";
import { tardiasDelLog, textoTardia } from "./llegadas.js";
import {
  ARCHIVO as ARCHIVO_ESCALA, dominioNotas as dominioEscala, leerEscala, limitesAjuste, POR_DEFECTO, problemaNota,
  texto as textoNota,
} from "./escala.js";
import { cargarConfiguracion } from "./configuracion.js";
import { esLegado as sonLosDeAntes, grupoEfectivo, LEGADO, nombreGrupo, resolverGrupo } from "./grupos.js";
import { moduloDePestana, pestanaVisible, seMuestra } from "./modulos.js";
import { asuntoDe, conGrupos as preguntasConGrupos, esLegado, ladoDe, leerSemana, nombreDe, semanasDe } from "./preguntas.js";
import { cuerpoAviso } from "./revision.js";
import { seccionSabana } from "./sabana.js";
import { expressionInterpreter } from "./vega-interpreter.js";

document.getElementById("nav")?.replaceWith(navegacion());

const ALTO = 260;
// Misma rampa que app/main.py: la originalidad es una escala ordenada, así que
// va en un solo tono de claro a oscuro, pegado al nivel y no al orden de aparición.
const RAMPA_CLARA = ["#d6e4f5", "#a9c7ea", "#6ea8db", "#3d82c4", "#1a5490"];
// En modo oscuro la rampa va al revés en luminosidad: el nivel alto sigue siendo
// el que más contrasta con el fondo, y el más bajo no se funde con él.
const RAMPA_OSCURA = ["#4a72a3", "#5f8bc0", "#7aa9dd", "#a3c6ec", "#cfe2f7"];
const SIN_NIVEL = "#9e9e9e";
const MEDIA_OSCURO = matchMedia("(prefers-color-scheme: dark)");
const MEDIA_ANGOSTA = matchMedia("(max-width: 720px)");
const rampa = () => (esOscuro() ? RAMPA_OSCURA : RAMPA_CLARA);

// Las pestañas, agrupadas por nivel con un rótulo encima (barraPestanas, como
// Configuración): el avance de cada alumno y del curso, el análisis de las
// respuestas y lo que gestiona el equipo. Descargar datos es un botón de la
// cabecera que abre el panel lateral; #Descargar sigue sirviendo de enlace.
const GRUPOS_PESTANAS = [
  { rotulo: "Avance", pestanas: [{ id: "Alumnos" }, { id: "Curso" }] },
  { rotulo: "Análisis", pestanas: [{ id: "Originalidad" }, { id: "Correlaciones" }, { id: "Grupos" }] },
  { rotulo: "Gestión", pestanas: [{ id: "Pendientes" }, { id: "Dudas" }, { id: "Ajustes", etiqueta: "Ajustes de nota" }] },
];
const PESTANAS = GRUPOS_PESTANAS.flatMap((g) => g.pestanas);

const app = document.getElementById("app");
// Los módulos encendidos (modulos.js); hasta leerlos, todos.
let activos = null;
const seVe = (id) => !activos || pestanaVisible(activos, "resultados", id);
const conGrupos = () => !activos || seMuestra(activos, "experimento");
const conAnalisis = () => !activos || seMuestra(activos, "analisis");
const estado = {
  semestres: [], semestre: null, activo: null,
  items: [], grupos: [], selItems: new Set(), selGrupos: new Set(),
  // Los grupos del semestre (configuracion.json, grupos.js). Con la lista, la
  // columna Grupo del panel llega con la clave (g3) y se muestra con su nombre.
  listaGrupos: LEGADO,
  semanasAbiertas: new Map(), // correo -> semanas abiertas en su ficha
  pestana: "Alumnos", alumno: null,
  // Resultados › Dudas: el estado elegido («todas», RESPONDIDA o ESPERA) y, al
  // llegar desde una ficha, el alumno.
  dudas: { filtro: "todas", alumno: null },
  // preguntas.csv del semestre, para mostrar en la ficha lo que se le preguntó a cada uno.
  preguntas: null,
  // correo_correccion.md, que envuelve la corrección del agente en el correo.
  plantillaCorreccion: null,
  // Filas del semestre tal como llegan (solo las del roster, como en Python).
  filas: [],
  // La última semana enviada (semanaActual), sobre todo el semestre.
  semana: null,
  // escala_notas.json del semestre (sin el archivo, 4,0–7,0): ejes, histograma y ajuste.
  escala: POR_DEFECTO,
  filtrosAbiertos: null, ordenAlumnos: null, busquedaAlumnos: "", irAFicha: false,
  // Correlaciones: si se mira por alumno o por respuesta, y el par elegido en cada caso.
  correlacion: { unidad: "alumno", alumno: ["NotaMedia", "TasaRespuesta"], respuesta: ["Nota", "Palabras"] },
};
let py = null;

// ---------------------------------------------------------------- utilidades

const hay = (v) => v !== null && v !== undefined;
/** 5.55 -> "5,55"; con un decimal fijo por defecto, como se escriben las notas. */
const numero = (v, decimales = 1) => (hay(v)
  ? Number(v).toLocaleString("es-CL", { minimumFractionDigits: decimales, maximumFractionDigits: decimales })
  : "—");
const entero = (v) => (hay(v) ? Number(v).toLocaleString("es-CL") : "—");
const plural = (n, uno, varios) => `${entero(n)} ${n === 1 ? uno : varios}`;
const posicion = (item) => estado.items.indexOf(item);

/**
 * Un indicador. Lo que explica el número va en `sub`, visible siempre: en un
 * celular no hay mouse para leer un title. `accion` es el texto del enlace.
 */
function kpi({ etiqueta, valor, sub = null, accion = null, alClic = null }) {
  const lineas = [sub].flat().filter(Boolean);
  return el("div", {
    class: alClic ? "kpi clic" : "kpi", onclick: alClic,
    role: alClic ? "button" : null, tabindex: alClic ? "0" : null,
    onkeydown: alClic ? (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); alClic(); } } : null,
  },
    el("div", { class: "etiqueta" }, etiqueta),
    el("div", { class: "valor" }, hay(valor) ? valor : "—"),
    lineas.map((l) => el("div", { class: "sub" }, l)),
    accion ? el("div", { class: "accion" }, accion) : null);
}

/**
 * Un gráfico en su tarjeta: el título y lo que pasa al hacer clic van arriba,
 * a la vista; la explicación de cómo leerlo, abajo.
 */
function tarjeta(titulo, nodo, { pista = null, pie = null } = {}) {
  if (!nodo) return null;
  const esGrafico = nodo instanceof Node && nodo.classList.contains("grafico");
  return el("div", { class: "tarjeta" },
    titulo ? el("h3", { class: "titulo-grafico" }, titulo,
      pista && esGrafico ? el("span", { class: "clic" }, pista) : null) : null,
    nodo,
    pie && esGrafico ? el("p", { class: "pie-grafico" }, pie) : null);
}


// Cómo se llaman en pantalla las columnas de las tablas que vienen de agregaciones.py.
const TITULOS = {
  Item: "Semana", Casillas: "Casillas", Enviados: "Enviados", EnviosSinRegistro: "Envíos sin registro",
  Respondieron: "Respondieron", SinResponder: "Sin responder", Evaluados: "Evaluados",
  PendientesEvaluar: "Pendientes de evaluar", TasaRespuesta: "% de respuesta", NotaMedia: "Nota media",
  NotaMin: "Nota mín.", NotaMax: "Nota máx.", Porcentaje: "%", Nivel: "Nivel", Desviacion: "Desv. estándar",
};

// ---------------------------------------------------------------- semanas e instancias
// En un semestre del formato nuevo (preguntas.csv con Instancia) el docente ve
// «Control 2», no el id que va en Item. En uno antiguo, «Semana 4» como siempre.

const formatoNuevo = () => Boolean(estado.preguntas) && !esLegado(estado.preguntas);
/** «Semana» o «Instancia»: el título de la columna y de los ejes. */
const palabraItem = () => (formatoNuevo() ? "Instancia" : "Semana");
/** «Control 2», o «Semana 4» en el formato antiguo. */
function rotuloItem(item) {
  if (!formatoNuevo()) return `Semana ${item}`;
  const s = leerSemana(estado.preguntas, Number(item));
  return s ? nombreDe(s) : `Instancia ${item}`;
}
/** «semana»/«semanas» o «instancia»/«instancias», para contar. */
const unidad = (n) => (formatoNuevo() ? (n === 1 ? "instancia" : "instancias") : (n === 1 ? "semana" : "semanas"));
/** «semanas ya evaluadas» o «instancias ya evaluadas». */
const yaEvaluadas = () => `${unidad(2)} ya evaluadas`;
/** Para meterlo en una frase: «la semana 4» o «Control 2». */
const mencionItem = (item) => (formatoNuevo() ? rotuloItem(item) : `la semana ${item}`);
/** «Semanas 3, 4» o «Control 2, Control 3». */
const listaItems = (items) => (formatoNuevo() ? items.map(rotuloItem).join(", ")
  : `${items.length === 1 ? "Semana" : "Semanas"} ${items.join(", ")}`);

/**
 * El eje de las semanas: en el formato nuevo, con el nombre de cada instancia
 * en vez del id (labelExpr, que corre el intérprete de vega-interpreter.js).
 */
function ejeItem(extra = {}) {
  if (!formatoNuevo()) return { title: "Semana", ...extra };
  const nombres = Object.fromEntries(semanasDe(estado.preguntas).map((x) => [String(x.numero), x.nombre]));
  return { ...extra, title: "Instancia",
    axis: { ...(extra.axis || {}), labelExpr: `(${JSON.stringify(nombres)})[datum.label] || datum.label` } };
}

function tabla(filas, columnas = null) {
  if (!filas.length) return el("p", { class: "tenue" }, "Sin filas.");
  const cols = columnas || Object.keys(filas[0]);
  return el("div", { class: "tabla-envoltura" },
    el("table", {},
      el("thead", {}, el("tr", {}, cols.map((c) => el("th", {}, c === "Item" ? palabraItem() : TITULOS[c] || c)))),
      el("tbody", {}, filas.map((f) =>
        el("tr", {}, cols.map((c) => el("td", {}, c === "Item" && formatoNuevo() ? rotuloItem(f[c]) : formatear(f[c]))))))));
}

function formatear(v) {
  if (v === null || v === undefined) return "";
  if (typeof v === "boolean") return v ? "sí" : "no";
  if (Array.isArray(v)) return v.join(", ");
  // Con coma y a lo más dos decimales, como el resto de la página.
  if (typeof v === "number") return v.toLocaleString("es-CL", { maximumFractionDigits: 2 });
  return v;
}

function desplegable(titulo, ...contenido) {
  return el("details", {}, el("summary", {}, titulo), el("div", { class: "contenido" }, contenido));
}

function haceCuanto(iso) {
  if (!iso) return null;
  const min = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (Number.isNaN(min)) return null;
  if (min < 1) return "recién";
  if (min < 60) return `hace ${min} min`;
  const h = Math.round(min / 60);
  if (h < 48) return `hace ${h} h`;
  return `hace ${Math.round(h / 24)} días`;
}

const fechaValida = (iso) => {
  const d = new Date(iso);
  return iso && !Number.isNaN(d.getTime()) ? d : null;
};
const fechaLarga = (d) => d.toLocaleDateString("es-CL", { day: "numeric", month: "long" });
const fechaHora = (d) => d.toLocaleString("es-CL", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });

/**
 * La corrección como le llegó al alumno: dentro de correo_correccion.md si el
 * semestre lo tiene, con el asunto del hilo. El cuerpo enviado no se guarda,
 * así que se rearma con la plantilla de hoy. Las recuperadas del buzón son
 * texto, y se les rearma el formato del correo.
 */
function correoEvaluacion(c) {
  // Lo mismo que _normalizar_html_gpt y _construir_cuerpo_correccion (evaluar.py).
  let evaluacion = String(c.EvaluacionIA).trim();
  if (evaluacion.startsWith("```")) evaluacion = evaluacion.replace(/^```(?:html)?\s*/, "").replace(/\s*```$/, "").trim();
  const html = /<(p|br|b|strong|hr|div)\b/i.test(evaluacion);
  const plantilla = html ? estado.plantillaCorreccion : null;
  // Sin nombre en el roster, el panel pone el correo en Nombre; Python escribía "estudiante".
  const nombre = (c.Nombre && c.Nombre !== c.Correo && c.Nombre.trim().split(/\s+/)[0]) || "estudiante";
  const semana = estado.preguntas ? leerSemana(estado.preguntas, Number(c.Item)) : null;
  return vistaCorreo({
    asunto: semana ? `Re: ${asuntoDe(semana)}` : "",
    para: c.Correo, nombre: c.Nombre, html: true,
    // Con función: como texto de reemplazo, un "$&" o "$'" de la evaluación se interpretaría.
    cuerpo: plantilla ? plantilla.replaceAll("{NOMBRE}", () => textoHtml(nombre))
      .replaceAll("{EVALUACION}", () => evaluacion)
      : html ? evaluacion : evaluacionDeTexto(evaluacion, estado.escala),
  }, {
    aviso: plantilla ? "Rearmado con la plantilla actual: el saludo o el pie pueden diferir de lo enviado."
      : html ? null : "Recuperado del buzón como texto: el formato es aproximado.",
  });
}

// ---------------------------------------------------------------- gráficos

/** Los colores del tema que está viendo la persona, leídos de estilos.css. */
function colores() {
  const css = getComputedStyle(document.documentElement);
  const v = (n) => css.getPropertyValue(n).trim();
  const oscuro = esOscuro();
  return {
    texto: v("--texto"), tenue: v("--tenue"), linea: v("--linea"), caja: v("--caja"),
    acento: v("--acento"), ok: v("--ok"), rojo: oscuro ? "#ef7a7a" : "#c62828",
  };
}

function temaVega() {
  const c = colores();
  return {
    background: null,
    title: { color: c.texto, subtitleColor: c.tenue, fontSize: 14, anchor: "start" },
    axis: { labelColor: c.tenue, titleColor: c.tenue, gridColor: c.linea, domainColor: c.linea, tickColor: c.linea },
    // Etiquetas horizontales: giradas, las categorías largas ("Muy Baja") se
    // cortaban o desaparecían por superposición.
    axisX: { labelAngle: 0, labelOverlap: "greedy" },
    legend: { labelColor: c.tenue, titleColor: c.tenue },
    view: { stroke: null },
    // El azul por defecto de Vega no cambia con el tema; el acento del sitio sí.
    // Control y Tratamiento con los mismos colores que en el editor de preguntas.
    mark: { color: c.acento },
    range: { category: [c.acento, c.ok, "#e08a5f", c.tenue] },
  };
}

/**
 * Dibuja un gráfico. Si recibe `alClic`, cada barra o punto es clickeable y
 * llama a esa función con los datos de lo que se tocó.
 */
// Números de los ejes como en el resto de la página: 4,5 y 1.200.
const FORMATO_CL = { decimal: ",", thousands: ".", grouping: [3], currency: ["$", ""] };

function grafico(spec, alClic = null) {
  const nodo = el("div", { class: "grafico" });
  const config = temaVega();
  if (alClic) config.mark = { ...config.mark, cursor: "pointer" };
  const completo = {
    $schema: "https://vega.github.io/schema/vega-lite/v6.json",
    width: "container",
    autosize: { type: "fit", contains: "padding" },
    config,
    ...spec,
  };
  // Se dibuja cuando el nodo ya está en la página, para que tome su ancho.
  requestAnimationFrame(async () => {
    // ast + expr: las expresiones de Vega se interpretan en vez de compilarse con eval, que la CSP no deja.
    const { view } = await vegaEmbed(nodo, completo, { actions: false, renderer: "svg", formatLocale: FORMATO_CL,
      ast: true, expr: expressionInterpreter });
    if (alClic) {
      view.addEventListener("click", (_evento, item) => {
        if (item && item.datum && !Array.isArray(item.datum)) alClic(item.datum);
      });
    }
  });
  return nodo;
}

const campo = (field, type, extra = {}) => ({ field, type, ...extra });
// Un eje que cuenta cosas: sin fracciones (0,2 evaluaciones no existe).
const EJE_CONTEO = { tickMinStep: 1, format: "d" };
const tooltips = (campos) => campos.filter((c) => c !== "Item" || !formatoNuevo()).map((c) => ({ field: c }));

/**
 * Eje de notas ajustado a los datos, dentro de la escala del semestre (escala.js).
 * Con 4–7: medio punto de margen, entre 1 y 7, como siempre.
 */
const dominioNotas = (valores) => dominioEscala(valores.filter(hay), estado.escala);

/**
 * Serie por semana, como `_linea` de main.py. Todas las semanas quedan en el
 * eje aunque no tengan valor (la última puede no tener notas todavía). La
 * semana en curso va con punto hueco y el tramo que llega a ella, punteado.
 */
function linea(filas, y, tituloEje, { dominio = null, alClic = null, enCurso = null } = {}) {
  const datos = filas.filter((f) => hay(f[y]));
  if (!datos.length) return null;
  const c = colores();
  const semanas = filas.map((f) => f.Item);
  const i = enCurso ? datos.findIndex((f) => f.Item === enCurso) : -1;
  const cerradas = i >= 0 ? datos.filter((f) => f.Item !== enCurso) : datos;
  const tramo = i > 0 ? [datos[i - 1], datos[i]] : [];
  return grafico({
    height: ALTO,
    encoding: {
      x: campo("Item", "ordinal", ejeItem({ scale: { domain: semanas } })),
      y: campo(y, "quantitative", { title: tituloEje, scale: dominio ? { domain: dominio } : { zero: false } }),
      tooltip: tooltips(Object.keys(filas[0])),
    },
    layer: [
      { data: { values: cerradas }, mark: { type: "line" } },
      tramo.length ? { data: { values: tramo }, mark: { type: "line", strokeDash: [4, 4] } } : null,
      {
        data: { values: datos }, mark: { type: "point", filled: true, size: 60, opacity: 1, strokeWidth: 2 },
        encoding: {
          fill: i >= 0
            ? { condition: { test: `datum.Item === ${JSON.stringify(enCurso)}`, value: c.caja }, value: c.acento }
            : { value: c.acento },
          stroke: { value: c.acento },
        },
      },
    ].filter(Boolean),
  }, alClic);
}

function escalaOriginalidad(filasConNivel) {
  const etiquetas = filasConNivel.map((f) => f.Originalidad);
  const rango = filasConNivel.map((f) => (f.Nivel ? rampa()[f.Nivel - 1] : SIN_NIVEL));
  return { etiquetas, escala: { domain: etiquetas, range: rango } };
}

// ---------------------------------------------------------------- Python

// Las filas del semestre se cargan una vez en Python y quedan ahí; cada cálculo
// trabaja sobre la vista filtrada, en vez de mandar todo de vuelta en cada uno.
const PUENTE = `
import json
_TODAS, _VISTA = [], []

def _cargar(j):
    global _TODAS
    _TODAS = [f for f in json.loads(j) if f.get("EnRoster")]
    # JSON no distingue 7 de 7.0, y al pasar por JavaScript las notas enteras
    # llegan como int. En Python la nota es siempre float: sin esto la página
    # mostraría "7" donde Streamlit muestra "7.0".
    for f in _TODAS:
        for c in ("Nota", "NotaModelo", "Logro"):
            if f.get(c) is not None:
                f[c] = float(f[c])
    return json.dumps({"items": items(_TODAS), "grupos": grupos(_TODAS)})

def _filtrar(items_j, grupos_j):
    global _VISTA
    _VISTA = filtrar(_TODAS, items=json.loads(items_j), grupos=json.loads(grupos_j))
    return len(_VISTA)

def _calc(nombre):
    return json.dumps(globals()[nombre](_VISTA), ensure_ascii=False)

def _ficha(correo):
    return json.dumps(ficha(correo, _VISTA), ensure_ascii=False)

def _ficha_todas(correo):
    # La ficha muestra todo lo del alumno, sin los filtros de arriba: si no, había
    # que volver a marcar semanas para ver lo que ya estaba.
    return json.dumps(ficha(correo, filtrar(_TODAS, grupos=None)), ensure_ascii=False)

def _casillas(criterio_j):
    filas = casillas(_VISTA, **json.loads(criterio_j))
    # El nivel lo calcula Python, que es donde vive la escala, para pintar la
    # etiqueta con el mismo tono que los gráficos.
    return json.dumps([{**f, "Nivel": nivel_originalidad(f.get("Originalidad"))} for f in filas],
                      ensure_ascii=False)

def _vista():
    return json.dumps(_VISTA, ensure_ascii=False)
`;

async function iniciarPython() {
  py = await loadPyodide();
  const codigo = await (await fetch("/py/agregaciones.py", { cache: "no-store" })).text();
  py.runPython(codigo);
  py.runPython(PUENTE);
}

function llamar(nombre, ...args) {
  const f = py.globals.get(nombre);
  try {
    const r = f(...args);
    return typeof r === "string" ? JSON.parse(r) : r;
  } finally {
    f.destroy();
  }
}
const calc = (nombre) => llamar("_calc", nombre);

// ---------------------------------------------------------------- datos


/** Los valores de Grupo en el orden de la lista del semestre; los que no son de ella, al final. */
function ordenGrupos(valores) {
  const lugar = (v) => {
    const i = estado.listaGrupos.indexOf(resolverGrupo(v, estado.listaGrupos));
    return i < 0 ? estado.listaGrupos.length : i;
  };
  return [...valores].sort((a, b) => lugar(a) - lugar(b) || String(a).localeCompare(String(b)));
}

/** Cómo se muestra un grupo en un título: «Tratamiento» aunque el panel diga «tratamiento». */
const tituloGrupo = (v) => resolverGrupo(v, estado.listaGrupos)?.nombre ?? String(v);

async function cargarSemestre(id) {
  estado.semestre = id;
  estado.alumno = null;
  const [filas, textoEscala, conf] = await Promise.all([
    api(`/api/panel/${encodeURIComponent(id)}`),
    fetch(`/api/archivo/${encodeURIComponent(id)}/${ARCHIVO_ESCALA}`, { cache: "no-store" })
      .then((r) => (r.ok ? r.text() : null)).catch(() => null),
    cargarConfiguracion(id).catch(() => null),
  ]);
  // La escala va a Python antes de calcular: los tramos del histograma salen de ella.
  estado.escala = leerEscala(textoEscala).escala;
  llamar("usar_escala", Number(estado.escala.minima), Number(estado.escala.maxima));
  // Con la lista de grupos, Python recibe el nombre de cada grupo: los filtros,
  // los gráficos y las tablas lo muestran tal cual. La clave queda en ClaveGrupo.
  estado.listaGrupos = conf?.grupos ?? LEGADO;
  if (!sonLosDeAntes(estado.listaGrupos)) {
    for (const f of filas) Object.assign(f, { ClaveGrupo: f.Grupo, Grupo: nombreGrupo(f.Grupo, estado.listaGrupos) });
  }
  const meta = llamar("_cargar", JSON.stringify(filas));
  estado.items = meta.items;
  estado.grupos = ordenGrupos(meta.grupos);
  estado.selItems = new Set(meta.items);
  estado.selGrupos = new Set(estado.grupos);
  estado.filas = filas.filter((f) => f.EnRoster);
  estado.semana = semanaActual(estado.filas, estado.items);
  estado.preguntas = null;
  estado.plantillaCorreccion = null;
  fetch(`/api/archivo/${encodeURIComponent(id)}/tests_semanales/prompts/correo_correccion.md`, { cache: "no-store" })
    .then((r) => (r.ok ? r.text() : ""))
    .then((texto) => {
      if (!texto || estado.semestre !== id) return;
      estado.plantillaCorreccion = texto;
      if (estado.pestana === "Alumnos") dibujarPestana();
    })
    .catch(() => {});
  fetch(`/api/archivo/${encodeURIComponent(id)}/tests_semanales/data/preguntas.csv`, { cache: "no-store" })
    .then((r) => (r.ok ? r.text() : ""))
    .then((texto) => {
      if (!texto || estado.semestre !== id) return;
      estado.preguntas = preguntasConGrupos(leerCsv(texto), estado.listaGrupos);
      // En el formato nuevo, los filtros, ejes y títulos pasan del id al nombre
      // de cada instancia: se redibuja la página entera, no solo la pestaña.
      if (formatoNuevo()) dibujar();
      else if (estado.pestana === "Alumnos") dibujarPestana();
    })
    .catch(() => {});
}

/**
 * La última semana enviada, sobre todo el semestre (sin los filtros): cuántos
 * la recibieron, respondieron y tienen nota. Si todavía no tiene ninguna nota
 * se trata como "en curso": a quienes les falta responder no están atrasados,
 * todavía pueden hacerlo. Usa los mismos criterios que agregaciones.py.
 */
function semanaActual(filas, items) {
  for (let i = items.length - 1; i >= 0; i--) {
    const item = items[i];
    const sub = filas.filter((f) => f.Item === item);
    const enviados = sub.filter((f) => f.Enviado);
    if (!enviados.length) continue;
    const respondieron = sub.filter((f) => f.Respondio).length;
    const evaluados = sub.filter((f) => hay(f.Nota)).length;
    // En modo revisión una instancia ya corregida no tiene notas hasta que se
    // aprueban: deja de estar en curso cuando hay algo corregido o descartado.
    const corregidos = sub.filter((f) => hay(f.Nota) || f.PorRevisar || f.Descartada).length;
    const fechas = enviados.map((f) => fechaValida(f.FechaEnvio)).filter(Boolean).sort((a, b) => a - b);
    return {
      item, enviados: enviados.length, respondieron, evaluados, enCurso: corregidos === 0,
      enviada: fechas.length ? fechas[fechas.length - 1] : null,
      sinResponder: sub.filter((f) => f.Enviado && !f.Respondio),
      sinNota: sub.filter((f) => f.Respondio && !hay(f.Nota)),
    };
  }
  return null;
}

/** El ítem de la semana en curso, o null si la última enviada ya tiene notas. */
const itemEnCurso = () => (estado.semana && estado.semana.enCurso ? estado.semana.item : null);

// ---------------------------------------------------------------- detalle

function colorOriginalidad(nivel) {
  const fondo = nivel ? rampa()[nivel - 1] : SIN_NIVEL;
  return `background:${fondo};color:${textoSobre(fondo)}`;
}

/** Blanco o casi negro, el que más contraste tenga sobre ese fondo. */
function textoSobre(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((u) => (u <= 0.03928 ? u / 12.92 : ((u + 0.055) / 1.055) ** 2.4));
  const l = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return 1.05 / (l + 0.05) >= (l + 0.05) / 0.061 ? "#ffffff" : "#1c1b1a";
}

function irAFicha(correo) {
  cerrarDetalle();
  estado.pestana = "Alumnos";
  estado.alumno = correo;
  estado.irAFicha = true;
  history.replaceState(null, "", "#Alumnos");
  dibujar();
}

function tarjetaCasilla(c) {
  const nota = c.NotaTexto || (c.Respondio ? "sin nota" : "sin responder");
  return el("details", { class: "casilla" },
    el("summary", {},
      el("span", { class: "nombre" }, c.Nombre),
      el("span", { class: "nota" }, nota),
      el("span", { class: "orig" },
        c.Originalidad ? el("span", { class: "etiqueta-orig", style: colorOriginalidad(c.Nivel) }, c.Originalidad) : null),
      el("span", { class: "meta" }, `${formatoNuevo() ? rotuloItem(c.Item) : `semana ${c.Item}`} · ${c.Grupo || "sin grupo"}`)),
    el("div", { class: "contenido" },
      c.Respuesta
        ? [el("p", {}, el("strong", {}, "Lo que respondió")), el("div", { class: "respuesta" }, respuestaLegible(c.Respuesta))]
        : el("p", { class: "tenue" }, c.Respondio ? "No hay texto de respuesta guardado."
          : formatoNuevo() ? "No respondió." : "No respondió esta semana."),
      c.EvaluacionIA
        ? el("div", { class: "evaluacion" }, el("p", {}, el("strong", {}, "El correo que recibió")),
          correoEvaluacion(c))
        : null,
      el("button", { class: "ir-ficha", type: "button", onclick: () => irAFicha(c.Correo) },
        "Ver su ficha completa →")));
}

/** "Copiar los 12 correos", separados por coma para pegarlos en el destinatario. */
function botonCopiar(correos) {
  const texto = correos.length === 1 ? "Copiar el correo" : `Copiar los ${correos.length} correos`;
  const boton = el("button", { class: "secundario", type: "button" }, texto);
  boton.addEventListener("click", async () => {
    const lista = correos.join(", ");
    try {
      await navigator.clipboard.writeText(lista);
    } catch {
      // Sin permiso para el portapapeles: se muestran para copiarlos a mano.
      window.prompt("Copie los correos:", lista);
      return;
    }
    boton.textContent = correos.length === 1 ? "Correo copiado" : `${correos.length} correos copiados`;
    setTimeout(() => { boton.textContent = texto; }, 2500);
  });
  return boton;
}

/**
 * Quienes no respondieron, una línea por alumno con sus semanas: la misma
 * persona no se repite una vez por semana. Primero a quienes les faltan más.
 */
function listaPorAlumno(lista, enCurso = itemEnCurso()) {
  const gente = new Map();
  for (const c of lista) {
    if (!gente.has(c.Correo)) gente.set(c.Correo, { Nombre: c.Nombre, Correo: c.Correo, Grupo: c.Grupo, semanas: [] });
    gente.get(c.Correo).semanas.push(c.Item);
  }
  const orden = [...gente.values()]
    .map((g) => ({ ...g, semanas: [...new Set(g.semanas)].sort((a, b) => posicion(a) - posicion(b)) }))
    .sort((a, b) => b.semanas.length - a.semanas.length || a.Nombre.localeCompare(b.Nombre, "es"));
  const semanas = (s) => {
    const marca = (x, texto) => (x === enCurso ? `${texto} (en curso)` : texto);
    return formatoNuevo() ? s.map((x) => marca(x, rotuloItem(x))).join(", ")
      : `${unidad(s.length)} ` + s.map((x) => marca(x, String(x))).join(", ");
  };
  return el("div", { class: "por-alumno" },
    el("div", { class: "acciones" }, botonCopiar(orden.map((g) => g.Correo)),
      el("span", { class: "tenue" }, plural(orden.length, "alumno", "alumnos"))),
    el("ul", { class: "lista-alumnos" }, orden.map((g) => el("li", {},
      el("div", {}, el("strong", {}, g.Nombre), el("div", { class: "meta" }, `${g.Grupo || "sin grupo"} · ${g.Correo}`)),
      el("div", { class: "semanas" }, semanas(g.semanas)),
      el("button", { class: "ir-ficha", type: "button", onclick: () => irAFicha(g.Correo) }, "Ver ficha →")))));
}

function cerrarDetalle() {
  document.querySelectorAll(".cajon, .fondo-cajon").forEach((n) => n.remove());
}

/**
 * Abre el panel lateral con las casillas que hay detrás de lo que se tocó.
 * `lista` reemplaza a la que calcula Python (la franja de la semana, que no
 * usa los filtros) y `excluirItem` saca una semana (la que está en curso).
 */
function abrirDetalle(titulo, criterio, { lista = null, excluirItem = null } = {}) {
  cerrarDetalle();
  let casillas = lista ?? llamar("_casillas", JSON.stringify(criterio));
  if (excluirItem !== null) casillas = casillas.filter((c) => c.Item !== excluirItem);
  const personas = new Set(casillas.map((c) => c.Correo)).size;
  const porAlumno = criterio.estado === "sin_responder";
  let resumen;
  if (porAlumno) {
    // Si a cada uno le falta una sola semana, contar semanas no agrega nada.
    resumen = casillas.length === personas ? plural(personas, "alumno", "alumnos")
      : `${plural(personas, "alumno", "alumnos")} · ${plural(casillas.length, unidad(1), unidad(2))} sin `
        + "responder en total";
  } else {
    const base = casillas.length === personas
      ? plural(casillas.length, "alumno", "alumnos")
      : `${entero(casillas.length)} respuestas de ${plural(personas, "alumno", "alumnos")}`;
    const conNota = casillas.some((c) => hay(c.Nota));
    resumen = [base, conNota ? "de menor a mayor nota" : null].filter(Boolean).join(" · ");
  }
  abrirPanel(titulo, resumen, !casillas.length ? el("p", { class: "tenue" }, "No hay casillas con ese criterio.")
    : porAlumno ? listaPorAlumno(casillas) : casillas.map(tarjetaCasilla));
}

/** El panel lateral: título, una línea debajo y el contenido, con su botón Cerrar. */
function abrirPanel(titulo, resumen, contenido) {
  cerrarDetalle();
  const cerrar = el("button", { class: "cerrar", type: "button", onclick: cerrarDetalle }, "Cerrar");
  const fondo = el("div", { class: "fondo-cajon", onclick: cerrarDetalle });
  const cajon = el("aside", { class: "cajon", role: "dialog", "aria-label": titulo },
    el("header", {}, el("div", {}, el("h2", {}, titulo), el("p", {}, resumen)), cerrar),
    el("div", { class: "lista" }, contenido));
  document.body.append(fondo, cajon);
  cerrar.focus();
}

/** Descargar datos (botón de la cabecera): lo filtrado en la página y la sábana completa. */
function abrirDescargas() {
  abrirPanel("Descargar datos", `${estado.semestre}, en CSV`, seccionDescargar());
}

document.addEventListener("keydown", (e) => { if (e.key === "Escape") cerrarDetalle(); });

// ---------------------------------------------------------------- secciones

function seccionCurso() {
  const porItem = calc("por_item");
  if (!porItem.length) return [caja("info", "Todavía no hay datos para graficar.")];

  const enCurso = porItem.some((f) => f.Item === itemEnCurso()) ? itemEnCurso() : null;
  const verSemana = (d) => abrirDetalle(rotuloItem(d.Item), { item: d.Item });
  const verSinResponder = (d) => abrirDetalle(`${rotuloItem(d.Item)} · sin responder`,
    { item: d.Item, estado: "sin_responder" });
  const dominio = dominioNotas(porItem.map((f) => f.NotaMedia));
  const g1 = linea(porItem, "NotaMedia", "Nota media", { dominio, alClic: verSemana });
  const g2 = linea(porItem, "TasaRespuesta", "% que respondió", { dominio: [0, 100], alClic: verSinResponder, enCurso });
  const sinNotas = porItem.filter((f) => !hay(f.NotaMedia)).map((f) => f.Item);

  const dist = calc("distribucion_notas");
  const g3 = dist.length ? grafico({
    height: ALTO, data: { values: dist }, mark: "bar",
    encoding: {
      x: campo("Etiqueta", "ordinal", { title: "Nota", sort: dist.map((d) => d.Etiqueta) }),
      y: campo("Alumnos", "quantitative", { title: "Evaluaciones", axis: EJE_CONTEO }),
      tooltip: [{ field: "Etiqueta", title: "Nota" }, { field: "Alumnos", title: "Evaluaciones" }],
    },
  }, (d) => abrirDetalle(`Nota ${d.Etiqueta}`, { tramo: d.Tramo, estado: "evaluada" }))
    : el("p", { class: "tenue" }, "Sin notas para distribuir.");

  const orig = conAnalisis() ? calc("distribucion_originalidad") : [];
  const g4 = !conAnalisis() ? null : orig.length ? grafico({
    height: ALTO, data: { values: orig }, mark: "bar",
    encoding: {
      x: campo("Originalidad", "ordinal", { title: "", sort: orig.map((d) => d.Originalidad) }),
      y: campo("Evaluaciones", "quantitative", { axis: EJE_CONTEO }),
      color: campo("Originalidad", "nominal", { scale: escalaOriginalidad(orig).escala, legend: null }),
      tooltip: tooltips(["Originalidad", "Evaluaciones"]),
    },
  }, (d) => abrirDetalle(`Originalidad ${d.Originalidad}`, { originalidad: d.Originalidad }))
    : el("p", { class: "tenue" }, "Sin datos de originalidad.");

  const pieNotas = sinNotas.length
    ? `${listaItems(sinNotas)} sin notas todavía.` : null;
  const pieTasa = enCurso ? `${rotuloItem(enCurso)} (punto hueco): aún sin evaluar.` : null;

  return [
    el("div", { class: "grilla2" },
      tarjeta(`Nota media por ${unidad(1)}`, g1 || el("p", { class: "tenue" }, "Sin notas todavía."),
        { pie: pieNotas }),
      tarjeta(`Tasa de respuesta por ${unidad(1)}`, g2 || el("p", { class: "tenue" }, "Sin envíos todavía."),
        { pie: pieTasa })),
    el("div", { class: "grilla2" },
      tarjeta("Distribución de notas", g3),
      g4 ? tarjeta("Originalidad según el modelo", g4) : null),
    desplegable(`Ver la tabla por ${unidad(1)}`, tabla(porItem)),
  ];
}

function seccionOriginalidad() {
  const acumulado = calc("distribucion_originalidad");
  if (!acumulado.length) {
    return [caja("info", "Ninguna evaluación de este corte trae categoría de originalidad.")];
  }
  const c = colores();
  const { etiquetas, escala } = escalaOriginalidad(acumulado);
  const corr = calc("correlacion_originalidad_nota");
  const total = acumulado.reduce((s, x) => s + x.Evaluaciones, 0);

  const kpis = el("div", { class: "kpis k4" },
    kpi({ etiqueta: "Evaluaciones con categoría", valor: entero(total) }),
    kpi({ etiqueta: "Nivel medio", valor: numero(corr.NivelMedio, 2), sub: "de 1 (Muy Baja) a 5 (Muy Alta)" }),
    kpi({ etiqueta: "Nota media de esas casillas", valor: numero(corr.NotaMedia, 2) }),
    kpi({ etiqueta: "Correlación con la nota", valor: hay(corr.R) ? numero(corr.R, 3) : null,
      sub: "de rangos, de −1 a 1" }));

  const porItem = calc("originalidad_por_item");
  const vistos = new Set();
  const nivelMedio = porItem.filter((f) => {
    if (f.NivelMedio === null || vistos.has(f.Item)) return false;
    vistos.add(f.Item);
    return true;
  }).map((f) => ({ Item: f.Item, NivelMedio: f.NivelMedio }));

  const gLinea = nivelMedio.length >= 2 ? grafico({
    height: ALTO, data: { values: nivelMedio },
    mark: { type: "line", point: true, strokeWidth: 2, color: rampa()[4] },
    encoding: {
      x: campo("Item", "ordinal", ejeItem({ sort: nivelMedio.map((f) => f.Item) })),
      y: campo("NivelMedio", "quantitative", { title: "Nivel (1 a 5)", scale: { domain: [1, 5] } }),
      tooltip: tooltips(["Item", "NivelMedio"]),
    },
  }, (d) => abrirDetalle(rotuloItem(d.Item), { item: d.Item, estado: "evaluada" }))
    : el("p", { class: "tenue" }, `Hace falta más de una ${unidad(1)} para ver la evolución.`);

  const itemsOrden = [...new Set(porItem.map((f) => f.Item))];
  const gComposicion = porItem.length ? grafico({
    height: ALTO, data: { values: porItem },
    mark: { type: "bar", stroke: c.caja, strokeWidth: 2 },
    encoding: {
      x: campo("Item", "ordinal", ejeItem({ sort: itemsOrden })),
      y: campo("Porcentaje", "quantitative", {
        title: `% de las evaluadas en esa ${unidad(1)}`, stack: "normalize", axis: { format: "%" } }),
      color: campo("Originalidad", "nominal", { scale: escala, sort: etiquetas, title: "Originalidad" }),
      order: campo("Nivel", "quantitative"),
      tooltip: tooltips(["Item", "Originalidad", "Evaluaciones", "Porcentaje"]),
    },
  }, (d) => abrirDetalle(`${rotuloItem(d.Item)} · originalidad ${d.Originalidad}`,
    { item: d.Item, originalidad: d.Originalidad })) : null;

  const vsNota = calc("originalidad_vs_nota");
  const gVsNota = vsNota.length ? grafico({
    height: 240, data: { values: vsNota },
    mark: { type: "bar", cornerRadiusTopLeft: 4, cornerRadiusTopRight: 4 },
    encoding: {
      x: campo("Originalidad", "ordinal", { title: "", sort: etiquetas }),
      y: campo("NotaMedia", "quantitative", { title: "Nota media", scale: { domain: limitesAjuste(estado.escala) } }),
      color: campo("Originalidad", "nominal", { scale: escala, sort: etiquetas, legend: null }),
      tooltip: tooltips(["Originalidad", "Evaluaciones", "NotaMedia", "NotaMin", "NotaMax"]),
    },
  }, (d) => abrirDetalle(`Originalidad ${d.Originalidad}`, { originalidad: d.Originalidad })) : null;

  return [
    kpis,
    el("div", { class: "grilla2" },
      tarjeta(`Nivel medio de originalidad por ${unidad(1)}`, gLinea),
      tarjeta(`Composición por ${unidad(1)}`, gComposicion)),
    tarjeta("Nota media según la originalidad que se le vio", gVsNota, {
      pie: "La tabla de abajo dice cuántas evaluaciones hay en cada barra.",
    }),
    el("hr"),
    el("div", { class: "grilla2" },
      el("div", {}, el("h4", {}, "Acumulado del corte"),
        tabla(acumulado, ["Originalidad", "Evaluaciones", "Porcentaje"])),
      el("div", {}, el("h4", {}, "Originalidad contra nota"),
        tabla(vsNota, ["Originalidad", "Evaluaciones", "NotaMedia", "NotaMin", "NotaMax"]))),
    desplegable(`Ver el detalle por ${unidad(1)}`, tabla(porItem)),
  ];
}

function seccionGrupos() {
  const pg = calc("por_grupo");
  const distintos = new Set(pg.map((f) => f.Grupo));
  // Todo el corte, una fila por grupo y en el orden de la lista: n, media y desviación.
  const orden = ordenGrupos([...distintos]);
  const resumen = calc("resumen_por_grupo").sort((a, b) => orden.indexOf(a.Grupo) - orden.indexOf(b.Grupo));
  const tablaResumen = tarjeta("Resumen por grupo", tabla(resumen));
  if (!pg.length || distintos.size < 2) {
    return [
      caja("info", estado.grupos.length >= 2
        ? `Los filtros dejan un solo grupo: marque ${estado.grupos.length === 2 ? "los dos" : "al menos dos"} en Grupos `
          + "para compararlos."
        : "Este semestre no tiene dos grupos."),
      pg.length ? tablaResumen : null,
      pg.length ? desplegable("Ver la tabla por grupo", tabla(pg)) : null,
    ];
  }

  const c = colores();
  const itemsOrden = [...new Set(pg.map((f) => f.Item))];
  const enCurso = itemsOrden.includes(itemEnCurso()) ? itemEnCurso() : null;
  // Pasados cuatro grupos, la paleta del sitio se repetiría: una de veinte colores.
  const escalaGrupos = { domain: orden, ...(orden.length > 4 ? { scheme: "tableau20" } : {}) };
  const porGrupo = (y, tituloEje, dominio) => {
    const sub = pg.filter((f) => hay(f[y]));
    if (!sub.length) return el("p", { class: "tenue" }, "Sin datos.");
    return grafico({
      height: ALTO, data: { values: sub }, mark: { type: "line", point: true },
      encoding: {
        x: campo("Item", "ordinal", ejeItem({ sort: itemsOrden, scale: { domain: itemsOrden } })),
        y: campo(y, "quantitative", { title: tituloEje, scale: { domain: dominio } }),
        color: campo("Grupo", "nominal", { title: "Grupo", scale: escalaGrupos }),
        tooltip: tooltips(["Item", "Grupo", "NotaMedia", "TasaRespuesta", "Evaluados"]),
      },
    }, (d) => abrirDetalle(`${rotuloItem(d.Item)} · ${d.Grupo}`, { item: d.Item, grupo: d.Grupo }));
  };

  // La diferencia entre brazos es el número que interesa del estudio, y solo
  // existe con dos: control y tratamiento en un semestre de antes, o los dos
  // únicos grupos del corte. Es solo un reacomodo de las filas de por_grupo
  // para el gráfico, como el pivot de main.py.
  const reales = orden.filter((g) => g !== "sin grupo");
  const par = sonLosDeAntes(estado.listaGrupos)
    ? (distintos.has("control") && distintos.has("tratamiento") ? ["control", "tratamiento"] : null)
    : (reales.length === 2 ? reales : null);
  const pivote = !par ? [] : itemsOrden.map((item) => {
    const [fa, fb] = par.map((g) => pg.find((f) => f.Item === item && f.Grupo === g));
    const A = fa ? fa.NotaMedia : null;
    const B = fb ? fb.NotaMedia : null;
    const Diferencia = hay(A) && hay(B) ? Math.round((B - A) * 100) / 100 : null;
    return { Item: item, A, B, Diferencia };
  }).filter((f) => f.Diferencia !== null);
  const [nombreA, nombreB] = (par ?? []).map(tituloGrupo);

  const gDif = par && pivote.length ? grafico({
    height: 200, data: { values: pivote },
    mark: "bar",
    encoding: {
      x: campo("Item", "ordinal", ejeItem({ sort: itemsOrden })),
      y: campo("Diferencia", "quantitative", { title: "Puntos de nota" }),
      color: { condition: { test: "datum.Diferencia > 0", value: c.ok }, value: c.rojo },
      tooltip: [...tooltips(["Item"]), { field: "A", title: nombreA }, { field: "B", title: nombreB },
        { field: "Diferencia" }],
    },
  }, (d) => abrirDetalle(`${rotuloItem(d.Item)} · los dos grupos`, { item: d.Item, estado: "evaluada" })) : null;

  return [
    tablaResumen,
    el("div", { class: "grilla2" },
      tarjeta("Nota media por grupo", porGrupo("NotaMedia", "Nota media", dominioNotas(pg.map((f) => f.NotaMedia)))),
      tarjeta("Tasa de respuesta por grupo", porGrupo("TasaRespuesta", "% que respondió", [0, 100]), {
        pie: enCurso ? `${rotuloItem(enCurso)}: aún sin evaluar.` : null,
      })),
    gDif ? tarjeta(`Diferencia de nota (${nombreB} − ${nombreA})`, gDif, {
      pie: `Sobre cero, mejor nota media en ${nombreB}.`,
    }) : null,
    desplegable("Ver la tabla por grupo", tabla(pg)),
  ];
}

// ---------------------------------------------------------------- correlaciones

const UNIDADES = [["alumno", "Por alumno"], ["respuesta", "Por respuesta"]];

/** Mezcla dos colores #rrggbb: t = 0 da el primero y t = 1 el segundo. */
function mezcla(a, b, t) {
  const canal = (hex, i) => parseInt(hex.slice(1 + 2 * i, 3 + 2 * i), 16);
  return `#${[0, 1, 2].map((i) => Math.round(canal(a, i) + (canal(b, i) - canal(a, i)) * t)
    .toString(16).padStart(2, "0")).join("")}`;
}

/**
 * El número del par elegido. Por respuesta no lleva intervalo: las de un mismo
 * alumno se parecen entre sí y saldría más angosto de lo que es.
 */
function lecturaCorrelacion(celda, porAlumno) {
  if (!celda || !hay(celda.R)) return "Sin datos suficientes.";
  const partes = [`r = ${numero(celda.R, 2)}`,
    plural(celda.N, porAlumno ? "alumno" : "respuesta", porAlumno ? "alumnos" : "respuestas")];
  if (porAlumno && hay(celda.Bajo)) partes.push(`IC 95 %: ${numero(celda.Bajo, 2)} a ${numero(celda.Alto, 2)}`);
  return partes.join(" · ");
}

function seccionCorrelaciones() {
  const cfg = estado.correlacion;
  const porAlumno = cfg.unidad === "alumno";
  const m = calc(porAlumno ? "correlaciones_por_alumno" : "correlaciones_por_respuesta");
  const unidad = el("div", { class: "chips", role: "group", "aria-label": "Unidad" }, UNIDADES.map(([id, texto]) =>
    el("button", {
      class: "chip", type: "button", "aria-pressed": String(cfg.unidad === id),
      onclick: () => { cfg.unidad = id; dibujarPestana(); },
    }, texto)));
  if (m.Variables.length < 2) {
    return [unidad, caja("info", "Este corte no tiene datos suficientes para calcular correlaciones.")];
  }

  const campos = m.Variables.map((v) => v.Campo);
  const etiqueta = Object.fromEntries(m.Variables.map((v) => [v.Campo, v.Etiqueta]));
  // El par elegido, si sigue existiendo en este corte; si no, el primero de la tabla.
  let [x, y] = cfg[cfg.unidad];
  let celda = m.Celdas.find((c) => (c.X === x && c.Y === y) || (c.X === y && c.Y === x));
  if (!celda) celda = m.Celdas.find((c) => hay(c.R)) || m.Celdas[0];
  [x, y] = [celda.X, celda.Y];
  cfg[cfg.unidad] = [x, y];

  const c = colores();
  const elegida = `datum.X === ${JSON.stringify(x)} && datum.Y === ${JSON.stringify(y)}`;
  // El tono sale del fondo de la tarjeta hacia azul o rojo según |r|: cerca de
  // cero el cuadro casi no se tiñe, en los dos temas.
  const celdas = m.Celdas.map((d) => {
    const fuerza = hay(d.R) ? Math.min(1, Math.abs(d.R)) : 0;
    return {
      ...d,
      Texto: hay(d.R) ? numero(Math.abs(d.R) < 0.005 ? 0 : d.R, 2) : "—",
      Color: hay(d.R) ? mezcla(c.caja, d.R >= 0 ? c.acento : c.rojo, fuerza) : c.linea,
      ColorTexto: fuerza > 0.55 ? c.caja : c.texto,
    };
  });
  const ordenX = m.Variables.slice(0, -1).map((v) => v.Etiqueta);
  const ordenY = m.Variables.slice(1).map((v) => v.Etiqueta);
  const gMatriz = grafico({
    height: 46 * ordenY.length, data: { values: celdas },
    encoding: {
      // Partidas en líneas, o giradas en el celular: en una sola línea, las
      // etiquetas vecinas se pisan.
      x: campo("EtiquetaX", "ordinal", { title: null, sort: ordenX,
        axis: MEDIA_ANGOSTA.matches
          ? { labelAngle: -40, labelAlign: "right", labelOverlap: false }
          : { labelAngle: 0, labelOverlap: false, labelExpr: "split(datum.label, ' ')" } }),
      y: campo("EtiquetaY", "ordinal", { title: null, sort: ordenY, axis: { labelLimit: 140 } }),
      tooltip: tooltips(["EtiquetaX", "EtiquetaY", "R", "N"]),
    },
    layer: [
      {
        mark: { type: "rect", cornerRadius: 4 },
        encoding: {
          color: campo("Color", "nominal", { scale: null }),
          stroke: { condition: { test: elegida, value: c.texto }, value: c.linea },
          strokeWidth: { condition: { test: elegida, value: 2.5 }, value: 1 },
        },
      },
      {
        mark: { type: "text", fontSize: 13 },
        encoding: {
          text: campo("Texto", "nominal"),
          color: campo("ColorTexto", "nominal", { scale: null }),
        },
      },
    ],
  }, (d) => { cfg[cfg.unidad] = [d.X, d.Y]; dibujarPestana(); });

  const puntos = m.Puntos.filter((p) => hay(p[x]) && hay(p[y]));
  const gPuntos = grafico({
    height: ALTO, data: { values: puntos },
    encoding: {
      // Sin "~": con todos los valores iguales, el eje mostraba ruido de coma flotante (99,9999…).
      x: campo(x, "quantitative", { title: etiqueta[x], scale: { zero: false }, axis: { format: ",.4~r" } }),
      y: campo(y, "quantitative", { title: etiqueta[y], scale: { zero: false }, axis: { format: ",.4~r" } }),
    },
    layer: [
      {
        mark: { type: "point", filled: true, size: 55, opacity: 0.75 },
        encoding: {
          color: campo("Grupo", "nominal", { title: "Grupo" }),
          tooltip: tooltips(porAlumno ? ["Nombre", "Grupo", x, y] : ["Nombre", "Item", x, y]),
        },
      },
      // La recta solo si hay correlación: sin ella, se ajustaría sobre ruido.
      ...(hay(celda.R) ? [{
        transform: [{ regression: y, on: x }],
        mark: { type: "line", color: c.tenue, strokeDash: [5, 4] },
      }] : []),
    ],
  }, (d) => { if (d.Correo) irAFicha(d.Correo); });

  const todas = m.Celdas.map((d) => ({
    "Variable 1": etiqueta[d.X], "Variable 2": etiqueta[d.Y], r: hay(d.R) ? numero(d.R, 2) : "—", n: d.N,
    ...(porAlumno ? { "Intervalo 95 %": hay(d.Bajo) ? `${numero(d.Bajo, 2)} a ${numero(d.Alto, 2)}` : "—" } : {}),
  }));

  return [
    unidad,
    el("div", { class: "grilla2" },
      tarjeta("Correlación (Pearson)", gMatriz),
      el("div", { class: "tarjeta" },
        el("h3", { class: "titulo-grafico" }, `${etiqueta[x]} y ${etiqueta[y]}`),
        gPuntos,
        el("p", { class: "pie-grafico" }, lecturaCorrelacion(celda, porAlumno)))),
    campos.includes("Tratamiento")
      ? el("p", { class: "nota-pie" }, "Tratamiento: 1 en ese grupo, 0 en control.") : null,
    desplegable("Ver la tabla", tabla(todas)),
  ];
}

// Columnas de la tabla de alumnos: nombre legible y cómo se muestra cada una.
const COLS_ALUMNOS = [
  // Las "secundarias" no se muestran en el celular, para que la nota quede a la vista.
  { campo: "Nombre", titulo: "Alumno", tipo: "texto" },
  { campo: "Grupo", titulo: "Grupo", tipo: "texto", secundaria: true },
  { campo: "NotaMedia", titulo: "Nota media", tipo: "nota" },
  { campo: "TasaRespuesta", titulo: "% de respuesta", tipo: "pct" },
  { campo: "Respondieron", titulo: "Respondió", tipo: "n", secundaria: true },
  { campo: "Evaluados", titulo: "Con nota", tipo: "n", secundaria: true },
  { campo: "SinResponder", titulo: "Sin responder", tipo: "n" },
  { campo: "NotaMin", titulo: "Nota mín.", tipo: "nota", secundaria: true },
  { campo: "NotaMax", titulo: "Nota máx.", tipo: "nota", secundaria: true },
];

/** Compara dos valores de una columna; los vacíos van siempre al final. */
function compararAlumnos(a, b, col, asc) {
  const x = a[col.campo], y = b[col.campo];
  if (!hay(x) || !hay(y)) return hay(x) ? -1 : hay(y) ? 1 : 0;
  const r = col.tipo === "texto" ? String(x).localeCompare(String(y), "es") : x - y;
  return (asc ? r : -r) || a.Nombre.localeCompare(b.Nombre, "es");
}

function celdaAlumno(a, col) {
  const v = a[col.campo];
  const clase = [col.tipo === "texto" ? null : "num", col.secundaria ? "secundaria" : null].filter(Boolean).join(" ") || null;
  if (col.campo === "Nombre") {
    return el("td", {}, el("span", { class: "nombre" }, v), el("span", { class: "correo" }, a.Correo));
  }
  const texto = col.tipo === "nota" ? numero(v, 1)
    : col.tipo === "pct" ? (hay(v) ? `${numero(v, 1)} %` : "—")
      : col.tipo === "n" ? entero(v) : (v || "—");
  return el("td", { class: clase }, texto);
}

/**
 * Las cifras de un alumno sin la semana en curso: mientras no se evalúa, no se
 * sabe quién respondió (las respuestas esperan en el buzón). Es la misma regla
 * del indicador "Sin responder" de arriba, para que las cifras cuadren.
 */
function sinSemanaEnCurso(fila, enCursoSinResponder) {
  if (!enCursoSinResponder) return fila;
  const Enviados = fila.Enviados - enCursoSinResponder;
  return { ...fila, Enviados, SinResponder: fila.SinResponder - enCursoSinResponder,
    TasaRespuesta: Enviados ? Math.round((fila.Respondieron / Enviados) * 1000) / 10 : null };
}

function seccionAlumnos() {
  const enCurso = itemEnCurso();
  const porCorreo = new Map();
  if (enCurso) {
    for (const c of llamar("_casillas", JSON.stringify({ item: enCurso, estado: "sin_responder" }))) {
      porCorreo.set(c.Correo, (porCorreo.get(c.Correo) || 0) + 1);
    }
  }
  const pa = calc("por_alumno").map((a) => sinSemanaEnCurso(a, porCorreo.get(a.Correo)));
  if (!pa.length) return [caja("info", "Sin alumnos que mostrar con estos filtros.")];

  if (!estado.alumno || !pa.some((a) => a.Correo === estado.alumno)) estado.alumno = pa[0].Correo;

  const cabeza = el("tr");
  const cuerpo = el("tbody");
  const cuenta = el("span", { class: "tenue" });
  const fichaNodo = el("section", { class: "ficha", "aria-label": "Ficha del alumno" });
  const buscador = el("input", {
    type: "search", class: "buscador", placeholder: "Buscar por nombre o correo",
    "aria-label": "Buscar alumno", value: estado.busquedaAlumnos,
  });
  buscador.addEventListener("input", () => { estado.busquedaAlumnos = buscador.value; pintarFilas(); });

  // Sin un orden elegido se respeta el de Python: de la nota media más baja a la más alta.
  const visibles = () => {
    const q = normalizar(estado.busquedaAlumnos.trim());
    const filas = pa.filter((a) => !q || normalizar(`${a.Nombre} ${a.Correo}`).includes(q));
    const o = estado.ordenAlumnos;
    if (!o) return filas;
    const col = COLS_ALUMNOS.find((c) => c.campo === o.campo);
    return [...filas].sort((a, b) => compararAlumnos(a, b, col, o.asc));
  };

  function pintarCabeza() {
    const o = estado.ordenAlumnos || { campo: "NotaMedia", asc: true };
    cabeza.replaceChildren(...COLS_ALUMNOS.map((col) => {
      const activa = o.campo === col.campo;
      return el("th", {
        class: [col.tipo === "texto" ? null : "num", col.secundaria ? "secundaria" : null].filter(Boolean).join(" ") || null,
        "aria-sort": activa ? (o.asc ? "ascending" : "descending") : null,
      }, el("button", {
        class: "orden", type: "button",
        onclick: () => {
          estado.ordenAlumnos = { campo: col.campo, asc: activa ? !o.asc : true };
          pintarCabeza();
          pintarFilas();
        },
      }, col.titulo, el("span", { class: "flecha-orden", "aria-hidden": "true" }, activa ? (o.asc ? " ▲" : " ▼") : "")));
    }));
  }

  function pintarFilas() {
    const filas = visibles();
    cuenta.textContent = filas.length === pa.length
      ? plural(pa.length, "alumno", "alumnos") : `${filas.length} de ${plural(pa.length, "alumno", "alumnos")}`;
    cuerpo.replaceChildren(...(filas.length ? filas.map((a) => el("tr", {
      tabindex: "0", "data-correo": a.Correo, "aria-selected": String(a.Correo === estado.alumno),
      onclick: () => elegir(a.Correo, true),
      onkeydown: (e) => { if (e.key === "Enter") elegir(a.Correo, true); },
    }, COLS_ALUMNOS.map((col) => celdaAlumno(a, col))))
      : [el("tr", {}, el("td", { colspan: String(COLS_ALUMNOS.length), class: "tenue" }, "Nadie coincide con la búsqueda."))]));
  }

  function elegir(correo, desplazar) {
    estado.alumno = correo;
    cuerpo.querySelectorAll("tr[data-correo]").forEach((tr) => {
      tr.setAttribute("aria-selected", String(tr.dataset.correo === correo));
    });
    fichaNodo.replaceChildren(...fichaAlumno(correo));
    if (desplazar) fichaNodo.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  pintarCabeza();
  pintarFilas();
  fichaNodo.replaceChildren(...fichaAlumno(estado.alumno));
  if (estado.irAFicha) {
    estado.irAFicha = false;
    requestAnimationFrame(() => fichaNodo.scrollIntoView({ block: "start" }));
  }

  return [
    el("div", { class: "barra-alumnos" }, buscador, cuenta),
    el("div", { class: "tabla-envoltura" },
      el("table", { class: "alumnos" }, el("thead", {}, cabeza), cuerpo)),
    el("hr"),
    fichaNodo,
  ];
}

function fichaAlumno(correo) {
  const f = llamar("_ficha_todas", correo);
  if (!f || !f.Resumen) return [el("p", { class: "tenue" }, "No hay datos de este alumno.")];
  const enCursoAbierta = f.Casillas.some((c) => c.Item === itemEnCurso() && c.Enviado && !c.Respondio)
    ? itemEnCurso() : null;
  const r = sinSemanaEnCurso(f.Resumen, enCursoAbierta ? 1 : 0);
  const partes = [
    el("h3", { class: "titulo-ficha" }, `Ficha de ${f.Nombre}`),
    el("p", { class: "nota-pie" }, `${f.Correo} · grupo ${f.Grupo || "sin grupo"}`),
    el("div", { class: "kpis k3" },
      kpi({ etiqueta: "Nota media", valor: numero(r.NotaMedia, 1),
        sub: hay(r.NotaMin) ? `mín ${numero(r.NotaMin)} · máx ${numero(r.NotaMax)}` : null }),
      kpi({ etiqueta: "Respondió", valor: `${r.Respondieron} de ${r.Enviados}`,
        sub: enCursoAbierta ? `${formatoNuevo() ? "tests" : "semanas"} que recibió, sin contar ${mencionItem(enCursoAbierta)} (en curso)`
          : `${formatoNuevo() ? "tests" : "semanas"} que recibió` }),
      kpi({ etiqueta: "Con nota", valor: entero(r.Evaluados) })),
    lineaDudas(f.Correo),
  ];

  const serie = f.Casillas.filter((c) => hay(c.Nota));
  if (serie.length >= 2) {
    partes.push(tarjeta(`Sus notas por ${unidad(1)}`, grafico({
      height: 220, data: { values: serie },
      mark: { type: "line", point: true },
      encoding: {
        x: campo("Item", "ordinal", ejeItem({ sort: f.Casillas.map((c) => c.Item) })),
        y: campo("Nota", "quantitative", { scale: { domain: dominioNotas(serie.map((c) => c.Nota)) } }),
        tooltip: tooltips(["Item", "Nota", "Originalidad"]),
      },
    })));
  }

  partes.push(el("h4", {}, formatoNuevo() ? "Instancia por instancia" : "Semana a semana"));
  // Si arriba se eligieron algunas semanas (no todas), esas parten abiertas.
  const elegidas = estado.selItems.size && estado.selItems.size < estado.items.length ? estado.selItems : null;
  // El grupo con que se le envió: el suyo o, sin uno que exista, el primero (como enviar.py).
  const grupo = grupoEfectivo(f.Grupo, estado.listaGrupos).clave;
  // Sus dudas de cada instancia, cuando llega el log: un lugar por instancia.
  const lugaresDudas = [];
  const lugaresTardias = [];
  // Los ajustes manuales de la nota (Ajustar nota manualmente), cuando llega el log.
  const lugaresAjustes = [];
  for (const c of f.Casillas) {
    const nodoDudas = el("div", { class: "dudas-instancia" });
    lugaresDudas.push([nodoDudas, c.Item]);
    const nodoAjustes = el("div", { class: "ajustes-instancia" });
    const est = c.NotaTexto ? `nota ${c.NotaTexto}` : c.Descartada ? "descartada, sin feedback"
      : c.PorRevisar ? "corregida, esperando revisión" : c.Respondio ? "respondió, sin evaluar"
      : c.Item === itemEnCurso() ? "en curso, aún sin evaluar" : "sin responder";
    const semana = estado.preguntas ? leerSemana(estado.preguntas, Number(c.Item)) : null;
    const enunciados = semana ? semana.preguntas.map((p) => ladoDe(p, grupo).texto).filter((x) => x.trim()) : [];
    // Las que abrió el docente siguen abiertas al redibujar (cambio de tema, girar el celular).
    const abiertas = estado.semanasAbiertas.get(correo);
    // Si llegó después del cierre, se agrega al título cuando llega el log.
    const titulo = el("summary", {}, `${rotuloItem(c.Item)} — ${est}`);
    lugaresTardias.push([titulo, c.Item]);
    lugaresAjustes.push([nodoAjustes, titulo, c.Item]);
    partes.push(el("details", {
      open: abiertas ? abiertas.has(String(c.Item)) : Boolean(elegidas && elegidas.has(c.Item)),
      ontoggle: (e) => {
        const set = estado.semanasAbiertas.get(correo)
          || new Set([...e.target.parentNode.querySelectorAll(":scope > details[open]")].map((d) => d.dataset.item));
        if (e.target.open) set.add(String(c.Item)); else set.delete(String(c.Item));
        estado.semanasAbiertas.set(correo, set);
      },
      "data-item": c.Item,
    },
      titulo,
      el("div", { class: "contenido" },
      enunciados.length
        ? [el("p", {}, el("strong", {}, "Lo que se le preguntó")),
          el("ol", { class: "enunciados" }, enunciados.map((x) => el("li", {}, x)))]
        : null,
      c.Respuesta
        ? [el("p", {}, el("strong", {}, "Lo que respondió")), el("div", { class: "respuesta" }, respuestaLegible(c.Respuesta))]
        : el("p", { class: "tenue" }, "No hay texto de respuesta guardado."),
      c.EvaluacionIA
        ? [el("p", {}, el("strong", {}, "El correo que recibió")), correoEvaluacion({ ...c, Nombre: f.Nombre, Correo: f.Correo })]
        : null,
      c.Modelo ? el("p", { class: "tenue" }, `Modelo: ${c.Modelo}`) : null,
      nodoAjustes,
      nodoDudas,
      c.Respondio || c.NotaTexto ? formularioAjuste(c) : null)));
  }
  dudasDelSemestre(estado.semestre).then((lista) => {
    for (const [nodo, item] of lugaresDudas) {
      // Dentro de la instancia, en el orden en que pasaron: se leen como una conversación.
      const suyas = dudasDe(lista, correo, "test", item).reverse();
      if (suyas.length) {
        nodo.replaceChildren(el("p", {}, el("strong", {}, suyas.length === 1 ? "Su duda sobre esta corrección"
          : `Sus ${suyas.length} dudas sobre esta corrección`)), ...suyas.map((d) => tarjetaDuda(d, { enFicha: true })));
      }
    }
  }).catch(() => {});
  // Las respuestas que llegaron después del cierre y se corrigieron aparte (llegadas.js).
  logDelSemestre(estado.semestre).then((texto) => {
    const tardias = tardiasDelLog(texto);
    const suyo = String(correo).trim().toLowerCase();
    for (const [nodo, item] of lugaresTardias) {
      const clave = `${suyo}|${item}`;
      if (tardias.has(clave)) nodo.append(el("span", { class: "marca-tardia" }, ` · ${textoTardia(tardias.get(clave))}`));
    }
    // La nota de arriba ya es la ajustada; el correo de la IA trae la de antes.
    const ajustesLog = listaDeAjustes(texto);
    for (const [nodo, titulo, item] of lugaresAjustes) {
      const suyos = ajustesDe(ajustesLog, correo, "test", item);
      if (!suyos.length) continue;
      titulo.append(el("span", { class: "marca-ajuste" }, " · nota ajustada manualmente"));
      nodo.replaceChildren(
        el("p", {}, el("strong", {}, suyos.length === 1 ? "Ajuste manual de la nota" : `${suyos.length} ajustes manuales de la nota`)),
        el("ul", { class: "ajustes-ficha" }, suyos.map((a) => {
          const d = fechaValida(a.Cuando);
          return el("li", {}, `${d ? `${fechaHora(d)}: ` : ""}${textoAjuste(a)}`);
        })));
    }
  }).catch(() => {});
  return partes;
}

/** correo_ajuste.md del semestre, o null si no lo tiene (se usa el texto fijo). Se lee una vez. */
function plantillaAjuste() {
  if (estado.plantillaAjuste?.semestre !== estado.semestre) {
    const semestre = estado.semestre;
    estado.plantillaAjuste = { semestre, texto: fetch(`/api/archivo/${encodeURIComponent(semestre)}/`
      + "tests_semanales/prompts/correo_ajuste.md", { cache: "no-store" })
      .then((r) => (r.ok ? r.text() : null)).catch(() => null) };
  }
  return estado.plantillaAjuste.texto;
}

/**
 * Cambiar la nota a mano cuando el modelo se equivocó. Queda en el log con el
 * motivo, la nota anterior y quién lo hizo (modulos/datos/ajustar.py). Con
 * «Avisarle al alumno» le llega un correo con la nota nueva, en el hilo del
 * feedback; sin la casilla no se le escribe.
 */
function formularioAjuste(c) {
  const ejemplo = textoNota(estado.escala, estado.escala.maxima);
  const nota = el("input", { type: "text", size: 5, placeholder: ejemplo, "aria-label": "Nota nueva" });
  const motivo = el("input", { type: "text", size: 40, placeholder: "opcional", "aria-label": "Motivo (opcional)" });
  const avisar = el("input", { type: "checkbox" });
  const vista = el("div", { class: "vista-aviso", hidden: true });
  const destino = el("div");
  const boton = el("button", { class: "descarga", type: "button" }, "Guardar ajuste");
  const semana = estado.preguntas ? leerSemana(estado.preguntas, Number(c.Item)) : null;
  // La vista previa del aviso, con lo que está escrito: lo mismo que arma ajustar.py.
  const pintarAviso = async () => {
    vista.hidden = !avisar.checked;
    if (!avisar.checked) return;
    const plantilla = await plantillaAjuste();
    const n = nota.value.trim().replace(".", ",") || ejemplo;
    vista.replaceChildren(vistaCorreo({
      asunto: semana ? `Re: ${asuntoDe(semana)}` : "", para: c.Correo, nombre: c.Nombre, html: true,
      cuerpo: cuerpoAviso(plantilla, c.Nombre, n, motivo.value.trim()),
    }, { aviso: plantilla === null ? "Texto fijo: el semestre no tiene correo_ajuste.md." : null }));
  };
  [avisar, nota, motivo].forEach((x) => x.addEventListener(x === avisar ? "change" : "input", pintarAviso));
  boton.addEventListener("click", async () => {
    const n = nota.value.trim().replace(".", ",");
    // La misma regla que ajustar.py: de min(1, mínima) a la máxima, con los decimales de la escala.
    const problema = problemaNota(estado.escala, n);
    if (problema) {
      destino.replaceChildren(caja("aviso", problema));
      return;
    }
    const conAviso = avisar.checked;
    if (!await confirmar(`Cambiar la nota de ${c.Nombre}, ${mencionItem(c.Item)}: ${c.NotaTexto || "sin nota"} → ${n}.\n\n`
      + (conAviso ? "Le llega un correo real con la nota nueva. ¿Confirma?"
        : "No se le envía correo. ¿Confirma?"),
    conAviso ? "Cambiar y avisar" : "Cambiar la nota", conAviso ? "real" : "")) return;
    boton.disabled = true;
    try {
      const id = await pedirTrabajo(estado.semestre, "datos.ajustar",
        { flujo: "test", item: String(c.Item), correo: c.Correo, nota: n, motivo: motivo.value.trim(),
          // Con aviso manda un correo: el motor lo exige pedido como real.
          ...(conAviso ? { avisar: true, prueba: false } : {}) });
      await seguirTrabajo(id, destino, {
        alTerminar: (t) => {
          boton.disabled = false;
          if (t.estado === "terminado") {
            destino.append(el("button", { class: "enlace", type: "button", onclick: () => location.reload() },
              "Recargar para ver la nota nueva"));
          }
        },
      });
    } catch (e) {
      boton.disabled = false;
      destino.replaceChildren(caja("aviso", `No se pudo solicitar el ajuste: ${e.message}`));
    }
  });
  return el("details", { class: "ajuste" }, el("summary", {}, "Ajustar nota manualmente"),
    el("div", { class: "contenido" },
      el("p", { class: "nota-pie" }, "Queda registrado con el motivo. Sin la casilla, el alumno no recibe correo."),
      el("div", { class: "fila-campos" }, el("label", { class: "campo" }, "Nota nueva", nota),
        el("label", { class: "campo" }, "Motivo (opcional)", motivo), boton),
      el("label", { class: "interruptor" }, avisar, "Avisarle al alumno por correo"),
      vista,
      destino));
}

function seccionPendientes() {
  // Las listas salen de casillas(), con el mismo criterio que usan los conteos
  // sin_responder() y pendientes_de_evaluar(); la prueba web.py vigila que
  // coincidan. Así se pueden desplegar y leer ahí mismo.
  const enCurso = itemEnCurso();
  const sinResp = llamar("_casillas", JSON.stringify({ estado: "sin_responder" }));
  const pend = llamar("_casillas", JSON.stringify({ estado: "sin_nota" }));
  // Corregidas que esperan la revisión docente: no son nota todavía (la nota
  // cuenta cuando sale el correo), y tampoco hay que volver a corregirlas.
  const porRevisar = llamar("_casillas", JSON.stringify({ estado: "por_revisar" }));
  const cerradas = sinResp.filter((c) => c.Item !== enCurso);
  const deEnCurso = sinResp.filter((c) => c.Item === enCurso);
  return [
    el("h4", {}, `Respondieron y nadie las ha corregido — ${pend.length}`),
    pend.length ? [
      el("p", { class: "nota-pie" }, "Pueden ser respuestas fuera de plazo. Se evalúan en ",
        el("a", { href: "/tests#evaluar" }, "Tests › Evaluar respuestas"), "."),
      pend.map(tarjetaCasilla),
    ] : caja("exito", "No hay respuestas pendientes de evaluación."),
    porRevisar.length ? [
      el("hr"),
      el("h4", {}, `Corregidas, esperando revisión — ${porRevisar.length}`),
      el("p", { class: "nota-pie" }, "No son nota hasta que sale el feedback. Se revisan en ",
        el("a", { href: "/tests#revisar" }, "Tests › Revisar"), "."),
      porRevisar.map(tarjetaCasilla),
    ] : null,
    el("hr"),
    el("h4", {}, `${deEnCurso.length ? `Sin responder en ${yaEvaluadas()}` : "Sin responder"} — ${cerradas.length}`),
    cerradas.length ? listaPorAlumno(cerradas) : caja("exito", "Todos respondieron lo que se les envió."),
    deEnCurso.length ? desplegable(`${rotuloItem(enCurso)}, aún sin evaluar: ${plural(deEnCurso.length, "alumno", "alumnos")} `
      + "sin respuesta registrada (puede estar en el buzón)", listaPorAlumno(deEnCurso)) : null,
  ];
}

// log_envios.csv del semestre, que pesa: se baja una vez por semestre, cuando
// lo pide Ajustes o una ficha (las dudas respondidas). Si falla, se reintenta
// la próxima vez.
const logs = new Map();
function logDelSemestre(id) {
  if (!logs.has(id)) {
    logs.set(id, fetch(`/api/archivo/${encodeURIComponent(id)}/log_envios.csv`, { cache: "no-store" })
      .then((r) => (r.ok ? r.text() : r.status === 404 ? "" : Promise.reject(new Error(`HTTP ${r.status}`))))
      .catch((e) => { logs.delete(id); throw e; }));
  }
  return logs.get(id);
}

// Las dudas del semestre (dudas.js), armadas una vez desde el mismo log. Si
// falla, se reintenta la próxima vez.
const listasDudas = new Map();
function dudasDelSemestre(id) {
  if (!listasDudas.has(id)) {
    const nombres = new Map(estado.filas.map((f) => [String(f.Correo).toLowerCase(), f.Nombre]));
    listasDudas.set(id, logDelSemestre(id).then((texto) => listaDeDudas(texto, nombres))
      .catch((e) => { listasDudas.delete(id); throw e; }));
  }
  return listasDudas.get(id);
}

/** «Control 2» o «Tarea T1». */
const dondeFue = (flujo, item) => (flujo === "test" ? rotuloItem(item) : `Tarea ${item}`);

/**
 * «Dudas: 2 respondidas por la IA en Tests · 1 espera a una persona. Verlas en Dudas».
 * Se llena al llegar el log; sin dudas, no dice nada.
 */
function lineaDudas(correo) {
  const nodo = el("p", { class: "nota-pie" });
  dudasDelSemestre(estado.semestre).then((lista) => {
    const suyas = dudasDe(lista, correo);
    if (!suyas.length) return;
    nodo.replaceChildren(`Dudas: ${textoFicha(suyas)}. `, el("button", {
      class: "enlace", type: "button", onclick: () => irADudas({ alumno: correo }),
    }, "Verlas en Dudas"));
  }).catch(() => {});
  return nodo;
}

/**
 * Una duda plegada: quién (o, en la ficha, el comienzo de la duda), dónde,
 * cuándo y su estado. Abierta, lo que escribió el alumno y la respuesta de la
 * IA como le llegó (vistaCorreo: sin scripts ni nada que se pida afuera), o
 * por qué la IA no la respondió.
 */
function tarjetaDuda(d, { enFicha = false } = {}) {
  const espera = d.Estado === ESPERA;
  const fecha = fechaValida(d.Cuando);
  const texto = respuestaLegible(d.Duda);
  // Su primera línea, para reconocerla con la duda plegada.
  const linea = texto.split("\n")[0];
  const comienzo = linea.length > 140 ? `${linea.slice(0, 140).trimEnd()}…` : linea;
  const enRoster = estado.filas.some((f) => String(f.Correo).toLowerCase() === d.Correo);
  return el("details", { class: "casilla duda" },
    el("summary", {},
      el("span", { class: "nombre" }, enFicha ? comienzo || "(sin texto)" : d.Nombre),
      el("span", { class: "meta" }, [enFicha ? null : dondeFue(d.Flujo, d.Item), fecha ? fechaHora(fecha) : null,
        d.Ronda ? `vuelta ${d.Ronda}` : null].filter(Boolean).join(" · ")),
      enFicha || !texto ? null : el("span", { class: "extracto" }, comienzo),
      el("span", { class: `estado ${espera ? "fallido" : "terminado"}` },
        espera ? "espera a una persona" : "respondida por la IA")),
    el("div", { class: "contenido" },
      el("p", {}, el("strong", {}, "Lo que preguntó")),
      texto ? el("div", { class: "respuesta" }, texto) : el("p", { class: "tenue" }, "El correo no traía texto."),
      espera
        ? caja("aviso", `La IA no la respondió: ${d.Motivo || "no quedó el motivo"}. Respóndala desde el correo del curso.`)
        : [el("p", {}, el("strong", {}, "Lo que respondió la IA")),
          d.Respuesta ? vistaCorreo({ para: d.Correo, nombre: d.Nombre === d.Correo ? "" : d.Nombre, html: true,
            cuerpo: d.Respuesta }) : el("p", { class: "tenue" }, "La respuesta no quedó guardada.")],
      d.Modelo ? el("p", { class: "tenue" }, `Modelo: ${d.Modelo}`) : null,
      !enFicha && d.Flujo === "test" && enRoster
        ? el("button", { class: "ir-ficha", type: "button", onclick: () => irAFicha(d.Correo) }, "Ver su ficha completa →")
        : null));
}

/** #Dudas, #Dudas/espera o #Dudas/<correo>: lo elegido va en la dirección, para volver o mandar el enlace. */
function hashDudas() {
  const { filtro, alumno } = estado.dudas;
  return alumno ? `#Dudas/${encodeURIComponent(alumno)}` : filtro !== "todas" ? `#Dudas/${filtro}` : "#Dudas";
}

/** La dirección de la pestaña que se ve: #Grupos, o #Dudas con su filtro. */
const hashPestana = () => (estado.pestana === "Dudas" ? hashDudas() : `#${estado.pestana}`);

/** Lo que viene después de #Dudas/: un correo elige al alumno; «espera» o «respondida», el estado. */
function leerHashDudas(resto) {
  const r = String(resto || "").trim().toLowerCase();
  estado.dudas = r.includes("@") ? { filtro: "todas", alumno: r }
    : { filtro: [ESPERA, RESPONDIDA].includes(r) ? r : "todas", alumno: null };
}

function irADudas({ alumno = null, filtro = "todas" } = {}) {
  cerrarDetalle();
  estado.pestana = "Dudas";
  estado.dudas = { filtro, alumno };
  history.replaceState(null, "", hashDudas());
  dibujar();
  requestAnimationFrame(() => contenedorPestana?.scrollIntoView({ block: "start" }));
}

// Todo el semestre, sin los filtros de arriba: una duda de Tareas no tiene instancia.
let vistaDudas = { semestre: null, lista: null, error: null };

function seccionDudas() {
  const id = estado.semestre;
  if (vistaDudas.semestre !== id) {
    vistaDudas = { semestre: id, lista: null, error: null };
    dudasDelSemestre(id)
      .then((lista) => { if (vistaDudas.semestre === id) vistaDudas.lista = lista; })
      .catch((e) => { if (vistaDudas.semestre === id) vistaDudas.error = e.message; })
      .finally(() => { if (vistaDudas.semestre === id && estado.pestana === "Dudas") dibujarPestana(); });
  }
  const intro = el("p", { class: "nota-pie" }, "Lo que los alumnos preguntaron al contestar su corrección, de Tests y "
    + "de Tareas, y lo que les respondió la IA. Todo el semestre, sin filtros; lo más reciente arriba.");
  if (vistaDudas.error) return [intro, caja("aviso", `No se pudo leer el registro del semestre: ${vistaDudas.error}`)];
  if (!vistaDudas.lista) return [intro, el("p", { class: "tenue" }, "Cargando las dudas…")];
  if (!vistaDudas.lista.length) return [intro, caja("info", "Este semestre ningún alumno ha contestado su corrección con una duda.")];

  const { filtro, alumno } = estado.dudas;
  const elegir = (cambio) => {
    estado.dudas = { ...estado.dudas, ...cambio };
    history.replaceState(null, "", hashDudas());
    dibujarPestana();
  };
  const base = alumno ? dudasDe(vistaDudas.lista, alumno) : vistaDudas.lista;
  const cuantas = (e) => base.filter((d) => d.Estado === e).length;
  const opciones = [["todas", `Todas (${base.length})`], [RESPONDIDA, `Respondidas por la IA (${cuantas(RESPONDIDA)})`],
    [ESPERA, `Esperan a una persona (${cuantas(ESPERA)})`]];
  const lista = filtro === "todas" ? base : base.filter((d) => d.Estado === filtro);
  const nombre = alumno && (base[0]?.Nombre || alumno);
  return [
    intro,
    alumno ? el("p", {}, `Solo las de ${nombre}. `,
      el("button", { class: "enlace", type: "button", onclick: () => elegir({ alumno: null }) }, "Ver las de todos")) : null,
    el("div", { class: "chips filtro-dudas", role: "group", "aria-label": "Estado de las dudas" },
      opciones.map(([valor, texto]) => el("button", {
        class: "chip", type: "button", "aria-pressed": String(filtro === valor), onclick: () => elegir({ filtro: valor }),
      }, texto))),
    lista.length ? lista.map((d) => tarjetaDuda(d))
      : el("p", { class: "tenue" }, base.length ? "Ninguna con ese estado." : "No tiene dudas este semestre."),
  ];
}

// Las notas cambiadas a mano, de todo el semestre (sin los filtros de arriba).
// Salen de log_envios.csv: se baja una vez por semestre, al abrir la pestaña.
let ajustes = { semestre: null, lista: null, error: null };

function seccionAjustes() {
  const id = estado.semestre;
  if (ajustes.semestre !== id) {
    ajustes = { semestre: id, lista: null, error: null };
    const nombres = new Map(estado.filas.map((f) => [String(f.Correo).toLowerCase(), f.Nombre]));
    logDelSemestre(id)
      .then((texto) => { if (ajustes.semestre === id) ajustes.lista = listaDeAjustes(texto, nombres); })
      .catch((e) => { if (ajustes.semestre === id) ajustes.error = e.message; })
      .finally(() => { if (ajustes.semestre === id && estado.pestana === "Ajustes") dibujarPestana(); });
  }
  const intro = el("p", { class: "nota-pie" }, "Notas ajustadas manualmente. Todo el semestre, sin filtros.");
  if (ajustes.error) return [intro, caja("aviso", `No se pudo leer el registro del semestre: ${ajustes.error}`)];
  if (!ajustes.lista) return [intro, el("p", { class: "tenue" }, "Cargando los ajustes…")];
  if (!ajustes.lista.length) return [intro, caja("info", "Este semestre no tiene notas ajustadas manualmente.")];

  const enRoster = new Set(estado.filas.map((f) => String(f.Correo).toLowerCase()));
  const fecha = (a) => { const d = fechaValida(a.Cuando); return d ? fechaHora(d) : a.Cuando; };
  const filas = ajustes.lista.map((a) => ({
    Alumno: a.Flujo === "test" && enRoster.has(a.Correo)
      ? el("button", { class: "enlace", type: "button", onclick: () => irAFicha(a.Correo) }, a.Nombre) : a.Nombre,
    "En": dondeFue(a.Flujo, a.Item), Antes: a.Antes || "sin nota", Ahora: a.Despues, Cambio: a.Cambio,
    Motivo: a.Motivo + (a.Avisado ? " (se le avisó por correo)" : ""), "Lo pidió": a.Por, Fecha: fecha(a),
  }));
  const descargarAjustes = () => {
    const cols = ["Alumno", "Correo", "En", "Antes", "Ahora", "Cambio", "Motivo", "Lo pidió", "Fecha"];
    descargar(`ajustes_${id}.csv`, exportarCsv(cols, ajustes.lista.map((a) => [
      a.Nombre, a.Correo, dondeFue(a.Flujo, a.Item), a.Antes, a.Despues, a.Cambio, a.Motivo, a.Por, a.Cuando])));
  };
  return [
    intro,
    el("p", {}, plural(ajustes.lista.length, "ajuste", "ajustes"), " · ",
      plural(new Set(ajustes.lista.map((a) => a.Correo)).size, "alumno", "alumnos")),
    tabla(filas),
    el("button", { class: "descarga", type: "button", onclick: descargarAjustes }, "Descargar los ajustes (CSV)"),
  ];
}

function seccionDescargar() {
  return [
    el("section", { class: "opcion-descarga" },
      el("h3", {}, "Datos de esta página"),
      el("p", { class: "nota-pie" }, `Una fila por alumno y ${unidad(1)}, con los filtros de la página: `
        + `${textoFiltros().replace(/^Filtros: /, "")}.`),
      el("button", { class: "descarga", type: "button", onclick: descargarCsv }, "Descargar estos datos (CSV)")),
    el("hr"),
    sabanaDe(estado.semestre),
  ];
}

const SECCIONES = {
  Curso: seccionCurso, Originalidad: seccionOriginalidad, Grupos: seccionGrupos, Correlaciones: seccionCorrelaciones,
  Alumnos: seccionAlumnos, Pendientes: seccionPendientes, Dudas: seccionDudas, Ajustes: seccionAjustes,
};

// ---------------------------------------------------------------- pantalla

// La sección de la sábana se arma una vez por semestre: la reportería se
// redibuja con cada filtro, y rehacerla bajaría el CSV completo cada vez.
let sabana = { semestre: null, nodo: null };
function sabanaDe(semestre) {
  if (sabana.semestre !== semestre) sabana = { semestre, nodo: seccionSabana(semestre) };
  return sabana.nodo;
}

function descargarCsv() {
  const filas = llamar("_vista");
  if (!filas.length) return;
  const cols = Object.keys(filas[0]);
  descargar(`panel_${estado.semestre}_tests.csv`, exportarCsv(cols, filas.map((f) => cols.map((c) => f[c]))));
}

// Un clic marca o desmarca; dos clics seguidos dejan solo esa. Se espera un
// momento antes de aplicar el primero: si se redibujara al tiro, el segundo clic
// caería en otro botón.
// Una selección vacía no filtra (son todas): se muestra con todas marcadas, y
// la última marcada no se puede desmarcar, para que nunca se vea vacía.
let clicPendiente = null;
function chips(opciones, seleccion, rotulo = String) {
  const marcada = (o) => !seleccion.size || seleccion.has(o);
  const todas = opciones.every(marcada);
  const alternar = todas ? null : el("button", {
    class: "chip alternar", type: "button",
    onclick: () => { seleccion.clear(); dibujar(); },
  }, "Todas");
  return el("div", { class: "chips" }, alternar, opciones.map((o) => el("button", {
    class: "chip", type: "button", "aria-pressed": String(marcada(o)), title: "Doble clic: solo esta",
    onclick: () => {
      if (clicPendiente && clicPendiente.o === o && clicPendiente.seleccion === seleccion) {
        clearTimeout(clicPendiente.reloj);
        clicPendiente = null;
        seleccion.clear();
        seleccion.add(o);
        dibujar();
        return;
      }
      const reloj = setTimeout(() => {
        clicPendiente = null;
        if (!seleccion.size) opciones.forEach((x) => seleccion.add(x));
        if (!seleccion.has(o)) seleccion.add(o);
        else if (seleccion.size > 1) seleccion.delete(o);
        if (opciones.every((x) => seleccion.has(x))) seleccion.clear();
        dibujar();
      }, 250);
      clicPendiente = { o, seleccion, reloj };
    },
  }, rotulo(o))));
}

let contenedorPestana = null;

function dibujarPestana() {
  if (!contenedorPestana) return;
  // Una dirección directa a una pestaña apagada (#Grupos): el aviso, no la pestaña.
  if (!seVe(estado.pestana)) {
    contenedorPestana.replaceChildren(avisoApagado(moduloDePestana("resultados", estado.pestana)));
    return;
  }
  contenedorPestana.replaceChildren(...[SECCIONES[estado.pestana]()].flat(Infinity).filter(Boolean));
}

/**
 * Cuándo se subieron los datos que se ven, siempre a la vista. Con más de dos
 * días pasa a aviso: lo más reciente puede no estar.
 */
function fechaDatos(sem) {
  const d = fechaValida(sem && sem.actualizado);
  if (d) {
    const texto = `Datos al ${fechaHora(d)} (${haceCuanto(sem.actualizado)})`;
    return Date.now() - d.getTime() > 48 * 3600e3
      ? caja("aviso fecha-vieja", `${texto}: puede faltar lo más reciente.`)
      : el("p", { class: "fecha-datos" }, texto);
  }
  // Sin fecha de subida (un semestre subido antes de que se guardara), al menos
  // se dice hasta cuándo llega lo que traen.
  const ultima = estado.filas.flatMap((f) => [f.FechaRespuesta, f.FechaEnvio])
    .map(fechaValida).filter(Boolean).sort((a, b) => b - a)[0];
  return el("p", { class: "fecha-datos" }, ultima
    ? `Datos hasta el ${fechaHora(ultima)}` : "");
}

function textoFiltros() {
  const sem = estado.selItems.size && estado.selItems.size < estado.items.length
    ? `${estado.selItems.size} de ${estado.items.length} ${unidad(2)}` : `todas las ${unidad(2)}`;
  const gru = estado.selGrupos.size && estado.selGrupos.size < estado.grupos.length
    ? [...estado.selGrupos].join(", ") : "todos los grupos";
  return conGrupos() ? `Filtros: ${sem} · ${gru}` : `Filtros: ${sem}`;
}

function dibujar() {
  const sem = estado.semestres.find((x) => x.id === estado.semestre);
  const cabecera = el("div", { class: "cabecera" },
    el("div", {},
      el("label", { for: "semestre" }, "Semestre"),
      el("select", {
        id: "semestre",
        onchange: async (e) => { await cargarSemestre(e.target.value); dibujar(); },
      }, estado.semestres.map((s) => el("option", { value: s.id, selected: s.id === estado.semestre }, s.id)))),
    fechaDatos(sem),
    estado.activo && estado.semestre !== estado.activo
      ? caja("aviso semestre-distinto", `Viendo ${estado.semestre}. El semestre activo es ${estado.activo}.`)
      : null,
    estado.filas.length ? el("button", { class: "descarga abrir-descargas", type: "button", onclick: abrirDescargas },
      "Descargar datos") : null);

  // Una selección vacía no filtra, igual que el multiselect de Streamlit: la
  // función filtrar() de Python trata la lista vacía como "sin filtro".
  const n = llamar("_filtrar", JSON.stringify([...estado.selItems]), JSON.stringify([...estado.selGrupos]));

  // En el celular los filtros quedan plegados: si no, llenan la pantalla antes
  // del primer número. En pantallas anchas se ven siempre.
  const angosta = MEDIA_ANGOSTA.matches;
  const filtros = el("details", {
    class: "filtros-plegables", open: angosta ? Boolean(estado.filtrosAbiertos) : true,
    ontoggle: (e) => { if (MEDIA_ANGOSTA.matches) estado.filtrosAbiertos = e.target.open; },
  },
    el("summary", {}, textoFiltros()),
    el("div", { class: "filtros" },
      el("div", { class: "filtro" }, el("span", {}, formatoNuevo() ? "Instancias" : "Semanas"),
        chips(estado.items, estado.selItems, formatoNuevo() ? rotuloItem : String)),
      conGrupos() ? el("div", { class: "filtro" }, el("span", {}, "Grupos"), chips(estado.grupos, estado.selGrupos))
        : null));

  // La semana en curso y lo que requiere atención están en Inicio: aquí solo los resultados.
  // La sábana se prepara (y se pone al día si hace falta) al abrir la página,
  // aunque no se entre a su pestaña.
  if (estado.semestre && estado.filas.length) sabanaDe(estado.semestre);

  if (!n) {
    app.replaceChildren(cabecera, ...(estado.filas.length
      ? [filtros, caja("aviso", "Los filtros no dejan ninguna fila.")]
      : [caja("info", `${estado.semestre} todavía no tiene datos.`)]));
    return;
  }

  const r = calc("resumen");
  const porItem = calc("por_item");
  // La semana en curso, si está dentro de los filtros: sin evaluar no se sabe
  // quién respondió (las respuestas siguen en el buzón), así que no se junta
  // con los "sin responder" de las semanas ya evaluadas.
  const enCurso = porItem.some((f) => f.Item === itemEnCurso()) ? itemEnCurso() : null;
  const filaEnCurso = enCurso ? porItem.find((f) => f.Item === enCurso) : null;
  const sinRespEnCurso = filaEnCurso ? filaEnCurso.SinResponder : 0;
  const sinRespCerradas = r.SinResponder - sinRespEnCurso;
  const enviadosCerradas = r.Enviados - (filaEnCurso ? filaEnCurso.Enviados : 0);
  const tasaCerradas = filaEnCurso && enviadosCerradas
    ? ((r.Respondieron - filaEnCurso.Respondieron) / enviadosCerradas) * 100 : null;
  // Lo pendiente es lo que el equipo puede resolver: respuestas que esperan nota.
  // Quienes no respondieron se acumulan en el semestre; van en su indicador,
  // no como alerta permanente.
  const nPendientes = r.PendientesEvaluar;

  const nGrupos = estado.selGrupos.size || estado.grupos.length;
  const meta = el("p", { class: "meta-vista" }, [
    plural(r.Alumnos, "alumno", "alumnos"), plural(r.Items, unidad(1), unidad(2)),
    conGrupos() ? plural(nGrupos, "grupo", "grupos") : null,
    r.Modelos && r.Modelos.length ? `evaluadas con ${r.Modelos.join(", ")}` : null,
  ].filter(Boolean).join(" · "));

  const kpis = el("div", { class: "kpis k4" },
    kpi({
      etiqueta: "Tasa de respuesta", valor: hay(r.TasaRespuesta) ? `${numero(r.TasaRespuesta)} %` : null,
      sub: [`respondieron ${entero(r.Respondieron)} de ${entero(r.Enviados)} envíos`,
        hay(tasaCerradas) ? `${numero(tasaCerradas)} % sin contar ${mencionItem(enCurso)}, aún sin evaluar` : null],
    }),
    kpi({
      etiqueta: "Nota media", valor: numero(r.NotaMedia, 2),
      sub: hay(r.NotaMin) ? `mín ${numero(r.NotaMin)} · máx ${numero(r.NotaMax)}` : "sin notas todavía",
    }),
    kpi({
      etiqueta: "Evaluadas", valor: entero(r.Evaluados), sub: "respuestas con nota", accion: "ver todas →",
      alClic: () => abrirDetalle("Respuestas evaluadas", { estado: "evaluada" }),
    }),
    // La semana en curso no cuenta: sus respuestas siguen en el buzón hasta
    // evaluarla, así que no se sabe quién respondió.
    kpi({
      etiqueta: "Sin responder", valor: entero(sinRespCerradas),
      sub: sinRespEnCurso
        ? [`en ${yaEvaluadas()}`, `${mencionItem(enCurso)} se cuenta al evaluarla`]
        : "se les envió y no respondieron",
      accion: sinRespCerradas ? "ver quiénes →" : null,
      alClic: sinRespCerradas ? () => abrirDetalle(enCurso ? `Sin responder en ${yaEvaluadas()}` : "Sin responder",
        { estado: "sin_responder" }, { excluirItem: enCurso }) : null,
    }));

  const notas = [
    r.EnviosSinRegistro ? el("p", { class: "nota-pie" },
      `${r.EnviosSinRegistro} casilla(s) sin registro de envío, enviadas desde otro equipo.`) : null,
  ];

  // Un grupo sin pestañas visibles (sus módulos desactivados) no se muestra.
  const grupos = GRUPOS_PESTANAS.map((g) => ({
    rotulo: g.rotulo,
    pestanas: g.pestanas.filter((p) => seVe(p.id)).map((p) => ({
      id: p.id,
      titulo: p.id === "Pendientes" && nPendientes ? `Pendientes (${entero(nPendientes)})` : (p.etiqueta || p.id),
    })),
  })).filter((g) => g.pestanas.length);
  const pestanas = barraPestanas({
    grupos, actual: estado.pestana, etiqueta: "Secciones de resultados",
    alElegir: (id) => {
      estado.pestana = id;
      history.replaceState(null, "", hashPestana());
      dibujar();
    },
  });

  contenedorPestana = el("div", { role: "tabpanel" });
  app.replaceChildren(cabecera, filtros, meta, kpis, ...notas.filter(Boolean), pestanas, contenedorPestana);
  dibujarPestana();
}

// Los gráficos toman los colores al dibujarse: si cambia el tema, se redibujan.
// Al cruzar el ancho de celular, los filtros pasan a plegarse o a verse siempre.
const redibujar = () => { if (py && estado.semestre) dibujar(); };
MEDIA_OSCURO.addEventListener("change", redibujar);
window.addEventListener("cambio-tema", redibujar);
MEDIA_ANGOSTA.addEventListener("change", redibujar);

// Cambiar solo el # (un marcador, el buscador de Inicio con la página abierta)
// también cambia de pestaña o de alumno. Las pestañas usan replaceState, que
// no dispara hashchange.
window.addEventListener("hashchange", () => {
  const [pedida, correo] = decodeURIComponent(location.hash.slice(1)).split("/");
  if (pedida === "Descargar" && py && estado.filas.length) {
    // La dirección vuelve a la pestaña que se ve: así otro #Descargar lo abre de nuevo.
    history.replaceState(null, "", hashPestana());
    abrirDescargas();
    return;
  }
  if (!py || !estado.semestre || !PESTANAS.some((p) => p.id === pedida)) return;
  if (pedida === "Alumnos" && correo) { irAFicha(correo.toLowerCase()); return; }
  if (pedida === "Dudas") leerHashDudas(correo);
  else if (pedida === estado.pestana) return;
  cerrarDetalle();
  estado.pestana = pedida;
  dibujar();
});

async function iniciar() {
  // La pestaña va en la dirección (#Grupos), para poder mandar un enlace directo.
  // #Alumnos/<correo> abre directo la ficha de ese alumno (el buscador de Inicio).
  const [pedida, correo] = decodeURIComponent(location.hash.slice(1)).split("/");
  if (PESTANAS.some((p) => p.id === pedida)) estado.pestana = pedida;
  if (pedida === "Dudas") leerHashDudas(correo);
  const alumnoPedido = pedida === "Alumnos" && correo ? correo.toLowerCase() : null;
  try {
    app.replaceChildren(el("p", { class: "cargando" }, "Cargando…"));
    const [semestres, modulos] = await Promise.all([api("/api/semestres"), modulosActivos(), iniciarPython()]);
    activos = modulos;
    estado.semestres = semestres;
    if (!semestres.length) {
      app.replaceChildren(caja("aviso", "Todavía no hay datos. Súbalos desde el equipo que opera el curso con: "
        + "python -m modulos.web.subir"));
      return;
    }
    const activo = semestres.find((s) => s.activo);
    estado.activo = activo ? activo.id : null;
    await cargarSemestre(estado.activo || semestres[semestres.length - 1].id);
    if (alumnoPedido) { estado.alumno = alumnoPedido; estado.irAFicha = true; }
    dibujar();
    // #Descargar (el enlace de antes a esa pestaña): la página con el panel abierto.
    if (pedida === "Descargar" && estado.filas.length) {
      history.replaceState(null, "", hashPestana());
      abrirDescargas();
    }
  } catch (e) {
    app.replaceChildren(caja("aviso", `No se pudieron cargar los resultados: ${e.message}`));
  }
}

iniciar();
