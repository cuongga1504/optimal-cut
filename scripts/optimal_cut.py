#!/usr/bin/env python3
"""Run from any directory: python /path/to/optimal-cut/scripts/optimal_cut.py --help."""

import argparse
import json
import sys
import time
from pathlib import Path

from optimal_cut_engine.model import InputError, load_job, read_csv, read_json
from optimal_cut_engine.report import svg_for
from optimal_cut_engine.pdf_report import pdf_report
from optimal_cut_engine.result import build_result, validate_result
from optimal_cut_engine.search import optimize


def emit(value):
    # Escaped Unicode also works with Windows consoles not configured for UTF-8.
    print(json.dumps(value, ensure_ascii=True, allow_nan=False))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Optimal Cut: portable rectangular cutting optimization")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("optimize", help="Validate input, optimize, audit, and export artifacts")
    run.add_argument("--input", type=Path, help="JSON job with parts, stock, settings, units")
    run.add_argument("--parts-csv", type=Path)
    run.add_argument("--stock-csv", type=Path)
    run.add_argument("--settings", type=Path, help='JSON object containing "units" and "settings"')
    run.add_argument("--output", type=Path, required=True, help="New or empty output directory")
    run.add_argument("--paper-size", choices=("a4", "a3"), default="a4", help="PDF paper size (default: a4); diagram orientation is chosen to maximize size")
    audit = commands.add_parser("validate", help="Independently verify a result against the original job")
    audit.add_argument("--input", type=Path, required=True)
    audit.add_argument("--result", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            job = load_job(read_json(args.input))
            checked = validate_result(job, read_json(args.result))
            emit(checked)
            return 0 if checked["valid"] else 3
        csv_flags = (args.parts_csv, args.stock_csv, args.settings)
        if args.input and any(csv_flags):
            raise InputError([{"path": "$", "code": "invalid", "message": "Use --input OR all three CSV/settings arguments."}])
        if args.input:
            data = read_json(args.input)
        elif all(csv_flags):
            data = read_json(args.settings)
            if not isinstance(data, dict):
                raise InputError([{"path": "$.settings", "code": "invalid", "message": "Settings file must be an object."}])
            data.update(parts=read_csv(args.parts_csv), stock=read_csv(args.stock_csv))
        else:
            raise InputError([{"path": "$", "code": "missing", "message": "Supply --input or --parts-csv, --stock-csv, and --settings."}])
        job = load_job(data)  # Mandatory field gate BEFORE creating output or optimizing.
        if args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir())):
            raise InputError([{"path": str(args.output), "code": "output_exists", "message": "Choose a new/empty output directory; existing artifacts are not overwritten."}])
        started = time.perf_counter()
        layouts = optimize(job)
        result = build_result(job, layouts, (time.perf_counter() - started) * 1000)
        checked = validate_result(job, result)
        if not checked["valid"]:
            emit({"status": "invalid_result", "validation": checked})
            return 3
        result["validation"] = checked
        svgs = [svg_for(result["sheets"][p["representative"]], p["id"], p["count"]) for p in result["patterns"]]
        document = pdf_report(job, result, args.paper_size)
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "job.json").write_text(json.dumps(job.data, ensure_ascii=False, indent=2), encoding="utf-8")
        (args.output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
        for i, svg in enumerate(svgs, 1):
            (args.output / f"layout-{i:03d}.svg").write_text(svg, encoding="utf-8")
        (args.output / "report.pdf").write_bytes(document)
        emit({"status": result["status"], "summary": result["summary"], "elapsed_ms": result["elapsed_ms"],
              "output": str(args.output.resolve()), "validation": checked})
        return 0
    except InputError as exc:
        emit({"status": "invalid_input", "errors": exc.errors})
        return 2
    except (OSError, UnicodeError) as exc:
        emit({"status": "io_error", "message": str(exc)})
        return 2
    except KeyboardInterrupt:
        emit({"status": "interrupted", "message": "No completed report was produced."})
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
