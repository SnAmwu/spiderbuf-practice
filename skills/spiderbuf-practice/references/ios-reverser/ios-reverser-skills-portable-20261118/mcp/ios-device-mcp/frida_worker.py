#!/usr/bin/env python3
"""Owned Frida worker. Importing this module never loads native/device libraries.

Only main() loads the project native dependencies after validating its private request.
No relay/service creation, target killing, reconnection or recovery is performed here.
"""
from pathlib import Path
import json
import math
import os
import sys
import threading

ROOT = Path(__file__).absolute().parents[2]
MAX_REQUEST = 384 * 1024
MAX_FRAME = 256 * 1024


def validate_request(request):
    if not isinstance(request, dict):
        raise ValueError("request must be an object")
    for field in ("target", "js", "udid", "remote", "capture_dir"):
        if field in request and not isinstance(request[field], str):
            raise ValueError("invalid string field")
    target = request.get("target", "").strip()
    js = request.get("js", "")
    udid = request.get("udid", "").strip()
    if not target or len(target) > 512 or any(c in target for c in "\x00\r\n"):
        raise ValueError("invalid target")
    if not udid or len(udid) > 128 or any(c.isspace() or ord(c) < 32 for c in udid):
        raise ValueError("explicit complete device id required")
    if not js or len(js.encode("utf-8")) > 256 * 1024:
        raise ValueError("invalid script byte budget")
    spawn = request.get("spawn", True)
    if not isinstance(spawn, bool):
        raise ValueError("spawn must be boolean")
    remote = request.get("remote", "127.0.0.1:27045")
    from urllib.parse import urlsplit
    parsed = urlsplit("//" + remote)
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"} or parsed.username or parsed.password:
        raise ValueError("loopback only")
    if not parsed.port or parsed.path or parsed.query or parsed.fragment:
        raise ValueError("invalid endpoint")
    ttl = request.get("ttl", 30)
    if isinstance(ttl, bool) or not isinstance(ttl, (int, float)) or not math.isfinite(ttl) or not 1 <= ttl <= 300:
        raise ValueError("ttl must be finite in 1..300 seconds")
    capture = request.get("capture_dir", "")
    if len(capture) > 4096 or "\x00" in capture:
        raise ValueError("invalid capture path")
    return {"target": target, "js": js, "udid": udid, "remote": remote, "spawn": spawn,
            "ttl": float(ttl), "capture_dir": capture}


def serve(request, *, api, device_ids, receiver_factory, emit, controls):
    """Dependency-injected native lifecycle; use only stubs in offline tests."""
    spec = validate_request(request)
    receiver = receiver_factory(ROOT, output_dir=spec["capture_dir"] or None)
    stopped = threading.Event()
    lock = threading.Lock()
    state = {"reason": "requested", "phase": "identity", "cancellable": api.Cancellable()}
    session = script = None
    pid = None
    resumed = False
    failed = False
    cleanup = {"script_unloaded": False, "session_detached": False, "remote_cleanup_verified": False}

    def stop(reason):
        with lock:
            # detached may fire from our own detach below. A repeated stop must
            # not cancel the fresh cleanup token and turn successful cleanup
            # into OperationCancelledError.
            if stopped.is_set():
                return
            state["reason"] = reason
            stopped.set()
            token = state["cancellable"]
        token.cancel()  # Cooperative only. The owner process can force-stop this worker.

    def listen():
        try:
            while not stopped.is_set():
                line = controls.readline(4097)
                if not line:
                    stop("owner_eof")
                    return
                if len(line) > 4096:
                    stop("control_budget")
                    return
                command = json.loads(line)
                if command.get("action") == "stop":
                    stop("requested")
                    return
        except Exception:
            stop("control_error")

    def on_message(message, data):
        record = receiver.receive(message, data)
        if record.get("ok"):
            emit({"type": "message", "record": record["record"]})
        else:
            emit({"type": "receiver_status", "record": record})
            if not stopped.is_set():
                stop("receiver_error")

    listener = threading.Thread(target=listen, name="frida-private-control", daemon=True)
    timer = threading.Timer(spec["ttl"], lambda: stop("lease_expired"))
    timer.daemon = True
    listener.start()
    timer.start()
    try:
        ids = [x.casefold() for x in device_ids()]
        if ids.count(spec["udid"].casefold()) != 1:
            raise RuntimeError("complete identity not uniquely matched")
        if stopped.is_set():
            return
        with state["cancellable"]:
            state["phase"] = "connect_existing_relay"
            device = api.get_device_manager().add_remote_device(spec["remote"])
            state["phase"] = "spawn" if spec["spawn"] else "attach"
            if spec["spawn"]:
                pid = device.spawn([spec["target"]])
                session = device.attach(pid)
            else:
                target = int(spec["target"]) if spec["target"].isdigit() else spec["target"]
                session = device.attach(target)
                pid = getattr(session, "pid", target if isinstance(target, int) else None)
            session.on("detached", lambda *_args: stop("detached"))
            state["phase"] = "create_script"
            script = session.create_script(spec["js"])
            script.on("message", on_message)
            # Frida's default log handler prints to stdout; that would corrupt private JSONL.
            script.set_log_handler(lambda level, text: on_message({"type": "log", "level": level, "text": text}, None))
            state["phase"] = "load"
            script.load()
            if spec["spawn"]:
                state["phase"] = "resume"
                device.resume(pid)
                resumed = True
        state["phase"] = "observing"
        if not stopped.is_set():
            emit({"type": "ready", "pid": pid, "spawn": spec["spawn"],
                  "existing_relay_only": True, "business_verified": False})
        stopped.wait()
    except Exception as exc:
        failed = True
        emit({"type": "error", "phase": state["phase"], "error_type": type(exc).__name__,
              "cancel_requested": stopped.is_set()})
    finally:
        timer.cancel()
        with lock:
            if not stopped.is_set():
                state["reason"] = "operation_failed" if failed else "ended"
                stopped.set()
        receiver.close()  # Freeze before any cleanup callback can race another write.
        with lock:
            state["cancellable"] = api.Cancellable()  # Cancelled operation token must not skip cleanup.
        for phase, resource, method in (("unload", script, "unload"), ("detach", session, "detach")):
            if resource is None:
                continue
            state["phase"] = phase
            try:
                with state["cancellable"]:
                    getattr(resource, method)()
                cleanup["script_unloaded" if phase == "unload" else "session_detached"] = True
            except Exception as exc:
                cleanup[phase + "_error_type"] = type(exc).__name__
        summary = receiver.snapshot(limit=1)
        summary.pop("records", None)
        emit({"type": "cleanup", "reason": state["reason"], "pid": pid, "resumed": resumed,
              "spawned_pid_may_be_suspended": bool(spec["spawn"] and pid is not None and not resumed),
              "target_killed": False, "receiver": summary, **cleanup})
    return not failed


def main():
    # The protocol is private pipes owned by NativeWorker, never the MCP stdio.
    raw = sys.stdin.buffer.readline(MAX_REQUEST + 1)
    if not raw or len(raw) > MAX_REQUEST:
        return 2
    try:
        request = validate_request(json.loads(raw))
    except Exception:
        return 2
    sys.path.insert(0, str(ROOT))
    from tools.ios_binary_receiver import MessageReceiver
    sys.path.insert(0, str(ROOT / ".venv/Lib/site-packages"))
    import frida
    from tidevice import Usbmux
    output_lock = threading.Lock()

    def emit(value):
        payload = json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("utf-8") + b"\n"
        if len(payload) > MAX_FRAME:
            payload = b'{"type":"error","error_type":"E_FRAME_BUDGET"}\n'
        with output_lock:
            sys.stdout.buffer.write(payload)
            sys.stdout.buffer.flush()

    completed = serve(request, api=frida, device_ids=lambda: [x.udid for x in Usbmux().device_list()],
                      receiver_factory=MessageReceiver, emit=emit, controls=sys.stdin)
    return 0 if completed else 1


if __name__ == "__main__":
    raise SystemExit(main())
