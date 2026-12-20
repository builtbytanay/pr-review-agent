import json
import os
import sqlite3
from pathlib import Path


def connect():
    path = Path(os.getenv("APP_DB", ".state/workspace.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=30)
    db.row_factory = sqlite3.Row
    db.executescript('''
        CREATE TABLE IF NOT EXISTS runs (
            id TEXT PRIMARY KEY, created_at TEXT, status TEXT, payload TEXT,
            report TEXT, evidence TEXT, trace TEXT, mode TEXT, duration REAL);
        CREATE TABLE IF NOT EXISTS actions (
            run_id TEXT PRIMARY KEY, kind TEXT, body TEXT, created_at TEXT);
        CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, title TEXT, text TEXT, vector TEXT);
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY, run_id TEXT UNIQUE, task TEXT, next_at TEXT,
            interval_seconds INTEGER, enabled INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS executions (
            id INTEGER PRIMARY KEY, job_id TEXT, scheduled_at TEXT, status TEXT,
            result TEXT, UNIQUE(job_id, scheduled_at));
    ''')
    return db


def decode(row):
    result = dict(row)
    for key in ["payload", "evidence", "trace"]:
        if key in result:
            result[key] = json.loads(result[key])
    return result
