"""Coordenação dos envios; dependências externas são injetadas na composição."""
import base64
from contextlib import nullcontext
from functools import partial
import logging
from queue import Queue
from threading import Condition, Lock, Thread
from time import monotonic, sleep, time
from uuid import uuid4

from ..data.entities import EnvioWhatsapp

browser_lock = Lock()


class Envios:
    def __init__(self, login_timeout=300, response_wait=2, login_context=None,
                 profile_context=None, repository=None, events=None):
        self.login_timeout = login_timeout
        self.response_wait = response_wait
        self.login_context = login_context or (lambda callback, timeout: nullcontext())
        self.profile_context = profile_context or (lambda callback: nullcontext())
        self.repository = repository
        self.events = events
        self._condition = Condition()
        self._jobs = {}
        self._queue = Queue(maxsize=100)
        self._worker = Thread(target=self._processar_fila, daemon=True, name='recado_rapido-fila')
        self._worker.start()

    def iniciar(self, action, cleanup=None, metadata=None, report_progress=False):
        full = False
        try:
            with self._condition:
                if self._queue.full():
                    full = True
                else:
                    job = self._novo(metadata or {})
                    self._jobs[job['request_id']] = job
                    self._queue.put_nowait((job, action, cleanup, report_progress))
        except Exception:
            if cleanup:
                cleanup()
            raise
        if full:
            return self._fila_cheia(cleanup)
        self._publish(job)
        return self._aguardar(job)

    @staticmethod
    def _fila_cheia(cleanup):
        if cleanup:
            cleanup()
        return {'error': 'A fila de envios está cheia.'}, 429

    def _novo(self, metadata):
        self._expirar()
        request_id = uuid4().hex
        job = {'request_id': request_id, 'status': 'fila', 'criado_em': int(time() * 1000), **metadata}
        if self.repository:
            record = self.repository.criar(self._entity(job))
            job['record_id'] = record.id
            job['data_envio'] = record.data_envio
        return job

    @staticmethod
    def _entity(job):
        return EnvioWhatsapp(
            id=None, envio_id=job['request_id'], data_envio=None,
            id_entidade=job.get('id_entidade'), contato=job.get('contact_name', ''),
            telefone=job.get('phone_no', ''), tipo=job['tipo'], mensagem=job['mensagem'],
            status='FILA', enviado='N',
        )

    def _expirar(self):
        now = monotonic()
        expired = [key for key, job in self._jobs.items()
                   if job.get('finished') and now - job['finished'] >= 600]
        for key in expired:
            del self._jobs[key]

    def _aguardar(self, job):
        with self._condition:
            ready = lambda: job['status'] != 'enviando'
            self._condition.wait_for(ready, timeout=self.response_wait)
            return self._resposta(job)

    def _atualizar(self, job, qr_code=None):
        status = 'aguardando_login' if qr_code else 'enviando'
        if self.repository:
            self.repository.atualizar(job['request_id'], status.upper())
        with self._condition:
            job['status'] = status
            if qr_code:
                job['qr_code'] = 'data:image/png;base64,' + base64.b64encode(qr_code).decode('ascii')
            else:
                job.pop('qr_code', None)
            self._condition.notify_all()
        self._publish(job)

    def _atualizar_perfil(self, profile):
        if self.events:
            self.events.update_profile(profile)

    def _resultado(self, job, action, report_progress=False):
        callback = partial(self._atualizar, job)
        profile_callback = self._atualizar_perfil
        with self.profile_context(profile_callback), self.login_context(callback, self.login_timeout):
            progress = partial(self._atualizar_etapa, job)
            sent = action(progress) if report_progress else action()
            if sent is True:
                return {'status': 'concluido', 'sent': True}
        return self._falha('O WhatsApp não confirmou o envio.')

    def _atualizar_etapa(self, job, etapa):
        job['etapa'] = etapa
        self._publish(job)

    @staticmethod
    def _falha(message):
        return {'status': 'falha', 'sent': False, 'error': message}

    def _tentar(self, job, action, report_progress=False):
        try:
            return self._resultado(job, action, report_progress)
        except Exception:
            logging.getLogger(__name__).exception('Falha no envio Recado Rápido')
            return self._falha('Falha no envio. Consulte o log do servidor.')

    def _processar_fila(self):
        while True:
            job, action, cleanup, report_progress = self._queue.get()
            try:
                self._executar(job, action, cleanup, report_progress)
            except Exception:
                logging.getLogger(__name__).exception('Falha inesperada no worker da fila')
                self._finalizar(job, self._falha('Falha inesperada no envio.'))
            finally:
                if job.get('finalizado_em'):
                    sleep(1)
                self._queue.task_done()

    def _executar(self, job, action, cleanup, report_progress=False):
        result = self._falha('Falha ao iniciar o envio.')
        acquired = False
        try:
            browser_lock.acquire()
            acquired = True
            job['etapa'] = 'preparando'
            job['inicio_em'] = int(time() * 1000)
            self._alterar_status(job, 'enviando')
            result = self._tentar(job, action, report_progress)
        except Exception:
            logging.getLogger(__name__).exception('Falha ao iniciar o envio')
            result = self._falha('Falha no envio. Consulte o log do servidor.')
        result = self._limpar(cleanup, result)
        try:
            self._finalizar(job, result)
        finally:
            if acquired:
                browser_lock.release()

    def _limpar(self, cleanup, result):
        try:
            if cleanup:
                cleanup()
            return result
        except Exception:
            logging.getLogger(__name__).exception('Falha na limpeza do envio Recado Rápido')
            return self._falha('Falha no envio. Consulte o log do servidor.')

    def _alterar_status(self, job, status, result=None):
        if self.repository:
            sent = 'S' if (result or {}).get('sent') else 'N'
            self.repository.atualizar(job['request_id'], self._db_status(status), sent,
                                      (result or {}).get('error'), status in ('concluido', 'falha'))
        with self._condition:
            job['status'] = status
            if status == 'concluido':
                job['etapa'] = 'confirmado'
            job.update(result or {})
            self._condition.notify_all()
        self._publish(job)

    @staticmethod
    def _db_status(status):
        return {'fila': 'FILA', 'enviando': 'ENVIANDO', 'aguardando_login': 'AGUARDANDO_LOGIN',
                'concluido': 'ENVIADO', 'falha': 'FALHOU'}[status]

    def _finalizar(self, job, result):
        final_status = result['status']
        job['finalizado_em'] = int(time() * 1000)
        try:
            self._alterar_status(job, final_status, result)
        except Exception:
            logging.getLogger(__name__).exception('Falha ao persistir o resultado do envio')
            result = self._falha('Falha ao salvar o resultado do envio no banco.')
        with self._condition:
            job.pop('qr_code', None)
            job.update(result, finished=monotonic())
            self._condition.notify_all()
        self._publish(job)

    def _publish(self, job):
        if not self.events:
            return
        record = {
            'id': job.get('record_id'), 'envio_id': job['request_id'],
            'id_entidade': job.get('id_entidade'),
            'contato': job.get('contact_name', ''), 'telefone': job.get('phone_no', ''),
            'tipo': job.get('tipo', ''), 'mensagem': job.get('mensagem', ''),
            'status': self._db_status(job['status']), 'enviado': 'S' if job.get('sent') else 'N',
            'erro': job.get('error'), 'record_id': job.get('record_id'),
            'data_envio': job.get('data_envio'), 'etapa': job.get('etapa'),
            'criado_em': job.get('criado_em'), 'inicio_em': job.get('inicio_em'),
            'finalizado_em': job.get('finalizado_em'),
            'usuario_nome': job.get('usuario_nome'), 'usuario_numero': job.get('usuario_numero'),
        }
        self.events.publish('envio', record)

    @staticmethod
    def _resposta(job):
        code = {'aguardando_login': 428, 'concluido': 200, 'falha': 502}.get(job['status'], 202)
        fields = ('request_id', 'status', 'sent', 'qr_code', 'error')
        return {key: job[key] for key in fields if key in job}, code

    def consultar(self, identifier):
        with self._condition:
            job = self._jobs.get(identifier)
            if job is None:
                return {'error': 'Envio não encontrado.'}, 404
            return self._resposta(job)
