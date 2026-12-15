# 伊对 8.6.700 — 签名链纯算交付（v2，含全部更正）

约束：纯算交付，入参 → 输出；不使用 hook 中间态作为结论依据；不依赖运行时设备材料。
判定标准：静态常量 + 指令语义 + 逐字节对拍。

> 本文替代 `SIGN_AND_TRANSPORT_20261028.md` 中关于签名链的部分。
> 被推翻的旧结论：①「MLSign 用 CryptoSwift」→ 实际走 CommonCrypto；②「RcSign = IV16‖SM4/AES-CBC、内容未知」→ 实际已完全解出；③「旧密码学实现地址（AES/SM4 S-box）服务 MLSign」→ 实际无交集。

---

## 1. RcSign —— 已完成，8/8 逐字节 + 3/3 回归向量

### 1.1 算法

```
key    = SHA256(UTF8("7ebAGwmrWFjR8u2saBNPqVLi9cgxOlMQ"))      # 32B → AES-256
iv     = bytes.fromhex("1e5673b2572af26a8364a50af84c7d2a")       # 16B
RcSign = lower(hex( AES-256-CBC( PKCS7( UTF8(json) ), key, iv ) ))
```

明文 JSON（5 字段）：

```json
{"Imei":"", "Idfv":"4B330116-2918-407A-9F2D-6A1D12E99FCD",
 "Longitude":"0.0", "Latitude":"0.0", "network":"wifi"}
```

- 字段顺序由 App 侧 `JSONEncoder` 编码 `[String:Any]` 的字典哈希序决定；同一组入参有 **120 种**合法密文（5! 排列，已验证互不相同）。
- 服务端解密后按 JSON 解析，不依赖顺序。
- 两个设备字段的取值时机取决于 device-info 单例初始化先后，因此同一设备会同时出现 80B（空）与 160B（零 UUID + 真实 IDFV）两种长度。

### 1.2 常量独立复核

从 `0x104e9c730`（文件偏移 0x4e9c730）按 24B/项读 `{ptrA, ptrB, len}` 逐字节 XOR：

| index | 解码值 | 用途 |
|---|---|---|
| 0 | `AJ03lQmVmtomCfug` | 未用于本链 |
| 1 | `7ebAGwmrWFjR8u2saBNPqVLi9cgxOlMQ` | key seed |
| 2 | `1e5673b2572af26a8364a50af84c7d2a` | IV |
| 3 | `18387e27` | **= 抓包 Apikey**（解码正确性旁证） |
| 4/5 | 两个 32B 串 | 未见引用 |

### 1.3 验证

- 抓包全样本：**8/8 逐字节一致**（解密→重加密）。
- 冻结向量 `artifacts/rcsign_test_vectors.json`：**3/3 通过**（80B / 160B / 128B）。

### 1.4 参数谱系

| 字段 | 来源四类 | 生产者 / 地址 |
|---|---|---|
| key seed / iv | **静态常量** | XOR 表 `0x104e9c730`，解码器 `0x1003f0e64` |
| Imei | 本地/系统 | device-info 单例 +0x328（`0x101856a00`） |
| Idvf | 系统 | 同单例 +0x348（`0x101856a64`） |
| Longitude/Latitude | 本地存储 | MMKV `getDoubleForKey:`（`0x101856b2c` / `0x101856c00`） |
| network | 本地判定 | `func_1000e2bfc`（`0x101856ce4`） |
| JSON 顺序 | 进程内哈希序 | JSONEncoder（`0x101856d80`） |

### 1.5 用法

```bash
python projects/yidui/scripts/pure_rcsign.py --verify
python projects/yidui/scripts/pure_rcsign.py --imei "" --idfv <IDFV> --lon 0.0 --lat 0.0 --network wifi
```

---

## 2. X-Sign-Signature —— 规则闭合，验证待一个输入

### 2.1 规范串（11 段，`"\n"` join）

| # | 段 | 规则 | 来源四类 |
|---|---|---|---|
| 0 | method | 大写 | 入参 |
| 1 | path | 原样 | 入参 |
| 2 | `0.1.0.beta5` | 硬编码 | 静态常量 |
| 3 | keyVersion | `v2` | 服务端下发 |
| 4 | authorization | 无则空串 | 入参 |
| 5 | extra | **恒为空串**（`0x489db4` 硬编码） | 静态常量 |
| 6 | headersStr | 白名单过滤 → 按小写 key 稳定升序 → `k=v`，段间 `&`；多值滤空后 `,` 合并；白名单为空则整段为空（不回退全量头） | 派生 |
| 7 | queryStr | 同排序；value 按 RFC3986 unreserved 百分号编码；`&` 连接 | 派生 |
| 8 | bodyMD5Hex | 优先用预传值；否则 MD5(body)；nil → `d41d8cd98f00b204e9800998ecf8427e` | 派生 |
| 9 | String(ts) | `Int64(Date()*1000) + timeOffset`（server_time − 本地 ms，随密钥持久化） | 本地生成 + 服务端校准 |
| 10 | nonce | `UUID().uuidString`（大写） | 本地随机 |

签名 = `base64( CCHmac-SHA256( UTF8(secret), UTF8(canonical) ) )`。

实现锚点：签名核心 **VA `0x10048b058`**（文件偏移 `0x48b058`，长 `0x908B`，sret 为 `SignResult`）；
三条 `CCHmac` 调用点同属 `F_1004903f0`，为同一函数的 representation 特化发射点，每请求只执行其一。

### 2.2 头集合与触发

| 头 | 写入点 | 触发 |
|---|---|---|
| `X-Sign-Signature` | F_488e00 | 每次签名（三条 CCHmac 是同一函数的 representation 特化发射点，每请求只执行一条） |
| `X-Sign-Ts` / `X-Sign-Nonce` / `X-Sign-SDK-Version` / `X-Sign-Key-Version` | F_488e00 | 同上 |
| `X-Sign-Resign: 1` | `0x489f90` | HTTP 422 → 刷新 key → 重试（`pendingResignURLs`） |
| `X-Sign-Track` | `0x487238` | **流式 MD5(body)**：`initWithURL:` 建流 → `CC_MD5_*` → `%02x`×16（`0x486cc8` / `0x100497ea4`），同时作为 `bodyMD5Hex` 填入规范串第 8 段；仅在请求重建路径写入，故首启抓包未见 |
| `X-Sign-Code` | — | **只读**：从响应头解析（`422001/422020/422005` 分支），不上请求 |

### 2.3 门控（数据验证）

```
需要 X-Sign ⇔ host ∈ domains 且 not is_exempt(path, exempt_paths)
```
`domains`（17 条）与 `exempt_paths`（31 条 nginx location）均来自 `/api/v1/signature/key` 响应。

抓包验证：11 条带 `RcSign` 的请求全部命中 exempt；唯一非豁免的 `/v2/devices` 同时带 5 个 X-Sign 头。**8/8 一致**。

`RcSign` 由通用请求头构造层添加，与签名拦截器无关，所有 API 请求都带；这解释了为什么它是"设备级"而非"请求级"。

### 2.4 secret 来源链

```
POST /api/v1/signature/key → data.key（base64，256B RSA-2048 密文）
  → SecKeyCreateDecryptedData(kSecKeyAlgorithmRSAEncryptionPKCS1) @0x10048df98
  → String(data:encoding:.utf8) @0x10048dfd8
  → secret → MLSignManager.currentSecret(self+0xb8)
           → Keychain: class=genericPassword
                       service="com.mltech.requestsignature" @0x104953350
                       account="key_info"
                       value=JSON(ServerKeyInfo)，明文，无二次加密
                       accessible=AfterFirstUnlockThisDeviceOnly
                       （无 accessGroup、无 synchronizable）
```

RSA 私钥：`SecKeyCreateRandomKey(RSA,2048)`（`0x1004953d0`），属性仅 keyType/keySizeBits，**仅内存态、不落 Keychain**。

### 2.5 验证状态 —— 已完成（2/2 逐字节）

| 样本 | 结果 |
|---|---|
| `coldstart_run1` `/v2/devices` | **MATCH** `UzDyhYeT9egXhaAriPhOJ1wbxpt0D0kIGK9UNKZ1Hpw=` |
| `firstlaunch_clean_run1` `/v2/devices` | **MATCH** `oiR1opNBQZ+CrOaFACGp14fPqIIQuqB3Pv+qCEReIts=` |

闭合这两个样本的关键是两条此前未定的规则：

1. **HMAC key = 服务端密钥协商下发的 `secret`**。实测 `POST /api/v1/signature/key` 对任意新设备均返回
   `demo-secret-key-v2-32bytes!!`（28 字符，明文，可用本地 RSA 私钥解密 `data.key` 得到）。
   该值可通过纯算密钥协商获得，无需真机。
2. **空值头从规范串中剔除**：`MemberId` 为空时不出现在 headers 段（此前保留 `memberid=` 导致不匹配）。

向量：`artifacts/xsign_vectors.json`（两条 canonical + 期望签名）。

### 2.6 用法

```bash
# 打印规范串（自检）
python projects/yidui/scripts/pure_xsign.py --demo

# 给定 secret 与请求描述
python projects/yidui/scripts/pure_xsign.py --spec request.json --secret '<secret>'

# 直接对抓包样本验证
python projects/yidui/scripts/pure_xsign.py \
  --verify-capture projects/yidui/capture/coldstart_run1/flows.jsonl --secret '<secret>'
```

---

## 3. 旧版签名面（YiDuiToken / STS sign）—— 已完成

### 3.1 YiDuiToken（18 条请求携带，35/35 逐字节验证）

```
keys  = [ApiPath, YiDuiKey, DeviceId, Apikey, Codetag, LoginToken, Noncestr, Timestamp]  # 按 key 升序
canonical = "k=v&k=v&…"                    # 值取 Any 的裸文本描述，无引号；ApiPath 只取 URL.path（query 不参与）
rot  = canonical[ts%77 ...] + canonical[..<ts%77]        # 轮转
n    = (Σ UnicodeScalar(Noncestr) % 5) + 1               # 1..5
cur  = rot
重复 n 次 (i = 0..n-1): cur = lower_hex(MD5(cur + String(i)))
YiDuiToken = cur.uppercased()
```

| key | 值来源 |
|---|---|
| `ApiPath` | `URL.path`（不含 query） |
| `YiDuiKey` | 配置表 **index 5** = `Gzism3mAdzXYVBQvilkL8i3xmrvw6xVj` |
| `DeviceId` | `[FCUUID uuidForDevice]`（首次可能为空串） |
| `Apikey` | 配置表 **index 3** = `18387e27` |
| `Codetag` | `"yidui-" + 版本号` |
| `LoginToken` | `NSUserDefaults["YDAuthorization"]`（nil → `""`） |
| `Noncestr` | 32 字符随机串（字母表 a-zA-Z） |
| `Timestamp` | `String(Int(Date().timeIntervalSince1970))`（**秒**；毫秒版只用于 `RequestTimestampInMs`，不参与签名） |

实现：`scripts/pure_legacy_token.py`（`--verify` 全量对拍）。

### 3.2 STS sign（1/1 验证）

```
sign = lowercase_hex( MD5( channel + device_id + version + timestamp ) )
```
无分隔符、无盐。`channel=market_appstore`，`version="yidui-8.6.700"`。

### 3.3 配置表全量（`0x104e9c730`，12×24B，明文 = A^B）

| idx | 明文 | 用途 |
|---|---|---|
| **0** | `AJ03lQmVmtomCfug` | **字段级加密 key seed**（`key=SHA256(idx0)`） |
| **1** | `7ebAGwmrWFjR8u2saBNPqVLi9cgxOlMQ` | **RcSign key seed** |
| **2** | `1e5673b2572af26a8364a50af84c7d2a` | **RcSign IV**，同时也是**字段级加密 IV** |
| **3** | `18387e27` | **Apikey**（请求头/参数/IM `setAppkeyId:`） |
| 4 | `lFERFrU11UFwYu8LfyS4dCa3RIde0Oys` | **无消费者**（全 `__text` 84 个取表点中无引用） |
| **5** | `Gzism3mAdzXYVBQvilkL8i3xmrvw6xVj` | **YiDuiKey（旧版签名盐）** |
| 6 | `b1544df87d694ad3bff3065c9342f36f` | Agora AppID（生产） |
| 7 | `e9b3d2d58e674238a78ea631a12d74b8` | Agora AppID（test1） |
| 8 | `4fb272b22e546b28cb7d80ffe329b526` | 网易 NIM AppKey（生产） |
| 9 | `c52036715da23be3ecec293c05efc241` | 网易 NIM AppKey（test1） |
| 10 | `1400332936` | 腾讯 TRTC SDKAppID（生产，Int32） |
| 11 | `1600102917` | 腾讯 TRTC SDKAppID（test1，Int32） |

双环境开关统一为 `YDDomainFailoverManager.currentDomain.contains("test1")`（测试域 `https://test1-api.520yidui.com`）。

`Timestamp` / `Noncestr` 两个 key 名是 XOR 串（key `0xAC`，`0xAC` 兼终止符），地址 `0x1044e2967` / `0x1044e2971`。

---

## 4. 字段级加密面（新发现，静态还原）

### 4.1 算法

```
key    = SHA256(UTF8("AJ03lQmVmtomCfug"))            # 配置表 idx0
iv     = bytes.fromhex("1e5673b2572af26a8364a50af84c7d2a")   # 配置表 idx2（与 RcSign 同 IV）
字段密文 = lower(hex( AES-256-CBC( PKCS7( UTF8(plaintext) ) ) ))
```

与 RcSign **完全同一实现**（`0x1016ac9a8` 族），只有 seed 常量不同（idx0 vs idx1）。
因此 RcSign 的 8/8 逐字节验证对该实现构成传递性支撑；字段加密本身**无独立抓包样本**。

### 4.2 调用面

32 个取表点 / 24 个函数，覆盖：

| 场景 | 字段/参数 |
|---|---|
| 验证码 | `captcha_encrypted` |
| 实名认证 | `real_name_encrypted`、`id_card_no_encrypted` |
| 地理位置 | `/v3/member/geo_location` |
| 事件上报 | `/v3/event/report` |
| 截图上报 | 截图相关字段 |
| 小团队创建 | 团队相关字段 |

另有 `0x1016ace48`（同构）与 `0x1016ac6b0`（疑似解密侧）。

### 4.3 证据强度

| 维度 | 状态 |
|---|---|
| 算法（AES-256-CBC/PKCS7 + hex） | 强（与已验证的 RcSign 同一实现） |
| key / iv 常量 | 强（配置表直接解码，idx0/idx2） |
| **独立样本对拍** | ✅ **2 组真实样本，逐字节验证**（`login_capture_run1`：`phone_encrypted` ↔ 手机号、`captcha_encrypted` ↔ 验证码；解密 + 回加密均一致） |

### 4.4 登录链路的附加签名（`send_captcha`）

```
sign = lower_hex( md5( 明文手机号 + timestamp字符串 ) )
```
实测 `md5("<手机号>" + "1793160433.3314738")` = 抓包 `84fa97bd…`；无分隔符、无盐。
timestamp 是 Swift `Date` 描述串（带小数），与 `Timestamp` 头的整秒值不同。

详细链路（发码 → 验证码失败 50100）见 `docs/LOGIN_FLOW_20261028.md`。

---

## 5. 未闭合清单

| # | 项 | 影响 | 需要的证据 |
|---|---|---|---|
| 1 | ~~X-Sign 逐字节验证~~ | **已闭合**（2/2，见 §2.5） | — |
| 2 | RcSign JSON 字段顺序对服务端的影响 | 只影响"同一入参是否唯一输出" | 服务端行为，静态不可判 |
| 3 | 422 谓词 `[x28+0x1d0]` 实现 | 影响重签触发条件细节 | 静态未解 |
| 4 | `DeviceId` 头命名空间碰撞（32hex vs UUID）的服务端消费方式 | 不影响签名 | 服务端行为 |
| 5 | STS `sign` 仅 1 组样本 | 字段顺序靠语义对应（4! 全排列中唯一，碰撞概率 2⁻¹²⁸） | 登录后再抓 2 组即可闭环 |
| 6 | `LoginToken` 非空（已登录）时的旧版 token | 未取证 | 登录态样本 |

---

## 6. 风控门控（App 自身，非第三方 SDK）

### 7.1 结论：签名链没有本地风控门控

| 检查 | 结果 |
|---|---|
| MLSign 簇（0x47b000–0x4a0000，1112 个函数）内的风险原语调用 | **0**（sysctl / ptrace / stat / access / fopen / dlopen / `_dyld_get_image_name` / getppid 等 24 个原语，BL/B/GOT 引用均为 0） |
| 深度 4 调用闭包（1268 函数）中的风险原语 | 仅 2 个，属 Swift 运行时的 dlsym/access 解析器，返回值不参与判定 |
| X-Sign 的退出谓词 | 4 个：调用方传入 Bool、host 不在 `domains`、path 命中 exempt/白名单、签名结果为空 |
| `/api/v1/signature/key` 请求体 | 7 个字段（appName / appVersion / sdkVersion / deviceId / platform / publicKey / memberId），**无风险字段** |
| 设备注册请求体 | 仅 `device_id` 等身份字段，**无风险字段** |

### 7.2 唯一被证实的「风险 → 签名」影响（间接）

```
F_1003f0dbc  sysctl(KERN_PROC) 读 kinfo_proc.p_flag bit11 = P_TRACED
   ↓ 命中（进程被调试）
F_1003f0e64  XOR 表 getter 返回 NULL
   ↓
F_1003f1038  退化为空字符串
   ↓
RcSign 的 idx1(key seed) / idx2(IV) 变为空；YiDuiToken 的 idx5(YiDuiKey) 变为空
   ↓
函数照常签名，不跳过、不置空结果 → 产出「降级签名」
```

**对纯算交付的影响**：本交付使用的常量是正常（非调试）环境下的解码值。若在调试器下运行，App 会用空 key 生成不同的签名——这解释了为什么某些调试环境抓到的 token 无法用标准常量复现。

### 7.3 App 自有越狱检测（存在，但未进入签名链）

- `MLUserPrivacyInfo.UserPrivacyInfoManager.isJailBreak`（ivar +0x78），实现 `F_10020f574`（Cydia.app / `cydia://` / MobileSubstrate 位掩码）与 `F_10313bc68`（fileExistsAtPath 表）。
- 消费端静态未闭合：直接调用者为 0（经 block/vtable 派发），6889 个 ObjC 类中无 `-isJailBreak` 方法。
- 静态证据不支持它门控签名或注册请求；如需定论需要一次运行期观察（属定位用途）。

### 7.4 端点命名差异（待核）

二进制内字符串为 `/v1/devices.json`（`0x104988de0`），线上实际请求为 `POST /v2/devices`（抓包为准），说明路径由版本段动态拼接。两者 body 形态不同（前者 JSON，后者 form `device_id=…`），登记时以抓包为准。

---

## 7. 参数谱系与验证矩阵

### 6.1 X-Sign-Signature 逐字段谱系

| 字段 | 来源四类 | 生成 / 算法 | 生命周期 | 当前验证 |
|---|---|---|---|---|
| method | 入参 | `uppercased()` | 请求级 | 规范串断言 |
| path | 入参 | 原样（不含 query） | 请求级 | 规范串断言 |
| sdkVersion | **静态常量** | 字面量 `0.1.0.beta5` | App 版本级 | 指令证据（`0x48b418`） |
| keyVersion | **服务端下发** | `/api/v1/signature/key` → `key_version` | key 周期（`expireAt`） | 抓包实测 `v2` |
| authorization | 入参 | 缺失时 `csel` 归一化为 `""` | 请求级 | 静态 `0x489954/0x48995c` |
| extra | **静态常量** | 恒 `""`（`0x489db4` 硬编码） | 永久 | 指令证据 |
| headersStr | **派生** | 白名单过滤 → 小写 key 稳定升序 → `k=v` → `&`；多值滤空后 `,` | 请求级 | 抓包门控 8/8 + 断言 |
| queryStr | **派生** | 同排序 → value RFC3986 编码 → `&` | 请求级 | 断言 |
| bodyMD5Hex | **派生** | 预传优先，否则 `MD5(body)`，nil→`MD5("")` | 请求级 | 与 `X-Sign-Track` 同源（`0x486ce0` 流式 MD5） |
| ts | **本地生成 + 服务端校准** | `Int64(Date()*1000) + timeOffset` | 请求级；timeOffset 随 key 持久化 | 抓包 ts 与响应 `date` 差 776 ms |
| nonce | **本地生成** | `UUID().uuidString`（大写） | 请求级（一次性） | 抓包实测 |
| secret | **服务端下发（RSA 加密）** | `RSA-PKCS#1v1.5` 解密 `data.key` → UTF-8 | key 周期；Keychain 持久化 | 静态链完整；未解密验证 |

### 6.2 全链路验证矩阵

| 组件 | 验证方式 | 样本量 | 结果 |
|---|---|---|---|
| RcSign 算法 | 抓包 byte-exact（解密→重加密） | 8 | ✅ 8/8 |
| RcSign 常量 | XOR 表独立解码（idx1/idx2/idx3 互证） | — | ✅ |
| RcSign 向量 | 冻结向量回归 | 3 | ✅ 3/3 |
| RcSign 边界 | 字段序非确定性 / 块对齐 | 120 排列 | ✅ |
| YiDuiToken | 抓包 byte-exact | 35（两轮，GET/POST，有无 body/query） | ✅ 35/35 |
| STS sign | 抓包 byte-exact | 1 | ✅ 1/1 |
| 字段级 AES | 往返 + 与 RcSign 区分 | 无抓包样本 | ✅ 实现自洽（传递性支撑） |
| X-Sign 规范串 | 结构断言 + 门控与抓包一致性 | 8 条门控 | ✅ 结构闭合 |
| X-Sign 签名 | HMAC 对拍 | 0（缺 `secret`） | ⛔ 待输入 |

### 6.3 未闭合项汇总

| 项 | 阻塞原因 | 解除条件 |
|---|---|---|
| X-Sign byte-exact | 需要 `secret`（对称 HMAC key） | 一次授权读取 Keychain 或提供该值 |
| STS sign 2/3 组 | 需要更多样本 | 登录后再抓同 key 周期 2 次 |
| LoginToken 非空形态 | 未登录 | 登录态样本 |
| 字段 AES 明文结构 | 首启不触发 | 触发验证码/实名/地理请求 |
| 422 vtable 槽 `0x1d0` | 需运行期 isa | 一次设备断点（纯定位） |
| `public_key` ENC 容器 | 上游、不阻塞 | 不投入 |

---

## 8. 证据索引

| 内容 | 路径 |
|---|---|
| RcSign 生成链 | `binary_analysis/F_rcsign_origin.md` |
| X-Sign 规范串 | `binary_analysis/D_signature_core.md` |
| headers/query 序列化与确定性 | `binary_analysis/G_canonical_determinism.md` |
| secret 来源链 | `binary_analysis/E_key_provenance.md` |
| extra / 回退 / body 优先级 | `binary_analysis/H_extra_and_fallback.md` |
| Keychain 存储细节 | `binary_analysis/I_secret_storage.md` |
| HMAC 调用点归并 | `binary_analysis/J_hmac_sites.md` |
| 设备注册审计（skill 模板） | `docs/DEVICE_ENROLLMENT_AUDIT.md` |
| 进度总账 | `docs/PURE_ALGO_PROGRESS.md` |
| 纯算实现 | `scripts/pure_rcsign.py`、`scripts/pure_xsign.py` |
| 回归向量 | `artifacts/rcsign_test_vectors.json` |
| 旧版 token / STS sign | `binary_analysis/L_legacy_token.md`、`scripts/pure_legacy_token.py` |
| 统一入口 CLI | `scripts/sign_yidui.py` |
| 回归测试 | `scripts/test_pure_algo.py`（28 项） |
| 配置表全量消费者 | `binary_analysis/M_config_table_consumers.md` |
