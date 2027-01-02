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

    def test_character_recovery_ownership_and_stale_saves(self):
        player=self.store.create(self.name,self.pwd)
        second_password=secrets.token_urlsafe(20)
        self.store.create('SecondPlayer',second_password)
        def credentials():
            return self.store.login(self.name,self.pwd)['token']
        first=credentials()
        other=self.store.login('SecondPlayer',second_password)['token']
        new=self.store.create_character(first,'វីរៈ')
        cid=new['character']
        self.assertEqual(new['display'],'វីរៈ')
        self.assertIsNone(self.store.checkpoint(first,cid))
        self.assertIsNone(self.store.select_character(other,cid))
        self.assertIsNone(self.store.checkpoint(other,cid,revision=0,snapshot=b'not owner'))
        self.assertIsNone(self.store.create_character(other,'វីរៈ'))
        self.assertFalse(self.store.roster(other)['characters'])
        self.assertEqual(self.store.select_character(first,cid)['revision'],0)
        saved=secrets.token_bytes(256)
        self.assertEqual(self.store.checkpoint(first,cid,revision=0,snapshot=saved),{'revision':1})
        self.assertIsNone(self.store.checkpoint(first,cid,revision=0,snapshot=b'stale'))
        second=credentials()
        self.assertIsNone(self.store.select_character(second,cid))
        self.store.logout(first)
        self.assertIsNone(self.store.checkpoint(first,cid))
        fresh=accounts.Accounts(self.root)
        self.assertEqual(fresh.select_character(second,cid)['revision'],1)
        self.assertEqual(fresh.checkpoint(second,cid),dict(revision=1,snapshot=saved))
        self.assertNotIn('snapshot',fresh.owner_roster()[0])
        self.assertNotIn('snapshot',fresh.roster(second)['characters'][0])
        self.store.manage(player,'disable')
        self.assertIsNone(fresh.roster(second))
        self.assertIsNone(fresh.checkpoint(second,cid,revision=1,snapshot=b'blocked'))
        self.store.manage(player,'enable')
        self.assertIsNone(fresh.select_character(second,cid))
        after=credentials()
        self.assertIsNotNone(fresh.select_character(after,cid))
        self.assertEqual(fresh.checkpoint(after,cid)['snapshot'],saved)

    def test_character_pipe_uses_persisted_membership_in_a_new_process(self):
        self.store.create(self.name,self.pwd)
        def invoke(**kwargs):
            result=subprocess.run([sys.executable,'-I','-B',accounts.__file__,'--pipe'],
                cwd=self.root,input=(json.dumps(kwargs)+'\n').encode(),capture_output=True,timeout=20,check=True)
            return json.loads(result.stdout)
        session=invoke(op='login',name=self.name,password=self.pwd)['token']
        created=invoke(op='character.create',token=session,display='PlayerOne')
        cid=created['character']
        self.assertTrue(invoke(op='character.select',token=session,character=cid)['ok'])
        self.assertTrue(invoke(op='logout',token=session)['ok'])
        self.assertFalse(invoke(op='character.select',token=session,character=cid)['ok'])
        fresh=invoke(op='login',name=self.name,password=self.pwd)['token']
        self.assertEqual(invoke(op='character.list',token=fresh)['characters'][0]['character'],cid)
        self.assertEqual(invoke(op='character.select',token=fresh,character=cid)['display'],'PlayerOne')
        self.assertFalse(invoke(op='character.create',token=fresh,display='Fake',player='other')['ok'])
        self.assertFalse(invoke(op='character.select',token=fresh,character=cid,revision=132)['ok'])
        self.assertFalse(invoke(op='checkpoint',token=fresh,character=cid,snapshot='injected')['ok'])
        self.assertEqual(self.store.checkpoint(fresh,cid),dict(revision=0,snapshot=None))

    def test_character_names_pagination_and_expiry(self):
        self.store.create(self.name,self.pwd)
        session=self.store.login(self.name,self.pwd)
        token=session['token']
        for title in ['','\tPlayer','12','a\u200b','a/b','a'*25,'a\n',123,None]:
            with self.assertRaises(ValueError):
                self.store.create_character(token,title)
        for title in ['Mango','café','តារា','Dawn','Little_One','月光','Moon2']:
            self.assertIsNotNone(self.store.create_character(token,title))
        self.assertIsNone(self.store.create_character(token,'MANGO'))
        self.assertIsNone(self.store.create_character(token,'CAFE\u0301'))
        head=self.store.roster(token)
        tail=self.store.roster(token,head['next'])
        self.assertIsNone(tail['next'])
        self.assertEqual(len({c['character'] for c in head['characters']+tail['characters']}),7)
        cid=head['characters'][0]['character']
        self.assertIsNotNone(self.store.select_character(token,cid))
        with patch.object(accounts.time,'time',return_value=session['expires']):
            self.assertIsNone(self.store.create_character(token,'TooLate'))
            self.assertIsNone(self.store.checkpoint(token,cid))
            self.assertIsNone(self.store.roster(token))
            self.assertIsNone(self.store.select_character(token,cid))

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
