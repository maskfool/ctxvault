"""The four things a second agent can be given. Only the handoff text differs between them."""
from pathlib import Path

from . import vault as vaults
from .agents import Run

ARMS = ("repo_only", "raw_trace", "note_only", "ctxvault")
RESULT_LIMIT = 4000  # characters kept of any one tool result in the trace

PROMPT = """{task}

---
Another agent started this task in this folder and was cut off part way. Its changes so far are
in the files. {handoff}

Finish the task. Work on your own: nobody can answer questions."""


def render_trace(run: Run) -> str:
    """Everything the first agent said, did and saw."""
    parts = []
    for step in run.steps:
        if step.kind == "text":
            parts.append(f"### assistant\n{step.text}")
            continue
        result = step.result
        if len(result) > RESULT_LIMIT:
            result = f"{result[:RESULT_LIMIT]}\n[{len(result) - RESULT_LIMIT} more characters]"
        parts.append(f"### tool: {step.text}\n{step.detail}\n--- result\n{result}")
    return "\n\n".join(parts)


def build(vault: Path, project: str, trace: str, budget: int, scratch: Path) -> dict[str, str]:
    """The handoff text of every arm.

    `ctxvault` is the full design: note, facts and the tail of the transcript, inside the token
    budget. An agent may or may not attach a transcript when it saves, so we always attach the
    trace ourselves: the arm tests the design, not the agent's memory.
    """
    note = vaults.variant(vault, scratch / "note_only", facts=False, transcript="")
    full = vaults.variant(vault, scratch / "ctxvault", facts=True, transcript=trace)
    return {
        "repo_only": "",
        "raw_trace": trace,
        "note_only": vaults.packet(note, project, budget),
        "ctxvault": vaults.packet(full, project, budget),
    }


def prompt(task_prompt: str, handoff: str) -> str:
    left = f"It left this behind:\n\n<handoff>\n{handoff}\n</handoff>" if handoff else "It left no notes."
    return PROMPT.format(task=task_prompt, handoff=left)
