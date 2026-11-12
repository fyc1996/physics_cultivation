"""UE editor Python client for the offline ue-world/1 contract.

In the editor Python console, import WorldTransportClient from
world_transport_client, construct it with the adapter's port and token, and
call read_state(). Calls block. For an interactive tool, perform them on a
worker and consume results on the editor thread.
"""
import http.client
import json


class TransportError(RuntimeError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class WorldTransportClient:
    def __init__(self, port, token, timeout=10):
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError('invalid adapter port')
        self.port = port
        self.token = token
        self.timeout = timeout

    def request(self, route, payload=None):
        headers = {'Authorization': f'Bearer {self.token}'}
        body = None
        if payload is not None:
            headers['Content-Type'] = 'application/json'
            body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf-8')
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=self.timeout)
        try:
            connection.request('GET' if body is None else 'POST', route, body, headers)
            response = connection.getresponse()
            if response.headers.get_content_type() != 'application/json':
                raise TransportError(response.status, 'expected a JSON response')
            try:
                data = json.loads(response.read().decode('utf-8'))
            except ValueError as error:
                raise TransportError(response.status, 'invalid JSON response') from error
            if not isinstance(data, dict) or data.get('schema') != 'ue-world/1':
                raise TransportError(response.status, 'unsupported world transport schema')
            if response.status != 200:
                raise TransportError(response.status, data.get('error', response.reason))
            return data
        finally:
            connection.close()

    def read_state(self):
        return self.request('/api/state')

    def action(self, epoch, cid, verb, *, target=-1, item=0, quantity=0, price=0):
        return self.request('/api/action', dict(epoch=epoch, cid=cid, verb=verb,
                                              target=target, item=item, quantity=quantity, price=price))

    def world_action(self, epoch, cid, verb, **terms):
        return self.request('/api/action', dict(epoch=epoch, cid=cid, verb=verb, terms=terms))

    def step(self, epoch, at, seconds):
        return self.request('/api/step', dict(epoch=epoch, at=at, seconds=seconds))

    def save(self):
        return self.request('/api/save')

    def load(self, epoch, checkpoint):
        return self.request('/api/load', dict(epoch=epoch, checkpoint=checkpoint))
