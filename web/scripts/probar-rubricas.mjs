// Configuración › Tests › Rúbricas, sin navegador: public/rubrica.js contra
// lo que calcula modulos/tests/rubrica.py con los mismos datos (qué preguntas
// tiene cada instancia, las huellas, qué se acepta al editar) y el resumen de
// probar_rubrica.py. La corre pruebas/web.py, que le pasa lo esperado y lee lo
// que deja en `salida.json` (una rúbrica editada en la página) para revisarla
// con el Python:
//
//   node probar-rubricas.mjs esperado.json salida.json
import fs from "node:fs";

const R = await import(new URL("../public/rubrica.js", import.meta.url));
const { leerCsv } = await import(new URL("../public/csv.js", import.meta.url));

const esperado = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
let fallas = 0;
const check = (nombre, ok, detalle = "") => {
  if (!ok) fallas++;
  console.log(`${ok ? "OK" : "FALLA"}\t${nombre}${ok || !detalle ? "" : ` → ${detalle}`}`);
};
const j = JSON.stringify;
const objetos = (texto) => {
  const { columnas, filas } = leerCsv(texto);
  return filas.map((f) => Object.fromEntries(columnas.map((c, i) => [c, f[i] ?? ""])));
};

// ---------------------------------------------------------------- gemelas de Python
for (const { nombre, texto, instancias, grupos = null } of esperado.preguntas) {
  const tabla = leerCsv(texto);
  for (const { instancia, sale } of instancias) {
    const js = R.preguntasDe(tabla, instancia, grupos);
    check(`${nombre}, instancia ${instancia}: las mismas claves, grupos, preguntas y pautas que preguntas_de`,
      j(js) === j(sale), `${j(js)} ≠ ${j(sale)}`);
  }
}

const base = esperado.criterios_base;
for (const { item, huellas } of esperado.huellas) {
  const js = await R.huellas(item, base);
  check(`huellas de «${item.pregunta.slice(0, 30).replace(/\s+/g, " ")}…»: las de rubrica.huellas`,
    j(js) === j(huellas), `${j(js)} ≠ ${j(huellas)}`);
}
for (const { nombre, criterios, huella } of esperado.huella_criterios) {
  const js = await R.huellaCriterios(criterios);
  check(`huella de los criterios (${nombre}): la de huella_criterios`, js === huella, `${js} ≠ ${huella}`);
}
check("sin criterios, la huella de criterios no cuenta",
  (await R.huellas({ pregunta: "a", pauta: "b" }, null)).criterios === null);
check("un valor escrito como json.dumps(sort_keys=True, ensure_ascii=False)",
  R.jsonComoPython(esperado.json.valor) === esperado.json.texto, `${R.jsonComoPython(esperado.json.valor)} ≠ ${esperado.json.texto}`);

for (const { x, texto } of esperado.decimales) {
  check(`un decimal con signo: ${x} -> ${texto}, como f"{x:+.1f}"`, R.unDecimal(x) === texto, R.unDecimal(x));
}
for (const { nombre, csv, texto } of esperado.resumenes) {
  const js = R.resumenPrueba(objetos(csv)).texto;
  check(`resumen de la prueba (${nombre}): la línea de probar_rubrica.py`, js === texto, `${js} ≠ ${texto}`);
}

const definiciones = Object.fromEntries(base.criterios.map((c) => [c.id, c]));
for (const { nombre, rubrica, valida } of esperado.validar) {
  const p = R.problemasRubrica(rubrica, definiciones);
  check(`al editar, ${nombre}: ${valida ? "se acepta" : "no se guarda"}, como validar_salida`,
    (p.length === 0) === valida, j(p));
}

// ---------------------------------------------------------------- estado, aprobar y editar
const item = { grupos: ["Control", "Tratamiento"], pregunta: "¿Qué es el costo de oportunidad?",
  pauta: "Lo que se deja por la mejor alternativa." };
const ahora = await R.huellas(item, base);
const generada = { estado: "propuesta", grupos: item.grupos, pregunta: item.pregunta, pauta: item.pauta,
  huellas: { ...ahora }, ...esperado.valida };
check("recién generada: propuesta y al día", j(R.estadoDe(generada, ahora)) === j({ estado: "propuesta", cambios: [] }));
check("sin rúbrica", R.estadoDe(undefined, ahora).estado === "sin" && !R.sePuedeAprobar(R.estadoDe(undefined, ahora)));
const otraPauta = await R.huellas({ ...item, pauta: "Otra pauta, más larga." }, base);
const aprobadaVieja = { ...generada, estado: "aprobada" };
let e = R.estadoDe(aprobadaVieja, otraPauta);
check("aprobada y después cambió la pauta: sigue aprobada, marcada desactualizada",
  e.estado === "aprobada" && j(e.cambios) === j(["pauta"]) && R.textoCambios(e.cambios) === "cambió la pauta");
check("una aprobada desactualizada por la pauta se puede aprobar de nuevo", R.sePuedeAprobar(e));
const adoptada = R.aprobada(aprobadaVieja, { ...item, pauta: "Otra pauta, más larga." }, otraPauta);
check("aprobarla toma la pauta de ahora y queda al día, con sus niveles intactos",
  adoptada.pauta === "Otra pauta, más larga." && !R.estadoDe(adoptada, otraPauta).cambios.length
  && j(adoptada.criterios) === j(generada.criterios) && adoptada.estado === "aprobada");
const otrosCriterios = { ...ahora, criterios: "00000000" };
e = R.estadoDe(aprobadaVieja, otrosCriterios);
check("si cambiaron los criterios, solo se genera de nuevo",
  j(e.cambios) === j(["criterios"]) && !R.sePuedeAprobar(e) && R.textoCambios(e.cambios) === "cambiaron los criterios");
check("si no se pudieron leer los criterios, no se marca por ellos",
  !R.estadoDe(aprobadaVieja, { ...ahora, criterios: null }).cambios.length);
check("dos cambios: «cambiaron la pregunta y la pauta»", R.textoCambios(["pregunta", "pauta"]) === "cambiaron la pregunta y la pauta");
check("una aprobada al día no se aprueba de nuevo", !R.sePuedeAprobar(R.estadoDe(aprobadaVieja, ahora)));
check("una editada sigue editada al aprobarla", R.aprobada({ ...generada, estado: "editada" }, item, ahora).estado === "editada");
check("un estado que no se entiende cuenta como propuesta", R.estadoDe({ ...generada, estado: "rara" }, ahora).estado === "propuesta");

const conCondicion = Object.keys(definiciones).filter((id) => R.condicional(definiciones[id]));
const leido = {
  referentes: { nucleo: "  Núcleo editado por el equipo. ", elementos_requeridos: ["alternativa", "", " la mejor "],
    respuesta_canonica: esperado.valida.referentes.respuesta_canonica,
    respuesta_modal_ia: esperado.valida.referentes.respuesta_modal_ia },
  criterios: esperado.valida.criterios.map((c) => R.criterioGuardado(conCondicion.includes(c.id)
    ? { id: c.id, aplica: false, motivo: " La pregunta solo pide definir. " } : { ...c, aplica: true },
  conCondicion.includes(c.id))),
};
const editada = R.conEdicion({ ...generada, modelo: "gpt-x", intentos: 1 }, leido, item, ahora);
check("al guardar queda editada, recortada y sin elementos vacíos, con lo demás como estaba",
  editada.estado === "editada" && editada.referentes.nucleo === "Núcleo editado por el equipo."
  && j(editada.referentes.elementos_requeridos) === j(["alternativa", "la mejor"]) && editada.modelo === "gpt-x"
  && !R.estadoDe(editada, ahora).cambios.length, j(editada.referentes));
check("el criterio que no aplica se guarda sin niveles, con su motivo",
  editada.criterios.filter((c) => c.aplica === false).every((c) => !("niveles" in c) && c.motivo === "La pregunta solo pide definir.")
  && conCondicion.length > 0);
check("la rúbrica editada se acepta", R.problemasRubrica(editada, definiciones).length === 0,
  j(R.problemasRubrica(editada, definiciones)));

const estados = [{ estado: "aprobada", cambios: [] }, { estado: "propuesta", cambios: ["pauta"] }, { estado: "sin", cambios: [] }];
let r = R.resumenInstancia(estados);
check("resumen de una instancia: cuántas en cada estado", r.texto === "3 preguntas · 1 aprobada · 1 propuesta · 1 sin rúbrica · "
  + "1 desactualizada" && !r.lista, r.texto);
r = R.resumenInstancia([{ estado: "aprobada", cambios: [] }, { estado: "editada", cambios: [] }]);
check("con todas aprobadas o editadas, la instancia está lista", r.lista && r.texto === "2 preguntas · 1 aprobada · 1 editada", r.texto);
check("una aprobada desactualizada no la deja lista",
  !R.resumenInstancia([{ estado: "aprobada", cambios: ["pregunta"] }]).lista);
check("sin preguntas no está lista", !R.resumenInstancia([]).lista);

const archivos = ["probar_rubrica_3_20261101-090000.csv", "probar_rubrica_3_20261130-101500.csv",
  "probar_rubrica_13_20261231-235959.csv", "experimento_3_20261231-235959.csv", "probar_rubrica_3_20261115-120000.csv"]
  .map((n) => ({ ruta: `tests_semanales/data/${n}` }));
const u = R.ultimaPrueba(archivos, 3);
check("la última prueba es la más nueva de esa instancia", u?.ruta.endsWith("probar_rubrica_3_20261130-101500.csv")
  && R.textoFechaPrueba(u.fecha) === "30/11 10:15", j(u));
check("sin pruebas de esa instancia, ninguna", R.ultimaPrueba(archivos, 4) === null);

const niveles = R.nivelesDe({ Niveles: "P1 3/4/2/2 · P2 4/–/3/2",
  Racionales: j([{ precision_conceptual: { nivel: 3, racional: "Cita y nivel." } },
    { precision_conceptual: { nivel: 4, racional: "Otra." }, solidez_argumental: { nivel: 3, racional: "Y otra." } }]) });
check("los racionales de una respuesta, por pregunta", niveles.map((p) => `${p.pregunta}:${p.criterios.length}`).join(" ") === "P1:1 P2:2");
check("un CSV con racionales rotos no rompe la tabla", j(R.nivelesDe({ Racionales: "{no" })) === "[]");

// ---------------------------------------------------------------- escribirla a mano
const blanco = R.enBlanco(item, ahora, base);
check("en blanco: los criterios de ahora, sin niveles ni referentes, y al día",
  j(blanco.criterios.map((c) => c.id)) === j(base.criterios.map((c) => c.id))
  && blanco.criterios.every((c) => R.NIVELES.every((n) => c.niveles[n] === ""))
  && !blanco.referentes.nucleo && !R.estadoDe(blanco, ahora).cambios.length && blanco.origen === "a mano");
check("en blanco no se puede guardar: dice qué falta",
  R.problemasRubrica(blanco, definiciones).length === 4 + base.criterios.length, j(R.problemasRubrica(blanco, definiciones)));
const aMano = R.conEdicion(blanco, {
  referentes: { nucleo: "La mejor alternativa a la que se renuncia.", elementos_requeridos: ["alternativa"],
    respuesta_canonica: "Es el valor de la mejor alternativa a la que se renuncia al decidir.",
    respuesta_modal_ia: "Define el concepto, da tres ejemplos genéricos y concluye." },
  criterios: blanco.criterios.map((c) => R.criterioGuardado({ id: c.id, aplica: true,
    niveles: Object.fromEntries(R.NIVELES.map((n) => [n, `Nivel ${n} escrito a mano por el docente.`])) },
  conCondicion.includes(c.id))),
}, item, ahora);
check("escrita a mano y guardada: editada, al día y aceptada",
  aMano.estado === "editada" && !R.estadoDe(aMano, ahora).cambios.length
  && R.problemasRubrica(aMano, definiciones).length === 0, j(R.problemasRubrica(aMano, definiciones)));

// ---------------------------------------------------------------- generar una sola y lo que falta
check("el grupo de una clave: «Tratamiento P2» es de Tratamiento; «P2», de los dos",
  R.grupoDe("Tratamiento P2") === "Tratamiento" && R.grupoDe("Control P1") === "Control" && R.grupoDe("P2") === null);
check("lo que falta, en corto y en orden de pregunta",
  j(R.faltasCortas({ "Tratamiento P2": { estado: "aprobada", cambios: ["pauta"] }, P1: { estado: "sin", cambios: [] },
    "Control P2": { estado: "propuesta", cambios: [] }, P3: { estado: "editada", cambios: [] } }))
  === j(["P1 sin rúbrica", "Control P2 propuesta", "Tratamiento P2 desactualizada"]));
check("con todas aprobadas y al día, no falta nada",
  R.faltasCortas({ P1: { estado: "aprobada", cambios: [] }, P2: { estado: "editada", cambios: [] } }).length === 0);
{
  const csv = "Instancia,Tipo,Numero,Control P1,Control Pauta P1,Control P2,Control Pauta P2\n"
    + `4,Control,4,${item.pregunta},${item.pauta},¿Y el costo hundido?,No cambia la decisión.\n`
    + `5,Control,5,${item.pregunta},${item.pauta},,\n`;
  const archivosInicio = {
    "tests_semanales/criterios.json": JSON.stringify(base),
    "tests_semanales/rubricas/4.json": JSON.stringify({ instancia: 4, rubricas: { P1: { ...generada, estado: "aprobada" } } }),
    "tests_semanales/rubricas/5.json": JSON.stringify({ instancia: 5, rubricas: { P1: aMano } }),
  };
  const faltan = await R.faltasDeInstancias(leerCsv(csv), [4, 5, 9],
    async (ruta) => archivosInicio[ruta] ?? null);
  check("Inicio: la 4 tiene P2 sin rúbrica; la 5, escrita a mano, está lista; la 9 no existe",
    j(faltan) === j([[4, ["P2 sin rúbrica"]]]), j(faltan));
}

// ---------------------------------------------------------------- con la lista de grupos
{
  const tablaGrupos = leerCsv(esperado.preguntas.find((p) => p.grupos)?.texto ?? "Instancia");
  check("sin los grupos del semestre, los prefijos salen de las columnas (G1, G2, G3)",
    j(R.prefijosDe(tablaGrupos)) === j(["G1", "G2", "G3"]), j(R.prefijosDe(tablaGrupos)));
  check("el grupo de una clave: «G3 P1» -> G3, «Tratamiento P2» -> Tratamiento, «P2» -> null",
    R.grupoDe("G3 P1") === "G3" && R.grupoDe("Tratamiento P2") === "Tratamiento" && R.grupoDe("P2") === null);
  const cuatro = esperado.preguntas.find((p) => p.grupos)?.grupos ?? [];
  check("el rótulo de una clave con la lista: la pregunta y los grupos que la reciben",
    R.rotuloClave("G1 P1", { grupos: ["G1", "G2", "G4"] }, cuatro) === "P1 · Azul, Rojo y Gris"
    && R.rotuloClave("P2", { grupos: ["G1"] }, cuatro) === "P2"
    && R.rotuloClave("Control P1", { grupos: ["Control"] }, null) === "Control P1",
    R.rotuloClave("G1 P1", { grupos: ["G1", "G2", "G4"] }, cuatro));
}

fs.writeFileSync(process.argv[3], JSON.stringify({ editada, aMano }), "utf8");
process.exit(fallas ? 1 : 0);
