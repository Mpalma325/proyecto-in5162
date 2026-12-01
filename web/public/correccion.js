// La corrección de un test en la página: la gemela de modulos/tests/correccion.py.
//
// Lee la corrección del modelo (JSON nuevo, HTML viejo o JSON con rúbrica),
// valida los puntajes (o los niveles) y calcula logro y nota con la escala del
// semestre y arma el bloque del correo según correo_muestra (nota, puntajes o
// nada). La pestaña Revisar la usa para la vista previa y para recalcular la
// nota cuando el docente cambia un puntaje o un nivel. pruebas/correccion.py
// compara las dos.
//
// Sin dependencias de la página (solo escala.js), para probarla en Node.

import * as E from "./escala.js";

export const JSON_ = "json";
export const HTML = "html";
export const NOTA = "nota";
export const PUNTAJES = "puntajes";
export const NADA = "nada";
export const MUESTRAS = [NOTA, PUNTAJES, NADA];

// ---------------------------------------------------------------- formato viejo

/** El HTML del modelo sin el ```html``` que a veces lo envuelve (_normalizar_html_gpt). */
export function normalizarHtml(html) {
  let h = String(html || "").trim();
  if (h.startsWith("```")) h = h.replace(/^```(?:html)?\s*/, "").replace(/\s*```$/, "");
  return h.trim();
}

const LINEA_TOTALES = /(?:<(?:b|strong)>\s*)?(?:NOTA\s*FINAL|PUNTAJE\s*TOTAL)\s*:?\s*(?:<\/(?:b|strong)>)?[^<\n]*(?:<br\s*\/?>)?\n?/gi;
const LINEA_EVALUACION = /(?:<(?:b|strong)>\s*)?EVALUACI[OÓ]N\s*:\s*(?:<\/(?:b|strong)>)?[^<\n]*(?:<br\s*\/?>)?\n?/gi;
const PARRAFO_VACIO = /<p>\s*(?:<br\s*\/?>\s*)*<\/p>\n?/gi;

/** El HTML viejo sin los números que el semestre no muestra (correccion.quitar_numeros). */
export function quitarNumeros(html, muestra) {
  if (![PUNTAJES, NADA].includes(muestra)) return html;
  let salida = String(html).replace(LINEA_TOTALES, "");
  if (muestra === NADA) salida = salida.replace(LINEA_EVALUACION, "");
  salida = salida.replace(/<br\s*\/?>\s*<\/p>/gi, "</p>");
  return salida.replace(PARRAFO_VACIO, "");
}

/** La nota de la línea NOTA FINAL de un HTML viejo, con coma; "" si no la tiene. */
export function notaDeHtml(html) {
  const texto = normalizarHtml(html).replace(/<[^>]*>/g, "\n");
  const m = texto.match(/NOTA\s*FINAL\s*:?\s*([0-9]+(?:[.,][0-9]+)?)/i);
  return m ? m[1].replaceAll(".", ",") : "";
}

/**
 * La originalidad de la línea «ORIGINALIDAD:» de un HTML viejo; "" si no la
 * tiene. Como extraer_nota_y_originalidad: la línea tiene que empezar con la
 * etiqueta, para no tomar una mención de la palabra en la retroalimentación.
 */
export function originalidadDeHtml(html) {
  const texto = normalizarHtml(html).replace(/<[^>]*>/g, "\n");
  // Primero la etiqueta en mayúsculas: no la tapa un criterio llamado «Originalidad: …».
  const m = texto.match(/^\s*ORIGINALIDAD\s*:\s*([^\n]+)/m) || texto.match(/^\s*ORIGINALIDAD\s*:\s*([^\n]+)/im);
  if (!m) return "";
  let valor = m[1].trim();
  for (const sep of [".", "\n", "|", "<"]) if (valor.includes(sep)) valor = valor.split(sep)[0].trim();
  return valor;
}

// ---------------------------------------------------------------- formato nuevo

export const JSON_ILEGIBLE = "La IA devolvió un JSON incompleto o sin la lista de preguntas: no hay nota. "
  + "Vuelva a corregirla o corríjala manualmente.";

function sinCerco(texto) {
  const t = String(texto ?? "").trim();
  return t.startsWith("```") ? t.replace(/^```(?:json)?\s*/, "").replace(/\s*```$/, "") : t;
}

/** Si el texto empieza como un objeto JSON, se entienda o no (correccion.parece_json). */
export const pareceJson = (texto) => sinCerco(texto).startsWith("{");

/** El objeto de una corrección del formato nuevo, o null si no lo es (correccion.datos_json). */
export function datosJson(texto) {
  const t = sinCerco(texto);
  if (!t.startsWith("{")) return null;
  let datos;
  try { datos = JSON.parse(t); } catch { return null; }
  return datos && typeof datos === "object" && !Array.isArray(datos) && Array.isArray(datos.preguntas) ? datos : null;
}

/** 2 → "2"; 1/2 → "0.5": como se guardan los puntajes en el log. */
const punto = (f) => (f.d === 1n ? String(f.n) : String(E.aNumero(f)));
const coma = (f) => punto(f).replace(".", ",");

/** Los puntajes que puede tener una pregunta: 0; 0,5; y los enteros hasta el máximo. */
export function rubrica(escala) {
  const maximo = E.fraccion(escala.puntaje_maximo_pregunta);
  const tope = Number(maximo.d === 1n ? maximo.n : maximo.n / maximo.d);
  const valores = [E.fr(0n), E.fr(1n, 2n)];
  for (let i = 1; i <= tope; i++) valores.push(E.fr(BigInt(i)));
  if (!valores.some((v) => E.igual(v, maximo))) valores.push(maximo);
  return valores.filter((v) => E.comparar(v, maximo) <= 0);
}

export const textoRubrica = (escala) => rubrica(escala).map(coma).join("; ");

/** Las opciones de puntaje para un selector: [{ valor: "0.5", texto: "0,5" }, …]. */
export const valoresRubrica = (escala) => rubrica(escala).map((f) => ({ valor: punto(f), texto: coma(f) }));

/** Los niveles de originalidad que pide el prompt, de menor a mayor. */
export const ORIGINALIDADES = ["Muy Baja", "Baja", "Media", "Alta", "Muy Alta"];

const NUMERO = /^\d+(?:[.,]\d+)?$/;

/** El puntaje como fracción, o null si no es uno de la rúbrica (correccion.leer_puntaje). */
export function leerPuntaje(valor, escala) {
  if (typeof valor === "number") {
    if (!Number.isFinite(valor)) return null;
  } else if (typeof valor !== "string") {
    return null;
  }
  const texto = typeof valor === "string" ? valor.trim() : String(valor);
  if (!NUMERO.test(texto)) return null;
  const f = E.fraccion(texto);
  return rubrica(escala).some((v) => E.igual(v, f)) ? f : null;
}

/** Cómo se muestra un puntaje que no se entiende, en el aviso. */
function textoValor(valor) {
  if (typeof valor === "string") return valor.trim() || "vacío";
  if (valor === null || valor === undefined) return "vacío";
  if (typeof valor === "boolean") return valor ? "true" : "false";
  return String(valor);
}

const textoDe = (v) => (typeof v === "string" ? v.trim() : "");
const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
const escalar = (v) => (typeof v === "number" || typeof v === "string") ? v : "";

/**
 * La corrección del modelo como objeto, con la nota calculada (correccion.leer).
 * { formato, preguntas, originalidad, justificacion_originalidad,
 *   retroalimentacion, html, puntajes, logro, nota, problemas, avisos }
 */
export function leer(texto, escala = E.POR_DEFECTO, nPreguntas = null) {
  const datos = datosJson(texto);
  if (!datos && pareceJson(texto)) {
    // Empieza como JSON pero no se entiende: sin nota y con el problema dicho (correccion.leer).
    return {
      formato: JSON_, preguntas: [], originalidad: "", justificacion_originalidad: "", retroalimentacion: "",
      html: "", puntajes: "", logro: "", nota: "", problemas: [JSON_ILEGIBLE], avisos: [],
    };
  }
  if (!datos) {
    const crudo = String(texto ?? "");
    const nota = crudo.trim() ? notaDeHtml(crudo) : "";
    let l = null;
    try { l = nota ? E.logro(escala, nota) : null; } catch { l = null; }
    return {
      formato: HTML, preguntas: [], originalidad: crudo.trim() ? originalidadDeHtml(crudo) : "",
      justificacion_originalidad: "", retroalimentacion: "",
      html: crudo, puntajes: "", logro: l ? E.textoLogro(l) : "", nota, problemas: [], avisos: [],
    };
  }
  if (datos.metodo === RUBRICA) return leerRubrica(datos, escala, nPreguntas);
  const preguntas = (datos.preguntas || []).map((p, i) => {
    const q = p && typeof p === "object" && !Array.isArray(p) ? p : {};
    return {
      rotulo: textoDe(q.rotulo) || `P${i + 1}`, respuesta: textoDe(q.respuesta),
      puntaje: escalar(q.puntaje), justificacion: textoDe(q.justificacion),
    };
  });
  return calcular({
    formato: JSON_, preguntas, originalidad: textoDe(datos.originalidad),
    justificacion_originalidad: textoDe(datos.justificacion_originalidad),
    retroalimentacion: textoDe(datos.retroalimentacion),
    html: "", puntajes: "", logro: "", nota: "", problemas: [], avisos: [],
  }, escala, nPreguntas);
}

/** Valida los puntajes de una corrección nueva y calcula logro y nota (correccion.calcular). */
export function calcular(c0, escala = E.POR_DEFECTO, nPreguntas = null) {
  if (c0.metodo === RUBRICA) return calcularRubrica(c0, escala, nPreguntas);
  const c = { ...c0, preguntas: c0.preguntas.map((p) => ({ ...p })), problemas: [], avisos: [] };
  if (c.formato !== JSON_) return c;
  const puntajes = [];
  for (const p of c.preguntas) {
    const f = leerPuntaje(p.puntaje, escala);
    if (!f) {
      c.problemas.push(`${p.rotulo}: el puntaje «${textoValor(p.puntaje)}» no está en la rúbrica (${textoRubrica(escala)}).`);
    } else {
      p.puntaje = punto(f);
    }
    puntajes.push(f);
  }
  avisarBloques(c, nPreguntas);
  if (c.problemas.length) return Object.assign(c, { puntajes: "", logro: "", nota: "" });
  const l = E.logroDe(escala, puntajes);
  return Object.assign(c, { puntajes: puntajes.map(punto).join(";"), logro: E.textoLogro(l), nota: E.nota(escala, l) });
}

/** Sin preguntas es un problema; menos o más bloques que preguntas, un aviso (correccion._avisar_bloques). */
function avisarBloques(c, nPreguntas) {
  if (!c.preguntas.length) c.problemas.push("La corrección no trae preguntas.");
  const n = c.preguntas.length;
  if (nPreguntas && n && n !== nPreguntas) {
    if (n < nPreguntas) {
      c.avisos.push(`La IA devolvió ${plural(n, "bloque", "bloques")} para ${nPreguntas} preguntas: puede haber juntado `
        + `preguntas. La nota se calculó sobre ${plural(n, "bloque", "bloques")}.`);
    } else {
      c.avisos.push(`La IA devolvió ${n} bloques para ${plural(nPreguntas, "pregunta", "preguntas")}.`);
    }
  }
}

// ---------------------------------------------------------------- con rúbrica

export const RUBRICA = "rubrica";
/** Lo que vale cada nivel antes de llevarlo de 0 a 1 (correccion.VALORES_NIVEL). */
export const VALORES_NIVEL = Object.freeze({ 1: 0, 2: 1, 3: 2, 4: 3, 5: 3 });
export const NIVELES = [1, 2, 3, 4, 5];
const CRITERIO_ORIGINALIDAD = "originalidad";

/** El nivel como entero de 1 a 5, o null si no lo es (correccion.leer_nivel). */
export function leerNivel(valor) {
  if (typeof valor === "number") return Number.isInteger(valor) && valor >= 1 && valor <= 5 ? valor : null;
  if (typeof valor === "string" && /^\s*[1-5]\s*$/.test(valor)) return Number(valor.trim());
  return null;
}

function valoresLeidos(crudo) {
  if (!crudo || typeof crudo !== "object" || Array.isArray(crudo)) return null;
  const salida = {};
  for (const n of NIVELES) {
    const v = crudo[String(n)];
    if (typeof v === "number" ? !Number.isFinite(v) : typeof v !== "string") return null;
    const texto = typeof v === "string" ? v.trim() : String(v);
    if (!NUMERO.test(texto)) return null;
    salida[n] = E.fraccion(texto);
  }
  return NIVELES.some((n) => E.comparar(salida[n], E.fr(0n)) > 0) ? salida : null;
}

/** Lo que vale cada nivel, de 0 a 1: su número sobre el mayor (correccion.valores_nivel). */
export function valoresNivel(crudo) {
  const valores = valoresLeidos(crudo) || valoresLeidos(VALORES_NIVEL);
  const tope = NIVELES.map((n) => valores[n]).reduce((a, b) => (E.comparar(a, b) >= 0 ? a : b));
  return Object.fromEntries(NIVELES.map((n) => [n, E.entre(valores[n], tope)]));
}

/** El nivel medio de originalidad (suma / cuantos) como Baja, Media o Alta (correccion.originalidad_de_nivel). */
export function originalidadDeNivel(suma, cuantos) {
  if (2 * suma < 5 * cuantos) return "Baja";
  if (2 * suma < 7 * cuantos) return "Media";
  return "Alta";
}

function originalidadRubrica(preguntas) {
  const niveles = preguntas.flatMap((p) => p.criterios
    .filter((x) => x.id === CRITERIO_ORIGINALIDAD && x.aplica).map((x) => leerNivel(x.nivel)))
    .filter((n) => n !== null);
  return niveles.length ? originalidadDeNivel(niveles.reduce((a, b) => a + b, 0), niveles.length) : "";
}

/** Un puntaje sin redondear: 2 → "2"; 5/2 → "2.5"; 7/3 → "7/3" (correccion._exacto). */
function exacto(f) {
  let resto = f.d;
  for (const primo of [2n, 5n]) while (resto % primo === 0n) resto /= primo;
  if (resto !== 1n) return `${f.n}/${f.d}`;
  if (f.d === 1n) return String(f.n);
  let cifras = 0;
  while ((10n ** BigInt(cifras)) % f.d !== 0n) cifras++;
  const texto = String(f.n * (10n ** BigInt(cifras) / f.d)).padStart(cifras + 1, "0");
  return `${texto.slice(0, -cifras)}.${texto.slice(-cifras)}`.replace(/0+$/, "").replace(/\.$/, "");
}

const copiarRubrica = (c) => ({ ...c, preguntas: c.preguntas.map((p) => ({ ...p, criterios: p.criterios.map((x) => ({ ...x })) })) });
const esObjeto = (x) => Boolean(x) && typeof x === "object" && !Array.isArray(x);

function leerRubrica(datos, escala, nPreguntas) {
  const preguntas = (datos.preguntas || []).map((p0, i) => {
    const p = esObjeto(p0) ? p0 : {};
    const criterios = (Array.isArray(p.criterios) ? p.criterios : []).map((x0) => {
      const x = esObjeto(x0) ? x0 : {};
      const id = textoDe(x.id);
      const aplica = x.aplica !== false;
      return {
        id, nombre: textoDe(x.nombre) || id, en_nota: x.en_nota !== false, aplica,
        nivel: aplica ? escalar(x.nivel) : "",
        racional: aplica ? textoDe(x.racional) : "", motivo: aplica ? "" : textoDe(x.motivo),
      };
    });
    return { rotulo: textoDe(p.rotulo) || `P${i + 1}`, respuesta: "", puntaje: "", justificacion: "", criterios };
  });
  const c = calcular({
    formato: JSON_, metodo: RUBRICA, preguntas, valores: esObjeto(datos.valores) ? datos.valores : { ...VALORES_NIVEL },
    originalidad: originalidadRubrica(preguntas) || textoDe(datos.originalidad),
    justificacion_originalidad: textoDe(datos.justificacion_originalidad),
    retroalimentacion: textoDe(datos.retroalimentacion),
    html: "", puntajes: "", logro: "", nota: "", problemas: [], avisos: [],
  }, escala, nPreguntas);
  // Lo que la verificación automática no resolvió (modulos/tests/pasadas.py): un
  // aviso, así la corrección espera la revisión y no se aprueba en bloque.
  const verificacion = Array.isArray(datos.verificacion) ? datos.verificacion.map(textoDe).filter(Boolean) : [];
  c.avisos.push(...verificacion.map((v) => `${AVISO_VERIFICACION}${v}`));
  return c;
}

/** El comienzo de un aviso que dejó la verificación automática (correccion.AVISO_VERIFICACION). */
export const AVISO_VERIFICACION = "Revisión automática: ";

function calcularRubrica(c0, escala, nPreguntas) {
  const c = { ...copiarRubrica(c0), problemas: [], avisos: [] };
  const vale = valoresNivel(c.valores);
  const maximo = E.fraccion(escala.puntaje_maximo_pregunta);
  const logros = [];
  for (const p of c.preguntas) {
    const usados = [];
    let malos = false;
    for (const x of p.criterios) {
      if (!x.aplica) continue;
      const n = leerNivel(x.nivel);
      if (n === null) {
        malos = true;
        c.problemas.push(`${p.rotulo}: el nivel «${textoValor(x.nivel)}» de ${x.nombre} no es un entero de 1 a 5.`);
        continue;
      }
      x.nivel = n;
      if (x.en_nota) usados.push(vale[n]);
    }
    if (!usados.length && !malos) c.problemas.push(`${p.rotulo}: ningún criterio que aplica va a la nota.`);
    const l = usados.length && !malos ? E.entre(usados.reduce(E.suma, E.fr(0n)), E.fr(BigInt(usados.length))) : null;
    p.puntaje = l ? exacto(E.por(l, maximo)) : "";
    logros.push(l);
  }
  avisarBloques(c, nPreguntas);
  if (c.problemas.length) return Object.assign(c, { puntajes: "", logro: "", nota: "" });
  const l = E.entre(logros.reduce(E.suma, E.fr(0n)), E.fr(BigInt(logros.length)));
  return Object.assign(c, { puntajes: c.preguntas.map((p) => p.puntaje).join(";"), logro: E.textoLogro(l),
    nota: E.nota(escala, l) });
}

/** «P1 4/–/3/2 · P2 3/3/3/2»: el nivel de cada criterio; «–» si no aplica (correccion.niveles_compactos). */
export const nivelesCompactos = (c) => c.preguntas
  .map((p) => `${p.rotulo} ${p.criterios.map((x) => (x.aplica ? textoValor(x.nivel) : "–")).join("/")}`).join(" · ");

// ---------------------------------------------------------------- decisiones del docente

/** La corrección nueva con lo que el docente cambió en Revisar, y la lista de cambios (correccion.aplicar). */
export function aplicar(c, decision, escala = E.POR_DEFECTO) {
  if (c.metodo === RUBRICA) return aplicarRubrica(c, decision, escala);
  const d = decision || {};
  let nueva = { ...c, preguntas: c.preguntas.map((p) => ({ ...p })) };
  const cambios = [];
  const antes = c.preguntas.map((p) => textoValor(p.puntaje)).join(";");
  if (Array.isArray(d.puntajes)) {
    nueva.preguntas.forEach((p, i) => {
      const v = d.puntajes[i];
      if (i < d.puntajes.length && v !== null && v !== undefined && v !== "") p.puntaje = v;
    });
  }
  if (Array.isArray(d.justificaciones)) {
    const pares = nueva.preguntas.slice(0, d.justificaciones.length).map((p, i) => [p, d.justificaciones[i]]);
    if (pares.some(([p, j]) => typeof j === "string" && j.trim() !== p.justificacion)) cambios.push("justificaciones");
    for (const [p, j] of pares) if (typeof j === "string") p.justificacion = j.trim();
  }
  for (const [campo, nombre] of [["originalidad", "originalidad"], ["retroalimentacion", "retroalimentación"]]) {
    const v = d[campo];
    if (typeof v === "string" && v.trim() && v.trim() !== (c[campo] || "")) {
      cambios.push(campo === "originalidad" ? `originalidad ${c[campo] || "—"} → ${v.trim()}` : nombre);
      nueva[campo] = v.trim();
    }
  }
  nueva = calcular(nueva, escala);
  const despues = nueva.preguntas.map((p) => textoValor(p.puntaje)).join(";");
  if (despues !== antes) cambios.unshift(`puntajes ${antes} → ${despues}`);
  return { correccion: nueva, cambios };
}

/** [criterio, valor] de lo que la decisión trae para los criterios que aplican (correccion._por_criterio). */
function porCriterio(lista, preguntas) {
  if (!Array.isArray(lista)) return [];
  return preguntas.slice(0, lista.length).flatMap((p, i) => (esObjeto(lista[i])
    ? p.criterios.filter((x) => x.aplica && Object.hasOwn(lista[i], x.id)).map((x) => [x, lista[i][x.id]])
    : []));
}

/** Con rúbrica, la decisión trae `niveles` y `racionales`: por pregunta, {id del criterio: valor}. */
function aplicarRubrica(c, decision, escala) {
  const d = decision || {};
  let nueva = copiarRubrica(c);
  const cambios = [];
  const antes = nivelesCompactos(c);
  for (const [x, v] of porCriterio(d.niveles, nueva.preguntas)) if (v !== null && v !== undefined && v !== "") x.nivel = v;
  let tocados = false;
  for (const [x, v] of porCriterio(d.racionales, nueva.preguntas)) {
    if (typeof v !== "string") continue;
    tocados = tocados || v.trim() !== x.racional;
    x.racional = v.trim();
  }
  if (tocados) cambios.push("racionales");
  // La originalidad la elige el docente o sale de los niveles (que pudo cambiar).
  if (typeof d.originalidad === "string" && d.originalidad.trim()) nueva.originalidad = d.originalidad.trim();
  else nueva.originalidad = originalidadRubrica(nueva.preguntas) || c.originalidad;
  if (nueva.originalidad !== c.originalidad) cambios.push(`originalidad ${c.originalidad || "—"} → ${nueva.originalidad}`);
  const r = d.retroalimentacion;
  if (typeof r === "string" && r.trim() && r.trim() !== (c.retroalimentacion || "")) {
    cambios.push("retroalimentación");
    nueva.retroalimentacion = r.trim();
  }
  nueva = calcular(nueva, escala);
  const despues = nivelesCompactos(nueva);
  if (despues !== antes) cambios.unshift(`niveles ${antes} → ${despues}`);
  return { correccion: nueva, cambios };
}

/** La corrección que escribe el docente a mano en el formato nuevo (correccion.desde_decision). */
export function desdeDecision(decision, nPreguntas, escala = E.POR_DEFECTO) {
  const d = decision || {};
  const puntajes = Array.isArray(d.puntajes) ? d.puntajes : [];
  const justificaciones = Array.isArray(d.justificaciones) ? d.justificaciones : [];
  const n = Math.max(puntajes.length, nPreguntas || 0);
  const preguntas = Array.from({ length: n }, (_, i) => ({
    rotulo: `P${i + 1}`, respuesta: "",
    puntaje: i < puntajes.length && puntajes[i] !== null && puntajes[i] !== undefined ? puntajes[i] : "",
    justificacion: i < justificaciones.length ? textoDe(justificaciones[i]) : "",
  }));
  return calcular({
    formato: JSON_, preguntas, originalidad: textoDe(d.originalidad), justificacion_originalidad: "",
    retroalimentacion: textoDe(d.retroalimentacion), html: "", puntajes: "", logro: "", nota: "", problemas: [], avisos: [],
  }, escala);
}

// ---------------------------------------------------------------- armado

/** Como `escapar` de comun.js: &, <, > y comillas dobles. */
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const conSaltos = (t) => String(t).replaceAll("\r\n", "\n").split("\n").map(esc).join("<br>\n");
const rotulo = (p) => (p.rotulo.endsWith(".") ? p.rotulo : `${p.rotulo}.`);
const puntajeComa = (v) => { const t = textoValor(v); return NUMERO.test(t) ? t.replaceAll(".", ",") : t; };
const maximo = (escala) => coma(E.fraccion(escala.puntaje_maximo_pregunta));

function total(c, escala) {
  const s = c.puntajes.split(";").map(E.fraccion).reduce(E.suma, E.fr(0n));
  const m = E.por(E.fraccion(escala.puntaje_maximo_pregunta), E.fr(BigInt(c.preguntas.length)));
  return `${coma(s)} de ${coma(m)} puntos`;
}

// El rótulo de siempre de cada parte del bloque (configuracion.js, PARTES_CORREO).
const ROTULOS = {
  respuesta: "RESPUESTA", evaluacion: "EVALUACIÓN", justificacion: "JUSTIFICACIÓN", puntaje_total: "PUNTAJE TOTAL",
  originalidad: "ORIGINALIDAD", justificacion_originalidad: "JUSTIFICACIÓN ORIGINALIDAD",
  retroalimentacion: "RETROALIMENTACIÓN",
};

/** El rótulo con que sale una parte, escapado; null si el semestre la oculta (correccion._parte). */
function parte(partes, id, defecto = null) {
  const p = partes?.[id] || {};
  if (p.mostrar === false) return null;
  return esc(p.rotulo || defecto || ROTULOS[id]);
}
const rotulosDe = (partes) => Object.fromEntries(Object.keys(ROTULOS).map((k) => [k, parte(partes, k)]));

/**
 * El bloque que va en {EVALUACION} del correo (correccion.armar_html).
 * `partes`: correo_partes del semestre (opcionesDe); sin él, todo como siempre.
 */
export function armarHtml(c, muestra = NOTA, escala = E.POR_DEFECTO, partes = null) {
  if (c.formato !== JSON_) return muestra === NOTA ? c.html : quitarNumeros(c.html, muestra);
  if (c.metodo === RUBRICA) return armarRubrica(c, muestra, escala, partes);
  const varias = c.preguntas.length > 1;
  const r = rotulosDe(partes);
  const titulo = parte(partes, "titulo", "EVALUACIÓN SEGÚN PAUTA");
  const bloques = titulo ? [`<p><strong>${titulo}</strong></p>`] : [];
  for (const p of c.preguntas) {
    const lineas = varias ? [`<u>${esc(rotulo(p))}</u>`] : [];
    if (p.respuesta && r.respuesta) lineas.push(`<b>${r.respuesta}:</b> ${conSaltos(p.respuesta)}`);
    if (muestra !== NADA && r.evaluacion) {
      lineas.push(`<b>${r.evaluacion}:</b> ${puntajeComa(p.puntaje)} / ${maximo(escala)} puntos`);
    }
    if (p.justificacion && r.justificacion) lineas.push(`<b>${r.justificacion}:</b> ${conSaltos(p.justificacion)}`);
    if (lineas.length) bloques.push(`<p>${lineas.join("<br>\n")}</p>`);
  }
  bloques.push("<hr>");
  if (muestra === NOTA && c.nota) {
    // Con puntaje, el total de las preguntas se confundiría con el PUNTAJE de la escala.
    const lineas = varias && escala.calificacion !== E.PUNTAJE && r.puntaje_total
      ? [`<b>${r.puntaje_total}:</b> ${total(c, escala)}`] : [];
    lineas.push(lineaFinal(c, escala));
    bloques.push(`<p>${lineas.join("<br>\n")}</p>`);
  }
  return [...bloques, ...cierreHtml(c, r)].join("\n");
}

/** «<b>NOTA FINAL:</b> 6,0», «<b>LOGRO:</b> 67 %» o «<b>PUNTAJE:</b> 6,5 / 10», según la escala (correccion._linea_final). */
function lineaFinal(c, escala) {
  const [rotulo, valor] = E.etiqueta(escala, c.nota);
  return `<b>${rotulo}:</b> ${valor}`;
}

/** Originalidad, su justificación y la retroalimentación, al final del bloque. `r`: los rótulos (rotulosDe). */
function cierreHtml(c, r) {
  const partes = [];
  if (c.originalidad && r.originalidad) partes.push(`<p><b>${r.originalidad}:</b> ${esc(c.originalidad)}</p>`);
  if (c.justificacion_originalidad && r.justificacion_originalidad) {
    partes.push(`<p><b>${r.justificacion_originalidad}:</b> ${conSaltos(c.justificacion_originalidad)}</p>`);
  }
  if (c.retroalimentacion && r.retroalimentacion) {
    partes.push(`<p><b>${r.retroalimentacion}:</b><br>\n${conSaltos(c.retroalimentacion)}</p>`);
  }
  return partes;
}

const NIVEL_PORQUE = /Corresponde al nivel \d+\s*(?:de 5\s*)?(?:porque|,)\s*/gi;
const NIVEL_SOLO = /\s*Corresponde al nivel \d+(?: de 5)?\s*\./gi;
const NIVEL_SIGUIENTE = /Para (?:alcanzar |llegar a )?el nivel \d+(?: de 5)?,?\s*/gi;
const NIVEL_NUMERO = /\bnivel \d+(?: de 5)?/gi;

/** El racional sin el número de nivel, para el correo con `nada` (correccion.sin_niveles). */
export function sinNiveles(racional) {
  let texto = String(racional || "").replace(NIVEL_SOLO, "").replace(NIVEL_SIGUIENTE, "Para mejorar, ");
  const partes = texto.split(NIVEL_PORQUE);
  if (partes.length > 1) {
    texto = partes[0] + partes.slice(1).map((p) => p.slice(0, 1).toUpperCase() + p.slice(1)).join("");
  }
  // Si el modelo lo dijo de otra forma, al menos sin el número.
  texto = texto.replace(NIVEL_NUMERO, "nivel");
  return texto.replace(/\s{2,}/g, " ").trim();
}

/** Por pregunta, cada criterio que aplica: nombre, nivel (salvo con `nada`) y racional (correccion._armar_rubrica). */
function armarRubrica(c, muestra, escala, opciones = null) {
  const varias = c.preguntas.length > 1;
  const titulo = parte(opciones, "titulo", "EVALUACIÓN SEGÚN RÚBRICA");
  const partes = titulo ? [`<p><strong>${titulo}</strong></p>`] : [];
  for (const p of c.preguntas) {
    if (varias) partes.push(`<p><u>${esc(rotulo(p))}</u></p>`);
    for (const x of p.criterios) {
      if (!x.aplica) continue;
      const lineas = [`<b>${esc(x.nombre)}</b>${muestra !== NADA ? ` · nivel ${esc(textoValor(x.nivel))} de 5` : ""}`];
      const racional = muestra === NADA ? sinNiveles(x.racional) : x.racional;
      if (racional) lineas.push(conSaltos(racional));
      partes.push(`<p>${lineas.join("<br>\n")}</p>`);
    }
  }
  partes.push("<hr>");
  if (muestra === NOTA && c.nota) partes.push(`<p>${lineaFinal(c, escala)}</p>`);
  return [...partes, ...cierreHtml(c, rotulosDe(opciones))].join("\n");
}

function textoDocenteRubrica(c) {
  const lineas = ["EVALUACIÓN SEGÚN RÚBRICA"];
  for (const p of c.preguntas) {
    lineas.push("", rotulo(p));
    for (const x of p.criterios) {
      if (!x.aplica) {
        lineas.push(`${x.nombre} — no aplica${x.motivo ? `: ${x.motivo}` : ""}`);
        continue;
      }
      lineas.push(`${x.nombre} — nivel ${textoValor(x.nivel)} de 5`);
      if (x.racional) lineas.push(x.racional);
    }
  }
  lineas.push("");
  return lineas;
}

function cierreDocente(c) {
  const lineas = [`NOTA FINAL: ${c.nota || "sin nota"}`];
  if (c.originalidad) lineas.push(`ORIGINALIDAD: ${c.originalidad}`);
  if (c.justificacion_originalidad) lineas.push(`JUSTIFICACIÓN ORIGINALIDAD: ${c.justificacion_originalidad}`);
  if (c.retroalimentacion) lineas.push(`RETROALIMENTACIÓN: ${c.retroalimentacion}`);
  for (const a of [...c.problemas, ...c.avisos]) lineas.push(`AVISO: ${a}`);
  return lineas;
}

/** La corrección para el equipo docente, siempre con puntajes (o niveles) y NOTA FINAL (correccion.texto_docente). */
export function textoDocente(c, escala = E.POR_DEFECTO) {
  if (c.formato !== JSON_) return normalizarHtml(c.html);
  if (c.metodo === RUBRICA) return [...textoDocenteRubrica(c), ...cierreDocente(c)].join("\n");
  const lineas = ["EVALUACIÓN SEGÚN PAUTA"];
  for (const p of c.preguntas) {
    lineas.push("", rotulo(p));
    if (p.respuesta) lineas.push(`RESPUESTA: ${p.respuesta}`);
    lineas.push(`EVALUACIÓN: ${puntajeComa(p.puntaje)} / ${maximo(escala)} puntos`);
    if (p.justificacion) lineas.push(`JUSTIFICACIÓN: ${p.justificacion}`);
  }
  lineas.push("");
  if (c.nota && c.preguntas.length > 1) lineas.push(`PUNTAJE TOTAL: ${total(c, escala)}`);
  return [...lineas, ...cierreDocente(c)].join("\n");
}

/** Si el prompt de corrección pide la salida en JSON con «"puntaje"» (correccion.pide_json). */
export const pideJson = (prompt) => /\bJSON\b/.test(String(prompt || "")) && String(prompt || "").includes('"puntaje"');

// Una corrección inventada para la vista previa de las partes del correo
// (Configuración › Semestre › Notas y correo): los textos dicen qué va en cada parte.
const EJEMPLO_PAUTA = {
  preguntas: [1, 2].map((n) => ({
    rotulo: `P${n}`, respuesta: `(La respuesta del alumno a la pregunta ${n}.)`, puntaje: n === 1 ? 3 : 2,
    justificacion: "(Por qué la IA le dio ese puntaje.)",
  })),
  originalidad: "Media", justificacion_originalidad: "(Por qué la IA le dio esa originalidad.)",
  retroalimentacion: "(Lo que la IA le sugiere al alumno.)",
};
const EJEMPLO_RUBRICA = {
  metodo: RUBRICA,
  preguntas: [1, 2].map((n) => ({
    rotulo: `P${n}`, rubrica: `P${n}`, criterios: [
      { id: "precision_conceptual", nombre: "Precisión conceptual", en_nota: true, nivel: 5 - n,
        racional: "(Por qué la IA le dio ese nivel.)" },
      { id: CRITERIO_ORIGINALIDAD, nombre: "Originalidad", en_nota: false, nivel: 3,
        racional: "(Por qué la IA le dio ese nivel.)" }],
  })),
  justificacion_originalidad: "(Por qué la IA le dio esa originalidad.)",
  retroalimentacion: "(Lo que la IA le sugiere al alumno.)",
};

/** La corrección de ejemplo, leída con la escala del semestre: con pauta o con rúbrica. */
export const correccionDeEjemplo = (metodo = "pauta", escala = E.POR_DEFECTO) =>
  leer(JSON.stringify(metodo === RUBRICA ? EJEMPLO_RUBRICA : EJEMPLO_PAUTA), escala);
