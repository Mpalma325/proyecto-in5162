// El enlace de instalación: el formulario, el permiso de Google, el avance y
// el mantenimiento de los cursos ya instalados. Habla solo con el servicio que
// lo sirve (instalador/enlace/servicio.py) y, para el permiso, con Google
// Identity Services. Las claves quedan en la memoria de esta página hasta que
// se mandan; nunca en localStorage.

"use strict";

const PASOS = [
  ["inicio", "Inicio"], ["google", "Cuenta de Google"], ["curso", "El curso"],
  ["cuestionario", "Qué quiere hacer"], ["correo", "Correo del curso"], ["openai", "OpenAI"],
  ["cloudflare", "Cloudflare"], ["proyecto", "Google Cloud"], ["equipo", "Quién entra"],
  ["revisar", "Revisar e instalar"], ["avance", "Instalación"], ["final", "Listo"],
  ["mantener", "Mantener un curso"],
];
// Las operaciones de mantenimiento: su título en el avance y las que necesitan el token de Cloudflare.
const OPERACIONES = {
  estado: "Revisando el estado", actualizar: "Actualizando", acceso: "Cambiando quién entra",
  credenciales: "Cambiando una clave", cuestionario: "Aplicando el cuestionario", desmontar: "Desmontando",
};
const CON_CLOUDFLARE = ["actualizar", "acceso", "cuestionario", "desmontar"];
const TERMINADA = {
  estado: "Revisión terminada.", actualizar: "El sitio y el motor quedaron con la versión de este enlace.",
  acceso: "La lista nueva ya rige.", credenciales: "Listo.", cuestionario: "Las respuestas nuevas quedaron aplicadas.",
  desmontar: "El curso quedó desmontado.",
};
const FORMULARIO = ["curso", "cuestionario", "correo", "openai", "cloudflare", "proyecto", "equipo", "revisar"];
const CAMPOS = {
  curso: ["CURSO", "NOMBRE_CURSO", "FIRMA"], correo: ["CORREO_REMITENTE", "CORREO_APP_PASSWORD"],
  openai: ["OPENAI_API_KEY"], cloudflare: ["CLOUDFLARE_API_TOKEN"], proyecto: ["GCP_PROYECTO"],
  equipo: ["ACCESO_CORREOS"],
};
const OBLIGATORIOS = {
  curso: ["CURSO", "NOMBRE_CURSO"], correo: ["CORREO_REMITENTE", "CORREO_APP_PASSWORD"],
  openai: ["OPENAI_API_KEY"], cloudflare: ["CLOUDFLARE_API_TOKEN"], equipo: ["ACCESO_CORREOS"],
};
const SECRETAS = ["CORREO_APP_PASSWORD", "OPENAI_API_KEY", "CLOUDFLARE_API_TOKEN"];
const NOMBRES = {
  CURSO: "Código del curso", NOMBRE_CURSO: "Nombre del curso", FIRMA: "Firma de los correos",
  CORREO_REMITENTE: "Correo del curso", CORREO_APP_PASSWORD: "Contraseña de aplicación",
  OPENAI_API_KEY: "Clave de OpenAI", CLOUDFLARE_API_TOKEN: "Token de Cloudflare",
  GCP_PROYECTO: "Proyecto de Google Cloud", ACCESO_CORREOS: "Quién entra",
};
// Las etapas que se muestran, y las líneas «=== …» del instalador que caen en cada una.
const ETAPAS = [
  ["Comprobar los datos y las cuentas", ["Revisando los programas", "El curso", "Qué quiere hacer", "El correo del curso",
    "OpenAI", "Cloudflare (el sitio", "Google Cloud (el motor)", "Quién puede entrar"]],
  ["Sitio, base de datos y archivos en Cloudflare", ["Instalando las dependencias", "Cloudflare: dirección",
    "Base de datos", "Parámetros del sitio"]],
  ["El motor en Google Cloud (la etapa más larga)", ["Google Cloud: activando", "Colas de trabajos", "Secretos",
    "Permisos", "Artifact Registry", "Construyendo y desplegando"]],
  ["Quién entra al sitio (Cloudflare Access)", ["Cloudflare Access"]],
  ["Publicar el sitio", ["Publicando el sitio"]],
  ["Plantilla de semestre", ["Plantilla de semestre", "Guardando la configuración"]],
  ["Listo", ["Listo"]],
];
const ACTIVOS = ["corriendo", "pregunta", "permiso"];

const E = {
  config: { client_id: "", prueba: false, alcances: "", minimo_para_empezar: 1200, version: "" },
  ayudas: {}, sesion: "", cuenta: "", vence: 0,
  valores: {}, textos: {}, filas: [], tocadas: new Set(), mostrarErrores: false,
  paso: "inicio", alcanzado: 0,
  // Lo último que se miró, la instalación o un curso: es lo que vuelve al recargar.
  vista: "",
  trabajo: "", desde: 0, estado: "", titulos: [], preguntaMostrada: 0, sondeo: null, resumen: null,
  clienteGoogle: null, renovando: false,
  // El mantenimiento: los cursos de la cuenta, el elegido y la operación que corre.
  cursos: null, curso: null,
  op: { trabajo: "", comando: "", desde: 0, estado: "", preguntaMostrada: 0, sondeo: null, respaldo: null,
    bajado: false, textos: {}, filas: [] },
};

const $ = (s, raiz = document) => raiz.querySelector(s);
const $$ = (s, raiz = document) => Array.from(raiz.querySelectorAll(s));

function crear(etiqueta, atributos = {}, ...hijos) {
  const el = document.createElement(etiqueta);
  for (const [k, v] of Object.entries(atributos)) {
    if (v === false || v === null || v === undefined) continue;
    if (k === "texto") el.textContent = v;
    else if (k === "clase") el.className = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const h of hijos) if (h !== null && h !== undefined) el.append(h);
  return el;
}

// ---------------------------------------------------------------- guardar en el navegador

function leer(almacen, clave) {
  try { return JSON.parse(almacen.getItem(clave) || "null"); } catch { return null; }
}
function escribir(almacen, clave, valor) {
  try { valor === null ? almacen.removeItem(clave) : almacen.setItem(clave, JSON.stringify(valor)); } catch { /* sin almacenamiento */ }
}
// La sesión y la instalación, para volver si se recarga la página. Nunca claves.
function guardarSesion() {
  const mant = E.curso ? { curso: E.curso.curso, proyecto: E.curso.proyecto, trabajo: E.op.trabajo } : null;
  escribir(localStorage, "enlace-instalacion",
    E.sesion ? { sesion: E.sesion, cuenta: E.cuenta, trabajo: E.trabajo, mant, vista: E.vista } : null);
}
// Lo escrito que no es clave, para no perderlo al recargar (solo en esta pestaña).
function guardarFormulario() {
  const valores = {};
  for (const [k, v] of Object.entries(E.valores)) if (!SECRETAS.includes(k)) valores[k] = v;
  escribir(sessionStorage, "enlace-formulario", { valores, textos: E.textos });
}

// ---------------------------------------------------------------- servicio

class ErrorApi extends Error {
  constructor(estado, mensaje, datos = {}) { super(mensaje); this.estado = estado; this.datos = datos; }
}

async function api(metodo, ruta, cuerpo) {
  const encabezados = { "X-Enlace": "1" };
  if (E.sesion) encabezados["X-Sesion"] = E.sesion;
  const opciones = { method: metodo, headers: encabezados, cache: "no-store" };
  if (cuerpo !== undefined) {
    encabezados["Content-Type"] = "application/json";
    opciones.body = JSON.stringify(cuerpo);
  }
  let r;
  try { r = await fetch(ruta, opciones); } catch {
    throw new ErrorApi(0, "No hay conexión con el servicio. Revise su conexión a internet y pruebe de nuevo.");
  }
  let datos = {};
  try { datos = await r.json(); } catch { /* sin cuerpo */ }
  if (!r.ok) throw new ErrorApi(r.status, datos.error || `El servicio respondió ${r.status}.`, datos);
  return datos;
}

// ---------------------------------------------------------------- pasos

function indicePaso(paso) { return PASOS.findIndex(([p]) => p === paso); }

function dibujarPasos() {
  const lista = $("#lista-pasos");
  lista.textContent = "";
  const hayTrabajo = Boolean(E.trabajo);
  for (const [i, [paso, titulo]] of PASOS.entries()) {
    let habilitado = i <= E.alcanzado || paso === "inicio";
    if (paso === "avance") habilitado = hayTrabajo;
    if (paso === "final") habilitado = Boolean(E.resumen);
    if (paso === "mantener") habilitado = Boolean(E.curso && E.sesion);
    if (FORMULARIO.includes(paso) && !E.sesion) habilitado = false;
    const b = crear("button", { type: "button", texto: titulo, disabled: !habilitado,
      clase: (paso === E.paso ? "actual " : "") + (i < E.alcanzado && FORMULARIO.includes(paso) ? "hecho" : ""),
      "aria-current": paso === E.paso ? "step" : null });
    b.addEventListener("click", () => ir(paso));
    lista.append(crear("li", {}, b));
  }
}

function ir(paso) {
  E.paso = paso;
  const vista = paso === "mantener" ? "mant" : ["avance", "final"].includes(paso) ? "inst" : E.vista;
  if (vista !== E.vista) { E.vista = vista; if (E.sesion) guardarSesion(); }
  // Mantener un curso no es un paso de la instalación: no abre los que vienen antes.
  if (paso !== "mantener") E.alcanzado = Math.max(E.alcanzado, indicePaso(paso));
  for (const s of $$("section[data-paso]")) s.hidden = s.dataset.paso !== paso;
  dibujarPasos();
  dibujarAyuda(paso);
  preparar(paso);
  const titulo = $(`section[data-paso="${paso}"] h1`);
  if (titulo) { titulo.tabIndex = -1; titulo.focus({ preventScroll: true }); }
  window.scrollTo(0, 0);
}

function dibujarAyuda(paso) {
  const secciones = E.ayudas[paso] || [];
  const caja = $("#ayuda-secciones");
  caja.textContent = "";
  for (const s of secciones) {
    const cuerpo = crear("div");
    cuerpo.innerHTML = s.html;  // viene de docs/guia_instalacion, convertida y escapada en el servicio
    const ver = crear("p", {}, crear("a", { href: `/guia#${s.ancla}`, target: "_blank", texto: "Ver en la guía completa" }));
    caja.append(crear("details", {}, crear("summary", { texto: s.titulo }), cuerpo, ver));
  }
  $("#ayuda").hidden = !secciones.length;
}

function preparar(paso) {
  if (paso === "curso") derivados();
  if (paso === "cuestionario" && !E.filas.length) actualizarCuestionario();
  if (["correo", "openai", "cloudflare", "proyecto"].includes(paso)) derivados();
  if (paso === "revisar") dibujarRevision();
  if (paso === "google") { mostrarCuenta(); if (E.sesion) buscarCursos(); }
  if (paso === "mantener") dibujarMantener();
}

// ---------------------------------------------------------------- campos

function valorCampo(clave) { return (E.valores[clave] || "").trim(); }

function mostrarErrores(errores, claves) {
  for (const clave of claves) {
    const p = $(`[data-error="${clave}"]`);
    if (p) p.textContent = errores[clave] || "";
  }
}

let temporizadorDerivados = null;
function derivados() {
  const curso = valorCampo("CURSO").toUpperCase() || "ABC123";
  $("#firma-defecto").textContent = `Equipo ${curso}`;
  $("#FIRMA").placeholder = `Equipo ${curso}`;
  $("#nombre-app").textContent = `Curso ${curso}`;
  $("#nombre-openai").textContent = `${curso} curso`;
  $("#proyecto-defecto").textContent = `${curso.toLowerCase()}-cursos`;
  $("#GCP_PROYECTO").placeholder = `${curso.toLowerCase()}-cursos`;
  clearTimeout(temporizadorDerivados);
  temporizadorDerivados = setTimeout(async () => {
    try {
      const r = await api("POST", "/api/validar", { valores: { CURSO: valorCampo("CURSO") } });
      $("#enlace-token").href = r.enlace_token;
      const sitio = $("#curso-sitio");
      sitio.hidden = !r.sitio;
      sitio.textContent = r.sitio ? `El sitio quedará en ${r.sitio}, salvo que su cuenta de Cloudflare ya tenga otro subdominio de workers.dev.` : "";
    } catch { /* se intenta de nuevo al escribir */ }
  }, 300);
}

async function siguiente(paso) {
  const boton = $(`[data-siguiente="${paso}"]`);
  boton.disabled = true;
  try {
    if (paso === "google") {
      if (!E.sesion) { $("#google-estado").textContent = "Primero entre con Google."; return; }
    } else if (paso === "cuestionario") {
      const r = await actualizarCuestionario();
      if (!r.completo) {
        E.mostrarErrores = true;
        dibujarCuestionario();
        $("#cuestionario-error").textContent = "Hay preguntas sin responder o con un valor que no sirve.";
        return;
      }
    } else if (CAMPOS[paso]) {
      const claves = CAMPOS[paso];
      const valores = Object.fromEntries(claves.map((k) => [k, valorCampo(k)]));
      const r = await api("POST", "/api/validar", { valores });
      const errores = { ...r.errores };
      for (const k of OBLIGATORIOS[paso] || []) if (!valores[k] && !errores[k]) errores[k] = "Falta este dato.";
      mostrarErrores(errores, claves);
      if (claves.some((k) => errores[k])) return;
    }
    const i = PASOS.findIndex(([p]) => p === paso);
    ir(PASOS[i + 1][0]);
  } catch (e) {
    alert(e.message);
  } finally {
    boton.disabled = false;
  }
}

async function comprobar(que) {
  const caja = $(`[data-resultado="${que}"]`);
  const boton = $(`[data-comprobar="${que}"]`);
  const valores = Object.fromEntries(CAMPOS[que].map((k) => [k, valorCampo(k)]));
  caja.className = "resultado";
  caja.textContent = "Comprobando…";
  boton.disabled = true;
  try {
    const r = await api("POST", `/api/comprobar/${que}`, { valores });
    caja.className = "resultado " + (r.ok === true ? "bien" : r.ok === false ? "mal" : "duda");
    caja.textContent = (r.ok === true ? "✓ " : r.ok === false ? "✗ " : "? ") + r.mensaje;
    if (que === "cloudflare" && r.cuenta) {
      caja.append(crear("br"), document.createTextNode(`Cuenta: ${r.cuenta.name} (${r.cuenta.id})`));
      if (r.r2 === false) caja.append(crear("br"), crear("a", { href: r.enlace_r2, target: "_blank", rel: "noopener", texto: "Activar R2 (plan gratuito)" }));
      if (r.zero_trust === false && r.ok === false) caja.append(crear("br"), document.createTextNode("La instalación intentará activar Zero Trust; si no puede, le dará el enlace."));
    }
  } catch (e) {
    caja.className = "resultado mal";
    caja.textContent = e.message;
  } finally {
    boton.disabled = false;
  }
}

// ---------------------------------------------------------------- cuestionario

async function actualizarCuestionario() {
  const r = await api("POST", "/api/cuestionario", { textos: E.textos });
  E.filas = r.filas;
  dibujarCuestionario();
  if (r.completo) $("#cuestionario-error").textContent = "";
  return r;
}

function elegidas(f, actual) {
  const texto = actual !== undefined && actual !== "" ? actual : (f.defecto || "");
  return texto.split(",").map((x) => x.trim()).filter(Boolean);
}

// Una pregunta del cuestionario (su ficha), como en la terminal pero con controles.
function controlFicha(f, actual, alCambiar, error, prefijo = "q") {
  const caja = crear("fieldset", { "data-clave": f.clave }, crear("legend", { texto: f.texto }));
  if (f.nota) caja.append(crear("p", { clase: "explica", texto: f.nota }));
  if (f.tipo === "una" || f.tipo === "varias") {
    const marcadas = elegidas(f, actual);
    for (const o of f.opciones) {
      const id = `${prefijo}-${f.clave}-${o.clave}`;
      const entrada = crear("input", { type: f.tipo === "una" ? "radio" : "checkbox", name: `${prefijo}-${f.clave}`,
        id, value: o.clave, checked: marcadas.includes(o.clave) });
      entrada.addEventListener("change", () => {
        const valores = $$(`input[name="${prefijo}-${f.clave}"]:checked`, caja).map((x) => x.value);
        alCambiar(valores.join(","));
      });
      caja.append(crear("label", { clase: "opcion", for: id }, entrada, crear("span", { texto: o.titulo }),
        o.detalle ? crear("small", { texto: o.detalle }) : null));
    }
  } else {
    const id = `${prefijo}-${f.clave}`;
    const entrada = crear("input", { id, type: "text", inputmode: f.tipo === "hora" || f.tipo === "texto" ? null : "decimal",
      value: actual || "", placeholder: f.defecto_texto || "", maxlength: f.largo || 20, autocomplete: "off",
      "aria-label": f.texto });
    entrada.addEventListener("change", () => alCambiar(entrada.value.trim()));
    caja.append(crear("div", { clase: "unidad" }, entrada, f.unidad ? crear("span", { texto: f.unidad }) : null));
    if (f.defecto_texto) caja.append(crear("p", { clase: "explica", texto: `En blanco: ${f.defecto_texto}${f.unidad ? " " + f.unidad : ""}.` }));
  }
  if (error) caja.append(crear("p", { clase: "error", texto: error }));
  return caja;
}

function dibujarCuestionario() {
  const caja = $("#cuestionario");
  caja.textContent = "";
  for (const f of E.filas) {
    const error = (E.mostrarErrores || E.tocadas.has(f.clave)) ? f.error : "";
    caja.append(controlFicha(f, E.textos[f.clave], (valor) => {
      E.textos[f.clave] = valor;
      E.tocadas.add(f.clave);
      guardarFormulario();
      actualizarCuestionario().catch((e) => { $("#cuestionario-error").textContent = e.message; });
    }, error));
  }
}

function textoRespuesta(f) {
  if (f.tipo === "una") return (f.opciones.find((o) => o.clave === f.valor) || {}).titulo || f.valor;
  if (f.tipo === "varias") return f.valor.split(",").map((v) => (f.opciones.find((o) => o.clave === v) || {}).titulo || v).join("; ");
  return `${String(f.valor).replace(".", ",")}${f.unidad ? " " + f.unidad : ""}`;
}

// ---------------------------------------------------------------- revisar e instalar

function enmascarar(valor) {
  return valor ? `${"•".repeat(8)}${valor.slice(-4)} (${valor.length} caracteres)` : "";
}

function dibujarRevision() {
  const dl = $("#resumen-datos");
  dl.textContent = "";
  const curso = valorCampo("CURSO").toUpperCase();
  const filas = [
    ["Cuenta de Google", E.cuenta],
    [NOMBRES.CURSO, curso], [NOMBRES.NOMBRE_CURSO, valorCampo("NOMBRE_CURSO")],
    [NOMBRES.FIRMA, valorCampo("FIRMA") || (curso ? `Equipo ${curso}` : "")],
    ...E.filas.filter((f) => !f.error).map((f) => [f.corto, textoRespuesta(f)]),
    [NOMBRES.CORREO_REMITENTE, valorCampo("CORREO_REMITENTE")],
    [NOMBRES.CORREO_APP_PASSWORD, enmascarar(valorCampo("CORREO_APP_PASSWORD").replace(/\s/g, ""))],
    [NOMBRES.OPENAI_API_KEY, enmascarar(valorCampo("OPENAI_API_KEY"))],
    [NOMBRES.CLOUDFLARE_API_TOKEN, enmascarar(valorCampo("CLOUDFLARE_API_TOKEN"))],
    [NOMBRES.GCP_PROYECTO, valorCampo("GCP_PROYECTO") || (curso ? `${curso.toLowerCase()}-cursos (lo crea la instalación)` : "")],
    [NOMBRES.ACCESO_CORREOS, valorCampo("ACCESO_CORREOS")],
  ];
  for (const [nombre, valor] of filas) {
    dl.append(crear("dt", { texto: nombre }), crear("dd", { texto: valor || (E.trabajo ? "(el que ya tenía la instalación)" : "(falta)") }));
  }
  const retomar = E.trabajo && !ACTIVOS.includes(E.estado) && E.estado !== "listo";
  $("#instalar").textContent = retomar ? "Retomar la instalación" : "Instalar";
  $("#instalar").disabled = ACTIVOS.includes(E.estado);
  mostrarPermisoRevision();
}

function mostrarPermisoRevision() {
  const nota = $("#revisar-permiso");
  const quedan = (E.vence - Date.now()) / 1000;
  nota.hidden = quedan >= E.config.minimo_para_empezar;
  nota.textContent = "Al permiso de Google le queda poco. Renuévelo con el botón de arriba antes de instalar: el motor tarda varios minutos en construirse.";
}

function valoresParaEnviar() {
  const valores = {};
  for (const claves of Object.values(CAMPOS)) for (const k of claves) if (valorCampo(k)) valores[k] = valorCampo(k);
  return valores;
}

function pasoDeError(clave) {
  if (clave === "cuestionario" || clave.startsWith("CUESTIONARIO_")) return "cuestionario";
  return Object.keys(CAMPOS).find((p) => CAMPOS[p].includes(clave)) || "revisar";
}

async function instalar(desdeAvance = false) {
  const error = desdeAvance ? $("#avance-estado") : $("#revisar-error");
  const boton = desdeAvance ? $("#retomar") : $("#instalar");
  if ((E.vence - Date.now()) / 1000 < E.config.minimo_para_empezar) {
    error.textContent = "Al permiso de Google le queda poco: renuévelo antes (botón de arriba).";
    return;
  }
  boton.disabled = true;
  error.textContent = "";
  // Sin respuestas en esta página (se recargó y no se abrió el cuestionario), el
  // servicio usa las de la instalación que se retoma.
  const cuerpo = { valores: valoresParaEnviar(), textos: E.filas.length || Object.keys(E.textos).length ? E.textos : null };
  try {
    const retomar = E.trabajo && !ACTIVOS.includes(E.estado) && E.estado !== "listo";
    const r = retomar
      ? await api("POST", `/api/trabajos/${E.trabajo}/retomar`, cuerpo)
      : await api("POST", "/api/trabajos", cuerpo);
    if (!retomar) {
      E.trabajo = r.trabajo;
      E.desde = 0;
      E.titulos = [];
      E.resumen = null;
      $("#registro").textContent = "";
    }
    E.estado = "corriendo";
    E.preguntaMostrada = 0;
    guardarSesion();
    ir("avance");
    sondear();
  } catch (e) {
    if (e.datos && e.datos.errores) {
      const claves = Object.keys(e.datos.errores);
      for (const p of Object.keys(CAMPOS)) mostrarErrores(e.datos.errores, CAMPOS[p]);
      error.textContent = `${e.message} ${claves.map((k) => NOMBRES[k] || "Qué quiere hacer").join(", ")}.`;
      if (claves.length) ir(pasoDeError(claves[0]));
    } else {
      error.textContent = e.message;
    }
  } finally {
    boton.disabled = false;
  }
}

// ---------------------------------------------------------------- avance

function claseLinea(texto, tipo) {
  if (tipo === "programa") return "programa";
  if (tipo === "pregunta" || tipo === "respuesta") return "pregunta-l";
  if (tipo === "aviso" || tipo === "estado") return "aviso";
  const s = texto.trim();
  if (s.startsWith("===")) return "etapa";
  if (s.startsWith("✓")) return "bien";
  if (s.startsWith("✗")) return "mal";
  if (s.startsWith("+")) return "nuevo";
  return "";
}

function conEnlaces(texto) {
  const fragmento = document.createDocumentFragment();
  const partes = texto.split(/(https?:\/\/[^\s»"]+)/);
  for (const [i, parte] of partes.entries()) {
    if (i % 2) {
      const limpio = parte.replace(/[.,;:)]+$/, "");
      fragmento.append(crear("a", { href: limpio, target: "_blank", rel: "noopener", texto: limpio }), parte.slice(limpio.length));
    } else if (parte) {
      fragmento.append(parte);
    }
  }
  return fragmento;
}

function agregarEventos(eventos, registro = $("#registro"), titulos = E.titulos) {
  const alFinal = registro.scrollHeight - registro.scrollTop - registro.clientHeight < 40;
  for (const ev of eventos) {
    const prefijo = ev.tipo === "pregunta" ? "? " : ev.tipo === "respuesta" ? "→ " : "";
    for (const linea of String(ev.texto).split("\n")) {
      const s = linea.trim();
      if (ev.tipo === "linea" && s.startsWith("=== ")) titulos.push(s.slice(4));
      registro.append(crear("div", { clase: claseLinea(linea, ev.tipo) }, conEnlaces(prefijo + linea || " ")));
    }
  }
  if (alFinal) registro.scrollTop = registro.scrollHeight;
}

function etapaDe(titulo) {
  return ETAPAS.findIndex(([, marcas]) => marcas.some((m) => titulo.startsWith(m)));
}

function dibujarEtapas() {
  const lista = $("#etapas");
  lista.textContent = "";
  const ultimo = E.titulos[E.titulos.length - 1] || "";
  const actual = E.estado === "listo" ? ETAPAS.length : Math.max(0, etapaDe(ultimo));
  for (const [i, [titulo]] of ETAPAS.entries()) {
    let clase = i < actual ? "hecha" : i === actual ? "en-curso" : "";
    if (i === actual && ["error", "permiso_vencido", "detenido"].includes(E.estado)) clase = "con-error";
    const li = crear("li", { clase }, titulo);
    if (i === actual && E.estado !== "listo" && ultimo) li.append(crear("span", { clase: "sub", texto: ultimo }));
    lista.append(li);
  }
}

const TEXTO_ESTADO = {
  corriendo: "La instalación sigue sola. Puede dejar esta página abierta; si la cierra, vuelva a abrir el enlace y entre con la misma cuenta para ver cómo va.",
  pregunta: "La instalación espera su respuesta.",
  permiso: "La instalación espera que renueve el permiso de Google (botón de arriba).",
  error: "La instalación se detuvo. El motivo está en la última línea con ✗ del detalle.",
  permiso_vencido: "Venció el permiso de Google. Renuévelo con el botón de arriba y use «Retomar».",
  detenido: "Detuvo la instalación. Lo que ya se creó quedó creado.",
  listo: "Instalación terminada.",
};

function mostrarAvance(a) {
  E.estado = a.estado;
  $("#avance-titulo").textContent = a.estado === "listo" ? `${a.curso} quedó instalado`
    : ACTIVOS.includes(a.estado) ? `Instalando ${a.curso}` : `La instalación de ${a.curso} se detuvo`;
  $("#avance-estado").textContent = TEXTO_ESTADO[a.estado] || "";
  $("#tras-error").hidden = !["error", "permiso_vencido", "detenido"].includes(a.estado);
  $("#detener").hidden = !ACTIVOS.includes(a.estado);
  dibujarEtapas();
  if (a.pregunta && a.pregunta.id !== E.preguntaMostrada) dibujarPregunta(a.pregunta);
  if (!a.pregunta) { $("#pregunta").hidden = true; E.preguntaMostrada = 0; }
  if (a.estado === "listo" && a.resumen && !E.resumen) {
    E.resumen = a.resumen;
    dibujarFinal();
    ir("final");
  }
}

async function sondear() {
  clearTimeout(E.sondeo);
  if (!E.trabajo) return;
  let espera = 1000;
  try {
    const a = await api("GET", `/api/trabajos/${E.trabajo}?desde=${E.desde}`);
    agregarEventos(a.eventos);
    E.desde = a.n;
    E.vence = Date.now() + a.quedan * 1000;
    mostrarPermiso();
    mostrarAvance(a);
    if (!ACTIVOS.includes(a.estado)) return;
    if (a.eventos.length >= 800) espera = 50;  // queda más por leer
  } catch (e) {
    if (e.estado === 401 || e.estado === 404) {
      $("#avance-estado").textContent = e.message;
      E.trabajo = "";
      guardarSesion();
      return;
    }
    espera = 4000;  // sin conexión: se reintenta
    $("#avance-estado").textContent = `${e.message} Reintentando…`;
  }
  E.sondeo = setTimeout(sondear, espera);
}

function lineasRecientes(n, registro = $("#registro")) {
  // Lo último que escribió el instalador, sin la salida de los programas ni las preguntas ya hechas.
  return unirLineas($$(":scope > div", registro).filter((d) => !["programa", "pregunta-l", "aviso"].some((c) => d.classList.contains(c)))
    .slice(-n).map((d) => d.textContent).join("\n").trim());
}

// El instalador corta las notas largas al ancho de una terminal, con la misma
// sangría en cada línea. En la caja de la pregunta el ancho es otro: se unen de
// nuevo para que las corte el navegador. Una línea que empieza con una marca
// (✓, ✗, +, «1.», «===») es otra cosa y no se une.
function unirLineas(texto) {
  const sangria = (s) => s.length - s.trimStart().length;
  const marca = /^([✓✗+•⊘·*>?-]\s|\d+\.\s|===)/;
  const salida = [];
  for (const linea of texto.split("\n")) {
    const antes = salida[salida.length - 1];
    if (antes !== undefined && linea.trim() && antes.trim() && sangria(linea) >= 2 && sangria(linea) === sangria(antes)
        && !/[.:?!]$/.test(antes.trimEnd()) && !marca.test(linea.trim()) && !marca.test(antes.trim())) {
      salida[salida.length - 1] = `${antes.trimEnd()} ${linea.trim()}`;
    } else {
      salida.push(linea);
    }
  }
  return salida.join("\n");
}

// Dónde va la pregunta de la instalación; la de una operación de mantenimiento va en su panel.
const EN_INSTALACION = {
  caja: () => $("#pregunta"), registro: () => $("#registro"), trabajo: () => E.trabajo,
  marcar: (id) => { E.preguntaMostrada = id; }, despues: () => sondear(),
};

function dibujarPregunta(p, d = EN_INSTALACION) {
  d.marcar(p.id);
  const caja = d.caja();
  caja.textContent = "";
  const contexto = lineasRecientes(8, d.registro());
  if (contexto) caja.append(crear("p", { clase: "contexto" }, conEnlaces(contexto)));
  if (p.error && !contexto.includes(p.error)) caja.append(crear("p", { clase: "error" }, conEnlaces(p.error)));
  if (d.antes) d.antes(p, caja);
  let leer = () => "";
  const acciones = crear("div", { clase: "acciones" });
  const enviar = async (texto) => {
    for (const b of $$("button", caja)) b.disabled = true;
    try {
      await api("POST", `/api/trabajos/${d.trabajo()}/respuesta`, { pregunta: p.id, texto });
      caja.hidden = true;
      d.despues();
    } catch (e) {
      caja.append(crear("p", { clase: "error", texto: e.message }));
      for (const b of $$("button", caja)) b.disabled = Boolean(d.bloquear && d.bloquear(p));
    }
  };
  if (p.tipo === "cuestionario") {
    let valor = "";
    caja.append(controlFicha(p.ficha, "", (v) => { valor = v; }, "", "vivo"));
    leer = () => valor;
  } else {
    caja.append(crear("p", { clase: "texto" }, conEnlaces(p.texto)));
    if (p.nota) caja.append(crear("p", { clase: "explica", texto: p.nota }));
    if (p.tipo === "si_no") {
      for (const [texto, valor] of [["Sí", "s"], ["No", "n"]]) {
        const b = crear("button", { type: "button", clase: valor === "n" ? "secundario" : "", texto });
        b.addEventListener("click", () => enviar(valor));
        acciones.append(b);
      }
    } else if ((p.tipo === "texto" && p.opciones && p.opciones.length) || p.tipo === "una" || p.tipo === "varias") {
      const varias = p.tipo === "varias";
      for (const o of p.opciones) {
        const id = `vivo-${p.id}-${o.valor}`;
        const entrada = crear("input", { type: varias ? "checkbox" : "radio", name: `vivo-${p.id}`, id, value: o.valor,
          checked: String(p.defecto) === String(o.valor) });
        caja.append(crear("label", { clase: "opcion", for: id }, entrada, crear("span", { texto: o.titulo }),
          o.detalle ? crear("small", { texto: o.detalle }) : null));
      }
      leer = () => $$(`input[name="vivo-${p.id}"]:checked`, caja).map((x) => x.value).join(",");
    } else if (p.tipo === "texto") {
      const entrada = crear("input", { type: p.secreto ? "password" : "text", value: p.secreto ? "" : (p.defecto || ""),
        autocomplete: "off", spellcheck: "false", "aria-label": p.texto });
      entrada.addEventListener("keydown", (ev) => { if (ev.key === "Enter") enviar(entrada.value); });
      caja.append(entrada);
      leer = () => entrada.value;
    }
  }
  if (p.tipo !== "si_no") {
    const b = crear("button", { type: "button", texto: "Seguir" });
    b.addEventListener("click", () => enviar(leer()));
    acciones.append(b);
  }
  caja.append(acciones);
  if (d.bloquear && d.bloquear(p)) for (const b of $$("button", acciones)) b.disabled = true;
  caja.hidden = false;
  const primero = $("input, button:not(:disabled)", caja);
  if (primero) primero.focus();
}

async function detener() {
  if (!confirm("¿Detener la instalación? Lo que ya se creó queda creado, y «Retomar» sigue desde ahí.")) return;
  try { await api("POST", `/api/trabajos/${E.trabajo}/detener`, {}); } catch (e) { alert(e.message); }
  sondear();
}

async function olvidar() {
  if (!confirm("¿Borrar de este servicio sus claves y esta instalación? Lo que ya se creó en sus cuentas no se modifica. Para seguir después tendrá que escribir las claves de nuevo.")) return;
  try {
    await api("POST", `/api/trabajos/${E.trabajo}/olvidar`, {});
    E.trabajo = "";
    E.estado = "";
    for (const k of SECRETAS) { E.valores[k] = ""; const c = document.getElementById(k); if (c) c.value = ""; }
    guardarSesion();
    $("#avance-estado").textContent = "Se eliminaron. Los recursos ya creados en sus cuentas no se modificaron.";
    $("#tras-error").hidden = true;
    dibujarPasos();
  } catch (e) { alert(e.message); }
}

function dibujarFinal() {
  const r = E.resumen;
  const dl = $("#final-datos");
  dl.textContent = "";
  const sitio = crear("a", { href: r.sitio, target: "_blank", rel: "noopener", texto: r.sitio });
  for (const [nombre, valor] of [["Sitio", sitio], ["Entran", r.entran.join(", ")],
    ["Inician sesión en", r.equipo], ["Motor", r.motor], ["Proyecto de Google Cloud", r.proyecto]]) {
    if (valor) dl.append(crear("dt", { texto: nombre }), crear("dd", {}, valor));
  }
  const pasos = $("#final-pasos");
  pasos.textContent = "";
  for (const p of r.pasos) pasos.append(crear("li", { texto: p }));
  $("#bajar-manual").hidden = !r.manual;
}

async function bajarManual() {
  try {
    const r = await fetch(`/api/trabajos/${E.trabajo}/manual`, { headers: { "X-Sesion": E.sesion } });
    if (!r.ok) throw new Error("No se pudo descargar el manual.");
    const url = URL.createObjectURL(await r.blob());
    const a = crear("a", { href: url, download: E.resumen.manual });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  } catch (e) { alert(e.message); }
}

async function bajarArchivo(ruta, nombre) {
  const r = await fetch(ruta, { headers: { "X-Sesion": E.sesion }, cache: "no-store" });
  if (!r.ok) {
    let mensaje = "No se pudo descargar el archivo.";
    try { mensaje = (await r.json()).error || mensaje; } catch { /* sin cuerpo */ }
    throw new Error(mensaje);
  }
  const url = URL.createObjectURL(await r.blob());
  const a = crear("a", { href: url, download: nombre });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

// ---------------------------------------------------------------- los cursos de la cuenta

async function buscarCursos({ deNuevo = false, proyecto = "" } = {}) {
  const estado = $("#cursos-estado");
  $("#google-cursos").hidden = false;
  estado.className = "explica";
  estado.textContent = proyecto ? `Buscando en ${proyecto}…` : "Buscando sus cursos en sus proyectos de Google Cloud…";
  for (const b of [$("#buscar-en-proyecto"), $("#buscar-de-nuevo")]) b.disabled = true;
  try {
    const r = proyecto ? await api("POST", "/api/cursos", { proyecto })
      : await api("GET", `/api/cursos${deNuevo ? "?de_nuevo=1" : ""}`);
    if (proyecto) {
      // Los de ese proyecto se suman a los que ya se habían encontrado.
      const otros = (E.cursos || []).filter((c) => !r.cursos.some((x) => x.curso === c.curso && x.proyecto === c.proyecto));
      E.cursos = [...otros, ...r.cursos];
    } else {
      E.cursos = r.cursos;
    }
    dibujarCursos(r.aviso);
  } catch (e) {
    estado.className = "explica error";
    estado.textContent = e.message;
  } finally {
    for (const b of [$("#buscar-en-proyecto"), $("#buscar-de-nuevo")]) b.disabled = false;
  }
}

function dibujarCursos(aviso = "") {
  const lista = $("#cursos-lista");
  lista.textContent = "";
  const cursos = E.cursos || [];
  for (const c of cursos) {
    const b = crear("button", { type: "button", texto: "Mantener" });
    b.addEventListener("click", () => abrirCurso(c));
    lista.append(crear("li", {},
      crear("div", {}, crear("strong", { texto: c.curso }), c.nombre ? ` ${c.nombre}` : "",
        crear("small", { texto: [c.sitio, `proyecto ${c.proyecto}`].filter(Boolean).join(" · ") })), b));
  }
  $("#cursos-estado").className = "explica";
  $("#cursos-estado").textContent = (cursos.length
    ? (cursos.length === 1 ? "Encontré un curso instalado." : `Encontré ${cursos.length} cursos instalados.`)
    : "No se encontraron cursos instalados en los proyectos de esta cuenta.") + (aviso ? ` ${aviso}` : "");
}

function abrirCurso(c) {
  if (!E.curso || E.curso.curso !== c.curso || E.curso.proyecto !== c.proyecto) {
    clearTimeout(E.op.sondeo);
    E.op = { trabajo: "", comando: "", desde: 0, estado: "", preguntaMostrada: 0, sondeo: null, respaldo: null,
      bajado: false, textos: { ...c.textos }, filas: [] };
    $("#op-avance").hidden = true;
    $("#op-registro").textContent = "";
    $("#MANT_CORREOS").value = c.entran.join(", ");
    $("#MANT_CORREO").value = c.correo || "";
    for (const id of ["MANT_CLAVE_CORREO", "MANT_OPENAI"]) $(`#${id}`).value = "";
    for (const r of $$('input[name="credencial"]')) r.checked = false;
    for (const caja of $$("[data-cred]")) caja.hidden = true;
  }
  E.curso = c;
  guardarSesion();
  ir("mantener");
}

function dibujarMantener() {
  const c = E.curso;
  if (!c) { ir("google"); return; }
  $("#mantener-titulo").textContent = `Mantener ${c.curso}`;
  const dl = $("#mantener-datos");
  dl.textContent = "";
  const sitio = c.sitio ? crear("a", { href: c.sitio, target: "_blank", rel: "noopener", texto: c.sitio }) : "";
  for (const [nombre, valor] of [["Nombre", c.nombre], ["Sitio", sitio], ["Proyecto de Google Cloud", c.proyecto],
    ["Correo del curso", c.correo], ["Entran", c.entran.join(", ")], ["Instalado o actualizado con", c.version || "(no se sabe)"]]) {
    if (valor) dl.append(crear("dt", { texto: nombre }), crear("dd", {}, valor));
  }
  const version = $("#mantener-version");
  const del_enlace = E.config.version;
  version.hidden = !(del_enlace && c.version && del_enlace !== c.version);
  version.textContent = `Este enlace tiene la versión ${del_enlace}; el curso quedó con la ${c.version}. «Actualizar» lo deja con la del enlace.`;
  api("POST", "/api/validar", { valores: { CURSO: c.curso } })
    .then((r) => { $("#mantener-enlace-token").href = r.enlace_token; }).catch(() => {});
  dibujarCuestionarioMant();
  for (const caja of $$(".op-ayuda")) {
    const op = caja.closest("[data-op]").dataset.op;
    caja.textContent = "";
    for (const s of E.ayudas[`op_${op}`] || []) {
      const cuerpo = crear("div");
      cuerpo.innerHTML = s.html;  // viene de docs/guia_instalacion, convertida y escapada en el servicio
      cuerpo.append(crear("p", {}, crear("a", { href: `/guia#${s.ancla}`, target: "_blank", texto: "Ver en la guía completa" })));
      caja.append(crear("details", { clase: "ayuda-op" }, crear("summary", { texto: `Ayuda: ${s.titulo}` }), cuerpo));
    }
  }
}

async function dibujarCuestionarioMant() {
  try {
    const r = await api("POST", "/api/cuestionario", { textos: E.op.textos });
    E.op.filas = r.filas;
  } catch (e) {
    $("#error-cuestionario-mant").textContent = e.message;
    return;
  }
  const caja = $("#mant-cuestionario");
  caja.textContent = "";
  for (const f of E.op.filas) {
    caja.append(controlFicha(f, E.op.textos[f.clave], (valor) => {
      E.op.textos[f.clave] = valor;
      dibujarCuestionarioMant();
    }, f.error && E.op.textos[f.clave] !== undefined ? f.error : "", "mant"));
  }
}

function pedidoDe(op) {
  const token = $("#MANT_CF").value.trim();
  const cuerpo = { comando: op, curso: E.curso.curso, proyecto: E.curso.proyecto, valores: {}, respuestas: {} };
  const errores = {};
  if (op === "credenciales") {
    const elegida = ($('input[name="credencial"]:checked') || {}).value;
    if (!elegida) errores.credencial = "Elija qué clave cambiar.";
    cuerpo.respuestas.credencial = elegida || "";
    if (elegida === "1") {
      cuerpo.respuestas.CORREO_REMITENTE = $("#MANT_CORREO").value.trim();
      cuerpo.respuestas.CORREO_APP_PASSWORD = $("#MANT_CLAVE_CORREO").value;
    } else if (elegida === "2") {
      cuerpo.respuestas.OPENAI_API_KEY = $("#MANT_OPENAI").value;
    } else if (elegida === "3") {
      if (!token) errores.MANT_CF = "Pegue el token nuevo en este campo.";
      cuerpo.respuestas.CLOUDFLARE_API_TOKEN = token;
    }
  } else if (token) {
    cuerpo.valores.CLOUDFLARE_API_TOKEN = token;
  } else if (CON_CLOUDFLARE.includes(op)) {
    errores.MANT_CF = "Esta operación necesita el token de Cloudflare de la cuenta del curso.";
  }
  if (op === "acceso") cuerpo.respuestas.ACCESO_CORREOS = $("#MANT_CORREOS").value;
  if (op === "cuestionario") cuerpo.textos = E.op.textos;
  return { cuerpo, errores };
}

// Los errores del servicio, por clave, en el campo de la página que la escribe.
const CAMPO_DE = {
  CLOUDFLARE_API_TOKEN: "MANT_CF", ACCESO_CORREOS: "MANT_CORREOS", CORREO_REMITENTE: "MANT_CORREO",
  CORREO_APP_PASSWORD: "MANT_CLAVE_CORREO", OPENAI_API_KEY: "MANT_OPENAI", credencial: "credencial",
};

function mostrarErroresMant(errores) {
  for (const p of $$('[id^="error-MANT_"], #error-credencial, #error-cuestionario-mant')) p.textContent = "";
  for (const [clave, mensaje] of Object.entries(errores)) {
    const p = clave.startsWith("CUESTIONARIO_") ? $("#error-cuestionario-mant")
      : document.getElementById(`error-${CAMPO_DE[clave] || clave}`);
    if (p) p.textContent = p.textContent ? `${p.textContent} ${mensaje}` : mensaje;
    else $("#mantener-error").textContent = mensaje;
  }
}

async function correrOperacion(op) {
  $("#mantener-error").textContent = "";
  if (E.op.trabajo && ACTIVOS.includes(E.op.estado)) {
    $("#mantener-error").textContent = "Hay una operación corriendo. Espere a que termine o deténgala.";
    return;
  }
  if ((E.vence - Date.now()) / 1000 < E.config.minimo_para_empezar) {
    $("#mantener-error").textContent = "Al permiso de Google le queda poco: renuévelo antes (botón de arriba).";
    return;
  }
  const { cuerpo, errores } = pedidoDe(op);
  mostrarErroresMant(errores);
  if (Object.keys(errores).length) return;
  if (op === "desmontar" && !confirm(`¿Preparar el desmontaje de ${E.curso.curso}? Todavía no se elimina nada: primero se prepara el respaldo y después se pide escribir el código del curso.`)) return;
  const boton = $(`[data-correr="${op}"]`);
  boton.disabled = true;
  try {
    const r = await api("POST", "/api/mantener", cuerpo);
    clearTimeout(E.op.sondeo);
    Object.assign(E.op, { trabajo: r.trabajo, comando: op, desde: 0, estado: "corriendo", preguntaMostrada: 0,
      respaldo: null, bajado: false });
    // Lo que no hace falta guardar en la página, se borra apenas se manda.
    for (const id of ["MANT_CLAVE_CORREO", "MANT_OPENAI"]) $(`#${id}`).value = "";
    $("#op-registro").textContent = "";
    $("#op-resultado").textContent = "";
    $("#op-avance").hidden = false;
    guardarSesion();
    sondearOp();
    $("#op-avance").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    if (e.datos && e.datos.errores) mostrarErroresMant(e.datos.errores);
    $("#mantener-error").textContent = e.message;
  } finally {
    boton.disabled = false;
  }
}

const EN_OPERACION = {
  caja: () => $("#op-pregunta"), registro: () => $("#op-registro"), trabajo: () => E.op.trabajo,
  marcar: (id) => { E.op.preguntaMostrada = id; }, despues: () => sondearOp(),
  // Confirmar el desmontaje espera la descarga del respaldo (el servicio también lo exige).
  bloquear: (p) => ["CONFIRMAR", "CONFIRMAR_PROYECTO"].includes(p.clave) && Boolean(E.op.respaldo) && !E.op.bajado,
  antes: (p, caja) => {
    if (["CONFIRMAR", "CONFIRMAR_PROYECTO"].includes(p.clave) && E.op.respaldo && !E.op.bajado) {
      caja.append(crear("p", { clase: "error", texto: "Descargue primero el respaldo (botón de arriba). Después se habilita «Seguir»." }));
    }
  },
};

async function sondearOp() {
  clearTimeout(E.op.sondeo);
  if (!E.op.trabajo) return;
  let espera = 1000;
  try {
    const a = await api("GET", `/api/trabajos/${E.op.trabajo}?desde=${E.op.desde}`);
    agregarEventos(a.eventos, $("#op-registro"), []);
    E.op.desde = a.n;
    E.vence = Date.now() + a.quedan * 1000;
    mostrarPermiso();
    mostrarOp(a);
    if (!ACTIVOS.includes(a.estado)) return;
    if (a.eventos.length >= 800) espera = 50;
  } catch (e) {
    if (e.estado === 401 || e.estado === 404) {
      $("#op-estado").textContent = e.message;
      E.op.trabajo = "";
      guardarSesion();
      return;
    }
    espera = 4000;
    $("#op-estado").textContent = `${e.message} Reintentando…`;
  }
  E.op.sondeo = setTimeout(sondearOp, espera);
}

function mostrarOp(a) {
  const antes = E.op.estado;
  E.op.estado = a.estado;
  E.op.comando = a.comando || E.op.comando;
  const op = E.op.comando;
  $("#op-avance").hidden = false;
  $("#op-titulo").textContent = `${OPERACIONES[op] || "Operación"}: ${a.curso}`;
  const textos = {
    corriendo: "Sigue sola. Puede dejar esta página abierta.", pregunta: "Espera su respuesta.",
    permiso: "Espera que renueve el permiso de Google (botón de arriba).",
    error: "Se detuvo. El motivo está en la última línea con ✗ del detalle. Corrija lo que dice y córrala de nuevo: lo que ya está hecho no se repite.",
    permiso_vencido: "Venció el permiso de Google. Renuévelo y corra la operación de nuevo.",
    detenido: "La detuvo. Lo que alcanzó a hacer quedó hecho.",
    listo: TERMINADA[op] || "Terminada.",
  };
  $("#op-estado").textContent = textos[a.estado] || "";
  $("#op-detener").hidden = !ACTIVOS.includes(a.estado);
  E.op.respaldo = a.respaldo;
  E.op.bajado = Boolean(a.respaldo_bajado);
  $("#op-respaldo").hidden = !a.respaldo;
  if (a.respaldo) $("#op-respaldo-nombre").textContent = a.respaldo;
  // Después de borrar ya no hay nada que confirmar: el respaldo es lo único que queda.
  const borrado = a.estado === "listo" && Boolean((a.resumen || {}).desmontado);
  $("#op-respaldo-pide").textContent = borrado
    ? "El curso ya se eliminó: guarde este archivo, es la única copia."
    : "Descárguelo y guárdelo antes de confirmar: una vez eliminado el curso, es la única copia.";
  if (borrado && E.op.bajado) $("#op-respaldo-estado").textContent = "Descargado.";
  if (a.pregunta && a.pregunta.id !== E.op.preguntaMostrada) dibujarPregunta(a.pregunta, EN_OPERACION);
  if (!a.pregunta) { $("#op-pregunta").hidden = true; E.op.preguntaMostrada = 0; }
  if (ACTIVOS.includes(antes || "corriendo") && !ACTIVOS.includes(a.estado)) terminoOp(a);
}

function terminoOp(a) {
  const caja = $("#op-resultado");
  caja.textContent = "";
  const r = a.resumen || {};
  if (r.filas) {
    const marca = (ok) => ok === true ? "✓" : ok === false ? "✗" : "?";
    const tabla = crear("table", { clase: "estado-curso" });
    for (const f of r.filas) {
      tabla.append(crear("tr", { clase: f.ok === true ? "bien" : f.ok === false ? "mal" : "duda" },
        crear("td", { texto: marca(f.ok) }), crear("td", { texto: f.nombre }), crear("td", {}, conEnlaces(f.detalle || ""))));
    }
    caja.append(crear("div", { clase: "tabla" }, tabla));
    const malos = r.filas.filter((f) => f.ok === false).length;
    caja.append(crear("p", { texto: malos
      ? `${malos === 1 ? "Falta un componente" : `Faltan ${malos} componentes`}. Si el curso quedó a medio instalar, instálelo de nuevo desde este enlace con los mismos datos: se crea lo que falta y no se modifica lo existente.`
      : "Todo en su lugar." }));
  }
  if (a.estado === "listo" && r.comando === "acceso" && r.entran) {
    caja.append(crear("p", { texto: `Entran: ${r.entran.join(", ")}. Quien salió de la lista y tenía la sesión abierta puede seguir entrando hasta que venza su sesión (24 horas).` }));
  }
  if (r.manual) {
    const b = crear("button", { type: "button", clase: "secundario", texto: "Descargar el manual del curso" });
    b.addEventListener("click", () => bajarArchivo(`/api/trabajos/${E.op.trabajo}/manual`, r.manual).catch((e) => alert(e.message)));
    caja.append(crear("div", { clase: "acciones" }, b));
  }
  if (r.desmontado) {
    caja.append(crear("p", { texto: "Si ya no los necesita, elimine manualmente el token de Cloudflare (en Cloudflare, My Profile › API Tokens) y la clave de OpenAI." }));
    E.cursos = (E.cursos || []).filter((c) => !(c.curso === E.curso.curso && c.proyecto === E.curso.proyecto));
  }
  // La configuración guardada pudo cambiar: la lista de cursos se vuelve a pedir.
  if (a.estado === "listo" && !r.desmontado && r.comando !== "estado") {
    api("GET", "/api/cursos").then((x) => {
      E.cursos = x.cursos;
      const nuevo = x.cursos.find((c) => c.curso === E.curso.curso && c.proyecto === E.curso.proyecto);
      if (nuevo) { E.curso = nuevo; E.op.textos = { ...nuevo.textos }; if (E.paso === "mantener") dibujarMantener(); }
    }).catch(() => {});
  }
}

async function bajarRespaldo() {
  const estado = $("#op-respaldo-estado");
  estado.textContent = "Descargando…";
  try {
    await bajarArchivo(`/api/trabajos/${E.op.trabajo}/respaldo`, E.op.respaldo || "respaldo.zip");
    E.op.bajado = true;
    estado.textContent = "Descargado. Revise que el archivo esté en su carpeta de descargas antes de confirmar.";
    E.op.preguntaMostrada = 0;  // la confirmación se dibuja de nuevo, habilitada
    sondearOp();
  } catch (e) { estado.textContent = e.message; }
}

async function borrarRespaldo() {
  if (!confirm("¿Borrar el respaldo de este servicio? Su copia descargada no se modifica.")) return;
  try {
    await api("POST", `/api/trabajos/${E.op.trabajo}/borrar-respaldo`, {});
    $("#op-respaldo").hidden = true;
    E.op.respaldo = null;
  } catch (e) { alert(e.message); }
}

async function detenerOp() {
  if (!confirm("¿Detener la operación? Lo que ya hizo queda hecho.")) return;
  try { await api("POST", `/api/trabajos/${E.op.trabajo}/detener`, {}); } catch (e) { alert(e.message); }
  sondearOp();
}

// ---------------------------------------------------------------- Google

function mostrarPermiso() {
  const barra = $("#permiso");
  if (!E.sesion) { barra.hidden = true; return; }
  const minutos = Math.floor((E.vence - Date.now()) / 60000);
  barra.hidden = false;
  barra.classList.toggle("urgente", minutos < 15);
  $("#permiso-texto").textContent = minutos > 0
    ? `Permiso de Google de ${E.cuenta}: ${minutos === 1 ? "queda 1 minuto" : `quedan ${minutos} minutos`}.`
    : `Venció el permiso de Google de ${E.cuenta}.`;
  if (E.paso === "revisar") mostrarPermisoRevision();
}

function mostrarCuenta() {
  const estado = $("#google-estado");
  if (E.sesion) {
    estado.className = "resultado bien";
    estado.textContent = `✓ Entró como ${E.cuenta}. Si no es la cuenta del curso, vuelva a entrar con la correcta.`;
    $("#entrar").textContent = "Entrar con otra cuenta";
  }
}

function cargarGoogle() {
  if (E.config.prueba || !E.config.client_id) return;
  const s = crear("script", { src: "https://accounts.google.com/gsi/client", async: true });
  s.addEventListener("load", () => {
    E.clienteGoogle = google.accounts.oauth2.initTokenClient({
      client_id: E.config.client_id,
      scope: E.config.alcances,
      callback: (respuesta) => {
        if (respuesta.error) { errorGoogle(respuesta.error_description || respuesta.error); return; }
        const todos = google.accounts.oauth2.hasGrantedAllScopes(respuesta, ...E.config.alcances.split(" "));
        if (!todos) {
          errorGoogle("Google dio el permiso sin la casilla de Google Cloud. Entre de nuevo y déjela marcada.");
          return;
        }
        recibirToken(respuesta.access_token);
      },
      error_callback: (err) => {
        errorGoogle(err && err.type === "popup_closed" ? "Se cerró la ventana de Google antes de terminar. Si Google mostró «Acceso bloqueado», la cuenta no es de las que admite este enlace."
          : "No se pudo abrir la ventana de Google. Revise que el navegador no bloquee las ventanas emergentes de esta página.");
      },
    });
  });
  s.addEventListener("error", () => errorGoogle("No se pudo cargar el inicio de sesión de Google."));
  document.head.append(s);
}

function errorGoogle(mensaje) {
  const estado = $("#google-estado");
  estado.className = "resultado mal";
  estado.textContent = mensaje;
  if (E.renovando) alert(mensaje);
}

async function pedirPermiso(renovar) {
  E.renovando = renovar && Boolean(E.sesion);
  if (E.config.prueba) {
    try {
      const r = await fetch(`/api/prueba/token?minutos=${$("#prueba-minutos").value}`, { cache: "no-store" });
      await recibirToken((await r.json()).token);
    } catch (e) { errorGoogle(e.message); }
    return;
  }
  if (!E.clienteGoogle) { errorGoogle("El inicio de sesión de Google todavía no carga. Pruebe de nuevo en unos segundos."); return; }
  // Debe llamarse dentro del clic: si no, el navegador bloquea la ventana de Google.
  E.clienteGoogle.requestAccessToken(E.renovando ? { prompt: "", hint: E.cuenta, login_hint: E.cuenta } : { prompt: "select_account" });
}

async function recibirToken(token) {
  try {
    if (E.renovando) {
      const r = await api("POST", "/api/sesion/token", { token });
      E.vence = Date.now() + r.quedan * 1000;
    } else {
      const anterior = E.sesion;
      E.sesion = "";
      const r = await api("POST", "/api/sesion", { token });
      if (anterior && E.cuenta && r.cuenta !== E.cuenta) {
        E.trabajo = ""; E.resumen = null; E.cursos = null; E.curso = null; E.op.trabajo = "";
      }
      E.sesion = r.sesion;
      E.cuenta = r.cuenta;
      E.vence = Date.now() + r.quedan * 1000;
      const previo = (r.trabajos || []).filter((t) => (t.comando || "instalar") === "instalar")[0];
      $("#google-retomar").hidden = !previo;
      if (previo) {
        $("#google-retomar-curso").textContent = previo.curso;
        E.trabajoPrevio = previo.id;
      }
      E.alcanzado = Math.max(E.alcanzado, indicePaso("curso"));
    }
    guardarSesion();
    mostrarPermiso();
    mostrarCuenta();
    dibujarPasos();
    if (E.paso === "avance") sondear();
    if (E.paso === "mantener" && E.op.trabajo) sondearOp();
    if (E.paso === "google" && !E.renovando) buscarCursos();
  } catch (e) {
    errorGoogle(e.message);
  } finally {
    E.renovando = false;
  }
}

// ---------------------------------------------------------------- arranque

async function volver() {
  const guardado = leer(localStorage, "enlace-instalacion");
  if (!guardado || !guardado.sesion) return false;
  E.sesion = guardado.sesion;
  try {
    const s = await api("GET", "/api/sesion");
    E.cuenta = s.cuenta;
    E.vence = Date.now() + s.quedan * 1000;
    E.alcanzado = Math.max(E.alcanzado, indicePaso("curso"));
    mostrarCuenta();
  } catch (e) {
    if (e.estado === 401) {
      $("#sesion-perdida").hidden = !guardado.trabajo;
      E.sesion = ""; E.trabajo = ""; guardarSesion();
    }
    return false;
  }
  // Con una instalación y un curso abierto en la misma sesión, vuelve a lo último que miró:
  // si era el curso, su operación (un desmontaje con el respaldo por bajar) no se pierde.
  if (guardado.mant && (!guardado.trabajo || guardado.vista === "mant")) {
    if (await volverAlCurso(guardado.mant)) return true;
  }
  if (!guardado.trabajo) return false;
  try {
    const a = await api("GET", `/api/trabajos/${guardado.trabajo}?desde=0`);
    E.trabajo = guardado.trabajo;
    E.vence = Date.now() + a.quedan * 1000;
    E.alcanzado = indicePaso("avance");
    ir("avance");
    agregarEventos(a.eventos);
    E.desde = a.n;
    mostrarPermiso();
    mostrarAvance(a);
    if (ACTIVOS.includes(a.estado) || a.eventos.length >= 800) sondear();
    return true;
  } catch {
    E.trabajo = "";  // se borró (más de dos horas sin uso): la sesión sigue
    guardarSesion();
    $("#sesion-perdida").hidden = false;
    return false;
  }
}

// Al recargar la página con un curso abierto: el curso y, si la hay, su operación.
async function volverAlCurso(mant) {
  try {
    const r = await api("GET", "/api/cursos");
    E.cursos = r.cursos;
    const c = r.cursos.find((x) => x.curso === mant.curso && x.proyecto === mant.proyecto);
    if (!c) return false;
    abrirCurso(c);
    if (mant.trabajo) {
      E.op.trabajo = mant.trabajo;
      E.op.estado = "";
      guardarSesion();  // abrirCurso la guardó sin la operación
      sondearOp();
    }
    return true;
  } catch {
    return false;
  }
}

async function iniciar() {
  try { E.config = await api("GET", "/api/config"); } catch { /* se usan los valores por defecto */ }
  try { E.ayudas = await api("GET", "/api/ayudas"); } catch { E.ayudas = {}; }
  $("#aviso-prueba").hidden = !E.config.prueba;
  $("#google-prueba").hidden = !E.config.prueba;
  const dominios = E.config.dominios || [];
  $("#google-dominios").hidden = !dominios.length;
  $("#google-dominios-lista").textContent = dominios.map((d) => "@" + d).join(" o ");
  if (E.config.prueba) $("#entrar").textContent = "Entrar con una cuenta de prueba";
  cargarGoogle();

  const formulario = leer(sessionStorage, "enlace-formulario");
  if (formulario) { Object.assign(E.valores, formulario.valores || {}); Object.assign(E.textos, formulario.textos || {}); }
  for (const campo of $$("[data-valor]")) {
    const clave = campo.dataset.valor;
    if (E.valores[clave]) campo.value = E.valores[clave];
    campo.addEventListener("input", () => {
      E.valores[clave] = campo.value;
      if (!SECRETAS.includes(clave)) guardarFormulario();
      if (clave === "CURSO") derivados();
    });
  }
  for (const b of $$("[data-ver]")) {
    b.addEventListener("click", () => {
      const campo = document.getElementById(b.dataset.ver);
      campo.type = campo.type === "password" ? "text" : "password";
      b.textContent = campo.type === "password" ? "Mostrar" : "Ocultar";
    });
  }
  for (const b of $$("[data-ir]")) b.addEventListener("click", () => ir(b.dataset.ir));
  for (const b of $$("[data-siguiente]")) b.addEventListener("click", () => siguiente(b.dataset.siguiente));
  for (const b of $$("[data-comprobar]")) b.addEventListener("click", () => comprobar(b.dataset.comprobar));
  $("#entrar").addEventListener("click", () => pedirPermiso(false));
  $("#permiso-renovar").addEventListener("click", () => pedirPermiso(true));
  $("#instalar").addEventListener("click", () => instalar(false));
  $("#retomar").addEventListener("click", () => instalar(true));
  $("#detener").addEventListener("click", detener);
  $("#olvidar").addEventListener("click", olvidar);
  $("#bajar-manual").addEventListener("click", bajarManual);
  for (const b of $$("[data-correr]")) b.addEventListener("click", () => correrOperacion(b.dataset.correr));
  for (const r of $$('input[name="credencial"]')) {
    r.addEventListener("change", () => { for (const caja of $$("[data-cred]")) caja.hidden = caja.dataset.cred !== r.value; });
  }
  $("#buscar-de-nuevo").addEventListener("click", () => buscarCursos({ deNuevo: true }));
  $("#buscar-en-proyecto").addEventListener("click", () => {
    const p = $("#buscar-proyecto").value.trim().toLowerCase();
    if (p) buscarCursos({ proyecto: p });
  });
  $("#volver-cursos").addEventListener("click", () => ir("google"));
  $("#bajar-respaldo").addEventListener("click", bajarRespaldo);
  $("#borrar-respaldo").addEventListener("click", borrarRespaldo);
  $("#op-detener").addEventListener("click", detenerOp);
  $("#ver-instalacion").addEventListener("click", async () => {
    E.trabajo = E.trabajoPrevio;
    E.desde = 0;
    E.titulos = [];
    $("#registro").textContent = "";
    guardarSesion();
    ir("avance");
    sondear();
  });
  setInterval(mostrarPermiso, 10000);

  if (!(await volver())) {
    if (E.sesion) mostrarPermiso();
    ir("inicio");
  }
}

document.addEventListener("DOMContentLoaded", iniciar);
