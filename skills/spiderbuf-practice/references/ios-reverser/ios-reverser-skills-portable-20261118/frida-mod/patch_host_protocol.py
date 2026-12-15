#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_host_protocol.py —— P2 host 侧协议串协调改名(2026-09-22)

背景
====
patch_frida.py 第 2 步(PROTO_RENAME)把 device 端 frida-server/agent 里的
5 组 host↔device 协议串等长改名:

    frida:rpc          → corea:rpc          (RPC 消息 envelope)
    FridaAgentSession  → CoreaAgentSession  (GObject 协议类型名)
    frida_agent_main   → corea_agent_main   (injector 注入入口)
    re.frida.          → re.corea.          (前缀:16 条 mach 服务名)
    /re/frida/         → /re/corea/         (前缀:13 条 D-Bus object path)

这些串 host 端(_frida.pyd + frida/core.py)里同样硬编码。device 改名、host 不改
→ RPC/会话协商直接断。本脚本对 host 侧打**完全相同**的等长替换。

范围
====
- _frida.pyd : 与 device 完全同表的 5 组裸串等长替换(实测 host 残留:
  re.frida.×131, /re/frida/×53, frida:rpc×25, FridaAgentSession×25,
  frida_agent_main×3)。
- frida/*.py : core.py 硬编码 "frida:rpc" 字面量 2 处(L531 post / L574
  dispatch)。脚本先全包扫描这 5 组串,只改含它们的 .py,并打印逐文件计数。

红线
====
- 等长替换,不改结构。备份 _frida.pyd.bak-pre-corename / core.py.bak-pre-corename,
  --revert 一键回滚。
- 顺序:先跑本脚本(host),再跑 patch_frida.py --level 2,再 deploy_frida.py --deploy。
  host 与 device 两端补丁必须同批落地,任一单边 = RPC 断。
"""
import os
import sys
import glob

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
FRIDA_PKG = os.path.join(REPO, ".venv", "Lib", "site-packages", "frida")

PYD = os.path.join(FRIDA_PKG, "_frida.pyd")
PYD_BAK = PYD + ".bak-pre-corename"

PROTO_RENAME = [
    (b"frida:rpc",          b"corea:rpc"),
    (b"FridaAgentSession",  b"CoreaAgentSession"),
    (b"frida_agent_main",   b"corea_agent_main"),
    (b"re.frida.",          b"re.corea."),
    (b"/re/frida/",         b"/re/corea/"),
]
# .py 里只以带引号字面量形式出现 frida:rpc;其余 4 组是 C 侧符号,不进 .py
PY_LITERALS = [
    ('"frida:rpc"', '"corea:rpc"'),
]


def check_lengths():
    for a, b in PROTO_RENAME:
        assert len(a) == len(b), f"长度不等: {a!r} != {b!r}"


def count_all(data: bytes):
    return {a.decode(): data.count(a) for a, _ in PROTO_RENAME}


def patch_pyd(dry=False):
    if not os.path.exists(PYD):
        print(f"[跳过] 缺 {PYD}")
        return False
    data = open(PYD, "rb").read()
    print(f"=== _frida.pyd ({len(data)} B) 改名前残留 ===")
    before = count_all(data)
    for k, n in before.items():
        print(f"  {k:20s} x{n}")
    if dry:
        return True
    if not os.path.exists(PYD_BAK):
        open(PYD_BAK, "wb").write(data)
        print(f"  备份 -> {os.path.basename(PYD_BAK)}")
    d = data
    for old, new in PROTO_RENAME:
        d = d.replace(old, new)
    after = count_all(d)
    new_counts = {new.decode(): d.count(new) for _, new in PROTO_RENAME}
    open(PYD, "wb").write(d)
    print(f"=== 改名后 ===")
    for k, n in after.items():
        print(f"  {k:20s} x{n}  (旧串残留,必须 0)")
    for k, n in new_counts.items():
        print(f"  {k:20s} x{n}  (新串出现)")
    ok = all(n == 0 for n in after.values()) and all(n > 0 for n in new_counts.values())
    print(f"  {'OK' if ok else '⚠ 有残留/缺失!'}")
    return ok


def patch_py(dry=False):
    """扫描 frida 包全部 .py,改 5 组协议串的字面量形式。"""
    ok = True
    pys = sorted(glob.glob(os.path.join(FRIDA_PKG, "*.py")))
    for path in pys:
        src = open(path, "r", encoding="utf-8", errors="replace").read()
        hits = []
        for lit, _ in PY_LITERALS:
            n = src.count(lit)
            if n:
                hits.append((lit, n))
        if not hits:
            continue
        print(f"=== {os.path.basename(path)} ===")
        bak = path + ".bak-pre-corename"
        if dry:
            for lit, n in hits:
                print(f"  {lit} x{n} (dry-run,未改)")
            continue
        if not os.path.exists(bak):
            open(bak, "w", encoding="utf-8").write(src)
            print(f"  备份 -> {os.path.basename(bak)}")
        out = src
        for lit, new in PY_LITERALS:
            out = out.replace(lit, new)
        open(path, "w", encoding="utf-8", newline="\n").write(out)
        for lit, n in hits:
            print(f"  {lit} x{n} -> 已替换")
    return ok


def revert():
    for target, bak in [(PYD, PYD_BAK)] + [
        (p, p + ".bak-pre-corename") for p in glob.glob(os.path.join(FRIDA_PKG, "*.py"))
    ]:
        if os.path.exists(bak) and os.path.exists(target):
            open(target, "wb").write(open(bak, "rb").read())
            print(f"回滚 {os.path.basename(target)} <- {os.path.basename(bak)}")
        elif os.path.exists(bak):
            # .py 备份存在但目标被删:直接拷回
            open(target, "wb").write(open(bak, "rb").read())
            print(f"恢复 {os.path.basename(target)} <- {os.path.basename(bak)}")
    print("回滚完成。device 侧用 .bak-pre-corename 的 .patched 重新 deploy。")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--revert":
        revert()
        return 0
    dry = "--dry" in sys.argv
    check_lengths()
    print("frida 包:", FRIDA_PKG)
    print()
    ok1 = patch_pyd(dry=dry)
    print()
    ok2 = patch_py(dry=dry)
    print()
    if dry:
        print("dry-run 完成,未写任何文件。去掉 --dry 正式打补丁。")
        return 0
    print("完成。下一步: patch_frida.py --level 2 → deploy_frida.py --deploy → 验证(RPC+canary)。")
    return 0 if (ok1 and ok2) else 1


if __name__ == "__main__":
    sys.exit(main())
