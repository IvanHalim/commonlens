"""Command-line interface. Every core command works with the Python standard library."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from . import __version__
from .data import load_dataset
from .experiment import compare, sweep
from .models import Options
from .server import serve


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="commonlens", description="Broader perspectives. Shared understanding."
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    web = sub.add_parser("serve", help="Start the local browser application")
    web.add_argument("--port", type=int, default=8765)
    web.add_argument("--data", help="JSON bundle or CSV file; default: fictional demo")
    validate = sub.add_parser("validate", help="Validate a dataset and show annotation coverage")
    validate.add_argument("path", nargs="?", help="JSON/CSV file; default: fictional demo")
    export = sub.add_parser("export-demo", help="Export the demo as a JSON import template")
    export.add_argument("--output", required=True)
    simulation = sub.add_parser("simulate", help="Run an explicitly hypothetical topic-feedback model")
    simulation.add_argument("--data")
    simulation.add_argument("--profile")
    simulation.add_argument("--rounds", type=int, default=30)
    simulation.add_argument("--seed", type=int, default=42)
    simulation.add_argument("--reinforcement", type=float, default=0.15)
    simulation.add_argument("--output")
    for command in ("compare", "sweep"):
        cmd = sub.add_parser(
            command, help="Compare five rankers" if command == "compare" else "Sweep exploration weights"
        )
        cmd.add_argument("--data")
        cmd.add_argument("--profile")
        cmd.add_argument("--k", type=int, default=12)
        cmd.add_argument("--output", help="JSON comparison or CSV sweep; omit for stdout")
        cmd.add_argument("--exploration", type=float, default=0.35)
        cmd.add_argument("--source-cap", type=int, default=3)
        cmd.add_argument("--query")
        cmd.add_argument("--topic", action="append", dest="topics")
    args = parser.parse_args(argv)
    try:
        if args.command == "serve":
            if not 0 <= args.port <= 65535:
                raise ValueError("port must be between 0 and 65535")
            serve(args.port, load_dataset(args.data))
        elif args.command == "validate":
            dataset = load_dataset(args.path)
            print(
                json.dumps(
                    {
                        "valid": True,
                        "items": len(dataset.items),
                        "topics": dataset.topics,
                        "kind": dataset.metadata["kind"],
                        "annotated_quality": sum(x.quality is not None for x in dataset.items),
                        "annotated_hostility": sum(x.hostility is not None for x in dataset.items),
                    },
                    indent=2,
                )
            )
        elif args.command == "export-demo":
            write_json(args.output, load_dataset().to_dict())
        elif args.command == "simulate":
            from .simulation import simulate

            result = simulate(
                load_dataset(args.data), args.profile, args.rounds, args.seed, args.reinforcement
            )
            if args.output:
                write_json(args.output, result)
            else:
                print(json.dumps(result, indent=2, allow_nan=False))
        else:
            dataset = load_dataset(args.data)
            options = Options.from_dict({"exploration": args.exploration, "source_cap": args.source_cap})
            if args.command == "compare":
                result = compare(dataset, args.profile, args.k, options, args.query, args.topics)
                if args.output:
                    write_json(args.output, result)
                else:
                    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
            else:
                rows = sweep(dataset, args.profile, args.k, options, args.query, args.topics)
                if args.output:
                    path = Path(args.output)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open("w", newline="", encoding="utf-8") as handle:
                        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                        writer.writeheader()
                        writer.writerows(rows)
                else:
                    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]))
                    writer.writeheader()
                    writer.writerows(rows)
    except (ValueError, OSError, TypeError) as exc:
        parser.exit(2, f"commonlens: {exc}\n")
    return 0


def write_json(path: str, data: dict):
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8"
    )
