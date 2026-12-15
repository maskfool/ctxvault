import unittest

from jobq.clock import FakeClock
from jobq.queue import Queue
from jobq.worker import Worker


class JobqTest(unittest.TestCase):
    def test_runs_a_job(self):
        seen = []
        queue = Queue(clock=FakeClock())
        job = queue.enqueue("greet", {"name": "Asha"})
        worker = Worker(queue, {"greet": lambda p: seen.append(p["name"])})
        self.assertTrue(worker.run_once())
        self.assertFalse(worker.run_once())
        self.assertEqual(seen, ["Asha"])
        self.assertEqual(queue.store.get(job)["state"], "done")
        self.assertEqual([e["to_state"] for e in queue.store.events(job)], ["running", "done"])


if __name__ == "__main__":
    unittest.main()
