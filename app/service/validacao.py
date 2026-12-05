"""Validação dos dados de envio, sem contexto HTTP."""
import math


def texto(data, key):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'Informe {key}.')
    return value


def segundos(value, key):
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        raise ValueError(f'{key} inválido.') from None
    if not math.isfinite(number) or not 0 <= number <= 3600:
        raise ValueError(f'{key} deve estar entre 0 e 3600 segundos.')
    return number


def parametros(data, settings):
    if not isinstance(data, dict):
        raise ValueError('Informe os campos do envio.')
    result = {key: texto(data, key) for key in ('phone_no', 'contact_name')}
    if data.get('id_entidade') not in (None, ''):
        result['id_entidade'] = entidade_id(data['id_entidade'])
    for key, default in (('wait_time', 10), ('window_time', 5)):
        result[key] = segundos(data.get(key, settings.get(key, default)), key)
    result['headless'] = bool(settings.get('headless_browser', False))
    result['show_logs'] = bool(settings.get('headless_logs', True))
    return result


def entidade_id(value):
    try:
        identifier = int(value)
    except (ValueError, TypeError, OverflowError):
        raise ValueError('id_entidade inválido.') from None
    if identifier < 1:
        raise ValueError('id_entidade deve ser maior que zero.')
    return identifier
