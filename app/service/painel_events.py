"""Fan-out de atualizações em tempo real sem consultas periódicas ao banco."""
from queue import Empty, Full, Queue
from threading import Lock


class PainelEvents:
    def __init__(self, max_clients=3, queue_size=100):
        self.max_clients = max_clients
        self.queue_size = queue_size
        self._lock = Lock()
        self._clients = set()
        self._profile = {'name': 'WhatsApp não conectado', 'avatar': None}

    def subscribe(self):
        with self._lock:
            if len(self._clients) >= self.max_clients:
                return None
            client = Queue(maxsize=self.queue_size)
            self._clients.add(client)
            return client

    def unsubscribe(self, client):
        with self._lock:
            self._clients.discard(client)

    def publish(self, event, data):
        with self._lock:
            clients = tuple(self._clients)
        for client in clients:
            self._send(client, event, data)

    def _send(self, client, event, data):
        try:
            client.put_nowait((event, data))
        except Full:
            self._replace_with_refresh(client)

    @staticmethod
    def _replace_with_refresh(client):
        while True:
            try:
                client.get_nowait()
            except Empty:
                break
        client.put_nowait(('refresh', {}))

    def update_profile(self, profile):
        with self._lock:
            if profile == self._profile:
                return
            self._profile = dict(profile)
        self.publish('profile', self.profile())

    def profile(self):
        with self._lock:
            return dict(self._profile)

    def clients(self):
        with self._lock:
            return len(self._clients)
