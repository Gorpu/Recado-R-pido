"""Adaptadores HTTP: os dados de negócio são tratados pela aplicação."""
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file

from ..service.validacao import parametros
from ..infrastructure.documentos import preparar_documento
from ..config.http import erro_validacao, usuario_autenticado
from ..config.documentacao import contrato


def servico():
    return current_app.extensions['recado_rapido_servico']


def resposta(result):
    payload, code = result
    return jsonify(payload), code


def health():
    return jsonify(status='ok')


def _dados_com_usuario(payload):
    usuario = usuario_autenticado()
    if usuario is None:
        return payload
    result = dict(payload or {})
    result['usuario_nome'] = usuario.get('nome')
    result['usuario_numero'] = usuario.get('numero_aceso')
    return result


def mensagem():
    try:
        payload = _dados_com_usuario(request.get_json(silent=True))
        return resposta(servico().mensagem(payload))
    except ValueError as error:
        return erro_validacao(error)


def documento():
    try:
        data = _dados_com_usuario(request.form.to_dict())
        options = parametros(data, servico().settings)
        path, cleanup = preparar_documento(request.files.getlist('file'))
    except ValueError as error:
        return erro_validacao(error)
    return resposta(servico().documento(options, path, cleanup))


def status_envio(identifier):
    return resposta(servico().envios.consultar(identifier))


def documentacao():
    return send_file(Path(__file__).resolve().parents[1] / 'static' / 'swweger.html')


def openapi():
    return jsonify(contrato(servico().settings))


def criar_rotas():
    assets = Path(__file__).resolve().parents[1] / 'static' / 'swagger-ui'
    routes = Blueprint('recado_rapido', __name__, static_folder=str(assets), static_url_path='/swagger-ui')
    routes.add_url_rule('/health', view_func=health)
    routes.add_url_rule('/mensagens', view_func=mensagem, methods=['POST'])
    routes.add_url_rule('/documentos', view_func=documento, methods=['POST'])
    routes.add_url_rule('/envios/<identifier>', view_func=status_envio)
    routes.add_url_rule('/swweger.html', view_func=documentacao)
    routes.add_url_rule('/openapi.json', view_func=openapi)
    return routes
