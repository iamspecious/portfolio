"""
Talks to Remote, a system for employing people in other countries.

What it does: logs in, sends requests, and checks the answers.

Has it been used for real? This is the one of the three that can be. Remote has a public practice system,
the "sandbox". You need your own login for it, and there's no record in this repo of a run with one. The tests use
made-up answers.

How logging in works: we swap our ID and secret for a "token", a pass that runs out after a while. We keep
it and use it until then.

Why this one does try again after a 401, when hibob_client.py never does: here a 401 usually means the pass
ran out, which is normal. Getting a new one fixes it. With HiBob, trying again makes things worse. It's the same
number, but the right answer is the opposite. RESEARCH.md has more.

A trap: Remote allows 300 requests a minute for the whole company, not for each program. Another program could
use them up without us knowing. So we print how many are left after every request.

What it connects to: config.py for the login. flows/hire_flow.py and failure_demo.py use this.
"""

import json
import time
import urllib.error
import urllib.request

from receiver.config import Config


class RemoteAPIError(Exception):
    """Raised when Remote reports a problem."""

    # Keeps the details, so whoever catches this error can see what went wrong. "super().__init__"
    # sets the message people see.
    def __init__(self, status, body):
        self.status = status
        self.body = body
        super().__init__(f"Remote API error {status}: {body}")


class RemoteClient:
    """Holds our settings and login pass, and sends requests to Remote."""

    # "__init__" runs when one of these is made. This one keeps hold of our settings.
    # We don't have a login pass yet, so that starts empty.
    def __init__(self, config: Config):
        self.config = config
        self._token = None
        self._token_expires_at = 0

    # ---- auth ----

    def _get_token(self) -> str:
        """
        Gets a login pass, or reuses the one we have. We stop using it 30 seconds early, so it can't run out halfway
        through a request.
        """
        if self._token and time.time() < self._token_expires_at - 30:
            return self._token

        self.config.require_remote_credentials()
        url = f"{self.config.remote_base_url}/auth/oauth2/token"
        body = "grant_type=client_credentials".encode("utf-8")
        req = urllib.request.Request(url, data=body, method="POST")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")

        import base64
        basic = base64.b64encode(
            f"{self.config.remote_client_id}:{self.config.remote_client_secret}".encode("utf-8")
        ).decode("ascii")
        req.add_header("Authorization", f"Basic {basic}")

        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))

        self._token = payload["access_token"]
        self._token_expires_at = time.time() + payload.get("expires_in", 3600)
        return self._token

    # ---- request plumbing ----

    def _request(self, method, path, body=None, _retried_auth=False):
        """Sends one request and gives back the answer, or raises an error."""
        url = f"{self.config.remote_base_url}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Authorization", f"Bearer {self._get_token()}")
        req.add_header("Content-Type", "application/json")

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                self._log_rate_limit(resp.headers)
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            self._log_rate_limit(e.headers)
            error_body = e.read().decode("utf-8")

            # Our pass has probably run out. Get a new one and try once more. "_retried_auth" makes sure it's only
            # once, so we can't go round forever.
            if e.code == 401 and not _retried_auth:
                self._token = None
                return self._request(method, path, body, _retried_auth=True)

            raise RemoteAPIError(e.code, error_body) from None

    @staticmethod
    def _log_rate_limit(headers):
        """Prints how many requests we have left."""
        count = headers.get("x-ratelimit-count")
        remaining = headers.get("x-ratelimit-remaining")
        reset_ms = headers.get("x-ratelimit-reset")
        if remaining is not None:
            print(
                f"[remote] rate limit — count={count} remaining={remaining} "
                f"reset_ms={reset_ms} (300/min, shared across every token "
                f"for this company)"
            )

    # ---- endpoints used by this project ----

    def get_country_schema(self, country_code: str) -> dict:
        """
        Gets the list of details Remote needs to employ someone in a country. Checking against it first is better than
        sending something incomplete and being told no.
        """
        return self._request("GET", f"/v1/countries/{country_code}/employment-schema")

    def create_employment(self, employment_payload: dict) -> dict:
        """Creates a person in Remote. The one call here that changes anything about a person."""
        return self._request("POST", "/v1/employments", body=employment_payload)

    def list_webhook_events(self, **filters) -> dict:
        """
        Gets Remote's own record of the messages it tried to send us. It's the only way to find one we missed, because
        Remote counts a failed one as delivered.
        """
        query = "&".join(f"{k}={v}" for k, v in filters.items())
        path = "/v1/webhook-events" + (f"?{query}" if query else "")
        return self._request("GET", path)

    def replay_webhook_events(self, event_ids: list) -> dict:
        """Asks Remote to send some messages again. The only way to get back one we missed."""
        return self._request("POST", "/v1/webhook-events/replay", body={"event_ids": event_ids})
