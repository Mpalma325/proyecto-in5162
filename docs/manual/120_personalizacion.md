---
titulo: Personalización de correos
modulos: tests
---
Los textos de los correos vienen por defecto y se pueden editar. Al crear un semestre se copian de la plantilla del curso, y cada semestre tiene los suyos en Configuración › IA › Prompts. Cada cambio queda en el Historial con la versión anterior.

En una plantilla de correo, las palabras entre llaves son campos: la plataforma los reemplaza por los datos de cada estudiante al generar el correo. El correo de la pregunta de Tests usa estos:

| Campo | Se reemplaza por |
|---|---|
| `{NOMBRE}` | La primera palabra del nombre del estudiante |
| `{TITULO}` | El nombre de la instancia, por ejemplo «Control 2» |
| `{SEMANA}` | El número de la instancia, por ejemplo «2» en «Control 2» |
| `{TEMA}` | El tema de la instancia |
| `{FECHA_ENTREGA}` | La fecha y hora de cierre |
| `{BLOQUE_PREGUNTAS}` | Las preguntas que le corresponden al estudiante |
| `{ESCALA}` | La escala de notas del semestre, por ejemplo «4,0 a 7,0» |

Los campos se escriben en mayúsculas y con llaves, tal como aparecen aquí. Las demás plantillas tienen los suyos: el editor ofrece los de cada texto para insertarlos donde está el cursor.

La firma va escrita en el texto de cada plantilla; cámbiela ahí si hace falta.

Agregar plantillas nuevas no sirve: la plataforma busca cada texto por su nombre y usa solo los que trae. Para cambiar un correo, edite su plantilla.
