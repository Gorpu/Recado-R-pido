"""Adaptadores HTTP: os dados de negócio são tratados pela aplicação."""
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file

from combraca.app.service.validacao import parametros
from combraca.app.infrastructure.documentos import preparar_documento
from combraca.app.config.http import erro_validacao
from combraca.app.config.documentacao import contrato


def servico():
    return current_app.extensions['combraca_servico']


def resposta(result):
    payload, code = result
    return jsonify(payload), code


def health():
    return jsonify(status='ok')


def mensagem():
    try:
        return resposta(servico().mensagem(request.get_json(silent=True)))
    except ValueError as error:
        return erro_validacao(error)


def documento():
    try:
        options = parametros(request.form.to_dict(), servico().settings)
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
    routes = Blueprint('combraca', __name__, static_folder=str(assets), static_url_path='/swagger-ui')
    routes.add_url_rule('/health', view_func=health)
    routes.add_url_rule('/mensagens', view_func=mensagem, methods=['POST'])
    routes.add_url_rule('/documentos', view_func=documento, methods=['POST'])
    routes.add_url_rule('/envios/<identifier>', view_func=status_envio)
    routes.add_url_rule('/swweger.html', view_func=documentacao)
    routes.add_url_rule('/openapi.json', view_func=openapi)
    return routes
