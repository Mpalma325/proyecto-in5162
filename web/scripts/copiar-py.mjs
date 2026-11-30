// Copia a public/py/ lo que la página lee del paquete Python:
// - agregaciones.py, para cargarlo en Pyodide. Es la misma lógica que usan los
//   scripts, no una traducción: si alguien cambia una métrica en Python, la
//   página la calcula igual en el próximo despliegue.
// - los criterios base de las rúbricas (modulos/tests/rubrica_base/criterios.json),
//   para saber si una rúbrica quedó desactualizada en un semestre sin criterios propios.
import { mkdirSync, copyFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const aqui = dirname(fileURLToPath(import.meta.url));
const raiz = join(aqui, "..", "..");
const COPIAS = [
  [join(raiz, "modulos", "datos", "agregaciones.py"), "agregaciones.py"],
  [join(raiz, "modulos", "tests", "rubrica_base", "criterios.json"), "criterios.json"],
];
for (const [origen, nombre] of COPIAS) {
  const destino = join(aqui, "..", "public", "py", nombre);
  mkdirSync(dirname(destino), { recursive: true });
  copyFileSync(origen, destino);
  console.log(`${nombre} -> ${destino}`);
}
