# ANCHORS_FOR_DYNAMIC — 小红书 9.54 (com.xingin.discover) 动态侧锚点表

> 交付人：static-entry（静态分析）。面向：dynamic-hook 队友。
> 生成时间：2026-11-07（PST 设备日 / Asia/Shanghai 主机）。全部地址来自**本机 9.54 安装件**，
> 版本：CFBundleShortVersionString=9.54 / CFBundleVersion=9540813 / 二进制 UUID=6c42053d5acc3f17bb0ccab9d7b71c92。
> **禁止**把 9.45.2 旧项目的任何地址套到本版本。
>
> 原始表（全在 `projects/xiaohongshu_9_54/headers/`）：
> - `objc_methods.tsv`（56MB，564,968 行）列：`class  vis(+)  selector  types  imp_va  imp_file_off  class_va`
> - `objc_class_index.tsv`（38,764 类）：`class  class_va  class_file_off  superclass  n_inst  n_cls  n_ivars  n_protocols`
> - `objc_classes_full.txt` / `objc_categories.txt` / `objc_protocols.txt`（完整方法签名）
> - `strings_anchor_hits.txt`（关键词命中+文件偏移）、`endpoints.txt`（1267 URL）、`sections.txt`、`macho_loadcmds.txt`
> 复算脚本：`scripts/static_entry/{dump_sections.py,objc_dump.py,recon_scan.py,crypt_page_owner.py,crypt_page.py}`

## 0. 置信度定义

| 级别 | 含义 | 允许的用法 |
|---|---|---|
| **A** | 直接来自 Mach-O/ObjC 元数据（class_va / imp_va / file_off / selector 均已解析，unresolved=0） | 直接下 hook、直接读内存 |
| **B** | 静态推断的链路/语义（类与选择器确定，但"它是 xx header 的生产者"属推断） | 先观测再断言，hook 只做记录 |
| **C** | 仅字符串/导入符号线索，或需动态才能确认 | 只作探索方向，不得作为结论 |

## 1. 基址换算（A）——所有锚点的前置

二进制为 thin arm64，**preferred image base = 0x100000000**（__TEXT vmaddr），`__TEXT` 的文件偏移=0。

段映射（headers/sections.txt:10-90）：

| segment | vmaddr (preferred) | fileoff | filesize |
|---|---|---|---|
| __TEXT | 0x100000000 | 0x00000000 | 0x112d0000 |
| __DATA_CONST | 0x1112d0000 | 0x112d0000 | 0x00c68000 |
| __DATA | 0x111f38000 | 0x11f38000 | 0x02eb8000 |
| __RODATA | 0x11556c000 | 0x14df0000 | 0x01fbc000 |
| __LLVM_COV | 0x117528000 | 0x16dac000 | 0x00004000 |
| __LINKEDIT | 0x11752c000 | 0x16db0000 | 0x00d172c0 |

换算公式（**本文所有 `imp_va`/`class_va` 都是 preferred vmaddr，直接用**）：

```
slide            = getModuleBase('discover') - 0x100000000
runtime_addr(va) = slide + va                       // == moduleBase + (va - 0x100000000)
file_offset(va)  = va - (segmentVmaddr - segmentFileoff)   // __TEXT 段内即 va - 0x100000000
```
动态侧 JS 写法（Frida）：

```js
const m = Process.findModuleByName('discover');     // 或 Process.getModuleByName('discover')
const base = m.base;                                // = slide + 0x100000000
const A = va => base.add(va - 0x100000000);         // preferred vmaddr -> runtime pointer
console.log('slide=' + base.sub(0x100000000));      // 期望 slide 为 0x1000 页对齐
```
校验：`base` 必须与 `m.base` 一致且 `slide` 为 0x4000 的倍数（arm64 page 16KB 或 4KB，按内核）；hook 前先
`Memory.queryProtection(A(0x10006eacc))` 应为 `r-x`。若 `base` 拿不到可退化为
`Process.findRangeByAddress(...)` 或 `Module.findBaseAddress('discover')`。

> 注意：主二进制 LC 里 **132 条 dylib 依赖**（45 weak + 87 regular，全部系统库）+ bundle 内 **9 个 framework + 5 appex**；
> **没有 libboringssl.dylib / Cronet.framework** → BoringSSL 与 Cronet C++ 静态链入主二进制（A，`headers/macho_loadcmds.txt`）。
> 那 9 个 framework 不在主二进制依赖里，由运行时 `dlopen` 加载（imports 含 `_dlopen/_dlsym`），hook `dlopen` 可确认实际加载项。
> `discover` 主模块的 module name 是 `discover`（非 bundle id）。

## 2. 4KB 加密页（A）——已由动态侧解密，静态盲区已消除

- 磁盘态：`headers/crypt_page_0x38000.txt`，LC_ENCRYPTION_INFO_64 `cryptoff=0x38000 cryptsize=0x1000 cryptid=1`。
  文件里是**真密文**：entropy 7.9500、可打印率 0.3865、capstone 解码 **0/4096 字节**（0 条指令）；相邻页 entropy≈6.3 为明文代码。
  磁盘页 sha256=`639387dc3dea0471521992c4ad3830f075d9367cb57b9e7847561e3aeb87ac77`。
- 归属：`__TEXT,__text` 第 48 页 → va `0x100038000`–`0x100039000`。
- **动态侧已 dump 运行态明文（A，本次会话实测）**：`artifacts/xhs954_decrypted_page_0x38000.bin` 4096B，
  sha256=`c850ab9566f57ddf9442fce0211e2b0709a0e219d794d2e514b4aa8f9ba3cd3c`，entropy 6.3521，capstone **600/600 指令 0 错误**
  （页内首个 IMP 0x10003891c 首条 `sub sp,sp,#0x30`）；运行态 base=`0x104f3c000`、slide=`0x4f3c000`
  （**仅该次进程**，每次启动现算）。⇒ **fairplayd 运行时解密已证**（磁盘密文 / 内存明文）。
- 静态侧反汇编已完成：`headers/crypt_page_disasm.txt`（1681 行；线性扫 1024 条 / 4096B，coverage=1.0000，invalid=0）；
  页内 **16 个函数起点全部可解**，**4 个 ObjC IMP 全部可解**：

| 类 | 方法 | imp_va |
|---|---|---|
| AppDelegate | `-init` | 0x10003891c |
| XYAppDelegateURLRouteHandler | `-initWithContext:` | 0x100038990 |
| XYSessionManager | `-user` | 0x100038d48 |
| XYSessionManager | `-exp_user:` | 0x100038e8c |

  页内函数起点：0x10003806c/0x1000380a0/0x1000381d0/0x100038278/0x100038340/0x10003837c/
  0x10003839c/0x100038568/0x1000385ec/0x100038750/0x10003891c/0x100038990/0x100038b6c/0x100038cb0/
  0x100038d48/0x100038e8c。
- 给动态侧的用处：这 4 个 IMP 可以正常下 hook（内存已是明文）；**不要在磁盘文件上做字节级 patch/特征扫描**（会命中密文）。
  若需再次获取明文页：读 `base+0x38000` 4096B 即可（本次已落盘，可直接用）。
- 附带：`artifacts/xhs954_machheader_64.bin`（64B，sha256=`059F6E91A312F4C9EEC06E91664EEB9DDD89D4BB7DFF440DBC50F0D054F45DEB`）
  magic 0xfeedfacf、ncmds 154、sizeofcmds 0x4308，可与静态 `headers/macho_loadcmds.txt` 对拍。

## 3. 签名 / 授权 header 生产者（A 定位，B 语义）

### 3.1 XYSSHandle / XYSSHandleWrapper — 最可疑的"签名+授权"入口（B→A 观测）

`XYSSHandle` class_va=`0x1140eec68`，17 个类方法，全部落在 __TEXT 头部小函数区（0x10006ea5c 起）：

| selector | imp_va | file_off |
|---|---|---|
| `+identifier` | 0x10006ea5c | 0x6ea5c |
| `+currentToken` | 0x10006ea78 | 0x6ea78 |
| `+setToken:` | 0x10006ea7c | 0x6ea7c |
| `+setSsk:` | 0x10006ea94 | 0x6ea94 |
| `+setSsk:completion:` | 0x10006ea9c | 0x6ea9c |
| `+setup:build:key:` | 0x10006eaa8 | 0x6eaa8 |
| `+setup:build:key:storageProvider:` | 0x10006eab8 | 0x6eab8 |
| **`+reqAuthorityWithHeaders:request:bodyData:`** | **0x10006eacc** | **0x6eacc** |
| `+flushCache` | 0x10006eadc | 0x6eadc |
| `+ctxFromError:` / `+ctxKeyFromError:` / `+pkgPayloadFromError:` / `+ctxInfoFromError:` | 0x10006eae0/0x10006eb34/0x10006eb88/0x10006ebdc | … |

`XYSSHandleWrapper` class_va=`0x1140eee48`（15 个实例方法，delegate 包装）：
`-reqAuthorityWithHeaders:request:bodyData:` **imp=0x1000d03d0 / off 0xd03d0**；`-setup:build:key:` imp=0x10006ee88；
其余 13 个方法 `imp` 在 `0x10d79c788` 附近（= 该 wrapper 的 delegate 转发桩；这些地址落在 **`__TEXT` 后段、__objc_stubs 之前**
的高地址 helper 区，**不是** `__objc_stubs`（该节从 `0x10fbafee0` 起），属 thunk/桥接桩，hook 应打 wrapper 的真实实现或 delegate 实现）。
**假设（B）**：`reqAuthorityWithHeaders:request:bodyData:` = 给请求生成 authority/签名 header 的总入口，
入参 `headers`(NSDictionary) `request`(URL/请求对象) `bodyData` → 返回 header 值（NSDictionary 或 NSString）。
**动态验证优先级最高**：hook 该类方法，打印入参/返回值，即可确认它到底产出 `x-mini-*` / `x-s` / `x-t` 还是 `a1/authority`。
交叉线索（A）：字符串 `com.xingin.shield.account-ssk` @0x1593079e、"Legacy SSK is not valid UTF-8"、
"generate client key pair failed" 与 XYSS 族同段；且 XYSS 族与 TITiny 相邻（同一安全 SDK 交付）。

### 3.2 TITiny — 设备挑战 / 签名 / 加密（A 定位，B 语义）

`TITiny` class_va=`0x113680da0`（13 类方法）：

| selector | imp_va | file_off |
|---|---|---|
| `+initializeWithOptions:` | 0x1035912b0 | 0x35912b0 |
| `+startPollingTask` | 0x103591214 | 0x3591214 |
| `+go` | 0x1035914d8 | 0x35914d8 |
| `+sendChallenge:` | 0x1035914e0 | 0x35914e0 |
| **`+signWithMethod:url:payload:`** | **0x103591bc0** | **0x3591bc0** |
| `+securityEncrypt:` | 0x103591eb8 | 0x3591eb8 |
| **`+TinyDeviceChallenge:WithMsg:WithSouce:WithSync:`** | **0x103591f78** | **0x3591f78** |
| `+getGid` | 0x103591e54 | 0x3591e54 |
| `+updateLocation:` | 0x103591e4c | 0x3591e4c |
| `+bioVerify:title:success:` | 0x103591590 | 0x3591590 |
| `+getSupportedBioType` / `+startTimer` / `+options` / `+reportProfileForOverseaSwitch` | 0x10359158c/0x103591f98/0x1035912a4/0x1035914dc | … |

**假设（B）**：`signWithMethod:url:payload:` 是 TITiny 的请求签名 API（method=GET/POST，url，payload=data），
`TinyDeviceChallenge:WithMsg:WithSouce:WithSync:` 是设备挑战应答（风控挑战）；`securityEncrypt:` 是通用加密。
**动态验证**：hook `+signWithMethod:url:payload:`，对同一 URL 抓 (method,url,payload) 与返回值长度/编码，
若返回 64B base64/hex → HMAC/Ed25519；若返回 >1KB → 保护壳/白盒输出。
关联类：`TISafeTaskManager`（class_va 0x113680cd8）`-attestRunning` imp=0x10358d218/off 0x358d218；
`TIDylibCheck`/`TIDeviceMonitor`/`TISafeTaskManager`/`TICacheManager`/`TinyIDInfo` 字符串 @0x15d4e742 附近（TITiny 自带检测面）。

### 3.3 App Attest / DeviceCheck（A——系统框架 API，可直接 hook；B——是否被服务端强制）

- 导入符号（A）：`_OBJC_CLASS_$_DCAppAttestService`、`_OBJC_CLASS_$_DCDevice`（headers/macho_loadcmds.txt imports）。
- 关键字符串（A）：`DCAppAttestService` @0x155795e5 段、`tiny_app_attest_key_id`、`tiny_public_key_JF`、
  `3_%ld`、`4_%ld`、`0_timeout`、`com.tiny.task.orchestrator`、`GID|Attest|Assertion`、`Attest407`、
  `com.sdk.jftd.cache.queue|com.sdk.jftd.cache.value`。
- 可直接 hook 的系统方法（A，Apple 公开 API，无需本二进制符号）：
  - `+[DCAppAttestService isSupported]`、`-[DCAppAttestService generateKeyWithCompletionHandler:]`、
    `-[DCAppAttestService attestKey:clientDataHash:completionHandler:]`、
    `-[DCAppAttestService generateAssertion:clientDataHash:completionHandler:]`
  - `+[DCDevice currentDevice]`、`-[DCDevice generateTokenWithCompletionHandler:]`
- **判据**：若 attestKey 的 completion 有 attestationObject 且后续请求带它 → 服务端强制平台证明（硬件密钥，
  软件不可伪造，属"设备 oracle 类"）；若只在特定挑战/登录路径用 → 记录生命周期即可。
- 设备 iOS 15.8.8 支持 App Attest（iOS 14+），但要确认设备可用性由 `isSupported` 返回。

### 3.4 CommonCrypto / BoringSSL 兜底（A 导入，C 语义）

- imports（A，`headers/macho_loadcmds.txt` + `headers/crypto_imports.txt`）：`_CCCrypt`、`_CCCryptorCreateWithMode`、
  `_CCCryptorUpdate`、`_CCCryptorFinal`、`_CCCryptorGetOutputLength`、`_CCCryptorRelease`、`_CCHmac`、`_CC_MD5{,_Init,_Update,_Final}`、
  `_CC_SHA1*`、`_CC_SHA224`、`_CC_SHA256*`、`_CC_SHA384`、`_CC_SHA512`；随机源是 `_SecRandomCopyBytes` / `_kSecRandomDefault` /
  `_SecKeyCreateRandomKey`（**没有 `_CCRandomGenerateBytes` 这个 import，勿按该名 hook**）。`CCCrypt` 错误串 @0x156b34c0
  （"decrypt failed: CCCryptorUpdate returned status:"）。
- CryptoKit 只导入了 SHA256/MD5 系（无 Curve25519/Ed25519/AES.GCM/HMAC/SymmetricKey 符号）→ X25519 若使用则走
  CryptoKit 泛型或 XYSS 自实现，别指望在 CryptoKit 层看到 `Curve25519` 符号。
- BoringSSL 字符串 202 处（Cronet 内置 third_party/boringssl，含 `crypto/fipsmodule`、SHA-256 KAT、
  `UseBoringSSLForRandBytes`、`hw.optional.arm.FEAT_SHA512`）→ Cronet 的 TLS/QUIC 走 BoringSSL，
  **抓包优先在 ObjC 层（3.5）而不是 TLS 层**。
- 若最终确定某 header 由 CommonCrypto 产出，可 hook `CCCrypt`/`CCHmac` 并按调用栈过滤到 XYSS/TITiny 的帧
  （两者 IMP 已知，用 `Thread.backtrace().map(DebugSymbol.fromAddress)` 过滤）。

## 4. 设备/账号 SSK 注册握手链（A 定位，B 链路）

`XYSS*` 族 = 小红书"SSK/SSK-Sid"设备-账号密钥体系，9.54 新增/演进明显（9.45 旧项目脚本里无同名类，待核）。

| 类 | class_va | 关键方法（imp_va / file_off） | 推断作用（B） |
|---|---|---|---|
| `XYSSAccountSskClient` | 0x1140eed08 | `+createRequestWithError:` 0x101b2221c/0x1b2221c；`+acceptResponseAndStoreWithClientPublicKeyBase64:encryptedSskBase64:completion:` 0x101b22598/0x1b22598；`+acceptResponseAndStore…:sid:completion:` 0x101b226a4；`+xy_acceptResponseAndStore…requireSid:completion:` 0x101b226b0；`+hasStoredSsk` 0x101b22c38；`+storedSsk` 0x101b22c3c；`+storedSidSskPair` 0x101b22c40；`+deleteStoredSskWithCompletion:` 0x101b22c44；`+cancelRequestWithClientPublicKeyBase64:` 0x101b22bc8 | 生成注册请求 → 收服务端加密 SSK → 存本地（keychain） |
| `XYSSX25519KeyExchange` | 0x1140eeda8 | `+generateKeyPairWithError:` 0x101b23094；`+sharedSecretWithPrivateKey:peerPublicKey:error:` 0x101b235e0；`+sharedSecretWithServer:error:` 0x101b2370c；`+decryptSskWithPrivateKey:encryptedSsk:error:` 0x101b237bc | X25519 密钥交换/解密 SSK |
| `XYSSX25519KeyPair` | 0x1140eed30 | `-initWithPrivateKey:publicKey:` 0x101b22f64；`-privateKey` 0x101b23044；`-publicKey` 0x101b23054 | 密钥对容器 |
| `XYSSSidSskPair` | 0x1140eec90 | `-initWithSid:ssk:` 0x101b1ba68；`-sid` 0x101b1bb48；`-ssk` 0x101b1bb50 | (sid, ssk) 绑定 |
| `XYSSHandle` | 0x1140eec68 | 见 §3.1 | 运行时签名/授权 handle |

**动态侧注册链观测顺序（建议）**：
1. hook `+[XYSSAccountSskClient createRequestWithError:]` → 拿到客户端公钥与请求体（谁发起、何时、URL）；
2. hook `+acceptResponseAndStoreWithClientPublicKeyBase64:encryptedSskBase64:completion:` / `…:sid:` →
   拿到服务端下发的 `encryptedSskBase64`、`sid`、`clientPublicKeyBase64`；
3. hook `+[XYSSHandle setSsk:]` / `+setSsk:completion:` / `+setup:build:key:` → 确认 SSK 注入到 handle 的时机
   （通常登录态或启动时序）；4. hook `+[XYSSHandle reqAuthorityWithHeaders:request:bodyData:]` → 关联到具体请求。
**关键判据**：SSK 是否每账号一份（换账号是否重新 createRequest）；`sid` 是否等于会话 session id；
一旦确认，这条链就是"设备/账号绑定"的客户端侧全部材料（服务端是否强制需动态对照）。

## 5. 登录 / 注册主链（A 定位）

`XYSessionManager` class_va=`0x1140f4278`（~200 方法，登录态/注册/授权的总控）：

| selector | imp_va | file_off |
|---|---|---|
| `-registerWithQuery:completion:` | 0x10d7e0394 | 0xd7e0394 |
| `-new_registerWithQuery:completion:` | 0x10d7e906c | 0xd7e906c |
| `-loginWithQuery:completion:` | 0x10d7dc734 | 0xd7dc734 |
| `-new_loginWithQuery:completion:` | 0x10d7e9a18 | 0xd7e9a18 |
| `-new_loginSuccessWithIsRegister:query:userDict:completion:` | 0x10d7eaf80 | 0xd7eaf80 |
| `-authority` | 0x100259e38 | 0x259e38 |
| `-fetchAuthoritySource:complete:` | 0x1002499cc | 0x2499cc |
| `-mergeAuthorityNewInfo:` | 0x100259bfc | 0x259bfc |
| `-currentUserSessionId` | 0x1000104d0 | 0x104d0 |
| `-setCurrentUserSessionId:` | 0x10d7e6e28 | 0xd7e6e28 |
| `-fetchUserRiskStatusWithCompletion:` | 0x10d7e1abc | 0xd7e1abc |
| `-fetchUserSignOffStatusWithCompletion:` | 0x1002c8e74 | 0x2c8e74 |
| `-removeKeychain` | 0x10d7e8734 | 0xd7e8734 |
| `-saveUserToFile:` | 0x10d7e74e0 | 0xd7e74e0 |
| `-logOutCurrentUser:completion:` | 0x10d7dbeac | 0xd7dbeac |
| `-handleNormalLoginFlow` | 0x10d7ebb40 | 0xd7ebb40 |
| `-didSucceedLogin` | 0x10d7eb930 | 0xd7eb930 |
| `-user` / `-exp_user:` | 0x100038d48 / 0x100038e8c | 0x38d48 / 0x38e8c（**密文页内**） |
| `-isLoggedIn` / `-deviceHasLogin` / `-isGuestSession` | 0x1059edcf0/0x10d7ecd84/0x100042918 | … |

Swift 登录 UI/流程（`_TtC13XYAuthFlowKit`，class_va 见 objc_class_index.tsv）：
- `AuthModule`（411 实例方法，class_va 0x113762890）— 登录模块总入口；
- `AuthFlowApiManager`（46 类方法，0x11374d7c8）— 登录 API 封装，含
  `+passkeyRegisterFinishWithAttestationJson:entrance:` imp=0x1009505e4/off 0x9505e4（**passkey + attestation**！）；
- `AuthFlowServiceImp` 0x11374f3a8 / `AuthFlowServiceRouter` 0x11478fce0 / `AuthFlowLoginRouter` 0x11478e9b0 /
  `XYACPhoneLoginRouter` 0x11478ee30 / `AuthFlowServiceEntrance` 0x11374f498；
- `XYAuthNewPhoneSignInViewController` 0x113755748、`XYAuthNewDeviceLoginLongLinkManager` 0x1137639b8、
  `AuthFlowApiManager` 同级 `XYNewDeviceLoginVerifyModel` 0x113763cd0。

**观测建议（B）**：登录/注册流量在 `XYSessionManager -registerWithQuery:completion:` / `-loginWithQuery:completion:`
处 hook 入参 `query`（NSDictionary，通常已含 device 信息）+ 后续 `-new_loginSuccessWithIsRegister:` 的 userDict，
即可把"注册请求字段"与"服务端返回"配对；`-authority` 返回值是登录后请求头的 authority 值（a1/cookie 语义待动态确认）。

## 6. 抓包 hook 点（A）

### 6.1 首选：CronetNetworkDelegator（ObjC 层，先于 Cronet/QUIC 加密）

`CronetNetworkDelegator` class_va=`0x11361b218`：

| selector | imp_va | file_off |
|---|---|---|
| `+sharedInstance` | 0x10130d124 | 0x130d124 |
| `-urlRequest:url:method:startWithInfo:useQueue:` | **0x10130d21c** | **0x130d21c** |
| `-urlRequest:url:method:headerWithInfo:useQueue:` | **0x10130d550** | **0x130d550** |
| `-urlRequest:url:method:cancelWithInfo:useQueue:` | 0x10130d814 | 0x130d814 |
| `-urlRequest:url:method:hasStarted:endWithInfo:useQueue:` | 0x10130dad8 | 0x130dad8 |
| `-urlRequest:url:method:destoryWithInfo:useQueue:` | 0x10130de58 | 0x130de58 |
| `-clientIPChanged:traceId:useQueue:` | 0x10130e11c | 0x130e11c |
| `-collectedMetrics:traceId:useQueue:` | 0x10130e354 | 0x130e354 |
| `-init` / `-setExternalDelegate:` / `-setExternalMetricsDelegate:` / `-delegate` | 0x10130d19c/0x10130d204/0x10130d210/0x10130e58c | … |

参数布局（arm64 ObjC，`@` = 对象，`B` = BOOL）：
`-urlRequest:url:method:startWithInfo:useQueue:` types=`v52@0:8@16@24@32@40B48`
→ `x0=self, x1=_cmd, x2=arg0, x3=arg1(url NSString), x4=arg2(method NSString), x5=arg3(info), w6=arg4(BOOL)`。
`…headerWithInfo:…` 同签名（该调用很可能是"加 header 到 Cronet 请求"处 → **能看到最终 header 字典**）。
动态验证：hook 后打印 `(url, method, info)`（JSON 化 object），header 版打印 `info` 的 headers 字段。
风险提示（B）：这条路径是主业务 API 的**必经点**，hook 频率高；用 `Interceptor.attach` + 采样/白名单 URL 降噪，
不要回调里做重活（会卡 UI 甚至触发 watchdog）。

### 6.2 备选：XYCronet 全局配置（A）——可用来确认 pinning/QUIC/证书策略

`XYCronet` class_va=`0x11361ae08`（~110 类方法）：
`+start` 0x1012e93f8、`+setExternalNetworkDelegate:` 0x1012f0530、`+setExternalAsyncMetricsDelegate:` 0x1012f05c4、
`+addPublicKeyPinsForHost:pinHashes:includeSubdomains:expirationDate:error:` 0x1012efb60（**SSL pinning 注册处**；
hook 可拿到 pin 的 host 列表 → 判断是否 pin、pin 是否只针对账号域）、`+setSslKeyLogFileName:` 0x1012efae0
（**若 BoringSSL 编译含 keylog，可在运行时把 TLS secret 落文件，实现 QUIC/TLS 旁路解密**；需先验证是否生效）、
`+setQuicConf:` 0x1012eff5c、`+addQuicHint:port:altPort:` 0x1012f0014、`+turnQuicEnabled:` 0x1012f02f4、
`+installIntoSessionConfiguration:` 0x1012e96d4、`+registerHttpProtocolHandler` 0x1012e9580。

### 6.3 网络环境/标识（A）

- `XYAppNetworkIdentifier` 0x1136ad5e0：`+halo` 0x1000367f8、`+top` 0x10043ee8c、`+merchant` 0x10043ee64
  （`-initWithApp:project:` 0x100c1cf98）→ 多 App 实例的 network identifier（"halo" 疑似某业务域）。
- `XYSessionManager` 的 `-authority`（见 §5）= 登录态请求头取值处。

### 6.4 TLS 兜底

若 Cronet hook 不稳定：`boringssl` 在二进制内是**静态链接**（无 libboringssl.dylib），TLS 层只能 hook 已 strip 的
内部函数（无符号，C 符号 8263 个 imports 中不含 boringssl 内部 API，只有 `SSL_*` 之类若有）。因此**优先级：
ObjC Cronet 层 > keylog > TLS 内部**。不要假设能像系统 NSURLSession 那样 hook `SSLSession`。

### 6.5 Cronet 明文观察候选（B；完整版见 `docs/CRONET_HOOK_CANDIDATES_9_54.md`）

**背景（A，动态侧现场）**：注册态 idle 时业务请求 0 命中，`CronetNetworkDelegator` 与 `CRNHTTPProtocolHandlerProxy` 都 0 调用。
⇒ ObjC 委托路径不是当前流量入口，改用下面三层：

| 层 | 入口（imp_va） | 拿什么 |
|---|---|---|
| **NetLog 观察者（首选）** | 三个现成 Swift 观察者的 `-onAddEnrty:`：`CronetNetLogProxy` **0x1000b0fd4**、`HaloCronetNetLogObserver` **0x1000b10f0**、`CronetSessionMetricsLogObserver` **0x100b846ac**；entry 对象方法 `-description` 0x1012fd138、**`-params` 0x1012fd418** | 每个 NetLog 事件（URL、headers、协议、错误）；hook 现成观察者比自建省事（无 ObjC bridge） |
| **NetLog 落盘** | `XYCronet +startNetLogToFile:logBytes:` 0x1012f0bb8、`+getNetLogPathForFile:` 0x1012f0a78、`+stopNetLog` 0x1012f0cd4 | Chromium NetLog JSON 全量（URL_REQUEST_START_JOB / READ_RESPONSE_HEADERS / QUIC_SESSION / SSL_HANDSHAKE） |
| **NSURLProtocol 路径** | `CRNHTTPProtocolHandler -startLoading` **0x10187f088**、`-initWithRequest:cachedResponse:client:` 0x10187ed5c、`+canInitWithRequest:` 0x10187ebc4；响应侧 `CRNHTTPProtocolHandlerProxyWithClientThread -didReceiveResponse:` **0x1018816a4**、`-didLoadData:` **0x1018815c4**、`-didFinishLoading` 0x101881910；`CRNHTTPURLResponse -initWithURL:statusCode:HTTPVersion:headerFields:` 0x10186a8c0 | NSURLRequest/NSURLResponse 明文（header + body） |

- keylog 已确认编入（A→B）：`XYCronet +setSslKeyLogFileName:` 0x1012efae0 + BoringSSL `SSLKEYLOGFILE` 读取函数起点
  **0x10317d7b8**（getenv→fopen→写文件）→ 若走 pcap 路线，spawn 早期设 keylog 路径即可。
- App 自定义请求信息 header 的构造点（B）：字符串 `X-EXT-XHS-URLRequestInfo` 0x1155e0826，xref 0x1016bc66c，
  包含函数起点 **0x1016bc1b0**（在其参数/返回处下 hook 可看该 header 的生成）。
- **不要假设 `CronetNetworkDelegator` 会命中**；先按 `CRONET_HOOK_CANDIDATES` §4 的计数步骤确认流量走哪条路（NSURLSession handler / Cronet 直连）。
- 禁忌：`+canInitWithRequest:` 是每个 NSURLRequest 必经，先计数再取内容；NetLog 文件开一次、用完 stop（I/O + JFTD 观测面都变大）。

## 7. 设备信号 / 风控探针 / 环境采集（A 定位，B 语义）

| 类 | class_va | 关键方法 | 说明 |
|---|---|---|---|
| `XYDeviceSignalCollector` | 0x113772c88 | `+collectInstantSignals` 0x10473b740、`+asyncCollectInstantSignalsWithCompletion:` 0x10473c0e8、`+collectDelayedSignalsWithCarAudioEnabled:` 0x10473c254 | 设备信号采集（瞬时/延迟） |
| `XYDeviceSignalTracker` | 0x113772d78 | （1 实例 1 类方法） | 信号上报 |
| `XYAudioSignalCollector` | 0x113771b68 | （1 实例 1 类） | 音频侧信号（风控） |
| `XYNetworkToolDeviceEnvInfo` | 0x113c505b0 | 25 个属性：latitude/longitude/country/province/city/isp/cpuAppUsage/cpuSystemUsage/memoryUsage/diskUsage/machineModel/clientIP | 上报到服务端的**设备环境字段全集**（B：很可能进 shield/风控） |
| `XYDeviceIdentifierUtil` | 0x1138321a8 | `+identifierTransform:` 0x1052997b0 | 设备标识变换（IDFV/IDFA→内部 id） |
| `LBRiskDetect` | 0x11363ca88 | `+carryOnDeviceRiskDetectionWithTVUid:said:callback:` 0x1018d1f28 | 设备风险检测入口 |
| `XYPMSecurityRiskInfo` | 0x113b1f298 | （7 inst） | 安全风险信息模型 |
| `XYUploadSafeTokenManager` | 0x113c12ba8 | `-fetchSafeTokenNewWithUploadInfo:isTestFile:completion:` 0x100499720、`-preFetchSafeToken:completion:` 0x100fe5f80、`+shared` 0x100457374 | 上传 token 链 |
| `XYUploadSafeTokenService` | 0x113c12dd0 | `+fetchSafeTokenListWithDomain:bid:bizName:scene:fileCount:completion:` 0x1012210d0、`+tokenAPiWithDomain:bid:scene:` 0x1003d6a40 | 上传 token 接口 |
| `XYDeviceTokenRetryManager` | 0x113d801f8 | `-deviceToken` 0x10a3e09ac | **注意**：这是 APNs push token，不是签名 token（避免误 hook） |
| `XYEnvInfoModule` / `XYTK…` / `XYPMSecurity…` | 见 objc_class_index.tsv | — | 环境/安全上报（XYTK=内部 APM/安全埋点，非盾本体） |

字符串证据（A，file offset）：`#advertisingIdentifier|UIDevice#identifierForVendor|#uname|#sysctl|#sysctlbyname|
UIDevice#name|UIDevice#model` @0x154c890c；`identifierForVendor|UIDevice_idfv|UIDevice_name|ASIdentifierManager|
advertisingIdentifier` @0x15bc936b；`get_idfv|foundation_version|get_app_identifier` @0x154cc58a。
→ 环境采集的字段清单基本可从这些"键名表"反推；动态侧 hook `XYDeviceSignalCollector` 取返回字典最直接。

## 8. 反调试 / 反 Frida / 越狱检测面（A 字符串证据，B 行为分派）

`[JFTD]` = 自研/内部风控扫描器（"JFTD" 字面在二进制 @0x15579137 起一族）：

- 越狱/注入路径扫描：`/Library/MobileSubstrate/DynamicLibraries`、`/Applications/Cydia.app`、
  `/private/var/lib/apt`、`/private/var/lib/cydia`、`/private/var/stash`、`/etc/apt`、`/private/jailbreak.txt`、
  `MobileSubstrate.dylib`。
- 规则名：`whitelistrule`、`checkdylibWithrule`、`rule_frida_gadget`、`rule_substrate_string`、`rule_mshook_core`、
  `rule_libhook…`；规则内容：`FridaGadget,frida`、`MobileSubstrate,CydiaSubstrate`、`MSHookFunction,MSHookMessageEx`。
- 行为串：`[JFTD] dump_all_dylib open succ`、`Method Crash`、`iPhone Distribution: |Apple Inc|/Developer/`。
- TITiny 自带检测族 @0x15d4e742 起：`TIDylibCheck`、`TIDeviceMonitor`、`TISafeTaskManager`、`TICacheManager`、
  `TinyIDInfo`；`TITiny +startPollingTask`（0x103591214）+ `+startTimer`（0x103591f98）= 周期性自检。
- sysctl 探测：`HitSysctlMacAddress` / `HookSysctl.mm`（PandoraExLog）@0x…；`sysctl` 22 处、`debugger` 4 处。
- `+[MatrixDevice…]` 越狱检测（腾讯 Matrix 组件）字符串。

**给动态侧的硬约束（重要）**：
1. **不要用 Frida 的 ObjC bridge（本机魔改 agent 无 ObjC bridge）**；用 `objc_getClass`/`class_getInstanceMethod`
   + `method_setImplementation`（dlsym 自 `libobjc.A.dylib`），或用本表的 `imp_va` 直接 `Interceptor.attach`。
2. `[JFTD]` 会 dump 已加载 dylib 并比对规则；**反复 attach/detach、注入新 dylib、出现 `FridaGadget`/`frida` 字样
   都可能被记分**（服务端是否消费需动态对照，别默认无害）。本任务只做**已授权的一次性观测**，
   不要为"验证 hook 是否生效"反复重启 App（每次重启=一次新的自检窗口）。
3. `+startPollingTask`/`+startTimer` 的存在意味着检测是**周期性**的；hook 后若出现
   `Method Crash`/`Attest407`/`verifyRequest` 相关行为，优先怀疑被检测而不是接口失败。
4. hook 安全类方法（XYSSHandle/TITiny）会改变签名输出 → 服务端 403/风控是**预期实验现象**，不是"被墙"；
   按项目红线：同一请求同字节最多 3 次，连续失败立即停。

## 9. 9.45.2 → 9.54 差异线索（B/C，供 lineage 队友参考；**地址一律不可复用**）

- 9.54 新增/扩张的签名面：`XYSS*` 族（SSK/Sid-Ssk/X25519 handle）在 9.45 旧项目脚本中**无同名实现**
  （旧项目 scripts 是 `xhs_sign.py`/`shield_crypto.py`/`s1_xvm_interp.py`/`ti_env.py`/`mua_crypto.py`/`app_attest.py`）。
  → 9.45 的"x-s/shield 白盒"可能被 9.54 的 SSK+authority 体系替换或叠加，需动态比对 header 集合才能定论。
- 9.54 出现 `AuthFlowKit`（Swift，~200 类）与 `passkeyRegisterFinishWithAttestationJson:`（passkey+attestation）。
- Cronet 仍是主网络栈（`XYCronet`/`CronetNetworkDelegator` 与 9.45 同名同构，但**地址全新**）。
- 加密页 4KB 现象在 9.44.1 安装件也出现过（旧 AUDIT 记录），不是 9.54 特有。
- 待核：9.45 的 `x-mini-sig`/`x-mini-mua` 生产者在 9.54 是否仍是 `XYSSHandle`（B，需动态确认）。

### 9.1 旧项目交叉印证（B；`projects/xiaohongshu/` 9.45.2 / 9.38 结论，方法可复用、地址禁复用）

- 旧 `scripts/shield_crypto.py` 头注释 = iOS `shield` 本地**纯算**（XYSS / XYSSHandle），不依赖真机：
  材料 = `device_id`（`+setup:build:key:` 的 key = UUID）+ `hmac_token`（`XYSSHandle.currentToken`，base64 ≈ main_hmac）
  + `build_id` + `app_id`（默认 `ECFAAF02`）；`sign_str = path + query + xy-common-params + xy-direction + xy-platform-info + xy-scene + body`
  （path 与 query 之间**无 `?`**）；算法骨架 = 白盒 AES + 变种 MD5 + RC4（源自 Android libxyass 的公开还原）；
  9.38/build 9380855 抓包 **61/61 精确匹配**。⇒ 9.54 若仍是同族，这套纯算路线仍然成立，但**常量/表/地址全部要重新定位**。
- **CommonCrypto hook 抓不到 shield 明文（旧结论，B）**：XYSS SDK 自带白盒 AES（不走 CCCrypt/CCHmac），
  hook `CCCrypt` 只能看到其它模块的加密；要看 shield 明文必须 hook 应用内白盒函数（旧 9.44 的白盒 table1 1024B + table2 544B
  在 0x14cb07e4/0x14ec0f84/0x151ab484 三处）或它自带的 zlib deflate。⇒ 本节 §3.4 的 CCCrypt 兜底只作"确认谁在用 CC"，
  不能当 shield 明文来源。
- 旧 9.38 语义细节（可复用为"该看什么"）：`+[setup:build:key:]` 由 App 上层调用、`did` 来自 `[XYApp buildString]`；
  `currentToken` 是全局缓存；`reqAuthorityWithHeaders:request:bodyData:` 是 shield 签名大函数（旧版栈帧 0x4b0）；
  `setToken:` 的 selector 由 `sel_registerName` **运行时构造**（所以 selref 里可能找不到，别用字符串搜）。
- 旧设备注册结论（`DEVICE_REG_AUDIT_20260917.md:13`，B）：`Xy-Ter-Str` 由 **activate 406 响应头下发** 128 字符不透明密文，
  网关层验存在（无盾 = 406）；真机有养成级 `currentToken`（96B，存 keychain）。本次动态侧 `currentToken` 实测 base64 96B，与旧记录量级一致。
- **地址禁复用**：9.38 的 `+reqAuthority` 核心在 0x10b133590、9.54 在 0x10006eacc 系列；任何旧 VA 都不可用，只可复用方法名/字段语义。

## 10. 动态侧待补件清单（按优先级）

| # | 待办 | 目的 | 状态/成本 |
|---|---|---|---|
| 1 | ~~读 `base+0x38000` 4KB，dump 明文页回主机~~ | 解静态盲区（AppDelegate.init/XYSessionManager.user） | **已完成**（动态侧 dump，sha256 c850ab95…；静态反汇编 `headers/crypt_page_disasm.txt`） |
| 2 | hook `+[XYSSHandle reqAuthorityWithHeaders:request:bodyData:]`（+wrapper 实例版） | 确认签名 header 生产链与产出字段名 | 30 分钟（未做） |
| 3 | hook `+[TITiny signWithMethod:url:payload:]` 与 `+TinyDeviceChallenge:…` | 确认 TITiny 签名的输入/输出形态 | 30 分钟（未做） |
| 4 | hook `CronetNetworkDelegator -urlRequest:url:method:headerWithInfo:useQueue:` | 抓最终 header 集合，与 #2/#3 输出对号 | **已被动态侧证否（idle 0 调用）**；改走 `docs/CRONET_HOOK_CANDIDATES_9_54.md` §4 路线 |
| 4b | hook NetLog 观察者 `-onAddEnrty:`（0x1000b0fd4/0x1000b10f0/0x100b846ac）+ `XYCronet +startNetLogToFile:`（0x1012f0bb8） | 拿 URL/headers/协议/错误全量明文（当前最可行） | 20–40 分钟 |
| 4c | hook `CRNHTTPProtocolHandler -startLoading`（0x10187f088）/ 响应代理 `-didReceiveResponse:`（0x1018816a4）`-didLoadData:`（0x1018815c4） | 若流量走 NSURLSession，直接抓请求/响应明文 | 20 分钟；先计数 |
| 5 | hook `+[XYSSAccountSskClient createRequestWithError:]` + `acceptResponseAndStore…` | 设备/账号 SSK 注册握手全链路 | 1 小时（未做） |
| 6 | hook `+[DCAppAttestService generateAssertion:clientDataHash:completionHandler:]`（若被调用） | 平台证明是否强制 | 20 分钟（未做） |
| 7 | 读 `XYSessionManager -authority` / `-currentUserSessionId` | 登录态绑定字段 | 10 分钟（未做） |
| 8 | 确认 `X-EXT-XHS-URLRequestInfo` 语义（构造函数 0x1016bc1b0） | 是否携带签名材料 / 网关注入 | 20 分钟（静态未定） |
| 9 | 用 Cronet 层 hook（#4b/#4c）标记 `as.rnote.com/api/v1/{cfg,register,profile}/ios` 三请求 | 取 shield 注册三端点请求体明文（静态已定位 CFString 表但无 ObjC 归属，B） | 动态侧已抓到 121 条启动链，此项只差字段级标注 |
| 10 | hook `+[TITiny getGid]` 与 `XYDeviceIdentifierUtil +identifierTransform:` | 确认 did/gid 生成与是否本地可复现 | 20 分钟；对应 `docs/ENDPOINT_MAP_9_54.md` §4 字段表 |

## 11. 索引：`headers/` 里怎么查

- 找类：`grep -P '^ClassName\t' headers/objc_class_index.tsv`；找方法：
  `grep -P '^ClassName\t[+-]\t' headers/objc_methods.tsv`（含 imp_va/file_off）。
- 找 selector 全表：`headers/objc_selectors.txt`（434,801 条，带 file offset）。
- 找字符串：`headers/strings_anchor_hits.txt`（带 file offset 与上下文）、`headers/objc_methname` 等 section dump。
- URL/域名：`headers/endpoints.txt`（1267 条按出现次数排序；注意噪声）、`headers/endpoints_domains.txt`（按 host 聚合去噪 top400）。
- 类完整签名（含 Swift）：`headers/objc_classes_full.txt`（52MB）、`headers/objc_categories.txt`、
  `headers/objc_protocols.txt`。
- 加密页：`headers/crypt_page_0x38000.txt`（磁盘熵/hexdump）、`headers/crypt_page_owner.txt`（页内函数/IMP 归属）、
  **`headers/crypt_page_disasm.txt`（运行态明文反汇编，1681 行）**。
- Cronet：`headers/cronet_strings.txt`（1893 命中）、`headers/cronet_summary.txt`、`headers/cronet_xrefs.txt`（21 条 xref）、
  `headers/cronet_xref_funcstarts.txt`；专题文档 `docs/CRONET_HOOK_CANDIDATES_9_54.md`。
- Info.plist / 签名：`headers/info_plist_summary.txt`、`headers/code_signature_info.txt`（entitlements 全文）、
  `headers/entitlements_main.txt`、`headers/info_plist_diff_945_vs_954.txt`。
- 导入/加密原语：`headers/macho_loadcmds.txt`、`headers/crypto_imports.txt`、`headers/classname_stats.txt`。
- **端点静态地图**：`docs/ENDPOINT_MAP_9_54.md`（端点→类/函数→依赖字段，A/B/C 置信度）；
  字符串簇 `headers/endpoint_clusters.txt`、一轮 `endpoint_probe*.txt`、二轮 `endpoint_xref2.txt`、
  宽窗口 `endpoint_xref3.txt`、CFString 表反查 `slot_xref.txt`。
- **TITiny/JFTD shield 常量表（B，供动态侧理解 as.rnote.com 来源）**：CFString 表 `0x111b940a0` 起（每项 0x20），
  `https://as.` @`0x111b94250`、`/api/v1/register/ios` @`0x111b944f0`、`/api/v1/cfg/ios` @`0x111b94570`、
  `/api/v1/profile/ios` @`0x111b94590`、`/api/v1/dvf/gch/ios` @`0x111b94410`；引用代码在 `0x103595b70`–`0x1035d7e34`
  的无符号 TITiny 静态库函数区（代表 xref `0x103598510`/`0x103598584`/`0x103598abc`）；app id 表 `0x1113d4430`（ECFAAF02 等）。
