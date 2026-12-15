#!/usr/bin/env python3
"""Fail-closed checks for the iOS skill authority, junctions, and MCP mirrors."""
from __future__ import annotations

import ast
import importlib.util
import json
import math
import os
import re
import sys
import tomllib
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
AUTHORITY = ROOT / ".claude" / "skills"
MEMORY = ROOT / ".claude" / "memory"
_LAOHE_EXPECTED_SKILLS = {
    "ios-recon": "R",
    "ios-unpack": "U",
    "ios-dynamic": "D",
    "ios-protocol-signature": "S",
    "ios-skill-evolver": None,
}
_LAOHE_NON_IOS_MOBILE_TERMS = re.compile(
    r"(?i)(?<![A-Za-z0-9_])(?:android|apk|adb|dex|smali|jadx|apktool|jni|unidbg|bouncycastle)"
    r"(?![A-Za-z0-9_])"
)
_LAOHE_NON_IOS_RULE_TERMS = re.compile(
    r"(?i)(?<![A-Za-z0-9_])(?:android|apk|adb|dex|smali|jadx|apktool|jni|unidbg|oaid|"
    r"strongbox|widevine|keymaster|trustzone|titan|keeta|"
    r"play\s+integrity|google\s+(?:signed\s+)?attestation|\.so)(?![A-Za-z0-9_])"
)
EXPECTED_MCP_SERVERS = {"ios-device", "frida-mcp", "ida-pro-mcp"}
RULE_RETRY_PHRASE = "同一请求同字节最多总计3次"
RULE_DIAGNOSTIC_PHRASE = "ios_diagnostics"
UPDATE_LOG_REFERENCE = ".claude/skills/EVOLUTION_LOG.md"
UPDATE_LOG_TEMPLATE_MARKER = "<!-- UPDATE_LOG_TEMPLATE_V1 -->"
EXPECTED_IOS_TOOLS = {
    "ios_ssh", "ios_push", "ios_pull", "ios_info", "ios_apps", "ios_frida",
    "ios_apt_update", "ios_apt_search", "ios_apt_info", "ios_apt_install",
    "ios_apt_remove", "ios_apt_list", "ios_apt_sources", "ios_apt_install_deb",
    "ios_setup_auth", "ios_diagnostics",
}

errors: list[str] = []
checks = 0


def require(condition: bool, message: str) -> None:
    global checks
    checks += 1
    if not condition:
        errors.append(message)


def read_utf8(path: Path) -> str:
    data = path.read_bytes()
    require(not data.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM is forbidden: {path}")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"invalid UTF-8: {path}: {exc}")
        return ""


def load_json(path: Path) -> dict:
    text = read_utf8(path)
    try:
        value = json.loads(text)
    except Exception as exc:
        errors.append(f"invalid JSON: {path}: {exc}")
        return {}
    require(isinstance(value, dict), f"JSON root must be an object: {path}")
    return value if isinstance(value, dict) else {}


def load_optional_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    return load_json(path)


def functional_mcp(config: dict) -> dict:
    normalized = {}
    for name, raw in config.items():
        if not isinstance(raw, dict):
            errors.append(f"MCP server config must be an object: {name}")
            continue
        item = dict(raw)
        raw_env = item.get("env") or {}
        if not isinstance(raw_env, dict):
            errors.append(f"MCP env must be an object: {name}")
            raw_env = {}
        env = {k: v for k, v in raw_env.items() if k != "COMMENT"}
        if env:
            item["env"] = env
        else:
            item.pop("env", None)
        normalized[name] = item
    return normalized


def check_skill_platform(path: Path, text: str) -> None:
    foreign_terms = sorted({
        match.group(0).lower()
        for pattern in (_LAOHE_NON_IOS_MOBILE_TERMS, _LAOHE_NON_IOS_RULE_TERMS)
        for match in pattern.finditer(text)
    })
    require(not foreign_terms, f"non-iOS mobile terms leaked into {path}: {foreign_terms}")


def check_markdown_links(path: Path, text: str) -> None:
    """Check ordinary local Markdown links; this is not a full CommonMark parser."""
    prose = re.sub(r"(?ms)^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?^ {0,3}\1[ \t]*$", "", text)
    prose = re.sub(r"(`+)[^`\n]*?\1", "", prose)
    # Balance label brackets so nested or escaped labels cannot hide a target.
    destination_pattern = re.compile(
        r"\(\s*(<[^>\r\n]+>|(?:\\.|[^()\s]|\([^()\r\n]*\))+)"
        r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*\)"
    )
    destinations = []
    label_depth = 0
    index = 0
    while index < len(prose):
        char = prose[index]
        if char == "\\":
            index += 2
            continue
        if char == "[":
            label_depth += 1
        elif char == "]" and label_depth:
            label_depth -= 1
            match = destination_pattern.match(prose, index + 1)
            if match:
                destinations.append(match.group(1))
                index = match.end()
                continue
        index += 1
    # Reference-style destination definitions remain independently checked.
    destinations += re.findall(r"(?m)^ {0,3}\[[^\]\r\n]+\]:\s*(<[^>\r\n]+>|\S+)", prose)
    for raw in destinations:
        target = re.sub(r"\\([()<> ])", r"\1", raw.strip("<>"))
        if target.startswith(("#", "//")):
            continue
        try:
            drive_path = re.match(r"^[A-Za-z]:[\\/]", target)
            scheme = "" if drive_path else urlsplit(target).scheme
            if scheme and scheme != "file":
                continue
            if scheme == "file":
                require(False, f"use a project-relative local link: {path} -> {raw}")
                continue
            # Split URL delimiters before decoding: %23 belongs to the filename.
            local = unquote(target.split("#", 1)[0].split("?", 1)[0])
            if not local:
                continue
            resolved = (path.parent / local).resolve()
            inside = resolved.is_relative_to(ROOT.resolve())
            require(inside, f"local Markdown link escapes project: {path} -> {raw}")
            if inside:
                require(resolved.exists(), f"missing local Markdown link: {path} -> {raw}")
        except (OSError, RuntimeError, ValueError) as exc:
            require(False, f"invalid local Markdown link: {path} -> {raw}: {exc}")


def check_prompt_cases(path: Path, text: str) -> None:
    try:
        cases = json.loads(text)
    except (ValueError, TypeError) as exc:
        require(False, f"invalid case JSON: {path}: {exc}")
        return
    # Decode JSON escapes before checking its prose for cross-platform leakage.
    check_skill_platform(path, json.dumps(cases, ensure_ascii=False))
    require(isinstance(cases, list) and bool(cases), f"case JSON must be a non-empty list: {path}")
    if not isinstance(cases, list):
        return
    seen = set()
    for index, case in enumerate(cases):
        label = f"{path}[{index}]"
        require(isinstance(case, dict), f"case must be an object: {label}")
        if not isinstance(case, dict):
            continue
        case_id = case.get("id")
        require(type(case_id) is int, f"case id must be an integer: {label}")
        if type(case_id) is int:
            require(case_id not in seen, f"duplicate case id: {label}: {case_id}")
            seen.add(case_id)
        for field in ("scenario", "prompt", "expected"):
            value = case.get(field)
            require(isinstance(value, str) and bool(value.strip()),
                    f"case {field} must be non-empty text: {label}")


def check_skill_resources(skill_dir: Path) -> None:
    """Inspect optional text resources, never memory, business trees, or linked trees."""
    resources = []
    prompts = skill_dir / "test-prompts.json"
    if prompts.exists():
        resources.append(prompts)
    for name in ("references", "assets"):
        resource_root = skill_dir / name
        if not resource_root.exists():
            continue
        pending = [resource_root]
        while pending:
            directory = pending.pop()
            linked = directory.is_symlink() or getattr(directory, "is_junction", lambda: False)()
            local = directory.resolve().is_relative_to(ROOT.resolve())
            require(not linked and local and directory.is_dir(), f"resource directory must be local: {directory}")
            if linked or not local or not directory.is_dir():
                continue
            for resource in sorted(directory.iterdir()):
                if resource.is_dir():
                    pending.append(resource)
                elif resource.suffix.lower() in {".md", ".json"}:
                    resources.append(resource)
    for path in resources:
        local = path.resolve().is_relative_to(ROOT.resolve())
        require(path.is_file() and not path.is_symlink() and local, f"resource must be a local file: {path}")
        if not path.is_file() or path.is_symlink() or not local:
            continue
        text = read_utf8(path)
        check_skill_platform(path, text)
        if path.suffix.lower() == ".md":
            check_markdown_links(path, text)
            check_skill_examples(path, text)
        elif path.name == "test-prompts.json" or path.name.endswith("-cases.json"):
            check_prompt_cases(path, text)
        else:
            try:
                payload = json.loads(text)
                check_skill_platform(path, json.dumps(payload, ensure_ascii=False))
            except ValueError as exc:
                require(False, f"invalid resource JSON: {path}: {exc}")


def check_skill_examples(path: Path, text: str) -> None:
    """Reject demonstrated non-portable commands and invalid static Thread APIs.

    Historical prose and sample hashes are not executable examples. This is a
    narrow regression guard, not a JavaScript/PowerShell interpreter or proof of
    device compatibility.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    fence_pattern = r"(?ms)^ {0,3}(`{3,}|~{3,})[^\n]*\n(.*?)^ {0,3}\1[ \t]*$"
    blocks = [block for _, block in re.findall(fence_pattern, text)]
    prose = re.sub(fence_pattern, "", text)
    inline = re.findall(r"(`+)([^`\n]+)\1", prose)
    examples = "\n".join(blocks + [code for _, code in inline])
    identity = r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{8}-[0-9a-fA-F]{16})\b"
    literal = rf"['\"]?{identity}"
    hardcoded_option = re.search(rf"(?:-u|--udid)\b\s*(?:=\s*)?{literal}", examples)
    hardcoded_assignment = re.search(rf"IOS_DEVICE_UDID(?:['\"]\])?\s*=\s*{literal}", examples)
    require(hardcoded_option is None and hardcoded_assignment is None,
            f"hardcoded device identity in executable example: {path}")
    require(re.search(r"\bThread\s*\.\s*(?:set|unset)Hardware(?:Breakpoint|Watchpoint)\b", examples) is None,
            f"hardware breakpoint/watchpoint must use a Thread instance: {path}")


def check_skills() -> None:
    actual = {p.name for p in AUTHORITY.iterdir() if p.is_dir()}
    require(actual == set(_LAOHE_EXPECTED_SKILLS),
            f"skill directories differ: expected={sorted(_LAOHE_EXPECTED_SKILLS)} actual={sorted(actual)}")

    wiki_count = 0
    for name, prefix in _LAOHE_EXPECTED_SKILLS.items():
        path = AUTHORITY / name / "SKILL.md"
        require(path.is_file(), f"missing {path}")
        if not path.is_file():
            continue
        text = read_utf8(path)
        check_skill_platform(path, text)
        check_skill_examples(path, text)
        check_markdown_links(path, text)
        check_skill_resources(path.parent)
        match = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
        require(match is not None, f"missing YAML frontmatter: {path}")
        if match:
            frontmatter = match.group(1)
            name_match = re.search(r"(?m)^name:\s*['\"]?([^'\"\r\n]+)", frontmatter)
            desc_match = re.search(r"(?m)^description:\s*(.+)$", frontmatter)
            require(name_match is not None and name_match.group(1).strip() == name,
                    f"frontmatter name must match directory: {path}")
            require(desc_match is not None and bool(desc_match.group(1).strip()),
                    f"frontmatter description is empty: {path}")

        for wiki in re.findall(r"\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]+)?\]\]", text):
            wiki_count += 1
            require((MEMORY / f"{wiki}.md").is_file(), f"missing memory wiki target: {path} -> {wiki}")

        if prefix:
            referenced = set(re.findall(rf"\b{prefix}-\d{{2}}\b", text))
            defined = set(re.findall(rf"(?m)^-\s+\*\*({prefix}-\d{{2}})\b", text))
            require(referenced == defined,
                    f"failure codes must be defined exactly where referenced: {path}; "
                    f"undefined={sorted(referenced - defined)} orphan={sorted(defined - referenced)}")

    require(wiki_count > 0, "no memory wiki links found in skills")


def check_junctions() -> None:
    expected = AUTHORITY.resolve(strict=True)
    for rel in (Path(".cursor/skills"), Path(".zcode/skills"), Path(".codex/skills")):
        link = ROOT / rel
        require(link.exists(), f"missing skills junction: {link}")
        if link.exists():
            is_junction = getattr(link, "is_junction", lambda: False)()
            require(is_junction, f"skills path is not a Windows junction: {link}")
            require(link.resolve(strict=True) == expected,
                    f"wrong skills junction target: {link} -> {link.resolve(strict=True)}; expected {expected}")
    zcode_memory = ROOT / ".zcode" / "memory"
    require(zcode_memory.exists(), f"missing memory junction: {zcode_memory}")
    if zcode_memory.exists():
        is_junction = getattr(zcode_memory, "is_junction", lambda: False)()
        require(is_junction, f"memory path is not a Windows junction: {zcode_memory}")
        require(zcode_memory.resolve(strict=True) == MEMORY.resolve(strict=True),
                f"wrong memory junction target: {zcode_memory}")


def check_dsh_skills() -> None:
    """DSH 只扫描项目根 .dsh/skills，必须为每个真源 Skill 建 junction。"""
    dsh_skills = ROOT / ".dsh" / "skills"
    require(dsh_skills.is_dir(), f"missing DSH project skill root: {dsh_skills}")
    if not dsh_skills.is_dir():
        return
    authority_skills = {path.name for path in AUTHORITY.iterdir() if path.is_dir()}
    actual_skills = {path.name for path in dsh_skills.iterdir()}
    require(actual_skills == authority_skills,
            f".dsh/skills must mirror authority skill dirs: actual={sorted(actual_skills)} "
            f"expected={sorted(authority_skills)}")
    for name in sorted(authority_skills & actual_skills):
        link = dsh_skills / name
        is_junction = getattr(link, "is_junction", lambda: False)()
        require(is_junction, f"DSH skill path is not a Windows junction: {link}")
        if is_junction:
            require(link.resolve(strict=True) == (AUTHORITY / name).resolve(strict=True),
                    f"DSH skill junction target mismatch: {link}")


def _mdc_body(text: str, path: Path) -> str:
    match = re.match(r"\A---\r?\n.*?\r?\n---\r?\n(?:\r?\n)?", text, re.S)
    require(match is not None, f"missing Cursor rule frontmatter: {path}")
    return "" if match is None else text[match.end():]


def check_signature_rule(skill_text: str, rule_text: str, rule_path: Path) -> None:
    """Check the whole generated router, including description and Skill freshness."""
    writer_path = Path(__file__).with_name("write-cursor-signature-rule.py")
    spec = importlib.util.spec_from_file_location("ios_signature_rule_writer", writer_path)
    writer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(writer)
    try:
        expected = writer.render_rule(skill_text)
    except (ValueError, UnicodeError) as error:
        require(False, f"invalid protocol Skill for Cursor rule: {error}")
        return
    require(rule_text == expected,
            f"generated Cursor signature rule differs from current Skill; run tools/write-cursor-signature-rule.py: {rule_path}")


def check_rules() -> None:
    """Rules 是加载摘要，不复制 Skill 全文；只钉跨入口必须一致的不变量。"""
    claude_path = ROOT / "CLAUDE.md"
    agents_path = ROOT / "AGENTS.md"
    cursor_main_path = ROOT / ".cursor" / "rules" / "ios-reverser.mdc"
    cursor_memory_path = ROOT / ".cursor" / "rules" / "project-memory.mdc"
    signature_source_path = AUTHORITY / "ios-protocol-signature" / "SKILL.md"
    signature_rule_path = ROOT / ".cursor" / "rules" / "reverse-signature-principles.mdc"

    claude = read_utf8(claude_path)
    agents = read_utf8(agents_path)
    cursor_main = read_utf8(cursor_main_path)
    cursor_memory = read_utf8(cursor_memory_path)
    signature_source = read_utf8(signature_source_path)
    signature_rule = read_utf8(signature_rule_path)

    for path, text in (
        (claude_path, claude),
        (agents_path, agents),
        (cursor_main_path, cursor_main),
        (cursor_memory_path, cursor_memory),
        (signature_rule_path, signature_rule),
    ):
        check_markdown_links(path, text)

    for path, text in (
        (claude_path, claude),
        (agents_path, agents),
        (cursor_main_path, cursor_main),
    ):
        require(RULE_DIAGNOSTIC_PHRASE in text,
                f"Rules summary missing ios_diagnostics: {path}")
        require("16" in text and "ios-device" in text,
                f"Rules summary missing 16-tool ios-device baseline: {path}")
        require(RULE_RETRY_PHRASE in text,
                f"Rules summary missing the exact three-attempt stop rule: {path}")
        require("1–15" in text and "1–100" in text,
                f"Rules summary missing bounded diagnostics limits: {path}")
        require(".claude/skills" in text and ".claude/memory" in text,
                f"Rules summary missing Claude Skills/Memory authority: {path}")
        require(".mcp.json" in text,
                f"Rules summary missing root MCP authority: {path}")
        require("projects/<app>_<version>/" in text and "xiaohongshu_45_3_1" in text,
                f"Rules summary missing the versioned project directory rule: {path}")

    for path, text in (
        (claude_path, claude),
        (agents_path, agents),
        (cursor_main_path, cursor_main),
        (signature_source_path, signature_source),
    ):
        foreign_terms = sorted({
            match.group(0).lower()
            for match in _LAOHE_NON_IOS_RULE_TERMS.finditer(text)
        })
        require(not foreign_terms,
                f"non-iOS mobile terms leaked into Rules authority: {path}: {foreign_terms}")

    require("reverse-principles-v2.md" in cursor_memory,
            "project-memory rule must route to reverse-principles-v2.md")
    require("reverse-signature-principles.md" in cursor_memory,
            "project-memory rule must route to reverse-signature-principles.md")
    require("DeepSeek Harness" in agents and ".dsh/skills" in agents
            and "cordis.patch.yml" in agents and "dsh-project-mcp" in agents,
            "AGENTS.md is missing the DSH client entry (skill junction / project MCP plugin)")
    require("DeepSeek Harness" in claude and ".dsh/skills" in claude
            and "dsh-project-mcp" in claude,
            "CLAUDE.md is missing the DSH maintenance note")
    check_signature_rule(signature_source, signature_rule, signature_rule_path)


def check_update_log() -> None:
    """更新流水账必须可发现、可追加，并携带精确的本地时间与验收字段。"""
    log_path = AUTHORITY / "EVOLUTION_LOG.md"
    log = read_utf8(log_path)
    require(UPDATE_LOG_TEMPLATE_MARKER in log,
            "update log is missing its stable append template marker")
    require(re.search(
        r"(?m)^## \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \+08:00 — .+$",
        log,
    ) is not None, "update log has no exact Asia/Shanghai timestamped entry")
    for label in ("更新内容", "验证结果", "边界/回滚"):
        require(f"**{label}**" in log,
                f"update log template is missing required field: {label}")

    for path in (
        ROOT / "CLAUDE.md",
        ROOT / "AGENTS.md",
        ROOT / ".cursor" / "rules" / "ios-reverser.mdc",
        AUTHORITY / "ios-skill-evolver" / "SKILL.md",
    ):
        require(UPDATE_LOG_REFERENCE in read_utf8(path),
                f"maintenance entrypoint does not reference the update log: {path}")


def check_command_paths(servers: dict) -> None:
    for name, cfg in servers.items():
        if not isinstance(cfg, dict):
            require(False, f"MCP server config must be an object: {name}")
            continue
        command = str(cfg.get("command") or "")
        require(bool(command), f"MCP command missing: {name}")
        if re.match(r"^[A-Za-z]:[\\/]", command):
            require(Path(command).exists(), f"MCP command path missing: {name}: {command}")
        raw_args = cfg.get("args") or []
        require(isinstance(raw_args, list), f"MCP args must be an array: {name}")
        if not isinstance(raw_args, list):
            raw_args = []
        args = [str(v) for v in raw_args]
        for index, arg in enumerate(args):
            if re.match(r"^[A-Za-z]:[\\/]", arg):
                require(Path(arg).exists(), f"MCP arg path missing: {name}: {arg}")
            if arg == "--directory" and index + 1 < len(args):
                require(Path(args[index + 1]).is_dir(), f"MCP --directory missing: {name}: {args[index + 1]}")


def check_frida_timeouts(ios_env: dict) -> None:
    """Match the runtime's finite per-stage timeout contract, not only >= 15."""
    for key in ("FRIDA_RELAY_TIMEOUT", "FRIDA_CONNECT_TIMEOUT"):
        try:
            value = float(ios_env.get(key, "0"))
        except (TypeError, ValueError, OverflowError):
            value = 0
        require(math.isfinite(value) and value >= 15,
                f"{key} must be finite and at least 15s")


def _normalized_project_path(value: str) -> str:
    return value.replace("\\", "/").rstrip("/").lower()


def check_claude_project_entry(root_servers: dict, home: Path | None = None) -> None:
    """Claude Code 项目条目必须存在且启用根 .mcp.json 全部 server。"""
    home = Path.home() if home is None else home
    claude_path = home / ".claude.json"
    if not claude_path.is_file():
        return
    claude = load_optional_json(claude_path)
    projects = claude.get("projects") or {}
    if not isinstance(projects, dict):
        errors.append("Claude Code projects must be an object")
        return
    expected = _normalized_project_path(str(ROOT.resolve()))
    matches = [
        entry for key, entry in projects.items()
        if isinstance(key, str) and _normalized_project_path(key) == expected
    ]
    require(len(matches) == 1,
            f"Claude Code project entry must be unique for {expected} (found {len(matches)})")
    if len(matches) != 1:
        return
    entry = matches[0] if isinstance(matches[0], dict) else {}
    enabled = entry.get("enabledMcpjsonServers") or []
    disabled = entry.get("disabledMcpjsonServers") or []
    names = set(root_servers)
    require(isinstance(enabled, list) and names <= set(enabled),
            "Claude Code project entry must enable every root .mcp.json server")
    require(isinstance(disabled, list) and not (names & set(disabled)),
            "Claude Code project entry must not disable a root .mcp.json server")


def check_dsh_project_mcp(home: Path | None = None) -> None:
    """DSH 项目级 MCP：profile 只装 dsh-project-mcp 插件，不得回退为全局 dsh-mcp-client 行。"""
    home = Path.home() if home is None else home
    profile = home / ".dsh" / "profiles" / "desktop"
    patch_path = profile / "cordis.patch.yml"
    if not patch_path.is_file():
        return
    patch_text = read_utf8(patch_path)
    require("@deepseek-ai/dsh-mcp-client" not in patch_text,
            "DSH profile patch must not define global dsh-mcp-client rows; "
            "project MCP is mounted per agent by dsh-project-mcp")
    package = load_optional_json(profile / "package.json")
    dependencies = package.get("dependencies") or {}
    if not isinstance(dependencies, dict):
        errors.append("DSH profile dependencies must be an object")
        dependencies = {}
    link = dependencies.get("dsh-project-mcp")
    require(isinstance(link, str) and link.startswith("link:"),
            "DSH profile must install dsh-project-mcp from a local link: dependency")
    profile_meta = package.get("dsh") or {}
    if not isinstance(profile_meta, dict):
        errors.append("DSH profile dsh section must be an object")
        profile_meta = {}
    profile_meta = profile_meta.get("profile") or {}
    if not isinstance(profile_meta, dict):
        errors.append("DSH profile dsh.profile must be an object")
        profile_meta = {}
    bundles = profile_meta.get("bundles") or []
    require(isinstance(bundles, list) and "dsh-project-mcp" in bundles,
            "DSH profile bundles must include dsh-project-mcp")
    if isinstance(link, str) and link.startswith("link:"):
        plugin_dir = Path(link[len("link:"):])
        plugin_patch = plugin_dir / "cordis.patch.yml"
        require(plugin_patch.is_file(),
                f"dsh-project-mcp link target has no bundle patch: {plugin_dir}")
        if plugin_patch.is_file():
            plugin_text = read_utf8(plugin_patch)
            require("- id: project-mcp" in plugin_text and "insert:" in plugin_text,
                    "dsh-project-mcp bundle patch must insert the project-mcp row")
    installed = profile / "node_modules" / "dsh-project-mcp"
    require(installed.exists(), f"DSH profile node_modules must link dsh-project-mcp: {installed}")


def check_mcp_configs() -> None:
    root_json = load_json(ROOT / ".mcp.json")
    root_servers = root_json.get("mcpServers") or {}
    require(isinstance(root_servers, dict), ".mcp.json mcpServers must be an object")
    if not isinstance(root_servers, dict):
        root_servers = {}
    require(set(root_servers) == EXPECTED_MCP_SERVERS,
            f"root MCP server set mismatch: {sorted(root_servers)}")
    check_command_paths(root_servers)

    cursor_json = load_json(ROOT / ".cursor" / "mcp.json")
    cursor_global = load_optional_json(Path.home() / ".cursor" / "mcp.json")
    cursor_global_servers = cursor_global.get("mcpServers") or {}
    require(isinstance(cursor_global_servers, dict), "user Cursor mcpServers must be an object")
    if not isinstance(cursor_global_servers, dict):
        cursor_global_servers = {}
    cursor_global_names = set(cursor_global_servers)
    expected_cursor = {k: v for k, v in root_servers.items() if k not in cursor_global_names}
    cursor_servers = cursor_json.get("mcpServers") or {}
    require(isinstance(cursor_servers, dict), ".cursor/mcp.json mcpServers must be an object")
    if not isinstance(cursor_servers, dict):
        cursor_servers = {}
    require(functional_mcp(cursor_servers) == functional_mcp(expected_cursor),
            ".cursor/mcp.json is not the root MCP set minus user-global duplicates")

    zcode_json = load_json(ROOT / ".zcode" / "config.json")
    zcode_global = load_optional_json(Path.home() / ".zcode" / "cli" / "config.json")
    zcode_global_mcp = zcode_global.get("mcp") or {}
    require(isinstance(zcode_global_mcp, dict), "user ZCode mcp must be an object")
    if not isinstance(zcode_global_mcp, dict):
        zcode_global_mcp = {}
    zcode_global_servers = zcode_global_mcp.get("servers") or {}
    require(isinstance(zcode_global_servers, dict), "user ZCode mcp.servers must be an object")
    if not isinstance(zcode_global_servers, dict):
        zcode_global_servers = {}
    zcode_global_names = set(zcode_global_servers)
    expected_zcode = {k: v for k, v in root_servers.items() if k not in zcode_global_names}
    actual_zcode_mcp = zcode_json.get("mcp") or {}
    require(isinstance(actual_zcode_mcp, dict), ".zcode/config.json mcp must be an object")
    if not isinstance(actual_zcode_mcp, dict):
        actual_zcode_mcp = {}
    actual_zcode = actual_zcode_mcp.get("servers") or {}
    require(isinstance(actual_zcode, dict), ".zcode/config.json mcp.servers must be an object")
    if not isinstance(actual_zcode, dict):
        actual_zcode = {}
    require(functional_mcp(actual_zcode) == functional_mcp(expected_zcode),
            ".zcode/config.json MCP section is not the root set minus user-global duplicates")

    codex_path = ROOT / ".codex" / "config.toml"
    codex_text = read_utf8(codex_path)
    try:
        codex = tomllib.loads(codex_text)
    except Exception as exc:
        errors.append(f"invalid TOML: {codex_path}: {exc}")
        codex = {}
    actual_codex = codex.get("mcp_servers") or {}
    require(isinstance(actual_codex, dict), ".codex/config.toml mcp_servers must be a table")
    if not isinstance(actual_codex, dict):
        actual_codex = {}
    require(functional_mcp(actual_codex) == functional_mcp(root_servers),
            ".codex/config.toml MCP semantics differ from root .mcp.json")

    kimi_json = load_json(ROOT / ".kimi-code" / "mcp.json")
    kimi_global = load_optional_json(Path.home() / ".kimi-code" / "mcp.json")
    kimi_global_servers = kimi_global.get("mcpServers") or {}
    require(isinstance(kimi_global_servers, dict), "user KimiCode mcpServers must be an object")
    if not isinstance(kimi_global_servers, dict):
        kimi_global_servers = {}
    kimi_global_names = set(kimi_global_servers)
    expected_kimi = {k: v for k, v in root_servers.items() if k not in kimi_global_names}
    kimi_servers = kimi_json.get("mcpServers") or {}
    require(isinstance(kimi_servers, dict), ".kimi-code/mcp.json mcpServers must be an object")
    if not isinstance(kimi_servers, dict):
        kimi_servers = {}
    require(functional_mcp(kimi_servers) == functional_mcp(expected_kimi),
            ".kimi-code/mcp.json is not the root MCP set minus user-global duplicates")

    ios_cfg = root_servers.get("ios-device") or {}
    require(isinstance(ios_cfg, dict), "ios-device config must be an object")
    if not isinstance(ios_cfg, dict):
        ios_cfg = {}
    ios_env = ios_cfg.get("env") or {}
    require(isinstance(ios_env, dict), "ios-device env must be an object")
    if not isinstance(ios_env, dict):
        ios_env = {}
    require(ios_env.get("FRIDA_REMOTE") == "127.0.0.1:27045", "FRIDA_REMOTE baseline drift")
    require(ios_env.get("FRIDA_DEVICE_PORT") == "27045", "FRIDA_DEVICE_PORT must remain 27045")
    check_frida_timeouts(ios_env)
    # 候选列表: 逗号分隔的完整 40 位 UDID；首项为项目主设备。空值也合法(自动检测唯一在线设备)。
    udid_value = ios_env.get("IOS_DEVICE_UDID")
    require(isinstance(udid_value, str), "IOS_DEVICE_UDID must be a string")
    candidates = [token for token in re.split(r"[,;\s]+", udid_value or "") if token]
    for candidate in candidates:
        require(re.fullmatch(r"[0-9a-fA-F]{40}", candidate) is not None,
                f"IOS_DEVICE_UDID candidate must be a complete 40-hex UDID: {candidate!r}")
    require(len(candidates) == len(set(c.lower() for c in candidates)),
            "IOS_DEVICE_UDID candidates must be unique")

    check_claude_project_entry(root_servers)
    check_dsh_project_mcp()


def check_mcp_server() -> None:
    path = ROOT / "mcp" / "ios-device-mcp" / "server.py"
    source = read_utf8(path)
    try:
        tree = ast.parse(source, filename=str(path))
        compile(tree, str(path), "exec")
    except Exception as exc:
        errors.append(f"server.py syntax/compile failure: {exc}")
        return
    public_tools = set()
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if (isinstance(decorator, ast.Call)
                    and isinstance(decorator.func, ast.Attribute)
                    and isinstance(decorator.func.value, ast.Name)
                    and decorator.func.value.id == "mcp"
                    and decorator.func.attr == "tool"):
                public_tools.add(node.name)
    require(public_tools == EXPECTED_IOS_TOOLS,
            f"ios-device public tool surface drift: expected={sorted(EXPECTED_IOS_TOOLS)} actual={sorted(public_tools)}")
    require("echo '{password}'" not in source, "ios_setup_auth must not interpolate password into a shell command")
    require("return devs[0].udid" not in source, "UDID selection must remain fail-closed")
    require("FRIDA_CONNECT_TIMEOUT" in source and "_laohe_call_with_timeout" in source,
            "Frida connection watchdog is missing")
    require(re.search(r'\[\s*tidevice,\s*"-u",\s*target_udid,\s*"relay"', source) is not None,
            "tidevice relay must receive the resolved target UDID explicitly")
    require(all(f'"{stream}": subprocess.DEVNULL' in source for stream in ("stdin", "stdout", "stderr")),
            "relay subprocess must be isolated from MCP stdio")
    require('"pymobiledevice3"' in source and '"--udid", udid' in source,
            "ios_diagnostics must invoke pymobiledevice3 with an explicit resolved UDID")
    require("_run_pmd3_capture" in source and "subprocess.DEVNULL" in source,
            "ios_diagnostics PCAP stdout must not enter MCP output")
    require("os.O_EXCL" in source and "os.replace(partial, destination)" in source,
            "ios_diagnostics PCAP must reserve a new destination and publish atomically")
    require("1 <= duration <= 15" in source and "1 <= packet_count <= 100" in source,
            "ios_diagnostics live actions must retain finite safety bounds")


def main() -> int:
    check_skills()
    check_junctions()
    check_dsh_skills()
    check_rules()
    check_update_log()
    check_mcp_configs()
    check_mcp_server()
    if errors:
        print(f"FAIL: {len(errors)} error(s), {checks} checks")
        for error in errors:
            print(f"  - {error}")
        return 1
    print(f"PASS: {checks} checks; 5 skills; 4 junctions + 5 DSH skill links; Rules aligned; "
          "4 MCP configs + Codex TOML + DSH project MCP plugin; 16 ios-device tools")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
