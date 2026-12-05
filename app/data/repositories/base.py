"""Operações CRUD parametrizadas para repositories MySQL."""
from contextlib import nullcontext


class BaseRepository:
    table = ''
    entity_type = None
    columns = {}
    primary_key = 'id'

    def __init__(self, database):
        self.database = database

    def _scope(self, connection):
        return nullcontext(connection) if connection is not None else self.database.transaction()

    def _select(self):
        return ', '.join(f'`{column}` AS `{name}`' for name, column in self.columns.items())

    def find_all(self, connection=None):
        with self._scope(connection) as db, db.cursor() as cursor:
            cursor.execute(f'SELECT {self._select()} FROM `{self.table}` ORDER BY `{self.primary_key}`')
            return [self.entity_type(**row) for row in cursor.fetchall()]

    def find_by_id(self, identifier, connection=None):
        sql = f'SELECT {self._select()} FROM `{self.table}` WHERE `{self.primary_key}`=%s'
        with self._scope(connection) as db, db.cursor() as cursor:
            cursor.execute(sql, (identifier,))
            row = cursor.fetchone()
        return self.entity_type(**row) if row else None

    def create(self, entity, connection=None):
        names = [name for name in self.columns if name != self.primary_key]
        columns = ', '.join(f'`{self.columns[name]}`' for name in names)
        values = ', '.join(['%s'] * len(names))
        sql = f'INSERT INTO `{self.table}` ({columns}) VALUES ({values})'
        with self._scope(connection) as db, db.cursor() as cursor:
            cursor.execute(sql, tuple(getattr(entity, name) for name in names))
            identifier = getattr(entity, self.primary_key, None) or cursor.lastrowid
            return self.find_by_id(identifier, db)

    def update(self, identifier, entity, connection=None):
        names = [name for name in self.columns if name != self.primary_key]
        assignments = ', '.join(f'`{self.columns[name]}`=%s' for name in names)
        sql = f'UPDATE `{self.table}` SET {assignments} WHERE `{self.columns[self.primary_key]}`=%s'
        with self._scope(connection) as db, db.cursor() as cursor:
            cursor.execute(sql, tuple(getattr(entity, name) for name in names) + (identifier,))
            current = self.find_by_id(identifier, db)
            if current is None:
                raise LookupError(f'{self.entity_type.__name__} não encontrado.')
            return current

    def delete(self, identifier, connection=None):
        sql = f'DELETE FROM `{self.table}` WHERE `{self.columns[self.primary_key]}`=%s'
        with self._scope(connection) as db, db.cursor() as cursor:
            cursor.execute(sql, (identifier,))
            return cursor.rowcount > 0

