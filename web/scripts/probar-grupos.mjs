// preguntas.js con la lista de grupos (grupos.js), sin navegador. La corre
// pruebas/grupos.py, que le pasa un preguntas.csv con cuatro grupos y lo que
// recibe cada grupo según modulos/tests/preguntas.py (para_grupo), y después
// lee con el Python el archivo que deja escrito:
//
//   node probar-grupos.mjs esperado.json salida.csv
//
// esperado.json: { texto, conf, recibe: { instancia: { clave: [preguntas] } } }
import fs from "node:fs";

const P = await import(new URL("../public/preguntas.js", import.meta.url));
const G = await import(new URL("../public/grupos.js", import.meta.url));
const W = await import(new URL("../src/grupos.ts", import.meta.url));
const { escribirCsv, leerCsv } = await import(new URL("../public/csv.js", import.meta.url));

const esperado = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const check = (nombre, ok, detalle = "") => {
  console.log(`${ok ? "OK" : "FALLA"}\t${nombre}${ok || !detalle ? "" : ` → ${detalle}`}`);
};
const j = JSON.stringify;
const lleno = (s) => String(s ?? "").trim() !== "";

const grupos = G.gruposDe(esperado.conf);
const datos = P.conGrupos(leerCsv(esperado.texto), grupos);
const recibe = (d, n, clave) => P.leerSemana(d, n).preguntas.map((p) => P.ladoDe(p, clave).texto.trim()).filter(lleno);

// ---------------------------------------------------------------- lo que recibe cada grupo
for (const [n, porGrupo] of Object.entries(esperado.recibe)) {
  for (const [clave, preguntas] of Object.entries(porGrupo)) {
    const js = recibe(datos, Number(n), clave);
    check(`instancia ${n}, ${clave}: las mismas preguntas que para_grupo`, j(js) === j(preguntas), `${j(js)} ≠ ${j(preguntas)}`);
  }
}
const s1 = P.leerSemana(datos, 1);
check("la P1 es distinta solo para Verde (g3); la P2, igual para todos",
  j(s1.preguntas.map((p) => [p.igual, p.propias])) === j([[false, ["g3"]], [true, []]]),
  j(s1.preguntas.map((p) => [p.igual, p.propias])));
check("las versiones de la instancia: Azul, Rojo y Gris juntos; Verde aparte",
  j(P.versionesDeSemana(s1, grupos).map((v) => v.grupos.map((g) => g.nombre)))
  === j([["Azul", "Rojo", "Gris"], ["Verde"]]));
check("el correo de Gris (sin versión propia) trae la pregunta de Azul",
  P.correoDe("{BLOQUE_PREGUNTAS}", s1, "g4").html.includes("¿Común?")
  && !P.correoDe("{BLOQUE_PREGUNTAS}", s1, "g4").html.includes("¿Verde?")
  && P.correoDe("{BLOQUE_PREGUNTAS}", s1, "g3").html.includes("¿Verde?"));
check("los avisos nombran los grupos: la P1 de Verde no tiene pauta",
  P.avisosDePregunta(s1.preguntas[0], 0, false, grupos).some((a) => a.includes("(Verde)") && a.includes("no tiene pauta")),
  j(P.avisosDePregunta(s1.preguntas[0], 0, false, grupos)));
check("buscar en un grupo: «verde» está en la P1 de g3 y no en la de g1",
  j(P.buscarPreguntas(datos, "verde", "g3").find((r) => r.numero === 1)?.coincidencias.map((c) => c.pregunta)) === j([1])
  && !P.buscarPreguntas(datos, "verde", "g1").some((r) => r.numero === 1 && r.coincidencias.length));

// ---------------------------------------------------------------- escribir
check("guardar sin cambios deja el archivo igual, byte a byte",
  escribirCsv(P.escribirSemana(datos, 1, P.leerSemana(datos, 1))) === escribirCsv(datos));

// Gris recibe su versión de la P1: sus columnas se agregan al final.
const conGris = P.leerSemana(datos, 1);
conGris.preguntas[0].g4 = { texto: "¿Gris?", pauta: "Pauta gris" };
conGris.preguntas[0].propias = ["g3", "g4"];
const d2 = P.escribirSemana(datos, 1, conGris);
check("un grupo que recibe su versión por primera vez: sus seis columnas van al final",
  j(d2.columnas.slice(-6)) === j(["G4 P1", "G4 P2", "G4 P3", "G4 Pauta P1", "G4 Pauta P2", "G4 Pauta P3"]), j(d2.columnas));
check("y recibe lo suyo en la P1 y lo del primero en la P2",
  j(recibe(d2, 1, "g4")) === j(["¿Gris?", "¿Segunda?"]), j(recibe(d2, 1, "g4")));
check("las otras instancias no reciben nada en esas columnas",
  d2.filas.filter((f) => f[0] !== "1").every((f) => f.slice(-6).every((c) => c === "")));
check("el cambio, con el nombre del grupo",
  P.cambiosSemana(1, P.leerSemana(datos, 1), conGris, grupos) === "Test 1: cambió la pregunta 1 (enunciado y pauta, Gris)",
  P.cambiosSemana(1, P.leerSemana(datos, 1), conGris, grupos));
fs.writeFileSync(process.argv[3], escribirCsv(d2), "utf8");

// Verde deja de tener su versión: queda con la copia del primero y se lee igual para todos.
const sinVerde = P.leerSemana(datos, 1);
sinVerde.preguntas[0].propias = [];
const d3 = P.escribirSemana(datos, 1, sinVerde);
check("un grupo que ya tenía sus columnas y vuelve a recibir lo del primero: quedan con la copia",
  P.leerSemana(d3, 1).preguntas.every((p) => p.igual) && j(recibe(d3, 1, "g3")) === j(["¿Común?", "¿Segunda?"]));

// Una instancia nueva en un archivo vacío: las columnas de los dos primeros grupos.
const vacio = P.archivoVacio(grupos);
check("un preguntas.csv nuevo con la lista: las columnas de G1 y G2",
  vacio.columnas.includes("G1 P1") && vacio.columnas.includes("G2 Pauta P3") && !vacio.columnas.includes("G3 P1")
  && !vacio.columnas.some((c) => c.startsWith("Control")), j(vacio.columnas));
const [d4, id] = P.agregarInstancia(null, { tipo: "Test" });
check("sin archivo y sin grupos, la cabecera de siempre", d4.columnas.includes("Control P1") && id === 1);
const [d5] = P.agregarInstancia(P.conGrupos(vacio, grupos), { tipo: "Test" });
check("con grupos, la instancia nueva usa sus columnas", d5.columnas.includes("G1 P1") && !d5.columnas.includes("Control P1"));
check("las columnas de antes en un semestre con grupos pasan a ser las de G1 y G2",
  P.columnasFaltantes(P.conGrupos(leerCsv(`${P.CABECERA_NUEVA.join(",")}\n`), grupos)).length === 0
  && P.conGrupos(leerCsv(`${P.CABECERA_NUEVA.join(",")}\n`), grupos).columnas.includes("G2 Pauta P3"));
check("y en un semestre sin la lista quedan como están",
  j(P.conGrupos(leerCsv(`${P.CABECERA_NUEVA.join(",")}\n`), G.LEGADO).columnas) === j(P.CABECERA_NUEVA));
check("la cabecera, igual que cabecera_con_grupos y que el Worker",
  ["Instancia,Control P1,Tratamiento Pauta P2", "G1 P1,Control P1", "Semana, Control P3 ,Otra"].every((t) => {
    const c = t.split(",");
    return j(G.cabeceraConGrupos(c)) === j(W.cabeceraConGrupos(c));
  }));
// El ejemplo de la plantilla (columnas de antes) subido a un semestre con grupos, en los dos formatos.
for (const { nombre, texto, recibe: porInstancia } of esperado.deAntes ?? []) {
  const d = P.conGrupos(leerCsv(texto), grupos);
  check(`el ejemplo de antes (${nombre}) en un semestre con grupos: no le faltan columnas`,
    P.columnasFaltantes(d).length === 0, j(P.columnasFaltantes(d)));
  for (const [n, porGrupo] of Object.entries(porInstancia)) {
    for (const [clave, preguntas] of Object.entries(porGrupo)) {
      const js = recibe(d, Number(n), clave);
      check(`el ejemplo de antes (${nombre}), ${clave}: lo mismo que el Python`, j(js) === j(preguntas),
        `${j(js)} ≠ ${j(preguntas)}`);
    }
  }
  const guardado = leerCsv(escribirCsv(P.escribirSemana(d, 1, P.leerSemana(d, 1))));
  check(`y al guardarlo (${nombre}) queda con las columnas de G1 y G2`,
    guardado.columnas.includes("G2 P1") && !guardado.columnas.some((c) => c.startsWith("Control"))
    && j(recibe(P.conGrupos(guardado, grupos), 1, "g2")) === j(recibe(d, 1, "g2")), j(guardado.columnas));
}
check("sin la lista, los grupos salen de las columnas del archivo",
  j(P.gruposDelArchivo(leerCsv(esperado.texto)).map((g) => g.clave)) === j(["g1", "g2", "g3"]));

// ---------------------------------------------------------------- Parámetros › Grupos
const cuatro = grupos;
const alumnos = [{ Correo: "a@x", Grupo: "g4" }, { Correo: "b@x", Grupo: "Rojo" }, { Correo: "c@x", Grupo: "" }];
const tabla = leerCsv(esperado.texto);
check("se puede quitar Gris (sin preguntas propias) si no tiene alumnos",
  G.problemasCambioGrupos(cuatro, ["Azul", "Rojo", "Verde"], [], tabla).length === 0);
check("no se quita Gris con un alumno en él",
  G.problemasCambioGrupos(cuatro, ["Azul", "Rojo", "Verde"], alumnos, tabla).some((p) => p.includes("«Gris»: 1 alumno")));
check("no se quita Verde: tiene su versión de una pregunta",
  G.problemasCambioGrupos(cuatro, ["Azul", "Rojo"], [], tabla).some((p) => p.includes("«Verde»") && p.includes("versión")));
check("renombrar Azul se puede; renombrar Rojo no, porque alumnos.csv lo escribe con su nombre",
  G.problemasCambioGrupos(cuatro, ["Celeste", "Rojo", "Verde", "Gris"], alumnos, tabla).length === 0
  && G.problemasCambioGrupos(cuatro, ["Azul", "Granate", "Verde", "Gris"], alumnos, tabla)
    .some((p) => p.includes("«Rojo» escrito") && p.includes("g2")));
check("agregar un grupo se puede; uno repetido o llamado g7, no",
  G.problemasCambioGrupos(cuatro, ["Azul", "Rojo", "Verde", "Gris", "Negro"], alumnos, tabla).length === 0
  && G.problemasCambioGrupos(cuatro, ["Azul", "Rojo", "Verde", "Gris", "azul"], alumnos, tabla).length === 1
  && G.problemasCambioGrupos(cuatro, ["Azul", "Rojo", "Verde", "Gris", "g7"], alumnos, tabla).length === 1);

// ---------------------------------------------------------------- el Worker al crear un semestre
const comoJson = (t) => { try { return j(JSON.parse(t)); } catch { return null; } };
for (const { nombre, ruta, texto, python } of esperado.alCrear ?? []) {
  const js = W.conGruposAlCrear(ruta, texto).replace(/^﻿/, "");
  const igual = ruta === "configuracion.json" && comoJson(js) !== null ? comoJson(js) === comoJson(python) : js === python;
  check(`al crear un semestre, igual que con_grupos_al_crear: ${nombre}`, igual, `${j(js)} ≠ ${j(python)}`);
}
