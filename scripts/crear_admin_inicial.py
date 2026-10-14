"""Crea el primer administrador de forma interactiva y de uso unico."""
from getpass import getpass
from pathlib import Path
import sys

# Permite ejecutar el archivo directamente desde la raiz del proyecto.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import psycopg2

from app.core.database import connection_scope
from app.core.security import hash_password
from app.schemas.users import UserCreate


def main() -> None:
    """Valida el entorno y registra una cuenta ADMINISTRADOR inicial."""
    correo = input("Correo del administrador: ")
    nombre = input("Nombre: ")
    apellido = input("Apellido: ")
    password = getpass("Contrasena (no se mostrara): ")
    password_confirmation = getpass("Confirma la contrasena: ")

    if password != password_confirmation:
        raise SystemExit("Las contrasenas no coinciden.")

    # Reutiliza las mismas validaciones de la API antes de tocar la base.
    data = UserCreate(
        correo=correo,
        nombre=nombre,
        apellido=apellido,
        password=password,
        rol_codigo="ADMINISTRADOR",
    )

    try:
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) AS total FROM usuarios")
                total_users = int(cursor.fetchone()["total"])
                if total_users > 0:
                    raise SystemExit(
                        "El bootstrap fue cancelado: ya existen usuarios registrados."
                    )

                cursor.execute(
                    """
                    SELECT id
                    FROM roles
                    WHERE codigo = 'ADMINISTRADOR'
                      AND estado = TRUE
                    """
                )
                role = cursor.fetchone()
                if role is None:
                    raise SystemExit(
                        "No existe un rol ADMINISTRADOR activo. Ejecuta primero el esquema SQL."
                    )

                cursor.execute(
                    """
                    INSERT INTO usuarios (
                        rol_id,
                        correo,
                        nombre,
                        apellido,
                        password_hash
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING public_id
                    """,
                    (
                        role["id"],
                        str(data.correo),
                        data.nombre,
                        data.apellido,
                        hash_password(data.password),
                    ),
                )
                public_id = cursor.fetchone()["public_id"]

            connection.commit()
    except psycopg2.errors.UniqueViolation as exc:
        raise SystemExit("No se pudo crear el administrador: el correo ya existe.") from exc
    except psycopg2.Error as exc:
        raise SystemExit("No se pudo conectar o escribir en PostgreSQL.") from exc

    print(f"Administrador creado correctamente. public_id={public_id}")


if __name__ == "__main__":
    main()
