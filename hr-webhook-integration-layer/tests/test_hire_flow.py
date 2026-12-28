"""
Tests for hire_flow.py, the steps that set a new person up in Remote.

Nothing here goes online. A pretend Remote stands in for the real one. It keeps a list of the people it was asked to
create, so we can count them. These show our steps are right. They can't show that the real Remote accepts the
details, because that needs a login.

To run all the tests, from the project folder:
  python -m unittest discover -s tests
"""

import os
import tempfile
import types
import unittest
from unittest import mock

from receiver import db
from receiver.flows import hire_flow

# A made-up person, and a made-up list of what Remote needs to know.
PERSON = {"country_code": "DEU", "full_name": "Jordan Ellery"}
SCHEMA = {"required": ["full_name"], "properties": {"full_name": {"type": "string"}}}


class PretendRemote:
    """Answers like Remote would, and remembers who it was asked to create."""

    def __init__(self):
        self.created = []

    def get_country_schema(self, country_code):
        """Gives back the made-up list, whatever the country."""
        return SCHEMA

    def create_employment(self, person):
        """Remembers the person and gives back a made-up ID."""
        self.created.append(person)
        return {"id": "made-up-employment"}


class TestHireFlow(unittest.TestCase):
    """Each test gets its own empty database and its own pretend Remote."""

    def setUp(self):
        """Runs before each test."""
        fd, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(fd)
        db.init_db(self.db_path)
        self.remote = PretendRemote()

        # Swap the real Remote for the pretend one, and swap it back when the test ends.
        swap = mock.patch.object(hire_flow, "RemoteClient", return_value=self.remote)
        swap.start()
        self.addCleanup(swap.stop)

    def tearDown(self):
        """Runs after each test: deletes the database."""
        os.remove(self.db_path)

    def run_flow(self, person=PERSON, dry_run=False):
        """Runs the steps for one person."""
        config = types.SimpleNamespace(
            db_path=self.db_path, dry_run=dry_run, remote_base_url="https://remote.invalid"
        )
        return hire_flow.run_hire_flow(config, "evt_1", person)

    def test_dry_run_creates_nobody(self):
        """A dry run shows what it would send, and sends nothing."""
        self.assertEqual(self.run_flow(dry_run=True)["status"], "dry_run")
        self.assertEqual(self.remote.created, [])

    def test_same_hire_twice_creates_one_person(self):
        """The second time, it should see it's already done."""
        self.assertEqual(self.run_flow()["status"], "created")
        self.assertEqual(self.run_flow()["status"], "already_done")
        self.assertEqual(self.remote.created, [PERSON])

    def test_missing_detail_stops_it(self):
        """If something Remote needs is missing, stop before creating anyone."""
        with self.assertRaises(hire_flow.SchemaValidationError):
            self.run_flow({"country_code": "DEU"})
        self.assertEqual(self.remote.created, [])


if __name__ == "__main__":
    unittest.main()
