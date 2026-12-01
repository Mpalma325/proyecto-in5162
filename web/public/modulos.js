// Qué partes del sitio se muestran: el parámetro MODULOS (Configuración › IA
// › Parámetros › Módulos activos) guarda las encendidas, separadas por coma.
// Sin el parámetro, o vacío, se ve todo: así sigue IN5162. Ocultar no borra
// datos ni archivos y no cambia lo que hacen los trabajos: solo deja de mostrar.
//
// Los ids son los usos del cuestionario del instalador (instalador/cuestionario.py)
// y la lista del Worker (MODULOS en src/index.ts); pruebas/web.py revisa que
// coincidan. Un curso que guardó una lista no ve los módulos que se agreguen
// después hasta prenderlos. Sin pantalla, para probarlo sin navegador
// (web/scripts/probar-modulos.mjs).
//
// Afinar la pauta y Rúbricas no se prenden a mano: van con la corrección del
// semestre (configuracion.json, «correccion»), que se elige en Configuración ›
// Tests › Corrección. Con pauta se ve Probar criterio; con rúbrica, Rúbricas.
// O es pauta o es rúbrica (conCorreccion).

export const MODULOS = [
  { id: "tests", nombre: "Tests por correo",
    muestra: "El menú Tests, Preguntas y Notas y correo en Configuración, y la instancia en curso en Inicio." },
  { id: "tareas", nombre: "Tareas grupales",
    muestra: "El menú Tareas, el grupo Tareas de Configuración y la escala de Tareas en Parámetros." },
  { id: "seguimiento", nombre: "Seguir el avance", requiere: "tests",
    muestra: "Resultados › Curso y el paso Resumen de Tests." },
  { id: "analisis", nombre: "Analizar las respuestas", requiere: "tests",
    muestra: "Originalidad y Correlaciones, en Resultados › Curso." },
  { id: "experimento", nombre: "Experimento con grupos", requiere: "tests",
    muestra: "Resultados › Grupos y el filtro por grupo." },
  { id: "criterio", nombre: "Afinar la pauta", requiere: "tests", correccion: "pauta",
    muestra: "Configuración › IA › Probar criterio, cuando los Tests se corrigen con pauta." },
  { id: "rubricas", nombre: "Rúbricas por criterio", requiere: "tests", correccion: "rubrica",
    muestra: "Configuración › Tests › Rúbricas, cuando los Tests se corrigen con rúbrica." },
];
export const IDS = MODULOS.map((m) => m.id);
const POR_ID = new Map(MODULOS.map((m) => [m.id, m]));

/** Los que se prenden y apagan en Parámetros › Módulos activos. Los demás van con la corrección. */
export const INTERRUPTORES = MODULOS.filter((m) => !m.correccion);

/**
 * Los módulos a la vista en un semestre que corrige con `correccion` ("pauta"
 * o "rubrica"; otro valor cuenta como pauta): la herramienta de esa forma de
 * corregir se ve y la de la otra no, diga lo que diga MODULOS. Lo demás queda
 * como en `activos`.
 */
export function conCorreccion(activos, correccion) {
  const forma = correccion === "rubrica" ? "rubrica" : "pauta";
  const salida = new Set(activos);
  for (const m of MODULOS) {
    if (m.correccion === forma) salida.add(m.id);
    else if (m.correccion) salida.delete(m.id);
  }
  return salida;
}

/** Lo que se guarda en Parámetros: los interruptores marcados, y los que van con la corrección, como estaban. */
export function valorInterruptores(marcados, antes) {
  return valorModulos([...marcados, ...MODULOS.filter((m) => m.correccion && antes.has(m.id)).map((m) => m.id)]);
}

/**
 * En lugar de una pestaña que no va con la corrección del semestre: por qué
 * no está. null si el módulo no depende de la corrección.
 */
export function textoOtraCorreccion(id) {
  const m = POR_ID.get(id);
  if (!m?.correccion) return null;
  return m.correccion === "pauta"
    ? `${m.nombre} es para corregir con pauta, y este semestre corrige con rúbrica.`
    : `${m.nombre} es para corregir con rúbrica, y este semestre corrige con pauta.`;
}

/** Dónde se prenden y apagan. */
export const DONDE_SE_ACTIVAN = "/datos#datos/parametros";

/** El valor del parámetro, como conjunto de ids. Vacío o sin valor: todos. */
export function leerModulos(valor) {
  const lista = String(valor ?? "").split(",").map((m) => m.trim()).filter(Boolean);
  return new Set(lista.length ? lista.filter((m) => POR_ID.has(m)) : IDS);
}

/** Lo que se guarda: los ids marcados, en el orden de MODULOS. */
export function valorModulos(ids) {
  const marcados = new Set(ids);
  return IDS.filter((m) => marcados.has(m)).join(",");
}

/** La misma regla que el Worker: vacío, o nombres conocidos sin repetir. */
export function modulosValidos(valor) {
  if (valor === "") return true;
  const lista = String(valor).split(",");
  return lista.every((m) => POR_ID.has(m)) && new Set(lista).size === lista.length;
}

/** Sin Tests ni Tareas no queda nada que mirar: lo demás trabaja sobre sus respuestas. */
export function faltaBase(ids) {
  const marcados = new Set(ids);
  return marcados.has("tests") || marcados.has("tareas") ? null
    : "Mantenga activo Tests o Tareas: los demás módulos trabajan sobre sus respuestas.";
}

/**
 * Si se muestra lo del módulo `id`: encendido y, si trabaja sobre Tests, con
 * Tests encendido. Lo que no es de ningún módulo (id vacío) se ve siempre.
 */
export function seMuestra(activos, id) {
  if (!id) return true;
  const m = POR_ID.get(id);
  if (!m) return true;
  return activos.has(id) && (!m.requiere || activos.has(m.requiere));
}

/** «Tareas grupales está apagado en este curso.» */
export function textoApagado(id) {
  const m = POR_ID.get(id);
  return `${m ? m.nombre : id} está desactivado en este curso. Los datos que ya tenía siguen guardados.`;
}

// ---------------------------------------------------------------- qué es de cada uno

/** El menú: ruta, nombre y el módulo del que depende (ninguno: se ve siempre). */
export const PAGINAS = [
  ["/", "Inicio"],
  ["/tests", "Tests", "tests"],
  ["/tareas", "Tareas", "tareas"],
  ["/resultados", "Resultados"],
  ["/datos", "Configuración"],
];

/** Las pestañas que dependen de un módulo, por página. Las que no están se ven siempre. */
export const PESTANAS = {
  // Configuración (datos.js): los ids de #datos/<id>.
  datos: {
    preguntas: "tests", semestre: "tests", correccion: "tests",
    entregas: "tareas", feedback: "tareas", contexto: "tareas", tolerancias: "tareas",
    // Los criterios de las rúbricas van con ellas: solo con rúbrica.
    probar: "criterio", rubricas: "rubricas", criterios: "rubricas",
  },
  // Resultados (app.js): las pestañas por nivel. Alumnos se ve siempre; Curso
  // trae el avance del curso y, plegados, Originalidad y Correlaciones: se ve
  // con cualquiera de los dos módulos (una lista dice «alguno de estos»).
  resultados: { Grupos: "experimento", Curso: ["seguimiento", "analisis"] },
  // Tests (tests.js).
  tests: { resumen: "seguimiento" },
};

/** El módulo de una pestaña (el primero, si sirve más de uno), o undefined si no depende de ninguno. */
export const moduloDePestana = (pagina, id) => [PESTANAS[pagina]?.[id]].flat()[0];

/** Si la pestaña se ve: sin módulo, siempre; con una lista, si alguno se muestra. */
export const pestanaVisible = (activos, pagina, id) => {
  const m = PESTANAS[pagina]?.[id];
  return Array.isArray(m) ? m.some((x) => seMuestra(activos, x)) : seMuestra(activos, m);
};

/**
 * Los grupos de Configuración sin las pestañas apagadas. `secciones` es
 * [[rótulo, [[id, título, vista], …]], …], como SECCIONES de datos.js. Sin
 * Tests, el grupo «Tests» queda solo con Alumnos (la lista que usan las
 * tareas) y pasa a llamarse «Semestre»; el «Semestre» de siempre (Notas y
 * correo) es de Tests y no aparece.
 */
export function seccionesConfiguracion(secciones, activos) {
  const sinTests = !seMuestra(activos, "tests");
  return secciones
    .map(([rotulo, pestanas]) => [rotulo === "Tests" && sinTests ? "Semestre" : rotulo,
      pestanas.filter(([id]) => pestanaVisible(activos, "datos", id))])
    .filter(([, pestanas]) => pestanas.length);
}

/** El módulo de un trabajo, por su flujo: un aviso de Inicio sobre un módulo apagado no se muestra. */
export function moduloDeFlujo(flujo) {
  const f = String(flujo || "");
  if (f === "tests.experimento") return "criterio";
  if (f === "tests.rubrica" || f === "tests.probar_rubrica") return "rubricas";
  if (f === "tests.resumen") return "seguimiento";
  if (f.startsWith("tests.")) return "tests";
  if (f.startsWith("tareas.")) return "tareas";
  return undefined;
}

/**
 * Las secciones de Parámetros que dependen de un módulo. Un interruptor que
 * está encendido se ve aunque su módulo esté apagado: la tutoría manda correos
 * y el reparto en grupos sigue corriendo, así que tiene que poder apagarse.
 * La tutoría responde dudas de Tests y de Tareas: se ve con cualquiera de los dos.
 * `valor(clave)` es el valor vigente, con el de config.py si nadie lo cambió.
 */
export function seccionesParametros(activos, valor) {
  return {
    tareas: seMuestra(activos, "tareas"),
    grupos: seMuestra(activos, "experimento") || valor("GRUPO_CONTROL_TRATAMIENTO") !== "false",
    tutoria: seMuestra(activos, "tests") || seMuestra(activos, "tareas") || valor("TUTORIA_AUTOMATICA") !== "false",
  };
}
