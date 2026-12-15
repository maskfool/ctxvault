"""A task: a small repo, a prompt, hidden tests and a reference solution."""
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

TASKS_DIR = Path(__file__).resolve().parent.parent / "tasks"
NOT_WORK = {".git", "__pycache__"}


@dataclass(frozen=True)
class Task:
    id: str
    folder: Path

    @property
    def prompt(self) -> str:
        return (self.folder / "prompt.md").read_text().strip()


@dataclass(frozen=True)
class Grade:
    passed: int
    total: int

    @property
    def solved(self) -> bool:
        return self.passed == self.total


def load(ids: list[str] | None = None) -> list[Task]:
    found = {p.parent.name: Task(p.parent.name, p.parent) for p in sorted(TASKS_DIR.glob("*/prompt.md"))}
    if unknown := set(ids or ()) - set(found):
        raise SystemExit(f"unknown task: {', '.join(sorted(unknown))} (have: {', '.join(found)})")
    return [found[i] for i in ids] if ids else list(found.values())


def start_workspace(task: Task, workspace: Path) -> None:
    """Lay out the starting code as a git repo with one commit, as a real project would be."""
    replace_tree(task.folder / "repo", workspace)
    (workspace / ".gitignore").write_text("__pycache__/\n")
    identity = ["-c", "user.name=dev", "-c", "user.email=dev@example.com"]
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], [*identity, "commit", "-q", "-m", "Initial"]):
        subprocess.run(["git", *args], cwd=workspace, check=True)


def replace_tree(source: Path, target: Path) -> None:
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__"))


def fingerprint(workspace: Path) -> str:
    """Changes exactly when the files an agent works on change."""
    digest = hashlib.sha256()
    for path in sorted(workspace.rglob("*")):
        if path.is_file() and not NOT_WORK & set(path.relative_to(workspace).parts):
            digest.update(str(path.relative_to(workspace)).encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def grade(task: Task, workspace: Path, timeout: int = 60) -> Grade:
    """Run the hidden tests against a copy, so the agent's folder never contains them."""
    hidden = task.folder / "hidden" / "test_hidden.py"
    total = len(re.findall(r"^    def test_", hidden.read_text(), re.M))
    with tempfile.TemporaryDirectory() as scratch:
        copy = Path(scratch) / "work"
        replace_tree(workspace, copy)
        shutil.copy(hidden, copy / "test_hidden.py")
        try:
            run = subprocess.run([sys.executable, "-m", "unittest", "-v", "test_hidden"],
                                 cwd=copy, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return Grade(0, total)
    return Grade(len(re.findall(r"\.\.\. ok$", run.stderr, re.M)), total)
