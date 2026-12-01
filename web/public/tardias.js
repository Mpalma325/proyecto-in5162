// Tests › Evaluar respuestas: las respuestas que llegaron después del cierre
// de la instancia (modulos/tests/tardias.py), y cuándo se corrigen.
//
// La lista la dejan evaluar, chequeo y tests.tardias (el sitio lo pide solo una
// vez al día) en tests_semanales/cache/tardias_<id>.json. La evaluación regular
// no las corrige. Aquí se marcan y se elige:
//   «Corregir ahora»: un tests.evaluar real con `tardias` y `solo`;
//   «Programar»: el mismo trabajo con `a_las`, como el evaluar del cierre;
//   «No corregir»: una fila en tests_semanales/data/tardias.csv
//     (Instancia, Alumno, Decision), que lee tardias.no_corregir en Python.
// Una programada se cancela desde su fila, y «No corregir» se deshace.

import { api, caja, conDetalle, confirmar, el, fechaCorta, idDe, mensajeDeError, pedirTrabajo, programadoPara,
  respuestaLegible, seguirTrabajo, textoProgramado, urlTrabajos } from "./comun.js";
import { escribirCsv, leerCsv } from "./csv.js";
import { leerArchivo, urlArchivo } from "./fuera.js";

export const RUTA_DECISIONES = "tests_semanales/data/tardias.csv";
export const COLUMNAS_DECISIONES = ["Instancia", "Alumno", "Decision"];
export const NO_CORREGIR = "no corregir";
const rutaTardias = (n) => `tests_semanales/cache/tardias_${n}.json`;

/** Los alumnos de esa instancia cuya tardía no se corrige (lo mismo que tardias.no_corregir). */
export function leerDecisiones(texto, instancia) {
  const salida = new Set();
  if (!String(texto || "").trim()) return salida;
  const { columnas, filas } = leerCsv(texto);
  const [ii, ia, id] = COLUMNAS_DECISIONES.map((c) => columnas.indexOf(c));
  for (const f of filas) {
    const alumno = (f[ia] || "").trim().toLowerCase();
    if ((f[ii] || "").trim() === String(instancia) && (f[id] || "").trim().toLowerCase() === NO_CORREGIR
      && alumno.includes("@")) salida.add(alumno);
  }
  return salida;
}

/**
 * El texto nuevo de tardias.csv: lo que había, con los cambios de esta
 * instancia. `cambios`: [{ alumno, decision }]; decision vacía quita la fila.
 */
export function decisionesNuevas(texto, instancia, cambios) {
  const previo = String(texto || "").trim() ? leerCsv(texto) : null;
  const filas = new Map(); // "instancia|alumno" → fila
  if (previo) {
    const idx = COLUMNAS_DECISIONES.map((c) => previo.columnas.indexOf(c));
    for (const f of previo.filas) {
      const fila = idx.map((i) => (i >= 0 ? (f[i] || "").trim() : ""));
      if (fila[1]) filas.set(`${fila[0]}|${fila[1].toLowerCase()}`, fila);
    }
  }
  for (const { alumno, decision } of cambios) {
    const k = `${instancia}|${String(alumno).trim().toLowerCase()}`;
    if (decision) filas.set(k, [String(instancia), String(alumno).trim().toLowerCase(), decision]);
    else filas.delete(k);
  }
  return escribirCsv({ columnas: COLUMNAS_DECISIONES, filas: [...filas.values()], formato: { sep: ",", eol: "\r\n" } });
}

/**
 * Las correcciones de tardías de esa instancia que esperan (programadas o en
 * cola): alumno → trabajo. Un trabajo sin `solo` (todas) va con la clave "*".
 */
export function programadas(trabajos, instancia) {
  const salida = new Map();
  for (const t of trabajos) {
    const a = t.argumentos || {};
    if (t.flujo !== "tests.evaluar" || t.prueba || t.estado !== "pendiente" || a.tardias !== true
      || Number(idDe(a)) !== Number(instancia)) continue;
    for (const c of Array.isArray(a.solo) ? a.solo : ["*"]) salida.set(String(c).toLowerCase(), t);
  }
  return salida;
}

const fecha = (iso) => {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "" : fechaCorta(d);
};

/** "2026-12-01T09:00", para un <input type="datetime-local">, en la hora de quien mira. */
function valorLocal(d) {
  const dos = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}T${dos(d.getHours())}:${dos(d.getMinutes())}`;
}

const enLista = (xs) => (xs.length > 1 ? `${xs.slice(0, -1).join(", ")} y ${xs.at(-1)}` : xs[0] ?? "");

/**
 * El panel de una instancia ya enviada con hora de cierre. `revisar`: si sus
 * correcciones esperan al docente (cambia lo que dice la confirmación).
 * `alPedir(id)` muestra el trabajo de corrección pedido; `alRevisar()` se
 * llama cuando termina una revisión del buzón (para el historial).
 */
export function panelTardias({ semestre, instancia, nombre, cierre, revisar: enRevision = false,
  alPedir = async () => {}, alRevisar = () => {}, ahora = () => new Date() }) {
  const nodo = el("div", { class: "fuera tardias" });
  const titulo = el("h4", {}, "Respuestas tardías");
  // Lo que dijo la última acción: sobrevive a la recarga del panel.
  const aviso = el("div");
  const queSale = enRevision ? "Quedan en Tests › Revisar, sin feedback." : "Cada alumno recibe el feedback por correo.";

  async function revisarBuzon() {
    nodo.replaceChildren(titulo, caja("info", "Revisando el buzón…"));
    try {
      const id = await pedirTrabajo(semestre, "tests.tardias", { instancia });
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

  async function escribirDecisiones(cambios, detalle) {
    const actual = await leerArchivo(semestre, RUTA_DECISIONES);
    const r = await fetch(urlArchivo(semestre, RUTA_DECISIONES), {
      method: "PUT", body: decisionesNuevas(actual.texto, instancia, cambios),
      headers: { "content-type": "text/csv; charset=utf-8", ...conDetalle(detalle),
        ...(actual.etag ? { "if-match": actual.etag } : { "if-none-match": "*" }) },
    });
    if (!r.ok) throw new Error(mensajeDeError(r.status, (await r.json().catch(() => ({}))).error));
  }

  async function cargar() {
    let datos, decididas, esperan;
    try {
      const [f, d, t] = await Promise.all([leerArchivo(semestre, rutaTardias(instancia)),
        leerArchivo(semestre, RUTA_DECISIONES), api(urlTrabajos(semestre, "tests.evaluar", undefined, true))]);
      datos = f.texto ? JSON.parse(f.texto) : null;
      decididas = leerDecisiones(d.texto, instancia);
      esperan = programadas(Array.isArray(t) ? t : [], instancia);
    } catch (e) {
      nodo.replaceChildren(titulo, caja("aviso", `No se pudieron leer las respuestas tardías: ${e.message}`));
      return;
    }
    const hora = cierre || datos?.cierre;
    const cerrada = hora && new Date(hora) <= ahora();
    const boton = (texto, clase) => el("button", { class: clase, type: "button", onclick: revisarBuzon }, texto);
    if (!datos) {
      nodo.replaceChildren(...[titulo,
        el("p", { class: "nota-pie" }, `Lo que llegue a ${nombre} después del cierre${hora ? ` (${fecha(hora)})` : ""} `
          + "aparece aquí. Se revisa solo una vez al día."),
        cerrada ? el("div", { class: "acciones" }, boton("Revisar ahora", "secundario")) : null, aviso].filter(Boolean));
      return;
    }
    const lista = Array.isArray(datos.tardias) ? datos.tardias : [];
    const partes = [titulo,
      el("p", { class: "nota-pie" }, `Cierre: ${fecha(hora)}. La evaluación regular no las corrige. `
        + `Revisado el ${fecha(datos.revisado)} · `, boton("Volver a revisar", "enlace")),
      datos.leidas && datos.leidas !== "revisadas"
        ? caja("aviso", `No se pudieron revisar las respuestas leídas en Gmail (${datos.leidas}).`) : null];
    if (!lista.length) {
      partes.push(caja("info", "Ninguna respuesta tardía pendiente."), aviso);
      nodo.replaceChildren(...partes.filter(Boolean));
      return;
    }

    const trabajoDe = (f) => esperan.get(f.alumno) || esperan.get("*");
    const casillas = [];
    const filas = lista.map((f) => {
      const t = trabajoDe(f);
      const decidida = decididas.has(f.alumno);
      const casilla = el("input", { type: "checkbox", value: f.alumno, disabled: Boolean(t) });
      casillas.push({ f, casilla });
      let estado = null;
      if (t) {
        const cuando = programadoPara(t);
        const cancelar = el("button", { class: "enlace", type: "button" }, "Cancelar");
        cancelar.addEventListener("click", async () => {
          const otros = lista.filter((x) => x !== f && trabajoDe(x) === t).map((x) => x.nombre || x.alumno);
          if (!await confirmar(`¿Cancelar la corrección ${cuando ? `programada para ${textoProgramado(cuando)}` : "pedida"}?`
            + (otros.length ? `\n\nTambién era la de ${enLista(otros)}.` : ""), "Cancelar la corrección", "peligro")) return;
          cancelar.disabled = true;
          try {
            await api(`/api/trabajos/${t.id}/cancelar`, { method: "POST" });
            aviso.replaceChildren(caja("exito", "Corrección cancelada: vuelven a quedar pendientes."));
            cargar();
          } catch (e) {
            aviso.replaceChildren(caja("aviso", `No se pudo cancelar: ${e.message}`));
            cancelar.disabled = false;
          }
        });
        estado = [el("span", { class: "estado pendiente" }, cuando ? `programada · ${textoProgramado(cuando)}` : "en cola"),
          " ", cancelar];
      } else if (decidida) {
        const deshacer = el("button", { class: "enlace", type: "button" }, "Deshacer");
        deshacer.addEventListener("click", async () => {
          deshacer.disabled = true;
          try {
            await escribirDecisiones([{ alumno: f.alumno, decision: "" }],
              `${nombre}: la respuesta tardía de ${f.alumno} vuelve a quedar pendiente`);
            aviso.replaceChildren(caja("exito", `La de ${f.nombre || f.alumno} vuelve a quedar pendiente.`));
            cargar();
          } catch (e) {
            aviso.replaceChildren(caja("aviso", `No se pudo deshacer: ${e.message}`));
            deshacer.disabled = false;
          }
        });
        estado = [el("span", { class: "estado" }, "no se corrige"), " ", deshacer];
      }
      return el("div", { class: "fuera-fila" },
        el("div", {}, el("label", { class: "interruptor" }, casilla, el("strong", {}, f.nombre || f.alumno)), " ",
          el("span", { class: "tenue" }, `${fecha(f.fecha)} · ${f.atraso} tarde${f.leida ? " · leída en Gmail" : ""}`),
          estado ? [" ", estado] : null),
        f.respuesta ? el("details", {}, el("summary", {}, "Ver respuesta"),
          el("div", { class: "contenido respuesta" }, respuestaLegible(f.respuesta))) : null);
    });

    const elegidas = () => casillas.filter(({ casilla }) => casilla.checked && !casilla.disabled).map(({ f }) => f);
    const nombresDe = (fs) => enLista(fs.map((f) => f.nombre || f.alumno));
    const corregir = el("button", { class: "primario real", type: "button" }, "Corregir ahora");
    const noCorregir = el("button", { class: "secundario", type: "button" }, "No corregir");
    const manana = ahora();
    manana.setDate(manana.getDate() + 1);
    manana.setHours(9, 0, 0, 0);
    const aLas = el("input", { type: "datetime-local", value: valorLocal(manana), "aria-label": "Fecha y hora de la corrección" });
    const programar = el("button", { class: "secundario", type: "button" }, "Programar");
    const acciones = [corregir, noCorregir, programar];
    const actualizar = () => {
      const n = elegidas().length;
      for (const b of acciones) b.disabled = n === 0;
    };
    casillas.forEach(({ casilla }) => casilla.addEventListener("change", actualizar));

    const pedir = async (fs, extra) => pedirTrabajo(semestre, "tests.evaluar",
      { instancia, prueba: false, tardias: true, solo: fs.map((f) => f.alumno), ...extra });

    corregir.addEventListener("click", async () => {
      const fs = elegidas();
      if (!fs.length || !await confirmar(`Va a corregir las respuestas tardías de ${nombresDe(fs)}.\n\n${queSale} `
        + "¿Confirma?", "Corregir ahora", "real")) return;
      corregir.disabled = true;
      try {
        const id = await pedir(fs);
        aviso.replaceChildren();
        await alPedir(id);
      } catch (e) {
        aviso.replaceChildren(caja("aviso", `No se pudo solicitar la corrección: ${e.message}`));
        corregir.disabled = false;
      }
    });

    programar.addEventListener("click", async () => {
      const fs = elegidas();
      const d = new Date(aLas.value);
      if (!fs.length) return;
      if (!aLas.value || Number.isNaN(d.getTime())) { aviso.replaceChildren(caja("aviso", "Elija la fecha y hora.")); return; }
      if (d <= ahora()) { aviso.replaceChildren(caja("aviso", "Esa hora ya pasó: elija una futura.")); return; }
      if (!await confirmar(`Va a programar la corrección de las respuestas tardías de ${nombresDe(fs)} para `
        + `${textoProgramado(d)}.\n\n${queSale} Hasta esa hora se puede cancelar aquí. ¿Confirma?`, "Programar", "real")) return;
      programar.disabled = true;
      try {
        await pedir(fs, { a_las: d.toISOString() });
        aviso.replaceChildren(caja("exito", `Programada para ${textoProgramado(d)}.`));
        cargar();
      } catch (e) {
        aviso.replaceChildren(caja("aviso", `No se pudo programar: ${e.message}`));
        programar.disabled = false;
      }
    });

    noCorregir.addEventListener("click", async () => {
      const fs = elegidas();
      if (!fs.length) return;
      noCorregir.disabled = true;
      try {
        await escribirDecisiones(fs.map((f) => ({ alumno: f.alumno, decision: NO_CORREGIR })),
          `${nombre}: no se corrigen ${fs.length} respuesta(s) tardía(s)`);
        aviso.replaceChildren(caja("exito", `${fs.length === 1 ? "Queda" : "Quedan"} sin corregir: ${nombresDe(fs)}.`));
        cargar();
      } catch (e) {
        aviso.replaceChildren(caja("aviso", `No se pudo guardar: ${e.message}`));
        noCorregir.disabled = false;
      }
    });

    const nProgramadas = lista.filter(trabajoDe).length;
    const nDecididas = lista.filter((f) => !trabajoDe(f) && decididas.has(f.alumno)).length;
    actualizar();
    partes.push(
      el("p", {}, [`${lista.length} ${lista.length === 1 ? "tardía" : "tardías"}`,
        nProgramadas ? `${nProgramadas} ${nProgramadas === 1 ? "programada" : "programadas"}` : "",
        nDecididas ? `${nDecididas} no se ${nDecididas === 1 ? "corrige" : "corrigen"}` : ""].filter(Boolean).join(" · ")),
      ...filas,
      el("div", { class: "acciones" }, corregir, noCorregir, el("span", { class: "fila-campos" }, aLas, programar)),
      aviso);
    nodo.replaceChildren(...partes.filter(Boolean));
  }

  nodo.append(titulo, el("p", { class: "cargando" }, "Cargando…"));
  cargar();
  return nodo;
}
