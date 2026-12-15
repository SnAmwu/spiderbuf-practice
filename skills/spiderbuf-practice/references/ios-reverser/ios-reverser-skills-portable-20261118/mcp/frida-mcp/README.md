# frida-mcp (compatibility entry)

Source snapshot of `frida-mcp` 0.1.1. The offline wheel cache also installs the
`frida-mcp.exe` console script, which is what `.mcp.json` uses.

- Default transport: USB device, standard port 27042.
- This is not the daily anti-detection path. Use `ios-device` / `ios_frida`
  with the 27045 core-server relay instead.
- Fallback entry: `.venv\Scripts\python.exe mcp\frida-mcp\server.py`.
- Dependencies: `frida`, `mcp` (installed by `requirements.txt`).
