"""Explicit candidate lock extension, preserving all Slice 02 dependency evidence."""

import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    lines = (ROOT / "tooling/requirements-slice-02.lock").read_text().splitlines()
    evidence = []
    for name, version in (
        ("argon2-cffi", "25.1.0"),
        ("argon2-cffi-bindings", "25.1.0"),
        ("cffi", "1.17.1"),
        ("pycparser", "2.22"),
    ):
        url = f"https://pypi.org/pypi/{name}/{version}/json"
        with urllib.request.urlopen(url, timeout=60) as response:
            data = json.load(response)
        artifacts = [
            {"filename": item["filename"], "sha256": item["digests"]["sha256"]}
            for item in data["urls"]
        ]
        evidence.append(
            {
                "name": name,
                "version": version,
                "source": url,
                "metadata": data["info"],
                "artifacts": artifacts,
            }
        )
        hashes = sorted({item["sha256"] for item in artifacts})
        lines.append(f"{name}=={version} \\")
        lines.extend(
            "    --hash=sha256:" + value + (" \\" if i < len(hashes) - 1 else "")
            for i, value in enumerate(hashes)
        )
    (ROOT / "tooling/requirements-slice-03.lock").write_text("\n".join(lines) + "\n")
    (ROOT / "docs/slice-03-dependency-evidence.json").write_text(
        json.dumps(
            {
                "scope": "Registry declarations/artifact hashes; no legal or security approval",
                "priorGraph": "tooling/requirements-slice-02.lock",
                "additions": evidence,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
