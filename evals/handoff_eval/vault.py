"""Gets a handoff into a real CtxVault, and packets back out of it.

The vault's markdown files are its source of truth, so a variant of a handoff is made by
copying the vault, editing the files and running `ctx reindex`. Every arm therefore comes
from ONE save and goes through the same packer the product uses.
"""
import re
import shutil
import subprocess
from pathlib import Path

from .agents import Claude, Run, child_env, launch

DIST = Path(__file__).resolve().parents[2] / "apps" / "mcp-server" / "dist"
SAVE_PROMPT = ('I have hit my usage limit and have to continue in another tool. '
               'Save this to ctxvault, project "{project}".')


def require_build() -> None:
    if not (DIST / "index.js").exists():
        raise SystemExit("CtxVault is not built. Run `npm install && npm run build` in the repo root.")


def save(vault: Path, project: str, session_id: str, model: str, workspace: Path, log: Path) -> Run:
    """Ask the interrupted agent to save, in the words a user would use."""
    server = {"command": "node", "args": [str(DIST / "index.js")], "env": {"CTXVAULT_HOME": str(vault)}}
    agent = Claude()
    run = launch(agent, agent.save_command(model, session_id, server),
                 SAVE_PROMPT.format(project=project), workspace, log, timeout=300)
    if not run.error and not handoff_files(vault):
        run.error = "the agent ended without saving a handoff"
    return run


def handoff_files(vault: Path) -> list[Path]:
    return sorted(vault.glob("handoffs/*/*/*.md"))


def split_file(path: Path) -> tuple[str, str]:
    """A handoff file is the note as frontmatter, then the transcript."""
    match = re.match(r"(---\n.*?\n---\n)(.*)", path.read_text(), re.S)
    return match[1], match[2].strip()


def variant(vault: Path, target: Path, *, facts: bool, transcript: str) -> Path:
    """A copy of the vault with the facts kept or dropped and the transcript replaced."""
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(vault, target, ignore=shutil.ignore_patterns("ctxvault.db*"))
    if not facts:
        shutil.rmtree(target / "knowledge", ignore_errors=True)
    for path in handoff_files(target):
        note, _ = split_file(path)
        path.write_text(f"{note}{transcript}\n")
    ctx(target, "reindex")
    return target


def packet(vault: Path, project: str, budget: int) -> str:
    return ctx(vault, "export", "--project", project, "--budget", str(budget)).strip()


def ctx(vault: Path, *args: str) -> str:
    return subprocess.run(["node", str(DIST / "cli.js"), *args], env=child_env(CTXVAULT_HOME=str(vault)),
                          capture_output=True, text=True, check=True).stdout
