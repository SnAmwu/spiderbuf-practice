# bd-ticket-guard 运行期输入/输出对拍与纯算可行性判定（阶段三 B2）

- 目标：`com.soda.music` v21.1.0 (211.1.0/100211010) / `SchubertAppStore`
- 设备：iPhone X（**arm64e**，PAC 指针认证）/ iOS 16.7.15 / palera1n rootless / UDID `CHANGE_ME_REQUIRED`
- 通道：魔改 Frida 17.15.3 → 27045；单次 spawn；未点业务按钮（启动 API 请求即触发 TicketGuard）
- 抓包模板：`artifacts/pure_client/templates.json`（3 次点赞的 `bd-ticket-guard-*` 头值）
- 关联：`docs/STATIC_20261021.md §6`、`docs/DYNAMIC_20261021.md §5`、`headers/HOOK_TARGETS_DYNAMIC.md` 第 3 组

> **一句话结论**：TicketGuard 运行期链路已抓通（每请求触发；`req_sign` = **DER ECDSA P-256 70–71B**，由 Keychain `SecKey` 签名，被签数据 461/479B；`ts_sign`/`static-ts-sign` = 服务端下发的 `ts.1.<hex>` 值，expire=86400；verified timestamp = unix 秒直传）。**纯协议复刻的关键卡点 = `req_sign` 所需私钥（Keychain SecKey，不可导出）**；`req_sign_ree`(32B) 疑为对称 HMAC、是纯算最可能的突破口；TEE 不是每请求都做（static sign TTL 24h）。

---

## 0. 状态：证据与限制（重要）

| 轮次 | 脚本 | 结果 |
| --- | --- | --- |
| `runs/20261021_220331_tg2` | `scripts/dyn_tg_probe1.js` | 15 个 hook 全中，187 事件；**~20.7s 会话 detached（app 被我的 hook 自身导致 abort，见 §5）** |
| `runs/20261021_220448_tg3` | `scripts/dyn_tg_probe2.js` | 关键输出已拿到（`sc_out`/`ss_in`/`ss_out`/`tee_in`/`ts_out`）；同样存在 hook 侧崩溃风险 |
| `runs/20261021_220550_tg4` | `scripts/dyn_tg_probe3.js` | 反例：**3.8s 即被终止**（我误把 `SecItemCopyMatching` 的 `CFTypeRef *result` 当对象做 `description()`） |

- 结论采信：**tg2/tg3 的方法触发计数、常量与返回对象内存/长度证据**（不依赖被崩溃截断的部分）。
- **崩溃归因 = 工具侧 ABI 错误，不是目标反注入**：`dynamic/ticketguard/crash/SchubertAppStore-2026-10-21-220558.ips` 显示
  `exception.type=EXC_BREAKPOINT / signal=SIGTRAP / termination.code=5 "byProc: exc handler"`，
  ASI `libsystem_platform: "BUG IN CLIENT OF LIBPLATFORM: Trying to recursively lock an os_unfair_lock"`，
  faultingThread=22 → 在 hook 内对非对象指针调用 `objc_msgSend` 导致 ObjC 运行时递归锁 abort。**同批 hook 已停用并改写读法**。
- 设备未做 tunnel/代理改动、未重装/清数据、未导出私钥。

---

## 1. 已证事实（运行期）

### 1.1 方法链每请求触发（tg2，60s 窗口内实际 ~20s）

| 方法（IMP） | 命中次数 | 说明 |
| --- | --- | --- |
| `-[BDTGTicketManager handleTTNetRequestIfNeeded:]` 0x109f04ea4 | 17 | 每个受 guard 请求进入 TicketGuard |
| `-[BDTGTeeStaticSignModule addHeadersToUseTeeStaticSign:tsSign:expireInterval:]` 0x109eef918 | 17（in）/16（out） | **请求侧注入 static-sign/static-ts-sign** |
| `-[BDTGTicketManager addHeadersToUseTicketRequest:*]` 0x109ef715c/719c/71dc | 10 | ticket 头族注入 |
| `-[BDTGTicketManager reeAddUseTicketHeaders:...]` 0x109ef8e60 | 10（in）/9（out） | REE 头注入 |
| `-[BDTGTicketManager reeRequestSignForPath:request:content:privateKey:enableTrack:hmacError:]` 0x109ef991c | 10 | 每请求 REE 签名 |
| `-[BDTGTicketManager getVerifiedTimestamp:signReport:]` 0x109ef7ed4 | 11 | verified timestamp |
| `-[BDTGTicketManager reqSignContentWithPath:ticket:timestamp:]` 0x109ef9830 | 10 | req_content 生成 |
| `SecKeyCreateSignature` stub 0x10e995830 | **1（tg2）/3（tg3）** | 远低于请求数 → 密钥签名只在 ticket/证书周期 |
| `-[BDTGTicketManager addClientDataToRequest:guardTarget:attemptCount:]` 0x109ef6ab0 | **0** | ⚠️ 与静态假设不符：client-data 头不是该 IMP 直接写（见 C-TG-02） |
| `BDTGCertLoader loadCertWithCompletion:` 0x109ed1be0 | 0 | 证书已缓存，冷启动未重新拉取 |
| `BDTGCertManager updateClientCert:serverCert:serverCertSN:` 0x109ed35ac | 0 | 同上 |
| `BDTGKeyAttestationManager addHeadersToUseAttestRequest:...` 0x109edec7c | 0 | 本窗口未走 attest 分支 |

### 1.2 输入/输出常量与结构（tg3）

1. **`getVerifiedTimestamp:signReport:` 返回 x0 = `0x6ad8c684` = 1792586372**（unix 秒；与抓包 `timestamp=1792586094` 同量级、相邻时间）→ **verified timestamp 直接作为 `client-data.timestamp` 来源**（11 次/窗口，每请求）。
2. **`reqSignContentWithPath:ticket:timestamp:`**：入参 x4 = `0x6ad8c684`（同一 timestamp），x3 指向对象内存含 ASCII **`003f9d81…`** = 抓包 `x-tt-token` 前缀（模板 `x-tt-token: 003f9d81f85f…`）→ **`bd-ticket-guard-client-data.req_content` 的 `ticket` 字段 = x-tt-token 值**（不是独立下发的 ticket）。返回对象内存 +0x18 起含 ASCII **`ticket=0…`** → req_content 是 `ticket=<token>…path…timestamp…` 组合串。
3. **`reeRequestSignForPath:…`**：`privateKey` 指针整轮恒定（tg2: `0xdecfaac30`；tg3 另见 `0x280640400`）→ 同一 Keychain `SecKey` 复用；调用 10 次/窗口（每请求），但底层 `SecKeyCreateSignature` 仅 1–3 次 → 每请求只做有限签名/或结果缓存。
4. **`SecKeyCreateSignature`（TicketGuard 域调用，lr=`+0x9ee43d0`、栈 `+0x9ee4004`）**：
   - 输入：`SecKeyRef`（恒定）、`data_len = 461 / 479` 字节（CFData）
   - 输出：**DER ECDSA 签名**，内存 `30 45 02 21 00 9f 40 84 68…`（长度 0x47=71B）与 `30 44 02 20 07 db c2…`（0x46=70B）→ **P-256 ECDSA/DER**
   - 与抓包对拍：`bd-ticket-guard-client-data.req_sign` = 96 字符 base64 = **71 字节**，长度与 DER 结构完全吻合 ✓
5. **`addHeadersToUseTeeStaticSign:tsSign:expireInterval:`（tg3 tee_in）**：
   - `tsSign` 对象内存 +0x18 起含 ASCII **`ts.1.4d247225f7…`** = 抓包 `bd-ticket-guard-static-ts-sign` / `client-data.ts_sign` 的**同一字符串前缀** ✓
   - `expireInterval = 86400`（24h TTL）→ **static sign 不每请求重签**
   - 触发 17 次/窗口（每请求注入缓存值）
6. **`SecItemCopyMatching`**：tg3 中 2 次（lr `+0xe6daf6c`、`+0x9ee161c`），返回 `-25300 (errSecItemNotFound)` 后 `0 (success)` → 私钥/证书有**查询→（创建/写入）→命中**的 Keychain 生命周期痕迹（具体 query 属性因本轮读法缺陷未解析，见 C-TG-01）。
7. 请求对象本身不是 ObjC 对象（`handleTTNetRequestIfNeeded:` 等的 request 参数为 C++ wrapper，符合 `docs/DYNAMIC_20261021.md` 的 request filter C++ 对象结论）；`reqSignContent` 等字符串参数在 arm64e 下带 PAC 指针认证，普通 isa 判定不可靠。

### 1.3 与抓包模板的字段级对拍

`artifacts/pure_client/templates.json` 解码（like #1）：

| client-data 字段 | 抓包长度 | 值形态 | 运行期对应证据 | 判定 |
| --- | --- | --- | --- | --- |
| `req_content` | 20 | `ticket,path,timestamp` | `reqSignContentWithPath:ticket:timestamp:`（10 次/窗口）返回对象含 `ticket=0…` | ✅ 来源函数已证；**精确拼接格式未取全**（C-TG-03） |
| `timestamp` | 10 | `1792586094` | `getVerifiedTimestamp:signReport:` 返回 1792586372（unix 秒） | ✅ 已证 |
| `req_sign` | 96 (b64) = **71B** | DER ECDSA（`MEYCIQDy…`） | `SecKeyCreateSignature` 输出 **71B DER** | ✅ 长度/DER 结构一致；被签原文待取（C-TG-03） |
| `req_sign_ree` | 44 (b64) = **32B** | 原始二进制 | `reeRequestSign…` 每请求 10 次（输出未读到） | ⚠️ 32B → **疑 HMAC-SHA256**；算法/密钥待证（C-TG-04） |
| `ts_sign` | 116 | `ts.1.<hex>` | `addHeadersToUseTeeStaticSign` 的 tsSign = `ts.1.4d247225f7…` | ✅ 同一值/前缀 |
| `ts_sign_ree` | 113 | `ts.1.<hex>` | 同 REE 分支（未直接读到） | ⚠️ |
| `ree_opt_ab_group` | 14 | `ios_release_4010` | 未观测（常量，静态可查） | ⚠️ |
| `bd-ticket-guard-client-cert` | 112 (b64≈83B) | 证书/公钥派生 | `BDTGCertLoader` 0 调用（已缓存） | ⚠️ 获取链未观测（C-TG-05） |
| `bd-ticket-guard-ree-public-key` | 88 (b64) = **64B** | P-256 公钥 X‖Y | 私钥签名 + 公钥随头上送（服务端可验签） | ✅ 结构一致（推理） |
| `bd-ticket-guard-static-sign` | 88 (b64) | DER ECDSA ~64B | TEE static sign 注入（17 次/窗口） | ✅ 通道已证 |
| `bd-ticket-guard-sec-ts` | 48 (b64) | `#1is…` | `getVerifiedTimestamp` 等（sec-ts 具体生成点未抓） | ⚠️ C-TG-05 |
| `bd-ticket-guard-key-sign` | 120 | hex（生成于 attest/KEY 链） | attest 分支 0 调用 | ⚠️ |

---

## 2. 纯协议可复刻性判定

| 子项 | 判定 | 依据 | 置信度 |
| --- | --- | --- | --- |
| **`req_sign`（req 主签名）** | **不可纯算复刻（当前路径）**：需要 Keychain `SecKey` 私钥做 ECDSA P-256；私钥不可导出（SecKeyRef 由 Security 框架托管，签名只经 `SecKeyCreateSignature` 完成） | 观测到每请求 REE 签名方法 10 次、底层 SecKey 签名 1–3 次 + 71B DER 输出；未发现私钥导出路径 | 中高 |
| `req_sign` 是否 **REE 软件 P-256** | **待定**：若私钥是 App 用 `SecKeyCreateRandomKey` 生成并存入 Keychain（无 `kSecAttrTokenID`），签名本身不需要 SE/TEE，但私钥仍不可导出 → 纯算仍缺私钥；若可用某种方式获取私钥（白盒/越狱读 keychain），则可纯算 | SecItemCopyMatching 出现 `errSecItemNotFound→success`（创建痕迹）；ticket 与公钥头表明服务端持公钥验签 | 待证（C-TG-01） |
| **`req_sign_ree`（32B）** | **可能可纯算**：32B 原始二进制最像 HMAC-SHA256（对称），不依赖 SecKey；若密钥由服务端/配置下发或可派生，则本地可算 | 长度 32B；REE 分支存在 `hmacError` 参数（命名即暗示 HMAC） | 中（C-TG-04） |
| **`ts_sign`/`static-ts-sign`（`ts.1.<hex>`）** | **不需要本地算**：观测到运行期直接使用 `ts.1.4d2472…` 值（与抓包一致），TTL 86400 → 属**服务端下发/缓存**的可复用凭证 | tee_in `tsSign` 内存 = 抓包同值；expire=86400；SecKey 签名低频 | 中高 |
| **TEE 是否必须** | **不是每请求必须**：static sign 24h 复用、SecKey 签名 1–3 次/启动窗口；但**首次生成 static sign/私钥/cert 是否依赖 TEE 未证** | 触发计数与 TTL | 中 |
| **client cert 获取链** | **未观测**：冷启动 0 次 CertLoader/CertManager → 证书已缓存于 Keychain；抓包中 `client-cert: cHViLkJJM1l4…`（112 b64，解码前缀 `pub.BI3YxYV4gU4yXACI…`）→ 疑似"公钥+签名"结构包 | 方法 0 调用 + 抓包值形态 | 低（C-TG-05） |
| **ticket 获取请求** | **ticket = x-tt-token（passport token）**，不是独立 ticket 接口 | `reqSignContent` 的 ticket 参数内存 = `003f9d81…` = 抓包 x-tt-token 前缀 | 中高 |

> **纯协议 e2e 结论**：`bd-ticket-guard-*` 头可复刻的部分 = `ts_sign`/`static-ts-sign`/`static-sign`（服务端下发或缓存值可复用，TTL 24h）+ `req_content/timestamp`（可本地生成）；**不可复刻的核心 = `req_sign`（需 Keychain 私钥）**；**最大突破口 = `req_sign_ree`（32B，疑 HMAC，若能拿到密钥则纯算可行）**。

---

## 3. 未解项 + 下一步最小动作

| 编号 | 未解 | 下一步最小动作（推荐优先级） |
| --- | --- | --- |
| **C-TG-01** | 私钥类型/生成方式（REE P-256 vs SE/TEE、是否 `kSecAttrTokenID`、公钥与 client-cert 关系） | hook `SecKeyCopyAttributes`（对返回 CFDictionary 用 `CFDictionaryGetValue`+`CFStringGetCString` 读，不导出私钥）、`SecKeyCreateRandomKey`、以及**正确解析** `SecItemCopyMatching` 的 query（`kSecClass/kSecAttrApplicationTag/kSecAttrTokenID`）与 result（`CFTypeRef*` **二次解引用**） |
| **C-TG-02** | `addClientDataToRequest:` 0 调用 → client-data 头的真实写入点（可能为新实现/Rust-C++ 路径或由 reeAddUseTicketHeaders 内部组合） | 静态逆 `reeAddUseTicketHeaders` 0x109ef8e60 与 `handleTTNetRequestIfNeeded:` 0x109f04ea4 的 C++ 调用；或 hook TTNet request filter（`invoke=0x109f04da8`）内部的 set-header helper |
| **C-TG-03** | `req_content` 精确拼接 + `SecKeyCreateSignature` 被签原文（461/479B） | 用 **CF 函数**（`CFDataGetBytePtr/CFDataGetLength`、`CFStringGetCString`）而非 `objc_msgSend` 读 CFData/CFString；hook `SecKeyCreateSignature` 时 dump 全部 461/479B → 与 `ticket=003f9d81…,path=…,timestamp=…` 拼装对拍 |
| **C-TG-04** | `req_sign_ree` 算法与密钥 | hook `CCHmac`/`CCHmacOneShot`（libcommonCrypto 导出）筛选 32B 输出 + 调用栈（TicketGuard 域）；dump `hmacError` |
| **C-TG-05** | client-cert 下发链 / sec-ts 生成点 / key-sign 来源 | 清缓存对照需 Lead 批准（会触发设备注册/证书重取）；或静态逆 `BDTGCertLoader`/`BDTGCertManager` + 抓 `/passport/user_info/get_sec_ts/` 等启动响应体 |
| **C-TG-06** | TEE 是否服务端强制（若强制则纯算必须伪造 static-sign/cert 链） | 用本地 P-256 公钥验证抓包 `req_sign`（`bd-ticket-guard-ree-public-key`）→ 判定签名算法/格式；再离线构造相同格式数据做验签测试 |

---

## 4. 复现

```powershell
# 启动即触发（不点业务按钮）
.\.venv\Scripts\python.exe projects\soda_music\dynamic\dyn_run.py `
  --spawn --js projects\soda_music\scripts\dyn_tg_probe1.js --duration 20 --outname tg2
.\.venv\Scripts\python.exe projects\soda_music\dynamic\dyn_run.py `
  --spawn --js projects\soda_music\scripts\dyn_tg_probe2.js --duration 55 --outname tg3

# 证据汇总（生成 dynamic/ticketguard/summary.md：事件计数 + client-data 字段表）
.\.venv\Scripts\python.exe projects\soda_music\scripts\dyn_tg_report.py `
  20261021_220331_tg2 20261021_220448_tg3
```

证据：
- `dynamic/ticketguard/raw/*.events.jsonl` + `*.meta.json`（3 轮原始事件）
- `dynamic/ticketguard/summary.md`（自动汇总 + 模板字段级表）
- `dynamic/ticketguard/crash/SchubertAppStore-2026-10-21-220558.ips`（工具侧 abort 证据）

---

## 5. 边界与风险

1. **2 次 app 终止均由本任务 hook 侧 ABI 误用导致**（对非对象指针/out-param 调 `objc_msgSend`），`.ips` 已留存，非目标反注入、非检测触发；后续读法必须：CF 类型用 CF API、C++ 对象不做 ObjC 调用、out 参数先解引用。
2. 设备隧道/代理、App 安装与数据未改动；未导出私钥；未点业务按钮；未重放业务请求。
3. 观测盲区：`reeRequestSign` 返回值对象为 CF/C++（OC 读法失败）；`addClientDataToRequest` 未触发；证书加载路径因缓存未触发；`req_content` 完整字符串未 dump（受 PAC/非 ObjC 影响）。
4. 用时约 40 分钟（含 3 轮 probe），单轮 spawn 最小 hook；同类失败已按纪律停止（第 3 轮崩溃后未再 spawn）。
