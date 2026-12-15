"""Synthetic offline fixtures; no devices, providers or application execution."""
from __future__ import annotations

import base64
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import plistlib
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).with_name("inspect_keyed_archive.py")
spec = importlib.util.spec_from_file_location("keyed_archive_under_test", SCRIPT)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def archive(fmt=plistlib.FMT_BINARY):
    ref = plistlib.UID if fmt == plistlib.FMT_BINARY else lambda n: {"CF$UID": n}
    value = {"$archiver": "NSKeyedArchiver", "$version": 100000,
             "$objects": ["$null", {"$class": ref(2), "next": ref(1), "shared": [ref(3), ref(3)],
                                       "missing": ref(99), "nil": ref(0)},
                          {"$classname": "Example", "$classes": ["Example", "NSObject"]},
                          {"data": b"\x00\xff", "date": datetime.datetime(2026, 1, 2),
                           "integer": 2**63+1, "real": float("nan"), "missingField": None}],
             "$top": {"root": ref(1), "UID": ref(3), "CF$UID": ref(3)}}
    # XML plist does not represent None.
    if fmt == plistlib.FMT_XML:
        del value["$objects"][3]["missingField"]
    return plistlib.dumps(value, fmt=fmt, sort_keys=False)


class KeyedArchiveTests(unittest.TestCase):
    def test_binary_identity_edges_and_inert_cycle(self):
        raw = archive()
        result = tool.inspect_bytes(raw)
        self.assertEqual(result["archive_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual([o["id"] for o in result["objects"]], [0, 1, 2, 3])
        node = result["objects"][1]
        self.assertEqual((node["class_name"], node["status"]), ("Example", "unknown-class"))
        refs = {tuple(r["path"]): r for r in result["references"] if r["source"] == 1}
        self.assertEqual(refs[("next",)]["target"], 1)
        self.assertEqual(refs[("shared", 0)]["target"], refs[("shared", 1)]["target"])
        self.assertEqual(refs[("missing",)]["status"], "unresolved")
        self.assertEqual(refs[("nil",)]["status"], "nil")
        self.assertEqual(result["objects"][0]["status"], "nil")

    def test_typed_data_date_nonfinite_and_large_integer(self):
        value = tool.inspect_bytes(archive())["objects"][3]["value"]
        self.assertEqual(base64.b64decode(value["data"]["base64"]), b"\x00\xff")
        self.assertEqual(value["date"]["value"], "2026-01-02T00:00:00Z")
        self.assertEqual(value["integer"]["decimal"], str(2**63+1))
        self.assertEqual(value["real"]["value"], "nan")
        json.dumps(value, allow_nan=False)

    def test_binary_uid_named_dictionary_is_ordinary(self):
        value = plistlib.loads(archive())
        value["$objects"].append({"UID": 1, "CF$UID": 2})
        result = tool.inspect_bytes(plistlib.dumps(value, fmt=plistlib.FMT_BINARY))
        self.assertEqual(result["objects"][-1]["value"], {"UID": 1, "CF$UID": 2})
        self.assertFalse(any(r["source"] == 4 for r in result["references"]))

    def test_xml_roots_named_uid_preserve_root_paths(self):
        result = tool.inspect_bytes(archive(plistlib.FMT_XML))
        roots = [r for r in result["references"] if r["source"] is None]
        self.assertEqual({tuple(r["path"]) for r in roots}, {("root",), ("UID",), ("CF$UID",)})
        one = tool.inspect_bytes(archive(plistlib.FMT_XML), root="CF$UID")
        self.assertEqual(list(one["roots"]), ["CF$UID"])
        self.assertEqual([r["path"] for r in one["references"] if r["source"] is None], [["CF$UID"]])

    def test_pagination_does_not_renumber_or_drop_totals(self):
        raw = archive()
        complete = tool.inspect_bytes(raw)
        page = tool.inspect_bytes(raw, offset=2, limit=1)
        self.assertEqual([o["id"] for o in page["objects"]], [2])
        self.assertEqual(page["next_offset"], 3)
        self.assertTrue(page["truncated"])
        self.assertEqual(page["total_references"], complete["total_references"])
        self.assertTrue(all(r["source"] in (None, 2) for r in page["references"]))
        self.assertEqual(tool.inspect_bytes(raw, offset=99)["next_offset"], None)

    def test_xml_negative_and_fractional_uid_are_malformed(self):
        value = plistlib.loads(archive(plistlib.FMT_XML))
        value["$objects"].extend([{"CF$UID": -1}, {"CF$UID": 1.5}, {"CF$UID": "ordinary"}])
        result = tool.inspect_bytes(plistlib.dumps(value))
        refs = [r for r in result["references"] if r["source"] in (4, 5)]
        self.assertEqual([r["status"] for r in refs], ["malformed", "malformed"])
        self.assertFalse(any(r["source"] == 6 for r in result["references"]))

    def test_unresolved_class_is_not_guessed(self):
        value = plistlib.loads(archive())
        value["$objects"][1]["$class"] = plistlib.UID(99)
        node = tool.inspect_bytes(plistlib.dumps(value, fmt=plistlib.FMT_BINARY))["objects"][1]
        self.assertEqual((node["class_name"], node["status"]), (None, "unresolved-class"))

    def test_wrong_kind_and_missing_root_fail(self):
        for raw in (b"NIBArchive\x00", plistlib.dumps({"Info": "ordinary"}), b"bplist00bad"):
            with self.subTest(raw=raw[:12]), self.assertRaises(tool.ArchiveError):
                tool.inspect_bytes(raw)
        with self.assertRaisesRegex(tool.ArchiveError, "root does not exist"):
            tool.inspect_bytes(archive(), root="absent")

    def test_raw_binary_container_cycle_rejected(self):
        raw = b"bplist00"+b"\xa1\x00"+b"\x08"+struct.pack(">6xBBQQQ", 1, 1, 1, 0, 10)
        with self.assertRaisesRegex(tool.ArchiveError, "container cycle"):
            tool.inspect_bytes(raw)

    def test_binary_invalid_reference_and_truncated_object_fail(self):
        for body in (b"\xa1\x01", b"\x4e"):
            raw = b"bplist00"+body+b"\x08"+struct.pack(">6xBBQQQ", 1, 1, 1, 0, 8+len(body))
            with self.subTest(body=body), self.assertRaises(tool.ArchiveError):
                tool.inspect_bytes(raw)

    def test_xml_duplicate_keys_entities_and_depth_fail(self):
        cases = [b'<plist><dict><key>x</key><integer>1</integer><key>x</key><integer>2</integer></dict></plist>',
                 b'<!DOCTYPE plist [<!ENTITY x "expanded">]><plist><string>&x;</string></plist>',
                 b'<plist>'+b'<array>'*130+b'<string>x</string>'+b'</array>'*130+b'</plist>']
        for raw in cases:
            with self.subTest(raw=raw[:40]), self.assertRaises(tool.ArchiveError):
                tool.inspect_bytes(raw)

    def test_utf16_xml_and_nonfinite_json(self):
        xml = archive(plistlib.FMT_XML).decode("utf-8").replace('encoding="UTF-8"', 'encoding="UTF-16"')
        self.assertEqual(tool.inspect_bytes(xml.encode("utf-16"))["total_objects"], 4)

    def test_input_value_and_projection_budgets(self):
        raw = archive()
        for name, budget, message in (("MAX_BYTES", 10, "8 MiB"), ("MAX_VALUES", 2, "budget"),
                                      ("MAX_OUTPUT", 1, "budget")):
            with mock.patch.object(tool, name, budget), self.subTest(name=name), self.assertRaisesRegex(tool.ArchiveError, message):
                tool.inspect_bytes(raw)
        for kwargs in ({"offset": -1}, {"limit": 0}, {"limit": 20001}):
            with self.assertRaises(tool.ArchiveError):
                tool.inspect_bytes(raw, **kwargs)

    def test_remote_paths_rejected_before_filesystem_access(self):
        with mock.patch.object(Path, "lstat", side_effect=AssertionError("filesystem accessed")):
            for raw in (r"\\server\share\sample", "//server/share/sample", "https://example.invalid/x"):
                with self.subTest(raw=raw), self.assertRaises(tool.ArchiveError):
                    tool.local_path(raw)

    def test_reference_path_expansion_fails_before_output_creation(self):
        with tempfile.TemporaryDirectory() as folder:
            sample = Path(folder)/"sample.plist"; sample.write_bytes(archive())
            output = Path(folder)/"new.json"
            # Simulate a cheap input with an expensive repeated reference-path projection.
            report = {"references": [{"path": ["long-key-"*50, i]} for i in range(10)]}
            with mock.patch.object(tool, "MAX_OUTPUT", 256), mock.patch.object(tool, "inspect_bytes", return_value=report):
                self.assertEqual(tool.main([str(sample), "--output", str(output)]), 1)
            self.assertFalse(output.exists())

    def test_cli_no_overwrite_json_and_source_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            sample = Path(folder)/"sample.plist"
            report = Path(folder)/"report.json"
            raw = archive(); sample.write_bytes(raw)
            command = [sys.executable, "-X", "utf8", str(SCRIPT), str(sample), "--output", str(report)]
            first = subprocess.run(command, capture_output=True, timeout=10)
            self.assertEqual(first.returncode, 0, first.stderr)
            before = report.read_bytes()
            self.assertEqual(json.loads(before)["archive_sha256"], hashlib.sha256(raw).hexdigest())
            second = subprocess.run(command, capture_output=True, timeout=10)
            self.assertEqual(second.returncode, 1)
            self.assertIn(b"FileExistsError", second.stderr)
            self.assertEqual(report.read_bytes(), before)
            self.assertEqual(sample.read_bytes(), raw)


if __name__ == "__main__":
    unittest.main()
