# 抖音 41.0.0 静态 A 线 — 设备注册（device_register）链静态定位

> 目标：`com.ss.iphone.ugc.Aweme`，CFBundleShortVersionString **41.0.0**，CFBundleVersion **410017**，
> CFBundleExecutable **Aweme**，SSAppID **1128**，MinimumOSVersion 15.0（`artifacts/Info.plist` 实测）。
> 被分析二进制：`ipa/app_bundle/AwemeCore`（MH_DYLIB，**1,036,201,232 B**，imagebase=0x0，cryptid=0 已解密，
> 真实代码全部在此；`Aweme_stub` 276 KB 仅依赖 `@rpath/AwemeCore.framework/AwemeCore`）。
>
> **本线只做静态定位**：所有结论都是"代码/数据里在什么地方、引用什么字符串、写什么字段"，
> 不做算法还原、不做动态验证、不宣称"已还原/已解出"。凡是静态未定位到的生成算法一律标 **UNVERIFIED**。
>
> 证据锚点格式：`文件 + 段/文件偏移或虚拟地址 + 字符串原文`。
> AwemeCore 段映射：`__TEXT` vm=0x0 foff=0x0（`__text` addr=0x8000 sz=0x283caa14；`__cstring` addr=0x2addd380；
> `__const` addr=0x29d808c0）；`__DATA` vm=0x31de8000 foff=0x31de8000（`__cfstring` addr=0x3434d608；
> `__objc_classlist` addr=0x351bcb28；`__objc_methlist` addr=0x2847ca00）；`__LINKEDIT` vm=0x3bec8000 foff=0x3b568000（**vm≠foff，差 0x760000**）。
> 因此 **__TEXT/__DATA 内 "文件偏移 == 虚拟地址"**，本文所有地址既可直接用于 `dd skip=<va>` 亦可用于 IDA 的 imagebase=0。

---

## 0. 结论速览（TL;DR）

1. 注册链的宿主类是 **`TTInstallIDManager`**（`__objc_classlist` 条目 cls_va=**0x39d5c208**，**211** 个方法），
   不是类名里含 "DeviceRegister" 的类（全 134,865 个类里没有这种类名）。
2. 注册请求 URL、激活请求 URL 由一个 **C++ 函数 `0x12c43dbc`** 写入配置键
   `register_url_string` / `activate_url_string`（值分别是
   `https://log.snssdk.com/service/2/device_register/` 与 `https://ichannel.snssdk.com/service/2/app_alert_check/`）。
3. 注册请求由 **block invoke 函数 `0x12cfd484`**（`-[TTInstallIDManager registerDeviceWithCompletionHandler:callback:]_block_invoke`）构造：
   query = `?` + `device_id=%@&is_activated=%d&aid=%@` + `&tt_data=a`，method=`POST`，
   请求经 **`TTNetworkManager`**（classref 槽 0x3950d780 → 类对象 0x39d5f9f8）发出，响应由
   **block invoke 函数 `0x13455704`**（`..._block_invoke_2`）解析。
4. 注册 body（`tt_data=a` 明文层）由 **block 函数 `0x12cfe25c`（959 条指令）** 组装，顶层 19 个字段 +
   `header` 子字典 23 个字段（`magic_tag` = `ss_app_log`）；`vendor_id` 取自 `-[UIDevice identifierForVendor]`。
5. 注册/激活请求共用一个 ObjC serializer：
   `TTInstallGetHTTPRequestSerializer -URLRequestWithURL:params:method:constructingBodyBlock:commonParams:`
   （IMP **0x1417ddb4**，types `@56@0:8@16@24@32@?40@48`）。
6. did/iid 本地持久化文件名是 **`ttinstall_ids.plist`**，读写在 `_identifierFromFileForKey:`（0x128f42f4）与
   `_backupToFileWithIdentifier:forKey:`（0x129e7868）；键 `kDeviceIDStorageKey` / `kClientDIDStorageKey`。
7. 响应字段：`device_id` / `install_id` / `device_token` / `klink_edi` / `klink_eii` / `klink_egdi` / `new_user`，
   响应头取 `x-tt-logid`；`device_register` 响应头还会驱动 store-idc/region 路由（`0x1347f06c`）。
8. 注册之外还有三条副链：**dtrait**（`/service/2/dtrait/`）、**klink egdi**（`klink.amemv.com/service/1/client_context/`）、
   **GF 画像**（`/service/3/device_sdk/stats_collect/`，Content-Type `application/octet-stream;tt-data=a`）。
9. **签名头（x-argus/x-ladon/x-gorgon/x-khronos/x-ss-stub/x-tt-dt）在本目标里只定位到"头名"与其在 TTNet 头名表的状态**，
   算法生成点静态未定位 → 全部 **UNVERIFIED**（详见 `static_a_network_stack.md` §5）。
10. 与 AwemeLS（生活服务 38.1.2）先验一致的点：URL/query/body 形态、`tt-data=a`、C++ 层直用签名头名、
    `x-helios`/`x-medusa` 静态零命中；不一致的点：Aweme 的 `mssdk` 关键字在已扫 6 个 section **零命中**，
   指纹域名未定位（AwemeLS 的 `mssdk.bytedance.com` 不能直接套用，标 UNVERIFIED）。

---

## 1. 方法学与可复跑命令

所有结论由以下本地脚本产出（均在 `projects/douyin_41_0_0/scripts/`，UTF-8 无 BOM）：

| 脚本 | 用途 |
|---|---|
| `static_a_macho.py` | 手工 mmap 解析 Mach-O（不整体加载 989 MB）：`layout` / `strings` / `anchor` / `ptr` / `xref` / `disasm` / `objc` |
| `static_a_sym.py` | LC_SYMTAB / LC_DYLD_EXPORTS_TRIE / 段表；`info` / `sym --addr` / `exp --addr` / `grep --pat` |
| `static_a_scanfn.py` | `fnstrings --addr`（单函数全范围反汇编 + 解析其 materialize 的常量）、`findptr --targets`（全文件 8 字节指针扫描）、`calls --addr`（bl/tail/indirect 目标）、`hexdump` |
| `static_a_query.py` | 过滤 `static_a_strings.json` / 1.87M 条 ObjC 索引 |
| `static_a_impindex.py` | 由 `__objc_classlist` 产紧凑 TSV（classes/methods），支持 `addr`/`cls`/`sel`/`clsmsel` |
| `static_a_headers.py` | 产 `headers/static_a_*.txt` 与 `binary_analysis/static_a_summary.json` |

```powershell
$py = '.\.venv\Scripts\python.exe'
$b  = 'projects\douyin_41_0_0\ipa\app_bundle\AwemeCore'
# 布局 / 字符串锚点 / 引用
& $py projects\douyin_41_0_0\scripts\static_a_macho.py --bin $b layout
& $py projects\douyin_41_0_0\scripts\static_a_macho.py --bin $b disasm --addr 0x12cfd9e0 -n 40
# 单函数常量解析（注册请求构造 block）
& $py projects\douyin_41_0_0\scripts\static_a_scanfn.py $b fnstrings --addr 0x12cfd484
# 类/方法索引
& $py projects\douyin_41_0_0\scripts\static_a_impindex.py cls 'TTInstall'
& $py projects\douyin_41_0_0\scripts\static_a_impindex.py clsmsel --cls-p '^TTInstallIDManager$' --sel-p 'register|device|install'
```

**符号表不可用的实测依据**：`LC_SYMTAB` nsyms=**12005**（extdef 5136 / undef 6868），`LC_DYLD_EXPORTS_TRIE` 仅 **5371** 个名字，
且全是 ObjC/Swift 全局符号与 C 库符号（`_ZSTD_isError`、`_cJSON_*`、`_$s17AWEAppIntentSwift...`），
**没有任何本地 C++ 静态函数名** → 函数归因只能靠 "xref 到字符串 + capstone 反汇编 + ObjC 索引反查 IMP"。

**ObjC 元数据索引**：`__objc_classlist` 0x107688 B / 8 = **134,993** 槽位，成功解析 **134,865** 个类、
**1,869,463** 个方法（`binary_analysis/static_a_objc_classes.tsv` 6.2 MB / `static_a_objc_methods.tsv` 153 MB）。
`class_ro_t` 实测布局（用 `BDUGDeviceManager` @0x39d10fd8 验证）：
`flags u32@0x00 / instanceStart u32@0x04 / instanceSize u32@0x08 / ivarLayout@0x10 / name@0x18 / baseMethods@0x20 / baseProtocols@0x28 / ivars@0x30 / weakIvarLayout@0x38 / baseProperties@0x40`。
方法列表判据：`entsizeAndFlags & 0x80000000` → relative 表（entsize=12），此时项内 name 是**大相对偏移**，
可能指向 `__objc_selrefs` 槽，需再解一层 qword 才拿到 selector 字符串。

---

## 2. 组件地图（类 + 方法数，全部来自 `headers/static_a_classes.txt`）

### 2.1 注册主干（UG/TTInstall 设备 SDK，全部在同一 dylib 内）

| 类 | cls_va | 方法数 |
|---|---|---|
| **`TTInstallIDManager`** | 0x39d5c208 | **211** |
| `TTInstallRegisterTrackerModel` | — | 37 |
| `TTInstallActiveTrackerModel` | — | 19 |
| `TTInstallTracker` / `TTInstallTrackerModel` / `TTInstallUtil` | — | — |
| `TTInstallGetHTTPRequestSerializer` | — | 1 |
| `TTInstallSandBoxHelper` | 0x39d5c2d0 | 2 |
| `TTInstallCloudUtil` | — | — |
| `TTInstallGFManager` / `TTInstallGFConfig` / `TTInstallGFCollector` / `TTInstallGFCollection` / `TTInstallGFHandler` / `TTInstallGFHttpRequestSerializer` | — | 51 / 16 / 8 / 5 / — / 2 |
| `TTInstallDtraitConfig` / `TTInstallDtraitHttpRequestSerializer` / `TTInstallDtraitRequestParam` / `TTInstallCacheDtrait` / `TTInstallDtraitBizUtil` | — | 19 / 2 / 6 / 5 / — |

### 2.2 BDUG 设备/推送组件（并行存在，**不是**注册主链）

`BDUGDeviceManager`(0x39d10fd8, 21 方法)、`BDUGDeviceTokenManager`(0x39d11ac8, **52**)、`BDUGDeviceCollector`(0x39d10f38, 11)、
`BDUGDeviceHTTPRequestSerializer`(0x39d10f88, 1)、`BDUGDeviceSettings`(0x39d11050)、`BDUGDeviceUnionCacheManager`(0x39d11b18, 21)、
`BDUGDeviceUnionConfig`(0x39d11b68, 12)、`BDUGDeviceUnionNetHelper`(0x39d11be0)、`BDUGUnionPostRequestSerializer`、
`BdugdeviceinfoRoot`(0x39d110a0)、`BDUGFlow*`（约 40 个）、Swift `_TtC16BDUGLiveActivity*`。
> 判断依据：BDUG 的 `deviceToken`/`setDeviceToken:` 与注册链的 `device_token` 字段同名但归属不同模块；
> 注册链中出现的 `device_token` 字段由 `TTInstallIDManager` 的响应 block 写入（见 §5），
> 二者是否交叉（BDUG 的 token 是否供 TTInstall 使用）**静态未定位 → UNVERIFIED**。

### 2.3 网络层（详见 `static_a_network_stack.md`）

`TTNetworkManager`(0x39d5f9f8, 234 方法) / `TTNetworkManagerChromium`(0x39d5fb88, 334) /
`TTNetworkManagerApiParameters`(75) / `TTQUICModule`(0 方法) / `TTQuicHint`(Host/Port/AlterPort) /
`TTNetURLSessionDelegate` / `TTNetProtocolUtil` / `TTNetInitMetrics` / `CronetQueryServerInfoJob` / `CronetUploadJob`。

---

## 3. 链路时序（静态可见的调用次序）

```
TTInstallService 配置阶段
  └─ C++ fn 0x12c43dbc (96 insns)                  ← URL/配置初始化
       register_url_string  = https://log.snssdk.com/service/2/device_register/
       activate_url_string  = https://ichannel.snssdk.com/service/2/app_alert_check/
       install_disable_encrypt / need_encrypt        (CFString 0x34848f28 / 0x3437bb08)

注册阶段
  TTInstallIDManager
    -registerDeviceWithCompletionHandler:callback:            IMP 0x12cfc79c (55 insns, 调度壳)
      startRegisterDeviceWithAutoActivated:success:failure:scene:   IMP 0x12cf355c
      _registerDeviceWithRetryTimes:scene:trackerModel:success:failure:  IMP 0x12cf47ac
        (日志 begin register device, deviceID: %@, installID: %@.  @0x3444a648)
        └─ block_invoke 0x12cfd484 (455 insns)    ← ★请求构造（query/POST/通知/TTNetworkManager）
              └─ TTNetworkManager (classref slot 0x3950d780 → 类对象 0x39d5f9f8) [bl 0x175e34e0 = msgSend]
        └─ block_invoke_2 0x13455704 (449 insns)  ← ★响应处理（x-tt-logid / did / iid / device_token / ...）
    body 组装 block 0x12cfe25c (959 insns)        ← ★明文参数表（header.magic_tag = ss_app_log）

激活阶段
  -activateDeviceWithRetryTimes:scene:completionHandler:            IMP 0x1417d770
    └─ block 0x1417d788 (229 insns)  ← ★activate 请求构造（GET，%@?%@&is_activated=%d）
  -_activateDeviceWithRetryTimes:                                   IMP 0x13487024 (键 dr_active_aweme_auto_activated)

响应后处理 / 副链
  -ttinstall_handleCurrentRegionResponseHeaders:trackerModel:       IMP 0x1347f06c (引用 "device_register")
  -_preloadDtrait                                                   IMP 0x12cfb738  → /service/2/dtrait/
  -_postTicketGuardInfo                                             IMP 0x7ea1a98   → klink.amemv.com/service/1/client_context/
  TTInstallGFManager -startStatusCollectWithParams:secDtrait:retryCount:callback:  IMP 0x1469ef8c → /service/3/device_sdk/stats_collect/
```

---

## 4. 请求构造逐点证据

### 4.1 URL/配置初始化：C++ fn `0x12c43dbc`（96 insns，0x12c43dbc–0x12c43f3c）

- 该函数 xref 命中 `https://log.snssdk.com/service/2/device_register/` 的 **CFString 结构 0x34848ee8**
  （`adrp 0x12c43df8 / add 0x12c43dfc`，`__cfstring` cstr 指针指向 `__cstring` **0x2bf91026**，len=49）。
- 同函数内还 materialize：`activate_url_string`（CFString 结构 **0x34848f08**，
  cstr `https://ichannel.snssdk.com/service/2/app_alert_check/`）、`install_disable_encrypt`（结构 0x34848f28）、
  `need_encrypt`（结构 0x3437bb08）。
- 配置键字符串（裸 `__cstring`）：`register_url_string` @**0x2b373a93**、`activate_url_string` @**0x2b373cfe**、
  `install_disable_encrypt`、`need_encrypt`。
- **__CFConstantString 结构定位法**（本文所有 CFString 地址都用此校验）：
  结构 = 指向它的指针槽 − 0x10；布局 `isa@0x00`（链式 fixup 值 0）、`flags@0x08`（实测 0x7c8）、`cstr@0x10`、`length@0x18`。
  用错误基址（不 −0x10）做全文件 8 字节指针扫描时命中数为 **0**，即该布局的实测反证。

### 4.2 注册请求构造：block invoke `0x12cfd484`（455 insns）

名字证据（自证，`static_a_scanfn.py fnstrings` 命中）：`__cstring` @0x2b373b10 =
`-[TTInstallIDManager registerDeviceWithCompletionHandler:callback:]_block_invoke`。

| 动作 | 证据 |
|---|---|
| 读 `register_url_string` 配置，空则断言 | `__cstring` @0x2b373a93 / @0x2b373aa7 `Please to set the TTInstallService's register_url_string!` |
| query 格式串 | `device_id=%@&is_activated=%d&aid=%@` @0x2b373ae1（CFString 结构 **0x3444a328**，`adrp 0x12cfd778 / add 0x12cfd77c`）+ `&tt_data=a` @0x2b373b05（结构 **0x3444a348**，`adrp 0x12cfd7f8 / add 0x12cfd7fc`）；两者**在同一函数**内 → 拼 query 处即此 block |
| 参数字典键 | `header`、`idfa`、`auth_status`、`need_encrypt` |
| 通知 | `TTInstallDeviceWillRegisteredNotification`（CFString 0x3444a168） |
| 日志 | `begin register device request, URLString: %@, params: %@.` @0x3444a388（物化点 0x12cfd9c4）；`begin sync idfa authorization status to TTNet` @0x3444a368 |
| HTTP method | `POST` @0x34369908 |
| 发送目标 | `0x12cfda14 adrp x8,#0x3950d000` / `0x12cfda18 ldr x0,[x8,#0x780]` → 槽 0x3950d780 内指针 = **0x39d5f9f8** = `TTNetworkManager` 类对象；`0x12cfda1c bl 0x175e34e0`（arm64e msgSend trampoline） |
| 响应回调 | block 指针 **0x13455704**（`0x12cfda6c via=add`） |
| 跟踪上报 | `bl 0x1250f360`（参数 w3=2, w4=0x181，strings 0x2b3739a7 `TTInstallIDManager.m`、0x343bce48 `TTInstall`） |

> 调用解析注记：AwemeCore 的跨模块调用多为 **arm64e branch island**（形如 `0x175def84: b #0x1f26167c`），
> 需两跳才到真实实现（例如落到 0x26edad80 附近）。因此"bl 到哪"不等于"调用哪个真实函数"，
> 本文只记录 **bl 目标为本地函数** 的锚点（不经过 island 的才直接采信）。

### 4.3 注册 body 组装：block `0x12cfe25c`（959 insns）

该函数 materialize 以下字串（均为 `__cstring`，逐项可复核 `fnstrings 0x12cfe25c`）：

- 顶层字段（19）：`package`、`app_version`、`is_jailbroken`、`access`、`os`（值 **`iOS`**）、`display_name`、
  `os_version`、`device_model`、`model_display_name`、`language`、`sdk_version`、`channel`、`aid`、`app_name`、
  `timezone`、`user_agent`、`resolution`、`is_upgrade_user`、`TTDetailTags`。
- `header` 子字典（23）：`magic_tag`（值 **`ss_app_log`**）、`region`、`tz_name`、`tz_offset`、`app_language`、
  `app_region`、`listing_region_code`、`cdid`、`install_id`、`device_id`、`klink_egdi`、`device_token`、`scene`、
  `vendor_id`、`idfa`、`auth_status`、`custom`、`register_custom`、`TTInstallCloudUtil`、`cloudarray`。
- 取值点：`vendor_id` ← `-[UIDevice identifierForVendor]`（`__objc_methname` `identifierForVendor` @0x2e2332a7，
  引用点 0x12cfedc0 附近）；`TTDetailTags` ← selector `detailParams`（methname 0x2dee3caa）；
  `cloudarray` ← selector `cloudArray`（methname 0x2ddaa8f2）。
- 类引用（`__objc_classrefs` 槽）：`TTInstallIDManager` 0x39d5c208、`TTInstallSandBoxHelper` 0x39d5c2d0、`TTInstallTracker` 0x39d5c2f8。

### 4.4 序列化：`TTInstallGetHTTPRequestSerializer`（单一方法类）

`-URLRequestWithURL:params:method:constructingBodyBlock:commonParams:` IMP = **0x1417ddb4**，
types `@56@0:8@16@24@32@?40@48`（即 url / params / method / bodyBlock / commonParams）。
注册与激活都复用这一个 serializer（`register_url_string` 与 `activate_url_string` 都提到 "TTInstallService" 的配置键）。

---

## 5. 响应处理：block invoke `0x13455704`（449 insns）

名字证据：`__cstring` @0x2b373bc9 = `-[TTInstallIDManager registerDeviceWithCompletionHandler:callback:]_block_invoke_2`。

| 动作 | 证据 |
|---|---|
| 取响应头 logid | `x-tt-logid` @0x3438e2e8 |
| 日志 | `end register device request, logid:%s, error: %@, jsonObj: %@.` @0x3444a3a8 |
| 响应字段 → 存储键 | `device_id` → `kDeviceIDStorageKey` @0x34449f88；`install_id`；`klink_edi`；`klink_eii`；`device_token`（CFString 0x3444ad48，cstr 0x2b374715）；`klink_egdi`（CFString 0x3444ad28）；`new_user`（CFString 0x34446ac8，cstr 0x2b36fb3f）；`kClientDIDStorageKey` @0x3444aca8 |
| 云控 | `TTInstallCloudUtil` @0x3444ada8 |
| 服务元数据键 | `kTTInstallServiceAppVersion` @0x3444a088、`kTTInstallServiceChannel` @0x3444a068、`kTTInstallServiceLastRequestTime` @0x3444a0c8 |
| 后续跟踪 | `TTInstallRegisterTrackerModel`（37 方法）字段含 request/response 时间、retryCount、logid 类语义（方法名可见，字段级静态未逐条核对 → UNVERIFIED） |

**响应头驱动 region/store-idc**：`-ttinstall_handleCurrentRegionResponseHeaders:trackerModel:` IMP **0x1347f06c**（146 insns）
xref 到字串 **`device_register`**（CFString 结构 0x3444a888，`adrp 0x1347f12c / add 0x1347f130`）。
配套路由配置串（`__cstring` @**0x2c090688**）：
```json
{"update_store_idc_path_list": ["/service/*/device_register/", "/service/*/device_register_only/", "/passport/*"],
 "add_store_idc_host_list": ["*.snssdk.com", "*.amemv.com"]}
```
即：**命中 `/service/*/device_register/` 的响应会被用来更新 store-idc 域**（`x-tt-store-idc` 等头在 TTNet 头名表内，见网络文档）。
另一入口 `-ttinstall_handleCurrentRegionResponseForRequest:response:responseError:` IMP 0x7e9fb88。

---

## 6. 激活（activate）链

| 项 | 值 / 证据 |
|---|---|
| 入口 | `-activateDeviceWithRetryTimes:scene:completionHandler:` IMP **0x1417d770**；带 trackerModel 版本 IMP 0x14181e48 |
| 请求构造 block | **0x1417d788**（229 insns，紧跟 0x1417d770 之后，即该 IMP 函数的 block）|
| URL 来源 | 配置键 `activate_url_string`；空则断言 `Please to set the TTInstallService's activate_url_string!` @0x2b373d12 |
| URL 形态 | `%@?%@&is_activated=%d`（CFString 结构 **0x3444a508**，cstr 0x2b373d4c）|
| method | `GET` @0x343698c8 |
| 通知 | `TTInstallDeviceWillActivatedNotification`（CFString 0x3444a188）|
| 参数 | 带 `idfa`；`is_activated` 字段名 @0x2b373d62 |
| 记账键 | `_activateDeviceWithRetryTimes:` IMP 0x13487024 使用 `dr_active_aweme_auto_activated`（CFString 0x3444a688）|
| 模型 | `TTInstallActiveTrackerModel`：`isActivated` / `isAutoActivated` / `scene` / `startActivateTime` / `sendRequestTime` / `responseEndTime` / `retryCount` / `logid` |
| 其它入口 | `activateDeviceWithCompletionHandler:` 0x7ea0e50、`activateDeviceWithScene:completionHandler:` 0x7ea0e64 |

> 形态对照（UNVERIFIED 部分）：AwemeLS 先验里 `is_activated=0` 走 device_register、`is_activated=1` 走激活分支，
> 本目标静态只证明 **device_register 与 app_alert_check 是两个不同 URL + 两个不同 block**，
> 以及 query 里 `is_activated` 由格式化参数决定；**取值来源（如何判定已激活）静态未定位 → UNVERIFIED**。

---

## 7. 副链（注册后触发的设备信息上报）

### 7.1 dtrait（设备画像绑定）
- URL `https://log.snssdk.com/service/2/dtrait/`（`__cstring` **0x2b3749a0**，CFString 结构 0x3444b048）；
  引用函数 0x7ea4e74 / 0x7ea847c（`adrp 0x7ea52d4 / 0x7ea861c`）。
- 请求头：`x-tt-device-dtrait` @0x2b374a34、`x-tt-device-dtrait-token` @0x2b374a5a。
- 日志：`requestBindDtrait did:%@ encryptDtrait:%@` @0x2b374976；
  `requestBindDtrait fail, encryptDtrait empty:%d, did empty:%d` @0x2b374928；`bind dtrait device id empty` @0x2b374bd9。
- 占位 selector：`tt_dhkbg98abagal114:encryptDtrait:did:error:responseDict:`（`__objc_methname` @0x2f0db9d2，
  IMP 未见 → 该 selector 可能由运行时字符串解密后注册，UNVERIFIED）。
- 类：`TTInstallDtraitConfig`(19)、`TTInstallDtraitHttpRequestSerializer`(2)、`TTInstallDtraitRequestParam`(6)、
  `TTInstallCacheDtrait`(5)、`TTInstallDtraitBizUtil`；入口 `-_preloadDtrait` IMP 0x12cfb738、`-_refreshDtraitConfig:` IMP 0x13456858
  （category 自证 `TTInstallIDManager+GFManager.m`）。

### 7.2 klink egdi/eii（ticket guard）
- `-_postTicketGuardInfo` IMP **0x7ea1a98**（279 insns）→ URL
  `https://klink.amemv.com/service/1/client_context/?`（CFString 结构 0x3444a748）+ `tt_data=a`（结构 0x3444a768）+ `POST`。
- body 参数：`device_id`、`installation_id`、`app_id`、`app_version`、`sdk_version`、
  `basic_context`{`klink_edi`,`klink_eii`}、`security_context`。
- 重试入口 `-_fetchKlinkEgdiIfNeededWithRetryTimes:trackerModel:` IMP 0x134875e0；
  特性开关键 `register_device_klink_egdi_enable` @0x2bf90b75。
- 签头辅助 `-ticketGuardHeadersWithUrl:signItem:useTicketRequest:` IMP 0x7ea1ef8。

### 7.3 GF 画像（stats_collect）
- `TTInstallGFManager -startStatusCollectWithParams:secDtrait:retryCount:callback:` IMP **0x1469ef8c** →
  URL `https://log.snssdk.com/service/3/device_sdk/stats_collect/`（CFString 结构 0x3444be88，`adrp 0x1469f0a0 / add 0x1469f0a4`）。
- `TTInstallGFHttpRequestSerializer -URLRequestWithURL:headerField:params:method:constructingBodyBlock:commonParams:` IMP **0x1469f130** →
  Content-Type `application/octet-stream;tt-data=a`（CFString 结构 0x343bc2e8，`adrp 0x1469f518 / add 0x1469f51c`）。
- body 采集入口 `-_getGFCollectBody:` IMP 0x7e9f0f0；触发 `-_fetchGFIfNeeded` IMP 0x13487850。
  （AwemeLS 先验的 `TTInstallGFManager collectDB0/DC0/DM1/DO0/DR2` 方法名在本目标类里可见同类命名，具体字段集 UNVERIFIED。）

---

## 8. did / iid 来源与存储

| 项 | 证据 |
|---|---|
| 存储文件 | **`ttinstall_ids.plist`**（`__cstring` @0x2b373825，CFString 结构 0x3444a108）；读取 `-_identifierFromFileForKey:` IMP **0x128f42f4**，写入 `-_backupToFileWithIdentifier:forKey:` IMP **0x129e7868** |
| 存储键 | `kDeviceIDStorageKey` @0x34449f88（did）、`kClientDIDStorageKey` @0x3444aca8（client did） |
| 读取接口 | `-deviceID` IMP 0x128f2f30；`-installID` IMP 0x128f3ebc；`-clientDID` IMP 0x12b18f30；`-dToken` IMP 0x12b94e40；`-encryptedDeviceID` IMP 0x7ea1210；`-encryptedInstallID` IMP 0x7ea1384 |
| 写入/清除 | `-setDeviceID:` IMP 0x1347eee0；`-setInstallID:` IMP 0x134e9278；`-clearDeviceIDAndInstallID` IMP 0x7ea2e7c；`-clearAllIDs` IMP 0x7ea03a4 |
| 是否需要重新注册 | `-isDeviceRegistered` IMP 0x128f3ca0；`-_needRegsiter` IMP 0x7ea2138（比较 `kTTInstallServiceChannel` / `kTTInstallServiceAppVersion` / `kTTInstallServiceLastRequestTime` → 即 **渠道/版本/上次请求时间变化会触发重新注册**）|
| 注册成功通知 | `-_notifyDeviceRegisterd` IMP 0x1345dd90 |
| 场景/一次性键 | `-registerDeviceWithSceneStatus:completionHandler:` IMP 0x7ea0930 → `dr_register_scene_status_%ld`；`-registerDeviceOnceWithCompletion:` IMP 0x7ea0a5c → `dr_register_once` |

> **did/iid 首次生成算法**（UUID？Keychain？）静态未定位 → **UNVERIFIED**。
> 已定位的是"从哪读、往哪写、什么条件重注册"，不是"值怎么生成"。

---

## 9. 参数表（逐字段：静态证据 / 来源类型 / 备注）

来源类型定义：**① 纯算/静态常量**（客户端常量或本地算法）、**② 设备态**（本地设备/系统状态、持久化标识）、
**③ 服务端下发**（上游接口响应透传）。凡静态只能看到"字段名与赋值位置"而无值来源链的，一律标 UNVERIFIED。

### 9.1 注册 query（`POST {register_url_string}?device_id=…&is_activated=…&aid=…&tt_data=a`）

| 字段 | 静态证据 | 来源类型 | 备注 |
|---|---|---|---|
| `device_id` | 格式串 @0x2b373ae1；响应 block 写 `kDeviceIDStorageKey`（0x34449f88） | **②→③**（首次②，注册后以③为准） | 未注册时为空/占位；具体首启生成 UNVERIFIED |
| `is_activated` | 格式串 @0x2b373ae1；`is_activated` 字串 @0x2b373d62 | **② 设备态**（本地激活状态） | 取值判定点静态未定位 → UNVERIFIED |
| `aid` | 格式串 @0x2b373ae1；Info.plist `SSAppID=1128` | **① 静态常量（配置）** | 代码里未见 `aid` 常量直接引用点，绑定关系 UNVERIFIED；`APP_STORE_APP_ID=1142110895` 是商店 id 非 aid |
| `tt_data=a` | @0x2b373b05 | **① 静态常量** | 声明 body 走 tt-data 加密通道；明文/密文切换由 `need_encrypt`/`install_disable_encrypt` 配置控制（UNVERIFIED 具体分支） |

### 9.2 注册 body 顶层（`0x12cfe25c` 组装）

| 字段 | 静态证据 | 来源类型 | 备注 |
|---|---|---|---|
| `package` / `app_version` / `sdk_version` / `channel` / `app_name` / `display_name` / `user_agent` | 字段名字串在 0x12cfe25c | **① 常量/配置**（取自 Bundle 与 TTInstallService 配置） | 具体取值 API（如 Bundle.main）静态未逐项定位 |
| `os` = `iOS` | 值字串 `iOS` 在 0x12cfe25c | **① 静态常量** | — |
| `os_version` / `device_model` / `model_display_name` / `resolution` / `language` / `timezone` / `is_jailbroken` | 字段名字串在 0x12cfe25c | **② 设备态**（系统/硬件查询） | 各字段的取值函数（如 `uname`/`sysctlbyname`）静态未逐项落到函数地址 → UNVERIFIED |
| `access` / `is_upgrade_user` | 同上 | **②/①（本地状态）** | 语义 UNVERIFIED |
| `TTDetailTags` | 同上；selector `detailParams` | **② 设备态**（由 App 侧 detail 提供） | — |
| `header` | 同上（子字典） | **① 结构常量** | 与 AwemeLS 先验同形的 `header` 包裹 |

### 9.3 注册 body `header` 子字典

| 字段 | 静态证据 | 来源类型 | 备注 |
|---|---|---|---|
| `magic_tag` = `ss_app_log` | 值字串在 0x12cfe25c | **① 静态常量** | AppLog 协议魔数 |
| `device_id` / `install_id` / `device_token` / `klink_egdi` | 字段名 + `TTInstallIDManager` getter（§8） | **③ 服务端下发**（上一轮响应）+ **②** 持久化 | 首轮为空 |
| `cdid` | 字段名 | **③/②** | 生成/来源静态未定位 → UNVERIFIED |
| `vendor_id` | `-[UIDevice identifierForVendor]`（methname 0x2e2332a7，引用 0x12cfedc0 附近） | **② 设备态** | IDFV |
| `idfa` / `auth_status` | 字段名 + block 内 `begin sync idfa authorization status to TTNet` @0x3444a368 | **② 设备态** | ATT 授权状态；取值 API（ATTrackingManager）静态未逐项定位 |
| `region` / `tz_name` / `tz_offset` / `app_language` / `app_region` / `listing_region_code` | 字段名 | **② 设备态/① 配置** | 与 region/store-idc 逻辑相关（§5） |
| `scene` | 字段名；对应 `scene` 参数与 `dr_register_scene_status_%ld` | **② 设备态**（调用方传入） | — |
| `custom` / `register_custom` | 字段名；`-getRegisterCustomParams` IMP 0x12d1bfd4、`registerCustomParams` IMP 0x14e16618 | **② 业务侧注入** | 内容由上层业务设置 → UNVERIFIED |
| `cloudarray` / `TTInstallCloudUtil` | 字段名 + selector `cloudArray` | **③ 云端下发**（`TTInstallCloudUtil`） | 静态未定位下发接口 → UNVERIFIED |

### 9.4 请求头

| 头 | 静态证据 | 来源类型 | 备注 |
|---|---|---|---|
| `Content-Type: application/octet-stream;tt-data=a` | CFString 0x343bc2e8（GF serializer 用）、0x2b21cc7a | **① 静态常量** | 注册 serializer 的 body block 由 `constructingBodyBlock` 决定，注册侧的同类常量引用者见 §4.3；注册是否用同一字符串静态未逐条命中（UNVERIFIED） |
| `x-ss-stub` / `x-ss-dp` / `x-khronos` / `x-gorgon` / `x-ladon` / `x-tython` / `x-argus` / `x-tt-dt` | 见 `static_a_network_stack.md` §4/§5 | **① 纯算（UNVERIFIED 算法；静态仅定位头名与头名表）** | 生成算法静态未定位 |
| `x-tt-logid`（响应） | @0x3438e2e8 | **③ 服务端下发**（响应头） | 仅用于日志/追踪 |

---

## 10. 与 AwemeLS 38.1.2 先验的对照（同源字节系，仅作候选）

| 先验项 | 本目标实测 | 结论 |
|---|---|---|
| `POST log.snssdk.com /service/2/device_register/?device_id=…&is_activated=…&aid=…&tt_data=a` | **全部命中**（§4.2） | 一致（URL 常量 + query 格式串 + `&tt_data=a` 同函数内） |
| body `application/octet-stream;tt-data=a`（`tc\x05` 头） | 常量命中（§7.3 GF serializer）；`tc\x05` 头静态未搜到 | 部分一致；加密头形态 UNVERIFIED |
| 响应加密（`IVQH` 头） | 静态未命中该字串 | **未验证**（本目标可能改形态） |
| 签名头六件套字符串一处集中 | 命中：__cstring 簇 0x2b6742a4 / 0x2b68a5ce / 0x2b68a600 / 0x2b68a60a / 0x2b68a613 / 0x2b68a624，**且被同一函数 0x12ecfb34 的头名表引用** | 一致（字符串集中，C++ 层直用） |
| `x-tt-dt` = 上一轮 device_register 响应的 device_token 链式滚动 | 仅定位到 `x-tt-dt` 的 **ObjC CFString**（0x3444a8e8，引用 0x12b8f51c）；`device_token` 由注册响应 block 写入 | 方向一致，**绑定关系 UNVERIFIED** |
| `mssdk.bytedance.com` 指纹链 | `mssdk` 关键字 6 个 section 零命中 | **未定位**（不可套用 AwemeLS 结论） |
| `x-helios` / `x-medusa` 静态不存在 | 零命中 | 一致 |
| `TTNet Cronet C++ 直接构造请求，不走 NSMutableURLRequest setValue:` | 本目标 `NSMutableURLRequest` 相关类存在（App 其它业务用），但注册链走 `TTInstallGetHTTPRequestSerializer` + `TTNetworkManager` | 方向一致（注册链不直接操作 NSMutableURLRequest 头） |

---

## 11. 证据锚点汇总（函数 → 关键证据）

| 函数/block | 说明 | 关键锚点 |
|---|---|---|
| `0x12c43dbc` | URL/配置初始化（96 insns） | CFString 0x34848ee8 / 0x34848f08 / 0x34848f28；键 0x2b373a93 / 0x2b373cfe |
| `0x12cfc79c` | `-registerDeviceWithCompletionHandler:callback:` | ObjC 索引 IMP |
| `0x12cfd484` | 注册请求构造 block（455 insns） | 0x2b373ae1 / 0x2b373b05 / 0x12cfda14→0x39d5f9f8 / 0x12cfda6c→0x13455704 |
| `0x12cfe25c` | 注册 body 组装 block（959 insns） | 字段名字串集（§4.3）；`identifierForVendor` 0x2e2332a7 |
| `0x13455704` | 注册响应处理 block（449 insns） | 0x3438e2e8（x-tt-logid）/ 0x3444a3a8（end log）/ 0x34449f88 / 0x3444ad48 / 0x34446ac8 |
| `0x1417d770` / `0x1417d788` | activate 入口 / 请求构造 block（229 insns） | 0x3444a508 / 0x343698c8（GET）/ 0x3444a188 / 0x3444a688 |
| `0x1417ddb4` | `TTInstallGetHTTPRequestSerializer` 唯一方法 | types `@56@0:8@16@24@32@?40@48` |
| `0x1347f06c` | region/store-idc 响应头处理（146 insns） | 0x3444a888（"device_register"）/ 路由配置串 0x2c090688 |
| `0x128f42f4` / `0x129e7868` | did/iid 文件读写 | 0x2b373825（"ttinstall_ids.plist"） |
| `0x7ea1a98` | klink ticket guard（279 insns） | 0x3444a748 / 0x3444a768；`register_device_klink_egdi_enable` 0x2bf90b75 |
| `0x1469ef8c` / `0x1469f130` | GF 上报 / GF serializer | CFString 0x3444be88 / 0x343bc2e8 |
| `0x12ecfb34` | TTNet 请求头名表初始化（210 insns） | 35 个头名字符串（见网络文档 §5） |

---

## 12. 未解缺口（明确列出，不含"已还原"表述）

1. **did/iid 首次生成算法**：只定位到 `ttinstall_ids.plist` 读写与键名，未见 UUID/Keychain/AID 生成点。
2. **`aid` 绑定**：Info.plist `SSAppID=1128` 是候选，代码里未定位 `aid` 常量赋值点。
3. **`is_activated` 判定逻辑**：未见比较/置位代码路径。
4. **签名头生成算法（x-argus/x-gorgon/x-khronos/x-ladon/x-ss-stub/x-tt-dt）**：静态只定位头名与头名表；
   `x-helios`/`x-medusa`/`mssdk` 零命中；`Argus*` 类经核实是 WebView/Lynx 风控验证，不是签名算法本体。
5. **body 加密实现**（`tc\x05`、`IVQH` 响应头）：静态未命中，可能存在字符串拼接/运行时构造。
6. **`need_encrypt` / `install_disable_encrypt` 两个开关的实际分支行为**：只定位写入点。
7. **idfa/auth_status 取值 API**：只定位字段名与 TTNet 同步日志。
8. **`custom` / `register_custom` / `cloudarray` 的上游提供者**：只定位 getter/字段名。
9. **`scene` 取值集合**：只定位 `scene` 字段与 `dr_register_scene_status_%ld` 记账键。
10. **跨模块 bl island 的真实目标**：arm64e island 需两跳解析，本文未展开（不影响注册链锚点，但影响"谁调用了 URL 配置函数"这类上游归因）。

**下一步建议**（供 lead 决策）：
- 若要闭合"谁触发注册"：加 `callers` 子命令（向量化扫 `bl` 立即数目标）定位 `0x12c43dbc`/`0x12cfc79c` 的调用者；
- 若要闭合签名头：以 `0x12ecfb34` 头名表为根，反查该表对象（x20 基址）的消费者，追到真正写 header value 的位置；
- 若要闭合 did 生成：在 `_identifierFromFileForKey:` 的返回值空分支上追 `kDeviceIDStorageKey` 的写入者（不在本线产出内）。
