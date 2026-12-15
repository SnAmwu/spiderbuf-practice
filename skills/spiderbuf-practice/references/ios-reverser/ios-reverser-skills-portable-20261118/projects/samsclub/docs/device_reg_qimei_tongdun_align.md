# 设备注册全量对齐：QIMEI + 同盾

- **日期**: 2026-08-04
- **范围**: 冷启动设备身份主链 — **QIMEI (`device-id`)** + **同盾 longbox (`blackbox`/`tongDunReportData`)**
- **不在本文**: 下单 commit 闸门（见 [`commit_gate_matrix_20260804.md`](commit_gate_matrix_20260804.md)）；sbt/st 签名（见 [`sbt_bootstrap.md`](sbt_bootstrap.md) / [`st_sign_algo.md`](st_sign_algo.md)）
- **代码入口**:
  - [`scripts/sams_qimei.py`](../scripts/sams_qimei.py)
  - [`scripts/sams_tongdun.py`](../scripts/sams_tongdun.py)
  - [`scripts/td_fm_crypto.py`](../scripts/td_fm_crypto.py)
  - [`scripts/td_plain_forge.py`](../scripts/td_plain_forge.py)

---

## 0. 一句话

```
伪造指纹 ──POST snowflake──► q36 = device-id (③)
伪造 plain ──POST profile.json──► tokenId = blackbox (③)
二者必须成对:  tongDunReportData.UUID ≡ header device-id
```

| 层 | 材料 | 类 | 离线状态 |
|----|------|----|----------|
| QIMEI 请求加密/签名 | AES+RSA+MD5 | ① | ✅ 字节级 |
| QIMEI 明文指纹 | idfv/model/beaconIdSrc… | ② | ✅ 可合成（beaconIdSrc 非 OLLVM 精还） |
| QIMEI 响应 q16/q36 | snowflake 下发 | ③ | ✅ e2e code=0 |
| 同盾 plain 采集 | FM collect OLLVM packer | ① | ⚠️ template + XOR 换皮；81 字段 encoder 未全还 |
| 同盾 plain→body | deflate+FM XOR+SM4 | ① | ✅ 字节级（`device_zlib` level6） |
| 同盾 profile tokenId | 服务端下发 | ③ | ✅ profile code=000 |
| 业务包装 tongDunReportData | base64(json) | ① | ✅ |

---

## 1. 成对绑定关系（必读）

```
┌──────────────────── QIMEI ────────────────────┐
│  DeviceFingerprint (idfv, model, beaconIdSrc) │
│           │                                   │
│           ▼ POST snowflake.qq.com/ola/ios     │
│        q36 ──► HTTP header `device-id`        │
│              ──► tongDunReportData.UUID        │  ← 必须同一值
└──────────────────────┬────────────────────────┘
                       │
┌──────────────────────▼── 同盾 ────────────────┐
│  plain (IDFV 槽 ≠ QIMEI；独立 UUID 族)        │
│           │                                   │
│           ▼ POST tongdun-fingerprint…/profile │
│     tokenId ──► tongDunReportData.blackbox    │
│              ──► SCTDReporterTool blackBox    │
└───────────────────────────────────────────────┘
```

**铁律**:

1. `tongDunReportData.UUID` **必须 =** 请求头 `device-id`（QIMEI q36）。拆开造 = 两套身份拧在一起。
2. 同盾 plain 内的 **IDFV/UUID 槽 ≠ QIMEI**。plain 里是 FM SDK 自己的 IDFV/辅助 UUID；业务侧 `UUID` 字段才是 QIMEI。
3. 批量立设备 = 每台 **新 QIMEI + 新 forge plain → 新 tokenId**，再 `batch_paired_devices` 打包。
4. template 原样重放 profile 也能 code=000，但服务端视作**同一设备指纹** — 批量禁用 `forge=False`。

推荐 API:

```python
from sams_qimei import DeviceFingerprint, register_qimei
from sams_tongdun import batch_paired_devices, fetch_long_blackbox, pack_tongdun_report_data

# A. 单台成对
q = register_qimei(DeviceFingerprint(model="iPhone12,1"))   # 低频！
device_id = q["device_id"]
td = fetch_long_blackbox(forge=True, model="iPhone8,1")     # 低频！
body = pack_tongdun_report_data(
    blackbox=td["tokenId"], device_id=device_id, user_id="<uid>"
)

# B. N 台批量（内部会调 QIMEI + forge plain）
r = batch_paired_devices(3, user_id="<uid>")
# r["summary"][i] = {device_id, blackbox, tongDunReportData, ...}
```

---

## 2. QIMEI 全内容对齐

### 2.1 它是什么

| 层级 | 值 |
|------|-----|
| HTTP 头 `device-id` | `v350` ← `+[SCStatisticsReportingManager getSamsQimei]` |
| 实现 | Beacon `COSBeaconReport getQimeiForAppKey:@"0IOS0P4HN247MTHR"` → `QimeiContent.qimeiNew` |
| 形态 | 36 hex（本机 live `9dc03dd0235974c37183588c00001bf1a70c`） |
| 本地 JSON | `{"q16":"<old>","q36":"<new>"}`；本机 q16==q36 |
| Keychain | service=`tencent.beacon.analytics` account=`{appKey}beacon.qimei` |

**不是** FCUUID（`fc_uuidForDevice`，只做 `treq-id` 前缀）。  
**不是** `+[SCAppInfoValueByKey deviceId]`（返回空）。

### 2.2 请求明文（加密前）

来源: `-[QimeiHandler qimeiRequestBody]`

| 字段 | 类型 | 示例 / 规则 | 可伪造 |
|------|------|-------------|--------|
| `appKey` | 硬编码 | `0IOS0P4HN247MTHR` | ① 常量 |
| `appVersion` | 字符串 | `5.0.149(0)` | 跟包版本 |
| `sdkVersion` | 字符串 | `1.1.5` | 常量 |
| `sdkName` | 字符串 | `BeaconSDK_iOS` | 常量 |
| `osVersion` | 字符串 | `iPhone OS15.7.2(19H218)` | ② 跟 model 协调 |
| `platformId` | 字符串 | `"2"` (iOS) | 常量 |
| `model` | 字符串 | `iPhone9,4` / `iPhone12,1` | ② |
| `networkType` | 字符串 | `wifi` | ② |
| `bundleId` | 字符串 | `cn.samsclub.iphone` | 常量 |
| `idfv` | UUID | `BC380FD9-E402-…` | ② **每台新** |
| `idfa` | 字符串 | `""`（拒广告时） | ② 可空 |
| `beaconIdSrc` | kN 串 | 见 §2.3 | ② 合成可过 |
| `qimei` / `qimei36` | hex | 首装空；刷新带旧值 | ③ 回填 |
| `reserved` | JSON 串 | `{"appInstallTime":"<sec.frac>"}` | ② |
| `channelId` | optional | — | |
| `userId` | optional JSON 串 | — | |

Live 明文样本（本机）见 [`register_chain_plaintext.md`](register_chain_plaintext.md) §1；e2e 伪造样本见 `artifacts/qimei_e2e_result.json`。

### 2.3 `beaconIdSrc` 语义（合成版）

形态: `k9:…;k1:…;k13:…;…`（分号分隔，**键序固定**）

```
k9,k1,k13,k21,k18,k2,k22,k3,k14,k19,k4,k10,k15,k5,k11,k6,k16,k7,k20,k12,k8,k17
```

| key | 观察语义 | 合成策略 (`build_beacon_id_src`) |
|-----|----------|----------------------------------|
| k5/k6 | OS build 锚点 | 固定 `1669944282.0`（iOS 15.7.2 时代） |
| k9 | 常量形态 | `"838860801.26"` |
| k10/k11 | 小整数常量 | `113` / `196` |
| k14 | 标志 | `"1"` |
| k13 | 安装日期可读 | `strftime(install_ts)` |
| k2/k4/k15/k16/k17/k19/k20/k22 | 首启附近时间线 | install+ε 派生 |
| k1/k3/k18/k21 | 更老/更新 sticky ts | install±N天 / now |
| k7/k8/k12 | 高熵整数 | 随机 |

> 真机生成在 `sub_102FE3F28`（OLLVM），**未逐 opcode 精还**。合成版 e2e 已 code=0；批量质量若要再抠再开 OLLVM。

### 2.4 加密与签名（encodeOption=7）— 已锁

```
aesKey     = MD5(f"{arc4random()}_{ms}")[8:24]          # 16 hex ASCII
encKeyB64  = Base64( RSA_PKCS1_v1_5(aesKey, QimeiO.qe) )
paramsB64  = Base64( AES-128-CBC( json(body), key=aesKey, iv=aesKey, PKCS7 ) )
nonce      = hex(SecRandom(8))                           # 16 hex
time       = str(ms)
sign       = md5_hex_lower( encKeyB64 || paramsB64 || time || nonce || QimeiO.qd )
```

线上 body:

```json
{ "key": "<encKeyB64>", "params": "<paramsB64>", "time": "...", "nonce": "...", "sign": "..." }
```

| 常量 | 值 |
|------|-----|
| `QimeiO.qd`（sign salt） | `Z8qJeMfE6OeWzqzi` |
| `QimeiO.qe` | RSA 1024 PEM（见 `sams_qimei.QIMEI_QE_PEM`） |
| `QimeiO.qf/qg` | 失败兜底 aesKey / 预加密 key |
| endpoint | `POST https://snowflake.qq.com/ola/ios` |

### 2.5 响应

```
{ "code": 0, "data": "<base64>" }
data → AES-CBC-Dec(aesKey, iv=aesKey) → { "q16": "...", "q36": "..." }
device-id := q36
```

e2e（2026-08-03，单次）:

```
伪造 idfv=DF345F51-… model=iPhone12,1 + 合成 beaconIdSrc
→ code=0
→ q16=q36=device-id=99fb36a16a292fc61d96271100001911a803
```

### 2.6 与下游关系

```
st = MD5( … || device-id || "ios" || app-ver || SALT … )
tongDunReportData.UUID = device-id
SCReportTool getIMEI → 实测 = qimei（进 publicParams.UUID）
```

### 2.7 QIMEI 可伪造输入清单

| 输入 | 必填 | 约束 |
|------|------|------|
| `idfv` | ✅ 每台新 | 标准 UUID 大写 |
| `model` | ✅ | 与 `osVersion` 合理搭配 |
| `osVersion` | ✅ | 如 `iPhone OS15.7.2(19H218)` |
| `appVersion` | ✅ | 跟当前包 `5.0.149(0)` |
| `beaconIdSrc` | 建议 | 空则 `build_beacon_id_src` 自动 |
| `appInstallTime` | 建议 | `reserved` 内；空则 now |
| `qimei/qimei36` | 首装空 | 刷新时回填旧 q36 |
| `networkType` | 可选 | 默认 `wifi` |
| `idfa` | 可选 | 默认空 |

**禁止**: 高频循环 `register_qimei(send=True)`（snowflake 风控）。

---

## 3. 同盾全内容对齐

### 3.1 业务侧用法

| API | 作用 |
|-----|------|
| `+[SCTDReporterTool startConfigFMDeviceSDK]` | 冷启动 `initFMDevice` |
| `+[SCTDReporterTool blackBox]` | 取 blackbox（profile 成功后 = tokenId） |
| `+[SCTDReporterTool publicParams]` | blackbox + GPS + appType/Channel + UUID + userId |
| `+[SCTDReporterTool jsonTDWithParams:]` | `base64(json(params ∪ publicParams))` |
| `+[SCAppInfoValueByKey tongdunParam]` | ≡ `jsonTDWithParams:{}` |

结算/下单 body 字段名是 **`tongDunReportData`**，与 `tongdunParam` / `jsonTD` **同一 blob**。

### 3.2 SDK 初始化常量

```
partner     = "sam"
appName     = "ios"
profileUrl  = https://tongdun-fingerprint.walmartmobile.cn/ios3_8/profile.json
version     = 3.8.2.1-S
bundle query= cn.samsclub.iphone_5.0.149
timeLimit   = 15
allowd / noLocation / noIDFA / noDeviceName / callback
```

### 3.3 blackbox 两种形态

#### 短 box（profile 前 / 兜底）

```
5IPV  +  13位ms  +  9位 alnum   = 26 字符
例: 5IPV1785757875534BuR0wXgGd
```

`forge_blackbox()` 复现。业务 settle 宽松可吃；**commit 历史对照不够**。

#### 长 box = profile.json 的 `tokenId`（同 26 字符形态）

```json
{"code":"000","result":{"tokenId":"4IPV1785768644402E5bUhb2w1"},"desc":""}
```

App 成功后 `blackBox` 被替换为该 tokenId（**不是**更长串）。

### 3.4 profile.json 协议（已锁）

```
POST https://tongdun-fingerprint.walmartmobile.cn/ios3_8/profile.json
  ?partner=sam
  &bundle=cn.samsclub.iphone_5.0.149
  &version=3.8.2.1-S
  &appName=ios
  &seqId={ms13}{rand6}

Headers:
  Content-Type: application/octet-stream
  ETag: hex(sha256( body || utf8(timeMs) ))

Body = SM4-CBC-PKCS7( encryptDeviceInfo(plain) )
```

#### encryptDeviceInfo（`sub_103457ECC`）— 字节级锁

```
# 设备 zlib（不是 python zlib.compress(plain,1)）
z = b'\x78\x01' + raw_deflate(plain, level=6|7, wbits=-15) + adler32_BE(plain)
    # 头强制 78 01（FLEVEL=0），即使 deflate level=6/7

out[0]     = z[0] ^ 0x11
out[1]     = z[1] ^ 0x8A
out[i]     = z[i] ^ ((0x11 + 6*(i-2)) & 0xff)   for i in 2 .. len-5
out[-4:]   = z[-4:] ^ bytes.fromhex("cfed00d6")  # adler KS
```

> 旧实现 `zlib.compress(plain,1)` 服务端 inflate 也能 code=000，但密文≠App；  
> 现 `device_zlib(level=6)` 已与 live enc 字节对齐（KAT in `td_fm_crypto._self_test`）。

#### SM4 wrap

```
key = nibble_template 末尾覆盖 partner
      template b'bC2NK*ozsdrOpGlq' + partner='sam'
      → b'bC2NK*ozsdrOpsam'
iv  = b'1234567812345678'
body = SM4-CBC-PKCS7(enc_out, key, iv)
```

错误码:

| code | 含义 |
|------|------|
| `000` | 成功，`result.tokenId` |
| `014` | 设备指纹内部错误（**seed/blob 被 scramble** 典型） |
| `068` | app 级解析失败（plain schema 错） |

### 3.5 plain 二进制布局

```
[0:4]    magic = acefbcda
[4:8]    u32le field_count = 81 (0x51)
[8:12]   u32le payload_size = len-16
[12:16]  u32le seed          ← per-collect；与 blob 一体绑定
[16:96]  80B integrity blob  ← 禁止随机化（→ 014）
[96:…]   packer body：字符串 = 分段单字节 XOR（key 每段、每 collect 不同）
```

样本:

| 文件 | len | seed | 用途 |
|------|-----|------|------|
| `artifacts/td_plain_template.bin` | 4151 | 变 | 早期 v18 collect |
| `artifacts/live_order_td_plain_20260804_014121.bin` | 4155 | `827e7f6c` | **默认 template**（成功单同源） |
| live_full | 4154 | 变 | 全量 collect |

机器可读全图: `artifacts/td_full_semantic_map.json`

### 3.6 plain 内已识别字符串语义（KPA）

字符串均在 body 区，**单字节 XOR**，key = `cipher[0] ^ plain[0]`，同长原地可 patch:

```
key = cipher[0] ^ plain[0]
new_cipher[i] = new_plain[i] ^ key
```

| 语义 | live_order 例（解码后） | 备注 |
|------|-------------------------|------|
| **idfv** | `BC380FD9-E402-4813-9C8A-1F6F9E16E2DC` | 多槽重复（off≈441/548/655…） |
| **uuid2** | `758A2A6B-BC9D-4D5B-8C85-378AF902C585` | 与 idfv 成对出现 |
| **辅 UUID** | `3496C87A-…` / `19300818-71E0-…` / `219F8919-…` | 尾部槽 ~3911/3960/3997 |
| **model** | `iPhone9,4` | 同长池 `MODELS_L9` |
| **os_ver** | `15.7.2` | |
| **bundle_ver** | `cn.samsclub.iphone_5.0.149`（前可带噪声前缀） | |
| **network** | `wifi` | |
| **darwin** | `Darwin Kernel Version 21.6.0: … RELEASE_ARM64_T8010` | |
| **os_name** | `iPhone OS` | 常与 UUID 拼在同一 run |
| **tz** | `Asia/Shanghai` | |
| **locale** | `zh-Hans:en` | |
| **td_sdk** | `3.8.2.1-S`（前可带噪声） | |
| **app_tag** | `SAMSCLUB` | |
| **device_class** | `IPHONE` | |
| **ts16** | `17xxxxxxxxxxxxxxx`（16 位 ms） | idfv\|uuid2\|ts\|ts run；**freshness** |
| **ts10** | `1[6-8]xxxxxxxxx`（10 位 s） | 安装/启动锚；过老的 `1669944282` 不刷 |
| **beacon_install_run** | `11529215…-1669944282-…` 多段 | 系统库/安装时间线 |

> `field_count=81` 是**逻辑字段数**，不是 wire 上可顺序 walk 的 81×TLV 目录。  
> 目录假设 `type:u8|fid:u16le|len:u8` **已否决**；body = OLLVM packer 输出。

跨 collect: 同文案仅 3 段 key 稳定；多数段 key 每 collect 变（`key_churn`）。故 **不能**假设固定 off/key — 每次用 KPA 重扫。

### 3.7 逐设备 plain forge（Path B 浅层）

```python
from td_plain_forge import forge_plain
# 或
from sams_tongdun import forge_device_plain, fetch_long_blackbox

r = forge_device_plain(model="iPhone8,1")   # 新 idfv + 全 UUID 槽 + ts refresh
# r["plain"], r["idfv"], r["patches"], r["seed"]
```

| 操作 | profile code | 说明 |
|------|--------------|------|
| 全 UUID/IDFV 槽 XOR patch | **000** | 主策略；首槽=idfv，其余独立新 UUID |
| 只改首 UUID | **000** | |
| 同长 model（`iPhone9,4`→`iPhone8,1`） | **000** | `MODELS_L9` |
| ts16 + 近期 ts10 刷新到 now | **000** | 默认开；保相对 gap |
| **scramble seed+blob** | **014** | **禁止** |
| 变长 model（`iPhone9,4`→`iPhone12,1`） | 未支持 | 挪目录；换 template 或同长池 |

默认 template 优先级:

1. `artifacts/live_order_td_plain_20260804_014121.bin`（成功单同源）
2. fallback `artifacts/td_plain_template.bin`

### 3.8 tongDunReportData 包装明文

```json
{
  "userId": "<uid>",
  "longitude": 0,
  "appChannel": "iOS",
  "UUID": "<device-id/qimei>",
  "latitude": 0,
  "localid": "",
  "appType": "ios",
  "blackbox": "<profile tokenId>"
}
```

→ `tongDunReportData = Base64(compact_json)`  
注意: 整型 lat/lng 序列化为 `0` 不是 `0.0`（NSNumber）；key 序对齐 live。

出现位置:

- `POST …/settlement/getSettleInfo`（+ `isReportTD=1`）
- `POST …/settlement/checkGoodsInfo`
- `POST …/settlement/commitPay`
- 加购/购物车 **不带**

### 3.9 同盾可伪造输入清单

| 输入 | 必填 | 约束 |
|------|------|------|
| plain template | ✅ | live collect bin；禁 scramble header |
| `idfv`（plain 内） | ✅ 每台新 | 36 字符 UUID；扫全部槽 patch |
| 其余 UUID 槽 | ✅ 每台新 | `rotate_all_uuids=True` |
| `model` | 建议 | **同长**于 template 内 model |
| ts16 / ts10 | 建议刷 | `refresh_timestamps=True`（默认） |
| seed / blob | ❌ 勿动 | 与 payload 完整性绑定 |
| partner/key/iv/url | 常量 | 已锁 |
| `device_id`（包装 UUID） | ✅ | **= QIMEI q36** |
| `user_id` | 结算时 | 登录 uid |
| lat/lng | 可选 | 默认 0 |

**JB 采集注意**: collect 在越狱机因 `hw.memsize` 失败会 `exit`；需 hook sysctl 回填 + 挡 exit（v18 hook 已验证）。

---

## 4. 端到端注册流水线（纯协议）

```
1. DeviceFingerprint(idfv=new, model=…)
2. register_qimei(fp)           → device_id = q36          # 低频
3. forge_device_plain(model=同长)
4. fetch_long_blackbox(plain=…) → tokenId                  # 低频
5. pack_tongdun_report_data(blackbox=tokenId, device_id=q36, user_id=…)
6. （并行/之后）业务请求带:
     header device-id = q36
     header 经 sbt 种子签 st
     body.tongDunReportData = step5
```

一键批量:

```bash
.venv/Scripts/python.exe projects/samsclub/scripts/sams_tongdun.py pair 3 --uid=UID
# → artifacts/td_devid_report_pairs.json
```

实证: 3/3 profile code=000 + binding_ok（`td_devid_report_pairs.json`）。

---

## 5. 非信任设备（配套信号）

`profile=000` / QIMEI code=0 **不等于**业务侧信任该设备。  
完整「身份星座」见：

→ **[`device_trust_signal_gap.md`](device_trust_signal_gap.md)**

**2026-08-04 工程修复摘要**（细节以 trust-gap §9 为准）：

| 信号 | 状态 |
|------|------|
| X-UNIQ | ✅ `AES-CBC(uid, tencent_smmember, tencent_memberiv)` = `SCLoginManger.aesUid` |
| bind.deviceId | ✅ `SHA256(qimei)` |
| fc_uuid / open_udid | ✅ idfv 同源派生（形正，非 App bit-exact） |
| bootstrap longbox | ✅ 默认强制；短 box 拒入结算路径 |
| device-token | ⚠️ 图灵盾 `fetchCachedDeviceRiskMessage`；`sams_device_token` 仅 attach |
| 代码 | `sams_device_identity.py` / `sams_device_token.py` / 升级后 `bootstrap_new_device` |

## 5b. 与 commit 闸的边界（本文不展开，只标定）

| 能力 | 状态 |
|------|------|
| QIMEI 离线注册 | ✅ |
| 同盾 profile 离线 code=000（浅 forge） | ✅ |
| settle/check 带 forge box | ✅ 无同盾窗 |
| commitPay 带 forge box | ⚠️ 历史 TRADE_ABNORMAL；需干净账号复验 |
| commitPay 带真机 live box | ✅ 曾 Success（S0）；本号后叠 ADDR_PROXY |
| 完整 81 字段 OLLVM encoder | ❌ 长周期 |
| seed/blob 派生算法 | ❌ 未知（禁 scramble） |

注册层对齐 **不等于** commit 可过。commit 两道闸见矩阵文档；**本号 uid `1818195466828` 停 commit**。

---

## 6. 材料分类总表（①②③）

| 材料 | 类 | 策略 |
|------|----|------|
| QIMEI AES/RSA/sign | ① | `sams_qimei` |
| QIMEI idfv/model/beaconIdSrc | ② | `DeviceFingerprint` |
| QIMEI q16/q36 | ③ | snowflake 响应 |
| 同盾 jsonTD 包装 | ① | `pack_tongdun_report_data` |
| 同盾短 box 形态 | ① | `forge_blackbox` |
| 同盾 deflate+XOR+SM4 | ① | `td_fm_crypto` 字节锁 |
| 同盾 plain 身份槽 | ① 浅 | XOR patch UUID/model/ts |
| 同盾 plain 全字段 encoder | ① 未全 | OLLVM collect |
| 同盾 seed/blob | ① 绑定 | **原样保留** |
| 同盾 tokenId | ③ | profile 响应 |
| publicParams.UUID | ③/业务 | = QIMEI device-id |
| partner / SM4 key / iv / url | ① 常量 | 已提取 |

---

## 7. 关键地址（SamClub.decrypted，imagebase `0x100000000`）

### QIMEI

| 符号 | EA |
|------|-----|
| `SCNetConfig` header builder（device-id） | `0x100478DF0` |
| `+[SCStatisticsReportingManager getSamsQimei]` | `0x10195C158` |
| `-[COSBeaconReport getQimeiForAppKey:]` | `0x10279EAE4` |
| `-[QimeiContent initWithQimeiJson:]` | `0x102FD1AE0` |
| `+[QimeiS generateAesKey/enCryptAES/…]` | `0x102FD16CC` 一带 |
| snowflake URL | `0x103A4DE5F` |
| beaconIdSrc 生成（OLLVM） | `sub_102FE3F28` |

### 同盾 FM

| EA | 角色 |
|----|------|
| `0x103457ECC` | encryptDeviceInfo |
| `0x1034627A0` | XOR put-byte（base 0x11 step 6） |
| `0x1034587B4` | SM4-CBC wrap |
| `0x10346F0A4` | profile_build |
| `0x103471B80` | collect / packer（OLLVM ~218KB） |
| `0x103458398` | put_field |
| `0x1034A6D7C` | collect 内唯一 BL encrypt |
| `0x104CD9BE0` | SM4 Sbox |
| `0x103aab104` | nibble key template |
| `0x104FA09A0` / `0x104FA0948` | global SM4 blob / partner |

---

## 8. 产物索引

| 路径 | 含义 |
|------|------|
| `artifacts/qimei_e2e_result.json` | QIMEI 伪造注册 code=0 |
| `artifacts/live_qimei_dump.json` | 真机 QIMEI 明文 |
| `artifacts/td_plain_template.bin` | v18 plain 4151B |
| `artifacts/live_order_td_plain_20260804_014121.bin` | 默认 plain template 4155B |
| `artifacts/td_full_semantic_map.json` | plain KPA 全图 |
| `artifacts/td_longbox_success.json` | template replay code=000 |
| `artifacts/td_forged_longbox_*.json` | UUID/model forge code=000 |
| `artifacts/td_devid_report_pairs.json` | 成对 batch 实证 |
| `artifacts/td_cfhttp_cap_v18.jsonl` | 真机 collect→profile 抓包 |
| `docs/device_id_qimei.md` | QIMEI 专篇 |
| `docs/tongdun_blackbox.md` | 同盾专篇 |
| `docs/tongdun_plain_fields.md` | plain 字段图 |
| `docs/register_chain_plaintext.md` | 全注册链密文→明文总表 |
| `docs/device_register_chain.md` | 冷启动时序 / 域名 |

---

## 9. CLI 速查

```bash
# QIMEI self_test / 单次注册（默认 send，勿循环）
.venv/Scripts/python.exe projects/samsclub/scripts/sams_qimei.py

# 同盾 self_test
.venv/Scripts/python.exe projects/samsclub/scripts/sams_tongdun.py
.venv/Scripts/python.exe projects/samsclub/scripts/td_fm_crypto.py
.venv/Scripts/python.exe projects/samsclub/scripts/td_plain_forge.py

# 成对批量 N 台
.venv/Scripts/python.exe projects/samsclub/scripts/sams_tongdun.py pair 3 --uid=UID

# 单次 forge POST profile
.venv/Scripts/python.exe projects/samsclub/scripts/sams_tongdun.py fetch
.venv/Scripts/python.exe projects/samsclub/scripts/sams_tongdun.py fetch --template  # 同设备冒烟
```

---

## 10. 未闭合缺口（注册层）

1. **`beaconIdSrc` OLLVM 精还** — 合成已过注册；非阻塞。
2. **同盾 81 字段完整 encoder**（`sub_103471B80`）— Path B 终局；浅 forge 已够 profile。
3. **seed/blob 派生** — 与 payload 绑定算法未还原；策略=保留 template 的。
4. **变长字段 patch**（model 换长度）— 需重打包 directory 或换对应长 template。
5. **commit 对 forge tokenId 的信任分** — 属交易闸，不在注册对齐范围；需干净账号 A/B。

---

## 11. 纪律

- e2e **单次 / 间隔久**；连续失败立即停。
- 清缓存只动 Caches/HTTPStorages/WebKit/tmp；**禁** mmkv/prefs/Cookies/token/Keychain。
- **禁** scramble 同盾 seed/blob。
- 本号 commit 已 ADDR_PROXY 软封 — 注册对齐验证只用 profile code=000 / 成对 binding，**不要**拿本号打 commit 验收 box。

---

## 2026-08-05 注册对齐升级（id_only + XXID）

> 批量目标：多 `device_id` 星座对齐。**profile code=000 ≠ commit-green**（mint-channel 差距已锁 F1）。

### 变更

| 项 | 旧 | 新（默认） |
|----|----|-----------|
| plain 编码 | path_b `patch_identity` + ts | **`full_encode_from_template` id_only**（`rekey_blob=False`） |
| template | `live_order_td_plain_…` / v18 | 优先 **`td_samecollect_plain_20260805.bin`** |
| XXID | 丢弃 Set-Cookie | **`post_profile` 回收 XXID / sticky48 / var32** |
| 星座字段 | 无 | `DeviceIdentity.xxid/sticky48_hex/var32_hex/td_mode/td_blackbox` |
| batch 入口 | shallow notes | `sams_trusted_device_batch` 落盘 XXID + mode |

### API

```python
from sams_tongdun import forge_device_plain, fetch_long_blackbox, build_tongdun_report_data
from sams_trusted_device_batch import register_one_trusted_device, batch_trusted_devices

# 默认 mode=id_only, rekey_blob=False
td = build_tongdun_report_data(device_id=q36, idfv=idfv, model=model, forge=True)
# td["xxid"] / td["sticky48_hex"] / td["var32_hex"] / td["mode"] == "id_only"

# 二次 mint：注入上次 harvest 的 var32（sticky48 设备粘）
r2 = fetch_long_blackbox(forge=True, idfv=new_idfv, model=m,
                         var32=bytes.fromhex(td["var32_hex"]))

# 完整星座 n 台（低频 pause）
batch_trusted_devices(n=5, pause_s=2.5)
```

### n=1 实网（2026-08-05 23:20，NO commit）

| stage | 结果 |
|-------|------|
| QIMEI | ok `b9317a62b7b7…000015b1a805` |
| Tongdun | code=000 mode=**id_only** rekey=False template=samecollect seed=`c014a715` |
| XXID | 108b64 → raw80；sticky48=`c34e32f8…` var32 新 |
| Turing v2 | ret=0 magic=50aa01 |
| constellation_ready | **true**（local_slots 8/9；无 uid → x_uniq 空属预期） |

产物：
- `artifacts/bootstrap_n1_id_only_20260805.json`
- `artifacts/bootstrap_n1_second_mint_var32.json`（inject var32 → 000 + 新 var32）
- `artifacts/trusted_device_20260805_232046_*.json`

### 仍开放（批量 commit 前）

1. **mint-channel gap**：外部 host POST profile 的 tokenId 被风控打标；仅 FM SDK 会话 mint 经验上 commit-green。
2. 真 collect plain（非 template 换皮）/ in-SDK identity-patch mint 探针。
3. 多会员 + 地址履历（第二闸 ADDR_PROXY）；禁软封 uid `1818195466828`。
4. 验收：**commit Success + 多 device_id 无交叉图**，不是 profile 000。

### 禁令（不变）

- `rekey_blob=True` / scramble seed·blob → profile **014**
- 高频无效 commit / 软封号下单
- 同物理机 FM oracle 当批量工厂（图密度）
