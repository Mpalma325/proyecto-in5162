---
titulo: La lista de alumnos
modulos: siempre
---
Está en Configuración, pestaña Alumnos (archivo `alumnos.csv`). Columnas:

- **Nombre**: nombre completo. El correo saluda con la primera palabra («Hola Ana,»); sin nombre, «Hola estudiante,».
- **Correo**: la dirección a la que llegan los correos. Con ella se reconoce de quién es cada respuesta. Obligatoria.
- **Grupo** (opcional): `control` o `tratamiento`, solo si el curso usa dos grupos.
- **CorreosAlternativos** (opcional): otras direcciones del alumno, separadas por «;», para reconocer una respuesta enviada desde otra cuenta.

Ejemplo:

```
Nombre,Correo
Ana Pérez Soto,ana.perez@ejemplo.cl
Bruno Díaz Rojas,bruno.diaz@ejemplo.cl
```

## Editar la lista

- Cada celda se edita con un clic. «+ Agregar fila» suma un alumno y la «×» al final de la fila lo quita.
- «Reemplazar con un CSV…» carga un archivo en la tabla. No se aplica hasta guardar.
- «Guardar cambios» aplica lo editado. «Descargar CSV» baja la lista tal como está.
- Si sales de Configuración con cambios sin guardar, el navegador pregunta antes.

«Guardar cambios» no guarda si falta la columna Correo, si una fila no tiene correo o si un correo se repite (sin distinguir mayúsculas). El aviso dice qué filas revisar.

## Al cambiar la lista a mitad de semestre

- Quien se quita deja de recibir correos. Resultados lo deja fuera, pero sus respuestas y notas siguen guardadas.
- Quien se agrega recibe lo que se envíe desde ese momento.
