# 小红书 9.54 端点静态地图（ENDPOINT_MAP_9_54）

> 目标：把动态侧 2026-11-07 抓到的启动链/注册链端点，映射回本地 9.54 二进制的构造类/函数与依赖字段。
> 工件：`projects/xiaohongshu_9_54/ipa/discover.app/discover`（sha256 `D50F4FE6…CF1F89`，397,177,536 B）。
> 所有 va 为 preferred vmaddr；运行时地址 = ASLR slide + va（`slide = 运行时 __TEXT 基址 - 0x100000000`），
> 文件偏移 = `va - 0x100000000`（本二进制 fileoff == voff，除 `__LINKEDIT` 均成立）。
> 完整方法见 `docs/STATIC_ENTRY_9_54.md` §2/§9 与 `headers/endpoint_*`、`headers/slot_xref.txt`。

**置信度**
- **A**：字符串/CFString/指针槽有直接代码 xref，且归属到具体 ObjC IMP 或明确函数。
- **B**：定位到明确函数区/常量表/CFString 槽，但引用点落在无符号的 C/C++ 函数内（归属到区段+最近已知类）。
- **C**：字符串存在但无直接 xref → 运行时拼接、配置驱动或来自服务端下发；只能给来源候选。

---

## 1. 结论摘要（先看这三条）

1. **`as.rnote.com/api/v1/{cfg,register,profile}/ios` 由 TITiny/JFTD（shield SDK v2.2.42）静态链入的 C/C++ 实现发出，不在任何 ObjC 类里**（B）。
   路径与 host 前缀全部是 **CFString 常量表**（`0x111b940a0` 起、每项 0x20 字节的 CFString 结构），
   `https://as.` @ CFString slot `0x111b94250`，`/api/v1/register/ios` @ `0x111b944f0`，
   `/api/v1/cfg/ios` @ `0x111b94570`，`/api/v1/profile/ios` @ `0x111b94590`，`/api/v1/dvf/gch/ios` @ `0x111b94410`。
   引用这些 CFString 的代码集中在 **`0x103595b70`–`0x1035d7e34` 的 TITiny 静态库函数区**（TIDylibCheck `.cxx_destruct` 之后、TIDeviceMonitor `-init` 之前），
   代表 xref：`0x103598510`/`0x103598584`/`0x103598abc`/`0x1035dda80`（都是把 CFString 当参数传给 ObjC/CF API）。
2. **ObC 层唯一可见的 shield 门面是 `TITiny`（0x113680da0）与 `XYSSHandle`（0x1140eec68）**：
   - `+[TITiny signWithMethod:url:payload:]` imp `0x103591bc0`、`+securityEncrypt:` `0x103591eb8`、`+TinyDeviceChallenge:WithMsg:WithSouce:WithSync:` `0x103591f78` → 请求签名/挑战入口（A 地址 / B 语义）。
   - `+[XYSSHandle reqAuthorityWithHeaders:request:bodyData:]` imp `0x10006eacc`、`+[XYSSHandleWrapper …]` `0x1000d03d0` → 授权/签名 header 生产者（A）。
   - 设备注册请求体的 **`gid` 来自 `+[TITiny getGid]`**；did/设备标识由设备信号层提供（见 §4）。
3. **启动链 `system_service/*` 的静态归属以「增长/设备参数上传」两支为主**（A）：
   `XYSessionManager.GrowthInfoUploader -init`（`0x10024e7d0`）持有 `ios_growth_info_call_api`、`update_device`、`/api/sns/v1/system_service` 等字符串；
   `XYUGIdentifyManager`（`0x10d7f0114`）持有 `DEVICE_PARAMS_SDK`、`device_params_upload_manager_enable`；
   `XYDeviceInfoUploader +uploadDelayedDeviceInfo`（`0x10473a8c8`）持有 `signal_report`。
   `homefeed`、`celestial`、`authority`、`cold_start_config`、`flag_exp`、`migration_config` 无直接 xref → 运行时拼接/配置驱动（C）。

---

## 2. TITiny / JFTD shield 链（as.rnote.com）

### 2.1 常量表与字符串槽（A：地址级）

`__DATA_CONST` 里是一串 **CFString 结构**（`___CFConstantStringClassReference` + flags 1992 + cstr ptr + len），每项 0x20 字节：

| CFString slot (va) | 内容 | 备注 |
|---|---|---|
| `0x111b940b0` | `Entitlements` | 静态环境/签名信息采集 |
| `0x111b940d0` | `EntitlementsHash` | |
| `0x111b940f0` | `CPU type: (%d,%d)` | |
| `0x111b94110` | `ARCH` | |
| `0x111b94170` | `TILuaEvidenceV1` | Lua 证据类型 |
| `0x111b941f0` | `com.xiaohongshu.tihalo` | halo 队列/线程名 |
| **`0x111b94250`** | **`https://as.`** | **as.rnote.com 的 host 前缀**（后缀拼接 rnote.com/配置） |
| `0x111b94270` | `sharedService` | |
| `0x111b94290` | `isSupported` | |
| `0x111b942d0` | `DCAppAttestService` | App Attest 类名（运行时 NSClassFromString） |
| `0x111b942f0` | `3_%ld` | keychain key 格式（App Attest key id） |
| `0x111b94310` | `tiny_app_attest_key_id` | App Attest key 存 keychain 的 key |
| `0x111b94330` | `tiny_public_key_JF` | |
| `0x111b94350` | `4_%ld` | |
| `0x111b94370` | `0_timeout` | |
| `0x111b94390` | `0_BA` | |
| `0x111b943f0` | `verifyRequestHeader` | 注册/验证请求头 |
| **`0x111b94410`** | **`/api/v1/dvf/gch/ios`** | dynamic verification / 挑战 |
| `0x111b944b0` / `0x111b944d0` | `Face` / `Touch` | 生物类型 |
| **`0x111b944f0`** | **`/api/v1/register/ios`** | 设备注册（动态侧 A 级抓包命中） |
| **`0x111b94570`** | **`/api/v1/cfg/ios`** | 注册前配置 |
| **`0x111b94590`** | **`/api/v1/profile/ios`** | 设备画像上报 |
| `0x111b94b90` | `/api/v1/dvf/vas/ios` | |

同簇其余字符串（`__RODATA,__cstring`，A 字面量/地址）：
`/api/v1/dvf/vat/ios` @`0x115cf57b1`、`/api/v1/dvf/vac/ios` @`0x115cf57c5`、`/api/v1/prb/ios` @`0x115cf582b`、
`com.sdk.phoneCacheQueue` @`0x115cf5519`、`isDebugged` @`0x115cf58d4`、`StaticEnvInfo.mm` @`0x115cf58df`、`phone_cache_k` @`0x115cf58f3`，
海外/兜底域名 `thegoodcampus.com`/`askdiandian.com`/`pitravel.cn`/`ren.global`/`sigma.run`/`somoday.com`/`xyrednote.com`（`0x115cf5866`–`0x115cf58b5`）。

### 2.2 app id / 密钥常量（A）

第二张表 `0x1113d4278`–`0x1113d4520` 存 app id 与密钥串（每 8 字节一个指针）：
`ECFAAF02` @`0x1113d4430`、`2263C712` @`0x1113d4438`、`F98AF402` @`0x1113d4448`、`55D73002` @`0x1113d4450`、
`GANU7T2` @`0x1113d4458`、`4BFEF600` @`0x1113d4460`、`4488626C` @`0x1113d4468`。
（`ECFAAF02` 与旧项目 9.38/9.45 的 shield `app_id` 默认值一致 → 与旧版同族的 B 级交叉印证。）

### 2.3 代码引用点（B：明确函数区，无 ObjC 类名）

| xref (va) | 归属 | 说明 |
|---|---|---|
| `0x103598510` | TITiny 静态库区（TIDylibCheck 之后） | `adrp x2,#0x111b94000; add x2,x2,#0xa0` → 传 CFString(Entitlements) 给 ObjC API |
| `0x103598584` | 同上 | 传 `0x111b940a0` 给另一个 ObjC API（x3 参数） |
| `0x103598abc` | 同上 | 循环读取 CFString 表项（`adrp x23,#0x111b94000; add x23,#0xa0`，w22=0x7171defa 魔数） |
| `0x1035dda80` | `SafeMultableArray` 之后的同库函数 | 同样以 `0x111b940a0` 为参数 |
| `0x10359c284` | TIDylibCheck 后段 | 读 app-id 表 `0x1113d4430`（ECFAAF02） |
| `0x103598c0c`/`0x1035d6688` | 同上 | `com.sdk.phoneCacheQueue` |
| `0x10359f9f4`/`0x1035aa810` | 同上 | `ECFAAF02` |
| `0x10359fa34`/`0x1035aa930` | 同上 | `2263C712` |
| `0x10359fa74`/`0x1035aaa48` | 同上 | `55D73002` |
| `0x1035d6250` | 同上 | `isDebugged`（反调试静态环境判断） |

> 结论：**as.rnote.com 三端点无 ObjC 类/方法可直接 hook**；它们是 TITiny 静态库内部
> `"https://as." + <host 后缀> + <path CFString>` 拼出 URL 后经内部网络层发出。
> 动态侧已从 ObjC 层 `CronetNetworkDelegator`/`CRNHTTPProtocolHandlerProxyWithClientThread` 抓到明文（A 级证据），
> 说明这些请求走 Cronet（而不是另有私有网络栈）→ **动态侧用现有 Cronet hook 即可覆盖**，不需要为 as.rnote.com 单独造 hook。
> 若要静态 hook 具体函数：区段起点 `0x103595b70`（TIDylibCheck `.cxx_destruct`）之后、`0x1035d7e34`（TIDeviceMonitor `-init`）之前的无符号函数；
> 推荐以 CFString 槽地址做 **内存断点/watch** 或对 `0x103598510`/`0x103598584`/`0x103598abc` 三处做指令级 hook（B，需动态验证）。

### 2.4 请求体字段映射（as.rnote.com 注册/画像）

| 字段 | 来源（静态候选） | 置信度 | 说明 |
|---|---|---|---|
| `did` | `XYDeviceIdentifierUtil +identifierTransform:` imp `0x1052997b0`；设备 id 持久化在 `_XYDeviceKeychainService`/`XYKeychainItem` | B | 旧项目 9.38 结论：did 来自 `[XYApp buildString]` 类的设备串（旧地址禁复用） |
| `gid` | `+[TITiny getGid]`（同类 `TITiny` 0x113680da0） | A（动态已取到 56 hex） | 动态侧快照：`7f74b98f6af3…b0a` |
| `k`/`p`/`s`/`u`/`v` | TITiny 内部（`0x115cf54aa` `%016u` 等格式串所在区） | C | 需动态 hook TITiny 入参或对比多次请求 |
| `d`（加密 blob） | TITiny/XYSS 白盒加密（非 CommonCrypto） | B | 旧项目已证：CCCrypt hook 抓不到 shield 明文（自带白盒 AES），要抓明文需 hook 应用内白盒函数 |
| App Attest `keyId`/`assertion` | `DCAppAttestService` + keychain key `tiny_app_attest_key_id`/`tiny_public_key_JF` | A（字符串）/ B（数据结构） | 平台证明生产者，见 ANCHORS §5 |

---

## 3. 启动链 `system_service/*` 端点 → 静态归属

| 端点/路径（字符串 va） | 静态 owner（最近 ObjC IMP） | xref | 置信度 |
|---|---|---|---|
| `/api/sns/v1/system_service/update_device`（`0x1160afe30`） | `_TtC16XYSessionManager18GrowthInfoUploader -init` imp `0x10024e7d0` | `0x10024ec58` | A |
| `ios_growth_info_call_api`（`0x1160afdf0`） | 同上 + `XYUGIdentifyManager`（`0x10d7f0114`） | `0x10024ebc4`；`0x10d80b874`/`0x10d80b908` | A |
| `/api/sns/v1/system_service/device_params_info`（`0x1160affa0`） | `XYUGIdentifyManager` | `0x10d80da18` | A |
| `DEVICE_PARAMS_SDK`（`0x1160afff0`） | `XYUGIdentifyManager` + `GrowthInfoUploader +enableRefineDidUpload` imp `0x10d80ff80` | `0x10d80dacc`；`0x10d8116d8`(+0x1758) | A |
| `device_params_upload_manager_enable`（`0x1160afe60`） | `XYUGIdentifyManager` | `0x10d80d3ec` | A |
| `/api/sns/v1/system_service/signal_report`（`0x115d55bd0`） | `XYDeviceInfoUploader +uploadDelayedDeviceInfo` imp `0x10473a8c8` | `0x10473a92c`(+0x64) | A |
| `/api/sns/v1/system_service/device/regist`（`0x115d41fe0`） | `_TtC19XYApplicationModule20BGPushTokenOperation -initWithName:userInfo:` imp `0x10431c024` | `0x1043203ac` | A（APNs 设备注册，非 shield 注册） |
| `sys/switch_config`（`0x115da74c0`） | `_TtC14XYConfigCenter12ConfigCenter -sendConsistencyEvent:` | `0x1051fea94` | A |
| `/api/sns/v1/system_service/config/common`（`0x115d2c790`） | `XYUserAPIService -updateVisitItems:state:` imp `0x103ccd40c` | `0x103ccf638`(+0x222c) | A |
| `/api/sns/v1/system_service`（`0x115d49dc0`） | `XYAuthExpUtil +recallDirectLoginDisabled` imp `0x104522420` | `0x1045253e4`(+0x2fc4) | A |
| `/api/sns/v1/system_service`（`0x115e49db0`/`0x115e49de0`） | `XYLiveForenoticeExtraInfo`、`XYNotificatonSecondViewController -duoSystemBackTapped`、`XYPHNotificationManager …getMessageBy:channelName:` | 见 `headers/endpoint_xref2.txt` | B |
| `/api/sns/v1/system_service`（`0x115f12190`，9 处） | `XYSharingKit SchemeShareUtils +getAppName:` imp `0x10db262e0`、`XYPHNoteCardView -setIphoneDuoOnLoad:`、`XYPHBaseNote -isAIDubbingPanelEntryEnabled` | 见 `headers/endpoint_xref3.txt` | B（疑似测试/分享占位，非启动链） |
| `/api/sns/v1/system_service`（`0x1160afe30` 全串） | 同 update_device | — | A |
| `resource_list`（`0x115d2af60`）、`splash_config`（`0x115d2af90`）、`splash_async_optimization`（`0x115d2af20`）、`launch`、`homefeed`（`0x115d2afc0`）、`/api/sns/v6/message/detect`（`0x115d2afe0`） | 字符串 n=0 → 运行时拼接（host+path 分段拼接；动态抓包见 121 条） | — | C |
| `/api/sns/v1/user/me/authority`（`0x1164a5505`）、`/api/sns/v1/user/refresh_session`（`0x1164a5524`）、`/api/sns/v1/user/log`（`0x1164a554c`） | 无直接 xref；`XYAuthExpUtil`/`XYSessionManager` 疑为调用方（动态已抓到 authority） | — | C |
| `/api/sns/v1/system/cold_start_config`（`0x115d94c80`）、`/api/sns/v3/system_service/flag_exp`（`0x115dd5aa0`）、`/api/sns/v1/system/migration_config`（`0x115df53c0`） | 无直接 xref → 配置驱动 | — | C |
| `/api/sns/celestial/connect/config`（`0x1164abc6b`）、`/api/sns/celestial/v2/connect/config`（`0x1164abcc1`） | 字符串簇含 `KOctopusLongLinkDnsKVKey`/`geographic_code`/`chost`/`ohost` → 长连接配置，疑由 `WSCoordination`/长连接层拼接 | — | C |
| `x-mini-sig`/`x-mini-mua`/`x-mini-gid`/`x-legacy-fid`（`0x11633b9f4`–`0x11633ba1a`） | MiniTool/小程序网络层 header 白名单表（同簇 `[MiniTool][Network]` 日志） | n=0 | C（header 名以表/拼接形式存在） |
| `x-xhs-http-first-data`/`x-xhs-request-id`（`0x115e94210`/`0x115e94230`） | `XYSafeWeakProxy` 之后的网络层函数 | n=1/2 | B |
| `xy-common-params`（`0x115d0f7f0`） | `I18nLuanchItem +launchWithContext:`、`XHSAGatewayApiFacade +batchGetVibeAppResourceUrlsWithUserId:…`、`XYRagnarokCrashReportConverter` | n=11 | A（公共参数对外暴露） |

> 说明：动态侧抓到的 `config?launchtimes=108`、`launch?build=9540813` 等，是 **path 与 query 在运行时拼接**的典型形态；
> 静态只存 `launch`/`homefeed` 等片段字符串，因此直接 xref 为空（C）。

---

## 4. 依赖字段速查（端点 → 需要哪些动态输入）

| 字段/参数 | 生产者候选 | 置信度 | 备注 |
|---|---|---|---|
| `did`（设备 id） | `XYDeviceIdentifierUtil`（`+identifierTransform:` `0x1052997b0`）、`_XYDeviceKeychainService`、`XYKeychainItem` | B | 旧项目：did 参与 shield 签名（setup:build:key: 的 key=UUID） |
| `gid` | `TITiny +getGid` | A（动态值） | 56 hex，动态侧已取 |
| `currentToken`（96 B） | `XYSSHandle +currentToken` / `+setToken:` / `+setup:build:key:`（`0x10006eaa8`） | A（地址）/ B（生成链） | keychain 读；旧项目：96B，养成级 token |
| `Xy-Ter-Str`（128 字符不透明密文） | 服务端 `as.rnote.com/api/v1/register/ios` 响应头（`activate 406`）下发 | B（旧项目 9.38/9.45 结论） | 网关层校验存在性，无盾→406 |
| `x-mini-sig`/`x-mini-mua` | `XYSSHandle +reqAuthorityWithHeaders:request:bodyData:`（`0x10006eacc`）/ `XYSSHandleWrapper`（`0x1000d03d0`） | B | 9.54 静态未直接命中 header 名，需动态确认 |
| `xy-common-params`/`xy-platform-info`/`xy-direction`/`xy-scene` | `XYSSHandle`（签名材料输入）、`XYAppNetworkIdentifier`（`+halo`/`+top`/`+merchant`） | B | 旧项目 sign_str 公式见 ANCHORS §9.1 |
| App Attest assertion/keyId | `TITiny`（`tiny_app_attest_key_id`）+ `DCAppAttestService` | A 字符串 / B 结构 | key 存 keychain；动态侧可 hook |
| 设备信号（cpu/mem/disk/loc/isp…） | `XYNetworkToolDeviceEnvInfo`（25 属性）、`XYDeviceSignalCollector`、`XYAudioSignalCollector`、`XYCEnvInfoModule` | A 类 / B 字段 | 对应 device_params_info/signal_report |

---

## 5. 静态无法闭合的部分（交动态侧）

1. **as.rnote.com 三端点的具体请求体字节**：静态只能给字段来源候选，明文需动态在 Cronet 层抓（已抓到，A 级现场）。
2. **`d` 加密 blob 算法**：TITiny/XYSS 白盒（不走 CommonCrypto）；静态只定位到 CFString 表与函数区，未定位白盒表。
3. **`k/p/s/u/v` 五字段含义**：需对同一设备多次抓包做单变量对比或 hook TITiny 入参。
4. **authority/refresh_session/cold_start/flag_exp/migration/celestial**：无直接字符串 xref，若需静态定位需扩展「路径分段拼接」搜索（host 常量 + path 前后缀）。
5. **`x-mini-*` header 实际写入点**：MiniTool 网络层，需 `setValue:forHTTPHeaderField:` 类 hook 或动态抓包确认（动态侧已见明文请求头）。

---

## 6. 工件与脚本

| 文件（`headers/`） | 内容 |
|---|---|
| `endpoint_clusters.txt` | 端点/密钥字符串簇（含 TITiny CFString 区、rnote host、system_service 全簇） |
| `endpoint_probe.txt` / `endpoint_probe_summary.txt` | 324 字面量 + 邻接 adrp xref（65 目标 / 123 xref），逐条 owner |
| `endpoint_xref2.txt` | 字符串→chained-fixup 指针槽→xref（202 串 / 37 槽 / 45 目标 / 80 xref） |
| `endpoint_xref3.txt` | 宽窗口（adrp..+6）xref（105 目标 / 19 命中 / 35 xref），TIDylibCheck 区命中 |
| `slot_xref.txt` | CFString 表区间 `0x111b94000–0x111b95000` 全槽 xref（132 命中 / 236 xref） |
| `endpoints.txt` / `endpoints_domains.txt` | 原始 URL / 去噪 host 聚合（1267 / 300 hosts） |

脚本（`scripts/static_entry/`）：`cluster_dump.py`（字符串簇导出）、`endpoint_probe.py`（一轮 xref）、
`endpoint_xref2.py`（指针槽反查）、`endpoint_xref3.py`（宽窗口）、`slot_xref.py`（CFString 表反查）、
`macholib954.py`（LC/fixups/ObjC 索引公共库）。

复现（PowerShell，项目根）：
```powershell
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\endpoint_probe.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\endpoint_xref2.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\endpoint_xref3.py
.\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\slot_xref.py
```

---

## 7. 端点归属补全（B 收尾，2026-11-07）

> 方法：`scripts/static_entry/capture_index.py` 把动态 capture jsonl 归并成 endpoints，`endpoint_owner.py` 用「端点 path/前缀/末段 → CFString 文本匹配 → struct va → 宽窗口 xref → 函数 → ObjC 归属」生成 tsv。
> 输入：`headers/cap954_main_endpoints.tsv`（99 endpoints）、`headers/cap954_regbase_endpoints.tsv`（24 endpoints）。
> 输出：`headers/endpoint_owner_map.tsv`（**125 行**）、`headers/endpoint_owner_map_regbase.tsv`（**50 行**）。

### 7.1 A 级归属（静态 CFString + xref + ObjC IMP 三重证据）

| 端点 | 归属类/方法 | 证据 |
|---|---|---|
| `/api/growth/beethoven/nuc_reach_decide` | `XYNupBeethovenAPI +xy_nup_pathForCode:genericPath:` | CFString struct 0x111d5c780，xref 0x108db1018 ∈ func 0x108db0ff4 |
| `/api/growth/schubert/board/config` | `XYSharingPlatformManager -requestWithBusiness:platform:at:stage:businessesNeeded:completion:` | 0x111dd87a0 / 0x10db536c4 |
| `/api/im/chat/get_unread` | `XYPMMessageNetworkManager -fetchUnreadCounts:` | CFString + xref |
| `/api/im/v3/chats` | `-fetchV3Chats:hasInfo:limits:pagination:heavyReq:completionBlock:` | 同上 |
| `/api/im/chats/group` | `-fetchGroupsWithLimit:page:hasInfo:completionBlock:` | 同上 |
| `/api/push/badge/clear` | `XYPHNotificationAPIService +clearBadgeAPI` | 同上 |
| `/api/sns/celestial/connect/config` | `XYSKConfig -fetchIPAPIV3:` | struct 0x111dd9fc0 |
| `/api/sns/v1/system_service/config` | `XYAPIService -config` | 同上 |
| `/api/sns/v1/system_service/launch` | `XYAPIService -launch` | 同上 |
| `/api/sns/v6/message/detect` | `XYInAppNotificationManager -updateNotificationDetect` + `XYPMMessageNetworkManager -fetchDetectInfo:` | 同上 |
| `/api/sns/v2/system_service/splash_*` | `XYPHSplashNetworkManager_CPT`（+`…asyncOptimizationWithExposureQueue:showQueue:opportunity:asyncOptimizaID:completion:`） | 同上 |
| `/api/sns/v6/homefeed` | `XYNetworkApiOptManager +isFeedAPIRequest:` | 同上 |
| `/api/search/fls/placeholder` | `XYSearchPlaceholderManager +requestStoreSearchPlaceholder(WithTradeMap:)` | 同上 |
| `/api/sns/v2/message/config` | `XYPMMessageNetworkManager -fetchCommonConfig` | 同上 |
| `/api/sns/v1/tag/ads_engage`（regbase） | `XYAPIAuthRouter -requestAdsEngageWithDeeplink:stripAntiParameter:callType:completion:` | struct 0x111ca9b20 / 0x1043ecf3c |
| `/api/sns/v1/tag/reobpage`（regbase） | `XYAPIAuthRouter -showTagGuide_v2` | 同上 |
| `/growth/cny2026/access`（regbase） | `TIGroupCollect -sampleSensorBiasWithCompletion:` / `-TIFillX3xxInto:completion:` | func 0x1035eac30 / 0x1035eb998 |
| `fe.rnote.com/api/feresource/v1/web` | `XYWebBuiltinDownloader -buildInApi` | 同上 |
| 图片/CDN 域（sns-avatar-qc / rednotecdn 等） | `XYURLPattern +fixPattern:` / `XYURLRigger -registerURLPattern:…` | 同上 |

### 7.2 C 级：运行时拼接 / 配置驱动（无静态 path 字面）

`edith.rnote.com` 的 `system_service/device_params_info`（7 次）、`cold_start_config`、`migration_config`、`flag_exp`、`consent/*`、`capa/configlist`、`matrix/dsl/templates`、`media/v1/upload/permit`、`push/get_server_racing_result`、`query_badge_exp`、`user_cache/follow_cache_check`、`note/beautys_group`、`inspiration/*`、`usergrowth/behavior/getflowlist`、`homefeed/categories`、`update_device`、`/api/sns/v1/followings/reddot` 等。
- 唯一命中的是 host 常量（`edith.rnote.com` struct 0x111be58c0）与 CDN 域名常量 → **path 由运行时拼接或配置下发**（B）。
- 最可能锚点：`XYAPIService`（`-config`/`-launch` 已 A 级）、`XYNetworkApiOptManager`、`XYConfigCenter`、`XYUGIdentifyManager`/`GrowthInfoUploader`（见 §3 归属表）。
- 动态侧在 Cronet `didReceiveResponse:` 已能拿到这些端点的完整 URL，静态地图到此为止即可（不阻塞交付）。

### 7.3 与注册链的关系

- `as.rnote.com` 的 3 端点**不在本表**（无 ObjC 归属，走 TITiny C++ 区）→ 见 [TITINY_FLOW_9_54.md](TITINY_FLOW_9_54.md)：dispatcher `0x10359e310`、状态机 `0x10359e820`、8 端点表。
- `device_params_info` / `update_device` / `signal_report` 属「设备注册后的环境上报」，其 ObjC 归属已定（GrowthInfoUploader / XYUGIdentifyManager / XYDeviceInfoUploader / BGPushTokenOperation），见 §3 表。

---

## 8. 关联文档

- [TITINY_FLOW_9_54.md](TITINY_FLOW_9_54.md)：as.rnote.com/TITiny 注册链控制流（dispatcher/状态机/body/magic/keychain SSK 点/hook 建议）
- [DIFF_945_954_9_54.md](DIFF_945_954_9_54.md)：9.54 vs 9.45.2 差异量化（端点/类/keychain 槽/SDK）
- [ANCHORS_FOR_DYNAMIC.md](ANCHORS_FOR_DYNAMIC.md)：hook 锚点总表
- [CRONET_HOOK_CANDIDATES_9_54.md](CRONET_HOOK_CANDIDATES_9_54.md)：Cronet 明文观察点
- 新增工件：`headers/cap954_main_requests.tsv`（122 行）、`cap954_regbase_requests.tsv`（25 行）、`cap954_main_sign.txt`（105 条签名 body 明文）、`cap954_main_as_ssl.txt`（as.rnote.com h2 明文帧 43 条）、`endpoint_owner_map.tsv`（125 行）、`endpoint_owner_map_regbase.tsv`（50 行）
