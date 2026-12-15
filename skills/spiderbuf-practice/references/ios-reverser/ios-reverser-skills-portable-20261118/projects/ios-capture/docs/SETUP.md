# iOS mitm + 匿名代理（与安卓隔离）

## 隔离铁律

| 资源 | 安卓工程 | 本仓库 iOS |
|------|----------|------------|
| mitm 端口 | **8888**（勿杀勿复用） | **8889** |
| frida 选设备 | Pixel | 仅 UDID `RETIRED_DEVICE_UDID` |
| 工程路径 | `APPCodeObjectdemo1/...` | `ios_reverser_opus/projects/ios-capture/` |
| 匿名上游 | `127.0.0.1:7892` | **共用出口即可**，不抢端口 |

## 当前已生效

- 主机：`mitmdump :8889` → `upstream:http://127.0.0.1:7892`
- 设备 Wi‑Fi 系统代理：`192.168.1.5:8889`（scutil 已确认）
- 落盘：`capture/ios_mitm.jsonl` / `ios_mitm.mitm`

## CA 信任（HTTPS 必需，需手机点一次）

**坑**：`mobileconfig` 里的证书必须是 **DER**。若误把 PEM 文本塞进 `<data>`，iOS 会报「描述文件错误」。本仓库 `artifacts/mitmproxy-ca.mobileconfig` 已按 DER 生成。

1. Safari 打开：`http://192.168.1.5:8890/mitmproxy-ca.mobileconfig`（或 `http://mitm.it`）
2. **设置 → 已下载描述文件 → 安装**
3. **设置 → 通用 → 关于本机 → 证书信任设置** → 打开 **mitmproxy**

勿直接装旧的 PEM 版描述文件。

有 pinning 的 App 另用 frida SSL unpin（见 `ios-dynamic`），与本代理配置正交。

## 启停

```powershell
.\projects\ios-capture\scripts\start_ios_mitm.ps1
.\projects\ios-capture\scripts\stop_ios_mitm.ps1   # 不杀 :8888
```

推代理 plist 用 `ios-device` MCP 的 `ios_push` → `/var/preferences/SystemConfiguration/preferences.plist`，然后 `killall -HUP configd`（勿 `killall configd` 硬杀，会短暂断网）。
