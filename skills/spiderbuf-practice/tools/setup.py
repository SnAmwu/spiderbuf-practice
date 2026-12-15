#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""spiderbuf-practice skill 工具链安装器（跨 harness 版）。

免安装设计：SKILL.md + references/ + scripts/（轻资产）随 skill 分发即可用；
大体积工具链（js-reverse-mcp / CloakBrowser / WMPFDebugger / Camoufox / iOS runtime）
由本安装器在首次需要时从 npm / GitHub Release / pip 拉取安装，并注册 MCP 配置。

**跨 harness**：装到任何机器（ZCode/Codex/Claude Code/cursor 均可），--register
支持 zcode / codex / claude-code / cursor 四种配置格式。

用法：
    python tools/setup.py --check              # 只体检不安装
    python tools/setup.py                      # 交互式全装（检测已有则跳过）
    python tools/setup.py --only js-reverse    # 只装一项
    python tools/setup.py --register codex     # 装完注册到指定 harness
可装项：js-reverse, cloak, wmpf, camoufox, ios-runtime, deps, register
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
# 安装目标：skill 同级的 spider-tools（可被 --dest 覆盖）
DEFAULT_INSTALL_ROOT = SKILL_ROOT.parent / "spider-tools"
# GitHub Release 资产（本 skill 官方仓库）
REPO = "SnAmwu/spiderbuf-practice"
RELEASE_BASE = f"https://github.com/{REPO}/releases/download/tools"

GITHUB = {
    "js-reverse-mcp": "https://github.com/zhizhuodemao/js-reverse-mcp",
    "wmpf": "https://github.com/evi0s/WMPFDebugger",
    "camoufox-py": "https://github.com/daijro/camoufox",
}

def sh(cmd: list[str], cwd: Path | None = None, timeout: int = 600) -> tuple[int, str]:
    print(f"  $ {' '.join(str(c) for c in cmd)}")
    try:
        r = subprocess.run(
            cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True,
            timeout=timeout, shell=False,
        )
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except FileNotFoundError:
        return 127, f"command not found: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, "timeout"


def download(url: str, dest: Path, timeout: int = 1800) -> bool:
    """大文件下载（带进度提示）。"""
    if dest.exists():
        print(f"  已存在，跳过: {dest}")
        return True
    print(f"  下载 {url} -> {dest}（大文件耐心等待）")
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=60) as resp, open(dest, "wb") as f:
            total = int(resp.headers.get("Content-Length", 0))
            done = 0
            while chunk := resp.read(1 << 20):
                f.write(chunk); done += len(chunk)
                if total:
                    print(f"\r  {done/1048576:.0f}/{total/1048576:.0f} MB", end="", flush=True)
        print()
        return True
    except Exception as e:
        print(f"\n  下载失败: {e}")
        dest.unlink(missing_ok=True)
        return False


# ---------------------------------------------------------------- check

def check_all(install_root: Path) -> dict[str, str]:
    st: dict[str, str] = {}
    entry = install_root / "js-reverse-mcp" / "build" / "src" / "index.js"
    st["js-reverse"] = "OK " + str(entry) if entry.exists() else "MISSING（skill 知识可用，工具未装）"
    exe = install_root / "CloakBrowser-146" / "chrome.exe"
    st["cloak-146"] = "OK " + str(exe) if exe.exists() else "MISSING（被强反爬拦时才需要）"
    bat = install_root / "CloakBrowser-142-portable" / "cloak.bat"
    st["cloak-portable"] = "OK " + str(bat) if bat.exists() else "MISSING（可从 GitHub Release 拉）"
    wmpf_entry = install_root / "WMPFDebugger" / "miniapp-reverse-mcp" / "run_mcp_server.py"
    st["wmpf"] = "OK " + str(wmpf_entry) if wmpf_entry.exists() else "MISSING（小程序逆向时才需要）"
    st["camoufox"] = (
        "OK（pip camoufox 已装）" if sh([sys.executable, "-m", "pip", "show", "camoufox"])[0] == 0
        else "MISSING（Firefox 反指纹时才需要）"
    )
    ios_rt = install_root / "ios-reverser-runtime"
    st["ios-runtime"] = "OK " + str(ios_rt) if ios_rt.exists() else "MISSING（iOS 实弹才需要，wheels+便携python）"
    for pkg in ("curl_cffi", "ddddocr", "requests", "fonttools", "wasmtime", "Pillow", "pycryptodome"):
        ok = sh([sys.executable, "-m", "pip", "show", pkg])[0] == 0
        st[pkg] = "OK" if ok else "MISSING（pip install " + pkg + "）"
    st["references"] = "OK（含 android-skills/ios-reverser 全量知识）" if (
        SKILL_ROOT / "references" / "ios-reverser").exists() else "MISSING"
    st["install-root"] = str(install_root)
    return st


# ---------------------------------------------------------------- installers

def install_deps() -> bool:
    print("[deps] 安装 Python 依赖（curl_cffi/ddddocr/pycryptodome/...）...")
    pkgs = ["curl_cffi", "ddddocr", "requests", "fonttools", "wasmtime", "Pillow", "pycryptodome"]
    code, out = sh([sys.executable, "-m", "pip", "install", *pkgs, "-q"], timeout=900)
    if code != 0:
        print("  失败：", out[-300:])
        return False
    return True


def install_js_reverse(install_root: Path) -> bool:
    """js-reverse-mcp：npm 包安装（免镜像免构建，首选）。

    本机曾用 3.0.9 源码版（E:\YMBCC\skills\scrapling-skill\tools\installed）；
    npm 已发布至 4.0.5，直接 npm i 即可用。--cloak 模式需另装 CloakBrowser 二进制。
    """
    print("[js-reverse] 安装 js-reverse-mcp（npm）...")
    if not shutil.which("node"):
        print("  需要 Node.js >= 20（https://nodejs.org）。先装 Node 再跑本安装器。")
        return False
    if not shutil.which("npm"):
        print("  需要 npm（随 Node.js 安装）。")
        return False
    dst = install_root / "js-reverse-mcp"
    if (dst / "build" / "src" / "index.js").exists():
        print("  已安装，跳过")
        return True
    # npm pack + 解压（避免全局安装污染）
    dst.mkdir(parents=True, exist_ok=True)
    tgz = install_root / "js-reverse-mcp.tgz"
    if not download("https://registry.npmjs.org/js-reverse-mcp/-/js-reverse-mcp-4.0.5.tgz", tgz):
        # 回退 git clone + build
        code, out = sh(["git", "clone", "--depth", "1", GITHUB["js-reverse-mcp"], str(dst)])
        if code != 0:
            print("  clone 失败：", out[-300:]); return False
        code, out = sh(["npm", "install", "--no-audit", "--no-fund"], dst, 900)
        code, out = sh(["npm", "run", "build"], dst, 900)
        if code != 0:
            print("  build 失败：", out[-300:]); return False
        return True
    with tarfile.open(tgz) as tf:
        tf.extractall(dst)
    # npm tarball 解出 package/ 前缀，拍平
    pkg_dir = dst / "package"
    if pkg_dir.exists():
        for item in pkg_dir.iterdir():
            shutil.move(str(item), str(dst / item.name))
        pkg_dir.rmdir()
    tgz.unlink(missing_ok=True)
    # 生产依赖
    code, out = sh(["npm", "install", "--omit=dev", "--no-audit", "--no-fund", "--ignore-scripts"], dst, 900)
    if code != 0:
        print("  npm install 失败：", out[-300:]); return False
    ok = (dst / "build" / "src" / "index.js").exists()
    print("  OK" if ok else "  入口缺失，检查安装")
    return ok


def install_cloak_portable(install_root: Path) -> bool:
    """Cloak-portable 142（GitHub Release 直链，190MB）。"""
    print("[cloak-portable] 安装 Cloak-portable 142（GitHub Release）...")
    bat = install_root / "CloakBrowser-142-portable" / "cloak.bat"
    if bat.exists():
        print("  已安装，跳过")
        return True
    z = install_root / "Cloak-portable.zip"
    if not download(f"{RELEASE_BASE}/Cloak-portable.zip", z):
        print(f"  备选：从网盘/上游 release 手动下载解压到 {install_root / 'CloakBrowser-142-portable'}")
        return False
    with zipfile.ZipFile(z) as zf:
        zf.extractall(install_root)
    z.unlink(missing_ok=True)
    return bat.exists()


def install_wmpf(install_root: Path) -> bool:
    """WMPFDebugger + miniapp-reverse-mcp（微信小程序 CDP 调试）。"""
    print("[wmpf] 安装 WMPFDebugger ...")
    entry = install_root / "WMPFDebugger" / "miniapp-reverse-mcp" / "run_mcp_server.py"
    if entry.exists():
        print("  已安装，跳过")
        return True
    code, out = sh(["git", "clone", "--depth", "1", GITHUB["wmpf"], str(install_root / "WMPFDebugger")])
    if code != 0:
        print("  clone 失败：", out[-300:]); return False
    code, out = sh(["yarn", "install"], install_root / "WMPFDebugger", 900)
    if code != 0:
        print("  yarn install 失败（需 Node>=22+yarn；无网可跳过，纯 python 侧也能用）", out[-200:])
    # python 侧依赖（mcp 必须 <2：2.x 改名 FastMCP→MCPServer 会 import 失败）
    sh([sys.executable, "-m", "pip", "install", "cdp-use", '"mcp<2"'])
    return entry.exists()


def install_camoufox() -> bool:
    """Camoufox 反指纹 Firefox（pip 包 + 浏览器本体）。"""
    print("[camoufox] 安装 Camoufox ...")
    code, out = sh([sys.executable, "-m", "pip", "install", "camoufox", "-q"])
    if code != 0:
        print("  pip install camoufox 失败：", out[-300:]); return False
    code, out = sh([sys.executable, "-m", "camoufox", "fetch"], timeout=1800)
    if code != 0:
        print("  camoufox fetch 失败（~1.3GB 浏览器本体下载）：", out[-300:]); return False
    print("  完成（Windows 三坑见 SKILL.md『反指纹浏览器工具链』章）")
    return True


def install_ios_runtime(install_root: Path) -> bool:
    """iOS 逆向便携运行时（python3.13 embeddable + frida/unicorn/av wheels）。

    源：1120安卓_iosskills/ios-reverser-skills-portable-20261118.zip 的 runtime/ 与 wheels/；
    知识部分（mcp/projects/frida-mod 等 15MB）已随 skill references/ios-reverser/ 分发。
    """
    print("[ios-runtime] 安装 iOS 便携运行时（GitHub Release，~180MB）...")
    dst = install_root / "ios-reverser-runtime"
    if dst.exists() and any(dst.iterdir()):
        print("  已安装，跳过")
        return True
    z = install_root / "ios-reverser-runtime.zip"
    if not download(f"{RELEASE_BASE}/ios-reverser-runtime.zip", z):
        print("  备选：pip install frida unicorn av（系统 python 直接装依赖亦可）")
        return False
    with zipfile.ZipFile(z) as zf:
        zf.extractall(install_root)
    z.unlink(missing_ok=True)
    return dst.exists()


# ---------------------------------------------------------------- MCP 注册（跨 harness）

HARNESS_NAMES = ("zcode", "codex", "claude-code", "cursor")


def register_mcp(harness: str, install_root: Path) -> bool:
    """把 MCP 注册进指定 harness 的配置文件。

    js-reverse / js-reverse-cloak / miniapp-reverse 三个 server 的启动命令
    均为标准 stdio MCP（node/python + 入口脚本），任何 MCP host 通用。
    """
    print(f"[register] 注册 MCP 到 {harness} ...")
    jr = install_root / "js-reverse-mcp" / "build" / "src" / "index.js"
    wmpf_entry = install_root / "WMPFDebugger" / "miniapp-reverse-mcp" / "run_mcp_server.py"
    have_jr, have_wmpf = jr.exists(), wmpf_entry.exists()
    if not (have_jr or have_wmpf):
        print("  无可注册项（先安装 js-reverse / wmpf）")
        return False

    def jr_server(cloak_exe: Path | None = None) -> dict:
        args = [str(jr)]
        if cloak_exe:
            args += ["--cloak", "--cloakBinaryPath", str(cloak_exe)]
        return {"type": "stdio", "command": "node", "args": args,
                "timeoutMs": 60000}

    wmpf_server = {"type": "stdio", "command": "python", "args": [str(wmpf_entry)],
                   "env": {"NO_PROXY": "127.0.0.1,localhost"}, "timeoutMs": 60000}

    home = Path.home()
    ok_any = False
    if harness == "zcode":
        cfgp = home / ".zcode" / "cli" / "config.json"
        if not cfgp.exists():
            print(f"  配置不存在（非 ZCode 环境）：{cfgp}")
            return False
        cfg = json.loads(cfgp.read_text(encoding="utf-8"))
        servers = cfg.setdefault("mcp", {}).setdefault("servers", {})
        bak = cfgp.with_suffix(".json.bak-setup")
        shutil.copy2(cfgp, bak)
        if have_jr:
            cloak_exe = install_root / "CloakBrowser-146" / "chrome.exe"
            servers["js-reverse"] = jr_server() | {"enabled": True}
            servers["js-reverse-cloak"] = jr_server(cloak_exe) | {
                "enabled": cloak_exe.exists()}
        if have_wmpf:
            servers["miniapp-reverse"] = wmpf_server | {"enabled": True}
        cfgp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  已写回 {cfgp}（备份 {bak.name}）")
        return True

    if harness == "codex":
        # ~/.codex/config.toml（TOML，手写段）
        cfgp = home / ".codex" / "config.toml"
        cfgp.parent.mkdir(parents=True, exist_ok=True)
        cloak_exe = install_root / "CloakBrowser-146" / "chrome.exe"
        lines = ["# === spiderbuf-practice MCP（由 tools/setup.py 注册） ==="]
        if have_jr:
            lines += [
                '[mcp_servers.js-reverse]',
                'command = "node"',
                f'args = ["{jr}"]',
                'timeout_ms = 60000',
                '',
                '[mcp_servers.js-reverse-cloak]',
                'command = "node"',
                f'args = ["{jr}", "--cloak", "--cloakBinaryPath", "{cloak_exe}"]',
                'timeout_ms = 60000',
                '',
            ]
        if have_wmpf:
            lines += [
                '[mcp_servers.miniapp-reverse]',
                'command = "python"',
                f'args = ["{wmpf_entry}"]',
                'timeout_ms = 60000',
                '',
            ]
        with open(cfgp, "a", encoding="utf-8") as f:
            f.write("\n" + "\n".join(lines) + "\n")
        print(f"  已追加到 {cfgp}（重复注册请先手动删旧段）")
        return True

    if harness == "claude-code":
        # .mcp.json 在项目根；用户级放 ~/.claude.json 由 CLI 管理，这里写 cwd 项目级
        cfgp = Path.cwd() / ".mcp.json"
        cfg = json.loads(cfgp.read_text(encoding="utf-8")) if cfgp.exists() else {}
        cloak_exe = install_root / "CloakBrowser-146" / "chrome.exe"
        servers = cfg.setdefault("mcpServers", {})
        if have_jr:
            servers["js-reverse"] = jr_server()
            servers["js-reverse-cloak"] = jr_server(cloak_exe)
        if have_wmpf:
            servers["miniapp-reverse"] = wmpf_server
        cfgp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  已写 {cfgp}（claude mcp add 亦可手动）")
        return True

    if harness == "cursor":
        cfgp = home / ".cursor" / "mcp.json"
        cfgp.parent.mkdir(parents=True, exist_ok=True)
        cfg = json.loads(cfgp.read_text(encoding="utf-8")) if cfgp.exists() else {}
        cloak_exe = install_root / "CloakBrowser-146" / "chrome.exe"
        servers = cfg.setdefault("mcpServers", {})
        if have_jr:
            servers["js-reverse"] = jr_server()
            servers["js-reverse-cloak"] = jr_server(cloak_exe)
        if have_wmpf:
            servers["miniapp-reverse"] = wmpf_server
        cfgp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  已写 {cfgp}")
        return True
    return ok_any


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只体检不安装")
    ap.add_argument("--dest", type=Path, default=None, help="安装目标目录（默认 skill 同级 spider-tools/）")
    ap.add_argument("--only", choices=[
        "js-reverse", "cloak-portable", "wmpf", "camoufox", "ios-runtime", "deps", "register"], help="只装一项")
    ap.add_argument("--register", choices=HARNESS_NAMES, help="注册 MCP 到指定 harness（默认 zcode）")
    args = ap.parse_args()

    install_root = (args.dest or DEFAULT_INSTALL_ROOT).resolve()

    print("=" * 60)
    print("spiderbuf-practice 工具链安装器（跨 harness 版）")
    print(f"skill 轻资产（SKILL.md/references/scripts）零安装已可用")
    print(f"安装目标: {install_root}")
    print("=" * 60)

    if args.check or not args.only:
        st = check_all(install_root)
        print("\n—— 体检报告 ——")
        for k, v in st.items():
            print(f"  {k:<16} {v}")
        print()

    if args.check:
        return 0

    tasks: list[tuple[str, object]] = []
    if args.only:
        mapping = {
            "js-reverse": ("js-reverse", lambda: install_js_reverse(install_root)),
            "cloak-portable": ("cloak-portable", lambda: install_cloak_portable(install_root)),
            "wmpf": ("wmpf", lambda: install_wmpf(install_root)),
            "camoufox": ("camoufox", install_camoufox),
            "ios-runtime": ("ios-runtime", lambda: install_ios_runtime(install_root)),
            "deps": ("deps", install_deps),
            "register": ("register", lambda: register_mcp(args.register or "zcode", install_root)),
        }
        tasks.append(mapping[args.only])
    else:
        tasks = [
            ("deps", install_deps),
            ("js-reverse", lambda: install_js_reverse(install_root)),
            ("cloak-portable", lambda: install_cloak_portable(install_root)),
            ("wmpf", lambda: install_wmpf(install_root)),
            ("camoufox", install_camoufox),
            ("ios-runtime", lambda: install_ios_runtime(install_root)),
            ("register", lambda: register_mcp(args.register or "zcode", install_root)),
        ]

    fails = []
    for name, fn in tasks:
        try:
            if not fn():
                fails.append(name)
        except Exception as e:
            print(f"  {name} 异常：{e}")
            fails.append(name)
    print("\n—— 结果 ——")
    print("全部就绪" if not fails else f"完成，但失败项：{fails}（可单独重试 --only <name>）")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
