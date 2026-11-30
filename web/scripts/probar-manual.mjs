// Prueba ayuda.js (qué secciones del manual se ven según MODULOS) sin
// navegador. La corre pruebas/manual.py, que le pasa valores de MODULOS como
// argumentos y compara la línea VISIBLES de cada uno con lo que elige
// modulos/manual.py.
const { seccionVisible, seccionesVisibles, nombresActivos } = await import(new URL("../public/ayuda.js", import.meta.url));
const { SECCIONES } = await import(new URL("../public/manual.js", import.meta.url));
const m = await import(new URL("../public/modulos.js", import.meta.url));

const casos = [];
const probar = (nombre, ok, detalle = "") => casos.push([Boolean(ok), nombre, detalle]);

const todos = m.leerModulos("");
probar("una sección sin módulos se ve siempre", seccionVisible(m.leerModulos("tareas"), []));
probar("una de un módulo que el sitio no conoce no se ve", !seccionVisible(todos, ["foros"]));
probar("basta un módulo a la vista", seccionVisible(m.leerModulos("tareas"), ["tests", "tareas"]));
probar("lo que trabaja sobre Tests no se ve sin Tests", !seccionVisible(m.leerModulos("tareas,seguimiento"), ["seguimiento"]));
probar("manual.js trae secciones con título, módulos y HTML",
  SECCIONES.length > 0 && SECCIONES.every((s) => s.titulo && Array.isArray(s.modulos) && s.html.startsWith("<")));
probar("los nombres de lo encendido salen de modulos.js",
  nombresActivos(m.leerModulos("tests,criterio")).join(",") === "Tests por correo,Afinar la pauta",
  nombresActivos(m.leerModulos("tests,criterio")).join(","));

for (const [ok, nombre, detalle] of casos) console.log(`${ok ? "OK" : "FALLA"}\t${nombre}${ok || !detalle ? "" : `\t${detalle}`}`);
for (const valor of process.argv.slice(2)) {
  console.log(`VISIBLES\t${valor}\t${seccionesVisibles(m.leerModulos(valor)).map((s) => s.archivo).join(",")}`);
}
process.exit(casos.every(([ok]) => ok) ? 0 : 1);
