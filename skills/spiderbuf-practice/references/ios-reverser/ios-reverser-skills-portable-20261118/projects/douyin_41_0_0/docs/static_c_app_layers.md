# 抖音 41.0.0 — App 层静态地图（C 线：ObjC 元数据索引 + 隐私门控 / keychain / App Attest / 首装判定）

- 目标：`com.ss.iphone.ugc.Aweme`，CFBundleShortVersionString `41.0.0`，CFBundleVersion `410017`
- 分析对象：`projects/douyin_41_0_0/ipa/app_bundle/AwemeCore`（MH_DYLIB，1,036,201,232 B，cryptid=0，arm64 非 arm64e / 无 PAC，LC_UUID `6645eef297ae352c95a2a1d7ba136a90`）
- 方法：纯 Python `mmap + struct`（零拷贝，不跑 IDA/lief 自动分析），静态解析 Mach-O 段表、`__objc_classlist`/`__objc_catlist`、相对/绝对 method_list、`__objc_selrefs`、`__cfstring`、LC_FUNCTION_STARTS、LC_DYLD_INFO bind/lazy_bind 流、`__objc_stubs` 桩链；代码级证据用 capstone 定点反汇编 + 选择器桩反解（把 `bl` 目标 → `b` 长跳转链 → `__objc_stubs` 条目 → `__objc_selrefs` 槽 → `__objc_methname` 字符串还原成 selector）。
- 证据口径：本文件所有地址均为 AwemeCore vmaddr（`0x…`），"已确认"= 反汇编实读/字节实读；标 `UNVERIFIED` 的为推测或未见直接证据。不宣称"已还原"任何算法或协议。
- 本 App 二进制中方法实现无本地符号（LC_DYSYMTAB：5136 个 external defined + 6868 undefined，`nlocalsym=1`），所以类/选择器/imp 全部靠元数据表还原。

---

## 0. 交付与索引统计

| 文件 | 内容 | 规模 |
|---|---|---|
| `headers/objc_classes.tsv` | 类名 / 超类 / 方法数(实例+类) / class 方法名列表(截断 300 字符)，无表头，可 grep | 134,865 行 / 9,973,165 B |
| `headers/objc_methods.txt` | `class<TAB>selector<TAB>I|C<TAB>0ximp`，全量；category 方法以 `TargetClass(CategoryName)` 作为 class 列出 | 2,072,744 行 / 131,570,237 B |
| `headers/objc_methods_keywords.txt` | 关键词子集（privacy/consent/register/device/install/first/ug/sdk/log/network/request/sign/keychain/sec/attest/devicecheck/account/login/passport/…） | 492,593 行 / 32,528,310 B |
| `scripts/static_c_objc_scan.py` | 可复跑解析器：产出上述 3 个索引 + 统计 | — |
| `scripts/static_c_applayer_probe.py` | App 层探针：字面量全文件搜索、`__cfstring` 表、selref 槽、LC_FUNCTION_STARTS、`__text` 分块 numpy 扫 BL/ADRP+ADD/ADRP+LDR、imp→(class,selector) 归因、`--disasm 0xADDR` 带标注反汇编 | — |
| `scripts/static_c_adrp_track.py` | ADRP 页跟踪 xref（辅助，已知有假阴性，见 §7） | — |
| `scripts/static_c_xref_probe.py` | 字符串多路 xref（cf 宿主 / 数据指针槽 / ADRP+ADD/LDR / LDR-literal） | — |
| `scripts/static_c_callers.py` | BL 目标反向查调用方（仅适用于 C 函数，ObjC 方法走 msgSend 查不到） | — |

全量统计（`static_c_objc_scan.py` 实跑，elapsed 12.0 s）：

```
file=988.2 MiB  segments=5  sections=121  bind=1,299,418  lazy_bind=6,387
symtab nsyms=12,005  stubs=6,470(resolved 6,401)
classlist=134,865  catlist=5,002
classes=134,865  methods(inst)=1,869,501  methods(cls)=182,218
unique_selectors=919,548  cat_methods=21,033
no_super=6  super_external=69,700  class_err=0  sel_none=8
```

复跑：

```bash
# 索引（默认写 headers/，--limit N 调试不写盘，--stats-only 只出统计）
F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe scripts\static_c_objc_scan.py

# App 层探针（写 artifacts/static_c_applayer_report.txt / _hits.json）
python scripts\static_c_applayer_probe.py --stage all
python scripts\static_c_applayer_probe.py --disasm 0x12cfd484 --disasm-len 200
```

解析要点（复跑/扩展时必读）：
- 类表：`__objc_classlist` 项直接是 class_t vmaddr；class_t：isa(0)/superclass(8)/cache(16)/vtable(24)/data(32)，`data & ~7` → class_ro_t；class_ro_t：flags@0 / instanceStart@4 / instanceSize@8 / reserved@12 / ivarLayout@16 / name@24 / baseMethods@32 / baseProtocols@40 / ivars@48 / baseProperties@64。类方法在元类（class_t.isa → 元类 class_t → data → class_ro_t）。
- method_list_t：`entsizeAndFlags@0`（高 bit 0x80000000 = 相对格式，实测 `0x8000000c` → entsize 12）、`count@4`，entries@+8 起每条 12 B。**相对格式三条 int32 各自相对"自己的字段地址"**：name 槽 = `(entry+0)+off` → 落在 `__objc_selrefs`，需再解一次 u64 得 `__objc_methname` 串；types = `(entry+4)+off` → `__objc_methtype`；imp = `(entry+8)+off` → `__text`。category 内 method list 为绝对指针格式（entsize 24）。
- bind 流：`ADD_ADDR_ULEB` 可能给出"负数"（10 字节 ULEB），必须整体按 2^64 取模；lazy_bind 的 `DONE(0x00)` 只是记录分隔、要继续解析到流尾。
- `__stubs` 的 section reserved2 = 单条 stub 字节数 12（不是条数）；本 dylib 的间接符号表对 `__stubs/__got` 多为 `0xC0000000/0x80000000`（LOCAL），拿不到符号名，必须解 stub 的 `adrp/ldr/br` 拿到 `__la_symbol_ptr` 槽再去 bind 表查名。
- ObjC 方法调用不走 `__stubs`（那是 C 导入），而是 `bl` → 4 字节 `b` 长跳转链（`__text` 674 MB 超 b 的 ±128 MB 范围）→ `__objc_stubs`（0x283f84e0..0x2847ca00）里的 `adrp x1,selref页; ldr x1,[x1,#imm]; adrp x16,got页; ldr x16,[x16,#imm]; br x16`。
- `__objc_classrefs` 槽位解析必须同时查 `bind_sites` 与 `lazy_bind_sites`（例：0x39518600 = `_OBJC_CLASS_$_NSUserDefaults` 在 lazy_bind_sites；不要用文件内 raw u64 硬猜，少数本地类 classref 是 rebase）。

---

## 1. 隐私同意门控（privacy / consent / UG）

### 1.1 参与类（`headers/objc_classes.tsv` grep）

| 类 | 超类 | 方法数 | 备注 |
|---|---|---|---|
| `AWEAccountPrivacyAndUserItemAlertView` | — | 81 | 账号隐私+用户协议弹窗视图 |
| `AWELGAccountPrivacyAndUserItemAlertView` | `AWEAccountPrivacyAndUserItemAlertView` | 82 | 低版本(?)兼容子类 |
| `AWEAccountPrivacyAndUserItemAlertManager` | NSObject | 37 | **弹窗控制中心**（manager 单例） |
| `AWEAccountPrivacyAndUserItemAlertViewController` | — | 15 | 弹窗 VC（+LG 变体 15） |
| `AWEDPPrivacyAlertStep` | `AWEWorkflowStep` | 4 | **启动工作流里的隐私步骤** |
| `AWEPrivacyAlertServiceImpl` | `HTSService` | 21 | 服务实现（DI 注册） |
| `AWEPrivacyAlertAdapter` | — | 5 | 弹窗适配器（外部服务桥） |
| `AWEPrivacyAlertBlockRule` | `AWEExternalRouterBlockBaseRule` | 2 | 外部路由拦截规则 |
| `AWEAccountPrivacyExpeAndTrackManager` | — | 10 | 实验与埋点 |
| `AWEAccountPrivacyTrackManagerAdapter` | — | 3 | 埋点适配 |
| `AWEMRPrivacyAlertTracker` | — | 8 | 弹窗埋点 |
| `AWEIMInitJonManagerPrivacyAlertAgreeObserver` | — | 5 | IM JON 初始化等待同意 |
| `AWEPrivacyPaperworkView` / `AWEQuitBasicFunctionModeAlertView` | — | 31 / 40 | 协议文稿视图 / 退出基本模式弹窗 |
| `AWEPrivacyAlertViewAccessibilityElement` / `…LinkAccessibilityElement` | — | 4 / 7 | 无障碍元素 |
| `FlowBootTrackerUtil` / `IESECAWEMainServiceImpl` | — | 20 / 36 | 启动流程埋点 / 主模块服务 |

UG/归因：`UGSDK` 字面量 11 处、`UGRoute` 16 处、`zlink.ugsdk` 2 处、`mssdk` 19 处、`log.snssdk` 11 处（全文件字面量扫描）。

### 1.2 `-[AWEDPPrivacyAlertStep privacyAlertAgreed]` （imp 0x10d09e64）

反汇编关键序列（带标注）：

```
0x10d09e94  classref:AWEAwemeSettings ; sharedInstance
0x10d09ec0  cfstr:enable_ug_second_page_post_notification
0x10d09eb8  selref:boolValueForKeyPath:defaultValue:      ← 读远程设置
0x10d09efc  selref:hitSecondPageDispatchOpt
0x10d09f10  selref:tabBarVCHasReload
0x10d09f3c  selref:isColdLaunch
0x10d09f64  selref:awedp_targetVC
0x10d09f84  classref:BTDResponder ; selref:isTopViewController: / selref:isViewLoaded
```

→ 该工作流步骤同时看：远程设置 `enable_ug_second_page_post_notification`、二页分发命中位 `hitSecondPageDispatchOpt`、TabBar 是否 reload、是否冷启动、目标 VC 是否顶层且已加载。它返回的是"隐私弹窗已同意"这一工作流判定，**不是**整机注册状态。

### 1.3 同意状态持久化：`-[AWEAccountPrivacyAndUserItemAlertManager setPrivacyAlertAgreedKey]` （imp 0x1478cdbc）

反汇编关键序列：

```
0x1478cdd8  bind:_OBJC_CLASS_$_NSUserDefaults ; selref:standardUserDefaults
0x1478ce00  cfstr:com.aweme.passport.privacyAndUserItemAlert      ← NSUserDefaults 键
0x1478cdf8  selref:setBool:forKey:
0x1478ce14  classref:AWEStorage ; selref:passportStorage          ← 另写 passport 存储
0x1478ce3c  classref:AWEAppSettings ; selref:awemeSettings
0x1478ce64  cfstr:newUserForceLoginTestEnable ; boolValueForKeyPath:defaultValue:stable:
0x1478ce94  selref:aAWEMainModuleServiceDOUYINJXAdapterClass  +  selref:markAgreedPrivacyAlertThisLaunch
0x1478ceb0  NSUserDefaults selref:extensionUserDefaults           ← App Group 共享域
```

→ 同意状态写三处：NSUserDefaults 键 **`com.aweme.passport.privacyAndUserItemAlert`**（BOOL）、`AWEStorage passportStorage`、App Group 的 `extensionUserDefaults`；并通过主模块 DOUYIN-JX 适配器调 `markAgreedPrivacyAlertThisLaunch` 标记本次启动已同意。失败/实验门：`newUserForceLoginTestEnable`（远程设置）。

同类的 37 个方法（节选，全表见 `headers/objc_methods.txt`）：
`sharedInstance` C/0x128f38c0、`showIfNeeded` I/0x18b77eb8、`showIfNeededAndDecideHandler:` I/0x13bad9b0、`shouldShow` I/0x131ea77c、`canShow` I/0x131ea778、`hasAgreed` I/0x128f3a98、`onceGetStorageAlertAgreedKey` I/0x128f3ad0、`markAlertAgreed` I/0x1478cdb0、`setPrivacyAlertAgreedKey` I/0x1478cdbc、`isAlertShowing` I/0x131ea95c、`showWithContext:onClose:` I/0x13bad824、`invokeOnCloseWithShowed:` I/0x147480e0、`basicModeDidChange:` I/0x18b77ec8、`showQuitBasicModeAlertWithAgreeBlock:cancelBlock:` I/0x18b77a00、`enableColdStartTaskDelay` I/0x13bb1244、`enableMarkAlertAgreedOnClick` I/0x13bade8c。

`-[AWEAccountPrivacyAndUserItemAlertManager hasAgreed]`（0x128f3a98）首条即调 `onceGetStorageAlertAgreedKey`，随后走全局 block（读缓存键），再参考 `shouldHaveBasicModeEnterance` —— 与上面的 key 一致。

### 1.4 其它隐私 xref 证据

- `privacyAndUserItemAlert` 作为 NSUserDefaults key 的读取点（LDR classref:NSUserDefaults）：
  - `-[AWEAccountPrivacyAndUserItemAlertView disagreeButtonDidTap]` fn 0x18b78fc8
  - `-[AWELGAccountPrivacyAndUserItemAlertView disagreeButtonDidTap]` fn 0x18b7ca98
  - `-[AWEAccountPrivacyAndUserItemAlertManager setPrivacyAlertAgreedKey]` 内 0x1478cdd4
- 同类名字面量 ADD 命中（确认类间桥接）：`AWEPrivacyAlertAdapter` cfstr@0x18b781e8（`-[AWEAccountPrivacyAndUserItemAlertView aAWEPrivacyAlertAdapterClass]`）、`AWEAccountPrivacyWindowFixCommonAdapter`@0x18b78238、`AWEPrivacyExternService`@0x18b78378；LG 变体 0x18b7a130 / 0x18b7a184。
- 索引里的其它"同意"写入点（`headers/objc_methods.txt` grep `privacyAlertAgreed`，共 17 处实例方法）：`AWEDPPrivacyAlertStep privacyAlertAgreed 0x10d09e64`、`AWENetworkCommonParamsQuickBuffer privacyAlertAgree 0x12ad1070 / privacyAlertAgreeAndNotBaicMode 0x17bd3134 / awe_privacyAlertAgreed 0x148830cc / privacyAlertAgreeStatusChangeBlock 0x14851f44`、`AWELuckyModuleServiceImpl __privacyAlertAgreed 0x14852884`、`AWEDataFreeStatusManager 0x1488464c`、`AWEGrouponCommonDataManager 0x14886448`、`AWENearbyCommonDataManager 0x14886444`、`AWEMultiDeviceDiscoverManager 0x1cfe0ce4`、`CJPayLoginViewControllerV2 p_privacyAlertAgreed 0x1ec5e118`、`AWEDCFeedListViewController 0x154d9744`。
- 隐私相关中文字面量（UTF-16 全文件扫描）：隐私政策 15、用户协议 20、同意 178、隐私 183、激活 33、注销 22。

### 1.5 同意 → 注册的触发链（结论 + 边界）

- **没有找到**"用户点同意"直接调用 `TTInstallIDManager` 注册 API 的静态证据（ObjC 方法走 msgSend，无法用 BL 反查调用方，见 §7 缺口）。反向证据：注册链（§4）全部入口只检查 NSUserDefaults 三键 / deviceID+installID，**没有任何 privacy/consent 判断**；`TTInstallIDManager -init` 即做 `setSdkInitTime:`、注册通知、`TTReachability reachabilityForInternetConnection` + 主队列 block（0x128d5268 区段），注册由 TTInstall 自身在启动/网络就绪时驱动。
- 因此可写下的结论是：**隐私同意门控与设备注册在静态结构上是解耦的两条链**；同意状态影响 UI 与后续账号/passport 流程（`AWEStorage passportStorage`、`markAgreedPrivacyAlertThisLaunch`、`newUserForceLoginTestEnable`），不影响 `device_register` 是否发生。此结论与 AwemeLS 38.1.2 先验（隐私弹窗期 UGSDK 已完成归因下发、票据已入库）方向一致，但对本版本 **UNVERIFIED**（未做动态验证，本任务禁止碰设备）。

---

## 2. keychain 读写封装

### 2.1 导入符号与 stub 地址（Security.framework）

| 导入 | `__stubs` vmaddr | `__la_symbol_ptr`/`__got` 槽 |
|---|---|---|
| `_SecItemAdd` | 0x283ddf28 | 0x31e0e680 |
| `_SecItemCopyMatching` | 0x283ddf34 | 0x31e0e688 |
| `_SecItemDelete` | 0x283ddf40 | 0x31e0e690 |
| `_SecItemUpdate` | 0x283ddf4c | 0x31e0e698 |
| `_SecRandomCopyBytes` | 0x283de030 | — |
| `_SecKeyCreateRandomKey` / `_SecKeyCreateSignature` / `_SecKeyCreateWithData` / `_SecKeyCopyPublicKey` | 0x283ddf94 / 0x283ddfa0 / 0x283ddfac / 0x283ddf70 | — |
| `_SecKeyCreateEncryptedData` / `_SecKeyCreateDecryptedData` / `_SecKeyRawSign` / `_SecKeyRawVerify` / `_SecKeyVerifySignature` | 0x283ddf88 / 0x283ddf7c / 0x283ddfe8 / 0x283ddff4 / 0x283de000 | — |
| `_SecTrustEvaluateWithError` / `_SecTrustCopyCertificateChain` | 0x283de09c / 0x283de048 | — |
| `_CCCrypt` / `_CCHmac` / `CC_SHA1|224|256|384|512` | 0x283d99d4 / 0x283d99a4 / 0x283d9aa0..0x283d9b3c | — |

bind 计数：`SecItemAdd` 2、`SecItemCopyMatching` 3、`SecItemUpdate` 2、`SecItemDelete` 1；`kSecClass` 1、`kSecAttrAccount` 1、`kSecValueData` 1、`kSecAttrAccessGroup` 1。

### 2.2 直接 BL 到 SecItem* 的 30 个调用点（按方法归属）

| 类 / 方法 | 方法 imp | 调用的 SecItem | 调用点 |
|---|---|---|---|
| `IESGCPRSAUtil -addPublicKey:` | 0x2125aaec | Delete | 0x2125ad18 |
| `IESGCPRSAUtil -addPrivateKey:` | 0x2125ae8c | Delete | 0x2125b0d8 |
| `IESLiveOpenPlatformDebugValidator -pr_addPublicKey:` | 0x238eb37c | Delete / Add / CopyMatching | 0x238eb5c0 / 0x238eb664 / 0x238eb6f0 |
| `BDPSensitiveWordsService -save:data:sessionId:` | 0x27011870 | Delete ×2 | 0x270119f8 / 0x27011af4 |
| `NSData(BDPExtension) -decryptData:privateKey:error:` | 0x27241ebc | Delete / Add / CopyMatching | 0x272421e4 / 0x27242278 / 0x2724230c |
| `NSData(BDPExtension) -addPublicKey:error:` | 0x272426e4 | Delete / Add / CopyMatching | 0x2724282c / 0x272428c0 / 0x27242948 |
| `BDCommonABKeychainStorage -removeValueForKey:` | 0x27d77764 | Delete | 0x27d7788c |
| `BDCommonABKeychainStorage -hasObjectForKey:` | 0x27d778bc | CopyMatching | 0x27d77a04 |
| （匿名函数） | — | — | 0x2270173c / 0x22703198 / 0x263751a4 / 0x280251a0 等 |

> 缺口：很多 keychain 代码走 tail-call `b`（0x14000000）或二跳 wrapper，本表的 BL 扫描抓不到；补 B 分支扫描可补全（未做）。

### 2.3 keychain 封装类（`headers/objc_classes.tsv`）

| 类 | 方法数 | 角色/证据 |
|---|---|---|
| `TTAccountKeyChainStore` | 126 | Passport 账号 keychain 主封装：`keyChainStore` / `keyChainStoreWithService:` / `keyChainStoreWithService:accessGroup:` / `stringForKey:` / `stringForKey:error:` / `stringForKey:service:error:` … |
| `GULKeychainStorage` | 20 | 通用 keychain 包装：`initWithService:`、`getObjectForKey:objectClass:accessGroup:` 0x1fa1698c、`setObject:forKey:accessGroup:` 0x1fa16b90、`removeObjectForKey:accessGroup:` 0x1fa16eec、`keychainQueryWithKey:accessGroup:` 0x1fa1748c（`kSecAttrAccessGroup` LDR 命中点） |
| `SECKeyChainService` | 3 | `saveToKeyChain:withValue:` 0x6fb1fc0（用 `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly`）、`fetchFromKeychain:` 0x6fb1eb8、`deleteKeyChainWithKey:` 0x6fb21f4 |
| `SAMKeychain` / `SAMKeychainQuery` | 20 / 24 | 社区 SAMKeychain：`query` 0x7be19a0 用 `kSecAttrAccessGroup` 槽 0x31e06548；`PodsDummy_SAMKeychain` 也在类表里 |
| `GTMKeychainStore` / `GTMKeychainAttribute` / `_TtC10GTMAppAuth15KeychainWrapper` | 20 / 4 / 9 | Google 工具链(GoogleSignIn/AppAuth) |
| `BDTGKeyPair` | 30 | `secKeyConfigForTee` 0x675f664 用 `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly`（TEE 密钥对，与 §3 attest 共享） |
| `BDSecTee` / `BDSecTeeBuilder(43)` / `BDSecTeeMeta` / `BDSecTeeContext(84)` | 10+ | TEE/Secure Enclave 封装族，`BDSecTeeMeta -_teeAttr` 0x6773ddc |
| `MSSmileSweet` | 18 | `newQueryKeyChain:` 0x79e713c |
| `WeChatIdentityHandler` | 23 | `keychainQuery` 0x92b6334（微信登录态） |
| `AMapFoundationKeychainManager` | 10 | 高德 SDK |
| `ASSStorageAccesser`(18) / `ASSStorageAccesserZZZX`(32) / `AliSecXSSKeychain`(9) / `AliSecXSSKeychainQuery`(19) / `AliSecXSSKeychainQueryMXXT`(19) / `AliSecXSSKeychainMXXT`(9) / `AliSecXLocalStorage`(22) / `AliSecXLocalStorageMXXT`(22) | — | 阿里系安全存储（`AliSecXSSKeychainQuery -query/-save:` 命中 `kSecAttrAccessGroup` / `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly`） |
| `UTDIDKeychainItemWrapper` | — | `-initWithIdentifier:accessGroup:` 0xe8bf738（UTDID 设备指纹） |
| `AWEMVKeychainSharing` / `AWELGKeychainSharing` | 7 / — | App 内共享组封装：`initWithAccessGroup:` 0x147f21e0、`saveDictionary:forKey:completion:` 0x147f292c、`getDictionaryForKey:completion:` 0x147f2250、`deleteDictionaryForKey:` 0x16dcf0b0、`deleteItemForKey:` 0x147f2c14（+LG 0x147f31ac） |
| `CJPayBioSharedTokenStore` | — | `p_baseQueryForKey:` 0x1e7c330c（支付生物识别 token） |
| `HTMLAudioElementImplProvider` | — | `-initWithIdentifier:accessGroup:` 0xe9adbc4（Web 层误用/跨端） |
| `APKKeychainBindingsController` | — | `setValue:forKeyPath:` 0xceb51a8（用 `kSecAttrAccessibleWhenUnlockedThisDeviceOnly`） |

`kSecAttrAccessGroup` 槽（`__got` 0x31e06548）的 LDR 命中点：`SAMKeychainQuery -query` 0x7be19a0、`TTAccountKeyChainStore -prettify:items:` 0x7e06b78 / `-query` 0x12fad77c、`AliSecXSSKeychainQueryMXXT -query` 0xac2d8a8、`AliSecXSSKeychainQuery -query` 0xce9390c、`MKeySAMKeychainQuery -query` 0xd0ba9c8、`UTDIDKeychainItemWrapper` 0xe8bf738、`HTMLAudioElementImplProvider` 0xe9adbc4、`AWEMVKeychainSharing -deleteItemForKey:` 0x147f2c14、`AWELGKeychainSharing -deleteItemForKey:` 0x147f31ac、`CJPayBioSharedTokenStore -p_baseQueryForKey:` 0x1e7c330c、`GULKeychainStorage -keychainQueryWithKey:accessGroup:` 0x1fa1748c。

本 App 共享组字符串先验值 `3JTPEA4UU7.SharedLogin` 在字面量扫描中命中 3 处（`3JTPEA4UU7` 子串）；本版本未逐处反汇编确认它绑到哪个 accessGroup 常量 → **UNVERIFIED**。

### 2.4 安装 ID 的持久化（与 keychain 的关系）

- `-[TTInstallIDManager _identifierFromFileForKey:]`（imp 0x128f42f4）：
  ```
  0x128f4318  bl func 0x1260d590            ; 取缓存目录
  0x128f432c  cfstr:ttinstall_ids.plist ; stringByAppendingPathComponent:
  0x128f434c  bind:_OBJC_CLASS_$_NSDictionary ; dictionaryWithContentsOfFile:
  0x128f4360  selref:objectForKey:
  ```
- `-[TTInstallIDManager _backupToFileWithIdentifier:forKey:]`（imp 0x129e7868）：同样拼 `ttinstall_ids.plist`，`dictionaryWithContentsOfFile:` → `NSMutableDictionary -dictionary` → `setObject:forKey:` → `writeToURL:error:` / `writeToFile:atomically:`。
- 另有 `TTInstallCloudUtil`（iCloud 备份）：`updateCloudArray:` 0x13456648、`cloudArray` 0x12d1c05c、`isiCloudAvailable` 0x13436de4、`base64StringWithArray:` 0x12d1c100。
- `-[TTInstallIDManager isDisableKeychain]`（0x129e79a4）/`setDisableKeychain:`（0x7ea2718）存在，但 `TTInstallIDManager` 的 218 个 selector 中**没有**任何 keychain 存取方法，其函数体内也没有直接 `BL SecItem*` → 结论：本版本 TTInstall 的 deviceID/installID 主要落 **`ttinstall_ids.plist` 文件 + NSUserDefaults + iCloud 备份**；keychain 分支是否有 wrapper 间接读写 **UNVERIFIED（缺口）**。

---

## 3. App Attest / DeviceCheck

### 3.1 导入绑定（classref 槽位）

- `_OBJC_CLASS_$_DCAppAttestService`：bind 2 处；`_OBJC_CLASS_$_DCDevice`：bind 2 处；`_OBJC_CLASS_$_LAContext`：3 处。
- 使用点（`ADRP+LDR classref` 命中）：`BDDeviceCheck` 的 0x65a143c/0x65a14ac/0x65a151c/0x65a15cc；`GACAppAttestProvider -initWithServiceName:…keychainAccessGroup:…` @0xf1c6830；`GACDeviceCheckProvider -initWithAPIService:` @0xf1d079c。
- 源码文件名字面量命中（确认归属）：`BDTGKeyAttestationManager.m` 50 处、`BDTGKeyAttestationManager+Timeout.m` 8 处、`TTAccountTicketGuard+Attest.m`（`safeUpdateAttestTsSign:` 0x7e40878±、`requestAttestKeyTsSign:` 0x7e411f0±、`setupAttestCompensationCheckIfNeeded` 0x12a25e80±、`loadAttestTsSign` 0x12aa6f5c±）。
- 全文件字面量：`AppAttest` 54、`app_attest` 3、`attest` 224、`DeviceCheck` 18、`DCAppAttestService` 13、`DCDevice` 3。

### 3.2 `BDDeviceCheck`（17 方法，薄封装）

| 方法 | imp | 反汇编证据 |
|---|---|---|
| `+sharedInstance` | 0x12a92838 | — |
| `-generateTokenWithCompletionHandler:` | 0x65a143c | `bind:_OBJC_CLASS_$_DCDevice` + `selref:currentDevice` + `selref:generateTokenWithCompletionHandler:` |
| `-generateKeyWithCompletionHandler:` | 0x65a14ac | `bind:_OBJC_CLASS_$_DCAppAttestService` + `selref:sharedService` + `selref:generateKeyWithCompletionHandler:` |
| `-attestKey:clientDataHash:completionHandler:` | 0x65a151c | 同上 + `selref:attestKey:clientDataHash:completionHandler:` |
| `-generateAssertion:clientDataHash:completionHandler:` | 0x65a15cc | 同上 + `selref:generateAssertion:clientDataHash:completionHandler:`（失败路径 selref:disable） |
| `-attestSupported:` 0x12cbd010、`-deviceSupported:` 0x13486dd0、`-isDeviceSupported` 0x13dbd364、`-isAttestSupported` 0x12c72660、`setDisable:` 0x12a929b8、`disable` 0x12ab0d48、`queue`/`setQueue:` | — | 设备/系统支持性探测 + 串行队列 |

→ `BDDeviceCheck` 只是把系统 API（DCDevice token / DCAppAttestService key/attest/assertion）包成 completionHandler 形式，自身不含协议逻辑。

### 3.3 `BDTGKeyAttestationManager`（133 方法，attest 主状态机）

关键方法（imp）：

- 流程入口：`startKeyAttestIfNeeded:` 0x12aaf420、`startKeyAttestIfNeeded:reuseExistingKey:subScene:` 0x12aaf500、`preloadKeyAttestation` 0x12a2810c、`preGenerateAttestKeyIfNeed` 0x12aabd38、`enterLoginKeyAttestation` 0x1484e430 / `…WithCompletion:` 0x675ac1c、`loginSuccessAttest` 0x675b24c、`finishKeyAttestationFlowWithReason:tracker:` 0x12cbbc84。
- 设备与系统检查：`deviceSafeCheck:reuseExistingKey:` 0x12ab0b48、`performAttestationIfSystemSupported:block:` 0x12cbcef8、`checkIfNeededAttestation:reuseExistingKey:` 0x12cba4d8、`checkIfNeededAttestation:forceAttest:reuseExistingKey:oldResult:newResult:` 0x12cbc39c、`checkAttestKeyExists:newResult:tracker:reason:` 0x675b3d8、`preventRepeatAttesting:` 0x12cbc0fc、`bdtg_atpEnabled` 0x12b0ffd0、`currentATP` 0x12b0fb08。
- Apple attest 执行：`bdtg_attestKeyWithTimeout:tracker:` 0x6758cbc、`attestKey:tracker:challenge:challengeHash:attempt:` 0x6759588、`performAppleAttestKey:tracker:challenge:challengeHash:attempt:requestID:` 0x67596a4、`old_attestKey:tracker:challenge:challengeHash:` 0x67590b4、`scheduleAppleAttestTimeoutForRequestID:result:tracker:challenge:challengeHash:attempt:` 0x6759ca0、`handleAppleAttestTimeoutForRequestID:…:` 0x6759f1c、`attestKey:tracker:` 0x675bb58、`generateDCKeyWithResult:tracker:` 0x675b784、`bdtg_generateDCKeyWithError:result:tracker:` 0x6756aac。
- 服务端校验与补偿：`requestVerifyAttestation:result:tracker:` 0x675bb64、`handleRemoteResultCode:logID:attestationString:result:tracker:` 0x675c7c4、`attestSignRefresh:path:logID:serverTime:interval:` 0x6757ee8、`bdtg_compensateAppleError:result:tracker:` 0x6756c30、`bdtg_compensateNetworkErrorWithAttestationString:result:tracker:` 0x675704c、`bdtg_compensateServerErrorCode:result:tracker:` 0x67573b4、`requestAttestCompensationCheckIfNeededWithRetryCount:minInterval:` 0x1455e440、`serverForceRefreshAttestationByPubKeyCompensationCode:scene:completion:` 0x675ae00。
- 结果持久化/缓存：`bdtg_loadPersistedAttestationResult` 0x12a26c08、`bdtg_persistAttestationResult:` 0x67552cc、`loadAttestationResult` 0x12aab930、`saveAttestResult:` 0x675ca3c、`saveAttestResultFinished:` 0x675a630、`invalidateAttestationResultPreservingKey` 0x675a564、`bdtg_updateATPFromResponse:source:result:` 0x67559fc、`clearAttestationResult` 0x12cbdc48。
- 请求头注入：`addHeadersToUseAttestRequest:tsSign:tsSignPub:tsSignLogid:` 0x6757bb8、`bdtg_safeGetSign` 0x6757a80、`bdtg_safeUpdateSign:` 0x6757af4、`bdtg_signState` 0x67576ec。
- 网络/前台联动：`_networkNetStateHandler` 0x13c2300c、`onMultiNetStateChanged:currentState:time:` 0x12be9ccc、`enableForegroundKeyAttestation` 0x12aac894、`foregroundKeyAttestation` 0x675ab8c、`registerATPReadyCallback:` 0x6755ba0、`bdtg_notifyATPReadyCallback` 0x6755d44。

配套类：`BDTGKeyAttestTracker` 62、`BDTGKeyAttestSign` 15、`BDTGPrivateKeyManager` 49、`BDTGKeyPair` 30、`BDTGCertManager` 24、`BDTGAssertKit` 1、`BDTGHKDFKit` 4、`BDTGKeyAttestationResult` 19 / `…Snapshot` 10 / `…SignState` 5、`BDTGCertLoader` 10、`BDTGREEKeyCoverContext` 18、`BDTGStorageKit` 20；登录票据侧：`TTAccountTicketGuard` 58、`TTAccountTicketGuardAttestConfig` 55、`TTAccountAttestKeyTsSign` 11、`TTAccountAttestDelayConfig/Provider` 各 7、`TTAccountTicketGuard(Attest)` 分类方法见上。

Google App Check 兼容层（GAC，作为备选 provider）：`GACAppAttestProvider` 31 / `…ProviderState` 9 / `…APIService` 16 / `…ArtifactStorage` 10 / `…KeyIDStorage` 9 / `…AttestationResponse` 5 / `…KeyAttestationResult` 5 / `…AssertionData` 5、`GACDeviceCheckProvider`（classref 命中）。

### 3.4 attest 结果如何进请求：`-[TTInstallIDManager ticketGuardHeadersWithUrl:signItem:useTicketRequest:]`（imp 0x7ea1ef8）

```
0x7ea1f3c  bind:_OBJC_CLASS_$_NSMutableDictionary ; dictionary
0x7ea1f54  selref:isEnableGuardSign                      ← 开关：-[TTInstallIDManager isEnableGuardSign]
0x7ea1f68  classref:BDTicketGuard
0x7ea1f7c  selref:reeUseTicketRequestHeadersWithUrl:tsSignItem:timeout:error:
0x7ea1f94  selref:addEntriesFromDictionary:               ← 合并进请求头
0x7ea1fd4  classref:BDTicketGuard ; selref:ticketGuardInitTimeDuration
0x7ea1ff0  selref:reeGetTicketRequestHeadersWithUrl:needTicketEncrypted:timeout:error:
0x7ea204c  cfstr:success / cfstr:fail / cfstr:result / cfstr:duration
0x7ea20a8  classref:TTInstallTracker ; cfstr:dr_ree_init   ← 埋点
```

→ `BDTicketGuard` 依据 `tsSignItem`（`-[TTInstallIDManager tsSignItem]` 0x7ea109c / `setTsSignItem:` 0x7ea0e9c）返回一组请求头字典，由 TTInstall 合并到注册/票据请求里；该字典由 attest 结果（key attestation 的 tsSign/tsSignPub/tsSignLogid）派生，具体 header 键名来自 BDTicketGuard（binary 内其它模块）→ **header 名单与取值 UNVERIFIED**。注册请求内的调用点：block 0x12cfd8dc 调 `ticketGuardHeadersWithUrl:signItem:useTicketRequest:`（见 §4.4）。

结论（强度标注）：**App Attest/DeviceCheck 在 App 里是"设备/登录票据守卫"能力（bdticketguard + TS 签名头注入），不是 device_register 的必需前置**——注册链自身没有 attest 判断分支，attest 头只在 `isEnableGuardSign` 打开时附加。是否"服务端强制 attest 才允许注册"属服务端行为，静态无法判定 → UNVERIFIED。

---

## 4. 安装/首次启动判定与 device_register 前置条件链

### 4.1 `is_activated` 判定：`-[TTInstallIDManager isDeviceActivated]`（imp 0x12d1f550）

反汇编实读（stub 已解析成 selector）：

```
ud   = [NSUserDefaults standardUserDefaults]
chan = [ud stringForKey:@"kTTInstallServiceChannel"]        ; cfstr 0x3444a068
ver  = [ud stringForKey:@"kTTInstallServiceAppVersion"]     ; cfstr 0x3444a088
if (![ud boolForKey:@"kTTInstallServiceIsActivated"])        ; cfstr 0x3444a0a8，0x12d1f5f0
    return NO;                                              ; → 0x12d1f650 mov w23,#0
if (![chan isEqualToString:[self channel]]) return NO;       ; 0x12d1f5fc；channel imp 0x12d00178
if (![ver  isEqualToString:[TTInstallSandBoxHelper versionName]]) return NO;  ; 0x12d1f624；classref 0x3951d0c0
return YES;
```

**is_activated 完全由 NSUserDefaults 三键决定（不在 keychain、不在 plist）**：

| 键 | 类型 | 判据 |
|---|---|---|
| `kTTInstallServiceIsActivated` | BOOL | 必须为 YES |
| `kTTInstallServiceChannel` | NSString | 必须等于 `-[TTInstallIDManager channel]`（当前渠道） |
| `kTTInstallServiceAppVersion` | NSString | 必须等于 `+[TTInstallSandBoxHelper versionName]`（当前版本号） |

→ 换渠道包/升级版本会让 is_activated 归零（要求重新激活），这是 `is_activated=0/1` 的直接来源。

### 4.2 `isDeviceRegistered`：`-[TTInstallIDManager isDeviceRegistered]`（imp 0x128f3ca0）

```
x20 = [[TTInstallIDManager sharedInstance] registerStatusOptimize]   ; 0x128f3cc0/0x128f3cd0
if (x20 != 0)
    return ([self.deviceID integerValue] >= 1) && ([self.installID integerValue] > 0);
else {
    d = [self deviceID]; if (!d) return NO;
    i = [self installID]; if (!i) return NO;
    if ([d integerValue] < 1) return NO;
    return [i integerValue] > 0;
}
```

→ 注册态 = **deviceID 数值≥1 且 installID 数值>0**（对字符串做 integerValue）；`registerStatusOptimize` 只决定走快/慢路径（同一判据）。deviceID/installID 来自 `-[TTInstallIDManager deviceID]` 0x128f2f30 / `installID` 0x128f3ebc（内部走 §2.4 的 plist/NSUserDefaults）。

### 4.3 何时需要（重新）注册：`-[TTInstallIDManager _needRegsiter]`（imp 0x7ea2138）

```
ud=[NSUserDefaults standardUserDefaults]
chan=[ud stringForKey:@"kTTInstallServiceChannel"]         ; cfstr 0x3444a068 @0x7ea2174
ver =[ud stringForKey:@"kTTInstallServiceAppVersion"]      ; cfstr 0x3444a088 @0x7ea21a8
t   =[ud objectForKey:@"kTTInstallServiceLastRequestTime"]  ; cfstr 0x3444a0c8 @0x7ea21dc
if (!(chan && ver && t)) return YES;                       ; 0x7ea2204 mov w22,#1
if (![chan isEqualToString:[self channel]]) return YES;    ; 0x7ea2228
if (![ver isEqualToString:[TTInstallSandBoxHelper versionName]]) return YES;  ; 0x7ea2234
return [self isDeviceRegistered];                          ; 0x7ea225c
```

→ 触发"需要注册"的条件：① 三键任一缺失（首次启动 / 清数据 / 换包）；② 渠道变化；③ 版本变化（升级）。三键齐全且一致时进入 `isDeviceRegistered` 分支——其返回值的极性（"return isDeviceRegistered" 还是取反）需补看 0x7ea225c 之后 3–5 条指令 → **UNVERIFIED**（按语义推测应为取反，即"已注册 → 不需要再注册"）。

### 4.4 注册启动 → 请求构造链路（全链反汇编实读）

**① 启动入口** `-[TTInstallIDManager startRegisterDeviceWithAutoActivated:success:failure:scene:]`（imp 0x12cf355c）：

```
self->_autoActivated = autoActivated;              ; strb w21,[x22,#0x221]
[self setNeedNewUserTag:(!isDeviceRegistered)];    ; 0x12cf35b0 isDeviceRegistered / eor w2,w0,#1 / 0x12cf35bc setNeedNewUserTag:
[self _preloadDtrait];                             ; 0x12cf35c4
构造栈 block（invoke fn 0x12cf38f4）
if ([NSThread isMainThread]) 直接调用 else dispatch_async(dispatch_get_main_queue(), block)   ; 0x12cf362c/0x12cf3644
```

**② 场景包装** `-registerDeviceWithSceneStatus:completionHandler:`（imp 0x7ea0930）：

```
[[TTInstallRegisterTrackerModel new] setSceneStatus:]        ; 0x7ea0960
[self observeDeviceDidRegistered:completionHandler]          ; 0x7ea0970
tracker 事件名 cfstr:dr_register_scene_status_%ld
[self _registerDeviceWithRetryTimes:[self retryTimes] scene:… failure:…]     ; retryTimes 路径
[[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(connectionChanged:) name:…]   ; 网络恢复重试
tracker 事件名 cfstr:dr_register_once → [self _registerDeviceWithRetryTimes:scene:trackerModel:success:failure:]
错误对象：NSError domain cfstr:TTInstallServiceError，userInfo 含 cfstr:The device registration failed! 与 key cfstr:ttnet
```

`-observeDeviceDidRegistered:`（0x128f6690）：`if ([self isDeviceRegistered])` → 直接回调（日志 `device is registered, callback directly.`）；否则加入 `deviceRegisteredCallbacks` 数组（日志 `device is not registered, add to deviceRegisteredCallbacks.`）。
`-_notifyDeviceRegisterd`（0x1345dd90）：日志 `begin notify deviceRegisteredCallbacks, deviceID: %@, installID: %@.` → `enumerateObjectsUsingBlock:` 逐个回调 → `removeAllObjects`，随后按 `requestType`/`isFrist`/`didChange` 走 tracker 与延迟逻辑（`localConfig` `delaySeconds`）。

**③ 重试与失败** `-_registerDeviceWithRetryTimes:scene:trackerModel:success:failure:`（imp 0x12cf47ac）：建 `TTInstallRegisterTrackerModel`（`setFromScene:`/`setRequestType:`/`setStratRegisterTime:`）→ 日志 `begin register device, deviceID: %@, installID: %@.`（`TTInstallIDManager.m` + 方法名 + 日志分类 `TTInstall`，logger func 0x1250f360）→ 调 `registerDeviceWithCompletionHandler:callback:`（0x12cf49ac）→ 失败 `_trackRegisterDeviceFailure:failure:`（0x12cf49f0）→ 另构建 NSMutableDictionary（含 `region_compensation` 键、`NSNull` 占位）。

**④ 真正的请求构造** `-registerDeviceWithCompletionHandler:callback:`（imp 0x12cfc79c，函数体先 `[self serialQueue]` + `dispatch_async` 到串行队列，block invoke fn = **0x12cfd484**）。block 内按序：

```
[self setHasStartedDeviceRegistration:YES]                       ; 0x12cfd4b0
params = [[TTInstallUtil onTheFlyParameter] … dictionaryWithDictionary:]   ; 0x12cfd4c4/0x12cfd4ec
header = [[TTInstallUtil btd_dictionaryValueForKey:@"header"] mutableCopy] ; cfstr:header 0x12cfd52c
[header setValue:[self idfaValue] forKey:@"idfa"]                ; cfstr:idfa
[header setValue:@([TTInstallUtil authorizationStatus]) forKey:@"auth_status"] ; cfstr:auth_status
urlString = [[self configParams] ttinstall_stringValueForKey:@"register_url_string"]  ; cfstr:register_url_string 0x12cfd63c
    // 取不到时报 cfstr:Please to set the TTInstallService's register_url_string!
if (![urlString containsString:@"?"]) urlString = [urlString stringByAppendingString:@"?"]
needEncrypt = [[self configParams] ttinstall_boolValueForKey:@"need_encrypt"]   ; cfstr:need_encrypt
urlString = [urlString stringByAppendingFormat:@"device_id=%@&is_activated=%d&aid=%@",
             [self deviceID], [self isDeviceActivated], [self appID]]           ; cfstr:@0x3444a328，site 0x12cfd77c
if ([self ttinstall_isCompensationScene:[tracker fromScene]]) { … tracker setIsFrist: … }
urlString = [urlString stringByAppendingString:@"&tt_data=a"]                   ; cfstr:&tt_data=a 0x12cfd7fc
urlString = [urlString stringByAddingPercentEscapesUsingEncoding:…]
[[NSNotificationCenter defaultCenter] ttinstall_postNotificationName:@"TTInstallDeviceWillRegisteredNotification" …]
headers2 = [self ticketGuardHeadersWithUrl:urlString signItem:[self tsSignItem] useTicketRequest:…]  ; 0x12cfd8dc（§3.4）
[[NSNotificationCenter defaultCenter] …]; [self syncIdfaAuthorizationStatusToTTNet]; tracker setSendRequestTime:
日志 cfstr:begin register device request, URLString: %@, params: %@.
[[TTNetworkManager shareInstance] requestForJSONWithResponse:urlString params:params method:@"POST"
      needCommonParams:…
      headerField:…
      requestSerializer:[TTTInstallIDPostDataHttpRequestSerializer class]
      responseSerializer:[TTHTTPJSONResponseSerializerBase class]
      autoResume:… callback:…]                                                   ; 0x12cfdadc/0x12cfdaf8
```

**⑤ 序列化/加密** `-[TTTInstallIDPostDataHttpRequestSerializer URLRequestWithURL:headerField:params:method:constructingBodyBlock:commonParams:]`（imp 0x12d20b4c）：

```
[super URLRequestWithURL:headerField:params:method:constructingBodyBlock:commonParams:]
[req setValue:@"application/json; encoding=utf-8" forHTTPHeaderField:@"Content-Type"]
[req setValue:@"application/json" forHTTPHeaderField:@"Accept"]
[req setValue:@"keep-alive" forHTTPHeaderField:@"Connection"]
[req setValue:[NSString stringWithFormat:@"t=0;n=%@", @([[TTInstallIDManager sharedInstance] needNewUserTag])]
        forHTTPHeaderField:@"x-tt-request-tag"]                    ; 0x12d20c7c：__DATA,__const 0x32292350 → cfstring 'x-tt-request-tag'
[req setValue:([self appID] ?: [TTInstallSandBoxHelper ssAppID]) forHTTPHeaderField:@"aid"]  ; cfstr:aid
body = [NSJSONSerialization dataWithJSONObject:params options:… error:…]
body = [body dataByGZipCompressingWithError:…]                       ; 先 gzip
if ([[self configParams] ttinstall_boolValueForKey:@"need_encrypt"])
    body = [body bd_dataByDecorated];                               ; 0x12d20e14  ← 字节系装饰加密(SHA-512 框架，AwemeLS 先验)
[req setValue:… forHTTPHeaderField:@"Content-Encoding"]
[req setValue:@"application/octet-stream;tt-data=a" forHTTPHeaderField:@"Content-Type"]
[req setHTTPBody:body]
```

→ 注册请求形态（静态可证）：**POST `register_url_string` + query `device_id=<did>&is_activated=<0|1>&aid=<appid>&tt_data=a`（百分号转义）+ gzip(JSON) body，`need_encrypt` 打开时 body 先 gzip 再 `bd_dataByDecorated`，Content-Type `application/octet-stream;tt-data=a`；头含 `Content-Type/Accept/Connection/aid` + `x-tt-request-tag: t=0;n=<needNewUserTag>` + `isEnableGuardSign` 时的 ticket guard 头（attest/TS 签名）**。`register_url_string` 来自 TTInstallService 远程配置（非硬编码 URL）——这解释了为什么 `log.snssdk.com/service/2/device_register/` 字面量在本二进制里没有 `/service/2/device_register` 的静态 xref（它只出现在 `__cstring` 与一段 JSON 白名单串 0x2c0906b4 中）。

**⑥ `x-tt-dt` 的来源** `+[TTInstallIDManager addDTokenForRequest:]`（imp 0x12b8f51c）：

```
d = [[TTInstallIDManager sharedInstance] dToken];         ; selref:dToken 0x12b8f554；dToken imp 0x12b94e40 / setDToken: 0x1343694c
[request setValue:d forHTTPHeaderField:@"x-tt-dt"];       ; cfstr:x-tt-dt @site 0x12b8f574（cf entry 0x3444a8e8）
```

→ `x-tt-dt` = 本机保存的 `dToken`（device token）作为**请求头**注入（不是 query）。dToken 的写入点（`setDToken:` 调用方）为 msgSend 分派，静态未直接定位 → 但语义上与"上一次 device_register 响应下发的 device_token"一致（AwemeLS 38.1.2 先验），对本版本 **UNVERIFIED**。

### 4.5 首装/首次启动相关键位与字面量

| 字面量 | 地址 | 说明 |
|---|---|---|
| `kTTInstallServiceIsActivated` | cf 0x3444a0a8（cstr 0x2b3737d1） | is_activated 布尔键（§4.1） |
| `kTTInstallServiceChannel` | cf 0x3444a068（cstr 0x2b37379c） | 渠道键 |
| `kTTInstallServiceAppVersion` | cf 0x3444a088（cstr 0x2b3737b5） | 版本键 |
| `kTTInstallServiceLastRequestTime` | cf 0x3444a0c8（cstr 0x2b3737ee） | 上次请求时间（_needRegsiter 用） |
| `kTTInstallAppVersion` | cf 0x343d8588（cstr 0x2b243598） | App 版本 |
| `kTTInstallAppRegion` / `kTTInstallListingRegionCode` / `kTTInstallDeviceCurrentRegion` | cf 0x3444a008 / 0x3444a028 / 0x3444a048 | 区域/商店区域 |
| `kInstallExtensionClientDID` | cf 0x3444a128 | 扩展侧 client DID |
| `ttinstall_ids.plist` | cf 0x3444a108 | ID 持久化文件（§2.4） |
| `install_ids.plist` | cstr 0x2b373827 | 旧名/兼容串（本版无 xref） |
| `first_install_flag` / `first_install` / `first_install_judge_fix` | cstr 0x2c005ca7 / 0x2c0078c5 / 0x2bffdd9b | 首装标志（`first_install` cf 0x348c77a8 有 ADD xref：`AWEMVChannelPerformanceMonitor -trackPageMonitorImmediately` 0x16ecfedc、`AWESearchUdpPrewarmRequestMaker -p_normalizedFirstInstallBody:` 0x19015068） |
| `is_first_install_and_launch` | cstr 0x2aebfe70 | ADD 命中 0x1724a84(fn 0x17241dc) / 0x1742a6c(fn 0x1742030) |
| `enable_first_install_request_using_stored_params` | cstr 0x2aee63f0 | ADD 命中 0x1b54a40 / 0x1b56764 / 0x1b577fc（设置项） |
| `search_ai_douyin_first_install_stage_track` | cstr 0x2af33450 | ADD 命中 0x24607ec 等 4 处（首装阶段埋点） |
| `enable_first_install_kcp` | cstr 0x2af35330 | ADD 命中 0x24646cc 等 3 处 |
| `has_activated_once` | cstr 0x2af527a0 | ADD 命中 0x2838570(fn 0x2838434) |
| `activated_over_7d` | cstr 0x2b102ba0 | ADD 命中 0x5ed9e78(fn 0x5ed9d08) / 0x5fd94dc(fn 0x5fd9434) |
| `first_launch` / `firstLaunch` / `is_first_launch` | 计数 15 / 4 / 3 | 分布在各业务 |
| `is_activated=%d`（裸串） | cstr 0x2b373d52 | 本版无静态 xref（被 §4.4 的 `device_id=%@&is_activated=%d&aid=%@` 取代）→ 旧版残留，UNVERIFIED |

`TTInstallSandBoxHelper`（首启/版本判定工具类，类方法）：`isAPPFirstLaunch` 0x7ea3504、`setAppFirstLaunch` 0x7ea35ec、`appLaunchedTimes` 0x7ea36d8、`setAppDidLaunchThisTime` 0x7ea3768、`resetAppLaunchedTimes` 0x7ea3828、`_AppLaunchedTimesKey` 0x7ea38c0、`versionName` 0x12cff510、`bundleIdentifier` 0x12cff350、`buildVersion` 0x7ea3030、`ssAppID` 0x7ea3194、`ssAppMID` 0x7ea3208、`ssAppScheme` 0x7ea327c、`getCurrentChannel` 0x7ea340c、`isAppStoreChannel` 0x7ea34c0、`appOwnURL` 0x7ea32e8、`isInHouseApp` 0x7ea3144。
`TTInstallUtil`：`isUpgradeUser` 0x12d01260、`loadUserDefaultsStringForKey:` 0x7ea3bcc、`commonURLParameters` 0x141820f8、`buildQueryFromDictionary:` 0x1417db90、`generateMockDeviceInfo` 0x7ea3c3c、`setResetMode:`/`isResetMode`、`setAutoReset`/`isAutoReset`、`clearAllUserDefaultsData` 0x7ea3eec、`isJailBroken` 0x12cff63c（越狱判定，参与上行参数）、`onTheFlyParameter` 0x12cfe25c、`uuid` 0x7ea3b80、`authorizationStatus` 0x12d1f07c、`sdkVersion` 0x1469eea4。

其它首装/安装相关类：`AWELiveInstallIDServiceImpl` 33 / `AWELiveInstallIDServiceImplDOUYINAdapter` 4 / `AWEUGDetectAppInstallManager` 21 / `IESECAppInfoServiceImpl` 8 / `TTTInstallIDPostDataHttpRequestSerializer` 2 / `TTInstallRegisterTrackerModel` 37 / `TTInstallActiveTrackerModel` 19 / `TTInstallTracker` 11 / `TTInstallCloudUtil` 5 / `TTInstallGFManager` 52 / `TTInstallGFConfig` 18 / `TTInstallGFCollector` 8 / `TTInstallGFCollection` 5 / `TTInstallGFHandler` 8（GF 指纹五维采集，`TTInstallGFManager collectDB0/DC0/DM1/DO0/DR2` 见 AwemeLS 先验）。
`BDUG` 设备链：`BDUGDeviceManager` 24 / `BDUGDeviceTokenManager` 56（device_token/act hash 上报：`startAfterGotDid` 0x13466af4、`deviceToken` 0x1346b5f0、`syncDeviceTokenWithCompletion:` 0x14180488、`refreshActHashWithCallBack:scene:` 0x13d7c0bc、`addRequestFilter` 0x1323ed70、`makeActCommonFromHeader:` 0x13431d54、`applyTokenPath` 0x14180848、`refreshActHashPath` 0x13df61f0）/ `BDUGDeviceUnionCacheManager` 22 / `BDUGDeviceCollector` 11 / `BDUGFlow*`（AuthResult 15 / Helper 13 / Service 7，`BDUGFlow` 字面量 147 次）/ `BDUGDeepLinkManager` 80。

### 4.6 is_activated / device_register 前置条件链（汇总）

```
启动
 └ TTInstallIDManager -init（0x128d5268）：setSdkInitTime: + 注册通知 + TTReachability + 主队列 block
    └ 注册入口（startRegisterDeviceWithAutoActivated… 0x12cf355c / registerDeviceWithSceneStatus… 0x7ea0930）
       ├ 前置判定：_needRegsiter（三键缺一 / 渠道变 / 版本变 → 需要注册）
       ├ newUserTag = !isDeviceRegistered
       └ _registerDeviceWithRetryTimes…（0x12cf47ac）
          └ registerDeviceWithCompletionHandler:callback:（0x12cfc79c）→ 串行队列 block 0x12cfd484
             ├ URL = configParams.register_url_string（服务端配置）
             ├ query: device_id=<deviceID> & is_activated=<-[isDeviceActivated]> & aid=<appID> & tt_data=a
             │   └ is_activated 三键：kTTInstallServiceIsActivated + Channel 匹配 + AppVersion 匹配
             ├ body: onTheFlyParameter + header{idfa,auth_status} → JSON → gzip → need_encrypt? bd_dataByDecorated
             ├ headers: Content-Type/Accept/Connection/t=0;n=<needNewUserTag>/aid (+ticket guard/attest 头)
             └ POST via TTNetworkManager（TTTInstallIDPostDataHttpRequestSerializer / TTHTTPJSONResponseSerializerBase）
                └ 响应处理（下发 device_token/deviceID/installID；写 NSUserDefaults kTTInstallService*）  ← 回写点未静态定位
                   → isDeviceRegistered 变 true → _notifyDeviceRegisterd 回调
                   → x-tt-dt = dToken 由 +addDTokenForRequest: 注入后续请求
```

未定位/缺口：**响应 → 写 `kTTInstallServiceIsActivated` / deviceID / installID / dToken 的具体回写函数**（`setDeviceID:` 0x1347eee0 / `setInstallID:` 0x134e9278 / `setDToken:` 0x1343694c / `setEncryptedDeviceID:` 0x7ea12d0 / `setEncryptedInstallID:` 0x7ea1444 的调用方均为 msgSend，未扫全量 msgSend 站点）。

---

## 5. 与 A/B 线/动态线对接的 grep 入口

- 类/选择器速查：`grep -i "TTInstallIDManager" headers/objc_methods.txt`；`grep -iP "privacyAlertAgreed|hasAgreed|setPrivacyAlertAgreedKey" headers/objc_methods.txt`。
- imp 反查（从反汇编地址回到类/方法）：`headers/objc_methods.txt` 每行末尾即 imp；`scripts/static_c_applayer_probe.py` 启动时会建 imp→(class,selector) 全量映射（2,055,866 unique）。
- 单点反汇编（自动标注 selref/cfstr/bind/classref/cstring）：`python scripts\static_c_applayer_probe.py --disasm 0x12cfd484 --disasm-len 300`。
- 字符串→xref：`python scripts\static_c_xref_probe.py`（脚本内 TARGETS）、`python scripts\static_c_adrp_track.py 0xADDR --window=600`（辅助，见缺口）。

---

## 6. 证据不足 / 未验证（诚实清单）

1. **隐私同意 → 注册的硬链接**：静态未见（msgSend 分派无法反查调用方）；结构上两条链解耦。UNVERIFIED。
2. **注册响应回写点**：`setDeviceID:`/`setInstallID:`/`setDToken:`/`setEncrypted*`/`kTTInstallService*` NSUserDefaults 写入的具体函数未定位（缺口：全量 msgSend 调用点扫描 / 动态 hook）。
3. **`_needRegsiter` 末段返回值极性**：0x7ea225c 调用 `isDeviceRegistered` 之后的取反/直接返回未看全。UNVERIFIED。
4. **TTInstall 的 keychain 分支**：`isDisableKeychain` 存在但无直接 SecItem 调用点、无 keychain 存取 selector；是文件/iCloud 为主还是经 wrapper 加密落 keychain 未证实。
5. ~~`t=0;n=%@` 头的头名~~ **已解决**：头名为 `x-tt-request-tag`（`__DATA,__const` 全局槽 0x32292350 → cfstring 0x34387628），值 `t=0;n=<needNewUserTag 0/1>`，site 0x12d20c7c。
6. **ticket guard/attest 头具体键名与取值**：来自 `BDTicketGuard`（其它模块），只证实"合并进请求头"。
7. **x-tt-dt = 上次 device_register 的 device_token**：语义来自 AwemeLS 38.1.2 先验 + 本版 `dToken` 字段命名；本版写入点未定位。
8. **`3JTPEA4UU7` 共享组**：字面量命中 3 处，未逐处确认绑到 accessGroup 常量。
9. **ADRP 跟踪工具假阴性**：`static_c_adrp_track.py` 对 `x-tt-dt` cf / `device_id=%@…` cf 等报"无 ref"，但定点反汇编已实证二者分别被 `+addDTokenForRequest:` 与注册 block 引用（cfstr 标注命中）→ 该工具只作辅助，**不得用"零 xref"推断未使用**；`scripts/static_c_xref_probe.py` 同局限（只匹配相邻 adrp+X）。
10. **BL 调用点覆盖**：SecItem 家族只扫到 30 个直调点；tail-call `b`、二跳 wrapper 未扫。
11. 全部结论为静态，未做运行期验证（本任务禁止碰设备）；byte 系先验（AwemeLS 38.1.2）在本文件内只作检索线索，不当作本版本证据。
