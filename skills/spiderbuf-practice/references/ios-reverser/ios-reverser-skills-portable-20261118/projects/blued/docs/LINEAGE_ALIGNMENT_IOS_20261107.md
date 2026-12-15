# iOS 纯算客户端 · 设备注册 / 风控 / 签名谱系对齐（2026-11-07）

> 依据：全局逆向准则 §5「谱 × 物 × 证 × 界」——交付链路上**每个字段一行**，五列（来源 / 生成算法 / 生命周期与绑定 / 单变量验证 / 证据锚点）填实。
> 本文范围：`projects/blued` 的**纯 iOS 注册链**（`e2e.py --ios` + `ios_stack` + `reg_v2` + `shumei_ios_pure` + `register_offline`）。
> 关联文档：`ADAPT_7511_20261107.md`（7.51.1 表面适配）、`LINEAGE_TABLE.md`（A/A2 头表）、`FINGERPRINT_CLUSTER_AUDIT.md`（聚类）、`SM_FIELD_MAP.md`（数美 98 字段）、`STATIC_DETECTION_AUDIT_20261106.md`（检测面）。

---

## 0. 判定档位（先定义，避免「看着像」当「已还原」）

| 档 | 含义 | 需要什么才算 |
|---|---|---|
| **A 逐字节** | 算法/常量在本地可复现，且与真机观测**逐字节一致** | 至少 2 组真机样本对拍通过（非自构造期望值） |
| **B 可用形态** | 服务端接受，但**不等于**真机逐字节 | 有真实 HTTP 响应证明（200/业务码） |
| **C 未闭合** | 算法/常量未还原，或实现与真机形态不同 | 必须显式列出缺口，不得用占位值伪装 |
| **D 未验证** | 有实现/假设，但没有实验证明 | 只作为假设存在，交付里必须标注 |

> 铁律（来自全局准则）：**B 不能写成 A**；**未解析字段必须显形**；**硬编码抓包值 = 造假**。

---

## 1. 总览

| 谱系 | A 逐字节 | B 可用形态 | C 未闭合 | D 未验证 |
|---|---|---|---|---|
| 设备注册（身份材料 / `/passport/device` / dev_id / dna / boxid） | UA 派生串、头集合（两端点） | dna（rH 封装 → 200）、boxid（v4 1100）、dev_id（服务端按缺字段报 4036003 反证格式被接受） | 7.51.1 `/passport/device` 明文体（rH 未解 → payload 字段集合未知）、`dev_dna` vs `bld_did_enc` 命名、aaid 上游 | 数美 boxid 与 iOS 画像的一致性（Blued 侧是否认） |
| 风控（客户端检测 → 上报载体 → 服务端判定） | risk/network 块结构（11+7 键，来自静态字符串与 payload 结构） | 「服务端 401003/4036224 判定存在」（真机实拦） | 每个检测项的真机取值、risk 块是否被服务端消费 | 数美 inner 的 ARM64 探针字段 `a90/a18/a19/a20/...` 的取值来源 |
| 签名（信封 / token / 签名头） | 7.48.8 3w 信封表（抓包 3 组对拍）、`ck`（ac7d 帧 2/2 向量） | 3w 信封在 7.51.1 请求链被接受（name 200 `ret=available`） | **iOS 3w key/表**、**rH 通道（我方 400）**、**x-bcsign**、session_token 的用途 | `traceparent` 语义、`x-bcencode` 是否需要 |

---

## 2. 设备注册谱系

### 2.1 身份材料包（`register_offline.new_device_identity()` 输出 19 键）

| 字段 | 来源 | 生成 / 获取 | 生命周期与绑定 | 单变量验证 / 证据 | 档 |
|---|---|---|---|---|---|
| `model` / `name` / `chip` / `cpu` / `ram_mb` | ①静态池 | `DEVICES` 13 个 iOS 机型元组随机取一 | 设备级，永久 | 13 机型互异；机型↔芯片↔分辨率同源 | A |
| `idfv` | ②本地生成 | `uuid4().upper()` | 设备级；**全链唯一身份源**（dev_id 输入、数美 a9、payload application.idfv） | `ios_stack.mint()` 硬校验 payload idfv == ident idfv（不一致抛 `identity split`） | A（自洽） |
| `cfuuid` | ②本地生成 | `uuid4().upper()` | 设备级 | payload `application.cfUuid` 对拍 | A（自洽） |
| `openudid` | ②本地生成 | `_openudid()`（40 hex） | 设备级 | payload `application.openUdid` 对拍 | A（自洽） |
| `kernel_uuid` | ②本地生成 | `uuid4().upper()` | 设备级 | payload `system.deviceKernelUuid` 对拍 | A（自洽） |
| `bundle_uuid` | ②本地生成 | `uuid4().upper()` | App 安装级 | 写入 `application.appBundlePath` | A（自洽） |
| `data_uuid` | ②本地生成 | `uuid4().upper()` | 容器级；数美 `a54` environ HOME 与 `a114` receipt 路径用它 | `device_consistency` V 段：a54 解码含 data_uuid | A（自洽） |
| `preboot_uuid` | ②本地派生 | `sha384(data_uuid + "\|preboot")` 96 hex | 装机/OTA 卷级 | 数美 `a95` 含它、`a101.rt` 以它前 20 位结尾；跨设备互异 | A（自洽） |
| `smid` | ②本地生成 | `"B"+b64(64B 随机)` | 设备级 | **注册链 auth body 里 `smid` 恒空**（真机 7.48.8 也是空），此值当前**未被消费** | D（用途未定） |
| `boxid`（身份包里） | ②本地生成 | 同 smid 同值（占位，历史上 algin 依赖） | 设备级 | 真实 boxid 来自数美 v4（见 2.2），此占位**不应再用于请求** | D（占位，待删除或改名） |
| `duid` | ②本地生成 | `b64(36B 随机)` 48 字符 | 设备级 | 安卓参考实现里用作 `dev_dna`；**iOS 链当前不用** | C（iOS 形态未知） |
| `tz` / `lang` | ①静态池 | `TZ_POOL` / 由 lang 推 region | 设备级 | 数美 a111/a121/UA 时区段一致性 | A（自洽） |
| `screen` / `points` | ①静态池 | 机型元组 | 设备级 | 数美 a56（物理宽,高）、a27/a28/a29（逻辑点/scale） | A（自洽） |

### 2.2 三件套（注册链真正被服务端消费的设备字段）

| 字段 | 来源 | 生成 / 获取 | 生命周期与绑定 | 单变量验证 / 证据 | 档 |
|---|---|---|---|---|---|
| **`dev_id`** | ④派生 | `encryptDeviceID(idfv)` = `MD5(idfv‖K) ‖ MD5(m1‖K)`，`K = b64decode("hTFBGbJ1w2kD9W3S9a6QAA==")`（16B）→ 64 hex | 设备级（由 idfv 决定）；每次现算不落包 | 缺它 → `4036003` 设备ID不合法（服务端反证格式被接受）；公式本身来自安卓参考，**无 iOS 明文对拍** | B（格式被接受）/ C（未逐字节） |
| **`dna`（我方字段名 `bld_did_enc`）** | ③服务端下发 | `POST /passport/device`（rH 封装，6 头）→ 响应 `data[0]._` 用 `SK_DEC` 解 → `device_id`（**88 字符，`rH` 开头**） | 设备级，永久；换设备必须换 | 实测 200 且拿到 88 字符 device_id（`artifacts/ios_stack.json`：`rH1fUbgT…`）；服务端接受 → 注册链可用 | B |
| **`boxid`** | ③服务端下发 | 数美链：`cloudconf`（bb=inner.a58，64B）→ `deviceprofile/v4`（AES-256-CBC(raw-deflate(inner)) + RSA-1024 tn/ep）→ `detail.deviceId`（88 字符 b64=64B）→ `"B"+deviceId`（89 字符） | 设备级；每次新设备重签 | 真机冷启动 v4 `code=1100` + deviceId（199 次记录）；`enc_match=true`（重加密与线上 4128B 逐字节一致）；**7.51.1 iOS 通道与 Blued 接受性未定**（4036224 vs 单次 200） | B（数美侧）/ C（Blued 侧） |
| `smid`（请求体） | ①静态 | 空字符串 | 恒定 | 7.48.8 真机 46 条 REQ 中恒空 | A |
| `duid`（请求体旧名 `dev_dna`） | ②本地生成 | 48 字符 b64 | 设备级 | 安卓参考实现用 `dev_dna: duid`；**iOS 我方用 `bld_did_enc: dna`**，两者字段名/语义不同 | C（命名未对齐） |
| `aaid`（友盟） | ③服务端下发 | `POST aaid.uyunad.com/v1/getaaid`（body 372B，kid=Keychain `kUMIdKey_Blued`）→ `aaid` UUID | App 级 | 7.51.1 冷启动实测会先取；**我方未实现**（G10） | C |

### 2.3 `/passport/device` payload 结构（我方 9 顶层 + `data` 13 段）

| 层 | 内容 | 来源 | 档 |
|---|---|---|---|
| 顶层 | `user_agent`、`channel`、`event_time`、`data`、`server_domain`、`platform`、`package_name`、`sdk_version`、`app_name` | 我方构造（UA 派生、`a0001i`、时间戳） | A（结构）/ C（字段集合 vs 7.51.1 未对拍） |
| `data.system`（16 键） | sandbox 目录、`sandBoxDirDeviceId`、`deviceKernelUuid`、`systemFileName`（`com.apple.os.update-<preboot>@/dev/disk0s1s1`）、`systemVersion`、`timeZone`、`languageCode`、s0/s1、`deviceInitTime` 等 | ②本地生成（与 preboot/data_uuid 联动） | A（自洽） |
| `data.application`（15 键） | `appBundleVersion "0"`、`appSymolUUID 6DCAF00B-…`、`buildUUID`、`openUdid`、`cfUuid`、`appBundlePath`、`appStoreReceiptPath`、`appName "Blued X"`、`idfv`、`idfv2`、`appBundleID`、`appVersion "7.51.1"`、`appProjectName`、两个日期 | ②本地生成 + ①静态（LC_UUID/DisplayName 来自真机观测） | A（7.51.1 元数据）/ C（7.51.1 是否新增字段未知） |
| `data.hardware`（10 键） / `cpu` / `display` / `battery` / `sensor` / `memory` / `kern` | 机型/屏幕/内存/内核/传感器随机 | ②本地生成 | A（自洽）/ C（真机取值分布未对拍） |
| `data.network`（7 键） | `ip`、`networkAddressInfo`、`signalStrength`、`isWifiOpen`、`deviceIsUseProxy`、`isVpnOpen`、`networkType` | ②本地生成（`deviceIsUseProxy/isVpnOpen` 恒 false） | C（真机/nature 未对拍） |
| `data.risk`（11 键） | `isFalsifyMachO/isAppEncrypted/hasWatchpoint/isDebugged/hasRiskApp{hasAutoToolsApp,hasCrackingToolApp}/isReverseEngineered/isStartUsedSecureKernel/isSimulator/isHooked/isJailbreak/isNonAppStoreInstalled` | 我方按「正常设备」硬编码 false（`isAppEncrypted=true` 除外） | **C**：取值是推断，未经真机对拍；见 §3 |
| `data.extra` | `userId/channel/action` | 我方构造 | D |

---

## 3. 风控谱系（客户端检测 → 上报载体 → 服务端判定）

### 3.1 检测面与上报载体

| 检测项 | App 内实现证据（7.48.8 静态） | 上报载体 | 我方当前取值 | 档 |
|---|---|---|---|---|
| 越狱 | `DLJailbreakChecker`、`BDJailbreakChecker`、`bu_isJailBroken/bd_isJailBreak/bd_isJailBreakNew/p_isJailBrokenOne…Seven/systemIsJailbreak/checkCydia/isCydiaSubstrateInstalled/amIJailBroken`；路径 `/Applications/Cydia.app`、`/Library/MobileSubstrate/CydiaSubstrate.dylib`、`/jb/jailbreakd.plist`、`/usr/lib/libjailbreak.dylib` | `/passport/device` → `data.risk.isJailbreak`；数美 inner：`a125`（`/usr/lib` 符号链接指向 dopamine `.fakelib`）、`a66`（systemhook dylib 列表）、`a95/a101`（preboot 卷） | risk 块 `isJailbreak=false`；inner `a125=/usr/lib`、`a66=""`、`a95/a101` 用本设备派生 preboot | C（取值推断；结构 A） |
| 反调试 | `ptrace`、`sysctl`、`__ulock` 类串、`isDebugged` | `data.risk.isDebugged`、`hasWatchpoint` | false | C |
| 反 Frida / 注入 | `/usr/sbin/frida-server`、`/usr/local/bin/frida-server`、`/var/root/frida-server`、`/usr/lib/frida/frida-server`、`/Applications/Frida.app`、`FridaGadget`、`cycript` | `data.risk.isHooked`、`isReverseEngineered` | false | C |
| 代理 / VPN | `isProxy/isProxyAuth/isProxyConnection/isProxySet/isProxyUsed/isProxyedOrVPN`、`_CFNetworkCopySystemProxySettings` | `data.network.deviceIsUseProxy`、`isVpnOpen` | false | C |
| 设备完整性（Mach-O/加密/模拟器/非商店安装） | `isFalsifyMachO/isAppEncrypted/isSimulator/isNonAppStoreInstalled` 字段 + 签名/段校验 | `data.risk.*` | 除 `isAppEncrypted=true` 外全 false | C |
| 危险 App 列表 | `hasRiskApp.hasAutoToolsApp/hasCrackingToolApp` | `data.risk.hasRiskApp` | 空数组 | C |
| 数美防盗/环境 | `SmAntiFraud/SmAntiContext/SmEventArray/SmLoopThread/SmOption`；inner 98 字段（含 ARM64 代码探针 `a90/a18/a19/a20/a75/a88/a89/a91/a100`、符号链接 `a125`、preboot `a95/a101`、environ `a54`、网卡 `a121`） | 数美 cloudconf/v4 → `deviceId` → boxid → Blued `/passport/device` 与 auth body `boxid` | inner 由 `shumei_ios_pure.mutate_inner` 生成（62/98 与模板相同，均为合法常量；无越狱标记） | B（数美 1100）/ C（Blued 是否按 boxid 判风险未定） |

### 3.2 服务端判定码（实测文案，全部来自真机/抓包工件）

| code | 文案 | 出现位置 | 证据 |
|---|---|---|---|
| `4036224` | 您的设备存在风险，请更换设备后重新登录 | identify（7.48.8 真机 5 次） | `artifacts/fc5.json` |
| `401003` | 系统检测到风险设备，为保护账号安全已限制操作，请切换至安全设备后重试。 | **`POST /passport/binding`** | `chain2.json:197`、`fc4.json:4102`、`fc5.json:10123`（三次 request_id 见 b26/b27） |
| `4036204` | 今天的验证码已达到上限 | identify | `fc5.json` |
| `4036300` | （空 message + `data[0]._` rH 88B） | verify 成功（新号） | `fc5.json` |
| `4036400` | （注册顺序/阶段错误） | reg-pre 早于 binding 等 | `SM_WHITEBOX_LOG` / 实测 |
| `4036003` | 设备ID不合法（缺 dev_id） | binding | 实测 |
| `4036005` | 设备已被禁止 | 复用 dna/boxid | `PROJECT_AUDIT_20261106.md:147`（引述） |
| `4036501` | 已锁定 | login verify | **DOC-ONLY**（无响应工件） |

### 3.3 数美 inner 98 字段分组（`SM_FIELD_MAP.md` + 实测）

| 组 | 字段（示例） | 来源 | 我方处理 |
|---|---|---|---|
| 常量组（62 键与模板相同） | `a15` bundleID、`a17` app 版本（7.51.1）、`a21` iPhone、`a30` WIFI、`a34/a35/a36` 区域/运营商、`a100.*` 代码常量等 | ①静态/②派生（合法常量） | 保留（已核为合法常量，非真机指纹） |
| 设备派生组 | `a9` IDFV、`a8` 机型、`a56` 物理宽高、`a27/a28/a29` 逻辑点/scale、`a115.pt/pv/bv/rmn/ri/cci`、`a121` 网卡、`a111` 语言/区域 | ②本地生成（跟随身份包） | `DEVICE_KEYS` 15 键 + a115/a121/a111 派生 |
| 时间/计数组 | `a6/a12/a24/a48/a62/a99`、`a112`、`a133` | ②本地生成（当前时间/计数） | 生成 |
| 越狱环境组 | `a125`（`/usr/lib` 软链）、`a66`（dylib 列表）、`a95`（preboot firmware）、`a101`（OTA 卷）、`a54`（environ） | ②本地生成（必须与真机不同） | 已修：a125 仅 `/usr/lib`、a66 空、a95/a101 按 preboot_uuid、a54 用 data_uuid |
| 代码探针组 | `a90/a18/a19/a20/a75/a88/a89/a91/a100`（`8\|0x<addr>\|0x<insn>` 形态） | 未还原（真机二进制地址） | **C**：模板常量，真实设备上这些地址随版本变化，未对齐 |
| box 组 | `a58`（=cloudconf.bb 64B）、`a57`（ORG） | ②本地生成 | 生成且与 cloudconf 同源 |

---

## 4. 签名 / 加密谱系

| 件 | 算法 / 常量 | key 来源 | 载体（哪个请求） | 验证 | 档 |
|---|---|---|---|---|---|
| **3w 信封（`df0b`）** | 白盒 AES-CBC（T-table 查表）；`hex = df0b ‖ ct[:13] ‖ iv ‖ ct[13:]` → base64（`3w…`） | `EK1`（360 hex，安卓侧 `libsec_cryptor.so` 表）；`DK1` 解密响应 | auth identify/verify、name、reg-pre、binding、confirm 的 body `{"_": "3w…"}` | 本地 `envelope.selftest`（T-table oracle）；真机 name/reg-pre body magic=`3w` 且服务端接受（7.51.1 name 实测 200）；**无真机 3w 明文对拍**（IV 每次随机，无法逐字节） | **B**（服务端接受）/ **C**（iOS key/表未还原，见 G1） |
| **rH 信封（`ac7d`）** | Bangcle 白盒（`SK_REQ`/`SK_DEC` 360 hex + T 表） | `SK_REQ`/`SK_DEC` 常量（hook 8/19 真机 `bangcleAESEncryptStringWithBase64:ak:sk:`） | `/passport/device` 上行（rH）、identify 上行（7.51.1 真机也是 rH） | 我方 rH 发 auth 实测 **400 非法请求**；`/passport/device` rH 实测 200 | **B**（device）/ **C**（auth rH 通道 400，G2） |
| **`dev_id` K** | `K = b64decode("hTFBGbJ1w2kD9W3S9a6QAA==")` | 静态常量（BDBaseEncrypt.sk） | auth body `dev_id`、binding `dev_id` | 缺 → 4036003 | B |
| **`ck`** | `AES-128-CBC(key=hex 85314119b275c36903f56dd2f5ae9000, IV 随机, PKCS7)` + `ac7d` 帧（pos 10）→ 88 字符 `rH…` | 静态常量（iOS 侧） | `Authorization: Basic base64(uid:ck)`（账号工件 `ck` 字段） | `ck_ios.selftest` 2/2 向量 | A（向量）/ D（服务端是否只认这个帧未单独验证） |
| **`session_auth_token`** | `AES-128-CBC(key=b64decode("VlEc5qsEDXWChrWJ0AzMXQ=="), IV 随机, PKCS7)` + `df0b` 帧（nibble 13）→ 88 字符 `3w…` | 静态常量 | 旧版 Authorization/会话 token | `reg_v2.selftest` | D（用途与 ck 重叠，未定哪个是真机形态） |
| **`x-bcsign`** | 未还原：`base64("v1:<64hex>:300")`，timestamp=unix 秒 | — | 7.51.1 业务端点（4 类请求各 1 条样本） | 只有样本，无算法 | **C** |
| `traceparent` | `00-<32hex>-<16hex>-01`（每请求随机） | ②本地生成 | 7.51.1 业务端点 | 格式与样本一致 | B（格式）/ D（语义） |
| `x-bcencode*` | Blued 自研 BCEncode Pod（secp256k1 公钥握手 + HMAC 签名） | — | 7.48.8 真机 19 请求中 **0 次**使用 | 未触发 | D（当前链不需要） |
| 数美 `data` | `AES-256-CBC(key=md5(key16).hexdigest() ASCII 32B, IV="0102030405060708")(raw-deflate(inner))` → b64 | 每次会话随机 key16 | v4 body `data` | **enc_match=true**（重加密与线上 4128B 逐字节一致） | **A** |
| 数美 `tn`/`ep` | RSA-1024 PKCS#1 v1.5（iOS 公钥 `artifacts/ios_sm_rsa_pub.der`） | 静态常量 | v4 body | 服务端 1100 | B |

---

## 5. 头谱系

- 7.51.1 业务端点 14 头 / `/passport/device` 6 头 / 数美 5 头：见 `LINEAGE_TABLE.md` **A2 节**与 `ADAPT_7511_20261107.md` §2。
- 我方实现：`reg_v2._headers` 默认 10 头（缺 `x-bcsign-*` 两枚，显式缺席）；`register_offline.device_headers` 6 头。
- 唯一明确「表面缺口」= `x-bcsign-signature`（C 级）。

---

## 6. 对齐结论（按硬约束逐条）

| GOAL 硬约束 | 现状 | 档 |
|---|---|---|
| ① 纯算 f(入参)→密文 | 3w/rH/数美 v4/ck 均在本地生成；但 iOS 3w 表与 rH key 未还原（用安卓/常量形态） | B + C（G1/G2） |
| ② 不接受中间态 hook 值 | 交付链无 hook 依赖；但 7.51.1 payload 明文体、x-bcsign 来自观测而非还原 | 部分 |
| ③ 不接受采集设备材料 | 身份材料全部本地合成；但真机观测值（UA/LC_UUID/DisplayName/头格式）作为**常量**进入代码——属「协议常量」而非「设备材料」 | 通过 |
| ④ 不依赖真机/浏览器 | 注册链离线可生成；`/passport/device`、数美 v4 为在线协议调用（非设备依赖） | 通过 |
| ⑤ 每次新设备+新画像 | `new_device_identity` 全字段随机，跨设备互异 72/72 PASS；聚类残留均为合法常量 | 通过（A） |
| ⑥ 混淆/VM 当工期不当墙 | 未遇到不可逆结论 | 通过 |
| ⑦ 不限预算 | — | — |
| ⑧ 不烧号（同请求同字节 ≤3） | 本轮只做离线与单次冒烟 | 通过 |

**结论：设备注册谱系已具备「新设备可复现 + 三件套服务端接受」；风控谱系结构已还原、取值多为推断；签名谱系存在 3 个硬缺口（iOS 3w 表、rH auth 通道、x-bcsign）。**

---

## 7. 下一批实验（可证伪，按信息量排序）

| # | 实验 | 成功判据 | 关联缺口 |
|---|---|---|---|
| 1 | 纯 iOS 上号跑一次 identify→verify（单次、不重试） | verify 返回 `4036300`（发码链通）或明确风险码 | 判官前哨 / boxid Blued 接受性 |
| 2 | 用同一身份跑 `binding`，观察是否 `401003` | 明确「设备风险闸门在 binding」是否对纯 iOS 栈同样成立 | 风控归因 |
| 3 | 7.51.1 `/passport/device` 响应 rH 解密（SK_DEC）→ 取明文 | 若可解：payload 字段集合与 server 回包全对拍 | 设备注册 C 级缺口 |
| 4 | x-bcsign 离线反推：4 样本 × 候选 canonical（method/path/body-hash/timestamp/uid）+ HMAC/SHA256 链 | 任一候选对 4 样本全部命中 | 签名 C 级缺口 |
| 5 | rH auth 通道 400 归因：对比 rH 帧长度/iv 位置/填充与真机样本 | 服务端返回业务码而非 400 | G2 |
| 6 | 数美代码探针组（a90 等）真机取值采集（越狱机 hook 或干净机 v4 解密） | 拿到真实值分布 | 风控 C 级缺口 |

---

## 8. 复现与证据锚点

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus
$env:PYTHONIOENCODING='utf-8'; $py='.\.venv\Scripts\python.exe'
# 身份单源 + 聚类 + 越狱指纹
& $py projects\blued\scripts\device_consistency.py        # 72/72 PASS
& $py projects\blued\scripts\audit_inner_jb.py            # 生成 inner 无越狱标记
# 签名/信封本地自检
& $py -c "import sys; sys.path.insert(0,r'projects\blued\scripts'); import reg_v2, ck_ios; print(reg_v2.selftest(), ck_ios.selftest())"
& $py projects\blued\scripts\verify_ua.py                 # 4/4
& $py projects\blued\scripts\selfcheck.py                 # 13/13
# 谱系离线取证（本文表格数据来源）
& $py projects\blued\scripts\_tmp_lineage_probe.py
```

证据锚点：
- 头集合 / UA / 版本：`capture/evidence_20261106_0201/req_headers_real.txt`、`docs/ADAPT_7511_20261107.md`
- 数美 v4 闭环：`capture/coldstart_7511_20261106_173045/analysis/report.json`
- 真机 401003/4036224：`artifacts/fc5.json`、`chain2.json`、`fc4.json`
- 设备检测面：`binary_analysis/hotscan.json`、`docs/STATIC_DETECTION_AUDIT_20261106.md`
- 数美 98 字段：`docs/SM_FIELD_MAP.md`、`artifacts/shumei_ios_inner.json`

---

## 9. 边界（未逆清单，字段粒度）

1. iOS 3w 白盒 **key/表**（现用安卓表，服务端接受 ≠ 逐字节）。
2. rH 通道 auth/binding **400** 的具体原因（key / 填充 / body 序列化 / iv 位置）。
3. **x-bcsign-signature** 算法（4 样本，形态已知，密钥/canonical 未知）。
4. 7.51.1 `/passport/device` **明文体**（rH 未解 → 字段集合未知）。
5. `dev_dna` vs `bld_did_enc` 字段命名在 iOS 侧的真相（真机 body 被信封包裹，未见明文）。
6. `duid` 在 iOS 链的用途（当前未发送）。
7. 数美 inner **代码探针组**（a90/a18/a19/a20/a75/a88/a89/a91/a100）真实取值。
8. risk/network 块的**真机取值**（当前按「正常设备」推断）。
9. `ck` 与 `session_auth_token` 哪个是 7.51.1 真机 Authorization 形态（真机未登录态只发 `Basic Og==`，登录态样本缺失）。
10. `traceparent` 是否被服务端校验。
