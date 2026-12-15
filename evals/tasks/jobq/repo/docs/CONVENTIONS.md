# Conventions

- **Time comes from the injected clock.** Nothing but `SystemClock` may read the real time.
- **Every state change goes through `Store.transition`.** It checks the move is legal and
  writes one row to `events`. Support relies on that log, so no state change may skip it.
- **Schema changes are appended to `MIGRATIONS`.** Entries already in the list have shipped
  and are never edited: queues created by older versions must open and keep their jobs.
- A job left in a state that no longer exists must be moved by the migration to the closest
  state that does. A `failed` job was never going to run again.
