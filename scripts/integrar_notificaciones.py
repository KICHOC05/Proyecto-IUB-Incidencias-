"""Prepara migraciones y .env locales; nunca imprime secretos ni cambia roles."""
import os
from pathlib import Path
import secrets
import subprocess
import sys
from dotenv import dotenv_values, set_key

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / 'api2026_iub'
AUX = ROOT / 'auxiliary_api_iub_incidencias'
FRONT = ROOT / 'sveltkit_practica1/my-app'
sys.path.insert(0, str(BACKEND))


def main():
    backend_env, aux_env = BACKEND / '.env', AUX / '.env'
    main_config, aux_config = dotenv_values(backend_env), dotenv_values(aux_env)
    if not main_config.get('DATABASE_URL') or not main_config.get('JWT_SECRET_KEY'):
        raise RuntimeError('Completa DATABASE_URL y JWT_SECRET_KEY del backend antes de integrar.')
    if not all(aux_config.get(key) for key in ['MYSQL_HOST', 'MYSQL_DATABASE', 'MYSQL_USER']):
        raise RuntimeError('Completa las variables MYSQL del .env auxiliar; no las pegues en el chat.')
    from scripts.migrar_notificaciones import main as migrate_postgres
    migrate_postgres()
    child_env = os.environ.copy()
    child_env.update({key: value for key, value in aux_config.items() if value is not None})
    result = subprocess.run(['node', 'scripts/migrate-notifications.js'], cwd=AUX, env=child_env, capture_output=True, text=True, timeout=90)
    if result.returncode:
        raise RuntimeError('No se pudo migrar MySQL. Revisa su conexion y ejecuta npm run db:migrate en la auxiliar.')
    key = main_config.get('AUX_SERVICE_KEY') or aux_config.get('AUX_SERVICE_KEY') or secrets.token_urlsafe(48)
    if len(key) < 32:
        key = secrets.token_urlsafe(48)
    updates = {
        backend_env: {'AUX_API_URL': main_config.get('AUX_API_URL') or 'http://127.0.0.1:3000', 'AUX_SERVICE_KEY': key, 'AUX_NOTIFICATIONS_ENABLED': 'true'},
        aux_env: {'AUX_SERVICE_KEY': key, 'JWT_SECRET_KEY': main_config['JWT_SECRET_KEY'], 'JWT_ALGORITHM': 'HS256',
                  'FASTAPI_URL': aux_config.get('FASTAPI_URL') or 'http://127.0.0.1:8000'},
        FRONT / '.env': {'PUBLIC_AUX_API_BASE_URL': 'http://127.0.0.1:3000'},
    }
    origins = set(['http://localhost:5173', 'http://127.0.0.1:5173'])
    for value in [main_config.get('CORS_ORIGINS', ''), aux_config.get('CORS_ORIGINS', '')]:
        origins.update(item.strip().rstrip('/') for item in value.split(',') if item.strip() and item.strip() != '*')
    updates[aux_env]['CORS_ORIGINS'] = ','.join(sorted(origins))
    for target, values in updates.items():
        target.touch(exist_ok=True)
        for name, value in values.items():
            set_key(str(target), name, value, quote_mode='never')
    print('MySQL preparado; JWT y canal interno sincronizados sin mostrar secretos.')
    print('Frontend configurado para la auxiliar local. Reinicia FastAPI, Express y SvelteKit.')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        from app.core.database import database_error_message
        print(str(exc) if isinstance(exc, RuntimeError) else database_error_message(exc), file=sys.stderr)
        sys.exit(1)
