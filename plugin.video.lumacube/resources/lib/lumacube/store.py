"""Persistent state. Connections belong to the calling thread."""
import json
import sqlite3
import time

class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=1)
        self.db.executescript('''
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT NOT NULL, expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS health (id TEXT PRIMARY KEY, successes INTEGER NOT NULL, failures INTEGER NOT NULL, streak INTEGER NOT NULL, latency REAL NOT NULL, open_until REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS saved (kind TEXT NOT NULL, id TEXT NOT NULL, value TEXT NOT NULL, updated REAL NOT NULL, PRIMARY KEY(kind,id));
        ''')
    def get(self, key):
        row = self.db.execute('SELECT value FROM cache WHERE key=? AND expires>?', (key, time.time())).fetchone()
        return json.loads(row[0]) if row else None
    def put(self, key, value, ttl=3600):
        self.db.execute('INSERT OR REPLACE INTO cache VALUES (?,?,?)', (key, json.dumps(value, ensure_ascii=False), time.time()+ttl)); self.db.commit()
    def allowed(self, pid):
        row = self.db.execute('SELECT open_until FROM health WHERE id=?', (pid,)).fetchone()
        return not row or row[0] <= time.time()
    def rank(self, pid):
        row = self.db.execute('SELECT successes,failures,latency FROM health WHERE id=?', (pid,)).fetchone()
        if not row: return 1.0
        s, f, latency = row
        return latency + 3.0 * (f+1)/(s+f+2)
    def record(self, pid, success, latency):
        row = self.db.execute('SELECT successes,failures,streak,latency FROM health WHERE id=?', (pid,)).fetchone() or (0,0,0,latency)
        s, f, streak, avg = row
        streak = 0 if success else streak+1
        self.db.execute('INSERT OR REPLACE INTO health VALUES (?,?,?,?,?,?)', (pid, s+int(success), f+int(not success), streak, .7*avg+.3*latency, time.time()+60 if streak>=3 else 0)); self.db.commit()
    def save(self, kind, id_, value):
        self.db.execute('INSERT OR REPLACE INTO saved VALUES (?,?,?,?)', (kind, id_, json.dumps(value, ensure_ascii=False), time.time())); self.db.commit()
    def remove(self, kind, id_):
        self.db.execute('DELETE FROM saved WHERE kind=? AND id=?', (kind,id_)); self.db.commit()
    def list(self, kind):
        return [json.loads(r[0]) for r in self.db.execute('SELECT value FROM saved WHERE kind=? ORDER BY updated DESC LIMIT 200', (kind,))]
    def close(self): self.db.close()
