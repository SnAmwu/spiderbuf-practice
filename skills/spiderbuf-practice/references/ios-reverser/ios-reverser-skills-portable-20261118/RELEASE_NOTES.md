# Release notes - 2026-11-18 portable bundle

## What changed since the 2026-09-06 bundle

- Skills updated with the new device-profile and risk-control lineage:
  - `ios-device-profile-taxonomy.md`: D1-D9 domains, five field properties,
    S0-S9 registration snapshots, 12+1 consistency checks, population rules,
    identity constellation, server-side device-record merge/split, freshness.
  - `ios-risk-control-lineage.md`: R0-R5 layers, seven signal families,
    dispositions and error-code oracles, trust state machine, vendor map,
    warm-up, experiment library, red lines.
  - `ios-protocol-signature/SKILL.md`, `ios-device-enrollment.md`,
    `ios-risk-transport.md`, the audit template, `ios-recon`, `ios-dynamic`,
    `CLAUDE.md` and `AGENTS.md` were updated to route to them.
- Memory expanded from the 21-file direct dependency set to all 191 files.
- `ios-device` MCP updated to the current 16-tool version, including the owned
  Frida worker (`frida_worker.py`), `ios_frida_runtime`, `ios_native_worker`,
  `ios_hook_lifecycle`, and `ios_binary_receiver`.
- MCP sources refreshed: `frida-mcp 0.1.1`, `ida-pro-mcp 2.0.0`.
- Dependency installation is now fully offline: 145 wheels for
  cp313/win_amd64, plus `frida-tools`/`hexdump` sdists and build tools.
- The bundle ships a signed Python 3.13.5 installer under `runtime/`.
- Source-machine device identifiers, device serials, and the LAN proxy were
  replaced with placeholders. No private key is included.
- Added offline `verify_bundle.py` and `MANIFEST.sha256`, plus
  `tools/sync-skills.ps1` for refreshing client skill snapshots.
- `projects/` includes the 899 text files needed to keep Skill links alive
  (READMEs, `docs/**/*.md`, and three non-doc files), not the 101 GB of
  IPAs/IDBs/captures.

## Verification performed before packaging

- `verify_bundle.py` structure and import checks.
- Offline install tested in a clean Python 3.13 venv.
- `ios-device` import produced 16 `ios_*` tools.
- `ida-pro-mcp` editable install and server import tested without `idapro`.
- JSON/TOML/PS1 syntax checks and UTF-8 (no BOM) checks.
- `MANIFEST.sha256` generated over the final tree.

## Known limits

- Device-side Frida 27045 binaries are not included; see
  `OPTIONAL_BINARIES.md`.
- IDA Pro and the `idapro` package are not included.
- `projects/` is a text subset; binary artifacts must be copied separately.
- The bundle is a snapshot; editing `.claude/skills` requires
  `tools/sync-skills.ps1` to refresh the client copies.
