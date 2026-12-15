# ios-capture — iOS 专用 mitm + 匿名上游

与安卓工程 **完全隔离**：

| | 安卓 (TikTok 等) | 本仓库 iOS |
|---|---|---|
| mitm 端口 | `8888`（勿动） | **`8889`** |
| 设备 | Pixel 等 | 仅 UDID `RETIRED_DEVICE_UDID…`（iPhone 7 Plus） |
| frida | 安卓工程 | 本仓库 `.venv` + `frida.get_device(UDID)` |
| 匿名上游 | `127.0.0.1:7892`（可共用出口） | 同左（只读共用 Clash，不抢 8888） |

链路：`iPhone Wi‑Fi → 主机 192.168.1.5:8889 (mitm) → 127.0.0.1:7892 (匿名代理) → 目标站`

## 一键启停

```powershell
# 启：开 mitm(8889) + 写设备代理
.\projects\ios-capture\scripts\start_ios_mitm.ps1

# 停：关 mitm + 清设备代理
.\projects\ios-capture\scripts\stop_ios_mitm.ps1
```

落盘：`capture/ios_mitm.jsonl`、`capture/ios_mitm.mitm`
