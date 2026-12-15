#!/usr/bin/env python3
"""Offline NSKeyedArchiver object/UID inspection; no class loading or device access.

The graph contract is adapted from REA commit
21650455a9c90a26e725c3505a3c17054cc4516c:
src/domain/apple/keyedArchive.ts and src/artifacts/apple/KeyedArchiveReader.ts.
This is a bounded Python implementation, not the REA parser/MCP or a full port.

MIT License -- Copyright (c) 2026 morluto
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:
The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.
THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
from __future__ import annotations

import argparse
import base64
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import plistlib
import stat
import struct
import sys
from xml.parsers import expat

MAX_BYTES = 8 * 1024 * 1024
MAX_OBJECTS = 100_000
MAX_VALUES = 200_000
MAX_DEPTH = 128
MAX_OUTPUT = 32 * 1024 * 1024


class ArchiveError(ValueError):
    """A named local format/input/coverage error, never an empty success."""


class UniqueDictionary(dict):
    def __setitem__(self, key, value):
        if not isinstance(key, str):
            raise ArchiveError("Property-list dictionary key is not a string")
        if key in self:
            raise ArchiveError("Duplicate property-list dictionary key")
        super().__setitem__(key, value)


def _binary_preflight(data):
    """Check allocations and raw container graph before plistlib decodes it."""
    if len(data) < 40:
        raise ArchiveError("Truncated binary plist")
    off_size, ref_size, count, top, table = struct.unpack(">6xBBQQQ", data[-32:])
    if (off_size not in (1, 2, 4, 8) or ref_size not in (1, 2, 4, 8)
            or not 0 < count <= MAX_OBJECTS or top >= count
            or table < 8 or table + count * off_size != len(data) - 32):
        raise ArchiveError("Unsupported or invalid binary plist trailer/budget")
    offsets = [int.from_bytes(data[table+i*off_size:table+(i+1)*off_size], "big")
               for i in range(count)]
    graph = []
    total_refs = 0
    for pos in offsets:
        if not 8 <= pos < table:
            raise ArchiveError("Binary object offset outside object table")
        tag = data[pos]
        high, low = tag >> 4, tag & 15
        cursor = pos + 1
        size = low
        if high in (4, 5, 6, 10, 13) and low == 15:
            if cursor >= table or data[cursor] >> 4 != 1 or data[cursor] & 15 > 3:
                raise ArchiveError("Malformed binary plist extended length")
            width = 1 << (data[cursor] & 15)
            cursor += 1
            if cursor + width > table:
                raise ArchiveError("Truncated binary plist extended length")
            size = int.from_bytes(data[cursor:cursor+width], "big")
            cursor += width
        refs = []
        if tag in (0, 8, 9, 15):
            width = 0
        elif high == 1 and low <= 4:
            width = 1 << low
        elif tag in (0x22, 0x23, 0x33):
            width = 4 if tag == 0x22 else 8
        elif high in (4, 5, 6):
            width = size * (2 if high == 6 else 1)
        elif high == 8 and low <= 7:
            width = low + 1
        elif high in (10, 13):
            ref_count = size * (2 if high == 13 else 1)
            total_refs += ref_count
            if total_refs > MAX_VALUES:
                raise ArchiveError("Binary plist reference budget exceeded")
            width = ref_count * ref_size
            if cursor + width > table:
                raise ArchiveError("Binary container references exceed object table")
            refs = [int.from_bytes(data[i:i+ref_size], "big")
                    for i in range(cursor, cursor+width, ref_size)]
            if any(ref >= count for ref in refs):
                raise ArchiveError("Binary plist reference outside object table")
        else:
            raise ArchiveError(f"Unsupported binary plist marker 0x{tag:02x}")
        if cursor + width > table:
            raise ArchiveError("Truncated binary plist object")
        graph.append(refs)
    # Raw plist container cycles are not archive UID cycles. Reject the former;
    # UIDs are inert scalar tokens, and their shared/cyclic graph remains intact.
    state, height = {}, {}
    pending = [(top, False)]
    while pending:
        current, leaving = pending.pop()
        if leaving:
            height[current] = 1 + max((height[x] for x in graph[current]), default=0)
            if height[current] > MAX_DEPTH:
                raise ArchiveError("Binary plist nesting budget exceeded")
            state[current] = 2
        elif state.get(current) == 1:
            raise ArchiveError("Raw binary plist container cycle")
        elif state.get(current) != 2:
            state[current] = 1
            if len(state) > MAX_OBJECTS:
                raise ArchiveError("Binary plist object budget exceeded")
            pending.append((current, True))
            pending.extend((ref, False) for ref in reversed(graph[current]))


def _xml_preflight(data):
    parser = expat.ParserCreate()
    depth = count = 0

    def start(_name, _attrs):
        nonlocal depth, count
        depth += 1
        count += 1
        if depth > MAX_DEPTH or count > MAX_VALUES:
            raise ArchiveError("XML plist structure budget exceeded")

    def end(_name):
        nonlocal depth
        depth -= 1

    def entity(*_args):
        raise ArchiveError("XML entity declarations are unsupported")

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.EntityDeclHandler = entity
    parser.ExternalEntityRefHandler = lambda *_: 0
    parser.Parse(data, True)


def inspect_bytes(data, *, root=None, offset=0, limit=1000):
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 20_000:
        raise ArchiveError("offset must be nonnegative; limit must be 1..20000")
    if len(data) > MAX_BYTES:
        raise ArchiveError("Input exceeds 8 MiB")
    if data.startswith(b"NIBArchive"):
        raise ArchiveError("Compiled NIBArchive is unsupported; this tool reads Foundation keyed plists only")
    binary = data.startswith(b"bplist00")
    try:
        (_binary_preflight if binary else _xml_preflight)(data)
        archive = plistlib.loads(data, dict_type=UniqueDictionary)
    except (plistlib.InvalidFileException, expat.ExpatError, OverflowError, RecursionError,
            struct.error, UnicodeError, IndexError) as error:
        raise ArchiveError(f"Malformed or unsupported plist: {type(error).__name__}") from error
    if not isinstance(archive, dict) or archive.get("$archiver") != "NSKeyedArchiver":
        raise ArchiveError("Not an NSKeyedArchiver archive")
    table, top = archive.get("$objects"), archive.get("$top")
    if not isinstance(table, list) or not 1 <= len(table) <= MAX_OBJECTS:
        raise ArchiveError("Missing/empty/over-budget $objects table")
    if not isinstance(top, dict) or not top:
        raise ArchiveError("Missing/empty $top roots")
    if root is not None and root not in top:
        raise ArchiveError("Selected $top root does not exist")
    roots = top if root is None else {root: top[root]}
    references, values = [], 0
    projected_bytes = 0

    def uid(value):
        if isinstance(value, plistlib.UID):
            return True, value.data
        if (not binary and isinstance(value, dict) and set(value) == {"CF$UID"}
                and type(value["CF$UID"]) in (int, float)):
            return True, value["CF$UID"]
        return False, None

    def project(value, source, path, active):
        nonlocal values, projected_bytes
        values += 1
        if values > MAX_VALUES or len(path) > MAX_DEPTH:
            raise ArchiveError("Expanded value/nesting budget exceeded")
        is_uid, target = uid(value)
        if is_uid:
            valid = type(target) is int and 0 <= target <= (1 << 64) - 1
            status = ("malformed" if not valid else "unresolved" if target >= len(table)
                      else "nil" if target == 0 and table[0] == "$null" else "resolved")
            raw = ({"$plist_type": "uid", "value": str(target)} if binary
                   else {"CF$UID": project(target, source, path+["CF$UID"], active)})
            references.append({"source": source, "path": path, "target": target if valid else None,
                               "status": status, "raw": raw})
            return raw
        if isinstance(value, (dict, list)):
            if id(value) in active:
                raise ArchiveError("Raw plist container cycle")
            active = active | {id(value)}
            if isinstance(value, list):
                return [project(child, source, path+[i], active) for i, child in enumerate(value)]
            projected_bytes += sum(len(key.encode("utf-8")) for key in value)
            if projected_bytes > MAX_OUTPUT:
                raise ArchiveError("Projected data budget exceeded")
            return {key: project(child, source, path+[key], active) for key, child in value.items()}
        if isinstance(value, bytes):
            projected_bytes += ((len(value)+2)//3)*4
            answer = {"$plist_type": "data", "base64": base64.b64encode(value).decode("ascii")}
        elif isinstance(value, datetime.datetime):
            answer = {"$plist_type": "date", "value": value.isoformat()+"Z"}
        elif type(value) is int and abs(value) > (1 << 53) - 1:
            answer = {"$plist_type": "integer", "decimal": str(value)}
        elif isinstance(value, float) and not math.isfinite(value):
            answer = {"$plist_type": "real", "value": repr(value)}
        else:
            answer = value
            if isinstance(value, str):
                projected_bytes += len(value.encode("utf-8"))
        if projected_bytes > MAX_OUTPUT:
            raise ArchiveError("Projected data budget exceeded")
        return answer

    # Root names can themselves be UID/CF$UID. The $top dictionary is not a token.
    projected_roots = {key: project(value, None, [key], set()) for key, value in roots.items()}
    objects = []
    for index, value in enumerate(table):
        fields = value if isinstance(value, dict) else {}
        has_class = "$class" in fields
        is_uid, class_index = uid(fields.get("$class"))
        class_id = class_index if is_uid and type(class_index) is int and class_index >= 0 else None
        descriptor = table[class_id] if class_id is not None and class_id < len(table) else None
        class_name = descriptor.get("$classname") if isinstance(descriptor, dict) else None
        class_name = class_name if isinstance(class_name, str) else None
        is_nil = index == 0 and value == "$null"
        kind = ("nil" if is_nil else "array" if isinstance(value, list) else
                "scalar" if not isinstance(value, dict) else "class-descriptor"
                if isinstance(fields.get("$classname"), str) else "archived-object"
                if has_class else "dictionary")
        objects.append({"id": index, "kind": kind, "class_id": class_id, "class_name": class_name,
                        "status": "nil" if is_nil else "unresolved-class" if has_class and class_name is None
                        else "unknown-class" if has_class else "observed",
                        "value": project(value, index, [], set())})
    page = objects[offset:offset+limit]
    ids = {node["id"] for node in page}
    return {"schema_version": 1, "evidence_kind": "local-static-keyed-archive",
            "archive_sha256": hashlib.sha256(data).hexdigest(), "archive_bytes": len(data),
            "archive_format": "binary-plist" if binary else "xml-plist",
            "roots": projected_roots, "objects": page,
            "references": [ref for ref in references if ref["source"] is None or ref["source"] in ids],
            "total_objects": len(table), "total_references": len(references), "offset": offset,
            "next_offset": offset+len(page) if offset+len(page) < len(table) else None,
            "truncated": len(page) != len(table),
            "limitations": ["Archive classes are never instantiated; names and fields do not establish class semantics.",
                            "UID cycles/sharing are retained, not recursively expanded; UID 0 nil cannot distinguish conditional references.",
                            "Root selection changes $top only; pagination preserves original object IDs and does not imply reachable-only coverage.",
                            "No IPA extraction, compiled NIBArchive, Mach-O/dyld analysis, decryption, signature trust or device/runtime verification."]}


def local_path(raw):
    # Reject remote/extended filesystem syntax before any filesystem access.
    if raw.startswith(("\\\\", "//")) or "://" in raw:
        raise ArchiveError("Only local filesystem paths are supported")
    path = Path(os.path.abspath(raw))
    for component in (*reversed(path.parents), path):
        try:
            facts = component.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(facts.st_mode) or getattr(facts, "st_file_attributes", 0) & 0x400:
            raise ArchiveError("Symlink/reparse paths are unsupported; select the local regular file directly")
    return path


def encode_report(report):
    """Bound serialized expansion (including repeated reference paths) before publish."""
    chunks, size = [], 0
    encoder = json.JSONEncoder(ensure_ascii=False, allow_nan=False, indent=2)
    for chunk in encoder.iterencode(report):
        data = chunk.encode("utf-8")
        size += len(data)
        if size + 1 > MAX_OUTPUT:
            raise ArchiveError("Serialized report exceeds output budget; choose a smaller page")
        chunks.append(data)
    chunks.append(b"\n")
    return b"".join(chunks)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("path", help="Existing local NSKeyedArchiver plist")
    parser.add_argument("--root", help="Exact named $top root")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=1000)
    parser.add_argument("--output", help="New local JSON path; existing files are never overwritten")
    args = parser.parse_args(argv)
    try:
        source = local_path(args.path)
        if not stat.S_ISREG(source.stat().st_mode):
            raise ArchiveError("Input is not a regular file")
        with source.open("rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ArchiveError("Input is not a regular file")
            data = stream.read(MAX_BYTES+1)
        report = inspect_bytes(data, root=args.root, offset=args.offset, limit=args.limit)
        report["source_path"] = str(source)
        payload = encode_report(report)
        if args.output:
            with local_path(args.output).open("xb") as stream:
                stream.write(payload)
        else:
            sys.stdout.buffer.write(payload)
        return 0
    except (OSError, ValueError, TypeError, RecursionError) as error:
        print(json.dumps({"ok": False, "error": type(error).__name__, "message": str(error)},
                         ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
