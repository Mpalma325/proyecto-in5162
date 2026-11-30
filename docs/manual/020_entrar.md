---
titulo: Entrar al sitio
modulos: siempre
---
<!-- La pantalla del código es de Cloudflare: sus rótulos no están en el repo y no se verificaron. -->

La dirección del sitio la entrega quien instaló el sistema. Tiene la forma `https://<curso>.<cuenta>.workers.dev`.

1. Abre la dirección y escribe tu correo. Tiene que ser uno de los que el administrador dejó en la lista de acceso; con otro, el sitio no deja entrar.
2. Llega un código de un solo uso a ese correo. Lo manda Cloudflare, no la cuenta del curso. Si no aparece, revisa la carpeta de spam.
3. Pega el código. Se abre Inicio.

No hay contraseña fija ni pantalla de términos. Todas las personas de la lista pueden hacer lo mismo en el sitio; el sitio anota quién hizo cada cosa.

## La sesión

La sesión dura 24 horas desde que entras, con o sin actividad. Cuando vence, al guardar aparece «Tu sesión no tiene acceso o venció. Recarga la página para volver a entrar.». Al recargar se pierde lo que no se había guardado, así que conviene copiar el texto antes.

«Cerrar sesión», arriba a la derecha, la termina antes. Los envíos y correcciones en curso siguen en la nube aunque cierres la página o apagues el equipo.

## La barra de arriba

Inicio, las páginas de cada parte encendida (Tests, Tareas), Resultados y Configuración. A la derecha están «Ayuda» (este manual), el tema y «Cerrar sesión». El tema pasa por sistema, claro y oscuro con cada clic; «sistema» sigue la apariencia del computador.

## Navegador

Un navegador de escritorio actualizado. Resultados baja la primera vez un intérprete de Python (Pyodide) y en una conexión lenta tarda. Si la red de la institución filtra sitios, tiene que dejar pasar la dirección del sitio, `<equipo>.cloudflareaccess.com`, `cdn.jsdelivr.net` y `cdnjs.cloudflare.com`. La página se reacomoda en pantallas angostas, pero no se ha probado en un celular.

## Dar acceso a otra persona

Lo hace el administrador, con el correo de esa persona (`python3 instalar.py acceso`). La lista nueva reemplaza a la anterior. Quien sale de la lista puede seguir dentro hasta que venza su sesión.
