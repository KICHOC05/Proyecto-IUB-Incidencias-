"""SQL compartido de catalogos; identificadores definidos en codigo."""
from uuid import UUID
from app.core.database import connection_scope


class CatalogNotFoundError(Exception):
    pass


class CatalogReferenceError(Exception):
    pass


class CatalogRepository:
    table: str
    columns: str
    joins = ''
    write_fields: tuple[str, ...] = ()
    search_columns: tuple[str, ...] = ()
    references: dict = {}
    parent_filters: dict = {}
    base_columns = 't.public_id, t.estado, t.creado, t.actualizado'
    order_by = 't.creado DESC, t.id DESC'

    def _select(self):
        return f'SELECT {self.base_columns}, {self.columns} FROM public.{self.table} AS t {self.joins}'

    def _reference(self, cursor, name, value, *, internal=False):
        column, lookup = self.references[name]
        cursor.execute(lookup.format(key='id' if internal else 'public_id'), (value if internal else str(value),))
        parent = cursor.fetchone()
        if parent is None:
            raise CatalogReferenceError(f'{name} no existe o esta inactivo (incluidos sus padres)')
        return column, parent['id']

    def list(self, *, page=1, page_size=20, search=None, estado=None, **filters):
        clauses, values = ['TRUE'], []
        if search:
            clauses.append('(' + ' OR '.join(f'{column} ILIKE %s' for column in self.search_columns) + ')')
            values.extend([f'%{search}%'] * len(self.search_columns))
        if estado is not None:
            clauses.append('t.estado = %s')
            values.append(estado)
        for name, column in self.parent_filters.items():
            if filters.get(name) is not None:
                clauses.append(f'{column} = %s')
                values.append(str(filters[name]))
        where = ' AND '.join(clauses)
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute(f'SELECT COUNT(*) AS total FROM public.{self.table} AS t {self.joins} WHERE {where}', tuple(values))
                total = int(cursor.fetchone()['total'])
                cursor.execute(self._select() + f' WHERE {where} ORDER BY {self.order_by} LIMIT %s OFFSET %s', tuple(values + [page_size, (page - 1) * page_size]))
                items = [dict(row) for row in cursor.fetchall()]
        return {'items': items, 'total': total, 'page': page, 'page_size': page_size}

    def get(self, public_id: UUID):
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                cursor.execute(self._select() + ' WHERE t.public_id = %s', (str(public_id),))
                row = cursor.fetchone()
        if row is None:
            raise CatalogNotFoundError()
        return dict(row)

    def create(self, data: dict, *, actor_id: int | None = None):
        return self._write(data, actor_id=actor_id)

    def update(self, public_id: UUID, data: dict):
        return self._write(data, public_id=public_id)

    def deactivate(self, public_id: UUID):
        return self.update(public_id, {'estado': False})

    def _write(self, data, *, public_id=None, actor_id=None):
        allowed = set(self.write_fields) | set(self.references) | ({'estado'} if public_id is not None else set())
        if not data or set(data) - allowed:
            raise ValueError('Campos no soportados')
        with connection_scope() as connection:
            with connection.cursor() as cursor:
                current = None
                if public_id is not None:
                    cursor.execute(f'SELECT * FROM public.{self.table} WHERE public_id = %s FOR UPDATE', (str(public_id),))
                    current = cursor.fetchone()
                    if current is None:
                        raise CatalogNotFoundError()
                prepared = {key: value for key, value in data.items() if key not in self.references}
                for name, (column, _) in self.references.items():
                    if name in data:
                        resolved_column, value = self._reference(cursor, name, data[name])
                        prepared[resolved_column] = value
                    elif current is not None and data.get('estado') is True:
                        self._reference(cursor, name, current[column], internal=True)
                if current is None:
                    if self.table == 'qr_ubicacion':
                        if actor_id is None:
                            raise ValueError('El creador del QR debe proceder de la sesion')
                        prepared['creado_por_id'] = actor_id
                    names = list(prepared)
                    placeholders = ', '.join(['%s'] * len(names))
                    cursor.execute(f"INSERT INTO public.{self.table} ({', '.join(names)}) VALUES ({placeholders}) RETURNING id", tuple(prepared.values()))
                    internal_id = cursor.fetchone()['id']
                else:
                    assignments = [f'{name} = %s' for name in prepared]
                    assignments.append('actualizado = statement_timestamp()')
                    cursor.execute(f"UPDATE public.{self.table} SET {', '.join(assignments)} WHERE id = %s", tuple(prepared.values()) + (current['id'],))
                    internal_id = current['id']
                cursor.execute(self._select() + ' WHERE t.id = %s', (internal_id,))
                result = dict(cursor.fetchone())
            connection.commit()
        return result
