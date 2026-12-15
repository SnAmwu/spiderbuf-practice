# TikTok 43.8.0 (iOS) 四神本地签名 —— 甲方自备设备交付包（B 路线）

> 版本 2026-10-19 ｜ 目标构建 TikTok 43.8.0 / 438034 / aid=1233
> 本包 = **纯算四神实现** + **设备端材料提取工具** + **接入文档**。
> 算法（X-Khronos/X-Gorgon/X-Ladon/X-Argus）全部本地计算，**不依赖设备**；
> 但 lane-B 族 X-Argus 每个会话需要一次性「材料取样」（frame/counter/r3tail），由贵方自己的 iPhone 现场提取。

## 快速开始（3 步）

```bash
# 0) 离线算法自检（不需要设备/材料，应输出 TOTAL 6/6）
python verify_all.py

# 1) 设备端提取材料（需 iPhone 上的 TikTok 43.8.0 正在运行、Frida 可达；每会话一次）
pip install -r device/requirements.txt
set TIKTOK_FRIDA=usb          # 或 TIKTOK_FRIDA=PROXY_HOST:27045（远程 relay）
python device/extract_materials.py --out device/materials.json
#   → 打印 frame/counter/r3tail/kh；kh 即采集秒，材料有效期见 docs/EXTRACT_USAGE.md

# 2) 本地四神签名（纯离线）+（可选）直接发请求验证
python examples/sign_headers.py --materials device/materials.json \
  --url "https://api22-normal-c-alisg.tiktokv.com/aweme/v1/user/follower/list/?<你的query>" \
  --send --cookie "<你的Cookie>" --proxy http://127.0.0.1:7892
```

## 目录

```
tiktok_client_B_20261019/
├── README.md                    # 本文件
├── verify_all.py                # 离线算法验收（6/6，无需设备/材料）
├── scripts/                     # 四神纯算实现（含 lane-B 全链）
├── artifacts/ samples/          # verify_all 回归数据 / 需求样本
├── device/
│   ├── extract_materials.py     # 设备端材料提取（frida → oracle → lane-B 材料）
│   ├── hooks/tk_oracle_block.js # 调用 App 自身签名 block 的 hook
│   ├── requirements.txt         # frida / requests
│   └── materials.sample.json    # 字段格式样例（已过期，不可直接用）
├── examples/
│   ├── sign_headers.py          # 读材料 → 本地生成四头（可 --send）
│   └── main_local4.py           # Cookie + 本地四神发请求示例
├── docs/
│   ├── DEVICE_SETUP.md          # 设备/环境清单
│   ├── EXTRACT_USAGE.md         # 提取用法与材料有效期/刷新策略
│   ├── SIGN_USAGE.md            # 四神签名规则（kh/counter/body/身份绑定）
│   ├── TROUBLESHOOTING.md       # 常见错误（0B、过期、frida、代理等）
│   └── verify_all_output.txt    # 本包离线验收输出
└── checksums.sha256
```

## 关键边界（务必阅读）

1. **材料是会话级、带时间**：materials.json 里 frame 内嵌 kh（采集秒）。每次新会话/跨 App 重启/换设备必须重新提取；过期材料签名会被服务端拒绝（HTTP 200 但 0 字节）。
2. **X-Argus 与 query 的设备身份绑定**：签名用的材料必须与 URL query 里的 `device_id/iid/设备参数` 同源（同一台设备会话）；拿 A 设备的材料签 B 设备的 query 会被风控（200/0B）。
3. **Cookie 与设备签名相互独立**：Cookie 可以来自另一个登录会话；但 X-Argus 仍须与 query 设备身份一致。
4. **服务端速率/风控**：请求间隔建议 ≥25s；短时间连续请求常出现 200/0B，冷却后恢复。
5. **版本绑定**：实现对应 43.8.0/438034；升级后需重新核对。
6. 本包不含任何可用账号凭据；示例中的 Cookie 需替换为你自己的。


---

## device_info 纯算（2026-10-20 新增，无需设备/材料）

`X-Argus` 已可**只凭 device_info + URL/params + khronos** 生成（lane-B L7 族，280 字符 token），
不再需要 frame/counter/r3tail 等会话材料；`X-Gorgon / X-Ladon / X-Khronos` 本来就是纯算。

```bash
# 纯离线生成四头（不发送）
python examples/sign_headers_deviceinfo.py \
  --device-info samples/device_info_iphone_x.json \
  --url "https://api22-normal-c-alisg.tiktokv.com/aweme/v1/user/follower/list/?<query>"

# 直接发送验证（可选）
python examples/sign_headers_deviceinfo.py --device-info samples/device_info_iphone_x.json \
  --url "<url>" --send --cookie "<Cookie>" --proxy http://127.0.0.1:7892
```

- 帧字段标定：`docs/../R404_DEVICEINFO_PURE_ARGUS.md`（48/48 字段对拍；`f14=SM3(query)[:6]`、
  `f12/f17=2×khronos`、`f13=06+SM3(body)[:6]`、其余常量）；
- **在线验收**：纯四头请求 follower/list → `200 / 91397B / status_code=0 / total=12`（与设备 oracle 一致）；
  去 Argus / 垃圾 Ladon / 垃圾 Gorgon 均 `200 / 0B`（证明四头都被服务端校验）；
- 需求 device_info（iPhone13,2）替换 query 身份后同样 PASS；
- **注意**：同一 URL 连续两发会触发软限（200/0B），验收请单发、间隔 ≥5s；feed 端点另有端点级 429。


### held-out 逐字节验证（2026-10-20 目标轮 2）

用需求方给的 2 条样本（未参与拟合）做逐字节复现，`verify_all.py` 第 8 步：

| 样本 | 头 | 结果 |
|---|---|---|
| GET follower/list（iPhone12,8 / iOS26.6.2） | X-Gorgon | 逐字节 MATCH |
| POST commit/follow + body 86B（iOS26.6.1） | X-Gorgon | 逐字节 MATCH（body 分支） |
| 两条样本 | X-Ladon h32 | 逐字节 MATCH（r4 内嵌在 token） |

注意：需求样本源 VER4=`21090304`，本机设备 VER4=`21030205`；API 可用参数切换（`--ver4 samples|device`）。


### main_local4 纯算版（2026-10-20 同步）

`examples/main_local4_pure.py` = 与 `main_local4` 相同的请求，但四神改为 **device_info 纯算**
（不再 Frida 提取 frame/counter/r3tail 材料）：

```bash
# GET follower/list（只读）
python examples/main_local4_pure.py
# 跟随 POST（⚠️ 有账号副作用，默认不发；确认后再加 --post）
python examples/main_local4_pure.py --post
```

实测（2026-10-20）：GET 返回 `HTTP 200 / 76037B / status_code=0 / total=10`。
原 `main_local4`/`main_local4_success.py` 用的是 **设备材料提取版 Argus**，两者并存；
纯算版不再需要设备在线。
