"""
The waiting list for messages, which also spots repeats.

What it does: stores every message, and decides if it needs dealing with.

Why it exists: when someone is hired, Ashby sends three separate messages about it, each with
its own ID. Without this, we'd set the same person up three times.

What it connects to: app.py adds messages, and db.py stores them. Nothing takes messages off
the list yet. That's the next piece to build (see the README).

It checks for repeats in two ways:
  1. The same ID twice means it's the same message, sent again. We ignore it.
  2. A different ID but the same "fan_out_key" means it's about the same thing. For Ashby
     that key is the job application's ID, and only messages about a hire have one (see
     simulators/ashby_payloads.py). We store all of them, for the record, but only the first
     is marked to be dealt with.

What tripped us up: messages that arrived at the very same moment each looked, saw nothing there
yet, and added themselves. So one hire could be dealt with three times. Now each one waits its
turn. See enqueue below.
"""

from receiver import db


def enqueue(db_path: str, event_id: str, platform: str, event_type: str,
            payload_json: str, fan_out_key: str | None = None) -> str:
    """
    Adds a message to the list. Gives back one of these:
      'queued'        new, and ready to be dealt with
      'duplicate'     we've already had this exact message
      'fan_out_skip'  new, but we already have one about the same thing
    """
    with db.cursor(db_path) as cur:
        # Wait our turn. This stops any other message being added until we've finished both
        # checking and adding. It has to come before the first check. Others wait up to five
        # seconds, and each turn takes a tiny part of one.
        cur.execute("BEGIN IMMEDIATE")

        # Check 1: have we had this exact message?
        cur.execute("SELECT 1 FROM webhook_events WHERE event_id = ?", (event_id,))
        if cur.fetchone():
            return "duplicate"

        # Check 2: do we already have one about the same thing?
        status = "queued"
        if fan_out_key:
            cur.execute(
                "SELECT 1 FROM webhook_events WHERE fan_out_key = ? LIMIT 1",
                (fan_out_key,),
            )
            if cur.fetchone():
                status = "fan_out_skip"

        cur.execute(
            """INSERT INTO webhook_events
               (event_id, platform, event_type, payload_json, fan_out_key, status)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (event_id, platform, event_type, payload_json, fan_out_key, status),
        )
        return status


def next_queued(db_path: str) -> "sqlite3.Row | None":
    """Gets the oldest message still waiting, or None."""
    with db.cursor(db_path) as cur:
        cur.execute(
            "SELECT * FROM webhook_events WHERE status = 'queued' "
            "ORDER BY received_at ASC LIMIT 1"
        )
        return cur.fetchone()


def mark_processed(db_path: str, event_id: str) -> None:
    """Marks a message as done."""
    with db.cursor(db_path) as cur:
        cur.execute(
            "UPDATE webhook_events SET status = 'processed', "
            "processed_at = datetime('now') WHERE event_id = ?",
            (event_id,),
        )


def mark_failed(db_path: str, event_id: str) -> None:
    """Marks a message as failed. It doesn't record why."""
    with db.cursor(db_path) as cur:
        cur.execute(
            "UPDATE webhook_events SET status = 'failed', "
            "processed_at = datetime('now') WHERE event_id = ?",
            (event_id,),
        )
