"""
Tests for the three files that talk to Ashby, HiBob and Remote.

Nothing here goes online. "urlopen" is the part of Python that sends a request. Each test swaps it for a stand-in
that gives back an answer we wrote, and counts how often it was called. So these show that our code handles an
answer the right way. They can't show that the real systems answer like this. That comes from their public docs.

To run all the tests, from the project folder:
  python -m unittest discover -s tests
"""

import io
import json
import types
import unittest
import urllib.error
from unittest import mock

from receiver.platforms.ashby_client import AshbyAPIError, AshbyAuthError, AshbyClient
from receiver.platforms.hibob_client import HiBobAuthError, HiBobClient
from receiver.platforms.remote_client import RemoteAPIError, RemoteClient

# Made-up settings. None of these are real logins.
FAKE_CONFIG = types.SimpleNamespace(
    ashby_api_key="made-up-key",
    hibob_service_user_id="made-up-id",
    hibob_service_user_token="made-up-token",
    remote_base_url="https://remote.invalid",
    remote_client_id="made-up-id",
    remote_client_secret="made-up-secret",
    require_remote_credentials=lambda: None,
)


class FakeAnswer(io.BytesIO):
    """Stands in for a good answer: a message, a status number and some headers."""

    def __init__(self, body):
        super().__init__(json.dumps(body).encode("utf-8"))
        self.status = 200
        self.headers = {}


def refusal(status):
    """Makes the error Python raises when a system answers with a number like 401."""
    return urllib.error.HTTPError("https://made-up.invalid", status, "refused", {}, io.BytesIO(b"{}"))


def pretend_answers(*answers):
    """Swaps in the stand-in. It gives back these answers in order, and raises any that are errors."""
    return mock.patch("urllib.request.urlopen", side_effect=list(answers))


class TestAshbyClient(unittest.TestCase):
    """Ashby can say "200, fine" when the request failed."""

    def test_failure_inside_a_200_is_an_error(self):
        """The trap: status 200, but "success" is false inside."""
        with pretend_answers(FakeAnswer({"success": False, "errors": ["not found"]})):
            with self.assertRaises(AshbyAPIError):
                AshbyClient(FAKE_CONFIG).get_candidate("cand_1")

    def test_real_success_is_returned(self):
        """A proper success should come straight back."""
        answer = {"success": True, "results": {"id": "cand_1"}}
        with pretend_answers(FakeAnswer(answer)):
            self.assertEqual(AshbyClient(FAKE_CONFIG).get_candidate("cand_1"), answer)

    def test_refused_login_is_tried_once(self):
        """For both 401 and 403: stop, and don't send it again."""
        for status in (401, 403):
            with pretend_answers(refusal(status)) as urlopen:
                with self.assertRaises(AshbyAuthError):
                    AshbyClient(FAKE_CONFIG).get_candidate("cand_1")
                self.assertEqual(urlopen.call_count, 1)


class TestHiBobClient(unittest.TestCase):
    """HiBob can block your whole address after too many bad logins."""

    def test_refused_login_is_tried_once(self):
        """For both 401 and 403: stop, and don't send it again."""
        for status in (401, 403):
            with pretend_answers(refusal(status)) as urlopen:
                with self.assertRaises(HiBobAuthError):
                    HiBobClient(FAKE_CONFIG).get_employee("emp_1")
                self.assertEqual(urlopen.call_count, 1)


class TestRemoteClient(unittest.TestCase):
    """With Remote, a 401 usually means our login pass ran out, so one more try is right."""

    def test_expired_pass_is_replaced_once(self):
        """Pass, refused, new pass, answer. That's four requests, and it works in the end."""
        with pretend_answers(
            FakeAnswer({"access_token": "old"}), refusal(401),
            FakeAnswer({"access_token": "new"}), FakeAnswer({"ok": True}),
        ) as urlopen:
            self.assertEqual(RemoteClient(FAKE_CONFIG).get_country_schema("DEU"), {"ok": True})
            self.assertEqual(urlopen.call_count, 4)

    def test_second_refusal_stops(self):
        """If the new pass is refused too, give up. It must not go round forever."""
        with pretend_answers(
            FakeAnswer({"access_token": "old"}), refusal(401),
            FakeAnswer({"access_token": "new"}), refusal(401),
        ) as urlopen:
            with self.assertRaises(RemoteAPIError):
                RemoteClient(FAKE_CONFIG).get_country_schema("DEU")
            self.assertEqual(urlopen.call_count, 4)


if __name__ == "__main__":
    unittest.main()
