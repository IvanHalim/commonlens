"""Command-line interface. Every core command works with the Python standard library."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from . import __version__
from .data import json_loads, load_dataset
from .experiment import compare, sweep
from .inspection import inspect_item, provider_info, validate_assessment
from .models import Options
from .server import serve


def inspection_command(args) -> int:
    item = load_dataset(args.data).item(args.item_id)
    if args.send_to is not None and not args.contextual:
        raise ValueError("--send-to requires --contextual")
    editing = args.review is not None or args.note is not None
    if editing != (args.finding is not None) or (editing and not args.import_assessment):
        raise ValueError("use --import-assessment and --finding ID with --review or --note")

    # Check before any model request. Only an explicit edit can update a saved assessment.
    in_place = False
    if args.output and Path(args.output).exists():
        in_place = editing and Path(args.output).samefile(args.import_assessment)
        if not in_place:
            raise ValueError("inspection output already exists. Choose a new --output path")

    if args.import_assessment:
        if args.language is not None:
            raise ValueError("an imported assessment already declares its language")
        path = Path(args.import_assessment)
        if path.stat().st_size > 500_000:
            raise ValueError("inspection file exceeds 500 KB")
        result = validate_assessment(item, json_loads(path.read_text("utf-8-sig")))
        if editing:
            finding = next((f for f in result["findings"] if f["id"] == args.finding), None)
            if finding is None:
                raise ValueError("unknown finding ID")
            if args.review is not None:
                finding["review"] = args.review
            if args.note is not None:
                finding["note"] = args.note
            validate_assessment(item, result)
    else:
        if args.contextual:
            info = provider_info()
            if info["ready"]:
                print(
                    f"Destination {info['destination']} ({info['model']}). "
                    f"Fields include {', '.join(info['fields'])}.",
                    file=sys.stderr,
                    flush=True,
                )
                if args.send_to is None:
                    print(
                        "Preview only. Add --send-to followed by the exact destination to transmit once.",
                        file=sys.stderr,
                    )
                    return 0
        result = inspect_item(
            item,
            language="en" if args.language is None else args.language,
            contextual=args.contextual,
            consent=args.send_to,
        )
    if args.output:
        write_json(args.output, result, exclusive=not in_place)
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    return int(result["status"] in ("failed", "partial", "not_analyzed"))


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
    inspect = sub.add_parser("inspect", help="Inspect one item or validate a JSON inspection file")
    inspect.add_argument("item_id")
    inspect.add_argument("--data", help="JSON/CSV corpus (defaults to the demo)")
    inspect.add_argument("--output", help="Save to a new JSON file or edit the imported assessment in place")
    method = inspect.add_mutually_exclusive_group()
    method.add_argument(
        "--import-assessment", metavar="FILE", help="Validate a sidecar without running an analyzer"
    )
    method.add_argument(
        "--contextual", action="store_true", help="Preview provider and fields before sending"
    )
    inspect.add_argument(
        "--send-to", metavar="URL", help="Enable one contextual request to this exact configured URL"
    )
    inspect.add_argument("--language", help="Declared item language (default and supported language: en)")
    inspect.add_argument("--finding", help="Finding ID to update on import")
    inspect.add_argument("--review", choices=("unreviewed", "disputed", "accepted"))
    inspect.add_argument("--note", help="Reader note for the specified finding, up to 500 characters")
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
        for key, default in Options().__dict__.items():
            cmd.add_argument("--" + key.replace("_", "-"), type=type(default), default=default)
        cmd.add_argument("--query")
        cmd.add_argument("--topic", action="append", dest="topics")
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            return inspection_command(args)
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
            options = Options.from_dict({key: getattr(args, key) for key in Options().__dict__})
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
    except (ValueError, OSError, TypeError, RecursionError, OverflowError) as exc:
        parser.exit(2, f"commonlens: {exc}\n")
    return 0


def write_json(path: str, data: dict, *, exclusive: bool = False):
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    with destination.open("x" if exclusive else "w", encoding="utf-8") as handle:
        handle.write(content)
