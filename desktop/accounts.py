"""Owner-managed identities. Private JSON lines over inherited pipes, no HTTP or game protocol."""
from contextlib import closing, contextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import sys
import time
import unicodedata

DEFAULT_ROOT = Path(__file__).resolve().parents[1] / "JX2-Desktop"
TTL = 30 * 60
TICKET_TTL = 30
LEASE_TTL = 90


def operator_root(private=DEFAULT_ROOT):
    """Keep new macOS account stores out of iCloud Desktop. Preserve legacy installations."""
    private = Path(private)
    if sys.platform != 'darwin' or private != DEFAULT_ROOT:
        return private
    application = Path.home() / 'Library/Application Support/JX2 Immortal'
    installation = hashlib.sha256(os.fsencode(private.resolve())).hexdigest()[:16]
    local = application / installation
    if os.path.lexists(private / 'Accounts/players.sqlite') and not os.path.lexists(local / 'Accounts/players.sqlite'):
        return private
    application.mkdir(mode=0o700, parents=True, exist_ok=True)
    _safe(application, True)
    local.mkdir(mode=0o700, exist_ok=True)
    _safe(local, True)
    return local


def _safe(path, folder=False):
    s = path.lstat()
    if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 0x400:
        raise ValueError("link")
    if folder:
        if not stat.S_ISDIR(s.st_mode):
            raise ValueError("directory")
    elif not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise ValueError("file")
    if os.name == 'posix' and (s.st_uid != os.getuid() or s.st_mode & 0o077):
        raise ValueError("permissions")


def _password(value, salt):
    if not isinstance(value, str) or not 12 <= len(value) <= 128 or '\0' in value:
        raise ValueError("password")
    return hashlib.scrypt(value.encode(), salt=salt, n=131072, r=8, p=1,
                          maxmem=160 * 1024 * 1024, dklen=32)


def _name(value):
    if not isinstance(value, str) or not re.fullmatch('[A-Za-z][A-Za-z0-9_]{2,19}', value):
        raise ValueError("name")
    return value


def character_name(value):
    if not isinstance(value, str):
        raise ValueError("character")
    name = unicodedata.normalize("NFC", value)
    if (not 1 <= len(name) <= 24 or not name[0].isalpha()
            or any(c != '_' and unicodedata.category(c)[0] not in 'LMN' for c in name)):
        raise ValueError("character")
    return name


def _token_hash(value):
    if not isinstance(value, str) or not re.fullmatch('[a-f0-9]{64}', value):
        raise ValueError("token")
    return hashlib.sha256(value.encode('ascii')).digest()


class Accounts:
    def __init__(self, root=DEFAULT_ROOT):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, exist_ok=True)
        # The application directory may be shared, but its identity store must be private.
        r = self.root.lstat()
        if not stat.S_ISDIR(r.st_mode) or getattr(r, 'st_file_attributes', 0) & 0x400:
            raise ValueError("directory")
        home = self.root / 'Accounts'
        home.mkdir(mode=0o700, exist_ok=True)
        _safe(home, True)
        self.path = home / 'players.sqlite'
        try:
            os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except FileExistsError:
            pass
        _safe(self.path)
        with closing(self._connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS players(
                  id TEXT PRIMARY KEY NOT NULL, name TEXT UNIQUE NOT NULL COLLATE NOCASE,
                  salt BLOB NOT NULL, verifier BLOB NOT NULL, disabled INTEGER NOT NULL DEFAULT 0,
                  failures INTEGER NOT NULL DEFAULT 0, retry_at INTEGER NOT NULL DEFAULT 0,
                  created INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions(
                  digest BLOB PRIMARY KEY NOT NULL, player TEXT NOT NULL REFERENCES players(id),
                  expires INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS by_player ON sessions(player);
                CREATE TABLE IF NOT EXISTS events(
                  seq INTEGER PRIMARY KEY, player TEXT NOT NULL REFERENCES players(id),
                  action TEXT NOT NULL, occurred INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS characters(
                  id TEXT PRIMARY KEY NOT NULL, player TEXT NOT NULL REFERENCES players(id),
                  display TEXT NOT NULL, name_key TEXT NOT NULL UNIQUE, created INTEGER NOT NULL,
                  revision INTEGER NOT NULL DEFAULT 0, snapshot BLOB
                );
                CREATE INDEX IF NOT EXISTS roster ON characters(player,id);
                CREATE TABLE IF NOT EXISTS selected(
                  session BLOB PRIMARY KEY NOT NULL REFERENCES sessions(digest) ON DELETE CASCADE,
                  character TEXT UNIQUE NOT NULL REFERENCES characters(id)
                );
                CREATE TABLE IF NOT EXISTS game_access(
                  session BLOB PRIMARY KEY NOT NULL REFERENCES selected(session) ON DELETE CASCADE,
                  digest BLOB UNIQUE NOT NULL, active INTEGER NOT NULL, expires INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS access_expiry ON game_access(expires);
            """)

    def _connect(self):
        _safe(self.path.parent, True)
        _safe(self.path)
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        return db

    @contextmanager
    def _transaction(self):
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            yield db

    @staticmethod
    def _event(db, player, action):
        db.execute('INSERT INTO events(player,action,occurred) VALUES(?,?,?)',
                   (player, action, int(time.time())))

    def players(self):
        with closing(self._connect()) as db:
            return [dict(row) for row in db.execute(
                'SELECT id,name,disabled,created FROM players ORDER BY name')]

    def history(self):
        with closing(self._connect()) as db:
            return [dict(r) for r in db.execute("""
                SELECT name,action,occurred FROM events JOIN players ON players.id=events.player
                ORDER BY seq DESC LIMIT 100
            """)]

    def create(self, name, password):
        _name(name)
        salt = secrets.token_bytes(16)
        verifier = _password(password, salt)
        player = secrets.token_hex(16)
        with self._transaction() as db:
            if db.execute('SELECT id FROM players WHERE name=?', (name,)).fetchone():
                raise ValueError("duplicate")
            db.execute('INSERT INTO players(id,name,salt,verifier,created) VALUES(?,?,?,?,?)',
                       (player, name, salt, verifier, int(time.time())))
            self._event(db, player, 'created')
        return player

    def manage(self, player, action, password=None):
        if action not in ('disable', 'enable', 'reset', 'revoke'):
            raise ValueError('action')
        if action == 'reset':
            salt = secrets.token_bytes(16)
            verifier = _password(password, salt)
        with self._transaction() as db:
            if not db.execute('SELECT 1 FROM players WHERE id=?', (player,)).fetchone():
                raise ValueError('player')
            if action == 'reset':
                db.execute('UPDATE players SET salt=?,verifier=?,failures=0,retry_at=0 WHERE id=?',
                           (salt, verifier, player))
            if action in ('disable', 'enable'):
                db.execute('UPDATE players SET disabled=?,failures=0,retry_at=0 WHERE id=?',
                           (int(action == 'disable'), player))
            db.execute('DELETE FROM sessions WHERE player=?', (player,))
            self._event(db, player, action)

    def login(self, name, password):
        _name(name)
        with closing(self._connect()) as db:
            previous = db.execute('SELECT * FROM players WHERE name=?', (name,)).fetchone()
        if previous and previous['retry_at'] > int(time.time()):
            return None
        proof = _password(password, previous['salt'] if previous else secrets.token_bytes(16))
        if not previous:
            return None
        with self._transaction() as db:
            # Check again after scrypt in case the owner revoked access or reset a password.
            p = db.execute('SELECT * FROM players WHERE id=?', (previous['id'],)).fetchone()
            now = int(time.time())
            if not p or p['disabled'] or p['retry_at'] > now or p['salt'] != previous['salt']:
                return None
            if not hmac.compare_digest(proof, p['verifier']):
                n = p['failures'] + 1
                db.execute('UPDATE players SET failures=?,retry_at=? WHERE id=?',
                           (0 if n >= 5 else n, now + 60 if n >= 5 else 0, p['id']))
                if n >= 5:
                    self._event(db, p['id'], 'throttled')
                return None
            db.execute('UPDATE players SET failures=0,retry_at=0 WHERE id=?', (p['id'],))
            db.execute('DELETE FROM sessions WHERE expires<=?', (now,))
            token = secrets.token_hex(32)
            db.execute('INSERT INTO sessions VALUES(?,?,?)', (_token_hash(token), p['id'], now + TTL))
            self._event(db, p['id'], 'login')
            return dict(id=p['id'], name=p['name'], token=token, expires=now+TTL)

    @staticmethod
    def _identity(db, digest):
        return db.execute("""
            SELECT id,name,expires FROM sessions JOIN players ON players.id=sessions.player
            WHERE digest=? AND expires>? AND disabled=0
        """, (digest, int(time.time()))).fetchone()

    def validate(self, token):
        with closing(self._connect()) as db:
            row = self._identity(db, _token_hash(token))
            return dict(row) if row else None

    def owner_roster(self):
        # Local administrator view. Never return saved world data or session keys.
        with closing(self._connect()) as db:
            return [dict(r) for r in db.execute("""
                SELECT c.id,c.player,p.name,c.display,c.created,c.revision
                FROM characters c JOIN players p ON p.id=c.player ORDER BY p.name,c.name_key
            """)]

    def create_character(self, token, display):
        name = character_name(display)
        key = unicodedata.normalize('NFC', name.casefold())
        with self._transaction() as db:
            owner = self._identity(db, _token_hash(token))
            if not owner or db.execute("SELECT 1 FROM characters WHERE name_key=?", (key,)).fetchone():
                return None
            cid = secrets.token_hex(16)
            db.execute("INSERT INTO characters(id,player,display,name_key,created) VALUES(?,?,?,?,?)",
                       (cid, owner['id'], name, key, int(time.time())))
            self._event(db, owner['id'], 'character-created')
            return dict(character=cid, display=name)

    def roster(self, token, after=''):
        if not isinstance(after, str) or not re.fullmatch('(?:[a-f0-9]{32})?', after):
            return None
        with self._transaction() as db:
            owner = self._identity(db, _token_hash(token))
            if not owner:
                return None
            rows = db.execute("""
                SELECT id AS character,display,revision FROM characters
                WHERE player=? AND id>? ORDER BY id LIMIT 6
            """, (owner['id'], after)).fetchall()
            return dict(characters=[dict(r) for r in rows[:5]],
                        next=rows[4]['character'] if len(rows)>5 else None)

    def select_character(self, token, character):
        if not isinstance(character, str) or not re.fullmatch('[a-f0-9]{32}', character):
            return None
        digest = _token_hash(token)
        with self._transaction() as db:
            self._expire_game(db, int(time.time()))
            owner = self._identity(db, digest)
            if not owner or db.execute('SELECT 1 FROM game_access WHERE session=?', (digest,)).fetchone():
                return None
            row = db.execute("""
                SELECT id AS character,display,revision FROM characters
                WHERE id=? AND player=? AND NOT EXISTS (
                    SELECT 1 FROM selected WHERE character=? AND session<>?)
            """, (character, owner['id'], character, digest)).fetchone()
            if not row:
                return None
            db.execute("""INSERT INTO selected(session,character) VALUES(?,?)
                          ON CONFLICT(session) DO UPDATE SET character=excluded.character""",
                       (digest, character))
            self._event(db, owner['id'], 'character-selected')
            return dict(row)

    @staticmethod
    def _expire_game(db, now):
        # A disconnected host cannot keep a character locked indefinitely.
        db.execute('DELETE FROM sessions WHERE expires<=?', (now,))
        db.execute('DELETE FROM selected WHERE session IN (SELECT session FROM game_access WHERE expires<=?)',
                   (now,))

    def ticket(self, token, character):
        session = _token_hash(token)
        with self._transaction() as db:
            now = int(time.time())
            self._expire_game(db, now)
            owner = self._identity(db, session)
            row = db.execute('SELECT character FROM selected WHERE session=?', (session,)).fetchone()
            if not owner or not row or row['character'] != character:
                return None
            ticket = secrets.token_hex(32)
            expires = min(now + TICKET_TTL, owner['expires'])
            result = db.execute("""INSERT INTO game_access(session,digest,active,expires)
                                   VALUES(?,?,0,?) ON CONFLICT(session) DO NOTHING""",
                                (session, _token_hash(ticket), expires))
            return dict(ticket=ticket, expires=expires) if result.rowcount else None

    @staticmethod
    def _game_identity(db, digest, active, now):
        return db.execute("""
            SELECT g.session,s.player,s.expires,c.id AS character,c.display,c.revision
            FROM game_access g JOIN selected sel ON sel.session=g.session
            JOIN sessions s ON s.digest=g.session JOIN players p ON p.id=s.player
            JOIN characters c ON c.id=sel.character AND c.player=s.player
            WHERE g.digest=? AND g.active=? AND g.expires>? AND s.expires>? AND p.disabled=0
        """, (digest, active, now, now)).fetchone()

    def game_session(self, operation, secret):
        """Atomically exchange a single-use ticket or renew/end the resulting lease."""
        if operation not in ('enter', 'heartbeat', 'leave'):
            return None
        digest = _token_hash(secret)
        with self._transaction() as db:
            now = int(time.time())
            self._expire_game(db, now)
            row = self._game_identity(db, digest, int(operation != 'enter'), now)
            if not row:
                return None
            if operation == 'leave':
                db.execute('DELETE FROM sessions WHERE digest=?', (row['session'],))
                self._event(db, row['player'], 'session-ended')
                return {}
            expires = min(row['expires'], now + LEASE_TTL)
            result = dict(character=row['character'], display=row['display'],
                          revision=row['revision'], expires=expires)
            if operation == 'enter':
                result['lease'] = secrets.token_hex(32)
                digest = _token_hash(result['lease'])
                self._event(db, row['player'], 'session-started')
            db.execute('UPDATE game_access SET digest=?,active=1,expires=? WHERE session=?',
                       (digest, expires, row['session']))
            return result

    def checkpoint(self, token, character, *, revision=None, snapshot=None, game_lease=False):
        """Trusted world process only. No client request accepts a snapshot or revision."""
        if not isinstance(character, str):
            return None
        if snapshot is not None and (type(revision) is not int or not 0 <= revision < 2**63-1
                                     or not isinstance(snapshot, bytes) or len(snapshot) > 1024*1024):
            raise ValueError('checkpoint')
        digest = _token_hash(token)
        with self._transaction() as db:
            self._expire_game(db, int(time.time()))
            if game_lease:
                access = self._game_identity(db, digest, 1, int(time.time()))
                if not access or access['character'] != character:
                    return None
                digest = access['session']
            elif db.execute('SELECT 1 FROM game_access WHERE session=?', (digest,)).fetchone():
                return None
            owner = self._identity(db, digest)
            if not owner:
                return None
            row = db.execute("""
                SELECT c.revision,c.snapshot FROM selected s JOIN characters c ON s.character=c.id
                WHERE s.session=? AND c.id=? AND c.player=?
            """, (digest, character, owner['id'])).fetchone()
            if not row or snapshot is None:
                return dict(row) if row else None
            if revision != row['revision']:
                return None
            db.execute('UPDATE characters SET revision=revision+1,snapshot=? WHERE id=?',
                       (snapshot, character))
            return dict(revision=revision+1)

    def logout(self, token):
        with self._transaction() as db:
            db.execute('DELETE FROM sessions WHERE digest=?', (_token_hash(token),))


def request(store, data):
    if not isinstance(data, dict):
        return {'ok':False}
    op = data.get('op')
    if op == 'login' and set(data) == {'op','name','password'}:
        result = store.login(data['name'], data['password'])
    elif op == 'validate' and set(data) == {'op','token'}:
        result = store.validate(data['token'])
    elif op == 'character.create' and set(data) == {'op','token','display'}:
        result = store.create_character(data['token'], data['display'])
    elif op == 'character.list' and set(data) in ({'op','token'}, {'op','token','after'}):
        result = store.roster(data['token'], data.get('after', ''))
    elif op == 'character.select' and set(data) == {'op','token','character'}:
        result = store.select_character(data['token'], data['character'])
    elif op == 'session.ticket' and set(data) == {'op','token','character'}:
        result = store.ticket(data['token'], data['character'])
    elif op == 'logout' and set(data) == {'op','token'}:
        store.logout(data['token'])
        return {'ok':True}
    else:
        return {'ok':False}
    return {'ok':True, **result} if result else {'ok':False}


def serve(store, reader, writer):
    while line := reader.readline(4097):
        if len(line) > 4096 or not line.endswith(b'\n'):
            return
        try:
            reply = request(store, json.loads(line))
        except (ValueError, RecursionError, OSError, sqlite3.Error):
            reply = {'ok':False}
        writer.write(json.dumps(reply).encode('ascii') + b'\n')
        writer.flush()


if __name__ == '__main__':
    if sys.stdin.isatty() or sys.stdout.isatty() or len(sys.argv) != 2 or sys.argv[1] != '--pipe':
        sys.exit('Use Desktop Manager or a trusted local adapter with private input and output pipes.')
    os.umask(0o077)
    serve(Accounts(Path.cwd()), sys.stdin.buffer, sys.stdout.buffer)
