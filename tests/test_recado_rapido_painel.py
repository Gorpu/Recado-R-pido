"""Testes do painel, SSE e fila serializada sem Chrome ou MySQL."""
from dataclasses import dataclass
from datetime import date, datetime
from threading import Event
from types import SimpleNamespace
import unittest

from app.api import create_app
from app.data.entities import Boleto
from app.service.envios import Envios


@dataclass
class Record:
    id: int
    envio_id: str
    data_envio: datetime
    id_entidade: int | None
    contato: str
    telefone: str
    tipo: str
    mensagem: str
    status: str
    enviado: str
    atualizado_em: datetime
    erro: str | None = None
    finalizado_em: datetime | None = None


class PainelTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'recado_rapido_api': {'token': 'painel-test'}})
        self.client = self.app.test_client()
    def test_painel_carrega_pagina_e_estado_sem_token(self):
        with self.client.get('/painel.html') as page:
            self.assertEqual(page.status_code, 200)
        self.app.extensions['recado_rapido_envios_whatsapp'].recentes = lambda: []
        self.assertEqual(self.client.get('/painel/estado').status_code, 200)

    def test_rota_assets_serve_recortes_de_etapas_e_rejeita_arquivo_ausente(self):
        headers = {'Authorization': 'Bearer painel-test'}
        for filename in ('envio-etapa-1.jpg', 'envio-etapa-2.jpg', 'envio-etapa-3.jpg'):
            with self.subTest(filename=filename):
                with self.client.get(f'/painel/assets/{filename}', headers=headers) as response:
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.mimetype, 'image/jpeg')
                    self.assertTrue(response.data.startswith(b'\xff\xd8'))

        with self.client.get('/painel/assets/nao-existe.jpg', headers=headers) as missing:
            self.assertEqual(missing.status_code, 404)

    def test_assets_de_etapa_sao_acessiveis_sem_token_como_a_pagina(self):
        with self.client.get('/painel/assets/envio-etapa-1.jpg') as response:
            self.assertEqual(response.status_code, 200)

    def test_openapi_marca_rotas_do_painel_sem_autenticacao(self):
        spec = self.client.get('/openapi.json').json

        self.assertEqual(spec['paths']['/painel/estado']['get']['security'], [])
        self.assertEqual(spec['paths']['/painel/eventos']['get']['security'], [])

    def test_snapshot_retorna_perfil_e_envios_persistidos(self):
        record = Record(9, 'abc123', datetime(2026, 11, 9), 7, 'Cliente', '5511', 'MENSAGEM', 'Olá', 'FALHOU', 'N', datetime(2026, 11, 9), 'Falha')
        boleto = Boleto(41, 7, 'D-41', 10, date(2026, 11, 30), enviado='S')
        self.app.extensions['recado_rapido_envios_whatsapp'].recentes = lambda: [record]
        self.app.extensions['recado_rapido_boletos_enviados'] = SimpleNamespace(enviados=lambda: [boleto])
        self.app.extensions['recado_rapido_painel_events'].update_profile({'name': 'Teste', 'avatar': 'data:image/png;base64,abc'})

        response = self.client.get('/painel/estado')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['profile']['name'], 'Teste')
        self.assertEqual(response.json['envios'][0]['status'], 'FALHOU')
        self.assertEqual(response.json['envios'][0]['id_entidade'], 7)
        self.assertEqual(response.json['boletos_enviados'][0]['id'], 41)
        self.assertEqual(response.json['boletos_enviados'][0]['enviado'], 'S')
        self.assertEqual(response.json['boletos_enviados'][0]['data_vencimento'], '2026-11-30')

    def test_sse_entrega_snapshot_e_evento_sem_polling(self):
        self.app.extensions['recado_rapido_envios_whatsapp'].recentes = lambda: []
        response = self.client.get('/painel/eventos', buffered=False)
        first = next(response.response).decode()
        self.app.extensions['recado_rapido_painel_events'].publish('envio', {'envio_id': 'live-1', 'status': 'ENVIADO'})
        second = next(response.response).decode()
        response.close()

        self.assertIn('event: snapshot', first)
        self.assertIn('event: envio', second)
        self.assertIn('live-1', second)
        self.assertEqual(self.app.extensions['recado_rapido_painel_events'].clients(), 0)

    def test_sse_nao_envia_cabecalho_hop_by_hop_connection(self):
        self.app.extensions['recado_rapido_envios_whatsapp'].recentes = lambda: []

        response = self.client.get('/painel/eventos', buffered=False)
        next(response.response)

        self.assertNotIn('Connection', response.headers)
        response.close()

    def test_limite_de_streams_encerra_conexoes_excedentes(self):
        self.app.extensions['recado_rapido_painel_events'].max_clients = 0

        response = self.client.get('/painel/eventos')

        self.assertEqual(response.status_code, 503)


class QueueTests(unittest.TestCase):
    def test_etapas_callback_sao_publicadas_ate_confirmacao(self):
        class FakeEvents:
            def __init__(self):
                self.records = []

            def publish(self, event, data):
                self.records.append((event, data))

        events = FakeEvents()
        service = Envios(response_wait=0.01, events=events)

        def action(progress):
            progress('abrindo_conversa')
            progress('enviando')
            return True

        result = service.iniciar(
            action,
            metadata={'tipo': 'MENSAGEM', 'mensagem': 'Olá'},
            report_progress=True,
        )
        service._queue.join()
        completed, status_code = service.consultar(result[0]['request_id'])
        envio_events = [data for event, data in events.records if event == 'envio']
        stages = [data['etapa'] for data in envio_events if data.get('etapa')]
        reported_stages = [stage for stage in stages if stage in (
            'abrindo_conversa', 'enviando', 'confirmado',
        )]

        self.assertEqual(completed['status'], 'concluido')
        self.assertEqual(status_code, 200)
        self.assertEqual(reported_stages[:3], ['abrindo_conversa', 'enviando', 'confirmado'])
        self.assertEqual(stages[-1], 'confirmado')
        confirmed = [data for data in envio_events if data.get('etapa') == 'confirmado']
        self.assertEqual(confirmed[-1]['status'], 'ENVIADO')

    def test_acao_legada_sem_callback_continua_sendo_executada(self):
        service = Envios(response_wait=0.01)

        result = service.iniciar(lambda: True)
        service._queue.join()
        completed, status_code = service.consultar(result[0]['request_id'])

        self.assertEqual(completed['status'], 'concluido')
        self.assertEqual(status_code, 200)

    def test_envios_sao_processados_em_ordem_fifo(self):
        started = Event()
        release = Event()
        order = []
        service = Envios(response_wait=0.01)

        def first_action():
            started.set()
            release.wait(2)
            order.append('primeiro')
            return True

        first = service.iniciar(first_action, metadata={'tipo': 'MENSAGEM', 'mensagem': '1'})
        self.assertTrue(started.wait(1))
        second = service.iniciar(lambda: order.append('segundo') is None, metadata={'tipo': 'MENSAGEM', 'mensagem': '2'})
        release.set()
        service._queue.join()

        self.assertIn(first[0]['status'], ('fila', 'enviando'))
        self.assertEqual(second[0]['status'], 'fila')
        self.assertEqual(order, ['primeiro', 'segundo'])
        status = service._resposta(service._jobs[second[0]['request_id']])[0]
        self.assertEqual(status['status'], 'concluido')
        self.assertNotIn('mensagem', status)

    def test_persiste_registro_antes_do_envio_e_publica_sucesso(self):
        class FakeRepository:
            def __init__(self):
                self.statuses = []
                self.created = None

            def criar(self, entity):
                self.created = entity
                return SimpleNamespace(id=3, data_envio=datetime(2026, 11, 9))

            def atualizar(self, envio_id, status, enviado='N', erro=None, finalizado=False):
                self.statuses.append((status, enviado))

        class FakeEvents:
            def __init__(self):
                self.records = []

            def publish(self, event, data):
                self.records.append((event, data))

        repository, events = FakeRepository(), FakeEvents()
        service = Envios(response_wait=0.01, repository=repository, events=events)
        result = service.iniciar(
            lambda: repository.created is not None,
            metadata={'tipo': 'MENSAGEM', 'mensagem': 'Olá', 'id_entidade': 17},
        )
        service._queue.join()

        self.assertIn(result[0]['status'], ('fila', 'enviando', 'concluido'))
        self.assertEqual(repository.created.id_entidade, 17)
        self.assertEqual(repository.created.mensagem, 'Olá')
        self.assertIn(('ENVIADO', 'S'), repository.statuses)
        self.assertTrue(any(event == 'envio' and data['status'] == 'ENVIADO' for event, data in events.records))


if __name__ == '__main__':
    unittest.main()
