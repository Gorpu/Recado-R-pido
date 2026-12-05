"""Testes unitários de validação, serviços e uploads."""
from io import BytesIO
from pathlib import Path
from contextlib import nullcontext
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

from werkzeug.datastructures import FileStorage

from combraca.app.infrastructure.documentos import preparar_documento
from combraca.app.infrastructure.web_tool import WebTool
from combraca.app.service.envio_service import ServicoEnvio
from combraca.app.service.validacao import parametros, segundos


class ValidacaoTests(unittest.TestCase):
    def test_parametros_aplica_defaults_e_configuracoes(self):
        data = {'phone_no': '123', 'contact_name': 'Cliente'}
        settings = {'wait_time': 12, 'headless_browser': True}

        result = parametros(data, settings)

        self.assertEqual(result['wait_time'], 12)
        self.assertEqual(result['window_time'], 5)
        self.assertTrue(result['headless'])
        self.assertTrue(result['show_logs'])

    def test_parametros_rejeita_campos_obrigatorios_ausentes(self):
        with self.assertRaisesRegex(ValueError, 'Informe phone_no'):
            parametros({'contact_name': 'Cliente'}, {})

    def test_segundos_rejeita_valores_invalidos_e_fora_do_limite(self):
        for value in ('abc', float('nan'), -1, 3601):
            with self.subTest(value=value), self.assertRaises(ValueError):
                segundos(value, 'wait_time')

    def test_segundos_aceita_limites(self):
        self.assertEqual(segundos(0, 'wait_time'), 0)
        self.assertEqual(segundos(3600, 'wait_time'), 3600)


class ServicoEnvioTests(unittest.TestCase):
    def test_mensagem_entrega_acao_ao_coordenador(self):
        class Coordenador:
            def iniciar(self, action, cleanup=None, metadata=None, report_progress=False):
                self.metadata = metadata
                return action(lambda _stage: None) if report_progress else action()

        class Navegador:
            def mensagem(self, **options):
                return options

        service = ServicoEnvio({}, Coordenador(), Navegador())
        data = {'phone_no': '123', 'contact_name': 'Cliente', 'message': 'Olá'}

        result = service.mensagem(data)

        self.assertEqual(result['phone_no'], '123')
        self.assertEqual(result['message'], 'Olá')
        self.assertEqual(result['wait_time'], 10)
        self.assertTrue(callable(result['progress_callback']))

    def test_mensagem_persiste_entidade_e_texto_sem_passar_entidade_ao_navegador(self):
        class Coordenador:
            def iniciar(self, action, cleanup=None, metadata=None, report_progress=False):
                self.metadata = metadata
                return action(lambda _stage: None) if report_progress else action()

        class Navegador:
            def mensagem(self, **options):
                return options

        coordinator = Coordenador()
        result = ServicoEnvio({}, coordinator, Navegador()).mensagem({
            'phone_no': '123', 'contact_name': 'Cliente', 'message': 'Cobrança', 'id_entidade': 7,
        })

        self.assertNotIn('id_entidade', result)
        self.assertEqual(coordinator.metadata['id_entidade'], 7)
        self.assertEqual(coordinator.metadata['mensagem'], 'Cobrança')


class DocumentoTests(unittest.TestCase):
    def test_preparar_documento_grava_arquivo_e_libera_temporario(self):
        upload = FileStorage(stream=BytesIO(b'conteudo'), filename='boleto.pdf')

        path, cleanup = preparar_documento([upload])
        temporary_directory = Path(path).parent
        try:
            self.assertEqual(Path(path).name, 'boleto.pdf')
            self.assertEqual(Path(path).read_bytes(), b'conteudo')
        finally:
            cleanup()

        self.assertFalse(temporary_directory.exists())

    def test_preparar_documento_rejeita_upload_ausente(self):
        with self.assertRaisesRegex(ValueError, 'exatamente um arquivo'):
            preparar_documento([])


class WebToolCallbackTests(unittest.TestCase):
    def setUp(self):
        self.page = MagicMock()

    def test_mensagem_reporta_etapas_e_preserva_chamada_sem_callback(self):
        stages = []
        with patch.object(WebTool, 'abrir_whatsapp', side_effect=lambda **_: nullcontext(self.page)), \
             patch.object(WebTool, 'abrir_conversa') as abrir_conversa, \
             patch('combraca.app.infrastructure.web_tool.time.sleep'):
            sent = WebTool.sender_to_whatsapp_messager(
                '5511999999999', 'Olá', 'Cliente', window_time=0,
                progress_callback=stages.append,
            )
            legacy_sent = WebTool.sender_to_whatsapp_messager(
                '5511999999999', 'Olá', 'Cliente', window_time=0,
            )

        self.assertTrue(sent)
        self.assertTrue(legacy_sent)
        self.assertEqual(stages, ['abrindo_conversa', 'enviando'])
        self.assertEqual(abrir_conversa.call_count, 2)

    def test_documento_encaminha_etapas_e_aceita_chamada_sem_callback(self):
        with TemporaryDirectory() as directory:
            document = Path(directory) / 'recorte.pdf'
            document.write_bytes(b'dados de teste')
            stages = []
            received_callbacks = []

            def send_files(_page, _path, _wait_time, progress_callback=None):
                received_callbacks.append(progress_callback)
                if progress_callback:
                    progress_callback('enviando')

            with patch.object(WebTool, 'abrir_whatsapp', side_effect=lambda **_: nullcontext(self.page)), \
                 patch.object(WebTool, 'abrir_conversa') as abrir_conversa, \
                 patch.object(WebTool, 'enviar_arquivos_conversa', side_effect=send_files), \
                 patch('combraca.app.infrastructure.web_tool.time.sleep'):
                sent = WebTool.sender_to_whatsapp_document(
                    '5511999999999', str(document), 'Cliente', window_time=0,
                    progress_callback=stages.append,
                )
                legacy_sent = WebTool.sender_to_whatsapp_document(
                    '5511999999999', str(document), 'Cliente', window_time=0,
                )

        self.assertTrue(sent)
        self.assertTrue(legacy_sent)
        self.assertEqual(stages, ['abrindo_conversa', 'enviando'])
        self.assertTrue(callable(received_callbacks[0]))
        self.assertIsNone(received_callbacks[1])
        self.assertEqual(abrir_conversa.call_count, 2)


if __name__ == '__main__':
    unittest.main()
