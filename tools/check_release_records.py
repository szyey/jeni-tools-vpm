"""Compare VPM entries with their tagged (or historical) catalog revisions."""
import argparse
import hashlib
import json
import re
import subprocess
import zipfile
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, encoding="utf-8").strip()


@cache
def catalog_at(revision):
    def load(path):
        if revision is None:
            return json.loads((ROOT / path).read_text(encoding="utf-8"))
        return json.loads(git("show", f"{revision}:{path}"))

    return load("index.json")["packages"], load("release-manifest.json")["packages"]


def entries(index, rows):
    result = {}
    for package, info in index.items():
        for version, entry in info["versions"].items():
            tag = f"{package}-{version}"
            if tag in result or (entry["name"], entry["version"]) != (package, version):
                raise ValueError(f"Conflicting catalog entry for {tag}")
            result[tag] = entry
    expected = {tag: {key: entry[key] for key in ("name", "version", "url", "zipSHA256")}
                for tag, entry in result.items()}
    for row in rows:
        tag = f'{row["name"]}-{row["version"]}'
        if expected.pop(tag, None) != row:
            raise ValueError(f"Unexpected, duplicate or inconsistent manifest row for {tag}")
    if expected or not result:
        raise ValueError(f"Empty catalog or missing manifest entries: {sorted(expected)}")
    return result


def check_history(current, historical):
    missing = historical.keys() - current.keys()
    if missing:
        raise ValueError(f"Missing historical releases: {sorted(missing)}")
    for tag, entry in current.items():
        target = git("rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}")
        revision = historical.get(tag, target)
        if tag in historical and git("rev-parse", "--verify", f"{revision}^") != target:
            raise ValueError(f"Historical tag moved: {tag}")
        catalog, manifest = catalog_at(revision)
        if entries(catalog, manifest).get(tag) != entry:
            raise ValueError(f"Release differs from catalog at {revision}: {tag}")


def latest_stable(current):
    latest = {}
    for tag, entry in current.items():
        version = entry["version"]
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
            continue
        key = tuple(map(int, version.split(".")))
        name = entry["name"]
        if name not in latest or key > latest[name][0]:
            latest[name] = key, tag
    return {tag for _, tag in latest.values()}


def check_zips(current, folder):
    latest = latest_stable(current)
    identifiers = {}

    def register(kind, value, location):
        key = kind, value
        if key in identifiers:
            raise ValueError(f"Duplicate {kind} {value} in {identifiers[key]} and {location}")
        identifiers[key] = location

    for tag, entry in current.items():
        path = folder / f"{tag}.zip"
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["zipSHA256"]:
            raise ValueError(f"ZIP checksum mismatch: {tag}")
        with zipfile.ZipFile(path) as archive:
            bad_file = archive.testzip()
            if bad_file is not None:
                raise ValueError(f"ZIP CRC mismatch: {tag}/{bad_file}")
            package = json.loads(archive.read("package.json"))
            if package != {k: v for k, v in entry.items() if k not in ("url", "zipSHA256")}:
                raise ValueError(f"Package metadata mismatch: {tag}")
            # 同じツールの旧版と新版は、参照を維持するため同じ GUID を使う。
            if tag not in latest:
                continue
            for name in archive.namelist():
                if name.endswith(".meta"):
                    match = re.search(rb"(?m)^guid: *([a-fA-F0-9]{32})[ \t\r]*$", archive.read(name))
                    if not match:
                        raise ValueError(f"Missing Unity GUID: {tag}/{name}")
                    register("GUID", match[1].decode().lower(), f"{tag}/{name}")
                elif name.endswith(".asmdef"):
                    register("assembly", json.loads(archive.read(name))["name"], f"{tag}/{name}")
    return len(latest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip-dir", type=Path)
    args = parser.parse_args()
    current = entries(*catalog_at(None))
    historical = json.loads((ROOT / "catalog-history.json").read_text(encoding="utf-8"))
    check_history(current, historical)
    print(f"Verified {len(current)} tags and catalog entries ({len(historical)} historical).")
    if args.zip_dir:
        count = check_zips(current, args.zip_dir)
        print(f"Verified {len(current)} ZIPs and Unity identifiers in {count} latest stable packages.")
