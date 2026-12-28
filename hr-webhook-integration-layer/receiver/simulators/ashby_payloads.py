"""
Makes pretend Ashby messages, so we can test without a real Ashby account.

What it does: builds messages in the same shape as Ashby's own docs describe
(developers.ashbyhq.com). It also has two small helpers that pick the ID out of a message.

Why it exists: Ashby has no practice system, so there's no way to get real messages from it. This isn't
a real connection to Ashby, and doesn't claim to be.

What it connects to: the tests use the pretend messages. app.py uses the two helpers at the bottom.

Everyone and everything in here is made up. The fixtures/ folder has saved examples you can read
without running any code.
"""

import uuid
from datetime import datetime, timezone


def _now_iso():
    """The time now, written the way Ashby writes it."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def ping_event() -> dict:
    """The test message Ashby sends when you first connect, to see if anyone answers."""
    return {
        "action": "ping",
        "webhookId": "wh_" + uuid.uuid4().hex[:12],
        "createdAt": _now_iso(),
        "data": {"message": "Ashby webhook ping"},
    }


def candidate_hire_fan_out(application_id: str = "app_9f2a1c7e4b3d",
                            candidate_id: str = "cand_5b7e21a0f114") -> list[dict]:
    """
    The case this project was built for: one person is hired, and three messages arrive.

    All three carry the same application ID, which is how the queue knows they belong together. If you only
    looked at each message's own ID, you'd set the same person up three times.

    They come back in this order: moved to "Hired", application updated, person hired.
    """
    # The person and their application. All three messages carry both.
    candidate = {
        "id": candidate_id,
        "name": "Jordan Ellery",
        "email": "jordan.ellery@example-candidate.test",
        "createdAt": "2026-06-02T09:14:00.000000Z",
    }
    application = {
        "id": application_id,
        "candidate": {"id": candidate_id},
        "job": {"id": "job_2c14e8a9", "title": "Senior Backend Engineer"},
        "status": "Hired",
    }

    # The three messages.
    stage_change = {
        "action": "candidateStageChange",
        "webhookId": "wh_" + uuid.uuid4().hex[:12],
        "createdAt": _now_iso(),
        "data": {
            "application": application,
            "candidate": candidate,
            "previousStage": {"title": "Offer"},
            "newStage": {"title": "Hired"},
        },
    }
    application_update = {
        "action": "applicationUpdate",
        "webhookId": "wh_" + uuid.uuid4().hex[:12],
        "createdAt": _now_iso(),
        "data": {
            "application": application,
            "candidate": candidate,
        },
    }
    candidate_hire = {
        "action": "candidateHire",
        "webhookId": "wh_" + uuid.uuid4().hex[:12],
        "createdAt": _now_iso(),
        "data": {
            "application": application,
            "candidate": candidate,
            "hiredAt": _now_iso(),
        },
    }
    return [stage_change, application_update, candidate_hire]


def interview_stage_change(application_id: str = "app_9f2a1c7e4b3d",
                           candidate_id: str = "cand_5b7e21a0f114") -> dict:
    """
    The same person, weeks before they're hired: moved to the interview stage. It carries the same application
    ID as the hire will, which is what used to confuse us.
    """
    return {
        "action": "candidateStageChange",
        "webhookId": "wh_" + uuid.uuid4().hex[:12],
        "createdAt": _now_iso(),
        "data": {
            "application": {"id": application_id, "candidate": {"id": candidate_id}, "status": "Active"},
            "candidate": {"id": candidate_id, "name": "Jordan Ellery"},
            "previousStage": {"title": "Application Review"},
            "newStage": {"title": "Interview"},
        },
    }


def extract_fan_out_key(event: dict) -> str | None:
    """
    Finds the application ID, the one thing a hire's three messages share. Gives back None if this message isn't
    about a hire, so it's treated as separate from the rest.

    What tripped us up: this used to give back the ID for every message. An application lasts for weeks, so
    "moved to interview" and "hired" looked like the same news, and the hire was skipped. All three messages about
    a hire say the application's status is "Hired". Earlier ones don't.
    """
    application = event.get("data", {}).get("application", {})
    if application.get("status") != "Hired":
        return None
    return application.get("id")


def extract_event_id(event: dict) -> str:
    """Finds the message's own ID."""
    return event.get("webhookId")
