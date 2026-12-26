"""
Where everything is stored.

What it does: sets up a small database, and opens and closes it safely. A database is a
set of tables, a bit like a spreadsheet with several sheets. We use SQLite, which keeps it
all in one file and comes with Python.

Why SQLite: this is a demo, and the point is the logic, not the storage. A bigger database
could replace it later by changing this file.

The three tables:
  - webhook_events: every message received, and what became of it (used by queue.py)
  - person_mapping: one row per person (used by person_mapping.py)
  - idempotent_calls: what we've already sent, so we never send it twice (used by flows/)
"""

import sqlite3
from contextlib import contextmanager

# The tables, written in SQL, the language databases use. "PRIMARY KEY" means no two rows
# can have the same value there. An "INDEX" makes a column quick to search.
# "fan_out_key" is what related messages share. Ashby sends three for one hire.
SCHEMA = """
CREATE TABLE IF NOT EXISTS webhook_events (
    event_id        TEXT PRIMARY KEY,
    platform        TEXT NOT NULL,
    event_type      TEXT NOT NULL,
    received_at     TEXT NOT NULL DEFAULT (datetime('now')),
    payload_json     TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'queued',
    -- ties multiple raw deliveries to the same downstream unit of work,
    -- e.g. Ashby's candidateHire + applicationUpdate + candidateStageChange
    -- fan-out for one hire all resolve to the same fan_out_key.
    fan_out_key     TEXT,
    processed_at    TEXT
);

CREATE INDEX IF NOT EXISTS idx_webhook_events_fan_out
    ON webhook_events(fan_out_key);

CREATE TABLE IF NOT EXISTS person_mapping (
    canonical_id          TEXT PRIMARY KEY,
    hibob_employee_id      TEXT,
    ashby_candidate_id      TEXT,
    ashby_application_id     TEXT,
    remote_employment_id      TEXT,
    work_email               TEXT,
    personal_email             TEXT,
    employment_type              TEXT,
    country                        TEXT,
    start_date                       TEXT,
    status                             TEXT NOT NULL DEFAULT 'active',
    merged_into                          TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_person_mapping_hibob   ON person_mapping(hibob_employee_id);
CREATE INDEX IF NOT EXISTS idx_person_mapping_ashby_c ON person_mapping(ashby_candidate_id);
CREATE INDEX IF NOT EXISTS idx_person_mapping_ashby_a ON person_mapping(ashby_application_id);
CREATE INDEX IF NOT EXISTS idx_person_mapping_remote  ON person_mapping(remote_employment_id);

CREATE TABLE IF NOT EXISTS idempotent_calls (
    idempotency_key   TEXT PRIMARY KEY,
    target_system     TEXT NOT NULL,
    operation         TEXT NOT NULL,
    event_id          TEXT NOT NULL,
    result_json       TEXT,
    made_at           TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def connect(db_path: str) -> sqlite3.Connection:
    """Opens the database. "Row" lets us ask for a column by name, not by number."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: str) -> None:
    """Creates the tables. Safe to run every time, because it skips any that already exist."""
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


@contextmanager
def cursor(db_path: str):
    """
    Lends out the database for one job, then saves and closes it. If the job fails, nothing
    is saved. Use it like this: with db.cursor(path) as cur.
    """
    conn = connect(db_path)
    try:
        cur = conn.cursor()
        yield cur
        conn.commit()
    finally:
        conn.close()
