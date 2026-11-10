"""Coordenação dos envios; dependências externas são injetadas na composição."""
import base64
from contextlib import nullcontext
from functools import partial
import logging
from threading import Condition, Lock, Thread
from time import monotonic
from uuid import uuid4

browser_lock = Lock()


class Envios:
    def __init__(self, login_timeout=300, response_wait=2, login_context=None):
        self.login_timeout = login_timeout
        self.response_wait = response_wait
        self.login_context = login_context or (lambda callback, timeout: nullcontext())
        self._condition = Condition()
        self._jobs = {}

    def iniciar(self, action, cleanup=None):
        if not browser_lock.acquire(blocking=False):
            if cleanup:
                cleanup()
            return {'error': 'Há um envio em andamento no servidor.'}, 409
        job = self._iniciar_thread(action, cleanup)
        return self._aguardar(job)

    def _iniciar_thread(self, action, cleanup):
        job = None
        try:
            job = self._novo()
            Thread(target=self._executar, args=(job, action, cleanup), daemon=True, name='combraca-envio').start()
            return job
        except Exception:
            self._abortar(job, cleanup)
            raise

    def _abortar(self, job, cleanup):
        browser_lock.release()
        with self._condition:
            if job is not None:
                self._jobs.pop(job['request_id'], None)
        if cleanup:
            cleanup()

    def _novo(self):
        with self._condition:
            self._expirar()
            job = {'request_id': uuid4().hex, 'status': 'enviando'}
            self._jobs[job['request_id']] = job
            return job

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
        with self._condition:
            job['status'] = 'aguardando_login' if qr_code else 'enviando'
            if qr_code:
                job['qr_code'] = 'data:image/png;base64,' + base64.b64encode(qr_code).decode('ascii')
            else:
                job.pop('qr_code', None)
            self._condition.notify_all()

    def _resultado(self, job, action):
        callback = partial(self._atualizar, job)
        with self.login_context(callback, self.login_timeout):
            if action() is True:
                return {'status': 'concluido', 'sent': True}
        return self._falha('O WhatsApp não confirmou o envio.')

    @staticmethod
    def _falha(message):
        return {'status': 'falha', 'sent': False, 'error': message}

    def _tentar(self, job, action):
        try:
            return self._resultado(job, action)
        except Exception:
            logging.getLogger(__name__).exception('Falha no envio Combraca')
            return self._falha('Falha no envio. Consulte o log do servidor.')

    def _executar(self, job, action, cleanup):
        result = self._tentar(job, action)
        try:
            result = self._limpar(cleanup, result)
        finally:
            self._finalizar(job, result)

    def _limpar(self, cleanup, result):
        try:
            if cleanup:
                cleanup()
            return result
        except Exception:
            logging.getLogger(__name__).exception('Falha na limpeza do envio Combraca')
            return self._falha('Falha no envio. Consulte o log do servidor.')

    def _finalizar(self, job, result):
        # O próximo envio só pode começar depois da liberação dos temporários.
        browser_lock.release()
        with self._condition:
            job.pop('qr_code', None)
            job.update(result, finished=monotonic())
            self._condition.notify_all()

    @staticmethod
    def _resposta(job):
        code = {'aguardando_login': 428, 'concluido': 200, 'falha': 502}.get(job['status'], 202)
        return {key: value for key, value in job.items() if key != 'finished'}, code

    def consultar(self, identifier):
        with self._condition:
            job = self._jobs.get(identifier)
            if job is None:
                return {'error': 'Envio não encontrado.'}, 404
            return self._resposta(job)
