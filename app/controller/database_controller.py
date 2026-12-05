"""Rotas CRUD do banco; protegidas por autenticação obrigatória."""
from dataclasses import MISSING, asdict, fields
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Blueprint, current_app, jsonify, request

from ..data.entities import Boleto, Fornecedor, Mensagem, NotificacaoEntidade


ENTITIES = {
    'boletos': (Boleto, 'id'),
    'fornecedores': (Fornecedor, 'id'),
    'mensagens': (Mensagem, 'id'),
    'notificacoes': (NotificacaoEntidade, 'id_fornecedor'),
}


def _json(entity):
    data = asdict(entity)
    return {
        key: value.isoformat() if isinstance(value, date) else str(value) if isinstance(value, Decimal) else value
        for key, value in data.items()
    }


def _parse(resource, payload, identifier=None):
    if not isinstance(payload, dict):
        raise ValueError('O corpo deve ser um objeto JSON.')
    entity_type, primary_key = ENTITIES[resource]
    allowed = {field.name for field in fields(entity_type)}
    if set(payload) - allowed:
        raise ValueError('O corpo contém campos desconhecidos.')
    values = dict(payload)
    if identifier is not None:
        values[primary_key] = identifier
    elif primary_key == 'id':
        values.setdefault('id', None)
    for field in fields(entity_type):
        if field.default is MISSING and field.default_factory is MISSING and field.name not in values:
            raise ValueError(f'Informe {field.name}.')
    for key in ('id', 'id_entidade', 'id_fornecedor', 'mensagem_id'):
        if values.get(key) is not None:
            values[key] = int(values[key])
            if key != 'mensagem_id' and values[key] < 1:
                raise ValueError(f'{key} deve ser maior que zero.')
    for key in ('enviar_whatsapp', 'enviar_mensagem', 'falhou'):
        if key in values:
            values[key] = _boolean(values[key])
    if 'valor_documento' in values:
        try:
            values['valor_documento'] = Decimal(str(values['valor_documento']))
        except (InvalidOperation, ValueError):
            raise ValueError('valor_documento inválido.') from None
        if not values['valor_documento'].is_finite():
            raise ValueError('valor_documento deve ser finito.')
    if 'data_vencimento' in values:
        values['data_vencimento'] = _date(values['data_vencimento'])
    if 'data_emissao' in values:
        values['data_emissao'] = _date(values['data_emissao'])
    return entity_type(**values)


def _boolean(value):
    if value in (True, 1, '1', 'true', 'True'):
        return True
    if value in (False, 0, '0', 'false', 'False'):
        return False
    raise ValueError('O valor booleano deve ser true ou false.')


def _date(value):
    if value is None or value == '':
        return None
    try:
        return date.fromisoformat(value) if isinstance(value, str) else value
    except ValueError:
        raise ValueError('As datas devem usar o formato AAAA-MM-DD.') from None


def _use_case(resource):
    return current_app.extensions['recado_rapido_database_use_cases'][resource]


def _respond(action, status=200):
    try:
        result = action()
        payload = _json(result) if hasattr(result, '__dataclass_fields__') else result
        return jsonify(payload), status
    except LookupError as error:
        return jsonify(error=str(error)), 404
    except ValueError as error:
        return jsonify(error=str(error)), 400


def find_all(resource):
    if resource not in ENTITIES:
        return jsonify(error='Recurso não encontrado.'), 404
    return _respond(lambda: [_json(item) for item in _use_case(resource).find_all()])


def find_by_id(resource, identifier):
    if resource not in ENTITIES:
        return jsonify(error='Recurso não encontrado.'), 404
    result = _use_case(resource).find_by_id(identifier)
    return (jsonify(_json(result)), 200) if result else (jsonify(error='Registro não encontrado.'), 404)


def create(resource):
    if resource not in ENTITIES:
        return jsonify(error='Recurso não encontrado.'), 404
    action = lambda: _use_case(resource).create(_parse(resource, request.get_json(silent=True)))
    return _respond(action, 201)


def update(resource, identifier):
    if resource not in ENTITIES:
        return jsonify(error='Recurso não encontrado.'), 404
    return _respond(lambda: _use_case(resource).update(identifier, _parse(resource, request.get_json(silent=True), identifier)))


def delete(resource, identifier):
    if resource not in ENTITIES:
        return jsonify(error='Recurso não encontrado.'), 404
    if not _use_case(resource).delete(identifier):
        return jsonify(error='Registro não encontrado.'), 404
    return jsonify(deleted=True)


def criar_rotas_banco():
    routes = Blueprint('database', __name__, url_prefix='/database')
    routes.add_url_rule('/<resource>', view_func=find_all, methods=['GET'])
    routes.add_url_rule('/<resource>', view_func=create, methods=['POST'])
    routes.add_url_rule('/<resource>/<int:identifier>', view_func=find_by_id, methods=['GET'])
    routes.add_url_rule('/<resource>/<int:identifier>', view_func=update, methods=['PUT'])
    routes.add_url_rule('/<resource>/<int:identifier>', view_func=delete, methods=['DELETE'])
    return routes
