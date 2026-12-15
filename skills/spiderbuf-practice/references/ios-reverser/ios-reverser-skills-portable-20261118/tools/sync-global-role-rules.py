#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sync-global-role-rules.py — 全局角色规则同步器（多客户端镜像维护）

真源（唯一可编辑处）: `~/.claude/CLAUDE.md` 的 @include 列表（当前 6 个）
  - reverse_principles.md           逆向准则 v2 操作规范
  - reverse_signature_principles.md 签名/加密参数可离线性判定
  - cloak_kernel_sync.md            Cloak 内核同步铁律
  - dsh_project_mcp.md              DSH 项目级 MCP 规则
  - dsh_memory.md                   DSH 记忆与项目级 MCP 执行规则
  - client_compat.md                五客户端兼容约束（入口矩阵/单一真源/校验器）

镜像目标（本脚本整体维护，禁止手改镜像）:
  - ~/.codex/AGENTS.md       sentinel 区段，插在 CODEX-X 模板块之前
  - ~/.cursor/rules/*.mdc    每个 include 一个 mdc（frontmatter + 正文=真源原文）
  - ~/.zcode/AGENTS.md       文件尾部 sentinel 区段
  - ~/.kimi-code/AGENTS.md   整文件
  - ~/.agents/AGENTS.md      整文件（DSH 桥，DSH 不解析 @include 故内联）

用法:
  python tools/sync-global-role-rules.py           # 同步（写前 .bak-<ts> 备份；每次同步后每个基名只保留最新一份）
  python tools/sync-global-role-rules.py --check   # 只校验镜像=真源，漂移则退出码 1

约定: UTF-8 无 BOM、LF 行尾；镜像正文字节级等于真源；行尾归一不视为语义漂移。
"""
from __future__ import annotations

import argparse
import datetime
import re
import shutil
import sys
from pathlib import Path

HOME = Path.home()
SRC_DIR = HOME / ".claude"
INCLUDE_RE = re.compile(r"^@([A-Za-z0-9_.\-]+\.md)\s*$", re.MULTILINE)

CODEX_ANCHOR = "<!-- CODEX-X:INSTRUCTIONS:BEGIN -->"
SENT_BEGIN = "<!-- global-role-rules:BEGIN 由 tools/sync-global-role-rules.py 维护；真源 ~/.claude/*.md -->"
SENT_END = "<!-- global-role-rules:END -->"

# 本工具只清理自己命名的备份，绝不碰其他工具的 .bak-* 文件。
ROLE_BACKUP_RE = re.compile(r"\.bak-\d{8}-\d{6}-role-sync$")
BACKUP_DIRS = [
    HOME / ".codex",
    HOME / ".zcode",
    HOME / ".kimi-code",
    HOME / ".agents",
    HOME / ".cursor" / "rules",
]

CURSOR_MDC_DESC: "dict[str, str]" = {
    "reverse_principles.md": (
        "逆向准则 v2 操作规范——开工6检查/缺口驱动路径/归因6实验/禁词牌照/"
        "交付四件套(谱物证界)/环境红线/留痕"
    ),
    "reverse_signature_principles.md": (
        "逆向总原则：签名/加密参数可离线性判定——①客户端纯算②可采设备指纹③服务器透传三分类/"
        "纯协议定义/软硬件分界/VMP硬啃纪律/止损风控红线。"
        "触发词：签名逆向、加密参数、纯协议还原、白盒、设备绑定、HMAC、CCCrypt"
    ),
    "cloak_kernel_sync.md": (
        "Cloak魔改Chromium内核同步铁律——E:/cr重编译后同步E:/Cloak-portable五件套+UPDATE_LOG、"
        "CLOAK_*特性清单、portable进程占用检查。触发词：Cloak、内核同步、chrome.dll、CLOAK_VM"
    ),
    "dsh_project_mcp.md": (
        "DSH项目级MCP规则——项目文件唯一来源/Claude local scope/profile禁全局行/"
        "replace+inherit/bridge与HMR/reload+status验证口径。"
        "触发词：DSH MCP、project_mcp、项目级MCP、dsh-project-mcp"
    ),
    "dsh_memory.md": (
        "DSH记忆约定——复用项目既有记忆树(.claude/projects/<name>/memory、.claude/memory、.zcode/memory)，"
        "不建平行.dsh；写入纪律与MEMORY.md索引规则；MCP/IDA口径与三项目现状。"
        "触发词：DSH记忆、项目记忆、MEMORY.md、dsh_memory"
    ),
    "client_compat.md": (
        "五客户端兼容约束——claudecodecli/zcode/kimicode/dsh/codex入口矩阵、MCP单一真源与派生副本、"
        "技能镜像与.dsh junction、规则/记忆共享、强制修改流程与校验器。"
        "触发词：客户端兼容、跨客户端、MCP镜像、派生副本、check_client_compat"
    ),
}


def die(msg: str) -> "None":
    print(f"FAIL: {msg}", file=sys.stderr)
    sys.exit(1)


def include_names(claude_md: str) -> "list[str]":
    """按 CLAUDE.md 中的出现顺序返回 @include 文件名列表。"""
    names = INCLUDE_RE.findall(claude_md)
    if not names:
        die("~/.claude/CLAUDE.md 没有任何 @include，真源拓扑异常")
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        die(f"~/.claude/CLAUDE.md 的 @include 重复: {dup}")
    return names


def load_sources() -> "tuple[list[str], dict[str, str]]":
    claude_md = (SRC_DIR / "CLAUDE.md").read_text(encoding="utf-8")
    names = include_names(claude_md)
    out: "dict[str, str]" = {}
    for name in names:
        p = SRC_DIR / name
        if not p.is_file():
            die(f"真源缺失: {p}")
        raw = p.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            die(f"真源带 BOM（应为 UTF-8 无 BOM）: {p}")
        text = raw.decode("utf-8").replace("\r\n", "\n")
        if not text.endswith("\n"):
            text += "\n"
        out[name] = text
    return names, out


def mdc_name(src_name: str) -> str:
    return src_name[:-3].replace("_", "-") + ".mdc"


def sections_block(names: "list[str]", src: "dict[str, str]") -> str:
    """全部真源按 '## 文件名' 分节拼接，正文逐字节保留。"""
    parts = []
    for name in names:
        parts.append(f"## {name}\n\n{src[name]}")
    return "\n".join(parts)


def sentinel_block(names: "list[str]", src: "dict[str, str]") -> str:
    return f"{SENT_BEGIN}\n{sections_block(names, src)}{SENT_END}\n"


def bridge_header(count: int) -> str:
    return (
        "# 用户全局规则桥（Claude Code 全局 CLAUDE.md 的 @include 镜像）\n"
        "\n"
        f"> 真源：`~/.claude/CLAUDE.md` 的 {count} 个 @include；DSH 不解析 `@import`，故在此内联。\n"
        "> 修改规则时先改 `~/.claude/*.md` 真源，再跑 `tools/sync-global-role-rules.py` 并重启 DSH；checker 不校验本文件正文。\n"
    )


def kimi_header(count: int) -> str:
    return (
        "# 用户全局规则（KimiCode：Claude Code 全局 CLAUDE.md 的 @include 镜像）\n"
        "\n"
        f"> 真源：`~/.claude/CLAUDE.md` 的 {count} 个 @include；KimiCode 不解析 `@include`，故在此内联。\n"
        "> 修改规则时先改 `~/.claude/*.md` 真源，再跑 `tools/sync-global-role-rules.py`。\n"
    )


def eol_norm(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n")


def backup(p: Path) -> "None":
    if p.is_file():
        ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(p, p.with_name(p.name + f".bak-{ts}-role-sync"))


def prune_old_backups(keep: int = 1) -> int:
    """每个基名只保留最新 keep 份 role-sync 备份，删除更旧的，避免无限堆积。"""
    groups: "dict[tuple[Path, str], list[Path]]" = {}
    for directory in BACKUP_DIRS:
        if not directory.is_dir():
            continue
        for item in directory.iterdir():
            if item.is_file() and ROLE_BACKUP_RE.search(item.name):
                base = ROLE_BACKUP_RE.sub("", item.name)
                groups.setdefault((directory, base), []).append(item)
    removed = 0
    for items in groups.values():
        items.sort(key=lambda item: item.name)
        for stale in items[:-keep]:
            try:
                stale.unlink()
                removed += 1
            except OSError as error:
                print(f"WARN 无法清理旧备份 {stale}: {error}")
    if removed:
        print(f"PRUNED {removed} 个旧 role-sync 备份（每基名保留最新 {keep} 份）")
    return removed


def write_file(p: Path, text: str, do_backup: bool) -> "None":
    if do_backup:
        backup(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8"))
    print(f"WROTE {p} ({p.stat().st_size} bytes)")


def sync_codex(names: "list[str]", src: "dict[str, str]", do_backup: bool) -> "None":
    p = HOME / ".codex" / "AGENTS.md"
    if not p.is_file():
        die(f"目标缺失: {p}")
    text = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    idx = text.find(CODEX_ANCHOR)
    if idx < 0:
        die(f"~/.codex/AGENTS.md 找不到锚点 {CODEX_ANCHOR}，结构变了，先人工核对")
    block = sentinel_block(names, src)
    if SENT_BEGIN in text:
        b0 = text.find(SENT_BEGIN)
        b1 = text.find(SENT_END)
        if b1 < 0:
            die("~/.codex/AGENTS.md 有 BEGIN 无 END，先人工修复")
        head = text[:b0]
        tail = text[b1 + len(SENT_END):]
    else:
        head = text[:idx]
        tail = text[idx:]
        # 首次接管：锚点前若只是旧版漂移 RP 副本（以 '# 逆向准则 v2' 开头且无其它 h1），整体替换
        legacy = head.strip("\n")
        if legacy.startswith("# 逆向准则 v2") and "\n# " not in legacy:
            head = ""
    head = head.rstrip("\n")
    new_text = (head + "\n\n" if head else "") + block + "\n" + tail.lstrip("\n")
    write_file(p, new_text, do_backup)


def sync_zcode(names: "list[str]", src: "dict[str, str]", do_backup: bool) -> "None":
    p = HOME / ".zcode" / "AGENTS.md"
    if not p.is_file():
        die(f"目标缺失: {p}")
    text = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    block = "\n" + sentinel_block(names, src)
    if SENT_BEGIN in text:
        b0 = text.find(SENT_BEGIN)
        b1 = text.find(SENT_END)
        if b1 < 0:
            die("~/.zcode/AGENTS.md 有 BEGIN 无 END，先人工修复")
        new_text = text[:b0].rstrip("\n") + "\n" + block.lstrip("\n")
        if not new_text.endswith("\n"):
            new_text += "\n"
    else:
        new_text = text.rstrip("\n") + "\n" + block
    write_file(p, new_text, do_backup)


def sync_whole_file(p: Path, header: str, names: "list[str]",
                    src: "dict[str, str]", do_backup: bool) -> "None":
    write_file(p, header + "\n" + sections_block(names, src), do_backup)


def sync_cursor(names: "list[str]", src: "dict[str, str]", do_backup: bool) -> "None":
    d = HOME / ".cursor" / "rules"
    for name in names:
        desc = CURSOR_MDC_DESC.get(
            name, f"{name}——Claude Code 全局 CLAUDE.md @include 镜像（正文=真源原文）"
        )
        text = (
            "---\n"
            f"description: {desc}\n"
            "alwaysApply: true\n"
            "---\n"
            "\n"
            f"{src[name]}"
        )
        write_file(d / mdc_name(name), text, do_backup)


def check(names: "list[str]", src: "dict[str, str]") -> int:
    problems: "list[str]" = []

    def need(cond: bool, msg: str) -> "None":
        if not cond:
            problems.append(msg)

    # 1) ~/.claude/CLAUDE.md @include 拓扑
    claude_md = (SRC_DIR / "CLAUDE.md").read_text(encoding="utf-8")
    for name in names:
        need(f"@{name}" in claude_md, f"CLAUDE.md 缺 @include {name}")

    # 2) Codex / ZCode / Kimi / Agents：全部真源正文逐字节在场 + 分节计数 + sentinel 配对
    flat_targets = [
        HOME / ".codex" / "AGENTS.md",
        HOME / ".zcode" / "AGENTS.md",
        HOME / ".kimi-code" / "AGENTS.md",
        HOME / ".agents" / "AGENTS.md",
    ]
    for p in flat_targets:
        if not p.is_file():
            problems.append(f"镜像缺失: {p}")
            continue
        raw = eol_norm(p.read_bytes()).decode("utf-8")
        for name in names:
            body = src[name]
            if body not in raw:
                problems.append(f"{p}: 正文与真源不一致 → {name}")
            need(raw.count(f"## {name}") == 1,
                 f"{p}: 分节 '## {name}' 出现 {raw.count(f'## {name}')} 次（应 1）")
        # RP 标题 h1 只允许出现一次（防旧副本残留双份）
        need(raw.count("# 逆向准则 v2") == 1,
             f"{p}: '# 逆向准则 v2' 出现 {raw.count('# 逆向准则 v2')} 次（应 1，旧副本残留？）")
        if p.parent.name in (".codex", ".zcode"):
            need(raw.count(SENT_BEGIN) == 1, f"{p}: sentinel BEGIN 数量 {raw.count(SENT_BEGIN)} ≠ 1")
            need(raw.count(SENT_END) == 1, f"{p}: sentinel END 数量 {raw.count(SENT_END)} ≠ 1")

    # 3) Cursor：每个 include 一个 mdc，frontmatter + 正文=真源
    for name in names:
        p = HOME / ".cursor" / "rules" / mdc_name(name)
        if not p.is_file():
            problems.append(f"镜像缺失: {p}")
            continue
        raw = eol_norm(p.read_bytes()).decode("utf-8")
        need(raw.startswith("---\n"), f"{p}: 缺 frontmatter")
        need("alwaysApply: true" in raw.split("---")[1] if raw.count("---") >= 2 else False,
             f"{p}: alwaysApply 不为 true")
        body = raw.split("---", 2)[2].lstrip("\n") if raw.count("---") >= 2 else ""
        need(body == src[name], f"{p}: 正文与真源 {name} 不一致")

    if problems:
        print("DRIFT DETECTED:")
        for m in problems:
            print(f"  - {m}")
        return 1
    print(f"OK: {len(names)} 真源 × 5 镜像位置（codex/zcode/kimi/agents/cursor-{len(names)}mdc）全部一致")
    return 0


def main() -> "None":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="只校验不写盘")
    args = ap.parse_args()

    names, src = load_sources()
    if args.check:
        sys.exit(check(names, src))

    sync_codex(names, src, do_backup=True)
    sync_zcode(names, src, do_backup=True)
    sync_whole_file(HOME / ".kimi-code" / "AGENTS.md", kimi_header(len(names)), names, src, do_backup=True)
    sync_whole_file(HOME / ".agents" / "AGENTS.md", bridge_header(len(names)), names, src, do_backup=True)
    sync_cursor(names, src, do_backup=True)
    prune_old_backups()

    rc = check(names, src)
    if rc != 0:
        die("同步后自校验未过（见上）")
    print("SYNC PASS")


if __name__ == "__main__":
    main()
