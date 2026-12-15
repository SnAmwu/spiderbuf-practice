# 快手 iOS 14.8.10 主二进制静态地图（STATIC_MAP）

> 生成: 2026-09-06（静态分析子 Agent）
> 样本: `projects/kuaishou/binary/com_kwai_gif`（重签名包，bundle id 已改 com.jiangjia.gif）
> **绑定校验**: 文件大小 **407,191,168** 字节；LC_UUID **`a7f70c2fb3693d06ae71461d6d46f6f5`**；arm64 (0x0100000C)；所有 RVA = vmaddr − 0x100000000（__TEXT vmaddr=0x100000000）。
> 方法: 纯静态（load command 解析 + ObjC classlist/class_ro/method_list 全量解析 + 字符串段扫描），未进 IDA。
> 中间产物: `projects/kuaishou/artifacts/static/`（macho_info.json / search_results.json / objc_target_methods.json / gate_hits.txt / query2~5_out.txt / anchor_scan_out.txt）

## 0. 结构速览

| 段 | vmaddr | 文件大小 | 说明 |
| --- | --- | --- | --- |
| __TEXT | 0x100000000 | 7,159,808 | 主壳代码 + Swift 元数据 |
| __DATA_CONST | 0x1006d4000 | 29,884,416 | __objc_classlist(388,712B ≈ 48,589 类) / __cfstring |
| __DATA | 0x102354000 | 50,479,104(映射) | __objc_const/__objc_data/KR* 自定义注册节 |
| **__KS_TEXT** | 0x1075ac000 | **254,214,144** | 自定义代码段（主体逻辑 + C++ 静态库），含 __objc_stubs 8.7MB |
| __RODATA | 0x11681c000 | 49,217,536 | __cstring 15MB / __objc_methname 16.6MB / __objc_classname 1.5MB |
| __LINKEDIT | 0x11970c000 | 16,236,160 | 经典 LC_DYLD_INFO（**无 chained fixups**，磁盘指针=未滑动 vmaddr） |

- 加密: LC_ENCRYPTION_INFO_64 cryptid=1 仅 stub（cryptsize 4096），主体明文。
- Dylib: 61 个系统库 + `@rpath/gifCommonFramework.framework/gifCommonFramework`（**框架二进制仍值得后续拉取**）+ Swift 运行库。无第三方加密壳 dylib。
- 解析出 **49,790 个类（含 category）**，方法表含 IMP vmaddr（`objc_target_methods.json`）。

---

## 1. 签名 / 加密入口（最高优先级）

### 1.1 CSDSecurityMgr —— cloud did 链路的 atlas 签名+加密族（ObjC，可直接 Frida 定点 hook）

类 `CSDSecurityMgr`（class IMP **0x104bb8790**，RVA 0x4BB8790，位于 __DATA __objc_data）:

| 方法 | IMP vmaddr | RVA | 说明 |
| --- | --- | --- | --- |
| `+ atlasSignWithString:` | 0x10d295664 | **0xD295664** | atlas 签名（动态 gdfp 请求 32hex sign 的同族入口；CSD repair/checkRepair 请求用它） |
| `+ atlasEncrypt:` | 0x10d295738 | 0xD295738 | atlas 加密 |
| `+ atlasDecryptWithStr:` | 0x10d2957c8 | 0xD2957C8 | |
| `+ uEncryptWithDic:` | 0x10d2958d4 | **0xD2958D4** | 载荷加密（b64 形态密文，对应动态 kas/kaw/carryInfo 类密文） |
| `+ uDecryptWithStr:` | 0x10d295a28 | 0xD295A28 | |
| `+ getZTConfigFilePath` | 0x10d295b18 | 0xD295B18 | ZT 配置（算法参数）文件路径 |

日志锚（__cstring，可直接 xref）: `CSDSecurityMgr atlasSignWithString:%@ =`、`CSDSecurityMgr uEncryptWithDic:%@=`、`repair_data_pre_to_sign` / `repair_data_sign_end` / `repair_data_sign_failed`、`checkRepairSign is empty = %@`。
同族类 `CSDModel`（class 0x104bb8be8 邻近区；`model_Info`/`setModel_Info:` IMP 0x10d290f50/0x10d290f58）——**动态捕获的 `{"model_Info":"iPhone9,4","from":0,"cloud_did":...,"did_tag":"-1","action":0}` 就是 CSDModel**（CSD=CloudID/sec-team cloud did SDK，存储 `sec_team_cloud` plist + keychain `com.kuaishou.clo.id`，类 `KSCloudSDWrapper`）。

### 1.2 KSSignatureDataEncryptor —— sig3/sig4/tokensig 网关签名（ObjC）

类 `KSSignatureDataEncryptor`（class IMP **0x104f84b88**）:

| 方法 | IMP vmaddr | RVA | 说明 |
| --- | --- | --- | --- |
| `createSig3WithSig:path:` | 0x107791e24 | **0x7791E24** | `__NS_sig3` 生成（§48 定谳: 核心=KWSecurity atlasSign(path+sig)→gfc cmd10418; **主 API 非 inner=48hex 裸 inner24**; zt/inner=64hex 5a54 信封=同结构另一出口） |
| `createSig4WithPath:input:` | 0x107637de4 | **0x7637DE4** | sig4（`__NS_sig4`族），input 为规范化串 |
| `createTokenSigWithSig:clientSalt:` | 0x107637b6c | 0x7637B6C | `__NStokensig` |
| `needAddSig4InputToQuery` | 0x113dad240 | 0x13DAD240 | |
| `sig3UrlPathWhiteList` / `setSig3UrlPathWhiteList:` | 0x107792380 / 0x113dad244 | | 白名单配置 |
| `isFirstAtlaSign` / `isFirstAtlaSign4` | 0x1077f4130 / 0x113dad248 | | 首次 atla sign 标记 |

盐/配置锚（__cstring）: `kuaishou.api_client_salt`、`token_client_salt`、`sig3PlainTextKey`/`sig3SignTextKey`/`sig4PlainTextKey`/`sig4SignTextKey`、`disableSig3OBF_iOS_kuaishou_gt9250`（**OBF = sig3 走混淆保护路径的开关**）、`app sec read from sp disableSig4AllPath`、`new_security_sig4_whitelist_config_ios`、测试路径 `/rest/sig4/test/check{Query,JsonBody,Form}`。
伴生类: `KSSafeModeSignatureDataEncryptor`（0x104aadb28；`sigSalt` 0x108f65718、`createTokenSigWithSig:clientSalt:` 0x108f657ac）、`KSSecurityGuardStatus`（0x104a98da8，`getSecurityGuardState:` 0x108e88ce4）、H5 桥 `+[YodaSecuritySigHelper syncGetSig4InfoForUrl:withInput:env:completion:]`、请求序列化器 `createSig2WithRequest:` / `createSigWithRequest:` / `signOrSig3OnURLPath:method:requestParams:sigText:sigType:` / `customSig3WithPath:parameters:`。

### 1.3 `__NS_xfalcon`（猎隼 falcon v2）—— C++ 层，无 ObjC selector

- 请求参数 `__NS_xfalcon` 与 env 上报字段 `s_xfalcon`；日志锚: `skip generate __NS_xfalcon path[%@] seqId[%lld]`、`sigxfalconv2_cost path[%@] seqId[%lld] cost[%lld]`、`disableLoadKxgsKuaishou`、`kwai_sign`/`las_kwai_sign`（QOS 层）。
- 输入包装格式串: **`YHXFALCON$INPUT_%@$HUDR_%@`**（__cstring idx 363091）——falcon 输入以 `YHXFALCON$INPUT_<n>$HUDR_<...>` 包裹后进白盒/摘要。
- 实现主体在 __KS_TEXT 的 C++ 静态库（ksecurity），**未导出 ObjC 方法**。定位路径: IDA 对上述字符串做 xref，或 hook 1.2 的 createSig3 后回溯调用栈。

### 1.4 gdfp 请求头 kas / kaw 与 URL sign

- 头构造 format 串: **`kas:%@`**（__cstring idx 244079）、**`kaw:%@`**（idx 244077）——紧邻 gdfp URL 路由表（idx 243775–245169 同一数据区），属 gdfp/Weapon SDK 数据段。
- `seckey`（idx 243310）邻区含 **`7796290f095bc84b1e8110fb1e627cd0`**（32hex）与 `WeaponTokenKey`/`WeaponPublicTokenIncrementTimeKey`/`com.kuaishou.KSWeaponArmy`——Weapon（快手风控 SDK）token/seckey 族；`secretkey`（idx 243775）在 KSCloudSDWrapper 区（`ks_did`/`ks_didTag`/`ks_cdidTag`/`889`/`hv`/`888`）。
- gdfp 主体类 `KWDeviceFingerPrint`（class IMP **0x104bb8df0**，85 方法）:

| 方法 | IMP vmaddr | RVA |
| --- | --- | --- |
| `startWithProductName:outDid:keyConfig:getEgidCallBack:` | 0x10d2ad278 | 0xD2AD278 |
| `reportInfo` | 0x10d2ae6a4 | **0xD2AE6A4** |
| `uploadIfNeeded:` | 0x10d2ae2c0 | 0xD2AE2C0 |
| `allFPCipherText`（指纹密文组装） | 0x10d2ae4f4 | **0xD2AE4F4** |
| `saveEgid:` / `getLocalDfp` / `majorFingerHash` | 0x10d2afdf4 / 0x10d2b01c8 / 0x10d2b0178 | |

- gdfp URL 路由表（host 前缀拼接）: `dataUrl=/kuaishou/data/t`、`dataUrl2=data/t2`、`forceCollectConfigUrl=/k/a`、`dailyinitUrl=/kuaishou/img/qr`、`fingerUrl=/rest/infra/gdfp/humorous/u`、`mjUrl=/kuaishou/data/picture/i`、`ssUrl=/kuaishou/temp/data/s`、`cxxUrl=/kuaishou/data/opt`、`gipUrl=/kuaishou/data/video/i`、`wjUrl=/kuaishou/data/video/wj`、`qcUrl=/s/n/profile`、`/rest/infra/gdfp/antispam/{sdk,pluginManage}`。host: `https://gdfpsec.ksapisrv.com`、`https://gdfpsec.gifshow.com`、`https://infra-gdfp.prt.kuaishou.com`、`http://gdfpsec.gifshow.com`。
- protobuf 根: `GlobalDeviceFingerprintAppReportRoot` / `GlobalDeviceFingerprintSvrRoot`（gdfp 上报是 protobuf）。

### 1.5 日志/埋点 AES（静态拿到 key）

`NSString(KSSecurityConfig)` 类别:
- **`ks_logAESEncryptKey` = `46a8qpMw6643TDiV`**（AES-128 key，16B）
- **`ks_logAESInitVector` = `W3HaJGyGrfOVRb42`**（IV）

用于 KMO/KSLogger 日志文件上传（`/rest/log/sdk/file/upload`）。EVE 批次明文 JSON 组包在客户端（§3）；动态观察到的"AES 形态批次密文"若非此 key，则可能来自网关层统一加密或 falcon 关联管道——建议先试上述 key 解动态样本 `_b64` 报文验证。

### 1.6 KSTE —— 自研 bitcode VM（"壳"形态判定）

- 证据: `interpreter_ver`/`shell_ver`/`appver`/`did`/`uid`/`abi`/`appKey`/`kpn` 属性组 + `/rest/kste/report`、`/rest/kste/startupconfig`、`/rest/kste/bcupdate`、`KSTEZTCore.bundle`、`002a7b0a-7ae6-4000-93af-60c2d63176fe`、`isLoadVM`/`isLoadVMSuc`、`bc_bits`/`kstebc_bits`/`bc_formats`。
- **判定: 不是传统 VMP，是 LLVM-bitcode 解释器壳**（动态里 interpreter_ver=1.7.3 / shell_ver=1.3.2.153 即它）。部分业务逻辑编译为 bitcode 字节码由 KSTE VM 解释。还原需逆其解释器循环，工期大（周级），不建议先死磕；签名/加密主线（1.1–1.5）都在 ObjC/C++ 层，无需进 VM。

### 1.7 OLLVM / 混淆判定

| 区域 | 判定 |
| --- | --- |
| ObjC 业务层（KS*/KSPK/Eve/VD/CSD ObjC 类） | **未混淆**（类名/selector/源码路径齐全） |
| __KS_TEXT 内 C++ 静态库（ksecurity/Weapon/falcon/Aegon） | 符号剥离 + **自定义字符串加密**（`+S84CHuhg...` 前缀 b64 族、`ik`qha[wagpmkj` 等逐字节编码串），高度疑似 OLLVM（-fla/-sub/-bcf），需 IDA 确认平坦化 |
| KSTE | 自研 bitcode VM（见 1.6），非商业 VMP；未发现 VMProtect 类商业壳 |

---

## 2. 设备注册 / 设备信息上报链路

### 2.1 端点清单（设备/ID 域）

| 端点 | 用途 | 归属 |
| --- | --- | --- |
| `POST /rest/infra/unifiedId/fetch/ios` | 云 did 获取 | CSD/CloudID（`KSCloudSDWrapper`） |
| `POST /rest/infra/unifiedId/repair/ios` | did 修复（atlasSign 后发） | CSD |
| `POST /rest/infra/unifiedId/checkRepair` | 修复校验 | CSD |
| `POST /rest/infra/unifiedId/logReport/ios`、`/logReport/idMapping` | ID 映射日志 | CSD |
| `/rest/infra/gdfp/report/ios`、`/rest/infra/gdfp/report/kuaishou/ios` | 指纹上报 | gdfp（KWDeviceFingerPrint→GlobalDeviceFingerprint pb） |
| `/rest/infra/gdfp/report/iOS/environment`、`/rest/infra/gdfp/report/get/config/iOS`、`/rest/infra/gdfp/report/aio/report` | **environment 上报（carryInfo/s_xfalcon）** | gdfp |
| `/rest/infra/gdfp/antispam/sdk`、`/rest/infra/gdfp/antispam/pluginManage`、`/rest/infra/gdfp/humorous/u` | 反作弊指纹 | gdfp/Weapon |
| `/kuaishou/data/t`、`data/t2`、`/k/a`、`/kuaishou/img/qr`、`/kuaishou/data/opt`、`/kuaishou/temp/data/s`、`/kuaishou/data/video/{i,wj}`、`/kuaishou/data/picture/i`、`/s/n/profile` | gdfp SDK 内部路由（host=gdfpsec.*） | gdfp |
| `/rest/kste/{report,startupconfig,bcupdate}` | KSTE VM 上报（**appver/uid/did/appkey/kpn/abi/interpreter_ver/shell_ver 载荷即它**） | KSTE |
| `/rest/n/user/verifyTrustDevice` | 信任设备校验 | 账号域 |
| `/rest/im/wd/user/device/{info,bubble}` | IM 设备信息 | IM |

- 动态样本①（appver=14.8.10.9976, did, appkey=d7b7d042-…, kpn=KUAISHOU, interpreter_ver, shell_ver）→ **KSTE 上报**（appkey 字面量 `d7b7d042-d4f2-4012-be60-d97ff2429c17` 硬编码在 __cstring）。
- 动态样本②（model_Info/cloud_did/did_tag/action）→ **CSDModel → /rest/infra/unifiedId/*** 链路。
- 设备信息采集器 `KSDeviceInfoCollection`（class 0x104dee148）: `agreePrivacy` 0x1128428fc → `startCollectionWithScene:` 0x1128429c4 → `collectDeviceInfoWithConfig:scene:` 0x1128430f0 → `submitDeviceInfo:scene:` **0x112843a3c** → **`encryptDeviceInfo:` 0x112843c2c**（设备信息加密出口，值得 hook）。
- IDFA/CAID: `KSGrowthUpDeviceIdReport`（0x104ed4a80，`reportIfNeeded`，日志 `[DeviceIdReport] report success…`）。
- did/egid 持久化: `sec_team_cloud` plist（C_DID/C_DID_TAG/finalDid/finalDidTag）、`com.kuaishou.com.cloudid`、keychain（CSDSTORAGE_TYPE_KEYCHAIN）、egid（`ks_get_egid`）。

## 3. 埋点上报链路（EVE SDK）

### 3.1 结构

- **EVE = Pods/Eve**（`Eve_Core` + `Eve_iOS`，源码路径锚 `.../Pods/Eve/project/Eve_Core/platform/ios/src/proto_message/job.pb.cc`）。
- 核心: `EveManager`（class **0x10500bdb8**，`startupWithConfig:` / `activateWithTaskID:delegate:` / `inference:pbMessage:pipeline:` / `registerDataProvider:scheme:provider:`）——EVE 兼做端智能推理（各 `KS*EveManager` 业务策略类）+ 事件管道。
- 本地队列（SQLite）: `VDLogEventStore`（class 0x104e29928: pipeType/sequenceId/pipeSequenceId/customTypeSequenceId/clientTimeStamp/compressType/realtimeEnabled）+ `VDDBInsertEventAction`/`VDSequenceIdManager`（`incrementSequenceIdWithPipeType:customType:` 0x10777e9c4）。表结构 SQL 锚: `INSERT INTO %@(sequence_id, pipe_type, pipe_sequence_id, custom_type, custom_sequence_id, data, client_timestamp, compress_algorithm) VALUES (?,?,?,?,?,?,?,?)`。
- 初始化事件锚: `EVER_SDK_START_INIT` / `EVER_SDK_INIT_SUCCESS` / `EVER_SDK_REALLY_START_INIT_WITHOUT_ABORT`（桥 `EveKDSBridge`，gif/AppFeed/LaunchTask/Eve/EveLauncher.m）。

### 3.2 上报协议（推断，与动态对齐）

- **明文 JSON 批**: `{"event":[{"client_timestamp":…,"event_package":{"task_event":{"content_package":…}}}…]}`（__cstring 中的组包模板，紧邻 krtc 上报 URL）。上报 entry 类 `VDLogEventStore.data` 序列化 → pipe 分桶。
- 发送入口: **AppDelegate category `logger:sendBatchEventStores:pipeType:params:completion:` IMP 0x10a9c6388**、`instantLogger:…` 0x10a9caac0、`realShowLogger:`/`coverShowLogger:`/`click2Logger:` 同族；传输参数 `requestWithPipeType:` / `requestWithPipeType:brotli:`（**brotli 压缩**）、`requestWithRealtimePipeType`、`tryToRecoverLogSenderForPipeType:`（对应动态 realtime_pipe / low_frequent_pipe 桶）。
- 批次端点:
  - **`https://log-sdk.ksapisrv.com/rest/wd/common/log/collect/misc2`**（完整 URL 字面量，event JSON 模板旁）
  - `/rest/n/log/client/collect`（主客户端日志通道；IDC 形态 `/rest/*/rest/n/log/client/collect`、`/api/logger/*/rest/n/log/client/collect`）
  - `/rest/n/log/client/{realtime,usertrack,hp}/collect`、`/rest/e/v1/collect/log`、`/rest/mina/log/collect`、`/rest/n/log/restore`
  - 文件日志: `/rest/log/sdk/file/{token,upload}`（host log-sdk.ksapisrv.com；AES key/IV 见 §1.5）
  - 辅助 host: `ulog.gifshow.com` / `ulog.ksapisrv.com` / `ulogjs.*`（ULog）、`apijs*.ksapisrv.com`、`hb.ksapisrv.com`
- 编码: JSON 明文组包 → gzip/brotli（compress_algorithm 字段）→（动态观察到的 AES 形态密文待对 §1.5 key 验证；若无得到，检查 falcon/网关层）。

## 4. 隐私同意闸门（Frida hook 目标）

### 4.1 首启弹窗（同意动作）

`KSPrivacyBubbleManager`（class IMP **0x104ed9bc0**）:

| 方法 | IMP vmaddr | 角色 |
| --- | --- | --- |
| `tapAgreeAndContinueAction:` | **0x113e9880c** | "同意并继续"按钮动作（**首选 hook**） |
| `privacyConfirmAction` | 0x113e989f8 | 确认动作 |
| `switchNormalModeAndAgreePrivacy:` | 0x113e99fa0 | 同意并退出隐私模式 |
| `showPrivacyAlertIfNeeded` / `_showPrivacyAlertIfNeeded` | 0x107841930 / 0x107841934 | 弹窗入口 |
| `needShowPrivacyAlertAtThisLaunch` / `needShowAlertThisLaunch` | 0x1078417d0 / 0x107841b4c | **getter：本次启动是否要弹**（改成 NO 可跳弹窗） |
| `shouldShowPrivacyAlert` / `privacyAlertNeedShow` | 0x107841b50 / 0x10763a37c | 同上（getter） |
| `stillNotAgreeActionWithTitle:` | 0x113e9a7d0 | 拒绝路径 |
| `isShowPrivacyInColdLaunch` | 0x113e98aa8 | 冷启是否弹过 |

配套: `KSNoAppUndertakeService`（0x104ed6920）`coldLaunch` 0x113e8471c → **`privacyAlertAgree` 0x113e84770** → `idfaAgree` 0x113e847c4 → `_requestUndertakeAfterPrivacy:` 0x113e84840；`KSPrivacyAgreedRefreshControl`（0x104ed7487 区，`privacyAlertDidDismiss` 0x113e96be4）。

### 4.2 KSPrivacyKit（KSPK，细粒度权限同意层）

- `KSPKPrivacyManager`（class **0x104f84368**，**NSProxy 式拦截器**: `initializeProxyMethodsForTarget:`/`isPrivacySelectorName:`/`forwardInvocation:`）——第三方 SDK 的隐私类调用（如 `setUserHasAgreedPrivacyPolicy:`、`privacyAgree`）被它拦截/放行。字符串证据 `+[KSPKPrivacyManager setUserHasAgreedPrivacyPolicy:]`。
  - `updateUserAgreed:permission:biz:` / `userAgreedForPermission:biz:` / `userHasAgreedBizOnceForPermission:`
- `KSPKPrivacyPolicy`（0x104dee710）: `hasPermissionForBiz:scene:`、`permissionGrantedForBiz:scene:`、`getStorageKeyForKey:`
- `KSPKAgreement`（0x104deea58）: `initWithPermission:biz:agreed:`、`agreed`/`setAgreed:`
- 各业务模块 `agreePrivacy`（`KSDeviceInfoCollection` 0x1128428fc、`KSCloudSDWrapper privacyAgree`、`KSGrowthUpHomeModuleManager` 0x113e510ac、`KSClipboardInfoCollection` 等）；通知 `KSGrowthUpAgreePrivacyPolicyNotification`。

### 4.3 持久化位置

| 位置 | 键 | 归属 |
| --- | --- | --- |
| `com.kuai.privacykit.kvCache`（NSUserDefaults/file） | `UserAgreement`，键族 `KSPKUserAgreementAgreedKey` / `KSPKUserPolicyAgreedKey` / `KSPKGroupAgreementAgreedKey` / `KSPKContactsSystemAgreedKey` | KSPrivacyKit 同意态 |
| NSUserDefaults | `privacyDialogStatus`、`privacyStatus` | **CSD/cloud-did 拉取闸门**（日志 `privacyStatus is YES,give up fetch`、`fetch return!!! but user agreed already!! giv up here`）——与动态"gdfp 在 privacy:false 下照发"不矛盾：gdfp 指纹采集不受闸门控制，CSD 云 did 拉取受控 |
| NSUserDefaults | `kKSUGUnloginAgreePrivacyKey`、`com.kuaishou.appUsage.firstLaunchTime`、`com.kuaishou.privacykit.systempermission` | 未登录同意/首启 |
| 配置下发 | `KSPKConfigStorageKey`（"frigate"）、`KSPKConfigTrulyEffectKey` 等 | KSPK 服务端策略 |

## 5. 网络栈判定

- **Aegon r95**（快手自研，Chromium/Cronet fork）: 源路径锚 `/Users/aegon/.jenkins/workspace/Aegon-r95@2/aegon/src/native/src/...`（kquic/xquic/klink/mt_request/netcheck），类 `AegonWebSocketClient`、`KSAegonProxyManager`（`startProxyWithType:url:server:port:mask:startup:`）、`KSUAegonStatEventLogger`。Cronet iOS 组件共存（`components/cronet/*`），配置类 `KSUCronetConfig`/`KSUCronetManager`。动态键 `cronetConnectionDataUploadRatio`/`enableAegonLog`/`apiRetryPolicy`/`httpDnsWhiteList` 全部对上。
- 域名清单: 见 `search_results.json: domains_kwai`（313 条，核心 API: `apissl.ksapisrv.com`/`apissl.gifshow.com` 及 az1–az4 分区、`kste.ksapisrv.com`、`gdfpsec.*`、`log-sdk.ksapisrv.com`、`upload.ksapisrv.com`）。

## 6. 下一步建议

1. **优先 IDA 定点（不整包分析，用 open_file autonomous + 字符串 xref）**：
   - `CSDSecurityMgr atlasSignWithString:` @0xD295664、`atlasEncrypt:` @0xD295738（cloud did sign/encrypt）
   - `KSSignatureDataEncryptor createSig3WithSig:path:` @0x7791E24、`createSig4WithPath:input:` @0x7637DE4（sig3/sig4）
   - xref 字符串 `YHXFALCON$INPUT_%@$HUDR_%@` / `sigxfalconv2_cost` → `__NS_xfalcon` C++ 入口
   - xref `kas:%@` / `kaw:%@` → gdfp 头构造
   - `KWDeviceFingerPrint reportInfo` @0xD2AE6A4 / `allFPCipherText` @0xD2AE4F4
   - AppDelegate `logger:sendBatchEventStores:…` @0xA9C6388 → EVE 发送管道与批次加密
2. Frida oracle 先 hook `atlasSignWithString:` / `createSig3WithSig:path:` / `createSig4WithPath:input:` 做输入输出采样，与 `capture/kwai_20260906_224759.jsonl` 对拍。
3. 用 `46a8qpMw6643TDiV`/`W3HaJGyGrfOVRb42` 试解动态 AES 形态批次密文。
4. 主二进制信息密度已足够；**gifCommonFramework.framework 仍建议拉取**（主二进制链接它，部分 SDK 可能外置），但当前三类地图已闭合。
5. KSTE VM（1.6）仅在确认关键算法被下沉到 bitcode 后再评估工期。
