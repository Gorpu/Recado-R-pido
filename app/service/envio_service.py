"""Prepara operações de envio sem conhecer requisições HTTP."""
from functools import partial

from .validacao import parametros, texto


class ServicoEnvio:
    def __init__(self, settings, envios, navegador):
        self.settings = settings
        self.envios = envios
        self.navegador = navegador

    def mensagem(self, data):
        options = parametros(data, self.settings)
        options['message'] = texto(data, 'message')
        return self.envios.iniciar(partial(self.navegador.mensagem, **options))

    def documento(self, options, path, cleanup):
        action = partial(self.navegador.documento, document_path=path, **options)
        return self.envios.iniciar(action, cleanup)
