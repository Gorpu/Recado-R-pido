"""Testes de contrato HTTP com o cliente Flask, sem navegador real."""
import unittest
from unittest.mock import patch

from combraca.app.api import create_app


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'combraca_api': {'token': 'teste-token'}})
        self.client = self.app.test_client()

    def test_documentacao_permanece_publica_com_token_configurado(self):
        for path in ('/swweger.html', '/openapi.json'):
            with self.subTest(path=path):
                with self.client.get(path) as response:
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.headers['Cache-Control'], 'no-store')

    def test_openapi_documenta_crud_banco_com_autenticacao_obrigatoria(self):
        response = self.client.get('/openapi.json')
        operation = response.json['paths']['/database/{resource}']['get']

        self.assertEqual(operation['security'], [{'bearerAuth': []}])

    def test_openapi_documenta_rotas_novas_de_painel_e_v2(self):
        spec = self.client.get('/openapi.json').json
        paths = spec['paths']

        for path in (
            '/painel/login', '/painel/logout', '/painel/usuario', '/painel/assets/{filename}',
            '/v2/health', '/v2/mensagens', '/v2/documentos',
            '/v2/envios/{identifier}', '/v2/database/test',
            '/v2/database/{resource}', '/v2/database/{resource}/{identifier}',
        ):
            with self.subTest(path=path):
                self.assertIn(path, paths)
        header_refs = [item['$ref'] for item in paths['/v2/mensagens']['post']['parameters']]
        self.assertIn('#/components/parameters/DatabaseHost', header_refs)
        self.assertIn('#/components/parameters/WindowTime', header_refs)

    def test_rota_operacional_exige_token(self):
        response = self.client.get('/health')

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json, {'error': 'Não autorizado.'})

    def test_rota_operacional_aceita_token_valido(self):
        response = self.client.get(
            '/health', headers={'Authorization': 'Bearer teste-token'}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {'status': 'ok'})

    def test_painel_exibe_formulario_de_login_quando_nao_logado(self):
        response = self.client.get('/painel.html')

        self.assertEqual(response.status_code, 200)
        page = response.get_data(as_text=True)
        self.assertIn('Entrar no painel', page)
        for internal_detail in ('MD5', 'salt', 'tabela usuário', 'regra do ERP'):
            self.assertNotIn(internal_detail, page)

    def test_mensagem_invalida_retorna_erro_de_validacao(self):
        response = self.client.post(
            '/mensagens',
            json={},
            headers={'Authorization': 'Bearer teste-token'},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('phone_no', response.json['error'])

    @patch('combraca.app.api.apply_migrations')
    def test_create_app_aplica_migrations_se_database_estiver_configurado(self, migrate):
        settings = {'database': {
            'host': 'db.test', 'port': 3306, 'user': 'app',
            'password': 'test-only', 'database': 'test_db',
        }}

        create_app(settings)

        migrate.assert_called_once()
        self.assertEqual(migrate.call_args.args[0].config, settings['database'])

    @patch('combraca.app.api.apply_migrations')
    def test_create_app_sem_database_nao_tenta_migrar(self, migrate):
        create_app({})

        migrate.assert_not_called()

    @patch('combraca.app.config.http.autenticar_usuario')
    def test_painel_login_aceita_usuario_e_senha(self, autenticar):
        autenticar.return_value = {'id': 5, 'nome': 'Maria', 'numero_aceso': 45}

        response = self.client.post(
            '/painel/login',
            json={'codigo': '45', 'senha': 'secret'},
            headers={'Authorization': 'Bearer teste-token'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['usuario']['nome'], 'Maria')
        autenticar.assert_called_once_with('45', 'secret', None)

    @patch('combraca.app.config.http.autenticar_usuario', side_effect=ValueError('detalhe interno'))
    def test_painel_login_nao_expoe_detalhes_internos(self, autenticar):
        response = self.client.post(
            '/painel/login', json={'codigo': '45', 'senha': 'secret'}
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json, {'error': 'Usuário ou senha inválidos.'})
        self.assertNotIn('detalhe interno', response.get_data(as_text=True))
        autenticar.assert_called_once()

    @patch('combraca.app.config.http.autenticar_usuario')
    def test_header_de_login_aceita_autenticacao_programatica(self, autenticar):
        autenticar.return_value = {'id': 8, 'nome': 'Roberto', 'numero_aceso': 77}

        response = self.client.get(
            '/painel/estado',
            headers={
                'X-Login-User': '77',
                'X-Login-Password': 'secret',
            },
        )

        self.assertEqual(response.status_code, 200)
        autenticar.assert_called_once_with('77', 'secret', None)

    def test_rota_v2_rejeita_localhost_para_origem_remota(self):
        response = self.client.post(
            '/v2/database/test',
            environ_overrides={'REMOTE_ADDR': '192.0.2.10'},
            headers={
                'Authorization': 'Bearer teste-token',
                'X-Forwarded-For': '127.0.0.1',
                'X-Database-Host': 'localhost',
                'X-Database-Port': '3306',
                'X-Database-User': 'app',
                'X-Database-Password': 'secret',
                'X-Database-Name': 'db_test',
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('localhost', response.json['error'])

    @patch('combraca.app.data.database.DataBase._pymysql_connect')
    def test_rota_v2_aceita_localhost_para_origem_loopback(self, connect):
        for address, host in [('127.0.0.1', 'localhost'), ('::1', '::1')]:
            with self.subTest(address=address, host=host):
                response = self.client.post(
                    '/v2/database/test',
                    environ_overrides={'REMOTE_ADDR': address},
                    headers={
                        'Authorization': 'Bearer teste-token',
                        'X-Database-Host': host,
                        'X-Database-Port': '3306',
                        'X-Database-User': 'app',
                        'X-Database-Password': 'secret',
                        'X-Database-Name': 'db_test',
                    },
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(connect.call_args.kwargs['host'], host)
        self.assertEqual(connect.return_value.close.call_count, 2)

    @patch('combraca.app.controller.v2.routes.DataBase.connect')
    def test_rota_v2_valida_database_enviado_pelo_header(self, mock_connect):
        response = self.client.post(
            '/v2/database/test',
            headers={
                'Authorization': 'Bearer teste-token',
                'X-Database-Host': 'db.empresa.com',
                'X-Database-Port': '3306',
                'X-Database-User': 'app',
                'X-Database-Password': 'secret',
                'X-Database-Name': 'db_test',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['status'], 'ok')
        self.assertEqual(response.json['database'], 'db_test')
        self.assertNotIn('password', response.json)
        mock_connect.assert_called_once()


if __name__ == '__main__':
    unittest.main()
