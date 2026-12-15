#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ios-device-mcp —— 越狱 iPhone 设备操作 MCP(自建)。

通过 usbmux 直连设备(SSH 免 relay):
  - root SSH 命令执行(仅密钥免密,自动设 rootless PATH;拒绝 root 密码回退)
  - 文件上传/下载(SFTP)
  - 已装 App 枚举
  - 有界只读诊断(syslog/Crash-Jetsam 列表/有限 PCAP)
  - frida 注入(默认 spawn + 走魔改 27045;裸 JS 无 ObjC/require)
  - Sileo/包管理(ios_apt_*)
  - SSH 认证修复(ios_setup_auth: mobile+sudo 推公钥;sshd 禁 root 密码)

设备: 按 CLAUDE.md 与本轮完整身份核验，不内置历史设备默认值。
frida: 设备端只连 coreservd@27045；本地 FRIDA_REMOTE 端口可避冲突，自动 relay 到设备 27045。
设备: IOS_DEVICE_UDID 支持逗号分隔候选列表；为空则自动检测唯一在线设备。
      多台在线时按候选顺序取第一个命中；全部不命中或无法判定才报错。禁 --set-default 抢 27042。
OTA 清空 /var/jb 后:重装 openssh → ios_setup_auth 恢复密钥。
"""
import hashlib
import math
import os
import json
import queue
import re
import secrets
import shlex
import socket
import stat
import subprocess
import sys
import threading
import time
import types
from urllib.parse import urlsplit

import paramiko
from tidevice import Device, Usbmux
import frida
from mcp.server.fastmcp import FastMCP

HERE = os.path.dirname(os.path.abspath(__file__))
KEY_PATH = os.path.normpath(os.path.join(HERE, "..", "..", "frida-mod", "keys", "id_ios"))
PUBKEY_PATH = os.path.normpath(os.path.join(HERE, "..", "..", "frida-mod", "keys", "id_ios.pub"))
# root 只走密钥；鉴权恢复显式调用 ios_setup_auth，经 mobile 密码 + sudo。
# apt 取源走代理(设备 GitHub/外网不通时),如 IOS_APT_PROXY=http://PROXY_HOST:PORT
_APT_PROXY = os.environ.get("IOS_APT_PROXY", "")
ROOTLESS_PATH = "export PATH=/var/jb/usr/bin:/var/jb/bin:/var/jb/usr/sbin:/var/jb/sbin:$PATH; "
FRIDA_REMOTE = os.environ.get("FRIDA_REMOTE", "127.0.0.1:27045")
FRIDA_DEVICE_PORT = int(os.environ.get("FRIDA_DEVICE_PORT", "27045"))
FRIDA_RELAY_TIMEOUT = max(15.0, float(os.environ.get("FRIDA_RELAY_TIMEOUT", "20")))
FRIDA_CONNECT_TIMEOUT = max(15.0, float(os.environ.get("FRIDA_CONNECT_TIMEOUT", "20")))
if not math.isfinite(FRIDA_RELAY_TIMEOUT) or not math.isfinite(FRIDA_CONNECT_TIMEOUT):
    raise ValueError("FRIDA_RELAY_TIMEOUT/FRIDA_CONNECT_TIMEOUT 必须是有限秒数")
IOS_DEVICE_UDID = os.environ.get("IOS_DEVICE_UDID", "").strip()


def _device_candidates() -> tuple[str, ...]:
    """候选列表: 逗号/分号/空白分隔。空 = 自动检测唯一在线设备。

    每次现读 IOS_DEVICE_UDID，避免与模块级快照形成双真源。
    """
    return tuple(token for token in re.split(r"[,;\s]+", IOS_DEVICE_UDID) if token)
_TIDEVICE = os.path.normpath(os.path.join(HERE, "..", "..", ".venv", "Scripts", "tidevice.exe"))
_FRIDA_RELAY_LOCK = threading.Lock()
_FRIDA_CONNECT_LOCK = threading.Lock()
_DEBIAN_PACKAGE_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]*(?::[a-z0-9][a-z0-9-]*)?$")

mcp = FastMCP("ios-device")


def _split_host_port(host_port: str) -> tuple[str, int]:
    if not isinstance(host_port, str):
        raise ValueError(f"非法 host:port: {host_port!r}")
    value = host_port.strip()
    if value.startswith("["):
        end = value.find("]")
        if end < 0 or end + 1 >= len(value) or value[end + 1] != ":":
            raise ValueError(f"非法 host:port: {host_port!r}")
        host, port_text = value[1:end], value[end + 2:]
    else:
        host, sep, port_text = value.rpartition(":")
        if not sep:
            raise ValueError(f"缺少端口: {host_port!r}")
    if not host:
        host = "127.0.0.1"
    port = int(port_text)
    if not 1 <= port <= 65535:
        raise ValueError(f"端口越界: {port}")
    return host, port


def _laohe_call_with_timeout(fn, timeout: float, label: str):
    """给没有 timeout 参数的 frida Python API 加等待上限。"""
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout 必须是正的有限秒数")
    result_queue: queue.Queue = queue.Queue(maxsize=1)

    def _runner() -> None:
        try:
            result_queue.put((True, fn()))
        except Exception as exc:
            result_queue.put((False, exc))

    thread = threading.Thread(target=_runner, name=f"ios-device-{label}", daemon=True)
    thread.start()
    try:
        ok, value = result_queue.get(timeout=timeout)
    except queue.Empty as exc:
        raise TimeoutError(f"{label} 超过 {timeout:.0f}s；疑似僵尸 relay/设备端 frida 卡死") from exc
    if ok:
        return value
    raise value


def _port_open(host_port: str, timeout: float = 0.4) -> bool:
    try:
        host, port = _split_host_port(host_port)
    except (TypeError, ValueError):
        return False
    s = None
    try:
        s = socket.create_connection((host, port), timeout=timeout)
        return True
    except OSError:
        return False
    finally:
        if s is not None:
            try:
                s.close()
            except OSError:
                pass


def _relay_owner_udid(host_port: int) -> str | None:
    """从本机进程命令行读出占用 host_port 的 tidevice relay 所绑 UDID。

    只认 `tidevice ... -u <udid> relay <host_port> ...` 形态；读不到返回 None。
    用于换机后识别陈旧 relay，不据此推断设备端状态。
    """
    try:
        import psutil
    except Exception:
        return None
    try:
        for conn in psutil.net_connections(kind="tcp"):
            if not conn.laddr or conn.laddr.port != host_port:
                continue
            if conn.status != psutil.CONN_LISTEN or not conn.pid:
                continue
            try:
                argv = psutil.Process(conn.pid).cmdline()
            except Exception:
                continue
            if "relay" not in argv:
                continue
            for index, token in enumerate(argv):
                if token in {"-u", "--udid"} and index + 1 < len(argv):
                    return argv[index + 1]
    except Exception:
        return None
    return None


def _stop_relay(host_port: int) -> None:
    """终止占用 host_port 的 tidevice relay 进程树，等端口释放。

    只清理命令行含 relay 且绑定该端口的进程；失败不抛，交给后续 Popen 报错。
    """
    try:
        import psutil
    except Exception:
        return
    victims = []
    try:
        for conn in psutil.net_connections(kind="tcp"):
            if not conn.laddr or conn.laddr.port != host_port:
                continue
            if conn.status != psutil.CONN_LISTEN or not conn.pid:
                continue
            try:
                proc = psutil.Process(conn.pid)
                if "relay" not in proc.cmdline():
                    continue
                victims.append(proc)
            except Exception:
                continue
    except Exception:
        return
    for proc in victims:
        try:
            for child in proc.children(recursive=True):
                try:
                    child.terminate()
                except Exception:
                    pass
            proc.terminate()
        except Exception:
            pass
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        if not _port_open(FRIDA_REMOTE):
            return
        time.sleep(0.1)
    for proc in victims:
        try:
            proc.kill()
        except Exception:
            pass


def _ensure_frida_relay() -> None:
    """幂等起 host 端口 -> 设备 27045 relay；换机时替换绑错设备的陈旧 relay。"""
    if FRIDA_DEVICE_PORT != 27045:
        raise RuntimeError("FRIDA_DEVICE_PORT 必须固定为 27045，拒绝原版或未知设备端口")
    host, host_port = _split_host_port(FRIDA_REMOTE)
    if host.lower() not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("本项目仅允许 loopback Frida 地址；远端身份未绑定，拒绝连接")
    # 本地已有监听也不能绕过设备锁定；否则陈旧/第三方 relay 可能把后续操作导向别的 iPhone。
    target_udid = _udid()
    if _port_open(FRIDA_REMOTE):
        owner = _relay_owner_udid(host_port)
        # 归属可读且就是本轮目标 → 直接复用；归属可读但指向别的设备 → 换 relay。
        # 归属不可读(第三方/旧版本) → 保持原行为复用，不擅自杀进程。
        if owner is None or owner.casefold() == target_udid.casefold():
            return
        _stop_relay(host_port)
    with _FRIDA_RELAY_LOCK:
        # 另一请求可能已在等待锁时把 relay 拉起。
        if _port_open(FRIDA_REMOTE):
            owner = _relay_owner_udid(host_port)
            if owner is None or owner.casefold() == target_udid.casefold():
                return
            _stop_relay(host_port)
        tidevice = _TIDEVICE if os.path.isfile(_TIDEVICE) else "tidevice"
        # relay 必须完全脱离 MCP 的 JSON-RPC stdio；继承 stdin 会延长宿主 pipe 生命周期，
        # 继承 stdout 则可能污染协议帧。三路都显式落到 DEVNULL，跨平台保持同一行为。
        kwargs = {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
        }
        if sys.platform == "win32":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0) | 0x00000200
        proc = subprocess.Popen(
            [
                tidevice,
                "-u",
                target_udid,
                "relay",
                str(host_port),
                str(FRIDA_DEVICE_PORT),
            ],
            **kwargs,
        )
        deadline = time.monotonic() + FRIDA_RELAY_TIMEOUT
        while True:
            time.sleep(0.2)
            if _port_open(FRIDA_REMOTE):
                return
            code = proc.poll()
            if code is not None:
                raise RuntimeError(
                    f"tidevice relay {host_port} {FRIDA_DEVICE_PORT} 提前退出(code={code})"
                )
            if time.monotonic() >= deadline:
                try:
                    proc.terminate()
                    proc.wait(timeout=2)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
                raise RuntimeError(
                    f"tidevice relay {host_port} {FRIDA_DEVICE_PORT} 在 "
                    f"{FRIDA_RELAY_TIMEOUT:.0f}s 内未监听。"
                    "先核完整 UDID、监听归属和本轮 relay 故障；"
                    "监听或超时不授权清理已有通道或恢复设备服务"
                )


# ---------- 连接助手 ----------
def _udid() -> str:
    """解析本轮目标设备。

    规则(按序):
      1. 枚举 usbmux；无设备直接失败。
      2. 有候选列表时按候选顺序取第一个完整命中；命中多台同一标识仍算歧义。
      3. 候选全不命中且只有一台在线 → 用该台(换机免改配置)。
      4. 候选全不命中且多台在线 → 失败并列出在线标识与候选，不猜。
      5. 无候选(未配置) → 仅唯一在线设备可用，多台则失败。
    只接受完整标识相等，前缀不参与匹配。
    """
    devs = Usbmux().device_list()
    if not devs:
        raise RuntimeError("没有 usbmux 设备(检查数据线/tidevice)")
    online = [d.udid for d in devs]
    candidates = _device_candidates()
    if candidates:
        for candidate in candidates:
            matches = [u for u in online if u.casefold() == candidate.casefold()]
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                raise RuntimeError(
                    f"完整 IOS_DEVICE_UDID 命中多台设备，拒绝猜测: {', '.join(matches)}"
                )
        if len(online) == 1:
            return online[0]
        raise RuntimeError(
            "候选 IOS_DEVICE_UDID 均未命中且在线多台，拒绝猜测；"
            f"候选: {', '.join(candidates)}；当前 usbmux: {', '.join(online)}"
        )
    if len(online) == 1:
        return online[0]
    raise RuntimeError(
        "IOS_DEVICE_UDID 未配置且在线多台，拒绝猜测；"
        f"当前 usbmux: {', '.join(online)}。配置候选列表或只连一台"
    )


def _close_ssh(client=None, conn=None) -> None:
    if client is not None:
        try:
            client.close()
        except Exception:
            pass
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass


def _connect_usbmux_ssh(username: str, *, password: str | None = None, pkey=None):
    if username == "root" and password is not None:
        raise ValueError("root 禁止密码认证；仅允许密钥，恢复请显式使用 mobile+sudo")
    conn = None
    client = None
    try:
        d = Device(_udid())
        conn = d.create_inner_connection(22)
        sock = conn.get_socket()
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(
            hostname="ios-device", port=22, username=username, password=password, pkey=pkey,
            sock=sock, allow_agent=False, look_for_keys=False,
            timeout=15, banner_timeout=20, auth_timeout=15,
        )
        client.get_transport().set_keepalive(30)
        client._keep_conn = conn
        return client, conn
    except Exception:
        _close_ssh(client, conn)
        raise


def _ssh_client(retries: int = 3):
    """经 usbmux 建立仅密钥的 root SSH；失败不自动尝试 root 密码或写认证状态。"""
    last_err = None
    for attempt in range(retries):
        try:
            key = paramiko.Ed25519Key.from_private_key_file(KEY_PATH)
            return _connect_usbmux_ssh("root", pkey=key)
        except paramiko.ssh_exception.AuthenticationException as exc:
            last_err = (f"密钥被拒({exc})；未尝试 root 密码。"
                        "证实鉴权缺口且允许恢复时，显式调用 ios_setup_auth(mobile+sudo)")
        except RuntimeError:
            # Preserve fail-fast identity/policy errors; retries must not guess
            # another device or delay a deterministic configuration rejection.
            raise
        except Exception as exc:
            last_err = f"{type(exc).__name__}: {exc}"
        if attempt < retries - 1:
            time.sleep(2.0)
    raise RuntimeError(f"SSH 连接失败({retries} 次重试后): {last_err}")


def _frida_device(modded: bool = True):
    """默认连魔改 frida（本地主机端口自动 relay 到设备 coreservd:27045）。
    不提供 stock/USB fallback；原版安装状态不决定本项目入口，勿 --set-default 抢 27042。
    握手 hang 仅是现象，先核完整身份、监听归属和具体故障；不据此自动恢复设备。"""
    if modded:
        addr = FRIDA_REMOTE
        # relay 冷启动和 Frida 握手是两个独立慢阶段，分别计时，不能共用 20s 总窗口。
        _ensure_frida_relay()
        mgr = frida.get_device_manager()

        def _connect_and_probe():
            if not _FRIDA_CONNECT_LOCK.acquire(blocking=False):
                raise RuntimeError("上一轮 frida 握手仍在阻塞，拒绝重入；先核该轮收尾与故障证据，不自动清理 relay 或重启设备服务")
            try:
                for dev in mgr.enumerate_devices():
                    if dev.id in {addr, f"socket@{addr}"}:
                        try:
                            dev.enumerate_processes()
                            return dev
                        except Exception:
                            pass
                dev = mgr.add_remote_device(addr)
                dev.enumerate_processes()
                return dev
            finally:
                _FRIDA_CONNECT_LOCK.release()

        try:
            return _laohe_call_with_timeout(
                _connect_and_probe, FRIDA_CONNECT_TIMEOUT, f"frida 握手 {addr}"
            )
        except Exception as e:
            raise RuntimeError(
                f"魔改 frida {addr} 不可达 ({e})；拒绝 fallback USB。"
                "先核完整 UDID、监听归属与具体故障；超时不证明设备端故障，"
                "不自动清理已有 relay、spawn 或重启设备服务。"
            ) from e
    raise RuntimeError("本项目不走 USB 原版 27042。请用默认 modded=True")


def _munian_lockdown_summary() -> str:
    """读取不依赖越狱/SSH 的 usbmux 基本信息，只暴露诊断所需字段。"""
    udid = _udid()
    device = Device(udid)
    info = device.device_info()
    try:
        market_name = device.get_value("MarketingName")
    except Exception:
        market_name = None
    model = market_name or info.get("ProductType") or "unknown"
    version = info.get("ProductVersion") or "unknown"
    build = info.get("BuildVersion") or "unknown"
    arch = info.get("CPUArchitecture") or "unknown"
    name = info.get("DeviceName") or "unknown"
    return (
        "---usb---\n"
        f"{name} / {model} / iOS {version} ({build}) / {arch}\n"
        f"UDID: {udid}"
    )


def _pmd3_argv(parts: list[str], udid: str) -> list[str]:
    """始终经当前 MCP Python 启动 pymobiledevice3，并显式锁定设备。"""
    return [
        sys.executable, "-m", "pymobiledevice3", "--no-color",
        *parts, "--udid", udid,
    ]


def _diagnostic_popen_kwargs(stdout) -> dict:
    kwargs = {
        "stdin": subprocess.DEVNULL,
        "stdout": stdout,
        "stderr": subprocess.PIPE,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return kwargs


def _terminate_diagnostic_process(proc) -> None:
    """只终止本轮新起的诊断子进程；先温和退出，再有限等待后 kill。"""
    if proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=2)
    except Exception:
        try:
            proc.kill()
            proc.wait(timeout=2)
        except Exception:
            pass


def _append_bounded_utf8(parts: list[bytes], chunk: bytes, state: dict, limit: int) -> None:
    """持续排空 pipe，但只保留有限字节。"""
    remaining = limit - state["bytes"]
    if remaining > 0:
        kept = chunk[:remaining]
        parts.append(kept)
        state["bytes"] += len(kept)
    if len(chunk) > max(remaining, 0):
        state["truncated"] = True


def _run_pmd3_text(
    argv: list[str], *, timeout: float, literal_filter: str,
    max_lines: int, max_bytes: int, stop_at_limit: bool,
) -> dict:
    """无 shell 流式读取文本；达到时间/行数/字节上限就清理子进程。"""
    proc = subprocess.Popen(argv, **_diagnostic_popen_kwargs(subprocess.PIPE))
    lines: list[str] = []
    stdout_state = {"bytes": 0, "truncated": False}
    stderr_parts: list[bytes] = []
    stderr_state = {"bytes": 0, "truncated": False}
    full = threading.Event()
    needle = literal_filter.casefold()

    def _drain_stdout() -> None:
        try:
            for raw in iter(proc.stdout.readline, b""):
                line = raw.decode("utf-8", "replace").rstrip("\r\n")
                if needle and needle not in line.casefold():
                    continue
                encoded = line.encode("utf-8", "replace")
                remaining = max_bytes - stdout_state["bytes"]
                if len(lines) >= max_lines or remaining <= 0:
                    stdout_state["truncated"] = True
                    full.set()
                    continue
                if len(encoded) > remaining:
                    line = encoded[:remaining].decode("utf-8", "ignore")
                    encoded = line.encode("utf-8")
                    stdout_state["truncated"] = True
                lines.append(line)
                stdout_state["bytes"] += len(encoded)
                if len(lines) >= max_lines or stdout_state["bytes"] >= max_bytes:
                    full.set()
        finally:
            try:
                proc.stdout.close()
            except Exception:
                pass

    def _drain_stderr() -> None:
        try:
            for chunk in iter(lambda: proc.stderr.read(4096), b""):
                _append_bounded_utf8(stderr_parts, chunk, stderr_state, 8192)
        finally:
            try:
                proc.stderr.close()
            except Exception:
                pass

    stdout_thread = threading.Thread(
        target=_drain_stdout, name="ios-diagnostics-stdout", daemon=True
    )
    stderr_thread = threading.Thread(
        target=_drain_stderr, name="ios-diagnostics-stderr", daemon=True
    )
    stdout_thread.start()
    stderr_thread.start()
    deadline = time.monotonic() + timeout
    stop_reason = "exit"
    while proc.poll() is None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            stop_reason = "timeout"
            break
        if stop_at_limit and full.wait(timeout=min(0.05, remaining)):
            stop_reason = "limit"
            break
        if not stop_at_limit:
            time.sleep(min(0.05, remaining))
    if proc.poll() is None:
        _terminate_diagnostic_process(proc)
    stdout_thread.join(timeout=2)
    stderr_thread.join(timeout=2)
    return {
        "returncode": proc.poll(),
        "lines": lines,
        "stderr": b"".join(stderr_parts).decode("utf-8", "replace").rstrip(),
        "stop_reason": stop_reason,
        "truncated": bool(stdout_state["truncated"] or stop_reason == "limit"),
    }


def _run_pmd3_capture(argv: list[str], timeout: float) -> dict:
    """PCAP 正文只落文件；stdout 丢弃，stderr 有界，超时必清理。"""
    proc = subprocess.Popen(argv, **_diagnostic_popen_kwargs(subprocess.DEVNULL))
    stderr_parts: list[bytes] = []
    stderr_state = {"bytes": 0, "truncated": False}

    def _drain_stderr() -> None:
        try:
            for chunk in iter(lambda: proc.stderr.read(4096), b""):
                _append_bounded_utf8(stderr_parts, chunk, stderr_state, 8192)
        finally:
            try:
                proc.stderr.close()
            except Exception:
                pass

    stderr_thread = threading.Thread(
        target=_drain_stderr, name="ios-diagnostics-pcap-stderr", daemon=True
    )
    stderr_thread.start()
    deadline = time.monotonic() + timeout
    stop_reason = "exit"
    while proc.poll() is None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            stop_reason = "timeout"
            break
        time.sleep(min(0.05, remaining))
    if proc.poll() is None:
        _terminate_diagnostic_process(proc)
    stderr_thread.join(timeout=2)
    return {
        "returncode": proc.poll(),
        "stderr": b"".join(stderr_parts).decode("utf-8", "replace").rstrip(),
        "stop_reason": stop_reason,
    }


def _diagnostic_text(value: str, label: str) -> str:
    text = value.strip()
    if len(text) > 200:
        raise ValueError(f"{label} 最长 200 个字符")
    if any(ch in text for ch in "\r\n\x00"):
        raise ValueError(f"{label} 不能含换行/NUL")
    return text


def _crash_timestamp(path: str) -> str:
    match = re.search(r"(\d{4}-\d{2}-\d{2})-(\d{6})", path)
    return "" if match is None else "".join(match.groups())


def _is_crash_report(path: str) -> bool:
    lowered = path.casefold()
    name = lowered.rsplit("/", 1)[-1]
    if not path.startswith("/") or name.startswith("analytics-"):
        return False
    return "jetsamevent-" in name or ".ips" in name or name.endswith(".crash") or ".panic" in name


def _file_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


# ---------- 工具 ----------
@mcp.tool()
def ios_ssh(cmd: str, timeout: int = 60) -> str:
    """在越狱 iPhone 上以 root 执行 shell 命令(已自动设好 rootless PATH /var/jb/...)。返回 stdout+stderr 合并文本。
    例: ios_ssh("dpkg -l | grep frida") / ios_ssh("otool -l /path/bin | grep cryptid")"""
    try:
        client, conn = _ssh_client()
    except Exception as e:
        return f"[连接失败] {type(e).__name__}: {e}"
    try:
        stdin, stdout, stderr = client.exec_command(ROOTLESS_PATH + cmd, timeout=timeout)
        out = stdout.read().decode("utf-8", "replace")
        err = stderr.read().decode("utf-8", "replace")
        return (out + err).rstrip() or "(无输出)"
    except Exception as e:
        return f"[执行失败] {type(e).__name__}: {e}"
    finally:
        _close_ssh(client, conn)


@mcp.tool()
def ios_push(local_path: str, remote_path: str) -> str:
    """把主机文件上传到设备(SFTP,root 权限)。remote_path 用 rootless 真实路径,如 /var/jb/tmp/x。"""
    if not os.path.exists(local_path):
        return f"[错误] 本地文件不存在: {local_path}"
    try:
        client, conn = _ssh_client()
    except Exception as e:
        return f"[连接失败] {type(e).__name__}: {e}"
    sftp = None
    try:
        sftp = client.open_sftp()
        sftp.put(local_path, remote_path)
        st = sftp.stat(remote_path)
        return f"已上传 -> {remote_path} ({st.st_size} bytes)"
    except Exception as e:
        return f"[上传失败] {type(e).__name__}: {e}"
    finally:
        if sftp is not None:
            try:
                sftp.close()
            except Exception:
                pass
        _close_ssh(client, conn)


@mcp.tool()
def ios_pull(remote_path: str, local_path: str) -> str:
    """把设备文件下载到主机(SFTP,root 权限)。用于取砸壳产物/dump/配置等。"""
    try:
        client, conn = _ssh_client()
    except Exception as e:
        return f"[连接失败] {type(e).__name__}: {e}"
    sftp = None
    local_abs = os.path.abspath(local_path)
    local_tmp = f"{local_abs}.part-{secrets.token_hex(8)}"
    try:
        os.makedirs(os.path.dirname(local_abs), exist_ok=True)
        sftp = client.open_sftp()
        sftp.get(remote_path, local_tmp)
        os.replace(local_tmp, local_abs)
        return f"已下载 {remote_path} -> {local_path} ({os.path.getsize(local_abs)} bytes)"
    except Exception as e:
        return f"[下载失败] {type(e).__name__}: {e}"
    finally:
        if sftp is not None:
            try:
                sftp.close()
            except Exception:
                pass
        try:
            if os.path.exists(local_tmp):
                os.remove(local_tmp)
        except OSError:
            pass
        _close_ssh(client, conn)


@mcp.tool()
def ios_info() -> str:
    """设备概况:USB 型号/系统始终先查；SSH 可用时再查越狱、魔改 frida 与工具。"""
    try:
        usb_info = _munian_lockdown_summary()
    except Exception as e:
        return f"[USB 失败] {type(e).__name__}: {e}"
    client = conn = None
    try:
        client, conn = _ssh_client()
        stdin, stdout, stderr = client.exec_command(
            ROOTLESS_PATH
            + "uname -a; echo '---'; "
            + "sw_vers 2>/dev/null || echo no-sw_vers; echo '---jb---'; "
            + "ls -d /var/jb >/dev/null 2>&1 && echo 'rootless越狱 /var/jb OK' || echo 'NO /var/jb (越狱未激活或 OTA 清空)'; "
            + "echo '---frida(modded)---'; "
            + "ps -axo pid,user,comm 2>/dev/null | grep -E 'coreservd$|coreservice\\.dylib$' "
            + "|| echo 'coreservd/coreservice 未在跑'; "
            + "launchctl list 2>/dev/null | grep 're\\.coreload' || echo 'daemon re.coreload.* 未注册'; "
            + "ls -l /var/jb/usr/sbin/coreservd /var/jb/usr/lib/frida-2.0/coreservice.dylib 2>&1; "
            + "echo '---tools---'; "
            + "for t in otool ldid jtool2 debugserver sshd; do "
            + "command -v $t >/dev/null 2>&1 && echo \"  $t OK\" || echo \"  $t MISSING\"; done",
            timeout=30,
        )
        info = stdout.read().decode("utf-8", "replace") + stderr.read().decode("utf-8", "replace")
        return f"{usb_info}\n---ssh---\n{info.rstrip()}"
    except Exception as e:
        return (
            f"{usb_info}\n---ssh---\n"
            f"[降级] {type(e).__name__}: {e}\n"
            "USB 已连接；SSH/SFTP/apt 暂不可用。Frida 链路可另用 ios_apps 验证。"
        )
    finally:
        _close_ssh(client, conn)


_OFFLINE_RESPONSE_BYTES = 128 * 1024


def _offline_error(action, code, message):
    return json.dumps({
        "ok": False, "action": action, "scope": "host_only",
        "device_contacted": False, "runtime_validated": False,
        "error": {"code": str(code)[:120], "message": str(message)[:1024]},
    }, ensure_ascii=False, allow_nan=False)


def _offline_source_module(filename):
    """Load only the two trusted project helpers, without executing a CLI/native import.

    Compile source directly rather than import/cache bytecode. Candidate packages
    and Mach-O inputs are inspected as data by those stdlib-only helpers.
    """
    if filename not in {"inspect_host_toolchain.py", "inspect_macho.py"}:
        raise ValueError("Unknown offline helper")
    root = os.path.abspath(os.path.join(HERE, "..", ".."))
    path = os.path.join(root, "tools", filename)
    current = path
    while True:
        facts = os.lstat(current)
        if stat.S_ISLNK(facts.st_mode) or getattr(facts, "st_file_attributes", 0) & 0x400:
            raise ValueError("Offline helper symlink/reparse paths are unsupported")
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    with open(path, "rb") as stream:
        source = stream.read(256 * 1024 + 1)
    if len(source) > 256 * 1024:
        raise ValueError("Offline helper source byte budget exceeded")
    module = types.ModuleType("_ios_offline_" + filename.removesuffix(".py"))
    module.__file__ = path
    exec(compile(source, path, "exec"), module.__dict__)
    module._offline_source_sha256 = hashlib.sha256(source).hexdigest()
    return module


def _offline_project_input(raw):
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 4096:
        raise ValueError("Explicit project-local input_path is required")
    if raw.startswith(("\\\\", "//")) or "://" in raw or "\x00" in raw:
        raise ValueError("Remote or special input paths are unsupported")
    _, tail = os.path.splitdrive(raw)
    if ":" in tail:
        raise ValueError("Alternate data streams are unsupported")
    root = os.path.abspath(os.path.join(HERE, "..", ".."))
    path = os.path.abspath(raw if os.path.isabs(raw) else os.path.join(root, raw))
    if os.path.normcase(os.path.commonpath([root, path])) != os.path.normcase(root):
        raise ValueError("MCP offline inputs must stay inside the project root; use the explicit local CLI for other files")
    return path


def _offline_diagnostics(action, filter, input_path, compare_path, output_path):
    """Pure host actions; must return before _udid, Frida, SSH or subprocess work."""
    try:
        if not all(isinstance(value, str) for value in (filter, input_path, compare_path, output_path)):
            return _offline_error(action, "E_ARGUMENT", "Offline path/group fields must be text")
        if output_path:
            return _offline_error(action, "E_ARGUMENT", "MCP offline actions never write output files; use a CLI with a new output path")
        if action == "host_toolchain":
            if input_path or compare_path:
                return _offline_error(action, "E_ARGUMENT", "host_toolchain does not accept binary input paths")
            helper = _offline_source_module("inspect_host_toolchain.py")
            root = os.path.abspath(os.path.join(HERE, "..", ".."))
            result = helper.inspect_environment(root, group=filter.strip().casefold() or "all")
        else:
            if filter:
                return _offline_error(action, "E_ARGUMENT", "Mach-O actions inspect all declared slices; filter is unsupported")
            path = _offline_project_input(input_path)
            helper = _offline_source_module("inspect_macho.py")
            if action == "macho_inspect":
                if compare_path:
                    return _offline_error(action, "E_ARGUMENT", "macho_inspect accepts only input_path")
                result = helper.inspect_file(path)
            elif action == "macho_compare":
                result = helper.verify_decryption(path, _offline_project_input(compare_path))
            else:
                return _offline_error(action, "E_ARGUMENT", "Unknown offline action")
        response = {
            "ok": True, "action": action, "scope": "host_only", "device_contacted": False,
            "runtime_validated": False,
            "helper_sha256": getattr(helper, "_offline_source_sha256", None), "result": result,
        }
        payload = json.dumps(response, ensure_ascii=False, allow_nan=False)
        if len(payload.encode("utf-8")) > _OFFLINE_RESPONSE_BYTES:
            return _offline_error(action, "E_OUTPUT_BUDGET", "Report exceeds 128 KiB; use a narrower group or the local CLI; no partial success returned")
        return payload
    except Exception as exc:
        return _offline_error(action, getattr(exc, "code", "E_OFFLINE"), str(exc))


@mcp.tool()
def ios_diagnostics(
    action: str, filter: str = "", duration: int = 5, limit: int = 20,
    output_path: str = "", packet_count: int = 10, process: str = "",
    input_path: str = "", compare_path: str = "",
) -> str:
    """有界诊断。设备action=syslog|crash_list|pcap；纯host动作不连接设备。

    host_toolchain: filter=core|analysis|all(默认)，仅本地依赖/脚本元数据，不import候选包。
    macho_inspect: input_path=项目内Mach-O；macho_compare: input_path=原件，compare_path=候选。
    纯host动作不写output_path、不探测设备/端口；metadata/字节差异通过不证明真实解密或运行可用。
    syslog: duration=1..15 秒，filter 为字面量过滤，limit=1..200。
    crash_list: 只列最近 Crash/Jetsam 报告名，filter 为目标名字面量，limit=1..200。
    pcap: packet_count=1..100、duration=1..15 秒，可用 process 过滤；output_path
    必须是不存在的绝对本地路径。只返回路径/大小/SHA-256，不回传包体；不删除设备报告。
    """
    if not isinstance(action, str):
        return "[错误] action 必须是文本"
    selected = action.strip().casefold()
    if selected in {"host_toolchain", "macho_inspect", "macho_compare"}:
        return _offline_diagnostics(selected, filter, input_path, compare_path, output_path)
    if selected not in {"syslog", "crash_list", "pcap"}:
        return "[错误] action 只接受 host_toolchain / macho_inspect / macho_compare / syslog / crash_list / pcap"
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 200:
        return "[错误] limit 必须在 1..200"
    try:
        literal = _diagnostic_text(filter, "filter")
        process_name = _diagnostic_text(process, "process")
    except ValueError as exc:
        return f"[错误] {exc}"

    if selected in {"syslog", "pcap"}:
        if (not isinstance(duration, int) or isinstance(duration, bool)
                or not 1 <= duration <= 15):
            return "[错误] duration 必须在 1..15 秒"
    if selected == "pcap":
        if (not isinstance(packet_count, int) or isinstance(packet_count, bool)
                or not 1 <= packet_count <= 100):
            return "[错误] packet_count 必须在 1..100"
        if not output_path.strip() or not os.path.isabs(output_path):
            return "[错误] pcap output_path 必须是明确的绝对本地路径"
        destination = os.path.abspath(output_path)
        parent = os.path.dirname(destination)
        if not os.path.isdir(parent):
            return f"[错误] pcap 输出目录不存在: {parent}"
        if os.path.exists(destination):
            return f"[错误] pcap 目标已存在，拒绝覆盖: {destination}"

    try:
        udid = _udid()
    except Exception as exc:
        return f"[设备失败] {type(exc).__name__}: {exc}"

    if selected == "syslog":
        argv = _pmd3_argv(["syslog", "live-old"], udid)
        result = _run_pmd3_text(
            argv, timeout=float(duration), literal_filter=literal,
            max_lines=limit, max_bytes=64 * 1024, stop_at_limit=True,
        )
        if result["stop_reason"] == "exit" and result["returncode"] not in {0, None}:
            return f"[syslog失败] code={result['returncode']}: {result['stderr']}".rstrip()
        return json.dumps({
            "action": "syslog", "udid": udid, "duration": duration,
            "filter": literal, "count": len(result["lines"]),
            "stop_reason": result["stop_reason"],
            "truncated": result["truncated"], "lines": result["lines"],
        }, ensure_ascii=False)

    if selected == "crash_list":
        argv = _pmd3_argv(["crash", "ls", "--depth", "3"], udid)
        result = _run_pmd3_text(
            argv, timeout=30.0, literal_filter="", max_lines=8192,
            max_bytes=1024 * 1024, stop_at_limit=False,
        )
        if result["stop_reason"] != "exit":
            return "[crash_list失败] 30秒内未完成，诊断子进程已停止"
        if result["returncode"] != 0:
            return f"[crash_list失败] code={result['returncode']}: {result['stderr']}".rstrip()
        needle = literal.casefold()
        reports = [
            path for path in result["lines"]
            if _is_crash_report(path) and (not needle or needle in path.casefold())
        ]
        reports.sort(key=lambda path: (_crash_timestamp(path), path.casefold()), reverse=True)
        items = reports[:limit]
        return json.dumps({
            "action": "crash_list", "udid": udid, "filter": literal,
            "count": len(items),
            "truncated": bool(result["truncated"] or len(reports) > limit),
            "items": items,
        }, ensure_ascii=False)

    destination = os.path.abspath(output_path)
    partial = f"{destination}.part-{secrets.token_hex(8)}"
    reserved = False
    completed = False
    try:
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(descriptor)
        reserved = True
        parts = [
            "pcap", "--out", partial, "--count", str(packet_count),
        ]
        if process_name:
            parts.extend(["--process", process_name])
        argv = _pmd3_argv(parts, udid)
        result = _run_pmd3_capture(argv, float(duration))
        if result["stop_reason"] != "exit":
            return f"[pcap失败] 超时：超过 {duration}s，诊断子进程已停止"
        if result["returncode"] != 0:
            return f"[pcap失败] code={result['returncode']}: {result['stderr']}".rstrip()
        if not os.path.isfile(partial) or os.path.getsize(partial) <= 0:
            return "[pcap失败] 命令未产生有效 PCAP 文件"
        os.replace(partial, destination)
        completed = True
        return json.dumps({
            "action": "pcap", "udid": udid, "process": process_name,
            "packet_count": packet_count, "path": destination,
            "bytes": os.path.getsize(destination),
            "sha256": _file_sha256(destination),
        }, ensure_ascii=False)
    except FileExistsError:
        return f"[错误] pcap 目标已存在，拒绝覆盖: {destination}"
    except Exception as exc:
        return f"[pcap失败] {type(exc).__name__}: {exc}"
    finally:
        try:
            if os.path.exists(partial):
                os.remove(partial)
        except OSError:
            pass
        if reserved and not completed:
            try:
                if os.path.exists(destination):
                    os.remove(destination)
            except OSError:
                pass


@mcp.tool()
def ios_apps(filter: str = "") -> str:
    """枚举设备已装 App(bundle id + 名称 + pid)。filter 非空时按 bundle/名称过滤(不区分大小写)。"""
    try:
        dev = _frida_device()
        apps = dev.enumerate_applications()
        f = filter.lower().strip()
        rows = []
        for a in apps:
            if f and f not in (a.identifier + " " + (a.name or "")).lower():
                continue
            rows.append(f"  pid={a.pid or '-':<6} {a.identifier}  ({a.name})")
        return f"共 {len(rows)} 个:\n" + "\n".join(rows) if rows else "无匹配"
    except Exception as e:
        return f"[失败] {type(e).__name__}: {e}"


@mcp.tool()
def ios_frida(target: str, js: str, spawn: bool = True, wait: float = 0.8,
              action: str = "run", handle: str = "", ttl: float = 30,
              capture_dir: str = "", after: int = 0, limit: int = 100) -> str:
    """在独立owned worker中运行Hook；不自动创建relay、恢复服务或kill目标App。
    run为一次性窗口；start显式保留至stop/TTL（1..300s，含启动）；poll非消费游标，
    status/stop/forget控制本进程的opaque handle，不触设备。控制动作target/js传空串。
    spawn默认True，仅当前允许冷启动时使用；保留会话显式False+已核PID数字字符串。
    需现有已核身份/归属的loopback→设备27045 relay；完整UDID在子进程再次枚举相等。
    binary默认仅长度/hash；capture_dir显式指定项目内不存在的新目录才落盘。
    消息metadata为typed树，不再用default=str；取证成功不等于业务完成。
    强取消只确认本轮host worker已reap，remote Hook撤销/服务端副作用不据此保证。
    新源码需后续正常加载；此实现不重启任何已有MCP或会话。"""
    try:
        if action in {"run", "start"} and FRIDA_DEVICE_PORT != 27045:
            raise ValueError("FRIDA_DEVICE_PORT 必须为27045")
        root = os.path.dirname(os.path.dirname(HERE))
        if root not in sys.path:
            sys.path.insert(0, root)
        from tools.ios_frida_runtime import runtime_for, encode_response
        # worker 只接受单一完整标识；这里先解析成本轮实际设备，候选列表不直接下传。
        result = runtime_for(root).dispatch(
            target, js, spawn, wait, action=action, handle=handle, ttl=ttl,
            capture_dir=capture_dir, after=after, limit=limit,
            udid=_udid(), remote=FRIDA_REMOTE,
        )
        return encode_response(result)
    except Exception as exc:
        # Do not echo arbitrary script/payload/credential values from exceptions.
        return json.dumps({"ok": False, "error": {"code": getattr(exc, "code", "E_FRIDA_RUNTIME"),
                           "type": type(exc).__name__}, "handle": getattr(exc, "handle", None)}, ensure_ascii=False)


# ---------- Sileo / 包管理(rootless apt-dpkg) ----------
# Sileo 底层就是 /var/jb 的 apt/dpkg;以下工具 = AI 可用的命令行版 Sileo 包管理,
# 比 GUI 自动化稳得多。apt 取源若设备外网不通,设 IOS_APT_PROXY 走代理。

def _package_arg(pkg: str) -> str:
    value = pkg.strip()
    if not _DEBIAN_PACKAGE_RE.fullmatch(value):
        raise ValueError(f"非法 Debian 包名: {pkg!r}")
    return shlex.quote(value)


def _source_url(value: str) -> str:
    url = value.strip()
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"apt 源只接受 http/https URL: {value!r}")
    if any(ch.isspace() or ord(ch) < 32 for ch in url):
        raise ValueError("apt 源 URL 含空白或控制字符")
    if len(url) > 500:
        raise ValueError("apt 源 URL 最长 500 个字符")
    return url


def _apt_proxy_opts() -> str:
    """apt-get 的代理选项(仅 IOS_APT_PROXY 设了才有)。拼在 apt-get 与 operation 之间。"""
    if not _APT_PROXY:
        return ""
    return (
        "-o " + shlex.quote(f"Acquire::http::Proxy={_APT_PROXY}") + " "
        "-o " + shlex.quote(f"Acquire::https::Proxy={_APT_PROXY}") + " "
    )


@mcp.tool()
def ios_apt_update() -> str:
    """刷新 apt 源索引(= Sileo 刷新所有源)。rootless 走 /var/jb 的 apt。设备 GitHub/外网不通时设 IOS_APT_PROXY 环境变量走代理。"""
    return ios_ssh("apt-get " + _apt_proxy_opts() + "update", timeout=180)


@mcp.tool()
def ios_apt_search(query: str) -> str:
    """搜索 apt 源里的包(= Sileo 搜索)。返回 包名 + 简介。例: ios_apt_search('frida')"""
    value = query.strip()
    if not value or len(value) > 200:
        return "[错误] query 必须为 1..200 个字符"
    return ios_ssh(f"apt-cache search {shlex.quote(value)} 2>&1 | head -80", timeout=60)


@mcp.tool()
def ios_apt_info(pkg: str) -> str:
    """看包详情:候选版本/源/依赖/描述(= Sileo 包详情页)。例: ios_apt_info('re.frida.server')"""
    try:
        arg = _package_arg(pkg)
    except ValueError as exc:
        return f"[错误] {exc}"
    return ios_ssh(f"echo '=== policy ==='; apt-cache policy {arg} 2>&1; "
                   f"echo '=== show ==='; apt-cache show {arg} 2>&1 | head -50", timeout=60)


@mcp.tool()
def ios_apt_install(pkg: str) -> str:
    """安装包(= Sileo 安装),rootless 装到 /var/jb。例: ios_apt_install('re.frida.server')。装 tweak 后需 respring 生效,另调 ios_ssh('killall -9 SpringBoard')。"""
    try:
        arg = _package_arg(pkg)
    except ValueError as exc:
        return f"[错误] {exc}"
    return ios_ssh("apt-get " + _apt_proxy_opts() + f"install -y {arg}", timeout=300)


@mcp.tool()
def ios_apt_remove(pkg: str) -> str:
    """卸载包(= Sileo 卸载,含配置)。例: ios_apt_remove('re.frida.server')"""
    try:
        arg = _package_arg(pkg)
    except ValueError as exc:
        return f"[错误] {exc}"
    return ios_ssh(f"apt-get remove --purge -y {arg}", timeout=180)


@mcp.tool()
def ios_apt_list(pattern: str = "") -> str:
    """列已装包(dpkg -l)。pattern 非空按包名过滤。例: ios_apt_list('frida') 看已装 frida;ios_apt_list() 看总数+前40。"""
    if pattern:
        if len(pattern) > 200:
            return "[错误] pattern 最长 200 个字符"
        return ios_ssh(f"dpkg -l 2>/dev/null | grep -i -- {shlex.quote(pattern)}", timeout=60)
    return ios_ssh("echo '已装包总数:'; dpkg -l 2>/dev/null | grep -c '^ii'; echo '--- 前40 ---'; dpkg -l 2>/dev/null | head -40", timeout=60)


@mcp.tool()
def ios_apt_sources(add: str = "", remove: str = "") -> str:
    """管理 apt 源(= Sileo 源页)。无参=列当前源;add=https://repo.xxx/ 加源;remove=https://repo.xxx/ 删源。加删后建议 ios_apt_update()。"""
    src_dir = "/var/jb/etc/apt/sources.list.d"

    def _safe(u: str) -> str:
        stem = "".join(c if c.isalnum() else "_" for c in u)[:80]
        digest = hashlib.sha256(u.encode("utf-8")).hexdigest()[:12]
        return f"{stem}_{digest}"

    def _legacy_target(u: str) -> str | None:
        # Round 4 之前直接把整条 URL 清洗成文件名；只兼容设备文件名上限内的旧产物。
        legacy = "".join(c if c.isalnum() else "_" for c in u) + ".list"
        if len(legacy.encode("utf-8")) > 255:
            return None
        return shlex.quote(f"{src_dir}/{legacy}")

    if add and remove:
        return "[错误] add/remove 不能同时指定"
    if add:
        try:
            url = _source_url(add)
        except ValueError as exc:
            return f"[错误] {exc}"
        s = _safe(url)
        source_line = shlex.quote(f"deb {url} ./")
        target = shlex.quote(f"{src_dir}/{s}.list")
        legacy = _legacy_target(url)
        cleanup = f" && rm -f -- {legacy}" if legacy and legacy != target else ""
        return ios_ssh(
            f"printf '%s\\n' {source_line} > {target}{cleanup} && echo 'added' && cat {target}",
            timeout=30,
        )
    if remove:
        try:
            url = _source_url(remove)
        except ValueError as exc:
            return f"[错误] {exc}"
        s = _safe(url)
        target = shlex.quote(f"{src_dir}/{s}.list")
        legacy = _legacy_target(url)
        targets = f"{target} {legacy}" if legacy and legacy != target else target
        return ios_ssh(f"rm -f -- {targets} && echo 'removed'", timeout=30)
    return ios_ssh(f"echo '=== sources.list.d ==='; ls {src_dir}/ 2>/dev/null; "
                   "echo '=== apt resolved sources ==='; apt-cache policy 2>/dev/null | grep -E '^ [0-9]+' | head -40", timeout=30)


@mcp.tool()
def ios_apt_install_deb(remote_deb: str) -> str:
    """dpkg -i 装设备上已有 .deb(= Sileo 装 deb 文件)。先 ios_push 上传 deb 再传此路径。例: ios_apt_install_deb('/var/jb/tmp/x.deb')"""
    value = remote_deb.strip()
    if not value.startswith("/") or not value.lower().endswith(".deb") or "\x00" in value:
        return "[错误] remote_deb 必须是设备上的绝对 .deb 路径"
    return ios_ssh(f"dpkg -i -- {shlex.quote(value)}", timeout=180)


# ---------- SSH 认证修复 ----------
def _ssh_password_client(username: str, password: str):
    return _connect_usbmux_ssh(username, password=password)


@mcp.tool()
def ios_setup_auth(password: str) -> str:
    """修复 SSH 密钥免密:把主机公钥写入设备 root authorized_keys。
    sshd 禁 root 密码(prohibit-password)。默认用 mobile 密码 + sudo -S 提权写入。
    场景:OTA 清空 /var/jb 重装 openssh 后。password=设备 mobile 登录密码。"""
    if not password or any(ch in password for ch in "\r\n\x00"):
        return "[错误] password 不能为空且不能含换行/NUL"
    if not os.path.exists(PUBKEY_PATH):
        return f"[错误] 公钥不存在: {PUBKEY_PATH}"
    with open(PUBKEY_PATH, encoding="utf-8") as pub_file:
        pub = pub_file.read().strip()
    if not pub:
        return f"[错误] 公钥为空: {PUBKEY_PATH}"
    if "'" in pub or "\n" in pub:
        return "[错误] 公钥含非法字符,拒写"
    write_sh = (
        "set -eu\n"
        "export PATH=/var/jb/usr/bin:/var/jb/bin:/var/jb/usr/sbin:/var/jb/sbin:$PATH\n"
        "home=$(getent passwd root 2>/dev/null | cut -d: -f6 || true)\n"
        "[ -n \"$home\" ] || home=/var/root\n"
        "case \"$home\" in /*) ;; *) echo 'invalid root home' >&2; exit 1;; esac\n"
        "echo \"root home=$home\"\n"
        "mkdir -p \"$home/.ssh\"\n"
        "touch \"$home/.ssh/authorized_keys\"\n"
        f"grep -qF '{pub}' \"$home/.ssh/authorized_keys\" || printf '%s\\n' '{pub}' >> \"$home/.ssh/authorized_keys\"\n"
        "chmod 700 \"$home/.ssh\"\n"
        "chmod 600 \"$home/.ssh/authorized_keys\"\n"
        "echo 'authorized_keys updated'\n"
    )
    client = conn = None
    mode = "mobile+sudo"
    try:
        client, conn = _ssh_password_client("mobile", password)
    except Exception as exc:
        return (
            f"[密码连接失败] mobile({type(exc).__name__}: {exc})；未尝试 root 密码。"
            "先核当前鉴权缺口、mobile 账号与恢复条件，不自动切换认证路径。"
        )
    remote_sh = f"/var/tmp/ios_setup_auth-{secrets.token_hex(8)}.sh"
    sftp = None
    try:
        sftp = client.open_sftp()
        with sftp.file(remote_sh, "w") as f:
            f.write(write_sh)
        sftp.chmod(remote_sh, 0o700)
        sftp.close()
        sftp = None
        cmd = ROOTLESS_PATH + f"sudo -S -p '' /var/jb/bin/sh {shlex.quote(remote_sh)} 2>&1"
        stdin, out, err = client.exec_command(cmd, timeout=30)
        stdin.write(password + "\n")
        stdin.flush()
        stdin.channel.shutdown_write()
        res = out.read().decode("utf-8", "replace") + err.read().decode("utf-8", "replace")
        exit_status = out.channel.recv_exit_status()
        if exit_status != 0:
            return f"[写公钥失败] 远端退出码 {exit_status} ({mode}):\n{res}".rstrip()
        return f"✓ 公钥写入脚本执行成功({mode}):\n{res}\n→ 下次 ios_ssh 应走密钥免密".rstrip()
    except Exception as e:
        return f"[写公钥失败] {type(e).__name__}: {e}"
    finally:
        if sftp is not None:
            try:
                sftp.close()
            except Exception:
                pass
        if client is not None:
            cleanup_sftp = None
            try:
                cleanup_sftp = client.open_sftp()
                cleanup_sftp.remove(remote_sh)
            except Exception:
                pass
            finally:
                if cleanup_sftp is not None:
                    try:
                        cleanup_sftp.close()
                    except Exception:
                        pass
        _close_ssh(client, conn)


if __name__ == "__main__":
    mcp.run()
