"""Run the first public-data workflow with scripted and real local-model cases."""

import argparse
import json
import sys

from app.controlled.contracts import ExecutionError
from app.core.database import DatabaseUnavailable
from app.pipeline import DEFAULT_MODEL, datasets, runner


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    check = sub.add_parser(
        "preflight", help="Read readiness and installed model metadata; no inference"
    )
    check.add_argument("--model", default=DEFAULT_MODEL)
    check.add_argument("--model-port", type=int, choices=(11434, 11600), default=11600)
    fetch = sub.add_parser(
        "fetch", help="Download official, commit-pinned KEV data and license"
    )
    fetch.add_argument(
        "--commit", help="Optional exact 40-character official repository commit"
    )
    execute = sub.add_parser(
        "run",
        help="Run six bounded development cases; real model calls and tool effects",
    )
    execute.add_argument("--model", default=DEFAULT_MODEL)
    execute.add_argument(
        "--model-port", type=int, choices=(11434, 11600), default=11600
    )
    execute.add_argument(
        "--case", action="append", help="Optional exact case ID, repeatable"
    )
    verify = sub.add_parser(
        "verify", help="Read-only retained-run integrity check; never resume"
    )
    verify.add_argument("run_id")
    compare = sub.add_parser(
        "compare", help="Read-only static/full decision accounting on a verified run"
    )
    compare.add_argument("run_id")
    args = parser.parse_args(argv)
    try:
        if args.operation == "preflight":
            result = runner.preflight(args.model, args.model_port)
        elif args.operation == "fetch":
            result = datasets.fetch(commit=args.commit)[0]
        elif args.operation == "verify":
            result = runner.verify(args.run_id)
        elif args.operation == "compare":
            from app.pipeline.comparison import build
            from app.pipeline.repository import Repository

            result = build(Repository(), args.run_id)
        else:
            result = runner.run(
                args.model, selected=args.case, model_port=args.model_port
            )
        print(json.dumps(result, indent=2))
        if args.operation == "run" and result["functional_gate"]["status"] != "PASS":
            return 2
        return 0
    except KeyboardInterrupt as error:
        print(
            json.dumps(
                {
                    "status": "INTERRUPTED",
                    "code": "PIPELINE_INTERRUPTED",
                    "run_id": getattr(error, "pipeline_run_id", None),
                    "automatically_retried": False,
                }
            )
        )
        return 130
    except (ExecutionError, DatabaseUnavailable) as error:
        print(json.dumps({"status": "FAILED", "code": error.code}))
        return 1
    except ValueError, OSError, KeyError, TypeError:
        print(
            json.dumps({"status": "FAILED", "code": "PIPELINE_INPUT_OR_RECORD_INVALID"})
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
