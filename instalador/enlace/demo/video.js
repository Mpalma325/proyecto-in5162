// El video de demostración del enlace de instalación: instala un curso
// inventado (MKT301), lo mantiene y lo desmonta, con capítulos y subtítulos.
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
// «Sus cursos» lo muestra desde el principio. Dura unos 4 minutos.
async page => {
  const BASE = "http://localhost:8095/";
  // Relativa a la carpeta donde se abrió el navegador con «playwright-cli open».
  const SALIDA = "demo-instalador.webm";
  const sec = (p) => page.locator(`section[data-paso=${p}]`);
  const pausa = (ms) => page.waitForTimeout(ms);
  const escribir = async (loc, texto) => { await loc.click(); await loc.pressSequentially(texto, { delay: 45 }); };
  const ver = async (loc, bloque = "center") => {
    await loc.evaluate((el, b) => el.scrollIntoView({ behavior: "smooth", block: b }), bloque);
    await pausa(900);
  };
  const arriba = async () => { await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })); await pausa(700); };
  const siguiente = async (paso) => { await sec(paso).locator("button[data-siguiente]").click(); await pausa(900); };

  // El subtítulo de abajo: uno a la vez.
  let sub = null;
  const nota = async (texto) => {
    if (sub) await sub.dispose();
    sub = await page.screencast.showOverlay(`
      <div style="position:absolute; left:14px; bottom:14px; width:300px;
        padding:12px 16px; background:rgba(20,24,32,.9); color:#fff; border-radius:12px;
        font:500 16px/1.38 system-ui, 'Segoe UI', sans-serif; box-shadow:0 6px 24px rgba(0,0,0,.25)">
        ${texto}</div>`);
  };
  const capitulo = async (titulo, descripcion, duracion = 2600) => {
    if (sub) { await sub.dispose(); sub = null; }
    await page.screencast.showChapter(titulo, { description: descripcion, duration: duracion });
  };

  // Empieza limpio: sin sesión guardada de corridas anteriores.
  await page.goto(BASE);
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
  await page.goto(BASE);
  await page.getByRole("button", { name: "Empezar" }).waitFor();

  await page.screencast.start({ path: SALIDA, size: { width: 1280, height: 800 }, fps: 30 });
  await page.screencast.showActions({ duration: 650, style: {
    point: "width:18px; height:18px; border-radius:50%; background:rgba(220,40,40,.55)", title: "display:none" } });

  await capitulo("Instalar la plataforma desde un link",
    "Demostración con una nube simulada: las pantallas y los pasos son los de la instalación real, pero no se crea nada. La instalación real tarda entre 20 y 40 minutos.", 6000);

  // ---------------------------------------------------------------- inicio
  await nota("El profesor abre el link. La página explica qué se instala, qué cuentas necesita y qué pasa con sus claves.");
  await pausa(3500);
  await ver(sec("inicio").getByRole("heading", { name: "Qué pasa con sus claves" }), "start");
  await pausa(3500);
  await sec("inicio").getByRole("button", { name: "Empezar" }).click();
  await pausa(800);

  // ---------------------------------------------------------------- Google
  await capitulo("1 · Entrar con Google", "Con la cuenta que va a tener el proyecto de Google Cloud del curso.");
  await nota("Entra con Google. Si esa cuenta ya tiene cursos instalados, la página los encuentra y los muestra aquí.");
  await pausa(1500);
  await page.locator("#entrar").click();
  await page.getByText("Entró como").waitFor();
  await pausa(1200);
  await ver(page.locator("#cursos-estado"));
  await pausa(2500);
  await siguiente("google");

  // ---------------------------------------------------------------- el curso
  await capitulo("2 · El curso", "El código y el nombre. Con eso se nombra todo lo que se crea.");
  await nota("El código del curso va en el asunto de los correos y en el nombre de cada pieza que se crea.");
  await escribir(page.locator("#CURSO"), "MKT301");
  await pausa(400);
  await escribir(page.locator("#NOMBRE_CURSO"), "Marketing Analítico");
  await pausa(1800);
  await siguiente("curso");

  // ---------------------------------------------------------------- el cuestionario
  await capitulo("3 · Qué quiere hacer con la plataforma", "Alternativas cerradas: cada una dice qué hace el sistema si la elige.");
  await nota("Cada alternativa dice lo que hace la plataforma. Lo que no se marca queda oculto en el sitio y se puede prender después.");
  await pausa(2500);
  await page.getByRole("checkbox", { name: /^Tests por correo/ }).check();
  await pausa(900);
  await page.getByRole("checkbox", { name: /^Tareas grupales/ }).check();
  await pausa(900);
  await page.getByRole("checkbox", { name: /^Seguir el avance/ }).check();
  await pausa(1200);
  await nota("Según lo que marca aparecen las preguntas que corresponden: nota, pauta o rúbrica, quién aprueba las correcciones, escala, tutoría.");
  await ver(page.getByRole("group", { name: /llevan nota/ }), "start");
  await pausa(2500);
  await ver(page.getByRole("group", { name: /quién decide cuándo/ }), "start");
  await page.getByRole("radio", { name: /^Apruebo las primeras semanas/ }).check();
  await pausa(2500);
  await ver(page.getByRole("group", { name: /cómo se califica/ }), "start");
  await pausa(2500);
  await ver(page.getByRole("group", { name: /qué hace la tutoría/ }), "start");
  await page.getByRole("radio", { name: /^Responde sola una vez al día/ }).check();
  await pausa(2500);
  await siguiente("cuestionario");

  // ---------------------------------------------------------------- las tres claves
  await capitulo("4 · Tres claves", "El correo del curso, OpenAI y Cloudflare. Cada paso dice dónde se crea la clave y la comprueba.");
  await nota("Cada paso trae el enlace a la página donde se crea la clave. «Comprobar» la prueba antes de seguir.");
  await escribir(page.locator("#CORREO_REMITENTE"), "curso.mkt301@gmail.com");
  await escribir(page.locator("#CORREO_APP_PASSWORD"), "abcd efgh ijkl mnop");
  await sec("correo").locator("button[data-comprobar]").click();
  await sec("correo").getByText("inició sesión").waitFor();
  await pausa(2500);
  await siguiente("correo");

  await escribir(page.locator("#OPENAI_API_KEY"), "sk-proj-demo1234567890abcdef");
  await sec("openai").locator("button[data-comprobar]").click();
  await sec("openai").getByText("tiene saldo").waitFor();
  await pausa(2500);
  await siguiente("openai");

  await nota("Si algo no se entiende, cada paso tiene abajo la sección de la guía que le corresponde.");
  await escribir(page.locator("#CLOUDFLARE_API_TOKEN"), "cf-demo-token-0123456789abcdef");
  await sec("cloudflare").locator("button[data-comprobar]").click();
  await sec("cloudflare").getByText("El token sirve y tiene los permisos").waitFor();
  await pausa(1500);
  const ayuda = page.locator("#ayuda-secciones details").first();
  await ver(ayuda);
  await ayuda.locator("summary").click();
  await pausa(1200);
  await page.mouse.wheel(0, 300);
  await pausa(3000);
  await ayuda.locator("summary").click();
  await arriba();
  await siguiente("cloudflare");

  // ---------------------------------------------------------------- Google Cloud y equipo
  await nota("El proyecto de Google Cloud lo crea la instalación. Después, quién del equipo docente puede entrar al sitio.");
  await pausa(2500);
  await siguiente("proyecto");
  await escribir(page.locator("#ACCESO_CORREOS"), "profesor@ejemplo.cl, ayudante@ejemplo.cl");
  await pausa(1200);
  await siguiente("equipo");

  // ---------------------------------------------------------------- revisar e instalar
  await capitulo("5 · Revisar e instalar", "Un resumen de todo antes de empezar. Las claves se muestran tapadas.");
  await nota("El resumen de lo que se va a instalar. Las claves se ven tapadas.");
  await pausa(2000);
  await page.mouse.wheel(0, 450);
  await pausa(2500);
  await ver(page.locator("#instalar"));
  await page.locator("#instalar").click();

  await nota("Desde aquí sigue sola: Cloudflare, el motor en Google Cloud, el acceso del equipo, el sitio y la plantilla. Aquí va acelerado.");
  await pausa(2000);
  await pausa(4000);
  await page.mouse.wheel(0, 380);  // el detalle de lo que va haciendo, como en una terminal
  await sec("final").waitFor({ state: "visible", timeout: 240000 });
  await pausa(800);

  // ---------------------------------------------------------------- listo
  await capitulo("Listo", "El sitio del curso, quién entra, el motor y el manual del curso para descargar.");
  await nota("Al final: la dirección del sitio, quién entra, el manual del curso y los primeros pasos en el sitio.");
  await pausa(3000);
  await page.mouse.wheel(0, 500);
  await pausa(3500);
  await arriba();

  // ---------------------------------------------------------------- mantener
  await capitulo("6 · Mantener el curso", "Desde el mismo link, sin terminal: revisar, actualizar, cambiar quién entra o una clave, desmontar.");
  await page.locator("nav.pasos").getByText("Cuenta de Google").click();
  await nota("Al volver al link, la página encuentra el curso en el proyecto de Google Cloud.");
  await page.locator("#cursos-lista li", { hasText: "MKT301" }).waitFor({ timeout: 30000 });
  await ver(page.locator("#cursos-lista"));
  await pausa(2200);
  await page.locator("#cursos-lista li", { hasText: "MKT301" }).getByRole("button", { name: "Mantener" }).click();
  await pausa(1500);
  await nota("Para lo que toca Cloudflare se pega el token. El link no lo guarda: lo pide cada vez.");
  await escribir(page.locator("#MANT_CF"), "cf-demo-token-0123456789abcdef");
  await pausa(800);
  await sec("mantener").getByText("Revisar el estado", { exact: true }).click();
  await pausa(700);
  await nota("«Revisar el estado» confirma que cada pieza del curso está en su lugar.");
  await sec("mantener").locator("button[data-correr=estado]").click();
  await page.locator("#op-resultado table").waitFor({ timeout: 60000 });
  await ver(page.locator("#op-resultado table"), "start");
  await pausa(3500);
  await arriba();

  await sec("mantener").getByText("Revisar el estado", { exact: true }).click();
  await sec("mantener").getByText("Cambiar quién entra al sitio", { exact: true }).click();
  await pausa(700);
  await nota("Agregar o quitar a alguien del equipo docente es cambiar la lista y hacer clic.");
  const lista = page.locator("#MANT_CORREOS");
  await ver(lista);
  await lista.click();
  await page.keyboard.press("End");
  await page.keyboard.type(", nueva.ayudante@ejemplo.cl", { delay: 45 });
  await pausa(800);
  await sec("mantener").locator("button[data-correr=acceso]").click();
  await page.waitForFunction(() => /La lista nueva ya rige/.test(document.querySelector("#op-estado").textContent),
    null, { timeout: 120000 });
  await ver(page.locator("#op-avance"), "start");
  await pausa(3500);

  // ---------------------------------------------------------------- desmontar
  await arriba();
  await sec("mantener").getByText("Cambiar quién entra al sitio", { exact: true }).click();
  await sec("mantener").getByText("Desmontar el curso", { exact: true }).click();
  await pausa(700);
  await nota("Al terminar el piloto, el curso se desmonta desde el mismo link. Primero arma un respaldo con los datos.");
  await ver(sec("mantener").locator("button[data-correr=desmontar]"));
  await pausa(1500);
  // El diálogo nativo no sale en el video y detiene la grabación: se acepta solo.
  await page.evaluate(() => { window.confirm = () => true; });
  await sec("mantener").locator("button[data-correr=desmontar]").click();
  await page.locator("#bajar-respaldo").waitFor({ state: "visible", timeout: 60000 });
  await page.locator("#op-avance .contexto").waitFor({ timeout: 60000 });
  await ver(page.locator("#op-respaldo"), "start");
  await nota("No se borra nada hasta descargar el respaldo y escribir el código del curso.");
  await pausa(3000);
  await page.locator("#bajar-respaldo").click();
  await page.getByText("Descargado.").waitFor({ timeout: 30000 });
  await pausa(1200);
  const confirmar = page.locator("#op-pregunta input[type=text], #op-pregunta input:not([type])").first();
  await ver(confirmar);
  await escribir(confirmar, "MKT301");
  await pausa(800);
  await page.locator("#op-pregunta button", { hasText: "Seguir" }).click();
  await page.waitForFunction(() => /desmontado/.test(document.querySelector("#op-estado").textContent), null, { timeout: 120000 });
  await ver(page.locator("#op-avance"), "start");
  await nota("Lo de Cloudflare se borra; el proyecto de Google queda apagado 30 días por si hay que recuperarlo.");
  await pausa(4000);

  await capitulo("Lo que hace el profesor",
    "Crear cuatro cuentas con el correo del curso, pegar tres claves y responder el cuestionario. El resto lo hace el link, y la guía completa está dentro.", 6500);
  await page.screencast.stop();
  return "ok";
}
