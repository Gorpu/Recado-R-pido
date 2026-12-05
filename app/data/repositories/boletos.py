"""Persistência de boletos usados nos envios de cobrança."""
from .base import BaseRepository
from ..entities import Boleto


class BoletosRepository(BaseRepository):
    table = 'boletos_a_receber'
    entity_type = Boleto
    columns = {
        'id': 'id', 'id_entidade': 'id_entidade', 'numero_doc': 'numero_doc',
        'valor_documento': 'valor_documento', 'data_vencimento': 'data_vencimento',
        'data_emissao': 'data_emissao', 'status': 'status', 'chave_boleto': 'chave_boleto',
        'pix_qr': 'pix_qr', 'instituicao': 'instituicao',
        'enviar_whatsapp': 'enviar_whatsapp', 'enviado': 'enviado',
    }

    def enviados(self, limit=200):
        limit = min(max(int(limit), 1), 200)
        sql = f'SELECT {self._select()} FROM `{self.table}` WHERE `enviado`=%s ORDER BY `id` DESC LIMIT %s'
        with self.database.transaction() as connection, connection.cursor() as cursor:
            cursor.execute(sql, ('S', limit))
            return [self.entity_type(**row) for row in cursor.fetchall()]
