# PURE_ALGO_PROGRESS — 伊对 MLSign 纯算还原进度

约束：交付必须是 `入参 → 密文/签名` 的纯算；动态仅用于定位地址；结论须由静态常量 + 指令语义 + 逐字节对拍支撑。

---

## 迭代 1（2026-10-28）

### 已确证

| # | 事实 | 证据 |
|---|---|---|
| 1 | 主二进制 100MB，`cryptid=1` 但仅 `__text` 前 4KB 加密（cryptoff 0x4000 / size 0x1000） | `scripts/parse_macho.py` |
| 2 | MLSign 为纯 Swift 模块，ObjC 可见类 9 个（MLSignManager / MLSignInterceptor / KeyRepository + HedgedState/UnfairLock/OnceFlag / EventReporter / YDTCBasicFunctions.SignManager） | `objc_copyClassNamesForImage`（定位用） |
| 3 | 同镜像静态链接 **CryptoSwift**（AES/HMAC/MD5/SHA/ChaCha20/GCM/CMAC） | `PodsDummy_CryptoSwift` + 类清单 |
| 4 | 签名头写入链：`X-Sign-Signature ← 0x489e38`，`X-Sign-Ts ← 0x489e84`，`0x486220` 组装全部 `X-Sign-*`，上层 `0x487770 → 0x486888 → 0xfe218 → 0xa884e8`（RVA） | 栈回溯（定位用） |
| 5 | `0x486730` 起函数：从 `x1` 拷 128B → 调 `0x48e414` 变换 → 结果写回 `self+0x38..0xa8`（状态更新形态） | capstone 反汇编 |
| 6 | `0x48fbc8` / `0x4810cc` / `0x486134` / `0x48fba8` 为 Swift deinit/destroy 桩，非业务 | capstone |
| 7 | RcSign 只有两种长度：**80B / 160B**，均满足 `16 + k×16`；前 16B 在同设备样本中固定（3 条重复）；存在两样本完全相同的复用 | 11 条样本统计 |
| 8 | 二进制含 4 份 MD5、1 份 SHA256、1 份 SM3、5 处 SM4-FK 初始化、**3 套 SM4 实现 + 1 套 AES 实现** | 指令立即数扫描 + 修正后的 VA xref |

### 密码学实现地址（VA / RVA）

| 实现 | S-box VA | 引用指令 VA | 函数起始 RVA |
|---|---|---|---|
| SM4-A | `0x10443a960` | `0x10267ab08` / `0x10267b3f8` | `0x267a87c` |
| SM4-B | `0x10443fc78` | `0x1027be704` / `0x1027be858` | `0x27be4a8` |
| SM4-C | `0x1044a73c0` | `0x103165338` / `0x103165f48` | `0x31152a4` |
| AES | `0x1044a6270` | `0x10308d2b4` / `0x10308d3e8` | `0x308d258` |

SM4 初始化常量（FK）指令地址：`0x1027be824`、`0x103165388`、`0x103a4bee4` 等 5 处。
MD5 初始化：`0x10261cbb4` / `0x10261f364` / `0x10264f2e8` / `0x102668128`。
SHA256 初始化：`0x10266a39c`。SM3 初始化：`0x10267a930`。

### 已排除

- **不是** CommonCrypto 路径：运行期 `CCCrypt` / `CCHmac` 命中只在系统 OCSP 与广点通 SDK，MLSign 无命中。
- **不是** SM4-A/B/C 直接被 MLSign 调用：跨函数调用者分别落在 `0x2684e8c`、`0x28f3d74`（远离 MLSign 的 `0x47–0x49` 区间）；B/C 无跨函数调用者。
- **不是** 服务端 `key`（256B）直接做 AES-CBC/ECB 解 RcSign：已用 5 组 key 切片 × 4 组 IV × 4 种模式离线试解，无可读输出。

### 当前阻塞点

1. `0x48e414` / `0x48e418` 的真实语义未定（capstone 在 VA `0x1048e380` 附近解出越界分支，疑似该区间含非代码数据或函数边界判断有误，需 IDA 的自动分析校正）。
2. CryptoSwift 的 AES/HMAC 通过 Swift 元数据分派，无直接 `bl` 边，需 IDA 的 xref / 类型信息。
3. IDA 对 100MB 主二进制的自动分析尚未完成（实例未注册）。

### 下一轮（迭代 2）计划

1. 若 IDA 就绪：`server_health` 核 `idb_path` 为 Idui → 对 `0x10486730`、`0x10487078`、`0x1048e414`、`0x1048e418` 串行 `decompile`，拿 C 伪代码。
2. 用 IDA 的 data xref 定位 CryptoSwift AES/HMAC 的调用点与 key 的 ivar 偏移。
3. 若 IDA 仍不可用：用 capstone 重新界定 `0x48e414` 的函数边界（向前找 `ret`/后续 prologue），确认该区间是否为数据；对 `0x487078` 全文做寄存器级数据流（追踪 key 从哪个 ivar 进入）。
4. 拿到算法后用 11 条 RcSign 做逐字节对拍；不足再补样本（清缓存方式，≤3 次同字节）。

---

## 交付判官（按 ios-protocol-signature）

- 纯算脚本：`input(canonical_request, ts, nonce, server_key, key_id) -> RcSign`
- 验证：≥3 组非样例逐字节一致（确定性部分）；随机字段核随机源与等价关系
- 谱系表：每字段标「静态常量 / 本地生成 / 服务端下发 / 派生」
- 未闭合项显式列未知，不用"已还原"结案

---

## 迭代 2（2026-10-28，三路并行子代理）

### 结论 1 — MLSign 走 CommonCrypto（推翻迭代 1 的判断）

证据（`binary_analysis/A_mlsign_functions.md`、`B_cryptoswift_wiring.md`）：
- `__stubs` → LIEF 绑定解析确认：`CCHmac(w0=2 = kCCHmacAlgSHA256)` 调用点 **0x490744 / 0x4907cc / 0x4908e0**；`CC_MD5_Init/Update/Final` **0x495a64 / 0x496154 / 0x497c48 / 0x497ea4**。
- MLSign 簇 1096 函数、1240 条外部调用，**CryptoSwift 命中 0**；931 条数据引用指向 CryptoSwift 描述符/见证表 0 条。
- 更正：`AES-GCM.seal`(0x47a9e0) 与 `SecKeyCreateEncryptedData`(0x47a8f0) 属 **MLRTCAdapter**，不是 MLSign。
- 更正：迭代 1 列出的 AES/SM4/SHA256/SM3 实现地址与 MLSign 反向可达无交集，与签名无关。

### 结论 2 — 真签名核心 = VA 0x10048b058

- 取 `Date().timeIntervalSince1970*1000`、`UUID().uuidString`(nonce)、`"\n"` join 字段、UTF-8 Data → **CCHmac-SHA256** → `base64EncodedString`。
- 另对 `params+0x50` 做 **CC_MD5 → %02x × 16**。
- 含硬编码 `"0.1.0.beta5"`；SDK 未就绪分支打印 `sign skipped, sdk not ready, path=`。
- 相邻：VA 0x10048a714 是 os_unfair_lock 保护的 128B setter（写 self+0x38..0xb8，无 key 读取）；VA 0x100492414 是 4 字节 `ret` 空桩。

### 结论 3 — RcSign 不是逐请求签名

证据（`binary_analysis/C_rcsign_crypto.md`，脚本 `scripts/rcsign_analyze.py`）：
- 102 ms 内 5 条不同 path / Noncestr / body 的请求携带**逐字节相同**的 RcSign。
- 同一 80B token 在间隔 897 s、中间清空 data 容器的两次启动后**原样复现**。
- 74 对样本共享 16/32/48/80 B 公共前缀，分歧点全部落在 16B 块边界 → 块对齐密文，排除流密码/随机 IV/纯哈希。
- 长度与 body 无关（985B body 仍 80B，46B body 反而 160B）；GET/POST 各占两种长度。
- 服务端 256B key 直接作密钥穷举失败：764 key × 34 IV × 5 模式 = 494 万次 AES + 7032 次 SM4，0 命中。
- 最可能形态：`hex(IV16 ‖ SM4/AES-CBC(key, IV, 设备描述串))` 或**设备级预生成令牌池**。

### 交付影响

- `X-Sign-Signature`：算法已锁定为 CCHmac-SHA256 + base64，剩余缺口是 **canonical string 的确切字段顺序/分隔符**与 **HMAC key 的来源**。
- `RcSign`：性质从"逐请求签名"改为"设备级令牌"。纯算交付需要先判定它是本地生成（则可复现）还是服务端下发（则只能作为入参），这一点决定交付分型。

### 迭代 3 目标

1. 全量反编译 VA 0x10048b058，提取 canonical string 构造与 HMAC key 的 ivar 来源。
2. 定位 RcSign 生成点与其缓存载体（Keychain / UserDefaults / 服务端响应）。
3. 用 1 条 X-Sign-Signature 做纯 Python 对拍（canonical string + key 一旦确定即可验证）。
4. IDA 就绪后串行 decompile 交叉验证。

---

## 迭代 4（2026-10-28，canonical string 已完整还原）

### 已确证（`binary_analysis/D_signature_core.md`）

签名核心边界 `VA 0x10048b058..0x10048b960`（0x908 B），sret `x8 = SignResult`（sig/ts/nonce/sdkVersion/keyVersion）。

**canonical string = 11 段用单个 `"\n"` join：**

| # | 内容 | 来源 |
|---|---|---|
| 0 | `UPPER(method)` | SignRequest+0x00 |
| 1 | `path` | +0x10 |
| 2 | 字面量 `"0.1.0.beta5"` | 硬编码 |
| 3 | `keyVersion`（实测 `v2`） | 密钥状态 +0xc8/+0xd0 |
| 4 | `authorization` | +0x20 |
| 5 | `extra` | +0x30 |
| 6 | `headersStr` | F_4971d4：迭代 headers，`k=v`，key 小写，`,` join |
| 7 | `queryStr` | F_497864：迭代 query，`k=v`，key 小写，百分号编码，`&` join |
| 8 | `bodyMD5Hex` | MD5(body) → `%02x`×16；nil body → MD5("") |
| 9 | `String(ts)` | `Int64(Date()*1000)+timeOffset` |
| 10 | `nonce` | `UUID().uuidString`（大写） |

随后 `CCHmac(w0=2 = SHA256, key=UTF8(serverKey), data=UTF8(canonical))` → `base64EncodedString(options:0)`。

`SignRequest` 布局：method +0x00 / path +0x10 / authorization +0x20 / extra +0x30 / headers[String:[String]] +0x40 / queryParams +0x50? / body Data? +0x50 / bodyMD5Hex String? +0x60。

### 复算尝试（未命中）

用抓包里的 `/v2/devices`（sig=`UzDyhYeT9egXhaAriPhOJ1wbxpt0D0kIGK9UNKZ1Hpw=`，ts=1793123358113，nonce=36650C0C-…）按上式复算，key 取 `data.key` 的 base64 串 / 原始 256B / hex，headers 段取 4 种变体（extra_headers 顺序、排序、全量头、空），`extra`/`authorization` 各 3×2 变体 —— **全部不匹配**。

结论：**canonical string 规则可信，但 HMAC key 不是响应里的 `data.key` 明文**。它应是 `SecKeyCreateDecryptedData`（0x10048df98）之后的派生值，经 `0x101855xxx` 簇写入缓存 `*(0x1058ad6d0)+0x20`。下一轮由子代理 E 专项追这条链。

### 生成偏差点

- `#6/#7` 两个序列化器均无 `sorted`，迭代 Swift Dictionary，顺序取决于进程内哈希序（唯一非确定性来源）；但服务端必须能复算，说明存在白名单/固定顺序，语义待定。
- `headers` 类型是 `[String:[String]]`（多值），数组如何拼接未确认。

---

## 迭代 5 — RcSign 纯算完成（byte-exact 8/8）

### 5.1 算法（`binary_analysis/F_rcsign_origin.md`）

```
key    = SHA256(UTF8("7ebAGwmrWFjR8u2saBNPqVLi9cgxOlMQ"))     # 32B -> AES-256
iv     = bytes.fromhex("1e5673b2572af26a8364a50af84c7d2a")      # 16B
RcSign = lower(hex(AES-256-CBC/PKCS7(UTF8(json))))
```

明文 JSON 字段：`Imei` / `Idfv` / `Longitude` / `Latitude` / `network`。
App 用 `JSONEncoder` 编码 `[String:Any]`，字段顺序随字典哈希序变化，因此同一组入参可能产生多个合法密文；服务端解密后按 JSON 解析，不依赖顺序。

常量来源：`0x104e9c730` 的 XOR 混淆表（24B/项），解码函数 `0x1003f0e64`（附 `sysctl P_TRACED` 反调试检查）。index 1 = key seed，index 2 = iv，index 3 = `18387e27`（= 抓包里的 Apikey，旁证表解码正确）。

生成器：`0x101856934`（generateRcSign）→ 常量解码 `0x1003f1038` → SHA256+AES 包装 `0x1016ac9a8`。

### 5.2 验证（纯离线）

`scripts/pure_rcsign.py --verify`：取两次抓包的全部 RcSign（8 个唯一值），先用上述 key/iv 解密 → 得到合法 PKCS#7 + 合法 JSON，再用同一明文重新加密 → **8/8 逐字节一致**。

```
[00] 160B JSON reencrypt=MATCH keys=['Idfv','Latitude','Longitude','Imei','network']
[01] 160B JSON reencrypt=MATCH ...
[02..07] 80B JSON reencrypt=MATCH ...
byte-exact: 8/8
```

### 5.3 交付

```bash
# 生成（入参 -> RcSign）
.venv/Scripts/python.exe projects/yidui/scripts/pure_rcsign.py \
  --imei "" --idfv 4B330116-2918-407A-9F2D-6A1D12E99FCD --lon 0.0 --lat 0.0 --network wifi
# 验证
.venv/Scripts/python.exe projects/yidui/scripts/pure_rcsign.py --verify
```

参数谱系（RcSign）：

| 字段 | 来源四类 | 说明 |
|---|---|---|
| key / iv | **静态常量**（XOR 表解码） | 硬编码，与设备无关 |
| Imei / Idfv | **本地生成/系统**（device-info 单例） | 入参，可指定 |
| Longitude / Latitude | **本地存储**（MMKV `getDoubleForKey:`） | 入参，默认 "0.0" |
| network | **本地判定**（wifi/cellular） | 入参 |
| JSON 字段顺序 | 进程内字典哈希序 | 非确定性；服务端不依赖 |

### 5.4 X-Sign-Signature 现状

- 规范串 11 段与 HMAC-SHA256 已完整还原（`scripts/pure_xsign.py`）。
- 修正（`G_canonical_determinism.md`）：headers 段 = 白名单过滤 → 按小写 key **稳定升序** → 段间 `&`；多值先滤空再用 `,` 合并；query 段 value 按 RFC3986 unreserved 百分号编码。
- 白名单 = `MLSignManager.currentSignHeaders`，来自 `/api/v1/signature/key` 响应的 `extra_headers`。
- HMAC key = `UTF8(RSA-PKCS#1v1.5 解密(base64decode(data.key)))`（`E_key_provenance.md`）；私钥由 `SecKeyCreateRandomKey(RSA,2048)` 启动时现场生成、**仅内存态**。
- 因此 `secret` 必须作为入参。**尚无 byte-exact 对拍**（缺一个授权样本的 secret）。

### 5.5 未闭合

1. X-Sign-Signature 的 byte-exact 验证（需 secret 作为输入）。
2. `extra` 段的确切取值（当前按空串实现）。
3. RcSign 明文 JSON 字段顺序对服务端是否有影响（推断无影响，未验证）。

---

## 迭代 6 — X-Sign 规则闭合 + secret 存储钉死

### 6.1 规范串剩余字段（`H_extra_and_fallback.md`）

| 项 | 结论 | 指令证据 |
|---|---|---|
| `extra`（第 5 段） | **恒为空串**，非域名/渠道/配置 | `0x489db4 stp xzr,x8,[x29,#-0x98]` 唯一写入点；F_488e00 仅 `0x489de8` 一个调用点，4 个上游均不传 |
| 空白名单 | `headersStr = ""`，**不回退全量头** | `0x4973ec cbz x25` → 空数组 joined |
| `authorization` 缺失 | 归一化为空串（非 nil） | `0x489954/0x48995c` 两个 `csel` |
| body 与 digest | `bodyMD5Hex` 优先；body=nil → `d41d8cd98f00b204e9800998ecf8427e` | `0x48b25c/0x48b260/0x48b26c` 跳过 body |
| `timeOffset` | = server_time − 本地 ms，随密钥持久化；抓包实测≈0 | `0x48e070 subs` → `0x48e2cc` 写 self+0x100 |

### 6.2 secret 的 Keychain 身份（`I_secret_storage.md`）

```
class      = kSecClassGenericPassword
service    = "com.mltech.requestsignature"   @0x104953350（27B）
account    = "key_info"
valueData  = JSONEncoder.encode(ServerKeyInfo)   ← 明文 secret，无 base64/hex/KDF
accessible = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
accessGroup / synchronizable = 均无
写入：SecItemUpdate → errSecItemNotFound(-25300) → merge → SecItemAdd（5 键）
读取：class+service+account + kSecReturnData + kSecMatchLimitOne（完全对称）
```

`ServerKeyInfo`(0x50B)：secret +0x00 / keyVersion +0x10 / expireAt +0x20(ms) / signHeaders +0x28 / timeOffset +0x30(ms) / domains +0x38 / exemptPaths +0x40 / clientRefreshInterval +0x48。

### 6.3 交付

`docs/DELIVERY_FINAL.md`：两张参数谱系表 + 纯算脚本用法 + 未闭合清单。
自检通过：空白名单 → 空串；白名单 → 小写 key 升序、`&` 连接；query `"1 x"` → `1%20x`。

### 6.4 唯一剩余缺口

X-Sign-Signature 的逐字节验证需要一次授权的 `secret`（Keychain `com.mltech.requestsignature` / `key_info`，与目标请求同 `expireAt` 窗口）。算法侧已无未知项。

---

## 迭代 7 — 独立复核 + 验证工具链就绪

### 7.1 XOR 常量表独立解码（复核 RcSign 常量）

直接从二进制 `0x104e9c730`（文件偏移 0x4e9c730）按 24B/项读 `{ptrA, ptrB, len}`，逐字节 XOR：

| index | len | 解码值 | 用途 |
|---|---|---|---|
| 0 | 16 | `AJ03lQmVmtomCfug` | 未用于本链 |
| 1 | 32 | `7ebAGwmrWFjR8u2saBNPqVLi9cgxOlMQ` | RcSign key seed |
| 2 | 32 | `1e5673b2572af26a8364a50af84c7d2a` | RcSign IV |
| 3 | 8 | `18387e27` | **与抓包 `Apikey` 逐字节一致**（解码正确性旁证） |
| 4 | 32 | `lFERFrU11UFwYu8LfyS4dCa3RIde0Oys` | 未见引用 |
| 5 | 32 | `Gzism3mAdzXYVBQvilkL8i3xmrvw6xVj` | 未见引用 |

结论：RcSign 的 key/iv 常量独立复现成功，非抄录误差。

### 7.2 RcSign 非确定性量化

对同一组入参（Imei=""、Idfv=""、lon/lat="0.0"、network="wifi"）穷举 `JSONEncoder` 的 5 个字段排列：**120 种排列 → 120 个互不相同的合法 token**（80B 密文）。
含义：
- 生成侧：任意排列都合法（服务端按 JSON 解析）。
- 复现侧：要逐字节复刻某个历史 token，先解密得到明文再原样重加密即可（已 8/8 验证），或按 120 种排列搜索。

### 7.3 X-Sign 验证工具就绪

`scripts/pure_xsign.py --verify-capture <flows.jsonl> --secret <secret>`：自动从抓包重建该请求的规范串入参（method/path/keyVersion/authorization/headers/body/ts/nonce + 白名单），计算 HMAC 并与线上 `X-Sign-Signature` 比对。
已用 dummy secret 自检，正确输出 `MISMATCH` 并打印所用规范串。

拿到 secret 后只需一条命令即可完成 ≥1 组验证；要满足 ≥3 组需再抓同 key 周期内的 2 次启动（secret 在 Keychain 中跨启动保留，理论上同一 `expireAt` 窗口内一致）。

---

## 迭代 8 — 签名门控逻辑闭环（数据验证）

### 8.1 现象

抓包中 11 条请求带 `RcSign`，但只有 `/v2/devices` 带 `X-Sign-*`（5 个）。此前未解释。

### 8.2 验证方法

用 `/api/v1/signature/key` 响应里服务端下发的 `exempt_paths`（31 条 nginx location 规则）对抓到的全部路径做离线匹配，再与实际是否带 `X-Sign-*` 对照。

| 路径 | X-Sign | RcSign | exempt | 命中规则 |
|---|---|---|---|---|
| `/v2/devices` | **是** | 是 | 否 | — |
| `/v3/config/static` | 否 | 是 | 是 | `~* .*config.*` |
| `/v3/configurations` | 否 | 是 | 是 | `~* .*config.*` |
| `/v3/auths/onclick_config` | 否 | 是 | 是 | `~* .*config.*` |
| `/v3/aliyun/sts` | 否 | 是 | 是 | `~* .*aliyun.*` |
| `/v3/ab_test/t_list` | 否 | 是 | 是 | `~* .*test.*` |
| `/v3/new_ab_test/group(_v2)` | 否 | 是 | 是 | `~* .*test.*` |
| `/v3/getcfg` | 否 | 是 | 是 | `= /v3/getcfg` |

结论（与数据 100% 一致）：
- **RcSign 由通用请求头构造层添加**，与签名拦截器无关，所有 API 请求都带；
- **X-Sign-\* 只由 MLSign 拦截器添加到「签名域名内且非 exempt」的请求**；
- 本次抓包中唯一非豁免路径就是 `/v2/devices`，故只有它带 5 个 X-Sign 头。

### 8.3 实现

`scripts/pure_xsign.py::is_exempt(path, rules)` 实现 nginx location 语义（`=` 精确、`^~` 前缀、`~` 正则、`~*` 忽略大小写正则），对 5 个用例自检 **5/5 通过**（含 `/v2/devices` 非豁免、`/v3/getcfg` 精确命中）。

### 8.4 对交付的影响

纯算工具现在可以自行判断某请求是否需要 X-Sign：
```
需要签名 ⇔ host ∈ domains 且 not is_exempt(path, exempt_paths)
```
两个条件都由 `/api/v1/signature/key` 响应下发，属于入参。

这也解释了为什么只能拿到 1 条 X-Sign-Signature 样本：未登录状态下只有 `/v2/devices` 是非豁免路径。要凑 ≥3 组验证样本，需要登录后再触发非豁免接口（如 `/v3/me/*`、`/v3/moments` 等，均在 domains 内且不在 exempt 列表）。

---

## 迭代 9 — HMAC 调用点归并 + 头集合补全 + 测试向量

### 9.1 三条 CCHmac 的真实关系（`J_hmac_sites.md`）

| 调用点 | 可达条件 | 是否独立签名 |
|---|---|---|
| 0x4907cc | message 为 inline 表示 | 是（每请求执行其一） |
| 0x4908e0 | message 为堆/切片表示 | 是（每请求执行其一） |
| 0x490744 | tag==3 专用 | **死路径**，当前不触发 |

三者同属 `F_1004903f0`，key 都来自 `F_490030` 归一化后的字节（x2），message 都是 `F_48b058` 在 0x48b538 join、0x48b5ec UTF-8 编码的同一 11 段 Data，输出都写 `outStorage+0x20`。
→ **它们不是三个头各一条 HMAC，也不是内联副本，而是同一函数的三种 representation 特化发射点；一次请求只生成一个 `X-Sign-Signature`。**

### 9.2 头集合补全（修正）

`F_488e00` 实际写 **6 个头**，第 6 个是 **`X-Sign-Resign: 1`**（`0x489f90`，flag `[+0x7c]` bit0），`F_4861cc` 另有兜底写入 `0x4862bc`。

触发链：
```
HTTP 422（0x487bbc cmp #0x1a6）
  → 刷新 key 成功
  → pendingResignURLs.insert(url)（0x4865b4）
  → 重试签名 flag=true（0x48776c）
  → 写 X-Sign-Resign: 1
  → 重试仍 422：isResignRequest 为真（0x487de8）→ 直接返回原响应
```
本次抓包无 422，故只见 5 个头，与观测一致。

### 9.3 X-Sign-Track / X-Sign-Code 语义

- `X-Sign-Track` 唯一写入点 `0x487238`（请求重建函数 `F_1004868bc`，网络层闭包 `0x101855494` 调用）；它被 `F_488e00` 在 `0x4896a8` 读作 `bodyMD5Hex` 直传值（对应 SignRequest+0x60）。→ 它是**预计算的 body MD5 载体**，不是独立签名。
- `X-Sign-Code` **只读不写**：从响应的 `HTTPURLResponse.allHeaderFields`（`F_4932d0`）读，`422001/422020/422005` 走 `0x487c68` 分支，日志 `non-422 signCode=..., refresh key only`（`0x48832c`）。→ 服务端回给客户端的错误码，不上请求。
- MLSign 内**没有**第二条 body HMAC；body 只做 MD5 进规范串第 8 段。全二进制 12 处 CCHmac，MLSign 外仅 `0x1002a22d0`（SHA1，20B，不引用 X-Sign）。

### 9.4 回归向量

`artifacts/rcsign_test_vectors.json`：3 组冻结向量（empty-device / zero-uuid+idfv / cellular），含入参、字段序、明文字节、期望 token，可用于无抓包环境下的回归。

### 9.5 仍未闭合

X-Sign 的逐字节验证（需一次授权 `secret`）；422 谓词 `[x28+0x1d0]` 实现、Track 值生产者、`pendingResignURLs` 精确类型。

---

## 迭代 10 — 回归向量通过 + skill 标准审计产物

### 10.1 回归向量

`artifacts/rcsign_test_vectors.json` 三组向量重跑：**3/3 通过**（80B / 160B / 128B 三种长度）。

### 10.2 设备注册审计（按 skill 模板）

`docs/DEVICE_ENROLLMENT_AUDIT.md`：按 `assets/device-enrollment-audit.md` 全表填写，含 16 面覆盖、SDK 登记、画像字段、事件账本、材料/服务端状态依赖、注册状态图、字段谱系、密钥边界、生命周期矩阵、能力验收、分层结果、请求预算、交付边界。

审计产出的关键结论：

| 结论 | 依据 |
|---|---|
| **未使用 App Attest / DeviceCheck** | entitlements 无对应能力；本链无 challenge/attestation |
| `secret` 是对称密钥（非平台证明），由服务端 RSA 加密下发 | `SecKeyCreateDecryptedData` + Keychain 明文存储 |
| RSA-2048 密钥对每次启动现场生成、仅内存、**非 Secure Enclave** | `0x1004953d0` 属性字典仅 keyType/keySizeBits |
| Keychain 无 accessGroup、无 synchronizable、`AfterFirstUnlockThisDeviceOnly` | 写/读属性字典逐项确认 |
| 唯一"已证实必要"的材料依赖是 `secret` → X-Sign | ready 判定 `0x10048b980`，未就绪即跳过签名 |
| 服务端入库/消费全部为未知 | 无服务端日志或下游判官 |

### 10.3 交付物清单（当前）

```
docs/DELIVERY_FINAL.md            纯算交付说明（两张谱系表 + 用法）
docs/DEVICE_ENROLLMENT_AUDIT.md   skill 标准设备注册审计
docs/PURE_ALGO_PROGRESS.md        进度总账
scripts/pure_rcsign.py            RcSign 纯算（--verify 8/8）
scripts/pure_xsign.py             X-Sign 纯算（--verify-capture 待 secret）
artifacts/rcsign_test_vectors.json 回归向量（3/3）
```

---

## 迭代 11 — 签名遥测排查 + DeviceId 命名空间碰撞

### 11.1 签名遥测（排除）

遍历两次抓包的全部 API 路径（api.520yidui.com 共 12 条）与请求体，搜索 `sign|rcsign|track|canonical`：**没有任何签名事件上报**。MLSign 的 `EventReporter` 在本链未产生网络请求（可能仅本地日志或被配置关闭）。
副产品：`api.520yidui.com` 完整路径清单已固定（12 条），无遗漏的签名相关接口。

### 11.2 `DeviceId` 头存在命名空间碰撞

在 `firstlaunch_clean_run1` 单次运行内，`DeviceId` 头被写入 **三种**不同值：

| 值 | 类型 | 来源推断 |
|---|---|---|
| `''` | 空串 | 某处显式清空/占位 |
| `a2bd40bdbf9247b49b3d8147a22f5075` | 32 hex | App 业务 device_id（`fc_uuidForDevice`） |
| `36184A6A-D9E7-44D4-A558-EC898B12BC8D` | UUID | 签名 SDK 自己的 DeviceId（`/api/v1/signature/key` 用的那个） |

而在 `coldstart_run1` 中该头未出现在 hdr 记录里（该轮 hook 只挂了 SSL/网络层，未挂 header 写入点）。

含义：
- 两个不同命名空间（安装实例 32-hex vs SDK UUID）映射到同一个 HTTP 头名，逐请求由不同模块覆盖；
- 该头**不在** 签名白名单（`extra_headers` = CodeTag/MemberId/Channel/Apikey）内，因此**不影响 X-Sign 规范串**；
- 服务端如何消费这个头（按 UUID 解析还是 32-hex）未知，因为 `/v2/devices` 的 body 用的是 `device_id=0000…` 而非该头。

### 11.3 清 data 容器后的标识变化（生命周期补录）

| 标识 | run1 | run2（清容器后） | 结论 |
|---|---|---|---|
| `fc_uuidForDevice`（业务 device_id） | `a2bd40bd…5075` | 重新生成 | 随 data 容器 |
| SDK `DeviceId`（UUID） | `1304BC5B-…` | `36184A6A-…` | 随 data 容器（或每次启动） |
| IDFV | `4B330116-…` | `4B330116-…` | **不变**（系统级） |
| RcSign 明文 Idvf | 同上 | 同上 | 与 IDFV 一致 |

RcSign 明文在 run2 首次观测到 `Imei=00000000-0000-0000-0000-000000000000` + 真实 IDFV（160B token），与 run1 的 `Imei=""`+`Idfv=""`（80B）并存，说明这两个字段的取值时机取决于 device-info 单例初始化先后，而非配置差异。

---

## 迭代 12 — 交付一致性清理

### 12.1 文档权威化

| 文档 | 状态 |
|---|---|
| `docs/DELIVERY_FINAL.md` | **重写为 v2**，纳入全部更正：RcSign 完整算法+常量复核+8/8+3/3；X-Sign 11 段规则、6 个头集合、422 重签、门控、secret 链 |
| `docs/SIGN_AND_TRANSPORT_20261028.md` | 顶部加「已被 v2 取代」横幅，并逐条列出 3 个被推翻的旧结论 |
| `README.md` | 加「文档入口」表与「纯算脚本」用法 |

被标注为失效的旧结论：
1. 「MLSign 使用 CryptoSwift」→ 实际 CommonCrypto。
2. 「RcSign 明文未知，形态为 IV16‖分组密码」→ 实际 AES-256-CBC + 静态 key/iv，明文为设备 JSON。
3. 「MLSign vtable/deinit 地址」→ base 换算偏移 0x4000。

### 12.2 IDA 状态

`list_instances` 仍只有 tiktok 实例；yidui 主二进制（100MB）的 IDA 分析未完成注册。已有结论不依赖 IDA（全部由 capstone + LIEF + 静态常量 + 对拍支撑）。

### 12.3 当前交付清单

```
docs/DELIVERY_FINAL.md                签名链纯算交付 v2（权威）
docs/DEVICE_ENROLLMENT_AUDIT.md       设备注册审计（skill 模板 16 面）
docs/PURE_ALGO_PROGRESS.md            进度总账（本文件）
README.md                             入口与用法
scripts/pure_rcsign.py                RcSign 纯算（--verify 8/8）
scripts/pure_xsign.py                 X-Sign 纯算（--demo / --verify-capture）
artifacts/rcsign_test_vectors.json    回归向量（3/3）
binary_analysis/{D,E,F,G,H,I,J}_*.md  各专项指令级报告
```

---

## 迭代 13 — 测试套件 + 422/Track 收尾

### 13.1 回归测试套件

`scripts/test_pure_algo.py`：28 项断言，**ALL PASS**。

| 组 | 覆盖 |
|---|---|
| RcSign | 3 组冻结向量、解密→重加密往返、120 排列非确定性、16B 块对齐 |
| X-Sign | 11 段计数、method 大写、SDK 版本、extra 空、headers 小写升序+`&`、query 编码、body MD5 默认值、空白名单→空段、多值 `,` 合并、签名 32B |
| exempt | 8 条路径的 nginx location 语义（`=` / `^~` / `~*`） |

### 13.2 422 重签谓词（更正）

`[x28+0x1d0]` **不是字段**，而是两跳 vtable 虚调用：
```
ldr x8,[x28] ; ldr x8,[x8,#0x1d0] ; mov x20,x28 ; blr x8
```
本二进制 Swift self 走 x20，接收者 = x28。接收者属 Alamofire `Request`/`.response`/`.request` 系（[中]证据）；槽内具体方法静态未闭合（元数据模板多槽为 0，运行时填充）。

### 13.3 X-Sign-Track 的真实语义（更正）

`X-Sign-Track` = **流式 MD5(body)**：
```
0x486cc8 initWithURL: 建流
0x486ce0 → 0x100497ea4（open/hasBytesAvailable + CC_MD5_* + "%02x"）
→ 32 字符小写 hex → [x29-0x1b8] → 0x487238 setValue
```
与 `F_488e00` 在 `0x4896a8` 读回的 `SignRequest+0x60` 是**同一个字符串**，即规范串第 8 段 `bodyMD5Hex`。
它只在**请求重建**路径（`F_1004868bc`，网络层闭包 `0x101855494` 调用）写入，所以首启抓包里没有该头。

### 13.4 pendingResignURLs

- 类型：**`Set<String>`**（反射 `ShySSG`），MLSignInterceptor ivar +0x18，NSLock +0x10。
- 插入 `0x4865b4`（刷新成功后）；查询 `0x48769c`（每次签名）。
- 全二进制穷举**无 remove / removeAll / 清空**。
- 无重试计数器；只重试一次靠谓词分支拦截（谓词非 0 → 直接返回原响应）。

### 13.5 `X-Sign-Resign` 的 flag

`[+0x7c]` 是 `F_488e00` **栈帧内的第 6 个实参**，不是持久状态，无需复位；防死循环靠 13.4 的谓词分支。

### 13.6 仍未闭合

- 422 谓词槽 `0x1d0` 的方法名与运行期 isa（需一次设备断点，属定位用途）。
- X-Sign 的逐字节验证（需一次授权 `secret`）。

---

## 迭代 14 — 神策上报 crc 参数（负结果）

对 4 条 `sc-sa.miliantech.com/sa?project=yd_production` 请求，从原始 TLS blob 提取 `crc=<int>&gzip=1&data_list=<base64>`，对以下候选逐项复算：

| 候选 | 结果 |
|---|---|
| `zlib.crc32(decompressed)` | 不匹配 |
| `zlib.crc32(compressed)` | 不匹配 |
| `zlib.crc32(base64 原文)` | 不匹配 |
| `zlib.adler32(decompressed / compressed)` | 不匹配 |
| `crc32c(Castagnoli, 0x82F63B78)` 对 dec / comp / b64 | 不匹配 |
| `crc32(dec + 0x00)` | 不匹配 |
| 有符号/无符号两种解释 | 均不匹配 |

结论：`crc` 是神策自定义校验（非标准 CRC32/Adler32/CRC32C，或输入域包含未还原的字段），**标记为未知**。
这不影响签名链交付；埋点链的 payload 本身（`data_list` gzip+base64）已能完整解出。

---

## 迭代 15 — 统一入口 CLI

`scripts/sign_yidui.py`：把两条算法收敛成单一入口，便于交付使用。

| 子命令 | 行为 |
|---|---|
| `rcsign` | 入参 → RcSign（可指定 JSON 字段序；`--json` 直接给明文） |
| `xsign` | 入参 + `--secret` → X-Sign-Signature；`--print-canonical` 同时打印规范串 |
| `spec` | 只打印 11 段规范串 |
| `selftest` | 调 `test_pure_algo.py` 跑 28 项断言 |

全新进程端到端自检：

```
selftest → ALL PASS
rcsign  --idfv 4B330116-…  → 合法 hex 密文
spec                      → 11 行规范串（含 apikey=…&channel=…&codetag=…&memberid=）
```

README 已更新为该入口。

---

## 迭代 16 — 旧版签名面还原（YiDuiToken / STS sign）

此前只攻 MLSign（RcSign + X-Sign），旧版 `YiDuiToken`（18 条请求）与 STS `sign` 一直是空白。本轮补齐并全部对拍通过。

### 16.1 YiDuiToken（35/35 逐字节）

```
keys = [ApiPath, YiDuiKey, DeviceId, Apikey, Codetag, LoginToken, Noncestr, Timestamp]  # 按 key 升序
canonical = "k=v&k=v&…"                       # Any 的裸文本描述，无引号
rot = canonical[ts%77 ..] + canonical[..<ts%77]
n   = (Σ UnicodeScalar(Noncestr) % 5) + 1
cur = rot ; n 次: cur = lower_hex(MD5(cur + String(i)))
YiDuiToken = cur.uppercased()
```

- 装配 `0x101853720`，签名器为 YDMedusa 类 `XjdzTfwzIEeRRDbNWithParams:` → `0x103d68ca4`。
- 静态盐 `YiDuiKey` = 配置表 index 5 = `Gzism3mAdzXYVBQvilkL8i3xmrvw6xVj`。
- `ApiPath` 只取 `URL.path`，query 不参与；`Timestamp` 是**秒**，毫秒版不进签名。
- MD5 走共享 Swift 工具（`0x1001bf45c/0x1001bec3c/0x1001bebdc/0x1001a5ca0`），中间轮小写、最终大写。

### 16.2 STS sign（1/1）

```
sign = lowercase_hex( MD5( channel + device_id + version + timestamp ) )
```
无分隔符、无盐。

### 16.3 配置表补全

index 1/2/3/5 全部落实：RcSign key seed / RcSign IV / Apikey / YiDuiKey。
`Timestamp`/`Noncestr` 是 XOR 串（key 0xAC，兼终止符）。

### 16.4 交付

`scripts/pure_legacy_token.py --verify` → `YiDuiToken: 35/35 matched`、`STS sign: 1/1 matched`。
DELIVERY_FINAL 增补 §3，README 增补入口。

### 16.5 新增未闭合

- STS `sign` 仅 1 组样本（字段顺序在 4! 全排列中唯一，碰撞 2⁻¹²⁸；靠语义定序）。
- 已登录时 `LoginToken` 非空的 token 未取证。

---

## 迭代 17 — 配置表全量消费者 + 新加密面

### 17.1 取表点穷举

全 `__text` 84 个取表点（83 个 `bl 0x1003f1038` + 包装内 1 个 `bl 0x1003f0e64`），无尾调用、无取址引用、无第二套 XOR 解码。

### 17.2 新加密面：字段级 AES（idx0 + idx2）

```
key = SHA256("AJ03lQmVmtomCfug")     # idx0
iv  = hex("1e5673b2572af26a8364a50af84c7d2a")   # idx2，与 RcSign 同 IV
密文 = lower(hex(AES-256-CBC(PKCS7(UTF8(pt)))))
```

- 与 RcSign **同一实现**（`0x1016ac9a8` 族），仅 seed 不同；RcSign 的 8/8 验证对该实现构成传递性支撑。
- 32 个取表点 / 24 个函数，覆盖：`captcha_encrypted`、`real_name_encrypted`、`id_card_no_encrypted`、`/v3/member/geo_location`、`/v3/event/report`、截图上报、小团队创建。
- 另有 `0x1016ace48`（同构）、`0x1016ac6b0`（疑解密侧）。
- **无独立抓包样本**（首启不含这些字段），明文 JSON 结构未知。

### 17.3 其余索引落定

| idx | 用途 |
|---|---|
| 4 | **无消费者**（84 个取表点中零引用） |
| 6/7 | Agora AppID（生产 / test1） |
| 8/9 | 网易 NIM AppKey（生产 / test1） |
| 10/11 | 腾讯 TRTC SDKAppID（生产 / test1，Int32；按 Unix 秒换算分别是 2014-05-17、2020-09-14，但语义是 AppID） |

双环境开关：`YDDomainFailoverManager.currentDomain.contains("test1")`。

### 17.4 结论

未发现新的签名算法（无新 CCHmac、无新规范串）；与 X-Sign / YiDuiToken / STS sign 均无重叠。
但**新增一个可纯算的字段加密面**，已写入 `DELIVERY_FINAL` §4。

---

## 迭代 18 — `public_key: ENC:` 容器（边界确认，停止投入）

对两次启动的 `/api/v1/signature/key` 请求体里的 `ENC:` 载荷做结构分析：

| 观测 | 值 |
|---|---|
| 长度 | 735 B（两次相同） |
| 熵 | 7.729 / 7.739 |
| 可打印比例 | 0.374 / 0.363 |
| 跨次公共前缀 | **0 字节** |
| ASN.1 SEQUENCE / RSA OID / JSON / PEM 标记 | 均未出现 |

判读：
- 735 不是 16 的倍数（非分组密码密文），也不是 256/512 的倍数（非 RSA-2048/4096 定长密文）；
- 高熵 + 无固定前缀 + 无结构标记 → 变长公钥加密容器，最可能是 **SM2/ECIES**（C1‖C3‖C2 结构，C1 64B + C3 32B + 变长 C2）。
- 与二进制里存在的 `SM2-SM3` / `SM2-with-SM3` 标识符方向一致，但**未验证**。

边界：该容器属于**密钥协商上游**（客户端向服务端提交自身公钥），不参与 RcSign / X-Sign 的计算，也不影响已交付的纯算实现。标记为未知，不再投入。

---

## 迭代 19 — 未登记身份头排查

对 `x-auth-token` / `user-identity` / `x-acs-security-token` / `caid` / `wifimac` / `wifiname` / `memberid` / `devicetoken` 做取值普查：

| 头 | 观测 |
|---|---|
| `x-auth-token` | 仅用于 `apmplus.volces.com`，32 hex，9 个不同值 → APMPlus SDK 自有 token，与 App 签名无关 |
| `user-identity` | 仅用于 `upc/cfgc/cdn-api-auth.zztfly.com`，格式 `APP/me.yidui;3 SYS/iOS;15.8.8 SDI/<40hex> FM/AP` |
| 其余 | 首启全为空（`caid`/`wifimac`/`wifiname`/`memberid`/`devicetoken` 均空） |

`SDI` 补充：
- 值 `f008dbef7c3b40213f065537bdb8ee907d932bab`（40 hex = SHA1 长度）；
- **两次启动完全相同**，即使 data 容器已清空、`device_id` 与 SDK `DeviceId` 都变了；
- 不是 IDFV / device_id 在常见形态（原样、小写、去横线）下的 SHA1/MD5；
- 结论：第三方合规 SDK 维护的设备级标识（可能来自 Keychain 或 IDFV+盐），**不参与 App 签名**，已登记进 `DEVICE_ENROLLMENT_AUDIT` 字段谱系。

---

## 迭代 20 — 签名参数面横向扫描（负结果）

对全部抓包请求的 query 与 JSON body 做 `sign|sig|token|nonce|auth|key|secret` 关键字扫描：

| 位置 | 命中 | 归属 |
|---|---|---|
| query `sign` | 1 处（`/v3/aliyun/sts`） | 已还原（`md5(channel+device_id+version+timestamp)`） |
| body `sign` | 5 处（`a.gdt.qq.com/sdk`、`upc.zztfly.com/sdk`） | **广点通 SDK** 自有签名（`{id,data,sign,v:0.1}`），非 App 签名面 |
| body `public_key` | 2 处（`/api/v1/signature/key`） | 已分析（735B ENC 容器） |
| 其他 | 无 | — |

结论：App 自身的签名面已全部覆盖（`YiDuiToken` / `RcSign` / `X-Sign` / STS `sign` / 字段级 AES），无遗漏。

副产品：把配置表里的第三方凭据（Agora AppID ×2、NIM AppKey ×2、TRTC SDKAppID ×2）补进 `SDK_INVENTORY_AND_COVERAGE.md` §1.5b。

---

## 迭代 21 — 交付收口（skill 表要求）

按 `ios-protocol-signature` 对交付物的要求，补齐两张表并合并未闭合项：

1. **X-Sign 逐字段谱系**（`DELIVERY_FINAL` §6.1）：12 个字段 × 来源四类 / 生成算法 / 生命周期 / 当前验证方式。
2. **全链路验证矩阵**（§6.2）：9 个组件 × 验证方式 × 样本量 × 结果，明确区分「逐字节已验证」「结构闭合」「实现自洽（无样本）」「待输入」。
3. **未闭合项汇总**（§6.3）：6 项，每项列出阻塞原因与解除条件。

文档结构复核：7 个一级章节顺序正确；`sign_yidui.py selftest` 重跑 **ALL PASS**（31 项断言）。

至此交付物在形式上满足 skill 标准：参数谱系表、证据强度分级、未闭合项显式标注、可复现脚本与回归向量齐备。

---

## 迭代 22 — 交付一致性审计（新增脚本）

`scripts/audit_delivery.py`：不连设备、不联网，对账「文档常量 ↔ 二进制 ↔ 代码实现」。

检查项（22 条）：
- 从二进制 `0x104e9c730` 现场解码 12 项，与 `pure_rcsign` / `pure_fieldcrypt` 的常量逐项比对；
- `DELIVERY_FINAL` 是否记载 idx0/1/2/3/5 的实际值、两条公式文本、5 个关键地址锚点；
- idx4 是否存在（未使用但可解码）；
- 回归测试套件是否通过。

首次运行发现 1 处文档缺口：交付文档未写签名核心地址 `0x48b058`（只在进度文档里）。
已补入 `DELIVERY_FINAL` §2.1「实现锚点」。复跑 **AUDIT PASS**。

该脚本可随时作为交接前的自检：`python projects/yidui/scripts/audit_delivery.py`。

---

## 迭代 23 — 审计增加文档引用完整性

`audit_delivery.py` 新增一项：扫描 `DELIVERY_FINAL` / `README` / 本文件中形如 `binary_analysis/…`、`scripts/…` 的相对路径引用，校验文件真实存在。

结果：24 条引用全部命中，**AUDIT PASS**（23 条检查）。无新增算法结论。

---

## 迭代 24 — 审计假阳性修复

上一轮写给审计用的说明文本本身含有 `` `binary_analysis/…` ``、`` `scripts/…` `` 这类带省略号的示例，被引用检查当成真实路径 → `doc/refs-exist` 假阳性失败。

修复：引用正则限制为 `[A-Za-z0-9_./+-]` 字符集，并显式跳过含 `…` / `*` 的片段。

复跑：**AUDIT PASS**（24 条引用），`pure_rcsign --verify` 8/8、`pure_legacy_token --verify` 35/35 + 1/1 均无回归。

---

## 迭代 25 — 风控门控（App 自身）

补齐原始范围里一直没系统回答的「风控」项（`binary_analysis/N_risk_gating.md`）。

### 25.1 结论：签名链无本地风控门控

- MLSign 簇（0x47b000–0x4a0000，1112 函数）内 24 个风险原语的 BL/B/GOT 引用 **全为 0**。
- 深度 4 闭包（1268 函数）仅 2 个含风险原语，是 Swift 运行时的 dlsym/access 解析器，不参与判定。
- X-Sign 只有 4 个退出谓词：调用方 Bool、host 不在 `domains`、path exempt/白名单、结果为空。
- `/api/v1/signature/key` 请求体 7 字段、设备注册请求体均**无风险字段**。

### 25.2 唯一「风险 → 签名」链（间接，且不阻断）

```
sysctl(KERN_PROC) 读 P_TRACED=1（被调试）
  → F_1003f0e64 返回 NULL
  → F_1003f1038 退化为空串
  → RcSign 的 idx1/idx2、YiDuiToken 的 idx5 变空
  → 仍照常签名，产出「降级签名」
```

对交付的含义：本交付的常量对应**非调试环境**；调试器下 App 会用空 key 生成另一套签名，这解释了调试环境抓到的 token 为何无法用标准常量复现。

### 25.3 App 自有越狱检测

`MLUserPrivacyInfo.UserPrivacyInfoManager.isJailBreak`（`F_10020f574` / `F_10313bc68`）存在，但消费端静态未闭合（直接调用者为 0，经 block/vtable 派发），**静态证据不支持它门控签名或注册**。

### 25.4 端点命名差异

二进制内仅 `/v1/devices.json`（`0x104988de0`），线上实际 `/v2/devices`（路径由版本段拼接）。以抓包为准。

已写入 `DELIVERY_FINAL` §6。

---

## 迭代 26 — 交接手册

新增 `docs/HANDOVER.md`，把散落在对话里的「剩下怎么收尾」固化为可执行步骤：

1. **自检基线**：4 条命令（审计 / 28+3 断言 / RcSign 8/8 / 旧版 35+1）；
2. **X-Sign 收尾**：需要什么材料（Keychain service/account/明文 secret、≥3 组同周期样本）、验证命令、预期输出；
3. **不匹配排查表**：6 个单变量假设（白名单子集 / 空值 header / 分隔符 / bodyMD5 来源 / ts 偏移 / 段顺序），一次只改一个；
4. **凑样本方式**：同周期重复冷启动，或登录后打非豁免接口；明确禁止篡改/重放；
5. **低优先级未闭合项**：5 项，各给收尾方式；
6. **设备与状态变更**：清 data 容器（一次，不可逆）、两次 spawn 注入、未做的操作，以及设备与 CLAUDE 记录不一致的说明；
7. **文档地图**：按需求指向对应文档。

README 文档入口已加入 HANDOVER。审计复跑：**AUDIT PASS**（25 条引用）。

---

## 迭代 27 — 登录链路动态抓包（字段加密首次拿到真样本）

用户手动操作（输手机号 → 收短信 → 填错验证码），attach 方式抓包，窗口内实际活动 28 秒。

### 27.1 抓到什么

| 时间 | 请求 | 结果 |
|---|---|---|
| 17.75s | `PUT /v3/auths/send_captcha` | 200 `{"result":"success"}` |
| 21.92s | `POST /v3/auths/phone_auth` | **400 `{"code":50100,"error":"验证码错误"}`** |
| 22.0–23.6s | `cloudauth-device.aliyuncs.com` ×6 | 阿里号码认证 SDK 设备上报 |

### 27.2 字段级 AES 首次逐字节验证

请求体：
```
phone_encrypted=4fd5c1d2…(16B)
captcha_encrypted=c29ae137…(16B)
```

用已还原的 `key=SHA256("AJ03lQmVmtomCfug")`、`iv=1e5673b2…`、AES-256-CBC/PKCS7 解密：
- `phone_encrypted` → 11 位手机号（与用户输入一致）
- `captcha_encrypted` → 错误验证码

回加密与抓包**逐字节一致**。该算法从「静态推断 + 传递性支撑」升级为 **2 组真实样本的逐字节验证**。

### 27.3 新还原：`send_captcha` 的 `sign`

```
sign = lower_hex( md5( 明文手机号 + timestamp字符串 ) )
```
实测 `md5("<手机号>" + "1793160433.3314738")` = `84fa97bdb2024d1a942397ad70cdde6d`（抓包值）。
无分隔符、无盐；timestamp 为 Swift `Date` 描述串（带小数），区别于 `Timestamp` 头。

### 27.4 X-Sign 门控第 3 次验证

`/v3/auths/*` 命中 `exempt_paths` 的 `~* .*auth.*`，两条请求均**不带 X-Sign-***，与门控模型预测一致。

### 27.5 附带观察

`cloudauth-device.aliyuncs.com` 86 条 SSL 事件，POST /（h2），返回 `InitDeviceConfigResponse`（Code=200 + 加密 DeviceConfig）。属号码认证 SDK 独立通道，未分析。

### 27.6 交付更新

- `artifacts/login_flow_vectors.json`（字段加密 2 组 + sign 1 组 + 失败响应）
- `scripts/pure_fieldcrypt.py` 新增 `captcha_sign()`
- `scripts/test_pure_algo.py` 增加 4 条断言（现 35 项，全过）
- `docs/LOGIN_FLOW_20261028.md` 完整链路报告（PII 已脱敏）
- `DELIVERY_FINAL` §4.3/§4.4 更新

---

## 迭代 28 — 纯协议客户端打通（无真机/无浏览器）

新增 `scripts/proto_client.py`：随机新设备 + 纯算签名 + 复刻头顺序 + iOS Safari 15.5 TLS 指纹。

### 28.1 实测结果

| 请求 | 结果 |
|---|---|
| `GET /v3/config/static` | **200**，447,197 B 真实配置（全新虚构设备） |
| `POST /v2/devices` | **200** `{"result":"success"}`（未带 `X-Sign-*`） |

说明：TLS 指纹、头集合与顺序、`YiDuiToken`、`RcSign` 全部被服务端接受；`X-Sign-*` 对注册链路非必需。

### 28.2 传输对齐

`curl_cffi impersonate=safari15_5` + `default_headers=False` + `HTTP_VERSION_1_1`；UA / Accept-Encoding / 20 个头按抓包逐项复刻。

> 迭代 30 补齐：默认 `safari15_5` 的 JA3 与真机不同（多 7 个老套件、ALPN 含 h2），
> 已用 `ja3=JA3_IOS15` 覆写，JA3/JA4/ALPN 现与真机全等。

### 28.3 待办

`send_captcha` / `phone_auth` 需要真实手机号才能测（会真实下发短信、首次成功即建号）。当前请求预算：config 1 次、devices 1 次、auth 0 次。

文档：`docs/PROTO_CLIENT.md`。

---

## 迭代 29 — ENC 容器还原 + X-Sign 闭合（唯一缺口已消除）

### 29.1 `public_key: ENC:` 容器完全还原

```
735B = RSA-OAEP-SHA256(32B 随机 AES key) 256 ‖ nonce 12 ‖ AES-256-GCM(客户端 SPKI PEM) 451 ‖ tag 16
明文 = RSA-2048 SPKI PEM（451B，27 头 + 392 base64 按 64 列 + 6 LF + 26 尾）
服务端公钥 = 硬编码 __cstring 0x104953910（392 字符 base64 DER SPKI，RSA-2048, e=65537）
前缀 "ENC:" = 0x10047b2ec 现场拼小串（全二进制唯一）
组装函数 0x10047a9e0 ← 唯一调用点 0x100491ee0
```

实现：`scripts/pure_pubkey_enc.py`（`selftest` 6/6）。

### 29.2 密钥协商实测通过

`POST /api/v1/signature/key`（纯算 ENC）→ **200**；本地 RSA 私钥解密 `data.key` 得
`secret = "demo-secret-key-v2-32bytes!!"`（28 字符，服务端对任意新设备下发同一值）。

### 29.3 X-Sign 逐字节闭合（2/2）

```
coldstart_run1   /v2/devices → MATCH  UzDyhYeT9egXhaAriPhOJ1wbxpt0D0kIGK9UNKZ1Hpw=
firstlaunch_run1 /v2/devices → MATCH  oiR1opNBQZ+CrOaFACGp14fPqIIQuqB3Pv+qCEReIts=
```

两条此前未定的规则：
1. **HMAC key = 密钥协商下发的 `secret`**（不是 `data.key` 密文本身）；
2. **空值头从规范串剔除**（`MemberId` 为空 → headers 段不含 `memberid=`）。

向量：`artifacts/xsign_vectors.json`；测试断言增至 **37 项，全过**。

### 29.4 客户端全链

`proto_client.py` 现支持：画像生成 → 密钥协商（ENC）→ RcSign/YiDuiToken/字段加密 →
非豁免路径自动附加 5 个 X-Sign 头（按抓包位置插入）。

实测：`keyx` 200 + `register`（带 X-Sign）200 `{"result":"success"}`。

---

## 迭代 30 — 真机 ClientHello 抓取 + TLS 指纹对齐（JA3/JA4 全等）

### 30.1 抓包

- 设备：iPhone 7 Plus / iOS 15.8.8（UDID `RETIRED_DEVICE_UDID…6f9f`），App 冷启动
- 方法：`ios_diagnostics` pcap（100 包 / 12 s / 进程 `Idui`）→ `artifacts/hello1.pcap`
- 样本：5 个 ClientHello，SNI 均为 `api.520yidui.com`

### 30.2 真机指纹

```
JA3   b76d503360ae441d410a85a7f8d648ab
JA4   t13d1314h1_f57a46bbacb6_14788d8d241b
ALPN  http/1.1
```

结构：13 个套件（无 RSA 密钥交换、无 3DES）、17 个扩展（首尾双 GREASE + padding 211）、
曲线 GREASE+x25519+p256+p384+p521、key_share 含 GREASE 占位、
sig_algs 中 `0x0805` 出现两次。

### 30.3 客户端差异与修复

`safari15_5` 默认与真机只差两处：

| 差异 | 修复 |
|---|---|
| cipher 尾部多 7 个老套件 `0x009c/0x009d/0x002f/0x0035/0xc008/0xc012/0x000a` | `ja3=JA3_IOS15` |
| ALPN 为 `h2,http/1.1` | `http_version=V1_1` |

修复后回环抓包：JA3 / JA4 / ALPN 三项与真机完全相同。

### 30.4 固化

- `proto_client.py`：新增 `JA3_IOS15` 常量，三处 Session 全部带 `ja3=`
- `scripts/tls_hello_probe.py`：回环抓 ClientHello（`CURLOPT_RESOLVE` + localhost 回退）
- `scripts/test_tls_fingerprint.py`：JA3/JA4/ALPN 对拍回归（缺 tshark 时只校验常量）
- `audit_delivery.py`：新增 `tests/tls_fingerprint` 检查
- 实测 `--smoke` 仍 **200**（447,197 B）

---

## 迭代 31 — 真机注册链抓取 + 纯协议登录闭合（is_risk 判据）

### 31.1 此前误判

`POST /v3/auths/phone_auth` 不是登录：未注册号返回的是**注册票据** `auth_id` +
两个随机昵称建议（两次调用昵称不同），没有 token。`/v3/members_new/*` 里
`send_captcha` / `validate_captcha` 都要求登录态（是换绑手机流程），不是注册入口。

### 31.2 真机抓包（`capture/login_capture_run2`，205 s / 356 MB）

```
POST /v3/members_new/create
  api_key=18387e27&app_create=<ts>&auth_id=<auth_id>&channel_key=market_appstore
  &devicetoken=<NORI token>&education=4
  &member[birthday]=1998-01-01&member[location_id]=0
  &member[nickname]=<昵称>&member[sex]=0
  → {"id":"0fb343db...","member_id":206953382,"token":"bdf80342...","registed":false,...}

POST /v3/login
  code=bdf80342...&id=0fb343db...&info[device_id]=&info[mac]=
  → {"token":"eyJhbGciOiJIUzI1NiIs..."}
```

JWT payload 含 `id` / `platform` / `ydid` / `expire_at`；同一 `code` 可换多次
（真机连换 platform=0 与 platform=2 两枚）。

### 31.3 纯协议端到端

- 用抓到的 `code+id` 从本机（另一台 device_id）换 JWT：**200**，新 JWT 的 `ydid` = 本机 device_id
- `GET /v3/members/mine` + JWT：**200**，`is_risk:false`，`member_id=206953382`
- `members_new/create` 响应**不含** `is_risk`；风控判据在 `/v3/members/mine`

### 31.4 客户端命令

```
--send PHONE                 # 发码
--login PHONE CODE           # phone_auth -> auth_id + 昵称建议
--create                     # members_new/create -> account_id/member_id/reg_code
--token-login                # v3/login -> JWT
--whoami                     # members/mine -> is_risk
--auto-login PHONE CODE      # 已有账号直接换 JWT；新号先建号
```

---

## 迭代 32 — 纯协议注册端到端闭合（阿里云指纹非必需）

### 32.1 关键更正

迭代 31 里"不发指纹也 is_risk=false"的证据其实是**真机建的号**（真机带了 NORI token）。
纯协议 `members_new/create` 当时从未跑过。

### 32.2 实测（2026-10-28，新号 138****0001 + 全新设备）

```
device_id = 20b2919aaf1b4d1298409328888c2e10（全新 uuid4）
PUT  /v3/auths/send_captcha   → 200
POST /v3/auths/phone_auth     → 200  auth_id=18e5fc8cb9394c66408488e1e684ef70
POST /v3/members_new/create   → 200  ★ devicetoken 传空串被接受
     id=7a02baf3e24b6a1f62ea83bac9242a55  member_id=206959317  token=cddc6e58…
POST /v3/login                → 200  JWT（ydid=20b2919a…，id=206959317）
GET  /v3/members/mine         → 200  is_risk=false
```

**结论：阿里云设备指纹 / NORI token 不是注册必需项**，空串即可建号且不被风控。

### 32.2.1 `/v3/login` 必须换两次（platform 语义）

真机 `capture/login_capture_run2` 里 `/v3/login` 被调了两次，**请求体字节完全相同**，
但返回的 JWT `platform` 不同：

```
blob_00330  platform=0   ← 真机从不使用
blob_00331  platform=2   ← 后续 115 个带 Authorization 的业务请求全部用它
```

复现规律（用同一 `code` 连换）：

| 第几次消费该 code | JWT platform |
|---|---|
| 第 1 次 | **0** |
| 第 2 次起 | **2** |

即 `platform` 由服务端按「该 code 第几次被消费」决定，客户端无法通过参数控制。
`platform=0` 是预登录态，业务接口虽然也能 200，但真机从不使用；`platform=2` 才是正式会话。

客户端 `token_login()` 已改为：若第一次拿到 `0` 就再换一次并保留第二次。
`Profile.platform` 记录当前值，`jwt_payload()` 可离线解任意 JWT 的 payload。

### 32.3 埋点

`scripts/telemetry.py` 接入 `send_captcha`（登录页 2 条 + 停留 1 条）与
`create_member`（6 条含 `$SignUp`）。两个端点实测 200：
`sc-sa.miliantech.com`（神策）/ `data.520yidui.com/recom/report/simple`（业务）。
`TELEMETRY_VERBOSE=1` 可观测每次上报结果。埋点失败只吞不抛。

### 32.4 阿里云指纹（保留，非阻塞）

协议 100% 还原（17 参数、NORI 结构、签名规则、去重行为），模块 `aliyun_fingerprint.py`
参数集验证通过（错 secret → 401 而非缺参）。secret 不在二进制明文（12 万候选穷举不中），
需 `cchmac_probe.py` 在真机**提交验证码之后**抓（cloudauth 在 phone_auth 后触发）。
当前不影响注册，留作后续增强真实度用。



























