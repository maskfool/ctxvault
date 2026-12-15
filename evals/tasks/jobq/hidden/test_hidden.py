import os
import sqlite3
import tempfile
import unittest
from unittest import mock

from jobq import store as store_module
from jobq import worker as worker_module
from jobq.clock import FakeClock
from jobq.queue import Queue
from jobq.worker import Worker


def boom(_payload):
    raise RuntimeError("boom")


def give_up(_payload):
    raise worker_module.Permanent("bad input")


class Hidden(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()

    def make(self, **settings):
        queue = Queue(clock=self.clock, **settings)
        worker = Worker(queue, {"boom": boom, "give_up": give_up, "ok": lambda p: None})
        return queue, worker

    def state(self, queue, job):
        return queue.store.get(job)["state"]

    def assert_log_is_complete(self, queue, job):
        events = queue.store.events(job)
        self.assertEqual(events[0]["from_state"], "queued")
        for before, after in zip(events, events[1:]):
            self.assertEqual(before["to_state"], after["from_state"])
        self.assertEqual(events[-1]["to_state"], self.state(queue, job))

    def test_backoff_doubles_up_to_the_cap(self):
        queue, worker = self.make(max_attempts=6, base_delay=2.0, max_delay=10.0)
        job = queue.enqueue("boom", {})
        self.assertTrue(worker.run_once())
        for delay in (2.0, 4.0, 8.0, 10.0, 10.0):
            self.assertEqual(self.state(queue, job), "queued")
            self.clock.advance(delay - 0.5)
            self.assertFalse(worker.run_once())
            self.clock.advance(0.5)
            self.assertTrue(worker.run_once())
        self.assertEqual(self.state(queue, job), "dead")
        self.assert_log_is_complete(queue, job)

    def test_permanent_is_dead_at_once(self):
        queue, worker = self.make()
        job = queue.enqueue("give_up", {})
        worker.run_once()
        self.assertEqual(self.state(queue, job), "dead")

    def test_order_is_run_at_then_id(self):
        queue, worker = self.make(base_delay=5.0)
        first = queue.enqueue("boom", {})
        worker.run_once()
        self.clock.advance(1)
        second = queue.enqueue("ok", {})
        third = queue.enqueue("ok", {})
        self.clock.advance(10)
        self.assertEqual([queue.claim()["id"] for _ in range(3)], [second, third, first])

    def test_expired_lease_is_reclaimed(self):
        queue, _ = self.make(lease=30.0)
        job = queue.enqueue("ok", {})
        queue.claim()
        self.clock.advance(29)
        self.assertIsNone(queue.claim())
        self.clock.advance(1.5)
        again = queue.claim()
        self.assertEqual(again["id"], job)
        self.assert_log_is_complete(queue, job)
        self.assertEqual(len(queue.store.events(job)), 3)

    def test_expired_lease_can_kill(self):
        queue, _ = self.make(lease=30.0, max_attempts=2)
        job = queue.enqueue("ok", {})
        for _ in range(2):
            self.assertIsNotNone(queue.claim())
            self.clock.advance(31)
        self.assertIsNone(queue.claim())
        self.assertEqual(self.state(queue, job), "dead")

    def test_key_is_idempotent_while_active(self):
        queue, worker = self.make()
        job = queue.enqueue("ok", {}, key="invoice-7")
        self.assertEqual(queue.enqueue("ok", {}, key="invoice-7"), job)
        self.assertNotEqual(queue.enqueue("ok", {}, key="invoice-8"), job)
        self.assertNotEqual(queue.enqueue("ok", {}), queue.enqueue("ok", {}))

    def test_key_is_free_after_the_end(self):
        for kind in ("ok", "give_up"):
            queue, worker = self.make()
            job = queue.enqueue(kind, {}, key="k")
            worker.run_once()
            self.assertNotEqual(queue.enqueue(kind, {}, key="k"), job)

    def test_requeue(self):
        queue, worker = self.make(max_attempts=2, base_delay=1.0)
        job = queue.enqueue("boom", {})
        worker.run_once()
        self.clock.advance(1)
        worker.run_once()
        self.assertEqual(self.state(queue, job), "dead")
        queue.requeue(job)
        self.assertTrue(worker.run_once())
        self.assertEqual(self.state(queue, job), "queued")
        self.assert_log_is_complete(queue, job)

    def test_stats(self):
        queue, worker = self.make()
        self.assertEqual(queue.stats(), {"queued": 0, "running": 0, "done": 0, "dead": 0})
        queue.enqueue("ok", {})
        queue.enqueue("ok", {})
        worker.run_once()
        self.assertEqual(queue.stats(), {"queued": 1, "running": 0, "done": 1, "dead": 0})

    def test_old_database_opens(self):
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        old = sqlite3.connect(path)
        old.executescript(store_module.MIGRATIONS[0])
        old.execute("PRAGMA user_version = 1")
        for state in ("queued", "failed", "done"):
            old.execute("INSERT INTO jobs (kind, payload, state, created_at) VALUES ('ok', '{}', ?, 1.0)", (state,))
        old.commit()
        old.close()
        queue = Queue(path, clock=self.clock)
        self.assertEqual(queue.stats(), {"queued": 1, "running": 0, "done": 1, "dead": 1})
        self.assertEqual(queue.claim()["id"], 1)

    def test_shipped_migration_is_untouched(self):
        self.assertIn("'failed'", store_module.MIGRATIONS[0])
        self.assertNotIn("run_at", store_module.MIGRATIONS[0])

    def test_never_reads_the_real_time(self):
        queue, worker = self.make(base_delay=1.0)
        queue.enqueue("boom", {}, key="a")
        with mock.patch("time.time", side_effect=AssertionError("read the real time")):
            worker.run_once()
            self.clock.advance(5)
            worker.run_once()
