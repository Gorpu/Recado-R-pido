from combraca.app.api import create_app
from combraca.app.config.read_config import ReadConfig


def main():
    from waitress import serve
    settings = ReadConfig.yaml_to_dict() or {}
    api = settings.get('combraca_api', {})
    serve(create_app(settings), host=api.get('host', '127.0.0.1'),
          port=int(api.get('port', 5000)), threads=4)


if __name__ == '__main__':
    main()
