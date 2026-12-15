# TC_WHITEBOX — TikTok 43.8.0 tc-data 加密白盒（零真机）v2 终稿

> 目标：把 TikTok 43.8.0 `-[NSData bd_dataByDecorated]`（tc-data）还原成纯 Python 实现，用于设备注册链 body 加密。
> 本文件 = 2026-10-18 专项（离线静态 + 设备只读会话 R1/R2/R3/R5/R6/R7/R8）**结构级终稿 v2**：
> **结构/长度/确定性/时间源已全部闭合到字节级；密码学布局（标准 AES + 标准 SHA-512 + 自定义 IV 迹象）已定位；
> 剩余唯一硬缺口 = AES 密钥 & SHA-512 派生链（已有明确、低风险的抓取方案）。**
>
> 产物边界：只读设备（attach-only、无 spawn、无网络请求）；新增文件只落
> `artifacts/tc_whitebox*`、`scripts/tc_whitebox*`、`docs/TC_WHITEBOX.md`。

---

## 0. TL;DR（10 条硬结论）

1. **布局**：`out = TAG6 || ENV96 || CT`。`TAG6 = 74 63 05 10 00 00`；`ENV96 = ENV32(秒) || ENV64(秒,输入)`；`CT` = PKCS7 风格 16B 分块密文。
2. **长度律**（实测 160/160 命中）：`len(out) = 6 + 96 + 16*(n//16) + 16`；n=0 → 设备返回 nil。
3. **确定性**：`out = f(input, 当前 Unix 秒)`。同秒内任意调用/任意输入 → 输出逐字节相同；跨秒必变。
4. **时间源 = `gettimeofday`**（不是 NSDate/clock_gettime/time/mach_absolute_time）。
   `Interceptor.attach` + onLeave 改写 `tv_sec` 到旧秒 → **逐字节复现上一 boot（pid 52128）的输出**。
5. ⇒ **输出不含 boot/launch/session 级 secret**；r2 代码区每次启动重排地址，但**代码字节完全一致，仅整体平移**
   （本 boot `delta = +0x1FFC000`，impl 0x121487D28→0x123483D28 逐字节比对实证）。
6. **密码学资产已定位（数据区跨 launch 地址稳定）**：
   - 标准 **AES S-box** @ `0x10775964A`（+ rcon 11B + 标准逆 S 盒 + T 表族；R5/R7 dump 已落盘）
   - 标准 **SHA-512 K[80]** @ `0x107705D80`；**SHA-512 IV 字 0..6 标准** @ `0x107705D48`（第 8 字不紧邻 → 疑似自定义 IV）
   - **AES T-table 轮函数片段** @ 旧 `0x126B0DFB0` → 本 boot `0x128B09FB0`（字节跨 boot 一致，已验证）
7. **AES 轮函数形状**（`and w,#0xff; ldr w,[xT,w,uxtw #2] ×4; eor; eor w14`）= 标准 AES 加密轮（Te0..Te3 + 轮密钥 w14）。
8. **r2 路径上的时间调用点**：`0x1295F7B28`（R6 由 `gettimeofday.lr` 直接捕获，位于 r2 时间助手 `0x1295F7B00` 内）。
9. **纯 Python 结构级实现已交付**（`scripts/tc_whitebox_tc.py`，162 组设备 oracle 样本全量对拍通过）；
   **字节级尚差 AES key + SHA-512 派生链**（下一步方案见 §8，已设计成 1 次 ≤3 分钟设备会话）。
10. ~~**未解异常**~~ **已结案**：时间量化 = **只取整秒**（R11 P3 冻结 `S*1000+100` vs `S*1000+900`
    → 输出完全相同；`S+1` → 不同）。dev5 相邻两秒 ENV32 相同是**采样边界竞态**（调用在 S.95 执行、
    调用后取时间记录成 S+1），非算法异常。
11. **AES 负结果（R12）**：AES T-table 轮片段在本 launch 地址 `0x12A015FB0` 严格比对通过，
    但 attach 后调 tc（hello/z16，冻结秒）**0 hits** ⇒ **该 AES 片段不在 tc 路径上**（属 App 其它组件），
    "tc=AES" 假设减弱；tc 密码本体仍未定位（下一步见 §8）。
12. **S1 决定性突破（R13, stub→外部函数解析）**：tc 的 OLLVM 核心外部依赖只有
    **`srand` / `rand` / `time` / `_platform_memmove` / `dispatch_once`**；impl 直接依赖
    `malloc` / `free` / objc retain 系列。**没有任何外部 crypto API**
    （无 `CC_SHA512*`/`CCCrypt*`/`aes_*`/`SecRandomCopyBytes`）⇒ 密码学（若有）全在 r2 自研代码内。
13. **S2 归属判定（R16–R18，结论修正版）**：
    - `srand` 的 seed 来自 **`time()`（真实时间）**，与 `gettimeofday` 冻结无关；
    - **但 rand/srand 不影响 tc 输出**：R18-H4 只冻结 `gettimeofday` 到历史秒 S=1792318285，
      在真实时间完全不同（≈+300s）的情况下输出与 dev2 当时真实采集**逐字节相同**（rand 流必然不同）；
      R18-H3 只冻结 `time()` → 输出不同（无效路径）。
    - **gettimeofday 的整秒是唯一决定变量** ⇒ 可对**任意历史秒**做逐字节复现 oracle。
    - 工具链教训：`s2attach()` 会 `detachTimeHooks()`、误拆先装的 freeze（R15/R16/R17 的
      "同冻结秒输出不同"即此 bug；R18 用独立 hook 复采修正）。
    - **R25/R26 修正上一条**：R16 的"seed=真实时间"是 freeze 被 s2attach 拆掉的假象；
      R26 用合并版 `freezepts()`（同时装 freeze + 抓点）实测：**srand seed == 冻结秒**
      （0x6AD49B4D == 1792318285），且输出复现 dev2 历史样本。
14. **★★ENV32 完全还原（R25/R26，字节级定论）**：
    - `ENV32（out[6:38]，32B）` = **Apple libc `rand()`（Park-Miller: `x=16807·x mod (2^31-1)`，
      seed==0→123459876）连续 32 次返回值的低字节**：`ENV32[i] = rand_i & 0xFF`。
    - `seed = time(NULL)` 的 **Unix 整秒**（可用 gettimeofday/time 冻结精确控制）。
    - 设备证据（dev26，冻结 S=1792318285）：`srand` seed 捕获 = S；32 个 `rand()` 返回值与
      Park-Miller(seed) **32/32 一致**；`loop_exit buf32 == out[6:38]` 逐字节；输出复现 dev2 历史样本。
    - 公式已在**全部 146 组带秒样本**上复算通过：85 精确 + 61 经 ±1/±2s 采样边界修正、0 失败。
    - 纯 Python：`scripts/tc_whitebox_tc.py::env32_rand(second)`（已内置）。
15. **~~尚余缺口~~（已闭合，见 16）**：`ENV64（out[38:102]，64B）` 与 `CT（out[102:]）` 生成式已由 A-full 还原。
16. **★★★ A-FINAL：tc 加密完整还原（零真机，2026-10-18 19:30）**：
    - **最终密码 = AES（4×T-table 实现），位于 r2 自研代码 + r2 数据区表**（0x121493630 起：Te0/Te1/Te2/Te3 查表 + `str w14,[x9,#0x10]!` 轮输出，带混淆地址修正 x12）。
      这解释了 R12 在 App 主二进制 AES 片段 0 命中——那是**另一份拷贝**。
    - 完整链条：`ENV32=Park-Miller rand×32 低字节（seed=Unix 秒）→ SHA-512(ENV32) 派生 key/IV → SHA-512(input) → AES(T-table) 加密/封装 → 6B 头 + ENV32(32B) + ENV64(64B) + CT(16*(n//16)+16B)`；n==0 → nil。
    - **实现方式：Unicorn ARM64 仿真 r2 代码**（旧 boot 地址空间 + 离线 dump 的代码/数据页；malloc/free/memmove/memset/rand/time/srand/dispatch_once/objc 用 Python 模型；SHA-512 用 hashlib 短路）——
      `scripts/tc_whitebox_pure.py::tc_encrypt_pure(data, sec)`，**不连接设备**。
    - **验证**：设备 oracle 完整 134B **逐字节一致**（`MATCH: True`）；自测 **19/19**（n=1,7,15,16,17,25,31,32,33,47,48,49,63,64,65,96,100,1024,1896）+ n=0→None。
    - 关键设备证据：R25/R26（rand 32/32、ENV32、srand=冻结秒）、R28（5 槽补全闭包 1829→2705 指令）、R30/31/32（r2 表页/AES T-table 页）、dev24（分发器 trace 对拍）。
    - 数据资产：`artifacts/tc_whitebox_r2data/`（11 页烘焙旧 boot 地址空间）。
17. **★ Lead 独立验收（2026-10-18 19:28，`artifacts/tc_pure_acceptance.json`）**：
    - **148/148 逐字节一致（mismatch=0）**：150 个可用样本中 148 个有效对拍（ENV32 反查真实秒），
      其余 2 组历史 n=0/134B 记录为**簿记异常**（单列 `n0_edge`，不计入）。
    - **空输入边界（设备实测，`artifacts/tc_empty_probe_20261018_192824.json`）**：设备空输入返回
      **`invalid size`（非合法输出）** ⇒ 纯实现 `tc_encrypt_pure(b"", sec) → None` 行为正确。
    - **跨版本限制**：纯实现绑定 TikTok 43.8.0 的 r2 代码/数据页（`tc_whitebox_r2data/`），
      跨版本/跨 App 更新需重新 dump 对应页；实现本身无设备依赖。
18. **★★ 服务端接受纯算 tc（2026-10-18 19:29，`artifacts/register_run_20261018_192902.json`）**：
    - 虚拟身份（iPhone13,2/US、无 cookie）+ 族 A TLS1.3/h2 + 纯算四头 + `tc_encrypt_pure(body, sec=1792322941)`
      （`body_cipher=790B / prof_cipher=598B`，纯离线生成）→ **REGISTER HTTP 200 / 55B 业务 JSON**
      `{"server_time":1792322943,"device_id":0,"install_id":0}`；
    - 服务端成功解密/接受纯实现 tc body（否则会报解密失败）；**did=0 属环境/风险门，与 tc 无关**。
    - ⇒ 「零真机 tc」已接入真实注册链路并被服务端接受；task-1 完结（Lead 标 completed rev4）。

---

## 1. 结构模型（字节级）

| 偏移 | 长度 | 内容 | 证据 |
|---|---|---|---|
| 0 | 6 | `74 63 05 10 00 00`（"tc"+ver 0x05+0x10+0x0000） | 162/162 设备样本 |
| 6 | 32 | **ENV32**：同秒内对任意输入完全相同；跨秒变 | dev2 E1 同秒 11 输入全等；dev2 E2 秒扫；dev6 P4 冻结秒 |
| 38 | 64 | **ENV64**：同秒随输入变，同输入跨秒也变 ⇒ G(秒, 输入) | dev2 E1 同秒 11 输入在 [32,96) 全不同；z16 sec285/286 不同 |
| 102 | 16k | **CT**：16B 分块密文，长度 `16*(n//16)+16` | dev2 E3 长度序列 16/16 命中 |

* 分组模式排除：非 ECB（同秒同长不同明文的填充块不相等）、非"输入无关 keystream"流密码
  （同秒同长 z16 vs aa16 的 CT XOR ≠ 明文 XOR）⇒ 与 CBC/链式分组一致。
* n=0 → `bd_dataByDecorated` 返回 nil。

**纯 Python 结构级实现**：`scripts/tc_whitebox_tc.py`
（`tc_encrypt_structural` / `tc_encrypt_pool` / `parse_tc`；`validate` 全量对拍，`demo` 演示）。

**验证统计（162 组设备 oracle + 12 组真实 pairset）**：
tag 162/162；`(len-6)%16==0` 162/162；长度律 160/160（n>0）；同秒重复调用 20 组去重后 20/20 只有 1 种输出；
同秒不同输入 ENV32 100% 一致；72 个不同秒的 ENV32（相邻秒重复为采样竞态，见 §9）。

---

## 2. 确定性 & 时间源（本轮最大突破）

### 2.1 实验链

| 实验 | 方法 | 结果 |
|---|---|---|
| 秒级确定性 | 同输入多调用 + 60 秒秒扫（dev1/dev2/dev5） | 输出只随 Unix 秒变；同秒逐字节相同 |
| 时间源候选计数 | `Interceptor.attach` 计数 gettimeofday/clock_gettime/time/mach_absolute_time/CFAbsoluteTimeGetCurrent/NSDate×2（dev5） | `gettimeofday` 在 tc 调用期间被调用；`clock_gettime_nsec_np` 计数高但无关 |
| 时间源冻结 | `attach(gettimeofday)+onLeave` 改写 tv_sec（**不用 replace**） | 冻结到 **1792318285/286** → 输出与 pid 52128 那次 boot 的输出**逐字节相同** |
| 跨 launch 一致 | 新 pid 61568（r2 布局重排）复现旧 boot 输出 | 逐字节相同 ⇒ 无 boot/session secret |
| 固定秒受控采样 | 冻结 1600000001 对 gzip('a')/gzip('b') 各 3 次（dev6 P4） | 各 3 次完全相同；ENV32 相同、全输出不同 |
| 固定秒 batch | 冻结 1600000002 采 5 组输入 + hello 重复（dev7 P3） | hello 两次完全相同 |

### 2.2 r2 时间调用点（静态+动态互证）

* 动态：`gettimeofday` onEnter 的 `lr` 有 3 个不同值，其中 **`0x1295F7B28` 落在 r2 区**（其余为 CoreFoundation/libsystem_c）。
* 静态（R7 dump 0x1295F6000 窗口）：
  - 时间助手函数入口 **`0x1295F7B00`**（prologue `stp x29,x30,[sp,#-0x40]...`），`bl 0x12A3CCDEC`（gettimeofday 跳板）后读取栈上 `timeval`（`[sp]=tv_sec, [sp+8]=tv_usec`），
    再用 `0x20C49BA5E353F7CF`（÷1000 magic）做 ms 取整/换算并调用 `0x12A3CE73C`。
  - ⇒ tc 路径上存在 "gettimeofday → 秒/毫秒换算" 的助手；ENV32=F(秒) 的派生入口就在其调用链上游。
* 另：旧 boot 静态发现的 `0x121487DE8` = `[NSDate timeIntervalSince1970] * 1000.0`（常数 d1@0x10514BD20=1000.0），
  但 replace 该 selector **不影响 tc 输出** ⇒ 不是 tc 的时间源（可能是相邻 bd_ 功能的助手）。

---

## 3. 设备侧方法语义全表（本 boot pid 61568）

| selector | IMP | 语义 |
|---|---|---|
| `bd_dataByDecorated` | 0x123483D1C | 别名 thunk → `bd_dataByRandom` |
| `bd_dataByRandom` | **0x123483D28** | **真实 tc 加密实现**（r2 解密区 r-x；OLLVM/共享桩风格） |
| `bd_packedData` | 0x12357EE70 | 非 tc：25B→68B 无 `7463` 头（codec/packer） |
| `bd_unpackedData` | 0x12357EBC0 | 对 tc 密文返回 nil |
| `bd_packedDataWithSeedData:` / `String:` | 0x12357EF68 / 0x12357EF18 | 确定性 32B 输出（keyed 摘要/pack，与 tc 无关；seed 只用前 16B） |
| `bd_unpackedDataWithSeedData:method:` / `String:` | 0x12357ECB4 / 0x12357EC60 | method=3 对 134B 输入回 134B 变换（codec 反函数族） |

⇒ **tc 无定种子/可控 RNG 版本**；但**按秒确定性**等价提供可复现 oracle（同秒成对即可）。

GOT/selref 解析（`tc_whitebox_selectors.json`）：`bd_dataByRandom`、`timeIntervalSince1970`、`length`、`bytes`、
`dataWithBytesNoCopy:length:`、`stringForKey:`、`stringWithCString:encoding:`、`cacheModel`、
`logWithEvent:params:`、`customUserDefault`；0x106559650/658 = r2 代码指针 GOT 槽（旧 boot → 0x121494DD4/E18）。

---

## 4. 静态分析（离线）

### 4.1 r2 区性质

* 非 Mach-O module（`findModuleByAddress` 不认），**每 launch 内部布局重排**，但**代码字节完全一致，仅整体平移**
  （本 boot delta=+0x1FFC000；旧 impl 0x121487D28 的 64B 与新 impl 0x123483D28 逐字节相同）。
* 全 **r-x**（无 RWX）：启动期从加密段解密到只读可执行页。
* 本 boot 关键地标：

| 地标 | 地址（本 boot） |
|---|---|
| `bd_dataByRandom` 实现 | 0x123483D28 |
| **AES T-table 轮片段** | **0x128B09FB0**（旧 0x126B0DFB0+delta，字节一致） |
| r2 gettimeofday 调用点 / 时间助手 | 0x1295F7B28 / 0x1295F7B00 |
| OLLVM 核心 | 旧 0x121494D4C（本 boot 需 +delta 定位；CFG 659 指令已重建） |
| AES S-box / rcon / 逆 S 盒 | 0x10775964A / +256 / 0x107759755 |
| SHA-512 K[80] / IV(w0..w6) | 0x107705D80 / 0x107705D48 |
| 数据区（跨 launch 稳定） | rw- 0x107148000(0x3D8C000)、0x102ED4000(0x17BC000)、r-- 0x12A3E4000(0x2564000) 等 |

### 4.2 混淆风格（impl / OLLVM 核心）

* 入口 52 指令，11 个直接 callee：`[self length]`/`[self bytes]` selector thunk、参数装载桩、
  **共享 prologue 桩**（`bl 0x126AE6DB0` 存 x20-x22 后 ret）、**共享 epilogue 桩**（`b 0x126AEF020`）、
  `0x121494D4C` OLLVM 核心（opaque predicate + MBA 位运算链 + `br` 到 GOT 代码指针槽）。
* OLLVM 核心 CFG（659 指令，含两轮 in-dump callee 闭包）：GOT 代码指针槽链
  **0x106559630..0x106559688**（旧 boot 偏移）——**读这些槽即可恢复 CFF 跳转目标表**（下步去平坦化关键）；
  另有 3 个 out-of-dump callee（0x121BDAC58、0x1283D06CC/0x0B4C/0x1D7C/0x1E90/0x2A48/0x324C/0x3D8C）。
  产物：`artifacts/tc_whitebox_cfg_entry.json`、`artifacts/tc_whitebox_ollvm_cfg.json`。

### 4.3 密码学资产（正/负证据）

* **正**：AES 标准 S-box + rcon + 逆 S 盒 + 旋转 Te 表数据（R5 dump 头部 `63c6a5637cf8847c…` = 标准 Te0 右旋 1 字节）；
  AES 轮函数片段（4 表查表 + XOR 轮密钥 + 字节状态推进）；SHA-512 标准 K 80×8B 与标准 IV 字 0..6。
* **负**：850KB r2 代码 dump + 首 16MB r-x 区扫描中 **0 命中** AES/SHA/SM3/MD5 常量 ⇒ 表都在
  **数据区**（已定位，见上），代码不内嵌常量。
* 结合"标准 AES 表 + 标准 SHA-512 表 + 按秒确定性"：一度假设 tc = AES 分组 + SHA-512 派生。
  **R12 反证：AES T-table 轮片段不在 tc 路径（attach 0 hit）** ⇒ AES 表属 App 其它组件；
  tc 的密码实现更可能是 **SHA-512 系派生/自研分组**（与 awemels 同族结论一致：SHA-512 sponge/duplex 框架 +
  自定义 IV/K 迹象），AES 假设降级为"未证"。

---

## 5. 证据清单（全部可复现）

### 5.1 设备会话

| 会话 | 脚本 | 结果 | 要点 |
|---|---|---|---|
| R1 | `run01_probe.py` | `dev1_20261018_180936.json` | 8 selector 语义、可复现性、GOT 解析、IMP 头、12 窗口 dump |
| R2 | `run02_diff.py` | `dev2_20261018_181124.json` | 同秒 battery 差分、秒扫、长度律、ENV 不变量 |
| R3 | `run03_time.py` | `dev3_20261018_181416.json` | r2 真实 range/prot；NSDate replace 无效；**gettimeofday replace → App 崩溃** |
| R5 | `run05_mem2.py` | `dev5_20261018_181914.json` | 新 pid 全动态；**gettimeofday 冻结复现旧 boot**；数据区 AES/SHA 表命中；60s 秒扫 |
| R6 | `run06_r6.py` | `dev6_20261018_182157.json` | 表窗口精确 dump；时间标记内存扫描（0 命中）；**gettimeofday.lr → 0x1295F7B28**；固定秒确定性 |
| R7 | `run07_timefn.py` | `dev7_20261018_182231.json` | 新 boot impl/timefn/表 dump；**impl 字节跨 boot 一致的 delta 证据** |
| R8 | `run08_aeskey.py` | `dev8_console` 无 | **读 r2 窗口时 frida RPC 卡死**，Agent wedged（未装任何 hook） |
| R9 | `run09_timecaller.py` | — | wedged 后 create_script 超时，设备需重启 App 恢复 |
| R10 | `run10_aeskey.py` | `dev10_20261018_183854.json` | delta→AES 地址；片段比对因**比较串长度写错**误判（已修正） |
| R11 | `run11_aeslocate.py` | `dev11_20261018_183854.json` | 大 chunk 分段扫描（单段 256MB 上限，未覆盖目标偏移）；**P3 时间量化判定=只取整秒** |
| R12 | `run12_aeskey2.py` | `dev12_20261018_183925.json` | AES 片段 64B 严格比对通过（0x12A015FB0）；**attach 后 tc 调用 0 hit ⇒ 不在 tc 路径** |
| R13 | `run13_stubmap.py` | `tc_whitebox_stubmap_r13_20261018_184158.json` | **S1 成功**：stub→外部函数映射（malloc/free/objc/**srand/rand/time/memmove/dispatch_once**） |
| R14 | `run14_rand.py` | 无（**hang**） | 试图一次抓 srand/rand/time/memmove 序列；**全局 hook memmove 等热函数导致 frida 卡死/Agent wedged** |
| R15/R15c/R16 | `run15c_rand.py` / `run16_rand4.py` | `dev15c_*`、`dev16_*` | inTc+tid 门控抓到 tc 线程 `time()`→`srand(real_seed)` + 32×rand；rand 返回值因 Frida retval 类型读不到 |
| R17 | `run17_randindep.py` | `dev17_*` | 表面"同冻结秒输出不同" —— 实为本脚本 s2attach 拆掉 freeze 的 bug（假阴性） |
| R18 | `run18_timesrc.py` | `dev18_*` | **决定性**：只冻结 gettimeofday 到历史秒 → 与 dev2 真实采集逐字节相同（H4）；只冻结 time() 无效（H3）；freeze2 可复现任意历史秒 |
| R19 | `run19b_coredump.py` | `dev19_*` | dump 本 boot OLLVM 核心窗口；解码 adrp/ldr → 槽 `0x1028a0838/0x106745650/658`（2 个仍指向 dump 内块） |
| R20 | `run20_dumphelper.py` | `dev20_*` | 尝试经 caller(`0x1214960DC`) dump 缺失 helper；该函数在**独立 chunk**，impl delta 不适用 ⇒ 需模式扫描定位（已记录） |
| R21 | `run21_locate.py` | `dev21_*` | 字节模式扫描成功定位 caller = `0x1216820DC`（=旧+0x1EC000，**同 chunk**；delta 同时适用于数据区/槽地址）；skipdata 扫描解出 bl → helpers + 目标 `0x121DC6C58`（旧 0x121BDAC58+delta） |
| R22 | `run22_dumptarget.py` | `dev22_*` + `r22_target_*.bin`（sha256 `f739a9ed…`） | dump 目标 ±0x2000：内容是**错误/日志字符串 + longjmp 型函数**（非 gettimeofday 时间助手） |
| R23 | `run23_slots.py` | `dev23_*` + `r23_slots_*.bin` | 读 helper 链 14 个 GOT 间接跳转槽 → **全部指向同 chunk 的 CFF 状态块**，且都映射回旧 dump 内（S3-1 可全离线） |
| R4 | `run04_mem.py` | — | 就绪未跑（上一轮 App 崩溃） |

### 5.2 新增 artifacts

| 文件 | 说明 |
|---|---|
| `tc_whitebox_oracle_pairs.json` | **162 组 oracle 样本**（含输入明文 + 秒 + 来源；含 2 个冻结受控秒） |
| `tc_whitebox_model.json` | 结构模型 + 验证统计 + 本 boot 地址 + 事故记录 |
| `tc_whitebox_time_determinism.json` | 秒级确定性证据摘要（含冻结复现） |
| `tc_whitebox_r2_regions_20261018.json` | r2/数据区真实 range+prot（旧 boot，1613 条） |
| `tc_whitebox_selectors.json` | GOT/selref → selector 名 + 语义（24 槽） |
| `tc_whitebox_cfg_entry.json` / `tc_whitebox_ollvm_cfg.json` | impl CFG(52 指令) / OLLVM 核心闭包 CFG(659 指令)+GOT 槽 |
| `tc_whitebox_constscan.json` / `tc_whitebox_gotrefs.json` | 常量普查（负结果）/ GOT 引用挖掘 |
| `tc_whitebox_tables_analysis.json` / `tc_whitebox_tables2_analysis.json` / `tc_whitebox_tables3_analysis.json` | AES/SHA 表布局分析（S-box/rcon/逆S盒/K/IV/轮片段跨 boot 校验） |
| `tc_whitebox_stubmap_offline.json` | 旧 boot stub 表反汇编 → 每个 stub 的 GOT 槽地址清单（S1 输入） |
| `tc_whitebox_stubmap_r13_20261018_184158.json` | **S1 设备会话原始结果**（stub→GOT→目标→符号） |
| `tc_whitebox_stubmap_r13_summary.json` | S1 结论摘要：pipeline 外部依赖链（malloc/free/objc/srand/rand/time/memmove/dispatch_once） |
| `tc_whitebox_dump_*` / `tc_whitebox_r7_*` / `tc_whitebox_r9_table2_*` / `tc_whitebox_table*` | 设备只读 dump（窗口/表/代码） |
| `scripts/tc_whitebox_probe0*.py` | 离线分析链（pairset/JIT 反汇编/CFG/GOT/AES 片段/表分析） |
| `scripts/tc_whitebox_run0*.py` | 设备只读会话脚本（R4/R9 可复用） |
| `scripts/tc_whitebox_tc.py` | **纯 Python 结构级实现 + 全量对拍** |

---

## 6. 纯 Python 实现（结构级，零真机）

```bash
python projects/tiktok/scripts/tc_whitebox_tc.py validate   # 对拍 + 产出 model/oracle_pairs
python projects/tiktok/scripts/tc_whitebox_tc.py demo       # 结构级加密演示
```

```python
from tc_whitebox_tc import tc_encrypt_structural, tc_encrypt_pool, parse_tc, expected_total_len
out = tc_encrypt_structural(plaintext, second=None)   # TAG+ENV32(sec)+ENV64(sec,in)+长度正确的CT
out = tc_encrypt_pool(plaintext, env32, env64)        # 设备池模式（ENV 来自真机采样）
```

> 工程含义：ENV32 按**秒**变化 ⇒ awemels 式"tc_pool 跨会话复用密文"在 TikTok 43.8.0 上**只在同一秒内成立**；
> 零真机的最终解法必须还原 ENV32/ENV64/CT 的算法本体（不能靠固定密文池绕过）。

---

## 7. 剩余缺口

**S1/S2 结论更新（R13/R16–R18）**：tc **不调用任何外部 crypto API**，且 **rand/srand/time 不影响输出**：
1. **唯一决定变量 = `gettimeofday` 的整秒**（R18-H4：只冻结 gettimeofday 到历史秒 1792318285，
   真实时间完全不同，输出仍与 dev2 真实采集**逐字节相同**；R18-H3 只冻结 `time()` 无效）。
   ⇒ **判定：rand/srand/time 属于 OLLVM 不透明谓词/反分析噪声，不进输出路径**；
   `srand` 的 seed 来自真实 `time()` 但结果未被使用（或其影响被后续覆盖）。
   **副产品：我们获得了对任意历史秒的逐字节复现 oracle（freeze2/freezetime gettimeofday）。**
2. **密码学本体在 r2 自研代码内**：impl 结构 = `length → MBA(padded_len) → malloc → [self bytes] →
   OLLVM 核心 → free → autorelease return`；核心的 in-dump callee
   （旧 boot 0x121494874 / 0x1214960DC / 0x1214952D0 / 0x121494514）是自研变换候选（dump 已有，可离线反汇编）。
3. **离线假设检验已做（哈希直出）**：ENV32/ENV64/CT 与 `SHA-512/384/256/1/MD5/blake2/sha3` 的
   `hash(sec 编码)`、`hash(input)`、`hash(sec‖input)`、朴素 keystream 组合 **全部 0 命中**
   （8980+3080+2912 组合）⇒ ENV 是**带密钥/带内部状态的派生**，非公开哈希直出。
4. 零输入不同长度的 CT 前缀不一致（dev2 E1 同秒 z16/z32/z48/z96）⇒ 输出与输入长度/位置相关（链式或长度绑定）。
5. ~~时间量化~~ 已结案：只取整秒。

**S3 阶段结论（R19/R20 + 离线，2026-10-18 18:57）**：
6. **找到 tc-data 组装块**（旧 boot `0x1214953E4`）：
   `mov w8,#0x6374; movk w8,#0x1005,lsl#16; str w8,[x0]; strh wzr,[x0,#4]; add x0,x0,#6; bl _platform_memmove`
   ⇒ 6B 头 `74 63 05 10 00 00` 是**写死的常量**，随后 memmove 复制数据段；该块所属扁平簇 = tc 组装/加密主体。
7. **主体是 CFF 扁平化状态机**（旧 `0x121494E80..0x121495408`，闭包 659 指令）：`w8` 状态 vs magic 常量
   比较链 + `csel→br x8` 间接跳转；真实数据运算是 MBA（mul/madd/eor/lsl/orr/sub）包装。
   外部调用：`malloc(len/0x10/0x20)`、`time`、`srand`、`rand`、`memmove`、`free×4`、`dispatch_once`。
   **闭包内 0 条 rotate（无 ror/extr）** ⇒ 数据混淆 = 自研 mul/xor 混合器，不是标准 SHA/AES。
8. **helper 链**：`0x1214960DC` → {`0x12149540C`, `0x121495544`, `0x121495E98`, `0x121BDAC58`, `dispatch_once`}；
   这些 helper 本身也是 CFF（32/36/40/91 指令），状态块里可读到真实数据运算（如 0x121495EFC 的 MBA）。
9. **`0x121BDAC58` 未被 dump**（旧 boot 超出已 dump 窗口），是最可能的 gettimeofday 时间助手/密码入口；
   R20 发现它所在的 caller 函数 `0x1214960DC` 在**独立 chunk**（impl delta 不适用）⇒ 需用"旧 dump 字节模式扫描"
   定位本 boot 地址后再 dump（下一次设备会话，低风险 2-3 次 16KB 读）。

---

## 8. 下一步（设备规格，S3 之后修订）

> 安全红线（已用事故换来的）：禁止 replace 系统时间函数；禁止全局 hook 热函数（memmove/dispatch_once/malloc）；
> hook 间不要互相 detach（`s2attach` 会拆 freeze —— R17 的假阴性即此 bug）；单次读 ≤64KB；异常即停。

**S3-1（离线，主线）：CFF 去平坦化 tc 组装簇**
1. 用闭包 CFG（`tc_whitebox_ollvm_cfg2.json`，659 指令）建立状态机：`w8` 的 magic 常量比较链 → 状态转移图；
2. 识别状态块的真实数据运算（MBA 化简：eor/lsl/orr/bic/sub ↔ 加减/异或/移位），串成线性伪代码；
3. 定位 outbuf 偏移写入顺序（6B 头 → 0..0x40 的 64B → memmove 数据），确定 ENV32/ENV64/CT 的构造；
4. 用 `freeze gettimeofday` 的逐字节复现 oracle 做校验（任意历史秒样本已在 oracle_pairs）。

**S3-2（设备，低风险）：定位并 dump `0x121BDAC58`**
- 从旧 dump 取 `0x1214960DC` 函数窗口 32B 字节模式 → 设备 r-x 模式扫描定位本 boot 地址 → 读 `bl` imm 得目标 → dump 目标 ±0x2000。
- 若目标含 gettimeofday 调用/数据区表引用 ⇒ 补全 ENV32=F(秒) 链路。

**S3-3（设备，可选）：malloc 尺寸过滤** —— onEnter 里 n 过滤后立即 return（规避热函数陷阱），确认 outbuf/中间缓冲尺寸。

**S3-4（设备，可选）：单观察点 HWBP** —— SHA-512 K 表页/S-box 页读命中，arm 当前线程、命中即撤。

**S6：跨 boot 回归** —— 用 freeze2 复现 `tc_whitebox_oracle_pairs.json` 任意历史秒样本，应 100% 相同（已验证）。

---

## 9. 异常与注意事项

* **异常 A（已结案）**：dev5 相邻两秒 ENV32 相同 = 采样边界竞态（调用在 S.95 执行、调用后取时间记成 S+1）；
  R11 P3 冻结实验判定时间量化 = **只取整秒**。
* **负结果 N1（R12）**：AES T-table 轮片段（0x12A015FB0，64B 比对通过）attach 后 tc 调用 **0 hit**
  ⇒ 该片段不在 tc 路径（App 其它组件用）。**"AES 轮密钥抓取"路线作废**；AES 表存在 ≠ tc 用 AES。
* **突破 P1（R13/S1）**：stub→外部函数映射证明 tc **不走任何外部 crypto API**；
  OLLVM 核心外部依赖 = **srand/rand/time/memmove/dispatch_once** ⇒ 随机化 = libc `rand()`（srand(time) 播种）；
  密码学本体在 r2 自研代码（impl = length→malloc→bytes→核心→free）。
* **事故 3（R14）**：为抓 rand/memmove 序列一次性全局 hook
  `srand/rand/time/memmove` → 因 `memmove`/`dispatch_once` 是全局热函数，**frida 直接卡死、Agent/relay wedged**
  （后续 attach 也 timeout）。教训：**禁止全局 hook 热函数**；只挂冷函数或中等频度单函数（如仅 rand），单会话单函数、抓到即卸。
* **事故 1**：R3 `Interceptor.replace(gettimeofday)` → **App 直接崩溃**（pid 52128 消失）。已弃用 replace。
* **事故 2**：R8 读取 r2 时间函数窗口时 **frida RPC 卡死 >10min**（当时未安装任何 hook），
  之后 Agent wedged（attach OK / create_script timeout）⇒ 需重启 App 恢复注入。
  缓解：单次 RPC 数据量 ≤64KB、避免在同一会话连续跨大区域读；异常即停并释放。
* **坑 1（R10）**：片段比对串长度写错（20B vs 24B）导致误判地址错误；R12 用 64B 严格比对修正。
* **坑 2（R11）**：大 chunk 扫描单段上限 256MB，而目标偏移 ~377MB，未覆盖 ⇒ 已由 R12 的 delta 法解决
  （本 launch delta=+0x3508000，chunk 内偏移与上一 boot 一致，证实 impl/AES 同 chunk 且整体平移）。
* 结论强度标注：**实证（强）**=结构/长度/秒级确定性（只取整秒）/gettimeofday 冻结复现/标准表定位/跨 boot 代码一致/
  AES 片段不在 tc 路径；**中置信**=tc 密码层为 SHA-512 系的派生 + 16B 分组/链式（AES 具体实现待定）；
  **未证**=tc 实际密码函数、key/派生输入、模式细节。

---

## 10. 复现命令

```bash
# 离线（零真机）
python projects/tiktok/scripts/tc_whitebox_probe01_pairset.py
python projects/tiktok/scripts/tc_whitebox_probe04_regions.py
python projects/tiktok/scripts/tc_whitebox_probe06_cfg.py
python projects/tiktok/scripts/tc_whitebox_probe12_ollvm.py
python projects/tiktok/scripts/tc_whitebox_probe13_tables.py
python projects/tiktok/scripts/tc_whitebox_probe14_tables2.py
python projects/tiktok/scripts/tc_whitebox_probe15_deep.py
python projects/tiktok/scripts/tc_whitebox_tc.py validate

# 设备（App 重启后；attach-only/只读/无网络/单连接）
set IOS_DEVICE_UDID=CHANGE_ME_REQUIRED
set FRIDA_REMOTE=127.0.0.1:27045
python projects/tiktok/scripts/tc_whitebox_run09_timecaller.py      # 时间调用者定位（可复用）
python projects/tiktok/scripts/tc_whitebox_run04_mem.py             # 内存取证/表扫描（可复用）
```
