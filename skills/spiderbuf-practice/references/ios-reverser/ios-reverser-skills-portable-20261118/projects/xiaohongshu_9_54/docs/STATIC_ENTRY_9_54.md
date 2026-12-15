# STATIC_ENTRY_9_54 — 小红书 9.54 iOS 静态入口与结构总览

- 项目：`projects/xiaohongshu_9_54/`
- App：`com.xingin.discover`，CFBundleShortVersionString **9.54**，CFBundleVersion **9540813**
- 设备：iPhone 7 Plus (iPhone9,4) / iOS 15.8.8 / palera1n rootless `/var/jb`；UDID `RETIRED_DEVICE_UDID`（本文件所有工件均来自该设备的安装件，**只读拉取，无注入**）
- 作者/角色：static-entry（Team Lead=lead，task-1）
- 方法：设备端 `tar` 只读打包 → `ios_pull` → 宿主 `lief` / `capstone` / 自写 ObjC chained-fixups 解析器 / `rcodesign`；**未使用 IDA**（`ida-pro-mcp` 无在线实例），未做动态注入。
- 置信度约定：**A** = 二进制工件直接读出（段/符号/方法/section 值）；**B** = 由多个 A 级证据推出的强推断（署名已标推断链）；**C** = 弱线索/需动态确认。
- 配套文档：`docs/ANCHORS_FOR_DYNAMIC.md`（动态侧可直接用的锚点表、基址换算、hook 禁忌、待补件），本文件负责“结构 + 入口地图 + 版本差异 + 未解”。

---

## 1. 版本与工件锚点

### 1.1 拉取与哈希（A）

| 工件 | 大小 | SHA256 |
|---|---|---|
| 设备端 tar `/var/jb/tmp/xhs954_app.tar` | 450,201,600 B | `dd19a10941ce272774042038337fb69c9ca71d958d8ba81ee4891b77b0b31d39` |
| 宿主 `ipa/xhs954_app.tar`（ios_pull 后） | 450,201,600 B | `DD19A10941CE272774042038337FB69C9CA71D958D8BA81EE4891B77B0B31D39`（与设备端一致） |
| 解压目录 `ipa/discover.app/` | 432 MB（178 项） | — |
| 主二进制 `ipa/discover.app/discover` | **397,177,536 B** | **`D50F4FE6AC6D4F5B26E4BC686CFAD124799D8FF3E22BB75E9424528083CF1F89`** |

设备端来源：`/var/containers/Bundle/Application/C35EE4BF-88AB-4674-9E1E-3890F932C67F/discover.app`（父目录另有 `iTunesMetadata.plist`）。

### 1.2 Mach-O 与加密信息（A）

- thin **arm64**（cputype 16777228，filetype 2 = MH_EXECUTE），154 条 load command，UUID `6c42053d5acc3f17bb0ccab9d7b71c92`，minos **15.0.0**，SDK **27.1.0**（`LD 27037.1.0`）。
- `LC_ENCRYPTION_INFO_64`：**cryptoff=0x38000 / cryptsize=0x1000 / cryptid=1** → 只有 **1 页（4KB）** 标记加密。
- 该页实测（`headers/crypt_page_0x38000.txt`）：entropy **7.9500**、printable 0.3865、capstone 解码 **0 条**指令 → **密文/混淆，静态不可反汇编**（A）。相邻页 entropy 6.50/6.32 为明文代码。
- 页面归属：`__TEXT,__text`（`addr=0x100008000 size=0xfb9a41c off=0x8000`），即 `__text` 第 48 页；**va = 0x100038000，file off = 0x38000**（A）。
- 页内重叠的符号（A，来自 `lief.function_starts` 与 ObjC IMP 交叉）：16 个函数起点 + 4 个 ObjC IMP —
  `AppDelegate -init 0x10003891c`、`XYAppDelegateURLRouteHandler -initWithContext: 0x100038990`、`XYSessionManager -user 0x100038d48`、`XYSessionManager -exp_user: 0x100038e8c`。
- 安装件性质（B）：`ipa/discover.app/SC_Info/` 存在（`discover.sinf` 1056B、`discover.supf/.supp/.supx/.v4.supp/.v5.supf`、`Manifest.plist`），`_CodeSignature/` 存在，**无** `_MASReceipt`、**无** `embedded.mobileprovision` → App Store 签名安装件；`cryptid=1` + 单页 4KB 为安装/脱壳工件特征（旧 9.44.1 同现象，见 §8）。
- 静态后果：除该 4KB 外全二进制可分析。该页**已由动态侧在运行进程内取得明文**（见 §1.2.1），静态侧现已可完整反汇编该页。

### 1.2.1 运行态解密页（动态侧补件，A 级实测；静态反汇编已补齐）

| 项 | 值 |
|---|---|
| 运行态明文页 | `artifacts/xhs954_decrypted_page_0x38000.bin`，**4096 B**，SHA256 **`c850ab9566f57ddf9442fce0211e2b0709a0e219d794d2e514b4aa8f9ba3cd3c`**，entropy 6.3521（动态侧产物，位于 artifacts/，本文件只引用） |
| 磁盘（安装件）页 | file off `0x38000`，4096 B，SHA256 `639387dc3dea0471521992c4ad3830f075d9367cb57b9e7847561e3aeb87ac77`，entropy 7.9500 |
| 运行态基址/slide（该次进程） | `runtime __TEXT base = 0x104f3c000`，`slide = 0x4f3c000`（≠ 静态 0x100000000；slide 每进程不同） |
| mach_header | `artifacts/xhs954_machheader_64.bin` 64 B：magic `0xfeedfacf`、ncmds **154**、sizeofcmds `0x4308`（与静态 LC 计数一致 → 运行态即本安装件） |
| 静态反汇编 | `headers/crypt_page_disasm.txt`（1681 行）：capstone 线性扫 **1024 条 / 4096 B，coverage 1.0000，invalid 0 字节**；页内 **16 个函数起点全部可解**；4 个 ObjC IMP 全部可解（`AppDelegate -init` 首条 `sub sp,sp,#0x30`） |

- 结论（A）：`cryptid=1/cryptsize=0x1000` 是 **FairPlay 运行时解密** 的标记页，`fairplayd` 在进程内已解密；**静态分析不再存在“不可反汇编的 4KB”缺口**。动态侧要读该页时按 `slide + 0x100038000` 取，且必须先确认本次进程 `__TEXT` 基址。
- 该页在磁盘工件上仍是密文，因此**任何后续静态 dump/对拍都要用“磁盘二进制 + 本页明文”两段拼接**（或用动态 dump 的整段内存）。


### 1.3 Entitlements（A，全文 `headers/code_signature_info.txt`，`rcodesign print-signature-info`）

- 签名身份：`identifier=com.xingin.discover`，`team=6E5E8VY4L7`，platform App Store；superblob 6 blobs（CodeDirectory、RequirementSet、Entitlements 3115B、DER Entitlements 1892B、Alternate CD #0、CMS）；`code_digests_count=94561`。
- entitlements 键 **21 个**（`headers/classname_stats.txt` 末尾有全表）：关键值——
  - `application-identifier = 6E5E8VY4L7.com.xingin.discover`
  - `keychain-access-groups = [6E5E8VY4L7.app.share]`（**动态读 Keychain 时 access group 用这个**）
  - `com.apple.security.application-groups = [group.com.xingin.discover]`
  - `aps-environment = production`（APNs token，勿与签名 token 混淆）
  - `com.apple.developer.applesignin = [Default]`（Sign in with Apple 能力在用）
  - `com.apple.developer.in-app-payments = [merchant.com.xingin.discover, merchant.com.xingin.discover.pay]`
  - `com.apple.developer.associated-domains`：真实域 `applinks:www.xiaohongshu.com / oia.xiaohongshu.com / xhslink.com / oia.rednote.com / www.rednote.com / shortlink.rnote.com` + **数十个随机字符串域名**（混淆/反爬域名，例 `www.qbhqxdowvr.com`、`www.lhwoqzzrh.com` …；完整列表在 `code_signature_info.txt`）
  - `com.apple.developer.associated-appclip-app-identifiers = [6E5E8VY4L7.com.xingin.discover.Clip]`；`com.apple.developer.networking.multicast / wifi-info / wireless-insights.service-predictions`、`nfc.readersession.formats`、`siri`、`healthkit`、`usernotifications.communication/time-sensitive`、`declared-age-range`、`kernel.extended-virtual-addressing`、`pass-type-identifiers`。

### 1.4 Bundle 组成（A）

- `Frameworks/` **9 个**：`AppsFlyerLib`、`KasaSDK`、`TencentCloudHuiyanSDKFace`（腾讯云慧眼人脸）、`TencentRTCSDK`、`TXFFmpeg`、`TXSoundTouch`、`XYMediaFfmpeg`、`XYTXLivePusherFramework`、`XYUniCore`。
- `PlugIns/` **5 个 appex**：`BroadcastUploadExtension`、`NotificationServiceExtension`、`ShareExtension`、`Siri`、`WidgetExtension`（9.45.2 有 6 个，见 §8）。
- Bundle 根无独立 `.dylib`；bundle 内另有 `XYTeenagerModeKit.bundle` 等资源 bundle。
- **重要（A+B）**：主二进制的 132 条 dylib 依赖**全部**是 `/usr/lib/*` 与 `/System/Library/Frameworks/*`，**9 个自带 framework 不在 LC_LOAD_DYLIB 里**；主二进制 import 了 `_dlopen`/`_dlsym` 且 rpath 含 `@executable_path/Frameworks` → **这 9 个 framework 走运行时 dlopen 加载**（B；动态侧 hook `dlopen` 可确认实际加载项与时机）。

---

## 2. 结构总览

### 2.1 段表（A，完整见 `headers/sections.txt`）

| 段 | vmaddr | vmsize | fileoff | filesize |
|---|---|---|---|---|
| `__PAGEZERO` | 0x0 | 0x100000000 | 0 | 0 |
| `__TEXT` | 0x100000000 | 0x112d0000 | 0 | 0x112d0000 |
| `__DATA_CONST` | 0x1112d0000 | 0x00c68000 | 0x0112d0000 | 0x00c68000 |
| `__DATA` | 0x111f38000 | 0x03634000 | 0x011f38000 | 0x02eb8000 |
| `__RODATA` | 0x11556c000 | 0x01fbc000 | 0x014df0000 | 0x01fbc000 |
| `__LLVM_COV` | 0x117528000 | 0x4000 | 0x016dac000 | 0x4000 |
| `__LINKEDIT` | 0x11752c000 | 0x00d18000 | 0x016db0000 | 0x00d172c0 |

地址换算（A，动态侧必用）：
- **运行时地址 = va + slide**，`slide = 运行进程 __TEXT 实际基址 − 0x100000000`（`__TEXT` 文件 off 0 对 va `0x100000000`）。
- `__TEXT` / `__DATA_CONST` / `__DATA` 的 **file_off = va − 0x100000000**（三段的 `vmaddr−base` 恰等于 `fileoff`）。
- `__RODATA`（cstring/classname/methname/methtype）**file_off = 0x14df0000 + (va − 0x11556c000)**。
- code signature：dataoff `387319392`、datasize `9858144`；`__LINKEDIT` 尾部。

### 2.2 ObjC 元数据（A，`headers/objc_summary.txt` / `objc_class_index.tsv` / `objc_methods.tsv`）

- `__objc_classlist` 38,764 个类，**全部解析成功**（unresolved_slots=0，bad=0）：`classes_dumped=38764`。
- 方法总数 **564,968**（实例 + 类方法，含 metaclass）；`__objc_catlist+catlist2` **1,009 个 category**；`__objc_protolist` **4,890 个 protocol**。
- `__objc_classname` **47,675** 个唯一类名（含 Swift mangled）；`__objc_methname` **434,801** 个唯一 selector 名（12,025,169 B）；`__objc_methtype` 24,793。
- chained fixups：**5,269,780** 个槽，bind imports 8,223（`DYLD_CHAINED_PTR_64_OFFSET`，ptr_format=6；image_base=0x100000000）。
- 关键 section：`__objc_data`（class_t 实体）0x113603650；`__objc_const` 0x111f38000（21.8MB，method/protocol/ivar 的 ro 数据）；`__objc_stubs` 6,075,488 B（Swift→ObjC thunk 区）。
- **表格式锚点主表**：`headers/objc_methods.tsv`（`class / vis / selector / types / imp_va / imp_file_off / class_va`）——任何 selector 的 IMP 运行时地址与文件偏移一查即得；`headers/objc_class_index.tsv` 给每个类的 `class_va / class_file_off / superclass / 方法数 / ivar 数 / protocol 数`。

### 2.3 Swift 元数据（A 尺寸；B 统计）

- Swift 相关 section：`__swift5_typeref` 1,604,218 B、`__swift5_reflstr` 2,992,104 B、`__constg_swiftt` 3,521,784 B、`__swift5_fieldmd` 2,677,420 B、`__swift5_proto` 162,012 B、`__swift5_types` **154,428 B**（≈38,607 个相对偏移 entry）、`__swift5_capture` 1,463,756 B、`__swift5_proto(s)`、`__swift_as_entry/ret/cont`、`__swift_hooks`/`__swift51_hooks`/`__swift56_hooks`/`__s_async_hook`（`__DATA`）。
- 类名构成（A，`headers/classname_stats.txt`）：Swift mangled **22,973**、ObjC `XY*` 前缀 **16,498**、其它 ObjC **8,204**。
- Swift 模块 top（A→B，按 `_TtC<len>Module` 名统计）：`XYPostKit` 2,525、`XYMessageUIKit` 1,671、`XYLiveKit` 1,252、`XYSearchKit` 1,050、`XYOldNoteModule` 827、`XYNoteBasic` 722、`XYNoteModule` 643、`XYSettlement` 548、`XYDots` 455、`XYGoodsDetail` 382、`XYAdsBusiness` 362、**`XYAuthFlowKit` 314**（登录/注册核心）、`XYPHProfile` 271、`XYBCIM` 253、`XYModuleInterface` 188、`XYUserGrowth` 178 …
- 未做：Swift 类型完整 demangle / metadata 图（见 §9 未解）。

### 2.4 依赖与动态加载（A）

- LC 直方图：`SEGMENT_64=7`、`DYLD_CHAINED_FIXUPS`、`DYLD_EXPORTS_TRIE`、`SYMTAB`/`DYSYMTAB`、`LOAD_DYLINKER`、`UUID`、`BUILD_VERSION`、`SOURCE_VERSION`、`MAIN`、`ENCRYPTION_INFO_64`、`LOAD_WEAK_DYLIB=45`、`LOAD_DYLIB=87`、`RPATH=2`、`FUNCTION_STARTS`、`DATA_IN_CODE`、`CODE_SIGNATURE`。
- 132 条 dylib；rpaths：`/usr/lib/swift`、`@executable_path/Frameworks`；import 符号 8,263；导出符号 **只有 1 个** `___cxa_throw`（`DYLD_EXPORTS_TRIE`，即主二进制几乎不对外导出，动态侧只能靠 ObjC runtime / 符号表地址）。
- 值得注意的系统框架依赖：`DeviceCheck`、`CryptoKit`、`LocalAuthentication`、`Network`/`NetworkExtension`、`CFNetwork`、`Security`、`AdSupport`+`AppTrackingTransparency`、`JavaScriptCore`、`WebKit`、`CoreNFC`、`AdServices`、`AuthenticationServices`、`MetricsKit`、`DeclaredAgeRange`、`WirelessInsights`、`ActivityKit`。
- Security.framework imports：`_SecItemAdd/_SecItemCopyMatching/_SecItemDelete/_SecItemUpdate`（Keychain）、`_SecTrustCreateWithCertificates/_SecTrustEvaluate/_SecTrustEvaluateWithError/_SecTrustSetAnchorCertificates/_SecTrustGetCertificateAtIndex/_SecTrustCopyPublicKey/_SecTrustSetPolicies/_SecTrustSetSignedCertificateTimestamps`（证书校验/固定候选）、`_SecRandomCopyBytes`。
- 自定义段（`__DATA`，含义未解，列观察点）：`XYStorage` 0x114deb9b0(360B)、`luke_export_cls` 0x114debb18(640B)、`xyc_export_class` 0x114debd98(224B)、`XYDyInjectable` 0x114debe78(8B)。→ 疑似自有“可注入/导出类”注册表（C，动态侧可探）。

---

## 3. 注册 / 风控 / 签名入口地图

> 完整锚点表（含 class_va / imp_va / 文件偏移 / 置信度 / hook 禁忌）在 **`docs/ANCHORS_FOR_DYNAMIC.md`**。本节给“地图”，便于快速判断该找谁。

### 3.1 签名 / 授权头（shield·XYSS 族，A）

| 角色 | 类 / class_va | 关键 IMP |
|---|---|---|
| 授权头生成入口（**首选**） | `XYSSHandle` `0x1140eec68` | `+reqAuthorityWithHeaders:request:bodyData:` **0x10006eacc**（file 0x6eacc）；`+setup:build:key:` 0x10006eaa8；`+setSsk:`/`+setSsk:completion:`；`+currentToken`/`+setToken:` |
| 实例级同一入口 | `XYSSHandleWrapper` `0x1140eee48` | `-reqAuthorityWithHeaders:request:bodyData:` **0x1000d03d0**；`-setup:build:key:` 0x10006ee88；其余 `0x10d79c7xx` 多为转发桩 |
| 账号 SSK 注册握手 | `XYSSAccountSskClient` `0x1140eed08` | `+createRequestWithError:` 0x101b2221c；`+acceptResponseAndStoreWithClientPublicKeyBase64:encryptedSskBase64:completion:` 0x101b22598；`+xy_…requireSid:completion:`；`+hasStoredSsk` |
| 密钥交换/解密 | `XYSSX25519KeyExchange` `0x1140eeda8` | `+generateKeyPairWithError:`、`+sharedSecretWithServer:error:`、`+decryptSskWithPrivateKey:encryptedSsk:error:` |
| 密钥对/存储对 | `XYSSX25519KeyPair` `0x1140eed30`、`XYSSSidSskPair` `0x1140eec90` | `-privateKey/-publicKey`；`-sid/-ssk` |
| Keychain 标识 | 字符串 `com.xingin.shield.account-ssk` @0x1593079e 附近 | 同段还有 `Legacy SSK is not valid UTF-8`、`generate client key pair failed` |

推断（B）：`x-mini-sig` 等签名头由 `XYSSHandle.reqAuthorityWithHeaders:request:bodyData:` 产出（输入 headers+request+bodyData，输出“授权”结构），SSK 由 `XYSSAccountSskClient`/X25519 走服务端握手落 Keychain。**具体算法实现未在静态定位到单一 IMP**（见 §9 未解 6）。

### 3.2 设备挑战 / 平台证明（TITiny + App Attest，A）

- `TITiny` `0x113680da0`：`+signWithMethod:url:payload:` **0x103591bc0**（file 0x3591bc0）、`+securityEncrypt:` **0x103591eb8**、`+TinyDeviceChallenge:WithMsg:WithSouce:WithSync:` **0x103591f78**、`+sendChallenge:`、`+getGid`、`+getSupportedBioType`/`+bioVerify:title:success:`、`+reportProfileForOverseaSwitch`、`+startPollingTask`。
- 同族检测类字符串：`TIDylibCheck`、`TIDeviceMonitor`、`TISafeTaskManager`（`-attestRunning` 0x10358d218）、`TICacheManager`、`TinyIDInfo`。
- App Attest 证据（A）：imports `_OBJC_CLASS_$_DCAppAttestService` / `_OBJC_CLASS_$_DCDevice`；字符串 `DCAppAttestService`、`tiny_app_attest_key_id`、`tiny_public_key_JF`、`Attest407`、`verifyReques…`、`com.tiny.task.orchestrator`、`com.sdk.jftd.cache.queue/value`。→ key id 存 Keychain（键 `tiny_app_attest_key_id`）。
- 相关：`AuthFlowApiManager` `0x11374d7c8` `+passkeyRegisterFinishWithAttestationJson:entrance:` **0x1009505e4**（Passkey 注册带 attestation）；`XYDeviceTokenRetryManager -deviceToken` 0x10a3e09ac 是 **APNs token**，勿当签名 token。

### 3.3 会话 / 登录 / 注册链路（A）

- `XYSessionManager` `0x1140f4278`（≈200 方法）：`-registerWithQuery:completion:` 0x10d7e0394、`-new_registerWithQuery:completion:` 0x10d7e906c、`-loginWithQuery:completion:` 0x10d7dc734、`-new_loginWithQuery:completion:` 0x10d7e9a18、`-new_loginSuccessWithIsRegister:query:userDict:completion:` 0x10d7eaf80、`-authority` 0x100259e38、`-fetchAuthoritySource:complete:` 0x1002499cc、`-fetchUserRiskStatusWithCompletion:` 0x10d7e1abc、`-currentUserSessionId` 0x1000104d0、`-removeKeychain` 0x10d7e8734、`-logOutCurrentUser:completion:` 0x10d7dbeac；`-user` 0x100038d48 / `-exp_user:` 0x100038e8c（在加密页内）。
- 登录 UI/路由（Swift `XYAuthFlowKit`）：`AuthModule` `0x113762890`（411 方法）、`AuthFlowApiManager` `0x11374d7c8`（46 类方法）、`AuthFlowServiceImp` `0x11374f3a8`、`AuthFlowServiceEntrance` `0x11374f498`、`AuthFlowLoginRouter` `0x11478e9b0`、`XYACPhoneLoginRouter` `0x11478ee30`、`XYAuthNewPhoneSignInViewController` `0x113755748`、`XYAuthNewDeviceLoginLongLinkManager` `0x1137639b8`、`XYNewDeviceLoginVerifyModel` `0x113763cd0`；Guest 登录 `AuthGuestLoginManager` `0x113750d10`；Passkey `PasskeyBindPromptRouter` `0x11478f998`/`PasskeyCredentialListRouter` `0x11478fa28`/`PasskeyAvailability` `0x11376a7d0`。
- Keychain 相关类：`QCloudUICKeyChainStore` 0x113658068、`XYKeychainItem` 0x113961740、`AliSecXSSKeychainQuery` 0x11360d148、`UTDIDKeychainItemWrapper` 0x11360d490、`_XYDeviceKeychainService` 0x113832040、`KeychainStore` 0x113680f08、`EAccountKeyChainStoreManager` 0x11361c580、`EAccountCYJKeychain` 0x11361c760、`XYACSecureUtils` 0x1140f3170。

### 3.4 网络层 / 抓包点（A）

- `CronetNetworkDelegator` `0x11361b218`：`+sharedInstance` 0x10130d124；`-urlRequest:url:method:startWithInfo:useQueue:` **0x10130d21c**；`…headerWithInfo:…` 0x10130d550；`…hasStarted:endWithInfo:…` 0x10130dad8；`…cancelWithInfo:…` 0x10130d814；`-clientIPChanged:traceId:useQueue:`；`-collectedMetrics:traceId:useQueue:`。
- `XYCronet` `0x11361ae08`（≈110 类方法）：`+start`、`+setUserAgent:partial:`、`+setExternalNetworkDelegate:`、`+addPublicKeyPinsForHost:pinHashes:includeSubdomains:expirationDate:error:`（pinning 配置）、`+setSslKeyLogFileName:`（SSLKEYLOG 可能性）、`+setQuicConf:`、`+turnQuicEnabled:`、`+installIntoSessionConfiguration:`。
- BoringSSL 内置在 Cronet 中（202 处 `boringssl` 字符串，含 `crypto/asn1`、`crypto/fipsmodule`、SHA-256 KAT、`UseBoringSSLForRandBytes`）；多路径：Cronet/QUIC、CFNetwork、`Network.framework`。
- 头名线索（A，字符串表）：`x-mini-sig`、`x-mini-mua`、`x-mini-gid`、`x-legacy-fid`、`x-xray-traceid`、`x-b3-traceid`、`x-net-core`（@0x15bbf9f4 一带 header 白名单表）；`x-xhs-http-first-data`、`x-xhs-request-id`、`x-xhs-server-ip`、`x-xhs-cache`、`x-xhs-client-ip`（@0x15718210 一带）。`x-mini-*` 字面只 3 处命中 → 实际发送路径需动态确认（C）。

### 3.5 设备信号 / 环境采集 / 风控（A）

- `XYDeviceSignalCollector` `0x113772c88`：`+collectInstantSignals` 0x10473b740、`+asyncCollectInstantSignalsWithCompletion:`、`+collectDelayedSignalsWithCarAudioEnabled:`；`XYDeviceSignalTracker` 0x113772d78、`XYAudioSignalCollector` 0x113771b68。
- `XYNetworkToolDeviceEnvInfo` `0x113c505b0`（25 属性：lat/long/country/province/city/isp/cpuAppUsage/cpuSystemUsage/memoryUsage/diskUsage/machineModel/clientIP）；`XYNetDiagnoNetworkEnvInfo` 0x11382f678；`XYCEnvInfoModule` 0x1137e6510。
- `XYAppNetworkIdentifier` `0x1136ad5e0`（`+halo/+top/+merchant`，`-initWithApp:project:` 0x100c1cf98）；`LBMonitorAction` 0x11363e5e0；`LBRiskDetect` 0x11363ca88（`+carryOnDeviceRiskDetectionWithTVUid:said:callback:`）。
- `XYTKIosFingerprintUpload` 0x113fcf478、`XYTKIosRootMonitor` 0x113fd0b98、`XYTKMobileShieldError` 0x113fd0648（GPBMessage，APM 上报，**不是盾本体**）。
- 上传安全 token：`XYUploadSafeTokenManager` 0x113c12ba8（`-fetchSafeTokenNewWithUploadInfo:isTestFile:completion:` 0x100499720、`+shared` 0x100457374）、`XYUploadSafeTokenService` 0x113c12dd0（`+fetchSafeTokenListWithDomain:bid:bizName:scene:fileCount:completion:` 0x1012210d0、`+tokenAPiWithDomain:bid:scene:` 0x1003d6a40）。
- 设备指纹字段名串（A）：`#advertisingIdentifier|UIDevice#identifierForVendor|#uname|#sysctl|#sysctlbyname|UIDevice#name|UIDevice#model`（@0x154c890c）、`identifierForVendor|UIDevice_idfv|UIDevice_name|ASIdentifierManager|advertisingIdentifier`（@0x15bc936b）、`get_idfv|foundation_version|get_app_identifier`（APLSDK，@0x154cc58a）；`+[MatrixDevice …]` 与 `_pe_hookRequestAOPWithAuthType:className:methodList:`（AOP/hook 检测，@0x166e7d0a）。
- 其它：`XYSecurityCaptchaPresenter` 0x1140ef118（验证码）、`XYDeviceIdentifierUtil +identifierTransform:` 0x1052997b0、`XYPR*` 隐私监控族、`XYDeviceMonitor` 族。

### 3.6 反调试 / 越狱 / 反 Frida 面（A 字符串，B 归属）

- `[JFTD]` 扫描器规则族（@0x15579137–0x155793df）：`rule_frida_gadget`（值 `FridaGadget,frida`）、`rule_substrate_string`（`MobileSubstrate,CydiaSubstrate`）、`rule_mshook_core`（`MSHookFunction,MSHookMessageEx`）、`rule_libhook…`、`/Library/MobileSubstrate/DynamicLibraries`、`whitelistrule`、`checkdylibWithrule`、`dump_all_dylib open succ`、`Method Crash`、`iPhone Distribution: |Apple Inc|/Developer/`。
- 越狱路径：`/Applications/Cydia.app`、`/private/var/lib/apt`、`/private/var/lib/cydia`、`/private/var/stash`、`/etc/apt`、`/private/jailbreak.txt`、`MobileSubstrate.dylib`。
- TITiny 自带：`TIDylibCheck`、`TIDeviceMonitor`、`TISafeTaskManager`、`TICacheManager`。
- 其它：`HookSysctl.mm`/`hitSysctlMacAddress`（PandoraExLog）、`wait-for-debugger`（V8 flag）、`_pe_hookRequestAOPWithAuthType:className:methodList:`。
- ⇒ hook 禁忌与规避顺序见 `ANCHORS_FOR_DYNAMIC.md` §反调试节（A 级结论：JFTD 会扫 dylib 名单与 MSHook 符号，注入名/时序需按该节处理）。

### 3.7 启动路由 / 登录态入口（A，4KB 解密页内 4 个 IMP 的注释反汇编）

数据源：`headers/crypt_page_calls.txt`（capstone 逐条注释；明文页 sha256 见 §1.2.1；**磁盘上这 4 个 IMP 所在字节仍是密文**，静态读文件要用「磁盘二进制 + 解密页」拼接，运行期直接读 `slide + va`）。

**`-[AppDelegate -init]` `0x10003891c`（A）**：`[super init]`（objc_super + `_objc_msgSendSuper2`）→ `[XYAppDelegateURLRouteHandler alloc]` + `-initWithContext:`（x2=self）→ 结果存入 AppDelegate ivar 偏移 **0x20**（`__objc_ivar` slot 0x1135d25b8）→ `_objc_release`。⇒ AppDelegate 只挂一个路由处理器，不直接发网络请求。

**`-[XYAppDelegateURLRouteHandler -initWithContext:]` `0x100038990`（A）**：weak 存 context（`_objc_storeWeak`）；`[XYLaunchManager launchExpUserDefault]`（可能是 NSUserDefaults 对象）→ `-integerForKey:'ios_url_dp_appear_opt'`（CFString @0x111c84520）；按值是否 ==1 选通知名（`'com.xiaohonghu.home.homeDidAppear.url.dp'` @0x111cc6f20 或 `'com.xiaohonghu.home.didFinishRendering'` @0x111cd2c40）；注册 **5 个 NSNotificationCenter 观察者**（A）：

| 通知名（CFString） | selector |
|---|---|
| `com.xiaohonghu.home.didFinishRendering` / `com.xiaohonghu.home.homeDidAppear.url.dp`（按 `ios_url_dp_appear_opt` 二选一） | `-startUrlRouterOnHomeDidFinishRendering` |
| `kAdsEngageRetDeeplinkReceive` | `-adsEngageRetDeeplinkReceive:` |
| `NotificationXYAuthOnboardingFlowComplete` | `-onboardingFlowComplete:` |
| `XYDeepLinkRouteHandleURL` | `-handleOutsideURL:` |
| `UIApplicationWillEnterForegroundNotification`（bind `_UIApplicationWillEnterForegroundNotification` 再解引用） | `-appWillEnterForegroundNotification:` |

**`-[XYSessionManager -user]` `0x100038d48`（A 定位 / B 语义）**：getter；先查嵌套类 `_TtC16XYSessionManager18GrowthInfoUploader`（`+ 某 class 方法`）与 `XYAPPLaunchSwitchHelper +shared` → `-cfg_boolForKey:defaultValue:` 读 **`ios_growth_info_call_api`**（CFString @0x111dd69e0，默认值 0）；用户缓存对象在 **ivar 偏移 0xe8**；命中缓存/刷新路径分 `pthread_rwlock_rdlock`（`self+8` 为锁）与 `objc_sync_enter` 两条分支，均调用同一 msgsend（stub 0x107ca3e38，selector 未静态还原）把结果回写 `_user` 并返回。⇒ **登录态判断的“读”入口**；growth 信息是否上报由 `ios_growth_info_call_api` 控制。

**`-[XYSessionManager -exp_user:]` `0x100038e8c`（A 定位 / B 语义）**：setter；参数 nil 时——
1. `-currentUserSessionId` 长度为 0 → `XYSessionManager -FetchingGuestAccount:`（传 `__NSConcreteGlobalBlock`）→ 即 **游客态**；
2. 否则 `+readUserFromFile`，结果必须 `isKindOfClass:XYAUUser`，否则置 nil；
参数非 nil 时——
3. `-isSessionValid` 为真 → 跳过；否则 `-canFetchUserMe:`（self, newUser）为真且 cfg **`ios_user_lock_fix`**（CFString @0x111dd69c0，默认 1）为真 → `dispatch_async(global_queue)` 一个栈 block，其 invoke 指向 `__text 0x10d7e704c`（后台刷新 user/me，自实现不在本页，需静态跟进或动态 hook）；
4. cfg 为假 → 走 `0x100038ffc` 分支（同页尾部，函数跨到下一页 0x100039000，静态只到本页；**未解**）。

⇒ 动态侧价值：`-user` / `-exp_user:` 一起覆盖「登录态读取 + 用户对象写入/后台刷新」，是注册/登录链（§3.3）与会话 token 时序的关键观测点；两者都受 `ios_*` 配置开关控制（`ios_growth_info_call_api`、`ios_user_lock_fix`），**抓包时若请求缺失先看这两个开关值**。

---

## 4. 网络端点（C，噪声已标注）

`headers/endpoints.txt`（1267 个唯一 URL）**噪声很大**：大量证书文本/HTML/压缩数据被误识别成 URL（`http://www.`、`schemas.xmlsoap.org`、`ocsp.godaddy.com`、`verisign.com`、`http://t.cn/…` 等）。按 host 聚合去噪后 **300 个 host**（`headers/endpoints_domains.txt`，top 400）：

| 计数 | host | 备注 |
|---|---|---|
| 241 | `fe-platform.xhscdn.com` | 资源/CDN（含 `fe-platform/…bin` 配置 blob，疑似远程配置） |
| 220 | `picasso-static.xiaohongshu.com` | 图片/静态资源 |
| 133 | `fe-video-qc.xhscdn.com` | 视频 CDN |
| 71 | `www.xiaohongshu.com` | Web/Universal Link |
| 21 | `fe-static.xhscdn.com` | 静态资源 |
| 19 | `mmapgwh.map.qq.com` | 腾讯地图 |
| 17 | `fe.xiaohongshu.com` | 前端资源 |
| 8 | `agree.xiaohongshu.com` | 协议/隐私 |
| 7 | `m.weibo.cn` | 第三方登录/分享 |
| 6 | `edith.xiaohongshu.com` | **API 边缘域（`/speedtest` 命中）** |
| 6 | `pages.xiaohongshu.com`/`qa.xiaohongshu.com` | 页面/QA |
| 5 | `vesta.xiaohongshu.com`/`vesta.rnote.com`/`vesta.devops.xiaohongshu.com` | 数据/监控上报 |
| 5 | `render.alipay.com`、`openmobile.qq.com` | 三方 SDK |
| 4 | `lbapi.hpplay.cn`、`sdkgw.map.qq.com`、`appcashier.test.95516.com`（银联测试收银台，**测试域名残留**） | 三方 SDK |

结论（C）：静态只能证明 **API 边缘域 = `edith.xiaohongshu.com`**（B，小红书 9.45 时代同一 API host，旧项目可复用结论），具体 path/query 必须动态抓包（`endpoints.txt` 不可直接当 API 清单用）。9 个自带 framework 的域名（AppsFlyer/Kasa/腾讯/慧眼等）未在本表统计内单独区分。

---

## 5. 加密原语现状（A imports）

- CommonCrypto 全族在：`_CCCrypt`、`_CCCryptorCreateWithMode/_CCCryptorUpdate/_CCCryptorFinal/_CCCryptorGetOutputLength/_CCCryptorRelease`、`_CCHmac`、`_CC_MD5{,_Init,_Update,_Final}`、`_CC_SHA1{…}`、`_CC_SHA224`、`_CC_SHA256{,_Init,_Update,_Final}`、`_CC_SHA384`、`_CC_SHA512`。
- CryptoKit imports **只有哈希**：`SHA256`/`SHA256Digest`/`HashFunction`/`Insecure.MD5`（`_$s9CryptoKit…` 15 条）——**没有** Curve25519/Ed25519/AES.GCM/HMAC/SymmetricKey 的 CryptoKit 符号（grep 0 命中）。
  ⇒ 推断（B）：`XYSSX25519*` 的 X25519 **没有走 CryptoKit 公开符号**，可能是自实现/白盒/走 boringssl，需动态确认（进 §9 未解 7）。
- 随机：`_SecRandomCopyBytes`（A）。
- 证书/固定：`SecTrust*` 全集在场（B：可用于自定义 pinning/证书校验，但 `+addPublicKeyPinsForHost:` 走 Cronet/boringssl 层，非 Security.framework）。
- `_CCHmac` 只有 1 个 import（A）——HMAC 使用面很窄，大部分签名可能自实现（C）。
- 旧项目可复用（方法级，**地址不可复用**）：`projects/xiaohongshu/scripts/xhs_sign.py`、`shield_crypto.py`、`s1_xvm_interp.py`、`ti_env.py`、`mua_crypto.py`、`app_attest.py`。

---

## 6. 与 9.45.2 的差异线索

对照基线：`projects/xiaohongshu/`（9.45.2 / build 9452801）的 `ipa/discover_app_9452.tar` + `discover.9452.proper.bin`（A 级对照，仅比结论，**不带地址**）。

### 6.1 Info.plist（A，`headers/info_plist_diff_945_vs_954.txt`）

- 顶层 key 74→74：**新增 `UIApplicationSceneManifest`**（`UISceneDelegateClassName = SceneDelegate`，`UIApplicationSupportsMultipleScenes=false`）；**删除 `UIDesignRequiresCompatibility`**。
- 变化 5 项：`CFBundleURLTypes`（URL types 10→9）、`LSApplicationQueriesSchemes`（68→67；可见 `zhihu` 新增、`tencent1108199480` 移除，逐项 diff 未做完）、`DTAppStoreToolsBuild` 17F106→27B52、`DTPlatformBuild`/`DTSDKBuild` 23A339→24A94232。
- 版本元数据：SDK `iphoneos26.0`(Xcode 2600) → `iphoneos27.1`(Xcode 2710)；两者 `MinimumOSVersion=15.0` 不变。
- ATS：**新旧都是 `NSAllowsArbitraryLoads=true`** + 同一批 `NSExceptionDomains`（fbcdn/taobao/akamaihd/alipay/weibo/qq 等，含 TLS1.0/1.1 例外）→ 无退化也无收紧（A）。

### 6.2 Bundle 组成（A）

- Frameworks **6→9**：新增 **`TencentCloudHuiyanSDKFace.framework`（腾讯云慧眼人脸核身）**、**`XYMediaFfmpeg.framework`**、**`XYUniCore.framework`**；原有 AppsFlyerLib/KasaSDK/TencentRTCSDK/TXFFmpeg/TXSoundTouch/XYTXLivePusherFramework 保留。
- PlugIns **6→5**：删除 **`TodayExtension.appex`**（今日小组件旧形态），其余 5 个保留。
- 主二进制大小：9.45.2 proper 391,110,432 B → 9.54 **397,177,536 B**（+6.07MB）；8xx dylib 统计/段布局以本文件 §2.1 为准。

### 6.3 类级差异（未解，见 §9-2）

- 旧 `discover.9452.proper.bin` / `discover.decrypted` 的 `__objc_classname` 段直接按 lief section 抽取得到的是**二进制乱码**（与 9.54 名集合 common=0），说明旧工件是“特定 dump 形态/段偏移不可按 Mach-O 段落盘”，**不能**用本项目的 extract 脚本对旧二进制做类名 diff。
- 旧项目唯一可用的运行期名单 `artifacts/got_names.json`（2026-08-27，9.44 era）只含 613 个 `_OBJC_CLASS_$_` bind 名（non-authoritative 子集），不足以做类级差分。
- 可在旧项目 IDB（`discover.9452.proper.bin.i64`, 6.4GB）就绪时补做（IDA 目前不可用）。

### 6.4 旧项目已知结论（复用为线索，不作为 9.54 证据）

- 9.38 为 frida 砸壳 thin arm64（cryptid=0）；9.44.1 安装件 376.6MB 曾见 **cryptid=1 单页 4KB 加密**；9.45.2 proper.bin cryptid=0（`projects/xiaohongshu/docs/AUDIT_20261021.md:98-100`）。
- 旧项目已验证的链路结论（注册/激活/authority/SSK/DeviceCheck/App Attest 等）见 `projects/xiaohongshu/docs/` 下 `DEVICE_ENROLLMENT_AUDIT_20260919.md`、`REGISTER_WHITEBOX_20260903.md`、`LINEAGE_CLOSURE_20260923.md` 等——**方法可复用，9.54 地址必须按本文件/ANCHORS 重新核对**。

---

## 7. 动态侧交接（摘要）

- 锚点表、基址换算、4KB 页（已解，§1.2.1）、注册链候选、签名生产者候选、抓包 hook 点、hook 禁忌 → **`docs/ANCHORS_FOR_DYNAMIC.md`**。
- **Cronet C++ 明文回调候选**（NetLog / NSURLProtocol handler / keylog，含文件偏移→va）→ **`docs/CRONET_HOOK_CANDIDATES_9_54.md`**（9.54 业务请求不走 ObjC `CronetNetworkDelegator` 时的主要替代观察面）。
- **启动链/注册链端点 → 类/函数映射**（as.rnote.com 三端点、system_service 各路端点、依赖字段表）→ **`docs/ENDPOINT_MAP_9_54.md`**（A/B/C 三级置信度，含 CFString 常量表与 xref 地址）。
- 静态可保证的前提：设备为 palera1n rootless（`/var/jb`），App 进程内 `__TEXT` 基址 + `slide` 即可换算全部 A 级锚点；9 个 framework 需 hook `dlopen` 确认加载时机；Keychain 读用 `6E5E8VY4L7.app.share` access group。

---

## 8. 未解 / 缺口清单

| # | 缺口 | 现状 | 补法 |
|---|---|---|---|
| 1 | **4KB 加密页（va 0x100038000）明文内容** | **已解（A）**：动态侧 dump 到 `artifacts/xhs954_decrypted_page_0x38000.bin`（sha256 c850ab95…cd3c），静态已反汇编 1024 条/覆盖率 1.0（`headers/crypt_page_disasm.txt`） | 剩余：页内 4 个 IMP 的语义（AppDelegate/RouteHandler 初始化、XYSessionManager getter）按需再读 |
| 2 | **9.45.2→9.54 类级 diff** | 旧二进制 classname 段抽取为乱码，common=0；got_names.json 仅 613 项 | 旧 IDB（IDA 离线时）或对旧安装件重新砸壳后按 chained fixups 解析 |
| 3 | Swift 类型级还原 / demangle | 只做模块级统计（22,973 Swift 类名字符串、XYAuthFlowKit 314 等） | 解析 `__swift5_types`(38,607 entry)+`__swift5_fieldmd`/`typeref`，或 `swift-demangle` |
| 4 | x-mini-sig 具体算法主体 | 只定位到生产者候选 `XYSSHandle.reqAuthority…`/`TITiny.signWithMethod…`；无单一“算法 IMP” | 动态 hook 上面两个 IMP + 对拍旧项目 `xhs_sign.py`/`shield_crypto.py` 结论 |
| 4b | **as.rnote.com 三端点（cfg/register/profile）的请求体字节与 `d` blob** | 静态已定位：TITiny/JFTD 静态库 C/C++ 区（`0x103595b70`–`0x1035d7e34`）+ CFString 表（`https://as.` @`0x111b94250`、path 槽 `0x111b944f0`/`0x111b94570`/`0x111b94590`），**无 ObjC 类可直接归属**（B） | 动态侧 Cronet 明文层已抓到（A 级现场）；如需算法，hook TITiny `+signWithMethod:url:payload:` 与白盒加密函数 |
| 4c | `k`/`p`/`s`/`u`/`v` 五字段语义 | 仅知同簇有 `%016u` 等格式串（C） | 对同一设备多次抓包单变量对比 / hook TITiny 入参 |
| 4d | authority / refresh_session / cold_start_config / flag_exp / migration_config / celestial 拼接点 | 字符串存在但 0 直接 xref（C，见 ENDPOINT_MAP §3） | 扩展 host+path 分段拼接搜索，或依赖动态抓包作为 A 级现场 |
| 5 | `XYSSX25519` 后端 | CryptoKit 无 Curve25519 符号；CommonCrypto 无 X25519 | 动态 hook `XYSSX25519KeyExchange` 4 个类方法 |
| 6 | 真实 API path/query 清单 | `endpoints.txt` 噪声大，只能确认 `edith.xiaohongshu.com` | 动态抓包（Cronet/boringssl 层） |
| 7 | 9 个自带 framework 内部 | 仅清单/大小；主二进制不链接，运行时 dlopen | hook `dlopen` 抓加载路径/时机；单独分析 framework 二进制 |
| 8 | `luke_export_cls`/`xyc_export_class`/`XYStorage`/`XYDyInjectable` 自定义段 | 只有地址/大小（A），语义未知（C） | 静态解引用这 4 个段的指针数组 + 动态确认 |
| 9 | App Attest 服务端是否强制 | 客户端证据足（A），服务端策略未知 | 动态/协议侧验证 |
| 10 | JFTD 扫描触发阈值/上报字段 | 规则字符串全在（A），判定逻辑细节未反编译 | 反汇编字符串引用函数（需 IDA 或 capstone 交叉引用） |
| 11 | 旧项目 9.45 算法地址到 9.54 的映射 | 未做（禁止复用地址） | 按类名/selector 在新 tsv 里重定位（大部分已在 §3 完成到“方法级”） |

---

## 9. 工件与复现

### 9.1 本任务产物（`headers/`）

| 文件 | 大小 | 内容 |
|---|---|---|
| `sections.txt` | 92 行 | 段/节全表 + 加密页归属 |
| `macho_loadcmds.txt` | 8,406 行 | LC 直方图、132 dylib、2 rpath、8,263 imports |
| `crypt_page_0x38000.txt` | — | 加密页熵/printable/capstone 反汇编结果 |
| `crypt_page_owner.txt` | — | 页前后函数起点 + 页内 4 个 ObjC IMP |
| `code_signature_info.txt` | 332 行 | rcodesign：CodeDirectory/DER entitlements 全文 + entitlements_plist |
| `entitlements_main.txt` | 504 B | entitlements 摘要 |
| `info_plist_summary.txt` | 51 行 | 74 顶层 key（ATS/URLTypes/UsageDescription 等） |
| `objc_summary.txt` | — | 解析计数（38,764 类 / 564,968 方法 / 1,009 cat / 4,890 proto / 5,269,780 fixups） |
| `objc_class_index.tsv` | 38,765 行 | 每类 class_va/file_off/superclass/方法数 |
| `objc_methods.tsv` | 56 MB | 全方法：class/selector/types/**imp_va/imp_file_off**/class_va |
| `objc_classes_full.txt` | 52 MB | 类/方法/ivar/protocol 人类可读全量 |
| `objc_categories.txt` | 1.09 MB | 1,009 categories |
| `objc_protocols.txt` | 294 KB | 4,890 protocols |
| `objc_classnames.txt` | 2.2 MB / 47,675 | `__objc_classname`（`0xoff name` 格式） |
| `objc_selectors.txt` | 11.2 MB / 434,801 | `__objc_methname` |
| `objc_methtypes.txt` | 24,793 | `__objc_methtype` |
| `swift_reflstr.txt` | 159,213 | `__swift5_reflstr` |
| `strings_anchor_hits.txt` | 255 行 | 安全/风控/SDK 指纹关键词命中（含 vaddr） |
| `endpoints.txt` / `endpoints_domains.txt` | 1,268 / 401 行 | 原始 URL / 去噪 host 聚合 |
| `anchor_candidates.txt` | 845 行 | 8 组主题候选类（签名/盾/网络/注册/设备/平台证明/反调试/加密） |
| `classname_stats.txt` | — | 类名构成、Swift 模块统计、entitlements 键表 |
| `info_plist_diff_945_vs_954.txt` | 24 行 | Info.plist 差异 |
| `classdiff_945_vs_954.txt` / `classdiff_oldruntime_vs_954.txt` | — | 失败/弱 diff 记录（见 §8-2） |
| `objc_classnames_945.txt` / `_945b.txt` | 19,654 / 19,582 | 旧二进制乱码抽取留证 |
| `crypt_page_disasm.txt` | 73,759 B / 1,701 行 | 运行态解密页反汇编（4 IMP + 16 starts 首 24 条） |
| `crypt_page_calls.txt` | 20,039 B / 334 行 | 4 个 IMP 的逐条注释反汇编（selector/CFString/import/ivar 全解） |
| `endpoint_clusters.txt` | — | 端点/密钥字符串簇（TITiny CFString 区、rnote host、system_service 全簇） |
| `endpoint_probe.txt` / `endpoint_probe_summary.txt` | 102 KB / 24 KB | 324 字面量 + 邻接 adrp xref（65 目标 / 123 xref） |
| `endpoint_xref2.txt` | 55 KB | 字符串→fixup 指针槽→xref（202 串 / 37 槽 / 45 目标 / 80 xref） |
| `endpoint_xref3.txt` | 26 KB | 宽窗口（adrp..+6）xref（105 目标 / 19 命中 / 35 xref） |
| `slot_xref.txt` | — | CFString 表 `0x111b94000–0x111b95000` 全槽 xref（132 命中 / 236 xref） |

### 9.2 脚本（`scripts/static_entry/`）

`probe_macho.py`（lief 结构总览 JSON）、`dump_sections.py`（段表+LC+字符串表）、`crypt_page.py`（加密页熵/反汇编）、`crypt_page_owner.py`（函数起点归属）、`objc_dump.py`（**自写 chained fixups → ObjC 全量还原，9.9s**）、`recon_scan.py`（Info.plist/关键词/URL/候选分组）、`endpoint_domains.py`（host 聚合 + crypto imports）、`stats.py`（类名构成统计）、`classdiff.py`/`classdiff2.py`（类名 diff 尝试）、`plist_diff.py`（Info.plist 差异）。

2026-11-07 追加（4KB 页 / 端点地图）：
`macholib954.py`（公共库：LC/段/节、va2off、chained fixups 解码、ObjC 索引、lief function_starts）、
`annotate_crypt_funcs.py`（4 个 IMP 的注释反汇编 → `crypt_page_calls.txt`）、
`disasm_crypt_page.py`（解密页全量反汇编 → `crypt_page_disasm.txt`）、
`cluster_dump.py`（端点/密钥字符串簇 → `endpoint_clusters.txt`）、
`endpoint_probe.py`（一轮 xref）、`endpoint_xref2.py`（fixup 指针槽反查）、
`endpoint_xref3.py`（宽窗口 adrp..+6）、`slot_xref.py`（CFString 表区间反查）、
`cronet_scan.py`/`cronet_xref_scan.py`/`cronet_xref_funcstarts.py`（Cronet 字符串/xref/函数起点）。

### 9.3 复现命令（宿主，PowerShell）

```powershell
# 结构 + 字符串表
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\dump_sections.py
# ObjC 全量（约 10s，产出 56MB tsv + 52MB 文本）
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\objc_dump.py
# 安全关键词/URL/候选
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\recon_scan.py
# 去噪 host 聚合
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\endpoint_domains.py
# 签名/entitlements
.\tools\rcodesign.exe print-signature-info ".\projects\xiaohongshu_9_54\ipa\discover.app\discover" > .\projects\xiaohongshu_9_54\headers\code_signature_info.txt
# 4KB 明文页（需先由动态侧 dump 到 artifacts/xhs954_decrypted_page_0x38000.bin）
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\disasm_crypt_page.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\annotate_crypt_funcs.py
# 端点静态地图（四轮 xref）
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\cluster_dump.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\endpoint_probe.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\endpoint_xref2.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\endpoint_xref3.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\slot_xref.py
# Cronet C++ 面（字符串/xref/函数起点）
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\cronet_scan.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\cronet_xref_scan.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\cronet_xref_funcstarts.py
```

### 9.4 环境教训（避免重复踩坑）

- `.venv\Scripts\python.exe` **不能**加 `-I -S`（会屏蔽 site-packages，`import lief` 失败）。
- PowerShell 5.1 的 `Get-Content -Raw` 按 ANSI 读取会破坏 UTF-8 源文件；**不要**用 PS 管道做编码往返，用 write/edit 工具改文件。
- `lief 0.17.6`：`b.is_arm64`/`b.has_symbols` 不存在；`b.objc_metadata` 在本构建抛 “ObjC metadata are not available for this build” → 自写解析；`b.function_starts.functions` 元素是 **int** 且地址是**相对 __TEXT 基址的偏移**（比较绝对 va 需 +0x100000000）。
- mmap 必须保留文件对象引用（`_fh=open(...); mm=mmap.mmap(_fh.fileno(),...)`），否则 `OSError: [Errno 9] Bad file descriptor`。
- `rcodesign` 无 `-d --entitlements :-` 旧语法；用 `print-signature-info`。
- chained fixups 的 import 名解码：`DYLD_CHAINED_IMPORT`(fmt=1) 的 u32 是 `lib:8 | weak:1 | name_offset:23`，**不是** import 序号；`symbols_format==0` 时符号池是 NUL 结尾字符串（不是 zb32 长度前缀）。解析错会得到 `'\x08\x08…'` 之类乱码（`macholib954.py` 已修）。
- xref 扫描目标必须用**绝对 va**（用 voff 比较永 0 命中）；numpy uint64 掩码写 `~0xFFF` 会 `OverflowError`，用 `np.uint64(0xFFFFFFFFFFFFF000)`。
- TITiny/JFTD 的端点/密钥是 **CFString 常量结构**（`___CFConstantStringClassReference`+flags+str+len，每项 0x20），不是裸 cstring；按裸 cstring 找 xref 会全 0，需先经 chained-fixup 反查 CFString 槽再扫（`slot_xref.py`）。
- capstone 必须 `md.detail=True` 才能读 operands；`ldr` 的 `ops[1]` 是 MEM；__TEXT 内有大量 `b #__stubs` veneer，需 follow 后再解导入符号。

---

## 10. 收尾增补（A/B/C，2026-11-07 晚）

### 10.1 新增文档

| 文档 | 内容 |
|---|---|
| [TITINY_FLOW_9_54.md](TITINY_FLOW_9_54.md) | **as.rnote.com/TITiny 注册链控制流**：dispatcher `0x10359e310`（8 调用点/参数表/method 枚举）、4 业务函数（register/cfg/profile/prb）控制流、body 字段（`ext/sdk_version/ios/os/did/kernel_os_version/channel/magic`；`magic=_arc4random_buf`）、`verifyRequestHeader` 读取、响应状态机 `0x10359e820`（200→JSON→402/405/406/407→`triggerChallenge:source:isSync:groupKey:handler:`→Assertion/Attest/GID/Profile→dvf/vas|vat）、SSK keychain 点（`xy_sc_sh_sid_ssk_v3` @`0x101b1c310`/`0x101b1fbec`、`com.xingin.shield.account-ssk` @`XYSSAccountSskClient +createRequestWithError:` `0x101b2221c`）、动态 hook 建议 |
| [DIFF_945_954_9_54.md](DIFF_945_954_9_54.md) | 9.54 vs 9.45.2 差异：URL/ host/ path diff（+314/-450、+60/-32、+294/-446）、安全关键词计数（9.54 新增 `xy_sc_sh_sid_ssk_v3`、`com.xingin.shield.account-ssk`、`account-ssk.pending`、`TILuaEvidenceV1`、`x-mini-sig`；passkey 43/13、attest 10/6、XYOneIDManager 5/1）、类族统计（XYSS 18/15，新增 `XYSSSidSskPair`/`XYSSStorageProvider`/`XYSSTimeOffsetProvider`）、Frameworks 6→9、PlugIns 6→5、Info.plist diff |
| [VERIFY_SIG_NSIG_9_54.md](VERIFY_SIG_NSIG_9_54.md) | **第二方独立复算 x-mini-sig/nsig**：sig 后半段=`sha256(P1)[32:64]`（203/203）、nsig 后半段=`HMAC(nk,P2)[16:32]`（203/203）；`mua_full` 必须用原始 header 值；nonce 以 ASCII 参与 HMAC；前半 16B 未闭合（详见文档） |
| [ENDPOINT_MAP_9_54.md](ENDPOINT_MAP_9_54.md) §7 | 端点归属补全：`endpoint_owner_map.tsv`（125 行）+ regbase 版（50 行）；A 级归属表 + C 级「运行时拼接/配置驱动」清单 |

### 10.2 新增关键工件（headers/）

- 抓包索引：`cap954_main_requests.tsv`(122 行/99 endpoints)、`cap954_regbase_requests.tsv`(25/24)、`cap954_main_notes.txt`、`cap954_regbase_notes.txt`
- 签名明文：`cap954_main_sign.txt`（105 条，含 as.rnote.com cfg/register/profile 完整 body）、`cap954_main_as_ssl.txt`（h2 明文帧 43 条）、`cap954_regbase_sign.txt`（102 条）
- 归属表：`endpoint_owner_map.tsv`(125 行)、`endpoint_owner_map_regbase.tsv`(50 行)、`cap954_main_endpoints.tsv`、`cap954_regbase_endpoints.tsv`
- TITiny 流：`call_sites_10359e310.txt`(153 行)、`call_sites_10359e820.txt`(0 命中)、`callers_{register,cfg,profile,prb}.txt`、`titiny_reg_funcs.txt`(1980 行)、`titiny_completion_blocks.txt`(1457 行)、`titiny_response_parser.txt`(571 行)、`titiny_challenge_blocks.txt`(777 行)、`titiny_c406_c407.txt`(1027 行)、`titiny_targets.txt`(1652 行)、`status_cmp_hits.txt`(119)
- 差异：`diff_urls_{added,removed}.txt`、`diff_hosts_*`、`diff_paths_*`、`diff_classes_*`、`diff_swift_*`、`diff_keywords.tsv`、`class2_objc_{added,removed}.txt`、`class2_swift_{added,removed}.txt`、`class2_family_stats.tsv`、`str_{954,945}_{hits,urls}.txt`、`info_plist_diff_945_vs_954.txt`
- 指示/工具：`cfstring_xref.txt`(287,499 行，全量 CFString→xref)、`slot_xref.txt`、`endpoint_xref3.txt`

### 10.3 新增脚本（scripts/static_entry/）

`str_probe.py`（原始字节关键词/URL 抽取，可扫旧 dump）、`capture_index.py`（capture jsonl→tsv）、`capture_extract.py`（sign/ssl 明文）、`dump_funcs.py`（函数级注释反汇编，支持 `FULL=1` 与 `addr:size`）、`call_sites.py`（BL 调用点扫描）、`probe_addrs.py`（单地址解析：CFString/veneer/import/sel）、`cfstring_xref.py`（CFString 全量 xref+ObjC 归属）、`endpoint_owner.py`（端点→CFString→函数→类）、`status_scan.py`（cmp #4xx 全扫）、`diff_945_954.py`（URL/host/path/keyword diff）、`class_diff2.py`（严格过滤类名 diff）、`titiny_flow.py`（TITiny 区首轮粗扫，已被 dump_funcs 方案取代）。

### 10.4 复现命令（追加）

```powershell
# 抓包索引与明文提取（capture/ 只读）
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\capture_index.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\capture_extract.py
# TITiny 控制流
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\call_sites.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\cfstring_xref.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\endpoint_owner.py .\projects\xiaohongshu_9_54\headers\cap954_main_endpoints.tsv .\projects\xiaohongshu_9_54\headers\endpoint_owner_map.tsv
# 新旧差异
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\diff_945_954.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\class_diff2.py
```

### 10.5 结论补遗（相对 §3/§8）

1. **as.rnote.com 注册链不再是黑盒**：端点→函数→body 字段→状态机→SSK 落盘全链已静态闭合到地址级（A/B），唯一黑盒是 `0x10359cc74` 内部的 `d/vd` 加密与 `k/p/s/u/v` 五字段语义（交 static-sig + 动态）。
2. **登录态入口**（§3.7）与注册链是两个独立开关域：`ios_growth_info_call_api` / `ios_user_lock_fix` 控制 user 缓存刷新，与 TITiny 的 challenge 状态机无关。
3. **9.54 新增点集中在 SSK 存储 v3 与认证增强**（keychain 槽迁移、Passkey/Attest/OneID），盾/风控/注册骨架与 9.45 同族 → 旧项目方法学可复用、地址全不可复用。
