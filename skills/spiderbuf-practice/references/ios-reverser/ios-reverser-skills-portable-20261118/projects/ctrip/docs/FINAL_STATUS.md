# 携程首页下拉接口 — 交付状态

## 目标接口

```
POST https://m.ctrip.com/restapi/soa2/13012/gethomepagepulldowndata
  ?__gw_os=IOS&__gw_platform=APP&__gw_appid=99999999&__gw_ver=894.002
```

触发：App 首页下拉刷新（冷启动也会打）。

## e2e（不依赖设备）

```powershell
# 黄金重放
.\.venv\Scripts\python.exe projects\ctrip\scripts\e2e_pulldown.py

# 纯 Python 现算 XPS + 刷新时间戳
.\.venv\Scripts\python.exe projects\ctrip\scripts\e2e_pulldown.py --fresh --live-sign

# 该接口软校验：可不带 XPS
.\.venv\Scripts\python.exe projects\ctrip\scripts\e2e_pulldown.py --fresh --omit-xps
```

成功判定：HTTP 200 且 `ResponseStatus.Ack == Success` 且有 `data`。  
产物：`artifacts/e2e_pulldown_result.json`。

## 签名字段分诊

| 字段 | 归类 | 说明 |
|---|---|---|
| `x-payload-source` | ① 客户端纯算 | `-[CTV2HTTPClient signByBetaNew:]`；75 hex |
| `cid` / `x-ctx-ubt-vid` | ② 指纹/本地 ID | 一次性从设备采，可固化进模板 |
| `head.sauth/ctok/auth` | ③ 登录透传 | 未登录为空即可 |
| `x-ctx-transactionId` | ① 客户端 UUID | 每次可新生成 |
| body.`adDeviceInfo` | ② 设备指纹 JSON | 可固化；`utcOffset` 建议刷新 |

### `x-payload-source` 结构

```
[0:32]  session_prefix  会话内固定
[32:36] counter_le16    小端计数
[36:43] magic           恒定 5B6A04D
[43:75] digest16        MD5(body) 后再经 App 内 CFF/VM（~0x890728）变换
```

实现：`scripts/ctrip_sign.py`（结构组装 + body MD5 + 可复现占位 digest）。  
真机 digest：`CC_MD5(body)` 后进入 App 内 CFF/VM（`@0x100890728` / dispatcher `0x890848`），尚未字节级还原。  
**首页 pulldown 接口探针：软校验**（空/错 XPS 仍 `Ack=Success`，见 `artifacts/xps_bind_probe.json`）——因此离线 e2e 已稳定成功。

真机 oracle（可选，非交付依赖）：`hooks/agent/sign_rpc_only.js`（需 `frida-compile` 后注入）。

## 入口与产物

| 路径 | 说明 |
|---|---|
| `scripts/e2e_pulldown.py` | 离线 e2e（`--fresh --live-sign`） |
| `scripts/ctrip_sign.py` | 纯 Python XPS |
| `artifacts/golden_pulldown_full.json` | 黄金请求 |
| `artifacts/e2e_pulldown_result.json` | 最近一次 e2e |
| `artifacts/xps_bind_probe.json` | XPS 软校验分诊证据 |
| `artifacts/xps_structure.json` | XPS 结构分诊 |
| `ipa/CTRIP_WIRELESS` | 主机侧二进制（仅 4KB FairPlay 页加密） |

## 后续（若需与真机 XPS 字节级一致）

1. 还原 `@0x100890728` CFF/VM（已确认在 MD5→setHeader 间隙高频执行）  
2. unicorn 离线跑 MD5→digest  
3. 替换 `vm_digest_placeholder`
