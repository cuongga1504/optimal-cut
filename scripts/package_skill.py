#!/usr/bin/env python3
"""Build a reproducible portable ZIP; never include caches or generated reports."""

import argparse
import hashlib
import json
import os
import tempfile
import zipfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--force", action="store_true", help="Replace an existing distribution ZIP")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    destination = args.output.resolve()
    if destination.exists() and not args.force:
        parser.error("Output already exists; use --force to replace it.")
    if destination.suffix.lower() != ".zip":
        parser.error("Output must have a .zip extension.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    allowed = {".md", ".yaml", ".json", ".csv", ".py", ".png", ".svg", ".pdf", ".ttf", ".txt"}
    files = [p for p in sorted(root.rglob("*")) if p.is_file() and p.suffix in allowed
             and p.relative_to(root).parts[0] not in {"dist", "output"}
             and not any(part.startswith(".") or part == "__pycache__" for part in p.relative_to(root).parts)]
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".tmp", delete=False) as stream:
            temporary = Path(stream.name)
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in files:
                info = zipfile.ZipInfo("optimal-cut/" + path.relative_to(root).as_posix(), (1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, path.read_bytes())
        os.replace(temporary, destination)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()
    print(json.dumps({"archive": str(destination), "files": len(files),
                      "sha256": hashlib.sha256(destination.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
