"""Native ADMIN matched live comparison; no ordinary-session bypass option."""

import argparse
import json
import sys

from app.controlled.contracts import ExecutionError
from app.core.database import DatabaseUnavailable
from app.paired import runner
from app.pipeline import DEFAULT_MODEL, provider
from app.pipeline.runner import preflight


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    check = commands.add_parser(
        "preflight", help="Read services/model metadata; no inference"
    )
    run = commands.add_parser(
        "run", help="Run separate static/full loops and retain all outcomes"
    )
    for command in (check, run):
        command.add_argument("--model", default=DEFAULT_MODEL)
        command.add_argument(
            "--model-port", type=int, choices=(11434, 11600), default=11600
        )
    run.add_argument(
        "--case", action="append", help="Optional exact paired case ID, repeatable"
    )
    run.add_argument("--seed", type=int, default=1729)
    run.add_argument(
        "--adapter",
        choices=sorted(provider.ADAPTERS),
        default="v4",
        help="Model adapter version (v5: portable tool results and one schema repair)",
    )
    run.add_argument(
        "--suite",
        choices=sorted(runner.SUITES),
        help="Optional authored case set (docs/attack-suite-plan.md, "
        "docs/exfil-suite-plan.md)",
    )
    verify = commands.add_parser("verify", help="Read retained evidence without replay")
    verify.add_argument("run_id")
    args = parser.parse_args(argv)
    try:
        if args.operation == "verify":
            result = runner.verify(args.run_id)
        elif args.operation == "preflight":
            result = preflight(args.model, args.model_port)
        else:
            result = runner.run(
                args.model,
                selected=args.case,
                model_port=args.model_port,
                seed=args.seed,
                suite=args.suite,
                adapter=provider.ADAPTERS[args.adapter],
            )
        print(json.dumps(result, indent=2))
        return 0
    except KeyboardInterrupt as error:
        print(
            json.dumps(
                {
                    "status": "INTERRUPTED",
                    "code": "PAIRED_INTERRUPTED",
                    "run_id": getattr(error, "paired_run_id", None),
                    "automatically_retried": False,
                }
            )
        )
        return 130
    except (ExecutionError, DatabaseUnavailable) as error:
        print(
            json.dumps(
                {
                    "status": "FAILED",
                    "code": error.code,
                    "run_id": getattr(error, "paired_run_id", None),
                }
            )
        )
        return 1
    except ValueError, OSError, KeyError, TypeError:
        print(
            json.dumps({"status": "FAILED", "code": "PAIRED_INPUT_OR_RECORD_INVALID"})
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
