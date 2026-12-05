"""Persistência dos modelos de mensagem para boleto e recibo."""
from .base import BaseRepository
from ..entities import Mensagem


class MensagensRepository(BaseRepository):
    table = 'mensagens'
    entity_type = Mensagem
    columns = {'id': 'id', 'titulo': 'titulo', 'mensagem': 'mensagem', 'tipo_mensagem': 'tipo_mensagem'}
