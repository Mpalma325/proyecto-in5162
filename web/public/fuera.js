// Tests › Evaluar respuestas: las respuestas a una instancia que quedaron fuera
// de la evaluación, y cómo asignarlas a un alumno.
//
// Las deja evaluar (también al simular) y chequeo en
// tests_semanales/cache/fuera_<id>.json (modulos/tests/buzon.py): las que no
// calzaron con ningún alumno (escribió desde otra dirección sin responder el
// hilo) y las que alguien abrió en Gmail antes de evaluar. Las leídas no se
// evalúan solas.
//
// Lo que se elige aquí va a tests_semanales/data/correos_asignados.csv
// (modulos/tests/asignados.py), por Message-ID, y entra en la evaluación
// siguiente aunque esté leído. «No es de un alumno» la deja fuera sin aviso.
// «Revisar el buzón» pide un tests.chequeo: lee el buzón y no manda nada.

import { caja, conDetalle, el, fechaCorta, mensajeDeError, pedirTrabajo, respuestaLegible, seguirTrabajo } from "./comun.js";
import { escribirCsv, leerCsv } from "./csv.js";

export const RUTA_ASIGNADOS = "tests_semanales/data/correos_asignados.csv";
export const COLUMNAS_ASIGNADOS = ["Instancia", "MessageId", "Remitente", "Alumno"];
export const NINGUNO = "ninguno";
const rutaFuera = (n) => `tests_semanales/cache/fuera_${n}.json`;
export const sinAngulos = (m) => String(m || "").trim().replace(/^<+|>+$/g, "");

/** Lo asignado en una instancia: Message-ID sin ángulos → correo del alumno o «ninguno». */
export function leerAsignados(texto, instancia) {
  const asignados = new Map();
  if (!String(texto || "").trim()) return asignados;
  const { columnas, filas } = leerCsv(texto);
  const [ii, im, ia] = ["Instancia", "MessageId", "Alumno"].map((c) => columnas.indexOf(c));
  for (const f of filas) {
    const alumno = (f[ia] || "").trim().toLowerCase();
    if ((f[ii] || "").trim() !== String(instancia) || !sinAngulos(f[im])) continue;
    if (alumno === NINGUNO || alumno.includes("@")) asignados.set(sinAngulos(f[im]), alumno);
  }
  return asignados;
}

/**
 * El texto nuevo de correos_asignados.csv: lo que había, con los cambios de
 * esta instancia. `cambios`: [{ messageId, remitente, alumno }]; alumno vacío
 * quita la fila. Las filas de otras instancias quedan como estaban.
 */
export function asignacionesNuevas(texto, instancia, cambios) {
  const previo = String(texto || "").trim() ? leerCsv(texto) : null;
  const filas = new Map(); // "instancia|mid" → fila
  if (previo) {
    const idx = COLUMNAS_ASIGNADOS.map((c) => previo.columnas.indexOf(c));
    for (const f of previo.filas) {
      const fila = idx.map((i) => (i >= 0 ? (f[i] || "").trim() : ""));
      if (fila[1]) filas.set(`${fila[0]}|${sinAngulos(fila[1])}`, fila);
    }
  }
  for (const { messageId, remitente, alumno } of cambios) {
    const k = `${instancia}|${sinAngulos(messageId)}`;
    if (alumno) filas.set(k, [String(instancia), messageId.trim(), remitente || "", alumno]);
    else filas.delete(k);
  }
  return escribirCsv({ columnas: COLUMNAS_ASIGNADOS, filas: [...filas.values()],
    formato: { sep: ",", eol: "\r\n" } });
}

const urlArchivo = (semestre, ruta) => `/api/archivo/${encodeURIComponent(semestre)}/${
  ruta.split("/").map(encodeURIComponent).join("/")}`;

/** Un archivo del semestre con su etag; vacío si no existe. */
async function leerArchivo(semestre, ruta) {
  const r = await fetch(urlArchivo(semestre, ruta), { cache: "no-store" });
  if (r.status === 404) return { texto: "", etag: null };
  if (!r.ok) throw new Error(mensajeDeError(r.status));
  return { texto: await r.text(), etag: (r.headers.get("etag") || "").replace(/"/g, "") || null };
}

/** La lista de alumnos, [nombre, correo] por nombre. */
function roster(texto) {
  if (!texto.trim()) return [];
  const { columnas, filas } = leerCsv(texto);
  const [iN, iC] = ["Nombre", "Correo"].map((c) => columnas.indexOf(c));
  return filas.map((f) => [(f[iN] || "").trim(), (f[iC] || "").trim().toLowerCase()])
    .filter(([, c]) => c.includes("@")).sort((a, b) => a[0].localeCompare(b[0], "es"));
}

const fecha = (iso) => {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "" : fechaCorta(d);
};

/** Qué pasó con esa respuesta, en una etiqueta. */
const motivo = (f) => (f.alumno ? "leída en Gmail, sin evaluar" : f.leida ? "sin alumno · leída en Gmail" : "sin alumno");

/**
 * El panel de una instancia. `argumentos` son los del trabajo de chequeo
 * ({ instancia } o { semana }); `alRevisar()` se llama cuando ese trabajo
 * termina (para refrescar el historial de la página).
 */
export function panelFuera({ semestre, instancia, nombre, argumentos, alRevisar = () => {} }) {
  const nodo = el("div", { class: "fuera" });
  const titulo = el("h4", {}, "Respuestas fuera de la evaluación");

  async function revisar() {
    nodo.replaceChildren(titulo, caja("info", "Revisando el buzón…"));
    try {
      const id = await pedirTrabajo(semestre, "tests.chequeo", argumentos);
      const salida = el("div", { hidden: true });
      nodo.append(salida);
      await seguirTrabajo(id, salida, { alTerminar: (t) => {
        alRevisar(t);
        if (t.estado !== "terminado") { salida.hidden = false; return; }
        cargar();
      } });
    } catch (e) {
      nodo.replaceChildren(titulo, caja("aviso", `No pude revisar el buzón: ${e.message}`));
    }
  }

  async function cargar() {
    let datos, asignados, alumnos;
    try {
      const [f, a, r] = await Promise.all([leerArchivo(semestre, rutaFuera(instancia)),
        leerArchivo(semestre, RUTA_ASIGNADOS), leerArchivo(semestre, "alumnos.csv")]);
      datos = f.texto ? JSON.parse(f.texto) : null;
      asignados = a;
      alumnos = roster(r.texto);
    } catch (e) {
      nodo.replaceChildren(titulo, caja("aviso", `No pude leer las respuestas fuera de la evaluación: ${e.message}`));
      return;
    }
    const botonRevisar = (texto, clase) => el("button", { class: clase, type: "button", onclick: revisar }, texto);
    if (!datos) {
      nodo.replaceChildren(titulo,
        el("p", { class: "nota-pie" }, `Las respuestas a ${nombre} que no calzaron con ningún alumno o que alguien `
          + "abrió en Gmail antes de evaluar. Aparecen al evaluar o simular, o al revisar el buzón."),
        el("div", { class: "acciones" }, botonRevisar("Revisar el buzón", "secundario")));
      return;
    }
    const lista = Array.isArray(datos.fuera) ? datos.fuera : [];
    const partes = [titulo,
      el("p", { class: "nota-pie" }, `Revisado el ${fecha(datos.revisado)} · `, botonRevisar("Volver a revisar", "enlace")),
      datos.leidas && datos.leidas !== "revisadas"
        ? caja("aviso", `No pude revisar las respuestas leídas en Gmail (${datos.leidas}).`) : null];
    if (!lista.length) {
      partes.push(caja("info", `Nada fuera: todas las respuestas a ${nombre} calzaron con un alumno.`));
      nodo.replaceChildren(...partes.filter(Boolean));
      return;
    }
    const elegidos = leerAsignados(asignados.texto, instancia);
    const selectores = [];
    const filas = lista.map((f) => {
      const mid = sinAngulos(f.message_id);
      let control;
      if (!mid) {
        control = el("p", { class: "nota-pie" }, "Sin Message-ID: no se puede asignar desde aquí.");
      } else {
        const guardado = elegidos.get(mid) || "";
        const sel = el("select", { class: "elegir-correo", "aria-label": `A quién asignar la respuesta de ${f.remitente}` },
          el("option", { value: "" }, f.alumno ? "No evaluar por ahora" : "Sin asignar"),
          el("option", { value: NINGUNO, selected: guardado === NINGUNO }, "No es de un alumno"),
          f.alumno ? el("optgroup", { label: "Según el hilo" },
            el("option", { value: f.alumno, selected: guardado === f.alumno }, `${f.nombre || f.alumno} · ${f.alumno}`)) : null,
          el("optgroup", { label: "Todos los alumnos" }, alumnos.map(([n, c]) =>
            el("option", { value: c, selected: guardado === c && c !== f.alumno }, `${n} · ${c}`))));
        selectores.push({ f, sel, guardado });
        control = sel;
      }
      return el("div", { class: "fuera-fila" },
        el("div", {}, el("strong", {}, f.nombre || f.remitente || "?"), " ",
          el("span", { class: "tenue" }, [f.nombre ? f.remitente : null, f.asunto ? `«${f.asunto}»` : null,
            fecha(f.fecha)].filter(Boolean).join(" · ")), " ",
          el("span", { class: "estado fallido" }, motivo(f))),
        control,
        f.respuesta ? el("details", {}, el("summary", {}, "Ver respuesta"),
          el("div", { class: "contenido respuesta" }, respuestaLegible(f.respuesta))) : null);
    });
    const mensaje = el("div");
    const guardar = el("button", { class: "descarga", type: "button" }, "Guardar lo asignado");
    guardar.addEventListener("click", async () => {
      const cambios = selectores.filter(({ sel, guardado }) => sel.value !== guardado)
        .map(({ f, sel }) => ({ messageId: f.message_id, remitente: f.remitente, alumno: sel.value }));
      if (!cambios.length) {
        mensaje.replaceChildren(caja("info", "No había nada nuevo que guardar."));
        return;
      }
      guardar.disabled = true;
      try {
        // Se vuelve a leer: si alguien asignó otra cosa mientras tanto, no se pisa.
        const actual = await leerArchivo(semestre, RUTA_ASIGNADOS);
        await fetch(urlArchivo(semestre, RUTA_ASIGNADOS), {
          method: "PUT", body: asignacionesNuevas(actual.texto, instancia, cambios),
          headers: { "content-type": "text/csv; charset=utf-8",
            ...conDetalle(`Asignó a mano ${cambios.length} respuesta(s) de ${nombre}`),
            ...(actual.etag ? { "if-match": actual.etag } : { "if-none-match": "*" }) },
        }).then(async (r) => {
          if (!r.ok) throw new Error(mensajeDeError(r.status, (await r.json().catch(() => ({}))).error));
        });
        for (const s of selectores) s.guardado = s.sel.value;
        const entran = selectores.filter((s) => s.sel.value && s.sel.value !== NINGUNO).length;
        const fueraDeLista = selectores.filter((s) => s.sel.value === NINGUNO).length;
        mensaje.replaceChildren(caja("exito", [
          entran ? `${entran === 1 ? "1 respuesta entra" : `${entran} respuestas entran`} en la próxima evaluación `
            + `de ${nombre}.` : "Guardado.",
          fueraDeLista ? ` ${fueraDeLista === 1 ? "1 no es de un alumno y no se vuelve" : `${fueraDeLista} no son de un `
            + "alumno y no se vuelven"} a mostrar.` : ""].join("")));
      } catch (e) {
        mensaje.replaceChildren(caja("aviso", `No pude guardar: ${e.message}`));
      } finally {
        guardar.disabled = false;
      }
    });
    partes.push(
      el("p", { class: "nota-pie" }, "Lo asignado entra en la próxima evaluación, aunque esté leído en Gmail. "
        + "Una leída sin asignar no se evalúa sola."),
      ...filas, el("div", { class: "acciones" }, guardar), mensaje);
    nodo.replaceChildren(...partes.filter(Boolean));
  }

  nodo.append(titulo, el("p", { class: "cargando" }, "Cargando…"));
  cargar();
  return nodo;
}
