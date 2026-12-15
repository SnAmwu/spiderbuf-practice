#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
frida 魔改脚本 v2 —— 反检测等长字符串替换（frida-server + frida-agent.dylib）

v1 只改了少数线程名/路径,644 处含 frida 的串里只动了 ~10 个,被 metasec 系扫内存照样抓。
v2 = 【定向替换(线程名/进程名/部署隔离)】+【保护区间 + 全量替换 frida/Frida/gum/GLib】。

## 执行顺序(关键,避免冲突)

  第 1 步【定向】(所有 level):把线程名/进程名/daemon/agent 文件名/目录等"特定串"
     定向替换成不含 frida 的目标(gum-js-loop→ios-ui-loop, frida-server→systemagentd,
     frida-1.0→frida-2.0 部署隔离目录, FridaAgent→CoreServic install name ...)。
  第 2 步【协议改名】(所有 level):re.frida.→re.corea. 等 5 组等长替换(host↔device 协议串
     改名,P2 杀 mach 端口名/D-Bus 路径/内存扫协议串)。host 侧必须同步打同样补丁
     (frida-mod/patch_host_protocol.py),否则 RPC/会话协商断。
  第 3 步【全量】(level≥2):对剩余的 frida/Frida/FRIDA 子串等长全量替换,
     用保护区间跳过部署目录 frida-2.0(deploy 依赖,改了 server 找不到 agent)。
  第 3 步【全量 gum/GLib】(level≥3):同上,额外清 gum/Gum/glib/GLib + gmain/gdbus 线程名。

## 三档

  --level 1  仅定向(v1 行为,已 e2e 验证)。回退用。
  --level 2  【默认,推荐】定向 + 全量 frida/Frida/FRIDA。清最大检测面(App 扫 "frida" 子串)。
  --level 3  level2 + 全量 gum/Gum/glib/Glib/GLib + gmain/gdbus。清 GumJS/GLib 引擎特征,需 e2e 验证。

## 红线

  1. 等长替换 → 不改偏移/结构,无需重链接。
  2. 保护表 = 部署目录 frida-2.0 等部署依赖串,不参与全量替换。
     协议串已改名(不再含 frida 子串),由 host 侧 patch_host_protocol.py 保持两端一致。
  3. 魔改产物用 ldid 回填原始 entitlements 重签(见 deploy_frida.py)。
"""
import sys, os, argparse

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))

# ── 第 1 步:定向替换(所有 level 都做;部署隔离 + 线程名/进程名)──
# null 边界:只匹配独立 C 串 \x00token\x00,避开混在长符号里的子串
DIRECT_NULL = {
    b"gum-js-loop":     b"ios-ui-loop",      # 11  frida JS 线程名(头号检测特征)
    b"pool-spawner":    b"pool-workerq",     # 12  frida 线程池
    b"pool-frida":      b"pool-corea",       # 10  frida 线程池(含 frida,定向先于全量)
    b"frida-main-loop": b"system-mainloop",  # 15  frida 主循环线程
    b"frida-server":    b"systemagentd",     # 12  server 进程/日志名
    b"frida-helper":    b"system-hlper",     # 12  helper 名
    b"re.frida.server": b"re.coreload.svc",  # 15  launchd/daemon label
    b"frida-1.0":       b"frida-2.0",        # 9   agent 加载目录(部署隔离;含 frida → 全量阶段保护)
    b"FridaAgent":      b"CoreServic",       # 10  LC_ID_DYLIB install name(null 边界=不碰 FridaAgentSession 协议类型)
}
# 裸串定向(按 key 长度降序应用,避免前缀冲突)
DIRECT_RAW = {
    b"frida-agent.dylib": b"coreservice.dylib",  # 17  agent 文件名
    b"FridaScript":       b"SystemScrpt",        # 11  script 引擎 GObject 类型名前缀(内部,非协议)
    b"frida-agent":       b"core-agentd",        # 11  agent 内版本串
}

# ── 第 2/3 步:全量替换(level≥2,gum/GLib 在 level≥3)──
LEVEL2 = [
    (b"frida", b"corea"),
    (b"Frida", b"Corea"),
    (b"FRIDA", b"COREA"),
]
LEVEL3_GUM = [
    (b"gum",  b"gx0"),
    (b"Gum",  b"Gx0"),
    (b"glib", b"glb0"),
    (b"Glib", b"Glb0"),
    (b"GLib", b"GLb0"),
]
LEVEL3_NULL = {  # GLib 通用线程名,用 null 边界(裸替换会误伤 GDBus*/glib_* 符号)
    b"gmain": b"evt00",
    b"gdbus": b"msgq0",
}

# ── 第 3 步:协议串协调改名(P2,2026-09-22)──
# host(_frida.pyd + core.py)与 device(server/agent)等长同步替换,杀 mach 端口名/D-Bus 路径/
# 内存扫协议串三个旗舰向量。改名后这些串不再含 "frida" 子串,bulk 阶段天然不会碰,
# 因此它们从 PROTECT 表移除;host 侧必须打同样补丁(frida-mod/patch_host_protocol.py),
# 且 core.py 的 2 处 "frida:rpc" 字面量同步改,否则 RPC 断。
PROTO_RENAME = [
    (b"frida:rpc",          b"corea:rpc"),          # 9   RPC 消息 envelope
    (b"FridaAgentSession",  b"CoreaAgentSession"),  # 17  GObject 协议类型名
    (b"frida_agent_main",   b"corea_agent_main"),   # 16  injector 注入入口导出符号
    (b"re.frida.",          b"re.corea."),          # 9   前缀:16 条 mach 服务名 + re.frida.Error 等
    (b"/re/frida/",         b"/re/corea/"),         # 10  前缀:13 条 D-Bus object path
]

# ── 保护表:全量阶段跳过(剩余项)──
# 协议串已在上一步改名(不再含 frida 子串),此处只剩部署目录。
PROTECT = [
    "frida-2.0",                  # 部署目录(定向产生;deploy 装 /usr/lib/frida-2.0,server 据此加载 → 不能被全量改)
]


def _check_lengths(pairs):
    for a, b in pairs:
        assert len(a) == len(b), f"长度不等: {a!r}({len(a)}) != {b!r}({len(b)})"


def apply_null_boundary(data: bytes, mapping: dict):
    """\x00token\x00 独立 C 串等长替换。返回 (新data, {token: 次数})。"""
    d = data; counts = {}
    for old, new in mapping.items():
        needle = b"\x00" + old + b"\x00"; repl = b"\x00" + new + b"\x00"
        n = d.count(needle)
        if n:
            d = d.replace(needle, repl)
        counts[old.decode()] = n
    return d, counts


def apply_raw(data: bytes, mapping: dict):
    """裸串等长替换,按 key 长度降序(避免 frida-agent 先于 frida-agent.dylib)。"""
    d = data; counts = {}
    for old in sorted(mapping, key=len, reverse=True):
        new = mapping[old]
        n = d.count(old)
        if n:
            d = d.replace(old, new)
        counts[old.decode()] = n
    return d, counts


def find_protected_ranges(data: bytes, protect: list) -> list:
    """保护表里每个串在 data 中的所有出现标记为 [start,end),合并重叠。"""
    ranges = []
    for s in protect:
        sb = s.encode("latin1") if isinstance(s, str) else s
        if not sb:
            continue
        start = 0
        while True:
            idx = data.find(sb, start)
            if idx < 0:
                break
            ranges.append((idx, idx + len(sb)))
            start = idx + 1
    ranges.sort()
    merged = []
    for lo, hi in ranges:
        if merged and lo <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))
    return merged


def _in_ranges(pos: int, length: int, ranges: list) -> bool:
    lo, hi = 0, len(ranges)
    while lo < hi:
        mid = (lo + hi) // 2
        if ranges[mid][1] <= pos:
            lo = mid + 1
        elif ranges[mid][0] >= pos + length:
            hi = mid
        else:
            return True
    return False


def replace_protected(data: bytes, old: bytes, new: bytes, ranges: list):
    """等长裸替换 old→new,跳过保护区内出现。返回 (新data, 替换数, 跳过数)。"""
    assert len(old) == len(new)
    out = bytearray(data)
    start = 0; cnt = 0; skip = 0
    while True:
        idx = data.find(old, start)
        if idx < 0:
            break
        if _in_ranges(idx, len(old), ranges):
            skip += 1
        else:
            out[idx:idx + len(new)] = new
            cnt += 1
        start = idx + 1
    return bytes(out), cnt, skip


def residual_check(data: bytes) -> dict:
    res = {}
    for tok in [b"frida", b"Frida", b"FRIDA", b"gum", b"Gum", b"glib", b"GLib", b"gmain", b"gdbus"]:
        res[tok.decode()] = data.count(tok)
    res["_protocol_renamed"] = {p: data.count(p.encode()) for p in
                                ["corea:rpc", "re.corea.AgentSession17", "/re/corea/HostSession",
                                 "CoreaAgentSession", "corea_agent_main"]}
    # frida-2.0 是部署目录串(仅 server 引用加载 agent,agent 自身不含)→ 单独统计,不强制保留
    res["_deploy_kept"] = {"frida-2.0": data.count(b"frida-2.0")}
    return res


def process(path_in, path_out, level, write=True):
    data = open(path_in, "rb").read()
    size0 = len(data)
    summary = {"size_in": size0, "level": level, "detail": []}

    # 第 1 步:定向(所有 level)
    d, c1 = apply_null_boundary(data, DIRECT_NULL)
    d, c2 = apply_raw(d, DIRECT_RAW)
    summary["detail"].append(("direct_null", c1))
    summary["detail"].append(("direct_raw", c2))

    # 第 2 步:协议串协调改名(所有 level;host 必须同步,见 patch_host_protocol.py)
    d, c3 = apply_raw(d, dict(PROTO_RENAME))
    summary["detail"].append(("proto_rename", c3))

    # 第 3 步:全量 frida(level≥2)
    if level >= 2:
        _check_lengths(LEVEL2)
        ranges = find_protected_ranges(d, PROTECT)
        summary["protected_ranges"] = len(ranges)
        for old, new in LEVEL2:
            d, cnt, skip = replace_protected(d, old, new, ranges)
            summary["detail"].append((f"bulk {old.decode()}→{new.decode()}", {"replaced": cnt, "skip": skip}))

    # 第 3 步:全量 gum/GLib(level≥3)
    if level >= 3:
        _check_lengths(LEVEL3_GUM)
        _check_lengths(list(LEVEL3_NULL.items()))
        ranges = find_protected_ranges(d, PROTECT)  # 重新算(数据已变)
        for old, new in LEVEL3_GUM:
            d, cnt, skip = replace_protected(d, old, new, ranges)
            summary["detail"].append((f"bulk {old.decode()}→{new.decode()}", {"replaced": cnt, "skip": skip}))
        d, cnull = apply_null_boundary(d, LEVEL3_NULL)
        summary["detail"].append(("bulk gmain/gdbus (null)", cnull))

    assert len(d) == size0, f"大小变了! {size0} -> {len(d)}"
    summary["size_out"] = len(d)
    if write:
        open(path_out, "wb").write(d)
    summary["residual"] = residual_check(d)
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, default=2, choices=[1, 2, 3],
                    help="1=仅定向(v1) 2=+全量frida(默认) 3=+gum/GLib")
    ap.add_argument("--scan", action="store_true", help="只扫描 .orig 残留,不改文件")
    args = ap.parse_args()

    if args.scan:
        for fin in ["frida-server.orig", "frida-agent.dylib.orig"]:
            pin = os.path.join(HERE, fin)
            if not os.path.exists(pin):
                continue
            data = open(pin, "rb").read()
            print(f"=== {fin} ({len(data)}) 未 patch 残留 ===")
            rc = residual_check(data)
            for k, v in rc.items():
                if k == "_protocol_renamed":
                    print("  协议串(改名后应存在):")
                    for p, n in v.items():
                        print(f"    {p:30s} x{n}")
                elif k == "_deploy_kept":
                    print("  部署目录串(仅 server 有,agent 为 0 正常):")
                    for p, n in v.items():
                        print(f"    {p:30s} x{n}")
                else:
                    print(f"  {k:8s} x{v}")
            print()
        return

    targets = [
        ("frida-server.orig",      "frida-server.patched"),
        ("frida-agent.dylib.orig", "frida-agent.dylib.patched"),
    ]
    print(f"魔改档 level={args.level}  (1=仅定向 2=+全量frida 3=+gum/GLib)")
    if args.level >= 2:
        print(f"保护表 {len(PROTECT)} 条(部署目录)")
    print()

    for fin, fout in targets:
        pin, pout = os.path.join(HERE, fin), os.path.join(HERE, fout)
        if not os.path.exists(pin):
            print(f"[跳过] 缺 {fin}")
            continue
        s = process(pin, pout, args.level, write=not args.scan)
        print(f"=== {fin} ({s['size_in']} → {s['size_out']}) -> {fout if not args.scan else '(未写)'} ===")
        for label, val in s["detail"]:
            if isinstance(val, dict) and "replaced" in val:
                print(f"  {label:30s} 替换 {val['replaced']:5d}  保护跳过 {val['skip']:4d}")
            elif isinstance(val, dict):
                nz = {k: v for k, v in val.items() if v}
                print(f"  {label:30s} {nz}")
            else:
                print(f"  {label:30s} {val}")
        rc = s["residual"]
        print(f"  残留特征(替换后): " + " ".join(f"{k}={rc[k]}" for k in ["frida","Frida","FRIDA","gum","Gum","glib","GLib","gmain","gdbus"]))
        proto_ok = all(v > 0 for v in rc["_protocol_renamed"].values())
        print(f"  协议串改名: {'OK' if proto_ok else '⚠ 协议串缺失!'} " + " ".join(f"{p}={n}" for p, n in rc["_protocol_renamed"].items()))
        print(f"  部署目录串(仅 server): " + " ".join(f"{p}={n}" for p, n in rc["_deploy_kept"].items()) + "  (agent 为 0 属正常)")
        print()

    print("完成。" + ("" if args.scan else " 产物需 ldid 回填 entitlements 重签后部署(deploy_frida.py --deploy)。"))


if __name__ == "__main__":
    sys.exit(main())
