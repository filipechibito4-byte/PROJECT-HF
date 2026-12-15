import sqlite3
from pathlib import Path
from .config import DATABASE_PATH
def connect():
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE_PATH)
    db.row_factory = sqlite3.Row
    return db
def init_db():
    with connect() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS generations (
        id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT UNIQUE NOT NULL,
        model TEXT NOT NULL, mode TEXT NOT NULL, prompt TEXT NOT NULL,
        status TEXT NOT NULL, video_url TEXT, local_video TEXT, error TEXT,
        settings TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
