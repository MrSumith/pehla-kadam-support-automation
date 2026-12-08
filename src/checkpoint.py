import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

class CheckpointManager:
    """SQLite persistence for completed work, failures, and token usage."""

    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), timeout=30)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS checkpoints (
            phase TEXT NOT NULL, message_id TEXT NOT NULL, input_hash TEXT NOT NULL,
            status TEXT NOT NULL, result_json TEXT, error TEXT, updated_at TEXT NOT NULL,
            PRIMARY KEY (phase, message_id)
        );
        CREATE TABLE IF NOT EXISTS usage_records (
            phase TEXT NOT NULL, message_id TEXT NOT NULL, input_hash TEXT NOT NULL,
            input_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0,
            model_calls INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            PRIMARY KEY (phase, message_id)
        );
        """)
        self.conn.commit()

    @staticmethod
    def now():
        return datetime.now(timezone.utc).isoformat()

    def is_completed(self, phase, message_id, input_hash):
        row = self.conn.execute(
            "SELECT input_hash, status FROM checkpoints WHERE phase=? AND message_id=?",
            (phase, str(message_id))
        ).fetchone()
        return bool(row and row[0] == input_hash and row[1] == "completed")

    def get_result(self, phase, message_id, input_hash):
        row = self.conn.execute(
            "SELECT result_json FROM checkpoints WHERE phase=? AND message_id=? AND input_hash=? AND status='completed'",
            (phase, str(message_id), input_hash)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def save_success(self, phase, message_id, input_hash, result, usage=None):
        usage = usage or {}
        now = self.now()
        with self.conn:
            self.conn.execute("""
                INSERT INTO checkpoints(phase,message_id,input_hash,status,result_json,error,updated_at)
                VALUES(?,?,?,'completed',?,NULL,?)
                ON CONFLICT(phase,message_id) DO UPDATE SET
                    input_hash=excluded.input_hash,status='completed',
                    result_json=excluded.result_json,error=NULL,updated_at=excluded.updated_at
            """, (phase, str(message_id), input_hash, json.dumps(result, ensure_ascii=False), now))
            self.conn.execute("""
                INSERT INTO usage_records(phase,message_id,input_hash,input_tokens,output_tokens,model_calls,updated_at)
                VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(phase,message_id) DO UPDATE SET
                    input_hash=excluded.input_hash,input_tokens=excluded.input_tokens,
                    output_tokens=excluded.output_tokens,
                    model_calls=excluded.model_calls,updated_at=excluded.updated_at
            """, (phase, str(message_id), input_hash, int(usage.get('input_tokens',0)),
                      int(usage.get('output_tokens',0)),
                      int(usage.get('model_calls',0)), now))

    def save_failure(self, phase, message_id, input_hash, error):
        now = self.now()
        with self.conn:
            self.conn.execute("""
                INSERT INTO checkpoints(phase,message_id,input_hash,status,result_json,error,updated_at)
                VALUES(?,?,?,'failed',NULL,?,?)
                ON CONFLICT(phase,message_id) DO UPDATE SET
                    input_hash=excluded.input_hash,status='failed',result_json=NULL,
                    error=excluded.error,updated_at=excluded.updated_at
            """, (phase, str(message_id), input_hash, str(error)[:3000], now))

    def clear_phase(self, phase):
        with self.conn:
            self.conn.execute("DELETE FROM checkpoints WHERE phase=?", (phase,))
            self.conn.execute("DELETE FROM usage_records WHERE phase=?", (phase,))

    def usage_totals(self):
        row = self.conn.execute("""
            SELECT COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0),
                   COALESCE(SUM(model_calls),0)
            FROM usage_records
        """).fetchone()
        return {"input_tokens": row[0], "output_tokens": row[1],
                "model_calls": row[2]}

    def usage_by_phase(self, phase):
        row = self.conn.execute("""
            SELECT COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0),
                   COALESCE(SUM(model_calls),0), COUNT(*)
            FROM usage_records WHERE phase=?
        """, (phase,)).fetchone()
        return {"input_tokens": row[0], "output_tokens": row[1],
                "model_calls": row[2], "records": row[3]}

    def phase_counts(self, phase):
        rows = self.conn.execute(
            "SELECT status, COUNT(*) FROM checkpoints WHERE phase=? GROUP BY status", (phase,)
        ).fetchall()
        return dict(rows)

    def close(self):
        self.conn.close()
