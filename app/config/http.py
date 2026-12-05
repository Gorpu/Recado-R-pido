"""Autenticação e tradução de falhas na fronteira HTTP."""
import hashlib
import hmac
from functools import partial
from time import perf_counter

from flask import current_app, g, jsonify, request, session
from werkzeug.exceptions import HTTPException

from ..data.database import DataBase

DOCUMENTACAO_PUBLICA = {
    'recado_rapido.documentacao', 'recado_rapido.openapi', 'recado_rapido.static', 'painel.pagina',
    'painel.login', 'painel.logout', 'painel.usuario', 'painel.arte_etapa',
}


def hash_senha(senha):
    return hashlib.md5((str(senha) + 'paodealho').encode('utf-8')).hexdigest()


def autenticar_usuario(codigo, senha, database=None):
    if codigo in (None, ''):
        raise ValueError('Informe o código do usuário.')
    settings = database or {}
    if not settings and current_app and current_app.extensions.get('recado_rapido_servico'):
        settings = current_app.extensions['recado_rapido_servico'].settings
    config = (settings or {}).get('database')
    if not isinstance(config, dict):
        raise ValueError('Banco de dados não configurado para autenticação do painel.')
    db = DataBase({'database': config}).connect()
    try:
        with db.cursor() as cursor:
            cursor.execute('SELECT * FROM usuario WHERE numero_aceso=%s LIMIT 1', (int(codigo),))
            usuario = cursor.fetchone()
    finally:
        db.close()
    if not usuario or not hmac.compare_digest(usuario['senha'], hash_senha(senha)):
        raise ValueError('Código ou senha inválidos.')
    return {
        'id': usuario['id'],
        'nome': usuario['nome'],
        'numero_aceso': usuario['numero_aceso'],
        'nivel_acesso': usuario.get('nivel_acesso', 'usuario'),
    }


def _credenciais_header():
    user = request.headers.get('X-Login-User') or request.headers.get('X-Usuario') or request.headers.get('X-Auth-User')
    password = request.headers.get('X-Login-Password') or request.headers.get('X-Password') or request.headers.get('X-Auth-Password')
    if user is not None and user.strip() and password is not None and password.strip():
        return str(user).strip(), str(password)
    return None, None


def _usuario_sessao():
    usuario = session.get('usuario')
    return usuario if isinstance(usuario, dict) else None


def usuario_autenticado():
    usuario = _usuario_sessao()
    if usuario:
        return usuario
    user, password = _credenciais_header()
    if user and password:
        try:
            usuario = autenticar_usuario(user, password, None)
            session['usuario'] = usuario
            return usuario
        except ValueError:
            return None
    return None


def autenticar(token):
    if request.endpoint in DOCUMENTACAO_PUBLICA:
        return None
    if request.endpoint and request.endpoint.startswith('painel.'):
        usuario = _usuario_sessao()
        if usuario:
            return None
        user, password = _credenciais_header()
        if user and password:
            try:
                session['usuario'] = autenticar_usuario(user, password, None)
                return None
            except ValueError:
                return jsonify(error='Não autorizado.'), 401
        return None
    sensitive = (request.endpoint or '').startswith(('database.', 'painel.'))
    if sensitive and request.endpoint not in DOCUMENTACAO_PUBLICA and not token:
        return jsonify(error='Configure recado_rapido_api.token para acessar o painel e os dados.'), 503
    provided = request.headers.get('Authorization', '').encode()
    if token and not hmac.compare_digest(provided, f'Bearer {token}'.encode()):
        return jsonify(error='Não autorizado.'), 401
    return None


def sem_cache(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


def registrar_inicio_http():
    g.inicio_http = perf_counter()
    rota = request.url_rule.rule if request.url_rule else '<sem rota>'
    current_app.logger.info('HTTP recebida: %s %s', request.method, rota)


def registrar_resposta_http(response):
    rota = request.url_rule.rule if request.url_rule else '<sem rota>'
    current_app.logger.info(
        'HTTP resposta: %s %s → %s (%.1f ms)',
        request.method, rota, response.status_code,
        (perf_counter() - g.inicio_http) * 1000,
    )
    return response


def erro_http(error):
    return jsonify(error=error.description), error.code


def erro_validacao(error):
    return jsonify(error=str(error)), 400


def erro_interno(error):
    current_app.logger.exception('Falha no envio Recado Rápido')
    return jsonify(error='Falha no envio. Consulte o log do servidor.'), 500


def configurar_http(app, token):
    app.before_request(registrar_inicio_http)
    app.before_request(partial(autenticar, token))
    app.after_request(registrar_resposta_http)
    app.after_request(sem_cache)
    app.register_error_handler(HTTPException, erro_http)
    app.register_error_handler(Exception, erro_interno)
