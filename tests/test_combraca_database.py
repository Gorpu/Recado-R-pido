"""Testes de persistência e CRUD sem conectar ao MySQL real."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from combraca.app.api import create_app
from combraca.app.controller.database_controller import _parse
from combraca.app.data.database import DataBase
from combraca.app.data.entities import Boleto, Fornecedor
from combraca.app.data.migrate import _apply_file
from combraca.app.data.repositories.boletos import BoletosRepository
from combraca.app.use_cases.database import BoletoUseCase


class DataBaseTests(unittest.TestCase):
    def test_conexao_usa_apenas_campos_configurados(self):
        captured = {}
        settings = {'database': {'host': 'db.test', 'port': 3306, 'user': 'app', 'password': 'secret', 'database': 'erp'}}

        connection = DataBase(settings, lambda **config: captured.update(config)).connect()

        self.assertIsNone(connection)
        self.assertEqual(set(captured), {'host', 'port', 'user', 'password', 'database'})
        self.assertEqual(captured['database'], 'erp')

    def test_configuracao_incompleta_e_rejeitada(self):
        with self.assertRaisesRegex(ValueError, 'database precisa'):
            DataBase({'database': {'host': 'db.test'}}).connect()

    def test_rotas_de_banco_exigem_token_configurado(self):
        client = create_app({}).test_client()

        response = client.get('/database/boletos')

        self.assertEqual(response.status_code, 503)
        self.assertIn('token', response.json['error'])

    def test_rotas_de_banco_rejeitam_token_invalido(self):
        client = create_app({'combraca_api': {'token': 'only-for-test'}}).test_client()

        response = client.get('/database/boletos', headers={'Authorization': 'Bearer wrong'})

        self.assertEqual(response.status_code, 401)

    def test_migration_recria_tabela_ausente_apesar_do_ledger(self):
        sql = 'CREATE TABLE IF NOT EXISTS envios_whatsapp (id BIGINT PRIMARY KEY)'
        checksum = hashlib.sha256(sql.encode()).hexdigest()

        class FakeCursor:
            def __init__(self):
                self.executed = []

            def execute(self, query, params=()):
                self.executed.append((query, params))

            def fetchone(self):
                return {'checksum': checksum} if 'SELECT checksum' in self.executed[-1][0] else None

        with TemporaryDirectory() as directory:
            path = Path(directory) / '006_create_envios_whatsapp.sql'
            path.write_text(sql, encoding='utf-8')
            cursor = FakeCursor()

            repaired = _apply_file(cursor, path)

        self.assertTrue(repaired)
        self.assertTrue(any(query == sql for query, _ in cursor.executed))

    def test_parser_rejeita_campo_desconhecido_e_booleano_invalido(self):
        with self.assertRaisesRegex(ValueError, 'campos desconhecidos'):
            _parse('mensagens', {'titulo': 'Aviso', 'mensagem': 'Texto', 'admin': True})
        with self.assertRaisesRegex(ValueError, 'booleano'):
            _parse('boletos', {'id_entidade': 1, 'numero_doc': '1', 'valor_documento': '2', 'data_vencimento': '2026-01-01', 'enviar_whatsapp': 'sim'})

    def test_parser_nao_exige_id_auto_incrementado(self):
        boleto = _parse('boletos', {
            'id_entidade': 9, 'numero_doc': 'DOC-1', 'valor_documento': '12.30',
            'data_vencimento': '2026-11-09', 'chave_boleto': '001',
        })

        self.assertIsNone(boleto.id)
        self.assertEqual(boleto.id_entidade, 9)

    def test_rota_crud_lista_entidades_e_cria_com_http_201(self):
        app = create_app({'combraca_api': {'token': 'only-for-test'}})

        class FakeUseCase:
            def find_all(self):
                return [Boleto(41, 7, 'D-41', 10, None)]

            def create(self, entity):
                entity.id = 42
                return entity

        app.extensions['combraca_database_use_cases']['boletos'] = FakeUseCase()
        client = app.test_client()
        headers = {'Authorization': 'Bearer only-for-test'}
        listed = client.get('/database/boletos', headers=headers)
        created = client.post('/database/boletos', headers=headers, json={
            'id_entidade': 7, 'numero_doc': 'D-42', 'valor_documento': '10',
            'data_vencimento': '2026-11-09',
        })

        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json[0]['id'], 41)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json['id'], 42)


class BoletoUseCaseTests(unittest.TestCase):
    def test_criacao_valida_fornecedor_na_mesma_transacao(self):
        class FakeDatabase:
            @contextmanager
            def transaction(self):
                yield object()

        class FakeFornecedores:
            def find_by_id(self, identifier, connection):
                return Fornecedor(identifier, 'Cliente', '', '', '', '', '', '', '')

        class FakeBoletos:
            def create(self, entity, connection):
                return entity

        entity = Boleto(None, 7, 'DOC-1', 10, None)
        result = BoletoUseCase(FakeDatabase(), FakeBoletos(), FakeFornecedores()).create(entity)

        self.assertIs(result, entity)

    def test_criacao_rejeita_fornecedor_inexistente_sem_inserir(self):
        class FakeDatabase:
            @contextmanager
            def transaction(self):
                yield object()

        class FakeFornecedores:
            def find_by_id(self, identifier, connection):
                return None

        class FakeBoletos:
            def create(self, entity, connection):
                raise AssertionError('não deve inserir')

        entity = Boleto(None, 404, 'DOC-1', 10, None)
        use_case = BoletoUseCase(FakeDatabase(), FakeBoletos(), FakeFornecedores())

        with self.assertRaisesRegex(LookupError, 'Fornecedor'):
            use_case.create(entity)


class RepositoryCrudTests(unittest.TestCase):
    def setUp(self):
        executed = []

        class FakeCursor:
            lastrowid = 41
            rowcount = 1

            def __init__(self):
                self.statement = ''
                self.params = ()

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def execute(self, statement, params=()):
                self.statement, self.params = statement, params
                executed.append((statement, params))

            def fetchone(self):
                return {'id': 41, 'id_entidade': 7, 'numero_doc': 'D-41', 'valor_documento': 10, 'data_vencimento': None, 'data_emissao': None, 'status': 'PENDENTE', 'chave_boleto': '', 'pix_qr': '', 'instituicao': None, 'enviar_whatsapp': 0, 'enviado': 'N'}

            def fetchall(self):
                return [self.fetchone()]

        class FakeDatabase:
            @contextmanager
            def transaction(self):
                yield FakeConnection()

        class FakeConnection:
            def cursor(self):
                return FakeCursor()

        self.repository = BoletosRepository(FakeDatabase())
        self.executed = executed

    def test_find_all_e_find_by_id_retornam_entidades(self):
        self.assertEqual(self.repository.find_all()[0].id, 41)
        self.assertEqual(self.repository.find_by_id(41).numero_doc, 'D-41')

    def test_enviados_filtra_status_e_limita_resultados(self):
        result = self.repository.enviados(7)

        self.assertEqual(result[0].id, 41)
        statement, params = self.executed[-1]
        self.assertIn('WHERE `enviado`=%s', statement)
        self.assertIn('ORDER BY `id` DESC LIMIT %s', statement)
        self.assertEqual(params, ('S', 7))

        self.repository.enviados(500)

        self.assertEqual(self.executed[-1][1], ('S', 200))

    def test_create_update_delete_executam_crud_com_parametros(self):
        entity = Boleto(None, 7, 'D-41', 10, None)

        self.assertEqual(self.repository.create(entity).id, 41)
        self.assertEqual(self.repository.update(41, entity).id, 41)
        self.assertTrue(self.repository.delete(41))


if __name__ == '__main__':
    unittest.main()
