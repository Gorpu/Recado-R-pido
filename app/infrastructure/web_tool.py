from urllib.parse import quote
from contextlib import contextmanager
import re
from playwright.sync_api import sync_playwright
from .save_logs import SaveLogs as save_logs
import time
import os
from pathlib import Path
from ..config.read_config import ReadConfig
from .login import login_remoto, perfil_remoto
import base64


class WhatsAppLoginRequired(RuntimeError):
    """A sessao precisa de uma janela visivel para autenticacao."""


class WebTool:

    @staticmethod
    def whatsapp_esta_logado(page) -> bool:
        """Reconhece a interface autenticada, mesmo sem conversa selecionada."""
        return page.locator('#pane-side:visible, #main:visible').count() > 0

    @staticmethod
    def aguardar_login(page, timeout=None, headless=False) -> None:
        """Reaproveita o login ou aguarda QR code e carregamento das conversas.

        A ausência do QR code não significa que a sessão está autenticada.
        Só retorna quando a interface de conversas estiver disponível.
        """
        remoto = login_remoto.get()
        if remoto is not None and timeout is None:
            timeout = remoto[1]
        limite = None if timeout is None else time.monotonic() + timeout
        ultimo_qr = None
        ultima_captura = 0
        avisou_qr = False
        while True:
            if WebTool.whatsapp_esta_logado(page):
                if remoto is not None:
                    remoto[0]()
                return
            qr = page.locator(
                '[data-testid="qrcode"]:visible, '
                '[data-ref] canvas:visible, canvas[aria-label*="QR"]:visible'
            )
            qr_visivel = qr.count() > 0
            if qr_visivel and remoto is not None:
                codigo = qr.first.evaluate('(e) => e.closest("[data-ref]")?.getAttribute("data-ref") || e.outerHTML')
                agora = time.monotonic()
                if codigo != ultimo_qr or agora - ultima_captura >= 10:
                    remoto[0](qr.first.screenshot(type='png', timeout=5000))
                    ultimo_qr, ultima_captura = codigo, agora
            if qr_visivel and headless and remoto is None:
                raise WhatsAppLoginRequired('WhatsApp desconectado. Abra o envio com o navegador visível para ler o QR code.')
            if qr_visivel and not avisou_qr and remoto is None:
                print('WhatsApp desconectado. Leia o QR code no Chrome para continuar.', flush=True)
                avisou_qr = True
            restante = None if limite is None else limite - time.monotonic()
            if restante is not None and restante <= 0:
                raise TimeoutError('O WhatsApp não ficou pronto para envio. Leia o QR code, se exibido, e aguarde as conversas carregarem.')
            page.wait_for_timeout(500 if restante is None else min(500, restante * 1000))

    @staticmethod
    @contextmanager
    def abrir_whatsapp(headless=False):
        """Abre uma janela por envio e fecha antes do proximo item da fila."""
        with WebTool._abrir_whatsapp(headless) as page:
            yield page

    @staticmethod
    @contextmanager
    def sessao_envio():
        """Delimita o lote sem manter o navegador aberto entre os envios."""
        yield

    @staticmethod
    @contextmanager
    def _abrir_whatsapp(headless=False):
        """Usa o perfil persistente original do WebTool para todos os envios."""
        options = ReadConfig.chrome_options()
        with sync_playwright() as playwright:
            while True:
                context = playwright.chromium.launch_persistent_context(
                    **options,
                    headless=headless,
                    ignore_default_args=['--enable-automation'],
                )
                try:
                    page = context.pages[0] if context.pages else context.new_page()
                    page.goto('https://web.whatsapp.com/', wait_until='domcontentloaded')
                    try:
                        WebTool.aguardar_login(page, headless=headless)
                    except WhatsAppLoginRequired:
                        if not headless:
                            raise
                        headless = False
                        continue
                    WebTool._reportar_perfil(page)
                    yield page
                    return
                finally:
                    context.close()

    @staticmethod
    def _reportar_perfil(page):
        callback = perfil_remoto.get()
        if callback is not None:
            WebTool._capturar_perfil(page, callback)

    @staticmethod
    def _capturar_perfil(page, callback):
        try:
            avatar = page.locator('#side header img').first
            if avatar.count():
                WebTool._enviar_perfil(avatar, page, callback)
        except Exception:
            return

    @staticmethod
    def _enviar_perfil(avatar, page, callback):
        image = base64.b64encode(avatar.screenshot(timeout=2000)).decode('ascii')
        name = WebTool._nome_perfil(page)
        callback({'name': name, 'avatar': f'data:image/png;base64,{image}'})

    @staticmethod
    def _nome_perfil(page):
        header = page.locator('#side header').first
        return header.get_attribute('aria-label') or 'Perfil do WhatsApp'

    @staticmethod
    def abrir_conversa(page, phone_no, wait_time=30, message=None):
        url = f'https://web.whatsapp.com/send?phone={quote(phone_no)}'
        if message is not None:
            url += f'&text={quote(message)}'
        page.goto(url, wait_until='domcontentloaded')
        page.locator('#main').wait_for(state='visible', timeout=max(30000, int(wait_time * 1000)))
 
    @staticmethod
    def _arrastar_documento(page, document_path, timeout=10):
        """Arrasta arquivos locais pelo protocolo de entrada do Chrome.

        DragEvent criado por JavaScript não equivale a um arraste externo:
        o navegador o identifica como sintético. Aqui o Chrome cria os eventos
        e fornece os arquivos ao alvo real sob as coordenadas da conversa.
        """
        caminhos = [document_path] if isinstance(document_path, (str, Path)) else list(document_path)
        if not caminhos:
            raise ValueError('Informe ao menos um arquivo para enviar.')
        arquivos = []
        for caminho in caminhos:
            arquivo = Path(caminho).resolve(strict=True)
            if not arquivo.is_file():
                raise ValueError(f'O caminho não é um arquivo: {arquivo}')
            arquivos.append(str(arquivo))
        conversa = page.locator('#main')
        conversa.wait_for(state='visible')
        conversa.scroll_into_view_if_needed()
        caixa = conversa.bounding_box()
        if not caixa or caixa['width'] <= 0 or caixa['height'] <= 0:
            raise RuntimeError('A conversa não está visível para receber arquivos.')
        ponto = dict(x=caixa['x'] + caixa['width'] / 2,
                     y=caixa['y'] + caixa['height'] / 2)
        dados = dict(items=[], files=arquivos, dragOperationsMask=1)
        sessao = page.context.new_cdp_session(page)
        observador = page.evaluate_handle("""() => {
            const estado = {evento: null, alvo: null, inicial: null};
            estado.entrada = e => { estado.inicial ??= e.target; };
            estado.movimento = e => {
                estado.evento = e;
                estado.alvo = e.target;
            };
            window.addEventListener('dragenter', estado.entrada, true);
            window.addEventListener('dragover', estado.movimento, true);
            return estado;
        }""")
        try:
            sessao.send('Input.dispatchDragEvent', dict(type='dragEnter', data=dados, **ponto))
            inicio = time.monotonic()
            aceito_desde = None
            ultimo_alvo = None
            while time.monotonic() - inicio < timeout:
                # A área de soltura pode ficar fora do centro original da conversa.
                areas = page.get_by_text(re.compile(
                    r'^(?:arraste|solte|drag|drop)\b.*(?:arquiv|aqui|file|here)', re.I))
                for indice in range(areas.count()):
                    area = areas.nth(indice)
                    if area.is_visible():
                        retangulo = area.bounding_box()
                        if retangulo:
                            ponto = dict(x=retangulo['x'] + retangulo['width'] / 2,
                                         y=retangulo['y'] + retangulo['height'] / 2)
                            break
                observador.evaluate('(e) => { e.evento = null; }')
                sessao.send('Input.dispatchDragEvent', dict(type='dragOver', data=dados, **ponto))
                estado = observador.evaluate('''e => ({
                    aceitou: !!e.evento && e.evento.defaultPrevented && e.evento.dataTransfer.dropEffect !== 'none',
                    mudou: e.alvo !== e.inicial,
                    ponto: e.alvo ? e.alvo.getBoundingClientRect().toJSON() : null
                })''')
                agora = time.monotonic()
                if estado['aceitou']:
                    if aceito_desde is None or estado['ponto'] != ultimo_alvo:
                        aceito_desde = agora
                    # Só solte depois que o alvo aceitar o arraste e estabilizar.
                    if agora - aceito_desde >= 0.3 and (estado['mudou'] or agora - inicio >= 1):
                        sessao.send('Input.dispatchDragEvent', dict(type='drop', data=dados, **ponto))
                        return
                else:
                    aceito_desde = None
                ultimo_alvo = estado['ponto']
                page.wait_for_timeout(100)
            raise TimeoutError('A área de anexos não aceitou os arquivos. Nenhum arquivo foi solto ou enviado.')
        finally:
            try:
                sessao.send('Input.cancelDragging')
            finally:
                try:
                    observador.evaluate('''e => {
                        window.removeEventListener('dragenter', e.entrada, true);
                        window.removeEventListener('dragover', e.movimento, true);
                    }''')
                finally:
                    observador.dispose()
                    sessao.detach()

    @staticmethod
    def _anexar_documentos(page, caminhos, timeout=30000):
        """Seleciona documentos pelo menu Anexar do WhatsApp."""
        caminhos = [caminhos] if isinstance(caminhos, (str, Path)) else list(caminhos)
        if not caminhos:
            raise ValueError('Informe ao menos um arquivo para enviar.')
        arquivos = [Path(caminho).resolve(strict=True) for caminho in caminhos]
        for arquivo in arquivos:
            if not arquivo.is_file():
                raise ValueError(f'O caminho não é um arquivo: {arquivo}')
        anexar = page.locator(
            '#main button[aria-label="Anexar"], #main button[aria-label="Attach"], '
            '#main [role="button"][title="Anexar"], #main [role="button"][title="Attach"], '
            '#main button:has([data-icon="plus-rounded"]), '
            '#main [role="button"]:has([data-icon="clip"]), '
            '#main button:has([data-icon="wds-ic-plus-rounded"])'
        ).filter(visible=True).last
        anexar.click(timeout=timeout)
        documento = page.get_by_text(re.compile(r'^(Documento|Documentos|Document|Documents)$')).last
        with page.expect_file_chooser(timeout=timeout) as escolha:
            documento.click(timeout=timeout)
        escolha.value.set_files([str(arquivo) for arquivo in arquivos], timeout=timeout)
        return arquivos

    @staticmethod
    def enviar_arquivos_conversa(page, caminhos, wait_time=30, progress_callback=None):
        """Anexa documentos na conversa aberta e confirma a prévia de envio.

        Serve tanto para boleto quanto para Pix, sem conhecer o conteúdo do PDF.
        Não repete o clique em caso de falha, para evitar envios duplicados.
        """
        timeout = max(10000, int(wait_time * 1000))
        page.locator('#main').wait_for(state='visible', timeout=timeout)
        arquivos = WebTool._anexar_documentos(page, caminhos, timeout)
        for arquivo in arquivos:
            page.get_by_text(arquivo.name, exact=True).last.wait_for(state='visible', timeout=timeout)
        # A prévia de documentos também usa botões apenas com ícone, sem nome
        # acessível "Enviar". Inclua ambos os formatos e descarte os ocultos.
        seletores = (
            'button[aria-label^="Enviar "][aria-label*="selecionado"]:visible, '
            '[role="button"][aria-label^="Enviar "][aria-label*="selecionado"]:visible, '
            'button[aria-label^="Send "][aria-label*="item"]:visible, '
            '[role="button"][aria-label^="Send "][aria-label*="item"]:visible, '
            'button[aria-label="Enviar"]:visible, button[aria-label="Send"]:visible, '
            '[role="button"][aria-label="Enviar"]:visible, '
            '[role="button"][aria-label="Send"]:visible, '
            'button:has([data-icon="send"]):visible, '
            '[role="button"]:has([data-icon="send"]):visible, '
            'button:has([data-icon="wds-ic-send-filled"]):visible, '
            '[role="button"]:has([data-icon="wds-ic-send-filled"]):visible'
        )
        # Nunca use o botão do compositor de texto enquanto a prévia carrega.
        enviar = page.locator(', '.join(
            f'{seletor.strip()}:not(#main footer *)' for seletor in seletores.split(',')
        )).last
        enviar.wait_for(state='visible', timeout=timeout)
        WebTool._reportar_etapa(progress_callback, 'enviando')
        enviar.click(timeout=timeout)
        enviar.wait_for(state='hidden', timeout=max(30000, timeout))

    @staticmethod
    def _reportar_etapa(callback, stage):
        if callback:
            callback(stage)

    @staticmethod
    def sender_to_whatsapp_messager(phone_no: str, message: str, contact_name: str, wait_time: float = 10, window_time=5, headless=False, show_logs=True, progress_callback=None):
        try:
            with WebTool.abrir_whatsapp(headless=headless) as page:
                WebTool._reportar_etapa(progress_callback, 'abrindo_conversa')
                WebTool.abrir_conversa(page, phone_no, wait_time, message)
                botao_enviar = page.get_by_role('button', name=re.compile(r'^(Enviar|Send)$')).last
                botao_enviar.wait_for(state='visible', timeout=max(10000, int(wait_time * 1000)))
                WebTool._reportar_etapa(progress_callback, 'enviando')
                botao_enviar.click()

                time.sleep(window_time)

            return True

        except Exception as e:
            print(f"error: {e}")
            if show_logs:
                save_logs.save(f"\nContact: {contact_name}:\nPhone : {phone_no}\nLog:\n{e}")
            return False

    @staticmethod
    def sender_to_whatsapp_document(
        phone_no: str,
        document_path: str,
        contact_name: str,
        wait_time: float = 10,
        window_time: float = 5,
        headless: bool = False,
        show_logs: bool = True,
        progress_callback=None,
    ) -> bool:
        try:
            if not os.path.isfile(document_path):
                raise FileNotFoundError(document_path)
            WebTool._reportar_etapa(progress_callback, 'abrindo_conversa')
            with WebTool.abrir_whatsapp(headless=headless) as page:
                WebTool.abrir_conversa(page, phone_no, wait_time)
                WebTool.enviar_arquivos_conversa(page, document_path, wait_time, progress_callback)
                time.sleep(window_time)
            return True
        except Exception as error:
            print(f"error: {error}")
            if show_logs:
                save_logs.save(
                    f"\nContact: {contact_name}:\nPhone : {phone_no}\n"
                    f"Document: {document_path}\nLog:\n{error}"
                )
            return False
