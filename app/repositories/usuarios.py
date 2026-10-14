"""Consultas y operaciones de persistencia para usuarios."""
from uuid import UUID

import psycopg2

from app.core.database import connection_scope


class UserEmailAlreadyExistsError(Exception):
    """Indica que el correo ya esta registrado."""


class RoleNotFoundError(Exception):
    """Indica que el rol solicitado no existe o esta inactivo."""


class UserRepository:
    """Encapsula el acceso SQL a usuarios, roles y permisos."""

    _PUBLIC_USER_COLUMNS = """
        u.public_id,
        u.correo,
        u.nombre,
        u.apellido,
        u.estado,
        u.creado,
        u.actualizado,
        r.codigo AS rol_codigo,
        r.nombre AS rol_nombre
    """

    def get_for_authentication(self, correo: str) -> dict | None:
        """Obtiene los datos internos necesarios para verificar un login."""
        query = """
            SELECT
                u.id,
                u.public_id,
                u.correo,
                u.nombre,
                u.apellido,
                u.password_hash,
                u.estado,
                r.id AS rol_id,
                r.codigo AS rol_codigo,
                r.nombre AS rol_nombre,
                r.estado AS rol_estado
            FROM usuarios AS u
            JOIN roles AS r ON r.id = u.rol_id
            WHERE lower(btrim(u.correo)) = lower(btrim(%s))
              AND u.estado = TRUE
              AND r.estado = TRUE
        """

        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute(query, (correo,))
                row = cursor.fetchone()
        return dict(row) if row else None

    def get_authenticated_context(self, public_id: UUID) -> dict | None:
        """Obtiene el contexto publico y el rol interno de un usuario activo."""
        query = f"""
            SELECT
                {self._PUBLIC_USER_COLUMNS},
                r.id AS rol_id
            FROM usuarios AS u
            JOIN roles AS r ON r.id = u.rol_id
            WHERE u.public_id = %s
              AND u.estado = TRUE
              AND r.estado = TRUE
        """

        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute(query, (str(public_id),))
                row = cursor.fetchone()
        return self._to_public_user(row, include_role_id=True) if row else None

    def list_users(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        estado: bool | None = None,
    ) -> tuple[list[dict], int]:
        """Devuelve usuarios publicos y el total correspondiente a los filtros."""
        filters = ["1 = 1"]
        parameters: list[object] = []

        if search:
            search_pattern = f"%{search.strip().lower()}%"
            filters.append(
                "(lower(u.correo) LIKE %s OR lower(u.nombre) LIKE %s "
                "OR lower(u.apellido) LIKE %s)"
            )
            parameters.extend([search_pattern] * 3)
        if estado is not None:
            filters.append("u.estado = %s")
            parameters.append(estado)

        where_clause = " AND ".join(filters)
        count_query = f"""
            SELECT COUNT(*) AS total
            FROM usuarios AS u
            JOIN roles AS r ON r.id = u.rol_id
            WHERE {where_clause}
        """
        data_query = f"""
            SELECT {self._PUBLIC_USER_COLUMNS}
            FROM usuarios AS u
            JOIN roles AS r ON r.id = u.rol_id
            WHERE {where_clause}
            ORDER BY u.creado DESC, u.id DESC
            LIMIT %s OFFSET %s
        """

        offset = (page - 1) * page_size
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute(count_query, tuple(parameters))
                total = int(cursor.fetchone()["total"])
                cursor.execute(data_query, tuple(parameters + [page_size, offset]))
                rows = cursor.fetchall()

        return [self._to_public_user(row) for row in rows], total

    def create_user(
        self,
        *,
        correo: str,
        nombre: str,
        apellido: str,
        password_hash: str,
        rol_codigo: str,
    ) -> dict:
        """Crea una cuenta y devuelve solo su representacion publica."""
        role_query = """
            SELECT id
            FROM roles
            WHERE codigo = %s
              AND estado = TRUE
        """
        insert_query = """
            INSERT INTO usuarios (rol_id, correo, nombre, apellido, password_hash)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING public_id
        """
        normalized_email = correo.strip().lower()
        normalized_role = rol_codigo.strip().upper()

        try:
            with connection_scope() as connection:
                with connection.cursor() as cursor:
                    cursor.execute(role_query, (normalized_role,))
                    role = cursor.fetchone()
                    if role is None:
                        raise RoleNotFoundError(normalized_role)

                    cursor.execute(
                        insert_query,
                        (
                            role["id"],
                            normalized_email,
                            nombre.strip(),
                            apellido.strip(),
                            password_hash,
                        ),
                    )
                    public_id = cursor.fetchone()["public_id"]

                    cursor.execute(
                        f"""
                            SELECT {self._PUBLIC_USER_COLUMNS}
                            FROM usuarios AS u
                            JOIN roles AS r ON r.id = u.rol_id
                            WHERE u.public_id = %s
                        """,
                        (str(public_id),),
                    )
                    created_user = cursor.fetchone()

                # La cuenta y su lectura de respuesta se confirman juntas.
                connection.commit()
        except psycopg2.errors.UniqueViolation as exc:
            raise UserEmailAlreadyExistsError(normalized_email) from exc

        return self._to_public_user(created_user)

    def has_permission(self, *, role_id: int, module_code: str, permission: str) -> bool:
        """Comprueba un permiso activo usando una columna previamente validada."""
        permission_columns = {
            "leer": "puede_leer",
            "crear": "puede_crear",
            "actualizar": "puede_actualizar",
            "eliminar": "puede_eliminar",
        }
        permission_column = permission_columns.get(permission)
        if permission_column is None:
            raise ValueError("Permiso no soportado")

        query = f"""
            SELECT 1
            FROM moduloxrol AS mr
            JOIN roles AS r ON r.id = mr.rol_id
            JOIN modulos AS m ON m.id = mr.modulo_id
            WHERE mr.rol_id = %s
              AND m.codigo = %s
              AND mr.estado = TRUE
              AND r.estado = TRUE
              AND m.estado = TRUE
              AND mr.{permission_column} = TRUE
        """

        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute(query, (role_id, module_code))
                return cursor.fetchone() is not None

    @staticmethod
    def _to_public_user(row: dict, *, include_role_id: bool = False) -> dict:
        """Mapea una fila SQL a la forma publica esperada por los esquemas."""
        public_user = {
            "public_id": row["public_id"],
            "correo": row["correo"],
            "nombre": row["nombre"],
            "apellido": row["apellido"],
            "rol": {
                "codigo": row["rol_codigo"],
                "nombre": row["rol_nombre"],
            },
            "estado": row["estado"],
            "creado": row["creado"],
            "actualizado": row["actualizado"],
        }
        if include_role_id:
            # Este campo solo sirve para autorizacion interna y no es un DTO publico.
            public_user["rol_id"] = row["rol_id"]
        return public_user
