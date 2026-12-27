"""Single-node accounts. No email addresses, card data or bearer secrets in SQLite."""
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import re
import secrets
import sqlite3

RESERVE_MS = 8000


class Denied(Exception):
    def __init__(self, code):
        self.code = code


class Store:
    def __init__(self, path):
        self.path = path
        with self.transaction() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS accounts(
                id TEXT PRIMARY KEY, digest BLOB UNIQUE NOT NULL, enabled INTEGER NOT NULL,
                slots INTEGER NOT NULL, quota INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS projects(
                id TEXT PRIMARY KEY, owner TEXT REFERENCES accounts(id), title TEXT NOT NULL,
                version INTEGER NOT NULL, data BLOB NOT NULL);
            CREATE INDEX IF NOT EXISTS owned ON projects(owner);
            CREATE TABLE IF NOT EXISTS jobs(
                id TEXT PRIMARY KEY, owner TEXT REFERENCES accounts(id), period TEXT NOT NULL,
                created TEXT NOT NULL, format TEXT NOT NULL, ms INTEGER NOT NULL, state TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS usage ON jobs(owner, period);
            """)

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=3)
        db.row_factory = sqlite3.Row
        try:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('BEGIN IMMEDIATE')
            yield db
            db.commit()
        finally:
            db.close()

    def issue(self, slots, seconds):
        if not 1 <= slots <= 500 or not 8 <= seconds <= 86400:
            raise ValueError('account limits out of range')
        token, owner = secrets.token_urlsafe(32), secrets.token_hex(16)
        with self.transaction() as db:
            db.execute('INSERT INTO accounts VALUES(?,?,1,?,?)',
                       (owner, sha256(token.encode()).digest(), slots, seconds*1000))
        return owner, token

    def disable(self, owner):
        with self.transaction() as db:
            if not db.execute('UPDATE accounts SET enabled=0 WHERE id=?', (owner,)).rowcount:
                raise ValueError('unknown account')

    @contextmanager
    def authenticated(self, token):
        if not re.fullmatch(r'[\w-]{43}', token, re.ASCII):
            raise Denied(401)
        with self.transaction() as db:
            account = db.execute('SELECT * FROM accounts WHERE digest=? AND enabled=1',
                                 (sha256(token.encode()).digest(),)).fetchone()
            if account is None:
                raise Denied(401)
            yield db, account

    def usage(self, db, owner):
        period = datetime.now(timezone.utc).strftime('%Y-%m')
        used, count = db.execute('SELECT coalesce(sum(ms),0),count(*) FROM jobs WHERE owner=? AND period=?',
                                 (owner, period)).fetchone()
        return period, used, count

    def dashboard(self, token):
        with self.authenticated(token) as (db, a):
            period, used, count = self.usage(db, a['id'])
            rows = db.execute('SELECT id,title,version FROM projects WHERE owner=? ORDER BY rowid DESC', (a['id'],))
            return dict(period=period, used_ms=used, quota_ms=a['quota'], jobs=count,
                        slots=a['slots'], projects=[dict(row) for row in rows])

    def reserve(self, token, fmt):
        with self.authenticated(token) as (db, a):
            period, used, count = self.usage(db, a['id'])
            if used + RESERVE_MS > a['quota'] or count >= 10000:
                raise Denied(429)
            job = secrets.token_hex(16)
            db.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,'reserved')",
                       (job, a['id'], period, datetime.now(timezone.utc).isoformat(), fmt, RESERVE_MS))
            return job

    def settle(self, job, ms, state):
        with self.transaction() as db:
            db.execute("UPDATE jobs SET ms=?,state=? WHERE id=? AND state='reserved'",
                       (max(1, min(ms, RESERVE_MS)), state, job))

    def save(self, token, title, blob, key=None, version=None):
        with self.authenticated(token) as (db, a):
            owner = a['id']
            if key is None:
                n = db.execute('SELECT count(*) FROM projects WHERE owner=?', (owner,)).fetchone()[0]
                if n >= a['slots']:
                    raise Denied(409)
                key = secrets.token_hex(16)
                version = 0
                db.execute('INSERT INTO projects VALUES(?,?,?,1,?)', (key, owner, title, blob))
            else:
                self.current(db, owner, key, version)
                db.execute('UPDATE projects SET title=?, data=?, version=version+1 WHERE owner=? AND id=?',
                           (title, blob, owner, key))
            return dict(id=key, version=version+1)

    @staticmethod
    def current(db, owner, key, version):
        row = db.execute('SELECT * FROM projects WHERE owner=? AND id=?', (owner, key)).fetchone()
        if not row:
            raise Denied(404)
        if version is not None and version != row['version']:
            raise Denied(409)
        return row

    def read(self, token, key, delete=False, version=None):
        with self.authenticated(token) as (db, a):
            row = self.current(db, a['id'], key, version)
            if delete:
                db.execute('DELETE FROM projects WHERE owner=? AND id=?', (a['id'], key))
            return row['data'], row['version']

    def report(self, period):
        """Reconcile local usage without reading project data or credentials."""
        if not re.fullmatch(r'[0-9]{4}-(0[1-9]|1[0-2])', period):
            raise ValueError('expected YYYY-MM')
        with self.transaction() as db:
            rows = db.execute("""
                SELECT a.id, a.enabled, a.quota AS current_quota_ms,
                  count(j.id) AS jobs,
                  coalesce(sum(CASE WHEN j.state='ok' THEN j.ms ELSE 0 END),0) AS success_ms,
                  coalesce(sum(CASE WHEN j.state IN ('timeout','failed') THEN j.ms ELSE 0 END),0) AS failed_ms,
                  coalesce(sum(CASE WHEN j.state='reserved' THEN j.ms ELSE 0 END),0) AS reserved_ms,
                  (SELECT coalesce(sum(length(p.data)),0) FROM projects p WHERE p.owner=a.id) AS stored_now_bytes
                FROM accounts a LEFT JOIN jobs j ON j.owner=a.id AND j.period=?
                GROUP BY a.id ORDER BY a.id""", (period,))
            return [dict(r) for r in rows]
