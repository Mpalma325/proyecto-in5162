// Configuración › Tests › Rúbricas: se ve cuando el semestre corrige con
// rúbrica (Configuración › Tests › Corrección).
//
// Las rúbricas de cada instancia de Tests, una por pregunta (modulos/tests/
// rubrica.py): su estado, generarlas (tests.rubrica) o escribirlas a mano,
// verlas y editarlas, aprobarlas y probarlas sobre respuestas ya corregidas
// (tests.probar_rubrica). Lo editado y lo aprobado se guarda en
// tests_semanales/rubricas/<instancia>.json con el etag que se leyó, como los
// demás archivos de Configuración. Una rúbrica aprobada o editada que quedó
// desactualizada se marca; no se regenera sola. Nada de esto manda correos ni
// cambia notas. Las cuentas están en rubrica.js.

import {
  api, caja, confirmar, conDetalle, el, nombrarInstancias, nombreInstancia, pedirTrabajo, respuestaLegible,
  seguirTrabajo, historialTrabajos, urlTrabajos,
} from "./comun.js";
import { leerCsv } from "./csv.js";
import { cargarConfiguracion } from "./configuracion.js";
import { esLegado, RUTA as RUTA_PREGUNTAS, semanasDe } from "./preguntas.js";
import * as R from "./rubrica.js";

const FLUJOS = new Set(["tests.rubrica", "tests.probar_rubrica"]);
const FINALES = new Set(["terminado", "fallido", "cancelado"]);
// El tope del motor (motor/trabajo.py, _probar_rubrica).
const MAXIMO = 300;

const urlArchivo = (semestre, ruta) =>
  `/api/archivo/${encodeURIComponent(semestre)}/${ruta.split("/").map(encodeURIComponent).join("/")}`;

/** El texto y el etag de un archivo; null si no existe. También lo usa Tests › Criterios (criterios.js). */
export async function leerArchivo(semestre, ruta) {
  const r = await fetch(urlArchivo(semestre, ruta), { cache: "no-store" });
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
  return { texto: await r.text(), etag: r.headers.get("etag") };
}

function objetosCsv(texto) {
  const { columnas, filas } = leerCsv(texto);
  return filas.map((f) => Object.fromEntries(columnas.map((c, i) => [c.trim(), f[i] ?? ""])));
}

/** Un textarea que crece con su contenido. `t.ajustar()` lo mide de nuevo (al mostrarse, si estaba oculto). */
function area(valor, alCambiar, attrs = {}) {
  const t = el("textarea", { rows: "2", spellcheck: "true", ...attrs }, valor ?? "");
  t.ajustar = () => { if (!t.offsetParent) return; t.style.height = "auto"; t.style.height = `${t.scrollHeight + 2}px`; };
  t.addEventListener("input", () => { alCambiar(); t.ajustar(); });
  requestAnimationFrame(t.ajustar);
  return t;
}

const corto = (s, n = 110) => {
  const t = String(s ?? "").replace(/\s+/g, " ").trim();
  return t.length > n ? `${t.slice(0, n - 1)}…` : t;
};
const nota = (x) => (String(x ?? "").trim() === "" ? "—" : String(x).replace(".", ","));

/**
 * `instancia`: la que se abre (o null: la última). `alElegir(n)` avisa cuál se
 * está viendo, para la dirección; `alCambiar(hay)`, si hay una edición sin guardar.
 */
export function vistaRubricas({ semestre, instancia = null, alElegir = () => {}, alCambiar = () => {} }) {
  const cuerpo = el("div", {}, el("p", { class: "cargando" }, "Cargando las rúbricas…"));
  const salida = el("div", { class: "salida-rubricas" });
  let tabla = null; // preguntas.csv leído
  let legado = false;
  let actual = null; // id de la instancia
  let criterios = null; // criterios.json (del semestre o la base), o null si no se pudo leer
  let definiciones = null; // { id: criterio }
  let correccion = "pauta";
  let datos = null; // el archivo de rúbricas de la instancia
  let etag = null;
  let items = {}; // { clave: { grupos, pregunta, pauta } }
  let grupos = null; // los del semestre (configuracion.json), o null: los dice preguntas.csv
  let preguntasPorTest = null; // preguntas_por_test del semestre, o null: lo dicen las columnas
  let ahora = {}; // { clave: huellas de ahora }
  let estados = {}; // { clave: { estado, cambios } }
  let abierta = null; // la clave que se está editando
  let editado = false;
  let corriendo = false;
  let atrasada = false; // terminó un trabajo mientras se editaba: hay que releer al cerrar

  const marcar = (hay) => { editado = hay; if (cuerpo.isConnected) alCambiar(hay); };
  // «Control P1» en un semestre de antes; «P1 · Azul y Rojo» con la lista de grupos.
  const rotulo = (clave) => R.rotuloClave(clave, items[clave], grupos);
  const argumentoInstancia = () => ({ [legado ? "semana" : "instancia"]: actual });
  const nombreActual = () => nombreInstancia(actual);

  async function descartar() {
    if (!editado) return true;
    if (!await confirmar("La rúbrica que está editando tiene cambios sin guardar. ¿Descartarlos?", "Descartar",
      "peligro")) return false;
    marcar(false);
    return true;
  }

  // ------------------------------------------------ cargar

  async function cargarInstancia(n) {
    actual = n;
    abierta = null;
    atrasada = false;
    marcar(false);
    alElegir(n);
    cuerpo.replaceChildren(el("p", { class: "cargando" }, "Cargando las rúbricas…"));
    try {
      const archivo = await leerArchivo(semestre, R.rutaRubricas(n));
      datos = archivo ? JSON.parse(archivo.texto.replace(/^﻿/, "")) : { instancia: n, rubricas: {} };
      datos.rubricas ||= {};
      etag = archivo?.etag ?? null;
    } catch (e) {
      cuerpo.replaceChildren(caja("aviso", `No se pudo leer ${R.rutaRubricas(n)}: ${e.message}`));
      return;
    }
    items = R.preguntasDe(tabla, n, grupos, preguntasPorTest) || {};
    ahora = {};
    for (const [clave, item] of Object.entries(items)) ahora[clave] = await R.huellas(item, criterios);
    estados = Object.fromEntries(Object.keys(items).map((c) => [c, R.estadoDe(datos.rubricas[c], ahora[c])]));
    dibujar();
    dibujarPrueba();
  }

  /** Después de un trabajo: las rúbricas y la última prueba, de nuevo desde la nube. */
  async function recargar() {
    if (actual === null) return;
    // Una edición en curso no se pierde: se relee al cerrarla (si se guarda antes, el etag lo frena).
    if (editado) { atrasada = true; dibujar(); dibujarPrueba(); return; }
    const clave = abierta;
    await cargarInstancia(actual);
    if (clave && datos.rubricas[clave] && items[clave]) abrir(clave);
  }

  /** Guarda el archivo de la instancia con el etag que se leyó: si cambió en la nube, no lo pisa. */
  async function guardar(nuevos, detalle) {
    const texto = `${JSON.stringify(nuevos, null, 2)}\n`;
    const r = await api(urlArchivo(semestre, R.rutaRubricas(actual)), {
      method: "PUT", body: texto,
      headers: { "content-type": "application/json; charset=utf-8",
        ...(etag ? { "if-match": etag } : { "if-none-match": "*" }), ...conDetalle(detalle) },
    });
    datos = nuevos;
    etag = r.etag ?? null;
    estados = Object.fromEntries(Object.keys(items).map((c) => [c, R.estadoDe(datos.rubricas[c], ahora[c])]));
  }

  /** Un error al guardar, con la forma de traer la versión de la nube. */
  const errorAlGuardar = (e) => caja("aviso", el("span", {}, `No se pudo guardar: ${e.message} `,
    el("button", { class: "secundario", type: "button", onclick: () => cargarInstancia(actual) }, "Recargar")));

  // ------------------------------------------------ trabajos

  async function correr(flujo, argumentos) {
    corriendo = true;
    dibujar();
    try {
      const id = await pedirTrabajo(semestre, flujo, { ...argumentoInstancia(), ...argumentos, prueba: false });
      seguir(id);
      historial.dibujar(semestre);
    } catch (e) {
      corriendo = false;
      salida.replaceChildren(caja("aviso", `No se pudo pedir el trabajo: ${e.message}`));
      dibujar();
    }
  }

  function seguir(id) {
    corriendo = true;
    seguirTrabajo(id, salida, { alTerminar: async () => {
      corriendo = false;
      historial.dibujar(semestre);
      await recargar();
    } }).catch(() => { corriendo = false; });
  }

  /**
   * Sin `clave`, las que faltan: sin rúbrica, o propuestas desactualizadas
   * (rubrica.generar no toca las aprobadas ni las editadas). Con `clave`, solo
   * esa pregunta aunque ya tenga: si los grupos tienen versiones distintas, va
   * el grupo (el prefijo de la clave) y las de los otros no se tocan.
   */
  async function generar(clave = null) {
    if (!await descartar()) return;
    if (!clave) { correr("tests.rubrica", {}); return; }
    const e = estados[clave];
    if (R.revisada(e.estado) && !await confirmar(`${rotulo(clave)} (${e.estado}) queda como propuesta nueva. ¿Generar?`,
      "Generar de nuevo", "real")) return;
    const grupo = R.grupoDe(clave);
    correr("tests.rubrica", { pregunta: R.numeroDe(clave), ...(grupo ? { grupo } : {}) });
  }

  async function aprobar(clave) {
    if (abierta === clave && !await descartar()) return;
    const e = estados[clave];
    if (e.cambios.length && !await confirmar(`Desde que se generó la rúbrica de ${clave}, ${R.textoCambios(e.cambios)}. `
      + "Se aprueba tal como está. ¿Aprobar?", "Aprobar")) return;
    const nuevos = { ...datos, rubricas: { ...datos.rubricas,
      [clave]: R.aprobada(datos.rubricas[clave], items[clave], ahora[clave]) } };
    try {
      await guardar(nuevos, `Rúbrica de ${nombreActual()}, ${clave}: aprobada`);
    } catch (err) {
      dibujar(errorAlGuardar(err));
      return;
    }
    if (abierta === clave) abrir(clave, `${clave}: aprobada.`);
    else dibujar(caja("exito", `${clave}: aprobada.`));
  }

  // ------------------------------------------------ editor

  const editor = el("div", { class: "editor-rubrica" });

  /**
   * Abre el editor de una pregunta; `exito` es lo que se acaba de guardar, para
   * decirlo ahí mismo. Sin rúbrica, el editor parte en blanco («Escribir a
   * mano»): no se guarda nada hasta «Guardar cambios», y queda editada.
   */
  async function abrir(clave, exito = "") {
    if (abierta !== clave && !await descartar()) return;
    abierta = clave;
    marcar(false);
    const guardada = datos.rubricas[clave] || R.enBlanco(items[clave], ahora[clave], criterios);
    const item = items[clave];
    const estado = estados[clave];
    const ref = guardada.referentes || {};
    const mensaje = el("div", {}, exito ? caja("exito", exito) : null);
    const problemas = el("div");
    const guardarBoton = el("button", { class: "primario", type: "button", disabled: true }, "Guardar cambios");
    const aprobarBoton = R.sePuedeAprobar(estado)
      ? el("button", { class: "secundario", type: "button", onclick: () => aprobar(clave) }, "Aprobar") : null;
    const cerrar = el("button", { class: "secundario", type: "button", onclick: async () => {
      if (!await descartar()) return;
      abierta = null;
      editor.replaceChildren();
      if (atrasada) cargarInstancia(actual); else dibujar();
    } }, "Cerrar");

    const nucleo = area(ref.nucleo, cambio);
    const elementos = area((ref.elementos_requeridos || []).join("\n"), cambio);
    const canonica = area(ref.respuesta_canonica, cambio);
    const modal = area(ref.respuesta_modal_ia, cambio);

    // Un bloque por criterio, en el orden de la rúbrica. Si se apaga «aplica»,
    // los niveles quedan en pantalla por si se vuelve a prender, y no se guardan.
    const bloques = (guardada.criterios || []).map((c) => {
      const d = definiciones?.[c.id];
      const puedeNoAplicar = definiciones ? R.condicional(d) : "aplica" in c;
      const aplica = el("input", { type: "checkbox", checked: c.aplica !== false });
      const motivo = area(c.motivo, cambio);
      const niveles = Object.fromEntries(R.NIVELES.map((n) => [n, area(c.niveles?.[n], cambio)]));
      const campoMotivo = el("label", { class: "campo" }, "Por qué no aplica", motivo);
      const campoNiveles = el("div", { class: "niveles-rubrica" },
        R.NIVELES.map((n) => el("label", { class: "campo" }, `Nivel ${n}`, niveles[n])));
      const pintar = () => {
        campoMotivo.hidden = aplica.checked;
        campoNiveles.hidden = !aplica.checked;
        [motivo, ...Object.values(niveles)].forEach((t) => requestAnimationFrame(t.ajustar));
      };
      aplica.addEventListener("change", () => { pintar(); cambio(); });
      pintar();
      return {
        leer: () => R.criterioGuardado({ id: c.id, aplica: aplica.checked, motivo: motivo.value,
          niveles: Object.fromEntries(R.NIVELES.map((n) => [n, niveles[n].value])) }, puedeNoAplicar),
        nodo: el("fieldset", { class: "seccion criterio-rubrica" },
          el("legend", {}, d?.nombre || c.id, d && d.en_nota === false ? el("span", { class: "tenue" }, " · no va a la nota") : null),
          d?.descripcion ? el("p", { class: "nota-pie" }, d.descripcion) : null,
          puedeNoAplicar ? el("label", { class: "interruptor" }, aplica, "Aplica a esta pregunta") : null,
          campoMotivo, campoNiveles),
      };
    });

    const leido = () => ({
      referentes: { nucleo: nucleo.value, elementos_requeridos: elementos.value.split("\n"),
        respuesta_canonica: canonica.value, respuesta_modal_ia: modal.value },
      criterios: bloques.map((b) => b.leer()),
    });
    const inicial = JSON.stringify(leido());
    function cambio() {
      const hay = JSON.stringify(leido()) !== inicial;
      marcar(hay);
      const malos = hay ? R.problemasRubrica(leido(), definiciones) : [];
      problemas.replaceChildren(...(malos.length ? [caja("aviso", malos.join(" "))] : []));
      guardarBoton.disabled = !hay || malos.length > 0;
      if (aprobarBoton) aprobarBoton.disabled = hay;
    }
    guardarBoton.addEventListener("click", async () => {
      const nueva = R.conEdicion(guardada, leido(), item, ahora[clave]);
      if (R.problemasRubrica(nueva, definiciones).length) return;
      guardarBoton.disabled = true;
      try {
        await guardar({ ...datos, rubricas: { ...datos.rubricas, [clave]: nueva } },
          `Rúbrica de ${nombreActual()}, ${clave}: editada`);
      } catch (e) {
        mensaje.replaceChildren(errorAlGuardar(e));
        guardarBoton.disabled = false;
        return;
      }
      marcar(false);
      abrir(clave, `${clave}: guardada como editada.`);
    });

    const generadaCon = estado.cambios.some((c) => c === "pregunta" || c === "pauta")
      ? el("details", {}, el("summary", {}, "La versión con que se generó"),
        el("h5", {}, "Pregunta"), el("div", { class: "respuesta" }, guardada.pregunta || "—"),
        el("h5", {}, "Pauta"), el("div", { class: "respuesta" }, guardada.pauta || "—")) : null;

    editor.replaceChildren(...[
      el("h4", {}, `${rotulo(clave)} · ${datos.rubricas[clave] ? R.textoEstado(estado.estado) : "escrita manualmente"}`),
      estado.cambios.length ? caja("aviso", `Desactualizada: ${R.textoCambios(estado.cambios)} desde que se generó.`
        + (estado.cambios.includes("criterios") ? " Genérala de nuevo para usar los criterios de ahora." : "")) : null,
      el("details", { class: "pregunta-rubrica" }, el("summary", {}, "La pregunta y la pauta"),
        el("h5", {}, "Pregunta"), el("div", { class: "respuesta" }, item.pregunta),
        el("h5", {}, "Pauta"), el("div", { class: "respuesta" }, item.pauta || "(sin pauta)"),
        generadaCon),
      el("fieldset", { class: "seccion" }, el("legend", {}, "Referentes"),
        el("label", { class: "campo" }, "Núcleo", nucleo),
        el("label", { class: "campo" }, "Elementos requeridos, uno por línea", elementos),
        el("label", { class: "campo" }, "Respuesta esperada", canonica),
        el("label", { class: "campo" }, "Respuesta típica de un asistente de IA", modal)),
      ...bloques.map((b) => b.nodo),
      problemas,
      el("div", { class: "acciones" }, guardarBoton, aprobarBoton, cerrar),
      el("p", { class: "nota-pie" }, "Guardar la deja editada, que cuenta como aprobada."),
      mensaje,
    ].filter(Boolean));
    dibujar();
    editor.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // ------------------------------------------------ la prueba

  const prueba = el("div", { class: "prueba-rubrica" });
  const cuantas = el("input", { type: "number", min: "1", max: String(MAXIMO), step: "1", value: "10" });
  const todas = el("input", { type: "checkbox" });
  const probar = el("button", { class: "secundario", type: "button" }, "Probar la rúbrica");
  const avisoProbar = el("div");
  const pintarProbar = () => {
    const n = Number(cuantas.value);
    const faltan = Object.values(estados).some((e) => e.estado === "sin");
    const malo = !todas.checked && !(Number.isInteger(n) && n >= 1 && n <= MAXIMO);
    cuantas.disabled = todas.checked;
    probar.disabled = corriendo || faltan || malo;
    avisoProbar.replaceChildren(...(faltan ? [el("p", { class: "nota-pie" }, "Para probar, cada pregunta necesita su rúbrica.")]
      : malo ? [caja("aviso", `Elija entre 1 y ${MAXIMO} respuestas, sin decimales.`)] : []));
  };
  cuantas.addEventListener("input", pintarProbar);
  todas.addEventListener("change", pintarProbar);
  probar.addEventListener("click", async () => {
    const primero = R.prefijosDe(tabla, grupos)[0];
    const k = Object.keys(items).filter((c) => items[c].grupos.includes(primero)).length;
    const cuanto = todas.checked ? "todas las respuestas corregidas" : `hasta ${Number(cuantas.value)} respuestas`;
    if (!await confirmar(`Se corrigen con la rúbrica ${cuanto} de ${nombreActual()} (${k} llamadas a la API por `
      + "respuesta). No envía correos ni cambia notas. ¿Probar?", "Probar")) return;
    if (!await descartar()) return;
    correr("tests.probar_rubrica", todas.checked ? { todas: true } : { n: Number(cuantas.value) });
  });

  /** La última prueba de la instancia: el resumen y las notas antes y con la rúbrica. */
  async function dibujarPrueba() {
    let ultima = null;
    try {
      const lista = await api(`/api/archivos/${encodeURIComponent(semestre)}?prefijo=tests_semanales/data/`);
      ultima = R.ultimaPrueba(lista, actual);
    } catch { /* sin la lista, sin la última prueba */ }
    if (!ultima) { prueba.replaceChildren(); return; }
    let filas;
    try {
      filas = objetosCsv((await leerArchivo(semestre, ultima.ruta))?.texto ?? "");
    } catch (e) {
      prueba.replaceChildren(caja("aviso", `No se pudo leer la última prueba: ${e.message}`));
      return;
    }
    const orden = (criterios?.criterios || []).map((c) => c.nombre || c.id);
    const delta = (d) => {
      const x = Number(String(d).replace(",", "."));
      if (String(d).trim() === "" || Number.isNaN(x)) return "—";
      if (x === 0) return el("span", { class: "tenue" }, "0");
      return el("span", { class: x > 0 ? "delta sube" : "delta baja" }, `${x > 0 ? "+" : ""}${String(x).replace(".", ",")}`);
    };
    const cambio = (f) => { const x = Number(f.Delta); return String(f.Delta).trim() === "" || Number.isNaN(x) ? -1 : Math.abs(x); };
    const filasTabla = [...filas].sort((a, b) => cambio(b) - cambio(a)).flatMap((f) => {
      const detalle = el("tr", { class: "detalle-prueba", hidden: true }, el("td", { colspan: "6" },
        el("h5", {}, "Lo que respondió"), el("div", { class: "respuesta" }, respuestaLegible(f.Respuesta)),
        R.nivelesDe(f).map((p) => el("div", {}, el("h5", {}, p.pregunta),
          el("ul", { class: "racionales" }, p.criterios.map((c) => el("li", {},
            el("strong", {}, `${definiciones?.[c.id]?.nombre || c.id}: nivel ${c.nivel}. `), c.racional)))))));
      const ver = el("button", { class: "secundario", type: "button", "aria-expanded": "false" }, "Ver");
      ver.addEventListener("click", () => {
        detalle.hidden = !detalle.hidden;
        ver.setAttribute("aria-expanded", String(!detalle.hidden));
        ver.textContent = detalle.hidden ? "Ver" : "Ocultar";
      });
      return [el("tr", {},
        el("td", {}, f.Nombre || f.Correo),
        el("td", { class: "num" }, nota(f.NotaAntes)),
        el("td", { class: "num" }, nota(f.NotaRubrica)),
        el("td", { class: "num" }, delta(f.Delta)),
        el("td", { class: "niveles-prueba" }, f.Niveles),
        el("td", {}, ver)), detalle];
    });
    prueba.replaceChildren(...[
      el("h5", {}, `Última prueba · ${R.textoFechaPrueba(ultima.fecha)}`),
      el("p", {}, R.resumenPrueba(filas).texto),
      orden.length ? el("p", { class: "nota-pie" }, `Niveles por criterio: ${orden.join(" / ")}. «–»: no aplica.`) : null,
      filas.length ? el("div", { class: "tabla-envoltura" }, el("table", { class: "tabla-prueba" },
        el("thead", {}, el("tr", {}, ["Alumno", "Antes", "Con la rúbrica", "Δ", "Niveles", ""].map((t) => el("th", {}, t)))),
        el("tbody", {}, filasTabla))) : null,
      el("a", { class: "descarga", href: `${urlArchivo(semestre, ultima.ruta)}?descargar` },
        `Descargar ${ultima.ruta.split("/").pop()}`),
    ].filter(Boolean));
  }

  // ------------------------------------------------ pantalla

  const elegir = el("select", { "aria-label": "Instancia" });
  elegir.addEventListener("change", async () => {
    if (!await descartar()) { elegir.value = String(actual); return; }
    editor.replaceChildren();
    salida.replaceChildren();
    cargarInstancia(Number(elegir.value));
  });

  function filaPregunta(clave) {
    const e = estados[clave];
    const item = items[clave];
    const tiene = e.estado !== "sin";
    const boton = (texto, accion, primario = false) => el("button", {
      class: primario ? "primario" : "secundario", type: "button", disabled: corriendo && accion !== "ver",
      onclick: () => (accion === "ver" ? abrir(clave) : accion === "aprobar" ? aprobar(clave) : generar(clave)),
    }, texto);
    return el("tr", { class: abierta === clave ? "abierta" : null },
      el("td", {}, el("strong", {}, rotulo(clave)), el("div", { class: "tenue" }, corto(item.pregunta))),
      el("td", {},
        el("span", { class: `marca-estado${R.revisada(e.estado) ? " ok" : e.estado === "sin" ? " falta" : ""}` },
          R.textoEstado(e.estado)),
        e.cambios.length ? el("span", { class: "marca-estado falta" }, `desactualizada: ${R.textoCambios(e.cambios)}`) : null),
      el("td", { class: "acciones-fila" },
        tiene ? boton("Ver y editar", "ver") : null,
        // A mano se parte de los criterios: sin ellos no hay de dónde.
        !tiene && criterios ? boton("Escribir manualmente", "ver") : null,
        R.sePuedeAprobar(e) ? boton("Aprobar", "aprobar") : null,
        boton(tiene ? "Generar de nuevo" : "Generar", "generar")));
  }

  function lineaCorreccion(resumen) {
    if (correccion !== "rubrica") {
      return el("p", { class: "nota-pie" }, "Este semestre corrige con pauta: las rúbricas no se usan. Se cambia en ",
        el("a", { href: "#datos/correccion" }, "Corrección"), ".");
    }
    if (resumen.lista) return el("p", {}, el("span", { class: "marca-estado ok" }, "✓ Lista: se corrige con la rúbrica"));
    const viejas = Object.values(estados).filter((x) => R.revisada(x.estado) && x.cambios.length).length;
    return caja("aviso", viejas && Object.values(estados).every((x) => R.revisada(x.estado))
      ? `${viejas === 1 ? "Una rúbrica está desactualizada: revísela" : `${viejas} rúbricas están desactualizadas: revíselas`}. `
        + "Hasta entonces esta instancia no se corrige."
      : "Mientras falte alguna aprobada, esta instancia no se corrige.");
  }

  /** Dibuja todo menos la salida del trabajo, que sigue su curso. `aviso` va arriba. */
  function dibujar(aviso = null) {
    const claves = Object.keys(items);
    if (!claves.length) {
      cuerpo.replaceChildren(caja("info", `${nombreActual()} no tiene preguntas.`));
      return;
    }
    const resumen = R.resumenInstancia(claves.map((c) => estados[c]));
    const faltan = claves.filter((c) => estados[c].estado === "sin"
      || (estados[c].estado === "propuesta" && estados[c].cambios.length));
    const generarFaltan = el("button", { class: "primario", type: "button", disabled: corriendo || !faltan.length,
      onclick: () => generar() }, faltan.length ? `Generar las que faltan (${faltan.length})` : "Generar las que faltan");
    const huerfanas = Object.keys(datos.rubricas).filter((c) => !items[c]);
    pintarProbar();
    cuerpo.replaceChildren(...[
      aviso,
      el("p", { class: "resumen-rubricas" }, resumen.texto),
      lineaCorreccion(resumen),
      el("div", { class: "tabla-envoltura" }, el("table", { class: "tabla-rubricas" },
        el("thead", {}, el("tr", {}, el("th", {}, "Pregunta"), el("th", {}, "Estado"), el("th", {}))),
        el("tbody", {}, claves.map(filaPregunta)))),
      huerfanas.length ? el("p", { class: "nota-pie" }, `${huerfanas.join(", ")}: ya no ${huerfanas.length === 1
        ? "corresponde" : "corresponden"} a una pregunta; se borra${huerfanas.length === 1 ? "" : "n"} `
        + "al generar las que faltan.") : null,
      el("div", { class: "acciones" }, generarFaltan),
      criterios ? null : caja("aviso", "No se pudieron leer los criterios; no se sabe si cambiaron."),
      editor,
      el("h4", {}, "Probar"),
      el("p", { class: "nota-pie" }, "Corrige respuestas ya evaluadas con la rúbrica y compara la nota. No envía "
        + "correos ni cambia notas."),
      el("div", { class: "form-trabajo" },
        el("label", {}, "Cuántas respuestas", cuantas),
        el("label", { class: "interruptor" }, todas, "Todas"),
        probar),
      avisoProbar,
      prueba,
    ].filter(Boolean));
  }

  const historial = historialTrabajos({
    prefijo: "tests.",
    incluye: (t) => FLUJOS.has(t.flujo),
    columna: ["Instancia", (a) => `${nombreInstancia(a.instancia ?? a.semana)}${a.pregunta ? ` · P${a.pregunta}` : ""}`],
    alElegir: (t) => { seguir(t.id); salida.scrollIntoView({ behavior: "smooth", block: "start" }); },
  });

  // Lo que no depende de la instancia: preguntas.csv, los criterios y la corrección del semestre.
  (async () => {
    try {
      const archivo = await leerArchivo(semestre, RUTA_PREGUNTAS);
      if (!archivo || !archivo.texto.trim()) {
        cuerpo.replaceChildren(caja("info", "Todavía no hay preguntas. Se escriben en Preguntas."));
        return;
      }
      tabla = leerCsv(archivo.texto);
    } catch (e) {
      cuerpo.replaceChildren(caja("aviso", `No se pudo leer preguntas.csv: ${e.message}`));
      return;
    }
    legado = esLegado(tabla);
    const lista = semanasDe(tabla);
    if (!lista.length) {
      cuerpo.replaceChildren(caja("info", "Todavía no hay instancias. Se crean en Preguntas."));
      return;
    }
    nombrarInstancias(lista.map((x) => [x.numero, x.nombre]));
    elegir.replaceChildren(...lista.map((x) => el("option", { value: String(x.numero) }, x.nombre)));
    const [propios, conf] = await Promise.all([
      leerArchivo(semestre, R.RUTA_CRITERIOS).catch(() => null),
      cargarConfiguracion(semestre).catch(() => null)]);
    try {
      criterios = propios ? JSON.parse(propios.texto.replace(/^﻿/, ""))
        : await fetch(R.CRITERIOS_BASE, { cache: "no-store" }).then((r) => (r.ok ? r.json() : null));
      if (!Array.isArray(criterios?.criterios)) criterios = null;
    } catch {
      criterios = null;
    }
    definiciones = criterios ? Object.fromEntries(criterios.criterios.map((c) => [c.id, c])) : null;
    correccion = conf?.correccion || "pauta";
    grupos = conf ? conf.grupos : null;
    preguntasPorTest = conf ? conf.opciones.preguntas_por_test : null;
    const n = lista.some((x) => x.numero === instancia) ? instancia : lista.at(-1).numero;
    elegir.value = String(n);
    await cargarInstancia(n);
    // Si hay una generación o una prueba de esta instancia en curso, se sigue.
    const enCurso = (await api(urlTrabajos(semestre, "tests.")).catch(() => []))
      .find((t) => FLUJOS.has(t.flujo) && !FINALES.has(t.estado) && Number(t.argumentos?.instancia ?? t.argumentos?.semana) === n);
    if (enCurso) seguir(enCurso.id);
    historial.dibujar(semestre);
  })();

  return [
    el("p", { class: "uso-pestana" }, "Una rúbrica por pregunta, con cinco niveles por criterio. La IA la propone "
      + "y el equipo docente la aprueba, o la escribe directamente."),
    el("div", { class: "fila-campos" }, el("label", { class: "campo" }, "Instancia", elegir)),
    cuerpo,
    salida,
    el("hr"),
    historial.nodo,
  ];
}
