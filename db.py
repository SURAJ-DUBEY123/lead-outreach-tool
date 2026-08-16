"""
db.py
SQLite storage for leads and the outreach send log.

Note: on free hosts like Render's free tier, disk storage isn't guaranteed to
persist across deploys/restarts. That's fine for an assignment demo; swap in
a hosted Postgres (e.g. Render's free Postgres) later if you need real
persistence.
"""

import os
import sqlite3
import time

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "leads.db")


def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_name TEXT,
            website TEXT,
            owner TEXT,
            email TEXT UNIQUE,
            phone TEXT,
            country TEXT,
            source TEXT,
            score INTEGER DEFAULT 0,
            contacted INTEGER DEFAULT 0,
            unsubscribed INTEGER DEFAULT 0,
            created_at TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sent_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER,
            email TEXT,
            subject TEXT,
            status TEXT,
            timestamp TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def reset_db():
    conn = get_conn()
    conn.execute("DELETE FROM leads")
    conn.execute("DELETE FROM sent_log")
    conn.commit()
    conn.close()


def insert_lead(business_name, website, owner, email, phone, country, source, score):
    """Insert a lead; ignore silently if the email already exists."""
    conn = get_conn()
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO leads
                (business_name, website, owner, email, phone, country, source, score, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (business_name, website, owner, email, phone, country, source, score,
             time.strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()
        return conn.total_changes > 0
    finally:
        conn.close()


def all_leads():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM leads ORDER BY id DESC").fetchall()
    conn.close()
    return rows


def get_lead(lead_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    conn.close()
    return row


def delete_lead(lead_id):
    conn = get_conn()
    conn.execute("DELETE FROM leads WHERE id = ?", (lead_id,))
    conn.commit()
    conn.close()


def mark_contacted(lead_id):
    conn = get_conn()
    conn.execute("UPDATE leads SET contacted = 1 WHERE id = ?", (lead_id,))
    conn.commit()
    conn.close()


def mark_unsubscribed(lead_id):
    conn = get_conn()
    conn.execute("UPDATE leads SET unsubscribed = 1 WHERE id = ?", (lead_id,))
    conn.commit()
    conn.close()


def log_send(lead_id, email, subject, status):
    conn = get_conn()
    conn.execute(
        "INSERT INTO sent_log (lead_id, email, subject, status, timestamp) VALUES (?, ?, ?, ?, ?)",
        (lead_id, email, subject, status, time.strftime("%Y-%m-%d %H:%M:%S")),
    )
    conn.commit()
    conn.close()


def stats():
    conn = get_conn()
    total_leads = conn.execute("SELECT COUNT(*) c FROM leads").fetchone()["c"]
    contacted = conn.execute("SELECT COUNT(*) c FROM leads WHERE contacted = 1").fetchone()["c"]
    emails_sent = conn.execute("SELECT COUNT(*) c FROM sent_log WHERE status = 'sent'").fetchone()["c"]
    failed = conn.execute("SELECT COUNT(*) c FROM sent_log WHERE status = 'failed'").fetchone()["c"]
    conn.close()
    return {
        "total_leads": total_leads,
        "contacted": contacted,
        "emails_sent": emails_sent,
        "failed": failed,
    }
