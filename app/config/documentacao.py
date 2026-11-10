"""Contrato público compatível com a autenticação efetivamente configurada."""
import json
from pathlib import Path


def contrato(settings):
    path = Path(__file__).resolve().parents[1] / 'static' / 'openapi.json'
    spec = json.loads(path.read_text(encoding='utf-8'))
    if not settings.get('combraca_api', {}).get('token'):
        spec.pop('security', None)
        spec['components'].pop('securitySchemes', None)
    return spec
