# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# This source code is licensed under the MIT license found in the
# LICENSE file in the root directory of this source tree.

"""Replay the recorded Logical Fallacies eligibility and denominator check."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path
from typing import TypedDict


MANIFEST: str = "MANIFEST.json"
MEMBERS: tuple[str, ...] = (
    ".github/workflows/reader.yml",
    "CODE_OF_CONDUCT.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "README.md",
    "counts.json",
    "replay.py",
    "verifier.json",
)
STRATA: tuple[int, ...] = (74, 26, 63)
IDS: tuple[int, ...] = (1, 2, 3, 4)
MAX_BYTES: int = 64 * 1024


class Invalid(ValueError):
    """The reader or its replay does not meet the frozen contract."""


class Run(TypedDict):
    id: int
    views: list[tuple[int, int, str, bool]]


class Result(TypedDict):
    runs: list[Run]
    matched: list[int]
    focal_margin: list[int]
    focal_reversal: bool


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def manifest_for(files: dict[str, bytes]) -> bytes:
    return canonical(
        {
            name: {"mode": "0644", "sha256": digest(files[name]), "size": len(files[name]), "type": "file"}
            for name in MEMBERS
        }
    )


def read_member(directory: int, name: str) -> bytes:
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise Invalid(f"not a single regular file: {name}")
        if stat.S_IMODE(info.st_mode) != 0o644 or not 0 < info.st_size <= MAX_BYTES:
            raise Invalid(f"unexpected mode or size: {name}")
        data = stream.read(MAX_BYTES + 1)
        if len(data) != info.st_size:
            raise Invalid(f"file size changed while reading: {name}")
        return data


def snapshot_members(directory: int, names: tuple[str, ...]) -> dict[str, bytes]:
    if stat.S_IMODE(os.fstat(directory).st_mode) != 0o755:
        raise Invalid("expected reader directory mode 0755")
    groups: dict[str, list[str]] = {}
    for name in names:
        base, _, child = name.partition("/")
        groups.setdefault(base, []).append(child)
    if set(os.listdir(directory)) != set(groups):
        raise Invalid("reader inventory mismatch")
    files = {}
    for base, children in groups.items():
        if children == [""]:
            files[base] = read_member(directory, base)
            continue
        fd = os.open(base, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
        try:
            for name, data in snapshot_members(fd, tuple(children)).items():
                files[f"{base}/{name}"] = data
        finally:
            os.close(fd)
    return files


def snapshot(root: Path, pin: str) -> dict[str, bytes]:
    if not re.fullmatch(r"[0-9a-f]{64}", pin):
        raise Invalid("expected a lowercase SHA-256 manifest pin")
    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        files = snapshot_members(directory, (*MEMBERS, MANIFEST))
    finally:
        os.close(directory)
    manifest = files.pop(MANIFEST)
    if digest(manifest) != pin:
        raise Invalid("manifest pin mismatch")
    if manifest != manifest_for(files):
        raise Invalid("file bytes or canonical manifest mismatch")
    return files


def unique_object(entries: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(entries)
    if len(result) != len(entries):
        raise Invalid("duplicate JSON key")
    return result


def reject_number(_value: str) -> object:
    raise Invalid("non-integer JSON number")


def decode(data: bytes) -> object:
    return json.loads(
        data,
        object_pairs_hook=unique_object,
        parse_float=reject_number,
        parse_constant=reject_number,
    )


def rounded(hits: int, n: int) -> str:
    # Half-even at two decimal places, evaluated without floating point.
    hundredths, remainder = divmod(100 * hits, n)
    if 2 * remainder > n or (2 * remainder == n and hundredths % 2):
        hundredths += 1
    return f"{hundredths // 100}.{hundredths % 100:02d}"


def projection(entry: object, expected_id: int) -> Run:
    if not isinstance(entry, dict) or set(entry) != {"id", "hits", "printed"}:
        raise Invalid("invalid run fields")
    run_id = entry["id"]
    if type(run_id) is not int or run_id != expected_id:
        raise Invalid("invalid run identities or order")
    hits = entry["hits"]
    if not isinstance(hits, list) or len(hits) != len(STRATA) or not all(
        type(hit) is int and 0 <= hit <= n for hit, n in zip(hits, STRATA, strict=True)
    ):
        raise Invalid("invalid stratum hits")
    printed = entry["printed"]
    if not isinstance(printed, list) or len(printed) != 2 or not all(
        isinstance(score, str) and re.fullmatch(r"(?:0\.[0-9]{2}|1\.00)", score)
        for score in printed
    ):
        raise Invalid("invalid printed decimals")
    views = []
    for prefix, displayed in ((3, printed[0]), (2, printed[0]), (1, printed[1])):
        hit, n = sum(hits[:prefix]), sum(STRATA[:prefix])
        score = rounded(hit, n)
        views.append((hit, n, score, score == displayed))
    return {"id": expected_id, "views": views}


def compute(counts: bytes) -> Result:
    data = decode(counts)
    if not isinstance(data, dict) or set(data) != {"strata", "runs"}:
        raise Invalid("invalid aggregate fields")
    if canonical(data["strata"]) != canonical(STRATA):
        raise Invalid("unexpected stratum denominators")
    entries = data["runs"]
    if not isinstance(entries, list) or len(entries) != len(IDS):
        raise Invalid("expected four run records")
    runs = [projection(entry, run_id) for entry, run_id in zip(entries, IDS, strict=True)]
    matched = [sum(row["views"][i][3] for row in runs) for i in range(3)]
    margins = [a[0] - b[0] for a, b in zip(runs[0]["views"], runs[1]["views"], strict=True)]
    return {
        "runs": runs,
        "matched": matched,
        "focal_margin": margins,
        "focal_reversal": margins[1] > 0 > margins[2],
    }


def check(root: Path, pin: str) -> Result:
    files = snapshot(root, pin)
    result = compute(files["counts.json"])
    if canonical(result) != canonical(decode(files["verifier.json"])):
        raise Invalid("independent comparison mismatch")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", "replay"))
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    root = Path(__file__).absolute().parent
    try:
        if args.action == "verify":
            snapshot(root, args.manifest_sha256)
            print("Verified reader inventory and bytes.")
        else:
            result = check(root, args.manifest_sha256)
            print(json.dumps(result, indent=2, sort_keys=True))
    except (OSError, ValueError, RecursionError) as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
