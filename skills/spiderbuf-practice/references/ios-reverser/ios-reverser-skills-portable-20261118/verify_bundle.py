#!/usr/bin/env python3
"""Offline verification for the portable iOS reversing bundle.

Default checks are structural and import-level; they never connect to a device.
Use --manifest on a freshly extracted archive to verify every SHA-256.
"""

from __future__ import annotations

import hashlib
import json
import os
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FAILURES: list[str] = []
WARNINGS: list[str] = []


def check(condition: bool, message: str) -> None:
    if not condition:
        FAILURES.append(message)


def warn(condition: bool, message: str) -> None:
    if not condition:
        WARNINGS.append(message)


def require_path(relative: str) -> Path:
    path = ROOT / relative
    check(path.exists(), f"missing: {relative}")
    return path


def verify_manifest() -> None:
    manifest = ROOT / "MANIFEST.sha256"
    if not manifest.exists():
        FAILURES.append("MANIFEST.sha256 is missing")
        return
    for line in manifest.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        digest, relative = line.split(None, 1)
        target = ROOT / relative.strip()
        if not target.exists():
            FAILURES.append(f"manifest: missing file {relative}")
            continue
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual.lower() != digest.lower():
            FAILURES.append(f"manifest: hash mismatch {relative}")


def finish() -> int:
    for warning in WARNINGS:
        print(f"WARN: {warning}")
    if FAILURES:
        for failure in FAILURES:
            print(f"FAIL: {failure}")
        print(f"FAILED: {len(FAILURES)} problem(s)")
        return 1
    print("PASS: bundle verification succeeded")
    return 0


def main() -> int:
    print(f"Bundle root: {ROOT}")

    if "--manifest-only" in sys.argv:
        verify_manifest()
        return finish()

    for relative in (
        "CLAUDE.md",
        "AGENTS.md",
        ".claude/skills/ios-recon/SKILL.md",
        ".claude/skills/ios-unpack/SKILL.md",
        ".claude/skills/ios-dynamic/SKILL.md",
        ".claude/skills/ios-protocol-signature/SKILL.md",
        ".claude/skills/ios-skill-evolver/SKILL.md",
        ".claude/memory/MEMORY.md",
        "mcp/ios-device-mcp/server.py",
        "mcp/ios-device-mcp/frida_worker.py",
        "mcp/ida-pro-mcp/src/ida_pro_mcp/server.py",
        "tools/ios_frida_runtime.py",
        "tools/ios_native_worker.py",
        "tools/ios_hook_lifecycle.py",
        "tools/ios_binary_receiver.py",
        "setup.ps1",
        "requirements.txt",
        "requirements-analysis.txt",
    ):
        require_path(relative)

    wheel_dir = ROOT / "wheels"
    wheels = sorted(wheel_dir.glob("*")) if wheel_dir.is_dir() else []
    check(len(wheels) >= 100, f"wheels/ is incomplete ({len(wheels)} files)")

    config_path = require_path(".mcp.json")
    servers: dict = {}
    if config_path.exists():
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
            servers = config.get("mcpServers", {})
        except Exception as exc:  # noqa: BLE001
            FAILURES.append(f".mcp.json is invalid: {exc}")
    for name in ("frida-mcp", "ida-pro-mcp", "ios-device"):
        check(name in servers, f".mcp.json is missing server: {name}")

    for name, server in servers.items():
        command = server.get("command", "")
        if not command:
            FAILURES.append(f"{name}: empty command")
            continue
        if command == "CHANGE_ME_REQUIRED":
            WARNINGS.append(f"{name}: command is still a placeholder")
            continue
        resolved = Path(command)
        if not resolved.is_absolute():
            resolved = ROOT / resolved
        check(resolved.exists(), f"{name}: command not found: {resolved}")
        for arg in server.get("args", []):
            if arg.startswith("CHANGE_ME"):
                WARNINGS.append(f"{name}: argument is still a placeholder: {arg}")
                continue
            p = Path(arg)
            if not p.is_absolute():
                p = ROOT / p
            if arg.lower().endswith((".py", ".exe", ".toml", ".json")):
                check(p.exists(), f"{name}: argument not found: {p}")

    ios_env = servers.get("ios-device", {}).get("env", {})
    udid = ios_env.get("IOS_DEVICE_UDID", "")
    if udid == "CHANGE_ME_REQUIRED":
        WARNINGS.append("IOS_DEVICE_UDID is still CHANGE_ME_REQUIRED; run setup.ps1 -DeviceUdid <UDID>")
    else:
        check(bool(udid), "ios-device: IOS_DEVICE_UDID is empty")
        for part in udid.split(","):
            check(8 <= len(part.strip()) <= 64, f"ios-device: suspicious UDID fragment: {part!r}")
    check(
        hashlib.sha256(udid.encode()).hexdigest()[:16] != "e38684782afdfda0",
        "ios-device: source-machine UDID leaked into .mcp.json",
    )
    check(
        "PROXY_HOST" not in json.dumps(servers, ensure_ascii=False),
        "ios-device: source-machine proxy leaked into .mcp.json",
    )

    # Import-level check: 16 public ios_* tools, no device contact.
    sys.path.insert(0, str(ROOT))
    try:
        namespace = runpy.run_path(
            str(ROOT / "mcp/ios-device-mcp/server.py"), run_name="not_main"
        )
        tools = [name for name, value in namespace.items() if name.startswith("ios_") and callable(value)]
        check(len(tools) == 16, f"ios-device: expected 16 ios_* tools, found {len(tools)}")
        print(f"ios-device tools: {len(tools)}")
    except Exception as exc:  # noqa: BLE001
        FAILURES.append(f"ios-device import failed: {type(exc).__name__}: {exc}")

    try:
        import frida  # noqa: F401

        print(f"frida: {frida.__version__}")
    except Exception as exc:  # noqa: BLE001
        FAILURES.append(f"frida import failed: {exc}")

    try:
        import mcp  # noqa: F401

        print("mcp: ok")
    except Exception as exc:  # noqa: BLE001
        FAILURES.append(f"mcp import failed: {exc}")

    for relative in (
        "mcp/ios-device-mcp/server.py",
        "mcp/ida-pro-mcp/src/ida_pro_mcp/server.py",
        "setup.ps1",
    ):
        raw = (ROOT / relative).read_bytes()
        check(not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM found: {relative}")

    if "--manifest" in sys.argv:
        verify_manifest()

    return finish()


if __name__ == "__main__":
    raise SystemExit(main())
