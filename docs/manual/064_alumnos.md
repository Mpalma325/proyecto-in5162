---
titulo: Pestaña Alumnos
modulos: siempre
---
Muestra la lista de estudiantes del semestre activo (archivo `alumnos.csv`). La tabla muestra las columnas que trae el archivo, más «#» y la «×».

| Columna | Qué muestra |
|---|---|
| # | Número de orden en la lista |
| Nombre | Nombre del estudiante. El saludo del correo usa la primera palabra |
| Correo | Dirección a la que se enviarán los correos |
| Grupo | Grupo al que pertenece: su número (`g1`, `g2`…), o `control` o `tratamiento` en un semestre con esos dos grupos. Aparece después del primer envío real, o antes si el archivo ya la trae |
| × | Quitar al estudiante de la lista |

Para cargar a los estudiantes siga los siguientes pasos:

1. Haga clic en «Reemplazar con un CSV…» y seleccione el archivo CSV de estudiantes. La tabla se llena, pero no se aplica hasta guardar.
2. Confirme que la lista aparece completa.
3. Haga clic en «Guardar cambios».

## Editar la lista

- Cada celda se edita con un clic. «+ Agregar fila» suma un estudiante y la «×» al final de la fila lo quita.
- «Guardar cambios» aplica lo editado. «Descargar CSV» descarga la lista tal como está.
- Si sale de Configuración con cambios sin guardar, el navegador pregunta antes.

«Guardar cambios» no guarda si falta la columna Correo, si una fila no tiene correo o si un correo se repite (sin distinguir mayúsculas). El aviso dice qué filas revisar.

Si el curso usa grupos, la plataforma reparte a los estudiantes entre ellos de manera aleatoria en el primer envío real. Cada grupo recibe sus preguntas. Este reparto lo realiza la plataforma; no necesita asignarlo manualmente.

El grupo de quien ya recibió un test queda fijo: su celda de Grupo no se puede editar, y un aviso sobre la tabla dice cuántos estudiantes están en ese caso. Si un archivo cargado con «Reemplazar con un CSV…» les cambia el grupo, «Guardar cambios» no guarda y dice a quiénes.

## Al cambiar la lista a mitad de semestre

- Quien se quita deja de recibir correos. Resultados lo deja fuera, pero sus respuestas y notas siguen guardadas.
- Quien se agrega recibe lo que se envíe desde ese momento.
