import sqlite3
import json
from datetime import datetime, timezone
from datetime import timedelta
DB_PATH = "agent.db"
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn
def get_time():
    return datetime.now(timezone.utc).isoformat()
def init_db():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            status TEXT,
            state_json TEXT,
            total_tokens INTEGER DEFAULT 0,
            total_cost REAL DEFAULT 0,
            created_at TEXT,
            updated_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pending_actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER,
            tool TEXT,
            args TEXT,
            status TEXT DEFAULT 'PENDING',
            created_at TEXT,
            expires_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS agent_steps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER,
            timestamp TEXT,
            step INTEGER,
            thought TEXT,
            action TEXT,
            action_input TEXT,
            observation TEXT,
            tokens INTEGER,
            status TEXT
        )
    """)
    conn.commit()
    conn.close()
def create_run(user_id, state):
    conn = get_connection()
    cursor = conn.execute("""
        INSERT INTO runs (
            user_id, status, state_json, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        user_id,
        "RUNNING",
        json.dumps(state),
        get_time(),
        get_time()
    ))
    run_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return run_id
def update_run(run_id, status, state):
    conn = get_connection()
    conn.execute("""
        UPDATE runs
        SET status = ?, state_json = ?, updated_at = ?
        WHERE id = ?
    """, (
        status,
        json.dumps(state),
        get_time(),
        run_id
    ))
    conn.commit()
    conn.close()
def create_pending_action(run_id, tool, args):
    conn = get_connection()
    now = datetime.now(timezone.utc)
    created_at = now.isoformat()
    expires_at = (
        now.replace(microsecond=0)
    )
    expires_at = (now + timedelta(hours=1)).isoformat()
    cursor = conn.execute("""
        INSERT INTO pending_actions (
            run_id, tool, args, status, created_at, expires_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        run_id,
        tool,
        json.dumps(args),
        "PENDING",
        created_at,
        expires_at
    ))
    action_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return action_id
