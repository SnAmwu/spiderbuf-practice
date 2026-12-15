# ios-device MCP (16 tools)

Self-contained iOS device MCP used by this bundle. It talks to usbmux over
SSH, runs Frida through the local relay, and never starts a business App by
itself.

## Entry

```powershell
.venv\Scripts\python.exe mcp\ios-device-mcp\server.py
```

`setup.ps1` writes the absolute path into `.mcp.json` and the client mirrors.

## Environment

| Variable | Meaning |
|---|---|
| `IOS_DEVICE_UDID` | Comma-separated candidate list; the first online match wins. Leave empty to auto-detect a single online device. |
| `IOS_APT_PROXY` | Optional HTTP(S) proxy for `ios_apt_*`. |
| `FRIDA_REMOTE` | Host relay endpoint, default `127.0.0.1:27045`. |
| `FRIDA_DEVICE_PORT` | Device-side Frida port, default `27045`. |
| `FRIDA_RELAY_TIMEOUT` | Relay startup window, default 20 seconds. |
| `FRIDA_CONNECT_TIMEOUT` | Frida handshake window, default 20 seconds. |

## SSH key

The server reads `frida-mod/keys/id_ios` (and `id_ios.pub`). The bundle ships
only a placeholder README; `setup.ps1` generates a fresh Ed25519 key. Authorize
the public key on the device with `ios_setup_auth` (mobile + sudo) or manually.

## Boundaries

- Public tools: 16. `ios_diagnostics` real-time actions are bounded to 1-15
  seconds and PCAP to 1-100 packets; existing files are never overwritten.
- Keep `frida_worker.py` next to `server.py`: the owned worker entry is
  `mcp/ios-device-mcp/frida_worker.py`.
- The device-side Frida server/agent is not shipped. The receiver must build,
  sign, deploy, and verify it; see `frida-mod/README.md` and
  `OPTIONAL_BINARIES.md`.
- 27045 is the anti-detection entry. Do not use `get_usb_device()` or
  `--set-default` to take over 27042.
