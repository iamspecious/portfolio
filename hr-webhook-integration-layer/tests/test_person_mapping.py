"""
Tests for person_mapping.py, the table that links one person's IDs together.

A test runs a bit of code and checks the answer is what we expect. If someone breaks it later, the test
fails and tells them.

To run all the tests, from the project folder:
  python -m unittest discover -s tests
"""

import os
import tempfile
import unittest

from receiver import db, person_mapping


class TestPersonMapping(unittest.TestCase):
    """Each test below gets its own empty database."""

    def setUp(self):
        """Runs before each test: makes a new, empty database in a temporary file."""
        fd, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(fd)
        db.init_db(self.db_path)

    def tearDown(self):
        """Runs after each test: deletes that file."""
        os.remove(self.db_path)

    def test_create_and_find_by_each_platform_id(self):
        """Any one of a person's IDs should find them."""
        person_mapping.create_person(
            self.db_path, "person_001",
            ashby_candidate_id="cand_1", hibob_employee_id="emp_1",
            remote_employment_id="rem_1", work_email="jordan@example.test",
        )

        self.assertEqual(
            person_mapping.find_canonical_id(self.db_path, ashby_candidate_id="cand_1"),
            "person_001",
        )
        self.assertEqual(
            person_mapping.find_canonical_id(self.db_path, hibob_employee_id="emp_1"),
            "person_001",
        )
        self.assertEqual(
            person_mapping.find_canonical_id(self.db_path, remote_employment_id="rem_1"),
            "person_001",
        )

    def test_unknown_id_returns_none(self):
        """An ID we've never seen should find nobody. It shouldn't guess."""
        self.assertIsNone(
            person_mapping.find_canonical_id(self.db_path, ashby_candidate_id="nope")
        )

    def test_merge_chain_resolves_to_surviving_record(self):
        """After two rows are merged, the old ID should find the row we kept."""
        person_mapping.create_person(self.db_path, "person_old", ashby_candidate_id="cand_old")
        person_mapping.create_person(self.db_path, "person_new", ashby_candidate_id="cand_new")
        person_mapping.merge(self.db_path, "person_old", "person_new", reason="duplicate application")

        # A lookup by the OLD candidate ID should still resolve — to the
        # surviving record, not the merged-away one.
        self.assertEqual(
            person_mapping.find_canonical_id(self.db_path, ashby_candidate_id="cand_old"),
            "person_new",
        )

    def test_cannot_merge_into_self(self):
        """Merging a row into itself would send every search round in a circle, so it should be refused."""
        person_mapping.create_person(self.db_path, "person_x")
        with self.assertRaises(ValueError):
            person_mapping.merge(self.db_path, "person_x", "person_x", reason="bug")


if __name__ == "__main__":
    unittest.main()
