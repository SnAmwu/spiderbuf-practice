"""Host dispatcher for explicitly owned Frida workers; no native imports or startup actions."""
from pathlib import Path
import json
import math
import threading
import time

from tools.ios_native_worker import NativeWorker
from tools.ios_hook_lifecycle import HookRegistry, LifecycleError

SCHEMA = "ios.frida.runtime.v1"
RESPONSE_LIMIT = 128 * 1024


class FridaRuntime:
    def __init__(self, project_root, *, worker_factory=None, clock=time.monotonic, sleep=time.sleep):
        self.root = Path(project_root).absolute()
        self._clock = clock
        self._sleep = sleep
        self.registry = HookRegistry(worker_factory or (lambda spec: NativeWorker(self.root, request=spec, ttl=spec["ttl"])))

    def dispatch(self, target, js, spawn=True, wait=0.8, *, action="run", handle="", ttl=30,
                 capture_dir="", after=0, limit=100, udid="", remote="127.0.0.1:27045"):
        """Control actions never resolve devices or create workers; run/start alone may launch one."""
        if action not in {"run", "start", "poll", "status", "stop", "forget"}:
            raise ValueError("invalid lifecycle action")
        if type(after) is not int or after < 0 or type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("invalid cursor/page")
        if action not in {"run", "start"}:
            if target or js or capture_dir:
                raise ValueError("control actions require empty target/js/capture_dir")
            if action == "poll":
                return self.registry.poll(handle, after=after, limit=limit)
            if action == "status":
                return self.registry.status(handle)
            if action == "stop":
                return self.registry.stop(handle)
            return self.registry.forget(handle, acknowledged_cursor=after)
        if handle or after:
            raise ValueError("new execution must not reuse a handle/cursor")
        if not isinstance(target, str) or not target.strip() or len(target) > 512 or any(x in target for x in "\x00\r\n"):
            raise ValueError("invalid target")
        if not isinstance(js, str) or not js or len(js.encode("utf-8")) > 256 * 1024:
            raise ValueError("invalid JS byte budget")
        if type(spawn) is not bool:
            raise ValueError("spawn must be boolean")
        if isinstance(wait, bool) or not isinstance(wait, (int, float)) or not math.isfinite(wait) or not 0 <= wait <= 300:
            raise ValueError("wait must be finite in 0..300")
        if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or not math.isfinite(ttl) or not 1 <= ttl <= 300:
            raise ValueError("ttl must be finite in 1..300")
        if not isinstance(udid, str) or not udid.strip():
            raise ValueError("explicit complete IOS_DEVICE_UDID is required")
        if not isinstance(capture_dir, str):
            raise ValueError("invalid capture_dir")
        # Receiver validation is host-only and creates no directory until a binary arrives.
        from tools.ios_binary_receiver import MessageReceiver
        receiver = MessageReceiver(self.root, output_dir=capture_dir or None)
        receiver.close()
        from urllib.parse import urlsplit
        parsed = urlsplit("//" + remote)
        if parsed.hostname not in {"127.0.0.1", "localhost", "::1"} or parsed.username or parsed.password or not parsed.port or parsed.path or parsed.query or parsed.fragment:
            raise ValueError("existing loopback relay required")
        spec = {"target": target.strip(), "js": js, "spawn": spawn, "udid": udid.strip(),
                "remote": remote, "ttl": float(ttl), "capture_dir": capture_dir}
        started = self.registry.start(spec, ttl=float(ttl))
        if action == "start" or not started.get("ok"):
            return started
        handle = started["handle"]
        result = started
        # Lease includes startup. A short lease expiring before ready is reported, never called success.
        deadline = self._clock() + float(ttl)
        ready_at = None
        wait_completed = False
        try:
            while self._clock() < deadline:
                result = self.registry.poll(handle, after=0, limit=limit)
                if result.get("terminal"):
                    break
                if result.get("state") == "active" and ready_at is None:
                    ready_at = self._clock()
                if ready_at is not None and self._clock() - ready_at >= wait:
                    wait_completed = True
                    break
                self._sleep(min(0.02, max(0, deadline - self._clock())))
        finally:
            self.registry.stop(handle, reason="one_shot_complete" if wait_completed else "window_incomplete")
        result = self.registry.poll(handle, after=0, limit=limit)
        result.update(observation_ready=ready_at is not None, observation_wait_requested=wait,
                      observation_wait_completed=wait_completed, one_shot=True, records_require_ack=True)
        if not wait_completed:
            result.update(ok=False, error={"code": "E_OBSERVATION_INCOMPLETE"})
        # Compatibility keys retain the result shape, not the old untyped/lossy message encoding.
        events = result.get("worker", {}).get("events", [])
        result["pid"] = next((x["event"].get("pid") for x in events if x["event"].get("type") == "ready"), None)
        result["messages"] = [x["event"]["record"] for x in events if x["event"].get("type") == "message"]
        return result


_INSTANCES = {}
_INSTANCE_LOCK = threading.Lock()


def runtime_for(project_root):
    key = str(Path(project_root).absolute())
    with _INSTANCE_LOCK:
        if key not in _INSTANCES:
            _INSTANCES[key] = FridaRuntime(key)
        return _INSTANCES[key]


def encode_response(result):
    payload = json.dumps({"schema": SCHEMA, **result}, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    if len(payload.encode("utf-8")) <= RESPONSE_LIMIT:
        return payload
    # Preserve the handle/cursor and truthful coverage on an oversized page; never return partial success.
    return json.dumps({"schema": SCHEMA, "ok": False, "error": {"code": "E_RESPONSE_BUDGET"},
                       "handle": result.get("handle"), "state": result.get("state"),
                       "retry_with_smaller_page": True, "records_consumed": False}, separators=(",", ":"))
