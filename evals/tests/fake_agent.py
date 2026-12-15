"""Stands in for the `claude` and `codex` commands: same output format, no model.

It "solves" the ledger task only when its prompt carries a handoff, so a test can see that
each arm really reaches the second agent.
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

SOLUTION = Path(__file__).resolve().parent.parent / "tasks" / "ledger" / "solution"


def emit(**event) -> None:
    print(json.dumps(event), flush=True)


def think() -> None:
    """A real model takes seconds between steps; the harness looks at the files in that gap."""
    time.sleep(0.2)


def claude_call(name: str, given: dict, result: str, act=lambda: None) -> None:
    think()
    emit(type="assistant", message={"content": [{"type": "tool_use", "id": name, "name": name, "input": given}]})
    act()
    emit(type="user", message={"content": [{"type": "tool_result", "tool_use_id": name, "content": result}]})


def claude_end() -> None:
    emit(type="result", subtype="success", is_error=False, total_cost_usd=0.01,
         usage={"input_tokens": 10, "cache_read_input_tokens": 90, "output_tokens": 5})


def save(config: str) -> None:
    """Call save_context on the real CtxVault server named in --mcp-config."""
    server = json.loads(config)["mcpServers"]["ctxvault"]
    process = subprocess.Popen([server["command"], *server["args"]], env=server["env"] | {"PATH": "/usr/bin:/bin"},
                               executable=shutil.which(server["command"]), text=True, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def ask(number: int, method: str, params: dict) -> dict:
        process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": number, "method": method, "params": params}) + "\n")
        process.stdin.flush()
        return json.loads(process.stdout.readline())

    ask(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                          "clientInfo": {"name": "fake", "version": "0"}})
    answer = ask(2, "tools/call", {"name": "save_context", "arguments": {
        "project": "ledger",
        "handoff": {"goal": "NOTE-GOAL", "decisions": [], "currentState": "money.py half done",
                    "openTodos": ["fix split"], "filesTouched": ["ledger/money.py"], "gotchas": [],
                    "nextStep": "fix split.py"},
        "facts": [{"slug": "round-once", "type": "convention", "title": "FACT-TITLE", "body": "Round once."}]}})
    process.stdin.close()
    process.wait()
    claude_call("mcp__ctxvault__save_context", {}, json.dumps(answer))


def main() -> None:
    if sys.argv[1:] == ["--version"]:
        print("fake 1.0")
        return
    name, args, prompt = Path(sys.argv[0]).name, sys.argv[1:], sys.stdin.read()
    solve = lambda: shutil.copytree(SOLUTION, ".", dirs_exist_ok=True)
    if name == "codex":
        emit(type="thread.started", thread_id="t")
        emit(type="item.completed", item={"type": "command_execution", "command": "ls", "aggregated_output": "ledger"})
        if "<handoff>" in prompt:
            think()
            solve()
            emit(type="item.completed", item={"type": "file_change", "changes": [{"path": "x", "kind": "update"}]})
        emit(type="turn.completed", usage={"input_tokens": 200, "cached_input_tokens": 50, "output_tokens": 7})
        return

    emit(type="system", subtype="init", session_id="s-1", model="fake-model")
    if "--resume" in args:
        save(args[args.index("--mcp-config") + 1])
    elif "Another agent started" in prompt:
        claude_call("Read", {"file_path": "docs/RULES.md"}, "rules")
        if "<handoff>" in prompt:
            claude_call("Edit", {"file_path": "x"}, "ok", solve)
    else:
        emit(type="assistant", message={"content": [{"type": "text", "text": "TRACE-TEXT"}]})
        claude_call("Read", {"file_path": "ledger/money.py"}, "TRACE-RESULT")
        claude_call("Edit", {"file_path": "ledger/money.py"}, "ok",
                    lambda: shutil.copy(SOLUTION / "ledger" / "money.py", "ledger/money.py"))
        time.sleep(30)  # the harness must cut us off here
        solve()
    claude_end()


if __name__ == "__main__":
    main()
