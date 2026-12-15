# TikTok 43.8.0（iOS）四神纯算交付包 — device_info 版

> 版本：v1.0（2026-10-20）｜目标构建：TikTok iOS 43.8.0 / build 438034 / aid=1233
> 能力：**只给 `device_info` + URL/params + khronos，本地纯算生成 X-Khronos / X-Gorgon / X-Ladon / X-Argus 四个请求头**
> 不依赖：设备、越狱、Frida、抓包材料、frame/head8/tail/state/key16 等会话中间态。

---

## 1. 能力与边界（先看）

| 项 | 说明 |
|---|---|
| 支持版本 | TikTok iOS 43.8.0 / 438034（aid=1233） |
| 支持族 | lane-B（X-Argus 280 字符 token，帧 182B；GET/POST 通用） |
| 输入 | `device_info`（JSON）+ 请求 URL（含 query）+ khronos（epoch 秒）；POST 另传 body 原始字节 |
| 输出 | 4 个 header：`X-Khronos` / `X-Gorgon` / `X-Ladon` / `X-Argus` |
| 随机性 | X-Gorgon nonce、X-Ladon r4、X-Argus f3/f31/rand2/rand3/Y 每次随机；服务端已接受 |
| 不依赖 | 设备身份材料、设备会话、App 运行、网络（生成阶段完全离线） |
| 已验证 | 离线逐字节（Gorgon 8/8 oracle + 需求样本 2/2；Ladon 24/24 + 需求样本 2/2；Argus 帧 24/24）；在线（见 docs/VERIFICATION.md） |
| 未覆盖 | 长族（482 字符 token）与其它 App 版本；POST 写接口的**线上**验收（body 分支已离线逐字节验证） |

> 重要：本包只负责"生成签名头"。业务请求（URL/params/Cookie/User-Agent/代理/TLS 指纹）由接入方按自己的链路负责。

---

## 2. 目录结构

```
tiktok_four_headers_deviceinfo_20261020/
├── README.md                       # 本文件：快速开始与使用说明
├── requirements.txt                # Python 依赖（requests / pycryptodome）
├── verify_all.py                   # 一键离线验收（5 项，无需设备/网络）
├── verify_all_output.txt           # 验收输出（生成后附带）
├── checksums.sha256                # 全部文件校验和
├── scripts/                        # 四神纯算实现（可直接 import）
│   ├── tk_argus_deviceinfo_pure.py # ★ 入口：device_info → X-Argus 帧/token
│   ├── tk_sign_pure.py             # X-Gorgon 纯算（含 body 分支）
│   ├── tk_ladon_pure_final.py      # X-Ladon 纯算
│   ├── tk_laneb_pure.py            # X-Argus lane-B 装配原语（gen_payload 等）
│   ├── tk_argus_pure_final.py      # X-Argus 信封/AES/SM3 基础
│   ├── tk_sm3.py                   # SM3
│   ├── tk_r44_aes_verify.py        # AES（加密侧）
│   ├── tk_r44_aes_decrypt.py       # AES（解密侧）
│   ├── sign_ios.py                 # X-Gorgon 经典 XG 核（_initial/_calculate）
│   ├── tk_r264_g_pure.py           # X-Ladon LTC 核
│   ├── verify_gorgon_pure.py       # Gorgon 对拍脚本（oracle 8/8）
│   └── verify_requirement_heldout.py # 需求样本 held-out（Gorgon2+Ladon2）
├── examples/
│   ├── sign_headers_deviceinfo.py  # ★ 最小用法：device_info+url → 四头（可 --send）
│   └── main_local4_pure.py         # 主程序同款请求（纯算版；--post 为跟随写操作，默认关）
├── samples/
│   ├── device_info_iphone_x.json   # device_info 样例（iPhone X）
│   ├── device_info_iphone13_2.json # device_info 样例（需求方 iPhone13,2）
│   └── tiktok需求.MD               # 甲方需求与样本（用于 held-out 验收）
├── artifacts/
│   └── oracle_pairs_20261009_193052.json # Gorgon 对拍真值（8 对）
└── docs/
    ├── SIGN_USAGE.md               # 详细 API / 字段 / 公式 / 示例 / FAQ
    ├── VERIFICATION.md             # 验证证据与在线结果
    └── CHANGELOG.md                # 版本记录
```

---

## 3. 环境准备

- Python 3.10+（Windows/macOS/Linux 均可，纯 Python 实现）
- 安装依赖：

```bash
pip install -r requirements.txt
```

- 自检（不需要设备、不需要网络）：

```bash
python verify_all.py
```

预期最后一行：`========== 交付验收 5/5 ==========`

---

## 4. 快速开始（3 步）

### 第 1 步：准备 device_info.json

字段来自你们真实的设备信息（参考 `samples/`）。本包签名实际使用的字段：

| 字段 | 用途 |
|---|---|
| `aid` | App id，固定 `"1233"` |
| `version_code` / `app_version` | 帧内版本字段（`43.8.0`） |
| `device_type` | 机型（用于帧内机型子消息；未知机型会自动回退，不影响服务端验收） |
| `channel` | 渠道（默认 `App Store`） |
| `device_id` / `iid` | **不进入签名内部**，但请求 URL 的 query 必须带上它们（见下） |
| 其它字段 | 由接入方按需放入 URL query，本包不读取 |

### 第 2 步：生成四个头

```bash
python examples/sign_headers_deviceinfo.py \
  --device-info samples/device_info_iphone_x.json \
  --url "https://api22-normal-c-alisg.tiktokv.com/aweme/v1/user/follower/list/?<完整query>"
```

输出（JSON）：

```json
{
 "headers": {
  "X-Khronos": "1792479058",
  "X-Gorgon": "8404xxxxxxxx...",
  "X-Ladon": "xxxxxxxx...",
  "X-Argus": "xxxxxxxx..."   // 280 字符
 },
 "frame_len": 182,
 "kh": 1792479058
}
```

### 第 3 步：把四个头加入你的 HTTP 请求

- Header 名区分大小写不敏感，按原样加即可：`X-Khronos` / `X-Gorgon` / `X-Ladon` / `X-Argus`；
- **URL 与签名时传的 URL 必须完全一致**（query 原样，含参数顺序；签名对 query 字符串做 MD5）；
- POST 时：把 **原始 body 字节** 传给生成函数（见 §6），并保持发送时 body 不变；
- Cookie / User-Agent / Content-Type / 代理 / TLS 由接入方负责；本包不生成 Cookie。

最小 Python 调用（不走 CLI）：

```python
import sys
sys.path.insert(0, "scripts")

from tk_argus_deviceinfo_pure import build_token
from tk_sign_pure import x_gorgon
from tk_ladon_pure_final import x_ladon
import os, json, time

device_info = json.load(open("samples/device_info_iphone_x.json", encoding="utf-8"))
url = "https://api22-normal-c-alisg.tiktokv.com/aweme/v1/user/follower/list/?<完整query>"
body = b""              # POST 时换成原始 body 字节
kh = int(time.time())
query = url.split("?", 1)[1]

x_argus, meta = build_token(device_info, url, kh, counter=972, body=body)
headers = {
    "X-Khronos": str(kh),
    "X-Gorgon": x_gorgon(query, body, kh),          # 默认 VER4=本机 21030205
    "X-Ladon":  x_ladon(os.urandom(4), kh),
    "X-Argus":  x_argus,
}
```

---

## 5. device_info / URL / khronos 契约

### 5.1 URL 与 params

- `url` 传**完整 URL**（scheme+host+path+query）；本包会取 `?` 后的部分参与签名；
- query 必须与最终发出的请求**逐字节一致**（不要重新排序、不要重新编码）；
- 新增业务参数直接放在 query 里；本包会自动把它纳入 `X-Argus` 的 `f14=SM3(query)[:6]` 与 `X-Gorgon`；
- `device_id/iid/device_type/...` 建议按你们的 `device_info` 写进 query（与真实 App 行为一致）。

### 5.2 khronos

- 传 `int(time.time())`（epoch 秒）；`X-Khronos` 与该值一致；
- 同一请求内四个头必须用同一个 khronos。

### 5.3 body（POST）

- 传原始 body 的 **bytes**（不要先 URL decode/encode、不要改顺序）；
- GET/无 body 传 `b""`；
- 签名时使用的 body 必须与发送的 body 完全相同（X-Gorgon 会对 body 取 MD5，X-Argus 帧内 f13 也会取 body 的 SM3）。

### 5.4 VER4（X-Gorgon 构建常量）

- 本机设备环境：`21030205`（`--ver4 device`，默认）；
- 需求方样本环境：`21090304`（`--ver4 samples`）；
- 我们的在线验收显示服务端对两个值都能接受，但建议**与目标环境保持一致**。

---

## 6. POST 用法

```bash
python examples/sign_headers_deviceinfo.py \
  --device-info samples/device_info_iphone13_2.json \
  --url "https://api22-normal-c-alisg.tiktokv.com/aweme/v1/commit/follow/user/?<query>" \
  --body 'action_time=...&is_network_available=true&type=0&user_id=...'
```

- 加 `--send` 可直接发 GET（示例脚本默认用 requests 发 GET）；
- 写接口（关注/点赞等）有账号副作用，建议先用你们自己的 HTTP 客户端验证，**不要反复重放**。

---

## 7. 已知运维注意

1. **同一 URL 连续两发会触发软限**：服务端返回 `HTTP 200 / 0 字节`。验收/调试请单发、间隔 ≥5 秒；
2. feed 端点另有端点级限流：`429 ratelimit triggered`，与签名无关；
3. 本包生成的头不绑定设备会话：同一 `device_info` 可生成任意多条请求签名（每条约 1~3ms）；
4. 请勿把 `X-Gorgon`/`X-Argus` 重复用于同一请求的重试（每次重试应重新生成）。

---

## 8. 在线验收记录（摘要，详见 docs/VERIFICATION.md）

| 场景 | 结果 |
|---|---|
| follower/list GET（纯四头，同一 URL） | `HTTP 200 / 91397B / status_code=0 / total=12`（与设备原生签名一致） |
| main_local4 同款 GET（纯四头） | `HTTP 200 / 76037B / status_code=0 / total=10` |
| 去掉 X-Argus / 故意写坏 X-Ladon / 写坏 X-Gorgon | 均 `HTTP 200 / 0B`（被服务端拒绝）⇒ 四头都被校验 |
| 需求设备身份（iPhone13,2 / device_id=7686833316310500878） | 纯四头同样 PASS |

---

## 9. FAQ

**Q：需要设备/Frida 吗？**
A：不需要。本包纯离线，输入 `device_info` 和请求参数即可。

**Q：为什么 X-Argus 每次都不一样？**
A：内部含每次随机的 rand2/rand3/f3/f31/Y，属正常；服务端已接受随机值。

**Q：返回 `200/0B`？**
A：先查是否"同 URL 连续两发"，再查 URL/body 是否与签名时一致、Cookie/UA/代理是否正常。

**Q：能支持别的 App 版本/长族 token 吗？**
A：当前包针对 43.8.0 lane-B 族；其它版本需重新标定（不在本包范围）。

---

## 10. 验收清单（交付前执行）

```bash
pip install -r requirements.txt
python verify_all.py          # 期望 5/5 PASS
python examples/sign_headers_deviceinfo.py --device-info samples/device_info_iphone_x.json \
  --url "https://api22-normal-c-alisg.tiktokv.com/aweme/v1/user/follower/list/?aid=1233&count=20"
```

校验和：

```bash
sha256sum -c checksums.sha256   # Linux/macOS
# Windows: certutil -hashfile <file> SHA256 逐个核对，或 python 脚本核对
```
