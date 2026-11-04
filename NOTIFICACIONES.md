# Notificaciones IUB: integración completa

La campana del header y `/notificaciones` utilizan el login JWT existente. La
configuración local y las migraciones incrementales ya fueron preparadas sin
mostrar claves ni enviar avisos a usuarios reales durante las pruebas.

```mermaid
flowchart LR
  F[Frontend SvelteKit] -->|Login y registro| A[FastAPI]
  A --> P[(PostgreSQL: incidencias y cola)]
  P --> W[Trabajador de FastAPI]
  W -->|Evento y clave privada| E[Express auxiliar]
  E --> M[(MySQL: avisos y lectura)]
  F -->|JWT: consultar, leer, archivar| E
  E -->|Validar cuenta y permisos| A
```

## Iniciar en local

Reinicia los tres servidores en terminales independientes:

```powershell
cd "C:\Users\chris\projects\Proyectos IUB\api2026_iub"
python -m uvicorn main:app --reload
```

```powershell
cd "C:\Users\chris\projects\Proyectos IUB\auxiliary_api_iub_incidencias"
npm run dev
```

```powershell
cd "C:\Users\chris\projects\Proyectos IUB\sveltkit_practica1\my-app"
npm run dev
```

Al registrar una incidencia nueva, el reportante recibe la confirmación y cada
administrador activo con permiso `INCIDENCIAS/leer` recibe un aviso. Si el
reportante es administrador recibe sólo su confirmación personal, sin otro aviso
administrativo del mismo reporte. No se notifican masivamente incidencias históricas.

El trabajador se inicia dentro de FastAPI; no requiere una cuarta terminal.
Reintenta la entrega cuando Express/MySQL no están disponibles, con espera
creciente de hasta cinco minutos. El frontend consulta el contador cada 30
segundos y ofrece actualización manual. Se pausa al ocultar la pestaña y se
detiene al cerrar sesión.

## Entrega persistente y sin duplicados

`api2026_iub/database/07_notificaciones_outbox.sql` añade únicamente la cola de
salida de PostgreSQL. Incidencia y evento se guardan en la misma transacción.
El POST del reporte no llama a Express: una caída de la auxiliar no impide
registrar incidencias. Los trabajadores se coordinan con `FOR UPDATE SKIP LOCKED`.

Express confirma evento y avisos en una transacción MySQL. Una entrega repetida
no duplica filas ni restaura avisos archivados o leídos. El mismo UUID con otro
contenido devuelve 409. Si se pierde la respuesta, FastAPI puede volver a enviar
el mismo evento con seguridad.

`npm run db:migrate` en la auxiliar crea tablas base ausentes sin borrar las
existentes, añade `leida_en`, `evento_public_id`, `tipo_destinatario`, unicidad por
evento/destinatario y la tabla `eventos_notificacion`. Inserta sólo las plantillas
faltantes `INCIDENCIA_REGISTRADA` y `NUEVA_INCIDENCIA`, que deben estar activas.
No sobrescribe personalizaciones de plantillas ya existentes.

Lectura y archivo son independientes: `leida_en=null` significa no leída;
archivar cambia `estado=0`. Los avisos heredados conservan su propietario y se
consideran personales, sin lectura registrada. El canal integrado es `WEB`:
bandeja dentro de la app. No se configuró un proveedor de correo o push.

## Sesión y permisos

Express valida firma, vencimiento y tipo del JWT y consulta en cada petición
`GET /api/v1/auth/contexto-notificaciones`. FastAPI devuelve el UUID vigente y
si conserva acceso administrativo a incidencias. No hay consulta directa de
Express a PostgreSQL. Los avisos administrativos, sus contadores y acciones se
filtran de nuevo al revocar rol o permiso. Una cuenta desactivada no puede leer
avisos con un token antiguo.

El navegador sólo puede consultar y modificar avisos propios. Los destinatarios
del evento se determinan en FastAPI, y el canal interno usa `AUX_SERVICE_KEY`,
distinta de la clave JWT y nunca enviada al frontend. Un 401/503 de la auxiliar
no borra el login principal. Al cambiar de usuario se abortan las consultas y
se descartan respuestas tardías del usuario anterior.

## Configuración y despliegue

| Servicio | Variables |
| --- | --- |
| FastAPI | `AUX_NOTIFICATIONS_ENABLED=true`, `AUX_API_URL`, `AUX_SERVICE_KEY` |
| Express | `MYSQL_*`, `FASTAPI_URL`, `AUX_SERVICE_KEY`, `CORS_ORIGINS` |
| Ambas APIs | Misma `JWT_SECRET_KEY` y `JWT_ALGORITHM=HS256` |
| SvelteKit | `PUBLIC_AUX_API_BASE_URL` (origen público de Express) |

En local las APIs usan `http://127.0.0.1:8000` y `http://127.0.0.1:3000`.
`PUBLIC_AUX_API_BASE_URL` vacía desactiva la campana y la consulta automática.
Las variables públicas son estáticas: reinicia Vite y recompila al cambiarlas.
CORS en ambas APIs debe incluir el origen real del frontend.

Para repetir la preparación local ejecuta desde el backend:
`python scripts/integrar_notificaciones.py`. Aplica sólo la migración 07 de
PostgreSQL, la migración auxiliar y sincroniza los `.env` sin imprimir secretos.
No vuelve a ejecutar los módulos 01-06 ni cambia roles o datos de incidencias.

En otros entornos ejecuta por separado `python scripts/migrar_notificaciones.py`
y `npm run db:migrate`, y configura las variables reales. Activa la cola después
de migrar. Las URLs entre servidores pueden ser internas; la URL pública de
SvelteKit debe poder abrirse desde el navegador. El Dockerfile del frontend
acepta `--build-arg PUBLIC_AUX_API_BASE_URL=https://tu-auxiliar.example`.
La auxiliar incluye Dockerfile y excluye `.env` del contexto de construcción.

## Endpoints

| Endpoint auxiliar | Función |
| --- | --- |
| `GET /api/v1/aux/notificaciones/resumen` | Contadores propios |
| `GET /api/v1/aux/notificaciones` | Lista propia: `limit`, `offset`, `solo_no_leidas` |
| `GET /api/v1/aux/notificaciones/{publicId}` | Detalle propio activo |
| `PATCH /api/v1/aux/notificaciones/{publicId}/lectura` | `{"leida":true}` o `false` |
| `PATCH /api/v1/aux/notificaciones/{publicId}/estado` | `{"estado":0}` para archivar |
| `POST /api/v1/aux/interno/eventos/incidencia-creada` | Sólo servidores con clave privada |

La interfaz usa GET y PATCH. Los endpoints heredados de creación personal e
intentos permanecen disponibles; no envían avisos a terceros ni correos. Los
avisos de incidencias se generan a partir de eventos confirmados en FastAPI.

## Verificación

- Backend: `python -m unittest discover -s tests -v`.
- Auxiliar: `npm test`, HTTP/autenticación y transacciones simulados.
- SQL real MySQL: `node scripts/verificar-notificaciones.js`, con UUID de prueba
  dentro de una transacción que se revierte; no conserva ni envía avisos.
- Frontend: `npm run build`, las cinco suites existentes y
  `npm run test:notificaciones` con la app iniciada. Ambas APIs están interceptadas.

La suite nueva verifica campana, lectura, archivo, paginación, actualización,
errores, cambio de cuenta, enlaces administrativos y tamaños móviles. No modifica
las bases. Las fotos de evidencia y los eventos de asignación/cambio de avance
siguen pendientes de sus respectivos módulos.
