"""Persistência dos estados de cada envio WhatsApp."""
from ..entities import EnvioWhatsapp


class EnviosWhatsappRepository:
    def __init__(self, database):
        self.database = database

    @staticmethod
    def _entity(row):
        return EnvioWhatsapp(**row) if row else None

    def criar(self, envio):
        columns = ('envio_id', 'id_entidade', 'contato', 'telefone', 'tipo', 'mensagem', 'status', 'enviado')
        sql = 'INSERT INTO envios_whatsapp (' + ', '.join(columns) + ') VALUES (' + ', '.join(['%s'] * len(columns)) + ')'
        values = tuple(getattr(envio, field) for field in columns)
        with self.database.transaction() as connection, connection.cursor() as cursor:
            cursor.execute(sql, values)
            return self.buscar(envio.envio_id, connection)

    def atualizar(self, envio_id, status, enviado='N', erro=None, finalizado=False):
        completed = 'CURRENT_TIMESTAMP' if finalizado else 'NULL'
        sql = f'UPDATE envios_whatsapp SET status=%s, enviado=%s, erro=%s, finalizado_em={completed} WHERE envio_id=%s'
        with self.database.transaction() as connection, connection.cursor() as cursor:
            cursor.execute(sql, (status, enviado, erro, envio_id))
            entity = self.buscar(envio_id, connection)
            if entity is None:
                raise LookupError('Registro do envio não encontrado.')
            return entity

    def buscar(self, envio_id, connection=None):
        sql = 'SELECT * FROM envios_whatsapp WHERE envio_id=%s'
        if connection is not None:
            with connection.cursor() as cursor:
                cursor.execute(sql, (envio_id,))
                return self._entity(cursor.fetchone())
        with self.database.transaction() as db, db.cursor() as cursor:
            cursor.execute(sql, (envio_id,))
            return self._entity(cursor.fetchone())

    def recentes(self, limit=200):
        limit = min(max(int(limit), 1), 200)
        sql = 'SELECT * FROM envios_whatsapp ORDER BY id DESC LIMIT %s'
        with self.database.transaction() as connection, connection.cursor() as cursor:
            cursor.execute(sql, (limit,))
            return [self._entity(row) for row in cursor.fetchall()]
