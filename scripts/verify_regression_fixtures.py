"""Verify regenerated private Wave A fixture bundles against DOC-006 acceptance."""
import argparse
import hashlib
import json
from pathlib import Path
import re

MECHANICAL_HASH = "0c7305736b17ec996a153cfec29af75a7b5c920789251c0295839106f209f9bb"
ART_HASH = "81dd44b452949b9f6e9c53e188c24d61e8a833d191ca3221e6f66dea106ce35a"


ART02_HASH = "6fefea4fadf17458b6ddd3bfbae08b4eef46ead60c44f9f9d2b3b8b175b0cfc4"


class FixtureError(ValueError):
    """Fixture evidence is incomplete or differs from the accepted baseline."""


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inventory(root: Path) -> set[str]:
    if root.is_symlink() or not root.is_dir():
        raise FixtureError(f"missing or symlink bundle: {root}")
    files = set()
    for path in root.rglob("*"):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise FixtureError(f"unsupported bundle entry: {path}")
        if path.is_file():
            files.add(path.relative_to(root).as_posix())
    return files


def checked_bytes(root: Path, name: str, expected: str, files: set[str], size=None) -> bytes:
    # Only names observed in the non-symlink inventory can be read.
    if name not in files:
        raise FixtureError(f"missing or invalid artifact path: {name}")
    data = (root / name).read_bytes()
    if digest(data) != expected or (size is not None and len(data) != size):
        raise FixtureError(f"hash or size mismatch: {name}")
    return data


def exact_inventory(files: set[str], expected: set[str]) -> None:
    if files != expected:
        raise FixtureError(f"inventory mismatch: missing={sorted(expected - files)}, "
                           f"unexpected={sorted(files - expected)}")


def verify_mechanical(root: Path) -> None:
    files = inventory(root)
    raw = checked_bytes(root, "SHA256SUMS", MECHANICAL_HASH, files)
    refs = {}
    for line in raw.decode("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([^/]+)", line)
        if not match or match[2] in refs:
            raise FixtureError(f"invalid or duplicate manifest entry: {line}")
        refs[match[2]] = match[1]
    if len(refs) != 150:
        raise FixtureError("expected 150 mechanical artifacts")
    exact_inventory(files, set(refs) | {"SHA256SUMS"})
    for name, expected in sorted(refs.items()):
        checked_bytes(root, name, expected, files)
    print(f"FIXTURE PASS mechanical: 150 artifacts / 50 configurations; SHA256SUMS {MECHANICAL_HASH}")


def verify_art(root: Path) -> None:
    files = inventory(root)
    manifest = json.loads(checked_bytes(root, "manifest.json", ART_HASH, files))
    cases = manifest["cases"]
    if len(cases) != 20:
        raise FixtureError("expected 20 artistic cases")
    refs = [manifest["mock_tool"], manifest["mock_geometry"]]
    for case in cases:
        refs.extend(case[key] for key in ("source", "plan", "preview"))
    expected = {ref["path"] for ref in refs} | {"manifest.json"}
    if len(expected) != 48:
        raise FixtureError("expected 48 artistic bundle files")
    exact_inventory(files, expected)
    for ref in refs:
        checked_bytes(root, ref["path"], ref["sha256"], files, ref["bytes"])
    print(f"FIXTURE PASS art: 48 files / 20 planning cases; manifest.json {ART_HASH}")


def verify_art02(root: Path) -> None:
    files = inventory(root)
    manifest = json.loads(checked_bytes(root, "manifest.json", ART02_HASH, files))
    if (manifest["fixture_reference_commit"] != "5f5da075cd8f63937481224544e92f5f5b1aee29"
            or len(manifest["cases"]) != 30 or len(manifest["sources"]) != 4):
        raise FixtureError("ART-02 historical authority or population mismatch")
    refs = [manifest["mock_tool"], manifest["mock_geometry"], *manifest["sources"]]
    for case in manifest["cases"]:
        refs.extend(case[key] for key in ("source", "plan", "preview", "processing", "workload"))
    expected = {ref["path"] for ref in refs} | {"manifest.json"}
    if len(expected) != 127:
        raise FixtureError("expected 127 ART-02 bundle files")
    exact_inventory(files, expected)
    for ref in refs:
        checked_bytes(root, ref["path"], ref["sha256"], files, ref["bytes"])
    print(f"FIXTURE PASS art02: 127 files / 30 planning cases; manifest.json {ART02_HASH}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("mechanical", "art", "art02"))
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args()
    try:
        {"mechanical": verify_mechanical, "art": verify_art, "art02": verify_art02}[args.kind](args.bundle)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"FIXTURE FAIL {args.kind}: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
