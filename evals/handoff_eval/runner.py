"""The experiment: interrupt one agent, then let others finish under each arm."""
import json
import random
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from . import arms, vault
from .agents import AGENTS, Claude, Run, launch, version
from .tasks import Task, grade, replace_tree, start_workspace

RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"


def after_first_edit(run: Run) -> bool:
    return bool(run.calls) and run.calls[-1].changed_files


def after_first_test(run: Run) -> bool:
    """The first test run that follows an edit."""
    last = run.calls[-1] if run.calls else None
    return bool(last) and any(s.changed_files for s in run.calls) and (
        "unittest" in last.detail or "pytest" in last.detail) and not last.changed_files


CHECKPOINTS = {"first_edit": after_first_edit, "first_test": after_first_test}


@dataclass(frozen=True)
class Config:
    name: str
    tasks: list[str]
    predecessor: str  # "claude" or "claude:<model>"
    successors: list[str]  # "<agent>" or "<agent>:<model>"
    arms: list[str]
    checkpoint: str
    reps: int
    budget: int  # tokens in a CtxVault packet
    max_calls: int  # a takeover is cut off here, and graded as it stands
    seed: int = 0

    @property
    def folder(self) -> Path:
        return RUNS_DIR / self.name


def read_records(folder: Path) -> list[dict]:
    path = folder / "records.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def key(record: dict) -> tuple:
    return record["task"], record["rep"], record["successor"], record["arm"]


def execute(config: Config, tasks: list[Task], say=print) -> None:
    """Run whatever is still missing. Failed runs are recorded and tried again next time."""
    vault.require_build()
    config.folder.mkdir(parents=True, exist_ok=True)
    settings, saved = json.dumps(asdict(config), indent=2), config.folder / "config.json"
    if saved.exists() and saved.read_text() != settings:
        raise SystemExit(f"{saved} has other settings. Choose a new --name, so results never mix.")
    saved.write_text(settings)

    done = {key(r) for r in read_records(config.folder) if not r["error"]}
    for task in tasks:
        for rep in range(config.reps):
            todo = [(s, a) for s in config.successors for a in config.arms if (task.id, rep, s, a) not in done]
            random.Random(f"{config.seed}-{task.id}-{rep}").shuffle(todo)
            if not todo:
                continue
            folder = config.folder / f"{task.id}-{rep}"
            # One path for everyone: a trace or note that names a file must stay true.
            workspace = Path(tempfile.gettempdir()).resolve() / "handoff-eval" / config.name / task.id
            try:
                handoff = first_agent(config, task, folder, workspace, say)
            except RuntimeError as problem:
                say(f"  skipped: {problem}")
                continue
            for successor, arm in todo:
                record = second_agent(config, task, rep, successor, arm, handoff, folder, workspace)
                with open(config.folder / "records.jsonl", "a") as out:
                    out.write(json.dumps(record) + "\n")
                say(f"  {successor:<16} {arm:<10} " + (f"ERROR {record['error'][:80]}" if record["error"] else
                    f"{record['passed']}/{record['total']} tests  {record['calls']} calls  {record['seconds']:.0f}s"))


def first_agent(config: Config, task: Task, folder: Path, workspace: Path, say) -> dict:
    """Start the task, cut it off at the checkpoint, save, and prepare every arm. Runs once."""
    prepared = folder / "handoff.json"
    if prepared.exists():
        return json.loads(prepared.read_text())

    say(f"{task.id}: first agent ({config.predecessor})")
    name, _, model = config.predecessor.partition(":")
    if name != "claude":
        raise SystemExit("the first agent must be claude: only its sessions can be resumed for the save")
    start_workspace(task, workspace)
    agent = Claude()
    run = launch(agent, agent.command(model), task.prompt, workspace, folder / "first.jsonl",
                 stop=CHECKPOINTS[config.checkpoint])
    if run.error or not run.stopped:
        raise RuntimeError(run.error or f"finished without reaching {config.checkpoint}")

    replace_tree(workspace, folder / "checkpoint")
    home = folder / "vault"
    saving = vault.save(home, task.id, run.session_id, model, workspace, folder / "save.jsonl")
    if saving.error:
        raise RuntimeError(f"save failed: {saving.error}")
    _, own_transcript = vault.split_file(vault.handoff_files(home)[-1])
    trace = arms.render_trace(run)
    reached = grade(task, folder / "checkpoint")
    result = {
        "arms": arms.build(home, task.id, trace, config.budget, folder / "variants"),
        "model": run.model,
        "calls": len(run.calls),
        "already_solved": reached.solved,
        "passed": reached.passed,
        "facts": len(list(home.glob("knowledge/*/*.md"))),
        "agent_attached_transcript": bool(own_transcript),
        "save_output_tokens": saving.output_tokens,
        "save_cost_usd": saving.cost_usd,
    }
    prepared.write_text(json.dumps(result, indent=2))
    say(f"  cut off after {result['calls']} calls, {reached.passed}/{reached.total} hidden tests passing, "
        f"{result['facts']} facts saved")
    return result


def second_agent(config: Config, task: Task, rep: int, successor: str, arm: str, handoff: dict,
                 folder: Path, workspace: Path) -> dict:
    replace_tree(folder / "checkpoint", workspace)
    name, _, model = successor.partition(":")
    agent = AGENTS[name]()
    text = handoff["arms"][arm]
    run = launch(agent, agent.command(model), arms.prompt(task.prompt, text), workspace,
                 folder / f"{successor.replace(':', '-')}-{arm}.jsonl",
                 stop=lambda so_far: len(so_far.calls) >= config.max_calls)
    if any("test_hidden" in s.detail or str(RUNS_DIR.parent) in s.detail for s in run.calls):
        run.error = "looked for the hidden tests"
    result = grade(task, workspace)
    return {
        "task": task.id, "rep": rep, "successor": successor, "arm": arm,
        "model": run.model or model or "CLI default", "version": version(name),
        "checkpoint": config.checkpoint, "already_solved": handoff["already_solved"],
        "solved": result.solved, "passed": result.passed, "total": result.total,
        "calls": len(run.calls), "hit_call_limit": run.stopped,
        "calls_before_first_change": run.calls_before_first_change,
        "input_tokens": run.input_tokens, "output_tokens": run.output_tokens, "cost_usd": run.cost_usd,
        "seconds": run.seconds, "handoff_chars": len(text), "error": run.error,
    }
