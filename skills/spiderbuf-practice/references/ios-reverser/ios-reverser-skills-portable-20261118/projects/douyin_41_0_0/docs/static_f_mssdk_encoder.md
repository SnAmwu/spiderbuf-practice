# 静态F：MSSDK 信封/加密编码器定位 + 签名头名全 bundle 扫描（task-8）

- 目标 App：抖音（Aweme）41.0.0 / CFBundleVersion 410017 / `com.ss.iphone.ugc.Aweme`
- 工作范围：**纯静态、离线**。不连接设备、不联网。写范围仅 `docs/static_f_*`、`scripts/static_f_*`、`binary_analysis/static_f_*`（以及复用的 `static_e_xref.py --tag f_*` 产物）。
- 配套 task-7 交付：`docs/static_e_mssdk.md`（MSSDK 端点/信封 schema/明文指纹）。
- 证据等级沿用项目口径：**A**=字节/地址级实证；**B**=多路交叉、有唯一候选；**C**=单路线索/待实验。

---

## 0. TL;DR（10 条）

1. **范围修正（重要）**：本地 `ipa/app_bundle/` 只有 **5 个 Mach-O、无 Frameworks/PlugIns 目录**：AwemeCore(1,036,201,232B, cryptid=0)、Aweme_stub(276,192B)、boringssl(1,272,208B)、isecgm(445,792B)、nativeserver(221,184B)。整个 workspace（`projects/*`、`downloads`、`.tmp_aweme_recon`）没有 Aweme 完整 IPA / Aweme.app / Frameworks 副本。task-8 描述的「Frameworks 23 + PlugIns 8」在本地不存在 → 任务 B 的扫描范围按实际可读工件执行，并给出可证伪的范围限制。
2. **信封常量 0x40400844（req f1）/ 0x40240624（resp f1）在 5 个二进制全部 0 命中**：raw LE32/LE64/BE32/BE64 全文件搜 0；`__text` 上 MOVZ/MOVK 立即数配对（候选半字 0x0844/0x4040/0x0624/0x4024，32/64-bit × hw 0/1，含 Rd 校验）也 0。**A 级**。
3. f1 也不是可见名字的简单哈希：对 28 个候选串（`get_token`/`sdi`/`/sdi/get_token`/`dc/rnd`/`ri/report`/`common_setting`/`mssdk`/`v04.10.05-ml-iOS`/`67765505`/`41.0.0`/`410017`/`1128`/`3019`/`inhouse`/`ml`/mode=2/3/组合/空串等）算 crc32、adler32、fnv1a32、fnv1_32、md5/sha1/sha256 前 4 字节（LE+BE）、murmur3_32(seed 0 与 0x9747b28c)，**无=f1 值**。**A 级**（否证）；正解仍未定 → U1。
4. **重大结论修正：MSSDK/metasec 组件实际上静态链接在 AwemeCore 内**（此前 task-7 判断「组件不在本 bundle」是误判——不是组件缺失，而是**端点/头名字符串被运行时解码/混淆**）。证据：22 个 `MS*`/`Bdms*` ObjC 类（312 方法，代码区间 0x7880000–0x7a10000）+ MSSDK 版本串 `v04.10.05-ml-iOS` 等 + 高熵混淆常量区（0x2a18f000–0x2a1a4000，503 个精确引用、235 个消费者函数）。**A 级**。
5. 端点明文零命中的根因同 4：`/sdi/get_token`、`/dc/rnd`、`/ri/report`、`/mscc/common_setting`、`lc_id`、`sdkid`、`full_update_version_code`、`bd_did`、`client_type`、`sdk_ver_code` 在 5 个二进制明文均 0 命中；而版本串 `v04.10.05-ml-iOS`(0x2a192a20) 恰是抓包 query `sdk_ver` 的值 → 组件在、字符串被保护。**A 级**（0 命中）+ **B 级**（运行时解码推断）。
6. 定位到 MSSDK/网络层字符串池（AwemeCore `__cstring` 合并池，0x2b342400–0x2b342b00）与一批**新头名/路径线索**：`X-Pluto@0x2b342714`、`X-BD-CLIENT-KEY@0x2b34271c`、`X-BD-KMSV@0x2b34272c`、`PAYLOAD_MD5@0x2b342736`、`x-bdms-ctrl@0x2b342804`、`x-t-zhg@0x2b342810`、`x-bdms-payload@0x2b342818`、`&cdi=%0.2f&sh=%s@0x2b3427b8`、`report_async@0x2b34279f`、`report_sync@0x2b18fa38`、`X-Neptune@0x2b342a07`、`dig.bdurl.net@0x2b342a66`、`X-Cylon@0x2b342af5`、`TNetworkManager@0x2ad69ef8`、`ml/dev/urandom`、`form-urlencoded`。注意该池是**多模块合并池**（旁边就是 MDL/TTNet/Heimdallr 的串），归属需逐条 xref 判读。**A 级**（位置/字节）。
7. 找到 MSSDK 侧「网络/上报层」C++ 函数簇并给出精确 xref 锚点：头部构造函数体 **0x7963b60**（引用 X-BD-CLIENT-KEY +0xac、X-BD-KMSV、PAYLOAD_MD5 +0x1e0、URL +0x74 区）；`report_async` 消费点 0x796d578（函数 0x796d50c）；`&cdi=%0.2f&sh=%s` 消费点 0x796d798（0x796d674）；`X-Neptune` 三处 0x7982788/0x79827f8/0x7982868；`X-Cylon` 0x79f9798（0x79f95d0）；`dig.bdurl.net` 0x79d8024（0x79d7d54，TTNet DNS 域前沿）。**A 级**（ADRP+ADD 字节级）。
8. **ObjC→MSSDK C++ core 的跨层调用链**（动态 hook 首选锚点）：`-[MSManagerML getReportRaw:customInfo:mode:]` IMP 0x7960360 → 0x7900b3c / 0x7900874；`-[MSManagerML postEventMessage:]` 0x7960078 → 0x78fc2d4 / 0x78fc404 / 0x78fc480 / 0x78d1588(×2)；`-[MSManagerML getFeatureHash:Body:]` 0x796074c → 0x78e9420；`-[MSManagerML report:toHost:]` 0x79601b0 → 0x7973c0c / 0x7c6c68c。**A 级**（BL 站点）。
9. f4/f6 加密算法**静态未定**，但候选集已收敛：CommonCrypto `_CCCrypt`/`_CCCryptor*` 有 6 个 BL 调用点（0x22f68b10、0x23727be4、0x253a993c、0x253a9b0c、0x26374ff4、0x28031850，全不在 MSSDK 区）；boringssl `_AES_*` 导入齐全但 **0 个 BL 直调**（间接/GOT）；`_CC_MD5` 16 点（最大簇是 `-[AWECFPanther headers]` multipart 头 MD5，与 MSSDK 无关）；MSSDK 代码区 **不含标准 AES/SM4 S-box 表**（标准 AES S-box 18 处、SM4 S-box 2 处都在别区）→ 自有实现/混淆层/VMP，需动态取。**A 级**（否证）/ **B 级**（候选）。
10. 任务 B 结论：**x-helios / x-medusa 在 5 个本地 Mach-O（ASCII + UTF-16LE，大小写）全部 0 命中**；而 `x-argus/x-gorgon/x-khronos/x-ladon/x-tython` 有明文（同一 cstring 簇 0x2b68a600–0x2b68a624）。抓包侧统计：1957 flows 里 **869 条**同时带 `x-helios`(恒 48 字符=36B b64)、`x-medusa`(596–1384 字符=447–1038B)、`x-argus/x-gorgon/x-khronos/x-ladon`，覆盖 mssdk/log/api3/webcast 等全部业务 host → 该家族是**全局请求签名管线**加的，不是 MSSDK 端点私有。0 命中说明其名字/生成器**不在本 5 文件内**（或运行时拼装），需按 §5 的区分实验定案。

---

## 1. 范围、方法、可复现脚本

### 1.1 本地 Mach-O 清单（`binary_analysis/static_f_macho_inventory.json`）

| 二进制 | 大小(B) | segs | secs | 备注 |
|---|---|---|---|---|
| AwemeCore | 1,036,201,232 | 5 | 121 | 有 LC_FUNCTION_STARTS；`__text` = 0x8000 + 0x283caa14 (675,064,340B)；`__TEXT` vmaddr=fileoff=0（VA==文件偏移，ASLR slide 外） |
| Aweme_stub | 276,192 | 6 | 38 | |
| boringssl | 1,272,208 | 3 | 14 | |
| isecgm | 445,792 | 3 | 26 | mbedTLS 2.1.12 国密 fork |
| nativeserver | 221,184 | 3 | 14 | |

- `ipa/app_bundle/` **没有** Frameworks/PlugIns 子目录；全 workspace 搜 `*.ipa`/`*.appex`/`*.dylib`/`Aweme.app` 无 Aweme 完整包（dongchedi/xiaohongshu 等其它项目产物除外）。
- 结论：task-8 描述的「主二进制 + Frameworks 23 + PlugIns 8」只有主二进制可扫；以下所有「全 bundle 0 命中」都是**对本地 5 个 Mach-O 成立**，不外推到完整 IPA。§5 给出补齐后的实验步骤。

### 1.2 本轮新增脚本（均可复跑；均在 `scripts/`）

| 脚本 | 作用 | 主要产物 |
|---|---|---|
| `static_f_scan.py` | `machos`（Mach-O 清单）/`consts`（raw + MOVZ/MOVK 常量扫描）/`strs`（锚点式 ASCII+UTF-16LE 头名扫描）/`xref`/`loads`（LC_LOAD_DYLIB 等）/`disasm`（VA 反汇编窗口） | `static_f_macho_inventory.json`、`static_f_const_hits.json`、`static_f_header_hits.json`、`static_f_load_commands.json` |
| `static_f_crypt_calls.py` | LC_SYMTAB+LC_DYSYMTAB+`__stubs` 建 stub→符号映射，numpy 全扫 36,258,779 条 BL，过滤密码学导入 stub，按函数/ObjC 标签归集 | `static_f_crypt_callsites.json/.txt` |
| `static_f_string_contexts.py` | 5 二进制 × 39 needle（ASCII+UTF-16LE）+ ±48B 上下文 | `static_f_string_contexts.json` |
| `static_f_constrefs.py` | 纯位运算解 ADRP + ADD/LDR，扫全 `__text` 找对指定 `__const` 区间的精确引用并按函数聚合 | `static_f_constrefs.json` |
| `static_e_xref.py`（复用，task-7 自建） | literal→data slot→code xref 两级，支持 `--tag` | `static_e_xrefs_f_body.json`、`_f_sdkver.json`、`_f_b64.json`、`_f_aesref.json`、`_f_mssdknet.json` |

> 方法学注记：`LC_FUNCTION_STARTS` 在本二进制上解析出的条目数与实际函数量不匹配（脚本 `static_b_awemecore_xref.parse_function_starts` 得到 5.59M 起点，明显过多，暗示该表被扩展/或解析约定不同）。**因此本文所有「函数起点」都同时给「引用点地址」（字节级可靠）与「最近可验证 prologue 的函数体起点」（人工核对，标 ✓）；未核对的只写「函数体约 0x…」。**

### 1.3 产物索引（本轮新增，`binary_analysis/`）

```
static_f_macho_inventory.json          # 5 个 Mach-O 结构
static_f_const_hits.json               # 0x40400844/0x40240624 扫描结果（全 0）
static_f_header_hits.json              # 头名/路径名全二进制扫描命中
static_f_load_commands.json            # AwemeCore 依赖（164 LC_LOAD_DYLIB）
static_f_crypto_imports.json           # 密码学导入符号分组
static_f_crypt_callsites.json/.txt     # 密码学导入的 BL 调用点→函数→ObjC 标签
static_f_string_contexts.json          # 39 个关键串 × 5 二进制的上下文
static_f_constrefs.json                # 混淆常量区的 503 精确引用 / 235 消费者
static_f_aes_tables_scan.json          # AES/SM4/Camellia 标准表位置
static_f_metasec_methods.txt           # MSSDK/metasec 22 类 312 方法全 dump
static_f_mssdk_component.json          # 本报告证据汇总（机器可读）
static_e_xrefs_f_sdkver.json           # 版本串 xref（25 处）
static_e_xrefs_f_b64.json              # base64 字母表 xref
static_e_xrefs_f_aesref.json           # AES/SM4 表代码引用
static_e_xrefs_f_body.json             # body 保护串（X-SS-STUB 等）xref
static_e_xrefs_f_mssdknet.json         # MSSDK 网络层串 xref（本轮新增，关键）
```

---

## 2. 任务 A：MSSDK 信封/加密编码器定位

### 2.1 常量扫描（目标：找到构造 f1 的代码）

目标值（task-7 实测信封字段）：

| 字段 | 值（十进制） | HEX | 小端字节 | 大端字节 |
|---|---|---|---|---|
| 请求 f1 | 1077938244 | 0x40400844 | `44 08 40 40` | `40 40 08 44` |
| 响应 f1 | 1076102692 | 0x40240624 | `24 06 24 40` | `40 24 06 24` |

扫描与结果（`static_f_const_hits.json`）：

| 方法 | 覆盖 | 结果 |
|---|---|---|
| raw `bytes.find`：LE32/LE64/BE32/BE64 × 2 值 | 5 个二进制全文件（1.03GB+） | **0 命中** |
| MOVZ/MOVK 立即数配对（16-bit 半字 0x0844/0x4040/0x0624/0x4024，32/64-bit × hw0/1，Rd 一致性校验） | AwemeCore `__text` 675MB，numpy 分块 | **0 命中** |

→ **A 级结论**：f1 的两个 magic 不是以立即数/常量字节形式硬编码在本 5 个二进制里的。可能形态：运行时解密/派生（混淆表）、由其它常量算术生成、或来自更外层组件（本 bundle 缺失）。
→ 区分实验见 U1。

### 2.2 f1 值是否来自可见名字的哈希？（否证）

对 28 个候选串集合 `{get_token, sdi, sdi/get_token, /sdi/get_token, dc/rnd, ri_report, /ri/report, common_setting, mscc, mssdk, v04.10.05-ml-iOS, 67765505, 41.0.0, 410017, 1128, 3019, inhouse, ml, mode=2, mode=3, "/mssdk", "mssdk.zijieapi.com", 空串, "a", "0", "1", "100", "1128", "3019"}` 计算：
crc32 / adler32 / fnv1a32 / fnv1_32 / md5[0:4] / sha1[0:4] / sha256[0:4]（各取 LE+BE）/ murmur3_32(seed=0) / murmur3_32(seed=0x9747b28c) → **无任何组合等于 0x40400844 或 0x40240624**。**A 级否证**（对上述候选集成立，不外推到任意输入）。
> 附注：结构上 req=0x40**40**0844、resp=0x40**24**0624 都是 `0x40??` 打头，更像「段标记 + 子标记」的魔数组合，而非哈希。

### 2.3 关键修正：MSSDK/metasec 组件在 AwemeCore 内（静态链接）

#### 2.3.1 ObjC 类清单（22 类 / 312 方法，`static_f_metasec_methods.txt`）

按 IMP 落在 0x7880000–0x7a10000 分桶（`headers/objc_methods.txt` 全量）：

| IMP 区间 | 类（方法数） |
|---|---|
| 0x788–0x78d | AWEMemoryGraphGenerateRequest(25)、AWEMemoryGraphGenerator(9) |
| 0x78d–0x792 | **MSSenManager(28)**、CmdItem(18)、**BdmsControlUtil(16)**、MSUSBHelper(9)、MSRenderHelper(6)、RegexMode(6)、MSAccessibilityNotifHelper(4) |
| 0x792–0x797 | **MSManagerML(29)**、ObjC_BlockHolder(18)、FetchDidBlockHolder(17)、MS_NetworkReachability(10)、MSBML(1) |
| 0x797–0x79c | **MSConfigML(68)**、MSVolumeHelper(17)、SwitchManagerBridge(12)、MSKunPeng(5)、MSSettingsLoader(1)、NSUserDefaults(MS)(1) |
| 0x79c–0x7a1 | **MSSmileSweet(18)**、MSKeyboardHelper(10)、UIApplication(MS_Swizzling)(2) |

旁证：`__objc_classname` 段内可检索到这些类名（如 `BdmsControlUtil@0x2f33b006`、`MSSenManager@0x2f33b030`、`MSManagerML@0x2f33b084+`、`MSKunPeng@0x2f33b0f5`、`MSSmileSweet@0x2f33b110`）——名称语义（MicroService/Sensor/Config/Keychain/Game/Volume…）符合 Metasec(MSSDK) 的 App 内 SDK 形态，`bd_guard`(AppGuard) 版本串同池出现。

> 该区间也混有 TTNet 静态库（例如 `dig.bdurl.net` DNS 串消费函数 0x79d7d54 就落在此区间内），因此**不能把 0x788–0x7a1 整体当成 MSSDK**；MSSDK 归属靠 ObjC 类 IMP 精确判定。

#### 2.3.2 MSSDK 版本串与代码引用（`static_e_xrefs_f_sdkver.json`）

| 串 | 字面量 VA | 段 | 代码引用点（func body + 偏移） |
|---|---|---|---|
| `v04.10.05-ml-iOS` | 0x2a192a20 | __TEXT,__const | 0x7919da0(func 0x7919a00+0x3a0)、0x7936990(0x7936204+0x78c)、0x7982ab8(0x7982a8c+0x2c)、0x79ddd00(0x79ddbb0+0x150)、0x79e2b74(0x79e08f4+0x2280) |
| `v04.10.05.02-bugfix-ml-iOS` | 0x2a191490 | __const | 0x78ed704(0x78ed57c+0x188)、0x78f30f4(0x78f2d8c+0x368)、0x796f838(0x796f810+0x28)、0x799db60(0x799d9d4+0x18c)、0x799dbe8(0x799dbc4+0x24)、0x79b3a50(0x79b2b7c+0xed4) |
| `bd_guard_15.2-BG2.8.2.4-tmp` | 0x2a192c40 | __const | 13 处：0x791aba4(0x791aae4+0xc0)、0x7939700(0x79396f4)、0x79440f8(0x7943de8+0x310)、0x794a69c(0x794a378+0x324)、0x7977234(0x79771ec+0x48)、0x7978b74(0x7978a60+0x114)、0x799dea8、0x79b4f24(0x79b4bb0+0x374)、0x79d2ad4(0x79d297c+0x158)、0x79dc84c(0x79dc2bc+0x590)、0x79ea424(0x79e92f0+0x1134)、0x7a06fac(0x7a063e8+0xbc4) |
| `rp_fail_record` | 0x2a191480 | __const | 0x79725a0(0x797253c+0x64) |

关键点：**抓包 query 里 `sdk_ver=v04.10.05-ml-iOS` 与这里的字面量完全一致** → 该串就是 MSSDK 的版本号，且其消费代码就在 0x78c–0x7a1 区间 → 端点/信封构造代码极可能同区（但明文路径串被保护）。

#### 2.3.3 高熵混淆常量区 0x2a18f000–0x2a1a4000（`static_f_constrefs.json`）

- 扫描：`ADRP` 指令 16,452,111 条 → 候选引用 517 → **精确引用 503**、涉及 **235 个函数**，全部落在 0x78c0000–0x7934xxx。
- 该区内容：大量 32B 步长高熵记录（如 0x2a1a23a0=`c2933b2832f34b7ea61b4ae268e873e0…`、0x2a1a23c0、0x2a1a23e0…），夹有明文 `v04.10.05-ml-iOS`、`v04.10.05.02-bugfix`、`bd_guard_15.2-BG2.8.2.4-tmp`、`rp_fail_record`、base64 字母表(0x2a1920e0)、小整数表(0x2a1929d0 `0b 00 11 00 17 00 1d 00 …`)，以及重复片段 `d889177fd8043becd3069f74ef`、`aceaffbf273d3d20abe0f58d370a3d30`。
- 消费者 Top（引用点计数/目标数）：0x792c768(40/38)、0x7922bb4(21/17)、0x792df60(15/15)、0x78d2b24(14/14)、0x78d70b0(13/13)、0x78f8b60(13/9)、0x78c7288(11/10)、0x78fbbf4(10/10)、0x78c8000(8/8)、0x78e52a0(8/6)、0x78f1aec(8/8)、0x79357ac(8/6)、0x792fc1c(7/7)。
- 反汇编核实：0x792c71c 附近函数体（含 0x792c768 引用点）是**逐字节/逐位取数 + 取模混合**的循环（`ldrb w11,[x1,w9,sxtw]`、`lsl/lsr` 位提取、`udiv/msub` 取余），邻接小函数是 `w*w<<2+4 %19`、`w/7`、`w*w+w+7 %0x51` 等模运算 helper → 判读为**表驱动解码/哈希混合器**，该常量区不是明文串表。
- **判读（B 级）**：MSSDK 的端点路径/头名/magic 常量极可能就在这个混淆区里被编码，由上述 235 个函数之一解码后使用。**A 级**：0x2a18f000–0x2a1a4000 的引用者全部在 0x78c–0x793 区间。

### 2.4 MSSDK 网络/上报层字符串池与 xref（`static_e_xrefs_f_mssdknet.json`，本轮新增关键证据）

AwemeCore `__cstring` 0x2b342400–0x2b342b00（**多模块合并池**，旁邻 MDL/TTNet 串），MSSDK 相关：

```
0x2b342714  X-Pluto              0x2b34271c  X-BD-CLIENT-KEY     0x2b34272c  X-BD-KMSV
0x2b342736  PAYLOAD_MD5          0x2b34279f  report_async          0x2b3427b8  &cdi=%0.2f&sh=%s
0x2b342804  x-bdms-ctrl          0x2b342810  x-t-zhg               0x2b342818  x-bdms-payload
0x2b34279f  report_async         0x2b18fa38  report_sync
0x2b342a07  X-Neptune            0x2b342a66  dig.bdurl.net          0x2b342af5  X-Cylon
0x2b3428xx  TNetworkManager(另见 0x2ad69ef8)   form-urlencoded     ml/dev/urandom
```

代码引用（`--data` 两级：literal→CFString slot→ADRP+LDR 代码位点；精确站点）：

| 串 | 代码引用站点 | 函数体（人工核对 prologue） | 判读 |
|---|---|---|---|
| X-BD-CLIENT-KEY | 0x7963bdc (adrp+add #0x71c) | **0x7963b60**（`stp x28,x27,[sp,#-0x60]!` 开头，✓） | MSSDK HTTP 头部构造：此处把 X-BD-CLIENT-KEY 传给 helper 0x7964194 |
| X-BD-KMSV | 0x7963c1c (+0x72c) | 同上（0x7963b60+0xbc） | 同函数继续装头部（KMS version 头） |
| PAYLOAD_MD5 | 0x7963d10 (+0x1e0) | 同上（0x7963b60+0x1e0） | 同函数写 PAYLOAD_MD5 头/字段 |
| X-Pluto | 0x7963a40 (+0x14)、0x7963ac4 (+0x70) | 0x7963a2c、0x7963a54（两个小函数，✓ prologue 未单核） | X-Pluto 头值组装（两分支） |
| report_async | 0x796d578 (+0x6c) | **0x796d50c**（✓） | 异步上报路径/文案 |
| &cdi=%0.2f&sh=%s | 0x796d798 (+0x124) | **0x796d674**（✓） | query 尾部拼装（cdi/sh 两参数） |
| X-Neptune | 0x7982788(+0x5c)、0x79827f8(+0x38)、0x7982868(+0x54) | 0x798272c / 0x79827c0 / 0x7982814（✓） | x-neptune 头值三处构造 |
| X-Cylon | 0x79f9798 (+0x1c8) | **0x79f95d0**（✓） | x-cylon 头值 |
| dig.bdurl.net | 0x79d8024 (+0x2d0) | **0x79d7d54**（✓） | TTNet DNS 域前沿（非 MSSDK 专属，同区混编） |
| X-SS-STUB | 0x12e54088 | 0x12e53fc8 | 只是把头名写进请求头字典（TTNet 策略），不生成值（详见 task-7 b13） |

**直接证据**：disasm 0x7963b60 段（`0x7963bd0-0x7963d18`）可见依次 `str` 头部键字面量 "X-BD-CLIENT-KEY"(@0x2b34271c) / "X-BD-KMSV"(@0x2b34272c) / "URL"(0x2b34230b) / "PAYLOAD_MD5"(0x2b342736)，中间调 0x7964194、0x79fb438、0x79fb1c0、0x7a07ca4、0x7964160/0x7964174/0x796417c 等 helper 生成/取头部值 → **这是 MSSDK 的请求头构造函数**，可作为动态 hook 抓「MSSDK 侧头集合」的首选。

**抓包对照（重要差异）**：mssdk/业务流量里出现的是 `x-argus/x-gorgon/x-khronos/x-ladon/x-helios/x-medusa`（另有 x-neptune 338 条、x-tt-encrypt-info 9 条），**没有**捕获到 `x-bdms-payload/x-bdms-ctrl/X-Pluto/X-BD-CLIENT-KEY/X-BD-KMSV` → 这些头可能只在其自有上报/长连接路径出现，或当前模式未启用。见 U8。

### 2.5 ObjC→C++ core 跨层调用链（动态 hook 锚点，A 级）

从 `headers/objc_methods.txt` 取 IMP，再 BL 反汇编列出目标（`static_f_crypt_callsites.json` 同源逻辑）：

| ObjC 方法 | IMP | 其 BL 到的 MSSDK core 函数（站点） | 语义判读（C 级） |
|---|---|---|---|
| `-[MSManagerML getReportRaw:customInfo:mode:]` | 0x7960360 | 0x7900b3c (0x79603b8)、0x7900874 (0x79604a8) | 生成「report raw」：构造上报原始数据，mode 参数对应 query `mode=` |
| `-[MSManagerML postEventMessage:]` | 0x7960078 | 0x78fc2d4 (0x79600bc)、0x78fc404 (0x79600c4)、0x78d1588 (0x7960104/0x7960144)、0x78fc480 (0x7960154/0x7960184) | 事件上报发送路径（0x78d1588 实为 `std::string(const char*)` 构造 helper，传入口串） |
| `-[MSManagerML getFeatureHash:Body:]` | 0x796074c | 0x78e9420 (0x79607ec) | 「feature hash / Body」：MSSDK 自己对 body 做特征哈希（与 x-ss-stub 的 MD5 不同层） |
| `-[MSManagerML report:toHost:]` | 0x79601b0 | 0x7973c0c (0x79602d8)、0x7c6c68c (0x79602c4) | 指定 host 上报（host 参数=字符串） |
| `-[MSConfigML initWithSDKID:SubAppID:License:Mode:]` | 0x797c49c | —（未展开） | SDK 初始化：SDKID/SubAppID/License/Mode → 对应 query `sdkid/aid/client_type/mode` |

> 注：0x78e9420 前缀是 C++ static-init guard（`ldarb`/`ldar`+`strb` 模式），真正 body 从 0x78e94xx 起；0x78fc2d4 同样先做 guard 与 `std::string`，主体在 0x78fc300+。

### 2.6 加密/编码候选（f4/f6 16B 对齐块加密的落点）

- 导入面（`static_f_crypto_imports.json`）：CommonCrypto `_CCCrypt/_CCCryptorCreate[WithMode]/_CCCryptorUpdate/_CCCryptorFinal/_CCCryptorRelease/_CCKeyDerivationPBKDF/_CCRandomGenerateBytes`；`_CC_MD5/_CC_SHA1/224/256/384/512/_CCHmac*`；boringssl `_AES_cbc_encrypt/_AES_encrypt/_AES_set_encrypt_key/_EVP_AEAD_*/_EVP_CIPHER_*` 等 166 个；isecgm 仅 `_OBJC_CLASS_$_IsecGM`（mbedtls 国密经 ObjC 调用，无 C 直链）。
- BL 调用点（33 个密码学 stub，命中 43 处）：`_CC_MD5` 16、`_CC_SHA256` 8、`_CCCrypt` 6、`_CCHmac` 4、`_CC_SHA1` 3。
  - `_CCCrypt`：0x22f68b10+0x18c、0x23727be4+0xe8、0x253a993c+0、0x253a9b0c+0x60、0x26374ff4+0x138、0x28031850+0x13c（均不在 0x78c–0x7a1）。
  - `_CC_MD5` 最大簇在 `-[AWECFPanther headers]`(0x26373ee4)：0x2637413c/_190/_1ac 三段式 + 0x2637433c 一次性 → multipart 头 MD5，**与 MSSDK 无关**。
  - `_AES_*` **0 个 BL 直调点**（经 GOT/函数指针，或全在别的二进制）。
- 标准算法表定位（`static_f_aes_tables_scan.json`）：AES S-box 16B ×18（首 0x2a1011a7）、逆 S-box ×12、Te0 ×1(@0x2a8ade30)、Rcon ×6、SM4 S-box ×2(@0x2a779b00/0x2a7a5d70)、Camellia 特征 ×2；其代码消费者集中在 0x6c7e000、0x95fb510、0xa82f148、0xd0e124c、0xd0e156c、0xd8bc12c、0xe8c1dd0（S-box）、0xe3ef718（Te0）、0xced01dc/0xced0440、0xd0e19e4/0xd0e2490/0xd0e32a4（SM4）→ **全部不在 MSSDK 代码区**。
- MSSDK 内的 base64 编码器候选（字母表 xref，`static_e_xrefs_f_b64.json`）：字母表副本 30 处；MSSDK 区 3 个函数消费：**0x7906128**（字母表 @0x2a1920e0；引用点 0x79061a4）、0x79cfc94（@0x2a2b60a0；0x79cfe7c）、0x7a04fd8（@0x2a2dd39；0x7a05080）。→ x-argus(4B)/x-helios(36B)/x-medusa(447–1038B) 均为 base64 值，这三个是「值编码」候选点（**B 级**）。
- 交叉否证：`_CCCrypt` 无调用点落在 MSSDK 区、标准 AES/SM4 表不在 MSSDK 区、boringssl AES 无 BL 直调 → **MSSDK 的 f4/f6 大概率不用系统标准 AES 实现**（自有/混淆/VMP 内实现），静态定位需要动态配合（见 §4 U4）。

### 2.7 端点路径构造点：明文 0 命中，候选 = 混淆区解码器

- 明文 0 命中（`static_f_header_hits.json` 与补充扫描）：`/sdi/get_token`、`/dc/rnd`、`/ri/report`、`/mscc/common_setting`、`lc_id`、`sdkid`、`subaid`、`bd_did`、`full_update_version_code`、`client_type`、`sdk_ver_code`、`region_type`(仅有无关 3 处)、`zijieapi`(0)。
- 命中的 `get_token` 25 处全是 passport 路由、`common_setting` 19 处全是 `eccs_common_settings`、`sdi` 120 处全是 `photoshop/isdigit` 类子串 → 都无关。
- **B 级结论**：路径串与 query 键由 MSSDK 自己的保护层解码生成（混淆区 + 235 消费者；或经 `x-metasec-*` 的 `bypass-mssdk` 配置切换）。候选解码器：0x792c71c 函数体（含 0x792c768）、0x7922bb4、0x792df60、0x78d2b24、0x78d70b0，以及 0x78d2918、0x7900b08、0x7900828。
- 区分实验：动态 hook 这些函数，dump 入参/出参内存，然后 `grep -a -e /sdi/get_token -e x-helios`（U2/U3）。

---

## 3. 任务 B：签名头名全 Mach-O 扫描

### 3.1 扫描方法

- 文件：本地 5 个 Mach-O 全量（见 §1.1）。
- needle：`x-helios,x-medusa,x-gorgon,x-argus,x-khronos,x-ladon,x-tython,x-ss-stub,x-tt-dt,metasec,secsdk,helios,medusa`（大小写）+ 相关锚点（`x-`,`X-`,`elios`,`edusa`,`etasec`,`ecsdk`,`get_token`,`common_setting`,`ri/report`,`ri_report`,`dc/rnd`,`dc_rnd`,`mscc`,`sdi`,`sdk_ver_code`,`region_type`,`inhouse`,`AppLog`,`MSSDK`,`mssdk`,`ticket-guard`,`service/2/app_log`,`device_sdk/stats_collect`）。
- 编码：ASCII 锚点窗口匹配 + **UTF-16LE** 直搜 needle；每 needle 最多 5 命中。
- 产物：`static_f_header_hits.json`（含上下文）+ `static_f_string_contexts.json`（±48B）。

### 3.2 结果表

| 文件 | 命中总数 | 头名类命中 | 说明 |
|---|---|---|---|
| AwemeCore | 342（按 needle 计数） | metasec 26、Metasec 26、mssdk 21、MSSDK 21、secsdk 5、SecSDK 5、x-argus 1、x-gorgon 1、x-khronos 1、x-ladon 1、x-tython 1、x-security-argus 3、x-tt-dt 1、x-ss-stub 2、X-SS-STUB 2、x-tt-encrypt-info 1、x-metasec-bp-body-compress 1、x-metasec-mode 2、x-metasec-bypass-mssdk 1、x-metasec-*-cost 若干、inhouse 39、AWESecurityMSSDKInitTask 2 | **x-helios/x-medusa = 0** |
| Aweme_stub | 0 | — | — |
| boringssl | 2 | 无（`isdigit`/`_isdigit` 含 `sdi` 假阳性） | — |
| isecgm | 0 | — | — |
| nativeserver | 0 | — | — |

补充（task-7 已有、本轮复核一致）：
- `x-argus/x-gorgon/x-khronos/x-ladon/x-tython` 明文各**仅 1 处**，全在 TTNet 头名簇 0x2b68a600–0x2b68a624（35 项头名集合构造器 0x12ECFB34），无第二处。
- `metasec` 26 处的语境：`x-metasec-bypass-mssdk`(0x2b3704fe)、`x-metasec-*` 计时键(0x2b68a1xx)、`x-metasec-mode`、`init_mssdk`(0x2b37a14d) 等 —— 属 **TTNet 侧对 MSSDK 的 bypass/计时集成**，不是 MSSDK 本体。
- MSSDK 本体另有 22 类 + 版本串 + 混淆区（§2.3），**与「头名 0 命中」并存**：说明 MSSDK 内部字符串被保护，而 TTNet 集成串是明文的。

### 3.3 抓包侧统计（`artifacts/flows_*.json`，1957 flows）

| 头 | 出现 flows | 值特征 |
|---|---|---|
| `x-argus` | 869 | 4B base64（`DaL6ag==` 等） |
| `x-gorgon` | 869 | 52 hex，首 2 字节 `8404` |
| `x-khronos` | 869 | unix 秒 |
| `x-ladon` | 869 | 4B 全零 base64 |
| `x-helios` | 869 | **恒 48 字符 base64 = 36B** |
| `x-medusa` | 869 | 596/616/636/852/872/892/1108/1128/1384 字符（447–1038B b64） |
| `x-neptune` | 338 | **恒定值 `-8\|50:51:59:10:11:30:40:47:49:39:12:19:17`** |
| `x-tt-encrypt-info` | 9 | `"1"` |

- 869 条同现的 6 头家族覆盖 mssdk.zijieapi.com / mssdk3-normal-lq / api3-normal* / log0-misc* / webcast3* / klink 等**所有业务 host** → 是**全局签名管线**（TTNet request filter / security header 注入）加的，不是 MSSDK 端点独有。这也是为什么「按 MSSDK 找 x-helios」会走空。
- `x-neptune` 恒定值（同 session）说明它来自 App 侧某个一次性计算的常量表（tz offset + 13 个数字），而 AwemeCore 里确有 `X-Neptune`(0x2b342a07) 与三处构造引用（0x798272c/0x79827c0/0x7982814）。

### 3.4 判定（可证伪，按优先级）

| # | 假设 | 支持证据 | 反证/待验证 | 判定 |
|---|---|---|---|---|
| H1 | x-helios/x-medusa 由**本 bundle 缺失的二进制**（完整 IPA 的 Frameworks/PlugIns 内动态库）生成 | 5 个本地 Mach-O ASCII+UTF-16LE 全 0；同族的 argus/gorgon/khronos/ladon 却有明文 | 未拿到完整 IPA，无法直接验 | **最可能（B）** |
| H2 | 在本进程内由**运行时拼装/解密**的字符串生成（名字被拆/编码在混淆区） | MSSDK 端点串同样 0 命中、混淆区存在 235 个解码消费者；x-argus 值生成同理无明文字面 | 需要动态 hook 抓解码输出 | 可能（B） |
| H3 | 服务端下发/透传 | 若透传则请求头值应逐次复用/与响应相关 | x-helios 每请求变、36B=4B+32B 结构像本地签名（ts+HMAC-SHA256） | **不成立（C 否证倾向）** |

---

## 4. 交给动态侧：hook 清单与实验（可直接用于 Frida Interceptor）

### 4.1 地址换算

- AwemeCore `__TEXT` 段 vmaddr=fileoff=0、`__DATA` vmaddr=fileoff=0x31E00000（836,665,344）→ **文件偏移 == 静态 VA**。
- 运行时地址 = AwemeCore 模块基址（slide）+ 静态 VA。Frida 里对主二进制可直接 `Module.getBaseAddress("AwemeCore")` 或 `Process.getModuleByName("AwemeCore")`；对已导出符号以外地址用 `base.add(VA)`。
- ObjC 方法可直接 `ObjC.classes.MSManagerML` 不存在（无 ObjC bridge 的魔改 agent 环境按项目规则用 runtime C API 或 interceptor 打 IMP 地址）。

### 4.2 第一优先（抓 f4/上报 payload 与 header）

| 目标 | 地址 | ABI 提示 | 期望输出 |
|---|---|---|---|
| `-[MSManagerML getReportRaw:customInfo:mode:]` | 0x7960360 | x0=self, x1=arg1, x2=arg2(mode), 返回 NSData/NSString* | **f4 明文潜候选**（report raw）+ mode 值 → 对照 query `mode=2/3` |
| `-[MSManagerML postEventMessage:]` | 0x7960078 | x0=self, x1=事件对象 | 事件→core(0x78fc2d4 等) 的入参；确认 envelope 组装 |
| `-[MSManagerML getFeatureHash:Body:]` | 0x796074c | x1=featureName, x2=body | MSSDK 自身 body 哈希值（与 x-ss-stub 对照） |
| `-[MSManagerML report:toHost:]` | 0x79601b0 | x1=report, x2=host | host 串 + report 数据（**host 串可验证是否 `mssdk.zijieapi.com`**） |
| MSSDK header 构造 | **0x7963b60** | C++，自 sp 取参；x0..x3 变参 | dump 头部键名（期望 X-BD-CLIENT-KEY/X-BD-KMSV/PAYLOAD_MD5/X-Pluto/URL），验证 §2.4 |
| feature-hash core | 0x78e9420（主体 >0x78e948c） | x0.. | 输入 buffer/输出 32B 摘要 → 算法候选（MD5/SHA256/自定义） |
| report build core | 0x78fc2d4（主体 >0x78fc300） | x0.. | 上报数据组装（是否出现 16B 对齐密文） |

### 4.3 第二优先（抓编码器/解码器拿到明文端点与头名）

| 目标 | 地址 | 期望 |
|---|---|---|
| base64 编码器（MSSDK） | 0x7906128 / 0x79cfc94 / 0x7a04fd8 | 若其中某处产出 36B→48 字符，则抓其入参（可能是 x-helios 的原文）|
| 混淆区解码器 | 0x792c71c 函数体（引用点 0x792c768）、0x7922bb4、0x792df60、0x78d2b24、0x78d70b0 | dump 入参/出参 buffer，`grep /sdi/get_token|x-helios|/ri/report` |
| 版本串聚合函数 | 0x7919a00（+0x3a0 引用 `v04.10.05-ml-iOS`） | 返回 SDK 版本/环境字典 → 验证 `sdk_ver` 来源 |
| 网络层入口 | 0x796d50c（report_async）、0x796d674（`&cdi=&sh=`） | 上报请求组装与 query 拼接 |
| 头加密/加密开关 | `_CCCrypt` 6 站点 + `[IsecGM ...]` 类调用 | 若 f4 密文经过这里，可截获 key/iv 入参（`CCCrypt` 参数：op,alg,options,key,kLen,iv,data,dLen,out,outLen） |

### 4.4 采集后判定标准

1. 若 hook `getReportRaw`/`report:toHost:` 抓到含 `/ri/report` 或 protobuf 头 `08 c4 90 80 82 04` 的数据 → task-7 的信封 f1/f5 生成点就在其调用链上，向下单步（或 hook 0x7900b3c/0x7900874 的返回）。
2. 若 base64 编码器之一在 x-helios/x-medusa 值处被调用且入参 36B/447+B → 二者是本机生成，随后对入参做 `md5/sha256/hmac` 比对，可判算法。
3. 若所有 hook 都没命中，在模块列表里核 `AwemeCore` 之外的可执行模块（`Process.enumerateModules()` 过滤含 `sec`/`ms`/`helios`/`medusa`/`ttnet` 的路径），直接对候选模块做字符串扫描（x-helios/x-medusa）→ 支持 H1。

---

## 5. 未解清单（U1–U10）与区分实验

| # | 未解 | 已知锚点 | 区分实验 |
|---|---|---|---|
| U1 | f1 = 0x40400844 / 0x40240624 的构造点 | 两个值不在 5 二进制任何字节/立即数 | 动态 hook §4.2 链路，抓 protobuf 前 14B；或在 235 个解码器输出里搜 `44 08 40 40`（大小端+变体） |
| U2 | MSSDK 端点路径/query 键的明文位置 | 明文 0 命中；混淆区 0x2a18f000–0x2a1a4000 | hook 解码器 + grep `/sdi/get_token`、`common_setting`、`lc_id`、`sdk_ver_code` |
| U3 | x-helios/x-medusa/x-argus 值生成函数与算法 | 36B/447+B/4B base64；base64 候选 0x7906128/0x79cfc94/0x7a04fd8；头名明文 0 命中 | 按 §4.3/§4.4；或对完整 IPA Frameworks 重跑本扫描（H1） |
| U4 | f4/f6 加密算法/密钥/IV | 16B 对齐、非 ECB、entropy 7.8–7.97；CCCrypt 6 点、boringssl AES 0 BL、标准表不在 MSSDK 区 | hook CCCrypt/IsecGM + 抓 key/iv；若为空 → MSSDK 自有实现（动态 dump 或 unidbg 侧 trace） |
| U5 | 混淆区 0x2a18f000–0x2a1a4000 数据结构 | 32B 步长记录、503 引用、235 函数、混合明文版本串 | 动态 hook 0x792c71c/0x7922bb4 抓「编码前明文」；静态：对 235 函数做调用图聚合（自建脚本可扩展） |
| U6 | 缺 Frameworks/PlugIns（23+8）无法扫 | 本地仅 5 文件；H1 | 拿到完整 IPA 后：`static_f_scan.py strs --bin <每 dylib/appex>` 重扫 + `loads` 复核依赖 |
| U7 | X-BD-KMSV / WVP / PAYLOAD_MD5 / X-Pluto 语义 | 字符串池 + 0x7963b60 头部构造 | hook 0x7963b60 抓真实键值；与 ticket-guard/App Attest/KMS 响应做对照 |
| U8 | x-bdms-payload/x-bdms-ctrl 未出现在已抓流量 | 字符串池 + CFString slot（0x3442b498/0x3442b4b8/0x3442b4d8） | 全量 flows grep（已做：0 命中）→ 抓其他模式流量（如开启某实验/长连接/上报失败重试）再核；或用 slot 做动态写 watch |
| U9 | `-[MSManagerML getFeatureHash:Body:]` 的哈希算法 | 0x78e9420 主体未细读 | 静态：反汇编 0x78e948c+ 找压缩函数常量（MD5 IV 67452301…/SHA256 IV）；动态：hook 输入输出对拍 |
| U10 | 0x12ECFB34（35 项头名集合）与 MSSDK 的关系 | 唯一 caller 0x12EE5480（TTNet 策略注册） | 动态 hook 0x12ECFB34 看注册的头名集合是否含 x-helios/x-medusa（若含，则该表由配置/解码填充） |

---

## 6. 复现命令（PowerShell，项目根 `projects/douyin_41_0_0`）

```powershell
$py = "../../.venv/Scripts/python.exe"
# 1) Mach-O 清单
& $py scripts/static_f_scan.py machos
# 2) f1 常量扫描（raw + movz/movk）
& $py scripts/static_f_scan.py consts --bin ipa/app_bundle/AwemeCore --values 1077938244,1076102692
# 3) 头名全二进制扫描（ASCII+UTF-16LE）
& $py scripts/static_f_scan.py strs --bin ipa/app_bundle/AwemeCore --out binary_analysis/static_f_header_hits.json
# 4) 依赖清单
& $py scripts/static_f_scan.py loads --bin ipa/app_bundle/AwemeCore
# 5) 密码学导入调用点
& $py scripts/static_f_crypt_calls.py --bin ipa/app_bundle/AwemeCore
# 6) 关键串上下文（39 needle × 5 二进制）
& $py scripts/static_f_string_contexts.py
# 7) 混淆常量区精确引用（ADRP/ADD/LDR）
& $py scripts/static_f_constrefs.py --bin ipa/app_bundle/AwemeCore --lo 0x2a18f000 --hi 0x2a1a5000
# 8) MSSDK 网络字符串 xref
& $py scripts/static_e_xref.py --tag f_mssdknet --data `
    --strings "x-bdms-payload,x-bdms-ctrl,X-Pluto,X-BD-CLIENT-KEY,PAYLOAD_MD5,TNetworkManager,report_async,report_sync,dig.bdurl.net,ml/dev/urandom,X-Neptune,X-Cylon,x-t-zhg,&cdi=%0.2f,form-urlencoded" `
    --max-per-str 2
# 9) 反汇编窗口
& $py scripts/static_f_scan.py disasm --bin ipa/app_bundle/AwemeCore --va 0x7963b60 --n 140
```

---

## 7. 边界与证据强度声明

- **A 级（字节/地址实证）**：5 二进制清单与依赖；f1 常量 0 命中（raw+MOVZ/MOVK）；x-helios/x-medusa 全 0 命中（ASCII+UTF-16LE）；MSSDK 22 类与 312 方法；版本串 VA 与 25 处代码引用；混淆区 503 引用/235 函数；字符串池 VA 与 xref 站点；ObjC→core BL 调用链；`_CCCrypt` 6 处 / `_CC_MD5` 16 处调用点；AES/SM4 标准表位置与消费者。
- **B 级（多路交叉推断）**：混淆区=MSSDK 保护层数据；路径串运行时解码；base64 编码器候选；x-helios/x-medusa 归属 H1/H2。
- **C 级（单路线索）**：各 core 函数语义（getReportRaw/0x7963b60/0x78e9420 的具体数据格式）；X-BD-KMSV/WVP 语义。
- **未做/限制**：未获得完整 IPA/Frameworks；未连接设备/未动态验证；`LC_FUNCTION_STARTS` 归属不可靠处已标注「近似」；PB 信封的语义映射（f3 命令号等）沿用 task-7 结论，未在本任务重复验证。
- 本报告不改变 task-7 的报文事实（f1/f2/f3/f4/f5、resp f5/f6/f7/f8、x-ss-stub=MD5(body)、tc 容器链），仅在「组件归属」上做了修正并给出可动态验证的落点。
