from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import CORS_ORIGINS
from app.services.notificaciones import notification_lifespan
from app.api import rutas_auth, rutas_salud, rutas_usuarios
from app.api import rutas_edificios, rutas_ubicaciones, rutas_qr_ubicacion
from app.api import rutas_roles, rutas_modulos, rutas_usuario_rol, rutas_moduloxrol
from app.api import rutas_categorias_incidencia, rutas_prioridades, rutas_estados_incidencia
from app.api import rutas_incidencias, rutas_reportes
from app.api import rutas_asignaciones
from app.api import rutas_notificacion_contexto
from app.api import rutas_powerbi

tags_metadata = [
    {"name": "Incidencias", "description": "Registro desde QR y consultas administrativas."},
    {"name": "Asignaciones", "description": "Asignacion, toma, cambio de estado, historial y consultas de gestion."},
    {"name": "Reportes", "description": "Consulta filtrada y exportacion de incidencias en PDF, Excel y correo."},
    {"name": "Power BI", "description": "Configuracion Secure Embed del informe, exclusiva de administradores."},
    {"name": "Categorias de incidencia", "description": "Catalogo exclusivo de administradores."},
    {"name": "Prioridades", "description": "Administra el administrador; estudiantes y docentes consultan opciones activas."},
    {"name": "Estados de incidencia", "description": "Catalogo de estados de avance, exclusivo de administradores."},
    {"name": "Roles", "description": "CRUD administrativo de roles."},
    {"name": "Modulos", "description": "CRUD administrativo de modulos."},
    {"name": "Usuarios y roles", "description": "Asignaciones de roles a usuarios (usuario_rol)."},
    {"name": "Permisos por rol", "description": "Matriz de permisos de cada rol sobre un modulo (moduloxrol)."},
    {"name": "Edificios", "description": "CRUD de edificios, exclusivo para administradores."},
    {"name": "Ubicaciones", "description": "CRUD de ubicaciones y su edificio, exclusivo para administradores."},
    {"name": "QR de ubicacion", "description": "CRUD de metadatos QR y vigencia, exclusivo para administradores."},
    {
        "name": "Autenticacion",
        "description": "Inicio de sesion y consulta del usuario autenticado.",
    },
    {
        "name": "Usuarios",
        "description": "Operaciones administrativas sobre cuentas de usuario.",
    },
    {
        "name": "Salud",
        "description": "Comprobaciones de disponibilidad de la API y PostgreSQL.",
    },
]

app = FastAPI(
    lifespan=notification_lifespan,
    title="IUB Incidencias API",
    description=(
        "API para el registro y seguimiento de incidencias del campus. "
        "Las rutas protegidas usan JWT mediante OAuth2 Bearer."
    ),
    version="0.1.0",
    openapi_tags=tags_metadata,
    swagger_ui_parameters={
        # Conserva el token al recargar Swagger durante el desarrollo.
        "persistAuthorization": True,
        "displayRequestDuration": True,
    },
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
    expose_headers=["Content-Disposition", "X-Total-Registros"],
)

app.include_router(rutas_salud.router)
app.include_router(rutas_auth.router, prefix="/api/v1")
app.include_router(rutas_notificacion_contexto.router, prefix="/api/v1")
app.include_router(rutas_usuarios.router, prefix="/api/v1")
app.include_router(rutas_roles.router, prefix="/api/v1")
app.include_router(rutas_modulos.router, prefix="/api/v1")
app.include_router(rutas_usuario_rol.router, prefix="/api/v1")
app.include_router(rutas_moduloxrol.router, prefix="/api/v1")
app.include_router(rutas_categorias_incidencia.router, prefix="/api/v1")
app.include_router(rutas_prioridades.router, prefix="/api/v1")
app.include_router(rutas_estados_incidencia.router, prefix="/api/v1")
app.include_router(rutas_asignaciones.router, prefix="/api/v1")
app.include_router(rutas_incidencias.router, prefix="/api/v1")
app.include_router(rutas_reportes.router, prefix="/api/v1")
app.include_router(rutas_powerbi.router, prefix="/api/v1")
app.include_router(rutas_edificios.router, prefix="/api/v1")
app.include_router(rutas_ubicaciones.router, prefix="/api/v1")
app.include_router(rutas_qr_ubicacion.router, prefix="/api/v1")
app.include_router(rutas_qr_ubicacion.scan_router, prefix="/api/v1")


@app.get("/", tags=["Inicio"])
def inicio():
    return {"mensaje": "IUB Incidencias API está en línea"}
