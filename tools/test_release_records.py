import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import check_release_records as records


def make_entry(name="sample", version="0.1.0"):
    return {"name": f"com.jenitool.{name}", "version": version, "url": "example.zip", "zipSHA256": "0" * 64}


def catalog(entry):
    return {entry["name"]: {"versions": {entry["version"]: entry}}}, [entry]


class ReleaseRecords(unittest.TestCase):
    def test_manifest_must_match_once(self):
        index, rows = catalog(make_entry())
        for candidate in ([], rows * 2, [dict(rows[0], url="other.zip")]):
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                records.entries(index, candidate)

    def test_historical_tag_points_at_parent_of_record(self):
        contents = catalog(make_entry())
        current = records.entries(*contents)
        tag = next(iter(current))
        with patch.object(records, "git", return_value="parent") as git, \
                patch.object(records, "catalog_at", return_value=contents) as load:
            records.check_history(current, {tag: "published"})
            git.assert_any_call("rev-parse", "--verify", "published^")
            load.assert_called_once_with("published")

    def test_moved_tag_is_reported(self):
        current = records.entries(*catalog(make_entry()))
        with patch.object(records, "git", side_effect=["moved", "parent"]), \
                self.assertRaisesRegex(ValueError, "Historical tag moved"):
            records.check_history(current, {next(iter(current)): "published"})

    def test_new_tag_must_contain_release(self):
        current = records.entries(*catalog(make_entry()))
        with patch.object(records, "git", return_value="tagged"), \
                patch.object(records, "catalog_at", return_value=catalog(make_entry(version="0.0.9"))), \
                self.assertRaisesRegex(ValueError, "Release differs"):
            records.check_history(current, {})

    def test_latest_stable_uses_numeric_order(self):
        versions = ["0.1.9", "0.1.10", "0.2.0-rc.1"]
        self.assertEqual(records.latest_stable({v: make_entry(version=v) for v in versions}), {"0.1.10"})

    def make_archive(self, folder, name, version, guid, assembly):
        tag = f"com.jenitool.{name}-{version}"
        entry = make_entry(name, version)
        path = folder / f"{tag}.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("package.json", json.dumps({"name": entry["name"], "version": version}))
            archive.writestr("Example.asmdef", json.dumps({"name": assembly}))
            archive.writestr("Example.asmdef.meta", "guid: " + guid + "\r\n")
        entry["zipSHA256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        return {tag: entry}

    def test_reusing_identifiers_across_versions_is_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            one = self.make_archive(folder, "one", "1.0.0", "a" * 32, "One")
            two = self.make_archive(folder, "one", "1.0.1", "a" * 32, "One")
            self.assertEqual(records.check_zips(one | two, folder), 1)

    def test_cross_package_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            one = self.make_archive(folder, "one", "1.0.0", "a" * 32, "One")
            for guid, name, kind in [("A", "Two", "GUID"), ("b", "One", "assembly")]:
                two = self.make_archive(folder, "two", "1.0.0", guid * 32, name)
                with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, f"Duplicate {kind}"):
                    records.check_zips(one | two, folder)


class PackageContinuity(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def zip_entry(self, version, *files, name="one"):
        tag = f"com.jenitool.{name}-{version}"
        entry = make_entry(name, version)
        path = self.folder / f"{tag}.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("package.json", json.dumps({"name": entry["name"], "version": version}))
            for filename, guid in files:
                archive.writestr(filename, "// sample")
                if guid is not None:
                    archive.writestr(filename + ".meta", "guid: " + guid * 32)
        entry["zipSHA256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        return {tag: entry}

    def test_changed_guid_at_same_path_is_reported_in_any_order(self):
        before = self.zip_entry("1.0.0", ("Editor/Tool.cs", "a"))
        after = self.zip_entry("1.1.0", ("Editor/Tool.cs", "b"))
        for entries in (before | after, after | before):
            with self.assertRaisesRegex(ValueError, "GUID changed.*Editor/Tool.cs"):
                records.check_zips(entries, self.folder)

    def test_file_move_with_its_meta_keeps_identity(self):
        old = self.zip_entry("1.0.0", ("Before.cs", "a"))
        new = self.zip_entry("1.1.0", ("After.cs", "A"))
        self.assertEqual(records.check_zips(old | new, self.folder), 1)

    def test_missing_script_meta_is_reported_on_an_old_version(self):
        before = self.zip_entry("1.0.0", ("Editor/Tool.cs", None))
        after = self.zip_entry("1.1.0", ("Editor/Tool.cs", "a"))
        with self.assertRaisesRegex(ValueError, "Missing .meta.*Editor/Tool.cs"):
            records.check_zips(before | after, self.folder)

    def test_repeated_identifiers_in_one_archive_are_reported(self):
        old = self.zip_entry("1.0.0", ("First.cs", "a"), ("Second.cs", "a"))
        current = self.zip_entry("1.1.0", ("First.cs", "a"))
        with self.assertRaisesRegex(ValueError, "Duplicate GUID"):
            records.check_zips(old | current, self.folder)

    def test_build_metadata_does_not_exclude_a_stable_release(self):
        first = self.zip_entry("1.0.0+build.42", ("Tool.cs", "a"))
        second = self.zip_entry("1.0.0", ("Other.cs", "a"), name="two")
        with self.assertRaisesRegex(ValueError, "Duplicate GUID"):
            records.check_zips(first | second, self.folder)

    def test_prerelease_does_not_hide_the_stable_release(self):
        one = self.zip_entry("1.0.0", ("Tool.cs", "a"))
        rc = self.zip_entry("1.1.0-rc.1+build.42", ("Preview.cs", "b"))
        two = self.zip_entry("1.0.0", ("Other.cs", "b"), name="two")
        self.assertEqual(records.check_zips(one | rc | two, self.folder), 2)
