// Ayuda: el manual de usuario con lo que el curso tiene encendido (MODULOS).
//
// Las secciones salen de docs/manual/ y llegan ya en HTML en manual.js, que
// genera `python -m modulos.manual --sitio`. Aquí solo se elige cuáles mostrar,
// con la misma regla que modulos.py: una sección sin módulos se ve siempre, y
// una de módulos se ve si alguno está a la vista (seMuestra). Un id que
// modulos.js todavía no conoce no se muestra. pruebas/manual.py compara esta
// elección con la de Python (web/scripts/probar-manual.mjs).
//
// Afinar la pauta y Rúbricas siguen la corrección del semestre activo, como en
// Configuración (conCorreccion): con pauta no se ven las secciones de rúbricas.

import { api, el, modulosActivos, navegacion } from "./comun.js";
import { cargarConfiguracion } from "./configuracion.js";
import { SECCIONES } from "./manual.js";
import { conCorreccion, DONDE_SE_ACTIVAN, IDS, MODULOS, seMuestra } from "./modulos.js";

/** Si se muestra una sección con estos `modulos` (vacío: siempre). */
export function seccionVisible(activos, modulos) {
  return !modulos.length || modulos.some((m) => IDS.includes(m) && seMuestra(activos, m));
}

export const seccionesVisibles = (activos, secciones = SECCIONES) =>
  secciones.filter((s) => seccionVisible(activos, s.modulos));

/** «Tests por correo, Seguir el avance»: los módulos a la vista, con su nombre. */
export const nombresActivos = (activos) => MODULOS.filter((m) => seMuestra(activos, m.id)).map((m) => m.nombre);

/** Bajo el título de una sección que no le toca al curso, de qué es. */
function deQueModulo(s) {
  const nombres = MODULOS.filter((m) => s.modulos.includes(m.id)).map((m) => m.nombre);
  return nombres.length ? `De ${nombres.join(" o ")}: desactivado en este curso.`
    : "De un módulo que este sitio todavía no tiene.";
}

function dibujar(app, activos, conTodo) {
  const visibles = new Set(seccionesVisibles(activos).map((s) => s.archivo));
  const lista = conTodo ? SECCIONES : SECCIONES.filter((s) => visibles.has(s.archivo));
  const ancla = (s) => `s-${s.archivo.replace(/\.md$/, "")}`;
  const secciones = lista.map((s) => {
    const cuerpo = el("div", { class: "manual-cuerpo" });
    // HTML del propio repositorio (docs/manual/, escapado al generarlo): no trae nada del usuario.
    cuerpo.innerHTML = s.html;
    return el("section", { id: ancla(s), class: visibles.has(s.archivo) ? "manual-seccion" : "manual-seccion apagada" },
      el("h2", {}, s.titulo),
      visibles.has(s.archivo) ? null : el("p", { class: "nota-pie" }, deQueModulo(s)),
      cuerpo);
  });
  app.replaceChildren(
    el("nav", { class: "manual-indice", "aria-label": "Secciones" },
      el("ol", {}, lista.map((s) => el("li", {}, el("a", { href: `#${ancla(s)}` }, s.titulo))))),
    ...secciones);
  // Llegar con #s-… en la dirección: el ancla existe recién ahora.
  if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
}

/** Con qué corrige el semestre activo; sin semestre o sin poder leerlo, con pauta. */
async function correccionActiva() {
  try {
    const semestre = (await api("/api/semestres")).find((s) => s.activo)?.id;
    return semestre ? (await cargarConfiguracion(semestre)).correccion || "pauta" : "pauta";
  } catch {
    return "pauta";
  }
}

async function iniciar() {
  document.getElementById("nav").replaceWith(navegacion());
  const app = document.getElementById("app");
  const [encendidos, correccion] = await Promise.all([modulosActivos(), correccionActiva()]);
  const activos = conCorreccion(encendidos, correccion);
  const todo = el("input", { type: "checkbox" });
  const contenido = el("div");
  todo.addEventListener("change", () => dibujar(contenido, activos, todo.checked));
  app.replaceChildren(
    el("p", { class: "nota-pie" }, `Módulos activos: ${nombresActivos(activos).join(", ")}. Se cambian en `,
      el("a", { href: DONDE_SE_ACTIVAN }, "Configuración › IA › Parámetros"), "."),
    el("label", { class: "interruptor" }, todo, "Mostrar también los módulos desactivados"),
    contenido);
  dibujar(contenido, activos, false);
}

// Fuera del navegador (las pruebas) solo se importan las funciones.
if (typeof document !== "undefined" && document.getElementById) iniciar();
