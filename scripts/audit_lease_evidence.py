"""Exclusive publication of complete Slice 06.3 validation evidence."""

import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any


@contextmanager
def reserve(output: Path, *companions: Path) -> Iterator[None]:
    # mkdir provides one owner without introducing a Foundation-discoverable file.
    # An unhandled failure or interruption leaves the tag reserved for investigation.
    marker = output.with_suffix(".reserved")
    marker.mkdir()
    if any(os.path.lexists(path) for path in (output, *companions)):
        marker.rmdir()
        raise FileExistsError("execution-evidence-already-exists")
    yield
    marker.rmdir()


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate-evidence-key")
        result[key] = value
    return result


def _invalid_constant(_: str) -> Any:
    raise ValueError("nonfinite-evidence-number")


def decode_json(data: bytes) -> dict[str, Any]:
    value = json.loads(
        data.decode("utf-8"), object_pairs_hook=_unique_pairs, parse_constant=_invalid_constant
    )
    if not isinstance(value, dict):
        raise ValueError("evidence-must-be-a-json-object")
    return value


def publish_bytes(output: Path, data: bytes) -> None:
    decode_json(data)
    with TemporaryDirectory(prefix=".slice063-publish-", dir=output.parent) as scratch:
        candidate = Path(scratch) / "evidence.tmp"
        candidate.write_bytes(data)
        _publish_candidate(candidate, output)


def _publish_candidate(candidate: Path, output: Path) -> None:
    # Both operations expose the closed file through a single same-volume namespace change.
    # Windows rename fails on an existing destination. POSIX rename can replace a destination.
    if os.name == "nt":
        os.rename(candidate, output)
    else:
        os.link(candidate, output)


def publish_json(output: Path, value: dict[str, Any]) -> None:
    publish_bytes(
        output, (json.dumps(value, indent=2, default=str, allow_nan=False) + "\n").encode("utf-8")
    )
