"""Bounded host-only Frida message/binary receiver; imports no Frida/device modules.

``data=None`` means no binary attachment; ``b''`` is a real empty attachment.
Attachments are hash/length only unless an explicitly new project-local output
directory was supplied. That directory is created on the first accepted binary.
Path checks are not a filesystem transaction or an immutable snapshot guarantee.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import threading

SCHEMA = "ios.frida.binary-receiver.v1"


class ReceiverError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class Limits:
    """Caller may narrow budgets, not remove hard upper bounds."""
    _BOUNDS = {
        "max_messages": (256, 1, 4096),
        "max_blob_bytes": (1024 * 1024, 0, 8 * 1024 * 1024),
        "max_total_binary_bytes": (8 * 1024 * 1024, 0, 64 * 1024 * 1024),
        "max_metadata_bytes": (32 * 1024, 128, 128 * 1024),
        "max_stored_json_bytes": (512 * 1024, 1024, 4 * 1024 * 1024),
        "max_record_wire_bytes": (60 * 1024, 1024, 60 * 1024),
        "max_snapshot_bytes": (128 * 1024, 2048, 256 * 1024),
        "max_depth": (12, 1, 32),
        "max_nodes": (2048, 1, 16384),
        "max_scalar_bytes": (16 * 1024, 1, 128 * 1024),
    }

    def __init__(self, **overrides):
        if set(overrides) - set(self._BOUNDS):
            raise ReceiverError("E_LIMIT", "unknown receiver budget")
        for name, (default, low, high) in self._BOUNDS.items():
            value = overrides.get(name, default)
            if type(value) is not int or not low <= value <= high:
                raise ReceiverError("E_LIMIT", "invalid receiver budget: " + name)
            setattr(self, name, value)

    def as_dict(self):
        return {name: getattr(self, name) for name in self._BOUNDS}


def _json_bytes(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def _buffer_bytes(value, maximum: int) -> bytes:
    if type(value) is bytes:
        length = len(value)
    elif type(value) is bytearray:
        length = len(value)
    elif type(value) is memoryview:
        try:
            length = value.nbytes
        except ValueError as exc:
            raise ReceiverError("E_BINARY_TYPE", "released binary view") from exc
    else:
        raise ReceiverError("E_BINARY_TYPE", "expected bytes, bytearray or memoryview")
    if length > maximum:
        raise ReceiverError("E_BINARY_LIMIT", "binary byte budget exceeded")
    return value if type(value) is bytes else bytes(value)


def encode_typed(value, *, limits: Limits | None = None):
    """Encode values without bytes/float/integer ambiguity or user-tag collisions.

    Every node is tagged, including ordinary dicts. Buffer values normalize to
    bytes while recording source_type; object identity/strides are not retained.
    Only built-in data types are accepted; no arbitrary __str__/JSON hooks run.
    """
    budget = limits or Limits()
    nodes = 0
    scalar_bytes = 0
    active = set()

    def scalar(text):
        nonlocal scalar_bytes
        if len(text) > budget.max_scalar_bytes:
            raise ReceiverError("E_METADATA_LIMIT", "metadata scalar byte budget exceeded")
        try:
            count = len(text.encode("utf-8"))
        except UnicodeError as exc:
            raise ReceiverError("E_METADATA_ENCODING", "metadata contains invalid Unicode") from exc
        if count > budget.max_scalar_bytes:
            raise ReceiverError("E_METADATA_LIMIT", "metadata scalar byte budget exceeded")
        scalar_bytes += count
        if scalar_bytes > budget.max_metadata_bytes:
            raise ReceiverError("E_METADATA_LIMIT", "metadata byte budget exceeded")
        return text

    def walk(item, depth):
        nonlocal nodes, scalar_bytes
        nodes += 1
        if nodes > budget.max_nodes or depth > budget.max_depth:
            raise ReceiverError("E_METADATA_LIMIT", "metadata node/depth budget exceeded")
        kind = type(item)
        if item is None:
            return {"type": "null"}
        if kind is bool:
            return {"type": "bool", "value": item}
        if kind is int:
            if item.bit_length() > 1024:
                raise ReceiverError("E_METADATA_LIMIT", "metadata integer budget exceeded")
            return {"type": "int", "decimal": scalar(str(item))}
        if kind is float:
            if not math.isfinite(item):
                raise ReceiverError("E_METADATA_VALUE", "non-finite metadata number")
            return {"type": "float", "hex": item.hex()}
        if kind is str:
            return {"type": "str", "value": scalar(item)}
        if kind in (bytes, bytearray, memoryview):
            data = _buffer_bytes(item, budget.max_scalar_bytes)
            scalar_bytes += len(data)
            if scalar_bytes > budget.max_metadata_bytes:
                raise ReceiverError("E_METADATA_LIMIT", "metadata byte budget exceeded")
            return {"type": "bytes", "source_type": kind.__name__, "encoding": "base64",
                    "length": len(data), "data": base64.b64encode(data).decode("ascii")}
        if kind not in (list, tuple, dict):
            raise ReceiverError("E_METADATA_TYPE", "unsupported metadata type")
        identity = id(item)
        if identity in active:
            raise ReceiverError("E_METADATA_CYCLE", "metadata cycle")
        if len(item) > budget.max_nodes:
            raise ReceiverError("E_METADATA_LIMIT", "metadata container budget exceeded")
        active.add(identity)
        try:
            if kind is dict:
                pairs = []
                for key, entry in item.items():
                    if type(key) is not str:
                        raise ReceiverError("E_METADATA_TYPE", "metadata dict keys must be strings")
                    pairs.append([scalar(key), walk(entry, depth + 1)])
                return {"type": "dict", "items": pairs}
            return {"type": "list" if kind is list else "tuple",
                    "items": [walk(entry, depth + 1) for entry in item]}
        finally:
            active.remove(identity)

    result = walk(value, 0)
    if len(_json_bytes(result)) > budget.max_metadata_bytes:
        raise ReceiverError("E_METADATA_LIMIT", "encoded metadata byte budget exceeded")
    return result


def _checked_path(raw) -> Path:
    try:
        value = os.fspath(raw)
    except TypeError as exc:
        raise ReceiverError("E_PATH", "expected a local path") from exc
    if not isinstance(value, str) or not value or len(value) > 4096 or "\x00" in value:
        raise ReceiverError("E_PATH", "invalid local path")
    if value.startswith(("\\\\", "//")) or "://" in value:
        raise ReceiverError("E_PATH", "URL/UNC/device paths are not accepted")
    colon_tail = value[2:] if len(value) > 1 and value[1] == ":" else value
    if ":" in colon_tail:
        raise ReceiverError("E_PATH", "alternate data streams are not accepted")
    path = Path(os.path.abspath(value))
    _check_components(path)
    return path


def _check_components(path: Path):
    for component in (*reversed(path.parents), path):
        try:
            info = component.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ReceiverError("E_PATH", "symlink/reparse path is not accepted")


class MessageReceiver:
    """Thread-safe bounded callback and paged immutable-copy observation API."""
    def __init__(self, project_root, output_dir=None, *, limits: Limits | None = None):
        self.limits = limits or Limits()
        if type(self.limits) is not Limits:
            raise ReceiverError("E_LIMIT", "limits must be Limits")
        self.project_root = _checked_path(project_root)
        if not self.project_root.is_dir():
            raise ReceiverError("E_PATH", "project root must be an existing local directory")
        self.output_dir = None
        self._directory_identity = None
        if output_dir is not None and output_dir != "":
            try:
                raw = os.fspath(output_dir)
            except TypeError as exc:
                raise ReceiverError("E_PATH", "expected a local output path") from exc
            if not isinstance(raw, str):
                raise ReceiverError("E_PATH", "output path must be text")
            candidate = Path(raw)
            if candidate.drive and not candidate.is_absolute():
                raise ReceiverError("E_PATH", "drive-relative output paths are ambiguous")
            # Validate the spelling before joining; URL/ADS must not become names.
            _checked_path(raw)
            self.output_dir = _checked_path(candidate if candidate.is_absolute() else self.project_root / candidate)
            try:
                inside = os.path.commonpath((self.project_root, self.output_dir)) == str(self.project_root)
            except ValueError:
                inside = False
            if not inside or self.output_dir == self.project_root:
                raise ReceiverError("E_PATH", "binary output must be below project root")
            if self.output_dir.exists():
                raise ReceiverError("E_OUTPUT_EXISTS", "binary output directory must not exist")
            if not self.output_dir.parent.is_dir():
                raise ReceiverError("E_PATH", "binary output parent must already exist")
        self._lock = threading.RLock()
        self._records = []
        self._stored_json_bytes = 0
        self._closed = False
        self._stopped = False
        self._last_error = None
        self._counts = {"received": 0, "accepted": 0, "rejected": 0, "dropped": 0,
                        "late_dropped": 0, "binary_messages": 0, "binary_bytes": 0,
                        "persisted_blobs": 0, "persisted_bytes": 0}

    def _directory(self):
        _check_components(self.output_dir)
        if self._directory_identity is None:
            self.output_dir.mkdir(mode=0o700)
            info = self.output_dir.lstat()
            self._directory_identity = (info.st_dev, info.st_ino)
        info = self.output_dir.lstat()
        if not stat.S_ISDIR(info.st_mode) or (info.st_dev, info.st_ino) != self._directory_identity:
            raise ReceiverError("E_OUTPUT_CHANGED", "owned output directory identity changed")

    def _persist(self, seq, data):
        self._directory()
        destination = self.output_dir / f"blob-{seq:06d}.bin"
        relative = destination.relative_to(self.project_root).as_posix()
        identity = None
        try:
            descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                                 getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                opened = os.fstat(stream.fileno())
                identity = (opened.st_dev, opened.st_ino)
                if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
                    raise ReceiverError("E_BINARY_WRITE", "owned binary is not a private regular file")
                if stream.write(data) != len(data):
                    raise ReceiverError("E_BINARY_WRITE", "short binary write")
                stream.flush()
                os.fsync(stream.fileno())
            _check_components(destination)
            current = destination.lstat()
            if (current.st_dev, current.st_ino) != identity or current.st_size != len(data):
                raise ReceiverError("E_BINARY_WRITE", "binary changed before verification")
            digest = hashlib.sha256()
            with destination.open("rb") as stream:
                count = 0
                while True:
                    block = stream.read(min(64 * 1024, len(data) - count + 1))
                    if not block:
                        break
                    count += len(block)
                    if count > len(data):
                        raise ReceiverError("E_BINARY_WRITE", "binary grew before verification")
                    digest.update(block)
            if count != len(data) or digest.hexdigest() != hashlib.sha256(data).hexdigest():
                raise ReceiverError("E_BINARY_WRITE", "binary verification failed")
            return relative
        except (OSError, ReceiverError) as exc:
            retained = False
            if identity is not None:
                try:
                    current = destination.lstat()
                    if (current.st_dev, current.st_ino) == identity:
                        destination.unlink()
                    else:
                        retained = True
                except FileNotFoundError:
                    pass
                except OSError:
                    retained = True
            failure = ReceiverError("E_BINARY_WRITE", "binary artifact was not persisted")
            failure.partial_path = relative if retained else None
            raise failure from exc

    def _reject(self, seq, code, *, partial_path=None):
        self._counts["rejected"] += 1
        self._stopped = True
        self._last_error = {"code": code, "seq": seq}
        if partial_path:
            self._last_error.update(partial_path=partial_path, partial_file_retained=True)
        return {"ok": False, "error": dict(self._last_error)}

    def receive(self, message, data=None):
        """Callback never executes payloads or trusts payload paths; errors are recorded."""
        with self._lock:
            self._counts["received"] += 1
            seq = self._counts["received"]
            if self._closed:
                self._counts["late_dropped"] += 1
                return {"ok": False, "error": {"code": "E_CLOSED", "seq": seq}}
            if self._stopped:
                self._counts["dropped"] += 1
                return {"ok": False, "error": {"code": "E_STOPPED", "seq": seq}}
            if len(self._records) >= self.limits.max_messages:
                return self._reject(seq, "E_MESSAGE_LIMIT")
            try:
                typed = encode_typed(message, limits=self.limits)
                attachment = {"present": data is not None}
                binary = None
                if data is not None:
                    binary = _buffer_bytes(data, self.limits.max_blob_bytes)
                    if self._counts["binary_bytes"] + len(binary) > self.limits.max_total_binary_bytes:
                        raise ReceiverError("E_BINARY_TOTAL", "total binary byte budget exceeded")
                    attachment.update(length=len(binary), sha256=hashlib.sha256(binary).hexdigest(),
                                      persisted=False, raw_returned=False)
                record = {"seq": seq, "message": typed, "binary": attachment}
                # Reserve the path representation and record budget before any filesystem write.
                if binary is not None and self.output_dir is not None:
                    prospective = self.output_dir / f"blob-{seq:06d}.bin"
                    attachment.update(path=prospective.relative_to(self.project_root).as_posix(), persisted=True)
                record_bytes = len(_json_bytes(record))
                # The process protocol uses ensure_ascii=True. Bound that exact
                # representation before persistence, including control-character
                # expansion, so a blob never commits without a pageable index.
                wire_bytes = len(json.dumps(record, ensure_ascii=True, allow_nan=False,
                                            separators=(",", ":")).encode("utf-8"))
                if wire_bytes > self.limits.max_record_wire_bytes:
                    raise ReceiverError("E_RECORD_WIRE_BUDGET", "record exceeds private protocol page budget")
                if self._stored_json_bytes + record_bytes > self.limits.max_stored_json_bytes:
                    raise ReceiverError("E_STORAGE_LIMIT", "stored metadata byte budget exceeded")
                if binary is not None and self.output_dir is not None:
                    attachment["path"] = self._persist(seq, binary)
                self._records.append(record)
                self._stored_json_bytes += record_bytes
                self._counts["accepted"] += 1
                if binary is not None:
                    self._counts["binary_messages"] += 1
                    self._counts["binary_bytes"] += len(binary)
                    if self.output_dir is not None:
                        self._counts["persisted_blobs"] += 1
                        self._counts["persisted_bytes"] += len(binary)
                return json.loads(_json_bytes({"ok": True, "record": record}))
            except ReceiverError as exc:
                return self._reject(seq, exc.code, partial_path=getattr(exc, "partial_path", None))
            except (OSError, UnicodeError, ValueError, TypeError, OverflowError):
                return self._reject(seq, "E_RECEIVE")

    def snapshot(self, after_seq=0, limit=100):
        """Bounded page; counters remain truthful when records do not fit a page."""
        if type(after_seq) is not int or after_seq < 0 or type(limit) is not int or not 1 <= limit <= 4096:
            raise ReceiverError("E_PAGE", "invalid receiver page")
        with self._lock:
            result = {"schema": SCHEMA, "closed": self._closed, "stopped": self._stopped,
                      "counts": dict(self._counts), "last_error": self._last_error,
                      "persistence_requested": self.output_dir is not None,
                      "stored_json_bytes": self._stored_json_bytes, "records": [],
                      "after_seq": after_seq, "next_after_seq": after_seq, "has_more": False,
                      "truncated": False, "no_device_checks": True}
            selected = [record for record in self._records if record["seq"] > after_seq]
            for record in selected[:limit]:
                result["records"].append(record)
                result["next_after_seq"] = record["seq"]
                if len(_json_bytes(result)) + 128 > self.limits.max_snapshot_bytes:
                    result["records"].pop()
                    result["next_after_seq"] = result["records"][-1]["seq"] if result["records"] else after_seq
                    if not result["records"]:
                        result["page_error"] = {"code": "E_SNAPSHOT_RECORD", "seq": record["seq"]}
                    break
            result["has_more"] = any(record["seq"] > result["next_after_seq"] for record in selected)
            result["truncated"] = result["has_more"]
            payload = _json_bytes(result)
            if len(payload) > self.limits.max_snapshot_bytes:
                raise ReceiverError("E_SNAPSHOT_LIMIT", "receiver envelope byte budget exceeded")
            return json.loads(payload)

    def close(self):
        """Freeze accepted records/writes. Late-call counters remain observable."""
        with self._lock:
            self._closed = True
            return self.snapshot()
