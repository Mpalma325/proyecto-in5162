// El video de demostración del enlace de instalación, en el orden en que lo
// vive un profesor: recibe el link, instala un curso inventado (MKT301), vuelve
// días después a mantenerlo y lo desmonta. Lleva solo subtítulos chicos abajo a
// la izquierda: se pensó para mostrarlo mientras alguien lo cuenta.
// Corre contra la nube inventada (instalador/enlace/falso.py): no crea nada.
//
// 1. El servicio, sin el curso de ejemplo y con esperas cortas:
//      python -m instalador.enlace.servicio --falso --sin-ejemplo --pausa 0.6
// 2. Desde la carpeta donde quiere el video (playwright-cli, `npm i -g @playwright/cli`):
//      playwright-cli -s=video open --config=<repo>/instalador/enlace/demo/grabar.json
//      playwright-cli -s=video run-code --filename=<repo>/instalador/enlace/demo/video.js
//    grabar.json desactiva la CSP de la página solo en ese navegador: los
//    subtítulos que dibuja Playwright son estilos en línea y la CSP los bloquea.
//    Playwright usa su propio ffmpeg (`npx playwright install ffmpeg`).
// 3. Para PowerPoint o cualquier reproductor, a MP4:
//      ffmpeg -i demo-instalador.webm -c:v libx264 -crf 22 -pix_fmt yuv420p -movflags +faststart demo.mp4
//
// Cada corrida necesita el servicio recién arrancado: si MKT301 ya existe,
// «Sus cursos» lo muestra desde el principio. Dura unos 3 minutos.
async page => {
  const BASE = "http://localhost:8095/";
  // El link que ve el profesor en el correo; el clic abre el servicio local.
  const LINK = "https://enlace-instalacion-1063137034237.us-central1.run.app";
  // Relativa a la carpeta donde se abrió el navegador con «playwright-cli open».
  const SALIDA = "demo-instalador.webm";
  const sec = (p) => page.locator(`section[data-paso=${p}]`);
  const pausa = (ms) => page.waitForTimeout(ms);
  const escribir = async (loc, texto) => { await loc.click(); await loc.pressSequentially(texto, { delay: 35 }); };
  const ver = async (loc, bloque = "center") => {
    await loc.evaluate((el, b) => el.scrollIntoView({ behavior: "smooth", block: b }), bloque);
    await pausa(800);
  };
  const arriba = async () => { await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await pausa(600); };
  const siguiente = async (paso) => { await sec(paso).locator("button[data-siguiente]").click(); await pausa(700); };
  const entrar = async () => {
    await page.locator("#entrar").click();
    await page.getByText("Entró como").waitFor();
  };

  // El subtítulo de abajo a la izquierda: uno a la vez.
  let sub = null;
  const nota = async (texto) => {
    if (sub) await sub.dispose();
    sub = await page.screencast.showOverlay(`
      <div style="position:absolute; left:14px; bottom:14px; width:300px;
        padding:12px 16px; background:rgba(20,24,32,.9); color:#fff; border-radius:12px;
        font:500 16px/1.38 system-ui, 'Segoe UI', sans-serif; box-shadow:0 6px 24px rgba(0,0,0,.25)">
        ${texto}</div>`);
  };

  // Empieza limpio: sin sesión guardada de corridas anteriores.
  const limpiar = async () => {
    await page.goto(BASE);
    await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
  };
  await limpiar();

  // ---------------------------------------------------------------- el link
  // Un correo cualquiera con el link: así parte la historia.
  await page.setContent(`<!doctype html><html lang="es"><body style="margin:0; background:#eef1f5;
      font:16px/1.5 system-ui, 'Segoe UI', sans-serif; color:#1d2430">
    <div style="max-width:720px; margin:70px auto; background:#fff; border-radius:14px;
        box-shadow:0 8px 30px rgba(0,0,0,.08); padding:28px 36px">
      <div style="color:#5b6575; font-size:14px; border-bottom:1px solid #e3e7ee; padding-bottom:14px; margin-bottom:18px">
        <div><b style="color:#1d2430">Para:</b> profesor.mkt301@ejemplo.cl</div>
        <div><b style="color:#1d2430">Asunto:</b> Instalar la plataforma de tests y tareas en su curso</div>
      </div>
      <p>Hola:</p>
      <p>Para instalar la plataforma en su curso, abra este link y siga los pasos. La guía completa
        está dentro de la misma página.</p>
      <p><a id="link" href="${BASE}" style="color:#1a56db; font-weight:600">${LINK}</a></p>
      <p>Saludos.</p>
    </div></body></html>`);

  await page.screencast.start({ path: SALIDA, size: { width: 1280, height: 800 }, fps: 30 });
  await page.screencast.showActions({ duration: 600, style: {
    point: "width:18px; height:18px; border-radius:50%; background:rgba(220,40,40,.55)", title: "display:none" } });

  await nota("Demostración con una nube simulada: las pantallas son las de la instalación real, pero no se crea nada.");
  await pausa(3200);
  await page.locator("#link").click();
  await sec("inicio").getByRole("button", { name: "Empezar" }).waitFor();

  // ---------------------------------------------------------------- inicio
  await nota("La página explica qué se instala, qué cuentas hacen falta y qué pasa con las claves.");
  await pausa(2600);
  await ver(sec("inicio").getByRole("heading", { name: "Qué pasa con sus claves" }), "start");
  await pausa(2400);
  await sec("inicio").getByRole("button", { name: "Empezar" }).click();
  await pausa(600);

  // ---------------------------------------------------------------- Google
  await nota("Entra con la cuenta de Google del curso. Si ya tuviera cursos instalados, aparecerían aquí.");
  await pausa(1200);
  await entrar();
  await pausa(1800);
  await siguiente("google");

  // ---------------------------------------------------------------- el curso
  await nota("El código del curso va en el asunto de los correos y en el nombre de todo lo que se crea.");
  await escribir(page.locator("#CURSO"), "MKT301");
  await pausa(300);
  await escribir(page.locator("#NOMBRE_CURSO"), "Marketing Analítico");
  await pausa(1200);
  await siguiente("curso");

  // ---------------------------------------------------------------- el cuestionario
  await nota("Cada alternativa dice lo que hace la plataforma. Lo que no se marca queda oculto y se prende después.");
  await pausa(1800);
  await page.getByRole("checkbox", { name: /^Tests por correo/ }).check();
  await pausa(700);
  await page.getByRole("checkbox", { name: /^Tareas grupales/ }).check();
  await pausa(700);
  await page.getByRole("checkbox", { name: /^Seguir el avance/ }).check();
  await pausa(900);
  await nota("Según lo que marca aparecen las preguntas que corresponden: cómo se corrige, quién aprueba, la escala, la tutoría.");
  await ver(page.getByRole("group", { name: /cómo se corrigen/ }), "start");
  await page.getByRole("radio", { name: /^Con rúbrica/ }).check();
  await pausa(1300);
  await nota("Con rúbrica se elige cuántas veces pasa la IA: corregir, revisar la corrección y escribir un comentario enfocado para cada alumno.");
  await ver(page.getByRole("group", { name: /cuántas veces pasa la IA/ }), "start");
  await pausa(1200);
  await page.getByRole("radio", { name: /^Revisada, y además un comentario enfocado/ }).check();
  await pausa(3200);
  await nota("Después: quién aprueba las correcciones antes de que salgan, la escala y la tutoría.");
  await ver(page.getByRole("group", { name: /quién decide cuándo/ }), "start");
  await page.getByRole("radio", { name: /^Apruebo las primeras semanas/ }).check();
  await pausa(1800);
  await ver(page.getByRole("group", { name: /cómo se califica/ }), "start");
  await pausa(1800);
  await ver(page.getByRole("group", { name: /qué hace la tutoría/ }), "start");
  await page.getByRole("radio", { name: /^Responde sola una vez al día/ }).check();
  await pausa(1600);
  await siguiente("cuestionario");

  // ---------------------------------------------------------------- las tres claves
  await nota("Tres claves: el correo, OpenAI y Cloudflare. Cada paso dice dónde se crea la clave y «Comprobar» la prueba.");
  await escribir(page.locator("#CORREO_REMITENTE"), "curso.mkt301@gmail.com");
  await escribir(page.locator("#CORREO_APP_PASSWORD"), "abcd efgh ijkl mnop");
  await sec("correo").locator("button[data-comprobar]").click();
  await sec("correo").getByText("inició sesión").waitFor();
  await pausa(1800);
  await siguiente("correo");

  await escribir(page.locator("#OPENAI_API_KEY"), "sk-proj-demo1234567890abcdef");
  await sec("openai").locator("button[data-comprobar]").click();
  await sec("openai").getByText("tiene saldo").waitFor();
  await pausa(1600);
  await siguiente("openai");

  await escribir(page.locator("#CLOUDFLARE_API_TOKEN"), "cf-demo-token-0123456789abcdef");
  await sec("cloudflare").locator("button[data-comprobar]").click();
  await sec("cloudflare").getByText("El token sirve y tiene los permisos").waitFor();
  await pausa(1200);
  await nota("Si algo no se entiende, cada paso tiene abajo la parte de la guía que le corresponde.");
  const ayuda = page.locator("#ayuda-secciones details").first();
  await ver(ayuda);
  await ayuda.locator("summary").click();
  await pausa(900);
  await page.mouse.wheel(0, 300);
  await pausa(2200);
  await ayuda.locator("summary").click();
  await arriba();
  await siguiente("cloudflare");

  // ---------------------------------------------------------------- Google Cloud y equipo
  await nota("El proyecto de Google Cloud lo crea la instalación. Después, quién del equipo docente entra al sitio.");
  await pausa(1800);
  await siguiente("proyecto");
  await escribir(page.locator("#ACCESO_CORREOS"), "profesor@ejemplo.cl, ayudante@ejemplo.cl");
  await pausa(900);
  await siguiente("equipo");

  // ---------------------------------------------------------------- revisar e instalar
  await nota("Un resumen antes de instalar. Las claves se ven tapadas.");
  await pausa(1500);
  await page.mouse.wheel(0, 450);
  await pausa(1800);
  await ver(page.locator("#instalar"));
  await page.locator("#instalar").click();

  await nota("Desde aquí sigue sola: Cloudflare, el motor en Google Cloud, el acceso del equipo, el sitio y la plantilla. Aquí va acelerado.");
  await pausa(4500);
  await page.mouse.wheel(0, 380);  // el detalle de lo que va haciendo, como en una terminal
  await sec("final").waitFor({ state: "visible", timeout: 240000 });
  await pausa(600);

  // ---------------------------------------------------------------- listo
  await nota("Al final: la dirección del sitio, quién entra, el manual del curso y los primeros pasos en el sitio.");
  await pausa(2400);
  await page.mouse.wheel(0, 500);
  await pausa(2600);

  // ---------------------------------------------------------------- vuelve días después
  // Abre el link de nuevo, como la primera vez: sin nada guardado en el navegador.
  await limpiar();
  await nota("Días después vuelve al mismo link y entra con la misma cuenta: la página encuentra el curso.");
  await sec("inicio").getByRole("button", { name: "Empezar" }).click();
  await pausa(500);
  await entrar();
  await page.locator("#cursos-lista li", { hasText: "MKT301" }).waitFor({ timeout: 30000 });
  await ver(page.locator("#cursos-lista"));
  await pausa(1800);
  await page.locator("#cursos-lista li", { hasText: "MKT301" }).getByRole("button", { name: "Mantener" }).click();
  await pausa(1000);
  await nota("Para lo que toca Cloudflare se pega el token. El link no lo guarda: lo pide cada vez.");
  await escribir(page.locator("#MANT_CF"), "cf-demo-token-0123456789abcdef");
  await pausa(500);
  await sec("mantener").getByText("Revisar el estado", { exact: true }).click();
  await pausa(500);
  await nota("«Revisar el estado» confirma que cada pieza del curso está en su lugar.");
  await sec("mantener").locator("button[data-correr=estado]").click();
  await page.locator("#op-resultado table").waitFor({ timeout: 60000 });
  await ver(page.locator("#op-resultado table"), "start");
  await pausa(2600);
  await arriba();

  await sec("mantener").getByText("Revisar el estado", { exact: true }).click();
  await sec("mantener").getByText("Cambiar quién entra al sitio", { exact: true }).click();
  await pausa(500);
  await nota("Sumar o quitar a alguien del equipo docente es cambiar la lista y hacer clic.");
  const lista = page.locator("#MANT_CORREOS");
  await ver(lista);
  await lista.click();
  await page.keyboard.press("End");
  await page.keyboard.type(", nueva.ayudante@ejemplo.cl", { delay: 35 });
  await pausa(500);
  await sec("mantener").locator("button[data-correr=acceso]").click();
  await page.waitForFunction(() => /La lista nueva ya rige/.test(document.querySelector("#op-estado").textContent),
    null, { timeout: 120000 });
  await ver(page.locator("#op-avance"), "start");
  await pausa(2400);

  // ---------------------------------------------------------------- desmontar
  await arriba();
  await sec("mantener").getByText("Cambiar quién entra al sitio", { exact: true }).click();
  await sec("mantener").getByText("Desmontar el curso", { exact: true }).click();
  await pausa(500);
  await nota("Al terminar el semestre, el curso se desmonta desde el mismo link. Primero arma un respaldo con los datos.");
  await ver(sec("mantener").locator("button[data-correr=desmontar]"));
  await pausa(1200);
  // El diálogo nativo no sale en el video y detiene la grabación: se acepta solo.
  await page.evaluate(() => { window.confirm = () => true; });
  await sec("mantener").locator("button[data-correr=desmontar]").click();
  await page.locator("#bajar-respaldo").waitFor({ state: "visible", timeout: 60000 });
  await page.locator("#op-avance .contexto").waitFor({ timeout: 60000 });
  await ver(page.locator("#op-respaldo"), "start");
  await nota("No se borra nada hasta descargar el respaldo y escribir el código del curso.");
  await pausa(2200);
  await page.locator("#bajar-respaldo").click();
  await page.getByText("Descargado.").waitFor({ timeout: 30000 });
  await pausa(900);
  const confirmar = page.locator("#op-pregunta input[type=text], #op-pregunta input:not([type])").first();
  await ver(confirmar);
  await escribir(confirmar, "MKT301");
  await pausa(600);
  await page.locator("#op-pregunta button", { hasText: "Seguir" }).click();
  await page.waitForFunction(() => /desmontado/.test(document.querySelector("#op-estado").textContent), null, { timeout: 120000 });
  await ver(page.locator("#op-avance"), "start");
  await nota("Lo de Cloudflare se borra; el proyecto de Google queda apagado 30 días por si hay que recuperarlo.");
  await pausa(3200);
  await nota("Lo que hizo el profesor: crear las cuentas del curso, pegar tres claves y responder el cuestionario. El resto lo hizo el link.");
  await pausa(4200);
  await page.screencast.stop();
  return "ok";
}
