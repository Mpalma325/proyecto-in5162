---
titulo: CSV de alumnos
modulos: siempre
---
| Columna | Descripción | Tipo de dato | Obligatoria |
|---|---|---|---|
| Nombre | Nombre completo. El saludo del correo usa la primera palabra: «Hola Ana,» | Texto | Sí. Sin nombre, el saludo dice «Hola estudiante,» |
| Correo | Dirección a la que llegan los correos. Con ella se reconoce de quién es cada respuesta | Texto | Sí |
| Grupo | El número del grupo (`g1`, `g2`…) o su nombre, solo si el curso usa grupos; `control` o `tratamiento` en un semestre con esos dos grupos. Si está vacía, la llena el primer envío real | Texto | No |
| CorreosAlternativos | Otras direcciones del estudiante, separadas por «;», para reconocer una respuesta enviada desde otra cuenta | Texto | No |

Ejemplo:

```
Nombre,Correo
Ana Pérez Soto,ana.perez@ejemplo.cl
Bruno Díaz Rojas,bruno.diaz@ejemplo.cl
```

Para partir de la lista ya cargada, use «Descargar CSV» en Configuración, pestaña Alumnos.

## Reglas específicas

- El correo debe ser único por estudiante. Si un correo aparece dos veces, «Guardar cambios» no guarda la lista y dice qué filas revisar.
- Revise que cada correo esté bien escrito: la plataforma no revisa su formato. Los espacios al inicio y al final se quitan automáticamente.
- Los nombres deben estar bien escritos: el saludo usa la primera palabra tal como está.
- Sin datos innecesarios: incluya solo lo que la plataforma le solicita. Las demás columnas se conservan, pero no se usan.
- Una fila sin correo no se puede guardar.

## Errores comunes en el CSV de alumnos

| Error | Ejemplo | Consecuencia | Cómo corregirlo |
|---|---|---|---|
| Correo mal escrito | mgonzalez@ejemplo,cl | El correo falla o rebota | Revisar la dirección; usar un filtro por @ y . en la hoja |
| Espacio dentro del correo | mgonzalez @ejemplo.cl | El correo falla | Quitar el espacio. Los de los extremos se quitan automáticamente |
| Alumno duplicado | El mismo correo en dos filas | «Guardar cambios» no guarda la lista | Quitar duplicados (Datos › Quitar duplicados) |
| Celda de correo vacía | (vacío) | «Guardar cambios» no guarda la lista | Completar o eliminar la fila |
| Tildes o ñ mal vistas | GonzÃ¡lez | Nombres ilegibles en el correo | Guardar como CSV UTF-8 (ver «Cómo guardar y exportar correctamente») |
| Nombre en mayúsculas | MARÍA GONZÁLEZ | Saludo poco natural: «Hola MARÍA,» | Aplicar formato de nombre propio |
| Filas vacías al final | Filas en blanco | «Guardar cambios» las cuenta como filas sin correo y no guarda | Eliminar las filas sobrantes |
| Celdas combinadas | Sección combinada en varias filas | El archivo se lee de forma incorrecta | Separar y repetir el valor en cada fila |
| Encabezados con otro nombre | Email, o correo en minúscula, en vez de Correo | La plataforma no reconoce la columna | Renombrar según la tabla de arriba |
