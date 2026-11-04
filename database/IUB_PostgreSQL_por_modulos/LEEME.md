# IUB Incidencias — PostgreSQL por módulos

Scripts basados en `ERD_IUB_Incidencias_QR.drawio`, versión 2: **18 tablas, 164 campos, 18 claves primarias y 28 claves foráneas**. Se revisaron el modelo completo y las cuatro páginas de detalle. Los nombres, tipos, longitudes y campos opcionales se conservan.

## Orden de ejecución

Conéctate a una base nueva en PostgreSQL 14 o posterior. Los objetos se crean en el esquema `public`.

| Orden | Archivo | Tablas que crea | Dependencias |
|---|---|---|---|
| 1 | `01_usuarios_permisos.sql` | usuarios, roles, modulos, usuario_rol, moduloxrol | Ninguna |
| 2 | `02_registro_incidencias_qr.sql` | edificios, ubicaciones, qr_ubicacion, categorias_incidencia, prioridades, estados_incidencia, incidencias | Módulo 1 |
| 3 | `03_asignaciones_seguimiento.sql` | areas_responsables, asignaciones, historial_incidencia | Módulos 1 y 2 |
| 4 | `04_comentarios_evidencias_apoyos.sql` | comentarios_incidencia, archivos_adjuntos, apoyos_incidencia | Módulos 1 y 2 |
| 5 | `05_actualizacion_fechas.sql` | Función y 18 triggers para mantener `actualizado` | Las 18 tablas |
| 6 | `99_verificar_modelo.sql` | No crea objetos: verifica campos y relaciones | Las 18 tablas |

Las tablas compartidas entre diagramas, como `usuarios` e `incidencias`, se crean una sola vez. Cada módulo contiene las claves foráneas de las tablas que crea.

### En pgAdmin u otro editor SQL

1. Crea una base nueva, por ejemplo `iub_incidencias`. Si utilizas SQL para crearla, ejecuta esta sentencia de manera independiente, fuera de una transacción:

   ```sql
   CREATE DATABASE iub_incidencias;
   ```

2. Conecta el editor SQL a esa nueva base.
3. Abre y ejecuta completos los archivos 01, 02, 03, 04 y 05, en ese orden. Cada archivo tiene su propia transacción.
4. Ejecuta `99_verificar_modelo.sql`. Las dos primeras consultas deben devolver cero diferencias. La tercera debe indicar 18 tablas, 164 campos, 18 PK y 28 FK.

**Alternativa:** ejecuta únicamente `IUB_Incidencias_PostgreSQL_Completo.sql`. Contiene los módulos 01–04 y el complemento 05 dentro de una sola transacción. No ejecutes después los archivos individuales en esa misma base; intentarían crear otra vez los mismos objetos.

Desde psql puedes ejecutar la alternativa completa así, ajustando usuario y ruta:

```bash
psql -U postgres -d iub_incidencias -v ON_ERROR_STOP=1 -f IUB_Incidencias_PostgreSQL_Completo.sql
psql -U postgres -d iub_incidencias -v ON_ERROR_STOP=1 -f 99_verificar_modelo.sql
```

Se requiere permiso para crear tablas, índices y funciones en `public`. Los scripts no borran objetos ni datos. No son una migración sobre una base existente: si un objeto ya existe, se produce un error. No incluyen catálogos cargados, usuarios ni datos de prueba.

## Correspondencia exacta con draw.io

- `bigint`, `uuid`, `smallint`, `boolean`, `timestamptz`, `text` y todas las longitudes de `varchar` se conservan.
- Los campos con `?` en el diagrama permiten `NULL`; el resto se declara `NOT NULL`.
- Cada tabla contiene `id`, `public_id`, `estado`, `creado` y `actualizado` además de todos sus campos específicos.
- Las restricciones UQ simples y compuestas se incluyen. Para `usuarios.correo`, un índice único sobre `lower(correo)` aplica la regla de comparación sin mayúsculas sin cambiar `varchar(254)` por otro tipo.
- Las relaciones están identificadas con R01–R28 en comentarios y nombres de las restricciones. No hay borrado ni actualización en cascada; se conserva la integridad de las referencias mediante `RESTRICT`.
- Se incluye el índice único parcial de `asignaciones` cuando `finalizado_en IS NULL AND estado = TRUE`, tal como indica el diagrama.
- `Correspondencia_drawio.md` enumera los 164 campos, las 28 relaciones y su módulo. `modelo_extraido_drawio.json` contiene los datos extraídos del XML y la huella SHA-256 del archivo fuente.

### QR y diferencia frente a Access

La relación original de PostgreSQL es:

```sql
FOREIGN KEY (qr_id, ubicacion_id)
REFERENCES public.qr_ubicacion (id, ubicacion_id)
MATCH SIMPLE
```

`ubicacion_id` es obligatorio. `qr_id` es opcional: si es `NULL`, el registro usa una ubicación seleccionada manualmente. Cuando se proporciona un QR, ambos valores deben coincidir con el mismo registro en `qr_ubicacion`. La tabla de QR incluye `UNIQUE (id, ubicacion_id)` como requiere esta relación.

No se incluye `ubicacion_qr_id`: fue un auxiliar de la adaptación a Access y **no forma parte de los 164 campos del diagrama original**. También se conserva `ruta_almacenamiento varchar(500)`, sin la reducción a 255 caracteres de Access.

## Decisiones de implementación

Estas decisiones completan el DDL sin añadir entidades ni campos:

- `id` usa `bigint GENERATED ALWAYS AS IDENTITY` y PK.
- `public_id` usa `gen_random_uuid()` y UQ. PostgreSQL 14 ya incorpora esta función; no se requiere instalar una extensión.
- `creado`, `actualizado` y `asignado_en` se inicializan con `CURRENT_TIMESTAMP`.
- `estado` y `visible_reportante` tienen valor inicial `TRUE`; los permisos y `es_final`, `FALSE`. Son valores predeterminados elegidos para esta implementación, no campos adicionales del diagrama.
- El complemento 05 mantiene `actualizado` con la fecha y hora de la sentencia de modificación.
- Se añaden comprobaciones para impedir autoduplicados, tamaños de archivo negativos, niveles de prioridad no positivos, fechas de cierre anteriores a la apertura y registros de historial que no cambien de estado.
- Se crean índices sobre las FK cuando no están cubiertas por el prefijo de otro índice completo. Los índices parciales no sustituyen a los índices completos de las FK.
- No se genera automáticamente el folio: la aplicación debe suministrar un `folio` único de hasta 30 caracteres.

## Reglas funcionales que debe ejecutar la aplicación

Este paquete crea la estructura y sus restricciones de integridad. Las siguientes anotaciones funcionales del diagrama requieren lógica en la API o procedimientos específicos; no se implementan como parte de estos scripts de creación:

1. Autenticar la sesión/JWT, verificar que el usuario esté activo y autorizado, y tomar `reportado_por_id` de esa sesión. La FK garantiza que el usuario existe; no demuestra que quien hace el INSERT haya iniciado sesión.
2. Validar que el QR esté activo y no vencido al registrar el reporte, y conservar la ubicación seleccionada durante el inicio de sesión. La FK compuesta valida la correspondencia del QR con la ubicación, no su vigencia temporal.
3. Cerrar la asignación anterior y crear la siguiente dentro de una transacción. El índice impide tener dos asignaciones vigentes; no cierra automáticamente la anterior.
4. Actualizar el estado de la incidencia y agregar su historial en la misma transacción, registrando al usuario del cambio. `estado_anterior_id` admite `NULL` para el primer evento; la aplicación debe limitar su uso a ese primer evento y comprobar la secuencia de estados.
5. Detectar posibles duplicados, confirmar la unión y evitar ciclos indirectos. El CHECK rechaza que una incidencia se apunte a sí misma, pero no detecta cadenas como A → B → A. La operación de unión debe coordinar transacciones concurrentes.
6. Generar hashes de contraseña en el registro de usuarios y aplicar permisos por rol. Los indicadores de permisos almacenados en tablas no sustituyen a la autorización de la API.

## Validación

Consulta `Resultado_validacion.txt` para conocer el motor exacto, las comprobaciones y sus resultados. Se probaron tanto los archivos por módulo como el archivo completo en bases efímeras con PostgreSQL embebido mediante PGlite. Los datos ficticios usados en pruebas no se incluyen en los scripts.

La verificación abarca tipos, nulabilidad, claves, restricciones, operaciones válidas e inválidas y actualización de fechas. No equivale a una prueba de despliegue en tu servidor ni a una prueba de concurrencia multiusuario.

## Referencias técnicas

- [Restricciones y claves foráneas de PostgreSQL](https://www.postgresql.org/docs/current/ddl-constraints.html)
- [MATCH SIMPLE en CREATE TABLE](https://www.postgresql.org/docs/current/sql-createtable.html)
- [Columnas identity](https://www.postgresql.org/docs/current/ddl-identity-columns.html)
- [Índices parciales](https://www.postgresql.org/docs/current/indexes-partial.html)
- [UUID incorporado en PostgreSQL 14](https://www.postgresql.org/docs/14/functions-uuid.html)
- [Funciones de trigger](https://www.postgresql.org/docs/14/plpgsql-trigger.html)
- [PGlite: motor utilizado para validar los scripts](https://pglite.dev/docs/)
