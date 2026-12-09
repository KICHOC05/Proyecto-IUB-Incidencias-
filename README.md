# IUB Incidencias API

API en FastAPI organizada según la estructura propuesta en clase: rutas en `api`,
configuración global y seguridad en `core`, estructuras de datos en `models` y
lógica de acceso a PostgreSQL con SQL puro en `repositories`.

## Estructura

```text
api2026_iub/
├── app/
│   ├── __init__.py
│   ├── api/                      # Rutas y endpoints (URLs)
│   │   ├── __init__.py
│   │   ├── rutas_usuarios.py
│   │   ├── rutas_auth.py
│   │   ├── rutas_salud.py
│   │   └── dependencies.py       # Autenticación y permisos para las rutas
│   ├── core/                     # Configuraciones globales y seguridad
│   │   ├── __init__.py
│   │   ├── config.py            # Orígenes permitidos para CORS
│   │   ├── database.py          # Conexión a PostgreSQL
│   │   └── security.py          # Contraseñas y tokens JWT
│   ├── models/                   # Definición y validación de datos
│   │   ├── __init__.py
│   │   ├── usuario.py
│   │   └── autenticacion.py
│   └── repositories/             # Lógica de negocio y SQL puro
│       ├── __init__.py
│       └── usuario_repo.py
├── database/
│   └── IUB_PostgreSQL_por_modulos/ # Scripts originales del nuevo modelo
│       ├── 01_usuarios_permisos.sql # Módulo usado por estos endpoints
│       └── 06_roles_permisos_iniciales.sql # Catálogos y matriz de permisos
├── scripts/crear_admin_inicial.py # Creación interactiva del primer administrador
├── tests/                        # Comprobaciones del backend
├── Dockerfile
├── .dockerignore
├── .gitignore
├── main.py                       # Archivo principal de ejecución
├── requirements.txt
├── .env                  # Configuración local solicitada; excluida de Git
└── .env.example
```

El ejemplo de clase utiliza estudiantes; aquí se conserva el módulo de usuarios
del proyecto IUB y se aplica la misma organización. `rutas_usuarios.py` usa los
modelos de `models/usuario.py` y delega las consultas al repositorio
`repositories/usuario_repo.py`, que utiliza la conexión de `core/database.py`.
Los modelos Pydantic se concentran en `models`; no hay una carpeta `schemas`
paralela ni se utiliza un ORM. `main.py` crea la aplicación y registra las rutas.

Se conservan las rutas y los campos `nombre`, `apellido` y `rol` del contrato
existente. Las respuestas añaden `roles` para representar la relación de varios
roles por usuario. Docker continúa iniciando la API con `main:app`.

## Adaptación al módulo usuarios y permisos

El backend utiliza las cinco tablas de `01_usuarios_permisos.sql` en el esquema
`public`: `usuarios`, `roles`, `modulos`, `usuario_rol` y `moduloxrol`. La adaptación
se limita a los endpoints existentes de autenticación y usuarios. Los demás
scripts del ZIP se incluyen como referencia, sin nuevos endpoints para ellos.

**La nueva BD ya tiene el esquema creado. No vuelvas a ejecutar los scripts de creación.**
FastAPI no crea tablas, ejecuta migraciones ni carga catálogos al iniciar.
El esquema anterior `01_schema.sql` ya no se utiliza con esta BD.

| Contrato de la API | Nuevo esquema PostgreSQL |
|---|---|
| `nombre` (también acepta `nombres` al crear) | `usuarios.nombres` |
| `apellido` (también acepta `apellidos` al crear) | `usuarios.apellidos` |
| `password` de entrada | Hash Argon2id en `usuarios.contrasena_hash` |
| `rol_codigo` o `rol_codigos` al crear | Relaciones en `usuario_rol` |
| Permiso `editar` o `actualizar` | `moduloxrol.puede_editar` |

`GET /api/v1/auth/me` y `GET /api/v1/users` devuelven `roles`, una lista de
`{codigo, nombre}` con los roles activos cuyos vínculos también están activos.
`rol` conserva el primero por orden alfabético de código para los clientes que
muestran un único rol. Una cuenta sin roles activos aparece en el listado con
`roles: []` y `rol: null`; el frontend deberá contemplar ese caso. No puede iniciar
sesión ni utilizar un token anterior. Los permisos se comprueban en la BD en cada
petición: basta que uno de los roles activos conceda la operación, con el módulo
y el registro de permisos también activos. El rol mostrado no determina la autorización.

`POST /api/v1/users` sigue aceptando `rol_codigo` para un único rol. Para varios,
envía `rol_codigos` en su lugar (no ambos):

```json
{
  "correo": "ana@example.com",
  "nombres": "Ana",
  "apellidos": "Pérez",
  "password": "UnaClaveDeEjemplo123!",
  "rol_codigos": ["DOCENTE", "RESPONSABLE"]
}
```

Los códigos se normalizan a mayúsculas y se eliminan repeticiones. Todos deben
existir y estar activos. La cuenta y sus vínculos se guardan juntos en una única
transacción. El listado pagina cuentas, sin duplicarlas por tener varios roles.
Los hashes y los identificadores internos no se incluyen en las respuestas.

Los scripts 01–05 crean estructura sin cargar catálogos. El archivo adicional
`06_roles_permisos_iniciales.sql` carga los cuatro roles (`ESTUDIANTE`, `DOCENTE`,
`RESPONSABLE`, `ADMINISTRADOR`), seis módulos y una matriz de 24 combinaciones de
rol y módulo. No crea usuarios ni vínculos en `usuario_rol` y no se ejecuta
automáticamente. Si aún no se ha cargado en la BD, ejecútalo en el editor SQL
antes de crear el primer administrador; si ya está cargado, utiliza esos datos.

En esta matriz sólo `ADMINISTRADOR` tiene permisos para `GET /api/v1/users` y
`POST /api/v1/users` (módulo `USUARIOS`). Los demás roles pueden iniciar sesión y
consultar `/auth/me`, pero reciben 403 en las operaciones de usuarios. Tener una
fila en `moduloxrol` con todos los indicadores en `FALSE` no concede acceso.

El script 06 usa `ON CONFLICT DO NOTHING`: conserva nombres, estados y permisos
existentes. No reactiva registros ni corrige una matriz ya modificada. Esto
también conserva los registros creados con la consulta mínima de preparación
del administrador; no es necesario repetirla después del script 06.

El bootstrap interactivo requiere el rol `ADMINISTRADOR` activo y sólo funciona
cuando aún no hay usuarios. Crea la cuenta y su vínculo en `usuario_rol` en una
transacción; no modifica los catálogos ni la matriz de permisos:

```powershell
python scripts/crear_admin_inicial.py --verificar
python scripts/crear_admin_inicial.py
```

`--verificar` comprueba la conexión y los campos principales de las cinco tablas
del módulo 01 en una sesión de solo lectura, sin consultar datos de cuentas ni
crear usuarios. La ejecución normal también realiza esa comprobación antes de
pedir datos o contraseñas. Un fallo DNS significa que no se pudo resolver el
hostname de `DATABASE_URL`; revisa la cadena de conexión vigente en Neon y la
resolución DNS de Windows. Las pruebas con repositorios simulados pueden pasar
aunque la conexión real esté fallando.

En Windows, si libpq falla al resolver el host pero `Resolve-DnsName` funciona,
el backend utiliza el resolver de PowerShell (prefiere PowerShell 7) y entrega
las direcciones a libpq mediante `hostaddr`. Conserva el hostname, SSL y channel
binding de `DATABASE_URL`. No cambia servidores DNS ni escribe IP fijas en `.env`;
las direcciones se conservan en memoria durante 30 segundos. Esta alternativa
se aplica al abrir conexiones, sin repetir consultas ni transacciones de escritura.
En Linux/Docker se mantiene el resolver normal. Si PostgreSQL no está disponible,
las rutas protegidas devuelven 503 y el servidor registra una causa sin credenciales.

## Edición y baja de usuarios

Estas operaciones utilizan el `public_id` UUID que devuelve el listado de
usuarios; no reciben el identificador bigint interno. Ambas requieren Bearer.
No es necesario ejecutar scripts SQL adicionales para habilitarlas.

| Método y ruta | Permiso en `USUARIOS` | Resultado |
|---|---|---|
| `PATCH /api/v1/users/{public_id}` | `editar` (`puede_editar`) | Edita sólo los campos enviados y devuelve el usuario actualizado |
| `DELETE /api/v1/users/{public_id}` | `eliminar` (`puede_eliminar`) | Baja lógica: devuelve el usuario con `estado: false` |

Ejemplo de body para editar en Swagger:

```json
{
  "nombre": "Marisol",
  "apellido": "Gonzalez",
  "correo": "marisol@example.com",
  "rol_codigos": ["ESTUDIANTE", "DOCENTE"]
}
```

Puedes enviar sólo un campo. Los omitidos se conservan. `nombres` y `apellidos`
también se aceptan como alias. Para cambiar la contraseña envía `password` con
entre 8 y 128 caracteres; se almacena su hash Argon2id. No envíes hashes.
Los roles pueden indicarse mediante `rol_codigo` o `rol_codigos`, nunca ambos.
Si se envían, reemplazan el conjunto anterior: los vínculos retirados se
desactivan y los seleccionados se crean o reactivan en la misma transacción.
Se requieren roles existentes y activos. Se rechazan cuerpos vacíos y valores
`null`. `estado` no se admite en PATCH: la baja requiere el permiso `eliminar`.
Esta versión no añade una operación de reactivación de cuentas.

Para la baja usa DELETE con el UUID en la ruta y sin body. No borra físicamente
el usuario, sus vínculos de rol ni sus referencias en incidencias u otras tablas.
Repetir la baja de una cuenta existente devuelve 200 con `estado: false`.
El listado permite consultar estas cuentas con `estado=false`. Una cuenta dada
de baja no puede iniciar sesión y sus tokens anteriores se rechazan al consultar
el estado actual en la siguiente petición. Si das de baja tu propia cuenta,
también pierdes acceso en la siguiente petición.

Las respuestas son 200 al completar la operación, 404 si el usuario no existe,
409 por correo duplicado, 422 por datos inválidos, 401 sin autenticación válida,
403 sin permisos o 503 si falla el acceso a PostgreSQL. Los cambios se guardan
en una transacción; si falla un rol o la unicidad del correo, se revierte toda
la edición. `actualizado` cambia y `creado` se conserva.

## Edificios, ubicaciones y QR (administración)

Se utilizan las tablas ya creadas por `02_registro_incidencias_qr.sql`; no se
ejecuta DDL ni se necesita una migración adicional. Cada entidad tiene su archivo
en `app/models`, `app/repositories` y `app/api`. `catalogo.py`, `catalogo_repo.py`
y `catalogo_errors.py` concentran las validaciones, SQL y errores compartidos.

**Todas las rutas son exclusivas de `ADMINISTRADOR` activo**, además del permiso
correspondiente en `UBICACIONES_QR`. Estudiante, docente y responsable reciben
403 incluso si su matriz les concede lectura de ese módulo. Se valida la sesión
y sus roles actuales en cada petición. Existe una consulta pública mínima de
contexto para el escaneo, descrita abajo; no permite administrar registros.

| Recurso | Ruta base |
|---|---|
| Edificios | `/api/v1/edificios` |
| Ubicaciones | `/api/v1/ubicaciones` |
| QR de ubicación | `/api/v1/qr-ubicacion` |

Cada ruta base tiene estas cinco operaciones:

| Método | Ruta | Permiso | Resultado |
|---|---|---|---|
| GET | base | leer | Lista paginada |
| GET | base`/{public_id}` | leer | Registro por UUID, también si está inactivo |
| POST | base | crear | Crea y devuelve el registro (201) |
| PATCH | base`/{public_id}` | editar | Edición parcial (200) |
| DELETE | base`/{public_id}` | eliminar | Baja lógica, `estado=false` (200) |

Los listados aceptan `page`, `page_size` (1–100), `search` y `estado`. El listado
de ubicaciones añade `edificio_public_id`; el de QR añade `ubicacion_public_id`.
Sin filtro de estado se muestran activos e inactivos. Las respuestas incluyen
UUID públicos, fechas y estado; los bigint internos no se exponen.

Para probar en Swagger, autorízate como administrador y sigue este orden:

1. POST `/api/v1/edificios`:

   ```json
   {"codigo": "BLOQUE-A", "nombre": "Edificio A"}
   ```

2. Copia el `public_id` de la respuesta para `edificio_public_id` del POST de
   ubicaciones. El UUID de ejemplo debe sustituirse por el real:

   ```json
   {
     "edificio_public_id": "11111111-1111-4111-8111-111111111111",
     "codigo": "A-101",
     "nombre": "Aula 101",
     "piso": "1",
     "tipo": "Aula"
   }
   ```

3. Copia el UUID de esa ubicación para `ubicacion_public_id` del POST de QR:

   ```json
   {
     "ubicacion_public_id": "22222222-2222-4222-8222-222222222222",
     "etiqueta": "Entrada aula 101",
     "vence_en": null
   }
   ```

El `creado_por_id` se toma del usuario autenticado; no puede enviarse ni editarse.
`public_id` identifica el QR según el esquema original. Este CRUD administra
metadatos; el frontend genera el QR y su PDF usando estos datos.
`vence_en` es opcional. Si se envía una fecha, debe ser futura y contener zona
horaria (por ejemplo, un ISO 8601 terminado en `Z` o `-05:00`). En PATCH se puede
enviar `vence_en: null` para quitar el vencimiento. `vigente` se calcula en la BD:
QR, ubicación y edificio activos y QR sin vencer.

PATCH sólo cambia los campos enviados, rechaza cuerpo vacío y valores `null`
salvo `vence_en`. Los códigos se normalizan a mayúsculas. Para estos catálogos
PATCH admite `estado: true` para reactivar, o `false` para inactivar. La creación,
el cambio de relación y la reactivación exigen padres activos: una ubicación
necesita un edificio activo y un QR necesita ubicación y edificio activos.

DELETE no recibe body, no borra físicamente y puede repetirse. La baja de un
padre no cambia los estados de los hijos; los QR dependientes pasan a tener
`vigente=false`. Se conserva la integridad y el historial de las incidencias.
Si un QR ya está referenciado por una incidencia, cambiar su ubicación puede
ser rechazado con 409 por la FK compuesta del esquema.

Los errores son 404 por UUID inexistente, 409 por código duplicado (en edificios
o en el mismo edificio para ubicaciones) o referencias incompatibles, 422 por
datos, fechas o padres inválidos/inactivos, 401 sin sesión, 403 sin rol o permiso
y 503 si falla PostgreSQL. Toda escritura y su lectura de respuesta se realizan
en una única transacción.

## Preparación

1. Instala Python 3.10 o posterior y PostgreSQL CLI o utiliza el editor SQL de Neon.
2. Crea un entorno virtual e instala dependencias:

   **Windows PowerShell**
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

   **macOS/Linux**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```

3. Revisa que `DATABASE_URL` en `.env` apunte a la nueva BD activa. `.gitignore` excluye `.env` de Git.
4. La estructura de la nueva BD ya está creada: no ejecutes de nuevo el DDL. Si falta cargar los catálogos, utiliza `database/IUB_PostgreSQL_por_modulos/06_roles_permisos_iniciales.sql`. Para una instalación futura en una BD vacía, consulta el `LEEME.md` del paquete SQL y carga después el script 06; el archivo completo original sólo incluye 01–05.
5. Desde la carpeta raíz del proyecto inicia la API:

   ```bash
   python -m uvicorn main:app --reload
   ```

6. Abre `http://127.0.0.1:8000/docs` para revisar la documentación interactiva.

## Despliegue en Render

El archivo `render.yaml` configura un Web Service de Python con los comandos de
instalación, arranque y comprobación de salud. Desde Render selecciona **New >
Blueprint** y conecta el repositorio de GitHub que contiene este proyecto.

Configura manualmente estas variables de entorno en el servicio:

- `DATABASE_URL`: URL de una base PostgreSQL accesible desde Render.
- `JWT_SECRET_KEY`: clave aleatoria segura de al menos 32 caracteres.

`JWT_ALGORITHM` y `JWT_EXPIRE_MINUTES` ya tienen valores definidos en
`render.yaml`. Configura `DATABASE_URL` con la nueva BD que ya tiene el esquema
activo, sin volver a ejecutar el DDL. Si aún no hay usuarios y el catálogo de
roles está configurado, puedes crear el primer administrador con
`python scripts/crear_admin_inicial.py`.

## Comprobaciones

- `GET /`: confirma que FastAPI inició.
- `GET /health`: confirma que la API responde.
- `GET /health/database`: ejecuta una consulta de solo lectura y confirma la conexión PostgreSQL. Si falla, comprueba `.env`, el acceso de red y que la base esté disponible.

También incluye `POST /api/v1/auth/login`, `GET /api/v1/auth/me` y las operaciones
protegidas `GET /api/v1/users`, `POST /api/v1/users`, `PATCH /api/v1/users/{public_id}`
y `DELETE /api/v1/users/{public_id}`. El registro y las consultas de incidencias
se documentan más adelante.

## Conexión con el frontend SvelteKit

El proyecto `sveltkit_practica1/my-app` consume esta API directamente desde el
navegador. Configura los orígenes permitidos en el `.env` del backend:

```dotenv
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Los mismos orígenes se usan como valor predeterminado si no existe la variable.
Para producción agrega el origen HTTPS del frontend, separado por comas. Reinicia
FastAPI al cambiar la configuración. Se permiten `GET`, `POST`, `PATCH`, `DELETE` y las cabeceras
`Authorization`, `Content-Type` y `Accept`; el middleware atiende las comprobaciones
previas `OPTIONS`. La autenticación usa Bearer, sin cookies.

Las pruebas de CORS y acceso sin autenticar no modifican PostgreSQL:

```powershell
python -m unittest discover -s tests -v
```

## Docker

Desde la carpeta `Proyectos IUB`, construye la imagen:

```powershell
docker build -t iub-backend ./api2026_iub
```

Ejecuta el backend con las variables del `.env` existente:

```powershell
docker run --rm --name iub-backend -p 127.0.0.1:8000:8000 --env-file ./api2026_iub/.env iub-backend
```

Swagger queda en <http://127.0.0.1:8000/docs>. El contenedor escucha en `0.0.0.0:8000`,
ejecuta Uvicorn con un usuario sin privilegios y comprueba `/health` periódicamente.
PostgreSQL continúa siendo un servicio externo; la imagen no ejecuta el esquema
SQL ni crea usuarios automáticamente.

La imagen recibe `DATABASE_URL`, `JWT_SECRET_KEY`, `JWT_ALGORITHM`,
`JWT_EXPIRE_MINUTES` y `CORS_ORIGINS` al arrancar. El archivo `.env` queda fuera del
contexto de construcción mediante `.dockerignore`.

Los valores del archivo usado por `docker run --env-file` deben escribirse sin
comillas exteriores, por ejemplo `JWT_EXPIRE_MINUTES=30`. El `.env` local se
normalizó a este formato conservando los mismos valores; `python-dotenv` también
lo admite.

Si los procesos locales ya ocupan 8000 y 5173, puedes probar los contenedores con
otros puertos. Para el backend y un frontend publicado en 15173:

```powershell
docker run --rm --name iub-backend -p 127.0.0.1:18000:8000 --env-file ./api2026_iub/.env -e "CORS_ORIGINS=http://localhost:15173,http://127.0.0.1:15173" iub-backend
```

En ese caso compila el frontend con `PUBLIC_API_BASE_URL=http://127.0.0.1:18000`,
como se indica en su README. Para terminar, presiona `Ctrl+C` en la terminal del
contenedor o ejecuta `docker stop iub-backend` desde otra terminal.

## CRUD de roles, módulos y permisos (script 01)

Los modelos, repositorios y rutas usan las tablas existentes de
`database/IUB_PostgreSQL_por_modulos/01_usuarios_permisos.sql`. La tabla de
asignaciones se llama **`usuario_rol`** en ese script (singular). No se requiere
una migración ni volver a ejecutar los scripts SQL.

| Tabla | Ruta base |
| --- | --- |
| `roles` | `/api/v1/roles` |
| `modulos` | `/api/v1/modulos` |
| `usuario_rol` | `/api/v1/usuarios-rol` |
| `moduloxrol` | `/api/v1/moduloxrol` |

Cada ruta base ofrece `GET` (lista) y `POST` (creación). Con `/{public_id}` ofrece
`GET` (detalle), `PATCH` (edición parcial) y `DELETE` (baja lógica). Todos exigen
Bearer JWT, rol activo `ADMINISTRADOR` y el permiso correspondiente de `USUARIOS`:
`leer`, `crear`, `editar` o `eliminar`. Tener permisos de `USUARIOS` sin el rol
administrador no permite acceder a estos cuatro CRUD.

Las listas aceptan `page`, `page_size` (máximo 100), `search` y `estado`. Las
asignaciones aceptan además `usuario_public_id` y `rol_public_id`; la matriz de
permisos acepta `rol_public_id` y `modulo_public_id`. Se pueden consultar también
los registros inactivos para reactivarlos. Todas las referencias de entrada y
salida usan UUID públicos; los identificadores bigint se resuelven internamente.

Ejemplos de cuerpos para `POST`:

Roles (código hasta 40 caracteres y nombre hasta 80):

```json
{
  "codigo": "TECNICO",
  "nombre": "Técnico de mantenimiento"
}
```

Módulos (código hasta 50 caracteres y nombre hasta 80):

```json
{
  "codigo": "MANTENIMIENTO",
  "nombre": "Mantenimiento"
}
```

Asignación de usuario a rol en `/api/v1/usuarios-rol`. Sustituye estos UUID de
ejemplo por los `public_id` obtenidos de `/api/v1/users` y `/api/v1/roles`:

```json
{
  "usuario_public_id": "10000000-0000-4000-8000-000000000001",
  "rol_public_id": "20000000-0000-4000-8000-000000000001"
}
```

Permisos en `/api/v1/moduloxrol`. Usa UUID reales de roles y módulos:

```json
{
  "rol_public_id": "20000000-0000-4000-8000-000000000001",
  "modulo_public_id": "30000000-0000-4000-8000-000000000001",
  "puede_leer": true,
  "puede_crear": false,
  "puede_editar": true,
  "puede_eliminar": false
}
```

Los cuatro permisos son independientes, aceptan booleanos JSON y por defecto
son `false` al crear. No se conceden permisos ni se crean asignaciones
automáticamente al crear un rol o módulo.

`PATCH` sólo modifica los campos enviados. Por ejemplo,
`{"puede_editar": false}` revoca únicamente ese permiso; `{"estado": true}`
reactiva un registro. `DELETE` conserva la fila y sus referencias cambiando
`estado` a `false`, sin eliminar usuarios, roles, módulos ni otras asignaciones.
Asignar, cambiar referencias o reactivar una relación exige que ambos padres
estén activos. Las relaciones inactivas siguen reservando su par único; un
`POST` duplicado devuelve 409 y se debe usar `PATCH` sobre la relación existente.
Un UUID inexistente devuelve 404; una referencia inexistente/inactiva, 422; un
fallo de PostgreSQL, 503 sin detalles de conexión.

Los cambios de roles y permisos se consultan de nuevo en cada petición,
incluso con un token ya emitido. Desactivar la última asignación activa de un
usuario impide su autenticación. Los códigos `ADMINISTRADOR`, `USUARIOS` y
`UBICACIONES_QR` son usados por las reglas actuales del backend: conserva esos
códigos al cambiar sus nombres. Desactivar el rol administrador o sus permisos
de `USUARIOS` también revoca el acceso a estos CRUD.

Las pruebas incluyen contratos HTTP, acceso administrativo, filtros,
validaciones, duplicados, reactivación y rollback, sin escribir en Neon:

```powershell
python -m unittest discover -s tests -v
```

## Catálogos de incidencias (script 02)

Usan las tablas ya existentes de `02_registro_incidencias_qr.sql`; no vuelvas a
ejecutar el DDL ni el script 06. Las rutas requieren usuario autenticado activo
y permisos vigentes del módulo `INCIDENCIAS`, además del rol correspondiente:

| Tabla | Ruta base | Consulta | Crear, editar y dar de baja |
| --- | --- | --- | --- |
| `categorias_incidencia` | `/api/v1/categorias-incidencia` | ADMINISTRADOR | ADMINISTRADOR |
| `prioridades` | `/api/v1/prioridades` | ADMINISTRADOR, ESTUDIANTE, DOCENTE | ADMINISTRADOR |
| `estados_incidencia` | `/api/v1/estados-incidencia` | ADMINISTRADOR | ADMINISTRADOR |

Cada catálogo tiene `GET` (lista), `POST`, `GET /{public_id}`, `PATCH /{public_id}`
y `DELETE /{public_id}`. Permisos: `leer` para GET, `crear` para POST, `editar`
para PATCH y `eliminar` para DELETE. Las listas aceptan `search`, `estado`, `page`
y `page_size` (hasta 100). Todos los identificadores expuestos son UUID públicos.

Estudiantes y docentes sólo reciben prioridades activas. La API fuerza
`estado=true` incluso si envían `estado=false`; el detalle de una prioridad
inactiva devuelve 404. Ningún permiso de INCIDENCIAS concede a estos roles
escritura sobre el catálogo. Otros roles, incluido RESPONSABLE, no tienen acceso
a estos catálogos salvo que también tengan uno de los roles autorizados.

Cuerpos de ejemplo para POST:

```json
{
  "codigo": "ELECTRICO",
  "nombre": "Electricidad",
  "descripcion": "Instalaciones y luminarias"
}
```

```json
{
  "codigo": "ALTA",
  "nombre": "Alta",
  "nivel": 1
}
```

```json
{
  "codigo": "RESUELTA",
  "nombre": "Resuelta",
  "orden": 3,
  "es_final": true
}
```

En categorías, `codigo` admite 40 caracteres, `nombre` 80 y `descripcion` texto
opcional. `PATCH {"descripcion": null}` borra la descripción; omitirla la conserva.
En prioridades, los máximos son 30 y 50 para código/nombre. `nivel` es entero
positivo de 1 a 32767, único incluso entre registros inactivos; un código o nivel
duplicado devuelve 409. Las prioridades se ordenan por nivel ascendente.

Estados usa código de 30, nombre de 50 y `orden` smallint entre -32768 y 32767,
sin restricción de positividad ni unicidad en el SQL original. Se lista por orden
ascendente. `es_final` es un booleano independiente, `false` por defecto; describe
el fin del flujo de una incidencia. `estado` controla si la opción está activa.
Modificar este catálogo no actualiza incidencias ya registradas.

Las ediciones son parciales. DELETE es baja lógica, conserva referencias y no
elimina incidencias; `PATCH {"estado": true}` reactiva. No se crean datos de
ejemplo ni se cambian permisos del script 06 automáticamente.

El frontend incluye las tres pantallas. El formulario de registro obtiene las
opciones activas desde `/api/v1/incidencias/opciones`, sin habilitar los CRUD
de categorías o estados a estudiantes y docentes. La creación valida nuevamente
en el servidor QR, ubicación, catálogos y permiso del reportante. Las evidencias
siguen pendientes.

Las pruebas `test_incidencia_catalogos.py` verifican CRUD, matriz de roles,
permisos, consultas activas, tipos smallint, unicidad, descripción nula y rollback
usando conexiones simuladas, sin escribir en Neon.

## Contexto público de un QR escaneado

`GET /api/v1/qr/{public_id}/contexto` se utiliza antes del login para identificar
la ubicación del reporte. No requiere autenticación y sólo devuelve
`qr_public_id`, `ubicacion_public_id`, `edificio_public_id`, `ubicacion_codigo`,
`ubicacion_nombre`, `edificio_nombre`, `piso` y `tipo`. No devuelve identificadores
internos, el creador, cuentas, permisos ni credenciales.

El QR, la ubicación y el edificio deben estar activos y el QR no debe haber
vencido. Si no existe se devuelve 404; si no está vigente, 410. Un fallo de BD
produce 503 sin detalles de conexión. Los CRUD de edificios, ubicaciones y QR
continúan siendo exclusivos de administradores.

El frontend guarda este contexto, redirige al login y lo vuelve a validar al
regresar. Después muestra el formulario y valida nuevamente QR, ubicación y
usuario en el servidor al guardar, sin confiar en los datos almacenados en el
navegador. La carga de fotos sigue pendiente.

## Registro de incidencias y consultas del administrador

No requiere nuevas tablas, columnas ni volver a ejecutar el SQL. Utiliza
`public.incidencias` del script 02 y el permiso `INCIDENCIAS/crear` ya definido
en el script 06 para estudiantes, docentes y administradores.

| Operación | Endpoint | Acceso |
| --- | --- | --- |
| Opciones activas del formulario | `GET /api/v1/incidencias/opciones` | ESTUDIANTE, DOCENTE o ADMINISTRADOR con `crear` |
| Registrar desde un QR | `POST /api/v1/incidencias` | Los mismos roles y permiso |
| Listar reportes | `GET /api/v1/incidencias` | ADMINISTRADOR con `leer` |
| Consultar detalle | `GET /api/v1/incidencias/{public_id}` | ADMINISTRADOR con `leer` |

El endpoint de opciones sólo devuelve categorías y prioridades activas y el
estado inicial seleccionado por el servidor. No concede acceso al CRUD de
catálogos. RESPONSABLE u otros roles necesitan además un rol autorizado; tener
permisos generales no evita la comprobación de rol.

### Preparar los catálogos

Desde las pantallas administrativas debe existir al menos una categoría y una
prioridad activas. En Estados de incidencia crea un estado de código `ABIERTA`,
activo y con `es_final=false` (por ejemplo nombre `Abierta`, orden `1`).
Si ya usas otro código inicial, configura `INCIDENCIA_ESTADO_INICIAL=TU_CODIGO`
en el entorno del backend y reinícialo; el valor predeterminado es `ABIERTA`.
No se crean ni se reactivan estados automáticamente. Si no existe el estado
configurado, está inactivo o es final, opciones y nuevos registros devuelven
503 con un mensaje de configuración. Un catálogo vacío impide el envío desde
el frontend hasta que el administrador lo complete.

### Cuerpo de creación

```json
{
  "solicitud_id": "70000000-0000-4000-8000-000000000001",
  "qr_public_id": "70000000-0000-4000-8000-000000000002",
  "categoria_public_id": "70000000-0000-4000-8000-000000000003",
  "prioridad_public_id": "70000000-0000-4000-8000-000000000004",
  "titulo": "Luminaria averiada",
  "descripcion": "La luz del laboratorio no enciende."
}
```

Los UUID son ilustrativos: usa referencias reales y genera un UUID v4 para cada
nuevo envío. Conserva `solicitud_id` y el mismo cuerpo al reintentar una solicitud.
Se guarda como `public_id` de la incidencia y utiliza su restricción única para
evitar duplicados. Un reintento del mismo usuario con el mismo cuerpo devuelve
el reporte existente con 200; un nuevo registro devuelve 201. Reutilizar la
solicitud para otro usuario o contenido devuelve 409 sin exponer el reporte.
También se contempla el conflicto concurrente de dos envíos del mismo UUID.

El servidor genera un folio de 30 caracteres (`IUB-` y UUID codificado en base32),
obtiene el reportante desde la sesión y la ubicación desde el QR. Rechaza campos
como usuario, ubicación manual, folio, estado inicial, fecha de resolución y
duplicado. Título obligatorio de hasta 160 caracteres y descripción obligatoria;
ambos se normalizan quitando espacios exteriores. La incidencia se crea activa,
sin fecha de resolución ni referencia de duplicado.

Cuenta, rol autorizado, permiso, QR, ubicación, edificio, categoría, prioridad y
estado inicial se validan dentro de una transacción. Las filas que autorizan o
definen referencias quedan bloqueadas para lectura durante la escritura. La
vigencia temporal del QR se comprueba también al insertar. Un error revierte la
operación. Los reintentos de un reporte ya confirmado recuperan el resultado
antes de volver a comprobar QR o catálogos que podrían haber cambiado; todavía
exigen una sesión autorizada para crear.

Un QR inexistente devuelve 404; vencido/inactivo o espacio inactivo, 410; categoría
o prioridad inexistentes/inactivas, 422; permiso o cuenta revocados, 403/401;
conflictos, 409; error de PostgreSQL, 503 sin detalles de conexión. Si la conexión
se pierde al confirmar, reintenta con el mismo UUID para conocer el resultado.

### Consultas administrativas

Listado paginado con `page`, `page_size` (hasta 100), `search` (folio, título,
correo o ubicación), `estado` (registro activo/inactivo), `categoria_public_id`,
`prioridad_public_id`, `estado_incidencia_public_id`, `ubicacion_public_id`,
`reportado_por_public_id`, `fecha_desde` y `fecha_hasta` (YYYY-MM-DD).
Las fechas incluyen todo el día en `America/Bogota`; un rango invertido devuelve
422. Orden: creación descendente. Los reportes históricos siguen siendo
consultables aunque sus catálogos o espacios se desactiven.

El listado devuelve resúmenes y el detalle incluye descripción, reportante,
ubicación, categoría, prioridad, avance y fechas. Los bigint internos no se
exponen. Estudiantes y docentes reciben su comprobante al crear; no pueden
consultar el listado ni el detalle administrativos. Esta entrega no agrega
edición, baja, asignación ni cambios de avance de incidencias.

Pruebas: `python -m unittest discover -s tests -v`. Se comprueban transacciones,
reintentos, conflictos, caducidad al insertar, opciones, filtros y matriz de
roles con conexiones simuladas. No se escriben reportes en Neon al probar.
La carga y almacenamiento de fotografías/evidencias continúan pendientes.

## Reportes de incidencias (PDF, Excel y correo)

El modulo vive en `app/api/rutas_reportes.py` y se registra con el prefijo
`/api/v1/reportes`. Usa SQL puro de solo lectura en
`app/repositories/reporte_repo.py`, porque este proyecto no utiliza SQLAlchemy.
La consulta integra `incidencias`, `usuarios`, `ubicaciones`, `edificios`,
`categorias_incidencia`, `prioridades` y `estados_incidencia` mediante JOIN.

**Permisos:** todos los endpoints exigen JWT y el mismo permiso ya existente
`INCIDENCIAS.leer` con rol `ADMINISTRADOR` (`require_admin_permission`). No se crean
roles, modulos ni permisos nuevos y no hace falta migrar la base. Si en el futuro
se desea un permiso exclusivo de reportes, el cambio minimo es agregar el modulo
`REPORTES` y sus filas en `moduloxrol`.

### Endpoints

| Metodo | Ruta | Descripcion |
|---|---|---|
| GET | `/api/v1/reportes/incidencias` | Vista previa paginada, filtros y resumen |
| GET | `/api/v1/reportes/opciones` | Estados, categorias, prioridades, edificios y ubicaciones activos |
| POST | `/api/v1/reportes/incidencias/pdf` | Descarga PDF generado en el servidor |
| POST | `/api/v1/reportes/incidencias/excel` | Descarga `.xlsx` generado en el servidor |
| POST | `/api/v1/reportes/incidencias/enviar-correo` | Genera el archivo y lo adjunta a un correo mediante Brevo |

Filtros: `fecha_inicial` y `fecha_final` obligatorios (YYYY-MM-DD), y opcionales
`categoria_public_id`, `estado_incidencia_public_id`, `prioridad_public_id`,
`edificio_public_id`, `ubicacion_public_id`, `reportado_por_public_id` y `folio`.
La fecha inicial no puede ser posterior a la final. El rango maximo y el tope de
filas se configuran por entorno. La vista previa agrega `page`, `page_size`,
`orden` (`creado`, `folio`, `estado`, `prioridad`, `categoria`, `edificio`) y
`direccion` (`asc`, `desc`). Los UUID enviados se comprueban contra los catalogos
reales antes de consultar.

La respuesta descriptiva no incluye IDs internos ni `public_id`: muestra folio,
titulo, descripcion, fecha, categoria, estado, prioridad, edificio, ubicacion,
piso, tipo, reportante y correo del reportante. Incluye `total`, paginacion y un
resumen por estado, categoria y prioridad.

```http
GET /api/v1/reportes/incidencias?fecha_inicial=2026-01-01&fecha_final=2026-01-31&categoria_public_id=UUID&estado_incidencia_public_id=UUID&page=1&page_size=20
Authorization: Bearer <JWT>
```

```http
POST /api/v1/reportes/incidencias/pdf
Authorization: Bearer <JWT>
Content-Type: application/json

{
  "fecha_inicial": "2026-01-01",
  "fecha_final": "2026-01-31",
  "categoria_public_id": "UUID opcional",
  "estado_incidencia_public_id": "UUID opcional"
}
```

```http
POST /api/v1/reportes/incidencias/enviar-correo
Authorization: Bearer <JWT>
Content-Type: application/json

{
  "destinatario": "destino@example.com",
  "asunto": "Reporte de incidencias",
  "mensaje": "Se adjunta el reporte solicitado.",
  "formato": "pdf",
  "filtros": {
    "fecha_inicial": "2026-01-01",
    "fecha_final": "2026-01-31"
  }
}
```

Respuesta del correo: `{ "mensaje", "destinatario", "formato",
"total_registros", "nombre_archivo" }`. El archivo se genera desde los filtros
validados por el servidor; nunca se aceptan rutas ni archivos del frontend.

### Documentos

El PDF usa ReportLab en orientacion horizontal, encabezado institucional, periodo,
filtros, fecha de generacion, usuario solicitante, tabla con filas repetidas por
pagina, pie y numeracion `Pagina X de Y`. Si se configura un logotipo valido se
inserta automaticamente; no se incluye ninguno inventado.

El Excel usa openpyxl, hoja `Reporte de incidencias`, titulo institucional, metadatos,
encabezados destacados, autofiltro, panel inmovilizado bajo los encabezados, fechas
`DD/MM/YYYY HH:MM`, anchos ajustados y fila final con el total mostrado. Los
archivos se construyen en memoria y se liberan al terminar la respuesta.

Ambos documentos omiten IDs internos. Si no hay resultados se genera el documento
con un mensaje explicito. Si se supera `REPORTS_MAX_EXPORT_ROWS`, la API responde
413 y pide reducir el rango o aplicar mas filtros.

### Configuracion

Variables nuevas en `.env.example` (no sobrescribir el `.env` real):

```text
REPORTS_MAX_EXPORT_ROWS=5000
REPORTS_MAX_RANGE_DAYS=366
REPORTS_MAX_PREVIEW_PAGE_SIZE=100
REPORT_TIMEZONE=America/Bogota
REPORTS_LOGO_PATH=

BREVO_API_KEY=
BREVO_SENDER_EMAIL=
BREVO_SENDER_NAME=Incidencias IUB
BREVO_TIMEOUT=20
```

El correo se envia por la API HTTPS de Brevo, no por SMTP. Esto funciona en el
plan gratuito de Render, que bloquea la salida a los puertos SMTP 25, 465 y 587.
`BREVO_SENDER_EMAIL` debe estar verificado en Brevo. Si falta `BREVO_API_KEY` o el
remitente, el endpoint responde 503. Los errores de red o rechazo de Brevo
responden 502 sin exponer la API key ni respuestas internas. Brevo permite 300
correos diarios en su plan gratuito y el adjunto debe ser menor a 4 MB (el mensaje
total, menor a 20 MB). La ruta sincrona se ejecuta en el threadpool de FastAPI, por
lo que ni la generacion ni el envio bloquean el event loop.

### Dependencias y pruebas

Se agregan `reportlab`, `openpyxl`, `tzdata` y `requests` a `requirements.txt`.

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -p "test_reportes.py" -v
python -m unittest discover -s tests -v
```

Las pruebas cubren filtros, fechas invalidas, filtros inexistentes, 401/403, PDF,
Excel, reporte vacio, correo con Brevo simulado, fallo de Brevo, limite de adjunto,
limite de exportacion y ausencia de IDs internos. No se conecta a Brevo real ni se
escribe en la BD.

## Power BI Secure Embed

La primera fase de integracion expone solo la configuracion de lectura del
informe para que el frontend lo muestre mediante un iframe. No genera tokens,
no usa OAuth de Microsoft, no usa "Publicar en la web", no modifica el informe y
no solicita secretos de Microsoft. La autorizacion real del informe sigue siendo
responsabilidad de Power BI Secure Embed.

`GET /api/v1/powerbi/embed-config` exige JWT y el mismo permiso administrativo
existente: rol `ADMINISTRADOR` + `INCIDENCIAS.leer`
(`require_admin_permission('leer', 'INCIDENCIAS')`). Devuelve 401 sin JWT, 403
sin rol o permiso y 503 si la configuracion falta o es invalida.

Respuesta exitosa:

```json
{
  "report_id": "UUID_DEL_INFORME",
  "workspace_id": "UUID_DEL_WORKSPACE",
  "tenant_id": "UUID_DEL_TENANT",
  "embed_url": "https://app.powerbi.com/reportEmbed?reportId=UUID_DEL_INFORME&autoAuth=true&ctid=UUID_DEL_TENANT"
}
```

Configuracion en `.env` local o en Environment de Render. No se incluyen en el
codigo Python ni se exponen tokens o secretos:

```text
POWERBI_WORKSPACE_ID=UUID_DEL_WORKSPACE
POWERBI_REPORT_ID=UUID_DEL_INFORME
POWERBI_TENANT_ID=UUID_DEL_TENANT
POWERBI_EMBED_URL=https://app.powerbi.com/reportEmbed?reportId=UUID_DEL_INFORME&autoAuth=true&ctid=UUID_DEL_TENANT
```

El backend valida que los tres identificadores sean UUID, que la URL use HTTPS,
que el host sea exactamente `app.powerbi.com`, que la ruta sea `/reportEmbed` y
que `reportId` y `ctid` coincidan con el informe y tenant configurados. Si la
configuracion no cumple, responde 503 sin devolver los valores internos.

Pruebas: `python -m unittest discover -s tests -p "test_powerbi.py" -v`.

## Notificaciones integradas

El registro encola un evento en la misma transacción de PostgreSQL; el trabajador
de FastAPI lo entrega a la auxiliar Express/MySQL con reintentos e idempotencia.
El reportante recibe confirmación y los administradores con permiso de lectura
reciben el aviso de nueva incidencia. No hay llamadas a Express en el POST del
reporte. `GET /api/v1/auth/contexto-notificaciones` valida el acceso vigente para
la auxiliar. La guía de configuración, migraciones y arranque está en
[NOTIFICACIONES.md](NOTIFICACIONES.md).

## Render

La preparacion de produccion esta en [DESPLIEGUE_RENDER.md](DESPLIEGUE_RENDER.md),
[render.yaml](render.yaml) y [.env.render.example](.env.render.example).
Configura el origen HTTPS del frontend en `CORS_ORIGINS`, Neon en `DATABASE_URL`
y el origen de Express en `AUX_API_URL`. Las claves JWT e interna deben coincidir
con la auxiliar. El arranque migra solo la cola 07 y utiliza el `PORT` de Render.
