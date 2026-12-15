# Optional binaries not shipped in this zip

The portable bundle intentionally excludes multi-GB artifacts and anything
device-specific. Copy only the rows you actually need from the source machine
(`F:\ProBlemObjectSet\ios_reverser_opus` by default).

| Artifact | Source path | Approx. size | Why it is not shipped |
|---|---|---|---|
| Patched thin device server | `frida-mod/frida-server.src.thin.patched` | 7.9 MB | Device-specific signature/name; rebuild or verify on the receiver |
| Patched Frida agent | `frida-mod/frida-agent.dylib.patched` | 17.9 MB | Same; must match host Frida 17.15.3 |
| Full-source device server | `frida-mod/frida-server.src.patched` | 16.0 MB | Build artifact |
| Signed device server | `frida-mod/frida-server.signed` | 7.6 MB | Build artifact |
| Deployed device snapshot | `frida-mod/device-current/` | 51.3 MB | Duplicate of deployed files |
| Pulled device files | `frida-mod/_pull/` | 22.4 MB | Device-specific captures |
| Frida build tree | `frida-mod/frida-build/` | 408.4 MB | Rebuildable source/build tree |
| Original/backup binaries | `frida-mod/*.orig*`, `*.bak-*`, `frida-server.arm64` | 200+ MB | Rollback backups |
| LLDB for Windows | `tools/lldb-win/` | 3,664.5 MB | Not needed for MCP/skills |
| FFmpeg | `tools/ffmpeg/` | 412.7 MB | Media tooling |
| Cloudflared | `tools/cloudflared/` (two copies) | 104.7 MB | Tunnel tooling |
| Modded Frida level 2 | `tools/ios-frida-modded-level2/` | 51.4 MB | Build artifact |
| rcodesign | `tools/rcodesign/` | 22.3 MB | Signing helper |
| Third-party installers | `downloads/` | 516.1 MB | Re-downloadable |
| Business artifacts | `projects/*/ipa`, `binary_analysis`, `capture`, `artifacts` | ~101 GB | Not redistributable |
| SSH private key | `frida-mod/keys/id_ios` | 0.4 KB | Never ship; setup generates a new key |

Copy example (PowerShell, run on the source machine):

```powershell
$src = 'F:\ProBlemObjectSet\ios_reverser_opus'
$dst = 'C:\ios-rev\ios-reverser-skills-portable-20261118'
Copy-Item "$src\frida-mod\frida-server.src.thin.patched" "$dst\frida-mod\" -Force
Copy-Item "$src\frida-mod\frida-agent.dylib.patched" "$dst\frida-mod\" -Force
```

Do **not** copy `frida-mod/keys/id_ios` or `.mcp.json` from the source machine:
they contain the old device identity and paths. Re-run `setup.ps1` on the
receiver instead.
