"""
One row per person, however many systems they're in.

What it does: each HR system has its own ID for the same person. This table links them all to
one ID of ours, the "canonical_id", which should never change.

Why not match people by email: emails change. People marry, fix a typo, or move from a personal
address to a work one. Matching by email works at first, then quietly starts making duplicates.

What it connects to: db.py for storage. Nothing in the receiver calls it yet. The tests do.

Sometimes two rows turn out to be one person, for example if someone applied twice. We don't
delete either row, because we'd lose the history. We mark the old one "merged" and point it at
the one we're keeping. Every search here follows that pointer for you.
"""

from receiver import db

# The IDs you can search by. Nothing uses this list. The function below has its own.
LOOKUP_COLUMNS = {
    "hibob_employee_id": "hibob_employee_id",
    "ashby_candidate_id": "ashby_candidate_id",
    "ashby_application_id": "ashby_application_id",
    "remote_employment_id": "remote_employment_id",
}


def find_canonical_id(db_path: str, *, hibob_employee_id=None, ashby_candidate_id=None,
                       ashby_application_id=None, remote_employment_id=None) -> str | None:
    """
    Finds a person by any ID we know. Gives back None if we don't have them, so the caller knows
    to add a new person and not guess.
    """
    lookups = {
        "hibob_employee_id": hibob_employee_id,
        "ashby_candidate_id": ashby_candidate_id,
        "ashby_application_id": ashby_application_id,
        "remote_employment_id": remote_employment_id,
    }
    with db.cursor(db_path) as cur:
        for column, value in lookups.items():
            if not value:
                continue
            cur.execute(
                f"SELECT canonical_id, merged_into FROM person_mapping WHERE {column} = ?",
                (value,),
            )
            row = cur.fetchone()
            if row:
                return _follow_merge(cur, row)
    return None


def _follow_merge(cur, row, _depth=0):
    """
    Follows the pointers until it reaches a row that hasn't been merged.

    If it takes more than ten steps, two rows probably point at each other. We stop with an error,
    because otherwise it would go round forever.
    """
    if _depth > 10:
        raise RuntimeError("merged_into chain too deep — likely a cycle in person_mapping.")
    if row["merged_into"]:
        cur.execute(
            "SELECT canonical_id, merged_into FROM person_mapping WHERE canonical_id = ?",
            (row["merged_into"],),
        )
        next_row = cur.fetchone()
        if next_row:
            return _follow_merge(cur, next_row, _depth + 1)
    return row["canonical_id"]


def create_person(db_path: str, canonical_id: str, **fields) -> None:
    """
    Adds a person, with whatever IDs and details we have.

    The "?" marks keep the values apart from the command. That way, text from outside can never be
    run as part of it.
    """
    columns = ["canonical_id"] + list(fields.keys())
    placeholders = ", ".join("?" for _ in columns)
    values = [canonical_id] + list(fields.values())
    with db.cursor(db_path) as cur:
        cur.execute(
            f"INSERT INTO person_mapping ({', '.join(columns)}) VALUES ({placeholders})",
            values,
        )


def update_person(db_path: str, canonical_id: str, **fields) -> None:
    """Changes some of a person's details."""
    if not fields:
        return
    set_clause = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [canonical_id]
    with db.cursor(db_path) as cur:
        cur.execute(
            f"UPDATE person_mapping SET {set_clause}, updated_at = datetime('now') "
            f"WHERE canonical_id = ?",
            values,
        )


def merge(db_path: str, losing_canonical_id: str, winning_canonical_id: str, reason: str) -> None:
    """
    Marks one row as merged into another. Nothing is deleted, so an old ID still finds the right
    person. "reason" isn't saved anywhere yet.
    """
    if losing_canonical_id == winning_canonical_id:
        raise ValueError("Cannot merge a canonical_id into itself.")
    with db.cursor(db_path) as cur:
        cur.execute(
            "UPDATE person_mapping SET status = 'merged', merged_into = ?, "
            "updated_at = datetime('now') WHERE canonical_id = ?",
            (winning_canonical_id, losing_canonical_id),
        )
