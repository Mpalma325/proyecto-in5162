---
titulo: Verificar el acceso y cuidar la sesión
modulos: siempre
---
## Cómo verificar que el acceso funciona

Después de iniciar sesión confirme lo siguiente:

- La pantalla de inicio carga completa, sin mensajes de error.
- Aparece la barra superior con las opciones Inicio, Resultados y Configuración, además de Tests o Tareas según lo que use el curso.
- Puede cambiar entre las opciones sin que la página quede en blanco.
- Observa el semestre con el que trabajará. Si es su primer ingreso, puede no haber ninguno todavía.
- Aparece la opción «Cerrar sesión» arriba a la derecha.

Si alguno de estos puntos falla, revise la tabla de problemas frecuentes de más abajo. Si el problema continúa, siga los pasos de «Soporte y contacto».

## Cerrar sesión y cuidar su acceso

Al terminar, haga clic en «Cerrar sesión», arriba a la derecha. La sesión dura 24 horas desde que entró, con o sin actividad; no se cierra por inactividad. Cuando vence, al guardar aparece «Tu sesión no tiene acceso o venció. Recarga la página para volver a entrar.». Al recargar se pierde lo que no se había guardado, así que conviene copiar el texto antes. Los envíos y correcciones en curso siguen en la nube aunque cierre la página o apague el equipo.

No deje su sesión abierta en computadores compartidos o públicos. No comparta su correo ni el código: quien ingrese con ellos actuará como usted en la plataforma en todo ámbito. Todas las personas de la lista de acceso pueden hacer lo mismo en la plataforma, y la plataforma anota quién hizo cada cosa.

Si cree que alguien accedió con su correo, hay que sacarlo de la lista de acceso (ver más abajo). Configuración › Registro › Historial y la columna «Quién» de «Últimos trabajos» muestran quién hizo cada cambio y cada envío.

## Problemas frecuentes al ingresar

| Síntoma | Causa probable | Solución |
|---|---|---|
| La página no carga | Conexión a internet inestable o bloqueo del firewall de la institución | Verifique su conexión. Si funciona otra página, pida al área de TI que permita el acceso a las direcciones de «Requisitos» |
| La plataforma indica que el correo no está autorizado | El correo no está en la lista de acceso, o se escribió distinto | Revise que lo escribió bien. Si es correcto, hay que agregarlo a la lista de acceso |
| No llega el código | Mensaje en spam, correo mal escrito o demora del proveedor | Revise spam y correo no deseado, espere unos minutos y solicite el código otra vez |
| Código incorrecto o vencido | Se copió incompleto o pasó su tiempo de vigencia | Solicite uno nuevo y cópielo completo, sin espacios al inicio ni al final |
| «Tu sesión no tiene acceso o venció» | Pasaron 24 horas desde que entró | Copie lo que no haya guardado y recargue la página para iniciar sesión nuevamente |
| La pantalla se ve incompleta o desordenada | Navegador desactualizado o memoria caché antigua | Actualice el navegador, recargue con Ctrl + F5 (Cmd + Mayús + R en Mac) o pruebe con otro navegador |
| La pantalla se ve muy oscura o muy clara | La opción «Tema: sistema» copia la apariencia de su computador | Haga clic en Tema para cambiarla, o cambie la apariencia de su equipo |
| Perdió el acceso a su cuenta de correo | Cambio de cuenta, cuenta bloqueada o contraseña olvidada | Sin ese correo no llega el código: hay que cambiarlo en la lista de acceso |

## Solicitar acceso o cambios de usuario

Pueden entrar los correos de la lista de acceso que se definió al instalar el curso. No hay usuarios con nombre ni roles: la lista guarda solo correos, y todas las personas que entran pueden hacer lo mismo. Para agregar a alguien basta su correo.

La lista no se cambia desde la plataforma. Hoy se modifica con `web/scripts/acceso.mjs`, que reemplaza la lista completa. Quien sale de la lista puede seguir dentro hasta que venza su sesión.
