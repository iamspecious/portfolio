"""
Talks to HiBob, a system for employee records.

What it does: sends requests to HiBob and checks the answers.

The one big rule: if HiBob refuses our login (401 or 403), stop. Never try again.

Why: HiBob is guarded by a security filter. Send too many bad logins and it blocks your whole address
for five minutes. That stops every other program sharing the address too, not only this one. A program
that keeps retrying would hit the limit in seconds. The figure we were given is about 50 bad logins in ten
seconds. HiBob's public docs don't confirm it (see RESEARCH.md), but stopping is right whatever the number.

Has it been used for real? No. HiBob has no practice system to test on, so this is written from its public
docs. Only the tests call it, with made-up answers.

What it connects to: config.py for the login.
"""

import base64
import json
import urllib.error
import urllib.request

from receiver.config import Config


class HiBobAPIError(Exception):
    """Raised when HiBob reports any other problem."""

    # Keeps the details, so whoever catches this error can see what went wrong. "super().__init__"
    # sets the message people see.
    def __init__(self, status, body):
        self.status = status
        self.body = body
        super().__init__(f"HiBob API error {status}: {body}")


class HiBobAuthError(Exception):
    """
    Raised when our login isn't accepted (401 or 403). Don't put this in a loop that tries again. Fix the
    login and start over.
    """


class HiBobClient:
    """Holds our settings and sends requests to HiBob."""

    BASE_URL = "https://api.hibob.com/v1"

    # "__init__" runs when one of these is made. This one keeps hold of our settings.
    def __init__(self, config: Config):
        self.config = config

    def _request(self, method: str, path: str, body: dict | None = None) -> dict:
        """Sends one request and gives back the answer, or raises an error."""
        if not (self.config.hibob_service_user_id and self.config.hibob_service_user_token):
            raise RuntimeError(
                "HIBOB_SERVICE_USER_ID / HIBOB_SERVICE_USER_TOKEN not set — see .env.example."
            )

        url = f"{self.BASE_URL}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Content-Type", "application/json")

        # The login is the ID and token with a colon between them, written in base64. That's a way to send
        # text safely, not a way to hide it.
        creds = f"{self.config.hibob_service_user_id}:{self.config.hibob_service_user_token}"
        basic = base64.b64encode(creds.encode("utf-8")).decode("ascii")
        req.add_header("Authorization", f"Basic {basic}")

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                self._log_rate_limit(resp.headers)
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            self._log_rate_limit(e.headers)
            if e.code in (401, 403):
                # Stop. No second try. The note at the top says why.
                raise HiBobAuthError(
                    f"HiBob returned {e.code}. Halting immediately — this "
                    f"client never retries an auth failure. Repeated 401/403 "
                    f"from one IP is what trips HiBob's WAF block."
                ) from None
            raise HiBobAPIError(e.code, e.read().decode("utf-8")) from None

    @staticmethod
    def _log_rate_limit(headers):
        """Prints how many requests we have left. HiBob only allows so many in a set time."""
        limit = headers.get("X-RateLimit-Limit")
        remaining = headers.get("X-RateLimit-Remaining")
        if remaining is not None:
            print(f"[hibob] rate limit — limit={limit} remaining={remaining}")

    # ---- endpoints used by this project ----

    def get_employee(self, employee_id: str) -> dict:
        """Gets one person's record."""
        return self._request("GET", f"/people/{employee_id}")

    def list_webhooks(self) -> dict:
        """Lists the webhooks set up in HiBob."""
        return self._request("GET", "/webhooks")
