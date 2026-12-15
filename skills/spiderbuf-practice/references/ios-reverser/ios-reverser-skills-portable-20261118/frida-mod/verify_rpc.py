#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_rpc.py —— P2 协议改名后 e2e 冒烟(2026-09-22)。

判官:改名(host _frida.pyd + device server/agent 5 组协议串)后,
现有链路必须**全功能无损**:connect → enumerate → spawn → 注入 →
send/recv → rpc.exports 双向 → detach/kill。

任一断 = host/device 两端补丁不同批,按 patch_host_protocol.py --revert
+ .bak-pre-corename .patched 回滚。

用法: .venv/Scripts/python.exe frida-mod/verify_rpc.py
"""
import json
import os
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _project_udid() -> str:
    """从根 .mcp.json 取目标 UDID，避免脚本内再复制设备常量。"""
    try:
        with open(os.path.join(_ROOT, ".mcp.json"), encoding="utf-8") as handle:
            return json.load(handle)["mcpServers"]["ios-device"]["env"]["IOS_DEVICE_UDID"]
    except (OSError, ValueError, KeyError):
        return ""


os.environ.setdefault("IOS_DEVICE_UDID", _project_udid())
sys.path.insert(0, _ROOT)
import connect  # noqa: E402

TARGET = "com.apple.Preferences"

def main():
    print("[1/5] connect 27045 ...")
    dev = connect.get_modded_device(timeout=30)
    print("  device:", dev.name if hasattr(dev, "name") else dev.id)

    print("[2/5] enumerate_processes (host↔device 会话协商) ...")
    procs = dev.enumerate_processes()
    print(f"  processes x{len(procs)}")

    print(f"[3/5] spawn {TARGET} + attach ...")
    pid = dev.spawn([TARGET])
    sess = dev.attach(pid)
    print(f"  pid={pid}")

    print("[4/5] inject script + send/recv + rpc round-trip (corea:rpc envelope) ...")
    got = {}
    script = sess.create_script(
        """
        'use strict';
        rpc.exports.echo = function (s) { return 'pong:' + s; };
        rpc.exports.add = function (a, b) { return a + b; };
        send({ t: 'hello', v: 1 });
        """
    )
    script.on("message", lambda m, d: got.update(m) if m.get("type") == "send" else None)
    script.load()
    t0 = time.time()
    while not got and time.time() - t0 < 5:
        time.sleep(0.05)
    assert got.get("type") == "send" and got.get("payload", {}).get("t") == "hello", f"send/recv 断: {got}"
    print("  send/recv OK:", got["payload"])

    echo = script.exports_sync.echo("world")
    assert echo == "pong:world", f"RPC echo 断: {echo!r}"
    s = script.exports_sync.add(40, 2)
    assert s == 42, f"RPC add 断: {s!r}"
    print("  rpc.exports.echo/add OK (42)")

    print("[5/5] cleanup ...")
    script.unload()
    sess.detach()
    dev.kill(pid)
    time.sleep(0.3)
    alive = [p for p in dev.enumerate_processes() if p.pid == pid]
    assert not alive, "kill 后进程仍在"
    print("  detached + killed")

    print("\nP2 e2e 全绿:协议改名 host/device 两端一致,RPC 无损。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
