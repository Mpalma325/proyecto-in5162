// El horario por defecto de los Tests (horario.js, configuracion.json): leerlo
// y validarlo, con qué Envío y Cierre parte una instancia nueva, la siguiente
// después de una excepción, el cambio de hora de Chile y «Llenar fechas con el
// horario». La corre pruebas/web.py; cada línea es «OK|FALLA\tnombre».
//
//   node probar-horario.mjs
import fs from "node:fs";

const { leerCsv, escribirCsv } = await import(new URL("../public/csv.js", import.meta.url));
const P = await import(new URL("../public/preguntas.js", import.meta.url));
const H = await import(new URL("../public/horario.js", import.meta.url));
const { leerConfiguracion } = await import(new URL("../public/configuracion.js", import.meta.url));

let fallas = 0;
const check = (nombre, ok, detalle = "") => {
  if (!ok) fallas++;
  console.log(`${ok ? "OK" : "FALLA"}\t${nombre}${ok || !detalle ? "" : ` → ${detalle}`}`);
};
const j = JSON.stringify;
const ms = (iso) => Date.parse(iso);

const VIE_LUN = { envio: { dia: "viernes", hora: "12:00" }, cierre: { dia: "lunes", hora: "10:15" } };
const vacio = leerCsv(fs.readFileSync(new URL("../../semestres/_template/tests_semanales/data/preguntas.csv",
  import.meta.url), "utf8"));
/** Una instancia nueva con ese horario, después de las de `d`: [datos, la instancia leída]. */
const nueva = (d, opciones) => {
  const [datos, id] = P.agregarInstancia(d, opciones);
  return [datos, P.leerSemana(datos, id), id];
};
const conCampos = (d, id, cambios) => P.escribirSemana(d, id, { ...P.leerSemana(d, id), ...cambios });

// ---------------------------------------------------------------- leer y validar
check("sin la clave o con null no hay horario, y no es un error",
  j(H.leerHorario(undefined)) === j({ horario: null, error: "" }) && j(H.leerHorario(null)) === j({ horario: null, error: "" }));
check("un horario bien escrito se lee tal cual", j(H.leerHorario(VIE_LUN).horario) === j(VIE_LUN));
const suelto = H.leerHorario({ envio: { dia: " Miercoles", hora: "9:05" }, cierre: { dia: "SABADO", hora: "23:59" } });
check("días sin tilde o en mayúsculas y horas sin el cero se normalizan",
  j(suelto.horario) === j({ envio: { dia: "miércoles", hora: "09:05" }, cierre: { dia: "sábado", hora: "23:59" } }),
  j(suelto));
const malas = ["24:00", "12:60", "12", "ab:cd", "7:5", "12:00:00", "-1:00"];
const conHora = (hora) => H.leerHorario({ envio: { dia: "viernes", hora }, cierre: VIE_LUN.cierre });
check(`horas que no existen no pasan (${malas.join(", ")})`,
  malas.every((h) => conHora(h).horario === null && conHora(h).error.includes("no es válida")),
  j(malas.map((h) => conHora(h).error)));
check("hora vacía: «Falta la hora de cierre»",
  H.leerHorario({ envio: VIE_LUN.envio, cierre: { dia: "lunes", hora: "" } }).error === "Falta la hora de cierre.");
check("un día que no es de la semana no pasa",
  H.leerHorario({ envio: { dia: "viernesito", hora: "12:00" }, cierre: VIE_LUN.cierre }).error === "Elija el día de envío.");
check("sin cierre, o algo que no es un objeto, no pasa",
  H.leerHorario({ envio: VIE_LUN.envio }).error !== "" && H.leerHorario("viernes").error !== ""
  && H.leerHorario([]).error !== "");
check("00:00 y 23:59 son válidas", H.horaValida("00:00") === "00:00" && H.horaValida("23:59") === "23:59");
check("el selector ofrece de lunes a domingo", j(H.DIAS_EN_ORDEN) === j(["lunes", "martes", "miércoles", "jueves",
  "viernes", "sábado", "domingo"]));

// ---------------------------------------------------------------- configuracion.json
const base = { revision: "auto", correo_muestra: "nada" };
const conf = (extra) => leerConfiguracion(JSON.stringify({ ...base, ...extra }));
const sinClave = conf({});
check("configuracion.json sin la clave: sin horario, y lo demás igual que siempre",
  sinClave.horario === null && sinClave.errorHorario === "" && sinClave.modo === "auto" && sinClave.muestra === "nada");
check("con \"horario\": null, igual que sin la clave", conf({ horario: null }).horario === null
  && conf({ horario: null }).errorHorario === "");
const conHorario = conf({ horario: VIE_LUN });
check("con horario: se lee, y el modo y el correo no cambian", j(conHorario.horario) === j(VIE_LUN)
  && conHorario.modo === "auto" && conHorario.muestra === "nada");
const roto = conf({ horario: { envio: { dia: "viernes", hora: "25:00" } } });
check("un horario que no se entiende queda sin horario y dice por qué, sin tocar lo demás",
  roto.horario === null && roto.errorHorario !== "" && roto.modo === "auto" && roto.muestra === "nada", j(roto));
check("sin archivo, sin horario", leerConfiguracion(null).horario === null);

// ---------------------------------------------------------------- sin horario no cambia nada
const ahoraMie = ms("2026-11-25T15:00:00-03:00"); // miércoles 25/11/2026
const [sinH] = P.agregarInstancia(vacio, { ahora: ahoraMie });
const [conNull] = P.agregarInstancia(vacio, { horario: null, ahora: ahoraMie });
check("sin horario la instancia nueva parte con Envío y Cierre vacíos, como antes",
  escribirCsv(sinH) === escribirCsv(conNull) && P.leerSemana(sinH, 1).envio === "" && P.leerSemana(sinH, 1).cierre === ""
  && P.leerSemana(sinH, 1).fecha === "");
check("sin horario, «Llenar fechas» no toca nada", P.llenarConHorario(sinH, null)[1].length === 0
  && P.llenarConHorario(sinH, null)[0] === sinH);

// ---------------------------------------------------------------- la primera instancia
let [d1, s1, id1] = nueva(vacio, { horario: VIE_LUN, ahora: ahoraMie });
check("la primera sale el próximo viernes a las 12:00, en borrador",
  s1.envio === "2026-11-27T12:00:00-03:00" && s1.estado === "borrador", j(s1));
check("y cierra el lunes siguiente a las 10:15 (de viernes a lunes)", s1.cierre === "2026-11-30T10:15:00-03:00", s1.cierre);
check("la fecha de entrega que lee el alumno sale del cierre", s1.fecha === "lunes 30/11/2026, 10:15", s1.fecha);
check("lo escrito se vuelve a leer igual", P.leerSemana(leerCsv(escribirCsv(d1)), id1).envio === s1.envio);
const vieJusto = nueva(vacio, { horario: VIE_LUN, ahora: ms("2026-11-27T12:00:00-03:00") })[1];
const vieAntes = nueva(vacio, { horario: VIE_LUN, ahora: ms("2026-11-27T11:59:00-03:00") })[1];
check("creada el viernes a las 12:00 en punto, sale el viernes siguiente; a las 11:59, ese mismo día",
  vieJusto.envio === "2026-12-04T12:00:00-03:00" && vieAntes.envio === "2026-11-27T12:00:00-03:00",
  `${vieJusto.envio} ${vieAntes.envio}`);
const s1Sab = nueva(vacio, { horario: VIE_LUN, ahora: ms("2026-11-28T09:00:00-03:00") })[1];
check("la primera nunca parte en el pasado: creada el sábado, sale el viernes siguiente",
  s1Sab.envio === "2026-12-04T12:00:00-03:00" && s1Sab.cierre === "2026-12-07T10:15:00-03:00", j(s1Sab));
check("un borrador con fechas no programa nada: confirmarlo pide esos dos trabajos, nada más",
  j(P.trabajosAlConfirmar(s1)) === j([["tests.enviar", { instancia: id1, prueba: false, a_las: s1.envio }],
    ["tests.evaluar", { instancia: id1, prueba: false, a_las: s1.cierre }]])
  && P.problemasAlConfirmar({ ...s1, preguntas: [{}] }, { ahora: ahoraMie }).length === 0);

// ---------------------------------------------------------------- la siguiente
let [d2, s2] = nueva(d1, { horario: VIE_LUN, ahora: ahoraMie });
check("la siguiente sale el viernes de la semana después y cierra el lunes que le sigue",
  s2.envio === "2026-12-04T12:00:00-03:00" && s2.cierre === "2026-12-07T10:15:00-03:00", j(s2));

// La primera se mueve a mano: solo cambia ella, y la siguiente sigue la regla.
const movidas = [
  ["al jueves anterior", "2026-11-26T18:00:00-03:00", "2026-12-04T12:00:00-03:00"],
  ["al sábado", "2026-11-28T10:00:00-03:00", "2026-12-04T12:00:00-03:00"],
  ["al lunes siguiente (a 3 días de su viernes)", "2026-11-30T10:00:00-03:00", "2026-12-04T12:00:00-03:00"],
  ["al miércoles anterior", "2026-11-25T08:00:00-03:00", "2026-12-04T12:00:00-03:00"],
];
for (const [como, envio, espera] of movidas) {
  const movida = conCampos(d1, id1, { envio });
  const [, siguiente] = nueva(movida, { horario: VIE_LUN, ahora: ahoraMie });
  check(`la anterior movida ${como}: la siguiente sigue en su viernes normal`,
    siguiente.envio === espera && siguiente.cierre === "2026-12-07T10:15:00-03:00"
    && P.leerSemana(movida, id1).envio === envio, `${siguiente.envio} ${siguiente.cierre}`);
}
const lejos = nueva(conCampos(d1, id1, { envio: "2026-12-01T09:00:00-03:00" }), { horario: VIE_LUN, ahora: ahoraMie })[1];
check("movida más de media semana (al martes siguiente) cuenta como la semana de su viernes más cercano",
  lejos.envio === "2026-12-11T12:00:00-03:00", lejos.envio);
const conCierreMovido = nueva(conCampos(d1, id1, { cierre: "2026-12-01T23:59:00-03:00" }),
  { horario: VIE_LUN, ahora: ahoraMie })[1];
check("mover el cierre de la anterior no cambia las fechas de la siguiente",
  conCierreMovido.envio === s2.envio && conCierreMovido.cierre === s2.cierre, j(conCierreMovido));
const sinEnvio = nueva(conCampos(d1, id1, { envio: "" }), { horario: VIE_LUN, ahora: ahoraMie })[1];
check("si la anterior no tiene envío, la próxima a partir de hoy", sinEnvio.envio === "2026-11-27T12:00:00-03:00",
  sinEnvio.envio);
const horarioNuevo = nueva(d1, { horario: { envio: { dia: "martes", hora: "09:00" }, cierre: { dia: "jueves",
  hora: "18:00" } }, ahora: ahoraMie })[1];
check("si el horario cambió, la siguiente toma el del nuevo más cercano a la anterior",
  horarioNuevo.envio === "2026-12-01T09:00:00-03:00" && horarioNuevo.cierre === "2026-12-03T18:00:00-03:00",
  j(horarioNuevo));

// ---------------------------------------------------------------- si la que sigue ya cerró
const vieja = conCampos(d1, id1, { envio: "2026-10-02T12:00:00-03:00", cierre: "2026-10-05T10:15:00-03:00" });
const enCurso = nueva(vieja, { horario: VIE_LUN, ahora: ms("2026-11-28T10:00:00-03:00") })[1];
check("con la anterior de hace semanas, la que todavía no cierra: la del viernes 27/11, que cierra el lunes",
  enCurso.envio === "2026-11-27T12:00:00-03:00" && enCurso.cierre === "2026-11-30T10:15:00-03:00", j(enCurso));
const cerrada = nueva(vieja, { horario: VIE_LUN, ahora: ms("2026-11-30T10:15:00-03:00") })[1];
const casi = nueva(vieja, { horario: VIE_LUN, ahora: ms("2026-11-30T10:14:00-03:00") })[1];
check("a la hora del cierre esa ya cerró y toca la siguiente; un minuto antes, todavía no",
  cerrada.envio === "2026-12-04T12:00:00-03:00" && casi.envio === "2026-11-27T12:00:00-03:00",
  `${cerrada.envio} ${casi.envio}`);

// ---------------------------------------------------------------- cuándo cierra
const cierreDe = (horario, envio) => P.cierreConHorario(horario, envio);
check("cierre el mismo día que el envío, más tarde: ese mismo día",
  cierreDe({ envio: { dia: "lunes", hora: "09:00" }, cierre: { dia: "lunes", hora: "18:00" } },
    "2026-11-23T09:00:00-03:00") === "2026-11-23T18:00:00-03:00");
check("cierre el mismo día, más temprano: ese día de la semana siguiente",
  cierreDe({ envio: { dia: "viernes", hora: "12:00" }, cierre: { dia: "viernes", hora: "11:00" } },
    "2026-11-27T12:00:00-03:00") === "2026-12-04T11:00:00-03:00");
check("cierre con el mismo día y hora del envío: una semana después",
  cierreDe({ envio: { dia: "lunes", hora: "10:00" }, cierre: { dia: "lunes", hora: "10:00" } },
    "2026-11-23T10:00:00-03:00") === "2026-11-30T10:00:00-03:00");
check("de un envío fuera del horario (jueves), el lunes que le sigue",
  cierreDe(VIE_LUN, "2026-11-26T18:00:00-03:00") === "2026-11-30T10:15:00-03:00");

// ---------------------------------------------------------------- el cambio de hora en Chile
// Septiembre 2026: el domingo 6 a las 0:00 pasa a la 1:00 (de -04:00 a -03:00).
const sep = nueva(vacio, { horario: VIE_LUN, ahora: ms("2026-09-03T10:00:00-04:00") });
check("septiembre: sale el viernes 4 a las 12:00 de invierno y cierra el lunes 7 a las 10:15 de verano",
  sep[1].envio === "2026-09-04T12:00:00-04:00" && sep[1].cierre === "2026-09-07T10:15:00-03:00", j(sep[1]));
check("y el alumno lee las 10:15, no las 9:15 ni las 11:15", P.textoFecha(sep[1].cierre) === "lunes 07/09/2026, 10:15");
const sep2 = nueva(sep[0], { horario: VIE_LUN, ahora: ms("2026-09-03T10:00:00-04:00") })[1];
check("septiembre: la siguiente sigue a las 12:00 (ahora -03:00), aunque pasaron 7 días menos una hora",
  sep2.envio === "2026-09-11T12:00:00-03:00" && ms(sep2.envio) - ms(sep[1].envio) === 7 * 864e5 - 3_600_000, sep2.envio);
// Abril 2027: el domingo 4 a las 0:00 vuelve a las 23:00 del sábado (de -03:00 a -04:00).
const abr = nueva(vacio, { horario: VIE_LUN, ahora: ms("2027-04-01T10:00:00-03:00") });
check("abril: sale el viernes 2 a las 12:00 de verano y cierra el lunes 5 a las 10:15 de invierno",
  abr[1].envio === "2027-04-02T12:00:00-03:00" && abr[1].cierre === "2027-04-05T10:15:00-04:00", j(abr[1]));
const abr2 = nueva(abr[0], { horario: VIE_LUN, ahora: ms("2027-04-01T10:00:00-03:00") })[1];
check("abril: la siguiente sigue a las 12:00 (ahora -04:00), con 7 días más una hora",
  abr2.envio === "2027-04-09T12:00:00-04:00" && ms(abr2.envio) - ms(abr[1].envio) === 7 * 864e5 + 3_600_000, abr2.envio);
check("abril 2026 también: del viernes 3 al viernes 10, a las 12:00",
  nueva(nueva(vacio, { horario: VIE_LUN, ahora: ms("2026-04-01T10:00:00-03:00") })[0], { horario: VIE_LUN,
    ahora: ms("2026-04-01T10:00:00-03:00") })[1].envio === "2026-04-10T12:00:00-04:00");
const madrugada = nueva(vacio, { horario: { envio: { dia: "domingo", hora: "00:30" }, cierre: { dia: "martes",
  hora: "10:00" } }, ahora: ms("2026-09-01T10:00:00-04:00") })[1];
check("las 0:30 del domingo del cambio de septiembre no existen: sale a la 1:30",
  madrugada.envio === "2026-09-06T01:30:00-03:00" && P.localSantiago(madrugada.envio) === "2026-09-06T01:30",
  madrugada.envio);

// ---------------------------------------------------------------- «Llenar fechas con el horario»
let t = vacio;
for (const tipo of ["Control", "Control", "Control", "Control", "Control"]) t = P.agregarInstancia(t, { tipo })[0];
t = conCampos(t, 1, { estado: "confirmada", envio: "2026-11-20T12:00:00-03:00", cierre: "2026-11-23T10:15:00-03:00",
  tema: "Logit" });
t = conCampos(t, 3, { envio: "2026-12-03T09:00:00-03:00" });
t = conCampos(t, 4, { envio: "2026-12-11T12:00:00-03:00", cierre: "2026-12-15T10:15:00-03:00" });
check("faltan fechas en los borradores 2, 3 y 5", j(P.sinFechas(t).map((s) => s.numero)) === j([2, 3, 5]),
  j(P.sinFechas(t).map((s) => s.numero)));
const [llenos, llenadas] = P.llenarConHorario(t, VIE_LUN, { ahora: ahoraMie });
const v = (n) => P.leerSemana(llenos, n);
check("dice cuáles llenó", j(llenadas) === j(["Control 2", "Control 3", "Control 5"]), j(llenadas));
check("al borrador vacío le pone las del viernes después de la anterior",
  v(2).envio === "2026-11-27T12:00:00-03:00" && v(2).cierre === "2026-11-30T10:15:00-03:00"
  && v(2).fecha === "lunes 30/11/2026, 10:15", j(v(2)));
check("al que tiene envío (jueves) le pone solo el cierre que le sigue",
  v(3).envio === "2026-12-03T09:00:00-03:00" && v(3).cierre === "2026-12-07T10:15:00-03:00", j(v(3)));
check("el que ya tenía las dos fechas no se toca", j(v(4)) === j(P.leerSemana(t, 4)));
check("el último sigue al envío de la anterior; que ella cierre un martes no le cambia nada",
  v(5).envio === "2026-12-18T12:00:00-03:00" && v(5).cierre === "2026-12-21T10:15:00-03:00", j(v(5)));
check("la confirmada no se toca", j(v(1)) === j(P.leerSemana(t, 1)));
const fechas = ["Envio", "Cierre", "Fecha de Entrega"].map((c) => t.columnas.indexOf(c));
check("en el archivo solo cambian Envio, Cierre y Fecha de Entrega",
  j(llenos.columnas) === j(t.columnas) && llenos.filas.every((f, i) => f.every((x, k) => fechas.includes(k)
    || x === t.filas[i][k])));
check("después no falta nada, y llenar otra vez no cambia nada",
  P.sinFechas(llenos).length === 0 && P.llenarConHorario(llenos, VIE_LUN, { ahora: ahoraMie })[1].length === 0);
const legado = leerCsv("Semana,Tema,Fecha de Entrega\n1,Logit,\n");
check("un preguntas.csv del formato antiguo no se toca", P.llenarConHorario(legado, VIE_LUN)[0] === legado
  && P.sinFechas(legado).length === 0);

// ---------------------------------------------------------------- textos
check("el horario dicho en una frase", H.textoHorario(VIE_LUN) === "sale el viernes a las 12:00 y cierra el lunes a las 10:15");
check("dos horarios iguales se reconocen, null incluido", H.mismoHorario(VIE_LUN, H.leerHorario(VIE_LUN).horario)
  && H.mismoHorario(null, undefined) && !H.mismoHorario(VIE_LUN, null));

process.exit(fallas ? 1 : 0);
