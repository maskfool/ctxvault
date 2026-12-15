"""Runs a coding agent CLI and reduces its output to one common list of steps."""
import functools
import json
import os
import signal
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterator

from .tasks import fingerprint


@dataclass
class Step:
    """Something the agent said, or a tool call together with its result."""
    kind: str  # "text" or "call"
    text: str  # what it said, or the tool's name
    detail: str = ""  # the tool's input
    result: str = ""
    changed_files: bool = False


@dataclass
class Run:
    steps: list[Step] = field(default_factory=list)
    session_id: str | None = None
    model: str | None = None
    # What the model read (cached or not) and wrote. Unknown when we cut the run off.
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    seconds: float = 0.0
    stopped: bool = False  # we cut it off on purpose
    finished: bool = False  # the agent itself reported a normal end
    error: str | None = None

    @property
    def calls(self) -> list[Step]:
        return [s for s in self.steps if s.kind == "call"]

    @property
    def calls_before_first_change(self) -> int:
        """Looking around before doing anything: the cost a handoff should remove."""
        return next((i for i, s in enumerate(self.calls) if s.changed_files), len(self.calls))


class Claude:
    """Claude Code. `-p` runs it without a terminal; no personal settings are loaded."""
    name = "claude"
    BASE = ["claude", "-p", "--output-format", "stream-json", "--verbose", "--setting-sources", "",
            "--strict-mcp-config", "--disable-slash-commands", "--permission-prompts", "none"]

    def __init__(self) -> None:
        self.open_calls: dict[str, Step] = {}

    def command(self, model: str) -> list[str]:
        # No --max-budget-usd: it tells the model how much is left, which changes how it works.
        return [*self.BASE, *(["--model", model] if model else []), "--permission-mode", "acceptEdits",
                "--tools", "Bash,Read,Edit,Write", "--allowedTools", "Bash(python3 *)"]

    def save_command(self, model: str, session_id: str, server: dict) -> list[str]:
        """Continue an interrupted session with nothing available but CtxVault's save tool."""
        return [*self.BASE, *(["--model", model] if model else []), "--resume", session_id, "--tools", "",
                "--mcp-config", json.dumps({"mcpServers": {"ctxvault": server}}),
                "--allowedTools", "mcp__ctxvault__save_context"]

    def read(self, event: dict, run: Run) -> Iterator[Step]:
        run.session_id = event.get("session_id") or run.session_id
        if event["type"] == "system":
            run.model = event.get("model") or run.model
        elif event["type"] == "assistant":
            for block in event["message"]["content"]:
                if block["type"] == "text" and block["text"].strip():
                    yield Step("text", block["text"])
                elif block["type"] == "tool_use":
                    self.open_calls[block["id"]] = Step("call", block["name"], json.dumps(block["input"]))
        elif event["type"] == "user" and isinstance(event["message"]["content"], list):
            for block in event["message"]["content"]:
                if block["type"] == "tool_result" and block["tool_use_id"] in self.open_calls:
                    step = self.open_calls.pop(block["tool_use_id"])
                    step.result = plain(block.get("content"))
                    yield step
        elif event["type"] == "result":
            usage = event.get("usage", {})
            run.input_tokens = sum(usage.get(k, 0) for k in
                                   ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
            run.output_tokens = usage.get("output_tokens", 0)
            run.cost_usd = event.get("total_cost_usd")
            if event.get("is_error") or event.get("subtype") != "success":
                run.error = f"{event.get('subtype')}: {event.get('result') or event.get('errors')}"
            else:
                run.finished = True


class Codex:
    """Codex CLI. Its own sandbox keeps writes inside the workspace and the network off."""
    name = "codex"

    def command(self, model: str) -> list[str]:
        return ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config", "--ignore-rules",
                "--sandbox", "workspace-write", *(["--model", model] if model else []), "-"]

    def read(self, event: dict, run: Run) -> Iterator[Step]:
        if event["type"] == "item.completed":
            item = event["item"]
            if item["type"] == "agent_message":
                yield Step("text", item["text"])
            elif item["type"] == "command_execution":
                yield Step("call", "shell", item["command"], item.get("aggregated_output", ""))
            elif item["type"] == "file_change":
                yield Step("call", "edit", json.dumps(item["changes"]))
            elif item["type"] == "mcp_tool_call":
                yield Step("call", item["tool"], json.dumps(item.get("arguments")))
        elif event["type"] == "turn.completed":
            run.input_tokens = event["usage"]["input_tokens"]
            run.output_tokens = event["usage"]["output_tokens"]
            run.finished = True
        elif event["type"] in ("turn.failed", "error"):
            run.error = str(event.get("error") or event.get("message"))


AGENTS = {"claude": Claude, "codex": Codex}


@functools.cache
def version(name: str) -> str:
    return subprocess.run([name, "--version"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          timeout=30).stdout.strip()


def plain(content) -> str:
    if isinstance(content, list):
        return "\n".join(b.get("text", f"[{b.get('type')}]") for b in content)
    return content or ""


def child_env(**extra: str) -> dict[str, str]:
    """Our environment without the variables that mark us as running inside Claude Code."""
    kept = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
    return kept | {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"} | extra


def launch(agent, command: list[str], prompt: str, workspace: Path, log: Path,
           stop: Callable[[Run], bool] | None = None, timeout: float = 1200) -> Run:
    """Run one agent to its end, to `timeout`, or to the first step where `stop` says so."""
    run, began = Run(), time.monotonic()
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w") as raw, open(log.with_suffix(".stderr"), "w") as stderr:
        process = subprocess.Popen(command, cwd=workspace, env=child_env(), text=True, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=stderr, start_new_session=True)
        timed_out = threading.Event()
        timer = threading.Timer(timeout, lambda: (timed_out.set(), kill(process)))
        timer.start()
        try:
            process.stdin.write(prompt)
            process.stdin.close()
            before = fingerprint(workspace)
            for line in process.stdout:
                raw.write(line)
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                for step in agent.read(event, run):
                    if step.kind == "call":
                        after = fingerprint(workspace)
                        step.changed_files, before = after != before, after
                    run.steps.append(step)
                    if stop and not run.stopped and stop(run):
                        run.stopped = True
                        kill(process)  # keep reading: steps already under way still count
            process.wait()
        finally:
            timer.cancel()
            kill(process)
            process.stdout.close()
    run.seconds = round(time.monotonic() - began, 1)
    if timed_out.is_set():
        run.error = f"timed out after {timeout:.0f}s"
    elif not run.finished and not run.stopped and not run.error:
        run.error = f"exit code {process.returncode}: {log.with_suffix('.stderr').read_text()[-500:]}"
    return run


def kill(process: subprocess.Popen) -> None:
    """End the agent and everything it started."""
    for sign, patience in ((signal.SIGTERM, 5), (signal.SIGKILL, 5)):
        if process.poll() is not None:
            return
        try:
            os.killpg(process.pid, sign)
            process.wait(patience)
        except (ProcessLookupError, subprocess.TimeoutExpired):
            pass
