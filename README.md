# IUB Incidencias API

Estructura inicial de una API en FastAPI basada en el ejemplo `api2026`. Incluye configuración de PostgreSQL, comprobación de salud y el esquema SQL inicial.

## Estructura

```text
api2026_iub/
├── app/
│   ├── api/              # Rutas HTTP
│   ├── core/             # Conexión y configuración
│   ├── models/           # Modelos de datos (siguiente etapa)
│   └── repositories/     # Consultas SQL (siguiente etapa)
├── database/
│   └── 01_schema.sql     # Esquema principal PostgreSQL
├── main.py
├── requirements.txt
├── .env                  # Configuración local solicitada; excluida de Git
└── .env.example
```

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

3. Revisa que `DATABASE_URL` esté configurada en `.env`. El ZIP incluye el archivo local con la conexión solicitada; no lo subas a Git ni lo compartas públicamente. `.gitignore` ya excluye `.env` de Git.
4. Ejecuta `database/01_schema.sql` una sola vez contra la base que usarás. Puedes pegar el contenido en Neon SQL Editor o abrirlo en pgAdmin conectado a esa base. El script crea las tablas de IUB Incidencias y datos iniciales; no crea la base de datos ni se ejecuta automáticamente al iniciar FastAPI.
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
`render.yaml`. Antes de iniciar la API en producción, ejecuta
`database/01_schema.sql` contra la base PostgreSQL y, si es necesario, crea el
primer administrador con `python scripts/crear_admin_inicial.py`.

## Comprobaciones

- `GET /`: confirma que FastAPI inició.
- `GET /health`: confirma que la API responde.
- `GET /health/database`: ejecuta una consulta de solo lectura y confirma la conexión PostgreSQL. Si falla, comprueba `.env`, el acceso de red y que la base esté disponible.

Esta es la estructura inicial: todavía no expone datos de incidencias ni implementa login/JWT. Esos módulos deben agregarse antes de permitir consultas o cambios de reportes.
