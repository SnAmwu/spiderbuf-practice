#!/usr/bin/env python3
"""Own one isolated Python worker; bound its IPC and reap only that child.

This stdlib module does not import Frida, start a relay, scan processes, or connect
to a device. The fixed ``frida`` entry is only executed by an explicit start().
OS process containment is not evidence of remote detach/unload completion. A
cooperative stop is attempted first; terminate/kill target only the stored Popen
object, never a caller-supplied PID, process group, or process tree.

Protocol: initial request and later commands are UTF-8 JSON objects, one per line.
The child sends JSON objects in the same framing; type=ready marks protocol ready.
Events are bounded, non-consuming pages of {cursor, event}; freeze refuses late
events while readers keep draining. Input writes run on a separate bounded queue
so an unread child stdin cannot indefinitely block stop(). No child text reaches
the parent's stdout/stderr. Child stderr is counted/hashed but never returned.

The --fixture entry is a fixed local test program, not a generic command runner.
It never imports Frida or contacts a device. It is not an operating-system sandbox:
trusted entry code must not spawn descendants; only this direct child is owned.
"""
from __future__ import annotations

from collections import deque
import hashlib
import json
import math
import os
from pathlib import Path
import queue
import re
import stat
import subprocess
import sys
import threading
import time

SCHEMA = "ios.native-worker.v1"
_ENTRIES = {"frida": "mcp/ios-device-mcp/frida_worker.py",
            "fixture": "tools/ios_native_worker.py"}
_REASON = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")
_CLOSE_WAIT = 0.5
_JOIN_WAIT = 0.1
_PAGE_EVENT_BYTES = 65536
_CLEANUP_BYTES = 16384
# Receiver public max_depth=32 counts raw data. All-tagged dict encoding adds
# dict -> items list -> [key, child] (~3 JSON levels per raw level), plus the
# message/record and scalar-tag wrappers: 32 * 3 + wrappers < 128. This private
# wire limit is distinct from the public raw-data limit; byte/node caps remain.
_MAX_JSON_DEPTH = 128


class WorkerError(ValueError):
    """A policy, framing, or lifecycle failure before successful execution."""


def _positive(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise WorkerError(f"{name} must be a finite number")
    if not math.isfinite(value) or not low <= value <= high:
        raise WorkerError(f"{name} is outside its finite bounds")
    return value


def _count(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise WorkerError(f"{name} is outside its integer bounds")
    return value


def _local(raw, *, directory=False):
    text = os.fspath(raw)
    if not isinstance(text, str) or not text or len(text) > 4096:
        raise WorkerError("Invalid local path")
    if text.startswith(("\\\\", "//")) or "://" in text or "\x00" in text:
        raise WorkerError("Only ordinary local paths are allowed")
    path = Path(os.path.abspath(text))
    for part in (path, *path.parents):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise WorkerError("Symlink/reparse paths are not executed")
    info = path.lstat()
    if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
        raise WorkerError("Expected a regular file or directory")
    return path


def _encode(value, limit):
    if not isinstance(value, dict):
        raise WorkerError("IPC messages must be JSON objects")
    try:
        payload = (json.dumps(value, ensure_ascii=False, allow_nan=False,
                              separators=(",", ":")) + "\n").encode("utf-8")
    except (TypeError, ValueError, RecursionError, UnicodeError) as exc:
        raise WorkerError("IPC message is not lossless finite UTF-8 JSON") from exc
    if len(payload) > limit:
        raise WorkerError("IPC input byte budget exceeded")
    try:
        _decode(payload)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise WorkerError("IPC input structural/encoding budget exceeded") from exc
    return payload


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(_value):
    raise ValueError("non-finite JSON number")


def _decode(data):
    value = json.loads(data.decode("utf-8"), object_pairs_hook=_pairs,
                       parse_constant=_reject_constant)
    if not isinstance(value, dict):
        raise ValueError("JSON frame must be an object")
    pending = [(value, 0)]
    nodes = 0
    while pending:
        item, depth = pending.pop()
        nodes += 1
        if depth > _MAX_JSON_DEPTH or nodes > 65536:
            raise ValueError("JSON structural budget exceeded")
        if isinstance(item, dict):
            for key, child in item.items():
                key.encode("utf-8")  # reject escaped lone surrogates
                pending.append((child, depth + 1))
        elif isinstance(item, list):
            pending.extend((child, depth + 1) for child in item)
        elif isinstance(item, str):
            item.encode("utf-8")
        elif isinstance(item, float) and not math.isfinite(item):
            raise ValueError("non-finite JSON number after exponent parsing")
    return value


class NativeWorker:
    """One-start worker with a stored process handle and bounded IPC.

    ``python_executable`` is a host-integration option, never an MCP parameter.
    Defaults to the project's existing venv interpreter. A failed/unreaped object
    cannot be restarted. start() returns promptly after OS process creation; OS
    creation itself is not cancellable by this module. TTL begins after Popen.
    """

    def __init__(self, project_root, request=None, *, entry="frida", ttl=300.0,
                 python_executable=None, max_frame_bytes=262144,
                 max_output_bytes=16777216, max_retained_bytes=4194304,
                 max_events=2048):
        if entry not in _ENTRIES:
            raise WorkerError("Unknown fixed worker entry")
        self.root = _local(project_root, directory=True)
        self.entry = entry
        self.entry_path = _local(self.root / _ENTRIES[entry])
        # Fixed relative locators only; no arbitrary executable/script arguments.
        if self.entry_path != self.root.joinpath(*_ENTRIES[entry].split("/")):
            raise WorkerError("Worker entry escaped the project")
        executable = python_executable or self.root / ".venv/Scripts/python.exe"
        self.python = _local(executable)
        self.ttl = float(_positive(ttl, "ttl", 0.05, 3600.0))
        self.max_frame_bytes = _count(max_frame_bytes, "max_frame_bytes", 64, 1048576)
        self.max_output_bytes = _count(max_output_bytes, "max_output_bytes", 128, 67108864)
        self.max_retained_bytes = _count(max_retained_bytes, "max_retained_bytes", 64, 16777216)
        self.max_events = _count(max_events, "max_events", 1, 8192)
        self._request = request
        self._lock = threading.RLock()
        self._stop_lock = threading.Lock()
        self._writers = queue.Queue(maxsize=8)
        self._events = deque()
        self._event_sizes = {}
        self._cleanup_event = None
        self._cleanup_rejected = 0
        self._proc = None
        self._threads = []
        self._finished = threading.Event()
        self._stdout_done = threading.Event()
        self._stderr_done = threading.Event()
        self._stdin_done = threading.Event()
        self._stdout_eof = False
        self._stderr_eof = False
        self._started_once = False
        self._starting = False
        self._frozen = False
        self._ready = False
        self._reaped = False
        self._state = "new"
        self._stop_reason = None
        self._cancel_scheduled = False
        self._exit_kind = None
        self._error = None
        self._sequence = 0
        self._retained_bytes = 0
        self._stdout_bytes = 0
        self._stderr_bytes = 0
        self._stderr_hash = hashlib.sha256()
        self._late_events_dropped = 0
        self._rejected_frames = 0
        self._discarded_stdout_bytes = 0
        self._commands_enqueued = 0
        self._commands_written = 0
        self._started_monotonic = None
        self._hard_cancel_attempted = False
        self._terminate_sent = False
        self._kill_sent = False

    def _thread(self, target, label):
        thread = threading.Thread(target=target, name=f"ios-owned-worker-{label}", daemon=True)
        self._threads.append(thread)
        thread.start()

    def start(self, request=None):
        # Encode before creating a child, including the request supplied at init.
        value = self._request if request is None else request
        encoded = _encode(value, self.max_frame_bytes)
        with self._lock:
            if self._started_once or self._frozen:
                raise WorkerError("Worker objects are one-start and cannot be reused")
            self._started_once = True
            self._starting = True
            self._state = "starting"
        # Recheck components immediately before execution; this is not a filesystem
        # transaction against an adversarial rename race.
        try:
            _local(self.root, directory=True)
            _local(self.python)
            _local(self.entry_path)
            # The Frida entry opts into the exact project site-packages itself
            # after request validation; -S avoids site/.pth startup execution.
            argv = [str(self.python), "-B", "-I", "-S"]
            argv.append(str(self.entry_path))
            if self.entry == "fixture":
                argv.append("--fixture")
            kwargs = {"stdin": subprocess.PIPE, "stdout": subprocess.PIPE,
                      "stderr": subprocess.PIPE, "cwd": str(self.root),
                      "close_fds": True, "bufsize": 0}
            if sys.platform == "win32":
                kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            proc = subprocess.Popen(argv, **kwargs)
        except BaseException:
            with self._lock:
                self._starting = False
                self._state = "start_failed"
                self._error = {"code": "E_START"}
                self._finished.set()
            raise
        with self._lock:
            self._proc = proc
            self._starting = False
            self._started_monotonic = time.monotonic()
            stopped_during_start = self._frozen
        self._thread(self._write_stdin, "stdin")
        self._thread(self._read_stdout, "stdout")
        self._thread(self._read_stderr, "stderr")
        self._thread(self._watch_exit, "wait")
        self._thread(self._watch_ttl, "ttl")
        if stopped_during_start:
            # stop() may have raced OS creation; it was not allowed to claim
            # no-owned-process while _starting was true. Reap the late child now.
            self.stop("stop_during_start", grace=0)
        else:
            self._enqueue(encoded, control=True)
        return self.snapshot()

    def _enqueue(self, payload, *, control=False):
        with self._lock:
            if self._proc is None or self._reaped or (self._frozen and not control):
                return False
            try:
                self._writers.put_nowait(payload)
            except queue.Full:
                return False
            self._commands_enqueued += 1
            return True

    def send(self, command):
        """Queue a bounded JSON command, not a guarantee that the child read it."""
        return self._enqueue(_encode(command, self.max_frame_bytes))

    def _write_stdin(self):
        try:
            while not self._finished.is_set():
                try:
                    payload = self._writers.get(timeout=0.05)
                except queue.Empty:
                    continue
                try:
                    # FileIO.write may short-write; keep stop independent of the
                    # potentially blocked writer and its private pipe.
                    view = memoryview(payload)
                    while view:
                        count = self._proc.stdin.write(view)
                        if not count:
                            raise BrokenPipeError("worker stdin closed")
                        view = view[count:]
                    self._proc.stdin.flush()
                    with self._lock:
                        self._commands_written += 1
                except (BrokenPipeError, OSError, ValueError):
                    with self._lock:
                        if not self._frozen and not self._reaped:
                            self._error = self._error or {"code": "E_STDIN"}
                    return
                finally:
                    self._writers.task_done()
        finally:
            try:
                self._proc.stdin.close()
            except (OSError, ValueError):
                pass
            self._stdin_done.set()

    def _fault(self, code, reason):
        with self._lock:
            self._error = self._error or {"code": code}
            self._frozen = True
            if self._cancel_scheduled or self._reaped:
                return
            self._cancel_scheduled = True
        self._thread(lambda: self.stop(reason, grace=0), "fault-stop")

    def _read_stdout(self):
        try:
            while True:
                frame = self._proc.stdout.readline(self.max_frame_bytes + 1)
                if not frame:
                    with self._lock:
                        self._stdout_eof = True
                    break
                with self._lock:
                    self._stdout_bytes += len(frame)
                    over_total = self._stdout_bytes + self._stderr_bytes > self.max_output_bytes
                    frozen = self._frozen
                if over_total:
                    self._fault("E_OUTPUT_BUDGET", "output_budget")
                if len(frame) > self.max_frame_bytes or not frame.endswith(b"\n"):
                    with self._lock:
                        self._rejected_frames += 1
                        self._discarded_stdout_bytes += len(frame)
                    self._fault("E_FRAME", "frame_error")
                    continue
                try:
                    event = _decode(frame)
                except (ValueError, UnicodeError, RecursionError):
                    with self._lock:
                        self._rejected_frames += 1
                        self._discarded_stdout_bytes += len(frame)
                    self._fault("E_PROTOCOL_JSON", "protocol_error")
                    continue
                with self._lock:
                    if event.get("type") == "cleanup":
                        # A bounded, trusted-worker control record may arrive
                        # after freeze. It is not a business event and never
                        # changes its cursor or attests remote/device cleanup.
                        size = len(json.dumps(event, ensure_ascii=True, allow_nan=False).encode("utf-8"))
                        if self._cleanup_event is None and size <= _CLEANUP_BYTES and not over_total:
                            self._cleanup_event = event
                        else:
                            self._cleanup_rejected += 1
                            self._error = self._error or {"code": "E_CLEANUP_BUDGET"}
                        continue
                    if frozen or self._frozen:
                        self._late_events_dropped += 1
                        self._discarded_stdout_bytes += len(frame)
                        continue
                    wrapped = {"cursor": self._sequence + 1, "event": event}
                    encoded_size = len(json.dumps(wrapped, ensure_ascii=True, allow_nan=False).encode("utf-8"))
                    if encoded_size + 2 > _PAGE_EVENT_BYTES:
                        self._rejected_frames += 1
                        self._discarded_stdout_bytes += len(frame)
                        overflow = "E_EVENT_PAGE_BUDGET"
                    elif (len(self._events) >= self.max_events or
                            self._retained_bytes + len(frame) > self.max_retained_bytes):
                        self._rejected_frames += 1
                        self._discarded_stdout_bytes += len(frame)
                        overflow = "E_RETAINED_BUDGET"
                    else:
                        overflow = None
                        self._sequence += 1
                        self._retained_bytes += len(frame)
                        self._events.append(wrapped)
                        self._event_sizes[self._sequence] = encoded_size
                        if event.get("type") == "error":
                            self._error = self._error or {"code": "E_WORKER_REPORTED", "cursor": self._sequence}
                        if event.get("type") == "ready" or event.get("event") == "ready":
                            self._ready = True
                            if self._state == "starting":
                                self._state = "running"
                if overflow:
                    self._fault(overflow, "event_page_budget" if overflow == "E_EVENT_PAGE_BUDGET" else "retained_budget")
        except (OSError, ValueError):
            with self._lock:
                unexpected = not self._frozen and not self._reaped
            if unexpected:
                self._fault("E_STDOUT", "stdout_error")
        finally:
            try:
                self._proc.stdout.close()
            except (OSError, ValueError):
                pass
            self._stdout_done.set()

    def _read_stderr(self):
        try:
            while True:
                block = self._proc.stderr.read(4096)
                if not block:
                    with self._lock:
                        self._stderr_eof = True
                    break
                with self._lock:
                    self._stderr_bytes += len(block)
                    self._stderr_hash.update(block)
                    over_total = self._stdout_bytes + self._stderr_bytes > self.max_output_bytes
                if over_total:
                    self._fault("E_OUTPUT_BUDGET", "output_budget")
        except (OSError, ValueError):
            with self._lock:
                unexpected = not self._frozen and not self._reaped
            if unexpected:
                self._fault("E_STDERR", "stderr_error")
        finally:
            try:
                self._proc.stderr.close()
            except (OSError, ValueError):
                pass
            self._stderr_done.set()

    def _watch_exit(self):
        try:
            self._proc.wait()
            with self._lock:
                self._reaped = True
                if self._state not in {"stopping", "quarantined"}:
                    self._state = "failed" if self._proc.returncode or self._error else "exited"
                self._exit_kind = self._exit_kind or "exit"
        except OSError:
            with self._lock:
                self._error = self._error or {"code": "E_WAIT"}
                self._state = "quarantined"
        if self._reaped:
            self._finished.set()
            self._close_pipes()

    def _close_pipes(self):
        # Only use after wait has confirmed this direct child exited. Never close
        # a reader's pipe while unread tail frames remain; readers own their close.
        # Native process reaping and stream EOF are intentionally separate facts.
        for thread in tuple(self._threads):
            if thread is not threading.current_thread() and thread.name.endswith(("stdin", "stdout", "stderr")):
                thread.join(_JOIN_WAIT)

    def _watch_ttl(self):
        if not self._finished.wait(self.ttl):
            self.stop("ttl_expired", grace=0.2)

    def freeze(self):
        with self._lock:
            self._frozen = True
        return self.snapshot()

    def stop(self, reason="requested", grace=0.2):
        """Graceful request then direct-child terminate/kill and bounded wait.

        reaped=True only follows a successful wait, never merely a sent signal.
        no_owned_process=True is separate from reaped for unstarted/failed starts.
        No remote/device state is inferred or repaired after forced containment.
        """
        if not isinstance(reason, str) or not _REASON.fullmatch(reason):
            raise WorkerError("Stop reason must be a short stable identifier")
        grace = float(_positive(grace, "grace", 0, 2.0))
        with self._lock:
            self._frozen = True
            self._stop_reason = self._stop_reason or reason
        if not self._stop_lock.acquire(timeout=grace + 2 * _CLOSE_WAIT + 0.2):
            return self.snapshot()
        try:
            with self._lock:
                proc = self._proc
                if proc is None:
                    if not self._starting:
                        self._state = "closed"
                    return self.snapshot()
                if self._reaped:
                    self._close_pipes()
                    return self.snapshot()
                self._state = "stopping"
            # This enqueue cannot block on a full or unread pipe. On queue full,
            # cooperative delivery is unknown; the owned process is still bounded.
            self._enqueue(_encode({"action": "stop", "reason": reason}, 256), control=True)
            try:
                proc.wait(timeout=grace)
                kind = "graceful_exit"
            except subprocess.TimeoutExpired:
                with self._lock:
                    self._hard_cancel_attempted = True
                try:
                    proc.terminate()
                    with self._lock:
                        self._terminate_sent = True
                except OSError:
                    pass
                try:
                    proc.wait(timeout=_CLOSE_WAIT)
                    kind = "terminated"
                except subprocess.TimeoutExpired:
                    try:
                        proc.kill()
                        with self._lock:
                            self._kill_sent = True
                    except OSError:
                        pass
                    try:
                        proc.wait(timeout=_CLOSE_WAIT)
                        kind = "killed"
                    except subprocess.TimeoutExpired:
                        kind = "unreaped"
            with self._lock:
                self._exit_kind = kind
                if kind == "unreaped":
                    self._state = "quarantined"
                    self._error = self._error or {"code": "E_UNREAPED"}
                else:
                    self._reaped = True
                    self._state = "failed" if self._error else "stopped"
                    self._finished.set()
            if kind != "unreaped":
                # wait means the child can no longer be executing native code.
                # Reader threads may still finish buffering its already-written
                # bytes, which freeze will reject. Never wait indefinitely here.
                self._close_pipes()
            return self.snapshot()
        finally:
            self._stop_lock.release()

    def snapshot(self, after=0, limit=100):
        after = _count(after, "after", 0, 2 ** 63 - 1)
        limit = _count(limit, "limit", 1, 2048)
        with self._lock:
            if after > self._sequence:
                raise WorkerError("Cursor is ahead of this worker")
            available = [e for e in self._events if e["cursor"] > after]
            # Limit both count and actual ensure_ascii=True serialized page size;
            # otherwise legal frames can overflow the registry/MCP outer budget.
            selected = []
            size = 2  # brackets
            for event in available[:limit]:
                extra = self._event_sizes[event["cursor"]] + (2 if selected else 0)
                if size + extra > _PAGE_EVENT_BYTES:
                    break
                selected.append(event)
                size += extra
            # Return detached finite JSON data, not aliases into retained events.
            events = json.loads(json.dumps(selected, ensure_ascii=True, allow_nan=False))
            proc = self._proc
            code = proc.poll() if proc is not None else None
            # poll() also reaps on ordinary platforms; require explicit wait(0)
            # confirmation before exposing reaped=True in a racing snapshot.
            if proc is not None and code is not None and not self._reaped:
                try:
                    proc.wait(timeout=0)
                    self._reaped = True
                    self._finished.set()
                    if self._state not in {"stopping", "quarantined"}:
                        self._state = "failed" if code or self._error else "exited"
                    self._exit_kind = self._exit_kind or "exit"
                except subprocess.TimeoutExpired:
                    pass
            if self._reaped and self._error and self._state in {"exited", "stopped"}:
                self._state = "failed"
            return {"schema": SCHEMA, "entry": self.entry, "started": proc is not None,
                    "start_pending": self._starting,
                    "no_owned_process": proc is None and not self._starting,
                    "pid": proc.pid if proc is not None else None,
                    "state": self._state, "ready": self._ready,
                    "alive": proc is not None and code is None, "reaped": self._reaped,
                    "returncode": code, "frozen": self._frozen,
                    "readers_finished": self._stdout_done.is_set() and self._stderr_done.is_set(),
                    "output_drained": self._stdout_eof and self._stderr_eof,
                    "stdin_finished": self._stdin_done.is_set(),
                    "stop_reason": self._stop_reason, "exit_kind": self._exit_kind,
                    "hard_cancel_attempted": self._hard_cancel_attempted,
                    "terminate_sent": self._terminate_sent, "kill_sent": self._kill_sent,
                    "events": events, "next_cursor": events[-1]["cursor"] if events else after,
                    "cursor_latest": self._sequence, "has_more": len(available) > len(events),
                    "event_page_bytes": size, "event_page_budget": _PAGE_EVENT_BYTES,
                    "cleanup_event": json.loads(json.dumps(self._cleanup_event, ensure_ascii=True, allow_nan=False)),
                    "cleanup_rejected": self._cleanup_rejected,
                    "truncated": self._rejected_frames > 0,
                    "late_events_dropped": self._late_events_dropped,
                    "rejected_frames": self._rejected_frames,
                    "discarded_stdout_bytes": self._discarded_stdout_bytes,
                    "retained_bytes": self._retained_bytes,
                    "stdout_bytes": self._stdout_bytes, "stderr_bytes": self._stderr_bytes,
                    "stderr_sha256": self._stderr_hash.hexdigest(),
                    "commands_enqueued": self._commands_enqueued,
                    "commands_written": self._commands_written,
                    "error": dict(self._error) if self._error else None,
                    "remote_cleanup_confirmed": False,
                    "scope": "owned_host_process_only_not_remote_cleanup"}

    def poll(self, after=0, limit=100):
        return self.snapshot(after=after, limit=limit)


def _fixture_main():
    """Fixed offline subprocess vectors, only selected through entry=fixture."""
    initial = sys.stdin.buffer.readline(1048577)
    request = _decode(initial)
    mode = request.get("mode", "echo")

    def emit(value):
        sys.stdout.buffer.write(_encode(value, 1048576))
        sys.stdout.buffer.flush()

    emit({"type": "ready", "pid": os.getpid(), "fixture": True})
    if mode == "exit":
        return 0
    if mode == "error_exit":
        sys.stderr.buffer.write(b"synthetic fixture diagnostic\n")
        sys.stderr.buffer.flush()
        return 7
    if mode == "worker_error":
        emit({"type": "error", "code": "SYNTHETIC_FIXTURE_ERROR"})
        return 0
    if mode == "burst":
        for i in range(20):
            emit({"type": "message", "i": i, "text": "x" * 15000})
        return 0
    if mode == "large_event":
        emit({"type": "message", "text": "\u4e2d" * 15000})
        return 0
    if mode == "flood":
        while True:
            sys.stdout.buffer.write(b"x" * 65536)
            sys.stdout.buffer.flush()
    if mode == "event_flood":
        for i in range(100000):
            emit({"type": "message", "i": i})
        return 0
    if mode == "stderr_flood":
        while True:
            sys.stderr.buffer.write(b"synthetic" * 8192)
            sys.stderr.buffer.flush()
    invalid = {"malformed": b"not-json\n", "nonobject": b"[]\n", "nonfinite": b'{"value":NaN}\n',
               "duplicate": b'{"x":1,"x":2}\n', "invalid_utf8": b'\xff\n',
               "partial_line": b'{"type":"message"}', "escaped_surrogate": b'{"x":"\\ud800"}\n',
               "overflow_number": b'{"x":1e999}\n',
               "excessive_depth": b'{"x":' + b'[' * 129 + b'0' + b']' * 129 + b'}\n'}
    if mode in invalid:
        sys.stdout.buffer.write(invalid[mode])
        sys.stdout.buffer.flush()
        return 0
    if mode == "native_sleep":
        if sys.platform == "win32":
            import ctypes
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.Sleep.argtypes = [ctypes.c_ulong]
            kernel.Sleep.restype = None
            emit({"type": "native_enter", "api": "kernel32.Sleep", "milliseconds": 60000})
            kernel.Sleep(60000)
        else:
            import select
            emit({"type": "native_enter", "api": "select.select", "seconds": 60})
            select.select([], [], [], 60)
        emit({"type": "message", "unexpected_after_native_sleep": True})
        return 0
    if mode in {"hang", "ignore_terminate"}:
        if mode == "ignore_terminate" and sys.platform != "win32":
            import signal
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
        while True:
            time.sleep(60)
    if mode not in {"echo", "late", "duplicate_cleanup"}:
        return 9
    for raw in sys.stdin.buffer:
        command = _decode(raw)
        if command.get("action") == "stop":
            if mode == "late":
                emit({"type": "message", "late": True})
            emit({"type": "cleanup", "fixture": True})
            if mode == "duplicate_cleanup":
                emit({"type": "cleanup", "fixture": True, "duplicate": True})
            return 0
        emit({"type": "message", "echo": command})
    return 0


if __name__ == "__main__":
    if sys.argv[1:] != ["--fixture"]:
        raise SystemExit("No generic CLI. Import NativeWorker or use the fixed offline fixture entry.")
    raise SystemExit(_fixture_main())
