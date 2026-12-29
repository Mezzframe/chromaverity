#!/usr/bin/env python3
"""Check a release SBOM before it gets signed.

Why
---
An SBOM (software bill of materials) is a parts list. A wrong one is worse than
none, because it gets signed and looks official. Our own tries gave us no version
for chromaverity, pip listed as a part, and a file the signer refused.

chromaverity has no required Python dependencies (CLAUDE.md, rule 7), so the
right list is empty. If that ever changes, this check has to change with it.

Usage:
    python scripts/check_sbom.py SBOM.json --version 0.1.0

Exit codes: 0 the SBOM is right, 1 it isn't (each problem is printed).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

NAME = "chromaverity"


def problems(sbom: object, version: str) -> list[str]:
    """Everything wrong with this SBOM, in plain words. Empty means it's right."""
    if not isinstance(sbom, dict) or sbom.get("bomFormat") != "CycloneDX":
        return ["not a CycloneDX SBOM"]
    # actions/attest refuses a CycloneDX file without these two (its src/sbom.ts, v4.2.2).
    found = [f"has no {key}" for key in ("specVersion", "serialNumber") if not sbom.get(key)]
    metadata = sbom.get("metadata")
    root = metadata.get("component") if isinstance(metadata, dict) else None
    if not isinstance(root, dict):
        root = {}
    if root.get("name") != NAME:
        found.append(f"describes {root.get('name')!r}, expected {NAME!r}")
    if root.get("version") != version:
        found.append(f"version is {root.get('version')!r}, expected {version!r}")
    parts = sbom.get("components", [])   # the tool leaves the key out when the list is empty
    if not isinstance(parts, list):
        found.append("components is not a list")
    elif parts:
        names = [str(p.get("name")) if isinstance(p, dict) else repr(p) for p in parts]
        found.append(f"lists parts we don't ship: {', '.join(names)}")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a release SBOM before it gets signed.")
    parser.add_argument("sbom", type=Path)
    parser.add_argument("--version", required=True, help="the version being released")
    args = parser.parse_args(argv)
    try:
        sbom = json.loads(args.sbom.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:   # ValueError covers bad JSON and bad UTF-8
        print(f"SBOM check failed: can't read {args.sbom}: {err}", file=sys.stderr)
        return 1
    found = problems(sbom, args.version)
    for problem in found:
        print(f"SBOM check failed: {problem}", file=sys.stderr)
    if not found:
        print(f"SBOM is right: {NAME} {args.version}, no bundled parts")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
