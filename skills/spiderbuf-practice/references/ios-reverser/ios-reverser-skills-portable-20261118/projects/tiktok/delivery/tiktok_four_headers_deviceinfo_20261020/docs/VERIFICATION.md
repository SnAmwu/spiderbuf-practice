# VERIFICATION — 验证证据与在线结果

本包所有离线验证均可在无设备、无网络环境复跑：`python verify_all.py`（5/5 PASS）。

---

## 1. 离线逐字节验证

| # | 项目 | 方法 | 结果 | 证据/命令 |
|---|---|---|---|---|
| 1 | X-Argus 帧字段 | 内置真机样本（182B 帧）逐字段对拍；除 f3/f31/counter 外 24 字段全等 | **24/24** | `scripts/tk_argus_deviceinfo_pure.py selftest` |
| 2 | 需求样本 X-Gorgon（GET） | 甲方样本 follower/list（iPhone12,8 / iOS26.6.2，kh=1789728555），反解 nonce/pad 后整条复算 | **逐字节 MATCH** | `scripts/verify_requirement_heldout.py` |
| 3 | 需求样本 X-Gorgon（POST + body 86B） | 甲方样本 commit/follow（iOS26.6.1，kh=1791190352），body 分支 | **逐字节 MATCH** | 同上 |
| 4 | 需求样本 X-Ladon | 解析 `b64(LE(r4)‖h32)`，用内嵌 r4 复算 h32 | **2/2 MATCH** | 同上 |
| 5 | X-Gorgon oracle 对拍 | 8 对设备真值（空 body）逐字节 | **8/8** | `scripts/verify_gorgon_pure.py artifacts/oracle_pairs_20261009_193052.json` |
| 6 | X-Ladon 自测 | 跨会话真值 24 组 + 表外任意 r4 | **24/24** | `scripts/tk_ladon_pure_final.py` |
| 7 | 四头生成 smoke | device_info+URL 生成，校验格式/长度（Argus 280、Gorgon 52hex、Ladon 48、帧 182B） | **PASS** | `verify_all.py` 第 5 项 |

> 需求样本 = 甲方提供的 2 条 token/header 样本（`samples/tiktok需求.MD`），**未参与本包算法拟合**，属 held-out。

---

## 2. 在线验收（开发侧环境，2026-10-20）

| 场景 | 请求 | 结果 |
|---|---|---|
| 纯四头（本机 device_info） | follower/list GET | **HTTP 200 / 91397B / status_code=0 / total=12**（与设备原生签名响应一致） |
| 纯四头（main_local4 同款请求） | follower/list GET | **HTTP 200 / 76037B / status_code=0 / total=10** |
| 跨 device_info | follower/list GET，query 换成需求设备 iPhone13,2 / device_id=7686833316310500878 | **HTTP 200 / 91397B / total=12（PASS）** |
| 负对照：去掉 X-Argus | 同 URL，纯 G/K/L | 200 / **0B**（被拒） |
| 负对照：写坏 X-Ladon | 纯 Argus/Khronos/Gorgon + 垃圾 Ladon | 200 / **0B**（被拒） |
| 负对照：写坏 X-Gorgon | 纯 Argus/Khronos/Ladon + 垃圾 Gorgon | 200 / **0B**（被拒） |
| 正对照复跑 | 纯四头 | 200 / 91397B / total=12 |

结论：**四头均被服务端实际校验，且本包纯算值全部通过**。

> 备注：以上请求均单发、间隔充分；同 URL 连续两发会触发软限（200/0B），与签名正确性无关。

---

## 3. 未覆盖项（诚实边界）

1. **POST 写接口的线上验收**：body 分支已用甲方 POST 样本逐字节验证；线上跟随类写操作有账号副作用，本包不主动执行（`examples/main_local4_pure.py --post` 可复刻，需接入方自行确认）；
2. **长族（482 字符 X-Argus）与其它 App 版本**：不在本包范围；
3. Cookie/账号风控/业务参数：与签名无关，由接入方环境决定。

---

## 4. 复跑方式

```bash
pip install -r requirements.txt
python verify_all.py
```

预期输出：

```
[PASS] X-Argus device_info 纯算（帧 24/24） — selftest fields 24/24 match
[PASS] 需求样本 held-out（Gorgon 2 + Ladon 2） — TOTAL: 4/4 (Gorgon 2 + Ladon 2)
[PASS] X-Gorgon 纯算（oracle 8/8） — TOTAL: 8/8
[PASS] X-Ladon 纯算（24/24） — X-Ladon 纯算自测: 24/24 逐字节
[PASS] 离线四头生成 smoke（格式/长度） — Argus=280 Gorgon=52 Ladon=48 frame=182

========== 交付验收 5/5 ==========
```
