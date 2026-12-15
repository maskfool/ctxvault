"""Runs jobs, one at a time."""
import json

from .queue import Queue


class Worker:
    def __init__(self, queue: Queue, handlers: dict):
        self.queue = queue
        self.handlers = handlers

    def run_once(self) -> bool:
        """Run one job. False when there was nothing to do."""
        job = self.queue.claim()
        if job is None:
            return False
        try:
            self.handlers[job["kind"]](json.loads(job["payload"]))
        except Exception as error:
            self.queue.store.transition(job["id"], "failed", repr(error))
        else:
            self.queue.store.transition(job["id"], "done")
        return True
