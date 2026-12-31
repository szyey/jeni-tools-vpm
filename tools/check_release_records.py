"""Compare VPM entries with their tagged (or historical) catalog revisions."""
import argparse
import hashlib
import io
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
    # Build metadata does not affect SemVer precedence. Check ties as well.
    latest = {}
    for tag, entry in current.items():
        core = entry["version"].split("+", 1)[0]
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", core):
            continue
        key = tuple(map(int, core.split(".")))
        name = entry["name"]
        if name not in latest or key > latest[name][0]:
            latest[name] = key, {tag}
        elif key == latest[name][0]:
            latest[name][1].add(tag)
    return {tag for _, tags in latest.values() for tag in tags}


# Unity source and assets shipped here, excluding documentation and package.json.
ASSET_TYPES = {".cs", ".asmdef", ".asmref", ".uxml", ".uss", ".shader",
               ".asset", ".prefab", ".mat", ".wav", ".png"}


class UnityIdentifiers:
    def __init__(self, current):
        self.latest = latest_stable(current)
        self.owners = {}
        self.paths = {}

    def check(self, tag, package, archive):
        local = {}

        def register(kind, value, name):
            key = kind, value
            location = f"{tag}/{name}"
            if key in local:
                raise ValueError(f"Duplicate {kind} {value} in {local[key]} and {location}")
            local[key] = location
            if tag in self.latest:
                owner, previous = self.owners.setdefault(key, (package, location))
                if owner != package:
                    raise ValueError(f"Duplicate {kind} {value} in {previous} and {location}")

        names = set(archive.namelist())
        for name in archive.namelist():
            if name.endswith("/") or any(part.endswith("~") for part in name.split("/")):
                continue
            if Path(name).suffix.lower() in ASSET_TYPES and name + ".meta" not in names:
                raise ValueError(f"Missing .meta: {tag}/{name}")
            if name.endswith(".meta"):
                matches = re.findall(rb"(?m)^guid: *([a-fA-F0-9]{32})[ \t\r]*$", archive.read(name))
                if len(matches) != 1:
                    raise ValueError(f"Expected one Unity GUID: {tag}/{name}")
                guid = matches[0].decode().lower()
                register("GUID", guid, name)
                # A move with its .meta is valid. An in-place upgrade must keep references.
                previous, old = self.paths.setdefault((package, name), (tag, guid))
                if old != guid:
                    raise ValueError(f"GUID changed between {previous} and {tag}: {name}")
            elif name.endswith(".asmdef"):
                register("assembly", json.loads(archive.read(name))["name"], name)


def verify_archive(entry, contents, identifiers=None):
    tag = f'{entry["name"]}-{entry["version"]}'
    if hashlib.sha256(contents).hexdigest() != entry["zipSHA256"]:
        raise ValueError(f"SHA-256 mismatch: {tag}")
    with zipfile.ZipFile(io.BytesIO(contents)) as archive:
        if archive.namelist().count("package.json") != 1:
            raise ValueError(f"Expected one root package.json: {tag}")
        if len(set(archive.namelist())) != len(archive.namelist()):
            raise ValueError(f"Duplicate ZIP member: {tag}")
        package = json.loads(archive.read("package.json"))
        if not isinstance(package, dict):
            raise ValueError(f"Expected an object in package.json: {tag}")
        metadata = {k: v for k, v in entry.items() if k not in ("url", "zipSHA256")}
        if package != metadata:
            fields = sorted(k for k in package.keys() | metadata.keys()
                            if k not in package or k not in metadata or package[k] != metadata[k])
            raise ValueError(f"ZIP package.json differs on {', '.join(fields)}: {tag}")
        if bad_member := archive.testzip():
            raise ValueError(f"Corrupt ZIP member {bad_member}: {tag}")
        if identifiers is not None:
            identifiers.check(tag, entry["name"], archive)


def check_zips(current, folder):
    identifiers = UnityIdentifiers(current)
    for tag, entry in current.items():
        verify_archive(entry, (folder / f"{tag}.zip").read_bytes(), identifiers)
    return len({current[tag]["name"] for tag in identifiers.latest})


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
        print(f"Verified {len(current)} ZIPs, GUID continuity and identifiers across {count} stable packages.")
