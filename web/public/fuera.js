// Tests › Evaluar respuestas: las respuestas a una instancia que quedaron fuera
// de la evaluación, y cómo asignarlas a un alumno.
//
// Las deja evaluar (también al simular) y chequeo en
// tests_semanales/cache/fuera_<id>.json (modulos/tests/buzon.py): las que no
// calzaron con ningún alumno (escribió desde otra dirección sin responder el
// hilo) y las leídas en Gmail que no responden al hilo de la pregunta de su
// alumno. Las leídas que sí responden a ese hilo se evalúan solas y no llegan aquí.
//
// Lo que se elige aquí va a tests_semanales/data/correos_asignados.csv
// (modulos/tests/asignados.py), por Message-ID, y entra en la evaluación
// siguiente aunque esté leído. «No es de un alumno» la deja fuera sin aviso.
// Asignar la respuesta de una dirección que no es de ningún alumno deja además
// una fila «semestre» (sin Message-ID): esa dirección es de ese alumno en todas
// las instancias. El panel las lista y «Deshacer» borra la fila.
// «Revisar el buzón» pide un tests.chequeo: lee el buzón y no manda nada.

import { caja, conDetalle, el, fechaCorta, mensajeDeError, pedirTrabajo, respuestaLegible, seguirTrabajo } from "./comun.js";
import { escribirCsv, leerCsv } from "./csv.js";

export const RUTA_ASIGNADOS = "tests_semanales/data/correos_asignados.csv";
export const COLUMNAS_ASIGNADOS = ["Instancia", "MessageId", "Remitente", "Alumno"];
export const NINGUNO = "ninguno";
// El valor de Instancia en una fila que vale para todo el semestre (asignados.SEMESTRE).
export const SEMESTRE = "semestre";
const rutaFuera = (n) => `tests_semanales/cache/fuera_${n}.json`;
export const sinAngulos = (m) => String(m || "").trim().replace(/^<+|>+$/g, "");
const delSemestre = (instancia) => String(instancia || "").trim().toLowerCase() === SEMESTRE;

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
 * Las direcciones que valen para todo el semestre: remitente → correo del
 * alumno, en minúsculas. Si una se repite, vale la última fila. Lo mismo que
 * asignados.alias() en Python.
 */
export function leerAlias(texto) {
  const alias = new Map();
  if (!String(texto || "").trim()) return alias;
  const { columnas, filas } = leerCsv(texto);
  const [ii, ir, ia] = ["Instancia", "Remitente", "Alumno"].map((c) => columnas.indexOf(c));
  for (const f of filas) {
    const remitente = (f[ir] || "").trim().toLowerCase();
    const alumno = (f[ia] || "").trim().toLowerCase();
    if (delSemestre(f[ii]) && remitente.includes("@") && alumno.includes("@")) alias.set(remitente, alumno);
  }
  return alias;
}

/**
 * El texto nuevo de correos_asignados.csv: lo que había, con los cambios de
 * esta instancia. `cambios`: [{ messageId, remitente, alumno }]; alumno vacío
 * quita la fila. `alias`: [{ remitente, alumno }], las direcciones para todo
 * el semestre; alumno vacío la quita. Las filas de otras instancias y las
 * demás direcciones quedan como estaban.
 */
export function asignacionesNuevas(texto, instancia, cambios, alias = []) {
  const previo = String(texto || "").trim() ? leerCsv(texto) : null;
  const filas = new Map(); // "instancia|mid", o "semestre|remitente" → fila
  if (previo) {
    const idx = COLUMNAS_ASIGNADOS.map((c) => previo.columnas.indexOf(c));
    for (const f of previo.filas) {
      const fila = idx.map((i) => (i >= 0 ? (f[i] || "").trim() : ""));
      if (delSemestre(fila[0])) {
        if (fila[2]) filas.set(`${SEMESTRE}|${fila[2].toLowerCase()}`, [SEMESTRE, "", fila[2].toLowerCase(), fila[3]]);
      } else if (fila[1]) filas.set(`${fila[0]}|${sinAngulos(fila[1])}`, fila);
    }
  }
  for (const { messageId, remitente, alumno } of cambios) {
    const k = `${instancia}|${sinAngulos(messageId)}`;
    if (alumno) filas.set(k, [String(instancia), messageId.trim(), remitente || "", alumno]);
    else filas.delete(k);
  }
  for (const { remitente, alumno } of alias) {
    const r = String(remitente || "").trim().toLowerCase();
    if (!r) continue;
    if (alumno) filas.set(`${SEMESTRE}|${r}`, [SEMESTRE, "", r, alumno]);
    else filas.delete(`${SEMESTRE}|${r}`);
  }
  return escribirCsv({ columnas: COLUMNAS_ASIGNADOS, filas: [...filas.values()],
    formato: { sep: ",", eol: "\r\n" } });
}

export const urlArchivo = (semestre, ruta) => `/api/archivo/${encodeURIComponent(semestre)}/${
  ruta.split("/").map(encodeURIComponent).join("/")}`;

/** Un archivo del semestre con su etag; vacío si no existe. */
export async function leerArchivo(semestre, ruta) {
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

/** Todas las direcciones de alumnos.csv: Correo y CorreosAlternativos. */
function direccionesDelCurso(texto) {
  if (!texto.trim()) return new Set();
  const { columnas, filas } = leerCsv(texto);
  const [iC, iA] = ["Correo", "CorreosAlternativos"].map((c) => columnas.indexOf(c));
  return new Set(filas.flatMap((f) => [f[iC] || "", ...(iA >= 0 ? String(f[iA] || "").split(";") : [])])
    .map((c) => c.trim().toLowerCase()).filter((c) => c.includes("@")));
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
      nodo.replaceChildren(titulo, caja("aviso", `No se pudo revisar el buzón: ${e.message}`));
    }
  }

  // Lo que dijo el último «Deshacer»: sobrevive a la recarga del panel.
  const avisoAlias = el("div");

  /** Relee correos_asignados.csv, le aplica `cambiar` y lo escribe con su etag (no pisa lo de otro). */
  async function escribirAsignados(cambiar, detalle) {
    const actual = await leerArchivo(semestre, RUTA_ASIGNADOS);
    const r = await fetch(urlArchivo(semestre, RUTA_ASIGNADOS), {
      method: "PUT", body: cambiar(actual.texto),
      headers: { "content-type": "text/csv; charset=utf-8", ...conDetalle(detalle),
        ...(actual.etag ? { "if-match": actual.etag } : { "if-none-match": "*" }) },
    });
    if (!r.ok) throw new Error(mensajeDeError(r.status, (await r.json().catch(() => ({}))).error));
  }

  /** Las direcciones que valen para todo el semestre, cada una con «Deshacer». */
  function bloqueAlias(alias, nombres) {
    if (!alias.size) return null;
    const deshacer = async (remitente, alumno, boton) => {
      boton.disabled = true;
      try {
        await escribirAsignados((t) => asignacionesNuevas(t, instancia, [], [{ remitente, alumno: "" }]),
          `Quitó ${remitente} como dirección de ${alumno}`);
        avisoAlias.replaceChildren(caja("exito", `${remitente} ya no cuenta como de ${nombres.get(alumno) || alumno}. `
          + "Lo ya evaluado no cambia."));
        cargar();
      } catch (e) {
        avisoAlias.replaceChildren(caja("aviso", `No se pudo deshacer: ${e.message}`));
        boton.disabled = false;
      }
    };
    return el("div", { class: "fuera-alias" },
      el("p", { class: "nota-pie" }, "Direcciones asignadas a un alumno para todo el semestre:"),
      el("ul", {}, [...alias].map(([remitente, alumno]) => {
        const boton = el("button", { class: "enlace", type: "button" }, "Deshacer");
        boton.addEventListener("click", () => deshacer(remitente, alumno, boton));
        return el("li", {}, `${remitente} → ${nombres.get(alumno) || alumno} · `, boton);
      })));
  }

  async function cargar() {
    let datos, asignados, alumnos, delCurso;
    try {
      const [f, a, r] = await Promise.all([leerArchivo(semestre, rutaFuera(instancia)),
        leerArchivo(semestre, RUTA_ASIGNADOS), leerArchivo(semestre, "alumnos.csv")]);
      datos = f.texto ? JSON.parse(f.texto) : null;
      asignados = a;
      alumnos = roster(r.texto);
      delCurso = direccionesDelCurso(r.texto);
    } catch (e) {
      nodo.replaceChildren(titulo, caja("aviso", `No se pudieron leer las respuestas fuera de la evaluación: ${e.message}`));
      return;
    }
    const nombres = new Map(alumnos.map(([n, c]) => [c, n]));
    const aliasActual = leerAlias(asignados.texto);
    const alias = bloqueAlias(aliasActual, nombres);
    const botonRevisar = (texto, clase) => el("button", { class: clase, type: "button", onclick: revisar }, texto);
    if (!datos) {
      nodo.replaceChildren(...[titulo,
        el("p", { class: "nota-pie" }, `Respuestas a ${nombre} que no coincidieron con ningún alumno, y leídas en Gmail que `
          + "no responden al hilo de su pregunta."),
        el("div", { class: "acciones" }, botonRevisar("Revisar el buzón", "secundario")), alias, avisoAlias]
        .filter(Boolean));
      return;
    }
    const lista = Array.isArray(datos.fuera) ? datos.fuera : [];
    const partes = [titulo,
      el("p", { class: "nota-pie" }, `Revisado el ${fecha(datos.revisado)} · `, botonRevisar("Volver a revisar", "enlace")),
      datos.leidas && datos.leidas !== "revisadas"
        ? caja("aviso", `No se pudieron revisar las respuestas leídas en Gmail (${datos.leidas}).`) : null];
    if (!lista.length) {
      partes.push(caja("info", `No hay respuestas fuera de la evaluación: todas las respuestas a ${nombre} coinciden con un alumno.`), alias, avisoAlias);
      nodo.replaceChildren(...partes.filter(Boolean));
      return;
    }
    // Una dirección que no es de ningún alumno: asignarla la deja para todo el semestre.
    const desconocida = (f) => f.remitente_conocido !== true && String(f.remitente || "").includes("@")
      && !delCurso.has(String(f.remitente).toLowerCase()) && !aliasActual.has(String(f.remitente).toLowerCase());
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
        mid && desconocida(f) ? el("p", { class: "nota-pie" },
          `Si se asigna a un alumno, ${f.remitente} cuenta como suya en todo el semestre.`) : null,
        f.respuesta ? el("details", {}, el("summary", {}, "Ver respuesta"),
          el("div", { class: "contenido respuesta" }, respuestaLegible(f.respuesta))) : null);
    });
    const mensaje = el("div");
    const guardar = el("button", { class: "descarga", type: "button" }, "Guardar lo asignado");
    guardar.addEventListener("click", async () => {
      const cambiados = selectores.filter(({ sel, guardado }) => sel.value !== guardado);
      const cambios = cambiados.map(({ f, sel }) => ({ messageId: f.message_id, remitente: f.remitente, alumno: sel.value }));
      if (!cambios.length) {
        mensaje.replaceChildren(caja("info", "No había nada nuevo que guardar."));
        return;
      }
      // Asignar una dirección desconocida a un alumno la deja como suya en todo el semestre.
      const nuevosAlias = cambiados.filter(({ f, sel }) => sel.value.includes("@") && desconocida(f))
        .map(({ f, sel }) => ({ remitente: f.remitente.toLowerCase(), alumno: sel.value }));
      guardar.disabled = true;
      try {
        // Se vuelve a leer: si alguien asignó otra cosa mientras tanto, no se pisa.
        await escribirAsignados((t) => asignacionesNuevas(t, instancia, cambios, nuevosAlias),
          `Asignó manualmente ${cambios.length} respuesta(s) de ${nombre}`);
        for (const s of selectores) s.guardado = s.sel.value;
        const entran = selectores.filter((s) => s.sel.value && s.sel.value !== NINGUNO).length;
        const fueraDeLista = selectores.filter((s) => s.sel.value === NINGUNO).length;
        mensaje.replaceChildren(caja("exito", [
          entran ? `${entran === 1 ? "1 respuesta entra" : `${entran} respuestas entran`} en la próxima evaluación `
            + `de ${nombre}.` : "Guardado.",
          fueraDeLista ? ` ${fueraDeLista === 1 ? "1 no es de un alumno y no se vuelve" : `${fueraDeLista} no son de un `
            + "alumno y no se vuelven"} a mostrar.` : "",
          ...nuevosAlias.map((a) => ` ${a.remitente} cuenta como de ${nombres.get(a.alumno) || a.alumno} en todo el `
            + "semestre.")].join("")));
        if (nuevosAlias.length) {
          const releido = await leerArchivo(semestre, RUTA_ASIGNADOS).catch(() => null);
          if (releido) zonaAlias.replaceChildren(bloqueAlias(leerAlias(releido.texto), nombres) || "");
        }
      } catch (e) {
        mensaje.replaceChildren(caja("aviso", `No se pudo guardar: ${e.message}`));
      } finally {
        guardar.disabled = false;
      }
    });
    const zonaAlias = el("div", {}, alias || "");
    partes.push(
      el("p", { class: "nota-pie" }, "Lo asignado entra en la próxima evaluación."),
      ...filas, el("div", { class: "acciones" }, guardar), mensaje, zonaAlias, avisoAlias);
    nodo.replaceChildren(...partes.filter(Boolean));
  }

  nodo.append(titulo, el("p", { class: "cargando" }, "Cargando…"));
  cargar();
  return nodo;
}
