# Vinted 26.42.0 (FR) 静态侦察综合报告（STATIC_RECON）

- 生成：2026-11-04。本报告综合六维静态侦察（macho-inventory / bundle-recon / detection-surface / registration-chain / crypto-signature / sdk-network-map）及其对抗复核 verdicts。
- 方法与红线遵守：纯主机静态分析。全部证据来自 load commands、__LINKEDIT（符号表/代码签名/entitlements）、crypt 区外 __DATA、明文资源文件；全程未连接设备、未调用任何 MCP、未执行解包目录内任何文件（R-03/R-15 合规）。
- 证据分级标注：**CONFIRMED** = 独立对抗复核通过；**单源** = 仅产出维度自证、未经对抗复核；**候选** = 字符串/符号命中，无运行期验证（R-15：不写「已执行/已生效/已验证」）。
- 原始产物索引：`projects/vinted/artifacts/static/`（macho_inventory.json、macho-inventory.md、bundle-recon.md、detection_surface.md、registration-chain.md、crypto_signature.md、sdk_network_map.md、cryptid_scan.json、cryptid_census.txt、anti_debug_apis_all.txt、kw_all_binaries.txt、symbols(syms_*)/strings/scan_/imports_/exports_/sels_ 系列、machometa/ 等）。
- 跨维度冲突已裁决项见文末「附注 A：REFUTED 与修正记录」「附注 B：跨维度分歧裁决」。

---

## 0 样本锚点

| 项 | 值 |
|---|---|
| App | Vinted（FR 变体，flavour=vinted，target_name=FR） |
| bundle id | lt.manodrabuziai.fr |
| 版本 | 26.42.0（build 30260） |
| IPA SHA256 | 20e132535e1eb8234e0e3fb21d24f435589d00def63b6b611197ce95a90d0a45 |
| 解包根 | F:/ProBlemObjectSet/ios_reverser_opus/projects/vinted/ipa/extracted/Payload/Vinted.app |
| 主二进制 | Vinted.app/Vinted，97,734,544 B，arm64 thin（cputype 0x100000C），UUID 403731c7b8a136aabd889422882ec671，314 条 load commands |
| 主二进制加密 | LC_ENCRYPTION_INFO_64 cryptid=1，cryptoff=32768(0x8000)，cryptsize=79,872,000 → __TEXT 代码/字符串为 FairPlay 密文（铁律 R-03 适用） |
| TeamID / application-identifier | 4Y2CNF6C99 / 4Y2CNF6C99.lt.manodrabuziai.fr |
| 签名结构 | CodeDirectory v0x20500 flags=0、23,264 code slots、双 CD（alt CD 为 64B 哈希变体）、CMS wrapper 4,392B @0x5D3093E（anchor: Vinted @ 0x5ADF4F0 LC_CODE_SIGNATURE dataoff=95,286,512）；CodeResources files2=1,700、rules2=199 |
| 动态验证设备 | **iPhone 7 Plus**（用户 2026-11-04 指令「就使用iPhone 7 Plus就好了」；本报告纯静态未触设备；§6/§8 网络栈结论按该机 iOS 15.8.8 假设） |

---

## 1 Mach-O/加密矩阵

### 1.1 总量与 cryptid 分布（CONFIRMED，含跨维度计数裁决）

- 全包 Mach-O 镜像 **190 个** = 主二进制 + 2 个 PlugIns appex（共 3 个 MH_EXECUTE）+ 186 个 MH_DYLIB framework + 1 个 libswiftCompatibilitySpan.dylib（Swift ABI 兼容 shim）。
- **cryptid=1（FairPlay 加密）：189 个**——含主二进制、全部 3 个 MH_EXECUTE、全部 186 个 framework。唯一例外：libswiftCompatibilitySpan.dylib（cryptid=0，cryptoff/cryptsize=16384，169KB；仓库标准工具 tools/inspect_macho.py 解析成功；可读区仅 apple CRL/OCSP URL，无 SDK 域名、无风控面）。
  - 计数裁决：macho-inventory 维度报「189 文件 100% cryptid=1」（其扫描未计入 shim）；registration-chain/sdk-network-map 报 190（其中 1 个解析异常/明文）。裁决后统一为 **190 总数、189 加密、1 shim 明文且无价值**。
- 零 fat archive、零框架缺二进制、零解析错误（除 shim 在自建解析器下的截断记录）。
- **R-03 因此适用于全部 189 个加密镜像**：任何镜像的 __TEXT 代码/字符串/常量表静态不可读；仅 header/load commands/__LINKEDIT/crypt 区外 __DATA 可用。
- 密文真实性抽验：主二进制/VintedAPI/EventBuilder 密文窗口可打印率 38.3%/37.8%/38.2%、零字节率 0.3-0.4%（随机密文特征，对照 __LINKEDIT 区 50-75%）；DataDomeSDK 加密区目标字符串零命中。
- 微小保留（复核修正）：各框架加密区未覆盖 __TEXT 尾部 [crypt_end, __TEXT_end) 约 0x4000-0x8000B——但实测方法名/串表仍不可读，不改变结论。
- anchor（单例）：Vinted.app/Frameworks/VintedAPI.framework/VintedAPI cryptoff=16384 cryptsize=606208 cryptid=1（__TEXT 0x4000-0x98000 全密文）；Vinted.app/Vinted crypt=[0x8000,0x4C34000)。

### 1.2 cryptoff 分组（CONFIRMED）

| cryptoff | 镜像 |
|---|---|
| 32768 | Vinted（主二进制）、OMSDK_Ogury、OMSDK_Pubmatic、OMSDK_Pubnativenet |
| 16384 | 其余全部 185 个加密 framework + 2 appex |

### 1.3 风险/签名面框架（全部加密，行为为候选级）

FingerprintPro（设备指纹）、DataDomeSDK（反爬）、BotSignalsSDKContract + AdjustSigSdk/AdjustServiceContract（bot 信号/签名）、ATOM（=com.verve.ATOM 3.9.0 Verve 风控，见附注 B-2）、AppHarbrSDK（广告反欺诈）、AppHealthLogs/EventBuilder/MetricsTracker/VintedAnalytics（遥测）、FaceTecSDK + OndatoSDK（KYC/活体）、FullStory（会话回放）、Adyen3DS2（支付设备绑定）、SecurityContract/PterodactylContract/VintedSafetyContract/VintedOfflineVerificationContract（Vinted 契约）。

SC_Info/Manifest.plist SinfReplicationPaths 189 条（anchor: Vinted.app/SC_Info/Manifest.plist）；SC_Info 共 7 文件（sinf 1,072B + supf/supp/supx/v4.supp/v5.supf 624-625KB 级）。

### 1.4 最大 20 个镜像（CONFIRMED，来源 macho_inventory.json）

Vinted 97.7MB；VintedKMPUmbrellaImplementation 16.9MB；EventBuilder 9.8MB；InMobiSDK 7.1MB；FaceTecSDK 7.1MB；VintedAnalytics 6.5MB；HyBid 5.6MB；AppLovinSDK 5.5MB；AppHarbrSDK 5.0MB；OTPublishersHeadlessSDK 4.2MB；FBSDKCoreKit 4.0MB；AppLovinQualityService 3.7MB；ATOM 3.4MB；VungleAdsSDK 3.4MB；FingerprintPro 3.3MB；BloomKit 3.1MB；FullStory 2.8MB；OndatoSDK 2.8MB；MetricsTracker 2.7MB；VintedUI 2.5MB。

完整 189 行加密清单：artifacts/static/macho_inventory.json 与 macho-inventory.md。

---

## 2 bundle 信任面要点

### 2.1 entitlements（CONFIRMED；anchor: Vinted @ 0x5BC299B，__LINKEDIT superblob slot 0x0005 / 0xfade7171，entitlements-xml blob 完整解出）

- **App Attest 生产环境启用**：`com.apple.developer.devicecheck.appattest-environment=production` + `app-attest-opt-in=["CDhash"]`（CDhash 白名单式 opt-in）。同在 `aps-environment=production`。
- keychain-access-groups：`4Y2CNF6C99.com.vinted.keychain-group`；application-groups：`group.lt.vinted.vinted`（主 App 与两个通知扩展共享；扩展 entitlements 仅 app-group+team+appid 三键，无 aps/attest）。
- associated-domains：30 域 ×3 前缀（applinks/webcredentials/activitycontinuation）——含 Adjust 追踪域 `4uwb.adj.st`、links.vinted.com、clicks.vinted.org 与 24 个 www.vinted.<cc> 国家域。
- Apple Pay 三 merchant：merchant.com.checkout.api、merchant.lt.vinted.adyen、merchant.mangopay.com.payline.43461661979437.vinted。
- iCloud CloudKit（iCloud.lt.manodrabuziai.fr）+ KVStore、Sign in with Apple（Default）、wifi-info=true。
- slot7 为 DER alt-entitlements（0xfade7172, 3,732B），内容同 XML 版。

### 2.2 Info.plist 明文风控/归因配置（CONFIRMED；anchor: Vinted.app/Info.plist 键，字节偏移见 §6.1）

- `DataDomeKey=E6EAF460AA2A8322D66B42C85B62F9`（键@0x145/值@0x163）、`DataDomeProxyEnabled=true`、`DataDome={AdvancedSignalsCollection:true}`。
- Adjust：`adjust_io_app_token=pcgdb27s4cgu` + 12 个事件 token。
- Braze：`braze_sdk_key=5685214b-6f75-4732-bd94-c521a0c989ff`（键@0x735A/值@0x737C）、`braze_sdk_endpoint=sdk.fra-01.braze.eu`（键@0x76FA/值@0x7721）。（原始 0x76A6/0x76DA 偏移系错位，已修正，见附注 A-8。）
- 全部自有 API 域（见 §6.1）、`keychain_service=VintedFR`、`url_scheme=vintedfr`、`app_portal=fr`、`default_iso_locale=fr-FR`。
- AdMob AppID=ca-app-pub-9352908118046422~1369826540（GADIsAdManagerApp=true）；GA4 四默认同意开关全 true。
- `NSPrivacyTrackingDomains` 4 域（ep1.facebook.com、eu.klarnaevt.com、oi-ow.pubmatic.com、server.pubnative.net）在 Info.plist 而非 xcprivacy（app 级 PrivacyInfo.xcprivacy 无 NSPrivacyTracking/CollectedDataTypes，仅 4 类 required-reason API：SystemBootTime 35F9.1 / FileTimestamp C617.1 / UserDefaults CA92.1 / DiskSpace E174.1）。

### 2.3 SDK 版本锚点（CONFIRMED；anchor: 各 Frameworks/<X>.framework/Info.plist CFBundleShortVersionString；全量 187 框架见 framework_versions.json）

DataDomeSDK(co.datadome.sdk) 3.1.0、FingerprintPro(com.fingerprintjs) 2.17.2、FaceTecSDK 9.7.92、OndatoSDK 3.5.2、Adyen3DS2 2.4.4、KlarnaMobileSDK 2.12.0（4 组件）、OneTrust OTPublishersHeadlessSDK(com.onetrust.OTPublishersHeadlessSDK) 202609.1.0、AppHarbr(GeoEdge) 1.38.0、FullStory 1.73.1、ATOM(com.verve.ATOM) 3.9.0、AdjustSigSdk(com.adjust.sdk.sig) 1.0（壳）。
无动态框架（静态链入加密主二进制，版本静态不可得）：Incognia（3 个 bundle 仅 Info.plist/PrivacyInfo）、Adjust 核心（位置实为 unknown，见附注 A-6）、Adyen 核心、GoogleMobileAds 核心。

### 2.4 权限与后台模式（CONFIRMED；anchor: Info.plist 70 键全量枚举）

仅 6 条 usage description（camera / FaceID / locationWhenInUse / photoLibrary + add / userTracking）；无麦克风/通讯录/健康。UIBackgroundModes 仅 fetch+remote-notification。PHPhotoLibraryPreventAutomaticLimitedAccessAlert=true。SKAdNetworkItems=192 家。URL scheme 面：自定义 scheme vintedfr + fb502159173164171 + com.googleusercontent.apps.370947398364-…；LSApplicationQueriesSchemes 30 项（含第二 Google client、vinted 家族 vintedfr/uk/us/kids/sb*/vv/mm/md/kk/mk/sbmk）。

### 2.5 Firebase 定位锚点（CONFIRMED；anchor: GoogleService-Info.plist）

PROJECT_ID=vinted-1041、DATABASE_URL=https://vinted-1041.firebaseio.com、GCM sender 370947398364、GOOGLE_APP_ID=1:370947398364:ios:31d2e4a9f4d80842、API_KEY=AIzaSyDrt-…、IS_ADS_ENABLED=true / IS_ANALYTICS_ENABLED=false。

---

## 3 检测面矩阵（SDK × 技术 × anchor × 复核状态）

| # | SDK/组件 | 检测技术（候选级，消费代码在密文） | anchor（相对 Vinted.app） | 复核 |
|---|---|---|---|---|
| D1 | InMobiSDK | **最完整越狱+注入检测表**：路径 /var/jb/、/var/lib/cydia、/etc/apt、/bin/bash、/bin/sh、/usr/sbin/sshd、/usr/bin/ssh、/jb/lzma、/var/binpack、/var/log/apt；dylib 名单 cydiasubstrate/mobilesubstrate/substrate/substitute/libhooker/tweakloader/**ellekit**/**shadow**；配置键 simulatorEnabled/jailBrokenEnabled。对 palera1n/ellekit 环境直接命中名单 | Frameworks/InMobiSDK.framework/InMobiSDK + 0x52DD20(/var/jb/, __DATA __data)、0x52E2A0(ellekit)、0x56C7EF(jailBrokenEnabled)、0x56C7D7(simulatorEnabled) | CONFIRMED |
| D2 | 主二进制未归属 C/Swift 库 | 两簇越狱路径 C 字符串数组（/usr/sbin/sshd+/bin/bash；/bin/bash+/usr/sbin/sshd+/etc/apt）；簇A 邻域 analytics 串、簇B 邻域 Unity Ads/广告串 | Vinted + 0x5606DB0-0x5606DD0 与 0x562FB50-0x562FB70 (__DATA __data，crypt 区外) | CONFIRMED |
| D3 | mParticle（静态链入主二进制） | 越狱状态采集上报族：kMPDeviceCydiaJailbrokenKey、jailbrokenInfo()->[AnyHashable:Any]、MPUploadDeviceInfo、MPRequestSigningTarget/MPIHasher 签名族 | Vinted + 0x57DFE78、0x57FD853、0x57790BE(mParticleSdkVersion)，__LINKEDIT | CONFIRMED |
| D4 | 主二进制未归属检测 C 库 | 导出 C 函数簇：**is_jailbroken()** + rot13/javascript_safe_create/log_browser_session_data/time_interval_for_uievent/generate_dynamic_subclass/is_iphone_x_compatibility_mode/get_motion_data（浏览器会话记录+动态子类生成，检测型库；邻域 GAD/Firebase/nanopb/zip 名字区，归属未定） | Vinted + 0x59A3599(is_jailbroken)，__LINKEDIT；同簇函数 ±500B 内 | CONFIRMED（归属 open） |
| D5 | DataDomeSDK 3.1.0 | swizzle NSURLSession（+load / ddm_swizzleMethods / method_exchangeImplementations）；信号面 = Battery/Device/Screen/Network/Process SignalProvider + GestureRecognizer；getsectiondata 读自身 section + dyld 镜像枚举 + fopen/uname/dlsym；自我 Mach-O 解析（section 名表在 __TEXT 头部 LC 区 @0x108-0x748） | Frameworks/DataDomeSDK.framework/DataDomeSDK + 0x4094(+load)、0x40C4(ddm_swizzleMethods)、0x37FFF-0x38060(oslog 模板) | CONFIRMED |
| D6 | 否定性：经典反调试 | 190 个 Mach-O 导入普查：**零** ptrace/task_for_pid/csops 导入（PT_DENY_ATTACH 导入级不存在）；_abort/_dlsym 为 Swift 运行时普遍噪声；运行期 dlsym 解析路径不可静态排除 | artifacts/static/anti_debug_apis_all.txt | CONFIRMED |
| D7 | sysctl 导入者（反调试/机型查询两用候选） | _sysctl：AdjustSigSdk/FaceTecSDK/FingerprintPro/FullStory/InMobiSDK/AppLovinSDK/MetricsTracker/OpenWrapSDK/FBSDKCoreKit/主二进制；_sysctlbyname 另含 VintedKMPUmbrellaImplementation/AppLovinQualityService/DTBiOSSDK；主二进制另导入 _getppid/_dlopen/_dlsym | anti_debug_apis_all.txt | CONFIRMED（用途候选级） |
| D8 | 主二进制 + EventBuilder（首方） | **注册代理检测**：主二进制导入 _CFNetworkCopySystemProxySettings/_kCFNetworkProxiesHTTPProxy/_kCFNetworkProxiesProxyAutoConfigEnable（系统代理+PAC）；EventBuilder 首方事件 UserRegistrationLatencyBasedProxyDetectionExtra(anonId/requestId/asn/proxyType/latencyDelta/source) 挂用户注册链 | Vinted + 0x5706CE7(导入名)；Frameworks/EventBuilder.framework/EventBuilder + 0x756A77(构造子)、0x81C7B2(类型符号) | CONFIRMED |
| D9 | Incognia（静态链入主二进制） | 三 bundle 无 Mach-O；组合根将 dataDome/incognia/pterodactyl/logger 同参注入；IncogniaProtectionFeatureFlag 功能开关；EventBuilder 携带 incogniaRiskAssessment/Status/Reasons/Evidence/Signals/DeviceId/InstallationId/PolicyId(+requestKey) 风险字段 | Vinted + 0x57BF88E(组合根 init)、0x57C0191(IncogniaProtectionFeatureFlagV)；Incognia_*Wrapper.bundle（零可执行）；EventBuilder __LINKEDIT @0x72E51E-0x72E605 | CONFIRMED（偏移已修正，附注 A-7） |
| D10 | SecurityContract + 主二进制（首方保护链） | ProtectionProtocol/ProtectionInformation/ProtectionGenerateAppVerificationResult；主二进制实现 generateAppVerification(request:taskId:) async 两处（App 验证/挑战生成流程，疑 DataDome 后端联动）；BotSignalsSDKContract.InteractionPipeline 注入 makeInteractionPipeline 组合根 | Vinted + 0x57BFAD9 与 0x57DACBB 区(generateAppVerification)、0x585A9D1(组合根) | CONFIRMED（medium，联动对象密文不可证） |
| D11 | AdjustSigSdk 1.0 | **反模拟器检测族**（XOR 0x15 混淆串：simulator framebuffer framework / hid system manager / shared resources directory / udid / version info）；锚定-only 硬证书 pinning（SecTrustSetAnchorCertificatesOnly + SecTrustSetVerifyDate 固定时间 + 内置证书 SecCertificateCreateWithData） | Frameworks/AdjustSigSdk.framework/AdjustSigSdk @0x1D61E0-0x1D64D0(k=0x15)；imports _SecTrustSetAnchorCertificatesOnly 等 | CONFIRMED（修正后，附注 A-3） |
| D12 | 模拟器检测（他处） | +[ALUtils isSimulator]（AppLovin）、+[POBAppInfo isSimulator]（OpenWrap）、InMobi simulatorEnabled；全包可读区 i386/x86_64 路径串零命中 | Frameworks/AppLovinSDK.framework/AppLovinSDK + 0x4402D4；Frameworks/OpenWrapSDK.framework/OpenWrapSDK + 0x17B036；InMobiSDK + 0x56C7D7 | CONFIRMED |
| D13 | AppHarbrSDK 1.38.0 (GeoEdge) | Core.NSProtocolInterceptor 类 + InterceptorBasedValidator 协议（NSURLProtocol 拦截式广告验证）——对本地代理/抓包构成干扰源；另持 31 个 SDKVersionProvider | Frameworks/AppHarbrSDK.framework/AppHarbrSDK + 0x4510EF(类符号，串延至 0x451112)、0x45C988(协议) | CONFIRMED（偏移已修正） |
| D14 | 否定性：反 Frida | 全部 190 二进制可读区零 Frida 专用字符串（frida/gum/linjector/cynject/27042/re.frida 无真实命中）；dyld 镜像枚举导入（主二进制 _dyld_image_count/_dyld_register_func_for_add_image、DataDome 同）为注入检测候选；静态零证据不排除运行期/服务端检测 | artifacts/static/scan_*.txt、kw_all_binaries.txt、imports_Vinted.txt | CONFIRMED |
| D15 | FingerprintPro 2.17.2 | 导入 _CFNetworkCopySystemProxySettings（系统代理读取）；invalidProxyIntegrationSecret/Headers APIError 枚举（服务端代理集成语义） | Frameworks/FingerprintPro.framework/FingerprintPro + 0x30CD7A(导入名)、VERSION=2.17.2 | CONFIRMED |
| D16 | FaceTecSDK 9.7.92 | SPKI/公钥型 pinning 候选（SecTrustEvaluate+SecPolicyCreateSSL+SecCertificateCopyPublicKey+SecKeyCopyExternalRepresentation 导入；证书锚点在密文未证） | Frameworks/FaceTecSDK.framework/FaceTecSDK undefined 符号表 | 单源（medium） |

**检测面综合判读**（静态层）：无经典 PT_DENY_ATTACH 反调试、无 Frida 专用名单；「检测严重」的静态可解释来源 = 越狱文件/hook 库名单检测（InMobi 表 + 主二进制两簇数组 + mParticle + is_jailbroken 库）+ DataDome 客户端信号/服务端网关 + 注册代理检测（D8）+ AppHarbr/URLProtocol 干扰面。均为候选级，未做运行期验证。

---

## 4 冷启动注册链候选骨架（符号级，全部候选）

骨架（箭头为符号级 seam，非已证数据流）：

1. **静态配置装配**（CONFIRMED）：Info.plist VintedConstants（43 键，见 §6.1）→ `ConfigurationManager.configure(applicationURLScheme:localizedErrorProvider:logger:keychain:)`（keychain 参数=工厂 existential）→ `APISession.set(token:apiDomain:tokenGatewayURL:edgeAPIGatewayURL:sseGatewayURL:)`（5 参中 4 个 URL 与 plist 四键一一对应：api_domain/api_gateway_url/edge_api_gateway_url/sse_gateway_url）。
   anchor: Vinted __LINKEDIT `_$s9VintedAPI20ConfigurationManagerC9configure…`、`_$s9VintedAPI10APISessionC3set5token9apiDomain0F10GatewayURL014edgeAPIGatewayI003ssehI0…S4StF`。
2. **匿名会话候选**（附注 A-4，原「默认 Anonymous」断言 REFUTED）：`APISession.current` 单例存在 `sessionUser:SessionUser` 协议属性；`VintedAPI.AnonymousV` 遵从 SessionUser（conformance witness 符号级实证）；「冷启动默认值=Anonymous、无网络即本地匿名会话」为运行期断言，无符号级连接证据，降级候选。anchor: `_$s9VintedAPI9AnonymousV0A11APIContract11SessionUserAAWP` 等。
3. **匿名 token 获取腿**（CONFIRMED）：`fetchTokenIfNeeded(completion:)` → PublicTokenProvider(APITokenProviding, struct) + TokenFetchService(TokenFetching, struct) → 协议扩展 `provideToken(for:apiGatewayURL:) async throws`（目标 host 即 api_gateway_url=api.vinted.com，命名级推断）；`fetchPublicTokenUsingGatewayForLogout` 为登出重取公共 token。端点路径密文不可读。anchor: fetchTokenIfNeeded@91,072,107、provideToken 扩展@91,077,044、fetchPublicTokenUsingGatewayForLogout@91,072,276（主二进制 __LINKEDIT 十进制偏移）。
4. **token 结构与生命周期**（CONFIRMED）：`TokenPayloadDecoder.decode(payloadOf:)->[String:Any]`（JWT 类 payload 解码，静态工厂）；`OAuth2Handler(supportedURLs:token:minTokenDuration:tokenService:tokenRefreshService:tokenRevokeService:localTime:)` 以 AdapterLogic+RetrierLogic 双角色；`receiveIssuedToken` 从响应捕获新签发 token；RefreshCredentials/APITokenRefreshing/RevokeTokenService/OAuthGrantType 构成刷新/撤销族。anchor: decode@91,078,659、init@91,074,575、receiveIssuedToken@91,074,799、双 witness@91,074,866/91,074,912。
5. **设备标识层**（CONFIRMED）：`VintedAuthorizationContract.DeviceIdentifierProviding` 协议入口；主二进制导入 DCDevice(DeviceCheck)@91,412,432、ASIdentifierManager(IDFA)@91,419,231、UIDevice@91,414,415、NSUUID@91,415,682、CFUUIDCreate@91,265,198；MetricsTracker msgSend 实证 currentDevice/identifierForVendor/systemName/operatingSystemVersion（选择器绑定符号@2,345,664-2,346,963）。IDFV/IDFA/DeviceCheck 三源静态集成存在。第三方指纹：FingerprintPro getVisitorIdResponse→visitorId、DataDome Configuration(clientKey:origin:)（参数序以符号为准）。
6. **服务端驱动配置**（CONFIRMED，字段数 28-29 词替换歧义）：`SystemConfiguration` memberwise init 全字段（hostName、domainNames 域名清单、adevenTracking、appstoreAppId、localeConfig、paymentsConfig、urls=WebUrls(33 URL)、registrationRealEmailRequired、cookieConsentVersion、timeZone 等）；`ActiveSystemConfiguration` 协议 + `didUpdateActiveSystemConfiguration` NSNotification——配置响应本身下发域名路由表（命名级解读）。anchor: init@91,063,131、WebUrls init@91,064,446、通知@91,064,083。
7. **域故障切换**（CONFIRMED）：DomainProvider(primary:fallback:)@91,075,583 + DomainFailover(domainProvider:configuration:storage:logger:)@91,075,154（Adapter+Retrier 双 witness@91,075,327/91,075,378）+ UserDefaultsDomainFailoverStorage(defaults:appVersion:)@91,080,093——回退状态持久化 UserDefaults；Networking 框架 ObjC 类 DomainFailoverSessionDelegate@213,162；PlatformMergeGlobalLockHandler(onReceiveGlobalLock:)@91,079,729 以 Retrier 处理服务端全局锁。（「ResponseAdapter 角色」未在符号直接证实。）
8. **请求构造**（单源）：`Route(hostTarget:site:endpoint:gatewayEndpointPrefix:method:params:httpHeaders:responseKeyPath:requestManager:logger:)`——hostTarget/site 枚举路由+网关前缀机制；APIV2.endpoint 静态 URL + APIV2.processEndpoint(String,String)->String；DefaultSiteResolver(centralBaseURL:edgeBaseURL:)。HostTarget/Site case 名与 endpoint 字面量=密文缺口。
9. **登录/会话收口**（单源）：`APISession.login(with:OAuthCredentials, success:User, failure:APIError)` → `updateSessionUserWithToken(user:token:)` → `SessionIdentitySyncing`（configure(identitySync:) 注入）——匿名↔登录态身份同步 seam；`User(identifier,anonId,…,anonymous)` 前两参数与 anonymous 标签逐字保留。
10. **存储腿**（单源/medium）：Keychain service=VintedFR + 主二进制导入 SecItemAdd/Update/Delete/CopyMatching + kSecClassGenericPassword + kSecAttrService + kSecUseDataProtectionKeychain + 4 种 ThisDeviceOnly/AfterFirstUnlock accessibility（被持久化对象是 token/凭据属推断候选）；UserDefaults：VintedStorage.UserDefault property wrapper + msgSend standardUserDefaults/setObject:forKey:（key 名密文）；Cookie 腿（medium）：NSHTTPCookieStorage/NSHTTPCookie/URLRequest.httpShouldHandleCookies 导入，web cookie 与原生 token 并存候选，cookie 名密文。
11. **注册链事件面**（CONFIRMED，偏移已修正附注 A-5）：EventBuilder __LINKEDIT 字段实证 anon_id@6,776,248、user_anon_id、old_anon_id@6,880,044(串本体 6,880,046)、device_id@6,807,093(6,807,094)、user_agent@6,995,922、denied_user_agent@6,915,645(6,915,646)、paired_device_id；UserOpenAppExtra{anon_id,user_id}（簇@6,856,215-6,856,285）；主二进制 `userRegisterSuccess(type:cfScore:cfScoreThreshold:deniedUserAgent:)`@91,024,310（携带反爬评分）、`registrationFormBehaviour(…fingerprint:countryCode:…)`@91,039,807。
12. **平行腿**（单源）：status_check_url=vintedapp.com/index.json 对应 SystemStatusAnnouncing 协议；GOFeatureFlag ObjC 类（GoFeatureFlagProvider/GoFeatureFlagAPI/DataCollectorManager）→ relay flags.svc.vinted.com/ios；FeatureFlagsExposure TrackingConfiguration(source:endpoint:appVersion:portalCode:deviceModel:)；MetricsTracker HeaderAppendingURLProtocol（NSURLProtocol 子类 + setProtocolClasses + AuthTokenProviding）——向全会话请求追加 header 的候选机制，header 名不可读。

**字段级未逆清单（10 项，全部因 FairPlay 密文；anchor: Vinted/VintedAPI __TEXT 密文区，例 VintedAPI __cstring 0x852A0-0x86A04 在密文 [0x4000,0x98000) 内）**：①全部端点路径 ②HTTPHeader 枚举 case/x-* 头名（除 X-Session-Id/X-Upload-Form 两个 __DATA 明文例外）③UA 模板 ④keychain account ⑤UserDefaults key ⑥DataDome origin 值（clientKey 已明文）⑦FingerprintPro apiKey/region URL ⑧HostTarget/Site case ⑨OAuth grant 参数与 token payload 字段 ⑩cookie 名。

---

## 5 签名/白盒候选与 ①②③ 预分类表

分类口径：①客户端纯算 / ②设备指纹或硬件（(B)=不可导出硬件密钥）/ ③服务端下发透传。全部为静态预分类，未经动态验证。

| 字段/产物 | SDK | 来源初判 | anchor | 动态验证 hook 建议 |
|---|---|---|---|---|
| x-datadome 请求头 | DataDomeSDK 3.1.0 | **①纯算 × ②信号输入**（内嵌自研候选：213 个 import 零系统加密符号；运行期 dlsym 解析不可静态排除） | DataDomeSDK imports 表（syms_DataDomeSDK.txt）；clientKey=Info.plist DataDomeKey@0x145（明文已知） | 系统层 SSL_write 出网捕获 x-datadome 值 → 回溯生成点；配合 getsectiondata/dlsym 断点定位自解析载荷 |
| Adjust SDK Signature（adj_signing_id/secret_id，WS 协议） | AdjustSigSdk 1.0 | **①客户端纯算**；拒签条件=②环境信号 | __DATA 混淆串表：握手模板@0x1D5370-0x1D53FB(k=0x1D，含 Sec-WebSocket-Key: u4Jxrs89fdotltD1BsUTfg==)、adj_signing_id@0x1D60B0(k=0x2A)、secret_id@0x1D6AA8(k=0x0F)、证书 OID 表@0x1D5560(k=0x4F)；imports CC_SHA1 流式+SecKeyVerifySignature | hook 明文 import stub：_CC_SHA1_Update/_SecKeyVerifySignature + raw socket _send/_recv 捕获 WS 帧 |
| visitorId | FingerprintPro 2.17.2 | **③服务端识别结果透传**（API 形态推断：getVisitorId completion 取 String）；响应/配置信封解密=①（ECIES X963-SHA256+AES-GCM、ChaChaPoly/AES.GCM.open、SHA256） | FingerprintPro 导出符号 getVisitorId(_:timeout:completion:)；__DATA 置换表样块@0x2DEEA0 起 | hook getVisitorIdResponse/完成回调；或 SSL 层按 fpjs 域（域名密文未知）过滤 |
| Vinted 自有请求签名 | 主二进制（VintedAPI/Networking/NetworkingUtils/SecurityContract 四框架零加密 import） | **①客户端纯算候选**（实现体密文） | Vinted imports _CCHmacInit/Update/Final、_CCCrypt、_CC_SHA1..512、_SecKeyCreateSignature/VerifySignature、SecItem CRUD、CryptoKit 全家 | attach 后 hook CCHmacUpdate/CCCrypt/SecKeyCreateSignature + backtrace 归因调用链 |
| SecureEnclave P-256 签名 | 主二进制（CryptoKit import） | **②(B) 硬件绑定候选**，业务用途未知 | `_$s9CryptoKit13SecureEnclaveO4P256O7SigningO10PrivateKeyV9signature3for…`（__LINKEDIT）+ SecureEnclave.isAvailable | hook SecureEnclave.isAvailable 与 signature(for:)；若业务真用 SE 签名→按总原则转设备 oracle 路 |
| X-Session-Id / X-Upload-Form 头 | 主二进制 | **③会话/流程透传候选** | Vinted __DATA @0x5456F50 / @0x553BC90（crypt 区外明文） | SSL_write 层直接读值即可，无需逆生成 |
| 匿名 token / OAuth2 | VintedAPI | **③服务端下发**（含刷新/撤销） | OAuth2Handler/TokenPayloadDecoder/VintedSessionStorage 类图符号（VintedAPI locals） | hook receiveIssuedToken 时机点或直接在响应侧收集；JWT payload 本地可解 |
| cfScore（注册反爬评分） | EventBuilder（首方） | **③服务端评分透传候选** | 主二进制 userRegisterSuccess(type:cfScore:cfScoreThreshold:deniedUserAgent:)@91,024,310 | 注册接口响应侧（SSL_read）收集；cfScoreThreshold 判定在客户端密文 |
| ATOM 行为信号 | ATOM(com.verve.ATOM 3.9.0, Verve) | **②设备信号采集器（非签名器）**：加速度/手势/亮度/电池→明文 SQLite→CoreML 匹配→上送 | Atom-prod/Atom.db（vrv_atom_* 全 schema 明文）；__LINKEDIT 无主区 [0x2E0000,0x31A8C0) 函数名残留（saveAccelerometerSignal@0x310551、ATOMMLModelMatcher@0x3103DE） | hook saveAccelerometerSignal / _DNSServiceQueryRecord；Atom.db 可直接读采集态 |
| Incognia 风险字段 | Incognia（静态链入主二进制） | **②位置/设备信号 → ③服务端评估透传候选** | EventBuilder __LINKEDIT @0x72E51E-0x72E605（8 字段+requestKey）；主二进制 IncogniaConfigured@92,011,072 等 | SSL 层定位 incognia 域（静态 unknown）；hook EventBuilder 对应 init |
| DataDome clientKey | Info.plist | **静态常量（已明文，无需逆）** | Info.plist:DataDomeKey 键@0x145/值@0x163 | 无 |
| 白盒/密码学常量表 | 未知 | 明文区全扫描**零命中**（AES S-box/逆S-box、SHA K 表、MD5 T、CRC32、ChaCha sigma、DER P-256、RSA e=65537 唯一候选复核为巧合）；白盒表若存在必在加密 __TEXT | plain_scan.py 输出（0 命中）；whitebox/Arxan/Promon 等关键词明文无命中 | 需先砸壳再判定 |

---

## 6 SDK → 域/网络栈结论

### 6.1 自有端点全表（CONFIRMED；anchor: Info.plist VintedConstants，明文）

| 用途 | 值 | anchor（Info.plist 字节偏移，键位置） |
|---|---|---|
| token 网关 | api.vinted.com | api_gateway_url@0x7C5E（值@0x7C82） |
| 主 API 域 | www.vinted.com | api_domain |
| FR failover | www.vinted.fr | api_failover_domain@0x7275 |
| edge 网关 | api.edge.vinted.com | edge_api_gateway_url |
| SSE | sse.vinted.com | sse_gateway_url@0x7F65 |
| core | core.vinted.com | core_api_domain |
| CDN | static-assets.vinted.com | cdn_url |
| 特性开关 relay | flags.svc.vinted.com/ios | feature_flags_relay_proxy@0x79C8 |
| 状态页 | vintedapp.com/index.json（+status_content_url=index.html） | status_check_url |

### 6.2 第三方已知域（资源明文实证）

- Braze：sdk.fra-01.braze.eu（Info.plist@0x76FA/值@0x7721）。
- Adjust consent 8 域（含 consent.eu.adjust.com@AdjustSdk_AdjustSdk.bundle/PrivacyInfo.xcprivacy 0x1FB=507）。
- Klarna：eu.klarnaevt.com/naz.klarnaevt.com（KlarnaCoreWebView.framework/MessageBridge.js）；js.klarna.com/login.klarna.com（KlarnaCore.framework/config.json）；x/z.klarnacdn.net、s3.int.klarna.net、frontend-event-router-eu…c2c.klarna.net；eu.klarnaevt.com 由 KlarnaMobileSDK.framework/PrivacyInfo.xcprivacy 声明为 tracking domain。
- Amazon DTB（VD_Amazon 包装）：e7dv6y8g3a.execute-api.us-west-2.amazonaws.com/Beta/echo + c.amazon-adsystem.com / video-player.aps.amazon-adsystem.com / dl.amazon.com / prod.tahoe-analytics.publishers.advertising.a2z.com（aps_mobile_client_config.json + dtb-m.js）。
- 追踪域（Info.plist NSPrivacyTrackingDomains）：ep1.facebook.com、eu.klarnaevt.com、oi-ow.pubmatic.com、server.pubnative.net。
- **静态 unknown**：DataDome、FingerprintPro、Incognia、Firebase 上报、OneTrust、ATOM、FullStory（仅 help.fullstory.com 文档链接）等第三方 API 域名（均在密文 __TEXT）。

### 6.3 网络栈判定

1. **主通道=NSURLSession 系统栈**（CONFIRMED）：约 40 个有网二进制全部以 NSURLSession 为主；无任何二进制链接 libboringssl/libcurl/cronet/quiche/nghttp2（190 个 dylib 列表核对）；无 _nw_connection_create 导入——nw_path_monitor* 仅主二进制/OpenWrapSDK 连通性监测，**nw_* 数据面钩子不必要**。
2. **三条自建 TLS/_socket 路径绕开系统 libboringssl**（CONFIRMED）：
   - a) VintedKMPUmbrellaImplementation（16.9MB）静态内嵌 SwiftNIO-ssl BoringSSL 并 **导出** _CNIOBoringSSL_SSL_read/_SSL_write（strtab @0xDA9964/0xDAA9AD；defined n_value 0x45AF60/0x45B34C）；同框架 io.ktor.client.engine.darwin 249 处符号——NIO 与 Darwin **双引擎并存**，分工需动态区分。
   - b) 主二进制导入 Secure Transport C API（_SSLRead/_SSLWrite/_SSLCreateContext/_SSLSetIOFuncs/_SSLHandshake）+ raw socket（_socket/_connect/_bind/_poll）+ getaddrinfo + 链接 libresolv.9——**全包唯一 SSLRead 导入者**；调用方在密文无法归因（候选：Incognia/遗留代码）。
   - c) AdjustSigSdk 裸 TCP socket（_socket/_connect/_send/_recv/_setsockopt）承载 WS 签名通道。
3. **DNS 特例**（CONFIRMED）：ATOM 用 dnssd（_DNSServiceQueryRecord/_DNSServiceProcessResult）原始 DNS 记录查询，绕过 getaddrinfo 层；DNS 级取证需覆盖 dnssd。仅主二进制+KMP 导入 getaddrinfo。
4. **WKWebView 流量在 com.apple.WebKit.Networking 进程**（单源，结构性判定）：DataDome 高级信号 WKWebView 面、Klarna WebView、全部广告 WebView 的 App 进程 TLS 钩子看不见，需单独覆盖 WebKit 进程。WKWebView 导入者：DataDomeSDK/Klarna*/FaceTec/Ondato/FullStory/AppLovin*/InMobi/Vungle/Ogury/OpenWrap/HyBid/DTB/Adyen3DS2/AppHarbr。
5. **URLProtocol 干扰面**（单源）：五个组件注册 NSURLProtocol 子类（Networking、MetricsTracker、UITestsKit、FullStory、AppLovinQualityService）+ AppHarbr NSProtocolInterceptor；AppLovin/FingerprintPro/Vungle/KMP 导入 CFNetworkCopySystemProxySettings（代理感知）——MITM 适配与 URLProtocol 注入需防双重捕获。
6. **Pinning**（CONFIRMED）：AdjustSigSdk 锚定-only 硬 pinning（见 D11）；KMP NIOSSL 自有信任根（SecTrustSetAnchorCertificatesOnly+EvaluateAsyncWithError）；FaceTec SPKI 型候选（单源 medium）；FBSDKLoginKit 响应证书校验。
7. **HTTP/3**（单源，low）：唯一信号=主二进制导入 `URLRequest.assumesHTTP3Capable` setter + feature-flag 形态串 'HTTP3AdRequests'@93,715,790；无自建 QUIC 栈；该维度判断 iOS 15.8.8 上 API 不可用→QUIC 概率≈0（此判断未独立复核，运行态默认值未证）。
8. **OndatoSDK 3.5.2** weak-link OpenSSL.framework/OndatoAutocapture/OndatoNFC/OndatoScreenRecorder 均不存在于包内（惰性路径，LC_LOAD_WEAK_DYLIB@0xFA8）；强依赖 FaceTecSDK（单源）。
9. **静态链入主二进制的 SDK 清单**（符号级 CONFIRMED/单源混合）：mParticle+Rokt kit（MPRoktKitImplementation@92,090,284、MPRoktLayout@91,998,347）、Braze（BrazeKit/UI/ContentCardUI/InAppMessageUI 符号族；富推送走 NotificationContentExtension）、Firebase 全家（Core/Installations/RemoteConfig(仅 Interop 符号，最弱)/Crashlytics(FIRCLS)/GDT）、Incognia（见 D9）。**Adjust core 位置=unknown**（主二进制 0 个 AdjustSdk 模块符号；仅 @rpath 链接 AdjustSigSdk.framework + AdjustServiceContract.framework 契约，附注 A-6）。

### 6.4 传输层钩子覆盖/盲区总表（动态设计输入）

| 层/符号 | 覆盖 | 盲区 |
|---|---|---|
| 系统 libboringssl SSL_read/SSL_write | ~40 个 NSURLSession 系栈 SDK（DataDome 上报、Braze、Firebase、OneTrust、ATOM HTTP 腿、Klarna NSURLSession 腿、FBSDK…） | KMP NIO 流量、主二进制 SecureTransport 腿、AdjustSigSdk raw socket、WKWebView 进程、appex 进程 |
| KMP _CNIOBoringSSL_SSL_read/_SSL_write（模块内 defined） | KMP 业务 TLS 明文 | 与 Darwin 引擎的流量分工 |
| Security.framework _SSLRead/_SSLWrite（全包唯一导入者=主二进制） | 主二进制自建 TLS 腿 | 调用方归因（密文）需 backtrace |
| BSD _send/_recv（AdjustSigSdk）、_socket/_connect/_poll（主二进制） | WS 签名通道 + raw 腿 | — |
| dnssd _DNSServiceQueryRecord | ATOM 原始 DNS | — |
| com.apple.WebKit.Networking 进程 | DataDome WKWebView 面/Klarna/广告 WebView | 需对该进程单独授权注入 |
| nw_connection 数据面 | 不存在（仅 nw_path_monitor 连通性） | 钩子不需要 |
| UDP sendto/QUIC | ≈0（iOS 15.8.8 + flag 门控候选，low） | 低优先级 |

---

## 7 未知与下一步

### 7.1 未知清单（按影响排序）

1. **全部端点路径、header 名、UA 模板、keychain account、UserDefaults key、HostTarget/Site case、OAuth grant/payload 字段、cookie 名**——§4 十项密文缺口。
2. DataDome x-datadome 生成算法与 payload 字段名（密文）；origin 值（clientKey 已知）。
3. FingerprintPro apiKey/region URL；visitorId 传输语义（静态仅 API 形态）。
4. Incognia 出网域名与请求结构；Adjust core 代码位置（unknown）；OneTrust/ATOM/Firebase/FB 上报域（密文）。
5. Vinted 自有签名算法体与调用链（import 面已定位主二进制）；SecureEnclave P-256 用途；X-Session-Id 生成方。
6. is_jailbroken C 库簇与两簇越狱数组的 SDK 归属（主二进制 exports-trie 2.55MB 名字区无法从 root 完整重建，walker 仅达 66 名）。
7. KMP NIO vs Darwin 引擎分工；主二进制 SSLRead/raw socket 调用方。
8. HTTP3AdRequests 运行态默认值；FaceTec pinning 锚点域名。
9. DataDome 版本号分歧：3.1.0（两处独立 CONFIRMED，Info.plist 锚点）vs 3.8.5+build.7（crypto-signature 汇总语，无锚点）——以 3.1.0 为锚点级，3.8.5 列未决（附注 B-1）。

### 7.2 下一步（优先级）

1. **最高价值：ios-unpack 砸壳**——189 个镜像全 FairPlay，静态天花板已到；解密后回填端点/字段/白盒表/调用链（judge=jadx 级完整反编译对拍）。
2. 不砸壳的替代路：attach 后 hook 明文 import stub（CC_SHA1_Update/SecKeyVerifySignature/CCHmac 族）+ SSL 层，先拿签名输入流与注册链出网全貌（按 §8）。
3. 动态全链取证按 §8 设计执行（设备=iPhone 7 Plus，用户指定）。

---

## 8 动态全链 hook 设计建议

### 8.0 前置（设备与工具面）

- 设备：iPhone 7 Plus（用户指令；iOS 15.8.8）。注入走项目魔改 frida（coreservd@27045，agent 无 ObjC bridge）→ **全部挂点用纯原生 Interceptor/HWBP；已知类/selector 只能用 runtime C API**。
- 静态已证检测面必须绕开（§3）：InMobi 文件路径/dylib 名单（ellekit/shadow/libhooker 直击本机环境）、DataDome dyld 枚举+getsectiondata 自解析+NSURLSession swizzle、AppHarbr/MetricsTracker/Networking/FullStory/AppLovinQLS 的 NSURLProtocol 注册。**不要再注册 NSURLProtocol、不要再 swizzle NSURLSession 同一方法**——观察一律下沉到 SSL/socket 层，避免双重捕获与行为异变。

### 8.1 spawn 挂起期最小干预（冷启动观察）

1. spawn gating 零号挂钩：pre-main 阶段禁 ObjC → 只挂纯原生 C 符号；零 dylib 注入、零容器内写文件（越狱检测表多为文件存在性检查：/var/jb、/etc/apt、/bin/bash、/usr/sbin/sshd 等）。
2. 挂起期先挂**系统框架层**（无归属歧义、地址可用 dlsym/导出解析）：libboringssl SSL_read/SSL_write、Security _SSLRead/_SSLWrite、BSD send/recv/connect、dnssd DNSServiceQueryRecord。resume 后即可全量旁观冷启动注册链（fetchTokenIfNeeded → api.vinted.com 匿名 token 腿 → SystemConfiguration 下发）。
3. KMP 模块挂点在 dyld 加载 VintedKMPUmbrellaImplementation 后按导出符号 _CNIOBoringSSL_SSL_read/_SSL_write 解析（defined，运行期可 findExportByName）。
4. 主二进制导出 C 符号（is_jailbroken 等）运行期可按导出解析，用于确认检测库归属（只读旁证，不修改返回值，除非该轮明确授权）。
5. Swift 符号（OAuth2Handler/TokenPayloadDecoder/EventBuilder init 等）在密文中静态无函数地址——动态按符号直挂需先砸壳；未砸壳阶段用 SSL 层 + 系统加密原语层替代覆盖。

### 8.2 传输层+网络层观察点清单

| 优先级 | 观察点 | 进程 | 目标 |
|---|---|---|---|
| P0 | libboringssl SSL_read/SSL_write | 主 App（+2 个 appex 各自进程） | 注册链全量 HTTP 明文：匿名 token、SystemConfiguration、DataDome 上报、注册接口与 cfScore 响应 |
| P0 | CC_SHA1_Update / SecKeyVerifySignature（AdjustSigSdk 明文 import stub） | 主 App | SDK Signature v3 输入流 |
| P1 | _CNIOBoringSSL_SSL_read/_SSL_write（KMP 模块内） | 主 App | KMP 业务腿（与 Darwin 分工同时判定） |
| P1 | Security _SSLRead/_SSLWrite + send/recv/connect | 主 App | 主二进制自建 TLS/raw 腿（backtrace 归因调用方，候选 Incognia） |
| P1 | CCHmacUpdate / CCCrypt / SecKeyCreateSignature / SecureEnclave signature(for:)（系统框架挂点） | 主 App | Vinted 自有签名输入；SE 硬件绑定路判定 |
| P2 | DNSServiceQueryRecord | 主 App | ATOM 原始 DNS |
| P2 | com.apple.WebKit.Networking 进程 TLS | WebKit 进程（另行授权） | DataDome WKWebView 高级信号、Klarna、广告 WebView |
| — | nw_connection 数据面 / UDP sendto | — | 不需要（§6.3-1/7） |

### 8.3 在线纪律（沿用项目红线）

- 同一请求同字节总计 ≤3 次（含首次）；先做已覆盖范围离线差分再设计线上对照；探测/真操作两阶段分离；注入异常先排 API/ABI 与对象生命周期，不做检测归因跳步。
- 一切动态结论回填本文件 §4/§5/§6 的候选行，标注证据类型与强度。

---

## 附注 A：REFUTED 条目与修正记录（原命题不采信，修正后事实已并入正文）

1. **registration-chain「APISession.current 默认 Anonymous；无网络时已是本地匿名会话」——REFUTED**。锚点全部真实（conformance witness/单例/属性符号在 __LINKEDIT），但「默认值=Anonymous」是初始值断言，无符号级连接证据（conformance≠默认值），「无网络即本地匿名会话」为运行期行为断言。已降级为 §4-2 候选表述。
2. **sdk-network-map F3「全部 190 个 Mach-O 均 cryptid=1」——REFUTED**（被自身扫描数据反证）：libswiftCompatibilitySpan.dylib cryptid=0。修正为 190 总数/189 加密/1 无价值 shim（§1.1）；「域名只能从资源取证」的方向性对 189/190 成立。
3. **crypto-signature AdjustSigSdk XOR 细节——REFUTED（部分）**：'GET /ws HTTP/1.1' 的 XOR key 实为 0x1D（非 0x10）；'Host: lolcathost' 实际@0x1D53F3（0x1D5396 为 'Connection: Upgrade' 行中部）；'simulator boot time' 串在全键扫描下不存在（虚构引用，真实反模拟器族为 simulator framebuffer framework/hid system manager/shared resources directory/udid/version info@0x1D61E0-0x1D64D0, k=0x15）。其余（adj_signing_id k=0x2A、secret_id k=0x0F、Socket-Version: 13@0x1D53DF 明文、OID 表 k=0x4F、ADJSigner 唯一导出类）复核通过。正文 §5 已按修正值。
4. （并入 1。）
5. **registration-chain EventBuilder 字段 anchor——REFUTED（偏移标注）**：原 0x6776248 等十六进制偏移越过文件末尾（EventBuilder 仅 9,753,712B），实为十进制偏移误加 0x 前缀。修正：anon_id=6,776,248(0x676248)、old_anon_id 本体 6,880,046、device_id 本体 6,807,094、user_agent=6,995,922、denied_user_agent 本体 6,915,646——均在 __LINKEDIT [0x668000,0x94D470)，密文区 [0x4000,0x5C8000) 之外。字符串内容与语义复核全部属实。
6. **sdk-network-map F6「Adjust core 静态链入主二进制」——REFUTED**：主二进制 0 个 AdjustSdk 模块符号；全包唯一 ADJ ObjC 类是 AdjustSigSdk 内 ADJSigner；主二进制仅 @rpath 链接 AdjustSigSdk.framework + AdjustServiceContract.framework（含 Vinted 自有契约符号 AdjustServiceContract、VintedMarketingTrackingContract.AdjustTracking）。AdjustSigSdk pinning/socket 面与 8 个 consent 域部分复核通过。Adjust core 代码位置=unknown。
7. **sdk-network-map F8 Incognia anchor——REFUTED（偏移/位置）**：EventBuilder@0x729AFF 处为无关符号（DeleteAccount/SelectCatalog 系）。修正：SystemIncogniaResultsExtra 字段簇在 Frameworks/EventBuilder.framework/EventBuilder __LINKEDIT @0x72E51E-0x72E605（含 8 字段+requestKey）；主二进制侧 IncogniaConfigured@92,011,072、IncogniaWrapperProtocol@92,012,642、IncogniaProtectionFeatureFlagV@92,012,945（十进制文件偏移）。实质成立。
8. **sdk-network-map F9 Braze key 偏移——REFUTED（偏移）**：braze_sdk_key 键实@0x735A（值@0x737C），原 0x76A6 落在 adjust_io token 区；braze_sdk_endpoint 键实@0x76FA（值 sdk.fra-01.braze.eu@0x7721）。主张实质成立。
9. **sdk-network-map F4 KMP BoringSSL anchor 偏移——REFUTED（偏移）**：原 0xDAF9C4/0xDB09ED 实为 d2i_ASN1_INTEGER/ec_GFp_simple_cmp_x_coordinate。修正：_CNIOBoringSSL_SSL_read 唯一@0xDA9964（defined n_value 0x45AF60）、_SSL_write 唯一@0xDAA9AD（n_value 0x45B34C）。实质主张（内嵌 NIO-ssl、双引擎、动态须补模块内钩子）全部复核成立。
10. **detection-surface「DataDome 自我解析 section 名表在 __DATA」——修正**：实际在 __TEXT 头部 load command 区（sectname 字段 @0x108-0x748）；且「签名=内嵌自研实现」为推断（SDK 自 import _dlsym，运行期动态解析不可静态排除），正文按候选级表述。
11. **detection-surface AppHarbr anchor——修正**：类符号 _OBJC_CLASS_$__TtC4Core21NSProtocolInterceptor 起点为 0x4510EF（原 0x451112 落在串内 +0x23）；协议 InterceptorBasedValidator@0x45C988（原 0x45C9A3 为 +0x1B）。字符串/归属/计数属实。
12. **sdk-network-map F1 附属证据修正**：applinks:links.vinted.com/www.vinted.lt 实际位于 __LINKEDIT 代码签名 entitlements（文件偏移 96,222,358/96,226,377），原写「主二进制 __DATA @0x5BB0A2」落在 FairPlay 密文区内不可能成立；api_failover_domain 键实@0x7275（原 0x7255 同行漂移）、feature_flags_relay_proxy 键实@0x79C8（原 0x79E8 落在值区）。
13. **registration-chain「APISession.set 五 URL 一一对应」——修正**：setter 5 参中仅 4 个 URL 参数与 plist 对应（token 参数非 URL）；keychain 对象=工厂 existential。
14. **registration-chain「VintedConstants 41 键 / cdn」——修正**：实际 43 键；键名为 cdn_url。
15. **crypto-signature「DataDome Configuration(origin:clientKey:)」——修正**：DataDomeSDK 侧 init 符号实为 (clientKey:origin:) 顺序。
16. **crypto-signature「X-Upload-Form 由 URLRequest+VintedAPI 扩展(url:method:headers:body:) 构建」——修正**：该精确符号不存在；实测仅扩展类型符号 URLRequestV9VintedAPIE(@~0xAEDD1) 与反射标签串 '3url6method7headers'(@0xAEB7A)。「请求构建入口」为候选级。

## 附注 B：跨维度分歧裁决

1. **DataDome 版本**：3.1.0（bundle-recon Info.plist 锚点 + detection-surface 复核 + sdk-network-map F2 复核，三处一致）vs crypto-signature 汇总语 3.8.5+build.7（无锚点）。裁决：3.1.0 为锚点级采信；3.8.5+build.7 列未决（可能是 SDK 内自报版本串，砸壳/动态后复核）。
2. **ATOM 归属**：macho-inventory 初判「Vinted 内部模块，用途未知」；crypto-signature 与 sdk-network-map 双重复核确证 bundle id=com.verve.ATOM 3.9.0（Verve 风控/行为信号 SDK，Atom.db vrv_atom_* schema + __LLVM_COV 残留泄露函数名）。裁决：采信 Verve。
3. **Mach-O 总数**：189（macho-inventory 扫描集）vs 190（含 shim）。裁决：190 总数/189 加密（§1.1）。
4. **主二进制 cryptoff**：32768=0x8000，各维一致，无分歧。

## 附注 C：单源未复核条目清单（采信时按候选级）

§4-8/9/10/12（Route 构造、login 收口、UserDefaults/Cookie 腿、status/flags/HeaderAppendingURLProtocol）、§3-D16（FaceTec pinning）、§6.3-4（WKWebView 进程归属，结构性）、§6.3-5（URLProtocol 五组件+代理感知）、§6.3-7（HTTP/3 low）、§6.3-8（Ondato weak-link）、§6.3-9 部分（Firebase RemoteConfig 仅 Interop 符号）。其余未标注者均有 CONFIRMED 复核。
