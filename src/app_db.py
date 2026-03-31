from __future__ import annotations

import hashlib
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "fraud_portal.db"


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                file_name TEXT NOT NULL,
                uploaded_at TEXT NOT NULL,
                rows_count INTEGER NOT NULL,
                predicted_fraud_rate REAL NOT NULL,
                actual_fraud_rate REAL,
                avg_probability REAL NOT NULL,
                high_risk_count INTEGER NOT NULL,
                watchlist_count INTEGER NOT NULL,
                low_risk_count INTEGER NOT NULL,
                notes TEXT,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
            """
        )


def _hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        200_000,
    ).hex()


def create_user(username: str, password: str) -> tuple[bool, str]:
    username = username.strip().lower()
    if len(username) < 3:
        return False, "Username must be at least 3 characters."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."

    salt = os.urandom(16).hex()
    password_hash = _hash_password(password, salt)

    try:
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (username, password_hash, salt, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (username, password_hash, salt, datetime.utcnow().isoformat()),
            )
        return True, "Account created successfully."
    except sqlite3.IntegrityError:
        return False, "That username already exists."


def authenticate_user(username: str, password: str) -> dict[str, Any] | None:
    username = username.strip().lower()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, username, password_hash, salt, created_at FROM users WHERE username = ?",
            (username,),
        ).fetchone()

    if row is None:
        return None

    attempted_hash = _hash_password(password, row["salt"])
    if attempted_hash != row["password_hash"]:
        return None

    return {
        "id": row["id"],
        "username": row["username"],
        "created_at": row["created_at"],
    }


def save_analysis_run(
    user_id: int,
    file_name: str,
    scored_df: pd.DataFrame,
) -> None:
    rows_count = int(len(scored_df))
    predicted_fraud_rate = float((scored_df["predicted_label"] == "Fraud").mean() * 100)
    avg_probability = float(scored_df["fraud_probability"].mean())
    high_risk_count = int((scored_df["risk_band"] == "High Risk").sum())
    watchlist_count = int((scored_df["risk_band"] == "Watchlist").sum())
    low_risk_count = int((scored_df["risk_band"] == "Low Risk").sum())

    actual_fraud_rate = None
    if "Class" in scored_df.columns:
        actual_fraud_rate = float((pd.to_numeric(scored_df["Class"], errors="coerce").fillna(0) == 1).mean() * 100)

    notes = None
    if "missing_model_columns" in scored_df.columns:
        notes = str(scored_df["missing_model_columns"].iloc[0])

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO analysis_runs (
                user_id, file_name, uploaded_at, rows_count, predicted_fraud_rate,
                actual_fraud_rate, avg_probability, high_risk_count, watchlist_count,
                low_risk_count, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                file_name,
                datetime.utcnow().isoformat(),
                rows_count,
                predicted_fraud_rate,
                actual_fraud_rate,
                avg_probability,
                high_risk_count,
                watchlist_count,
                low_risk_count,
                notes,
            ),
        )


def list_analysis_runs(user_id: int) -> pd.DataFrame:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, file_name, uploaded_at, rows_count, predicted_fraud_rate,
                   actual_fraud_rate, avg_probability, high_risk_count, watchlist_count,
                   low_risk_count, notes
            FROM analysis_runs
            WHERE user_id = ?
            ORDER BY uploaded_at DESC
            """,
            (user_id,),
        ).fetchall()

    frame = pd.DataFrame([dict(row) for row in rows])
    if not frame.empty:
        frame["uploaded_at"] = pd.to_datetime(frame["uploaded_at"])
    return frame
