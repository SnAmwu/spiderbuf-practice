#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_canary.py —— 金丝雀运行器(P5)。

用法:
  .venv/Scripts/python.exe frida-mod/canary/run_canary.py                 # 基线(无 stealth)
  .venv/Scripts/python.exe frida-mod/canary/run_canary.py --stealth v1   # 带现有 stealth
  .venv/Scripts/python.exe frida-mod/canary/run_canary.py --stealth v2   # 带新版 stealth
  .venv/Scripts/python.exe frida-mod/canary/run_canary.py --target com.apple.Preferences --label smoke

流程: connect.get_modded_device() → spawn target → (可选)注入 stealth 等 stealth_ready
      → 注入 canary.js → 收 {t:'canary'} 报告 → 存 JSON → 打印暴露面汇总。

报告: frida-mod/canary/reports/<label>_<stealth>_<ts>.json
退出码: 0 = 报告收到; 2 = 超时/异常。
"""
import argparse
import datetime
import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))           # 仓库根(有 connect.py)
sys.path.insert(0, _ROOT)

import connect  # noqa: E402

CANARY_JS = os.path.join(_HERE, "canary.js")
STEALTH_V1 = os.path.join(_ROOT, "frida-mod", "frida-build", "runtime-stealth.js")
STEALTH_V2 = os.path.join(_ROOT, "frida-mod", "frida-build", "runtime-stealth-v2.js")
REPORTS = os.path.join(_HERE, "reports")

SEVERITY = {  # 向量名 -> 严重度说明
    "thread_names": "线程名枚举",
    "vm_regions": "匿名RX跳板页",
    "mem_scan": "内存串直读扫描",
    "mach_ports": "mach 协议端口名",
    "tcp_ports": "localhost 端口",
    "dyld_images": "dyld 镜像枚举",
    "ptrace": "ptrace 语义",
    "sysctl": "P_TRACED 标志",
    "exception_ports": "异常端口",
    "env_path": "getenv/越狱路径",
    "backtrace": "FUZZY backtrace 泄漏",
}


def load_js(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stealth", choices=["none", "v1", "v2"], default="none")
    ap.add_argument("--target", default="com.apple.Preferences")
    ap.add_argument("--label", default="")
    ap.add_argument("--timeout", type=float, default=30.0)
    args = ap.parse_args()

    os.makedirs(REPORTS, exist_ok=True)
    canary_src = load_js(CANARY_JS)
    stealth_src = None
    stealth_path = {"v1": STEALTH_V1, "v2": STEALTH_V2}.get(args.stealth)
    if stealth_path:
        if not os.path.isfile(stealth_path):
            print(f"[X] 缺 stealth 文件: {stealth_path}")
            return 2
        stealth_src = load_js(stealth_path)

    print(f"[*] 连接魔改 frida (27045) ...")
    d = connect.get_modded_device()
    print(f"[+] device: {d.name} ({d.id}), host frida {connect.frida.__version__}")

    messages = []
    ready = {"stealth": False, "canary": False}
    report = {}

    def on_msg(tag):
        def handler(m, data):
            if m.get("type") == "send":
                payload = m.get("payload")
                messages.append((tag, payload))
                if isinstance(payload, dict):
                    if payload.get("t") == "stealth_ready":
                        ready["stealth"] = True
                    elif payload.get("t") == "canary":
                        ready["canary"] = True
                        report.update(payload)
            elif m.get("type") == "error":
                messages.append((tag, {"js_error": m.get("description"), "stack": m.get("stack")}))
        return handler

    pid = None
    session = None
    try:
        pid = connect._laohe_call_with_timeout(lambda: d.spawn([args.target]), 30, "spawn")
        session = connect._laohe_call_with_timeout(lambda: d.attach(pid), 30, "attach")

        if stealth_src:
            ss = session.create_script(stealth_src)
            ss.on("message", on_msg("stealth"))
            connect._laohe_call_with_timeout(ss.load, 20, "load stealth")
            t0 = time.monotonic()
            while not ready["stealth"] and time.monotonic() - t0 < 8:
                time.sleep(0.1)
            print(f"[+] stealth({args.stealth}) {'ready' if ready['stealth'] else '未上报 ready(继续)'} "
                  f"hooked={next((p.get('hooked') for _, p in messages if isinstance(p, dict) and p.get('t') == 'stealth_ready'), None)}")

        cs = session.create_script(canary_src)
        cs.on("message", on_msg("canary"))
        connect._laohe_call_with_timeout(cs.load, 20, "load canary")
        connect._laohe_call_with_timeout(lambda: d.resume(pid), 15, "resume")

        t0 = time.monotonic()
        while not ready["canary"] and time.monotonic() - t0 < args.timeout:
            time.sleep(0.2)

        if not ready["canary"]:
            print("[X] 超时未收到 canary 报告")
            print(json.dumps(messages[-6:], ensure_ascii=False, indent=1))
            return 2

        vectors = report.get("vectors", {})
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        label = f"{args.label}_" if args.label else ""
        out = os.path.join(REPORTS, f"{label}{args.stealth}_{ts}.json")
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"ts": ts, "target": args.target, "stealth": args.stealth,
                       "pid": pid, "vectors": vectors, "raw_messages": messages[-30:]}, f, ensure_ascii=False, indent=1)
        print(f"[+] 报告: {out}\n")

        print(f"{'向量':<18}{'暴露':<8}{'说明'}")
        print("-" * 70)
        exposed_n = 0
        for name, desc in SEVERITY.items():
            v = vectors.get(name)
            if v is None:
                print(f"{name:<18}{'?':<8}(缺)")
                continue
            ex = v.get("exposed")
            if ex is True:
                exposed_n += 1
            mark = {True: "EXPOSED", False: "hidden", None: "ERROR"}[ex]
            detail = v.get("detail", {})
            brief = ""
            if name == "thread_names" and detail:
                brief = f"crit={len(detail.get('critical', []))} renamed={len(detail.get('renamed', []))} threads={detail.get('threads')}"
            elif name == "vm_regions" and detail:
                brief = f"anonRx={detail.get('anonRx')}/{detail.get('rxTotal')} trampSuspects={detail.get('trampSuspects')}"
            elif name == "mem_scan" and detail:
                brief = f"hits={detail.get('hitCount')} scanned={detail.get('regionsScanned')}"
            elif name == "mach_ports" and detail:
                brief = f"hits={[h.get('name') for h in detail.get('hits', [])]}"
            elif name == "backtrace" and detail:
                brief = f"fridaFrames={detail.get('fridaFrames')}/{detail.get('total')}"
            elif name == "exception_ports" and detail:
                brief = f"kr={detail.get('kr')} count={detail.get('count')}"
            elif name == "env_path" and detail:
                brief = f"existing={len(detail.get('existing', []))} dyldIns={detail.get('dyldInsert')}"
            elif name == "ptrace" and detail:
                brief = f"deny={detail.get('denyRet')} attach={detail.get('attachRet')} syscall={detail.get('syscallPathRet')}"
            elif name == "sysctl" and detail:
                brief = f"pflag={detail.get('pflag')} traced={detail.get('traced')}"
            elif name == "tcp_ports" and detail:
                brief = f"open={detail.get('open')}"
            elif name == "dyld_images" and detail:
                brief = f"hits={detail.get('hits')}"
            print(f"{name:<18}{mark:<8}{desc} | {brief}")
        info = vectors.get("_info", {})
        print("-" * 70)
        print(f"info: runtime={info.get('scriptRuntime')} mods={info.get('modCount')} "
              f"agentInModules={info.get('agentInModules')}")
        print(f"\n[>] EXPOSED {exposed_n} / {len([n for n in SEVERITY if vectors.get(n, {}).get('exposed') is not None])}")
        return 0
    finally:
        if session is not None:
            try:
                session.detach()
            except Exception:
                pass
        if pid is not None:
            try:
                d.kill(pid)
            except Exception:
                pass


if __name__ == "__main__":
    sys.exit(main())
