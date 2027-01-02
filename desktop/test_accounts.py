"""Private account service regression tests with a disposable database."""
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import io
import json
import os
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest

import accounts
from patch import release_path


class IdentityTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.store=accounts.Accounts(self.root)
        self.pwd=secrets.token_urlsafe(24)
        self.name="TestSword"

    def test_expiry_reset_and_lock_are_persistent(self):
        key=self.store.create(self.name,self.pwd)
        session=self.store.login(self.name.lower(),self.pwd)
        other=accounts.Accounts(self.root)
        self.assertEqual(other.validate(session['token'])['id'],key)
        with patch.object(accounts.time, 'time', return_value=session['expires']):
            self.assertIsNone(other.validate(session['token']))
        other.manage(key,'disable')
        self.assertIsNone(self.store.validate(session['token']))
        new=secrets.token_urlsafe(22)
        self.store.manage(key,'reset',new)
        self.assertIsNone(other.login(self.name,new))
        other.manage(key,'enable')
        self.assertIsNone(other.login(self.name,self.pwd))
        good=other.login(self.name,new)
        self.assertEqual(good['id'],key)
        self.store.manage(key,'revoke')
        self.assertIsNone(other.validate(good['token']))
        self.assertIsNone(other.validate(session['token']))

    def test_unique_and_no_secrets_in_history_or_database(self):
        key=self.store.create(self.name,self.pwd)
        with self.assertRaisesRegex(ValueError,"duplicate"):
            self.store.create(self.name.upper(),self.pwd)
        with self.assertRaisesRegex(ValueError,"password"):
            self.store.manage(key,'reset','short')
        with self.assertRaisesRegex(ValueError,"name"):
            self.store.create("../example",self.pwd)
        result=self.store.login(self.name,self.pwd)
        self.assertEqual(set(self.store.players()[0]),{'id','name','created','disabled'})
        self.assertEqual(set(self.store.history()[0]),{'action','name','occurred'})
        for value in (self.pwd, result['token']):
            self.assertNotIn(value.encode(),self.store.path.read_bytes())
            self.assertNotIn(value,str(self.store.history()))
        if os.name=='posix':
            self.assertEqual(self.store.path.stat().st_mode & 0o077,0)
        self.store.manage(key,'reset',secrets.token_urlsafe(24))
        self.assertIsNone(self.store.validate(result['token']))

    def test_real_child_process_session_revocation_and_restart(self):
        key=self.store.create(self.name,self.pwd)
        def op(data):
            child=subprocess.run([sys.executable,'-I','-B',accounts.__file__,'--pipe'],
                cwd=self.root,input=(json.dumps(data)+'\n').encode(),capture_output=True,timeout=15,check=True)
            self.assertFalse(child.stderr)
            return json.loads(child.stdout)
        creds=dict(op="login",name=self.name,password=self.pwd)
        self.assertFalse(op(dict(creds,role="owner"))['ok'])
        live=op(creds)
        self.assertTrue(live['ok'])
        token=live['token']
        self.assertEqual(op(dict(op="validate",token=token))['id'],key)
        self.assertTrue(op(dict(op="logout",token=token))['ok'])
        self.assertEqual(op(dict(op="validate",token=token)),{'ok':False})
        self.store.manage(key,'disable')
        self.assertEqual(op(creds),{'ok':False})
        self.assertEqual(op(dict(op="enable",player=key)),{'ok':False})
        self.assertEqual(op(dict(op="create",name="Other",password=self.pwd)),{'ok':False})
        self.assertEqual(len(self.store.players()),1)

    def test_fifth_failure_pauses_login_across_processes(self):
        self.store.create(self.name,self.pwd)
        with closing(sqlite3.connect(self.store.path)) as db, db:
            db.execute('UPDATE players SET failures=4')
        now=int(time.time())
        with patch.object(accounts.time,'time',return_value=now):
            self.assertIsNone(self.store.login(self.name,'wrong-password'))
            self.assertIsNone(accounts.Accounts(self.root).login(self.name,self.pwd))
        with patch.object(accounts.time,'time',return_value=now+61):
            self.assertIsNotNone(self.store.login(self.name,self.pwd))

    def test_bad_messages_and_release_exclusions(self):
        data=io.BytesIO(b'bad\n[]\n{"op":"reset"}\n'+b'x'*4100+b'\n')
        out=io.BytesIO()
        accounts.serve(self.store,data,out)
        self.assertEqual([json.loads(x) for x in out.getvalue().splitlines()],[{'ok':False}]*3)
        for path in ('Accounts/players.sqlite','accounts/other.txt','x/players.sqlite-wal',
                     'data/players.sqlite-shm','players.sqlite-journal'):
            with self.assertRaises(ValueError):
                release_path(path)

    @unittest.skipIf(os.name=='nt','Windows symlink creation needs privileges')
    def test_no_linked_storage(self):
        with tempfile.TemporaryDirectory() as dest:
            (Path(dest)/'Accounts').symlink_to(self.store.path.parent, target_is_directory=True)
            with self.assertRaises(ValueError):
                accounts.Accounts(dest)
