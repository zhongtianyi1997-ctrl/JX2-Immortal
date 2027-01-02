"""Private login and character admission APIs. Never bind to a LAN or the Internet."""
import contextlib
import hmac
import http.client
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
import secrets
import sqlite3
import tempfile
import threading

from accounts import Accounts, operator_root, request
from patch import LoopbackServer

LOCAL = '127.0.0.1'
LIMIT = 4096
DENIED = {'ok': False}


def dispatch(store, scope, body):
    try:
        data = json.loads(body.decode('utf-8'))
        if not isinstance(data, dict) or len(body) > LIMIT:
            return DENIED
        if scope == 'login':
            return request(store, data)
        if scope == 'session':
            op = data.get('op')
            field = 'ticket' if op == 'enter' else 'lease'
            if op in ('enter', 'heartbeat', 'leave') and set(data) == {'op', field}:
                reply = store.game_session(op, data[field])
                if reply is not None:
                    return {'ok': True, **reply}
    except (ValueError, RecursionError, OSError, sqlite3.Error):
        pass
    return DENIED


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def log_message(self, *args):
        pass

    def reply(self, code, obj=DENIED):
        data = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        def only(name):
            values = self.headers.get_all(name, [])
            return values[0] if len(values) == 1 else ''

        if (only('Host') != f'{LOCAL}:{self.server.server_port}' or 'Origin' in self.headers
                or 'Transfer-Encoding' in self.headers or 'Expect' in self.headers
                or only('Content-Type') != 'application/json'):
            return self.reply(400)
        key = self.server.keys.get(self.path)
        auth = only('Authorization')
        if not key or not auth.isascii() or not hmac.compare_digest(auth, 'Bearer ' + key):
            return self.reply(403)
        length = only('Content-Length')
        if not (length.isascii() and length.isdecimal() and len(length) <= 4 and 0 < int(length) <= LIMIT):
            return self.reply(400)
        body = self.rfile.read(int(length))
        if len(body) != int(length):
            return self.reply(400)
        result = dispatch(self.server.store, self.path.removeprefix('/v1/'), body)
        self.reply(200 if result['ok'] else 403, result)


class Server(LoopbackServer):
    allow_reuse_address = False
    daemon_threads = False

    def handle_error(self, request, client_address):
        # Do not log requests or credentials, including on an interrupted connection.
        pass

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class PrivateHost:
    """One local listener with separate capabilities for the login and session services."""
    def __init__(self, store):
        self.store = store
        self.server = None
        self.stack = contextlib.ExitStack()

    def start(self):
        if self.server is not None:
            raise ValueError('Already running')
        with contextlib.ExitStack() as stack:
            server = stack.enter_context(Server((LOCAL, 0), Handler))
            server.store = self.store
            server.slots = threading.BoundedSemaphore(4)
            server.keys = {'/v1/' + role: secrets.token_hex(32) for role in ('login', 'session')}
            worker = threading.Thread(target=server.serve_forever, args=(0.1,), daemon=True)
            worker.start()
            stack.callback(worker.join)
            stack.callback(server.shutdown)
            self.stack = stack.pop_all()
            self.server = server
        return self

    def close(self):
        self.server = None
        self.stack.close()

    def call(self, scope, **message):
        server = self.server
        if not server:
            raise OSError('Host stopped')
        path = '/v1/' + scope
        with contextlib.closing(http.client.HTTPConnection(LOCAL, server.server_port, timeout=10)) as conn:
            conn.request('POST', path, json.dumps(message, ensure_ascii=False).encode('utf-8'),
                         {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + server.keys[path]})
            with conn.getresponse() as reply:
                if reply.status != 200:
                    return DENIED
                return json.loads(reply.read(16384))

    @contextlib.contextmanager
    def adapter_files(self):
        # Only the explicitly started command-line host shares keys with local adapters.
        with tempfile.TemporaryDirectory(prefix='jx2-host-') as tmp:
            for path, key in self.server.keys.items():
                dest = Path(tmp) / (path.split('/')[-1] + '.json')
                fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, 'w', encoding='utf-8') as out:
                    json.dump(dict(port=self.server.server_port, path=path, key=key), out)
            yield Path(tmp)


def login_character(call, name, password, *, character=None, display=None):
    """Transfer to a session credential without forwarding the password or login token."""
    result = call('login', op='login', name=name, password=password)
    if not result['ok']:
        return None
    token = result['token']
    entered = False
    try:
        if display is not None:
            created = call('login', op='character.create', token=token, display=display)
            if not created['ok']:
                raise ValueError('character-create')
            return created
        if character is None:
            return call('login', op='validate', token=token)
        chosen = call('login', op='character.select', token=token, character=character)
        if not chosen['ok']:
            raise ValueError('character-select')
        grant = call('login', op='session.ticket', token=token, character=character)
        if not grant['ok']:
            raise ValueError('ticket')
        result = call('session', op='enter', ticket=grant['ticket'])
        entered = result['ok'] and result['character'] == character
        return result if entered else None
    finally:
        if not entered:
            call('login', op='logout', token=token)


if __name__ == '__main__':
    os.umask(0o077)
    try:
        with contextlib.closing(PrivateHost(Accounts(operator_root())).start()) as host, host.adapter_files() as folder:
            print(f'Local login and session services on {LOCAL}:{host.server.server_port}', flush=True)
            print(f'Private adapter settings in {folder}', flush=True)
            print('No JX2 game protocol or world. Press Ctrl+C to stop.', flush=True)
            threading.Event().wait()
    except KeyboardInterrupt:
        pass
