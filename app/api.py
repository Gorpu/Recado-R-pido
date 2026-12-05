"""Composição das dependências da API Flask."""
import logging

from flask import Flask

from .service.envios import Envios
from .service.envio_service import ServicoEnvio
from .infrastructure.navegador import Navegador
from .config.read_config import ReadConfig
from .infrastructure.login import acompanhar_login, acompanhar_perfil
from .controller.envio_controller import criar_rotas
from .config.http import configurar_http
from .controller.database_controller import criar_rotas_banco
from .data.database import DataBase
from .data.migrate import apply_migrations
from .data.repositories import (
    BoletosRepository, FornecedoresRepository, MensagensRepository, NotificacoesRepository,
)
from .data.repositories.envios_whatsapp import EnviosWhatsappRepository
from .service.painel_events import PainelEvents
from .use_cases.database import BoletoUseCase, FornecedorUseCase, MensagemUseCase, NotificacaoUseCase
from .controller.painel_controller import criar_rotas_painel
from .controller.v2 import criar_rotas_v2


def create_app(settings=None, web_tool=None):
    settings = ReadConfig.yaml_to_dict() if settings is None else settings
    _migrar_banco_configurado(settings)
    app = Flask(__name__, static_folder=None)
    app.config['SECRET_KEY'] = settings.get('recado_rapido_api', {}).get('secret_key') or 'recado_rapido-dev-secret'
    repository = configurar_banco(app, settings)
    configurar_servico(app, settings, web_tool, repository)
    configurar_http(app, settings.get('recado_rapido_api', {}).get('token'))
    app.register_blueprint(criar_rotas())
    app.register_blueprint(criar_rotas_banco())
    app.register_blueprint(criar_rotas_painel())
    app.register_blueprint(criar_rotas_v2())
    return app


def _migrar_banco_configurado(settings):
    if settings.get('database'):
        applied = apply_migrations(DataBase(settings))
        logging.getLogger(__name__).info(
            'Schema MySQL verificado no startup; migrations aplicadas/reparadas: %s',
            len(applied),
        )
    else:
        logging.getLogger(__name__).warning(
            'Bloco database ausente; migrations do Recado Rápido não foram executadas.'
        )


def configurar_servico(app, settings, web_tool, repository):
    config = settings.get('recado_rapido_api', {})
    app.config['MAX_CONTENT_LENGTH'] = int(config.get('max_upload_mb', 32)) * 1024 * 1024
    events = PainelEvents()
    app.extensions['recado_rapido_painel_events'] = events
    envios = Envios(
        login_timeout=float(config.get('login_timeout', 300)), login_context=acompanhar_login,
        profile_context=acompanhar_perfil, repository=repository, events=events,
    )
    app.extensions['recado_rapido_envios'] = envios
    app.extensions['recado_rapido_servico'] = ServicoEnvio(settings, envios, Navegador(web_tool))


def configurar_banco(app, settings):
    database = DataBase(settings)
    boletos = BoletosRepository(database)
    fornecedores = FornecedoresRepository(database)
    mensagens = MensagensRepository(database)
    notificacoes = NotificacoesRepository(database)
    envios_whatsapp = EnviosWhatsappRepository(database)
    app.extensions['recado_rapido_envios_whatsapp'] = envios_whatsapp
    app.extensions['recado_rapido_boletos_enviados'] = boletos if settings.get('database') else None
    app.extensions['recado_rapido_database_use_cases'] = {
        'boletos': BoletoUseCase(database, boletos, fornecedores),
        'fornecedores': FornecedorUseCase(database, fornecedores),
        'mensagens': MensagemUseCase(database, mensagens),
        'notificacoes': NotificacaoUseCase(database, notificacoes, fornecedores, mensagens),
    }
    return envios_whatsapp
