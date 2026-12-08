"""Explicit online development-lock refresh; never run during product imports."""

import hashlib
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    pins: dict[str, str] = {}

    def read(path: Path) -> None:
        for line in path.read_text().splitlines():
            line = line.strip()
            if line.startswith("-r "):
                read(path.parent / line[3:])
            elif line and not line.startswith("#"):
                name, version = line.split("==")
                pins[name] = version

    read(ROOT / "tooling/requirements-slice-02.txt")
    records = []
    lines = ["# Exact candidate development graph; not production approval."]
    for name, version in sorted(pins.items(), key=lambda item: item[0].lower()):
        url = f"https://pypi.org/pypi/{name}/{version}/json"
        with urllib.request.urlopen(url, timeout=60) as response:
            data = json.load(response)
        artifacts = [
            {"filename": item["filename"], "sha256": item["digests"]["sha256"]}
            for item in data["urls"]
        ]
        records.append(
            {
                "name": name,
                "version": version,
                "source": url,
                "metadata": data["info"],
                "artifacts": artifacts,
            }
        )
        hashes = sorted({item["sha256"] for item in artifacts})
        lines.append(name + "==" + version + " \\")
        lines.extend(
            "    --hash=sha256:" + digest + (" \\" if i < len(hashes) - 1 else "")
            for i, digest in enumerate(hashes)
        )
    content = "\n".join(lines) + "\n"
    (ROOT / "tooling/requirements-slice-02.lock").write_text(content, encoding="utf-8")
    (ROOT / "docs/slice-02-dependency-evidence.json").write_text(
        json.dumps(
            {
                "scope": "Registry metadata/hashes, not legal/security approval",
                "lockSha256": hashlib.sha256(content.encode()).hexdigest(),
                "packages": records,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Recorded {len(records)} candidate dependency versions and registry hashes")


if __name__ == "__main__":
    main()
