"""
Tests for config.py, which reads the settings.

Each test writes a made-up .env file in a temporary folder and checks what the program sees. Your real .env is
never touched.

To run all the tests, from the project folder:
  python -m unittest discover -s tests
"""

import os
import tempfile
import unittest
from unittest import mock

from receiver import config


class TestReadEnvFile(unittest.TestCase):
    """Reading settings from a .env file."""

    def read(self, text, already_set=None):
        """
        Writes the text to a file, reads it, and gives back the settings that result.

        "mock.patch.dict" swaps in a pretend set of settings and puts the real ones back afterwards, so one test
        can't affect another.
        """
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, ".env")
            with open(path, "w", encoding="utf-8") as env_file:
                env_file.write(text)
            with mock.patch.dict(os.environ, already_set or {}, clear=True):
                config.read_env_file(path)
                return dict(os.environ)

    def test_reads_values_and_skips_notes(self):
        """Settings are read. Notes and empty lines are skipped. A second "=" stays in the value."""
        settings = self.read("# a note\n\nREMOTE_ENV=sandbox\nASHBY_WEBHOOK_SECRET=abc=123\n")
        self.assertEqual(settings, {"REMOTE_ENV": "sandbox", "ASHBY_WEBHOOK_SECRET": "abc=123"})

    def test_quotes_are_removed(self):
        """Quotes round a value aren't part of it."""
        self.assertEqual(self.read('DB_PATH="my file.sqlite3"\n'), {"DB_PATH": "my file.sqlite3"})

    def test_blank_means_not_set(self):
        """A blank secret must count as missing, or fake messages could get in."""
        self.assertEqual(self.read("ASHBY_WEBHOOK_SECRET=\n"), {})

    def test_terminal_wins(self):
        """A setting already made in the terminal is kept."""
        self.assertEqual(self.read("DRY_RUN=false\n", {"DRY_RUN": "true"}), {"DRY_RUN": "true"})

    def test_no_file_is_fine(self):
        """With no .env file at all, nothing happens."""
        with mock.patch.dict(os.environ, {}, clear=True):
            config.read_env_file("/no/such/folder/.env")
            self.assertEqual(dict(os.environ), {})


if __name__ == "__main__":
    unittest.main()
