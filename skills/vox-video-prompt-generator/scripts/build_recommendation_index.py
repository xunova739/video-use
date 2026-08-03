#!/usr/bin/env python3
"""Build a compact, provenance-locked index for deterministic shot matching."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from recommend_shots import build_index


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--a-roll-catalog", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()

    payload = build_index(args.catalog, args.a_roll_catalog)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "output": str(args.output),
                "catalog_shots": payload["counts"]["catalogShots"],
                "executable_shots": payload["counts"]["executableShots"],
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
