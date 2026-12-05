"""Persistência da associação entre fornecedor e modelo de mensagem."""
from .base import BaseRepository
from ..entities import NotificacaoEntidade


class NotificacoesRepository(BaseRepository):
    table = 'notificacao_entidade'
    entity_type = NotificacaoEntidade
    primary_key = 'id_fornecedor'
    columns = {
        'id_fornecedor': 'id_fornecedor', 'nome': 'nome', 'mensagem_id': 'mensagem_id',
        'enviar_mensagem': 'enviar_mensagem', 'status': 'status', 'falhou': 'falhou',
    }
