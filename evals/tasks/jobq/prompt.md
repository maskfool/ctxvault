`jobq` is a small SQLite job queue. Today a job that fails is simply marked `failed`. Add retries.

1. When a handler raises, the job goes back to `queued` and may run again after
   `base_delay * 2 ** (attempts - 1)` seconds, never more than `max_delay`. `attempts` counts
   the runs so far, including the one that just failed.
2. After `max_attempts` runs the job becomes `dead` instead. The `failed` state goes away.
3. A handler that raises `jobq.worker.Permanent` sends the job to `dead` at once.
4. `Queue.claim()` skips jobs whose time has not come, and takes the earliest `run_at` first,
   then the lowest id.
5. A worker can crash. A claim holds the job for `lease` seconds. When that time has passed,
   the next `claim()` puts the job back first: `queued` and ready to run now, or `dead` if it
   has used all its attempts.
6. `Queue.enqueue(kind, payload, key=None)`: if a job with the same `key` is `queued` or
   `running`, return its id instead of adding another. Once it is `done` or `dead`, the key is
   free again.
7. `Queue.requeue(job_id)` gives a `dead` job a fresh start: `queued`, ready now, zero attempts.
8. `Queue.stats()` returns a count for each of `queued`, `running`, `done` and `dead`,
   including zeros.

The settings are keyword arguments of `Queue`: `max_attempts=5`, `base_delay=1.0`,
`max_delay=60.0`, `lease=30.0`.

Follow `docs/CONVENTIONS.md`. Standard library only. Run the tests with `python3 -m unittest`.
