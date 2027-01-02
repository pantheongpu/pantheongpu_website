#!/usr/bin/env python3
"""Print the newest released Pantheon version from a GitHub release list (JSON on stdin).

Only tags of the form vX.Y.Z count. This repository also hosts releases of other programs (pantest-v*), so the answer must not
depend on which release GitHub happens to call "latest".
"""

from __future__ import annotations

import json
import re
import sys


def latest_pantheon_version(releases: list[dict]) -> str | None:
    versions = []
    for release in releases:
        match = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", release.get("tag_name") or "")
        if match and not release.get("draft") and not release.get("prerelease"):
            versions.append(tuple(int(part) for part in match.groups()))
    return ".".join(str(part) for part in max(versions)) if versions else None


def main() -> int:
    version = latest_pantheon_version(json.load(sys.stdin))
    if not version:
        print("no Pantheon release in the list", file=sys.stderr)
        return 1
    print(version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
