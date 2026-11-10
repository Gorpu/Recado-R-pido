"""Composição das dependências da API Flask."""
from flask import Flask

from combraca.app.service.envios import Envios
from combraca.app.service.envio_service import ServicoEnvio
from combraca.app.infrastructure.navegador import Navegador
from combraca.app.config.read_config import ReadConfig
from .infrastructure.login import acompanhar_login
from .controller.envio_controller import criar_rotas
from .config.http import configurar_http


def create_app(settings=None, web_tool=None):
    settings = ReadConfig.yaml_to_dict() if settings is None else settings
    app = Flask(__name__, static_folder=None)
    configurar_servico(app, settings, web_tool)
    configurar_http(app, settings.get('combraca_api', {}).get('token'))
    app.register_blueprint(criar_rotas())
    return app


def configurar_servico(app, settings, web_tool):
    config = settings.get('combraca_api', {})
    app.config['MAX_CONTENT_LENGTH'] = int(config.get('max_upload_mb', 32)) * 1024 * 1024
    envios = Envios(login_timeout=float(config.get('login_timeout', 300)), login_context=acompanhar_login)
    app.extensions['combraca_envios'] = envios
    app.extensions['combraca_servico'] = ServicoEnvio(settings, envios, Navegador(web_tool))
