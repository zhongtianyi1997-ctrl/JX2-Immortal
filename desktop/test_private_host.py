"""Exercise both private services with temporary players, never the installed game."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import errno
import http.client
import json
import os
from pathlib import Path
import secrets
import socket
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import accounts
from private_host import Handler, LOCAL, PrivateHost, dispatch, login_character


class StorageTests(unittest.TestCase):
    def test_mac_creates_install_specific_store_outside_desktop_and_preserves_legacy(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(accounts.sys, 'platform', 'darwin'), \
                patch.object(Path, 'home', return_value=Path(folder)):
            old = Path(folder) / 'Desktop/JX2-Desktop'
            old.mkdir(parents=True)
            with patch.object(accounts, 'DEFAULT_ROOT', old):
                legacy = accounts.Accounts(old)
                self.assertEqual(accounts.operator_root(old), old)
                legacy.path.rename(legacy.path.with_suffix('.saved'))
                isolated = accounts.operator_root(old)
                self.assertIn(Path(folder) / 'Library/Application Support/JX2 Immortal', isolated.parents)
                saved = accounts.Accounts(isolated)
                self.assertEqual(accounts.operator_root(old), isolated)
                self.assertTrue(saved.path.exists())
                self.assertFalse(legacy.path.exists())


class PrivateServices(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = accounts.Accounts(Path(folder.name))
        self.password = secrets.token_urlsafe(24)
        self.name = 'TestPlayer'
        self.player = self.store.create(self.name, self.password)

    def prepare(self):
        token = self.store.login(self.name, self.password)['token']
        char = self.store.create_character(token, 'តារា')['character']
        self.assertIsNone(self.store.ticket(token, char))
        self.assertIsNotNone(self.store.select_character(token, char))
        self.assertIsNone(self.store.ticket(token, '0'*32))
        grant = self.store.ticket(token, char)
        self.assertIsNone(self.store.ticket(token, char))
        self.assertIsNone(self.store.select_character(token, char))
        return token, char, grant

    def test_one_time_exchange_and_checkpoint_isolation(self):
        token, char, grant = self.prepare()
        ticket = grant['ticket']
        self.assertIsNone(self.store.game_session('heartbeat', ticket))
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(lambda _: self.store.game_session('enter', ticket), range(4)))
        self.assertEqual(sum(r is not None for r in rows), 1)
        live = next(r for r in rows if r)
        self.assertEqual(live['character'], char)
        self.assertNotIn('token', live)
        lease = live['lease']
        for secret in [ticket, token, lease]:
            self.assertNotIn(secret.encode(), self.store.path.read_bytes())
            self.assertNotIn(secret, str(self.store.history()))
        self.assertIsNone(self.store.validate(lease))
        self.assertIsNone(self.store.game_session('enter', ticket))
        self.assertIsNone(self.store.checkpoint(token, char))
        self.assertIsNone(self.store.checkpoint(lease, '0'*32, game_lease=True))
        self.assertEqual(self.store.checkpoint(lease, char, game_lease=True,
                                             revision=0, snapshot=b'test'), {'revision': 1})
        self.assertEqual(self.store.game_session('heartbeat', lease)['revision'], 1)
        self.assertIsNone(self.store.game_session('leave', token))
        self.assertEqual(self.store.game_session('leave', lease), {})
        self.assertIsNone(self.store.validate(token))
        self.assertIsNone(self.store.game_session('heartbeat', lease))
        self.assertIsNone(self.store.checkpoint(lease, char, game_lease=True))

    def test_expiry_recovers_character_after_disconnect(self):
        token, char, grant = self.prepare()
        other = self.store.login(self.name, self.password)['token']
        with patch.object(accounts.time, 'time', return_value=grant['expires']):
            self.assertIsNone(self.store.game_session('enter', grant['ticket']))
            self.assertTrue(self.store.select_character(other, char))
            grant = self.store.ticket(other, char)
            live = self.store.game_session('enter', grant['ticket'])
            self.assertIsNone(self.store.select_character(token, char))
        with patch.object(accounts.time, 'time', return_value=live['expires']):
            self.assertIsNone(self.store.game_session('heartbeat', live['lease']))
            self.assertTrue(self.store.select_character(token, char))

    def test_admin_revocation_survives_restart(self):
        token, char, grant = self.prepare()
        fresh = accounts.Accounts(self.store.root)
        fresh.manage(self.player, 'revoke')
        self.assertIsNone(self.store.game_session('enter', grant['ticket']))
        self.assertIsNone(self.store.validate(token))
        token = self.store.login(self.name, self.password)['token']
        self.store.select_character(token, char)
        live = fresh.game_session('enter', self.store.ticket(token, char)['ticket'])
        fresh.manage(self.player, 'disable')
        self.assertIsNone(self.store.game_session('heartbeat', live['lease']))
        self.assertIsNone(self.store.checkpoint(live['lease'], char, game_lease=True))

    def test_scope_and_operation_are_separate(self):
        for scope, msg in [
            ('session', dict(op='login', name=self.name, password=self.password)),
            ('login', dict(op='enter', ticket='a'*64)),
            ('session', dict(op='heartbeat', lease='a'*64, character='owned')),
            ('session', dict(op='checkpoint', lease='a'*64, snapshot='bad')),
            ('login', dict(op='disable', player=self.player)),
        ]:
            self.assertEqual(dispatch(self.store, scope, json.dumps(msg).encode()), {'ok':False})
        for bad in [b'{', b'\xff', b'[]', b' ' * 4100 + b'{}']:
            self.assertEqual(dispatch(self.store, 'session', bad), {'ok':False})
        self.assertEqual(len(self.store.history()), 1)

    def exercise(self, host):
        created = login_character(host.call, self.name, self.password, display='តារា')
        active = login_character(host.call, self.name, self.password, character=created['character'])
        self.assertTrue(active['ok'])
        lease = active['lease']
        self.assertEqual(host.call('session', op='heartbeat', lease=lease)['display'], 'តារា')
        self.assertEqual(host.call('session', op='leave', lease=lease), {'ok':True})
        self.assertFalse(host.call('session', op='heartbeat', lease=lease)['ok'])
        with host.adapter_files() as directory:
            for role in ('session', 'login'):
                path = directory / (role + '.json')
                encoded = json.loads(path.read_bytes())
                self.assertEqual(encoded['key'], host.server.keys['/v1/' + role])
                if os.name == 'posix':
                    self.assertEqual(path.stat().st_mode & 0o077, 0)
        self.assertFalse(directory.exists())
        for status, extra in [(403, {}), (403, {'Authorization':'Bearer ' + host.server.keys['/v1/session']}),
                              (400, {'Origin':'https://example.invalid'}), (400, {'Host': 'example.invalid'}),
                              (400, {'Content-Length':'9999',
                                     'Authorization':'Bearer ' + host.server.keys['/v1/login']})]:
            with closing(http.client.HTTPConnection(LOCAL, host.server.server_port, timeout=5)) as conn:
                conn.request('POST','/v1/login',b'{}',{'Content-Type':'application/json', **extra})
                with conn.getresponse() as resp:
                    self.assertEqual(resp.status, status)
                    self.assertEqual(resp.getheader('Cache-Control'), 'no-store')
                    self.assertEqual(json.loads(resp.read()), {'ok':False})

    def test_http_over_connected_sockets_without_listening(self):
        # Also run the actual HTTP request parser in environments that deny bind().
        host = PrivateHost(self.store)
        host.server = SimpleNamespace(server_port=18422, store=self.store,
            keys={'/v1/login': secrets.token_hex(32), '/v1/session': secrets.token_hex(32)})
        def connect(conn):
            conn.sock, peer = socket.socketpair()
            conn.sock.settimeout(8)
            def process():
                with peer:
                    Handler(peer, (LOCAL, 0), host.server)
            worker = threading.Thread(target=process)
            worker.start()
            self.addCleanup(worker.join, 5)
        with patch.object(http.client.HTTPConnection, 'connect', connect):
            self.exercise(host)

    def test_loopback_http_and_shutdown(self):
        try:
            host = PrivateHost(self.store).start()
        except OSError as error:
            if error.errno not in (errno.EACCES, errno.EPERM) or os.environ.get('CI'):
                raise
            self.skipTest('local listener not permitted')
        with closing(host):
            self.assertEqual(host.server.server_address[0], LOCAL)
            self.exercise(host)
        with self.assertRaises(OSError):
            host.call('session', op='heartbeat', lease='0'*64)
