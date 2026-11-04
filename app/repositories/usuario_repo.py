"""Consultas del modulo usuarios y permisos del esquema PostgreSQL v2."""
from uuid import UUID

import psycopg2

from app.core.database import connection_scope


class UserEmailAlreadyExistsError(Exception):
    """El correo ya esta registrado."""


class RoleNotFoundError(Exception):
    """Un rol solicitado no existe o esta inactivo."""


class UserNotFoundError(Exception):
    """No existe una cuenta con el UUID publico solicitado."""


class UserRepository:
    """Acceso SQL a usuarios, usuario_rol, roles, modulos y moduloxrol."""

    _PUBLIC_USER_COLUMNS = """
        u.public_id,
        u.correo,
        u.nombres AS nombre,
        u.apellidos AS apellido,
        u.estado,
        u.creado,
        u.actualizado,
        COALESCE((
            SELECT jsonb_agg(
                jsonb_build_object('codigo', r.codigo, 'nombre', r.nombre)
                ORDER BY r.codigo
            )
            FROM public.usuario_rol AS ur
            JOIN public.roles AS r ON r.id = ur.rol_id
            WHERE ur.usuario_id = u.id AND ur.estado = TRUE AND r.estado = TRUE
        ), '[]'::jsonb) AS roles
    """

    _HAS_ACTIVE_ROLE = """
        EXISTS (
            SELECT 1
            FROM public.usuario_rol AS ur
            JOIN public.roles AS r ON r.id = ur.rol_id
            WHERE ur.usuario_id = u.id AND ur.estado = TRUE AND r.estado = TRUE
        )
    """

    def get_for_authentication(self, correo: str) -> dict | None:
        """Exige una cuenta activa con al menos un rol activo vinculado."""
        query = f"""
            SELECT u.public_id, u.contrasena_hash
            FROM public.usuarios AS u
            WHERE lower(u.correo) = %s
              AND u.estado = TRUE AND {self._HAS_ACTIVE_ROLE}
        """
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute(query, (correo.strip().lower(),))
                row = cursor.fetchone()
        return dict(row) if row else None

    def get_authenticated_context(self, public_id: UUID) -> dict | None:
        """Consulta roles actuales e incluye el id interno para autorizar."""
        query = f"""
            SELECT {self._PUBLIC_USER_COLUMNS}, u.id AS usuario_id
            FROM public.usuarios AS u
            WHERE u.public_id = %s
              AND u.estado = TRUE AND {self._HAS_ACTIVE_ROLE}
        """
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute(query, (str(public_id),))
                row = cursor.fetchone()
        if row is None:
            return None
        return {**self._to_public_user(row), "usuario_id": row["usuario_id"]}

    def list_users(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        estado: bool | None = None,
    ) -> tuple[list[dict], int]:
        """Pagina cada cuenta una vez, aunque tenga varios roles o ninguno."""
        filters = ["1 = 1"]
        parameters: list[object] = []
        if search:
            search_pattern = f"%{search.strip().lower()}%"
            filters.append(
                "(lower(u.correo) LIKE %s OR lower(u.nombres) LIKE %s "
                "OR lower(u.apellidos) LIKE %s)"
            )
            parameters.extend([search_pattern] * 3)
        if estado is not None:
            filters.append("u.estado = %s")
            parameters.append(estado)
        where_clause = " AND ".join(filters)

        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"SELECT COUNT(*) AS total FROM public.usuarios AS u WHERE {where_clause}",
                    tuple(parameters),
                )
                total = int(cursor.fetchone()["total"])
                cursor.execute(
                    f"""
                        SELECT {self._PUBLIC_USER_COLUMNS}
                        FROM public.usuarios AS u
                        WHERE {where_clause}
                        ORDER BY u.creado DESC, u.id DESC
                        LIMIT %s OFFSET %s
                    """,
                    tuple(parameters + [page_size, (page - 1) * page_size]),
                )
                rows = cursor.fetchall()
        return [self._to_public_user(row) for row in rows], total

    def create_user(
        self,
        *,
        correo: str,
        nombre: str,
        apellido: str,
        password_hash: str,
        rol_codigos: list[str],
    ) -> dict:
        """Crea la cuenta y todos sus vinculos de rol en una transaccion."""
        normalized_email = correo.strip().lower()
        normalized_roles = sorted({code.strip().upper() for code in rol_codigos})
        if not normalized_roles:
            raise RoleNotFoundError("Se requiere al menos un rol")
        try:
            with connection_scope() as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                            SELECT id, codigo FROM public.roles
                            WHERE codigo = ANY(%s) AND estado = TRUE
                            ORDER BY codigo FOR SHARE
                        """,
                        (normalized_roles,),
                    )
                    roles = cursor.fetchall()
                    missing = set(normalized_roles) - {role["codigo"] for role in roles}
                    if missing:
                        raise RoleNotFoundError(", ".join(sorted(missing)))
                    cursor.execute(
                        """
                            INSERT INTO public.usuarios (correo, nombres, apellidos, contrasena_hash)
                            VALUES (%s, %s, %s, %s) RETURNING id
                        """,
                        (normalized_email, nombre.strip(), apellido.strip(), password_hash),
                    )
                    user_id = cursor.fetchone()["id"]
                    cursor.executemany(
                        "INSERT INTO public.usuario_rol (usuario_id, rol_id) VALUES (%s, %s)",
                        [(user_id, role["id"]) for role in roles],
                    )
                    cursor.execute(
                        f"SELECT {self._PUBLIC_USER_COLUMNS} FROM public.usuarios AS u WHERE u.id = %s",
                        (user_id,),
                    )
                    created_user = self._to_public_user(cursor.fetchone())
                connection.commit()
        except psycopg2.errors.UniqueViolation as exc:
            if exc.diag.constraint_name == "uq_usuarios_correo_ci":
                raise UserEmailAlreadyExistsError(normalized_email) from exc
            raise
        return created_user

    def update_user(self, public_id: UUID, *, changes: dict) -> dict:
        """Edita datos y reemplaza roles atomicamente, conservando sus vinculos."""
        columns = {
            "correo": "correo", "nombre": "nombres", "apellido": "apellidos",
            "password_hash": "contrasena_hash", "estado": "estado",
        }
        if not changes or set(changes) - (set(columns) | {"rol_codigos"}):
            raise ValueError("Campos de edicion no soportados")
        try:
            with connection_scope() as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT id FROM public.usuarios WHERE public_id = %s FOR UPDATE",
                        (str(public_id),),
                    )
                    target = cursor.fetchone()
                    if target is None:
                        raise UserNotFoundError(str(public_id))
                    user_id = target["id"]
                    if "rol_codigos" in changes:
                        codes = sorted({code.strip().upper() for code in changes["rol_codigos"]})
                        if not codes:
                            raise RoleNotFoundError("Se requiere al menos un rol")
                        cursor.execute(
                            "SELECT id, codigo FROM public.roles WHERE codigo = ANY(%s) AND estado = TRUE ORDER BY codigo FOR SHARE",
                            (codes,),
                        )
                        roles = cursor.fetchall()
                        if {role["codigo"] for role in roles} != set(codes):
                            raise RoleNotFoundError("Uno o mas roles no estan disponibles")
                        cursor.execute(
                            "UPDATE public.usuario_rol SET estado = FALSE, actualizado = statement_timestamp() WHERE usuario_id = %s AND estado = TRUE",
                            (user_id,),
                        )
                        cursor.executemany(
                            """INSERT INTO public.usuario_rol (usuario_id, rol_id) VALUES (%s, %s)
                               ON CONFLICT (usuario_id, rol_id) DO UPDATE
                               SET estado = TRUE, actualizado = statement_timestamp()""",
                            [(user_id, role["id"]) for role in roles],
                        )
                    assignments = []
                    values = []
                    for field, column in columns.items():
                        if field in changes:
                            assignments.append(f"{column} = %s")
                            value = changes[field]
                            values.append(value.strip().lower() if field == "correo" else value)
                    assignments.append("actualizado = statement_timestamp()")
                    cursor.execute(
                        f"UPDATE public.usuarios SET {', '.join(assignments)} WHERE id = %s",
                        tuple(values + [user_id]),
                    )
                    cursor.execute(
                        f"SELECT {self._PUBLIC_USER_COLUMNS} FROM public.usuarios AS u WHERE u.id = %s",
                        (user_id,),
                    )
                    result = self._to_public_user(cursor.fetchone())
                connection.commit()
        except psycopg2.errors.UniqueViolation as exc:
            if exc.diag.constraint_name == "uq_usuarios_correo_ci":
                raise UserEmailAlreadyExistsError(changes.get("correo")) from exc
            raise
        return result

    def deactivate_user(self, public_id: UUID) -> dict:
        """Baja logica idempotente: conserva la cuenta, sus roles y referencias."""
        return self.update_user(public_id, changes={"estado": False})

    def has_permission(self, *, user_id: int, module_code: str, permission: str) -> bool:
        """Autoriza si cualquiera de los roles vigentes concede el permiso."""
        permission_columns = {
            "leer": "puede_leer",
            "crear": "puede_crear",
            "editar": "puede_editar",
            "actualizar": "puede_editar",
            "eliminar": "puede_eliminar",
        }
        permission_column = permission_columns.get(permission)
        if permission_column is None:
            raise ValueError("Permiso no soportado")
        query = f"""
            SELECT 1
            FROM public.usuarios AS u
            JOIN public.usuario_rol AS ur ON ur.usuario_id = u.id
            JOIN public.roles AS r ON r.id = ur.rol_id
            JOIN public.moduloxrol AS mr ON mr.rol_id = r.id
            JOIN public.modulos AS m ON m.id = mr.modulo_id
            WHERE u.id = %s AND m.codigo = %s
              AND u.estado = TRUE AND ur.estado = TRUE AND r.estado = TRUE
              AND mr.estado = TRUE AND m.estado = TRUE
              AND mr.{permission_column} = TRUE
            LIMIT 1
        """
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute(query, (user_id, module_code))
                return cursor.fetchone() is not None

    @staticmethod
    def _to_public_user(row: dict) -> dict:
        """Expone roles activos y conserva rol para clientes de un solo rol."""
        roles = row["roles"]
        return {
            "public_id": row["public_id"],
            "correo": row["correo"],
            "nombre": row["nombre"],
            "apellido": row["apellido"],
            "rol": roles[0] if roles else None,
            "roles": roles,
            "estado": row["estado"],
            "creado": row["creado"],
            "actualizado": row["actualizado"],
        }
