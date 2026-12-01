// Inicio: en qué va el curso, qué requiere atención y cuánto se ha gastado en
// la API. Los gráficos y las tablas del semestre están en Resultados. Lo de un
// módulo apagado (modulos.js) no aparece: sin Tests, ni la instancia en curso
// ni sus avisos. Los avisos sobre los correos de los alumnos (rebotes y
// repetidos) salen de avisos.js. Las dudas de los alumnos (dudas.js) llegan
// después, cuando baja el log: cuántas respondió la IA desde ayer y, en
// «Requiere atención», cuántas esperan a una persona.

import {
  api, caja, chipSemestre, el, fallidosSinResolver, fechaCorta, historialTrabajos, modulosActivos, navegacion,
  nombreFlujo, normalizar, preciosApi, seguirTrabajo, sobreQue,
} from "./comun.js";
import { flechasCiclo, leerCiclo, textoSinPaso } from "./ciclo.js";
import {
  correosRepetidos, filasDe, rebotesVigentes, textoDosCorreos, textoRepetidos, ultimoChequeo,
} from "./avisos.js";
import { AUTO } from "./configuracion.js";
import { leerCsv } from "./csv.js";
import { listaDeDudas, resumenDudas, textoDesdeAyer, textoEsperan } from "./dudas.js";
import { formatoUsd, leerConsumo, notaMezcla, sumarConsumo } from "./consumo.js";
import { moduloDeFlujo, seMuestra } from "./modulos.js";
import { faltasDeInstancias } from "./rubrica.js";

document.getElementById("nav").replaceWith(navegacion());
const app = document.getElementById("app");

const enlaceTests = (texto, paso) => el("a", { href: `/tests#${paso}` }, texto);
const DIA = 864e5;

// ---------------------------------------------------------------- la semana

/** La semana abierta como tarjeta: su título y las flechas del ciclo. */
function tarjetaSemana(c) {
  const p = c.proximoPaso();
  // Formato nuevo (preguntas.csv con Instancia): sin semanas, cada una con su envío y su cierre.
  const legado = c.legado !== false;
  if (!p?.paso) return el("p", { class: "nota-pie" }, textoSinPaso(c));
  const sobre = legado ? (p.paso === "enviar" ? "Próxima semana" : "Semana en curso")
    : p.paso === "enviar" ? "Próxima instancia"
      : p.abiertas > 1 ? `Abierta, y ${p.abiertas - 1} más` : "Abierta";
  // El interruptor de revisión de esa instancia, dicho en pocas palabras (se cambia en Tests › Evaluar).
  const modo = legado ? null : c.modoDe?.(p.semana);
  return el("section", { class: "franja-semana", "aria-label": legado ? "Semana en curso" : "Instancia en curso" },
    el("div", { class: "franja-cabeza" },
      el("div", {},
        el("div", { class: "franja-sobre" }, sobre),
        el("div", { class: "franja-titulo" }, legado ? `Semana ${p.semana}` : c.nombre(p.semana)),
        modo ? el("div", { class: "franja-modo" }, textoModoInicio(modo)) : null)),
    flechasCiclo(c, enlaceTests));
}

/** El modo de la instancia en curso, para Inicio. */
export function textoModoInicio(modo) {
  return modo === AUTO ? "El feedback se envía automáticamente, sin revisión." : "Las correcciones se revisan antes de enviarse.";
}

// ---------------------------------------------------------------- requiere atención

const enlaceAlumnos = (texto = "Alumnos") => el("a", { href: "/datos#datos/alumnos" }, texto);
const ojo = (...texto) => el("li", { class: "ojo" }, el("strong", {}, "Atención:"), " ", ...texto);

/**
 * Los avisos sobre los correos de los alumnos, como ítems de la lista: los que
 * rebotan, los repetidos en alumnos.csv y, en el último chequeo de Tareas, un
 * alumno con dos correos. Nada de esto bloquea: hay casos válidos.
 */
async function avisosAlumnos(semestre, activos) {
  const base = `/api/archivo/${encodeURIComponent(semestre)}/`;
  const leer = (ruta) => fetch(base + ruta, { cache: "no-store" }).then((r) => (r.ok ? r.text() : "")).catch(() => "");
  const json = (texto) => { try { return JSON.parse(texto); } catch { return null; } };
  const conTareas = seMuestra(activos, "tareas");
  const [textoAlumnos, rebotesTests, rebotesTareas, cache] = await Promise.all([
    leer("alumnos.csv"), leer("tests_semanales/cache/rebotes.json"), leer("tareas/cache/rebotes.json"),
    conTareas ? api(`/api/archivos/${encodeURIComponent(semestre)}?prefijo=tareas/cache/`).catch(() => []) : [],
  ]);
  const alumnos = textoAlumnos.trim() ? filasDe(leerCsv(textoAlumnos)) : [];
  const items = [];
  // Los dos flujos leen el mismo buzón: un rebote puede estar en los dos archivos.
  const rebotes = rebotesVigentes([...(json(rebotesTests)?.rebotes || []), ...(json(rebotesTareas)?.rebotes || [])],
    alumnos);
  for (const r of rebotes) {
    const detalle = [r.asunto && `«${r.asunto}»`, r.fecha && fechaCorta(new Date(r.fecha)), r.motivo].filter(Boolean);
    items.push(el("li", { title: detalle.join(" · ") || null },
      `El correo de ${r.nombre} (${r.correo}) rebota: corríjalo en `, enlaceAlumnos(), "."));
  }
  const repetidos = correosRepetidos(alumnos);
  if (repetidos.length) items.push(ojo(textoRepetidos(repetidos), " ", enlaceAlumnos("Ver")));
  const chequeo = ultimoChequeo(cache);
  const informe = chequeo ? json(await leer(chequeo.ruta)) : null;
  for (const d of informe?.dos_correos || []) {
    items.push(ojo(textoDosCorreos(chequeo.tarea, d), " ", el("a", { href: "/tareas#generar" }, "Revisar")));
  }
  return items;
}

/**
 * Lo que alguien del equipo tiene que resolver, cada cosa con su enlace. Sin
 * Tests no hay ciclo (`c` es null), y los trabajos fallidos de un módulo
 * apagado no se cuentan. `deAlumnos` son los avisos de avisosAlumnos, que van primero.
 */
function atencion(c, trabajos, consumo, precios, activos, deAlumnos = [], sinRubricas = []) {
  const items = [...deAlumnos];
  // Con rúbrica, una instancia sin todas aprobadas no se corrige: se dice qué
  // falta, y su evaluación fallida no se repite como otro aviso.
  for (const [n, faltas] of sinRubricas) items.push(el("li", {}, avisoSinRubricas(c.nombre(n), faltas), " ",
    el("a", { href: `/datos#datos/rubricas/${n}` }, "Aprobarlas")));
  const bloqueadas = new Set(sinRubricas.map(([n]) => String(n)));
  // Las respuestas sin nota, por instancia: Tests › Evaluar de esa instancia dice de quiénes son.
  for (const n of c ? c.enviadas().filter((k) => c.estadoDe(k).sinNota) : []) {
    const k = c.estadoDe(n).sinNota;
    items.push(el("li", {}, `${k} ${k === 1 ? "respuesta" : "respuestas"} sin nota en ${c.mencion(n)}. `,
      el("a", { href: `/tests#evaluar/${n}` }, "Ver")));
  }
  // Las correcciones que esperan al docente: no salen solas, aunque después
  // la instancia haya pasado a automático. Las descartadas ya están cerradas.
  for (const [n, cuantas] of c?.porRevisar ? c.porRevisar() : []) {
    items.push(el("li", {}, avisoPorRevisar(cuantas, c.nombre(n)), " ",
      el("a", { href: `/tests#revisar/${n}` }, "Revisar")));
  }
  for (const f of fallidosSinResolver(trabajos).filter((t) => seMuestra(activos, moduloDeFlujo(t.flujo))
    && !(t.flujo === "tests.evaluar" && bloqueadas.has(String(t.argumentos?.instancia))))) {
    const sobre = f.argumentos?.instancia ? ` de ${sobreQue(f.argumentos)}`
      : f.argumentos?.semana ? ` de la semana ${f.argumentos.semana}` : f.argumentos?.tarea ? ` de ${f.argumentos.tarea}` : "";
    const veces = f.intentos > 1 ? `, ${f.intentos} intentos` : "";
    items.push(el("li", {}, `Falló ${nombreTrabajo(f)}${sobre} (${fechaCorta(new Date(f.creado))}${veces}) y no se volvió a ejecutar. `,
      el("a", { href: "#resultado", onclick: (e) => { e.preventDefault(); verTrabajo(f); } }, "Ver")));
  }
  const sinPrecio = sumarConsumo(consumo.flatMap((t) => leerConsumo(t.lineas.join("\n"))), precios).sinPrecio;
  if (sinPrecio.length) {
    items.push(el("li", {}, `Faltan los precios de la API de ${sinPrecio.join(", ")}. `,
      el("a", { href: "/datos#parametros" }, "Cargarlos")));
  }
  // Sin nada, oculta: las dudas que esperan pueden llegar después (avisoDudas).
  return el("section", { class: "atencion-inicio", hidden: !items.length }, el("h2", {}, "Requiere atención"),
    el("ul", {}, items));
}

/**
 * Las dudas, cuando llega log_envios.csv, que pesa: se pide después de
 * dibujar, para no demorar el resto. «La IA respondió 3 dudas desde ayer» en
 * `linea` y, en la sección de atención, las de la última semana que esperan a
 * una persona. Sin dudas no aparece nada; si el log no llega, tampoco.
 */
async function avisoDudas(semestre, seccion, linea, pagina = "tests") {
  const r = await fetch(`/api/archivo/${encodeURIComponent(semestre)}/log_envios.csv`, { cache: "no-store" });
  if (!r.ok) return;
  const { respondidasDesdeAyer, esperan } = resumenDudas(listaDeDudas(await r.text()));
  if (respondidasDesdeAyer) {
    linea.replaceChildren(textoDesdeAyer(respondidasDesdeAyer), " ", el("a", { href: `/${pagina}#tutoria` }, "Verlas"));
    linea.hidden = false;
  }
  if (esperan && seccion) {
    seccion.querySelector("ul").append(el("li", {}, textoEsperan(esperan), " ",
      el("a", { href: `/${pagina}#tutoria/espera` }, "Ver")));
    seccion.hidden = false;
  }
}

/** «Control 2 no se corrige hasta aprobar sus rúbricas: P1 sin rúbrica · Control P2 propuesta.» */
export function avisoSinRubricas(nombre, faltas) {
  return `${nombre} no se corrige hasta aprobar sus rúbricas: ${faltas.join(" · ")}.`;
}

/**
 * Las instancias que todavía se van a corregir: las enviadas sin corregir y
 * la próxima ya confirmada. Con rúbrica, a esas les tiene que estar todo aprobado.
 */
export function porCorregir(c) {
  const salida = c.enviadas().filter((n) => !c.estadoDe(n).corregidas || c.estadoDe(n).sinNota);
  const p = c.proximoPaso();
  if (p?.paso === "enviar" && !p.borrador && !salida.includes(p.semana)) salida.push(p.semana);
  return salida;
}

/** Lo que falta para corregir con rúbrica (rubrica.js), si el semestre corrige así. */
async function faltasRubricas(c, semestre) {
  if (c?.configuracion?.correccion !== "rubrica") return [];
  const leer = async (ruta) => {
    const r = await fetch(`/api/archivo/${encodeURIComponent(semestre)}/${ruta.split("/").map(encodeURIComponent).join("/")}`,
      { cache: "no-store" });
    return r.ok ? r.text() : null;
  };
  return faltasDeInstancias(c.preguntas, porCorregir(c), leer, c.configuracion?.grupos ?? null,
    c.configuracion?.opciones?.preguntas_por_test ?? null).catch(() => []);
}

/** «12 correcciones esperando revisión (Control 2)». */
export function avisoPorRevisar(cuantas, nombre) {
  return `${cuantas} ${cuantas === 1 ? "corrección esperando" : "correcciones esperando"} revisión (${nombre}).`;
}

const NOMBRES = {
  "tests.enviar": "el envío", "tests.evaluar": "la evaluación", "tests.feedback": "el envío del feedback",
  "tests.resumen": "el resumen",
  "tests.tutoria": "la respuesta a dudas", "tests.experimento": "la prueba de criterio",
  "tests.rubrica": "la generación de rúbricas", "tests.probar_rubrica": "la prueba de rúbrica",
  "tareas.generar": "la generación de preguntas", "tareas.enviar": "el envío", "tareas.recolectar": "la recolección",
  "tareas.corregir": "la corrección", "tareas.segunda": "la segunda oportunidad", "datos.ajustar": "el ajuste de nota",
  "datos.sabana": "la generación de la sábana", "datos.panel": "la actualización de los resultados",
  "tareas.chequeo": "la revisión de entregas", "tests.chequeo": "la revisión del buzón",
};
const nombreTrabajo = (t) => NOMBRES[t.flujo] || `«${nombreFlujo(t)}»`;

// ---------------------------------------------------------------- gasto en la API

const GRUPOS_FLUJO = [
  ["Evaluaciones", (f) => f === "tests.evaluar"],
  ["Dudas de alumnos", (f) => f === "tests.tutoria"],
  ["Resúmenes", (f) => f === "tests.resumen"],
  ["Pruebas de criterio", (f) => f === "tests.experimento"],
  ["Rúbricas", (f) => f === "tests.rubrica" || f === "tests.probar_rubrica"],
  ["Tareas", (f) => f.startsWith("tareas.")],
];

/** Cuánto se gastó: los últimos 7 y 30 días, el semestre, y en qué. */
function gasto(consumo, precios) {
  const total = (lista) => sumarConsumo(lista.flatMap((t) => leerConsumo(t.lineas.join("\n"))), precios);
  const desde = (dias) => consumo.filter((t) => Date.now() - new Date(t.creado) <= dias * DIA);
  const monto = (t) => (t.llamadas ? (t.sinPrecio.length && !t.usd
    ? `${(t.entrada + t.salida).toLocaleString("es-CL")} tokens` : formatoUsd(t.usd)) : "—");
  const tarjeta = (etiqueta, t) => el("div", { class: "kpi" }, el("div", { class: "etiqueta" }, etiqueta),
    el("div", { class: "valor", title: notaMezcla(t) || null }, monto(t)),
    el("div", { class: "sub" }, t.llamadas ? `${t.llamadas.toLocaleString("es-CL")} llamadas` : "sin llamadas"));
  if (!consumo.length) {
    return el("section", {}, el("h2", {}, "Gasto en la API"),
      el("p", { class: "nota-pie" }, "Todavía no hay trabajos con consumo registrado."));
  }
  const semestre = total(consumo);
  const primero = consumo.map((t) => new Date(t.creado)).sort((a, b) => a - b)[0];
  const porGrupo = GRUPOS_FLUJO.map(([nombre, es]) => [nombre, total(consumo.filter((t) => es(t.flujo)))])
    .filter(([, t]) => t.llamadas);
  return el("section", {}, el("h2", {}, "Gasto en la API"),
    el("div", { class: "kpis k3" }, tarjeta("Últimos 7 días", total(desde(7))), tarjeta("Últimos 30 días", total(desde(30))),
      tarjeta("Semestre", semestre)),
    el("p", { class: "nota-pie" }, `${[
      porGrupo.map(([nombre, t]) => `${nombre}: ${monto(t)}`).join(" · "),
      `Registrado desde el ${fechaCorta(primero)}`,
      // Los trabajos de antes, o los de un modelo que no tenía precio cuando
      // corrieron, no traen su US$: se calculan con los precios de hoy.
      notaMezcla(semestre) ? "Lo que no registró su costo se calculó con los precios de hoy" : "",
    ].filter(Boolean).join(". ")}.`));
}

// ---------------------------------------------------------------- pantalla

// Lo que sigue después de un trabajo se hace en su página: desde aquí, un enlace.
const SIGUE_EN = {
  "tests.evaluar": ["/tests#evaluar", "Elegir cuáles evaluar en Tests › Evaluar respuestas"],
  "tareas.corregir": ["/tareas#corregir", "Elegir cuáles corregir en Tareas › Corregir"],
};
function siguePaso(t) {
  if (t.flujo === "tests.experimento" && t.estado === "terminado") {
    return el("p", {}, el("a", { href: "/datos#datos/probar" },
      "Ver la comparación y el CSV en Configuración › IA › Probar criterio"));
  }
  const sigue = SIGUE_EN[t.flujo];
  if (!sigue || !t.prueba || t.estado !== "terminado") return null;
  return el("p", {}, el("a", { href: sigue[0] }, sigue[1]));
}

const detalleTrabajo = el("div", { id: "resultado" });
function verTrabajo(t) {
  seguirTrabajo(t.id, detalleTrabajo, { extra: siguePaso });
  detalleTrabajo.scrollIntoView({ behavior: "smooth", block: "start" });
}
const historial = historialTrabajos({
  incluye: () => true,
  columna: ["Semana o tarea", (a) => (a.instancia ? sobreQue(a) : a.semana ?? a.tarea ?? "")],
  alElegir: verTrabajo,
});

/** Un campo chico para ir directo a la ficha de un alumno (Resultados › Alumnos). */
function buscadorAlumno(semestre) {
  const lista = el("datalist", { id: "lista-alumnos" });
  const campo = el("input", {
    type: "search", list: "lista-alumnos", placeholder: "Buscar alumno…", "aria-label": "Buscar alumno",
  });
  let alumnos = [];
  fetch(`/api/archivo/${encodeURIComponent(semestre)}/alumnos.csv`, { cache: "no-store" })
    .then((r) => (r.ok ? r.text() : ""))
    .then((texto) => {
      if (!texto) return;
      const d = leerCsv(texto);
      const [iN, iC] = [d.columnas.indexOf("Nombre"), d.columnas.indexOf("Correo")];
      alumnos = d.filas.map((f) => ({ nombre: (f[iN] || "").trim(), correo: (f[iC] || "").trim().toLowerCase() }))
        .filter((a) => a.correo);
      lista.replaceChildren(...alumnos.map((a) => el("option", { value: `${a.nombre} · ${a.correo}` })));
    })
    .catch(() => {});
  // Sin tildes ni mayúsculas: "perez" encuentra a Pérez.
  const ir = () => {
    const q = normalizar(campo.value.trim());
    if (!q) return;
    const a = alumnos.find((x) => q.endsWith(x.correo) || x.correo.includes(q))
      || alumnos.find((x) => normalizar(x.nombre).includes(q));
    if (a) {
      location.href = `/resultados#Alumnos/${encodeURIComponent(a.correo)}`;
      return;
    }
    campo.setCustomValidity("No se encontró a ese alumno.");
    campo.reportValidity();
  };
  campo.addEventListener("input", () => campo.setCustomValidity(""));
  campo.addEventListener("change", ir);
  return el("form", { class: "buscar-alumno", role: "search", onsubmit: (e) => { e.preventDefault(); ir(); } },
    campo, lista);
}

async function iniciar() {
  try {
    const semestres = await api("/api/semestres");
    const activo = semestres.find((s) => s.activo);
    if (!activo) {
      app.replaceChildren(caja("aviso", el("span", {}, "No hay un semestre activo. ",
        el("a", { href: "/datos" }, "Selecciónelo o créelo en Configuración"), ".")));
      return;
    }
    const semestre = activo.id;
    const activos = await modulosActivos();
    // La instancia en curso y el buscador de alumnos son de Tests (Resultados lee sus notas).
    const conTests = seMuestra(activos, "tests");
    const [c, trabajos, consumo, precios, deAlumnos] = await Promise.all([
      conTests ? leerCiclo(semestre).catch(() => false) : null,
      api(`/api/trabajos?semestre=${encodeURIComponent(semestre)}`).catch(() => []),
      api(`/api/consumo/${encodeURIComponent(semestre)}`).catch(() => []),
      preciosApi(),
      avisosAlumnos(semestre, activos).catch(() => []),
    ]);
    const sinRubricas = c ? await faltasRubricas(c, semestre) : [];
    const seccionAtencion = c === false ? null : atencion(c, trabajos, consumo, precios, activos, deAlumnos, sinRubricas);
    const lineaDudas = el("p", { class: "nota-pie linea-dudas", hidden: true });
    app.replaceChildren(...[
      el("div", { class: "cabeza-operacion cabeza-inicio" }, chipSemestre(semestre),
        conTests ? buscadorAlumno(semestre) : null),
      c ? tarjetaSemana(c)
        : c === false ? caja("aviso", "No se pudo leer en qué va el curso (notas.csv).") : null,
      seccionAtencion,
      lineaDudas,
      gasto(consumo, precios),
      historial.nodo,
      detalleTrabajo,
    ].filter(Boolean));
    historial.dibujar(semestre);
    // La lista de dudas está en Responder dudas: en Tests o, sin Tests, en Tareas.
    avisoDudas(semestre, seccionAtencion, lineaDudas, conTests ? "tests" : "tareas").catch(() => {});
  } catch (e) {
    app.replaceChildren(caja("aviso", `No se pudo cargar la página: ${e.message}`));
  }
}

iniciar();
