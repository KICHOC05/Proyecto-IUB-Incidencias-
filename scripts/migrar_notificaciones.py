"""Aplica solo la migracion incremental 07; no modifica modulos anteriores."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.database import connection_scope, database_error_message


def main():
    sql = (Path(__file__).resolve().parents[1] / 'database/07_notificaciones_outbox.sql').read_text(encoding='utf-8')
    with connection_scope() as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql)
        connection.commit()
    print('Cola de notificaciones preparada. No se modificaron los modulos 01-06.')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(database_error_message(exc), file=sys.stderr)
        sys.exit(1)
