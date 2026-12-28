"""
Tests for signatures.py, which checks that a message really came from who it says.

A test runs a bit of code and checks the answer is what we expect. For each system we check three things: a
good signature is accepted, a changed message is refused, and a missing or odd-looking signature is an error.
To do that, each test signs a message itself, the way the system would. The secrets in here are made up.

To run all the tests, from the project folder:
  python -m unittest discover -s tests
"""

import base64
import hashlib
import hmac
import unittest

from receiver import signatures


class TestRemoteSignature(unittest.TestCase):
    """Remote signs the message together with the time."""

    def test_valid_signature_accepted(self):
        """A properly signed message should be accepted."""
        secret = "remote_test_secret"
        body = b'{"id":"evt_1","type":"employment.created"}'
        timestamp = "1719900000"
        signed = body + b":" + timestamp.encode("utf-8")
        sig = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()

        self.assertTrue(signatures.verify_remote(body, timestamp, sig, secret))

    def test_tampered_body_rejected(self):
        """Sign one message, then send a different one. It should be refused."""
        secret = "remote_test_secret"
        body = b'{"id":"evt_1"}'
        timestamp = "1719900000"
        signed = body + b":" + timestamp.encode("utf-8")
        sig = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()

        tampered_body = b'{"id":"evt_2"}'
        self.assertFalse(signatures.verify_remote(tampered_body, timestamp, sig, secret))

    def test_missing_headers_raise(self):
        """With no time or no signature, we can't check it at all, so that's an error."""
        with self.assertRaises(signatures.SignatureError):
            signatures.verify_remote(b"{}", None, "abc", "secret")
        with self.assertRaises(signatures.SignatureError):
            signatures.verify_remote(b"{}", "123", None, "secret")


class TestAshbySignature(unittest.TestCase):
    """Ashby puts "sha256=" in front of its signature."""

    def test_valid_signature_accepted(self):
        """A properly signed message should be accepted."""
        secret = "ashby_test_secret"
        body = b'{"action":"candidateHire"}'
        digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        header = f"sha256={digest}"

        self.assertTrue(signatures.verify_ashby(body, header, secret))

    def test_wrong_prefix_raises(self):
        """A signature that starts with anything else isn't one we know how to check."""
        with self.assertRaises(signatures.SignatureError):
            signatures.verify_ashby(b"{}", "sha1=deadbeef", "secret")

    def test_tampered_body_rejected(self):
        """Sign one message, then send a different one. It should be refused."""
        secret = "ashby_test_secret"
        body = b'{"action":"candidateHire"}'
        digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        header = f"sha256={digest}"

        self.assertFalse(signatures.verify_ashby(b'{"action":"tampered"}', header, secret))


class TestHiBobSignature(unittest.TestCase):
    """HiBob uses a longer sum and writes it a different way."""

    def test_valid_signature_accepted(self):
        """A properly signed message should be accepted."""
        secret = "hibob_test_secret"
        body = b'{"type":"employee.hired"}'
        digest = hmac.new(secret.encode(), body, hashlib.sha512).digest()
        header = base64.b64encode(digest).decode("ascii")

        self.assertTrue(signatures.verify_hibob(body, header, secret))

    def test_tampered_body_rejected(self):
        """Sign one message, then send a different one. It should be refused."""
        secret = "hibob_test_secret"
        body = b'{"type":"employee.hired"}'
        digest = hmac.new(secret.encode(), body, hashlib.sha512).digest()
        header = base64.b64encode(digest).decode("ascii")

        self.assertFalse(signatures.verify_hibob(b'{"type":"tampered"}', header, secret))

    def test_missing_header_raises(self):
        """With no signature, we can't check it at all, so that's an error."""
        with self.assertRaises(signatures.SignatureError):
            signatures.verify_hibob(b"{}", "", "secret")


class TestNoSecret(unittest.TestCase):
    """If we have no secret, nothing can be checked, so nothing gets in."""

    def test_missing_or_blank_secret_is_refused(self):
        """
        Each message here is signed with a blank secret, which anyone could do. These used to be accepted. A
        secret that was never set (None) used to crash.
        """
        body = b"{}"
        remote = hmac.new(b"", body + b":123", hashlib.sha256).hexdigest()
        ashby = "sha256=" + hmac.new(b"", body, hashlib.sha256).hexdigest()
        hibob = base64.b64encode(hmac.new(b"", body, hashlib.sha512).digest()).decode()

        for secret in (None, ""):
            with self.assertRaises(signatures.MissingSecretError):
                signatures.verify_remote(body, "123", remote, secret)
            with self.assertRaises(signatures.MissingSecretError):
                signatures.verify_ashby(body, ashby, secret)
            with self.assertRaises(signatures.MissingSecretError):
                signatures.verify_hibob(body, hibob, secret)


if __name__ == "__main__":
    unittest.main()
