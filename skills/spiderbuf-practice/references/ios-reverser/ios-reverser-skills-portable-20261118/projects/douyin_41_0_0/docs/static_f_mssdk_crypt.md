# static_f_mssdk_crypt.md — 静态H：MSSDK f4/f6 载荷加密定位 + 端点 URL 运行时解码 + 头构造调用链

- 任务：task-10（静态H），owner=mssdk-static；只读 PC 本地二进制，未连接设备、未联网。
- 样本：`projects/douyin_41_0_0/ipa/app_bundle/AwemeCore`（1,036,201,232 B，cryptid=0，arm64）；同目录另有 Aweme_stub/boringssl/isecgm/nativeserver，本任务只用到 AwemeCore。
- 版本锚点：抖音 iOS 41.0.0（build 410017），MSSDK 版本串 `v04.10.05-ml-iOS` / `v04.10.05.02-bugfix-ml-iOS`，AppGuard `bd_guard_15.2-BG2.8.2.4-tmp`。
- 关键地址约定：`__TEXT` 段 `vmaddr == fileoff`（实测 0x2a1a2860 → 文件偏移 0x2a1a2860），本文所有「文件偏移」与 VA 相同（映射表见 `binary_analysis/static_f_crypt_va_offsets.json`）。函数起点用 prologue 回扫校正；`LC_FUNCTION_STARTS` 在本二进制给出 5,593,815 起点（明显被扩展/约定不同），因此**函数边界标注为「近似」**，结论以调用点地址为准。

---

## 0. TL;DR（6 条）

1. **f4/f6 载荷确认是加密数据，不是压缩或明文 protobuf**：请求 f4（get_token 1056 B / dc/rnd 2384 B / ri_report 5984–6336 B…）与响应 f6（240/224/48/32/288 B）**全部 =16 字节整数倍**，entropy 7.78–7.97；81/81 个 payload 严格 protobuf 解析失败；App 侧 tc 容器（X=0x2a61d9f0 的 KDF/AES 方案）对所有布局试解 **0/81 通过 SHA-512 自校验**；跨样本同偏移/任意偏移 16B 块相等数 = 0（非 ECB、非固定 IV CBC 复用）。
2. **加密方案 = 「AES 类 + 运行期配置 key/iv + 版本判定」**：MSSDK 混淆字符串池里解出明文日志串 `Step1: report_key is empty` / `Step2: iv_aeskey is empty` / `Step3: input2 is empty` / `Step5: ver is not ENCRYPTION_VERSION`。**key=report_key、iv=iv_aeskey 来自运行期配置（服务端下发），不硬编码**；具体分块模式与 key 长度静态无法定（UNVERIFIED，见 §4/§10）。
3. **加密实现位于 VM 混淆代码内**：MSSDK 代码区 0x7880000–0x7a10000 内 **0 条 ARMv8 AES/SHA 指令**（全文件 2179 条，aese/aesd 各 4、aesimc 5 全在区外）、**0 个 CommonCrypto/boringssl AES 的 BL 调用点**（_CC_MD5/_CC_SHA256/_CCCrypt/_CCHmac 共 43 处全在区外）、**0 处标准 AES/SM4 S-box 引用**（S-box 18 处、SM4 S-box 2 处，均在区外）、**0 处 16B padding 运算特征**。同时在 0x792e204 反汇编到**字节码分发器**（`br x11`，索引表指针 `[0x3aa29440]`）。
4. **字符串混淆为自研 LCG 流密码族**：seed=0xDEADBEEF、LCG `state = state*0x08088405 + 1 (mod 2^32)`，word XOR，另有 ror-23 变体与链式变体；通用解码 wrapper `0x793183c(dst, src, len)`。0x2a18f000–0x2a1a4000 一整块为 MSSDK 加密字符串池（503 处常量引用 / 235 个函数，全部在 0x78c–0x793）。
5. **端点 URL 无法静态直读**：`/sdi/get_token`、`/dc/rnd`、`/ri/report`、`/mscc/common_setting`、`sdk_ver_code`、`client_type` 在 AwemeCore 明文 0 命中；解码池内也无；更大常量区（0x2a180000–0x2a18f000、0x2a1a4000–0x2a1c0000）8 seeds × 3 变体爆破 0 命中；全文件密文模式搜索唯一命中是 `x-bdms-payload`。判：端点由**配置下发/VM 运行期拼装**（UNVERIFIED，见 §6/§10）。
6. **x-helios / x-medusa 头名在本地 bundle 静态 0 命中**（5 个二进制 ASCII+UTF-16LE 全扫、解码池、宽区、密文检索均 0），但同一 App 抓包 869/1957 flows 中与 x-argus/x-gorgon 等同时出现，值均为 base64。判定 H1（运行期拼装/另一混淆池）最可能，H2（缺失 Frameworks）次之，H3（服务端下发名）最低；区分实验见 §7.2。

---

## 1. 范围与方法

### 1.1 样本与工具
- 本地 `ipa/app_bundle/` 仅 5 个 Mach-O（无 Frameworks/PlugIns 目录），task-8 已确认全 workspace 无 Aweme 完整 IPA；因此「全 bundle 扫描」范围 = 这 5 个文件。
- 自有脚本（均可复跑，路径相对 `projects/douyin_41_0_0/`）：
  - `scripts/static_f_crypt_scan.py` — 子命令 `instrs`（A64 加密指令编码扫描：aese/aesd/aesmc/aesimc、sha1*/sha256*/sha512*、crc32*、pmull）、`ivs`（MD5/SHA1/SHA256/ChaCha/TEA/Murmur/xxHash/CRC 常量扫描）、`words`（4 字节直方图）。
  - `scripts/static_f_crypt_calls.py` — 导入符号（LC_DYSYMTAB indirect + __stubs）→ __text BL 调用点映射（6470 stubs / mapped 4266，含 ObjC IMP 标签反查）。
  - `scripts/static_f_crypt_dec_calls.py` — 全 __text 扫 BL/B 到指定 target；prologue 回扫定位函数；capstone 跟踪 adrp+add/ldr 得 x1(src)、mov w2(len)；按 A/B/C 变体解码。`--targets` 逗号列表、`--backscan`、`--max-len`、`--out-json`。
  - `scripts/static_f_crypt_decode_extra.py` — 对未解出的 (src,len) 组合做多 seed/多变体尝试。
  - `scripts/static_f_strdec.py` — 解码器 callers / 单条 decode（人工反演 LCG 规格）。
  - `scripts/static_f_constrefs.py` — 纯位运算解 ADRP（不依赖 capstone）+ ADD/LDR 精确常量引用，按函数聚合；`--lo/--hi`。
  - `scripts/static_f_string_contexts.py` — 5 二进制 × needle（ASCII+UTF-16LE）±48B 上下文。
  - 复用：`scripts/static_b_awemecore_xref.py`（parse_macho/function_starts/scan_code_xrefs/scan_data_xrefs）、`scripts/static_e_xref.py`（--data 两级反查）。 
- 抓包对照：`artifacts/flows_fresh1/fresh3/postreg/postreg2/kcboot.json`（1957 flows）、`binary_analysis/static_e_bodies/mssdk/`（44 条 mssdk 请求/响应原 body）。

### 1.2 判定口径
- A 级：反汇编/常量引用直接可见，可复算；
- B 级：多路证据交叉且可被反例证伪；
- C 级：仅字符串/行为相关，未定位到代码路径；
- UNVERIFIED：本文标注的推断，均给区分实验。

---

## 2. f4/f6 载荷：字节级证据

### 2.1 信封 schema 与实测偏移（A 级）
请求/响应共用 protobuf 信封（varint 1 个 5 字节、其余小字段）；payload 字段为大 bytes。实测（`static_e_pb.parse`，偏移为 body 内字节）：

| 端点 | 请求长度 | f1@off | f2 | f3 | f4 头@ | f4 payload@ | f4 len | f5@（7 B） |
|---|---|---|---|---|---|---|---|---|
| `/sdi/get_token` | 1076 | 0 (=1077938244) | 2 | 2 | 10 (3 B) | **13** | **1056** | 1069 |
| `/sdi/get_token`（后续 session） | 1268 | 0 | 2 | 2 | 10 | 13 | **1248** | 1261 |
| `/dc/rnd` | 2404 | 0 | 2 | 10 | 10 | **13** | **2384** | 2397 |
| `/ri/report` | 6034 | 0 | 2 | —（无 f3） | 8 (3 B) | **11** | **6016** | 6027 |
| `/mscc/common_setting` | 115 | 0 | 2 | 1 | 10 (2 B) | 12 | **96** | 108 |

响应（get_token 的 raw 258 B 为 `content-encoding: br`，brotli 解压后 253 B）：

| 端点 | 响应长度 | f1 | f2 | f5(=echo f3) | f6 payload@ / len | 其他 |
|---|---|---|---|---|---|---|
| `/sdi/get_token` | 253（br 258） | 0 (1076102692) | 6 | 8 (=2) | 13 / **240**（postreg 出现 224） | — |
| `/dc/rnd` | 60 | 0 | 6 | 8 (=10) | 12 / **48** | — |
| `/ri/report` | 56 | 0 | 6 | — | 10 / **32** | f7@42 7 B = 服务端接收时刻（500 µs 单位）；f8@49 7 B = unix ms |
| `/mscc/common_setting` | 301（br 306） | 0 | 6 | 8 (=1) | 13 / **288** | — |

> f1 常量：请求 `1077938244 = 0x40400844`、响应 `1076102692 = 0x40240624`，在 5 个 session（含 kcboot 重启）恒定、且两常量的字节模式（LE/BE 32/64）与 movz/movk 立即数（含 {0x4040,0x0844,0x4024,0x0624} 半字配对）在 5 个二进制中**全部 0 命中**（A 级阴性）→ f1 由非本 bundle 代码写入或运行时派生。

### 2.2 payload 尺寸 / 熵 / 对齐（A 级）

- 请求 f4 尺寸集合：1056、1248、2384、5984、6016、6064、6128、6160、6192、6208、6224、6240、6256、6272、6288、6304、6336（ri_report 随上报事件数变化）——**全部 =16×N**（66/78/149/374/376/379/383/385/387/388/389/390/391/392/393/394/396）。
- 响应 f6 尺寸：240（15×16）、224（14×16）、48（3×16）、32（2×16）、288（18×16）。
- 熵：请求 f4 7.812–7.969；响应 f6 4.5–7.2（短样本熵低）。
- 出现共同尾缀的样本（如两个 1076 B body 尾部 10 hex 字符 `97c8b0bc68`）**不是明文字段**：该尾缀只是相邻样本相同的密文块前缀巧合，跨样本 16B 块相等检测已排除（见 2.3）。

### 2.3 负判定实验（全部 A 级：实验记录在 `binary_analysis/static_f_crypt_*.json`）

| 假设 | 方法 | 结果 |
|---|---|---|
| 明文 protobuf | 严格递归解析（nested_ok 校验）81 个 payload blob | **0/81 成功**（无合法嵌套结构/无 UTF-8 串） |
| 压缩（gzip/zlib/brotli/lzma/zstd） | 魔数 + 解压尝试 | 0 命中 |
| App 侧 tc 容器 | 用 `static_b_tc_offline.open_container()`（X=0x2a61d9f0 KDF）试 nonce 偏移 0/4/6/8/16/32、ct_len=payload_len-32-64 等布局 | **0 通过 SHA-512 digest 自校验** |
| ECB / 固定 IV CBC | 6 个 get_token、5 个 dc_rnd、32 个 ri_report 样本两两比对同偏移 16B 块、及任意偏移公共块 | **same-offset eq=0、any-offset common=0** |
| 明文里有已知串 | 在 payload 内搜 `http`、`/sdi`、`{"`、`device`、`report`、`x-` 等 | 0 命中 |

→ 结论：f4/f6 是**带初始化随机量的块加密/流加密产物**，解密只能在运行期拿到 key/iv 后做。

---

## 3. f4 加密装配链（静态调用链）

### 3.1 入口 ObjC 方法（A 级：`headers/objc_methods.txt` IMP + 反汇编）
`MSManagerML`（MetaSec 上报门面，IMP 区间 0x792–0x797）：

| selector | IMP | 说明 |
|---|---|---|
| `getReportRaw:customInfo:mode:` | 0x7960360 | 原始上报（f4/f6 最可能的发起者） |
| `getFeatureHash:Body:` | 0x796074c | 对 body 求特征 hash |
| `postEventMessage:` | 0x7960078 | 事件上报 |
| `report:toHost:` | 0x79601b0 | 指定 host 上报 |
| `queryMsRiskInfo` | 0x795ff2c | 风险查询 |
| `versionInfo` / `safeVersionInfo` | 0x7960008 / 0x7960d80 | 版本信息 |
| `reportForScene:`、`registerScenePageNameCallback:cb:` | — | 场景上报 |
| `setSessionID:` `setBDDeviceID:` `setInstallID:` `setIDFA:` `setCustomInfo:` `setABSwitch:` | — | 输入注入（hook 可抓设备/会话值） |
| `enableVmpStackTrace`、`isGameType`、`whoisGame:withType:` | — | VMP 相关 |

`MSConfigML`（配置）：`initWithSDKID:SubAppID:License:Mode:` 0x797c49c、`initWithAppID:License:(:Mode:)`；属性/方法 `licenseStr`、`sdkID`、`subAppID`、`clientType`、`ovRegionType`、`customHost`、`setDefaultReportHost`、`didFetchBlock`、`settingConfigBlock`、`fetchSettingByKeyBlock`、`BDDeviceID`、`afdi`、`alogProxy`。
`MSSenManager`（传感器）：`ms_start` 0x790349c、`start:` 0x790364c、`ms_startMotionDeviceUpdates`、`figCount`、`singArray`、`workDic`、`sleepMis`、`dclickKVO`、`libString`。
`MSSmileSweet`（Keychain/存储）：`breadfruit` 0x79e6bc0、`k1:` 0x79e54e4、`k1:t:` 0x79e51cc、`load:tea:` 0x79e58a0、`loadMilk`、`loadCarrot`、`loadAvocado`、`fetchTimestamps` 0x79e67f8、`deleteKeyChain`、`queryKeyChain:`、`saveData:forService:`、`pushTimestamp:`。
`BdmsControlUtil`：`parseDynContent:` 0x78f9750、`updateRegexpModeFromConfigString:saveInSP:`、`isUrlMatched:`。
`MSSettingsLoader registerKitchen` 0x797ea40；`MSKunPeng`：`addWing` 0x79a3e20、`wingsFlap` 0x79a3e88；`MSUSBHelper`、`MSRenderHelper`、`MSAccessibilityNotifHelper`、`MSKeyboardHelper`、`MSVolumeHelper`、`MS_NetworkReachability`、`MSBML`、`MS_Network…`、`UIApplication(MS_Swizzling)` 等共 22 类 312 方法（全量见 `binary_analysis/static_f_metasec_methods.txt`）。

### 3.2 各入口的内部 helper（A 级：BL 目标+偏移）
- `getReportRaw:customInfo:mode:` 0x7960360 → `bl 0x7900b3c @0x79603b8`、`bl 0x7900874 @0x79604a8`。`0x7900b3c` 域为 `std::function` 构造（内部 adr 0x7900824/0x7900858 槽、调 0x7901430）；`0x7900874` 形如 `addHeader/toDictionary(x0=dict, x1=key?, x2=str)`——它**同时被 bdms 请求组装函数调用**（0x792f114），是「键值注入字典」的公共 helper（B 级）。
- `postEventMessage:` 0x7960078 → 0x78fc2d4 @0x79600bc、0x78fc404 @0x79600c4、0x78d1588 @0x7960104/0x7960144、0x78fc480 @0x7960154/0x7960184。其中 0x78d1588 = `std::string(const char*)` 构造 helper（B 级）；0x78fc2d4 为实现体（含 static-init guard、大量 std::string 操作）——上报事件序列化封装。
- `getFeatureHash:Body:` 0x796074c → 0x78e9420 @0x79607ec（对 body 求特征）。
- `report:toHost:` 0x79601b0 → 0x7973c0c @0x79602d8、0x7c6c68c @0x79602c4（字符串/路径处理）。

### 3.3 bdms 请求组装（A 级：`static_f_crypt_dec_all_wrappers.json` 75 站点）
存在一个「bdms」上报通道（与 MSSDK 同组件，头名 `x-bdms-payload`/`x-bdms-dyn`/`x-bdms-ctrl`、host `dig-edge.bdurl.net`）：

- **通用字符串解码 wrapper `0x793183c(dst_bss, src_pool_VA, len)`**（B/C 变体 wrapper 0x7931864/0x7931874/0x793184c/0x793182c/0x7931844/0x7931854/0x79318a8 同族，共 75 个静态调用点被枚举）。
- bdms 请求组装区（函数边界近似；call site 为准）：解 `"http"`(0x2a1a27f1,5) @0x792ef30；解 `"URL"`(0x2a1a27fc,4) @0x792f0d4；解 `"POST"`(0x2a1a2812,5) @0x792f4e4；解 `"%s_%llu"`(0x2a1a2821,8) @0x792f6dc；解 `"sync"`(0x2a1a2836,5) @0x792f768；解 `"json"`(0x2a1a283b,5) @0x792f7a8；解 `"&cdi=%0.2f&sh=%s"`(0x2a1a2860,17) @0x792f9c8；解 `"x-bdms-payload"`(0x2a1a2946,15) @0x792fb70 与 0x792fb74/0x792fb90/0x792fbc8/0x792fbec/0x792fbf0/0x792fc08/0x792fc0c/0x792fc14/0x792fc18（10 处）；解 `"x-bdms-dyn"`(0x2a1a2885,10) @0x79301a8；解 32-hex 常量(0x2a1a2890,33) @0x7930228。
- 组装动作（同一函数族内 BL）：`0x7c67e80`(NSData/NSObject)、`0x7c18d48`、`0x7c6947c`、`0x79fb360`(std::string ctor)、`0x7c69cb4`(NSDictionary objectForKey)、`0x7c69cb0`(NSMutableDictionary setObject:forKey:)、`0x7c69530`(NSNumber/NSData)、`0x7c69508`/`0x7c6950c`、`0x7c7de88`(NSData 8B)、`0x7c7de90`/`0x7c7de98`/`0x7c7de9c`(malloc/memcpy 族)、`0x7900874`(键值注入)、`0x7931930`(与 cfstring 槽 0x3442ad28 / 0x343f45c8 比较的分支)、`0x7931994`、`0x79319a4`、`0x7931498`、`0x78d05a4`、`0x78f5d24`。
- 其中 0x792efa0–0x792efbc 出现虚调用 `ldr x8,[x23]; ldr x9,[x8,#0x20]; blr x9`（w3=0x1a7=423），疑为 delegate/网络提交回调。

### 3.4 bdms 动态配置读取 `0x793014c`（A 级反汇编，`sub sp,#0x80`）
```
0x7930194  adrp x0, 0x3b8d0745   ; dst bss
0x79301a0  adrp x1, 0x2a1a2885  ; "x-bdms-dyn"
0x79301a4  mov  w2, #0xa
0x79301a8  bl   0x793183c       ; decode
...
0x79301b0  adrp x2, 0x3442aea8  ; __cfstring 槽
0x79301b4  x0 = x21             ; 配置字典
0x79301b8  bl   0x7c69cb4       ; objectForKey / subscript
0x7930204..0x7930228 decode 33B 常量 "1ce199a4cfc3f510bd15059ea6dff2ad#" → bss 0x3b8d0750
0x7930234  bl 0x79fb360         ; std::string ctor(0x3b8d0750)
0x7930244  bl 0x7a06ac8         ; 字符串比较(配置值, 32hex)
0x793025c  cmp w21,#1 ; b.ne   ; 命中即 …
```
用途：**按 key `x-bdms-dyn` 读动态配置，并与内置 32-hex 串比较**。该 32-hex 串（decoded: `1ce199a4cfc3f510bd15059ea6dff2ad#`）用途为配置值比对模板/签名标识（UNVERIFIED：可能是默认开关 token，不排除为密钥 ID）。

### 3.5 头构造 `0x7963b60`（A 级）
- 0x7963bd0–0x7963d18 依次把以下 cstring 传给 helper 0x7964194：
  - `X-BD-CLIENT-KEY` 0x2b34271c（引用点 0x7963bdc）
  - `X-BD-KMSV` 0x2b34272c（引用点 0x7963c1c）
  - `URL` 0x2b34230b
  - `PAYLOAD_MD5` 0x2b342736（引用点 0x7963d10）
- 中间调 `0x79fb438`、`0x79fb1c0`、`0x7a07ca4`、`0x7964160`、`0x7964174`、`0x796417c`、`0x796404c`、`0x79d7e88`（头值计算/组装；未展开到叶子）。
- 判读：`PAYLOAD_MD5`（body 摘要）+ `X-BD-CLIENT-KEY`/`X-BD-KMSV`（客户端 key / 密钥服务版本）说明 MSSDK 上报存在**信封+摘要+密钥协商**结构；与 f4 payload 加密同一链（B 级）。

### 3.6 f4 加密候选函数（要求 ≥2，均给证据）

| # | 地址 | 角色 | 证据（锚点） | 置信度 |
|---|---|---|---|---|
| **C1** | `0x792f3a0`（函数族，起点近似；含 0x792f8b8/0x792fa6c/0x792fc1c 区） | bdms 请求组装 + payload 挂载 | 10× 解码 `x-bdms-payload`（0x792fb70…0x792fc18）；`&cdi=%0.2f&sh=%s` 格式化；NSMutableDictionary/NSData 组装；`x-bdms-payload` 头与 body 绑定 | 高（加密调用点必在其内/其被调） |
| **C2** | `0x792e204`（VM 字节码分发器） | 混淆保护的核心变换（含可能的加密原语） | `adr x23,#0x792e204`；掩码常量 0x104000400/0xA06040A021040/0xA061440A061440、XOR 0x8014F47E9EBBFF5F；`ldr x8,[0x3aa29440]` → `ldrb w11,[x8,x11]` → `br x11`；`csel` 用 0x3234f2a0/0x3234f2a8 槽；**BL 扫描无直接 caller**（间接调用） | 中高（组件内 AES 无原生实现，唯一可能是 VM 内解释执行） |
| C3 | `0x7963b60` | 头上报构造（PAYLOAD_MD5/KMSV） | 见 §3.5；PAYLOAD_MD5 指示 body 摘要 | 中 |
| C4 | `0x78fc2d4` / `0x78fc404` / `0x78fc480` | postEventMessage 组装封装 | 0x7960078 BL 目标；std::string 组装 | 中低 |
| C5 | `0x792df60` / `0x792e020` / `0x792e0c8` | LCG 解码核（A/B/C） | 见 §5；用途=字符串解密 | 低（非 f4 payload 加密） |

> 说明：`0x792f3a0` 区域因内联了大量 LCG 解码实例与 VM thunk，反汇编呈「巨函数」；其上边界用 prologue 回扫得 0x792ee80/0x792eef0 等近似点（`LC_FUNCTION_STARTS` 不可靠）。**具体加密指令未静态定位**（见 §4.3），C1（加密发生点）与 C2（加密实现载体）构成当前最佳假设。

> **重要限定（避免过度归因）**：C1 所在的 bdms 通道头名（`x-bdms-payload`/`x-bdms-dyn`/`x-bdms-ctrl`/`X-BD-CLIENT-KEY`/`X-BD-KMSV`/`PAYLOAD_MD5` 等）**未出现在已抓的 1957 条 mssdk 请求头中**（任务 F 抓包统计；mssdk 头集合是 x-argus/x-gorgon/x-khronos/x-ladon/x-helios/x-medusa/x-ss-stub/x-tt-dt 等）。因此 C1 是「同一 MSSDK 组件内、与 f4 同保护层/同解串器/同数据结构的兄弟上报通道」的加密发生点，**不等于**已证 `/sdi/get_token` 的 f4 就由 0x792f3a0 产生。f4 真正的加密调用点在 VM 内（C2）；C1/C2 的分工判断需动态 hook（H3/H4/H5）确认。此限定同样适用于 §3.5（X-BD-* 头）——它们属于 bdms 通道，非 mssdk 请求头。

---

## 4. 算法族判定

### 4.1 正向证据（A 级，已解出明文日志串）
在 0x2a1a2a80–0x2a1a2c00 池段解出（LCG A 变体，seed 0xDEADBEEF）：

| 明文 | 密文地址（文件偏移） | 含义 |
|---|---|---|
| `Step1: report_key is empty` | 0x2a1a2ac0 | 加密前检查 `report_key` 非空 |
| `Step2: iv_aeskey is empty` | 0x2a1a2ae0 | 检查 `iv_aeskey` 非空（**AES + iv 字样**） |
| `Step3: input2 is empty` | 0x2a1a2b20 | 检查输入数据 |
| `Step5: ver is not ENCRYPTION_VERSION` | 0x2a1a2b80 | 版本判定（协议版本化） |
| 日期 `20100404` / `20251011` / `20150604` | 0x2a1a2a97 / 0x2a1a2aa0 / 0x2a1a2aa9 | 同段伴随的日期/版本号（疑内嵌证书有效期或算法版本表） |
| `X-DCToke`(n) | 0x2a1a293c | 头名 |
| 32-hex + `#` `1ce199a4cfc3f510bd15059ea6dff2ad#` | 0x2a1a2890 | 配置/签名 token（§3.4） |

→ **方案形态**：`AES 类(report_key 为 key, iv_aeskey 为 iv)封装的载荷 + ENCRYPTION_VERSION 版本协商`。key/iv 来自运行期配置（服务端下发），**不硬编码**（与 tc 容器 X=0x2a61d9f0 硬编码密钥形成对比）。

### 4.2 负向证据（A 级，排除系统实现）
| 检测 | 范围 | 结果 |
|---|---|---|
| ARMv8 加密指令（aese/aesd/aesmc/aesimc/sha1*/sha256*/sha512*/crc32*/pmull） | 全文件 2179 条；MSSDK 代码区 0x7880000–0x7a10000 | **0 条在区内**（aese 4/aesd 4/aesimc 5 均在区外） |
| CommonCrypto/boringssl AES 的 BL 调用 | __text 全扫（6470 stubs 映射） | `_CCCrypt` 6 处、`_CCHmac` 4、`_CC_MD5` 16、`_CC_SHA256` 8、`_CC_SHA1` 3 —— **全部在 MSSDK 区外**（最近的是 AWECFPanther multipart headers 的 CC_MD5_Init/Update/Final @0x2637413c/0x26374190/0x263741ac） |
| 标准 AES/SM4 S-box 与表 | 全文件 | AES S-box 16B 出现 18 处（0x2a1011a7 等）、SM4 S-box 2 处（0x2a779b00/0x2a7a5d70）、Te0 1 处（0x2a8ade30）—— **MSSDK 代码区/池区 0 处** |
| 16 B padding 运算特征 | MSSDK 代码区 | `add #0xf; and #~0xf` 0 处；`lsr #4; add #1; lsl #4` 0 处；`and #~0xf` 32 处全在 0x788–0x78b（AWEMemoryGraph 内存/图像对齐，非 padding） |
| GF(0x1b) xtime 常量 | MSSDK 代码区 | `mov #0x1b` 仅 1 处 0x788e928（无关） |

→ 结论（B 级）：**MSSDK 不使用系统 CommonCrypto/boringssl AES，也不用硬件 AES 指令；加密实现位于 VM 混淆代码内或以运行期生成表的方式存在**，静态无法直接给出实现函数。

### 4.3 VM / 控制流混淆实证（A 级）
`0x792e204` 函数（prologue `sub sp,#0xd0`，保存 x19–x28）：
```
adr  x23, 0x792e204            ; 自地址作为密钥/状态
and/orr/eor 混合：常量 0x104000400、0xA06040A021040、0xA061440A061440、0x8014F47E9EBBFF5F
adrp x24, 0x3aa29000 ; ldr x8,[x24,#0x440]   ; = [0x3aa29440] 字节码/索引表基址
ldrb w11, [x8, x11]
adrp x13, 0x3234f000 ; ldr x13,[x13,#0x2a0] ; ldr x14,[x14,#0x2a8]
csel x11, x13, x12, eq
br   x11                        ; 分发
```
- 该函数**无 BL 直接 caller**（`static_f_crypt_dec_calls` 全扫 targets 0x792e204 无命中）→ 由函数指针/尾调用进入，符合混淆器约定。
- MSSDK 区大量内联 LCG 解码器实例（movz/movk 立即数对：0x78c4534、0x78c4948、0x78c6c5c、0x78c8eb0、0x78c8ee8、0x78c8ffc、0x78c9f68、0x78c9fb4、0x78d3de4、0x78d3f54、0x78d4330、0x78d54a8、0x78d5670、0x78d8a08、0x78d8b08）说明解串内联化。
→ 判：**MSSDK 核心（解析/拼装/加解密）由字节码 VM 保护**，这是 f4 加密实现无法静态定位的根本原因。

---

## 5. 字符串混淆解码器（LCG 流密码族）

### 5.1 算法规格（A 级反汇编，可完全复现）
公共参数：
- `seed = 0xDEADBEEF`（helper `0x792c9e4` / `0x792e174`：`mov w8,#0xbeef; movk w8,#0xdead,lsl#16`）
- LCG：`state = (state * 0x08088405 + 1) & 0xFFFFFFFF`（常量见 0x792c734 区 / 0x792e0f4 区）
- 变体：
  - **A**（0x792c718 / 0x792e0c8）：`out_word = in_word ^ state`；尾部不足 4B 时 `out_byte = in_byte ^ (state >> (8*i)) & 0xff`（i 从 0 递增）
  - **B**（0x792c5e0 / 0x792df90）：`out_word = ror32(in_word ^ state, 23)`（0x792dfc0 `ror w11,w11,#0x17`）
  - **C**（0x792c670 / 0x792e020）：`out_word = in_word ^ state ^ prev_out_word`（链式，前一个输出参与）
  - **D**（0x792c6e0）：固定 4 字节 key 逐字节 XOR（key 在循环内不变）
- 调用 ABI 统一为 `dec(x0=out, x1=in, w2=len)`；通用 wrapper `0x793183c(dst_bss, src_pool_VA, len)` 先解码到 `__bss`（如 0x3b8d0745/0x3b8d0750/0x3b8d0810/0x3b8d0720/0x3b8d06b8…），再被复用。
- thunk：0x792e1bc `mov w2,#0x1a; b 0x792df90`（len 26→B）；0x792e1d8 `mov w2,#9; b 0x792e020`；0x792e1e0 `mov w2,#9; b 0x792e0c8`。

### 5.2 池与引用
- 加密字符串池：`0x2a18f000–0x2a1a4000`（__TEXT,__const，段起点 0x29d808c0），记录为「32B 步长高熵块 + 明文版本串点缀」，用 prefix-based 爆破（每 byte 偏移 × A/B/C）得到 **1404 条命中 / 840 条唯一**（`binary_analysis/static_f_crypt_pool_strings.json`）。
- 常量引用：503 处精确引用、235 个函数，全部落在 0x78c0000–0x7934xxx（`static_f_crypt_refs_bdms.json`、`static_f_constrefs` 输出），证明该池属 MSSDK 组件。
- 解码器 wrapper 调用点：75 个（`static_f_crypt_dec_all_wrappers.json`）；解码核直接调用 23 个（`static_f_crypt_dec_calls.json`）。

### 5.3 已解出的关键字符串（分类，节选）
- **越狱/环境检测**（MSSDK 反作弊）：`/Library/MobileSubstrate/MobileSubstrate.dylib` 0x2a18f800、`/var/mobile/com.apple.mobileInfo` 0x2a18f830、`com.tigisoftware.Filza.plist` 0x2a18f9e0、`com.opa334.Dopamine.roothide` 0x2a18faa0、`/private/preboot/jb` 0x2a18fb00、`iTunesMetadata.plist` 0x2a190860、`/System/Library/CoreServices/SystemVersion.plist` 0x2a192180、`ProductBuildVersion`、`CSMAGIC_REQUIREMENT`、`SHA256_TRUNCATED`、`bundleSeedID`、`.app/Frameworks/` 0x2a191440、`ATTrackingManager`、`hw.l1dcachesize`、`deviceIdentifierForVendo…`、`LSApplicationWorkspa…`。
- **网络/上报层**：`TTNetworkManager` 0x2a190270、`x-tt-request-tag` 0x2a190310、`sdk_aid` 0x2a190300、`http://` 0x2a192b2e、`https://` 0x2a192b36、`dig-edge.bdurl.net` 0x2a192b70、`kSGMReachabilityChangedNotification` 0x2a1a27b0、`GET / HTTP/1.1 Host: 127.0.0.1 Connection: close` 0x2a1a2260、`port_scan.extr_proc` 0x2a1a2110、`port_scan.proh` 0x2a1a2153。
- **手机制式/网络探测**（MSSDK 环境采集）：`CTRadioAccessTechnologyCDMAEVDORevA` 0x2a1a25a0、`CTRadioAccessTechnologyeHRPD` 0x2a1a2540、`2G EDGE` 0x2a1a24fc、`3G HRPD` 0x2a1a255d、`5G NR` 0x2a1a26da、`networkStatusForFlags` 0x2a1a23a0、大量 `CTRadioAccessTechnology*`。
- **bdms 通道**：`http` 0x2a1a27f1、`URL` 0x2a1a27fc、`POST` 0x2a1a2812、`%s_%llu` 0x2a1a2821、`sync` 0x2a1a2836、`json` 0x2a1a283b、`&cdi=%0.2f&sh=%s` 0x2a1a2860、`x-bdms-payload` 0x2a1a2946、`x-bdms-dyn` 0x2a1a2885、`x-bdms-ctl`（片段 0x2a1a2885 前后）、`&amp` 0x2a1a2975、`&quo` 0x2a1a297b。
- **头名**：`X-Argus` 0x2a192a3c、`X-Ladon` 0x2a192a44（池内以 8B 密文记录存在，见 §8）。
- **payload 加密日志**：§4.1 四条 Step 串。

### 5.4 未解部分
- 75 个 wrapper 调用点中约 20% 的 (src,len) 组合用 A/B/C + seeds{0xDEADBEEF,0,1,0x12345678,0x08088405,0xCAFEBABE} 解不出可打印串（`static_f_crypt_dec_extra.json` 中 weak 项）：如 0x2a1a27f6 len6、0x2a1a2817 len4、0x2a1a281b len6、0x2a1a2829 len13、0x2a1a2871 len16、0x2a1a28b1 len12、0x2a1a2a82 区等。
- 假设：这些记录使用**变体 D（固定 key XOR）或 per-record seed/长度头**，或 wrapper 有额外参数（如 w3 里传 seed/offset）；也可能记录从更早偏移开始才有正确相位。验证：hook wrapper 0x793183c 读 x0/x1/w2/x3-x7，比对解码结果。

---

## 6. 端点 URL 运行时解码（任务要求 ③）

### 6.1 阴性证据汇总（A 级）
| 搜索方式 | 目标 | 结果 |
|---|---|---|
| 明文串（AwemeCore __cstring/__const 全域） | `/sdi/get_token`、`/dc/rnd`、`/ri/report`、`/mscc/common_setting`、`get_token`、`sdk_ver_code`、`client_type`、`region_type` | **0 命中**（`region_type` 3 处均无关：POI/Heimdallr/dyn；`get_token` 25 处全为 passport 路由） |
| 5 二进制 ASCII+UTF-16LE | 同上 + `x-argus`…`x-medusa` | 仅 AwemeCore 有 TTNet 头名表；端点 0 |
| 解码池 0x2a18f000–0x2a1a4000（840 唯一串） | 同上 | **0 命中**（池内只有 `/aweme/v1/poi/recommend`、`/luckycat/*`、`/task/done/post_invite_code` 等无关路径） |
| 宽常量区 0x2a180000–0x2a18f000、0x2a1a4000–0x2a1c0000（8 seeds × A/B/C） | 同上 | **0 命中** |
| 全文件密文模式搜索（6 seeds × 变体，含 fragment 拼装） | 上述端点/头名 | 唯一真实命中 `x-bdms-payload` @0x2a1a2946（seed 0xDEADBEEF/A） |

### 6.2 判定与区分实验
判：**MSSDK 端点 URL 与 query 键不在本地二进制明文/已解池中**，最可能的三种来源：
- (a) 服务端配置下发（common_setting 响应 mssdk_setting_key 等配置项）后拼接；
- (b) 由 VM 字节码运行期生成（与 f4 加密同保护层）；
- (c) 另一混淆池/不同 seed，本任务未定位到。
均为 UNVERIFIED。实验：
1. hook `0x793183c` 全量记录运行时 (src,len) → 离线解码 → 若出现 `/sdi/...` 即 (c) 破；
2. hook `MSConfigML` 的 `settingConfigBlock`/`fetchSettingByKeyBlock` 与 `x-bdms-dyn` 配置 getter 0x793014c → 看是否含端点/host；
3. hook TTNet URL 构造（NSString/NSURL absoluteString 生成点）与 `0x7963b60` 头字典 → 直接拿最终 URL 与 custom host。

---

## 7. x-helios / x-medusa 归属（任务要求 ④）

### 7.1 事实（A 级）
- 5 个本地 Mach-O 全文件 ASCII + UTF-16LE 扫 `x-helios`/`helios`/`x-medusa`/`medusa`：**0 命中**。
- 解码池、宽常量区、全文件密文检索：**0 命中**。
- 但抓包侧真值（`artifacts/flows_*.json`，1957 flows）：`x-argus/x-gorgon/x-khronos/x-ladon/x-helios/x-medusa` **各 869 条同时出现**；`x-helios` 恒 48 字符（36B base64）；`x-medusa` 长度 872(397)/892(197)/596(138)/1384(60)/636(32)/616(18)/1108(16)/852(5)/1128(4) 字符。
- 同组件内 `X-Argus`/`X-Ladon` 头名**在池中找到**（8B 密文记录 0x2a192a3c/0x2a192a44），头名明文也在 TTNet cstring 表（0x2b68a5c6–0x2b68a624）。
- 本地无 Frameworks/PlugIns（14 个按 @rpath 声明的 ByteDance 框架缺失：AAAWELoadManager、AudioXAAC、ByteRtsEngineKit、OmniStream、RTCLive、RTCLiveNICOExtension、RTCLiveScreenCapturer、StreamCore、TTFFmpeg、TXStartSDK、byteaudio、bytevc0、bytevc1enc、libvcn，另有 boringssl/isecgm/nativeserver 本地存在）。

### 7.2 假设与判定
| 假设 | 内容 | 支持/反对 | 判定 |
|---|---|---|---|
| **H1** | 头名由 MSSDK 运行期拼装/由另一混淆池解码（本任务只解出一部分池） | 支持：同组件有 LCG 池、x-argus/x-ladon 也在池里；header 每请求都发 | **最可能** |
| H2 | 由本地缺失的 Frameworks/PlugIns 组件生成 | 支持：14 框架缺失、x-helios/x-medusa 很可能是 metasec 框架内；反对：App 头集合统一由 TTNet 注入，MSSDK 静态链入主二进制 | 可能（需完整 IPA 验证） |
| H3 | 头名由服务端下发（如 metasec_sdk_config） | 反对：名固定出现于全部请求，且非配置键形态 | 低 |

UNVERIFIED。区分实验：
1. hook `0x7c69cb0`（NSMutableDictionary setObject:forKey:）在 mssdk/bdms 请求发出前记录所有 header 键值 → 直接看到 `x-helios`/`x-medusa` 由哪个字典构造点写入，回溯栈；
2. hook `0x7963b60`、`0x12E53FC8`（X-SS-STUB 消费者）、`0x12EE5480`（TTNet 头策略注册 caller）→ 看头名来源；
3. 运行时对所有已加载模块内存做 `x-helios` 字符串扫描（task-8 的 str_scan 已做 0 命中——若仍 0，说明是拼接生成，需扫 `helios`/`medusa` 子串与分段拼接点）；
4. 若有完整 IPA/Frameworks，重做全 bundle 扫描。

---

## 8. 常量 / 密钥清单（文件偏移 + hex）

> 换算：本文偏移即 VA（__TEXT vmaddr==fileoff，映射表 `static_f_crypt_va_offsets.json`）。二进制 `sha256` 记录见 `binary_analysis/static_f_crypto*.json` 的 `bin` 字段（task-8 起已有）。

| 名称/用途 | 文件偏移 | 值（hex / 文本） | 备注 |
|---|---|---|---|
| LCG seed | 0x792c9e4 / 0x792e174 | `ef be ad de` → 0xDEADBEEF（movz/movk 立即数） | 解串器入口 |
| LCG 乘数 A | 0x792c734 区 / 0x792e0f4 区 | `05 84 08 08` → 0x08088405 | NumPy 无关，纯立即数 |
| LCG 加数 C | 同上 | 1 | — |
| B 变体 ror 量 | 0x792dfc0 | `ror #0x17`（23） | — |
| VM 分发 XOR 常量 | ≈0x792e27c–0x792e28c | `0x8014F47E9EBBFF5F` | 与 adr 自地址混合 |
| VM 字节码/索引表指针槽 | 0x3aa29440（__DATA） | 运行时填充（文件内为 0） | `ldrb w11,[x8,x11]` 基址 |
| VM 分支目标槽 | 0x3234f2a0 / 0x3234f2a8（__DATA） | 运行时/重定位；文件内为指针 | `csel` 使用 |
| 字符串池 | 0x2a18f000–0x2a1a4000 | 高熵记录 + 稀疏明文版本串 | 1404/840 解码条目 |
| `X-Argus` 密文记录 | 0x2a192a3c | `87 ca d9 ae ef c4 82 3b`（8B） | 解码="X-Argus" |
| `X-Ladon` 密文记录 | 0x2a192a44 | `2d f4 db 03 3e 39 ee 4e`（8B） | 解码="X-Ladon" |
| Step1 日志串 | 0x2a1a2ac0 | 密文（解码见 §4.1） | 加密前检查 |
| Step2 日志串 | 0x2a1a2ae0 | 同上 | iv_aeskey |
| Step3 日志串 | 0x2a1a2b20 | 同上 | 输入检查 |
| Step5 日志串 | 0x2a1a2b80 | 同上 | 版本判定 |
| 32-hex 配置 token | 0x2a1a2890 | 密文 33B（解码=`1ce199a4cfc3f510bd15059ea6dff2ad#`） | §3.4 |
| 日期串 | 0x2a1a2a97 / 0x2a1a2aa0 / 0x2a1a2aa9 | `20100404` / `20251011` / `20150604` | 疑证书/算法版本表 |
| bdms host | 0x2a192b70 | 密文（解码=`dig-edge.bdurl.net`） | 上报域名 |
| 明文 cstring：X-BD-CLIENT-KEY | 0x2b34271c | ASCII | 0x7963b60 引用 |
| 明文 cstring：X-BD-KMSV | 0x2b34272c | ASCII | 同上 |
| 明文 cstring：PAYLOAD_MD5 | 0x2b342736 | ASCII | 同上 |
| 明文 cstring：X-Pluto | 0x2b342714 | ASCII | 同上 |
| 明文 cstring：x-bdms-ctrl / x-t-zhg / x-bdms-payload（另一份） | 0x2b342804 / 0x2b342810 / 0x2b342818 | ASCII | 池外明文副本 |
| 明文 cstring：TTNet 头名表 | 0x2b68a5c6–0x2b68a624 | x-argus/x-gorgon/x-khronos/x-ladon/x-tython/x-ss-tc/x-ss-dp/x-ss-req-ticket | TTNet 35 项集合 |
| 明文 cstring：X-SS-STUB / x-tt-encrypt-info / x-metasec-bp-body-compress | 0x2b379b2f / 0x2b379b39 / 0x2b379b4b | ASCII（TTHttpTaskChromium.mm 上下文） | body 压缩/加密开关 |
| metasec 配置键 | 0x2b0a9580 区 | `metasec_sdk_config`、`metasecsdk_use_thread_pool` | C 级 |
| ttreq cookie（mssdk 请求） | 抓包值 | `ttreq=1$a8cf648df1ea040d821acbac81024b7b9bd260b2`（48 字符，服务端下发） | UNVERIFIED：可能是会话签名材料 |

---

## 9. 动态 hook 落点表（任务要求 ⑤）

> 设备侧（iPhone 7 Plus iOS 15.8.8）动态会话属 lead 侧；此处给 PC 静态推导的地址与 ABI。frida Interceptor 直接 attach C++ 函数；ObjC 方法对 IMP attach。
> 所有地址为 AwemeCore 文件偏移=VA（基址不同；Frida 中先 `Process.getModuleByName('AwemeCore').base` 加偏移）。

| # | 落点 | 地址 | ABI / 参数 | hook 类型 | 可读到 | 期望判据 |
|---|---|---|---|---|---|---|
| H1 | 通用解串 wrapper | 0x793183c | x0=dst(bss), x1=src(pool VA), w2=len；变体 0x7931864/0x7931874/0x793184c/0x793182c/0x7931844/0x7931854/0x79318a8 | Interceptor.attach 入口 | 每条被解码串的 (src,len) | 用 `static_f_strdec` 解码复现明文 → 端点/头名若出现立即突破 §6/§7 |
| H2 | LCG 解码核 A/B/C | 0x792c718 / 0x792c5e0 / 0x792c670 / 0x792e0c8 / 0x792df90 / 0x792e020 | x0=out, x1=in, w2=len | attach 入口 + exit 读 out | 输入密文、输出明文 | 与 H1 交叉验证；捕获未解出的 20% 变体 |
| H3 | VM 字节码分发器 | 0x792e204 | 寄存器未知（x0..x20 混用）；入口后读 `[0x3aa29440]` 指针 | attach 入口，dump x0–x7 与 [0x3aa29440] 指针内容 0x400 B | 字节码/状态机指针 | 若 f4 加密在 VM 内，这是唯一执行入口；多次触发后可比对密文→明文 |
| H4 | bdms 请求组装 | 0x792f3a0（起点近似；调用点 0x792ef30/0x792f0d4/0x792f4e4/0x792f9c8/0x792fb70…） | C++ 函数，x0–x7 参数；出入参需 log | attach 入口 + 在 0x792f108/0x792f114 前后断 | 组装中的 NSMutableDictionary/NSData（URL、header、payload） | 拿 x-bdms-payload 的密文/明文、host、路径 |
| H5 | bdms 配置读取 | 0x793014c | C++（x0=配置字典?）返回 x0 | attach exit | 返回对象 + `x-bdms-dyn` 配置值 | 是否含 report_key/iv_aeskey/端点 |
| H6 | MSManagerML 上报入口 | 0x7960360 `getReportRaw:customInfo:mode:`；0x796074c `getFeatureHash:Body:`；0x7960078 `postEventMessage:`；0x79601b0 `report:toHost:` | ObjC IMP：x0=self, x1=_cmd, x2..=参数（getReportRaw: x2=raw?, x3=customInfo, x4=mode） | Interceptor.attach(IMP) | 明文入参对象 / 返回对象；report:toHost: 的 x2（payload）x3（host） | 定位「明文→密文」时刻；拿 report_key/iv_aeskey 取值链 |
| H7 | 头构造 | 0x7963b60 | C++（近似，参数需 log） | attach 入口/exit | header 字典（X-BD-CLIENT-KEY / X-BD-KMSV / PAYLOAD_MD5 / URL） | 头值与 payload 绑定关系 |
| H8 | ObjC 通用字典写入 | 0x7c69cb0（`-[NSMutableDictionary setObject:forKey:]` 类） | x0=dict, x1=_cmd, x2=obj, x3=key | attach IMP | 所有 header/查询键值对 | **最快捷径**：直接看到 x-helios/x-medusa 键值与写入者（unwind 取栈） |
| H9 | X-SS-STUB 消费者 | 0x12e53fc8 | C++（x0=task?, x1=?) | attach | X-SS-STUB 头值写入字典 | 验证 mssdk 请求 x-ss-stub=MD5(body)（task-7 已 44/44 静态匹配） |
| H10 | MSManagerML 设备/会话注入 | `setBDDeviceID:`/`setInstallID:`/`setIDFA:`/`setCustomInfo:`/`setSessionID:`/`setABSwitch:` | ObjC IMP | attach | x2 参数值 | 建立 report 与 device_id/install_id 绑定 |
| H11 | MSConfigML 配置 | `initWithSDKID:SubAppID:License:Mode:` 0x797c49c、`settingConfigBlock`、`fetchSettingByKeyBlock` | ObjC IMP/blocks | attach | licenseStr/sdkID/subAppID/customHost/配置字典 | 可能含 report_key/iv_aeskey 与端点 host |
| H12 | 字符串池基址探针 | — | — | 读取 `[0x3aa29440]`、0x3b8d0xxx bss 缓冲 | 解串结果 | 配合 H1/H2 |

> hook 纪律（项目规则）：同一请求同字节最多 3 次；hook 只读、不篡改、不触发额外上报；先 attach 后启动网络请求，避免遗漏。

---

## 10. UNVERIFIED 清单与区分实验

| ID | 推断 | 证据强度 | 区分实验 |
|---|---|---|---|
| U1 | f4 加密 = AES-CBC/PKCS7，key=report_key、iv=iv_aeskey（16B 对齐 + iv 字样 + Step 日志） | B（未见实现） | H6/H5 hook 拿 report_key/iv_aeskey（长度 16/32 → AES-128/256）；用 CCCrypt 本地试解 dc_rnd resp 48B（3 块）看 padding |
| U2 | 加密实现位于 VM 内（无原生原语） | B | H3 hook VM 分发器，看是否在高频触发且与 payload 生成同时间窗；或对 VM 字节码做 dump+反汇编 |
| U3 | 端点 URL 由配置/VM 运行期拼装 | C | H1 记录运行时全量 (src,len)→解码；H4/H5 读 host/path |
| U4 | x-helios/x-medusa 由运行期拼装/另一池 | C | H1/H8/H9 组合；运行时内存扫子串 |
| U5 | 32-hex token `1ce199a4…` 非密钥 | C | H5 看其是否被用于解密/比较；若只作 switch 值则否 |
| U6 | 未解 20% 解串记录使用变体 D / per-record seed | C | hook H1 读全部寄存器（x3–x7）与缓冲区，离线复算 |
| U7 | X-BD-CLIENT-KEY / X-BD-KMSV / PAYLOAD_MD5 值来源 | C | H7/H6 hook 读值出现时序；PAYLOAD_MD5 与 x-ss-stub 是否相同 |
| U8 | report_key/iv_aeskey 明文不在二进制（配置下发） | B（明文搜索 0 命中） | H5/H11 hook 看配置字典键；抓包 common_setting 响应明文（binary_analysis/static_e_plain）中找字段 |
| U9 | f1 常量 0x40400844/0x40240624 由非本 bundle 代码写入 | B | 运行时在内存搜常量；hook 0x793183c/信封序列化点 |
| U10 | x-helios 36B 值 = 某种签名/MAC（与签名头同族） | C | 改设备/会话（动态侧）看哪些字段进入输入；hook 头生成 |
| U11 | bdms 与 MSSDK 共用组件但独立通道（x-bdms-*） | B | H4/H5 hook；看是否同 host 同签名 |
| U12 | `dig-edge.bdurl.net` 与 mssdk.zijieapi.com 的关系（上报/风控分发） | C | 抓包 DNS/SNI 与 H4 host 对比 |

---

## 11. 复现命令与产物索引

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\douyin_41_0_0
$env:PYTHONIOENCODING='utf-8'

# 1) 加密指令/IV 常量扫描
..\..\.venv\Scripts\python.exe scripts/static_f_crypt_scan.py instrs --bin ipa/app_bundle/AwemeCore --json binary_analysis/static_f_crypt_instrs.json
..\..\.venv\Scripts\python.exe scripts/static_f_crypt_scan.py ivs    --bin ipa/app_bundle/AwemeCore --json binary_analysis/static_f_crypt_ivs.json

# 2) 密码学导入调用点映射
..\..\.venv\Scripts\python.exe scripts/static_f_crypt_calls.py --bin ipa/app_bundle/AwemeCore --json binary_analysis/static_f_crypt_callsites.json

# 3) 解码 wrapper / 解码核调用点与解码
..\..\.venv\Scripts\python.exe scripts/static_f_crypt_dec_calls.py --bin ipa/app_bundle/AwemeCore `
    --targets 0x793183c,0x7931864,0x7931874,0x793184c,0x793182c,0x7931844,0x7931854,0x79318a8,0x7931948,0x7931954 `
    --backscan 3072 --max-len 512 --out-json binary_analysis/static_f_crypt_dec_all_wrappers.json
..\..\.venv\Scripts\python.exe scripts/static_f_crypt_dec_calls.py --bin ipa/app_bundle/AwemeCore `
    --targets 0x792c718,0x792c5e0,0x792c670,0x792df90,0x792e020,0x792e0c8 --out-json binary_analysis/static_f_crypt_core_callers.json

# 4) 未解 (src,len) 补解
..\..\.venv\Scripts\python.exe scripts/static_f_crypt_decode_extra.py

# 5) 常量区引用（池归属）
..\..\.venv\Scripts\python.exe scripts/static_f_constrefs.py --bin ipa/app_bundle/AwemeCore --lo 0x2a18f000 --hi 0x2a1a5000 --out-json binary_analysis/static_f_crypt_refs_pool.json
```

产物（均在 `binary_analysis/`）：
- `static_f_crypt_instrs.json`、`static_f_crypt_ivs.json`、`static_f_crypt_words*.json`
- `static_f_crypt_callsites.json/.txt`、`static_f_crypt_dec_calls.json`、`static_f_crypt_dec_all_wrappers.json`、`static_f_crypt_core_callers.json`、`static_f_crypt_dec_extra.json`
- `static_f_crypt_pool_strings.json`、`static_f_crypt_refs_bdms.json`、`static_f_crypt_refs_pool.json`、`static_f_crypt_refs_steps.json`
- `static_f_crypt_va_offsets.json`、`static_f_crypt_aes_tables_scan.json`、`static_f_metasec_methods.txt`
- `static_e_xrefs_f_sdkver.json`、`static_e_xrefs_f_b64.json`、`static_e_xrefs_f_mssdknet.json`、`static_e_xrefs_f_aesref.json`、`static_e_xrefs_f_body.json`

脚本：`scripts/static_f_crypt_scan.py`、`scripts/static_f_crypt_calls.py`、`scripts/static_f_crypt_dec_calls.py`、`scripts/static_f_crypt_decode_extra.py`、`scripts/static_f_strdec.py`、`scripts/static_f_constrefs.py`、`scripts/static_f_string_contexts.py`。

---

## 12. 边界声明

- 仅静态分析 PC 上已有 5 个 Mach-O；**没有 Frameworks/PlugIns 全量**（本地仅主二进制 + stub/boringssl/isecgm/nativeserver），task-8 已确证全 workspace 无完整 IPA，故「全 bundle 扫描」范围受限，H2 假设无法本地证伪。
- 未连接设备、未联网；抓包数据来自既有 `artifacts/flows_*.json`（离线解析产物）。
- 动态 hook 落点表为**静态推导**，设备侧地址需按模块基址重算；hook 只读、不改请求、不触发重放（遵守项目 3 次/同字节纪律）。
- 函数边界近似：`LC_FUNCTION_STARTS` 在本二进制解析出 5,593,815 起点（与 86 MB __text 不符，疑被扩展），反汇编使用 prologue 回扫校正，标注「近似」处不作为硬证据。
- 未验证推断均已标 UNVERIFIED 并附区分实验；「加密函数最终定位」需动态侧 hook 配合，静态侧已把范围收敛到 0x792e204（VM）与 0x792f3a0（bdms 组装）两处。
