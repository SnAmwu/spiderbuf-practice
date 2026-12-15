# PDD 8.28.0 深度静态分析：设备注册链 / 风控签名 / 白盒加密

- 目标样本：`projects/pdd/binary_analysis/pinduoduo.1a7428ea6d3d2141.raw`
  - 68,003,696 B，arm64 (MH_EXECUTE)，LC_UUID `a54c3a9e-fc1e-3483-9dbd-0da1ed6a7c67`，sha256 `1a7428ea6d3d2141…`
  - Build `202610181455`，App 版本 `8.28.0`，TestFlight 分发；bundle `com.xunmeng.pinduoduo`
- 分析性质：**纯本地只读静态分析**。未连接设备、未注入 Frida、未安装依赖；仅用项目 `.venv`（lief 0.17.6 / capstone 5.0.7 / numpy）。
- 执行者：teammate `static-deep`（task-3），2026-10-21。
- 既有材料交叉验证来源：`docs/static_recon.md`、`docs/REGISTRATION_CHAIN.md`、`artifacts/flows_*.json`。**本报告不盲信既有结论**：所有 RVA 由本轮脚本重新定位；与旧结论冲突处在正文标注。

## 0. 证据分级与 RVA 基准

| 标记 | 含义 |
|---|---|
| **实测静态** | 本轮脚本从二进制直接读出：字符串 VA、`ADRP+ADD/LDR` 交叉引用、函数入口（LC_FUNCTION_STARTS）、ObjC 元数据（classlist/ro_t/method_list）、反汇编指令序列。可复核。 |
| **候选/推断** | 由结构、字符串、调用形态推出的合理归属（如某 selector 的接收者类），未经运行期证实。 |
| **未验证** | 只有存在性证据，算法/语义未还原。 |
| **动态互证** | 与 `flows_*.json` 明文抓包字段互相印证（仅作交叉参考，不当作本轮实测）。 |

- RVA 基准：主二进制 `__TEXT` vmaddr = `0x100000000`；**运行期地址 = pinduoduo module base + RVA**。
- 函数入口权威来源：`LC_FUNCTION_STARTS`（`artifacts/func_starts_20261021.json`，320,164 个入口）。
- ObjC 方法名 → IMP 映射：本轮解析 `__objc_classlist`/`__objc_catlist` → `class_ro_t` → `method_list_t`（绝对指针格式，entsize=24），共 10,649 类 / 181,756 方法 / 54,160 ivar。
- 导入符号 → stub → 调用点：解析 `__stubs`(1,541) + `__objc_stubs`(94,562 个 selector 固定桩) + `LC_DYLD_INFO_ONLY` bindings(122,124)。

## 1. 关键结论速览（先看这张表）

| 主题 | 结论 | 关键 RVA（VA = 0x100000000 + RVA） |
|---|---|---|
| 设备注册请求 | `POST api/galen/app_device/record` 由 **`-[PDDAPIService post:pathParams:bodyParams:reformer:onResponse:]`** 发出；path 是 CFSTR（VA `0x103166a38`），body 键 `user_trace_vo` | 发送方法 `0x5db72c`；路径引用点 `0x769e40` |
| 注册请求构造 | `-[PDDUserTraceManager uploadDeviceInfoWithForceUpdate:action:]` → 内部 C 函数 `0x7694c8` → **载荷构建 `0x769558`** → `0x769d90`（组装 path/body 并 post） | `0x768f34` / `0x7694c8` / `0x769558` / `0x769d90` |
| 注册触发 | `+[PDDStartupTaskManager startUserTrace]`、token/pdd_id/通知/定位变化回调、前台事件均有独立入口 | `0x18a28`、`0x768fe4`、`0x769028`、`0x76906c`、`0x769180` 等 |
| `uuid` | `-[AMDevice deviceID]`（`[AMDevice sharedInstance]` 实例方法） | `0x1b620`（类方法 `0x1b630`；`PDDDeviceUtil deviceID` `0x41ff4`） |
| `vender_id`(IDFV) | `-[AMDevice idfv]` → `UIDevice.identifierForVendor.UUIDString` + NSUserDefaults 缓存键 `pdd_am_device_idfv_6_91_1` | `0x20d40` |
| `device_token`(APNs) | `-[AMUserNotification deviceToken]` ← NSUserDefaults `__DEVICE_TOKEN__`；写入点 `-[AMUserNotification setRawDeviceToken:]`（`%02x` 拼 hex、发 `AMDeviceTokenNotification`） | 读 `0x17150`/`0x420ec`；写 `0x206def8` |
| `voip_token` | `-[AMUserNotification voipToken]` ← NSUserDefaults `__VOIP_TOKEN__` | 读 `0x8b8b4`；键读取 `0x17150` |
| `rctk` 生成 | `-[PddSignature generateSignatureWithTimestamp:path:access:host:post:get:]` 生成 `rctk_plat=rctk_ver=rctk_ts=rctk_nonce=rctk_rpkg` 查询串 | `0x102f7c`；raw 串 `0x10328c`/`0x1033a4`；旧版 `0x102858` |
| `rctk-sign` | `-[PddSignature generateSignatureString:post:get:mode:]`：3 段数据拼接 → `0x1027dc`（内部 `0x102740` init/update/final 哈希 + base64）。块长 0x200 / 输出 0x20 ⇒ **SHA-256 强候选**（未逐字节验证） | `0x103908`；哈希 `0x102740`/`0x1027dc` |
| `rctk`/`rctk-sign` header 注入 | `-[AMMCmtAdaptor headersForURL:data:]`；另有 `+[PDDSignatureHelper signatureWithPath:…]`、`-[PDDSignatureGenerator …]` 包装 | `0x21157e0`；`0x15e7cf4`；`0x1ab951c` |
| `anti-token`（`1ac…`） | `-[TMAntiToken getAnitTokenWithData:]` ← `getHeadMarkData`（拼 3 段原始数据，长度 3/2/123）+ `encodeToken…`/`genToken…`；消费点 `-[AMHTTPRequest rewrite_httpRequest]` 等 | `0x1a21d7c`/`0x1a21fe0`/`0x1a21468`/`0x1a2186c`；消费 `0x73e64`、`0x75e8c`、`0x37b0bc` |
| `__TM_SECURITY_DEVICE__` | TM 风控模板：`TMRiskManagement shortDataWithParams:cost:` 用 `encode_pdd_id/server_time/random_number/device_id1/device_id2/encode_end` 组装 | `0x1a2972c`；`0x1a29328`；`0x1a21468` |
| `meta_info` 加密体 | `-[PDDMeta loadMetaInfoWithURL:…]` 组参数（`data2/aid/dcheck/ip/…` + `[PDDRiskManagement dictForPddIdWithInfo:]` + `innerFirmInfo`）→ 经本地 trampoline `0x10230ed38` 走 **`-[PDDBaseService post:parameters:formBody:onJsonResponse:]`（0x5dda08）** POST `project/meta_info`；`data`/`key` 来自 `TMPddId` 加密 JSON 构造器 `0x1a208a8` | `0xb4db14`；`0xb61c2c`；`0x1a28984`；`0x1a208a8`；发送 `0x5dda08` |
| `phantom encryptInfo` | `-[PDDMeta reportExtraInfo:config:]` → `-[TMAsyncReport asyncDataWithParams:turnOn:]` → `-[TMRiskManagement encryptDictionary:]`（JSON→gzip→`+[TMPddId pdd_encrypt:]`→`0x1a208a8`）→ POST `/api/phantom/gbdbpdv/extra`，body 键 `encryptInfo` | `0xb4e868`；`0x1a22cb0`；`0x1a2af6c`；`0x1a28a78` |
| 白盒/VM | `ALWhiteDecryptHelper`（`firmDecrypt:func:`/`whiteDecrypt:`，错误串 `Proxima decrypt failed`）+ `PDDAlmighty setupNewFirmWithCompletion:` 加载 `firm.sec`；`Proxima` 类源文件串 `TACMContext.m`，是字节码/VM 解释器（`evalData:`/`getFunctionWithName:`/`registerSymbol:forKey:`） | `0x4add44`/`0x4ad9b8`/`0x4ad8c0`；`0x762540`；`0x10c6e4`/`0x10caa8` |
| 标准 AES | `+[PDDDataCrypt encrypt:business:error:]` 调用 `CCCrypt`（AES-128，key 长度 0x10，PKCS7）+ `CCHmac`；标准 AES S-box/逆 S-box 常量在 `__const` 命中（很可能来自静态链接的 OpenSSL 1.1.1zg，不能当白盒证据） | `0x10bad4`/`0x10bf30`；S-box 常量 RVA `0x27811bb`/`0x26ae1c0` |
| `x_d1` | **主二进制内不存在 `x_d1`/`/video/config` 字面串**（`cstrings`/全区 bytes 均 0 命中）；抓包显示是 `POST /video/config/<随机两段>` 的 body 字段，值为 base64（解码后 118B：ASCII `"020102"` + 带 `-` 的 ASCII 令牌 + 二进制段）。生产者不在主二进制字面串可达范围 → 候选：服务端配置的动态 API / JS(Hera) 层 / Proxima VM | 见 §6.3 实验设计 |
| 4KB cryptid | **未解**：`cryptid=1, cryptoff=0x4000, cryptsize=0x1000`，恰好是 `__text` 最开头 4KB；熵 7.9565，区间内 16 个函数入口不可反汇编；其余 `__text` 可读 | §3 |

## 2. 方法与可复现工件

### 2.1 本轮新增脚本（写入 `projects/pdd/scripts/static_deep_*.py`）

| 脚本 | 作用 |
|---|---|
| `static_deep_lib.py` | LIEF+capstone+numpy 分析库：段/节、LC_FUNCTION_STARTS、`__stubs`/`__objc_stubs`/bindings 符号映射、ObjC classlist/catlist→方法/ivar、ADRP+ADD/LDR 全量 xref 索引、BL 调用图、`__DATA/__DATA_CONST` 指针表、带注解反汇编（字符串/CFString/selector/class/import/方法名/函数名） |
| `static_deep_index.py` | 构建索引落盘（`static_deep/*.json|*.npz`）：sections、stub/bind 映射、ObjC 索引、xref 660,630 对、BL 调用点 3,066,037、DATA 指针 1,287,181 |
| `static_deep_analyze.py` | 批量取证：设备注册/风控签名/白盒加密三组字符串 xref、~150 个关键函数 profile（imports/selectors/strings/classrefs/callers）、加密导入符号→调用点、ObjC selector 调用图、S 盒/256B 表扫描、4KB cryptid 取证；导出反汇编 txt 与 summary txt |
| `static_deep_hook_targets.py` | 输出类+selector→IMP RVA 清单（给动态侧直接使用），落盘 `hook_targets.txt` |
| `static_deep_verify_rvas.py` | 自检：把本报告/交接中引用的 127 个关键 RVA 逐个校验是否为 LC_FUNCTION_STARTS 函数入口且方法名匹配（防止笔误） |

> 统计口径限制（重要）：ObjC 调用点来自 `__objc_stubs`（每个 stub 固定编码一个 selector）与 `__stubs`（导入 C 函数）。代码里若直接 `bl _objc_msgSend` 并在 x1 装载 selref，或经运行期 `performSelector`/IMP 调用，则不计入本报告“调用点”计数 → 表中调用点数量是**下界**，不是全量。

复现：

```powershell
$env:PYTHONIOENCODING='utf-8'
Set-Location E:\PythonCodeObject1\ios_reverser_opus
.\.venv\Scripts\python.exe projects\pdd\scripts\static_deep_index.py
.\.venv\Scripts\python.exe projects\pdd\scripts\static_deep_analyze.py
.\.venv\Scripts\python.exe projects\pdd\scripts\static_deep_hook_targets.py
```

### 2.2 工件清单（`projects/pdd/artifacts/static_deep/`）

| 文件 | 内容 |
|---|---|
| `meta.json`、`cryptid_region.txt` | 二进制元信息（含段/节表、LC_ENCRYPTION_INFO_64）、加密区间取证 |
| `stub_map.json`、`objc_index.json` | 导入符号/selector 桩映射、ObjC 类/方法/ivar 全量 |
| `xrefs.npz`、`calls.npz`、`dataptr.npz` | 代码 xref 索引、BL 调用图、DATA 指针表（numpy） |
| `analysis_results.json`（13.1 MB） | 全部结构化取证结果 |
| `summary_registration.txt` / `summary_risk_signature.txt` / `summary_crypto_whitebox.txt` / `summary_security_classes.txt` | 人可读摘要 |
| `hook_targets.txt` | 类/selector → RVA 清单 |
| `disasm_01…04_reg_*`、`disasm_10…18_*`、`disasm_20…29_*`、`disasm_90_custom_hash_*` | 关键函数带注解反汇编（30 个文件） |

> 说明：所有 RVA 只对 `build 202610181455`（sha256 前缀 `1a7428ea6d3d2141`）有效；换版本必须重跑索引脚本重新定位。

## 3. 4KB cryptid 区间（如实标注：未解）

来自 `LC_ENCRYPTION_INFO_64`（本轮 LIEF 实测）：

| 项 | 值 |
|---|---|
| `cryptid` | **1** |
| `cryptoff` | `0x4000`（16,384） |
| `cryptsize` | `0x1000`（4,096） |
| 区间 VA / RVA | `0x100004000` / `0x4000`，即 **`__text` 节最开头 4KB**（`__text` VA `0x100004000`，size `0x23be524`） |
| 区间 sha256 | `92b8ecf22afe20ea82ab67ab8aa42fb5e53f99bc31d67ee0dcf0221135761760` |
| 区间熵 | **7.9565** bits/byte（接近随机；其余代码区采样约 6.0–6.4） |
| 首 16 字节 | `851662e3c5e96b017d772475ad71062c`（非全 0xFF） |
| 区间内函数入口数 | **16**（LC_FUNCTION_STARTS：`0x100004000, 0x1000040c8, 0x1000041d8, 0x100004244, 0x1000042e8, 0x100004368, 0x100004534, 0x10000456c, 0x100004650, 0x10000486c, 0x100004908, 0x1000049d0, 0x100004a40, 0x100004a84, 0x100004ad0, 0x100004b00`） |

结论（强，实测）：

1. 该 4KB **未解密**，内容不可读；其中登记的 16 个函数入口无法反汇编，**不能**用于建立调用链或提取算法常量；
2. 但仅占 `__text`（37,479,716 B）的 **0.011%**，本报告全部 RVA 均来自可读区；
3. 该区间不代表整包 FairPlay 状态：除它之外主二进制 `__TEXT` 完整可读，字符串/常量/ObjC 元数据/代码均可静态分析；
4. 残留风险：若目标逻辑（如某层白盒）恰好是“只在这 4KB 内”的实现，静态无法覆盖；当前无证据表明如此——`__text` 开头通常是启动/CRT 代码。

## 4. 设备注册链静态谱系

### 4.1 URL 字符串 → xref → 请求构造/发送（实测静态，强）

- 字符串 `api/galen/app_device/record`：`__cstring` VA `0x10282d8ab`（RVA `0x282d8ab`，长度 27）。
- 该串被做成 ObjC 字符串常量（CFString 结构 VA `0x103166a38`，其 cstring 指针位于 `+16`）。
- **代码 xref**（`ADRP+ADD`）只有一处主引用：`0x100769e40`（指令 `add x2, x2, #0xa38`），位于函数 **`0x100769d90`（RVA `0x769d90`，size 0xfc）**；函数内 `0x100769dc0` 处还有对 `user_trace_vo` 的 CFString 引用（同一函数的另一处引用，不是独立函数）。
- `0x100769d90` 关键反汇编（带注解原文见 `disasm_02_reg_post_app_device_record_0x769d90.txt`）：

```
0x100769dc0: add  x9, x9, #0xa58            ; CFSTR 'user_trace_vo'
0x100769dc4: ldr  x20, [x8, #0xac0]         ; CLASS 'PDDAPIService'
0x100769df4: ldr  x0, [x8, #0xac8]          ; CLASS 'PDDAPIDataJsonReformer'
0x100769df8: bl   ...                       ; objc_msgSend SEL 'reformer'
0x100769e40: add  x2, x2, #0xa38            ; CFSTR 'api/galen/app_device/record'
0x100769e50: bl   ...                       ; objc_msgSend SEL 'post:pathParams:bodyParams:reformer:onResponse:'
```

- 发送方法 IMP：**`-[PDDAPIService post:pathParams:bodyParams:reformer:onResponse:]` = RVA `0x5db72c`**（VA `0x1005db72c`）。
- 结论：请求构造/发送点 = `0x769d90`（组 path+body+reformer+onResponse block `0x769e8c`）→ `PDDAPIService.post…`（`0x5db72c`）。reformer 类为 `PDDAPIDataJsonReformer`（`0x100769df4` classref）。

### 4.2 载荷构建函数 `0x769558`（实测静态，强）

`0x7694c8`（`uploadDeviceInfoWithForceUpdate` 的 C 包装，size 0x90）调用 **`0x769558`（RVA `0x769558`，size 0x838）** 构建 `user_trace_vo` 字典，然后调用 `0x769d90` 发送。`0x769558` 内逐字段的生产者（反汇编注解见 `disasm_01_reg_payload_builder_0x769558.txt`）：

| payload 字段 | 构建代码（静态实测） | 生产者/来源 | 强度 |
|---|---|---|---|
| `user_trace_vo` | CFSTR `0x103166a58` | 外层字典键 | 强 |
| `system_version` | `[UIDevice currentDevice] systemVersion` | 系统 API | 强 |
| `device_token` | `objc_msgSend(moduleInstance, 'deviceToken')` | `-[AMUserNotification deviceToken]`（0x420ec）→ NSUserDefaults `__DEVICE_TOKEN__` | 强 |
| `uuid` | `mov x0,x22(=[AMDevice sharedInstance]); 'deviceID'` | `-[AMDevice deviceID]`（0x1b620）→ `+[AMDevice deviceID]`（0x1b630）/`PDDDeviceUtil deviceID`（0x41ff4） | 强 |
| `vender_id` | 同上 `'idfv'` | `-[AMDevice idfv]`（0x20d40）→ `UIDevice.identifierForVendor.UUIDString` | 强 |
| `is_push_enabled` / `push_auth_status` / `notice_center` / `banner` / `lock_screen` | `notificationSettingsInfo:`（0x768d70）、AB 开关、CFSTR '0'/'1' | 系统通知设置 + 本地 AB | 候选/强混合 |
| `voip_token` | `'voipToken'` | `-[AMUserNotification voipToken]`（0x8b8b4）← `__VOIP_TOKEN__` | 强 |
| `device_model` | `[AMDevice model]` | 0xef28 | 强 |
| `is_ct_enabled` | `'authorizationStatus'` 与 `#3` 比较后映射 '1'/'2' | 候选：CoreTelephony/PH/CT 授权状态（接收者类未最终确认） | 候选 |
| `is_loc_enabled` | `[AMLocation sharedInstance] isLocationServiceEnabled` | 0x1e294 | 强 |
| `live_activity_enabled` | `[AMServiceCenter shareInstance] getService:` + `areActivitiesEnabled` | Live Activity 开关 | 强 |
| `platform` | CFSTR 'iOS' 常量 | 静态常量 | 强 |
| `app_version` | `[AMAppInfo appVersion]` | Info.plist `8.28.0` | 强 |
| `user_id` | `[PDDUserUtil userID]` | 0x6a0140 stub | 强 |
| `ext` | 上述字典 | 容器 | 强 |
| `LuaLastUploadDeviceInfo` / `…Time` | `[PDDCache sharedPersistentCache] objectForKey:inModule:`（module `user`） | 上次上报缓存（`PinduoduoPrivate/user.LuaLastUploadDeviceInfo` NSKeyedArchiver） | 强 |
| `device_record_force_interval` | `[PDDAppConfig intForPath:default:module:]`（path `device_record_force_interval`, module `common`） | 远程配置 | 强 |
| `pdd_tracking_sending_return` | `[PDDABTest …]` AB 开关 | AB | 候选 |
| `pdd_id` | `lastDeviceInfo`/`pdd_id` 属性 + `[PDDMeta pddId]`（0x130a8） | 服务端下发 + App Group `curPddId` | 强 |
| `log_time` / `action` | `+[PDDMeta …]`/调用方参数（`mach_absolute_time` → 毫秒） | 本地 | 强 |
| `user_id` | `[PDDUserUtil userID]` | 未登录为空 | 强 |

**动态互证**（`flows_cacheclear.json`，`POST /api/galen/app_device/record` body）：`user_trace_vo.ext` 的 15 个键与本函数反汇编中引用的 CFSTR 完全一致（`uuid/vender_id/device_token/voip_token/device_model/system_version/is_loc_enabled/live_activity_enabled/lock_screen/is_push_enabled/push_auth_status/notice_center/banner/is_ct_enabled/action`），证明静态定位正确（强）。

### 4.3 触发链（静态候选，强/中）

| 入口 | RVA | 说明 |
|---|---|---|
| `+[PDDStartupTaskManager startUserTrace]` | `0x18a28` | 启动任务入口（候选首启触发） |
| `-[PDDUserTraceManager uploadDeviceInfoWithForceUpdate:action:]` | `0x768f34` | **直接触发注册上报**（调用 `safeUpload…`/`0x7694c8`） |
| `-[PDDUserTraceManager safeUploadDeviceInfoWithForceUpdate:action:]` | `0x768ef4` | 包装/防重入 |
| `-[PDDUserTraceManager onDeviceTokenChange]` | `0x768fe4` | APNs token 变化 → 上报（与 §4.2 `setRawDeviceToken:` 发 `AMDeviceTokenNotification` 对应） |
| `-[PDDUserTraceManager onVoipTokenChange]` | `0x769028` | PushKit token 变化 |
| `-[PDDUserTraceManager onPDDIDChange]` | `0x76906c` | pdd_id 变化 → 上报 |
| `-[PDDUserTraceManager notificationSettingsInfo:]` | `0x768d70` | 通知设置变化 |
| `-[PDDUserTraceManager onEnterForeground]` | `0x769180` | 前台事件 |
| `-[PDDUserTraceManager traceFirstOpenAfterDownload:]` | `0x769360` | 首开/下载归因 |
| `+[PDDUserTraceParams getParams]` | `0x21454` | 额外设备参数（IPv6/boot_time/file_time1 等，供 user_trace 族） |

缓存/状态门控（解释“清缓存冷启动才出现该请求”）：`0x769558` 先读 `PDDCache sharedPersistentCache` 的 `LuaLastUploadDeviceInfo`/`…Time` 与上一次上报比较，再读 `device_record_force_interval` 配置；`0x769d90` 的响应 block 会回写缓存并处理 `pdd_tracking_sending_return`。**静态可解释“清缓存 → 强制重报”的部分机制，但具体门控条件需动态验证**（中）。

### 4.4 设备注册字段谱系表（生产者 → 存储 → 消费者）

| 字段 | 来源分类 | 生产者（RVA） | 存储/中间态 | 消费者（RVA） | 证据/强度 |
|---|---|---|---|---|---|
| `uuid`（36 字符设备 UUID） | ② 设备/安装状态 | `-[AMDevice deviceID]`（0x1b620）→ `+[AMDevice deviceID]`（0x1b630） | 未定位到 Keychain；候选：PDD 自有持久化（`__DEVICE_ID__` 键族） | 注册 payload（0x769558）、APM `did` | 实测静态 + 动态同值（APM did = 注册 uuid）→ 强（值一致）；存储位置未知 |
| `vender_id`（IDFV） | ② 设备状态 | `-[AMDevice idfv]`（0x20d40）：`identifierForVendor.UUIDString` | NSUserDefaults `pdd_am_device_idfv_6_91_1`（idfvCache 属性） | 0x769558 | 反汇编实测（调用 identifierForVendor）→ 强 |
| `device_token`（APNs 64hex） | ② 平台下发（APNs） | APNs 回调 → `-[AMUserNotification setRawDeviceToken:]`（0x206def8，`%02x` 拼 hex，发 `AMDeviceTokenNotification`） | NSUserDefaults `__DEVICE_TOKEN__`（`-[AMUserNotification init]` 0x17150 读取） | `-[AMUserNotification deviceToken]`（0x420ec）→ 0x769558 | 静态实测 + 动态同值 → 强 |
| `voip_token` | ② 平台下发（PushKit） | PushKit 回调（静态未定位到 delegate 方法；键已确认） | NSUserDefaults `__VOIP_TOKEN__` | `-[AMUserNotification voipToken]`（0x8b8b4）→ 0x769558 | 键读取实测；写入点候选 → 中 |
| `is_push_enabled`/`push_auth_status`/`notice_center`/`banner`/`lock_screen` | ② 设备状态 | `-[PDDUserTraceManager notificationSettingsInfo:]`（0x768d70）+ 系统 UN 设置 | 内存 | 0x769558 | 反汇编候选 → 中 |
| `is_loc_enabled` | ② 设备状态 | `-[AMLocation isLocationServiceEnabled]`（0x1e294） | 内存 | 0x769558 | 实测静态 → 强 |
| `is_ct_enabled` | ② 设备状态 | `authorizationStatus` + 映射 '1'/'2'（接收者类候选 CTCellularData/PH） | 内存 | 0x769558 | 未完全闭合 → 弱 |
| `device_model`/`system_version` | ② 设备状态 | `-[AMDevice model]`（0xef28）/`UIDevice.systemVersion` | 系统 | 0x769558 | 实测静态 → 强 |
| `pdd_id` | ③ 服务端下发 + ② 本地持久化 | `+[PDDMeta pddId]`（0x130a8）；App Group `curPddId`；服务端 etag/回显 | App Group plist `curPddId` | `etag` 头、`device_id` body、0x769558 | 实测静态 + 动态互证 → 强 |
| `install_token` | ② 安装状态 | `+[AMDevice installToken]`（0x8620，dispatch_once）；App Group `install_token` | App Group plist；query/cookie/body | `AMABExperimentManager didChangeExperimentKey:`（0x395e48）、`PDDAntManager makeAppInfo`（0x23058） | 静态 + 动态携带 → 强（生成细节未展开） |
| `keychain_id` | ② 设备/Keychain 派生 | `-[PDDRiskManagement keychainId]`（0x8c528）：`idfa`+`idfv` → `stringWithFormat:@"%@%@"` → `keychainIdForKey:`；`TMKeychainHelper enGeDRUD:keyPrefix:`（0x1a260fc）/`checkDeviceId:keyPrefix:`（0x1a26108）/`TMKeychainUtils`（0x1a264b0…） | MMKV 缓存 `com.xunmeng.pinduoduo.keychaincache` / 键 `kPDDRiskManagementKeyChainIdCacheKey`（读 `0x8c5fc`，写 `0xb63208`）；Keychain 本体未读 | `dictForPddIdWithInfo:` → meta_info/token | 实测静态（键/流程）→ 中-强；Keychain 明文未验证 |
| `risk_token` | ③ 服务端/运行时下发 | 内置常量 `pdd_builtin_risk_token`（cstr VA `0x1027bd2ea`）被 `-[PDDAnalyseTokenManager init]`（0x44904）读取；运行值 App Group `risk_token` | App Group plist；`/api/rctk/token/public`（cstr VA `0x10282d56f`，引用函数 0x767dd0 附近 rctk token 族） | `anti-token`/rctk 链路 | 静态候选 → 中 |
| `device_record_force_interval` | ③ 远程配置 | `PDDAppConfig intForPath:default:module:` | 配置中心 | 0x769558 门控 | 静态 → 强（字段语义） |
| `rctk*`/`rctk-sign`/`anti-token` | ①/② 每请求生成 | 见 §5 | 内存 | header | 强（入口 RVA）/算法未验证 |

## 5. 风控与签名

### 5.1 `rctk` 查询串（实测静态，强入口）

| 内容 | 位置 |
|---|---|
| 格式串（4 种变体） | `__cstring` VA `0x10278e91c`/`0x10278e96e`/`0x10278e9b1` 等；例：`rctk_plat=%@.ios&rctk_ver=%@&rctk_ts=%@&rctk_nonce=%@&rctk_rpkg=%@`、带 `rctk_post=`/`rctk_token=`/`rctk_ak=`/`rctk_path=` 的扩展版 |
| 生成函数 | `-[PddSignature generateSignatureWithTimestamp:path:access:host:post:get:]` **RVA `0x102f7c`**（组装 `rctk` 头 + 调 raw/sigString）；`-[PddSignature generateSignatureWithTimestamp:version:post:]` **`0x102858`**；`-[PddSignature generateRawSignatureWithBundleId:Version:timestamp:nonce:rpkg:access:path:]` **`0x10328c`**、`…Debug:` **`0x1033a4`**（后者含 CFSTR `'rctk_plat=%@.ios&rctk_ts=%@…'` 与 `'logout'`） |
| 头名常量 | `'rctk'`、`'rctk-sign'`、`'debug_rctk'` CFSTR，均在 `0x102f7c` 内被引用 |
| header 注入（消费侧） | `-[AMMCmtAdaptor headersForURL:data:]` **RVA `0x21157e0`**；`+[PDDSignatureHelper signatureWithPath:access:host:post:get:]` **`0x15e7cf4`**；`-[PDDSignatureGenerator generateSignatureWithTimestamp:path:access:host:post:get:]` **`0x1ab951c`**、`…V2WithTimestamp:version:post:st:dfp:` **`0x1ab9388`**（V2 有 `st`/`dfp` 参数 → 候选：signature token / device fingerprint） |
| 时间戳/nonce | **候选（未验证）**：`0x102f7c` 内引用 `UUID`/`UUIDString`/`stringByReplacingOccurrencesOfString:`，与抓包 `rctk_nonce` 为 32 hex（UUID 去 `-` 形态）一致；需 hook 确认 `rctk_nonce` 即该值 |

### 5.2 `rctk-sign`（实测静态结构，算法强候选）

- 入口：**`-[PddSignature generateSignatureString:post:get:mode:]` RVA `0x103908`**（Debug 版 `0x1037d0`）。
- 反汇编结构（`disasm_12_…txt`）：
  1. 三段 `dataUsingEncoding:` 数据 → `appendData:` 拼接（raw signature + post + get 的规范化串）；
  2. `bytes` → 调用 **`0x1027dc`**（哈希+base64 helper）；
  3. `dataWithBytes:length:` → `base64EncodedDataWithOptions:` → `appendString:` 返回头值。
- **`0x1027dc`** 内部两次调用 **`0x102740`**（init/update/final 形态：`0x100103fcc` init → `0x100104260` update → `0x100104518` final），第二次传入输出长度 **`0x20`（32B）**；`0x102740` init 中写入块长 **`0x200`（512 bit）**。
- 推论（**候选，未逐字节验证**）：`rctk-sign = base64(SHA-256(规范化串))`。支持证据：32B 输出 + 512-bit 块长 + 抓包值恒为 44 字符 base64（32B）。反证/注意：二进制内 MD5/SHA-256 IV 常量均存在（各 3 处），不能仅凭常量排除 MD5；`0x102740` 是**二进制内自实现哈希**，没有调用 CommonCrypto（其 imports 仅 stack_chk）。
- 验证实验（给动态侧）：
  1. Hook `0x1027dc`（x0/x1/x2/x3 入参 + 返回 buffer），记录哈希**输入原始字节**与 32B 输出；
  2. 离线分别用 MD5/SHA-256/自定义实现对输入求值，与 hook 输出逐字节对拍；
  3. 用 `0x102f7c` 的返回 NSDictionary（含 `rctk`/`rctk-sign`）与抓包值对齐，确认 raw 串确由 `generateRawSignatureWithBundleId…`（`0x10328c`/`0x1033a4`）产生。

### 5.3 `anti-token`（`1ac` 前缀）（实测静态入口 + 候选结构）

| 环节 | RVA/证据 |
|---|---|
| 头名常量 `anti-token` | cstr VA `0x1027d96a1` |
| 消费/写入 header | `-[AMHTTPRequest rewrite_httpRequest]` **0x73e64**、`-[AMTitanRequest rewrite_titanRequest]` **0x75e8c**、`-[AMUploadNetSessionManager setGlobalRequestHeaderInfoWithNetConfig:url:takeAntiToken:]` **0x37b0bc** |
| token 生成主体 | `-[TMAntiToken getAnitTokenWithData:]` **0x1a21d7c**（拼 head + 其他数据）；`-[TMAntiToken getHeadMarkData]` **0x1a21fe0**（构造 3 段原始数据，长度 3/2/123，然后 `appendData:`）；`-[TMAntiToken encodeTokenWithDictionary:]` **0x1a21468**、`genTokenWithDictionary:cost:` **0x1a2186c**（`arc4random_buf` 随机、`__TM_SECURITY_DEVICE__` 模板、`random_number/uuid/idfv/idfa/kernel_version/user_phone_name/operate_time/server_time`、`TMKeychainHelper enGeDRUD:keyPrefix:`/`checkDeviceId:keyPrefix:`、`checkKernelVersion:`） |
| token 取值/时长策略 | `-[PDDRiskTokenManager getRiskToken]` **0xb63814**、`riskTokenForUrl:force:` **0xb63a90**、`longRiskTokenWithUrl:antiIndex:` **0xb64dbc**（→ `genTokenWithDictionary:cost:`）、`shortRiskTokenWithUrl:antiIndex:` **0xb65684**（→ `TMRiskManagement shortDataWithParams:cost:`）、`lessRiskTokenForUrl:` **0xb642a4**（→ `encodeTokenWithDictionary:`） |
| `__TM_SECURITY_DEVICE__` 模板 | `-[TMRiskManagement shortDataWithParams:cost:]` **0x1a2972c**：CFSTR `pdd_id`、`server_time`、`random_number`、`device_id`、`__TM_SECURITY_DEVICE__`、`encode_pdd_id`、`encode_server_time`、`encode_random_number`、`encode_device_id1`、`encode_device_id2`、`encode_end`；`parametersWithParams:` **0x1a29328** 同族；`parameterForIDs:deviceId:` **0x1a29a10**、`new_parameterForIDs:deviceId:` **0x1a29a24** |
| `1ac` 前缀 | **候选未验证**：`getHeadMarkData` 首段长度为 **3**，与抓包 `anti-token` 前 3 字符恒为 `1ac` 一致；静态未直接解析出该 3 字节常量（构造用 `dataWithBytes:length:` + 常量 thunk，见 `disasm_16_…txt`）。验证：hook `0x1a21fe0` 返回 NSData，打印前 16 字节即可定论。 |

**证据分级**：入口/模板/参数键名 = 实测静态（强）；`anti-token = ASCII('1ac') + base64(二进制体)` = 候选（中，与抓包形态一致）；二进制体编码算法 = 未验证。

### 5.4 TM / PddSecSDK 静态入口（实测静态，强）

类清单来自 `__objc_classlist`（全部在本轮可读区；抽查 TM 关键字符串 `__TM_SECURITY_DEVICE__`/`TMAntiToken`/`TMPddId` 在 `pddOpus.framework` 内 0 命中，故 TM SDK 静态链接在主二进制）。

| 类 | 关键方法 → RVA |
|---|---|
| `TMAntiToken` | `encodeTokenWithDictionary:` 0x1a21468；`genTokenWithDictionary:cost:` 0x1a2186c；`getAnitTokenWithData:` 0x1a21d7c；`appendStringData:` 0x1a21e08；`appendDoubleData:` 0x1a21e74；`appendLongData:` 0x1a21eec；`appendIntData:` 0x1a21f64；`getHeadMarkData` 0x1a21fe0；`getKeyMapValue` 0x1a22098；`checkKernelVersion:` 0x1a225e0 |
| `TMRiskManagement` | `needAllIDs:` 0x1a29298；`parametersWithParams:` 0x1a29328；`shortDataWithParams:` 0x1a2959c；`shortDataWithParams:cost:` 0x1a2972c；`parameterForIDs:deviceId:` 0x1a29a10；`setDicForKey:idval:deviceID:result:manufactureQueue:consumeQueue:` 0x1a29b8c；`valueForID:deviceId:` 0x1a29e74；`keyForID:` 0x1a2a7c0；`allIDs` 0x1a2aef4；`encryptDictionary:` 0x1a2af6c；`gzippedDataWithData:` 0x1a2b03c；`isGzippedData:` 0x1a2b138；`shareInstance` 0x1a2b8b0 |
| `TMPddId` | `signInfo` 0x1a27a9c；`getJailBreakStatus` 0x1a27ae8；`rawPddIdInfoWithParam:` 0x1a27b28；`dictForPddIdWithKeychainId:uid:pddId:deviceId:` 0x1a2886c；`dictForPddIdWithParam:` 0x1a28984；`pdd_encrypt:` 0x1a28a78；`setUserDefaults:` 0x1a28afc；`getUserDefaults` 0x1a28b44 |
| `TMSecurityGuardSDK` | `configWithPddIdGrayList:riskManGrayList:asyncReportGrayList:` 0x1a2c38c |
| `TMSignature` | `md5WithInput:` 0x1a2c448；`base64EncodeWithInput:` 0x1a2c4ec |
| `TMKeychainHelper` | `enGeDRUD:keyPrefix:` 0x1a260fc；`checkDeviceId:keyPrefix:` 0x1a26108 |
| `TMKeychainUtils` | `getPasswordForUsername:andServiceName:error:` 0x1a264b0；`storeUsername:andPassword:forServiceName:updateExisting:callBack:` 0x1a266c0；`deleteItemForUsername:andServiceName:callBack:` 0x1a26728 |
| `TMDeviceInfo` / `TMDevice` | `idfv` 0x1a24648；`idfa` 0x1a2469c；`pdd_idfa` 0x1a24704；`aimi_modelIdentifier` 0x1a234dc 等（机型/系统信息） |
| `TMAsyncReport` | `asyncDataWithParams:turnOn:` 0x1a22cb0；`shareInstance` 0x1a22df8 |
| `TMRockInfo`（环境检测） | `forkCheck` 0x1a2bb40；`fstabCheck` 0x1a2bb48；**`fridaCheck` 0x1a2bb78**；`injectCheck` 0x1a2bcf4；`getTextMD5` 0x1a2bd1c；`machOCheck` 0x1a2be64（→ 动态注入设计需注意的检测面） |
| `TMRockManager` | `getRockInfo` 0x1a2bee8；`getTextMD5` 0x1a2c1cc |
| `TMGrayService` | `containsAsyncReportGrayID:` 0x1a24bf4 等（TD 灰名单分流） |
| `TMOutputFormatter` | `dateTo13MillsecondTimeStamp:` 0x1a279ac；`dateToDashSplitStyle:` 0x1a279f0 |
| `PDDRiskManagement` | `updateConfig:` 0xb61910；`riskInfoForUrl:config:` 0xb61980；`encryptedRiskInfoForUrl:config:` 0xb61a74；`keychainId` 0x8c528；`readKeychainIdCache` 0x8c5fc；`writeKeychainIdCache:` 0xb63208；`dictForPddIdWithInfo:` 0xb61c2c；`setupOldSDK` 0xb6269c；`setupNewSDK` 0xb62714；`runFirmIfCan` 0xb62764；`fetchLatest` 0xb62984；`runNewSecSDKWithPGL:atGL:arGL:` 0xb62dd8；`runBehaviorData` 0xb62f7c；`innerFirmInfo` 0xb62c54；`innerProxima` 0xb633c4；`requestLI` 0x8bc28；`requestWI` 0x9eac4 |
| `PDDAnalyseTokenManager` | `init` 0x44904（读取内置 `pdd_builtin_risk_token`） |
| `PDDApiHitRiskManager` | `shouldTakeOverHitRiskApi:response:` 0x15dbcf8 等（API 命中风控接管） |

- `TMNGPDFP`（PDFP = 设备指纹）不是 classlist 中的静态类：`-[PDDRiskManagement dictForPddIdWithInfo:]`（0xb61c2c）用 **`objc_getClass("TMNGPDFP")`** 动态取类并调 `PDFPWithParams:`/`PDFPWithParams:extra:`（反汇编实测，强）。说明该类由运行时注册（未在 classlist；候选：另一个动态模块/Swift 或运行期注册），PDFP 结果进入 `TMPddId` 加密链。
- `risk_token`：内置常量 `pdd_builtin_risk_token`（cstr VA `0x1027bd2ea`）在 `-[PDDAnalyseTokenManager init]`（0x44904）与函数 `0x2fe4a4` 被引用；运行值在 App Group `risk_token`，另有 `/api/rctk/token/public`（cstr VA `0x10282d56f`，引用函数 0x767dd0 附近）与 `risk_token` cstr（`0x10282d5da`，引用函数 0x767db8）/`com.xunmeng.risk_token`（`0x10286a9bf`，引用 0x7467c）。生成/刷新链 = 候选（中）。

## 6. 白盒 / 加密

### 6.1 `/project/meta_info` 加密体（实测静态主链，强入口；算法未验证）

- path CFSTR `project/meta_info`（cstr VA `0x102868b76`，CFString `0x1031a89b8`）→ xref `0x100b4de94`，位于 **`-[PDDMeta loadMetaInfoWithURL:privateParammeter:deviceToken:startTime:callback:]` RVA `0xb4db14`**。
- 同函数内实测的参数构造（注释见 `disasm_20_…txt`）：
  - `version1='2'`、`aid=[PDDMeta appleUserRecordID]`、`aid_empty_type`、`scene`、`dcheck`、`ip=[SSNetworkInfo currentIPAddress]`、
  - `[PDDRiskManagement dictForPddIdWithInfo:]`（0xb61c2c）结果合并进 params；
  - `collect_begin_time`/`collect_end_time`/`aid_collect_duration`（`_CFAbsoluteTimeGetCurrent` + `mach_absolute_time`）、`platform='iOS'`、`wxInstallFlag`（`[WXApi isWXAppInstalled]`）、`data2`；
  - `[PDDRiskManagement sharedInstance] innerFirmInfo`（0xb62c54）结果加入；
  - 最后 `PDDBaseService`（`0xb4de14` classref）→ 本地 trampoline `0x10230ed38`（`mov x3,#0; mov x4,x20; b __objc_stubs 0x10254d3c0`）→ **`-[PDDBaseService post:parameters:formBody:onJsonResponse:]` IMP RVA `0x5dda08`** 发 `project/meta_info`，onResponse block `0x100b4f79c`。
- `data`/`key` 字段来源（实测静态 + 结构推断，强）：
  - `dictForPddIdWithInfo:`（0xb61c2c）依次：`keychainId`→`keychain_id`、`[PDDDeviceUtil deviceID]`→`device_id`、`[AMUser sharedInstance].userID`→`uid`、`[PDDMeta pddId]`→`pddid`、`oldPddId`→`o_pddid`、`getInputMethodList`→`p65`、`scene`/`extraListForScene:`；然后 **`objc_getClass("TMNGPDFP")` → `PDFPWithParams:extra:`/`PDFPWithParams:`**（设备指纹）；最后 **`+[TMPddId dictForPddIdWithParam:]`（0x1a28984）**。
  - `+[TMPddId dictForPddIdWithParam:]`：`+[TMPddId rawPddIdInfoWithParam:]`（0x1a27b28，返回 JSON 串）→ `UTF8String` → 调 **`0x1a208a8`（RVA `0x1a208a8`，size 0x9e0）** → `NSData` → `NSJSONSerialization JSONObjectWithData:` 解析回字典。
  - **`0x1a208a8` 是“安全上报 JSON 构造器”**：内含格式串 **`{"key":"%s","data":"%s"}`**，使用 `srand`/`rand`/`malloc`/`sprintf`/`memcpy` 与一组本地辅助函数（0x1a1fc54…0x1a20274 文本/编码簇）。即 `key`/`data` 就是该函数产生的一对值；`key` 在抓包中为 172 字符 base64（=128B，RSA-1024 密文形态）或 88B（另一处），**具体编码/加密算法未还原**（未验证）。
- 结论：meta_info 的 `data`/`key` = `TMPddId` 加密 JSON 构造器 `0x1a208a8` 产物；与 `TMNGPDFP` 设备指纹、`TMPddId`、`PDDRiskManagement` 强耦合。**算法未验证**，但动态 hook 点非常明确（见 §8）。

### 6.2 `/api/phantom/gbdbpdv/extra` 的 `encryptInfo{key,data}`（实测静态主链，强入口）

- 字符串：`/api/phantom/gbdbpdv/extra`（cstr VA `0x102868d2e`）、`encryptInfo`（cstr VA `0x102868d49`）→ 同函数 xref：**`-[PDDMeta reportExtraInfo:config:] RVA `0xb4e868`**。
- 反汇编实测链（`disasm_21_…txt`）：
  1. `[TMAsyncReport shareInstance] asyncDataWithParams:turnOn:` **RVA `0x1a22cb0`**（内部：`TMGrayService containsAsyncReportGrayID:` 灰名单、`TMInformation`、然后 `[TMRiskManagement shareInstance] encryptDictionary:`）；
  2. **`-[TMRiskManagement encryptDictionary:]` RVA `0x1a2af6c`**：`NSJSONSerialization dataWithJSONObject:` → `gzippedDataWithData:` → **`+[TMPddId pdd_encrypt:]` RVA `0x1a28a78`**；
  3. `+[TMPddId pdd_encrypt:]` → 调 `0x1a208a8`（同一安全 JSON 构造器，返回 `{"key","data"}` 的 NSData）→ `dataWithBytes:length:` 包装；
  4. 回到 `reportExtraInfo:config:`：取 CFSTR `racer`（配置拆分）、组装 `{'encryptInfo': <上述字符串>}` → `PDDAPIService post:pathParams:bodyParams:reformer:onResponse:`（0x5db72c）发 `/api/phantom/gbdbpdv/extra`。
- 与抓包一致（动态互证，强）：body `{"encryptInfo":"{\"key\":\"<172ch b64>\",\"data\":\"<~22KB b64>\"}"}` — 内层 JSON 键与格式串 `{"key":"%s","data":"%s"}` 完全一致。**“22KB data” 的明文/密钥/算法仍未还原**。
- 另一入口：`+[PDDRiskManagement dictForPddIdWithInfo:]`（0xb6368c 类方法版）与 `-[PDDMeta reportGPSWithParams:config:]`（0xb4e744）/`reportExtraFPIfNeeded`（0xb4e7d0）/`PDDMetaHybrid reportExtra:callback:`（0xb50694）也会进 `reportExtraInfo:config:`（selector 调用图实测）。

### 6.3 `x_d1`（未解；本轮只能给出容器格式与实验设计）

- **静态事实（强）**：主二进制内 `x_d1`、`x-d1`、`/video/config`、`video/config`、`scres` 等字面串全部 **0 命中**（cstrings 与全文件 bytes 均无）；`x-p1`、`x-d-t`、`x-p-t` 同样无字面串（仅 `x-pdd-info` 存在，指向 Hera/URLRequest 改写拦截器族）。因此 **该请求的构造不在本二进制字面串可达范围内**（候选：服务端配置的动态 API 参数名、Hera/JS 层生成、或运行期拼装）。
- **动态材料解码（本轮新分析，实测）**：`flows_final.json`/`flows_full1.json` 中 `POST api.pinduoduo.com/video/config/<两段随机字母>`，body `{"code":0,"x_d1":"<160 字符 base64>"}`，响应 `{"scres":"[]","sr":"<uuid>"}`；同请求还带非标准头 `x-d-t`、`x-p-t`、`x-p1`、`x-pdd-info`。把 `x_d1` base64 解码：
  - 共 **118 字节**；前 6 字节为 ASCII **`020102`**（版本/类型标记）；
  - 其后的 ASCII 段形如 `H73WdT8T-mpZb-HGWg-5c63-5IQqrKOVo4wA`（含 `-`，base64url/UUID 混合风格），两个样本位置/长度一致；
  - 剩余 ~72 字节为二进制高熵段（候选密文）。
  - 结构候选：`base64("020102" + <ascii token> + <cipher>)`；`020102` 更像是版本前缀而不是算法常量（全文件 0 命中 `020102` 字面串，说明是运行时拼的或 base64 双层的巧合，需动态确认）。
- 实验设计（给动态侧，优先级 P1）：
  1. 在主二进制 OpenSSL 记录层写点（RVA `0x2662c8`）已可拿明文 body（本轮材料即由此而来）；
  2. 追该请求对象：hook `PDDAPIService post:pathParams:bodyParams:reformer:onResponse:`（0x5db72c）打印 path/body；若命中，说明主二进制构造 → 再回溯 `bodyParams` block；
  3. 若未命中（说明由 JS/Hera 层构造）：hook `ALJSAPICore`/`ALJSEngine`（Almighty 容器 JS 引擎）或 `Proxima evalData:`（0x10c6e4），观察动态脚本里 `x_d1` 的生成；
  4. 拿到原始输入后，对 `x_d1` 解码容器做单变量实验（固定输入看 `020102`/ascii token 是否稳定，判断 ①本地生成 vs ③服务端下发）。
- 明确标注：**x_d1 算法 = 未解**；本节只提供容器格式与下一步实验，不声称已还原。

### 6.4 白盒 / Proxima VM / firm.sec（实测静态，强线索；算法未解）

| 组件 | 静态证据 |
|---|---|
| `ALWhiteDecryptHelper`（AlmightyC） | `+[ALWhiteDecryptHelper whiteDecrypt:]` **0x4add44**（内部 `firmFunction` + `-[ALWhiteDecryptHelper firmDecrypt:func:]` **0x4ad9b8**；错误串 `'Proxima decrypt failed'`、`'Proxima decrypt get func failed'`、`'White/Firm decrypt failed'`；源文件串 `ALWhiteDecryptHelper.mm`、`AlmightyC`）；`setupFirmWithCompletion:` **0x4ad8c0** → `setupNewFirmWithCompletion:` |
| 静态调用点 | `whiteDecrypt:` 只有 2 处 BL（均在 `0x4a8f98`，源串 `ALPluginPackageII.m` / `-[ALPluginPackageII unzipFiles:withOption:]_block_invoke`），用于解密 AlmightyContainer 插件包内的 **`model.bin`/`config.json`/`filter.js`/`service.js`/`JSAPIList.js`**（CFSTR 实测）→ 白盒首先服务于 Almighty JS 容器资产解密 |
| 加载/初始化 | `-[PDDAlmighty setupNewFirmWithCompletion:]` **0x762540**：`[ALContainerManager manager]` + `getModuleWithModuleName:` + `loadWithCompletion:`；`-[PDDAlmighty init]` 0xbe4d8、`startAlmightyContainer` 0xbe644、`start` 0xbe6c4；`PDDAlmighty` 还实现 `apiService:willStartAPIRequest:`（0x762188）/`apiService:didReceiveResponse:error:forRequest:`（0x762214）/`willSend:value:realtime:formatType:localExt:`（0x762108）→ Almighty 参与 API 数据链 |
| `Proxima`/`PRX*`（TACMContext） | `-[Proxima evalData:]` **0x10c6e4**（源串 **`TACMContext.m`**、`'Target data is not valid data'`、`'[%@] start parse data'`/`'finish parse data'`、`firmCrashStackGrayscaleEnabled`）；`getFunctionWithName:` 0x10caa8；`contextWithIdentifier:` 0x10c42c；`registerSymbol:forKey:` 0x10cc08；`addMethodIMP:forSelector:toClass:typeEncoding:shouldReplace:` 0x10d884；同类 `PRXMd/PRXWw/PRXMr`。→ **Proxima 是字节码/VM 解释器（可动态注册符号与 IMP）**，`evalData:` 解析“firm data”"
| firm 数据源 | `prebundle/com.xunmeng.pinduoduo.firm.sec/data`（282,582 B gzip → 817,476 B 二进制，见 `docs/static_recon.md`）；`'firm.sec'` 字面串 xref：`-[PDDEnvironmentService buildinPrebundleComponentMap]`（0x76dec）、`-[PDDRiskManagement runFirmIfCan]`（0xb62764）、`fetchConfig`（0xb62abc）、`innerFirmInfo`（0xb62c54）；`PDDRiskManagement` 还有 `innerProxima`（0xb633c4）属性 |
| 结论 | 白盒/混淆的**主体很可能不在主二进制原生代码里**，而在 `firm.sec` 加载的 Proxima/TACM 字节码 + 其解密函数中；主二进制只留“加载/解密/执行”框架。这与 `docs/static_recon.md` 的“Proxima/TACMContext VM/CFI 保护候选”一致。**本轮未解出白盒算法**；主二进制内可给的是：入口 RVA、数据源、静态调用点。 |

**`PDDDataCrypt`（标准 AES，非白盒）**（实测静态，强）：
- `+[PDDDataCrypt encrypt:error:]` 0x10baac（转发 `encrypt:business:error:`）、`+[PDDDataCrypt encrypt:business:error:]` **0x10bad4**、`decrypt:business:error:` **0x10bf30**。
- `encrypt:business:error:` 实测调用序列：自定义帧（写版本字节 `1`、`arc4random_buf` 8B 随机、调 `0x10010a294`（内部 `CCHmac`））→ `CCCrypt(op=0, alg=0(kCCAlgorithmAES128), options=1(PKCS7), keyLen=0x10(16), iv=0)`（`stub:_CCCrypt` 实测调用点 0x10bbc0）；`decrypt:business:error:` 同时有 `CCCrypt`/`CCHmac` 调用点。→ 这是**标准 CommonCrypto AES-128(+HMAC) 业务加密**，不是 meta_info/phantom 的白盒体；使用位置：`-[AMTitanClientIpInfo init]`/`updateClientIpInfo:`（0x1f9f7d4/0x1f9fb4c）、`-[MMKV setEncryptedObject:forKey:error:]`（0x3b5250）等。

### 6.5 加密调用点/常量扫描（实测静态）

**加密导入符号 → 调用函数**（全量见 `summary_crypto_whitebox.txt`；节选）：

| 符号 | 主要调用函数（RVA） |
|---|---|
| `_CCCrypt` | `PDDDataCrypt encrypt/decrypt:business:error:`（0x10bad4/0x10bf30）、0x1074a8、0x2d494c、`-[AMFaceDetectUtil encryptAES:key:filePath:]`（0x35416c） |
| `_CCHmac` | 0x10a294（PDDDataCrypt 内部 HMAC 辅助）、0x10bad4/0x10bf30、`+[QQApiSignatureTool hmacSha1WithContentString:hmacKey:]`（0x2e13e4） |
| `_CCCryptorCreate*` | `-[AMMComponentsKeyHandle removeKey:filePath:toPath:]`（0x20a4ab0）、`+[AMWebImageHelper decryptImageDataIfNeeded:url:error:]`（0x456284）、0x1f82340 |
| `_CC_MD5` | `am_MD5`/`amm_MD5`/`pdd_MD5` 等工具方法（0x8954/0xb22c/0xc754/0x1d02c/0x2cb08） |
| `_CC_SHA256` | 0xa4b08、0x103c8c、`+[WeChatApiUtil sha256:]`（0x13e78c）、0x43c2c0 等 |
| `_SecItemAdd/CopyMatching/Delete` | `+[Keychain saveValue:forKey:]`（0x2fd9c）/`getValueForKey:class:`（0x2ff18）、`+[AMMobileKeychainQuery save:]`（0x3c1ae4）、`+[SFHFKeychainUtils …]`（0x37feb0/0x37fbec）、`+[TMKeychainUtils …]`（0x1a264b0 起） |
| `_SecRandomCopyBytes` | 未在绑定中命中（随机数来源多为 `arc4random_buf`：TMAntiToken 0x1a21468/0x1a2186c、PDDDataCrypt 0x10bad4） |

**AES 常量表**（实测静态，但归属需谨慎）：
- 标准 AES S-box 字节序列命中：`__const` VA RVA **`0x27811bb`**；
- AES 逆 S-box 命中：RVA **`0x26ae1c0`**（256 项全置换，熵 8.0）、`0x26b22ec`、`0x27811f3`；
- AES T-table（Te0 `c66363a5…`）**未命中** → 更像 1.1.1 版本的 AES 小表实现；主二进制又静态链接 **OpenSSL 1.1.1zg**（`docs/DYNAMIC_HOOKS.md` 实测字符串）。**因此这些 S-box 极可能是 OpenSSL AES 的表，不能作为白盒证据**（这是重要的反误判点）。
- 256 字节高唯一值表候选（非标准 S 盒，供后续白盒排查）：RVA `0x27880c0`（unique 255, H=7.992, first16 `54a84d9a2952a455…`）、`0x26bb6c0`（unique 217, H=7.695, first16 `bc0c25e2288b493c…`）。**未验证**是否参与白盒。
- 结论：**主二进制内的“S 盒/常量”证据不足以定位白盒算法**；真正白盒在 Proxima/firm 数据侧（§6.4）。

## 7. 未解项与下一步（诚实清单）

1. **4KB cryptid 区间未解**（§3）：`__text` 最开头 4KB 密文；不影响其余分析，但若目标逻辑恰在其中则静态无解。验证：运行期 dump 该区间与文件字节比对（动态侧最窄操作）。
2. **`rctk-sign` 未逐字节验证**：静态给出 SHA-256(块 0x200, 输出 0x20) 强候选；需 hook `0x1027dc` 输入/输出与 MD5/SHA-256 离线对拍（§5.2）。
3. **`rctk` raw 串精确组成未闭合**：`0x102f7c` 调 `generateRawSignature…`（0x10328c/0x1033a4）+ `generateSignatureString…`（0x103908）；raw 串字段顺序（bundleId/version/ts/nonce/rpkg/access/path/post/get 的拼接细节）需 hook 0x103908 入参确认。
4. **`anti-token` 编码算法未解**：已定位 `getHeadMarkData`（0x1a21fe0）与 head 3 字节候选 `1ac`、随机源 `arc4random_buf`、`__TM_SECURITY_DEVICE__`/`encode_*` 模板；但正文编码（是否再加白盒/VM）未验证。
5. **`meta_info`/`phantom` 加密算法未解**：主链路闭合到 `0x1a208a8`（安全 JSON 构造器）与 `TMPddId.pdd_encrypt:`，但 `key`/`data` 的生成算法（RSA/AES/白盒 VM）未定位；`key` 形态 128B 提示 RSA-1024 密文（未验证）。
6. **`x_d1` 未解**（§6.3）：主二进制无字面串；容器格式已给（118B：`020102`+ascii token+二进制），生产者候选为服务端配置动态 API / Hera-JS / Proxima VM。
7. **白盒主体在 `firm.sec`/Proxima 字节码**（§6.4）：主二进制只能给加载/解密/执行框架；`firm.sec/data`（817KB 二进制）未分析；`ALWhiteDecryptHelper` 的 delegate `setupNewFirmWithCompletion:` 具体类（可能非 ObjC 或运行期注册）未定位。
8. **`uuid`/`risk_token` 存储介质未确认**：`uuid` 未见 Keychain 调用链，候选 PDD 自有持久化；`risk_token` 内置常量 `pdd_builtin_risk_token` 与 App Group 运行值关系未闭合。
9. **`TMNGPDFP` 来源**：`objc_getClass` 动态取类，classlist 无此类 → 候选由动态模块/Proxima 注册（未验证）。
10. **`is_ct_enabled` 接收者类未确认**（CoreTelephony/PH 候选）。

## 8. 可直接使用的 Hook 建议（给动态侧，按优先级）

> 所有地址 = `pinduoduo` module base + RVA；仅对 build `202610181455` 有效。
> 本机魔改 Frida 无 ObjC bridge：用纯原生 Interceptor 或已知 selector 的 runtime C API；`objc_msgSend` 桩地址不可靠，建议先 hook IMP（下表 RVA）。

### P0：拿明文/中间态（最高价值）

| 目标 | 类型 | RVA / selector | 说明 |
|---|---|---|---|
| 注册上报**发送点** | IMP | `0x5db72c` `-[PDDAPIService post:pathParams:bodyParams:reformer:onResponse:]` | 以 x2 起的参数含 path/pathParams/bodyParams/reformer/onResponse（具体寄存器以 rx 实测为准）；直接打印 path 与 body 明文（比 TLS 层更靠近业务；此方法全局通用，需按 path 过滤 `app_device/record`/`gbdbpdv`…） |
| 注册**载荷构建** | C 函数 | `0x769558` | 返回 NSDictionary（user_trace_vo）；在函数返回处（`ret` 前）读 x0 转 NSDictionary description；或直接 hook `0x769d90`（0xfc 小函数） |
| 注册请求组装 | C 函数 | `0x769d90` | 入口 x0=payload dict；内部引用 `user_trace_vo`/`api/galen/app_device/record` |
| `rctk-sign` 哈希 | C 函数 | `0x1027dc`（内层 `0x102740`） | 抓 32B 输出 + 输入字节，离线判定 MD5/SHA-256/自定义 |
| `rctk` 头组装 | IMP | `0x102f7c` `-[PddSignature generateSignatureWithTimestamp:path:access:host:post:get:]` | 返回 NSDictionary（rctk/rctk-sign/debug_rctk）；打印即可与抓包逐字节对拍 |
| `anti-token` 头组装 | IMP | `0x1a21d7c` `-[TMAntiToken getAnitTokenWithData:]`；`0x1a21fe0` `getHeadMarkData` | 前者返回最终 token NSData；后者打印前 16 字节即可确认 `1ac` 前缀 |
| `anti-token` header 写入 | IMP | `0x73e64` `-[AMHTTPRequest rewrite_httpRequest]`；`0x21157e0` `-[AMMCmtAdaptor headersForURL:data:]` | 抓最终请求头 dict（rctk/rctk-sign/anti-token 全量），最接近抓包形态 |
| `device_token` 写入 | IMP | `0x206def8` `-[AMUserNotification setRawDeviceToken:]` | 入参 APNs NSData；确认 hex 化与 `__DEVICE_TOKEN__` 落盘 |
| `meta_info` 发送点 | IMP | `0x5dda08` `-[PDDBaseService post:parameters:formBody:onJsonResponse:]` | 入参含 parameters/formBody（meta_info 明文参数在此，加密 `key/data` 已在内）；按 path `project/meta_info` 过滤 |
| `meta_info` 参数构造 | IMP | `0xb4db14` `-[PDDMeta loadMetaInfoWithURL:…]` | 构造 params dict（含 key/data 前的原材料：aid/dcheck/ip/pdd_id/innerFirmInfo） |
| `phantom encryptInfo` 源 | IMP | `0xb4e868` `-[PDDMeta reportExtraInfo:config:]` | body dict 原文（encryptInfo 字符串） |
| `TMPddId` 安全 JSON 构造器 | C 函数 | `0x1a208a8` | 入参=明文 JSON 串；返回 buffer 即 `{"key","data"}`；**白盒/加密的核心观察点** |
| `TMPddId pdd_encrypt` | IMP | `0x1a28a78` | 入参 NSData；返回加密 NSData |
| `TMRiskManagement encryptDictionary` | IMP | `0x1a2af6c` | 入参 dict；返回 encryptInfo 字符串（JSON→gzip→encrypt 链中间态） |
| `TMAntiToken` 模板数据 | IMP | `0x1a2972c` `-[TMRiskManagement shortDataWithParams:cost:]` | `__TM_SECURITY_DEVICE__`/encode_* 模板的实际拼装输入输出 |

### P1：白盒/VM 与供应链

| 目标 | RVA / selector | 说明 |
|---|---|---|
| `ALWhiteDecryptHelper whiteDecrypt:` | `0x4add44` | 入参待解密 NSData，返回明文；与 `model.bin`/`filter.js` 等资产对应 |
| `ALWhiteDecryptHelper firmDecrypt:func:` | `0x4ad9b8` | 实际白盒解密函数（func 参数=运行时函数指针，可 dump 该指针目标） |
| `PDDAlmighty setupNewFirmWithCompletion:` | `0x762540` | firm 模块加载完成回调；抓 `firmFunction` 指针 |
| `Proxima evalData:` | `0x10c6e4` | 字节码入口；dump 输入 data（firm 字节码）与符号表（`registerSymbol:forKey:` 0x10cc08） |
| `PDDRiskManagement innerFirmInfo` / `runFirmIfCan` | `0xb62c54` / `0xb62764` | firm 信息与加载判定 |
| `PDDRiskManagement keychainId` | `0x8c528` | keychain_id 真实生成与 cache 读写（`readKeychainIdCache` 0x8c5fc） |
| `TMRockInfo fridaCheck` | `0x1a2bb78` | 检测面（动态注入前评估；输出为检测结果） |

### P2：注册触发/属性观察（解释门控）

| 目标 | RVA | 说明 |
|---|---|---|
| `-[PDDUserTraceManager uploadDeviceInfoWithForceUpdate:action:]` | `0x768f34` | 触发点；抓 forceUpdate/action 入参 |
| `onDeviceTokenChange` / `onVoipTokenChange` / `onPDDIDChange` | `0x768fe4` / `0x769028` / `0x76906c` | 事件驱动触发 |
| `+[PDDStartupTaskManager startUserTrace]` | `0x18a28` | 启动触发 |
| `-[AMDevice deviceID]` / `idfv` | `0x1b620` / `0x20d40` | 身份值来源（也可直接读返回值） |
| `-[AMDevice idfv]` 内 `UIDevice.identifierForVendor.UUIDString` | 通过 selector hook | 验证 IDFV 直采 |
| `+[PDDMeta pddId]` | `0x130a8` | pdd_id 取值 |
| `+[AMUserNotification init]` | `0x17150` | `__DEVICE_TOKEN__`/`__VOIP_TOKEN__` 读取时机 |

### P3：`x_d1` 专项实验

1. 先 hook P0 的 `PDDAPIService post:…`（0x5db72c），看 `/video/config/…` 是否经过主二进制（预期：可能不经过 → 证明由上层/JS 构造）；
2. 若不经过，hook `Proxima evalData:`（0x10c6e4）与 `ALJSEngine`/`ALJSAPICore`（Almighty 容器 JS 引擎族），在动态脚本执行后抓 `x_d1` 输入；
3. 拿到 `x_d1` 原始输入/中间 buffer 后，用 §6.3 的 118B 容器结构（`020102`+ascii token+二进制）做单变量实验：固定 device/session 看 ascii token 是否为本机生成（① vs ③）。

## 9. 与既有结论的差异/修正（不盲信旧结论）

| 既有说法（旧文档/记忆） | 本轮实测 | 处理 |
|---|---|---|
| `docs/REGISTRATION_CHAIN.md`：`meta_info` 加密体“算法/密钥来源未确认”，key 88B 疑似 RSA-2048 | 本轮定位到主链：`PDDMeta.loadMetaInfoWithURL` → `PDDRiskManagement.dictForPddIdWithInfo:` → `TMPddId.dictForPddIdWithParam:` → `0x1a208a8`（`{"key":"%s","data":"%s"}`），且抓到 `key` 172ch/128B（RSA-1024 密文形态候选） | 旧“来源未确认”→ 本轮给出**主链 RVA**；算法仍未解，`key` 形态标注为候选 |
| 旧文档：`rctk-sign` 算法未知 | 本轮给出 `PddSignature.generateSignatureString:`（0x103908）+ 哈希实现（0x102740/0x1027dc），块长/输出长提示 SHA-256 | 升级为“**强候选 SHA-256**，待逐字节验证” |
| 旧文档：`anti-token` 生成算法未知 | 本轮定位 `TMAntiToken`/`PDDRiskTokenManager`/`TMRiskManagement` 全链 RVA，确认随机源与模板 | 入口已解，编码算法仍未知 |
| 旧文档：白盒/Proxima 仅“候选” | 本轮确认 `ALWhiteDecryptHelper` + `Proxima(TACMContext.m)` + `firm.sec` 供应链，且 `whiteDecrypt:` 静态调用点是 Almighty 插件资产解密 | 白盒主体定位到 **firm/Proxima 数据侧**，主二进制不承载算法 |
| `docs/static_recon.md`：4KB cryptid 区间熵 7.9565 | 本轮用同一二进制复算 **7.9565**（sha256 `92b8ecf2…`，区间内 16 个函数入口） | 完全一致，区间结论不变 |

## 10. 复现与工件

见 §2。所有产物在 `projects/pdd/artifacts/static_deep/`；脚本为 `projects/pdd/scripts/static_deep_*.py`。

**证据文件对口**：
- 设备注册：`disasm_01…04_reg_*` + `summary_registration.txt` + `analysis_results.json["registration"]`；
- 风控/签名：`disasm_10…18_*` + `summary_risk_signature.txt` + `analysis_results.json["risk_signature"]`；
- 白盒/加密：`disasm_20…29_*`、`disasm_90_custom_hash_0x102740.txt` + `summary_crypto_whitebox.txt` + `analysis_results.json["crypto_whitebox"/"crypto_imports"/"sbox_constant_hits"/"byte_table_candidates"]`；
- 4KB cryptid：`cryptid_region.txt` + `meta.json`；
- Hook RVA 清单：`hook_targets.txt`。

> 边界重申：本报告未连接设备、未注入 Frida、未读取 Keychain、未重放任何请求；文中所有“强”结论均指**静态证据强度**，不等价于运行期已验证。涉及服务端下发/平台证明的字段（`pdd_id`/`api_uid`/`device_token`/`risk_token`）仍需动态侧按 §8 点位取证。
