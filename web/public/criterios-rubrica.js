// Configuración › Tests › Criterios: se ve cuando el semestre corrige con
// rúbrica (Tests › Corrección), junto a Rúbricas.
//
// Los criterios con que la IA genera las rúbricas de Tests (modulos/tests/
// rubrica.py): cada uno es una dimensión con cinco niveles abstractos, y puede
// tener una condición (solo se evalúa en las preguntas que la cumplen). Aquí
// se agregan, se quitan, se renombran y se describen. Se guardan en
// tests_semanales/criterios.json del semestre, con el etag que se leyó y con
// historial, como los demás archivos de Configuración. Sin ese archivo el
// semestre usa los de la plataforma (rubrica_base/criterios.json), y el
// primer Guardar los deja como propios.
//
// Cambiar la descripción, los niveles, la guía, la condición, el largo
// esperado o el orden deja desactualizadas las rúbricas generadas con los
// criterios de antes (rubrica.huella_criterios); el nombre no. «Ver qué
// cambia» dice cuáles, antes de guardar. «en_nota» y las demás claves que no
// se editan aquí se guardan como estaban. Las cuentas están en rubrica.js.

import { api, caja, confirmar, conDetalle, el, nombrarInstancias, nombreInstancia } from "./comun.js";
import { cargarConfiguracion } from "./configuracion.js";
import { leerCsv } from "./csv.js";
import { RUTA as RUTA_PREGUNTAS, semanasDe } from "./preguntas.js";
import { leerArchivo } from "./rubricas.js";
import * as R from "./rubrica.js";

const RUBRICA_GUARDADA = /^tests_semanales\/rubricas\/([1-9]\d{0,2})\.json$/;

const urlArchivo = (semestre, ruta) =>
  `/api/archivo/${encodeURIComponent(semestre)}/${ruta.split("/").map(encodeURIComponent).join("/")}`;

const copia = (x) => JSON.parse(JSON.stringify(x));
const sinBom = (t) => t.replace(/^﻿/, "");

/** Un textarea que crece con lo que se escribe. */
function area(valor, alEscribir, attrs = {}) {
  const t = el("textarea", { rows: "2", spellcheck: "true", ...attrs }, valor ?? "");
  const ajustar = () => { if (!t.offsetParent) return; t.style.height = "auto"; t.style.height = `${t.scrollHeight + 2}px`; };
  t.addEventListener("input", () => { alEscribir(t.value); ajustar(); });
  requestAnimationFrame(ajustar);
  return t;
}

/** La guía como se ve en el campo: una indicación por línea. */
const guiaComoTexto = (g) => (Array.isArray(g) ? g.join("\n") : g ? String(g) : "");
const guiaDeTexto = (t) => t.split("\n").map((l) => l.trim()).filter(Boolean);

/** `alCambiar(hay)` avisa si hay cambios sin guardar; `alGuardar()`, después de guardar. */
export function vistaCriterios({ semestre, alCambiar = () => {}, alGuardar = () => {} }) {
  const cuerpo = el("div", {}, el("p", { class: "cargando" }, "Cargando los criterios…"));
  let base = null; // los de la plataforma
  let vigentes = null; // los que usa hoy el semestre: los suyos o, sin archivo, los de la plataforma
  let propios = false; // si el semestre tiene tests_semanales/criterios.json
  let etag = null;
  let trabajo = null; // lo que se está editando
  let correccion = "pauta";
  // Los ids provisorios de los criterios agregados en pantalla: al guardar, el id sale del nombre.
  const provisorios = new Set();

  const lista = el("div", { class: "lista-criterios" });
  const problemas = el("div");
  const queCambia = el("div");
  const mensaje = el("div");
  const estado = el("span", { class: "estado-guardado" }, "Sin cambios");
  const guardar = el("button", { class: "primario", type: "button", disabled: true }, "Guardar");
  const ver = el("button", { class: "secundario", type: "button", disabled: true }, "Ver qué cambia");
  const extension = el("select", { "aria-label": "Largo esperado de una respuesta" },
    Object.entries(R.EXTENSIONES).map(([v, t]) => el("option", { value: v }, t)));

  /** Lo que se guardaría: el archivo de siempre con los criterios editados. */
  const paraGuardar = () => trabajo;
  const hayCambios = () => trabajo && R.textoCambiosCriterios(vigentes, trabajo) !== "";
  // Además de validar_criterios: un criterio nuevo necesita nombre (de él sale su id).
  // En pantalla cada problema va con el nombre del criterio, no con su id.
  const todosLosProblemas = () => {
    const nombres = new Map(trabajo.criterios.map((c) => [String(c.id ?? ""), c.nombre || c.id]));
    return [
      ...trabajo.criterios.filter((c) => !String(c.nombre ?? "").trim()).map((c) => `${c.id}: falta el nombre`),
      ...R.validarCriterios(trabajo).map((p) => {
        const [id, ...resto] = p.split(": ");
        return resto.length && nombres.has(id) ? [nombres.get(id), ...resto].join(": ") : p;
      }),
    ];
  };

  function revisar() {
    const hay = hayCambios();
    const malos = hay ? todosLosProblemas() : [];
    problemas.replaceChildren(...(malos.length
      ? [caja("aviso", el("div", {}, el("p", {}, "Antes de guardar falta:"), el("ul", {}, malos.map((p) => el("li", {}, p)))))]
      : []));
    guardar.disabled = !hay || malos.length > 0;
    ver.disabled = !hay;
    estado.textContent = malos.length ? "No se puede guardar todavía" : hay ? "Cambios sin guardar" : "Sin cambios";
    estado.classList.toggle("pendiente", hay);
    queCambia.replaceChildren();
    alCambiar(Boolean(hay));
  }

  function tarjeta(c, i) {
    const n = trabajo.criterios.length;
    const nombre = el("input", { type: "text", value: c.nombre ?? "", size: 40, maxlength: "80",
      "aria-label": `Nombre del criterio ${i + 1}` });
    nombre.addEventListener("input", () => { c.nombre = nombre.value.trim(); titulo.textContent = c.nombre || c.id; revisar(); });
    const titulo = el("h4", {}, c.nombre || c.id);
    const descripcion = area(c.descripcion, (v) => { c.descripcion = v.trim(); revisar(); },
      { "aria-label": `Descripción de ${c.nombre || c.id}` });
    const niveles = R.NIVELES.map((k) => el("label", { class: "campo campo-ancho" },
      k === "1" ? "Nivel 1 (el más bajo)" : k === "5" ? "Nivel 5 (el más alto)" : `Nivel ${k}`,
      area(c.niveles?.[k], (v) => { c.niveles = { ...R.NIVELES.reduce((o, x) => ({ ...o, [x]: "" }), {}), ...c.niveles, [k]: v.trim() }; revisar(); })));
    const conCondicion = el("input", { type: "checkbox", checked: "condicion" in c });
    const condicion = area(c.condicion, (v) => { c.condicion = v.trim(); revisar(); },
      { "aria-label": `Condición de ${c.nombre || c.id}` });
    const cajaCondicion = el("label", { class: "campo campo-ancho" }, "Cuándo aplica", condicion);
    cajaCondicion.hidden = !("condicion" in c);
    conCondicion.addEventListener("change", () => {
      if (conCondicion.checked) c.condicion = condicion.value.trim(); else delete c.condicion;
      cajaCondicion.hidden = !conCondicion.checked;
      revisar();
    });
    const textoGuia = guiaComoTexto(c.guia);
    const guia = area(textoGuia, (v) => {
      // Sin tocarla queda como estaba (lista o texto); vacía, se quita.
      const lineas = guiaDeTexto(v);
      if (lineas.length) c.guia = lineas; else delete c.guia;
      revisar();
    }, { "aria-label": `Guía de ${c.nombre || c.id}` });
    const mover = (d) => {
      const [x] = trabajo.criterios.splice(i, 1);
      trabajo.criterios.splice(i + d, 0, x);
      dibujarLista();
      revisar();
    };
    const quitar = async () => {
      const aviso = c.id === R.CRITERIO_ORIGINALIDAD
        ? " Es el que da la originalidad del correo: sin él, el correo con rúbrica no la trae." : "";
      if (!await confirmar(`¿Quitar «${c.nombre || c.id}»?${aviso} Se quita recién al guardar.`, "Quitar", "peligro")) return;
      trabajo.criterios.splice(i, 1);
      dibujarLista();
      revisar();
    };
    const marcas = [
      c.en_nota === false ? el("span", { class: "pildora" }, "no suma a la nota") : null,
      c.id === R.CRITERIO_ORIGINALIDAD ? el("span", { class: "pildora" }, "da la originalidad del correo") : null,
    ];
    return el("section", { class: "tarjeta-pregunta criterio" },
      el("header", {}, titulo, ...marcas,
        el("button", { class: "secundario", type: "button", disabled: i === 0, onclick: () => mover(-1),
          "aria-label": `Subir ${c.nombre || c.id}` }, "↑"),
        el("button", { class: "secundario", type: "button", disabled: i === n - 1, onclick: () => mover(1),
          "aria-label": `Bajar ${c.nombre || c.id}` }, "↓"),
        el("button", { class: "secundario", type: "button", onclick: quitar }, "Quitar")),
      el("label", { class: "campo" }, "Nombre", nombre),
      el("p", { class: "nota-pie" }, provisorios.has(c.id) ? "Criterio nuevo: su id sale del nombre al guardar."
        : `Id: ${c.id}. No cambia: las rúbricas guardadas van por él.`),
      el("label", { class: "campo campo-ancho" }, "Qué evalúa", descripcion),
      el("details", { class: "niveles-criterio", open: !c.niveles || R.NIVELES.some((k) => !c.niveles[k]) },
        el("summary", {}, "Los cinco niveles"), niveles),
      el("label", { class: "interruptor" }, conCondicion, "Solo se evalúa en las preguntas que cumplen una condición"),
      cajaCondicion,
      el("details", { class: "guia-criterio", open: false },
        el("summary", {}, "Guía para la IA (opcional)"),
        el("p", { class: "nota-pie" }, "Una indicación por línea, para proyectar los niveles sobre cada pregunta. "
          + "Por ejemplo: «Nivel 1: el error de fondo más probable en esta pregunta»."),
        guia));
  }

  function dibujarLista() {
    lista.replaceChildren(...trabajo.criterios.map(tarjeta));
  }

  function agregar() {
    const nombre = `Criterio ${trabajo.criterios.length + 1}`;
    const id = R.idNuevo("nuevo", trabajo.criterios.map((c) => c.id));
    provisorios.add(id);
    trabajo.criterios.push({ id, nombre, descripcion: "", niveles: Object.fromEntries(R.NIVELES.map((k) => [k, ""])) });
    dibujarLista();
    revisar();
    const ultimo = lista.lastElementChild;
    ultimo?.scrollIntoView({ behavior: "smooth", block: "start" });
    ultimo?.querySelector("input[type=text]")?.select();
  }

  // El id de un criterio agregado aquí sale de su nombre al guardar; antes es provisorio.
  function conIdsNuevos(datos) {
    const usados = datos.criterios.filter((c) => !provisorios.has(c.id)).map((c) => c.id);
    for (const c of datos.criterios) {
      if (!provisorios.has(c.id)) continue;
      c.id = R.idNuevo(c.nombre, usados);
      usados.push(c.id);
    }
    return datos;
  }

  /** Las rúbricas guardadas del semestre: [[instancia, { clave: rúbrica }], …]. La lista se pide de nuevo:
   * un trabajo puede haber generado alguna mientras la pestaña estaba abierta. */
  async function rubricasGuardadas() {
    const archivos = await api(`/api/archivos/${encodeURIComponent(semestre)}`);
    const rutas = archivos.map((a) => a.ruta).filter((r) => RUBRICA_GUARDADA.test(r));
    const salida = [];
    for (const ruta of rutas) {
      const leido = await leerArchivo(semestre, ruta);
      if (!leido) continue;
      try {
        salida.push([Number(ruta.match(RUBRICA_GUARDADA)[1]), JSON.parse(sinBom(leido.texto)).rubricas || {}]);
      } catch { /* una rúbrica que no se entiende no cambia de estado */ }
    }
    return salida;
  }

  async function calcularQueCambia() {
    const nuevos = conIdsNuevos(copia(paraGuardar()));
    const [antes, despues, guardadas] = await Promise.all([
      R.huellaCriterios(vigentes), R.huellaCriterios(nuevos), rubricasGuardadas()]);
    return { ...R.rubricasQueCambian(guardadas, antes, despues), igual: antes === despues, nuevos };
  }

  const textoRubrica = (f) => `${nombreInstancia(f.instancia)} · ${f.clave} (${R.textoEstado(f.estado)})`;

  function mostrarQueCambia({ quedanViejas, vuelven, igual }) {
    const cambios = R.textoCambiosCriterios(vigentes, paraGuardar());
    const partes = [el("p", {}, el("strong", {}, "Al guardar: "), cambios, ".")];
    if (igual) {
      partes.push(el("p", {}, "Ninguna rúbrica queda desactualizada: el nombre de un criterio no entra en la rúbrica."));
    } else if (!quedanViejas.length) {
      partes.push(el("p", {}, "Ninguna rúbrica guardada queda desactualizada."));
    } else {
      partes.push(el("p", {}, `Quedan desactualizadas ${quedanViejas.length === 1 ? "1 rúbrica" : `${quedanViejas.length} rúbricas`}: `
        + "hay que generarlas de nuevo en Tests › Rúbricas."
        + (correccion === "rubrica" ? " Mientras tanto, esas instancias no se corrigen." : "")),
      el("ul", {}, quedanViejas.map((f) => el("li", {}, textoRubrica(f)))));
    }
    if (vuelven.length) {
      partes.push(el("p", {}, `Vuelven a quedar al día ${vuelven.length === 1 ? "1 rúbrica" : `${vuelven.length} rúbricas`}, `
        + "generadas con estos mismos criterios:"), el("ul", {}, vuelven.map((f) => el("li", {}, textoRubrica(f)))));
    }
    partes.push(el("p", { class: "nota-pie" }, "Lo ya corregido no cambia."));
    queCambia.replaceChildren(caja("info", el("div", {}, partes)));
  }

  ver.addEventListener("click", async () => {
    ver.disabled = true;
    queCambia.replaceChildren(el("p", { class: "cargando" }, "Revisando las rúbricas guardadas…"));
    try {
      mostrarQueCambia(await calcularQueCambia());
    } catch (e) {
      queCambia.replaceChildren(caja("aviso", `No se pudieron revisar las rúbricas: ${e.message}`));
    } finally {
      ver.disabled = !hayCambios();
    }
  });

  guardar.addEventListener("click", async () => {
    if (todosLosProblemas().length) return;
    guardar.disabled = true;
    mensaje.replaceChildren();
    let cambio;
    try {
      cambio = await calcularQueCambia();
    } catch (e) {
      mensaje.replaceChildren(caja("aviso", `No se pudieron revisar las rúbricas: ${e.message}`));
      guardar.disabled = false;
      return;
    }
    if (cambio.quedanViejas.length) {
      mostrarQueCambia(cambio);
      const n = cambio.quedanViejas.length;
      if (!await confirmar(`${n === 1 ? "Una rúbrica guardada queda desactualizada" : `${n} rúbricas guardadas quedan `
        + "desactualizadas"} y hay que generarlas de nuevo. ¿Guardar los criterios?`, "Guardar")) {
        guardar.disabled = false;
        return;
      }
    }
    const detalle = `Criterios de las rúbricas: ${R.textoCambiosCriterios(vigentes, cambio.nuevos)}`;
    try {
      const r = await api(urlArchivo(semestre, R.RUTA_CRITERIOS), {
        method: "PUT", body: `${JSON.stringify(cambio.nuevos, null, 2)}\n`,
        headers: { "content-type": "application/json; charset=utf-8",
          ...(propios && etag ? { "if-match": etag } : { "if-none-match": "*" }), ...conDetalle(detalle) },
      });
      etag = r?.etag ?? null;
      propios = true;
      provisorios.clear();
      vigentes = copia(cambio.nuevos);
      trabajo = copia(cambio.nuevos);
      dibujarTodo();
      mensaje.replaceChildren(caja("exito", cambio.quedanViejas.length
        ? el("span", {}, "Guardado. Genere de nuevo las rúbricas desactualizadas en ",
          el("a", { href: "#datos/rubricas" }, "Rúbricas"), ".")
        : "Guardado."));
      alGuardar();
    } catch (e) {
      mensaje.replaceChildren(caja("aviso", el("span", {}, `No se pudo guardar: ${e.message} `,
        el("button", { class: "secundario", type: "button", onclick: cargar }, "Recargar"))));
      revisar();
    }
  });

  extension.addEventListener("change", () => { trabajo.extension = extension.value; revisar(); });

  const volver = el("button", { class: "secundario", type: "button" }, "Partir de los de la plataforma");
  volver.addEventListener("click", async () => {
    if (!base) return;
    if (hayCambios() && !await confirmar("Se reemplaza lo que hay en pantalla por los criterios de la plataforma. "
      + "No se guarda hasta pulsar Guardar.", "Reemplazar")) return;
    trabajo = copia(base);
    provisorios.clear();
    dibujarTodo(false);
    revisar();
  });

  function dibujarTodo(limpiarMensaje = true) {
    extension.value = trabajo.extension ?? "parrafo";
    dibujarLista();
    if (limpiarMensaje) mensaje.replaceChildren();
    cuerpo.replaceChildren(
      el("p", { class: "uso-pestana" }, "Con qué criterios genera la IA las rúbricas de Tests. Cada criterio es una "
        + "dimensión con cinco niveles; al generar la rúbrica de una pregunta, la IA los lleva a esa pregunta y su pauta."),
      el("p", { class: "nota-pie" }, propios
        ? "Este semestre tiene sus propios criterios."
        : "Este semestre usa los criterios de la plataforma. Al guardar, quedan como propios del semestre.",
      " ", base && propios ? volver : null),
      el("div", { class: "fila-campos" }, el("label", { class: "campo" }, "Largo esperado de una respuesta", extension)),
      lista,
      el("div", { class: "acciones" }, el("button", { class: "secundario", type: "button", onclick: agregar },
        "+ Agregar criterio")),
      el("p", { class: "nota-pie" }, "Cambiar qué evalúa un criterio, sus niveles, su condición, su guía, el orden o el "
        + "largo esperado deja desactualizadas las rúbricas generadas antes; cambiar solo el nombre, no."),
      problemas,
      queCambia,
      el("div", { class: "barra-guardar" }, ver, el("span", { class: "espacio" }), estado, guardar),
      mensaje);
    revisar();
  }

  async function cargar() {
    cuerpo.replaceChildren(el("p", { class: "cargando" }, "Cargando los criterios…"));
    try {
      const [leido, deBase, preguntas, conf] = await Promise.all([
        leerArchivo(semestre, R.RUTA_CRITERIOS),
        fetch(R.CRITERIOS_BASE, { cache: "no-store" }).then((r) => (r.ok ? r.json() : null)).catch(() => null),
        leerArchivo(semestre, RUTA_PREGUNTAS).catch(() => null),
        cargarConfiguracion(semestre).catch(() => null)]);
      base = Array.isArray(deBase?.criterios) ? deBase : null;
      correccion = conf?.correccion || "pauta";
      if (preguntas?.texto?.trim()) {
        try { nombrarInstancias(semanasDe(leerCsv(preguntas.texto)).map((x) => [x.numero, x.nombre])); } catch { /* sin nombres */ }
      }
      propios = Boolean(leido);
      etag = leido?.etag ?? null;
      let datos = null;
      if (leido) {
        try { datos = JSON.parse(sinBom(leido.texto)); } catch { datos = null; }
      } else {
        datos = base;
      }
      if (!datos || !Array.isArray(datos.criterios)) {
        cuerpo.replaceChildren(caja("aviso", leido
          ? el("span", {}, "criterios.json del semestre no se entiende. ", base ? "Puede partir de los de la plataforma y "
            + "guardarlos encima." : "", base ? el("button", { class: "secundario", type: "button", onclick: () => {
            vigentes = { criterios: [] }; trabajo = copia(base); dibujarTodo(); } }, "Partir de los de la plataforma") : null)
          : "No se pudieron leer los criterios de la plataforma."));
        return;
      }
      vigentes = copia(datos);
      trabajo = copia(datos);
      dibujarTodo();
      const malos = R.validarCriterios(vigentes);
      if (malos.length) {
        mensaje.replaceChildren(caja("aviso", `Los criterios guardados tienen problemas (${malos.join("; ")}): `
          + "mientras no se arreglen, no se generan rúbricas."));
      }
    } catch (e) {
      cuerpo.replaceChildren(caja("aviso", `No se pudieron leer los criterios: ${e.message}`));
    }
  }

  cargar();
  return cuerpo;
}
