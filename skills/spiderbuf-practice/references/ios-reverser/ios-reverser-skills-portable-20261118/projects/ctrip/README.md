# 携程旅行 iOS（ctrip.com）

首页下拉接口已可 **纯 Python 离线 e2e**（不依赖设备）。详情见 [`docs/FINAL_STATUS.md`](docs/FINAL_STATUS.md)。

## 离线 e2e（交付入口）

```powershell
.\.venv\Scripts\python.exe projects\ctrip\scripts\e2e_pulldown.py --fresh --live-sign
```

- 接口：`POST .../soa2/13012/gethomepagepulldowndata`
- 签名：`scripts/ctrip_sign.py`（`x-payload-source` 结构 + body MD5；digest VM 见文档）
- 成功：`ResponseStatus.Ack=Success` + `data`

## 抓包（真机，可选）

Frida hook 系统 `libboringssl`（魔改 `:27045` / `frida_conn.py`）。

```powershell
.\.venv\Scripts\python.exe projects\ctrip\scripts\capture.py 70
.\.venv\Scripts\python.exe projects\ctrip\scripts\parse_h2.py
```

设备 UDID `RETIRED_DEVICE_UDID…`；同机 Pixel 勿用 `get_usb_device`。
