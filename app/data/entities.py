"""Entidades persistidas no schema compartilhado com o ERP."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal


@dataclass(slots=True)
class Boleto:
    id: int | None
    id_entidade: int
    numero_doc: str | None
    valor_documento: Decimal | float
    data_vencimento: date | None
    data_emissao: date | None = None
    status: str = 'PENDENTE'
    chave_boleto: str = ''
    pix_qr: str = ''
    instituicao: str | None = None
    enviar_whatsapp: bool = False
    enviado: str = 'N'


@dataclass(slots=True)
class Fornecedor:
    id: int | None
    nome: str
    apelido: str
    referencia: str
    telefone: str
    cnpj_cpf: str
    banco: str
    agencia: str
    tipo_entidade: str
    endereco: str = ''


@dataclass(slots=True)
class Mensagem:
    id: int | None
    titulo: str
    mensagem: str
    tipo_mensagem: str = 'BOLETOS'


@dataclass(slots=True)
class NotificacaoEntidade:
    id_fornecedor: int
    nome: str
    mensagem_id: int | None = None
    enviar_mensagem: bool = False
    status: str = ''
    falhou: bool = False


@dataclass(slots=True)
class EnvioWhatsapp:
    id: int | None
    envio_id: str
    data_envio: datetime | None
    id_entidade: int | None
    contato: str
    telefone: str
    tipo: str
    mensagem: str
    status: str
    enviado: str
    atualizado_em: datetime | None = None
    erro: str | None = None
    finalizado_em: datetime | None = None
