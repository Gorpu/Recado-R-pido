"""Painel autenticado de perfil WhatsApp e fila de envios."""
from dataclasses import asdict
from datetime import date, datetime
from queue import Empty
import json
from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request, send_file, send_from_directory, session, stream_with_context

from ..config import http as http_config


HEARTBEAT_SECONDS = 20


def _json_value(value):
    return value.isoformat() if isinstance(value, (date, datetime)) else value


def _record_json(record):
    return {key: _json_value(value) for key, value in asdict(record).items()}


def _snapshot():
    repository = current_app.extensions['recado_rapido_envios_whatsapp']
    events = current_app.extensions['recado_rapido_painel_events']
    boletos = current_app.extensions['recado_rapido_boletos_enviados']
    try:
        envios = [_record_json(row) for row in repository.recentes()]
    except ValueError:
        envios = []
    try:
        boletos_enviados = [_record_json(row) for row in boletos.enviados()] if boletos else []
    except ValueError:
        boletos_enviados = []
    return {
        'profile': events.profile(), 'envios': envios,
        'boletos_enviados': boletos_enviados,
    }


def pagina():
    path = Path(__file__).resolve().parents[1] / 'static' / 'painel.html'
    return send_file(path)


def arte_etapa(filename):
    assets = Path(__file__).resolve().parents[1] / 'static' / 'assets'
    return send_from_directory(assets, filename)


def usuario_atual():
    usuario = session.get('usuario') or http_config.usuario_autenticado()
    if not usuario:
        return jsonify(error='Não autenticado.'), 401
    return jsonify(usuario=usuario)


def login():
    payload = request.get_json(silent=True) or request.form.to_dict() or {}
    codigo = payload.get('codigo') or payload.get('usuario') or payload.get('username')
    senha = payload.get('senha') or payload.get('password')
    if codigo in (None, '') or senha in (None, ''):
        return jsonify(error='Informe usuário e senha.'), 400
    try:
        usuario = http_config.autenticar_usuario(codigo, senha, None)
    except ValueError:
        return jsonify(error='Usuário ou senha inválidos.'), 401
    session['usuario'] = usuario
    return jsonify(usuario=usuario)


def logout():
    session.pop('usuario', None)
    return jsonify(ok=True)


def estado():
    return jsonify(_snapshot())


def _sse(event, payload):
    data = json.dumps(payload, ensure_ascii=False, default=_json_value)
    return f'event: {event}\ndata: {data}\n\n'


def _event_stream(client, initial):
    try:
        yield _sse('snapshot', initial)
        while True:
            yield _wait_for_event(client)
    finally:
        current_app.extensions['recado_rapido_painel_events'].unsubscribe(client)


def _wait_for_event(client):
    try:
        event, payload = client.get(timeout=HEARTBEAT_SECONDS)
        return _sse(event, payload)
    except Empty:
        return ': heartbeat\n\n'


def eventos():
    hub = current_app.extensions['recado_rapido_painel_events']
    client = hub.subscribe()
    if client is None:
        return jsonify(error='Limite de conexões do painel atingido.'), 503
    try:
        initial = _snapshot()
    except Exception:
        hub.unsubscribe(client)
        raise
    stream = stream_with_context(_event_stream(client, initial))
    return Response(stream, mimetype='text/event-stream', headers={
        'Cache-Control': 'no-cache, no-transform', 'X-Accel-Buffering': 'no',
    })


def criar_rotas_painel():
    routes = Blueprint('painel', __name__)
    routes.add_url_rule('/painel.html', view_func=pagina)
    routes.add_url_rule('/painel/login', view_func=login, methods=['POST'])
    routes.add_url_rule('/painel/logout', view_func=logout, methods=['POST'])
    routes.add_url_rule('/painel/usuario', view_func=usuario_atual)
    routes.add_url_rule('/painel/assets/<path:filename>', view_func=arte_etapa)
    routes.add_url_rule('/painel/estado', view_func=estado)
    routes.add_url_rule('/painel/eventos', view_func=eventos)
    return routes
