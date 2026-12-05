"""Repositories das entidades compartilhadas com o ERP."""
from .boletos import BoletosRepository
from .fornecedores import FornecedoresRepository
from .mensagens import MensagensRepository
from .notificacoes import NotificacoesRepository

__all__ = ['BoletosRepository', 'FornecedoresRepository', 'MensagensRepository', 'NotificacoesRepository']
