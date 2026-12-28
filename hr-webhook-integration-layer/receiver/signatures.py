"""
Checks that a message really came from who it says.

What it does: each system signs its messages. It mixes the message with a secret that only it and
we know, and sends the result along. We do the same sum. If the answers match, the message is real
and nobody has changed it. The sum is called an "HMAC".

Why there are three functions: the systems each do it differently. They sign different things and
write the answer in different ways. One shared function would hide the very details you need to get
right. DEVLOG.md has more on this.

What it connects to: app.py calls these before it trusts anything.

All three compare with hmac.compare_digest, never "==". An ordinary check stops at the first wrong
letter. By timing it, an attacker could work out the answer one letter at a time.
"""

import hashlib
import hmac


class SignatureError(Exception):
    """Raised when the signature is missing or in the wrong shape, so we can't even check it."""
    pass


class MissingSecretError(Exception):
    """Raised when we don't have the secret ourselves. That's our mistake, not the sender's."""
    pass


def _require_secret(secret: str, setting_name: str) -> None:
    """
    Stops the check if we have no secret to check with.

    What tripped us up: a secret that was never set crashed the receiver. A blank one was worse. The sum
    still works with a blank secret, and anyone can do it, so a fake message passed as real. The example
    settings file leaves the secrets blank, so this was easy to walk into. Now both are refused.
    """
    if not secret:
        raise MissingSecretError(f"{setting_name} is not set, so this message can't be checked.")


def verify_remote(raw_body: bytes, timestamp: str, signature: str, secret: str) -> bool:
    """
    Remote signs the message, then a colon, then the time. Written in hex (0-9 and a-f).

    It uses two headers (labels sent with the message): X-Remote-Signature and X-Remote-Timestamp.

    The time is when Remote first tried, and it stays the same if it tries again. This function doesn't
    turn away old messages, and nothing else does at the moment. It only proves the message is from Remote.

    From Remote's docs: developer.remote.com/docs/verifying-webhooks
    """
    _require_secret(secret, "REMOTE_WEBHOOK_SECRET")
    if not signature or not timestamp:
        raise SignatureError("Missing X-Remote-Signature or X-Remote-Timestamp header.")

    signed_payload = raw_body + b":" + timestamp.encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_ashby(raw_body: bytes, header_value: str, secret: str) -> bool:
    """
    Ashby signs the message alone. The header is Ashby-Signature, and it starts with "sha256=".

    We must use the message exactly as it arrived. If we read it and wrote it out again, a space could
    move, and the answer wouldn't match.

    From Ashby's docs: developers.ashbyhq.com/docs/authenticating-webhooks
    """
    _require_secret(secret, "ASHBY_WEBHOOK_SECRET")
    if not header_value:
        raise SignatureError("Missing Ashby-Signature header.")
    if not header_value.startswith("sha256="):
        raise SignatureError(f"Unexpected Ashby-Signature format: {header_value!r}")

    provided_hex = header_value[len("sha256="):]
    expected_hex = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected_hex, provided_hex)


def verify_hibob(raw_body: bytes, header_value: str, secret: str) -> bool:
    """
    HiBob signs the message with a longer sum (sha512) and writes it in base64, another way to write
    data as plain text. The header is Bob-Signature, with nothing in front to remove.

    From HiBob's docs: apidocs.hibob.com/reference/getting-started-webhooks
    """
    _require_secret(secret, "HIBOB_WEBHOOK_SECRET")
    if not header_value:
        raise SignatureError("Missing Bob-Signature header.")

    import base64

    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha512).digest()
    expected_b64 = base64.b64encode(expected).decode("ascii")
    return hmac.compare_digest(expected_b64, header_value)
