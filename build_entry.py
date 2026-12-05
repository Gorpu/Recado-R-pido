"""Entrada do executável e diagnóstico offline do pacote compilado."""
import sys
from pathlib import Path

from combraca.app.__main__ import main


def validar_driver():
    import playwright
    driver = Path(playwright.__file__).parent / 'driver'
    node_name = 'node.exe' if sys.platform.startswith('win') else 'node'
    for resource in (driver / node_name, driver / 'package' / 'cli.js'):
        if not resource.is_file():
            raise RuntimeError(f'Recurso Playwright ausente: {resource}')


def validar_dependencias():
    import pymysql
    import waitress
    from combraca.app.infrastructure.web_tool import WebTool
    if not callable(pymysql.connect) or not callable(waitress.serve) or not callable(WebTool.sender_to_whatsapp_document):
        raise RuntimeError('Dependencias do servidor indisponiveis.')


def validar_api():
    from combraca.app.api import create_app
    client = create_app({}).test_client()
    with client.get('/health') as response:
        if response.status_code != 200 or response.json != {'status': 'ok'}:
            raise RuntimeError('A API nao passou no diagnostico offline.')
    with client.get('/painel.html') as response:
        if response.status_code != 200:
            raise RuntimeError('Painel indisponivel no pacote.')
    validar_documentacao(client)


def validar_documentacao(client):
    for path in ('/swweger.html', '/openapi.json'):
        with client.get(path) as response:
            if response.status_code != 200:
                raise RuntimeError(f'Documentacao indisponivel no pacote: {path} (HTTP {response.status_code})')


def validar_configuracao():
    from combraca.app.runtime_paths import config_path
    if getattr(sys, 'frozen', False) and config_path('config.yaml').parent != Path(sys.executable).resolve().parent:
        raise RuntimeError('O YAML deve ser resolvido ao lado do executavel.')


def validar_migrations():
    from combraca.app.data.migrate import MIGRATIONS
    if not any(MIGRATIONS.glob('*.sql')):
        raise RuntimeError('Migrations do banco ausentes no pacote.')


def self_test():
    validar_driver()
    validar_dependencias()
    validar_api()
    validar_configuracao()
    validar_migrations()
    print('Combraca: API, documentacao, migrations, PyMySQL, Waitress e Playwright validados; nenhum envio ou acesso ao banco realizado.')


if __name__ == '__main__':
    if sys.argv[1:] == ['--build-self-test']:
        self_test()
    elif sys.argv[1:] == ['--migrate']:
        from combraca.app.data.migrate import apply_migrations
        print('\n'.join(apply_migrations()))
    elif sys.argv[1:]:
        raise SystemExit('Uso: Combraca.exe [--build-self-test|--migrate]')
    else:
        main()
