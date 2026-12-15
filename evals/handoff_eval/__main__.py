"""python3 -m handoff_eval check | run | report"""
import argparse
import shutil
import tempfile
from pathlib import Path

from . import report, runner, tasks
from .arms import ARMS


def check() -> None:
    """Every task must fail its hidden tests as given and pass them with the reference solution."""
    broken = False
    for task in tasks.load():
        with tempfile.TemporaryDirectory() as scratch:
            work = Path(scratch) / "work"
            tasks.replace_tree(task.folder / "repo", work)
            before = tasks.grade(task, work)
            shutil.copytree(task.folder / "solution", work, dirs_exist_ok=True)
            after = tasks.grade(task, work)
        good = not before.solved and after.solved
        broken |= not good
        print(f"{'ok ' if good else 'BAD'} {task.id:<8} as given {before.passed}/{before.total}, "
              f"with solution {after.passed}/{after.total}")
    if broken:
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(prog="handoff_eval")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="verify the tasks; runs no agent")
    run = commands.add_parser("run", help="show the plan, or run it with --yes")
    run.add_argument("--name", required=True, help="folder under evals/runs; run again to continue")
    run.add_argument("--tasks", nargs="+")
    run.add_argument("--first", default="claude:sonnet", help="the agent that gets interrupted")
    run.add_argument("--second", nargs="+", default=["claude:sonnet", "codex"], help="agents that take over")
    run.add_argument("--arms", nargs="+", choices=ARMS, default=list(ARMS))
    run.add_argument("--checkpoint", choices=runner.CHECKPOINTS, default="first_edit")
    run.add_argument("--reps", type=int, default=1)
    run.add_argument("--budget", type=int, default=4000, help="tokens in a CtxVault packet")
    run.add_argument("--max-calls", type=int, default=100, help="tool calls before a takeover is cut off")
    run.add_argument("--yes", action="store_true", help="really run the agents, which uses your plan or credit")
    shown = commands.add_parser("report", help="print the results")
    shown.add_argument("--name", required=True)
    args = parser.parse_args()

    if args.command == "check":
        check()
    elif args.command == "report":
        print(report.render(runner.read_records(runner.RUNS_DIR / args.name)))
    else:
        chosen = tasks.load(args.tasks)
        config = runner.Config(args.name, [t.id for t in chosen], args.first, args.second, args.arms,
                               args.checkpoint, args.reps, args.budget, args.max_calls)
        cuts = len(chosen) * args.reps
        print(f"{cuts} interrupted run(s) + {cuts} save(s) + {cuts * len(args.second) * len(args.arms)} takeover(s)")
        if not args.yes:
            print("Nothing was run. Add --yes to start the agents.")
            return
        runner.execute(config, chosen)
        print("\n" + report.render(runner.read_records(config.folder)))


if __name__ == "__main__":
    main()
