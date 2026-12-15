# Maintenance and runtime helpers

Runtime modules required by `ios-device`:

- `ios_frida_runtime.py` - dispatcher for owned workers.
- `ios_native_worker.py` - worker lifecycle and typed records.
- `ios_hook_lifecycle.py` - hook registry and error model.
- `ios_binary_receiver.py` - bounded binary message receiver.

Maintenance scripts (require the full project layout and `.claude/skills`):

- `check-ios-skills-mcp.py` - static checker for skills, links, MCP mirrors.
- `test_check_ios_skills_mcp.py` - checker mutation tests.
- `write-cursor-signature-rule.py` - regenerate the protocol Cursor rule.
- `sync-claude-to-cursor.ps1` / `sync-claude-to-zcode.ps1` - client mirrors.
- `sync-global-role-rules.py` - global role mirror (source machine only).

The runtime helpers are imported as `tools.*`, so run MCP servers from the
bundle root (the server already inserts the root into `sys.path`).
