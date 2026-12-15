# Keeta 3.14.200 设备注册 / 风控 全链取证与参数谱系

- 目标：Keeta 3.14.200（`com.sankuai.sailor.ifooddelivery`），设备 iPhone 7 Plus（`iPhone9,4` / `D111AP`）/ iOS 15.8.8
- 二进制：`ipa/Keeta.orig`（arm64 thin，imagebase `0x100000000`）
- 方法边界：**纯盘上采集证据 + 静态二进制**。本次全程未连接设备、未注入 Frida、未 spawn App；因此**没有做任何动态单变量实验**，谱系表"单变量验证"列按"离线重算一致 / 静态路径确证 / 未验证（需设备）"三档如实标注。
- 生成时间：2026-11-15

---

## 0. 证据清单与可用性

| 文件 | 内容 | 本次用法 |
|---|---|---|
| `capture/stage14b_device.jsonl` | 冷启动全量事件流 3047 行（ALLHDR 1023 / SETHDR 864 / SAK_SIGEN 609 / SETBODY 189 / SETURL 116 / SETMETHOD 106 / GUARDFP 56 / ADDHDR 47 / SETHDRS 32 / BOOTFILE 2 / LAZY_DONE 2 / GUARD_GETFP 1） | 主证据：时序、header 谱、body 摘要 |
| `capture/stage8a_device.jsonl` | 349 行，含唯一一次带完整设备信息 body 的 POST | 设备注册 body 字段实证 |
| `capture/stage9a_device.jsonl` | 349+ 行，BOOTFILE 装了 54 个 hook（含 `ATT.attest/ATT.chal/C.CCCrypt/C.CCHmac/KC.SecItem*`） | App Attest hook 覆盖面证据 |
| `capture/crypto2_device.jsonl` | 69 行，8 个 crypto hook（CCCryptor/CCHmac/CC_SHA256/CC_MD5）| 证明该窗口内**没有** CCCrypt/CCHmac 调用，只有 MD5 |
| `capture/cap_20261115_015518.jsonl` | 8 行，早期 warm-up：BOOT + Keychain 探测 | `SecItemCopyMatching` 返回 `-25300`（errSecItemNotFound） |
| `capture/stage11a/12a/13a_device.jsonl` | 线缆级 SSL 明文（TLSW / REQ / NW） | Cookie 族实证 |
| `artifacts/mtgsig_oracle.jsonl`、`artifacts/nb_oracle.jsonl` | mtgsig 样本语料 | 未用于本报告（mtgsig 由另一子代理负责） |

**关键限制（必须随结论一起读）**：

1. **响应体未采集**。stage14b/stage8a 的 hook 只记请求侧（SETURL/SETMETHOD/SETHDR/SETBODY/ALLHDR）与本地计算点（JSONIN/JSONOUT）；服务端返回内容只剩 gzip 原始字节或 `JSONOUT` 片段。→ 凡"服务端下发"判定都靠**响应头/后续请求的使用关系**推断，本报告一律标 `服务端下发（推断）`。
2. **`/uuid/oversea/ios/register` 与 `/uuid/oversea/ios/update` 从未被任何采集文件捕获**（`grep -R "uuid-eu\|/uuid/oversea"` 在 `capture/*.jsonl` 无命中）。ONI 注册的"请求行+响应"这一环**缺失**，只能靠 stage8a 的 body + 静态反推。
3. stage14b 的事件顺序 **不等于** 严格时间序（同一请求的 SETHDR 快照会被后续事件穿插）；秒级时间取自 mtgsig `a4` 与 appSession 内嵌微秒时间戳。
4. `GUARDFP` 事件的 `dfp` 值被 harness 折叠成 `"<tid:1>"` 占位，原文只在唯一一条 `GUARD_GETFP`（事件 685）里拿到。

---

## A. 冷启动设备注册全链时序

### A.1 时间基准

stage8a 的 `extension` 里 `appSession = B94B95E8-9BAD-4C69-9C21-F51F1046916B` + `1794682855754994`（`capture/stage14b_device.jsonl:135,163,201`）。
该 16 位尾 `1794682855754994` 解析为 **1794682855.754994 秒**，与 mtgsig `a4=1794682856` 同秒 → **它是一次 App 会话的起点 T0**，本报告所有相对时间以 `T0 = 1794682855.755` 为基准。

### A.2 时序表（只列首现 + 关键链）

`事件 i` = `stage14b_device.jsonl` 的 0-based 行索引（行号 = i+1）。

| 事件 i | 相对时间 | 触发方（静态/推断） | 方法 | host + path | 关键 header | body 摘要 | 响应 |
|---|---|---|---|---|---|---|---|
| 15 | 采集前 | SnapKit SDK | GET | `api.snapkit.com/v1/config` | — | — | — |
| 50 | 采集前 | i18n SDK | GET | `i18n-eu.mykeeta.com/api/openapi/v1/getRegionConfigs` | `sailor-net-flag` | — | 下发 region/cityId 表（HK/SA/MO/BR/GG…），stage8a JSONIN 120901B 即此内容 |
| 66 | 采集前 | i18n SDK | GET | `i18n-eu.mykeeta.com/api/openapi/v1/metaConfig` | — | — | 下发 SDK 配置 |
| 79 | 采集前 | i18n SDK | GET | `i18n-eu.mykeeta.com/api/launch_admin/phone/getVirtualPhoneRule` | — | — | — |
| 140 | 采集前 | TikTok 埋点 | POST | `analytics.us.tiktok.com/api/v1/app_sdk/cache/config` | — | — | — |
| 183 | 采集前 | TikTok 埋点 | POST | `analytics.us.tiktok.com/api/v1/app_sdk/config` | — | — | — |
| 258 | 采集前 | 实验平台 | POST | `fooddelivery-eu.mykeeta.com/api/sailor/v6/ab/exp/strategy` | — | — | 实验分组（globalExp） |
| 408/434 | T+0.25s | 业务 | POST | `fooddelivery-eu.mykeeta.com/api/v1/channel/launch/task/list` | `mtgsig` (a4=1794682856) | — | — |
| 485/544 | T+0.25s | 业务 | POST | `fooddelivery-eu.mykeeta.com/api/v1/traffichaven/guide/attribute-report` | `mtgsig` | — | — |
| 497 | T+0.2s | 埋点 | POST | `catdot-eu.mykeeta.com/broker-service/applog` | — | — | — |
| **599** | T~0.3s | DD 动态化 SDK | POST | `dd-eu.mykeeta.com/config/kflexbox/checkList` | `sailor-net-flag: MTPT.DD` | n=486 `{"cpuNumbers":2,"extraParams":[{"key":"oversea_ddd_region","value":"GG"}],"dddVersion":"1.7.74","channel":"Alpha","displayHeight":736,...}` | 下发 flexbox bundle 清单 |
| **625** | **T+0.25s** | **SAKGuardDeviceFingerprint**（`GUARD.getFp@0x10033e09c` / `FP.dfp@0x1003339b0` hook 已装，`stage14b` BOOTFILE） | POST | **`pikachu.mykeeta.com/fingerprint/v1/info/report`** | `mtgver: 5.0`、`sailor-net-flag: MTXA.MSP`、`mtgsig`、`pragma-unionid`、`pragma-os` | n=2363 `{"encryptVersion":"3","src":"1","fingerPrintData":"QR/SUMwRi0bGSA5...=="}`（`encryptVersion=3`；另有 704B / 2063B 变体） | 200（无体记录） |
| 648/650 | T+0.25s | 同上（带 csec 参数版本） | POST | 同上 + `csecpkgname/com.sankuai.sailor.ifooddelivery&csecplatform=2&csecversion=1.0.15.1-i18n&csecversionname=3.14.200` | 同上 | n=2363 同上 | — |
| 704 | T~0.4s | DD 动态化 SDK | POST | `dd-eu.mykeeta.com/config/kflexbox/checkList` | `MTPT.DD` | n=2063（bundles 带版本，如 `kflexbox_sailor_c_area_preheat 0.0.138`） | — |
| **734** | T~0.5s | **ONI / uuid SDK 日志** | POST | **`data-sdk-uuid-log-hk.d1.mykeeta.com?region=GG&cityId=1234567890&appId=517`**（无 path） | `SAK_SIGEN=1` ×2 | body/header 均为 `null`（hook 未取到 → 该请求可能复用了上一请求的描述符） | — |
| 801 | T~0.7s | horn | POST | `h-eu.mykeeta.com/horn_ios/mergeRequest` | `MTPT.Horn`；`id=0000000000000A5C200B5A1A44B57A2601428729474EBA179464971249020544` | — | — |
| 824 | T~0.9s | logan | POST | `logan-eu.mykeeta.com/logger/upload.query` | `MTPT.Logan` | — | — |
| 982/1000 | T+1.25s | DD 配置 | POST | `dd-eu.mykeeta.com/config/titansx/checkList`、`/config/alita/checkUpdate` | `MTPT.DD` | — | — |
| 1251/1277 | T+2.25s | 业务 | POST | `fooddelivery-eu.mykeeta.com/api/edgedata/v1/rule/fetch` | `mtgsig` | — | — |
| 1364 | T~4s | logan | POST | `logan-eu.mykeeta.com/logger/upload2.file` | — | — | — |
| 1480/1487 | T~6s | 网络 SDK | POST | `lbshark-eu.mykeeta.com/api/multi/loadbalance`、`nwshark-eu.mykeeta.com/mapi/networktunnel.bin` | — | — | 选路 |
| 1506…1786 | T~7–12s | 埋点（9 台 `.d1/.d.mykeeta.com`） | POST | `p2-hk/m6-hk/s1-hk/route-stats-hk/p10-hk/p14-hk/bd0-hk.d/p13-hk/m4-hk` | — | — | — |
| 1814/1844 | T+13.25s | 业务 | POST | `fooddelivery-eu.mykeeta.com/gundam/component/top` | `mtgsig` | — | — |
| 1880/2028 | T+13.25s | i18n | POST | `i18n-eu.mykeeta.com/api/openapi/v1/batchPackage` | `mtgsig` | — | — |
| 1894/1933 | T+13.25s | 升级 | POST | `dd-eu.mykeeta.com/appupdate/mach/checkUpdate` | — | — | — |
| 1896/2102 | T+13.25s | 账号 | POST | `fooddelivery-eu.mykeeta.com/api/compcenter/v1/account/getAccountDeregistrationStatus` | `mtgsig`；`userId=-1` | — | 未登录 |
| **2430** | **T+20.25s** | **SAKGuard v5 风控栈** | POST | **`pikachu.mykeeta.com/v1/scfg?region=GG&cityId=1234567890&appId=517`** | `mtgver: 5.0`、`sailor-net-flag: MTXA.MSP`、`mtgsig`(a4=1794682876)、`SAKModelSDKVersionKey: 4.0.203-i18n-11`、`mtcp-version: 1`、`yodaReady: native`、`yodaVersion: 1.15.9.1-i18n`、`nvt: 1`、`pragma-unionid`、`pragma-os`、`X-SAKHTTPCache-IgnoreQueryKey: __reqTraceID` | n=480 `{"os":"iOS","data":"vKIAEAuRp2HPUiMTW9Z2...","mtg_version":"5.21.10"}`；另有 x-www-form-urlencoded+gzip 322B 变体（i=2496-2500） | gzip 1778B / 630B（**首跳风控配置**） |
| 2453 | T+20.25s | 同上（带 csec） | POST | 同上 + csec 参数 | 同上 | 同上 | — |
| **2537** | **T+21.25s** | **SAKGuard v5 风控栈** | POST | **`pikachu.mykeeta.com/v5/device-info?region=GG&cityId=1234567890&appId=517`** | 同 `/v1/scfg` 全集（a4=1794682877） | **n=14024** `{"data":"QR/SUMwRi0bGSA5ypB4eJqhVGXr...==dZ4cYfz+ELLlvDgudjnZeMIB..."}`（`=` 后又接 base64 → **多段拼接**） | gzip 1656B |
| 2560 | T+21.25s | 同上（带 csec） | POST | 同上 + `csecpkgname=com.sankuai.sailor.ifooddelivery&csecplatform=2&csecversion=1.0.15.1-i18n&csecversionname=3.14.200` | 同上 | 同上 | — |
| 2371/2655 | T+21s | TikTok 埋点 | POST | `analytics.us.tiktok.com/api/v1/app_sdk/monitor` | **`X-TT-Signature: 8QTE5mNuD1CzHhW/+pNE9c4a53h3cCpMMlNtZ74ApT0=`**（另一次 `sEU7RiFu...`） | gzip 1427B | — |
| **2705** | **T+31.25s** | **SAKGuard v5 风控栈** | POST | **`pikachu.mykeeta.com/fingerprint/v1/app/bio/info/report?region=GG&cityId=1234567890&appId=517`** | 同 `/v1/scfg` 全集（a4=1794682887） | n=667 `{"index":"1","encryptVersion":"1","fingerPrintData":"QR/SUMwRi0bGSA5...==thEfJwb9QuvhI2QcrsvbWowDiJxTHSNq..."}` | — |

**时序结论（可直接引用）**：

1. **v5 风控三段式不在冷启动最前面**：`/v1/scfg`(T+20.25s) → `/v5/device-info`(T+21.25s) → `/fingerprint/v1/app/bio/info/report`(T+31.25s)，比首批业务请求（T+0.25s）晚约 20 秒。中间夹着 DD 配置、选路、埋点。
2. **最早出现的风控类请求是 `/fingerprint/v1/info/report`（T+0.25s）**，与首批业务请求同一秒，`encryptVersion=3`。
3. **`data-sdk-uuid-log-hk.d1.mykeeta.com`（T~0.5s）是 ONI/uuid SDK 的日志上报**，不是注册端点；它的 header/body 在采集里为 `null`，只留下 `SAK_SIGEN=1`。
4. **ONI 注册/更新请求从未出现在采集里** → 注册发生在采集开始之前（localId/idfv/signature 已经是既有状态），或走了未插桩路径。

### A.3 请求分类判定

| 类别 | 判据 | 命中 |
|---|---|---|
| **设备注册链（ONI / OneID）** | host 属 `uuid-eu/uuid.mykeeta.com`，或 header `sailor-net-flag: MTPT.UUID`，或 body 含 `appInfo/deviceInfo/idInfo/extension` 六键 | 静态端点：`/uuid/oversea/ios/register`、`/uuid/oversea/ios/update`；采集侧唯一实证：`stage8a_device.jsonl:338-348` 的 POST body（935B）+ `uuidSessionId`/`uuidRequestId`/`MTPT.UUID`；日志侧 `data-sdk-uuid-log-hk.d1.mykeeta.com`（i=734/1532） |
| **设备指纹 / 风控链（SAKGuard v5）** | host = `pikachu.mykeeta.com`，或 `sailor-net-flag: MTXA.MSP`，或 header 含 `mtgver: 5.0` | `/fingerprint/v1/info/report`(i=625/648/650/864/865)、`/v1/scfg`(i=2430/2453/2455)、`/v5/device-info`(i=2537/2560/2562)、`/fingerprint/v1/app/bio/info/report`(i=2705/2728/2730) |
| **配置下发（非风控但前置）** | `dd-eu /config/*checkList`、`/config/*checkUpdate`、`i18n-eu /api/openapi/v1/*`、`lbshark/nwshark` | i=599/704/982/1000/1894/1896/50/66/317/1880/1480/1487 |
| **业务** | `fooddelivery-eu` 下 `/api/sailor/*`、`/api/v1/*`、`/gundam/*`、`/api/compcenter/*`、`/api/edgedata/*` | i=258/408/485/1251/1814/1951/2102 等 |
| **埋点 / 日志** | `*.d.mykeeta.com`、`*.d1.mykeeta.com`、`catdot-eu`、`logan-eu`、`h-eu/horn_ios`、`analytics.us.tiktok.com` | i=497/801/824/1364/1506-1786/2371/2655 |
| **无关第三方** | `api.snapkit.com`（SnapKit）、`analytics.us.tiktok.com`（TikTok 埋点 SDK，自带 `X-TT-Signature`） | i=15/140/183/2371 |

**`X-TT-Signature` 结论**：只出现在 `analytics.us.tiktok.com/api/v1/app_sdk/monitor`（`stage14b_device.jsonl:2655-2665` 值 `8QTE5mNuD1CzHhW/+pNE9c4a53h3cCpMMlNtZ74ApT0=`；`:2673` 值 `sEU7RiFu2OmC17S5nK0e4pL8rbQEmLZ3dsNLzEAQbZw=`，body gzip 1427B），是 **TikTok 埋点 SDK 自己的签名，与 Keeta 设备注册链无关**。基础库静态里有 `X-TT-Signature` 的字节但没有 Keeta 侧引用。

---

## A.4 参数谱系表（交付核心）

来源四选一：**静态常量 / 本地生成 / 服务端下发 / 派生**。未证实的标 `未定` 并附证据缺口。
验证档位：`离线重算一致`（用采集值重算逐字节命中）/ `静态路径确证`（生产者 IMP + 指令级路径）/ `未验证`（需设备）。

### A.4.1 设备注册 body 字段（stage8a，935B POST）

| 字段 | 来源 | 生成算法或接口 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| `secondaryDeviceInfo.signature` = `f57278dcb0b3c19325f6dc335eac8852` | **派生** | **`MD5(idfv 的 UUIDString，大写、保留 "-"）` 取小写 32hex**。静态生产者 `0x100334bf8`（len=0x1a0）：`0x1032917d4` 取 `UTF8String` → `0x10329238c` 取长度 → `bl 0x10328c854`(`_CC_MD5` 桩) → `0x103291744` 包 NSData(len=0x20) → 16 次循环拼 hex | 安装级；idfv 不变则恒定；随 body 每次注册上报。静态消费点：`-[ONIDeviceInfo setupDeviceInfoWithExtraInfo:]` `0x1028a06d4` 的 `0x1028a0884~0x1028a0898` 段调 `-[ONISecondaryDeviceInfoModel setSignature:]` 桩 `0x10345e2c0` | **离线重算一致**：`md5("C6176C0A-359E-4B7B-8332-9EF7280B7B2C") == f57278dcb0b3c19325f6dc335eac8852`；对照组 md5(小写)/md5(去横线 hex)/sha1/sha256/13×13 拼接组合全部不命中 |
| `idInfo.localId` = `c6176c0a359e4b427b83329ef7280b7b2c2fa20c254689fd9e`（50 字符） | **派生**（含 idfv 字节）+ 尾部 8B `未定` | 结构实锤（hex 级）：`idfvHex[0:14] + "42" + idfvHex[14:32] + tail16`；字节级等价于 `idfvBytes[0:7] + 0x42 + idfvBytes[7:16] + 8B`。存放：keychain `com.meituan.localID`（CFString `0x10453c358`，代码引用 `0x1028a3780/0x1028a37f0/0x1028a3874/0x1028a38d0` 全在 ONIKeychainStorage 区）+ 完整 access-group 串 `genp/FSS9ANCQ68.com.meituan.access/com.meituan.localID` @`0x103a6797f`。读取 token 名 `kONILocalIDAccessToken`（CFString `0x10453cbb8`，引用 `0x1028a6d30/0x1028a6d50/0x1028a6d8c/0x1028a6db4` 全在 `-[ONIOneIDMaker localID]` `0x1028a6d1c` 内） | 安装级持久（keychain）；`-[ONIOneIDMaker localID]` 懒加载：取 `[self+0x28]`(_localID) 非空即 copy 返回，空则用 `ONIKeychainStorage`(`classref 0x104e2e7b8`) 新建 → 存回 ivar | **离线重算一致（部分）**：`localId[0:14]==idfvHex[0:14]`、`localId[16:34]==idfvHex[14:32]` 逐字符验证成立；**tail16 `2fa20c254689fd9e` 生成算法未定** |
| `idInfo.sessionId` = `f122437726ef4d94c89d65d06659db85efbaa2c540235e649e`（48hex） | **本地生成** | 头 32hex 是**合法 UUIDv4**（`f1224377-26ef-4d94-c89d-65d06659db85`：version nibble=`4`、variant nibble=`c` ✓）+ 尾 16hex（`efbaa2c540235e649e`，非十进制时间戳）。生成者定性：`-[ONIOneIDMaker UUIDFormOneIDWithLog:]` `0x1028a61b0`(len=0x98) **函数内无任何 CommonCrypto/哈希调用、无常量表 adrp**，栈上只有 GOT `0x104291ed8` + double `0x1034c93e8`(=1000.0) → UUID 由 `NSUUID` 产生，**不是哈希派生** | 与请求头 `uuidSessionId` **同值**（见下）→ 单次注册会话级 | **静态路径确证**（UUID 形态 + 生成器无哈希）；尾 16hex 语义**未定** |
| `idInfo.requiredId` = `4` | **静态常量** | 位掩码，声明本次注册要哪些 id（文档级：非 1/2/4 的猜测不做） | 常量 | **静态路径确证**（body 恒定值，单样本） |
| `keyDeviceInfo.idfv` = `C6176C0A-359E-4B7B-8332-9EF7280B7B2C` | **本地（系统 API）** | `-[UIDevice identifierForVendor].UUIDString`。静态候选生产者 **`0x1021a7ae4`(len=0xa8)**：`ldr x0,[0x104e2206f8]`(classref) → `objc_opt_new`；`ldr x2,[0x104dc3098]` = **selref `identifierForVendor`** → `bl 0x1033e35a0`(objc_msgSend)；**失败路径 `0x1021a7b70` 返回 CFString 空串 `0x10443db98`（不是 nil）** | 安装级；同 vendor 内稳定；卸载重装可能变化 | **静态路径确证**（selref 直证）；该 getter 的**宿主类未定**（classref `0x104e2206f8` 在 `__DATA` 的 chained-fixup 区，静态未解出类名） |
| `deviceInfo.deviceModel` = `iPhone 7 Plus` | 本地（系统） | `UIDevice.model` 的人类可读名 | 设备级 | 静态路径推断，未做动态 |
| `deviceInfo.isJailBreak` = `false` | 本地生成（派生） | 越狱路径探测结果：stage8a `JSONIN n=2279` 是约 60 条路径的检测表（`/bin/bash`、`/Applications/Cydia.app`、`/Library/MobileSubstrate/MobileSubstrate.dylib`、…、`/usr/sbin/frida-server`），`JSONOUT {"n":0}` = 命中 0 条 → false | 每次注册重算 | **离线重算一致**（检测表输入 → 输出 0 命中 → false 自洽） |
| `appInfo.app` / `appName` / `sdkVersion` / `version` = `com.sankuai.sailor.ifooddelivery` / `iSailor` / `0.0.14-i18n` / `3.14.200` | **静态常量** | bundle id / Info.plist | 版本级 | 静态常量（多来源一致） |
| `communicationInfo.nop` = `Carrier` | 本地（系统） | 运营商信息；此处回落为字面量 `Carrier` | 设备/网络级 | 静态路径推断，未做动态 |
| `environmentInfo.*`（osName/iOS、timeZone/US/Pacific、osVersion/15.8.8、clientType/iphone、model/D111AP、platform/iOS、machine/iPhone9,4、languageCode/zh、diskSize/127968497664、countryCode/US、calendarIdentifier/gregorian） | 本地（系统） | 对应 `UIDevice`/`NSLocale`/`NSTimeZone`/`NSFileManager`(diskSize) 等。模型组装器 = `ONIEnvironmentInfoModel`（16 props，含 `bootTime`/`networkType`/`ssid`/`bssid` 未出现在本次 body） | 设备级，部分随设置变化 | 静态路径确证（模型类 props 与 body 键一一对应） |
| `extension` = `{"tsTestKeychainFileValue":"","source":"","btSessionID":"A0EB8316-C059-4069-B863-AE9205F51466","isTF":false,"tsTestIOFileValue":""}` | **本地生成** | `btSessionID` 是本地 UUID；`isTF`=`false`（TestFlight 标志）；`tsTestKeychainFileValue`/`tsTestIOFileValue` 为空串（测试探针位） | 会话级 | **离线重算一致**（JSONOUT 原文逐字节等于 body 内嵌串） |

### A.4.2 设备注册 header 字段

| 字段 | 来源 | 生成算法或接口 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| `uuidSessionId` = `f122437726ef4d94c89d65d06659db85efbaa2c540235e649e` | **本地生成** | 与 body `idInfo.sessionId` **同值**（同一次注册内一致）。注入点实锤：CFString `0x10453cbd8`（len=13）→ 全镜像**唯一** `adrp+add` @ **`0x1028a8a70`**（在 func `0x1028a893c` len=0x2f4 内）→ `0x10321e25c`（setObject:forKey:）→ `0x10346cd80` | 一次注册/更新请求 | **静态路径确证**（唯一注入点 + 值等值实证） |
| `uuidRequestId` = `d77296cb6cee46656b8b7673e4b277033678c8b27914d44603` | **本地生成** | 同函数 `0x1028a893c`：CFString `0x10453cbf8`（len=13）→ 唯一 `adrp+add` @ **`0x1028a8ac8`** → 同两条 setObject 链。首 32hex `d77296cb-6cee-4665-6b8b-7673e4b27703` 是 **UUIDv4**（version=`4`、variant=`6`=0110 ✓） | 单请求（每次请求新值） | **静态路径确证**；尾 16hex `3678c8b27914d44603` 语义**未定** |
| `sailor-net-flag` | **静态常量（按通道取族）** | 取值谱：`MTPT.UUID`(注册) / `MTPT.Passport`(i=461) / `MTPT.DD`(i=596/609/701/714/845-852) / `MTPT.Lx`(i=793) / `MTPT.Horn`(i=798) / `MTPT.Logan`(i=821) / `MTXA.MSP`(i≥2566，pikachu 三端点全用)。注册链注入点与 uuidSessionId 同函数：CFString `0x104442b8`="sailor-net-flag"、`0x10453c9d8`="MTPT.UUID"，`0x1028a8ad8/0x1028a8ae0` 装载后 `0x103236288`(setValue:forHTTPHeaderField:) | 每请求按通道 | **静态路径确证 + 值谱实证**（不是单一固定值，任务书假设需修正） |
| `mtgsig` | 本地生成（TNCryptor 白盒） | **本文只引用，不深入**（另一子代理负责）。形态：`{"a0":"2.5","a1":"<UUID 恒定>","a3":25,"a4":<秒>,"a5":"<b64 长串>","a6":0,"a7":"<b64 44B>","a8":"<56hex>"}`。`a1` 进程内恒定（疑 keychain 持久 UUID），`a8` 28B（安装绑定） | 秒级 a4；同一 a4 秒内跨请求复用；不同 URL 不同 a5 | 引用 |
| `User-Agent` | **静态模板** | `com.sankuai.sailor.ifooddelivery/19350 (unknown, iOS 15.8.8, iPhone, Scale/3.000000)`；写入点在 pragma 头族总装器（见下） | 全局 | 静态路径确证 |
| `pragma-os` | **静态模板 + 运行时填充** | `MApi 1.1 (mtscope 3.14.200 appstore; iPhone 15.8.8 iPhone9,4; a0d0)` | 全局 | 静态路径确证（模板槽 + 运行时字段） |
| `pragma-unionid` = `5e3e7dd70df343dfbcd80c8bfea42660a179464971222414702` | **服务端下发（unionID）+ 本地时间戳拼接** | 结构：32hex `5e3e7dd7-0df3-43df-bcd8-0c8bfea42660`（UUIDv4 形态：version=`4`、variant=`b`）+ **19 位十进制** `a179464971222414702`。19 位 = 微秒时间戳量级（≈1.79e17 µs）。**未登录冷启动也下发/也存在** → unionID 与登录态解耦 | 设备/账号绑定，值在本次采集内恒定 | **部分离线重算一致**（分段结构确证）；unionID 来源接口**未定**（无采集） |
| `pragma-device` | `未定` | 静态注入器存在（CFString `0x104557b98`，唯一引用 `0x102a63440`，在 func `0x102a633ac`），但**本次所有采集里 `pragma-device` 头从未出现**（`grep -R "pragma-device" capture/*.jsonl` 无命中） | — | **未验证**：需要设备上触发带 `pragma-device` 的请求 |
| `pragma-newToken` | `未定` | 同上函数 `0x102a63490` 写 CFString `0x104557bb8`；采集无命中 | — | **未验证** |
| `mtcp-version` = `1` | **静态常量** | Cookie 里也带 `mtcp-version=1`（`stage11a_device.jsonl:67`） | 常量 | **离线重算一致**（多文件一致） |
| `mtgver` = `5.0` | **静态常量** | pikachu 三端点全部使用 | 常量 | 静态常量 |
| `SAKModelSDKVersionKey` = `4.0.203-i18n-11` | **静态常量** | SAKGuard 风控 SDK 版本 | 版本级 | 静态常量 |
| `yodaReady` = `native` / `yodaVersion` = `1.15.9.1-i18n` | **静态常量** | Yoda 网络/安全框架版本握手头 | 版本级 | 静态常量 |
| `nvt` = `1` / `X-SAKHTTPCache-IgnoreQueryKey` = `__reqTraceID` | **静态常量** | — | 常量 | 静态常量 |
| `appId` = `517` / `region` = `GG` / `cityId` = `1234567890` | **服务端下发（推断）** | `appId` 疑静态；`region`/`cityId` 来自 `i18n-eu /api/openapi/v1/getRegionConfigs` + compass（stage8a `JSONOUT {"compass_region":"GG","compass_cityid":"1234567890","cityid":"0"}`）。注意 **`1234567890` 明显是压测/兜底常量**（递增数字），不是真实 cityId | 会话级 | **推断**（响应体未采集） |
| `userId` = `-1` | 会话态 | 未登录标志 | 登录后变化 | **离线一致**（多请求恒定 -1） |
| `Content-Type` = `application/json; charset=utf-8` | **静态常量** | 注册链与 uuidSessionId 同函数 `0x1028a8a44/4c` 装载（CFString `0x104489958` / `0x1044fb758`） | 常量 | 静态路径确证 |
| `csec*` 参数族 | **静态常量** | `csecpkgname`=`com.sankuai.sailor.ifooddelivery`、`csecplatform`=`2`、`csecversion`=`1.0.15.1-i18n`、`csecversionname`=`3.14.200`（`stage14b_device.jsonl:2560` 等）；另有 `csecepuid`/`csecdpid`/`csecuserid`/`csecuuid` 四个**未在采集出现**的参数名（cstr `0x103abd559/0x103abd563/0x103abd56c/0x103abd577`） | 每请求（带 csec 变体） | 静态常量（字符串直取） |

### A.4.3 跨链设备级标识

| 字段 | 来源 | 生成算法或接口 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| `csecuuid` = `0000000000000A5C200B5A1A44B57A2601428729474EBA179464971249020544`（64hex） | **本地生成（派生）** | **与 `env.babelid` 完全同值**（`stage14b_device.jsonl` 事件 0 的 SETBODY）。同串还出现在：`M-SHARK-TRACEID` 前缀（`5172`+`0000000000000A5C2...`+`L7QrrU`+`<秒>.<微秒>`+6 随机，例 `...L7QrrU1794682877609.586914GnUvhW`）、`horn_ios/mergeRequest` 的 `id=` 参数。结构：head 32hex 含 `0000000000000A5C2` 前缀（疑机器码/序列编码）+ tail 32hex 内嵌 `179464971249020544`（19 位十进制，微秒时间戳族） | 设备级恒定（本次采集全程不变） | **值已定 + 结构部分定**；**生成算法未定**（`SAKBabelTower` 类 `@0x103aca616`、`com.meituan.babeltower` `@0x103ae8151`、`com.meituan.sakmetrics.babel.report-guard` `@0x103a695f4` 是候选，未反编译到算点） |
| `babelid` | 同 `csecuuid` | 同上 | 设备级 | 同上（等值实证） |
| `appSession` = `B94B95E8-9BAD-4C69-9C21-F51F1046916B1794682855754994` | **本地生成** | **UUID（大写、带横线，36 字符）+ 微秒时间戳 16 位**。两次实测：`...1794682855754994` 与 `...1794681315750306`（同 UUID，尾不同；差 1540004688 µs ≈ 1540s）。首个的 16 位 = 1794682855.754994 秒 = T0 | **进程会话级**（值在冷启动内恒定，多请求复用：`stage14b_device.jsonl:135/163/201`） | **离线重算一致**（与 mtgsig a4 同秒对齐） |
| `device_id` = `B50FBE93-AC70-450E-9604-8CFF0CC89B5F` | **本地生成** | 首次启动生成 UUID 并持久化。**采集侧限定**：只出现 3 次且**全部是 `JSONOUT`（本地计算产物，非网络响应）**：`capture/stage2a_device.jsonl:5`、`capture/stage8a_device.jsonl:5`、`capture/stage9a_device.jsonl:14`，形态 `{"t":"JSONOUT","d":{"device_id":"B50FBE93-...","ui_voiceover_enabled":"0"}}` → 与 `ui_voiceover_enabled` 同字典产出 = 设备信息采集字典 | 设备级持久 | **来源已定（本地）**；`device_id` cstr `@0x103a87e0e` → CFString `0x1044f1898`，5 处引用 `0x1025503e8/0x102556b3c/0x102765894/0x102b9f7b8/0x102bc53c0`（**均未反编译到算点 → 生成函数未定**）；任务书提到的 keychain service `deviceIdKey` **在本二进制里不是字面量**（`enroll_b2_xref.py` 报 no seed） |
| `idfv` = `C6176C0A-359E-4B7B-8332-9EF7280B7B2C` | **系统 API** | `identifierForVendor`（见 A.4.1） | 安装级 | 静态路径确证 |
| `dfp` = `dfp_5.21.10_JLU/GqbZelLsnYhcQGWxpz0Yy819L6U+ilUIcGEv...`（前缀 `dfp_<ver>_` + base64） | **本地生成** | 生成链：`SAKGuardDeviceFingerprint -getDeviceFingerprintString` `0x10033e09c`（stage14b hook `GUARD.getFp@33e09c`）+ `SAKFingerprintGenerator -dfp` getter `0x1003339b0`（hook `FP.dfp@3339b0`）+ `-dpID` getter `0x10033388c`（hook `FP.dpID@33388c`）+ `requestCorpse:` `0x10033dcd0` / `requestSyncCorpse` `0x10033df78`。版本号 `5.21.10` 与 `/v1/scfg` body 的 `mtg_version` 同源 | 设备级；被 56 次 GUARDFP 事件引用 | **静态路径确证（hook 全覆盖 + IMP）**；dfp 内部编码**未定** |
| `dcDeviceBlock` / `DCDeviceToken` / `deviceTokenCode` / `attestation` / `attestChallenge` / `attestErrCode` / `attestKeyIDMode` | 平台证明链 | 见 B.6 | 未定 | 见 B.6 |

### A.4.4 Cookie 族（登录态，非设备注册链）

| 字段 | 来源 | 生成算法或接口 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| `mc_c_token` / `mtcp-token` / `tk-context` / `token` | **服务端下发（登录态）** | Cookie，随埋点请求发送 | 登录后才有 TTL | **冷启动全空串实证**：`stage11a_device.jsonl:67,72`、`stage12a_device.jsonl:24,28,30`、`stage13a_device.jsonl:77,79` 全部 `Cookie: mt_c_token=; mtcp-token=; mtcp-version=1; tk-context=; token=` |
| `mtcp-version` = `1` | **静态常量** | 同上行 Cookie 里唯一有值项 | 常量 | **离线一致** |

### A.4.5 设备指纹 body（SAKGuard 加密块，未解开）

| 字段 | 来源 | 生成算法或接口 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| `/v5/device-info` 的 `data`（14024B） | 本地生成 | SAKGuard v5 加密体；URL 带 `csecpkgname/csecplatform/csecversion/csecversionname` | 每次上报 | **未定**：明文结构未知。观察到 base64 中 `=` 后又接 `dZ4cYfz+` → **多段 base64 拼接/分段加密** |
| `/fingerprint/v1/info/report` 的 `fingerPrintData`（2363B） | 本地生成 | `{"encryptVersion":"3","src":"1",...}`；同请求另有 704B / 2063B 变体 | 每次上报 | **未定** |
| `/fingerprint/v1/app/bio/info/report` 的 `fingerPrintData`（667B） | 本地生成 | `{"index":"1","encryptVersion":"1","src":"1",...}` | 每次上报 | **未定**。观察：三个 `fingerPrintData` 的**前 ~172 字符完全相同**（`QR/SUMwRi0bGSA5ypB4eJqhVGXrNJYpX8l/F7cKS0O++7PqwJp2xoDkNMc/xhhIGf8nAuniqjwWG8uSm7FNCtQ9Mid+oG2lV/b837X39Gg0FcKLkSk3CAmJ8f5b9StZD9jkp9TgNdblRxC1+C1gbJh5k0NU3DzW4zhuyxgo4zKw=`，172 字符带 `=` → 恰为 **128 字节整块**）→ 头部 128B 是共用前导块（同密钥/同明文前缀），差异在后续段 |
| `/v1/scfg` 的 `data`（480B body 内） | 本地生成 | `{"os":"iOS","data":"vKIAEAuRp2HPUiMTW9Z2...","mtg_version":"5.21.10"}` | 每次 | **未定**；`mtg_version` = dfp 版本号（与 GUARD_GETFP 前缀一致） |

---

## B. 静态定位：这些值的生产者

### B.1 SAKGuard 目标类（IMP 全表）

`SAKGuardDeviceFingerprint`（36 方法）
- props：`fingerprintStr / static_dfpID / static_dfpXID / currLocalXid / cellularData(CTCellularData) / hasDoFamaCollect / corpseQueue / lastCorpse / dpID(C,N) / business / pushToken / channel / magicNumber / optional`
- ivars：`_hasDoFamaCollect@8, _lastCorpse@16, _dpID@24, _business@32, _pushToken@40, _channel@48, _magicNumber@56, _optional@64, _fingerprintStr@72, _static_dfpID@80, _static_dfpXID@88, _currLocalXid@96, _cellularData@104, _corpseQueue@112`
- 关键 IMP：`init 0x10033d51c`、`initDFPIDCache 0x10033d90c`、`requestCorpse: 0x10033dcd0`、`requestSyncCorpse 0x10033df78`、**`getDeviceFingerprintString 0x10033e09c`**、**`generateLocalXID 0x10033fac0`**、`initXIDCache 0x10033ff3c`

`SAKGuardDCDeviceInfo`（25 方法）
- props：`DCDeviceToken / deviceTokenCode(int) / dcDeviceBlock / storage(CIPStorageCenter) / lastLocation(CLLocation) / accCode(q) / locationStacks / attestErrCode / attestKeyIDMode / attestChallenge / attestation`
- IMP：`init 0x10033ce68`、`storage 0x10033cf10`、**`regDCDeviceToken: 0x10033cfa4`(len=0x1cc, types=`v24@0:8@?16`)**、`DCDeviceToken g 0x10033d27c / s 0x10033d28c`、`deviceTokenCode g 0x10033d298 / s 0x10033d2a8`、`dcDeviceBlock g 0x10033d2b8 / s 0x10033d2c8`、`lastLocation 0x10033d2e8/0x10033d2f8`、`accCode 0x10033d304/0x10033d314`、`locationStacks 0x10033d324/0x10033d334`、`attestErrCode 0x10033d340/0x10033d350`、`attestKeyIDMode 0x10033d364/0x10033d374`、`attestChallenge 0x10033d388/0x10033d398`、`attestation 0x10033d3ac/0x10033d3bc`、`.cxx_destruct 0x10033d3d0`

`SAKFingerprintGenerator`（19 方法）
- props：`dfp / lastCorpse / pushToken / magicNumber / channel(NSNumber) / dpID / business`；ivars `_pushToken@8, _dfp@16`
- IMP：`init 0x100333208`、`requestCorpse: 0x1003333f4`、`requestSyncCorpse 0x100333460`、`getPushToken 0x1003335e0`、`dfp g 0x1003339b0`

`SAKGuardCommon`（5 方法，**注意：任务书写的"类方法 encrypt:/decrypt:/sign:attachSiua:"实为 NativeBridge 的 action 语义，ObjC 层只有实例方法**）
- `init 0x10033a89c`、`setUser: 0x10033bc10`、**`encrypt: 0x10033bc14`**、**`decrypt: 0x10033bd54`**、`userIdentification 0x10033c070`
- NativeBridge `-call:` `0x100307340` 的 action 映射：2=encrypt→`0x10033bc14`、3=decrypt→`0x10033bd54`、4=sign(attachSiua)、5=JS 桥 V4 产 mtgsig、8=`signaturedWithMutableURLRequest:`（见 `docs/mtgsig_static.md`、`docs/tncryptor_static.md`）

`SAKGuardLocalIDKeychainStorage`
- **methods = 0，类被裁剪**（只剩类的陈旧记录）。因此任务书里的 `deviceIdKey` / `kABConfigs` / `kDetectedCodes` / `ozsdk.token` / `m_Limit=m_LimitOne` **在本二进制中无法落到这个类上**；`deviceIdKey` 连字面量都不存在。

### B.2 `secondaryDeviceInfo.signature` = MD5(idfv)：双向实锤

**采集侧**：`stage8a_device.jsonl:338`（body `deviceInfo.secondaryDeviceInfo.signature = f57278dcb0b3c19325f6dc335eac8852`），同 body `keyDeviceInfo.idfv = C6176C0A-359E-4B7B-8332-9EF7280B7B2C`。

**离线重算**（`hashlib`）：`md5("C6176C0A-359E-4B7B-8332-9EF7280B7B2C") == f57278dcb0b3c19325f6dc335eac8852` ✅

**排除的对照假设**（全部不命中）：md5(小写 idfv)、md5(去横线小写 hex)、md5(小写带横线)、sha1(idfv)、sha256(idfv)、以及 13×13 = 169 组「候选值 × 候选值 × 5 种分隔符 × 3 种算法」拼接。

**静态侧**：`0x100334bf8`（len=`0x1a0`）是「NSString → 小写 hex MD5」工具函数，指令级路径：
```
0x100334c48  bl 0x1002d5248        ; SAKGuard 字符串解密器（seed=0x10350da7c, len=0x5e, n=4）
0x100334c78  bl 0x103291744        ; respondsToSelector: 判定（sel 0x104d870da0）
0x100334c9c  sel 0x104d990db8      ; UTF8String
0x100334cb0  bl 0x10329238c        ; strlen
0x100334cc0  bl 0x10328c854        ; _CC_MD5  (stub_map: _CC_MD5 0x10328c854)
0x100334cd8  bl 0x103291744        ; NSData dataWithBytes:length: (len=0x20)
0x100334d00..0x100334d24           ; 16 次循环（cmp x24,#0x10）逐字节转 2 位 hex
```
唯一调用者：`0x10035c6f8`（len=`0x364`），其中两处 `bl 0x100334bf8`（`0x10035c8c8`、`0x10035c924`）；该函数上下文还会调 `0x1002f61d0`、`0x1002f7448`（SAKGuard 环境采集/检测聚合）与 `sel 0x104d870e68`（字典组装）。

**结论强度**：`离线重算一致 + 静态路径确证`。这是本次最硬的交叉实证——**固件级确定性函数，可直接纯算复现，无需设备**。

### B.3 `localId`：结构已定，尾部未定

```
idfv  = C6176C0A-359E-4B7B-8332-9EF7280B7B2C
idfvHex = c6176c0a359e4b7b83329ef7280b7b2c                (32)
localId = c6176c0a359e4b 42 7b83329ef7280b7b2c 2fa20c254689fd9e   (50)
          └ idfvHex[0:14]┘ │  └ idfvHex[14:32] ┘ └── 8B 未定 ──┘
                     插入字节 0x42
```
- 字节级：`localIdBytes = idfvBytes[0:7] + 0x42 + idfvBytes[7:16] + 8B`
- 独立验证：`localId[0:14]==idfvHex[0:14]`、`localId[16:34]==idfvHex[14:32]` 逐字符命中。
- 对照排除：idfv 的 md5/sha1/sha256（`6b8d6539…`/`83af6c4e…`/`01d1a932…`）与 localId 前 32 全不符。
- 尾 8B `2fa20c254689fd9e`：非十进制时间戳（BE=0x2fa20c254689fd9e、LE=0x9efd8946250ca22f 都不是 ms/µs 量级）→ **生成来源未定**。
- 存储：keychain `com.meituan.localID`（access group `genp/FSS9ANCQ68.com.meituan.access`），读 token `kONILocalIDAccessToken`，消费者 `-[ONIOneIDMaker localID]` `0x1028a6d1c`。

### B.4 `sessionId` / `uuidSessionId` / `uuidRequestId`：注入点已定，尾部语义未定

- **注入器 = 单个 C 函数 `0x1028a893c`（len=0x2f4）**，无 ObjC IMP、无直接 BL 调用者（走 block/间接）。一个函数内同时完成：
  - `0x1028a8a2c/34` 装 `"PUT"`(`0x10444e018`)/`"POST"`(`0x10443d7b8`) → **注册=POST、更新=PUT**，与 `/uuid/oversea/ios/register`(`0x103aca0c5`)、`/uuid/oversea/ios/update`(`0x103aca0e0`) 两个端点一一对应；
  - `0x1028a8a44/4c` 装 `"content-type"` + `"application/json; charset=utf-8"`；
  - `0x1028a8a70` 写 **`uuidSessionId`**、`0x1028a8ac8` 写 **`uuidRequestId`**；
  - `0x1028a8ad8/ae0` 写 `sailor-net-flag: MTPT.UUID`；
  - `0x1028a8af8` 设 **30 秒**超时（`fmov d0,#30.0` + `NSNumber numberWithDouble:`）。
- UUID 生成器定性：`-[ONIOneIDMaker UUIDFormOneIDWithLog:]` `0x1028a61b0` 反汇编中**无 CommonCrypto、无哈希常量表**，只有 `NSUUID` 相关调用 + `1000.0` 的 ms↔s 换算 → **UUID 形态值来自 NSUUID，不是哈希**。
- 48hex 的构成：前 32hex 是合法 UUIDv4（version/variant nibble 校验通过），后 16hex 语义未定。
- keychain 名族（cstr 直取）：`com.meituan.unionID @0x103aca469`、`oni.meituan.unionID @0x103aca4b2`、`com.meituan.localID @0x103aca48e`、`local_id @0x103aca5e9`、`genp/FSS9ANCQ68.com.meituan.access/com.meituan.{localID,unionID,kONIPrivateKeychainValueUUID,kONIPrivateKeychainValueDPID,kONIPrivateKeychainValueUnionID}`；存储键 `kONIUUIDIOFileName @0x103aca067`、`kONIMARUUIDKey @0x103aca17c`、`kONILocalIDAccessToken @0x103aca8e7`、`kONIUnionIDPackageAccessToken @0x103aca8ae`。

### B.5 `idfv` 是否走 `identifierForVendor`

**是，但有条件**。`identifierForVendor` 全镜像 7 处引用：
| 地址 | 所属 | 说明 |
|---|---|---|
| `0x1001031e0` | `QCSMKMapFactory -trackId` | 地图 SDK 自有 |
| `0x1017ba4a8/0x1017ba534` | `GMSx_CCTLogSampler -idfvString` | Google 日志采样 |
| `0x101976c08` | func `0x101975ab4`（无 IMP） | 未定性 |
| **`0x1021a7b10`** | **func `0x1021a7ae4`（len=0xa8，无 IMP）** | **`+[Xxx idfv]` getter：取 `identifierForVendor` → 失败返回空串 `0x10443db98`** |
| `0x1021b9c04` | func `0x1021b97c0`（len=0x7d4，无 IMP） | 未定性（另一个候选） |
| `0x103343f84` | `__stubs` | 通用桩 |

- `ONIKeyDeviceInfoModel -idfv`（`0x10289fa88`）**没有**直接 BL 到 `0x1021a7ae4` → 走 objc_msgSend/block 间接，或该 getter 属于另一个类。
- 该 getter 的宿主类槽 `0x104e2206f8` 落在 `__DATA` 的 chained-fixup 区，静态未解出类名 → **宿主类未定**。
- **关键行为细节**：失败返回**空字符串**而不是 nil（`0x1021a7bb70` → `adrp x19,#0x10443d000; add x19,#0xb98` = CFString `""`）。这对"idfv 拿不到时的降级行为"有直接影响：signature 会变成 `md5("")`，localId 前 16 字节会退化。

### B.6 App Attest / DeviceCheck：仅记录，未证服务端强制

**DeviceCheck（DCDevice）链 —— 完整实锤**：
```
+[SAKGuardDCDeviceInfo sharedManager]  (私有，selref 0x104e0f770)
  └─ wrapper func 0x100378f14 (len=0x64, 唯一调用者 0x100378dac)
       └─ -[SAKGuardDCDeviceInfo regDCDeviceToken:]  0x10033cfa4
            ├─ bl 0x102271ac4 (w0=0xb,w1=0,w2=0)   ; +[DCDevice isSupported] 风格
            │    └─ 返回 0 → setDeviceTokenCode: 3 (0x10033d084) / 4 (0x10033d0d8)
            └─ 成功 → objc_msgSend(SAKGuardDCDeviceInfo, generateTokenWithCompletionHandler:)
                 └─ block 0x10033d170 (len=0xfc)
                      ├─ 失败(x20!=0): setDeviceTokenCode: 1 → setDcDeviceBlock: [err description]
                      └─ 成功: 读 dcDeviceBlock → 非 nil 则 blr [x21,#0x10]   ; 回调传出 token
```
`DCDeviceToken` getter `0x1003343d4`（len=0x14c）= 消费者：`0x1002d5248` 解密字符串 → `sharedManager` → `DCDeviceToken` → `csel`（nil 时用静态常量 `0x104fb78c0` 兜底）→ `deviceTokenCode` → `0x100379b20`(len=0x208) 拼上报串。

**App Attest（DCAppAttestService）—— 只有 stub + 一个混淆封装类**：
- `attestKey:clientDataHash:completionHandler:` 与 `generateAssertion:clientDataHash:completionHandler:` 的 selref **各仅 1 处、且都在 `__objc_stubs`**（`0x1032b81c4` / `0x103324724`，所属 func `0x10328ae0c` 是 4 字节通用 objc_stub 跳板）→ **没有直接 BL 调用者**。
- 真正的调用方是混淆类 **`ICGshrqyosrksagmkqtrmybqn`**（4 方法，名字随机化）：
  - `attestKey:idcyhrxbceheshb:completionBlock:` types=`v40@0:8@16@24@?32` imp=`0x101b68f1c` ← 三参版本 = key + clientDataHash + block
  - `gfetlfynmwgdhcqtdcwhx:completionBlock:` types=`v32@0:8@16@?24` imp=`0x101b69118`
  - `rtjdwvnmjuxpygljuqoujollatnnbzgvvjr:` types=`v24@0:8@?16` imp=`0x101b692cc`
  - `isSupported` types=`B16@0:8` imp=`0x101b693c8`
- `setAttestation:` / `setAttestChallenge:` / `setAttestErrCode:` / `setAttestKeyIDMode:` / `attestKeyIDMode` **全镜像 0 处 selref 引用** → 这些属性只在类内以 ivar 偏移直接写，或走 KVC（`setValuesForKeysWithDictionary:` 全镜像仅 2 处：`0x1016f3860`、stub `0x10346d0a4`）。

**动态侧证据（保守但重要）**：
- `capture/stage9a_device.jsonl:1` 的 BOOTFILE 显示该轮 hook **确实装了** `ATT.attest@33d3ac`、`ATT.chal@33d388`（对应 `attestation` getter `0x10033d3ac`、`attestChallenge` getter `0x10033d388`），外加 `C.CCCrypt`、`C.CCHmac`、`C.CC_SHA256`、`C.CC_SHA1`、`C.CC_MD5`、`C.SecRandomCopyBytes`、`KC.SecItemAdd/CopyMatching/Update`。
- `capture/crypto2_device.jsonl:1` 装了 `CCCryptorCreateWithMode/CCCryptorCreate/CCCryptorUpdate/CCCryptorFinal/CCHmac/CC_SHA256/CC_MD5` 共 8 个；但整份 69 行文件里**只有 `MD5` 一种事件**，输入全是 `MGCopyAnswer*`（libMobileGestalt 设备属性名）与配置缓存名（`horn_inner_config`、`logan`、`uuid_i18n_raptor_config` 等）。→ **该窗口内 CCCrypt/CCHmac/CC_SHA256 一次都没被调用**。
- `capture/cap_20261115_015518.jsonl` 的 `failed: ["SLKSI.signC:noMethod", "KNB.addSig:noMethod"]` 说明 hook 侧有 2 个方法没装上。

**App Attest 结论（严格按证据分级）**：
1. `DCDevice`（DeviceCheck，iOS 11+ 的 token 服务）**确实被实现并且被调用**（`generateTokenWithCompletionHandler:` 直证 + completion block 反汇编）。它是**可用的、有失败降级**（code 1/3/4）的能力。
2. `DCAppAttestService`（真 App Attest，A12+/iOS 14+ 的硬件证明）在二进制里**只有 stub + 一个混淆封装类**，且该方法名在 `__objc_methname` 中的引用面极窄。**目标机 iPhone 7 Plus = A10，不支持 App Attest**，这解释了为什么它只以"封装 + isSupported 判定"存在。
3. **无法从盘上证据判定"服务端强制"**：响应体未采集，且 `attestChallenge` 作为"服务端下发的 challenge"没有任何采集痕迹（`attestChallenge` 的 setter 0 selref 引用、无采集事件）。因此：
   - 「App Attest/DCDevice 是仅上报还是服务端强制」→ **未定**。
   - 能说的事实是：**客户端侧是"尽力采集 + 失败只记 code、不阻断"**（`regDCDeviceToken:` 失败只 `setDeviceTokenCode: 1/3/4` 然后继续），**没有客户端侧的强制校验路径**。服务端是否因缺失而拒绝，需要一次「屏蔽 dcDeviceBlock 回调看业务是否降级」的动态实验才能定，本次未做。
   - 判定缺口与所需实验见 §C。

### B.7 `pragma-*` 头族总装器 `0x102a633ac`（len=0x128）

一个函数同时写 5 个头（对应采集里成组出现的 ALLHDR）：
```
0x102a633f4  adrp+add x3,#0x104444f58   ; CFString "User-Agent"
0x102a63418  adrp+add x3,#0x104557498   ; CFString "pragma-os"
0x102a6342c  bl 0x103304180             ; 取值
0x102a63440  adrp+add x3,#0x104557b98   ; CFString "pragma-device"   ← 非空才写（cbz x0 跳过）
0x102a63490  adrp+add x3,#0x104557bb8   ; CFString "pragma-newToken" ← 非空才写
0x102a634b0  adrp+add x3,#0x104557478   ; CFString "pragma-unionid"  ← 非空才写
0x102a634bc  bl 0x1005d9a4c
```
→ **`pragma-device` / `pragma-newToken` / `pragma-unionid` 都是"值非空才写"的条件头**。这解释了为什么采集里只见 `pragma-unionid` 与 `pragma-os`（其余两个该环境下为空）。**该函数无直接 BL 调用者**（间接调用）。

已解码 CFString：`0x104444f58`="User-Agent"、`0x104557498`="pragma-os"、`0x104557b98`="pragma-device"、`0x104557bb8`="pragma-newToken"、`0x104557478`="pragma-unionid"、`0x104448478`="uuid"、`0x104469338`="unionid"。

### B.8 ONI 模型层（注册 body 的组装链）

| 类 | 关键 IMP | 作用 |
|---|---|---|
| `ONIRequestQueryModel`(14) | `transformToDictionary 0x1028a92b4` | props = `appInfo/communicationInfo/deviceInfo/environmentInfo/idInfo/extension` —— **正是注册 body 的 6 个顶层键** |
| `ONIDeviceInfo`(16) | `setupSubInfo 0x1028a04bc`、`setupAppInfoWithCategory: 0x1028a0504`、`setupCommunicationInfo 0x1028a0640`、**`setupDeviceInfoWithExtraInfo: 0x1028a06d4`**、`setupEnvironmentInfo 0x1028a09c0` | 各子模块组装器 |
| `ONIDeviceInfoModel`(10) | `transformToDictionary 0x10289fb54` | props `keyDeviceInfo/secondaryDeviceInfo/deviceModel/isJailBreak` |
| `ONISecondaryDeviceInfoModel`(6) | `transformToDictionary 0x10289faac`、`signature g 0x10289fb28` | props `signature/extraInfo` |
| `ONIKeyDeviceInfoModel`(6) | `transformToDictionary 0x10289f9fc`、`idfv g 0x10289fa88` | props `idfa/idfv` |
| `ONIEnvironmentInfoModel`(33) | `transformToDictionary 0x10289fdec` | 16 props（含 `bootTime/networkType/ssid/bssid` 本次未上报） |
| `ONIOneIDMaker`(30) | `localID g 0x1028a6d1c`、`UUIDFormOneIDWithLog: 0x1028a61b0`、`_doSendAsyncRequestForIDType:idPackage:updateHandler:log: 0x1028a6454`、`_updateID:toNewID:ofIDType: 0x1028a6890`、`requestQueryModelForID:log: 0x1028a68a8`、`getCompassUrlWithPath: 0x1028a5dac` | 单例门面；`_localID@40` |
| `ONIOneIDNetTask`(27) | `initWithRequestType:idType:requestQueryModel: 0x1028a7cb8`、`calcRequestBodyData 0x1028a7f20`、`startTaskWithCallBack: 0x1028a7e40`、`requestDidCompleteWithData:response:error:requestID:handler: 0x1028a8134` | 注册/更新网络任务 |

`-setupDeviceInfoWithExtraInfo:` `0x1028a06d4` 的调用者交叉验证（`enroll_b8_callers.py --map`）：
- `setSignature:`(`0x10345e2c4`) 的调用者含 **`0x1028a06d4`**（另有 `0x102883408`、`0x102c097c8`、`SPUUploadImageManager`、`SPUUploadImageOperation`、`SLNativeMoleculeViewProcessor` —— 后者是同名 selector 的无关使用者）；
- `setSecondaryDeviceInfo:`(`0x10345a6c4`) 调用者**唯一** = `0x1028a06d4`；
- `secondaryDeviceInfo` key 的 setter `0x1033f2284` 调用者 = `0x10289fb54`（`-transformToDictionary`）。

**→ signature 在 `0x1028a06d4` 内被写入 `ONISecondaryDeviceInfoModel`，值来自 `_storage`（`ONIKeychainStorage` / 上层传入的 extraInfo 字典），该函数内不含 MD5。**
extraInfo 的两个 key 三元组常量 `0x10440c5f0`/`0x10440c610` 是 block/class 描述符混合结构；其中 `0x10380c390`（被当 std::string 构造的"key"）实测是**空串 `b''`** → extraInfo 的 key 为空字符串占位（**异常但可复现，记录在此**）。

### B.9 二进制静态分析环境事实（供后续复用）

- `scripts/sx.py` 的 `xref-str` 子命令**会崩**（`KeyError: '__TEXT'`，第 185 行）；`Image.sec` 的键是 `__text`（小写）。字符串 xref 必须用我写的 `scripts/enroll_b2_xref.py`。
- `lief` 的 `sec.content` 是 `memoryview`（无 `.find`，须 `bytes(...)`）；`Section` 无 `.seg`，段名在 `.segment_name`。
- CFString 布局实测 32B：`+0x00 isa / +0x08 flags(0x7c8) / +0x10 cstr ptr / +0x18 length`。
- CommonCrypto / Keychain **全部走 PLT 桩**，cstring 里没有 `CC_MD5` / `SecItemAdd` 之类的名字。必须 `python scripts/stub_map.py` 拿到桩地址（输出 `artifacts/stubs_all.txt`，1421 行）再用 `enroll_b8_callers.py` 反查。关键桩：`_CC_MD5 0x10328c854`、`_CC_SHA1 0x10328c884`、`_CC_SHA256 0x10328c8c0`、`_SecItemAdd 0x10328e9f0`、`_SecItemCopyMatching 0x10328e9fc`、`_SecItemUpdate 0x10328ea14`、`_SecItemDelete 0x10328ea08`。
- 本二进制大量接口走 `objc_msgSend` + block + OLLVM 跳板，**`enroll_b8_callers.py` 只覆盖直接 BL/B**；`0x1028a893c`、`0x102a633ac`、`0x10033e09c`、`0x10033fac0`、`0x100334bf8` 的调用者都报 none —— 这不是"没人调用"，而是间接调用。要连线必须靠 selref/classref 反查（`enroll_b2_xref.py sel` 已可用）。
- `stub_map.py` 读的是 `dyld_info.bindings`；`0x104e2206f8` 这类 `__DATA` 槽落在 **chained fixup** 区，`lief` 未解码 → 类名解不出（本次的已知盲点）。

---

## C. 未解缺口清单（字段级）

| # | 缺口 | 已知边界 | 需要的区分性实验 |
|---|---|---|---|
| 1 | **ONI 注册/更新请求本体缺失**（`/uuid/oversea/ios/register`、`/uuid/oversea/ios/update` 从未被采集） | 端点字符串 `0x103aca0c5`/`0x103aca0e0`、方法 POST/PUT、组装器 `0x1028a893c` 全已知；缺"请求行 + 响应 + 状态码" | 设备上 hook `-[ONIOneIDNetTask startTaskWithCallBack:] 0x1028a7e40` 或 `0x1028a893c`，在**清空 keychain 后首次启动**捕获；或直接改 keychain 里 localId 触发 update |
| 2 | **`localId` 尾 8B（`2fa20c254689fd9e`）的生成算法** | 前 17 字节结构已定；`ONIKeychainStorage` localID 存取点已定（`0x1028a3780/37f0/3874/38d0`） | 反编译 `0x1028a36xx` 一带（ONIKeychainStorage localID 读写），确认尾 8B 是时间戳/UUID 低位/设备熵 |
| 3 | **`sessionId`/`uuidRequestId` 尾 16hex 的语义** | 前 32hex = UUIDv4（已校验）；`0x1028a893c` 注入点已定 | 同上（hook `0x1028a893c` 拿两次 sessionId 对比尾段是否随时间单调） |
| 4 | **`csecuuid` / `babelid` 的生成算法** | 值已定、与 `env.babelid` 等值实锤、结构（32hex 机器码族 + 32hex 内嵌 19 位时间戳） | 反编译 `SAKBabelTower @0x103aca616` / `com.meituan.babeltower` 相关类；`0x1028a36xx` 以外还需找 babel 的生成类 |
| 5 | **`pragma-unionid` 的 unionID 来源接口** | 结构（UUIDv4 + 19 位 µs）+ 注入器 `0x102a633ac` 已定 | 找 `unionID` 的 `kONIUnionIDPackageAccessToken` 读点；或设备上首次登录时抓 unionID 接口 |
| 6 | **`device_id`（`B50FBE93-…`）的生成点与 keychain service** | 来源已定（本地 JSONOUT 产物）；cstr `0x103a87e0e` 的 5 处引用 `0x1025503e8/0x102556b3c/0x102765894/0x102b9f7b8/0x102bc53c0` 均未反编译 | 反编译那 5 个函数；`deviceIdKey` 字面量不存在 → 换 access-group 拼接路径找 |
| 7 | **idfv getter 的宿主类** | `0x1021a7ae4` 行为完全清楚（失败返空串）；classref `0x104e2206f8` 落在 chained-fixup 区未解 | 用 `lief` 的 chained-fixups 解码或换成 `otool`/IDA 读该槽 |
| 8 | **App Attest 是否服务端强制** | 客户端"尽力采集 + 失败只记 code 不阻断"已证；`attestChallenge` 无任何 setter 引用、无采集事件 | ①抓一次 `/v5/device-info` 与 `/v1/scfg` 的**响应体**看是否下发 challenge/attestation 要求；②动态屏蔽 `dcDeviceBlock` 回调看业务是否降级 |
| 9 | **pikachu 三个加密 body 的明文结构** | 三块 `fingerPrintData` 前 128B 完全同块（已实证）；`/v5/device-info` 多段 base64 拼接（已实证） | 需 `SAKGuardCommon encrypt:`(`0x10033bc14`) / `decrypt:`(`0x10033bd54`) 的白盒参数与算法还原（与 mtgsig 子任务共用） |
| 10 | **`SAKGuardLocalIDKeychainStorage` 类被完全裁剪（0 方法）** | 类记录存在但方法全无；`deviceIdKey`/`kABConfigs`/`kDetectedCodes`/`ozsdk.token`/`m_Limit` 无法归属 | 这些可能是**另一个 SDK（MTDX/Passport）** 的字符串，不是 SAKGuard 的 → 需按字符串引用反查真正的宿主类 |
| 11 | **`extraInfo` 的 key 是空串** | 实测 `0x10380c390` = `b''` | 可能该常量只是 std::string 的默认构造实参，实际 key 由别的寄存器传入；需动态 hook `dictionaryWithObjects:forKeys:count:` 看真 key |
| 12 | **`region`/`cityId` 的下发确认** | `cityId=1234567890` 明显是常量兜底；compass JSONOUT 给 `compass_cityid=1234567890`、`cityid=0` | 响应体未采集 → 需重抓 `getRegionConfigs` 响应 |

---

## D. 本次新增脚本（都在 `projects/keeta_3_14_200/scripts/`）

| 脚本 | 用途 |
|---|---|
| `enroll_a1_inventory.py` | jsonl 事件类型直方图 + 键集合 + 样本（逐行容错） |
| `enroll_a2_requests.py` | 以 SETURL 切分请求段并归并 SETHDR/ADDHDR/SETBODY/ALLHDR/SAK_*/GUARDFP/JSONIN/JSONOUT |
| `enroll_b1_strsearch.py` | 在 `__cstring/__objc_methname/__ustring` 做子串搜索，输出 `vmaddr<TAB>string` |
| `enroll_b2_xref.py` | 替代崩掉的 `sx.py xref-str`：adrp+add / adrp+ldr 引用扫描（`str`/`sel`/`exact`），含数据槽回溯 |
| `enroll_b3_slots.py` | 某 vmaddr 在数据里的 4/8 字节出现位置 + 所属 section |
| `enroll_b4_scanprobe.py` | 在 __text 窗口逐条解码 adrp/add/ldr 并打印解析目标 |
| `enroll_b5_imp2sel.py` | 地址 → 所属函数 → 该函数内所有 ObjC 方法 IMP |
| `enroll_b6_resolve.py` | vmaddr → section / 8B 槽解引用 → 字符串或类名 |
| `enroll_b7_cfstr.py` | cstring → `__cfstring` 对象 → 全镜像 adrp+add 代码引用点 |
| `enroll_b8_callers.py` | 全 `__text` BL/B 直接调用点反查，`--map` 映射回 ObjC 方法 |
| `enroll_b10_literals.py` | CFString 对象 / classref / selref 的一体化解码打印 |

产物：`artifacts/a2_stage14b_requests.txt`、`artifacts/a2_stage8a_requests.txt`、`artifacts/a2_stage14b_win560.txt`、`artifacts/a2_stage14b_win2400.txt`、`artifacts/a2_stage8a_raw.txt`、`artifacts/b8_callers.txt`、`artifacts/b9_setupDeviceInfo.txt`、`artifacts/stubs_all.txt`。

---

## E. 结论摘要（一段话）

Keeta 3.14.200 的设备注册走的是**美团 ONI/OneID 自建体系**（不是美团历史的 `uuid.mykeeta.com` 通用 SDK，而是分支到 `i18n` 的 `0.0.14-i18n`+`oneid_shared_oneid`）。冷启动里有**两条独立链**：(a) ONI 注册链，`POST/PUT https://uuid-eu.mykeeta.com/uuid/oversea/ios/{register,update}`，header 组装器 `0x1028a893c`，body 由 `ONIRequestQueryModel` 六键组成，其中 `secondaryDeviceInfo.signature = MD5(大写带横线 idfv)` 已双向实锤、可**纯算复现**；`localId` = idfv 字节 + 插入字节 `0x42` + 8B 未知尾，落 keychain `com.meituan.localID`。(b) SAKGuard v5 风控链，T+20s 起依次 `pikachu /v1/scfg` → `/v5/device-info` → `/fingerprint/v1/app/bio/info/report`，全部带 `sailor-net-flag: MTXA.MSP` + `mtgver: 5.0` + 加密 `data/fingerPrintData` 块（前 128B 三块共用），是本文最大的未解面。`X-TT-Signature` 属 TikTok 埋点 SDK、与本链无关；`mc_c_token/mtcp-token/token` 是登录态 cookie，冷启动空串。App Attest 在本机（A10）上只以"混淆封装类 + isSupported 判定"存在，真正被调用的是 **DeviceCheck 的 `DCDevice`**，且客户端侧**失败只记 code 不阻断**——"服务端是否强制"因响应体未采集而**未能判定**。
