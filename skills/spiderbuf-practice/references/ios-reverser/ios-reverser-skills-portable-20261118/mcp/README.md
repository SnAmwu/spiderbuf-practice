# MCP servers in this bundle

| Server | Role | Default path |
|---|---|---|
| `ios-device` | Daily device work: SSH/usbmux, apps/files, bounded diagnostics, owned Frida worker on 27045 | USB + relay 27045 |
| `frida-mcp` | Generic Frida MCP compatibility | USB 27042 |
| `ida-pro-mcp` | Deep Mach-O/arm64 static work through IDA Pro | IDA plugin + local RPC |

`setup.ps1` installs the Python dependencies from `wheels/`, generates the SSH
key, and writes the absolute paths into `.mcp.json` plus the client mirrors
(`.cursor`, `.agents`, `.kimi-code`, `.zcode`, `.codex`).

`ida-pro-mcp` is installed with `--no-deps`; the `idapro` package comes from
the receiver's IDA installation. Install the IDA-side plugin with
`setup.ps1 -InstallIdaPlugin` after IDA is available.
