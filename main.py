from fastapi import FastAPI
from app.api import ruta_auth, ruta_salud, ruta_usuarios

tags_metadata = [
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

app.include_router(ruta_salud.router)
app.include_router(ruta_auth.router, prefix="/api/v1")
app.include_router(ruta_usuarios.router, prefix="/api/v1")


@app.get("/", tags=["Inicio"])
def inicio():
    return {"mensaje": "IUB Incidencias API está en línea"}
