"""Conexão transacional com o MySQL configurado em config.yaml."""
import ipaddress
import logging
from contextlib import contextmanager
from time import perf_counter
from typing import Any, Iterator

from ..config.read_config import ReadConfig

logger = logging.getLogger(__name__)


class DataBase:
    def __init__(self, settings: dict[str, Any] | None = None, connector=None):
        config = ReadConfig.yaml_to_dict() if settings is None else settings
        self.config = (config or {}).get('database')
        self._connector = connector

    @staticmethod
    def _host_valido(host, allow_local):
        value = host.lower().rstrip('.')
        if value in {'localhost', 'localhost.localdomain'}:
            return allow_local
        try:
            ip = ipaddress.ip_address(value)
        except ValueError:
            return bool(value)
        ip = getattr(ip, 'ipv4_mapped', None) or ip
        return not ip.is_unspecified and (allow_local or not ip.is_loopback)

    def connect(self, *, allow_local=True):
        if not isinstance(self.config, dict):
            raise ValueError('Configure database em config.yaml.')
        required = ('host', 'port', 'user', 'password', 'database')
        if any(key not in self.config for key in required):
            raise ValueError('database precisa de host, port, user, password e database.')
        values = {key: self.config[key] for key in required}
        host = str(values['host']).strip()
        if not self._host_valido(host, allow_local):
            raise ValueError('Use um host de banco válido. localhost e endereços loopback exigem acesso local.')
        values['host'] = host
        values['port'] = int(values['port'])
        connector = self._connector or self._pymysql_connect
        logger.info('MySQL: abrindo conexão na porta %s', values['port'])
        inicio = perf_counter()
        try:
            connection = connector(**values)
        except Exception as error:
            logger.error(
                'MySQL: falha ao conectar (%s, %.1f ms)',
                type(error).__name__, (perf_counter() - inicio) * 1000,
            )
            raise
        logger.info('MySQL: conexão estabelecida (%.1f ms)', (perf_counter() - inicio) * 1000)
        return connection

    @staticmethod
    def _pymysql_connect(**config):
        import pymysql
        return pymysql.connect(**config, cursorclass=pymysql.cursors.DictCursor)

    @contextmanager
    def transaction(self) -> Iterator[Any]:
        connection = self.connect()
        try:
            yield connection
            connection.commit()
        except Exception as error:
            connection.rollback()
            logger.warning('MySQL: transação revertida (%s)', type(error).__name__)
            raise
        finally:
            connection.close()
