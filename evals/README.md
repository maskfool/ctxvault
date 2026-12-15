# Handoff eval

**Question:** when one coding agent is cut off and another takes over, what should the first one
leave behind?

CtxVault's answer is a structured note, a few facts and the tail of the transcript, in 4,000
tokens. This folder tests that answer against the alternatives.

**Status:** the harness works; there are no results yet.

## How one experiment goes

1. Claude Code starts a task and is cut off right after its first edit.
2. The folder is frozen. The same session is resumed and told, as a user would,
   *"I have hit my usage limit… Save this to ctxvault"*. It saves through the real MCP server.
3. A second agent (Claude Code or Codex) gets the frozen folder, the original task, and one of:

| Arm | What the second agent is given |
|---|---|
| `repo_only` | nothing but the files (`git diff` still shows the changes) |
| `raw_trace` | everything the first agent said, did and saw |
| `note_only` | the structured note |
| `ctxvault` | note + facts + transcript tail, packed into the token budget |

4. Hidden tests grade the result. We also count tool calls, calls before the first change (the
   rediscovery a handoff should save), input tokens and seconds.

All four arms come from the same interrupted run and the same save, so only the handoff differs.

## Run it

Needs Python 3.10+, the `claude` and `codex` commands signed in, and a built CtxVault
(`npm install && npm run build` in the repo root). From this folder:

```bash
python3 -m unittest                # test the harness with fake agents; free
python3 -m handoff_eval check      # every task fails as given and passes with its solution; free
python3 -m handoff_eval run --name pilot --tasks ledger          # show the plan; free
python3 -m handoff_eval run --name pilot --tasks ledger --yes    # run it; uses your plan or credit
python3 -m handoff_eval report --name pilot
```

If a run stops half way (a usage limit, say), give the same command again: finished runs are kept
and failed ones are repeated. Everything is written to `runs/<name>/`, which git ignores.

## Read the results carefully

- **Too few tasks.** There are three. The report says "pilot only" below ten.
- **Our own tasks.** They are small, were written for this eval, and are easier than real
  repositories. The larger SWE-bench tasks need Docker images.
- **The transcript in `ctxvault` is attached by the harness**, not by the agent, for whom it is
  optional. `handoff.json` records whether the agent attached one itself.
- **Never compare Claude's counts with Codex's.** They count calls and tokens differently. Compare
  arms within one second agent.
- **Changes are noticed after each call.** When an agent makes several calls in one turn, a change
  may be credited to a neighbouring call.
- Agents run with your user account. Claude may run `python3` without asking; Codex uses its own
  sandbox. A run that looks for the hidden tests is thrown out.
- The first agent's sessions stay in Claude Code's history, because the save has to resume them.

## Files

| File | Job |
|---|---|
| `handoff_eval/tasks.py` | load a task, lay out its folder, grade it |
| `handoff_eval/agents.py` | run `claude` or `codex` and turn the output into one list of steps |
| `handoff_eval/vault.py` | save through the real CtxVault, make variants, export packets |
| `handoff_eval/arms.py` | build the four handoffs and the second agent's prompt |
| `handoff_eval/runner.py` | the experiment, with resume |
| `handoff_eval/report.py` | records to a table |
| `tasks/<id>/` | `prompt.md`, `repo/` (the start), `hidden/` (tests), `solution/` |

The design follows *Handoff Debt* ([paper](https://arxiv.org/abs/2606.02875),
[code](https://github.com/anjilab/agent-handoff-debt)), which compared the files alone, a raw trace,
free-form notes and structured notes. The new part is the combined, budgeted packet, and handing
over between two different products.
