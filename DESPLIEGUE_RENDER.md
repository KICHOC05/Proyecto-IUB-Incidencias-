# API principal en Render

Usa `render.yaml` o crea un Web Service Python con raiz en esta carpeta.
Importa `.env.render.example` en Environment solo despues de reemplazar sus
marcadores; conserva tu `.env` local para desarrollo.

- Build: `pip install -r requirements.txt`.
- Start: `python scripts/migrar_notificaciones.py && python -m uvicorn main:app --host 0.0.0.0 --port $PORT`.
- Health: `/health`; PostgreSQL: `/health/database`.
- `DATABASE_URL`: Neon/PostgreSQL con TLS, no MySQL.
- `CORS_ORIGINS`: origen HTTPS exacto del frontend; varios separados por coma.
- `AUX_API_URL`: origen HTTPS de la auxiliar, sin `/api/v1`.
- `JWT_SECRET_KEY`: misma clave que en Express.
- `AUX_SERVICE_KEY`: misma clave interna que en Express, distinta de JWT.
- `ENVIRONMENT=production`, `JWT_ALGORITHM=HS256`.
- `BREVO_API_KEY`: API key v3 de Brevo, creada en SMTP & API > API Keys.
- `BREVO_SENDER_EMAIL`: remitente verificado en Brevo.
- `BREVO_SENDER_NAME`: nombre visible del remitente, por ejemplo `Incidencias IUB`.
- `BREVO_TIMEOUT`: `20` segundos.

El correo de reportes usa la API HTTPS de Brevo, no SMTP. El plan gratuito de
Render bloquea los puertos SMTP 25, 465 y 587, pero permite HTTPS. Verifica el
remitente en Brevo antes de desplegar; el plan gratuito permite 300 correos al dia
y el adjunto debe ser menor a 4 MB.

La migracion de inicio solo aplica el modulo incremental 07; no repite 01-06.
Durante la configuracion puedes mantener `AUX_NOTIFICATIONS_ENABLED=false`;
activala con redeploy cuando la auxiliar este lista. No uses localhost ni
comodines en CORS de produccion. Las peticiones entre servidores no necesitan
agregar el origen de la auxiliar a CORS.

No fijes PORT: Render lo asigna. Si usas este repo dentro de un monorepo, configura
Root Directory con su ruta relativa. Las plantillas usan Free para pruebas;
para procesar la cola continuamente FastAPI debe permanecer activo.

[Variables y secretos de Render](https://render.com/docs/configure-environment-variables)
