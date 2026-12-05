"""Rotas v2 com seleção de banco por header e ajustes de tempo por requisição."""

import ipaddress
import math

from flask import Blueprint, current_app, jsonify, request

from ...config.http import erro_validacao, usuario_autenticado
from ...controller.database_controller import ENTITIES, _json, _parse
from ...data.database import DataBase
from ...data.repositories import BoletosRepository, FornecedoresRepository, MensagensRepository, NotificacoesRepository
from ...data.repositories.envios_whatsapp import EnviosWhatsappRepository
from ...infrastructure.documentos import preparar_documento
from ...infrastructure.login import acompanhar_login, acompanhar_perfil
from ...service.envio_service import ServicoEnvio
from ...service.envios import Envios
from ...service.validacao import parametros
from ...use_cases.database import BoletoUseCase, FornecedorUseCase, MensagemUseCase, NotificacaoUseCase


def _header_value(*names):
    for name in names:
        value = request.headers.get(name)
        if value is not None and str(value).strip() != '':
            return str(value).strip()
    return None


def _requisicao_local():
    try:
        ip = ipaddress.ip_address(request.remote_addr)
    except ValueError:
        return False
    return (getattr(ip, 'ipv4_mapped', None) or ip).is_loopback


def _database_from_headers():
    candidates = {
        'host': ('X-Database-Host', 'X-DatabaseHost', 'X-DB-Host'),
        'port': ('X-Database-Port', 'X-DatabasePort', 'X-DB-Port'),
        'user': ('X-Database-User', 'X-DatabaseUser', 'X-DB-User'),
        'password': ('X-Database-Password', 'X-DatabasePassword', 'X-DB-Password'),
        'database': ('X-Database-Name', 'X-DatabaseName', 'X-DB-Name'),
    }
    values = {key: _header_value(*aliases) for key, aliases in candidates.items()}
    if not any(value is not None for value in values.values()):
        return None
    missing = [key for key, value in values.items() if value is None or str(value).strip() == '']
    if missing:
        raise ValueError(
            'Informe os headers de banco: X-Database-Host, X-Database-Port, X-Database-User, '
            'X-Database-Password e X-Database-Name.'
        )
    port = int(values['port'])
    if not 1 <= port <= 65535:
        raise ValueError('X-Database-Port deve estar entre 1 e 65535.')
    config = {
        'host': values['host'],
        'port': port,
        'user': values['user'],
        'password': values['password'],
        'database': values['database'],
    }
    DataBase({'database': config}).connect(allow_local=_requisicao_local()).close()
    return config


def _window_time_from_headers():
    raw = _header_value('X-Window-Time', 'X-WindowTime', 'X-DB-Window-Time')
    if raw is None:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise ValueError('X-Window-Time deve ser um número válido em segundos.') from None
    if not math.isfinite(value) or value < 0:
        raise ValueError('X-Window-Time deve ser maior ou igual a zero.')
    return value


def _base_settings():
    base = current_app.extensions['recado_rapido_servico'].settings.copy()
    database = _database_from_headers()
    if database is not None:
        base['database'] = database
    window_time = _window_time_from_headers()
    if window_time is not None:
        base['window_time'] = window_time
    return base


def _service_for_settings(settings):
    default_service = current_app.extensions['recado_rapido_servico']
    if not settings.get('database'):
        return default_service
    database = DataBase(settings)
    repository = EnviosWhatsappRepository(database)
    envios = Envios(
        login_timeout=float(default_service.settings.get('recado_rapido_api', {}).get('login_timeout', 300)),
        login_context=acompanhar_login,
        profile_context=acompanhar_perfil,
        repository=repository,
        events=current_app.extensions.get('recado_rapido_painel_events'),
    )
    return ServicoEnvio(settings, envios, default_service.navegador)


def _database_cases(settings):
    database = DataBase(settings)
    boletos = BoletosRepository(database)
    fornecedores = FornecedoresRepository(database)
    mensagens = MensagensRepository(database)
    notificacoes = NotificacoesRepository(database)
    return {
        'boletos': BoletoUseCase(database, boletos, fornecedores),
        'fornecedores': FornecedorUseCase(database, fornecedores),
        'mensagens': MensagemUseCase(database, mensagens),
        'notificacoes': NotificacaoUseCase(database, notificacoes, fornecedores, mensagens),
    }


def _json_response(payload, status=200):
    return jsonify(payload), status


def health_v2():
    return _json_response({'status': 'ok'})


def mensagem_v2():
    try:
        settings = _base_settings()
        payload = request.get_json(silent=True) or {}
        if isinstance(payload, dict):
            usuario = usuario_autenticado()
            if usuario:
                payload['usuario_nome'] = usuario.get('nome')
                payload['usuario_numero'] = usuario.get('numero_aceso')
            window_time = _window_time_from_headers()
            if window_time is not None:
                payload['window_time'] = window_time
        return _json_response(_service_for_settings(settings).mensagem(payload))
    except ValueError as error:
        return erro_validacao(error)


def documento_v2():
    try:
        settings = _base_settings()
        data = request.form.to_dict()
        usuario = usuario_autenticado()
        if usuario:
            data['usuario_nome'] = usuario.get('nome')
            data['usuario_numero'] = usuario.get('numero_aceso')
        if request.headers.get('X-Window-Time'):
            data['window_time'] = _window_time_from_headers()
        options = parametros(data, settings)
        path, cleanup = preparar_documento(request.files.getlist('file'))
        return _json_response(_service_for_settings(settings).documento(options, path, cleanup))
    except ValueError as error:
        return erro_validacao(error)


def status_envio_v2(identifier):
    try:
        settings = _base_settings()
        service = _service_for_settings(settings)
        return _json_response(service.envios.consultar(identifier))
    except ValueError as error:
        return erro_validacao(error)


def _database_resource(resource, func_name, identifier=None):
    if resource not in ENTITIES:
        return jsonify(error='Recurso não encontrado.'), 404
    try:
        settings = _base_settings()
        use_cases = _database_cases(settings)
        case = use_cases.get(resource)
        if case is None:
            return jsonify(error='Recurso não encontrado.'), 404
        if func_name == 'find_all':
            return jsonify([_json(item) for item in case.find_all()])
        if func_name == 'find_by_id':
            item = case.find_by_id(identifier)
            return (jsonify(_json(item)), 200) if item else (jsonify(error='Registro não encontrado.'), 404)
        if func_name == 'create':
            entity = _parse(resource, request.get_json(silent=True))
            return jsonify(_json(case.create(entity))), 201
        if func_name == 'update':
            entity = _parse(resource, request.get_json(silent=True), identifier)
            return jsonify(_json(case.update(identifier, entity)))
        if func_name == 'delete':
            return jsonify(deleted=case.delete(identifier))
    except LookupError as error:
        return jsonify(error=str(error)), 404
    except ValueError as error:
        return erro_validacao(error)
    return jsonify(error='Operação não suportada.'), 400


def database_test_v2():
    try:
        config = _database_from_headers()
        if config is None:
            return jsonify(error='Informe os headers de banco para testar a conexão.'), 400
        return jsonify(status='ok', database=config['database'])
    except ValueError as error:
        return erro_validacao(error)


def database_list_resource(resource):
    return _database_resource(resource, 'find_all')


def database_create_resource(resource):
    return _database_resource(resource, 'create')


def database_find_resource(resource, identifier):
    return _database_resource(resource, 'find_by_id', identifier)


def database_update_resource(resource, identifier):
    return _database_resource(resource, 'update', identifier)


def database_delete_resource(resource, identifier):
    return _database_resource(resource, 'delete', identifier)


def criar_rotas_v2():
    routes = Blueprint('v2', __name__, url_prefix='/v2')
    routes.add_url_rule('/health', view_func=health_v2)
    routes.add_url_rule('/mensagens', view_func=mensagem_v2, methods=['POST'])
    routes.add_url_rule('/documentos', view_func=documento_v2, methods=['POST'])
    routes.add_url_rule('/envios/<identifier>', view_func=status_envio_v2)
    routes.add_url_rule('/database/test', view_func=database_test_v2, methods=['POST'])
    routes.add_url_rule('/database/<resource>', view_func=database_list_resource, methods=['GET'])
    routes.add_url_rule('/database/<resource>', view_func=database_create_resource, methods=['POST'])
    routes.add_url_rule('/database/<resource>/<int:identifier>', view_func=database_find_resource, methods=['GET'])
    routes.add_url_rule('/database/<resource>/<int:identifier>', view_func=database_update_resource, methods=['PUT'])
    routes.add_url_rule('/database/<resource>/<int:identifier>', view_func=database_delete_resource, methods=['DELETE'])
    return routes
