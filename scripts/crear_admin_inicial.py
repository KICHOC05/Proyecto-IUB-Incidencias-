"""Crea el primer administrador de forma interactiva y de uso unico."""
import argparse
from getpass import getpass
from pathlib import Path
import sys

# Permite ejecutar el archivo directamente desde la raiz del proyecto.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import psycopg2

from app.core.database import connection_scope, database_error_message
from app.core.security import hash_password
from app.models.usuario import UserCreate


def verify_database_connection() -> None:
    """Comprueba conexion y campos del modulo 01 sin leer cuentas ni escribir."""
    with connection_scope() as connection:
        connection.set_session(readonly=True)
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT u.nombres, u.apellidos, u.contrasena_hash,
                       ur.usuario_id, r.codigo, m.codigo, mr.puede_editar
                FROM public.usuarios AS u
                LEFT JOIN public.usuario_rol AS ur ON ur.usuario_id = u.id
                LEFT JOIN public.roles AS r ON r.id = ur.rol_id
                LEFT JOIN public.moduloxrol AS mr ON mr.rol_id = r.id
                LEFT JOIN public.modulos AS m ON m.id = mr.modulo_id
                LIMIT 0
                """
            )


def main() -> None:
    """Valida el entorno y registra una cuenta ADMINISTRADOR inicial."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verificar", action="store_true",
        help="Comprueba la conexion y el esquema de solo lectura, sin crear usuarios.",
    )
    args = parser.parse_args()
    try:
        verify_database_connection()
    except (psycopg2.Error, RuntimeError) as exc:
        raise SystemExit(database_error_message(exc)) from exc
    if args.verificar:
        print("Conexion y estructura de usuarios y permisos correctas. No se modificaron datos.")
        return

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
                cursor.execute("SELECT COUNT(*) AS total FROM public.usuarios")
                total_users = int(cursor.fetchone()["total"])
                if total_users > 0:
                    raise SystemExit(
                        "El bootstrap fue cancelado: ya existen usuarios registrados."
                    )

                cursor.execute(
                    """
                    SELECT id
                    FROM public.roles
                    WHERE codigo = 'ADMINISTRADOR'
                      AND estado = TRUE
                    """
                )
                role = cursor.fetchone()
                if role is None:
                    raise SystemExit(
                        "No existe un rol ADMINISTRADOR activo. Verifica que se haya "
                        "cargado 06_roles_permisos_iniciales.sql y que el rol este activo."
                    )

                cursor.execute(
                    """
                    INSERT INTO public.usuarios (
                        correo,
                        nombres,
                        apellidos,
                        contrasena_hash
                    )
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, public_id
                    """,
                    (
                        str(data.correo),
                        data.nombre,
                        data.apellido,
                        hash_password(data.password),
                    ),
                )
                created_user = cursor.fetchone()
                public_id = created_user["public_id"]
                cursor.execute(
                    "INSERT INTO public.usuario_rol (usuario_id, rol_id) VALUES (%s, %s)",
                    (created_user["id"], role["id"]),
                )

            connection.commit()
    except psycopg2.errors.UniqueViolation as exc:
        raise SystemExit("No se pudo crear el administrador: el correo ya existe.") from exc
    except (psycopg2.Error, RuntimeError) as exc:
        raise SystemExit(database_error_message(exc)) from exc

    print(f"Administrador creado correctamente. public_id={public_id}")


if __name__ == "__main__":
    main()
