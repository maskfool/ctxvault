"""Records -> a markdown table."""
from statistics import median

from .arms import ARMS

METRICS = {
    "calls": "Tool calls",
    "calls_before_first_change": "Calls before first change",
    "input_tokens": "Input tokens",
    "seconds": "Seconds",
}
ENOUGH_TASKS = 10


def render(records: list[dict]) -> str:
    """Compare every arm with `repo_only`, on the same interrupted work, one successor at a time."""
    latest = {(r["task"], r["rep"], r["successor"], r["arm"]): r for r in records}.values()
    failed = [r for r in latest if r["error"]]
    trivial = [r for r in latest if not r["error"] and r["already_solved"]]
    usable = [r for r in latest if not r["error"] and not r["already_solved"]]
    lines = []
    for successor in sorted({r["successor"] for r in usable}):
        rows = [r for r in usable if r["successor"] == successor]
        lines += [f"## Second agent: {successor}", "",
                  "| Arm | Solved | " + " | ".join(METRICS.values()) + " |",
                  "|---|---|" + "---|" * len(METRICS)]
        baseline = {(r["task"], r["rep"]): r for r in rows if r["arm"] == "repo_only"}
        for arm in ARMS:
            if mine := [r for r in rows if r["arm"] == arm]:
                cells = [f"{sum(r['solved'] for r in mine)}/{len(mine)}"]
                cells += [cell(mine, baseline, metric) for metric in METRICS]
                lines.append(f"| `{arm}` | " + " | ".join(cells) + " |")
        lines.append("")
    tasks = len({r["task"] for r in usable})
    lines.append(f"Medians over {tasks} task(s). Percentages are the median change against `repo_only` on the "
                 "same interrupted work.")
    if tasks < ENOUGH_TASKS:
        lines.append(f"**Pilot only:** fewer than {ENOUGH_TASKS} tasks, so differences here may be chance.")
    if capped := sum(r["hit_call_limit"] for r in usable):
        lines.append(f"{capped} run(s) hit the call limit. Their tokens are unknown and not in the medians.")
    if trivial:
        lines.append(f"Left out: {len(trivial)} run(s) whose task was already solved at the checkpoint.")
    if failed:
        lines.append(f"Left out: {len(failed)} run(s) that ended in an error.")
    return "\n".join(lines)


def cell(rows: list[dict], baseline: dict, metric: str) -> str:
    rows = [r for r in rows if r[metric] is not None]
    if not rows:
        return "unknown"
    value = f"{median(r[metric] for r in rows):,.0f}"
    changes = [r[metric] / base[metric] - 1 for r in rows
               if (base := baseline.get((r["task"], r["rep"]))) and base is not r and base[metric]]
    return f"{value} ({median(changes):+.0%})" if changes else value
