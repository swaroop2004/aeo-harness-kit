"""SQLite operational index. Editorial files remain the source of truth."""
import json, sqlite3
from common import STATE, now


def connect():
    STATE.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(STATE / 'operations.sqlite', timeout=20)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA journal_mode=WAL')
    db.executescript('''
      CREATE TABLE IF NOT EXISTS records (
        kind TEXT NOT NULL, client TEXT NOT NULL, id TEXT NOT NULL, data TEXT NOT NULL,
        updated TEXT NOT NULL, PRIMARY KEY(kind,client,id));
      CREATE TABLE IF NOT EXISTS events (
        seq INTEGER PRIMARY KEY AUTOINCREMENT, client TEXT NOT NULL, kind TEXT NOT NULL,
        record_id TEXT NOT NULL, at TEXT NOT NULL, data TEXT NOT NULL);
    ''')
    return db


def save(kind, client, record_id, data):
    with connect() as db:
        db.execute('INSERT INTO records VALUES (?,?,?,?,?) ON CONFLICT(kind,client,id) DO UPDATE SET data=excluded.data,updated=excluded.updated',
                   (kind, client, record_id, json.dumps(data, ensure_ascii=False), now()))
        db.execute('INSERT INTO events(client,kind,record_id,at,data) VALUES (?,?,?,?,?)',
                   (client, kind, record_id, now(), json.dumps(data, ensure_ascii=False)))


def records(kind, client):
    with connect() as db:
        return [json.loads(r['data']) for r in db.execute('SELECT data FROM records WHERE kind=? AND client=? ORDER BY updated DESC', (kind, client))]


def event(client, kind, record_id, data):
    with connect() as db:
        db.execute('INSERT INTO events(client,kind,record_id,at,data) VALUES (?,?,?,?,?)',
                   (client, kind, record_id, now(), json.dumps(data, ensure_ascii=False)))


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('action', choices=['save','list','event']); ap.add_argument('kind')
    ap.add_argument('--client', default=''); ap.add_argument('--id', default=''); ap.add_argument('--data', default='{}')
    a = ap.parse_args()
    if a.action == 'list': print(json.dumps(records(a.kind, a.client)))
    else:
        (save if a.action == 'save' else event)(a.kind, a.client, a.id, json.loads(a.data))
        print('{"ok":true}')
