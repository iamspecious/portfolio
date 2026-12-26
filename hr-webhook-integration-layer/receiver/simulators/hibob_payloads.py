"""
Makes pretend HiBob messages, so we can test without a real HiBob account.

What it does: builds messages in the same shape as HiBob's own docs describe (apidocs.hibob.com). It
also has a small helper that picks the ID out of a message.

Why it exists: HiBob has no practice system either. This isn't a real connection to HiBob, and doesn't
claim to be.

What it connects to: app.py uses the helper at the bottom.

Everyone and everything in here is made up. The fixtures/ folder has saved examples.
"""

import uuid
from datetime import datetime, timezone


def _now_iso():
    """The time now, written the way HiBob writes it."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def ping_event() -> dict:
    """The test message HiBob sends when you first connect."""
    return {
        "type": "webhook.ping",
        "uuid": str(uuid.uuid4()),
        "companyId": "demo-co",
        "timestamp": _now_iso(),
        "payload": {"message": "HiBob webhook test delivery"},
    }


def employee_hired_event(employee_id: str = "hibob_emp_00417") -> dict:
    """
    The message HiBob sends when a new person starts.

    It's the same made-up person as in the Ashby messages, but with a different ID. Linking the two is the job
    of person_mapping.py.
    """
    return {
        "type": "employee.hired",
        "uuid": str(uuid.uuid4()),
        "companyId": "demo-co",
        "timestamp": _now_iso(),
        "payload": {
            "employee": {
                "id": employee_id,
                "displayName": "Jordan Ellery",
                "email": "jordan.ellery@examplecorp.test",
                "startDate": "2026-07-01",
                "employmentType": "Full-time",
                "site": "Remote - Germany",
            }
        },
    }


def extract_event_id(event: dict) -> str:
    """Finds the message's own ID."""
    return event.get("uuid")
