"""Persistência dos destinatários e dados de contato do ERP."""
from .base import BaseRepository
from ..entities import Fornecedor


class FornecedoresRepository(BaseRepository):
    table = 'fornecedores'
    entity_type = Fornecedor
    columns = {
        'id': 'id', 'nome': 'NOME', 'apelido': 'APELIDO', 'referencia': 'referencia',
        'telefone': 'TELEFONE', 'cnpj_cpf': 'CPF', 'banco': 'BANCO', 'agencia': 'AGENCIA',
        'tipo_entidade': 'tipo_entidade', 'endereco': 'ENDERECO',
    }
