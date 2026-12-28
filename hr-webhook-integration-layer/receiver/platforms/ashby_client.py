"""
Talks to Ashby, a system for managing job applications.

What it does: sends requests to Ashby and checks the answers.

Why it exists: Ashby has a trap. It can say "200, all fine" when the request failed, with the bad news
tucked inside the message as "success": false. This file checks for that every time, so nothing else
has to remember to.

Has it been used for real? No. Ashby has no practice system to test on, so this is written from its
public docs. Only the tests call it, with made-up answers.

What it connects to: config.py for the key.
"""

import base64
import json
import urllib.error
import urllib.request

from receiver.config import Config


class AshbyAPIError(Exception):
    """Raised when Ashby says no, in either of its two ways."""

    # Keeps the details, so whoever catches this error can see what went wrong. "super().__init__"
    # sets the message people see.
    def __init__(self, status, errors):
        self.status = status
        self.errors = errors
        super().__init__(f"Ashby API error (http {status}): {errors}")


class AshbyAuthError(Exception):
    """
    Raised when our key isn't accepted (401 or 403). Don't try again with the same key: it won't start
    working, and repeated tries can get you blocked. See hibob_client.py.
    """


class AshbyClient:
    """Holds our settings and sends requests to Ashby."""

    # "__init__" runs when one of these is made. This one keeps hold of our settings.
    def __init__(self, config: Config):
        self.config = config

    def _request(self, path: str, body: dict) -> dict:
        """Sends one request and gives back the answer, or raises an error."""
        if not self.config.ashby_api_key:
            raise RuntimeError("ASHBY_API_KEY is not set — see .env.example.")

        url = f"https://api.ashbyhq.com{path}"
        data = json.dumps(body or {}).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        req.add_header("Content-Type", "application/json")

        # Ashby wants the key as a username, with an empty password after the colon.
        basic = base64.b64encode(f"{self.config.ashby_api_key}:".encode("utf-8")).decode("ascii")
        req.add_header("Authorization", f"Basic {basic}")

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                status = resp.status
                raw = resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            # Our key was refused. Stop here.
            if e.code in (401, 403):
                raise AshbyAuthError(
                    f"Ashby returned {e.code} — halting, not retrying. "
                    f"An auth error means the key is wrong or scoped wrong; "
                    f"retrying sends the same bad credential again."
                ) from None
            status = e.code
            raw = e.read().decode("utf-8")

        parsed = json.loads(raw) if raw else {}

        # The important check. Even a 200 can be a failure, so look inside as well.
        if status >= 400 or parsed.get("success") is False:
            raise AshbyAPIError(status, parsed.get("errors", parsed))

        return parsed

    # ---- endpoints used by this project ----

    def get_application(self, application_id: str) -> dict:
        """Gets one job application."""
        return self._request("/application.info", {"applicationId": application_id})

    def get_candidate(self, candidate_id: str) -> dict:
        """Gets one person who applied."""
        return self._request("/candidate.info", {"id": candidate_id})

    def list_webhooks(self) -> dict:
        """Lists the webhooks set up in Ashby."""
        return self._request("/webhook.list", {})
