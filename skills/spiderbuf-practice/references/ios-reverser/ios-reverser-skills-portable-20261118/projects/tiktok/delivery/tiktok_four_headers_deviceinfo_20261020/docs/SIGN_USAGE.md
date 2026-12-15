# SIGN_USAGE — 四神纯算 API 详细说明

本文是 `scripts/` 的接入级文档：输入契约、算法要点、API 参考、示例、异常与边界。
所有内容离线可用，不需要设备/网络（`--send` 示例除外）。

---

## 1. 总览

```
device_info.json ─┐
URL(含 query) ────┼─→ build_token() ─→ X-Argus(280 chars)
khronos(epoch) ───┘
URL/body ───────────→ x_gorgon()   ─→ X-Gorgon(52 hex / 26B)
khronos + r4(随机) ─→ x_ladon()    ─→ X-Ladon(48 chars)
khronos ───────────→ str(khronos) ─→ X-Khronos
```

- 四头互相独立，但**必须用同一个 khronos**、同一个 URL/body；
- X-Argus 的帧里包含 `2×khronos`、`SM3(query)[:6]`、`SM3(body)[:6]`（body 为空时按 16 个 0x00 计算）；
- 服务端会校验四头（缺任一个或写坏都会 `200/0B`）。

---

## 2. 输入契约

### 2.1 device_info（dict）

```json
{
  "aid": "1233",
  "version_code": "43.8.0",
  "app_version": "43.8.0",
  "device_type": "iPhone10,3",
  "channel": "App Store",
  "device_id": "7691985049130747413",
  "iid": "7691986522459031316",
  "openudid": "…",
  "cdid": "…",
  "idfv": "…",
  "os_version": "16.7.15",
  "…": "其余字段原样保留即可"
}
```

| 字段 | 是否参与签名 | 说明 |
|---|---|---|
| `aid` | ✅ 帧 f4 | 必须与 URL query 的 aid 一致 |
| `version_code` / `app_version` | ✅ 帧 f7 | 43.8.0 |
| `device_type` | ✅ 帧 f23 机型子消息 | 已知映射：iPhone10,3→D22AP、iPhone9,1→D111AP；未知会回退 D22AP（服务端实测不以此为拒绝条件） |
| `channel` | ✅ 帧 f23 | 默认 App Store |
| `device_id` / `iid` | ❌ 不进签名内部 | 但**必须出现在请求 URL query 中**（与真实 App 一致） |
| 其它字段 | ❌ | 由接入方决定是否放入 query |

> 注意：URL query 由接入方拼接；本包不自动把 device_info 拼进 URL。

### 2.2 URL / params

- 传**完整 URL**；签名使用 `?` 后的原样 query；
- query 与发送时逐字节一致（不要重排/重编码）；
- POST 的 body 传原始 bytes，GET 传 `b""`。

### 2.3 khronos

- `int(time.time())`；四个头共用；服务端对时间窗口有校验，建议请求前即时生成。

---

## 3. API 参考

### 3.1 `tk_argus_deviceinfo_pure.build_token(device_info, url, khronos, counter=972, rand2=None, rand3=None, Y=None, f3=None, f31=None, body=b"")`

返回 `(x_argus_token: str, meta: dict)`。

- `counter`：帧内会话计数，**服务端不校验**（本包默认 972；可任意）；
- `rand2/rand3/Y/f3/f31`：内部随机即可，一般不要传；
- `body`：原始请求体字节（GET 传 `b""`）；
- `meta`：`{'frame': bytes(182), 'rand2': int, 'rand3': int, 'Y': bytes, 'kh': int, 'meta': {...}, 'counter': int}`。

示例：

```python
from tk_argus_deviceinfo_pure import build_token
tok, meta = build_token(device_info, url, kh, body=b"")
```

### 3.2 `tk_argus_deviceinfo_pure.build_frame(device_info, url, khronos, counter=972, f3=None, f31=None, body=b"")`

只生成 182B 帧（调试用）。帧字段可用 `_parse_frame_fields(frame)` 解析：

```python
import tk_argus_deviceinfo_pure as P
frame = P.build_frame(device_info, url, kh)
print(len(frame), frame.hex()[:40])
```

### 3.3 `tk_sign_pure.x_gorgon(query, body=b"", khronos=None, nonce=None, pad=b"\x00\x00", ver4=VER4_SAMPLES)`

- `query`：`?` 后的 query（传完整 URL 也可，内部会切）；
- `body`：原始 body（GET 为空）；
- `nonce`：2B，默认随机（每次不同，正常）；
- `pad`：默认 `b"\x00\x00"`；
- `ver4`：`VER4_DEVICE`(21030205) 或 `VER4_SAMPLES`(21090304)。

```python
from tk_sign_pure import x_gorgon, VER4_DEVICE
g = x_gorgon(query, body=b"", khronos=kh, ver4=VER4_DEVICE)
```

### 3.4 `tk_ladon_pure_final.x_ladon(r4_raw: bytes, khronos: int)`

- `r4_raw`：4B 随机（每次请求自选）；
- 输出 48 字符（36B 载荷的 base64：`LE(r4) || h32`）。

```python
import os
from tk_ladon_pure_final import x_ladon
l = x_ladon(os.urandom(4), kh)
```

### 3.5 X-Khronos

```python
"X-Khronos": str(kh)
```

---

## 4. 完整封装示例（推荐直接复制）

```python
import json, os, time, sys
sys.path.insert(0, "scripts")

from tk_argus_deviceinfo_pure import build_token
from tk_sign_pure import x_gorgon, VER4_DEVICE
from tk_ladon_pure_final import x_ladon

def four_headers(device_info, url, body=b"", ver4=VER4_DEVICE):
    kh = int(time.time())
    token, meta = build_token(device_info, url, kh, body=body)
    query = url.split("?", 1)[1]
    return {
        "X-Khronos": str(kh),
        "X-Gorgon": x_gorgon(query, body, kh, ver4=ver4),
        "X-Ladon": x_ladon(os.urandom(4), kh),
        "X-Argus": token,
    }, kh

# 用法
device_info = json.load(open("samples/device_info_iphone_x.json", encoding="utf-8"))
url = "https://api22-normal-c-alisg.tiktokv.com/aweme/v1/user/follower/list/?<query>"
headers, kh = four_headers(device_info, url)
```

发送时（以 requests 为例）：

```python
import requests
h = {"User-Agent": "TikTok 43.8.0 rv:438034 (iPhone; iOS 16.7.15 en) Cronet",
     "Cookie": "<你的 Cookie>"}
h.update(headers)
r = requests.get(url, headers=h, proxies={"http": "http://127.0.0.1:7892",
                                          "https": "http://127.0.0.1:7892"}, timeout=25)
print(r.status_code, len(r.content))
```

---

## 5. 算法要点（便于排查）

| 头 | 公式（摘要） |
|---|---|
| X-Khronos | `epoch 秒` |
| X-Gorgon | `PT20 = MD5(query)[:4] ‖ MD5(body)[:4] ‖ 00000000 ‖ VER4 ‖ BE32(kh)`；`frame = "8404"‖CE0[7]‖CE0[3]‖CE0[1]‖CE0[6]‖CT20`；CE0=`[05,pad_lo,50,nonce_lo,47,1e,pad_hi,nonce_hi]` |
| X-Ladon | `M=MD5(LE(r4)‖"1233")`；`key=M[:8].hex()`，`seed=M[8:].hex()`；`KS32=[U(seed),U²(seed)]`；`PLAIN32=ascii(kh)‖"-466012054-1233"‖0x07*7`；`h32=PLAIN32⊕KS32`；`token=b64(LE(r4)‖h32)` |
| X-Argus | 182B 帧（见下表）→ `r3(9B)+s2(190B)+X(9B)+Y(9B)` → AES-CBC(K,IV) → `b64(head2‖payload)`（280 chars） |

X-Argus 帧关键字段（lane-B / 182B）：

| 字段 | 值/来源 |
|---|---|
| f1/f2 | 常量 1077940818 / 2 |
| f3 / f31 | 每次随机 u32（5B varint，最高位 0x10000000） |
| f4 | query 的 aid（'1233'） |
| f6 | '466012054' |
| f7 | App 版本 '43.8.0' |
| f8 | 'v05.02.03-ov-iOS' |
| f9/f10/f11 | 常量 168035906 / 8B 常量 / 1 |
| f12/f17 | 2×khronos |
| f13 | `0x06 ‖ SM3(body or 16×0x00)[:6]` |
| f14 | `0x06 ‖ SM3(query)[:6]` |
| f15 | counter、2、44、常量子消息 |
| f20/f21 | 'none' / 846 |
| f23 | 机型子消息（机型码 / 机型数 / 'App Store' / 常量） |
| f25/f28/f29/f30/f33 | 2 / 1206 / 4 / 8 / 4 |

---

## 6. 常见错误与处理

| 现象 | 原因 | 处理 |
|---|---|---|
| `200/0B`（空响应） | ① 同一 URL 连续两发触发软限；② URL/body 与签名时不一致；③ 缺头/头错 | 单发、间隔≥5s；核对 URL/body；确认四头齐全 |
| `429 ratelimit triggered` | 端点级限流 | 换时间窗口/降低频率 |
| `X-Argus` 长度不是 280 | device_info/URL 异常或版本不符 | 核对 aid/版本，使用 43.8.0 环境 |
| 服务端业务错误码 | 业务参数/Cookie/账号问题 | 与签名无关，按业务排查 |
| `ModuleNotFoundError: Crypto` | 未安装 pycryptodome | `pip install -r requirements.txt` |

---

## 7. 性能与线程安全

- 单次生成约 1~3 ms（纯 Python）；可多线程调用（无全局可变状态，随机源用 `os.urandom`）；
- 每次请求生成一次即可；**不要缓存/复用** X-Gorgon/X-Argus；
- 如需高并发，建议每请求独立调用，注意服务端软限。

---

## 8. 版本与维护

- 本包对应 TikTok 43.8.0 / 438034；升级 App 后需重新标定常量（f1/f6/f8/f9/f13/f10/f21/f23 等）；
- 任何对外发布前请运行 `python verify_all.py`，保持 5/5 PASS。
