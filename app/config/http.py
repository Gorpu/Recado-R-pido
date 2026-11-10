"""Autenticação e tradução de falhas na fronteira HTTP."""
import hmac
from functools import partial

from flask import current_app, jsonify, request
from werkzeug.exceptions import HTTPException

DOCUMENTACAO_PUBLICA = {'combraca.documentacao', 'combraca.openapi', 'combraca.static'}


def autenticar(token):
    if request.endpoint in DOCUMENTACAO_PUBLICA:
        return None
    provided = request.headers.get('Authorization', '').encode()
    if token and not hmac.compare_digest(provided, f'Bearer {token}'.encode()):
        return jsonify(error='Não autorizado.'), 401
    return None


def sem_cache(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


def erro_http(error):
    return jsonify(error=error.description), error.code


def erro_validacao(error):
    return jsonify(error=str(error)), 400


def erro_interno(error):
    current_app.logger.exception('Falha no envio Combraca')
    return jsonify(error='Falha no envio. Consulte o log do servidor.'), 500


def configurar_http(app, token):
    app.before_request(partial(autenticar, token))
    app.after_request(sem_cache)
    app.register_error_handler(HTTPException, erro_http)
    app.register_error_handler(Exception, erro_interno)
