---
titulo: Preguntas frecuentes
modulos: siempre
---
## Acceso y cuenta

**¿Necesito instalar algo para usar la plataforma?**
No. Basta un navegador actualizado.

**¿Con qué correo puedo ingresar?**
Solo con un correo de la lista de acceso que se definió al instalar el curso. Si usa otra dirección, la plataforma rechazará el acceso.

**No me llega el código, ¿qué hago?**
Revise la carpeta de spam o correo no deseado, confirme que escribió bien su correo y espere unos minutos. Luego solicite el código otra vez. Si sigue sin llegar, vea «Soporte y contacto».

**El código dice que es incorrecto o está vencido.**
Solicite uno nuevo y cópielo completo, sin espacios al inicio ni al final.

**Perdí el acceso a mi cuenta de correo, ¿puedo entrar de todos modos?**
No. El código llega a ese correo. Hay que reemplazar su correo en la lista de acceso, como se explica en «Verificar el acceso y cuidar la sesión».

**¿Puedo entrar desde el celular o la tablet?**
Sí. La plataforma funciona en computador, celular y tablet.

**La sesión se cerró automáticamente, ¿perdí lo que estaba haciendo?**
Lo guardado sigue guardado, y los trabajos en curso siguen en la nube. Una edición sin guardar sigue en pantalla, pero al guardarla aparece «Su sesión venció o no tiene acceso». Copie el texto antes de recargar la página: al recargar, la edición se pierde. Configuración avisa antes de salir de la página con cambios sin guardar.

**¿Puedo compartir mi acceso con un ayudante?**
No. El acceso es personal. Para que un ayudante entre, hay que agregar su correo a la lista de acceso.

**¿Cómo cambio el tema de la pantalla (claro u oscuro)?**
Haga clic en Tema, arriba a la derecha. Cada clic pasa por sistema, claro y oscuro. La opción «sistema» copia la apariencia de su computador.

## Archivos CSV

**¿Qué es un archivo CSV?**
Es un archivo de texto que representa una tabla, con los valores separados por comas o punto y coma. Se abre en Excel y se exporta desde Excel, Google Sheets o LibreOffice.

**La plataforma no carga mi CSV, ¿por qué?**
Las causas más comunes son: el archivo no está en formato CSV (por ejemplo, es un `.xlsx`), falta una columna obligatoria o su encabezado tiene un nombre distinto, con otras mayúsculas o sin tilde. Revise «Preparación de los archivos» y la sección del CSV que está cargando.

**Se ven caracteres raros (por ejemplo, «GonzÃ¡lez»).**
El archivo venía en una codificación distinta de UTF-8 y Windows-1252. Vuelva a guardarlo como «CSV UTF-8», ábralo con el Bloc de notas para comprobar que las tildes y la ñ se vean bien, y súbalo de nuevo.

**¿Puedo cargar un archivo .xlsx directamente?**
No. La plataforma acepta solo archivos `.csv`. Expórtelo antes, como se explica en «Preparación de los archivos».

**¿Qué separador debo usar, coma o punto y coma?**
Cualquiera de los dos: la plataforma lo detecta. En computadores con configuración regional de Chile, Excel suele guardar con punto y coma.

**¿Puedo agregar un estudiante después de cargar el CSV?**
Sí, en la pestaña Alumnos de Configuración, con «+ Agregar fila» y después «Guardar cambios». Recibe lo que se envíe desde ese momento.

**¿Puedo quitar a un estudiante?**
Sí, con la × al final de su fila en la pestaña Alumnos, y después «Guardar cambios». Dejará de recibir correos y de aparecer en Resultados; sus respuestas y notas siguen guardadas.

**Cargué el CSV equivocado, ¿puedo corregirlo?**
Sí. Cargue el correcto con «Reemplazar con un CSV…» y guarde. La versión anterior queda en el Historial. Lo que ya se envió con el archivo equivocado no se puede retirar.

**¿Qué pasa si un estudiante aparece dos veces?**
La plataforma no guarda la lista si un correo se repite: el aviso dice cuál. Elimine el duplicado y guarde de nuevo.

**¿Qué pasa si un estudiante no tiene correo?**
La plataforma no guarda la lista con una fila sin correo. Complete la dirección o quite la fila.

**¿Puedo usar correos personales (Gmail, etc.) además de los institucionales?**
Sí. Tenga presente que los correos a cuentas personales pueden caer en spam con más frecuencia.

## Correos que no llegan

**La plataforma dice «Enviado», pero el estudiante no lo recibió.**
«Enviado» significa que Gmail aceptó el correo, no que haya llegado a la bandeja de entrada. Pídale que revise la carpeta de spam y confirme que usa la dirección registrada.

**Los correos caen en spam, ¿qué hago?**
Pida a los estudiantes que marquen el correo como «no es spam» y que agreguen el remitente a sus contactos.

**¿Qué es un correo rebotado?**
El servidor de destino rechazó el correo, normalmente porque la dirección no existe o está mal escrita. El correo sale como enviado y el rebote llega después al buzón del curso. La plataforma lo busca cuando lee el buzón (al revisar el buzón, al responder dudas y al recolectar Tareas), y si la dirección es de un estudiante, Inicio lo avisa en «Requiere atención». El aviso desaparece al corregir la dirección en la lista de estudiantes.

**¿Qué significa «Fallido»?**
La plataforma no pudo realizar el envío, por ejemplo por un error de conexión o de autenticación con la cuenta de correo. La salida del trabajo muestra el error de cada correo con ✗. Corregida la causa, vuelva a intentarlo.

**Aparece un error de autenticación con el correo remitente.**
La contraseña de aplicación de la cuenta dejó de valer, por ejemplo porque se cambió la contraseña del Gmail. Quien instaló el curso pone una nueva con `python3 instalar.py credenciales`.

**¿Desde qué dirección reciben el correo los estudiantes?**
Desde la cuenta de Gmail del curso, que se fijó al instalarlo. El nombre del remitente que ven se cambia en Configuración › IA › Parámetros.

## Inteligencia artificial

**¿La IA redacta cada correo desde cero?**
No. Los correos con las preguntas de Tests salen de una plantilla, sin IA. La IA escribe la retroalimentación y las respuestas a dudas, a partir de las instrucciones de Prompts y de la respuesta del estudiante.

**¿Por qué dos retroalimentaciones parecidas tienen redacciones distintas?**
La IA genera texto de forma probabilística, por lo que puede haber leves variaciones. La temperatura, en Configuración › IA › Parámetros, controla cuánto varían: más baja, más uniforme.

**La IA escribió algo incoherente o inadecuado.**
Ajuste las instrucciones en Prompts y pruébelas con respuestas ya corregidas antes de usarlas. Si el problema se repite, vea «Soporte y contacto». Si la instancia se revisa antes de enviar, puede editar o descartar esa corrección antes de que salga.

**¿La IA puede inventar preguntas?**
En Tests, no: usa las preguntas que usted escribió. En Tareas, la IA genera la pregunta de cada integrante a partir del informe de su grupo.

**¿Quién es responsable del contenido que genera la IA?**
El docente.

**¿Mis datos y los de los estudiantes se comparten con un proveedor externo?**
Sí. El detalle de qué recibe cada proveedor está en «Privacidad, seguridad y protección de datos».

## Costos y registro

**¿Qué es «Gasto en la API»?**
Es el costo en dólares de usar la inteligencia artificial, en los últimos 7 días, los últimos 30 días y el semestre. Se desglosa por tipo de uso: evaluaciones, dudas de alumnos, resúmenes, pruebas de criterio, rúbricas y tareas.

**¿Quién paga ese costo?**
El gasto se cobra a la cuenta de OpenAI cuya clave se instaló. Recargarla es tarea del profesor a cargo del curso.

**El gasto subió mucho, ¿qué reviso?**
La columna API de «Últimos trabajos» dice cuánto costó cada trabajo, y el desglose de Inicio muestra en qué tipo de uso se concentró. Revise también si la tutoría automática está activada: responde dudas todos los días.

**Un trabajo quedó en «fallido».**
Haga clic en su fila de «Últimos trabajos»: la salida muestra el error. Corregida la causa, pídalo de nuevo. Inicio lo lista en «Requiere atención» hasta que se vuelve a ejecutar.

**¿Dónde veo qué se envió y cuándo?**
En «Últimos trabajos», en Inicio, Tests y Tareas. La salida de cada trabajo lista los correos enviados. Los cambios a los archivos están en Configuración › Registro › Historial.

## Semestres y administración

**¿Puedo ver semestres anteriores?**
Sí. Resultados tiene su propio selector de semestre, que no cambia el activo. También puede activar otro semestre en Configuración, pero eso lo cambia para todo el equipo.

**¿Puedo trabajar con dos cursos a la vez?**
Cada curso tiene su propia instalación, con su sitio, su lista de acceso y su cuenta de correo. El buzón no se comparte entre cursos: las respuestas se mezclarían.

**¿Cómo agrego a un docente o ayudante?**
Hay que agregar su correo a la lista de acceso. Se explica en «Verificar el acceso y cuidar la sesión».

**¿Hay permisos distintos para docentes y ayudantes?**
No. Todas las personas de la lista de acceso pueden hacer lo mismo, y la plataforma registra quién hizo cada cambio y cada envío.
