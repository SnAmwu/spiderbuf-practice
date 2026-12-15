#!/usr/bin/env python3
r"""Mirror the SHARED Android skills from .claude into .agents/skills.

`.claude/skills` is the only editable source. `.agents/skills` is the only physical
non-Claude runtime mirror; Codex, ZCode, Qoder and Pi all discover it. Cursor and Grok
deduplicate the same skill name, so project-local `.cursor/.grok/.codex/.qoder/.zcode`
skill roots are deliberately forbidden.

The synchronizer rewrites runnable `.claude/skills` resource paths to
`.agents/skills`, preserves documented authority paths, copies the runtime-file
allowlist, and writes UTF-8 *no BOM*. It never invokes PowerShell.

SKILL.md is always synced. Runtime files listed in SYNCED_RUNTIME_FILES are byte-copied
as well, so a bug fix cannot remain stale in physical harness mirrors.

With --memory, also bidirectionally sync Claude project memory <-> .<target>/memory.
Claude's memory lives OUTSIDE the repo at ~\.claude\projects\<slug>\memory (slug is
auto-derived from the repo absolute path). Files are paired by name; one-sided files
are copied to the other side; identical content (MD5) is skipped; differing files are
CONFLICTS reported only by default (--memory-force to auto-pick the newer mtime side,
ties go to Claude). Byte-level copy (UTF-8 safe), no file ever deleted.

Usage:
  python .claude/scripts/sync_shared_skills.py            # sync the single .agents mirror
  python .claude/scripts/sync_shared_skills.py qoder      # legacy alias; still syncs .agents
  python .claude/scripts/sync_shared_skills.py codex      # legacy alias; still syncs .agents
  python .claude/scripts/sync_shared_skills.py zcode --memory  # skills -> agents; memory -> zcode
  python .claude/scripts/sync_shared_skills.py zcode --memory --memory-force --dry-run
"""
import sys
import argparse
import hashlib
import os
import pathlib
import shutil
import stat
import uuid

TASK_SKILLS = (
    "android-recon",
    "android-unpack",
    "android-dynamic",
    "protocol-signature-reverser",
)
MAINTENANCE_SKILLS = ("reverse-skill-evolver", "darwin-skill")
SHARED = [*TASK_SKILLS, *MAINTENANCE_SKILLS]
SYNCED_RUNTIME_FILES = {
    "android-recon": ["test-prompts.json", "references/android-repack.md"],
    "android-unpack": [
        "test-prompts.json",
        "scripts/unpack_orchestrator.py",
        "scripts/i18n_logger.py",
        "scripts/apk_protection_analyzer.py",
        "scripts/root_memory_extractor.py",
        "scripts/enhanced_dexdump_runner.py",
        "scripts/i18n/en-US.json",
        "scripts/i18n/zh-CN.json",
    ],
    "android-dynamic": ["test-prompts.json", "references/android-gadget.md"],
    "protocol-signature-reverser": [
        "test-prompts.json",
        "references/android-enrollment-overview.md",
        "references/android-device-enrollment.md",
        "references/android-device-profile.md",
        "references/android-risk-lineage.md",
        "references/android-risk-transport.md",
        "references/enrollment-risk-cases.json",
        "assets/device-enrollment-audit.md",
    ],
    "reverse-skill-evolver": ["test-prompts.json"],
    "darwin-skill": ["test-prompts.json"],
}
DEFAULT_TARGETS = ["agents"]
VALID_TARGETS = ["agents", "codex", "qoder", "zcode"]
TARGET_ALIASES = {"codex": "agents", "qoder": "agents", "zcode": "agents"}
DEPRECATED_SKILL_ROOTS = (
    pathlib.Path(".codex/skills"),
    pathlib.Path(".cursor/skills"),
    pathlib.Path(".grok/skills"),
    pathlib.Path(".qoder/skills"),
    pathlib.Path(".zcode/skills"),
)
_LAOHE_AUTHORITY_PATHS = (
    b".claude/skills/<skill>/SKILL.md",
    b".claude\\skills\\<skill>\\SKILL.md",
    b".claude/skills/<skill>/",
    b".claude\\skills\\<skill>\\",
)

# Exact historical runtime entries that do not belong to this Android-only
# repository inventory. Do not turn this into a wildcard prune list.
STALE_RUNTIME_SKILLS = {
    "agents": {
        "source-command-code-review",
        "source-command-create-tasks",
        "source-command-fix-issue",
        "source-command-from-prd",
        "source-command-generate-docs",
        "source-command-optimization",
        "source-command-security-best-practices",
        "source-command-testing-best-practices",
        "source-command-update-tasks",
    },
}

root = pathlib.Path(__file__).resolve().parents[2]   # .claude/scripts -> .claude -> repo root
src_root = root / ".claude" / "skills"


def effective_target(target: str) -> str:
    """Map every legacy non-Claude target to the one .agents runtime mirror."""
    mapped = TARGET_ALIASES.get(target, target)
    if mapped != target:
        print(f"note: legacy target '{target}' uses the single '.agents/skills' mirror")
    return mapped


def validate_discovery_topology() -> None:
    """Fail closed if a runtime-specific root would rediscover the same skills."""
    duplicates = []
    for relative in DEPRECATED_SKILL_ROOTS:
        candidate = root / relative
        if candidate.exists() or candidate.is_symlink():
            duplicates.append(relative.as_posix())
    if duplicates:
        raise RuntimeError(
            "duplicate skill discovery roots are forbidden; remove: "
            + ", ".join(duplicates)
        )


def _md5(p: pathlib.Path) -> str:
    h = hashlib.md5()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _laohe_atomic_write(path: pathlib.Path, data: bytes) -> None:
    """Replace one mirror without exposing a partially written skill file."""
    _assert_mirror_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(f".{path.name}.tmp-{uuid.uuid4().hex}")
    try:
        _assert_mirror_path(temp_path)
        with temp_path.open("xb") as stream:
            stream.write(data)
        _assert_mirror_path(path)
        _assert_mirror_path(temp_path)
        os.replace(temp_path, path)
    finally:
        if temp_path.exists():
            _assert_mirror_path(temp_path)
            temp_path.unlink()


def _rewrite_skill_paths(data: bytes, target: str) -> bytes:
    """Rewrite runnable mirror paths without changing the declared authority."""
    protected: list[tuple[bytes, bytes]] = []
    for index, authority_path in enumerate(_LAOHE_AUTHORITY_PATHS):
        marker = f"__skill_authority_path_{index}__".encode("ascii")
        if marker in data:
            raise ValueError(f"reserved sync marker appears in SKILL.md: {marker!r}")
        if authority_path in data:
            data = data.replace(authority_path, marker)
            protected.append((marker, authority_path))

    data = data.replace(b".claude\\skills", f".{target}\\skills".encode("utf-8"))
    data = data.replace(b".claude/skills", f".{target}/skills".encode("utf-8"))
    for marker, authority_path in protected:
        data = data.replace(marker, authority_path)
    return data


def _is_same_directory(left: pathlib.Path, right: pathlib.Path) -> bool:
    try:
        return left.is_dir() and right.is_dir() and left.samefile(right)
    except OSError:
        return False


def _is_embedded_repository(path: pathlib.Path) -> bool:
    """Detect a populated gitlink/submodule without following or deleting it."""
    git_marker = path / ".git"
    return git_marker.exists() or git_marker.is_symlink()


def _assert_mirror_path(path: pathlib.Path) -> None:
    """Reject redirected destinations and source aliases before mirror mutations."""
    repo = root.resolve()
    mirror = repo / ".agents" / "skills"
    absolute = pathlib.Path(os.path.abspath(path))
    if not absolute.is_relative_to(mirror) or not absolute.resolve().is_relative_to(mirror):
        raise RuntimeError(f"refusing path outside managed mirror root: {path}")
    # Checking every ancestor also catches an in-root alias and a redirected
    # .agents directory; resolving the mirror root alone would trust the redirect.
    for candidate in (absolute, *absolute.parents):
        if candidate == repo:
            break
        try:
            attributes = candidate.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(attributes.st_mode) or (
            getattr(attributes, "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        ):
            raise RuntimeError(f"refusing redirected mirror path: {candidate}")
    sources = [src_root, *(src_root / name for name in SHARED)]
    sources.append(src_root / absolute.relative_to(mirror))
    for source in sources:
        resolved_source = source.resolve()
        if resolved_source.is_relative_to(mirror) or mirror.is_relative_to(resolved_source):
            raise RuntimeError(f"refusing source/mirror alias or overlap: {source}")
    source_file = sources[-1]
    if path.is_file() and source_file.is_file() and path.samefile(source_file):
        raise RuntimeError(f"refusing source-linked mirror file: {path}")


def _validated_mirror_tree(directory: pathlib.Path) -> list[pathlib.Path]:
    """Validate each entry before descending, never traverse a junction/symlink."""
    _assert_mirror_path(directory)
    entries = []
    if directory.is_dir():
        for child in directory.iterdir():
            _assert_mirror_path(child)
            entries.append(child)
            if child.is_dir():
                entries.extend(_validated_mirror_tree(child))
    return entries


def validate_mirror_boundaries(target: str) -> None:
    """Preflight the entire planned mirror before any write or stale pruning."""
    target_root = root / f".{target}" / "skills"
    _assert_mirror_path(target_root)
    for name in SHARED:
        directory = target_root / name
        _assert_mirror_path(directory)
        for relative in ("SKILL.md", *SYNCED_RUNTIME_FILES.get(name, [])):
            _assert_mirror_path(directory / relative)
        # A real embedded repository may retain upstream assets and .git state.
        # Only the explicitly synced paths are writable; it is never pruned.
        if not _is_embedded_repository(directory):
            _validated_mirror_tree(directory)
    for name in STALE_RUNTIME_SKILLS.get(target, set()):
        _validated_mirror_tree(target_root / name)


def _assert_managed_child(path: pathlib.Path, parent: pathlib.Path) -> None:
    _assert_mirror_path(path)
    _assert_mirror_path(parent)
    resolved_path = path.resolve()
    resolved_parent = parent.resolve()
    if resolved_path.parent != resolved_parent:
        raise RuntimeError(f"refusing to modify path outside managed skill root: {resolved_path}")


def _retry_readonly_remove(function, path: str, error: BaseException) -> None:
    """Retry one exact stale-tree entry after clearing its Windows readonly bit."""
    if not isinstance(error, PermissionError):
        raise error
    _assert_mirror_path(pathlib.Path(path))
    os.chmod(path, stat.S_IWRITE)
    _assert_mirror_path(pathlib.Path(path))
    function(path)


def _laohe_remove_stale_tree(path: pathlib.Path) -> None:
    """Remove a prevalidated stale skill, including readonly git pack files."""
    _validated_mirror_tree(path)
    _assert_mirror_path(path)
    shutil.rmtree(path, onexc=_retry_readonly_remove)


def prune_exact_stale_skills(target: str, dry_run: bool) -> None:
    """Remove only named historical entries after validating their exact root."""
    target_root = root / f".{target}" / "skills"
    _assert_mirror_path(target_root)
    # Finish validation before removing even an earlier, otherwise valid entry.
    for name in STALE_RUNTIME_SKILLS.get(target, set()):
        _validated_mirror_tree(target_root / name)
    for name in sorted(STALE_RUNTIME_SKILLS.get(target, set())):
        stale = target_root / name
        if not stale.exists() and not stale.is_symlink():
            continue
        _assert_managed_child(stale, target_root)
        if _is_same_directory(stale, src_root / name):
            raise RuntimeError(f"refusing to prune source-linked skill: {stale}")
        if dry_run:
            print(f"would remove stale: .{target}/skills/{name}")
            continue
        if stale.is_dir() and not stale.is_symlink():
            _laohe_remove_stale_tree(stale)
        else:
            _assert_mirror_path(stale)
            stale.unlink()
        print(f"removed stale     : .{target}/skills/{name}")


def prune_skill_mirror_files(dstdir: pathlib.Path, allowed: set[str], dry_run: bool) -> None:
    """Keep a physical shared-skill mirror equal to its declared runtime allowlist."""
    _assert_mirror_path(dstdir)
    if not dstdir.is_dir():
        return
    if _is_embedded_repository(dstdir):
        print(f"preserve gitlink  : {dstdir.relative_to(root)} (sync files only; no prune)")
        return
    allowed_norm = {pathlib.PurePosixPath(item).as_posix() for item in allowed}
    entries = _validated_mirror_tree(dstdir)
    for candidate in sorted((p for p in entries if p.is_file()), reverse=True):
        rel = candidate.relative_to(dstdir).as_posix()
        if rel in allowed_norm:
            continue
        if dry_run:
            print(f"would remove stale: {candidate.relative_to(root)}")
        else:
            _assert_mirror_path(candidate)
            candidate.unlink()
            print(f"removed stale     : {candidate.relative_to(root)}")
    if not dry_run:
        for directory in sorted((p for p in entries if p.is_dir()), reverse=True):
            _assert_mirror_path(directory)
            try:
                directory.rmdir()
            except OSError:
                pass


def validate_target_inventory(target: str) -> None:
    target_root = root / f".{target}" / "skills"
    if not target_root.is_dir():
        raise RuntimeError(f"target skill root missing: {target_root}")
    actual = {p.name for p in target_root.iterdir() if p.is_dir()}
    extra = sorted(actual - set(SHARED))
    missing = sorted(set(SHARED) - actual)
    if extra or missing:
        raise RuntimeError(f".{target}/skills inventory drift: extra={extra}, missing={missing}")


def load_skill_payloads(target: str) -> dict[str, dict[str, bytes]]:
    """Read and render every required source before any mirror write or pruning."""
    payloads = {}
    for skill in SHARED:
        files = {}
        for relative in ("SKILL.md", *SYNCED_RUNTIME_FILES.get(skill, [])):
            source = src_root / skill / relative
            if not source.is_file():
                raise RuntimeError(f"missing required skill source: {source}")
            data = source.read_bytes()
            files[relative] = _rewrite_skill_paths(data, target) if relative == "SKILL.md" else data
        payloads[skill] = files
    return payloads


def sync_memory(target: str, force: bool, dry_run: bool) -> None:
    """Bidirectionally sync Claude project memory <-> .<target>/memory."""
    print("")
    print(f"== memory sync ({target}) ==")
    # Locate Claude's project memory dir by matching the repo leaf folder name.
    leaf = root.name
    proj_root = pathlib.Path.home() / ".claude" / "projects"
    claude_mem = None
    if proj_root.is_dir():
        for d in proj_root.iterdir():
            if d.is_dir() and d.name.endswith(leaf):
                cand = d / "memory"
                if cand.is_dir():
                    claude_mem = cand
                    break
    dst_mem = root / f".{target}" / "memory"
    if claude_mem is None:
        print(f"skip memory: no Claude project memory dir matched '*{leaf}' under {proj_root}")
        return
    if not dst_mem.is_dir():
        print(f"skip memory: target memory dir not found: {dst_mem} (create it first)")
        return

    claude_files = {p.name: p for p in claude_mem.glob("*.md") if p.is_file()}
    dst_files    = {p.name: p for p in dst_mem.glob("*.md")    if p.is_file()}
    all_names = sorted(set(claude_files) | set(dst_files))

    n_ct = n_tc = n_skip = n_conf = n_auto = 0
    for name in all_names:
        c = claude_files.get(name)
        d = dst_files.get(name)
        if c and not d:                          # only in Claude -> target
            if dry_run:
                print(f"would (C->T) : {name}"); n_ct += 1; continue
            shutil.copy2(c, dst_mem / name)
            print(f"+ C->T        : {name}"); n_ct += 1
        elif d and not c:                        # only in target -> Claude
            if dry_run:
                print(f"would (T->C) : {name}"); n_tc += 1; continue
            shutil.copy2(d, claude_mem / name)
            print(f"+ T->C        : {name}"); n_tc += 1
        else:                                    # both sides
            if _md5(c) == _md5(d):
                n_skip += 1
            elif force:                          # auto-resolve by mtime (tie -> Claude)
                c_mt = c.stat().st_mtime
                d_mt = d.stat().st_mtime
                if c_mt >= d_mt:
                    src, spath, dpath = "C", c, dst_mem / name
                else:
                    src, spath, dpath = "T", d, claude_mem / name
                if dry_run:
                    print(f"would resolve ({src} wins, newer mtime): {name}"); n_auto += 1; continue
                shutil.copy2(spath, dpath)
                print(f"* resolve     : {name}  ({src} wins)"); n_auto += 1
            else:                                # conflict, report only
                import datetime as _dt
                ct = _dt.datetime.fromtimestamp(c.stat().st_mtime).strftime("%Y-%m-%dT%H:%M:%S")
                dt = _dt.datetime.fromtimestamp(d.stat().st_mtime).strftime("%Y-%m-%dT%H:%M:%S")
                print(f"! conflict    : {name}  (C mtime={ct}, T mtime={dt})"); n_conf += 1

    print(f"memory summary: C->T={n_ct}  T->C={n_tc}  identical={n_skip}  "
          f"auto-resolved={n_auto}  conflict={n_conf}  "
          f"(use --memory-force to auto-resolve by mtime)")


def main() -> None:
    ap = argparse.ArgumentParser(description="Mirror shared Android skills to .agents + optional memory sync.")
    ap.add_argument("targets", nargs="*", default=None,
                    choices=VALID_TARGETS, help="one or more of: " + " ".join(VALID_TARGETS))
    ap.add_argument("--memory", action="store_true",
                    help="also bidirectionally sync Claude project memory <-> .<target>/memory")
    ap.add_argument("--memory-force", action="store_true",
                    help="auto-resolve memory conflicts by newer mtime (tie -> Claude)")
    ap.add_argument("--dry-run", action="store_true", help="report only, no writes")
    args = ap.parse_args()

    validate_discovery_topology()
    requested_targets = args.targets or DEFAULT_TARGETS
    seen_targets = set()
    for requested in requested_targets:
        t = effective_target(requested)
        if t in seen_targets:
            print(f"skip duplicate target: {requested} -> {t}")
        else:
            seen_targets.add(t)
            validate_mirror_boundaries(t)
            payloads = load_skill_payloads(t)
            prune_exact_stale_skills(t, args.dry_run)
            for s in SHARED:
                dstdir = root / f".{t}" / "skills" / s
                if not dstdir.is_dir() and not args.dry_run:
                    _assert_mirror_path(dstdir)
                    dstdir.mkdir(parents=True, exist_ok=True)
                elif not dstdir.is_dir():
                    print(f"would create      : .{t}/skills/{s}")
                if args.dry_run:
                    print(f"would sync        : .{t}/skills/{s}/SKILL.md")
                else:
                    data = payloads[s]["SKILL.md"]
                    skill_dst = dstdir / "SKILL.md"
                    _assert_mirror_path(skill_dst)
                    if skill_dst.is_file() and skill_dst.read_bytes() == data:
                        status = "unchanged"
                    else:
                        _laohe_atomic_write(skill_dst, data)
                        status = "synced"
                    bom = data[:3] == b"\xef\xbb\xbf"
                    print(f"{status:9} -> .{t}/skills : {s}  (bom={bom})")
                for rel_path in SYNCED_RUNTIME_FILES.get(s, []):
                    resource_dst = dstdir / rel_path
                    _assert_mirror_path(resource_dst)
                    resource_data = payloads[s][rel_path]
                    if args.dry_run:
                        status = "would sync"
                    elif resource_dst.is_file() and resource_dst.read_bytes() == resource_data:
                        status = "unchanged"
                    else:
                        _laohe_atomic_write(resource_dst, resource_data)
                        status = "synced"
                    print(f"{status:18}: .{t}/skills/{s}/{rel_path}")
                prune_skill_mirror_files(
                    dstdir,
                    {"SKILL.md", *SYNCED_RUNTIME_FILES.get(s, [])},
                    args.dry_run,
                )
            if not args.dry_run:
                validate_target_inventory(t)
        if args.memory:
            # Keep the historical per-runtime memory destination even though its
            # skill target is now the shared .agents mirror.
            sync_memory(requested, args.memory_force, args.dry_run)
    validate_discovery_topology()
    print("done.")


if __name__ == "__main__":
    main()
