# Blued `com.danlan.xiaolan` — iOS 逆向子项目

> Blued 极速版 7.48.8，TrollStore 装到 iPhone 7 Plus / iOS 15.8.8 / Dopamine rootless。
> 入口：冷启动 spawn + 魔改 frida `systemagentd@27045` 抓设备注册。

## 网络栈（装包静态）

| 模块 | 含义 |
|---|---|
| 系统 `libboringssl.dylib` | NSURLSession / CFNetwork TLS |
| `OpenSSL.framework` | App 自带 OpenSSL（独立 TLS） |
| `Tquic.framework` | 腾讯 TQUIC / HTTP3（UDP） |
| `Flutter.framework` | Flutter 页；可能静态链 BoringSSL |

## 入口

```bash
.venv\Scripts\python.exe projects\blued\scripts\capture.py 90
.venv\Scripts\python.exe projects\blued\scripts\parse_flows.py
```

- `hooks/ssl_capture.js`：系统+自带 SSL、TQUIC 明文、TCP connect、UDP sendto、DNS
- `scripts/capture.py`：spawn `com.danlan.xiaolan`，只连 27045
- `capture/`：jsonl；`artifacts/`：还原 flows
- 冷启动结论见 `docs/coldstart_register.md`：注册 = `POST argo.blued.cn/passport/device`（系统 boringssl / h2，body 字段 `_`）
- `_` 明文与封装见 `docs/underscore.md`；hook：`scripts/capture_encrypt.py` / `scripts/capture_peel.py`
- 设备注册画像 + 动态参数谱系：`docs/register_portrait.md`
- IUNI 明文对拍：`scripts/verify_iuni.py` → `artifacts/iuni_plain.json`
- 闭合 hook：`scripts/capture_grind.py`（27045）
- 纯协议设备链：`scripts/register_offline.py --step first|reuse|token`（默认 dry-run；`--send` 每进程 1 次）。见 `docs/register_portrait.md` §6
