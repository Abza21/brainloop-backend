"""
SQLite persistence layer for BrainLoop.

Handles families, profiles, daily puzzle cache, and streak tracking.
Swap this out for Postgres later by replacing the connection logic —
the function signatures can stay the same.
"""
import sqlite3
import uuid
import json
from datetime import date
from contextlib import contextmanager

DB_PATH = "brainloop.db"


def init_db():
    with get_conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS families (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS profiles (
            id TEXT PRIMARY KEY,
            family_id TEXT NOT NULL,
            display_name TEXT NOT NULL,
            age_band TEXT NOT NULL,          -- 'kid_5_9', 'kid_10_13', 'teen_14_17', 'adult'
            current_streak INTEGER DEFAULT 0,
            longest_streak INTEGER DEFAULT 0,
            last_played_date TEXT,
            FOREIGN KEY (family_id) REFERENCES families(id)
        );

        CREATE TABLE IF NOT EXISTS puzzle_cache (
            id TEXT PRIMARY KEY,
            puzzle_date TEXT NOT NULL,
            puzzle_type TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            content_json TEXT NOT NULL,
            UNIQUE(puzzle_date, puzzle_type, difficulty)
        );

        CREATE TABLE IF NOT EXISTS answers (
            id TEXT PRIMARY KEY,
            profile_id TEXT NOT NULL,
            puzzle_id TEXT NOT NULL,
            is_correct INTEGER NOT NULL,
            answered_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (profile_id) REFERENCES profiles(id),
            FOREIGN KEY (puzzle_id) REFERENCES puzzle_cache(id)
        );
        """)


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


# ---------- Families & profiles ----------

def create_family(name: str) -> dict:
    family_id = str(uuid.uuid4())
    with get_conn() as conn:
        conn.execute("INSERT INTO families (id, name) VALUES (?, ?)", (family_id, name))
    return {"id": family_id, "name": name}


def add_profile(family_id: str, display_name: str, age_band: str) -> dict:
    profile_id = str(uuid.uuid4())
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO profiles (id, family_id, display_name, age_band) VALUES (?, ?, ?, ?)",
            (profile_id, family_id, display_name, age_band),
        )
    return {"id": profile_id, "family_id": family_id, "display_name": display_name, "age_band": age_band}


def get_family_profiles(family_id: str) -> list:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM profiles WHERE family_id = ?", (family_id,)).fetchall()
    return [dict(r) for r in rows]


def get_profile(profile_id: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM profiles WHERE id = ?", (profile_id,)).fetchone()
    return dict(row) if row else None


# ---------- Puzzle cache ----------

def get_cached_puzzle(puzzle_date: str, puzzle_type: str, difficulty: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM puzzle_cache WHERE puzzle_date = ? AND puzzle_type = ? AND difficulty = ?",
            (puzzle_date, puzzle_type, difficulty),
        ).fetchone()
    if not row:
        return None
    result = dict(row)
    result["content"] = json.loads(result["content_json"])
    return result


def store_puzzle(puzzle_date: str, puzzle_type: str, difficulty: str, content: dict) -> dict:
    puzzle_id = str(uuid.uuid4())
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO puzzle_cache (id, puzzle_date, puzzle_type, difficulty, content_json) VALUES (?, ?, ?, ?, ?)",
            (puzzle_id, puzzle_date, puzzle_type, difficulty, json.dumps(content)),
        )
    return {"id": puzzle_id, "puzzle_date": puzzle_date, "puzzle_type": puzzle_type,
            "difficulty": difficulty, "content": content}


def get_puzzle_by_id(puzzle_id: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM puzzle_cache WHERE id = ?", (puzzle_id,)).fetchone()
    if not row:
        return None
    result = dict(row)
    result["content"] = json.loads(result["content_json"])
    return result


# ---------- Answers & streaks ----------

def record_answer(profile_id: str, puzzle_id: str, is_correct: bool) -> dict:
    answer_id = str(uuid.uuid4())
    today = date.today().isoformat()

    with get_conn() as conn:
        conn.execute(
            "INSERT INTO answers (id, profile_id, puzzle_id, is_correct) VALUES (?, ?, ?, ?)",
            (answer_id, profile_id, puzzle_id, int(is_correct)),
        )
        profile_row = conn.execute("SELECT * FROM profiles WHERE id = ?", (profile_id,)).fetchone()
        profile = dict(profile_row)

        if is_correct:
            last_played = profile["last_played_date"]
            # Only increment streak once per day, and only if not already played today
            if last_played != today:
                new_streak = profile["current_streak"] + 1
                new_longest = max(new_streak, profile["longest_streak"])
                conn.execute(
                    "UPDATE profiles SET current_streak = ?, longest_streak = ?, last_played_date = ? WHERE id = ?",
                    (new_streak, new_longest, today, profile_id),
                )
            else:
                new_streak = profile["current_streak"]
                new_longest = profile["longest_streak"]
        else:
            new_streak = profile["current_streak"]
            new_longest = profile["longest_streak"]

    return {"profile_id": profile_id, "is_correct": is_correct,
            "current_streak": new_streak, "longest_streak": new_longest}
