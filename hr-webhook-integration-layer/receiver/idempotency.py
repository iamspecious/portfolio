"""
Makes sure we never do the same thing twice.

What it does: turns a job into a short code. The same job always gives the same code. Before
sending something, we check if we've used that code. If we have, we don't send it again.
("Idempotent" means doing it twice has the same effect as doing it once.)

Why it exists: a program can crash halfway and start again, or Remote can send us an old
message again. Without this, one person could be set up as an employee twice.

What it connects to: flows/hire_flow.py makes the code here, and keeps a list of used ones.

It's easy to mix this up with queue.py. That one spots repeats coming in. This one stops
repeats going out.
"""

import hashlib


def make_idempotency_key(event_id: str, target_system: str, operation: str) -> str:
    """
    Makes the code from three things: which message, which system, and what we're doing.

    "sha256" scrambles text into a fixed-length code. We keep the first 32 letters, so it's
    easier to read in the logs.
    """
    if not event_id or not target_system or not operation:
        raise ValueError("event_id, target_system, and operation are all required.")
    raw = f"{event_id}:{target_system}:{operation}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]
