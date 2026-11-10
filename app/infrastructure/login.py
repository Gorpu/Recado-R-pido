"""Contexto de autenticação exclusivo da thread que controla o navegador."""
from contextlib import contextmanager
from contextvars import ContextVar


login_remoto = ContextVar('combraca_login_remoto', default=None)


@contextmanager
def acompanhar_login(callback, timeout=300):
    token = login_remoto.set((callback, timeout))
    try:
        yield
    finally:
        login_remoto.reset(token)
