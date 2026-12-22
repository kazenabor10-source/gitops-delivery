#!/usr/bin/env python3
"""Record which image runs where. Git is the only thing this changes.

release.py set dev --digest sha256:... --revision abc123   after a build (CI only)
release.py promote staging                                 copy what dev runs
release.py promote prod                                    copy what staging runs
release.py status                                          show every environment
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ENVIRONMENTS = ("dev", "staging", "prod")
DEFAULT_ROOT = Path(__file__).resolve().parent.parent / "deploy" / "quotes-api"
UNSET = "sha256:" + "0" * 64

_DIGEST = re.compile(r"sha256:[a-f0-9]{64}")
_REVISION = re.compile(r"[a-f0-9]{7,40}|none")
_FILE = re.compile(
    r"# [^\n]*\n"
    r"image:\n"
    r'  digest: "(?P<digest>[^"\n]+)"\n'
    r'revision: "(?P<revision>[^"\n]+)"\n'
)


class ReleaseError(Exception):
    """A release that must not go ahead."""


@dataclass(frozen=True)
class Release:
    digest: str
    revision: str

    def __post_init__(self) -> None:
        if not _DIGEST.fullmatch(self.digest):
            raise ReleaseError(f"not an image digest: {self.digest!r}")
        if not _REVISION.fullmatch(self.revision):
            raise ReleaseError(f"not a commit: {self.revision!r}")


def read(root: Path, environment: str) -> Release:
    path = root / environment / "release.yaml"
    match = _FILE.fullmatch(path.read_text())
    if not match:
        raise ReleaseError(f"{path} was edited by hand. Restore it from git.")
    return Release(match["digest"], match["revision"])


def write(root: Path, environment: str, release: Release) -> None:
    (root / environment / "release.yaml").write_text(
        "# Written by scripts/release.py. Do not edit by hand.\n"
        "image:\n"
        f'  digest: "{release.digest}"\n'
        f'revision: "{release.revision}"\n'
    )


def promote(root: Path, target: str) -> Release:
    """Copy the release from the environment before this one. No step can be skipped."""
    position = ENVIRONMENTS.index(target)
    if position == 0:
        raise ReleaseError("dev is set by the build, not by a promotion")
    source = ENVIRONMENTS[position - 1]
    release = read(root, source)
    if release.digest == UNSET:
        raise ReleaseError(f"{source} has no release yet")
    if release == read(root, target):
        raise ReleaseError(f"{target} already runs what {source} runs")
    write(root, target, release)
    return release


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help=argparse.SUPPRESS)
    commands = parser.add_subparsers(dest="command", required=True)
    set_dev = commands.add_parser("set")
    set_dev.add_argument("environment", choices=["dev"])
    set_dev.add_argument("--digest", required=True)
    set_dev.add_argument("--revision", required=True)
    commands.add_parser("promote").add_argument("environment", choices=ENVIRONMENTS[1:])
    commands.add_parser("status")
    args = parser.parse_args(argv)

    try:
        if args.command == "set":
            write(args.root, "dev", Release(args.digest, args.revision))
        elif args.command == "promote":
            release = promote(args.root, args.environment)
            print(f"{args.environment} -> {release.revision} ({release.digest[:19]})")
        else:
            for environment in ENVIRONMENTS:
                release = read(args.root, environment)
                print(f"{environment:<8} {release.revision:<12.12} {release.digest[:19]}")
    except (ReleaseError, OSError) as exc:
        print(f"release: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
