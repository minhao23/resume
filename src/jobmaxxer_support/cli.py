"""Local helpers only: the host owns reasoning, retrieval and rendering."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from .config import JobmaxxConfig, load_config
from .data import DataError, Object, mapping, parse_json, parse_yaml, read_bytes, utf8
from .line_budget import estimate_visible_lines
from .master import export_master, load_master
from .outputs import compile_analysis, validate_analysis
from .paths import write_new_application
from .rendercv_input import TailoredDraft, parse_cv
from .scoring import parse_matches, score_candidate


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--config", type=Path, help="configuration file (default: optional ./jobmaxx.yaml)"
    )
    common.add_argument(
        "--set",
        action="append",
        default=[],
        dest="overrides",
        metavar="KEY=JSON",
        help="override one config leaf",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("config", parents=[common], help="show effective options")
    normalize = sub.add_parser(
        "normalize", parents=[common], help="read master evidence and original values"
    )
    normalize.add_argument("--master", type=Path, required=True)
    score = sub.add_parser(
        "score", parents=[common], help="score a host-authored full-master requirement table"
    )
    score.add_argument("--master", type=Path, required=True)
    score.add_argument("--assessment", type=Path, required=True)
    estimate = sub.add_parser(
        "estimate", parents=[common], help="estimate visible content lines without rendering"
    )
    estimate.add_argument("--tailored", type=Path, required=True)
    for name, help_text in (
        ("validate", "check staged artifacts without writing"),
        ("prepare", "validate and write artifacts to a new directory"),
    ):
        command = sub.add_parser(name, parents=[common], help=help_text)
        for arg in ("--master", "--assessment", "--tailored", "--report"):
            command.add_argument(arg, type=Path, required=True)
        if name == "validate":
            command.add_argument(
                "--analysis",
                type=Path,
                help="also check an existing analysis.json against the recomputed result",
            )
        else:
            command.add_argument(
                "--output-dir", type=Path, help="fresh destination; overrides topdf.output_dir"
            )
    return parser


def _json_file(path: Path, role: str) -> Object:
    return mapping(parse_json(utf8(read_bytes(path, role), role), role), role)


def _tailored(content: bytes) -> TailoredDraft:
    return parse_cv(parse_yaml(utf8(content, "tailored YAML"), "tailored YAML"), tailored=True)


def _json_text(value: Object) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def _validated_artifacts(
    args: argparse.Namespace, config: JobmaxxConfig
) -> tuple[Object, dict[str, bytes]]:
    master = load_master(args.master)
    assessment = _json_file(args.assessment, "assessment")
    tailored = read_bytes(args.tailored, "tailored YAML")
    report = read_bytes(args.report, "match report")
    analysis = compile_analysis(
        assessment, master, _tailored(tailored), utf8(report, "match report"), config
    )
    artifacts = {"tailored.yaml": tailored}
    if config.ascend.emit_match_report:
        artifacts["match_report.md"] = report
    if config.ascend.emit_analysis_json:
        artifacts["analysis.json"] = _json_text(analysis).encode("utf-8")
    return analysis, artifacts


def _run(args: argparse.Namespace, config: JobmaxxConfig) -> Object:
    match args.command:
        case "config":
            return asdict(config)
        case "normalize":
            return export_master(load_master(args.master))
        case "score":
            matches = parse_matches(
                _json_file(args.assessment, "assessment"), load_master(args.master)
            )
            return asdict(score_candidate(matches, config.ascend.match))
        case "estimate":
            return asdict(
                estimate_visible_lines(
                    _tailored(read_bytes(args.tailored, "tailored YAML")),
                    config.ascend.target_lines,
                )
            )
        case "validate":
            analysis, _ = _validated_artifacts(args, config)
            if args.analysis is not None:
                validate_analysis(_json_file(args.analysis, "saved analysis"), analysis)
            return analysis
        case "prepare":
            _, artifacts = _validated_artifacts(args, config)
            destination = args.output_dir
            if destination is None:
                destination = Path(config.topdf.output_dir)
            try:
                output_dir = write_new_application(destination.expanduser(), artifacts)
            except RuntimeError:
                raise DataError("cannot expand home in output directory") from None
            return {
                "output_dir": str(output_dir),
                "files": {name: str(output_dir / name) for name in artifacts},
            }
        case _:
            raise AssertionError("unhandled command")


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = _run(args, load_config(args.config, args.overrides))
        sys.stdout.write(_json_text(result))
    except DataError as exc:
        print(f"jobmaxxer-support: {exc}", file=sys.stderr)
        return 1
    return 0
