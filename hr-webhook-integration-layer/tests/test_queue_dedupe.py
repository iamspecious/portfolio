"""
Tests for queue.py, the waiting list that spots repeated messages.

A test runs a bit of code and checks the answer is what we expect.

To run all the tests, from the project folder:
  python -m unittest discover -s tests
"""

import os
import tempfile
import threading
import unittest

from receiver import db, queue
from receiver.simulators import ashby_payloads


class TestQueueDedupe(unittest.TestCase):
    """Each test below gets its own empty database."""

    def setUp(self):
        """Runs before each test: makes a new, empty database in a temporary file."""
        fd, self.db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(fd)
        db.init_db(self.db_path)

    def tearDown(self):
        """Runs after each test: deletes that file."""
        os.remove(self.db_path)

    def test_exact_redelivery_is_a_duplicate(self):
        """The same message sent twice should only count once."""
        result_1 = queue.enqueue(self.db_path, "evt_1", "hibob", "employee.hired", "{}")
        result_2 = queue.enqueue(self.db_path, "evt_1", "hibob", "employee.hired", "{}")

        self.assertEqual(result_1, "queued")
        self.assertEqual(result_2, "duplicate")

    def test_ashby_fan_out_collapses_to_one_run(self):
        """
        The case this project was built for. One hire sends three messages. Only the first should be dealt with. The
        other two should be stored, and skipped.
        """
        events = ashby_payloads.candidate_hire_fan_out()
        results = []
        for event in events:
            event_id = ashby_payloads.extract_event_id(event)
            fan_out_key = ashby_payloads.extract_fan_out_key(event)
            result = queue.enqueue(
                self.db_path, event_id, "ashby", event["action"], "{}", fan_out_key=fan_out_key
            )
            results.append(result)

        self.assertEqual(results[0], "queued")
        self.assertEqual(results[1], "fan_out_skip")
        self.assertEqual(results[2], "fan_out_skip")

        # All three should still be stored. Skipping one isn't the same as losing it.
        with db.cursor(self.db_path) as cur:
            cur.execute("SELECT COUNT(*) as n FROM webhook_events")
            self.assertEqual(cur.fetchone()["n"], 3)

        # Only one should be waiting to be dealt with.
        with db.cursor(self.db_path) as cur:
            cur.execute("SELECT COUNT(*) as n FROM webhook_events WHERE status = 'queued'")
            self.assertEqual(cur.fetchone()["n"], 1)

    def _receive(self, event):
        """Puts one Ashby message in the queue the way app.py does, and gives back what happened."""
        return queue.enqueue(
            self.db_path, ashby_payloads.extract_event_id(event), "ashby", event["action"], "{}",
            fan_out_key=ashby_payloads.extract_fan_out_key(event),
        )

    def test_earlier_message_does_not_hide_the_hire(self):
        """
        Someone moves to the interview stage, and is hired weeks later. The hire must still be dealt with, and
        only once. This went wrong at first: the interview message made us skip the hire.
        """
        interview = ashby_payloads.interview_stage_change()
        self.assertEqual(self._receive(interview), "queued")
        queue.mark_processed(self.db_path, ashby_payloads.extract_event_id(interview))

        results = [self._receive(event) for event in ashby_payloads.candidate_hire_fan_out()]
        self.assertEqual(results, ["queued", "fan_out_skip", "fan_out_skip"])

    def test_hire_messages_can_arrive_in_any_order(self):
        """Messages don't always arrive in the order they were sent. One hire should still count once."""
        self._receive(ashby_payloads.interview_stage_change())
        results = [self._receive(event) for event in reversed(ashby_payloads.candidate_hire_fan_out())]
        self.assertEqual(results, ["queued", "fan_out_skip", "fan_out_skip"])

    def test_hire_messages_at_the_same_moment_count_once(self):
        """
        One hire's three messages land at the same moment. Only one should be dealt with.

        A "thread" lets the computer do several things at once, so each message gets its own. The "barrier" is
        a starting line: nobody goes until all three are ready. The bug this guards against only shows up some
        of the time, so we try 50 different hires.
        """
        for number in range(50):
            events = ashby_payloads.candidate_hire_fan_out(application_id=f"app_{number}")
            starting_line = threading.Barrier(len(events))
            results = []

            # Waits on the starting line, then puts its message in the queue.
            def receive_with_the_others(event):
                starting_line.wait()
                results.append(self._receive(event))

            threads = [threading.Thread(target=receive_with_the_others, args=(event,)) for event in events]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

            self.assertEqual(sorted(results), ["fan_out_skip", "fan_out_skip", "queued"])

    def test_different_fan_out_keys_both_queue(self):
        """Two different people hired should both be dealt with."""
        r1 = queue.enqueue(self.db_path, "evt_a", "ashby", "candidateHire", "{}", fan_out_key="app_1")
        r2 = queue.enqueue(self.db_path, "evt_b", "ashby", "candidateHire", "{}", fan_out_key="app_2")
        self.assertEqual(r1, "queued")
        self.assertEqual(r2, "queued")

    def test_next_queued_gives_waiting_messages_only(self):
        """It hands over a message that's waiting, and nothing once that one is marked as done."""
        queue.enqueue(self.db_path, "evt_1", "hibob", "employee.hired", "{}")
        self.assertEqual(queue.next_queued(self.db_path)["event_id"], "evt_1")

        queue.mark_processed(self.db_path, "evt_1")
        self.assertIsNone(queue.next_queued(self.db_path))


if __name__ == "__main__":
    unittest.main()
