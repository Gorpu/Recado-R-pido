"""Carregamento tardio da automação; importar a API não inicia o Chrome."""


class Navegador:
    def __init__(self, web_tool=None):
        self._web_tool = web_tool

    def ferramenta(self):
        if self._web_tool is None:
            from combraca.app.infrastructure.web_tool import WebTool
            self._web_tool = WebTool
        return self._web_tool

    def mensagem(self, **options):
        return self.ferramenta().sender_to_whatsapp_messager(**options)

    def documento(self, **options):
        return self.ferramenta().sender_to_whatsapp_document(**options)
