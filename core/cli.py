"""`hoopsight run`, `hoopsight run-stage`, `hoopsight list`, `hoopsight inspect`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from core import runner, schemas, util
from core.config import load_config


def _add_run_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("node", help="target node, e.g. box-score, candidate-events (see `hoopsight list`)")
    parser.add_argument("--video", required=True, help="path to the game video")
    parser.add_argument("--name", required=True, help="run name -> runs/<name>/")
    parser.add_argument("--profile", default="default", help="configs/<profile>.yaml")
    parser.add_argument("--work-root", default="runs")
    parser.add_argument("--force", action="store_true", help="re-run even if artifacts already exist")


def cmd_run(args: argparse.Namespace) -> None:
    cfg = load_config(
        run_name=args.name,
        video_path=args.video,
        profile=args.profile,
        work_root=args.work_root,
        force=args.force,
    )
    ctx = runner.run(args.node, cfg)
    print(f"done — artifacts in {ctx.artifacts_dir}")


def cmd_run_stage(args: argparse.Namespace) -> None:
    cfg = load_config(
        run_name=args.name,
        video_path=args.video,
        profile=args.profile,
        work_root=args.work_root,
        force=True,
    )
    ctx = runner.run_stage(args.node, cfg)
    print(f"done — artifacts in {ctx.artifacts_dir}")


def cmd_list(args: argparse.Namespace) -> None:
    for entry in runner.list_nodes():
        requires = ", ".join(entry["requires"]) or "-"
        produces = ", ".join(entry["produces"])
        print(f"{entry['node']:<18} requires: {requires:<30} produces: {produces}")


def cmd_inspect(args: argparse.Namespace) -> None:
    work_dir = Path(args.work)
    fmt = schemas.ARTIFACT_FORMATS.get(args.artifact)
    if fmt is None:
        sys.exit(f"unknown artifact {args.artifact!r} — known: {sorted(schemas.ARTIFACT_FORMATS)}")

    ext = "parquet" if fmt == "parquet" else "json"
    path = work_dir / "artifacts" / f"{args.artifact}.{ext}"
    if not path.exists():
        sys.exit(f"no such artifact on disk: {path}")

    if fmt == "parquet":
        import pandas as pd

        records = pd.read_parquet(path).to_dict("records")
    else:
        data = util.read_json(path)
        records = data if isinstance(data, list) else [data]

    if args.as_ == "jsonl":
        for record in records:
            print(json.dumps(record))
    else:
        print(json.dumps(records, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(prog="hoopsight")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="resolve + run everything a node needs")
    _add_run_args(run_parser)
    run_parser.set_defaults(func=cmd_run)

    run_stage_parser = subparsers.add_parser("run-stage", help="run exactly one node, ignoring its dependency chain")
    _add_run_args(run_stage_parser)
    run_stage_parser.set_defaults(func=cmd_run_stage)

    list_parser = subparsers.add_parser("list", help="list every registered node")
    list_parser.set_defaults(func=cmd_list)

    inspect_parser = subparsers.add_parser("inspect", help="dump an artifact from an existing run")
    inspect_parser.add_argument("artifact")
    inspect_parser.add_argument("--work", required=True, help="path to the run's work directory")
    inspect_parser.add_argument("--as", dest="as_", default="json", choices=["json", "jsonl"])
    inspect_parser.set_defaults(func=cmd_inspect)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
