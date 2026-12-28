"""
What happens when someone is hired: set them up in Remote.

The steps:
  1. Ask Remote which details it needs for that country. Each country is different.
  2. Check we have them all.
  3. Check we haven't already done this one.
  4. Create the person in Remote, unless this is a dry run.

Why "dry run" is on by default: it does every step except the last, and prints what it would have
sent. That proves the details are right without touching anything. Set DRY_RUN=false to send for real.

One gap: we note that a hire is done after Remote answers. If the program crashes between the two, a second try
would create the person again. That isn't fixed yet.

What it connects to: platforms/remote_client.py talks to Remote, idempotency.py stops us doing it
twice, and db.py keeps the record. Nothing in the repo starts this yet. The README's roadmap covers
the missing piece.
"""

import json

from receiver import db
from receiver.idempotency import make_idempotency_key
from receiver.platforms.remote_client import RemoteClient


class SchemaValidationError(Exception):
    """Raised when the person's details don't fit what Remote asks for."""

    # Keeps the details, so whoever catches this error can see what went wrong. "super().__init__"
    # sets the message people see.
    def __init__(self, errors):
        self.errors = errors
        super().__init__(f"Payload failed schema validation: {errors}")


def _minimal_validate(payload: dict, schema: dict) -> list:
    """
    Checks the details against Remote's list. Gives back what's wrong, or an empty list.

    It only checks two things: nothing required is missing, and each value is the right kind, such as
    text or a number. A full check has many more rules. There's a ready-made library for that
    (jsonschema), but this project avoids add-ons. The README says so under Constraints.
    """
    errors = []
    required = schema.get("required", [])
    for field in required:
        if field not in payload or payload[field] in (None, ""):
            errors.append(f"missing required field: {field}")

    type_map = {"string": str, "integer": int, "number": (int, float), "boolean": bool}
    properties = schema.get("properties", {})
    for field, spec in properties.items():
        if field not in payload:
            continue
        expected = type_map.get(spec.get("type"))
        if expected and not isinstance(payload[field], expected):
            errors.append(
                f"field {field!r} expected type {spec.get('type')}, "
                f"got {type(payload[field]).__name__}"
            )
    return errors


def run_hire_flow(config, event_id: str, hire_payload: dict) -> dict:
    """
    Runs the steps at the top of this file for one person.

    hire_payload holds their details, such as name, country and start date. Gives back what happened:
    already_done, dry_run or created.
    """
    client = RemoteClient(config)
    country_code = hire_payload.get("country_code")
    if not country_code:
        raise ValueError("hire_payload is missing country_code — cannot fetch a schema for it.")

    # Steps 1 and 2: get Remote's list for this country, and check the details against it.
    print(f"[hire_flow] fetching live employment schema for country={country_code} "
          f"from {config.remote_base_url} ...")
    schema = client.get_country_schema(country_code)

    errors = _minimal_validate(hire_payload, schema)
    if errors:
        raise SchemaValidationError(errors)
    print(f"[hire_flow] payload validated against the live {country_code} schema — no errors.")

    # Step 3: have we already done this one? If so, give back what happened the first time.
    idempotency_key = make_idempotency_key(event_id, "remote", "create_employment")

    with db.cursor(config.db_path) as cur:
        cur.execute(
            "SELECT result_json FROM idempotent_calls WHERE idempotency_key = ?",
            (idempotency_key,),
        )
        existing = cur.fetchone()
    if existing:
        print(f"[hire_flow] idempotency key {idempotency_key} already used — "
              f"skipping create, returning the original result.")
        return {"status": "already_done", "result": json.loads(existing["result_json"])}

    # Dry run: show what we would send, and stop.
    if config.dry_run:
        print(f"[hire_flow] DRY RUN — would POST /v1/employments to {config.remote_base_url} "
              f"with idempotency_key={idempotency_key}:")
        print(json.dumps(hire_payload, indent=2))
        return {"status": "dry_run", "would_send": hire_payload, "idempotency_key": idempotency_key}

    # Step 4: send it, and write down that we did.
    result = client.create_employment(hire_payload)
    with db.cursor(config.db_path) as cur:
        cur.execute(
            "INSERT INTO idempotent_calls (idempotency_key, target_system, operation, "
            "event_id, result_json) VALUES (?, ?, ?, ?, ?)",
            (idempotency_key, "remote", "create_employment", event_id, json.dumps(result)),
        )
    print(f"[hire_flow] employment created: {result.get('id', '(no id in response)')}")
    return {"status": "created", "result": result, "idempotency_key": idempotency_key}
