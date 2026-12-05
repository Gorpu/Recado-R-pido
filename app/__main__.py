import logging

from .api import create_app
from .config.read_config import ReadConfig


def main():
    from waitress import serve

    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s %(levelname)s %(name)s %(message)s',
    )
    logger = logging.getLogger(__name__)
    logger.info('Iniciando API Recado Rápido')
    settings = ReadConfig.yaml_to_dict() or {}
    api = settings.get('recado_rapido_api', {})
    serve(create_app(settings), host=api.get('host', '127.0.0.1'),
            port=int(api.get('port', 5000)), threads=8)


if __name__ == '__main__':
    main()
