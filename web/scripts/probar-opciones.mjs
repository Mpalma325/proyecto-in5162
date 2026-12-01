// Las opciones del semestre (paquete 1 de configurabilidad), sin navegador:
// la página (public/configuracion.js, correccion.js, rubrica.js, preguntas.js)
// y el Worker (src/configuracion.ts) contra lo que calcula el Python con los
// mismos datos. La corre pruebas/configurabilidad.py, que le pasa lo esperado
// y lee lo que deja en `salida.json` (unos criterios editados como los guarda
// la página) para revisarlos con rubrica.py:
//
//   node probar-opciones.mjs esperado.json salida.json
import fs from "node:fs";

const C = await import(new URL("../public/configuracion.js", import.meta.url));
const Co = await import(new URL("../public/correccion.js", import.meta.url));
const R = await import(new URL("../public/rubrica.js", import.meta.url));
const P = await import(new URL("../public/preguntas.js", import.meta.url));
const { leerCsv } = await import(new URL("../public/csv.js", import.meta.url));
const W = await import(new URL("../src/configuracion.ts", import.meta.url));

const esperado = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
let fallas = 0;
const check = (nombre, ok, detalle = "") => {
  if (!ok) fallas++;
  console.log(`${ok ? "OK" : "FALLA"}\t${nombre}${ok || !detalle ? "" : ` → ${detalle}`}`);
};
const j = JSON.stringify;

// ---------------------------------------------------------------- lectura: la gemela de opciones_de
for (const { nombre, datos, valores, problemas } of esperado.opciones) {
  const js = C.opcionesDe(datos);
  check(`opcionesDe ${nombre}: los valores de opciones_de`, j(js.valores) === j(valores), `${j(js.valores)} ≠ ${j(valores)}`);
  check(`opcionesDe ${nombre}: los mismos problemas`, j(js.problemas) === j(problemas), `${j(js.problemas)} ≠ ${j(problemas)}`);
  // El Worker rechaza al guardar justo lo que la lectura no entiende.
  const worker = W.problemasOpciones(JSON.stringify(datos));
  check(`Worker ${nombre}: ${problemas.length ? "lo rechaza" : "lo acepta"}, como opciones_de`,
    (worker.length > 0) === (problemas.length > 0), j(worker));
}
check("leerConfiguracion sin archivo: las opciones de siempre",
  j(C.leerConfiguracion(null).opciones) === j(esperado.por_defecto), j(C.leerConfiguracion(null).opciones));
check("leerConfiguracion de la plantilla: las de siempre, sin problemas",
  j(C.leerConfiguracion(esperado.plantilla).opciones) === j(esperado.por_defecto)
  && C.leerConfiguracion(esperado.plantilla).problemasOpciones.length === 0);
check("Worker: un archivo que no es JSON u objeto no se rechaza por las opciones (como antes)",
  W.problemasOpciones("no es json").length === 0 && W.problemasOpciones("[1, 2]").length === 0
  && W.problemasOpciones("").length === 0);
check("Worker y página: las mismas claves y rangos",
  j(W.OPCIONES) === j(C.OPCIONES) && j(W.PARTES) === j(C.PARTES_CORREO.map((p) => p.id)));

// ---------------------------------------------------------------- guardar
const sinArchivo = C.leerConfiguracion(null);
const creado = C.conOpcion(sinArchivo, { preguntas_por_test: 4 });
check("conOpcion sin archivo: lo crea con lo que regía (automático, la nota en el correo) y la opción",
  j(creado) === j({ revision: "auto", correo_muestra: "nota", preguntas_por_test: 4 }), j(creado));
const conMalo = C.leerConfiguracion(JSON.stringify({ revision: "revisar", tareas_minimo_caracteres: "mucho",
  correo_partes: { titulo: { mostrar: "no" } }, horario: null }));
const limpio = C.conOpcion(conMalo, { limite_respuestas_tutoria: 6 });
check("conOpcion: lo que no se entendía se guarda limpio, lo demás como estaba",
  j(limpio) === j({ revision: "revisar", horario: null, limite_respuestas_tutoria: 6 })
  && W.problemasOpciones(JSON.stringify(limpio)).length === 0, j(limpio));
check("partesParaGuardar: solo lo que no es lo de siempre",
  j(C.partesParaGuardar({ titulo: { mostrar: true, rotulo: "" }, respuesta: { mostrar: false, rotulo: "" },
    retroalimentacion: { mostrar: true, rotulo: "  Comentarios   del  equipo " } }))
  === j({ respuesta: { mostrar: false }, retroalimentacion: { rotulo: "Comentarios del equipo" } }));
check("opcionValida: enteros en su rango", C.opcionValida("preguntas_por_test", 9)
  && !C.opcionValida("preguntas_por_test", 10) && !C.opcionValida("preguntas_por_test", 2.5)
  && C.opcionValida("tareas_atraso_tolerado", "0") && !C.opcionValida("tareas_atraso_tolerado", "-1"));

// ---------------------------------------------------------------- el correo de corrección
for (const { nombre, texto, muestra, partes, html } of esperado.correos) {
  const c = Co.leer(texto);
  const js = Co.armarHtml(c, muestra, undefined, partes);
  check(`armarHtml ${nombre}: el bloque de armar_html`, js === html, `\n${js}\n≠\n${html}`);
}
const ejemplo = Co.correccionDeEjemplo("pauta");
check("la corrección de ejemplo de la vista previa se lee sin problemas, con pauta y con rúbrica",
  ejemplo.nota && !ejemplo.problemas.length && Co.correccionDeEjemplo("rubrica").nota
  && !Co.correccionDeEjemplo("rubrica").problemas.length);

// ---------------------------------------------------------------- preguntas por test
{
  const { texto, casos } = esperado.preguntas;
  const tabla = leerCsv(texto);
  for (const { n, instancia, sale, cuantas } of casos) {
    const js = R.preguntasDe(tabla, instancia, null, n);
    check(`preguntasDe con ${n} por test: las de preguntas_de`, j(js) === j(sale), `${j(js)} ≠ ${j(sale)}`);
    const semana = P.leerSemana(P.conGrupos(tabla, null, n), instancia);
    check(`el editor con ${n} por test lee ${cuantas} preguntas, como leer_archivo`,
      semana.preguntas.length === cuantas, semana.preguntas.length);
  }
  check("sin saber cuántas por test, la página lee hasta la columna más alta (aquí 4)",
    P.leerSemana(tabla, casos[0].instancia).preguntas.length === 4);
  check("la pregunta más alta en uso es la 4, en Control 1",
    P.maxPreguntasUsadas(tabla) === 4 && j(P.instanciasConPregunta(tabla, 4)) === j(["Control 1"]),
    `${P.maxPreguntasUsadas(tabla)} ${j(P.instanciasConPregunta(tabla, 4))}`);
}

// ---------------------------------------------------------------- criterios de las rúbricas
for (const { nombre, datos, problemas } of esperado.criterios) {
  const js = R.validarCriterios(datos);
  check(`validarCriterios ${nombre}: los problemas de validar_criterios`, j(js) === j(problemas), `${j(js)} ≠ ${j(problemas)}`);
}
for (const { nombre, datos, huella } of esperado.huellas_criterios) {
  const js = await R.huellaCriterios(datos);
  check(`huellaCriterios ${nombre}: la de huella_criterios`, js === huella, `${js} ≠ ${huella}`);
}
check("idNuevo: del nombre, sin tildes ni repetir",
  R.idNuevo("Uso de evidencia") === "uso_de_evidencia" && R.idNuevo("Precisión conceptual", ["precision_conceptual"])
  === "precision_conceptual_2" && R.idNuevo("¡¿?!") === "criterio" && R.idNuevo("") === "criterio");

const base = esperado.criterios_base;
const editados = JSON.parse(JSON.stringify(base));
editados.criterios[0].nombre = "Precisión de los conceptos";
editados.criterios.splice(1, 1);
editados.criterios.push({ id: R.idNuevo("Uso de evidencia", editados.criterios.map((c) => c.id)), nombre: "Uso de evidencia",
  descripcion: "Evalúa si la respuesta apoya lo que afirma en datos o resultados del curso.",
  niveles: Object.fromEntries(R.NIVELES.map((k) => [k, `Nivel ${k}: lo que se espera en este nivel de la evidencia.`])),
  condicion: "Aplica si la pregunta pide interpretar un resultado o un dato." });
check("textoCambiosCriterios: qué cambió, para el historial",
  R.textoCambiosCriterios(base, editados) === `agregado Uso de evidencia; quitado ${base.criterios[1].nombre}; `
  + "cambiado Precisión de los conceptos (nombre)", R.textoCambiosCriterios(base, editados));
check("textoCambiosCriterios: sin cambios, vacío; el orden y el largo también cuentan",
  R.textoCambiosCriterios(base, JSON.parse(JSON.stringify(base))) === ""
  && R.textoCambiosCriterios(base, { ...base, criterios: [...base.criterios].reverse() }) === "cambió el orden"
  && R.textoCambiosCriterios(base, { ...base, extension: "lineas" }) === "largo esperado: tres a cinco líneas de texto");
check("validarCriterios acepta los editados", R.validarCriterios(editados).length === 0, j(R.validarCriterios(editados)));

const hBase = await R.huellaCriterios(base);
const hNombre = await R.huellaCriterios({ ...base, criterios: base.criterios.map((c, i) => (i ? c : { ...c, nombre: "Otro" })) });
const hEditados = await R.huellaCriterios(editados);
check("cambiar solo el nombre no cambia la huella; quitar y agregar, sí", hNombre === hBase && hEditados !== hBase);
const guardadas = [
  [3, { P1: { estado: "aprobada", huellas: { criterios: hBase } }, P2: { estado: "propuesta", huellas: { criterios: hBase } } }],
  [1, { P1: { estado: "editada", huellas: { criterios: hEditados } }, P2: { estado: "aprobada", huellas: { criterios: "otra" } } }],
  [5, { P1: { estado: "aprobada", huellas: {} } }],
];
const cambia = R.rubricasQueCambian(guardadas, hBase, hEditados);
check("Ver qué cambia: las que están al día quedan desactualizadas; las de estos criterios vuelven",
  j(cambia.quedanViejas) === j([{ instancia: 3, clave: "P1", estado: "aprobada" }, { instancia: 3, clave: "P2", estado: "propuesta" }])
  && j(cambia.vuelven) === j([{ instancia: 1, clave: "P1", estado: "editada" }]), j(cambia));
check("Ver qué cambia: con la misma huella, nada",
  j(R.rubricasQueCambian(guardadas, hBase, hBase)) === j({ quedanViejas: [], vuelven: [] }));

fs.writeFileSync(process.argv[3], JSON.stringify({ criterios_editados: editados }, null, 2));
process.exit(fallas ? 1 : 0);
