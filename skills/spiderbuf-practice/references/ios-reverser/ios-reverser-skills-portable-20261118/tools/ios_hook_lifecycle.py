"""Bounded, per-instance host-worker leases; no native imports or device actions.

Workers are injected, initially unstarted, and must implement start(),
snapshot(after=..., limit=...), freeze(), and stop(reason=..., grace=...).
    snapshot/stop must be bounded and distinguish an observed reaped host process
    from remote Hook cleanup. Handles are local bearer capabilities, not user auth.
"""
from __future__ import annotations

import json
import math
import secrets
import threading
import time

SCHEMA = "ios.hook-lifecycle.v1"
MAX_SPEC_BYTES = 2 * 1024 * 1024
MAX_SNAPSHOT_BYTES = 256 * 1024


class LifecycleError(ValueError):
    def __init__(self, code, message, *, handle=None):
        super().__init__(message)
        self.code = code
        self.handle = handle


def _finite(value, name, upper):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise LifecycleError("E_ARGUMENT", name + " must be a finite positive number")
    if not math.isfinite(value) or not 0 < value <= upper:
        raise LifecycleError("E_ARGUMENT", name + " is outside its bound")
    return float(value)


def _integer(value, name, low, high):
    if type(value) is not int or not low <= value <= high:
        raise LifecycleError("E_ARGUMENT", name + " is outside its integer bound")
    return value


def _json_copy(value, budget, code):
    try:
        raw = json.dumps(value, allow_nan=False, ensure_ascii=True).encode("utf-8")
        if len(raw) > budget:
            raise ValueError("budget")
        return json.loads(raw)
    except (TypeError, ValueError, RecursionError, OverflowError) as exc:
        raise LifecycleError(code, "Value is not bounded JSON data") from exc


class _Record:
    def __init__(self, handle, created, ttl):
        self.handle = handle
        self.created = created
        self.ttl = ttl
        self.expires = created + ttl
        self.lock = threading.RLock()
        self.stop_lock = threading.Lock()
        self.worker = None
        self.timer = None
        self.state = "starting"
        self.start_pending = True
        self.cleanup_confirmed = False
        self.events_frozen = False
        self.stop_reason = None
        self.error = None
        self.last_snapshot = {
            "alive": False, "reaped": False, "no_owned_process": True,
            "readers_finished": True, "output_drained": True,
            "ready": False, "events": [], "next_cursor": 0, "cursor_latest": 0,
        }


class HookRegistry:
    """A bounded set of owned workers with independent TTL cleanup.

    Constructing a registry has no thread/process side effects. start() activates
    a daemon lease timer only for the newly registered worker. worker_factory
    must be a side-effect-free constructor: it must return ownership before
    starting a subprocess. No arbitrary factory can be safely force-cancelled.

    Confirmed terminal records are retained until forget(handle, ack_cursor).
    No automatic eviction silently discards unread events. A quarantined record
    retains its slot; it is not a claim that an uncooperative worker was stopped.
    """
    def __init__(self, worker_factory, *, max_sessions=4, max_records=16,
                 default_ttl=30.0, max_ttl=300.0, stop_grace=0.5,
                 clock=time.monotonic, timer_factory=threading.Timer):
        if not callable(worker_factory):
            raise LifecycleError("E_ARGUMENT", "worker_factory must be callable")
        self._max_sessions = _integer(max_sessions, "max_sessions", 1, 64)
        self._max_records = _integer(max_records, "max_records", self._max_sessions, 1024)
        self._max_ttl = _finite(max_ttl, "max_ttl", 300.0)
        self._default_ttl = _finite(default_ttl, "default_ttl", self._max_ttl)
        self._stop_grace = _finite(stop_grace, "stop_grace", 5.0)
        self._factory = worker_factory
        self._clock = clock
        self._timer_factory = timer_factory
        self._lock = threading.RLock()
        self._records = {}
        self._closed = False

    def _get(self, handle):
        if not isinstance(handle, str) or not 1 <= len(handle) <= 256:
            raise LifecycleError("E_HANDLE", "Unknown handle")
        with self._lock:
            record = self._records.get(handle)
        if record is None:
            raise LifecycleError("E_HANDLE", "Unknown handle")
        return record

    def _cancel_timer(self, record):
        timer = record.timer
        if timer is not None:
            timer.cancel()

    def _accept_snapshot(self, record, snapshot):
        snapshot = _json_copy(snapshot, MAX_SNAPSHOT_BYTES, "E_SNAPSHOT")
        if not isinstance(snapshot, dict):
            raise LifecycleError("E_SNAPSHOT", "Worker snapshot must be an object")
        with record.lock:
            record.last_snapshot = snapshot
            if record.start_pending:
                # A concurrent stop can see no process before start creates it.
                # Never release that slot on a temporarily empty snapshot.
                return snapshot
            no_process = snapshot.get("no_owned_process") is True
            reaped = snapshot.get("reaped") is True
            clean = no_process or (reaped and snapshot.get("readers_finished") is True)
            if clean and record.events_frozen:
                record.cleanup_confirmed = True
                record.state = "closed"
                if record.stop_reason is None:
                    record.stop_reason = snapshot.get("stop_reason") or "worker_exit"
                self._cancel_timer(record)
            elif clean or record.stop_reason is not None:
                record.cleanup_confirmed = False
                record.state = "quarantined"
            elif reaped:
                # The child exited, but bytes already in its pipes still belong
                # to this observation. Do not freeze/discard that natural tail.
                record.state = "draining"
            elif snapshot.get("alive") is True and snapshot.get("ready") is True:
                record.state = "active"
            else:
                record.state = "starting"
        return snapshot

    def _snapshot(self, record, after=0, limit=100):
        with record.lock:
            worker = record.worker
        if worker is None:
            with record.lock:
                return _json_copy(record.last_snapshot, MAX_SNAPSHOT_BYTES, "E_SNAPSHOT")
        try:
            snapshot = worker.snapshot(after=after, limit=limit)
            with record.lock:
                clean = isinstance(snapshot, dict) and (
                    snapshot.get("no_owned_process") is True or (
                        snapshot.get("reaped") is True and snapshot.get("readers_finished") is True))
                freeze_terminal = clean and not record.start_pending and not record.events_frozen
            if freeze_terminal:
                try:
                    worker.freeze()
                    with record.lock:
                        record.events_frozen = True
                    # Re-read after freezing so the acknowledged terminal cursor
                    # cannot refer to an earlier, still-growing event stream.
                    snapshot = worker.snapshot(after=after, limit=limit)
                except Exception:
                    with record.lock:
                        record.error = {"code": "E_FREEZE", "message": "Terminal event freeze was not confirmed"}
            return self._accept_snapshot(record, snapshot)
        except Exception as exc:
            if isinstance(exc, LifecycleError):
                raise
            raise LifecycleError("E_SNAPSHOT", "Worker snapshot failed", handle=record.handle) from exc

    def _render(self, record, snapshot):
        # Do not hand callers aliases into last_snapshot retained for failures.
        snapshot = _json_copy(snapshot, MAX_SNAPSHOT_BYTES, "E_SNAPSHOT")
        with record.lock:
            error = record.error
            if error is None and snapshot.get("error") is not None:
                worker_error = snapshot["error"]
                error = worker_error if isinstance(worker_error, dict) else {
                    "code": "E_WORKER", "message": "Worker reported an error"}
            if error is None and record.stop_reason in {None, "worker_exit"} and (
                    type(snapshot.get("returncode")) is int and snapshot["returncode"] != 0):
                error = {"code": "E_WORKER_EXIT", "returncode": snapshot["returncode"],
                         "message": "Owned worker exited unsuccessfully"}
            if error is None and snapshot.get("state") == "failed":
                error = {"code": "E_WORKER_FAILED", "message": "Owned worker reports a failed state"}
            report = {
                "ok": error is None,
                "schema": SCHEMA,
                "scope": "owned_host_worker_lifecycle_only",
                "handle": record.handle,
                "state": record.state,
                "terminal": record.state == "closed" and not record.start_pending,
                "cleanup_confirmed": record.cleanup_confirmed,
                "events_frozen": record.events_frozen,
                "start_pending": record.start_pending,
                "lease_seconds": record.ttl,
                "lease_remaining": max(0.0, record.expires - self._clock()),
                "stop_reason": record.stop_reason,
                "worker": snapshot,
                "remote_cleanup_verified": False,
            }
            if error is not None:
                report["error"] = dict(error)
            return report

    def start(self, spec, *, ttl=None):
        if type(spec) is not dict:
            raise LifecycleError("E_SPEC", "Worker specification must be a JSON object")
        spec = _json_copy(spec, MAX_SPEC_BYTES, "E_SPEC")
        ttl = self._default_ttl if ttl is None else _finite(ttl, "ttl", self._max_ttl)
        with self._lock:
            if self._closed:
                raise LifecycleError("E_CLOSED", "Registry is closed")
            live = sum(record.state != "closed" or record.start_pending for record in self._records.values())
            if live >= self._max_sessions or len(self._records) >= self._max_records:
                raise LifecycleError("E_CAPACITY", "Registry capacity reached; no terminal records were evicted")
            handle = "hook_" + secrets.token_urlsafe(32)
            while handle in self._records:
                handle = "hook_" + secrets.token_urlsafe(32)
            record = _Record(handle, self._clock(), ttl)
            self._records[handle] = record
        try:
            timer = self._timer_factory(ttl, lambda: self._expire(handle))
            timer.daemon = True
            record.timer = timer
            timer.start()
            worker = self._factory(spec)
            with record.lock:
                record.worker = worker
                cancelled = record.stop_reason is not None
            if not cancelled:
                worker.start()
        except Exception as exc:
            with record.lock:
                record.error = {"code": "E_START", "exception_type": type(exc).__name__,
                                "message": "Owned worker startup failed; inspect its bounded status"}
                record.stop_reason = record.stop_reason or "start_failed"
        finally:
            with record.lock:
                record.start_pending = False
                needs_stop = record.stop_reason is not None
                no_worker = record.worker is None
                if no_worker:
                    # The constructor contract forbids starting a process before
                    # ownership is returned. There is no owned worker to reap.
                    record.cleanup_confirmed = True
                    record.events_frozen = True
                    record.state = "closed"
                    self._cancel_timer(record)
            if needs_stop and not no_worker:
                self._stop_record(record, record.stop_reason)
        try:
            snapshot = self._snapshot(record)
        except LifecycleError:
            self._stop_record(record, "invalid_snapshot")
            with record.lock:
                record.error = {"code": "E_SNAPSHOT", "message": "Worker returned an invalid bounded snapshot"}
                snapshot = dict(record.last_snapshot)
        return self._render(record, snapshot)

    def _expire(self, handle):
        try:
            record = self._get(handle)
        except LifecycleError:
            return
        self._stop_record(record, "lease_expired")

    def _stop_record(self, record, reason):
        with record.lock:
            if record.state == "closed" and not record.start_pending:
                return
            record.stop_reason = record.stop_reason or reason
            record.state = "stopping"
            worker = record.worker
        if worker is None:
            with record.lock:
                record.state = "quarantined" if record.start_pending else "closed"
                record.cleanup_confirmed = not record.start_pending
            return
        if not record.stop_lock.acquire(blocking=False):
            return  # Existing bounded stop owns cleanup; do not double-cancel it.
        try:
            try:
                worker.freeze()
                with record.lock:
                    record.events_frozen = True
            except Exception:
                with record.lock:
                    record.error = {"code": "E_FREEZE", "message": "Worker event freeze was not confirmed"}
            try:
                result = worker.stop(reason=record.stop_reason, grace=self._stop_grace)
                self._accept_snapshot(record, result)
            except Exception:
                with record.lock:
                    record.state = "quarantined"
                    record.cleanup_confirmed = False
                    record.error = {"code": "E_STOP", "message": "Owned worker stop was not confirmed"}
            with record.lock:
                if record.start_pending or not record.cleanup_confirmed:
                    record.state = "quarantined"
                    record.cleanup_confirmed = False
        finally:
            record.stop_lock.release()

    def poll(self, handle, *, after=0, limit=100):
        _integer(after, "after", 0, (1 << 63) - 1)
        _integer(limit, "limit", 1, 100)
        record = self._get(handle)
        with record.lock:
            expired = record.state != "closed" and self._clock() >= record.expires
        if expired:
            self._stop_record(record, "lease_expired")
        return self._render(record, self._snapshot(record, after, limit))

    def status(self, handle):
        # Non-consuming, and not a claim that one returned event is all events.
        return self.poll(handle, after=0, limit=1)

    def stop(self, handle, *, reason="requested"):
        if not isinstance(reason, str) or not 1 <= len(reason) <= 64 or not all(
                char.isalnum() or char in "_-" for char in reason):
            raise LifecycleError("E_ARGUMENT", "Invalid stop reason")
        record = self._get(handle)
        self._stop_record(record, reason)
        return self._render(record, self._snapshot(record))

    def forget(self, handle, *, acknowledged_cursor):
        _integer(acknowledged_cursor, "acknowledged_cursor", 0, (1 << 63) - 1)
        record = self._get(handle)
        snapshot = self._snapshot(record)
        with self._lock, record.lock:
            if record.state != "closed" or record.start_pending or not record.cleanup_confirmed:
                raise LifecycleError("E_NOT_TERMINAL", "Unconfirmed worker cannot be forgotten", handle=handle)
            latest = snapshot.get("cursor_latest")
            if type(latest) is not int or latest < 0 or acknowledged_cursor != latest:
                raise LifecycleError("E_ACK", "Acknowledge exactly the final worker cursor", handle=handle)
            # Never remove an item replaced by an unrelated concurrent operation.
            if self._records.get(handle) is not record:
                raise LifecycleError("E_HANDLE", "Unknown handle")
            del self._records[handle]
        return {"ok": True, "schema": SCHEMA, "handle": handle, "forgotten": True,
                "acknowledged_cursor": latest, "artifacts_deleted": False}

    def close(self):
        with self._lock:
            self._closed = True
            records = list(self._records.values())
        reports = []
        for record in records:
            self._stop_record(record, "registry_closed")
            try:
                reports.append(self._render(record, self._snapshot(record)))
            except LifecycleError:
                reports.append(self._render(record, dict(record.last_snapshot)))
        return {"ok": all(row["terminal"] and row["ok"] for row in reports), "schema": SCHEMA,
                "all_workers_terminal": all(row["terminal"] for row in reports),
                "closed_to_new_workers": True, "workers": reports,
                "remote_cleanup_verified": False}
