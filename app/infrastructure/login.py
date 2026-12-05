"""Contexto de autenticação exclusivo da thread que controla o navegador."""
from contextlib import contextmanager
from contextvars import ContextVar


login_remoto = ContextVar('recado_rapido_login_remoto', default=None)
perfil_remoto = ContextVar('recado_rapido_perfil_remoto', default=None)


@contextmanager
def acompanhar_login(callback, timeout=300):
    token = login_remoto.set((callback, timeout))
    try:
        yield
    finally:
        login_remoto.reset(token)


@contextmanager
def acompanhar_perfil(callback):
    token = perfil_remoto.set(callback)
    try:
        yield
    finally:
        perfil_remoto.reset(token)
