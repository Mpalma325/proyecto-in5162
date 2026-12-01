// Las dudas de los alumnos sobre su corrección y lo que les respondió la IA,
// leídas de log_envios.csv (dudas.js). La lista completa va en Tests ›
// Responder dudas, debajo del botón que las responde, y en Tareas › Responder
// dudas en un curso sin Tests. La ficha del alumno (Resultados, app.js) usa
// tarjetaDuda para mostrar las suyas.
import { caja, el, respuestaLegible, vistaCorreo } from "./comun.js";
import { leerCsv } from "./csv.js";
import { dudasDe, ESPERA, listaDeDudas, RESPONDIDA } from "./dudas.js";

const fechaValida = (iso) => {
  const d = new Date(iso);
  return iso && !Number.isNaN(d.getTime()) ? d : null;
};
const fechaHora = (d) => d.toLocaleString("es-CL", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });

/** «#tutoria/espera» o «#tutoria/ana@x.cl» → { filtro, alumno }: lo elegido va en la dirección. */
export function leerFiltroDudas(resto) {
  const r = decodeURIComponent(String(resto || "")).trim().toLowerCase();
  return r.includes("@") ? { filtro: "todas", alumno: r }
    : { filtro: [ESPERA, RESPONDIDA].includes(r) ? r : "todas", alumno: null };
}

/** Lo que va después de #tutoria: «/espera», «/ana%40x.cl» o nada. */
export function restoDeFiltro({ filtro, alumno }) {
  return alumno ? `/${encodeURIComponent(alumno)}` : filtro !== "todas" ? `/${filtro}` : "";
}

/**
 * Una duda plegada: quién (o, en la ficha, el comienzo de la duda), dónde,
 * cuándo y su estado. Abierta, lo que escribió el alumno y la respuesta de la
 * IA como le llegó (vistaCorreo: sin scripts ni nada que se pida afuera), o
 * por qué la IA no la respondió. `donde(d)` dice en qué instancia o tarea fue
 * y `ficha(d)`, si corresponde, el enlace a la ficha del alumno.
 */
export function tarjetaDuda(d, { enFicha = false, donde = () => "", ficha = () => null } = {}) {
  const espera = d.Estado === ESPERA;
  const fecha = fechaValida(d.Cuando);
  const texto = respuestaLegible(d.Duda);
  // Su primera línea, para reconocerla con la duda plegada.
  const linea = texto.split("\n")[0];
  const comienzo = linea.length > 140 ? `${linea.slice(0, 140).trimEnd()}…` : linea;
  return el("details", { class: "casilla duda" },
    el("summary", {},
      el("span", { class: "nombre" }, enFicha ? comienzo || "(sin texto)" : d.Nombre),
      el("span", { class: "meta" }, [enFicha ? null : donde(d), fecha ? fechaHora(fecha) : null,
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
      enFicha ? null : ficha(d)));
}

/** alumnos.csv → Map correo -> nombre. */
function nombresDelCurso(texto) {
  if (!texto.trim()) return new Map();
  const { columnas, filas } = leerCsv(texto);
  const [iN, iC] = ["Nombre", "Correo"].map((c) => columnas.indexOf(c));
  return new Map(filas.map((f) => [String(f[iC] || "").trim().toLowerCase(), String(f[iN] || "").trim()])
    .filter(([c]) => c.includes("@")));
}

const leer = (semestre, ruta) => fetch(`/api/archivo/${encodeURIComponent(semestre)}/${ruta}`, { cache: "no-store" })
  .then((r) => (r.ok ? r.text() : r.status === 404 ? "" : Promise.reject(new Error(`HTTP ${r.status}`))));

/**
 * La lista de dudas del semestre, con el filtro por estado y, al llegar desde
 * una ficha, solo las de ese alumno. `rotulo(item)` nombra la instancia de un
 * test («Control 2»); `alCambiar(filtro)` guarda lo elegido en la dirección.
 * Quien está en alumnos.csv tiene un enlace a su ficha en Resultados.
 */
export function panelDudas({ semestre, rotulo = (i) => `Instancia ${i}`, filtro = "todas", alumno = null,
  alCambiar = () => {} }) {
  const nodo = el("section", { class: "panel-dudas" });
  const titulo = el("h3", {}, "Dudas de los alumnos");
  const intro = el("p", { class: "nota-pie" }, "Lo que los alumnos preguntaron al contestar su corrección y lo que les "
    + "respondió la IA. Todo el semestre; lo más reciente arriba.");
  nodo.replaceChildren(titulo, intro, el("p", { class: "tenue" }, "Cargando las dudas…"));
  let elegido = { filtro, alumno };
  let lista = [];
  let delCurso = new Set();
  const donde = (d) => (d.Flujo === "test" ? rotulo(d.Item) : `Tarea ${d.Item}`);
  const ficha = (d) => (d.Flujo === "test" && delCurso.has(d.Correo)
    ? el("a", { class: "ir-ficha", href: `/resultados#Alumnos/${encodeURIComponent(d.Correo)}` }, "Ver su ficha completa →")
    : null);

  const pintar = () => {
    const elegir = (cambio) => {
      elegido = { ...elegido, ...cambio };
      alCambiar(elegido);
      pintar();
    };
    const base = elegido.alumno ? dudasDe(lista, elegido.alumno) : lista;
    const cuantas = (e) => base.filter((d) => d.Estado === e).length;
    const opciones = [["todas", `Todas (${base.length})`], [RESPONDIDA, `Respondidas por la IA (${cuantas(RESPONDIDA)})`],
      [ESPERA, `Esperan a una persona (${cuantas(ESPERA)})`]];
    const vistas = elegido.filtro === "todas" ? base : base.filter((d) => d.Estado === elegido.filtro);
    const nombre = elegido.alumno && (base[0]?.Nombre || elegido.alumno);
    nodo.replaceChildren(titulo, intro,
      ...[elegido.alumno ? el("p", {}, `Solo las de ${nombre}. `,
        el("button", { class: "enlace", type: "button", onclick: () => elegir({ alumno: null }) }, "Ver las de todos")) : null,
      el("div", { class: "chips filtro-dudas", role: "group", "aria-label": "Estado de las dudas" },
        opciones.map(([valor, texto]) => el("button", {
          class: "chip", type: "button", "aria-pressed": String(elegido.filtro === valor), onclick: () => elegir({ filtro: valor }),
        }, texto))),
      vistas.length ? vistas.map((d) => tarjetaDuda(d, { donde, ficha }))
        : el("p", { class: "tenue" }, base.length ? "Ninguna con ese estado." : "No tiene dudas este semestre."),
      ].flat().filter(Boolean));
  };

  Promise.all([leer(semestre, "log_envios.csv"), leer(semestre, "alumnos.csv").catch(() => "")])
    .then(([log, alumnos]) => {
      const nombres = nombresDelCurso(alumnos);
      delCurso = new Set(nombres.keys());
      lista = listaDeDudas(log, nombres);
      if (!lista.length) {
        nodo.replaceChildren(titulo, intro, caja("info", "Este semestre ningún alumno ha contestado su corrección con una duda."));
        return;
      }
      pintar();
    })
    .catch((e) => nodo.replaceChildren(titulo, intro, caja("aviso", `No se pudo leer el registro del semestre: ${e.message}`)));
  return nodo;
}
