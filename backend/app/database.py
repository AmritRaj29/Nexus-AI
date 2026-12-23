import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from app.config import settings


@contextmanager
def connect():
    path = Path(settings.database_path)
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[2] / path
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.row_factory = sqlite3.Row
        yield db


def init_db():
    with connect() as db:
        db.executescript(
            "CREATE TABLE IF NOT EXISTS studio (id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, files TEXT NOT NULL);"
            "CREATE TABLE IF NOT EXISTS preferences (id INTEGER PRIMARY KEY, memory TEXT NOT NULL);"
            "CREATE TABLE IF NOT EXISTS agents (id INTEGER PRIMARY KEY, name TEXT NOT NULL, prompt TEXT NOT NULL);"
            "CREATE TABLE IF NOT EXISTS conversations (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);"
            "CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE, role TEXT NOT NULL CHECK(role IN ('user','assistant')), content TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);"
        )


def save_turn(cid, question, answer):
    with connect() as db:
        if cid is None:
            cid = db.execute(
                "INSERT INTO conversations(title) VALUES (?)", (question[:80],)
            ).lastrowid
        db.executemany(
            "INSERT INTO messages(conversation_id,role,content) VALUES (?,?,?)",
            [(cid, "user", question), (cid, "assistant", answer)],
        )
        db.execute(
            "UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=?", (cid,)
        )
        return cid


def get_conversations():
    with connect() as db:
        rows = db.execute(
            "SELECT c.id,c.title,c.created_at,c.updated_at,(SELECT content FROM messages m WHERE m.conversation_id=c.id ORDER BY m.id DESC LIMIT 1) AS last_message FROM conversations c ORDER BY c.updated_at DESC LIMIT 100"
        ).fetchall()
        return [dict(row) for row in rows]


def get_conversation(conversation_id: int):
    with connect() as db:
        conversation = db.execute(
            "SELECT * FROM conversations WHERE id=?", (conversation_id,)
        ).fetchone()
        if not conversation:
            return None
        messages = db.execute(
            "SELECT role,content,created_at FROM messages WHERE conversation_id=? ORDER BY id",
            (conversation_id,),
        ).fetchall()
        return {
            "conversation": dict(conversation),
            "messages": [dict(row) for row in messages],
        }
