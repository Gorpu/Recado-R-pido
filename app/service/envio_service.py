"""Prepara operações de envio sem conhecer requisições HTTP."""
from pathlib import Path

from .validacao import parametros, texto


class ServicoEnvio:
    def __init__(self, settings, envios, navegador):
        self.settings = settings
        self.envios = envios
        self.navegador = navegador

    def mensagem(self, data):
        options = parametros(data, self.settings)
        options['message'] = texto(data, 'message')
        metadata = self._metadata(options, 'MENSAGEM', options['message'])
        options.pop('id_entidade', None)
        action = lambda progress: self.navegador.mensagem(progress_callback=progress, **options)
        return self.envios.iniciar(action, metadata=metadata, report_progress=True)

    def documento(self, options, path, cleanup):
        metadata = self._metadata(options, 'ARQUIVO', Path(path).name)
        options = {key: value for key, value in options.items() if key != 'id_entidade'}
        action = lambda progress: self.navegador.documento(
            document_path=path, progress_callback=progress, **options
        )
        return self.envios.iniciar(action, cleanup, metadata, report_progress=True)

    @staticmethod
    def _metadata(options, kind, message):
        return {
            'id_entidade': options.get('id_entidade'), 'contact_name': options['contact_name'],
            'phone_no': options['phone_no'], 'tipo': kind, 'mensagem': message,
            'usuario_nome': options.get('usuario_nome'), 'usuario_numero': options.get('usuario_numero'),
        }
