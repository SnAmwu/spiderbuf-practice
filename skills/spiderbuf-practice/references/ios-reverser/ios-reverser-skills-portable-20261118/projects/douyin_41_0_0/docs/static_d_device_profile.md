# static_d_device_profile — device_register body 设备画像：静态谱系与纯算生成器表

> 交付：task-6（profile-static）。只读静态分析，未连接设备、未联网；全部结论来自 `ipa/app_bundle/AwemeCore` + 既有抓包明文 artifacts。
> 判官：`POST https://log.snssdk.com/service/2/device_register/` 的 body（JSON → gzip → tp/tc 容器）与本地生成器逐字节对拍；本文件只做**字段谱系 + 生成算法**，容器/签名见 `dynamic_tc_container.md`、`static_b_signature_core.md`。

## 0. 版本锚点与样本

| 项 | 值 |
|---|---|
| 样本 | `projects/douyin_41_0_0/ipa/app_bundle/AwemeCore`，1,036,201,232 B，MH_DYLIB arm64，cryptid=0 |
| SHA256 | `EBFF71423DD8CFBA563ACC56ED6F46ACFEBFB55D00268DAF8A53FAC7E744B7A4` |
| 段映射 | `__TEXT` vm/foff=0；`__text` 0x8000（size 0x283caa14）；`__cstring` 0x2addd380；`__const` 0x29d808c0；`__DATA` vm=foff=0x31de8000（`__cfstring` 0x3434d608、`__objc_classlist` 0x351bcb28）；`__LINKEDIT` vm 0x3bec8000 / foff 0x3b568000（差 0x760000）；`__DATA` 文件尾 0x3b560000 之后为 zero-fill bss（0x3b917xxx 即 bss） |
| App | 抖音 Aweme 41.0.0，build 410017，`com.ss.iphone.ugc.Aweme`，aid=1128 |
| 设备侧样本 | iPhone 7 Plus（`iPhone9,4` / hw.model `D111AP`）iOS 15.8.8，US/Pacific，ATT 未授权（auth_status=2、idfa 全零） |
| 抓包明文 | `artifacts/register_body_fresh3`（45 header 键）、`register_body_postreg2.bin`（49 键）、`register_body_fresh3_other0.json`、`register_body_20261116_144458.json`、`artifacts/body_plain_20261116_144426.txt`（抽出 4 份） |

body 顶层只有 `{magic_tag, header}`；`header` 是 45/49 键的扁平 dict。**首装**无 `device_id/install_id/device_init_time/disk_mount_id`；**已注册**冷启动续期时 4 键齐全（device_id/install_id 为服务端下发后回传）。

## 1. 结论摘要（10 条）

1. `vendor_id` = `[UIDevice currentDevice].identifierForVendor.UUIDString` **原样透传**（大写 UUID，无哈希/无派生）；`sceneStatus==2` 或 `isDisableIDFV` 为真时字段被 `removeObjectForKey:` 删除。锚点 `onTheFlyParameter` 0x12cfed40–0x12cfee3c（`objc:sceneStatus` / `objc:isDisableIDFV` / `objc:currentDevice` / `objc:identifierForVendor` / `objc:UUIDString` / `setValue:forKey:` 键 CFString 0x3444ad68）。
2. `cdid` = `[NSUUID UUID].UUIDString`（随机 UUIDv4），首次生成后写 app-group plist（`install_app_groups.plist` 的 `kInstallExtensionClientDID`）+ `ttinstall_ids.plist`（`kClientDIDStorageKey`）+ keychain，三处并存。锚点 `-[TTInstallIDManager clientDID]` 0x12b18f30（NSUUID 类引用 0x3950cfa8）。
3. `klink_egdi` **不是本地生成**：`-[TTInstallIDManager klinkEgdi]` 0x12ad0c7c 只做「开关判定 → 缓存 ivar[x19+0x318] → `-_identifierFromFileForKey:@"kKlinkEgdiStorageKey"`」；生成/更新只在 klink 链 `_fetchKlinkEgdiIfNeededWithRetryTimes:trackerModel:` 0x134875e0 与响应回写 `setKlinkEgdi:` 0x13455e18。属 **③ 服务端/klink 下发后持久化透传**。
4. `phone_name` = **小写 hex MD5( `[UIDevice currentDevice].name` 的 UTF-8 字节 )**，`%02X` 拼接后 `lowercaseString`。锚点 `AWNodeViceUtils.getName` 0x12d0a218（CC_MD5 0x175e1080、格式串 `%02X` CFString 0x3437bf08）。对拍：`md5("iPhone") = 867e57bd062c7169995dc03cc0541c19` = 全部样本，**纯算 ①**。
5. `boot_time` = `sysctl({CTL_KERN,KERN_BOOTTIME})` 的 `timeval`：`tv_sec + tv_usec/1e6` → NSNumber double → `stringValue`（6 位小数）。锚点 `AWNodeBootUtils.dateTime` 0x12d052ec；`mb_time` = 某容器文件（`…ofiles/PublicInfo/MCMeta.plist`）`NSFileModificationDate.timeIntervalSince1970` → `%f`，锚点 `AWLotteAttributeUtil.lotteAttribute` 0x12d054c8 → block 0x12d055e8。
6. `device_init_time` = `stat("/var/mobile")` 的 **st_birthtimespec**，`"%ld.%09ld"`（9 位小数）。锚点 `AWAxtraInitUtil.safeInitMethod` 0x12deb4bc → block 0x12deb5cc；格式串由 0x12d05e84 运行时解密到 bss 0x3b91797c。
7. `disk_mount_id` = `statfs("/").f_mntfromname` 去掉前缀 `"com.apple.os.update-"`（strlen=20）后的剩余串，`"%s"`。锚点 `AWAextraMeetUtil.getMeetName` 0x12deb2c0 → block 0x12deb300（`_statfs` 0x175e46a4、`_strstr` 0x175e213c）。实测 111 B = 96 hex + `@/dev/disk0s1s1`（**不是** `/dev/disk0s1`）。
8. 这 8 个「人体字段」的**键名字符串在 on-disk 上不存在**（全镜像 ASCII `bytes.find` 0 命中）：它们由 `TTDetailTags.detailParams`（0x12d016f8，控制流平坦化）用 3 个解密器（A 0x12d04714 / B 0x12d04ad0 / C 0x12d0a4dc）在启动时解密到 **__DATA bss**（0x3b917950–0x3b917ae0），再以「cstr 指向 bss 的可写 CFString」形式使用。→ 静态扫描找不到这些键是**设计**，不是缺 dylib。
9. `auth_status` = `ATTrackingManager.trackingAuthorizationStatus` 的**原始枚举值**（0 notDetermined / 1 restricted / 2 denied / 3 authorized），锚点 `-[TTInstallUtil authorizationStatus]` 0x12d1f07c（`ATTrackingManager` CF 0x3444ae08）。样本 2=denied 与 idfa 全零自洽。
10. 其余人体字段：`mem_total`=NSProcessInfo.physicalMemory（0x12d06a7c）、`disk_total`=NSFileSystemSize（0x12d065dc）、`cpu_num`=`sysctlbyname("hw.ncpu")`（0x12d064ac）、`hardware_model`=`sysctlbyname("hw.model")`（0x12d0a7d4）、`locale_language`=NSLocale.preferredLanguages[0]（0x12d0a0a4）、`local_tz_name`=`localTimeZone.name`、`ipv6_list`=getIPAddresses 过滤 utun/anpi（0x12d0ad54→0x12d0ad94）。全部 **② 设备态**、可离线合成。

## 2. 来源三分类总览

| 分类 | 含义 | 本 body 中的字段 |
|---|---|---|
| ① 客户端纯算 | 全在本二进制内、输入可由本地常量+自造熵复现 | `phone_name`、`cdid`、`magic_tag`、`os`、`sdk_version`、`aid`、`app_name`、`channel`、`package`、`app_version`、`build_number`、`app_language`、`app_region`、`resolution` 的**格式**（值由 ② 提供）、`user_agent` 模板 |
| ② 设备安装态（可静态合成/需宿主态） | 系统 API 读硬件/文件/时区/语言/网络，可离线用等价常量合成 | `vendor_id`(IDFV)、`boot_time`、`mb_time`、`device_init_time`、`disk_mount_id`、`mem_total`、`disk_total`、`cpu_num`、`hardware_model`、`device_model`、`model_display_name`、`os_version`、`local_tz_name`、`tz_name`、`tz_offset`、`timezone`、`locale_language`、`language`、`ipv6_list`、`carrier`、`carrier_region`、`mcc_mnc`、`auth_status`、`idfa`、`access`、`resolution`、`display_name`、`custom.*` |
| ③ 服务端下发/透传 | 由 klink/注册/云控/AB 下发，客户端只缓存透传 | `device_id`、`install_id`、`device_token`、`klink_egdi`、`klink_edi/eii`（响应）、`region`、`listing_region_code`、`libra_client_experiments_info` 的**值**、`register_custom` 的**内容**、`cloudarray` 的**内容**、`client_ipv4`（出口 IP，服务端/网络层决定） |

> 注：`region/app_region/listing_region_code` 的**取值路径**是「云控+系统区域」混合：`onTheFlyParameter` 直接调用 `sharedInstance.currentAppLauguage` / `currentAppRegion` / `listingRegionCode`（0x12cfe9b4–0x12cfea78，selector 0x175fbe50/0x175fbe4c/0x175e656c），其数据源含服务端配置（③），但主机侧可用常量近似 → 标 ③/② 混合。

## 3. 逐字段表

### 3.1 顶层字段（19，`onTheFlyParameter` 0x12cfe25c 直接 materialize）

| 字段 | 来源 | 取值函数/常量 | 输入 | 生命周期 | 纯算可行性 | 证据锚点 |
|---|---|---|---|---|---|---|
| magic_tag | ① | 常量 `ss_app_log` CFString 0x343be648 | 无 | 永久 | 直接写死 | 0x12cfe7xx |
| package | ①+② | `mainBundle.bundleIdentifier`→常量 `com.ss.iphone.ugc.Aweme` | bundle | 每版本 | 直接写死 | CF 0x34370dc8 |
| app_version | ② | NSBundle `CFBundleShortVersionString` → `41.0.0` | Info.plist | 每版本 | 写死/读 plist | CF 0x34358ba8 |
| is_jailbroken | ② | `TTInstallUtil.isJailBroken` 0x12cff63c | 文件系统探测 | 每次启动 | 直接 `false` | CF 0x3444acc8 |
| access | ② | 网络可达性（未定位具体 IMP） | 当前网络 | 每次请求 | 直接 `WIFI` | 值实测 WIFI |
| os | ① | 常量 `iOS` CFString 0x3436c788 | 无 | 永久 | 写死 | 0x12cfe3xx |
| display_name | ② | App 本地化显示名（CFBundleDisplayName）| Info.plist | 每版本 | 写死「抖音」 | CF 0x343dd468（抓包侧存在 GBK 字节异常，见 §7） |
| os_version | ② | `NSProcessInfo.operatingSystemVersionString` 同源（未逐步定位） | 系统 | 每 OS | 写死 `15.8.8` | CF 0x34370388 |
| device_model | ② | `sysctl("hw.machine")`（与 `TTInstallUtil.platform` 0x12cffdb8 同源，`hw.machine` CF 0x2b1658fc） | 硬件 | 永久 | 写死 `iPhone9,4` | CF 0x3437d5c8 |
| model_display_name | ② | 同上（hw.machine 字符串） | 硬件 | 永久 | 写死 | CF 0x3444ace8 |
| language | ② | NSLocale/系统语言 → `zh-Hans-US` | 系统 | 可改 | 写死 | CF 0x343879a8 |
| sdk_version | ① | `TTInstallUtil.sdkVersion` 0x1469eea4 = `mov w0,#0x109`（**265**） | 无 | 每 SDK 版本 | 写死 265 | 0x1469eea4/0x1469eea8 `ret` |
| channel | ①/② | `TTInstallUtil.channel` 0x12d00050，读 manager 配置，App Store 包固定 `App Store` | 安装渠道 | 每安装 | 写死 `App Store` | 报错串 0x3444ae68 |
| aid | ① | `TTInstallUtil.aid` 0x12d002e8 → `1128` | 配置 | 永久 | 写死 `1128` | 报错串 0x3444ae28 |
| app_name | ① | `TTInstallUtil.appName` 0x12d00540 → `aweme` | 配置 | 永久 | 写死 `aweme` | 报错串 0x3444ae48 |
| timezone | ② | `localTimeZone.secondsFromGMT / 3600` → `numberWithInteger`（-8） | 时区 | 可改 | 写死 -8 | 0x12cfe84c–0x12cfe8ac（`secondsFromGMT` 0x175e5588） |
| user_agent | ② | `fetchCachedUserAgent`（custom builder 内 selector）→ TTNet Cronet UA | 网络栈 | 每版本/每 UA 缓存 | 模板拼接 | CF 0x343b19e8 |
| resolution | ② | `TTInstallUtil.resolutionString` 0x12d01120：`btd_screenScale`(0x175fbe80) × `btd_screenWidth`(0x175fbe7c) / `btd_screenHeight`(0x175fbe78) → `"%d*%d"`（CF 0x34371408） | UIDevice 屏幕 | 每次启动 | 写死 `1242*2208` | 0x12d01120–0x12d01190 |
| is_upgrade_user | ② | `TTInstallUtil.isUpgradeUser` 0x12d01260：`exploreIsUpgradeUserKey`(CF 0x343d85e8) / `kTTInstallAppVersion`(0x343d8588) | 首装标记 | 每版本 | 直接 `false`（首装）| 0x12d01260 |
| **TTDetailTags** | ② | 键 CF 0x3444ad08，值 ← `+[TTDetailTags detailParams]` 0x12d016f8 | 13 人体字段 | 每次启动 | 见 §4.12 | 0x12cfe73c |

### 3.2 header 45/49 键（`onTheFlyParameter` 0x12cfe7a4 起；+ 由 detailParams/custom 补充）

| 字段 | 来源 | 取值函数/常量 | 输入 | 生命周期 | 纯算可行性 | 证据锚点 |
|---|---|---|---|---|---|---|
| header 容器 | ① | 键 `header` CF 0x34354448 | — | — | 写死 | 0x12cfe7a4 |
| magic_tag | ① | `ss_app_log`（同上） | — | — | 写死 | CF 0x343be628 |
| access | ② | 网络类型 | 网络 | 每请求 | 写死 | — |
| timezone | ② | localTimeZone 秒差/3600 | 时区 | 可改 | 写死 -8 | — |
| region | ③/② | 云控 region（`currentAppRegion` 链） | 服务端/系统 | 可变 | 写死 `US` | — |
| tz_name | ② | `systemTimeZone.name`（0x175e558c→`name` 0x175e920/0x12cfe910–0x12cfe948） | NSTimeZone | 可改 | 写死 `US/Pacific` | 0x12cfe910 |
| tz_offset | ② | `systemTimeZone.secondsFromGMT` → `numberWithInteger`（-28800） | NSTimeZone | 可改 | 写死 -28800 | 0x12cfe95c–0x12cfe998 |
| app_language | ②/③ | `sharedInstance.currentAppLauguage`（0x175fbe50） | 云控/系统 | 可变 | 写死 `zh` | 0x12cfe9c4 |
| app_region | ②/③ | `sharedInstance.currentAppRegion`（0x175fbe4c） | 云控/系统 | 可变 | 写死 `US` | 0x12cfea04 |
| listing_region_code | ③ | `sharedInstance.listingRegionCode`（0x175e656c）+ 空则 remove | App Store 区域 | 可变 | 写死 `HK` | 0x12cfea44–0x12cfea8c |
| **cdid** | ① | `sharedInstance.clientDID`（0x175fbe48）→ `clientDID` 0x12b18f30 | NSUUID 自造 | 每安装 | 自造 UUIDv4 | 0x12cfeaa4 |
| **install_id** | ③ | `sharedInstance.installID`（0x175e657c） | 服务端注册下发 | 服务端轮换 | 需服务端值/或伪造并承受服务端重签发 | 0x12cfeaec、0x12cfeb20 |
| **device_id** | ③ | `sharedInstance.deviceID`（0x175e6580） | 服务端注册下发 | 服务端轮换 | 同上 | 0x12cfeb7c、0x12cfebb0 |
| **klink_egdi** | ③ | `sharedInstance.klinkEgdi`（0x175e660c）→ 0x12ad0c7c | klink 下发后存储 | 每次 klink 刷新 | 需服务端/klink 值（可空→删除键） | 0x12cfec0c、0x12cfec40 |
| **device_token** | ③ | `sharedInstance.dToken`（0x175fbac4） | 服务端下发 | 151 B，服务端轮换 | 需服务端值 | 0x12cfec9c |
| scene | ② | `sharedInstance.sceneStatus`（0x175fbe44）→ `numberWithInteger`（0） | App 场景 | 每次启动 | 写死 0 | 0x12cfecec–0x12cfed18 |
| **vendor_id** | ①/② | `[UIDevice currentDevice].identifierForVendor.UUIDString`（0x175e32f8/0x175e32f4/0x175e5554） | IDFV（系统） | 安装态（重装/删同 vendor App 后变） | 自造 UUID 即可（客户端不做校验） | 0x12cfed40–0x12cfee38 |
| idfa | ② | `sharedInstance.isDisableIDFA`(0x175fbe28) / `enableIDFAControl`(0x175fbe24) 闸门；值源 ASIdentifierManager advertisingIdentifier | ATT/系统 | 权限变化即变 | 写全零 | 0x12cfee40–0x12cfeeb0；`AWEApiStatisticsManager __storageRecordForFetchingIDFA` 0x12d1e100、`ASIdentifierManager __fuseCurrentCall` 0x12d1d4e8 |
| **auth_status** | ② | `-[TTInstallUtil authorizationStatus]` 0x12d1f07c → ATTrackingManager.trackingAuthorizationStatus | ATT 权限 | 权限变化即变 | 写 2（denied）或 3（authorized） | CF 0x3439a0a8；0x12d1f07c |
| custom | ①/② | 键 CF 0x3436c608，值 ← `sharedInstance.customHeaderBlock()`（0x175fbe3c）0x12cfeecc–0x12cfef44 | 见 §3.3 | 每次启动 | 见 §3.3 | — |
| register_custom | ①/③ | 键 CF 0x3444ad88，值 ← `sharedInstance.getRegisterCustomParams`（0x175fbe38），count>0 才设 | 宿主注册 | 可变 | 可省略 | 0x12cfef54–0x12cfef98 |
| klink_egdi 之外的 klink 扩展 | ③ | `_NSClassFromString` + `respondsToSelector:` + `performSelector:` + `isKindOfClass:` → `setValue:forKey:` | 插件类 | — | 可省略 | 0x12cfefa4–0x12cff018 |
| carrier | ② | `TTInstallUtil.carrierParameter` 0x12d013e8 / `carrierParameterWithSystem` 0x1417db20 | CoreTelephony | SIM 变化 | 写死 `Carrier` | 实测值 |
| carrier_region | ② | `HMDUploadHelper.headerInfo` 0x12c9a24c（另 0x14941f54/0x14e08e18 也有键） | 运营商 | SIM 变化 | 写死 `us` | 键 CF 0x343e6e48 |
| mcc_mnc | ② | 0x12c9a24c / `commonURLParameters` 0x141820f8 / 0x12b10398 等 | CoreTelephony MCC+MNC | SIM 变化 | 写死 `310240` | 键 CF 0x343e6e28 |
| mem_total | ② | `AWNodePhysicalUtils.getNode` 0x12d06a7c → NSProcessInfo.physicalMemory | 硬件 | 每次启动 | 写常量 | 值 3144810496 |
| disk_total | ② | `AWNodeSpaceUtils.getSpace` 0x12d065dc → attributesOfFileSystem NSFileSystemSize | 磁盘 | 每次启动 | 写常量 | 值 127968497664 |
| cpu_num | ② | `AWAxtraThreadProcessUtil.getThreadCnt` 0x12d064ac → sysctlbyname("hw.ncpu") | 硬件 | 每次启动 | 写 2 | 解密 key @0x2a30440b |
| hardware_model | ② | `AWAextraModelUtil.getModelCount` 0x12d0a7d4 → sysctlbyname("hw.model") → `D111AP` | 硬件 | 永久 | 写常量 | 解密 key @0x2a304413 |
| device_model / model_display_name | ② | sysctl "hw.machine"（platform 0x12cffdb8 同源）→ `iPhone9,4` | 硬件 | 永久 | 写常量 | — |
| local_tz_name | ② | `localTimeZone.name`（detailParams 内 selector `localTimeZone`） | NSTimeZone | 可改 | 写 `US/Pacific` | 解密 key @0x2a304420 |
| locale_language | ② | `AWAxtraLanguageUtil.getPreferredLanguage` 0x12d0a0a4 → NSLocale.preferredLanguages[0] | 系统语言 | 可改 | 写 `zh-Hans-US` | 解密 key @0x2a30445d |
| ipv6_list | ② | `AWNodeTvUtils.getCustomAddr` 0x12d0ad54 → block 0x12d0ad94：getIPAddresses → utun/anpi 过滤 → 排序 → 分 client_tun/client_anpi | 网卡 | 每次启动 | 自造数组 | 解密 key @0x2a3044b1 |
| **phone_name** | ① | `AWNodeViceUtils.getName` 0x12d0a218 = md5(UIDevice.name) | UIDevice.name | 改名即变 | **纯算**（md5("iPhone")） | 解密 key @0x2a30446d |
| **boot_time** | ② | `AWNodeBootUtils.dateTime` 0x12d052ec → sysctl KERN_BOOTTIME | 内核 | 每次启动 | 本地常量 | 解密 key @0x2a30442e |
| **mb_time** | ② | `AWLotteAttributeUtil.lotteAttribute` 0x12d054c8 → block 0x12d055e8 | 文件 mtime | 文件更新 | 本地常量 | 解密 key @0x2a304438 |
| **device_init_time** | ② | `AWAxtraInitUtil.safeInitMethod` 0x12deb4bc → block 0x12deb5cc | /var/mobile birthtime | 设备初始化后固定 | 本地常量 | 解密 key @0x2a3044a0 |
| **disk_mount_id** | ② | `AWAextraMeetUtil.getMeetName` 0x12deb2c0 → block 0x12deb300 | statfs("/") | 系统快照后固定 | 本地常量 | 解密 key @0x2a304487 |
| os_version | ② | system version | 系统 | OS 升级 | 写 `15.8.8` | — |
| resolution / display_name / language / user_agent / timezone | ②/① | 见 §3.1 | — | — | 写常量 | — |
| idfa | ② | 见上 | — | — | 全零 | — |

### 3.3 custom 子表（`customHeaderBlock`，构造器 0x12d1a80c 区，24 键候选，实测 15/17 键）

| 键 | 来源 | 取值（selector/常量） | 纯算可行性 |
|---|---|---|---|
| app_language | ②/③ | `currentAppLauguage` → `zh` | 写死 |
| app_region | ②/③ | `currentAppRegion` → `US` | 写死 |
| build_number | ① | `mainBundle.objectForInfoDictionaryKey:@"CFBundleVersion"` → `410017` | 写死 |
| earphone_status | ② | `isWearingEarPhone` → `off`/`on` | 写 `off` |
| web_ua | ② | `fetchCachedUserAgent` → WKWebView UA | 写死模板 |
| user_mode | ② | `currentLoginUser`(class) 判断 → 0 | 写 0 |
| user_period | ② | `userMode`/`userPeriod`/`teenModeStatusCode` → 0 | 写 0 |
| filter_warn | ② | `locSwitchCachedValue`/`boolValueForKeyPath:` → 0 | 写 0 |
| loc_switch | ② | 同上 → false | 写 false |
| enterprise_user_type | ② | `enterpriseUserType` → 0 | 写 0 |
| is_ios_fold | ② | `isFold` → 0 | 写 0 |
| cold_boot | ② | `awemeSettings` → 1 | 写 1（首启/冷启）|
| launch_mode | ② | `launchtype`/`launchFrom`/`queryItems` → `main`/`external`/`push` | 写 `main` |
| push_id | ② | 推送 token，空 | 写 "" |
| gd_label | ② | `btd_stringValueForKey:` → "" | 写 "" |
| rid64 | ② | 本地随机/UA 派生 | 可省略 |
| timon_install_uuid | ② | `timonInstallUUID` | 可省略 |
| client_ipv4 | ②/③ | `shareInstance.publicIPv4List` → join（0x34848ca8） | 需出口 IP（见 §4.10）|
| client_ipv6 | ②/③ | `publicIPv6List`（0x34848cc8） | 可省略 |
| libra_client_experiments_info | ③ | `getClientExperimentInfo`（键 0x34848c68） | 服务端 AB 层，可省略 |
| enable_app_log_add_ip_address | ③ | 云控开关（0x34848c88） | 可省略 |
| enable_applog_common_params / __ABTest_… | ③ | 云控开关（0x34849388/0x34849368） | 可省略 |

> 实测差异：`fresh3` 的 custom 含 `client_ipv4` + `libra_client_experiments_info`（17 键）；`postreg2` 的 custom 仅 15 键（两者缺）。开关变量未闭证（疑 `enable_applog_common_params`/冷启场景）。

### 3.4 被扁平化/消费掉的隐藏输入

| 结构 | 生产者 | 归宿 |
|---|---|---|
| `TTDetailTags` dict | `+[TTDetailTags detailParams]` 0x12d016f8（2965 insn 解码，平坦化） | 由调用方合并进 header（body 里**不出现** `TTDetailTags` 键）|
| `register_custom` | `sharedInstance.getRegisterCustomParams` | 同名键（有内容才写）|
| `cloudarray` | `+[TTInstallCloudUtil cloudArray]` 0x12d1c05c（键 0x3444adc8，写入 0x12cff004） | 同名键（iCloud 云控数组）|
| `enabledExtraParamsKeys` | `TTInstallIDManager.enabledExtraParamsKeys` 0x12d0aaa8（12 B 尾调） | 白名单：detailParams 用 `containsObject:` 决定哪些键进 dict |

## 4. 重点字段深挖

### 4.1 vendor_id（① IDFV 透传，非本地生成）

- 反汇编（`scripts/static_d_fields.py ann --addr 0x12cfed40 --end 0x12cfee3c`，证据 `binary_analysis/static_d_onthefly_ann.txt`）：
  - `0x12cfed30 sharedInstance` → `0x12cfed40 objc:sceneStatus` → `cmp w25,#2` ; 若 `==2` → `0x12cfed64 objc:removeObjectForKey:`（键 CFString 0x3444ad68 = `vendor_id`）→ `b 0x12cfee94`。
  - 否则 `0x12cfed70 sharedInstance` → `0x12cfed80 objc:isDisableIDFV` → `tbz w25,#0` → 真则 `0x12cfeda0 removeObjectForKey:` → `b 0x12cfee3c`。
  - 默认分支：`0x12cfedb0 objc:currentDevice` → `0x12cfedc8 objc:respondsToSelector:`（selref 0x38ff18e0 → methname 0x2e2332a7 = `identifierForVendor`）→ `0x12cfede0 objc:currentDevice` → `0x12cfedf0 objc:identifierForVendor` → `0x12cfee00 objc:UUIDString` → `0x12cfee30 setValue:forKey:`（key 0x3444ad68）。
- 结论：**客户端对 IDFV 零加工**（无哈希/无盐/无拼接）。IDFV 的「什么时候变」是 iOS 系统语义（同一 vendor 的所有 app 卸载后才重置；纯重装 App 不变；删光同 vendor App 后变）——本二进制不参与该逻辑。
- 纯算等价：**自造任意大写 UUID 字符串**即可通过客户端；与 cdid 独立（样本 IDFV=`DA67F3D8-…`、cdid=`CAA05B32-…` 互不派生）。

### 4.2 cdid（① NSUUID 随机 UUIDv4）

- `-[TTInstallIDManager clientDID]` 0x12b18f30（668 B）流程：互斥锁 → 缓存 ivar `[x20+8]`；为 nil 时依次：
  1. app group：`containerURLForSecurityApplicationGroupIdentifier:` → `URLByAppendingPathComponent:@"install_app_groups.plist"`（CF 0x3444a148）→ `dictionaryWithContentsOfURL:` → `objectForKey:@"kInstallExtensionClientDID"`（CF 0x3444a128）。
  2. `-_identifierFromFileForKey:@"kClientDIDStorageKey"`（CF 0x3444aca8，文件 `ttinstall_ids.plist`）。
  3. 仍 nil → `[NSUUID UUID]`（class ref 0x3950cfa8）→ `UUIDString` → 写缓存 ivar → `-_backupToFileWithIdentifier:forKey:` 回写 → `!isDisableKeychain` 时写 keychain（`TTInstallKeyChainService` / `kClientDIDStorageKey`）。
- 结论：**首装 cdid = 随机 UUIDv4**；样本 `CAA05B32-9A9C-4D65-A070-3E116435DFAD` 的 version nibble = 4（v4 形状）。纯算任意 v4 即可；服务端是否校验「cdid 与 vendor/设备指纹一致性」= 未知（样本只有一档，需多设备）。

### 4.3 klink_egdi（③ klink 链下发 + 持久化）

- `-[TTInstallIDManager klinkEgdi]` 0x12ad0c7c（468 B）：
  - `klinkEgdiEnabled` == 0 → 直接返回 nil（日志 `skip get klink egdi, disable fetch real id`，CF 0x3444a5e8）；
  - fetchRealID provider 判定（`TTInstall` 类 0x343bce48，sel `userID` 0x2f1b56c0 / `sharedInstance` 0x2ee476b0）；
  - 读缓存 ivar `[x19+0x318]`；无则 `-_identifierFromFileForKey:@"kKlinkEgdiStorageKey"`（CF 0x34449fa8）→ 写 ivar（keychain `kKlinkEgdiStorageKey` 同键）；
  - 变更时发 `TTInstallDeviceKlinkEgdiDidChangeNotification`（CF 0x3444a1e8）。
- 生成/更新点只有：`-_fetchKlinkEgdiIfNeededWithRetryTimes:trackerModel:` 0x134875e0（日志 `skip fetch klink egdi, retry times limited` 0x3444a6a8 / `already fetch` 0x3444a6c8 / `install_klink` 0x3444a6e8）→ klink `client_context` 接口（`https://klink.amemv.com/service/1/client_context/`，见 `static_a_register_chain.md`）→ 响应 egdi 回写 `setKlinkEgdi:` 0x13455e18（兼 `TTInstallRegisterTrackerModel egdiResult` 0x13487950）。
- 结论：**本地无 egdi 生成算法**；body 中的值来自存储（首装 body 里已非空的 `AAKD_…` 说明在 device_register 之前 klink 链已写入 → 时序 UNVERIFIED）。可用性：`klink_egdi` 缺省时 onTheFlyParameter 会 `removeObjectForKey:`（键不出现）→ **可省略字段**；要还原「有值」形态必须接 klink 链（③）。

### 4.4 phone_name（① 纯算，已对拍）

- `AWNodeViceUtils.getName` 0x12d0a218（函数 280 B）：
  - `[UIDevice currentDevice]`（class ref 0x3950c640）→ `.name`（sel 0x175e?）→ `UTF8String`（0x175dfde0）→ `strlen`；
  - `CC_MD5(0x175e1080)` 得到 16 B digest；
  - `NSMutableString string` + 循环 `appendFormat:@"%02X"`（CF 0x3437bf08）→ `lowercaseString`。
- 公式：`phone_name = lower( hex( md5( UTF8( UIDevice.currentDevice.name ) ) ) )`。
- 对拍：`md5("iPhone") = 867e57bd062c7169995dc03cc0541c19` = fresh3 / postreg2 / 全部 8 份 body ✓（`scripts/static_d_verify.py`）。
- 语义：输入是**用户可见设备名**（设置→通用→关于→名称），默认 "iPhone"；改名后哈希变 → 与服务端设备档的「稳定指纹」关系 UNVERIFIED（多设备样本缺失）。**不含 UDID/序列号**（无其它输入，MD5 只吃 name）。

### 4.5 device_init_time（② /var/mobile birthtime）

- `AWAxtraInitUtil.safeInitMethod` 0x12deb4bc → dispatch_once invoke 0x12deb5cc（1564 B 平坦化）：
  - `0x12deb404(dst=0x3b91796c, src=0x2a3043f5, len=0xc)` 解密 `"/var/mobile"`；`0x12d05e84(dst=0x3b91797c, src=0x2a304401, len=0xa)` 解密 `"%ld.%09ld"`；
  - `stat("/var/mobile", &statbuf)`（bl 0x12deb7fc 区）；
  - 取 `statbuf+0x50 = st_birthtimespec`（即 sp+0x68）的 `tv_sec` / `tv_nsec` → `stringWithFormat:`（CFString 0x3444b428，其 cstr 指向 bss 0x3b91797c）。
- 结果 `1786441991.790270749`（9 位小数）✓。语义 = **设备数据分区首次创建时间**（iOS 初始化/抹机时刻），一次固值。样本时间 2026-08-11 15:13:11 UTC，与 `mb_time`（+3 min）同属设备初始化期。
- 纯算：主机侧任意 10 位秒 + 9 位纳秒字符串即可；一致性上建议与 mb_time/boot_time 时间序自洽（见 §5）。

### 4.6 disk_mount_id（② APFS 快照挂载名后缀）

- `AWAextraMeetUtil.getMeetName` 0x12deb2c0 → block 0x12deb300（260 B，`binary_analysis/static_d_onthefly_ann.txt` 同类证据）：
  - `0x12deb348 bl 0x12deb404(dst=0x3b917950, src=0x2a3043e0, len=0x15=21)` → 明文 `"com.apple.os.update-"`（含 NUL 21 B，strlen=20）；
  - `_statfs("/", buf=sp+0x10)`（`0x175e46a4`，path 0x2b131a86=`"/"`）；
  - `r19 = buf + 0x458` = `f_mntfromname`；`_strstr(f_mntfromname, prefix)`（`0x175e213c`）；
  - 命中：`x8 = f_mntfromname + strlen(prefix)`（=+20）→ `stringWithFormat:"%s"`（CFString 0x3436b708）→ 缓存 0x3b9178a8；未命中：空串（CF 0x3434eec8）。
- 值形如 `E45F…43580@/dev/disk0s1s1`（96 hex + `@` + 设备路径，总长 111）。即 iOS 15 根分区 **APFS 快照名 `com.apple.os.update-<UUID>` + “@” + 挂载设备**。
- 纯算：主机构造同形字符串即可（前 96 hex 建议随机/取自常量，后缀 `/dev/disk0s1s1` 固定）；服务端是否校验 APFS UUID 与其它指纹的关联 = 未知。

### 4.7 boot_time / mb_time（② sysctl / 文件 mtime）

- `boot_time` ← `AWNodeBootUtils.dateTime` 0x12d052ec（212 B）：MIB `{1,21}` = `{CTL_KERN, KERN_BOOTTIME}`（`mov x8,#1; movk x8,#0x15,lsl#32`），`sysctl`（0x175e1358），取 `timeval` 的 `tv_sec`+`tv_usec/1e6` → `numberWithDouble:`（class 0x3950c708）→ `stringValue`。值 `1794634994.611025`（6 位）✓。
- `mb_time` ← `AWLotteAttributeUtil.lotteAttribute` 0x12d054c8 → invoke 0x12d055e8（2128 B）：内嵌 base64 常量（0x2a3043a4，解密后两层 base64 → `…ofiles/PublicInfo/MCMeta.plist`）→ `attributesOfItemAtPath:error:` → `NSFileModificationDate.timeIntervalSince1970` → `"%f"`（cstr 0x3437bfc8）。值 `1786442166.472656`（6 位）✓。
- 纯算：`boot_time` 用「当前时刻前 N 小时」的 sec.usec（6 位）自洽；`mb_time` 用设备初始化后不久的时间（与 device_init_time 相差数分钟）。**两者都是秒.微秒格式**，不可写成整数。

### 4.8 auth_status / idfa（② ATT）

- `auth_status` ← `-[TTInstallUtil authorizationStatus]` 0x12d1f07c（168 B）：`ATTrackingManager`（CF 0x3444ae08）+ `trackingAuthorizationStatus`（0x2f0ab143）→ 返回 ATT 原始枚举：`0 notDetermined / 1 restricted / 2 denied / 3 authorized`。样本 `2`（denied）+ `idfa=00000000-0000-0000-0000-000000000000` 自洽（无 ATT 授权时 IDFA 全零）。
- `idfa` 闸门：`sharedInstance.isDisableIDFA`（0x175fbe28）/ `enableIDFAControl`（0x175fbe24）→ 分支 `removeObjectForKey:`；值源 ASIdentifierManager（`AWEPrivacyKit` 分类 `aweprivacy_identifierForVendor`、`__fuseCurrentCall` 0x12d1d4e8、`AWEApiStatisticsManager __storageRecordForFetchingIDFA` 0x12d1e100）。
- 纯算：**写 2 + 全零**；若想 auth_status=3，需 idfa 非零（主机可伪造任意 UUID，但需与服务端「IDFA 有效性」判定自洽——UNVERIFIED）。

### 4.9 client_ipv4（②/③ 出口 IP）

- 字段来自 `custom[client_ipv4]`（键 0x34848ca8），由 custom builder 用 `shareInstance.publicIPv4List`（+ `componentsJoinedByString:` 同族 selector）填充；无本地计算。
- 值 = 当前公网出口 IPv4（样本 209.137.178.243）。纯算：由执行环境的出口 IP 决定 → **生成器需在线取，或接受伪造值**（服务端是否以 TCP 源 IP 校正该字段 = UNVERIFIED，风控上大概率以真实连接 IP 为准）。
- `client_ipv6` 同链（0x34848cc8）；`enable_app_log_add_ip_address` 是云控开关（0x34848c88），关闭时该子键不出现。

### 4.10 libra_client_experiments_info（③ 服务端 AB 层）

- `custom[libra_client_experiments_info]`（键 0x34848c68）值来自 `getClientExperimentInfo`（AWELibra/ABTest 缓存）；样本 10 条：
  `layer_login_device_id_check_type=754`、`layer_enable_push_token_register_forward_dy=87`、`layer_biz_points_uneven_distribution_troubleshooting_3=689`、`…_2=828`、`layer_enable_push_permission_add_gif=445`、`…_1=951`、`layer_no_did_feed_request_server_opt_dev_t=808`、`layer_account_device_transfer_logout_local_exp_v3=44`、`layer_enable_pre_push_permission_request_alert=177`、`layer_delay_did=613`。
- 值为**服务端下发的 AB 层值**（每账号/每设备拉取后本地缓存），客户端只透传。纯算：可省略该子键（fresh3 有、postreg2 无，说明非必需）；若要还原形态，需接 AB 平台拉取（③）或伪造层值（服务端是否重算=UNVERIFIED）。

### 4.11 13 个人体字段的隐藏键名（静态扫描陷阱）

- `__cfstring` 存在 13 个 CFString 结构 `{isa=0, flags=0x7c8, cstr=__DATA bss, len}`（0x3444b4c8…0x3444b628），cstr 指向 bss（0x3b9179c0…0x3b917a88），on-disk 无明文 → ASCII `bytes.find` 全镜像 0 命中。
- 明文由 `TTDetailTags.detailParams` 0x12d016f8 启动时解密写入：
  - 解密器 A `0x12d04714`：`out_w = prev_src_w ^ src_w ^ 0xdeadbeef`（字内链式），尾字节纯 K 字节 XOR；
  - 解密器 B `0x12d04ad0`：每字 `K = K*0x08088405 + 1` 后 `out_w = src_w ^ K`，尾字节纯 K XOR；
  - 解密器 C `0x12d0a4dc`：`out_w = ror32(src_w ^ 0xdeadbeef, 23)`，尾字节纯 K XOR。
- 常量 blob `__const` 0x2a3043a4–0x2a3044d6（连续紧排）；解密得到完整键名表：`local_tz_name`、`boot_time`、`mb_time`、`cpu_num`、`disk_total`、`mem_total`、`locale_language`、`phone_name`、`hardware_model`、`disk_mount_id`、`device_init_time`、`ipv6_list`、`%ld.%09ld`、`%09ld`、`hw.ncpu`、`hw.model`、`com.apple.os.update-`、`g1r1.update-`、`/var/mobile`、`dtrait_pk1`、`dtrait_pk2`、base64 文件路径串。
- 复现方法见 `scripts/static_d_fields.py`（`ann` / `fnstr` / `cfidx`）与 `binary_analysis/static_d_detailParams_dis.txt`、`static_d_extra_utils_dis.txt`、`static_d_block_invokes_dis.txt`。

### 4.12 detailParams 的字段→工具函数映射（②设备态）

| body 字段 | 取值函数（IMP） | 语义 |
|---|---|---|
| phone_name | `AWNodeViceUtils.getName` 0x12d0a218 | md5(UIDevice.name) |
| boot_time | `AWNodeBootUtils.dateTime` 0x12d052ec | sysctl KERN_BOOTTIME |
| mem_total | `AWNodePhysicalUtils.getNode` 0x12d06a7c | NSProcessInfo.physicalMemory |
| disk_total | `AWNodeSpaceUtils.getSpace` 0x12d065dc | NSFileSystemSize |
| cpu_num | `AWAxtraThreadProcessUtil.getThreadCnt` 0x12d064ac | sysctlbyname hw.ncpu |
| hardware_model | `AWAextraModelUtil.getModelCount` 0x12d0a7d4 | sysctlbyname hw.model |
| locale_language | `AWAxtraLanguageUtil.getPreferredLanguage` 0x12d0a0a4 | NSLocale.preferredLanguages[0] |
| local_tz_name | detailParams 内 `localTimeZone` selector | NSTimeZone.name |
| ipv6_list | `AWNodeTvUtils.getCustomAddr` 0x12d0ad54 → 0x12d0ad94 | getIPAddresses→utun/anpi |
| disk_mount_id | `AWAextraMeetUtil.getMeetName` 0x12deb2c0 → 0x12deb300 | statfs + os.update 前缀 |
| device_init_time | `AWAxtraInitUtil.safeInitMethod` 0x12deb4bc → 0x12deb5cc | /var/mobile birthtime |
| mb_time | `AWLotteAttributeUtil.lotteAttribute` 0x12d054c8 → 0x12d055e8 | 文件 mtime %f |
| （门控） | `TTInstallIDManager.enabledExtraParamsKeys` 0x12d0aaa8 | 白名单 containsObject: |

## 5. 新设备合成配方草案（纯算，无真机）

### 5.1 输入熵清单

| 类别 | 项 | 建议来源/取值 |
|---|---|---|
| 静态常量（写死） | `magic_tag=ss_app_log`、`os=iOS`、`aid=1128`、`app_name=aweme`、`channel=App Store`、`package=com.ss.iphone.ugc.Aweme`、`app_version=41.0.0`、`build_number=410017`、`sdk_version=265` | §3.1/§3.3 |
| 静态常量（机型档，取一套自洽组合） | `device_model=iPhone9,4`、`model_display_name=iPhone9,4`、`hardware_model=D111AP`、`os_version=15.8.8`、`resolution=1242*2208`、`cpu_num=2`、`mem_total=3144810496`、`disk_total=127968497664` | §3.2 |
| 本地熵（每次新设备随机） | `vendor_id=UUIDv4 大写`、`cdid=UUIDv4 大写`、`disk_mount_id = 96hex@/dev/disk0s1s1`（hex 随机） | §4.1/4.2/4.6 |
| 时间序（按「设备初始化 → 安装 → 启动」自洽） | `device_init_time = T0+9 位纳秒`、`mb_time = T0+3min 的 6 位小数`、`boot_time = 近一次开机 T1 的 6 位小数` | §4.5/4.7 |
| 环境（可写死或跟随执行机） | `tz_name=US/Pacific`、`local_tz_name=US/Pacific`、`tz_offset=-28800`、`timezone=-8`、`locale_language=zh-Hans-US`、`language=zh-Hans-US`、`carrier=Carrier`、`carrier_region=us`、`mcc_mnc=310240`、`ipv6_list=[…]` | §3.2 |
| 派生/计算 | `phone_name=md5(设备名)`（默认 "iPhone"）、`web_ua` 模板、`user_agent` 模板、`display_name=抖音` | §4.4/§3.3 |
| 服务端值（③，或省略） | `device_id`/`install_id`/`device_token`/`klink_egdi`（首装可缺；注册响应回填）、`region/listing_region_code/app_language/app_region`、`libra_client_experiments_info`、`client_ipv4` | §3.2/§4.3/§4.9/§4.10 |
| 闸门（决定键是否出现） | `sceneStatus`（=0 保留 vendor_id；=2 删除）、`isDisableIDFV`、ATT 状态（auth_status/idfa）、`enabledExtraParamsKeys`、云控 `enable_applog_common_params` | §4.1/§4.8/§3.3 |

### 5.2 字段互相引用关系

```
IDFV(UUID) ──(原样)──▶ vendor_id            （与 cdid 无派生关系）
NSUUID    ──────────▶ cdid
UIDevice.name ──md5──▶ phone_name
设备初始化时刻 T0 ──▶ device_init_time (/var/mobile birthtime)
                 └──▶ mb_time (MCMeta.plist mtime, T0+数分钟)
最近开机时刻 T1 ──▶ boot_time
statfs("/") 快照名 ──▶ disk_mount_id (96hex@/dev/disk0s1s1)
sysctl(hw.machine/hw.model) ──▶ device_model / hardware_model
ABTest/klink/注册响应 ──▶ libra_* / klink_egdi / device_token / device_id / install_id（③）
```

- **无跨字段摘要依赖**：上述字段没有互相哈希/拼接（不同于 Android 某些 SDK 的 digest 链），因此合成时只需保证内部语义自洽，不必做「一改全改」重算。
- 与容器的关系：body 明文 → JSON compact → gzip → tp/tc 容器（`74 63 05 10` + nonce + AES-CBC + SHA-512 head）→ 签名头（x-tt-dt/x-khronos/x-ss-stub/x-gorgon/bd-ticket-guard）。字段生成的正确性判官是**服务端注册响应**（不是容器自洽）。

### 5.3 生成伪代码（草案）

```python
def new_device_profile(dev_name="iPhone", now=None, tz_off=-8, mcc="310240",
                       reg=None):  # reg=None 表示首装
    import uuid, hashlib, time
    U = lambda: str(uuid.uuid4()).upper()
    T0 = 1786441991  # 设备初始化时刻（示例），真实使用时自选
    boot = 1794634994; usec = 611025
    prof = {
      "magic_tag": "ss_app_log",
      "header": {}  # 见下表逐键填
    }
    h = prof["header"]
    h.update({
      "magic_tag": "ss_app_log", "os": "iOS", "aid": "1128",
      "app_name": "aweme", "channel": "App Store",
      "package": "com.ss.iphone.ugc.Aweme", "app_version": "41.0.0",
      "sdk_version": 265, "resolution": "1242*2208",
      "device_model": "iPhone9,4", "model_display_name": "iPhone9,4",
      "os_version": "15.8.8", "display_name": "抖音",
      "cpu_num": 2, "mem_total": 3144810496, "disk_total": 127968497664,
      "hardware_model": "D111AP",
      "tz_name": "US/Pacific", "local_tz_name": "US/Pacific",
      "tz_offset": tz_off * 3600, "timezone": tz_off,
      "locale_language": "zh-Hans-US", "language": "zh-Hans-US",
      "carrier": "Carrier", "carrier_region": "us", "mcc_mnc": mcc,
      "access": "WIFI",
      "vendor_id": U(),                                   # ① IDFV 等价
      "cdid": U(),                                        # ① NSUUID
      "phone_name": hashlib.md5(dev_name.encode()).hexdigest(),
      "device_init_time": "%d.%09d" % (T0, 790270749),
      "mb_time": "%.6f" % (T0 + 175.472656),
      "boot_time": "%d.%06d" % (boot, usec),
      "disk_mount_id": "%s@/dev/disk0s1s1" % (96_hex_random().upper()),
      "ipv6_list": [{"type":"client_anpi","value":"fe80::1816:cbff:fe82:cf75"},
                    {"type":"client_tun","value":"fe80::2d07:6486:795c:479c"}],
      "is_jailbroken": False, "is_upgrade_user": False, "scene": 0,
      "auth_status": 2,   "idfa": "00000000-0000-0000-0000-000000000000",
      "user_agent": "Aweme 41.0.0 rv:410017 (iPhone; iOS 15.8.8; zh-Hans_US) Cronet",
      "custom": {
        "app_language": "zh", "app_region": "US", "build_number": "410017",
        "earphone_status": "off", "cold_boot": 1, "launch_mode": "main",
        "user_mode": 0, "user_period": 0, "filter_warn": 0, "loc_switch": False,
        "enterprise_user_type": 0, "is_ios_fold": 0, "push_id": "", "gd_label": "",
        "web_ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 15_8_8 like Mac OS X) "
                  "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148",
      },
    })
    if reg:  # ③ 已注册态：回传服务端下发值
        h["device_id"] = reg["device_id"]; h["install_id"] = reg["install_id"]
        h["device_token"] = reg["device_token"]; h["klink_egdi"] = reg["klink_egdi"]
    return prof
```

> 首装 body（45 键）与已注册 body（49 键）的差异只有上述 4 个 ③ 字段；`register_body_fresh3` vs `register_body_postreg2.bin` 已验证。

## 6. 离线验证方案（可证伪）

### 6.1 已实现并跑通（0 FAIL）

`scripts/static_d_verify.py`：解开 4 个文件 body + 从 `artifacts/body_plain_20261116_144426.txt` 抽出 4 份明文（共 8 份），执行 13 项检查；输出 `binary_analysis/static_d_verify_output.txt`。

| 检查 | 判据 | 结果 |
|---|---|---|
| phone_name | `md5(b"iPhone").hexdigest()` 与抓包逐字节相等 | PASS |
| vendor_id | 大写 UUID 形状 + 全样本恒定 | PASS |
| cdid | UUIDv4 形状（version nibble=4） | PASS |
| disk_mount_id | 去掉 `com.apple.os.update-`(20) 后 `^[0-9A-F]{16,}@/dev/disk0s` | PASS（len=111） |
| device_init_time | `^\d{10}\.\d{9}$` | PASS |
| boot_time / mb_time | `^\d{10}\.\d{6}$` | PASS |
| mem/disk/cpu | 整型 | PASS |
| header 键差异 | 首装 vs 已注册差额 = 4 个 ③ 字段 | PASS(INFO) |

### 6.2 单字段离线实验（可继续做，均不联网）

1. **phone_name**：改 `UIDevice.name` 语义 → 计算 `md5("YG的iPhone")`；判据：多设备样本（当前只有一档）出现 `md5(实际设备名)` 即闭证；反证：任何样本 `phone_name ≠ md5(device_name)` 即该假设死。
2. **vendor_id**：抓包中若出现 `sceneStatus=2` 的 body 且无 vendor_id → 验证删除分支；若多设备样本的 vendor_id 与系统 IDFV 对照（需设备侧 dump 或已知 sample）→ 验证原样透传。
3. **cdid**：多次删 App 重装（不删同 vendor App）后 cdid 变、vendor_id 不变，可证伪「cdid 由 IDFV 派生」（当前静态已证无派生，动态可复核）。
4. **boot_time**：同机重启前后抓包 → boot_time 变且等于新 boottime；不重启则恒定。
5. **mb_time**：卸载/重装不重置（文件级）；系统升级/恢复后变。
6. **device_init_time**：抹机后变；正常重启不变。
7. **disk_mount_id**：系统更新（APFS 新快照）后前缀后段变；与 `device_init_time` 无函数关系。
8. **auth_status/idfa**：设置→隐私→跟踪 切换后 `auth_status` 0/2/3 与 idfa 全零/非零 联动。
9. **libra_client_experiments_info**：开关 AB 层/换账号后层值变化 → 证明 ③；`postreg2` 缺该键 → 证明非必需。
10. **klink_egdi**：首次启动到 register 的时序抓包（既有 `flows_*` 已含 klink 请求）→ 找 `client_context` 响应值是否等于 body egdi；若是则证明 ③ 时序。

### 6.3 多组输入对拍（按 reverse_principles §5）

- 现有 8 份 body 只能覆盖「同一设备同一时刻」的恒定性；**≥3 组非样例输入对拍**需要：改设备名/改时区/重启各采一次（动态侧），本任务未执行（禁止连设备）。
- 生成器侧对拍口径：`scripts/static_d_verify.py` 的 `check_*` 函数可直接接到生成器产物上（把 8 份抓包换成生成器输出）。

## 7. 未解清单（字段粒度）

| 字段/主题 | 状态 | 说明 |
|---|---|---|
| `idfa` 的**写值点**（非闸门） | UNVERIFIED | 只定位到 `AWEApiStatisticsManager __storageRecordForFetchingIDFA` 0x12d1e100 / `ASIdentifierManager __fuseCurrentCall` 0x12d1d4e8；onTheFlyParameter 内 setValue 具体位置未逐一配对（样本全零，不影响首装复现）|
| `access`（WIFI/4G） | UNVERIFIED | 未见明确 IMP；与网络可达性相关 |
| `user_agent`（TTNet UA） | PARTIAL | 值形如 `Aweme 41.0.0 rv:410017 (iPhone; iOS 15.8.8; zh-Hans_US) Cronet`，由 TTNet 模板拼装；模板函数未定位 |
| `os_version` / `display_name` 的取值 IMP | PARTIAL | 值实证（15.8.8 / 抖音），具体 NSProcessInfo/plist 读取点未逐步定位（抓包侧 display_name 存在 GBK 字节异常）|
| `region` / `listing_region_code` 的云控来源 | PARTIAL | 值实证 US/HK；`currentAppRegion`/`listingRegionCode` 的数据源（云控 json 路径）未闭证 |
| `klink_egdi` 首装值的**来历**（哪条链在 register 前写入） | UNVERIFIED | 需按 `flows_fresh3.json` 时序对照 klink 请求；本任务只读静态 |
| `libra_client_experiments_info` 层值来源 | PARTIAL | 已知 getClientExperimentInfo/ABTest 缓存，未追到具体 abtest 接口 |
| `client_ipv4` 是否被服务端校验 | UNVERIFIED | 需 e2e 实验（禁联网）|
| `enabledExtraParamsKeys` 的实际白名单内容 | UNVERIFIED | 12 B 尾调取缓存 NSSet；样本 13 字段全在 → 白名单至少含 13 键 |
| `fresh3` vs `postreg2` 的 custom 键差（client_ipv4/libra 缺失）的开关 | UNVERIFIED | 疑 `enable_applog_common_params`/冷启场景 |
| `disk_mount_id` 的 96 hex 语义（APFS 快照 UUID 的哪一段） | PARTIAL | 值实证；96 hex 与快照 UUID 的对应关系未闭证（不影响同形合成）|
| `phone_name` 与服务端设备档的稳定映射 | UNVERIFIED | 改名后是否仍识别同一设备 = 需动态实验 |
| `dtrait_pk1/pk2` | OUT-OF-SCOPE | 与响应 dtrait 字段同源（解密键已定位 0x2a3044c0/0x2a3044cb），非本 body 字段 |
| 设备档「一机多档」判定（服务端用哪些字段做指纹） | UNVERIFIED | 需多设备/多改机对拍（动态） |

## 8. 复跑命令（本机，只读）

```powershell
$py='F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe'
$b='ipa\app_bundle\AwemeCore'
# 字段/函数证据
& $py scripts\static_d_fields.py ann --addr 0x12cfed40 --end 0x12cfee3c    # vendor_id 分支
& $py scripts\static_d_fields.py ann --addr 0x12deb300 --end 0x12deb400    # disk_mount_id 公式
& $py scripts\static_d_fields.py fnstr --addr 0x12d016f8                   # detailParams 常量
& $py scripts\static_d_fields.py dis --addr 0x12d016f8 -n 2970             # 全函数（需 _decode_all）
& $py scripts\static_d_verify.py                                           # 13 项离线校验
```

证据文件：
- `binary_analysis/static_d_onthefly_ann.txt`（onTheFlyParameter 全函数注解反汇编，41 KB）
- `binary_analysis/static_d_detailParams_dis.txt`（detailParams 2952 行）
- `binary_analysis/static_d_extra_utils_dis.txt`（12 个 util 函数）
- `binary_analysis/static_d_block_invokes_dis.txt`（4 个 dispatch_once block）
- `binary_analysis/static_d_installclasses.txt`（TTInstallUtil/TTInstallIDManager 方法表）
- `binary_analysis/static_d_verify_output.txt`（校验输出）
- `scripts/static_d_fields.py`、`scripts/static_d_verify.py`

## 9. 与既有文档的关系

| 文档 | 覆盖 |
|---|---|
| `static_a_register_chain.md` | 注册/激活 URL、请求构造 block 0x12cfd484、响应处理 0x13455704、did/iid 存储 |
| `static_b_header_gen.md` / `static_b_signature_core.md` | 签名头（x-tt-dt / x-gorgon / x-khronos / bd-ticket-guard） |
| `dynamic_register_chain.md` / `dynamic_tc_container.md` | 抓包时序、JSON→gzip→tc 容器 |
| **本文** | body 字段**值**的生产者与算法（①/②/③）、纯算合成配方、离线验证 |

> 结论边界：本文的「纯算」指**字段值生成**不依赖真机/网络；容器加密与签名头是独立的下一层（已有 static_b/dynamic 文档），e2e 仍需服务端判官（注册响应 code=0 且返回稳定 did/iid）。
