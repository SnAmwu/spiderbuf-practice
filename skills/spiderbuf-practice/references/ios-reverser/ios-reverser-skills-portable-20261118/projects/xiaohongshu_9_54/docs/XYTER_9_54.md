# XYTER 9.54 —— `shield` 头（Xy-Ter-Str 体系）静态还原进度

> 目标（task-23）：小红书 iOS 9.54 的 `shield` 请求头（旧称 Xy-Ter-Str/shield token）本地生成链还原。
> 样本：projects/xiaohongshu_9_54/binary_analysis/discover.954.bin（sha256 d50f4fe6…，arm64 thin）。
> 方法：patched 镜像（emu954/macholib954 chained-fixup 已应用）+ capstone 静态；不连设备。
> 状态：**静态入口链 + 头部写入点 + reqAuthority 实现体结构已定位；算法核心（混淆 VM）待动态 oracle 与白盒函数对齐**。

## 0. TL;DR

- 头名真身 = **`shield`**（CFString 0x111bd7000，len 6，cstr 0x1164a4678）；`Xy-Ter-Str`/`xy-ter-str` 字符串在二进制内 0 命中（仅 406 响应头里由服务端给出，作为 oracle 形态）。
- 生产入口：`+[XYSSHandle reqAuthorityWithHeaders:request:bodyData:]` imp 0x10006eacc = Swift thunk（`mov x1,x3; mov x0,x2; mov x2,x4; b 0x107c74a0c`）→ 0x107c74a0c（跳续表，每 4B 一条 `b`）第 0 项 = **0x10d77a288**（Swift 实现体，栈帧 0x210，canary 0x111f287b8）。
- 写入点（2 处）：
  - `-addValue:forHTTPHeaderField:` @0x10d79d1b0（函数 0x10d79cdb8）：reqAuthority 返回 → header "shield"；头名字节在栈上拼 `shie`+`eld\0` → `+[NSString stringWithCString:encoding:]`（NSASCIIStringEncoding=1）。
  - `-setValue:forKey:` @0x10e475110/0x10e475124（函数 0x10e474dd4）：dict 写 `shield` + `xy-common-params`（CFString 0x111bd7000 / 0x111bd6fe0）。
- 调用入口统一为 `+[XYSSHandle…]` 类对象：0x10d79c800 = 单例/类访问器（`adrp x8,0x115326000; ldr x8,[x8,#0x2d0]; cmn #1` 快路径 → 0x1153262c8），随后 `bl 0x10ff1e0c0`（objc_msgSend 桩，x1=selref 0x1134f13d8="reqAuthorityWithHeaders:request:bodyData:"）。
- 0x10d77a288 尾段：混淆核心 helper **0x10d79752c(mode=2, …, enum=[sp+0xc0], 多缓冲参数)** 产出 C++ std::string → `+[NSString stringWithCString:encoding:4(NSUTF8)]` → **`[CFString@0x111bb7980 stringByAppendingString:]`**（2 字符前缀，内容待解）→ 返回 NSString（=header 值）。
- 该 CFString 前缀 0x111bb7980：isa=0x660000018ca0(magic)、flags=0x7c8、len=2、cstr=0x114d181f0；**但 0x114d181f0 处字节为随机密文（file 与 patched 一致）** → 该字符串常量在文件里就是加密的（由运行时解密/或属于白盒数据区），暂按旧版 `"XY"` 前缀假设（B）。
- reqAuthority 入参语义：x0=headers(NSDictionary)、x1=request(NSURLRequest)、x2=bodyData(NSData?)；内部调用 `URL`/`bytes`/`length`/`path`/`stringByAppendingString:`/`timeOffsetMillis`/`_time` 等，符合旧版 sign_str 拼装 + 时间参与。

## 1. 入口链（A 级，静态）

```
+[XYSSHandle reqAuthorityWithHeaders:request:bodyData:]   imp 0x10006eacc
   └─ thunk: mov x1,x3; mov x0,x2; mov x2,x4; b 0x107c74a0c
        └─ 0x107c74a0c: b 0x10d77a288          # 跳续表第 0 项
+[XYSSHandle setup:build:key:]                            imp 0x10006eaa8
   └─ thunk: b 0x107c749ac → 0x10d7794c0           # 混淆派发入口（表驱动 br）
- [XYSSHandleWrapper reqAuthorityWithHeaders:request:bodyData:] imp 0x1000d03d0
   └─ adrp x8,0x1135af000; ldr x0,[x8,#0x158]; b 0x107cc6c60   # 取全局 handle 再转发
- [XYSSHandleWrapper setup:build:key:]                    imp 0x10006ee88（同型 → 0x107cdf5f0）
- [XYSSHandleWrapper currentToken]                        imp 0x100036e30（同型 → 0x107c9cc9c）
```

- 类表：`XYSSHandle`@0x1140eec68（baseMethods=0，方法在扩展/Swift 侧）；`XYSSHandleWrapper`@0x1140eee48 → class_ro 0x1131640e0 → baseMethods 0x113163f28（15 个实例方法，method_list entsize=24B）。
- `securityEncrypt:` 入口 0x103591eb8 与本链**无直接关系**（那是 TITiny/d 的 16B 块加密派发；本链的加密核心是 0x10d79752c 混淆体）。

## 2. writer 流程（A 级，反汇编 0x10d79cdb8）

```
x0/x1/x2 = (headers, request, bodyData) 先 objc_retain；
bl 0x10d79c800                      # 取 XYSSHandle 类/单例
mov x2,x23; x3,x22; x4,x21          # 原 headers/request/bodyData
bl 0x10ff1e0c0                      # objc_msgSend(cls, sel=reqAuthority…, x2,x3,x4)
x24 = 返回值                        # ← 最终 header 值（NSString）
... 栈上拼 "shield\0"（w8=0x6873('sh'), movk 0x6569('ie')；w8=0x6c65('le'), movk 0x64('d')）
bl 0x1100c9d60                      # +[NSString stringWithCString:encoding:]（w3=1 NSASCII）
bl 0x10fc09880                      # -[NSMutableURLRequest addValue:forHTTPHeaderField:]
```
dict 版本（0x10e474dd4）同构，末尾 `setValue:forKey:`（selref 0x113544120）写 `shield`（0x111bd7000）与 `xy-common-params`（0x111bd6fe0）。

## 3. reqAuthority 实现体 0x10d77a288 结构（A 级）

- 798 条指令；prologue 保存 x19..x28，`sub sp,#0x210`；参数被 objc_retain（0x10fbae164）。
- 0x10d77a2e0 `bl 0x107c749b8`（Swift 岛的访问器）→ `[length]`（0x10fe26800）非 0 检查 → 失败路径 0x10d77a420/0x10d77a42c 返回错误对象（x26 = CFString/错误 @0x111bbb0ba0）。
- 0x10d77a310 `bl 0x107c74a10` → 0x101b1d590（大 Swift helper，frame 0x1c0；recv headers/request/bodyData），返回对象 x22。
- 0x10d77a324–0x10d77a3a0：`timeOffsetMillis`（0x1100e94a0）/ 全局锁 0x115326230（os_unfair_lock）取缓存值；`0x10d797514/0x10d797520` = **全局 last-value 存取器**（0x114d1e370）。
- 0x10d77a3a4 起清空栈缓冲（0xc0/0xe0/0x100 qword），`URL`(0x10fbc7ec0)、`path`(0x10feae680)、`bytes`(0x10fc53460) 等选择子；C++ `std::string` 构造/拷贝（0x10fbab74c/0x10fbab758/0x10fbab6c8）、`operator new/delete`（0x10fbac04c/0x10fbac004）。
- 0x10d77a4c4 后：`[sp+0xc0]`（枚举，由 helper 0x10d780108/438/dfc 填充）分派：
  - `<6` → 0x10d77a598：先 `bl 0x10d793158`（构造对象，nil→错误），再 `bl 0x10d7933d0(obj, x1=[sp+0xc0], x2=sp+0xc4, w3=0x40)`；返回非 1 → 错误 0x10d77a728；之后进入 0x10d77a5e0 段（取 bytes/URL 继续拼）。
  - `==6` → 0x10d77a6a4；`==7` → 0x10d77a6c4；`==8` → 0x10d77a56c（继续 0x10d77a7f0/0x10d77a804）。
- 0x10d77ad20 之后：`bl 0x10d79752c(w0=2, x1=ptr, x2=w26(全局时间/计数?), x3=w27([sp+0xc0]), x4..x7=buffers, x8=?)` → 产出 std::string（sp+0x150）；`stringWithCString:encoding:4` 转 NSString（x27）；`ldr x8,[0x114d18000+0x608]; add const; blr x8`（协议/闭包调用）；`[CFString@0x111bb7980 stringByAppendingString: x27]` → 最终返回值（x26，retain/release 平衡后返回 x0）。
- 说明：**加密/编码核心不在本函数体内**，而在 0x10d79752c（及 0x10d780xxx/0x10d793xxx/0x10d794xxx/0x10d796xxx 一簇）；这几处均为 `br` 表驱动/取指存混淆（CFF 风格），静态逐块语义需按 VM 方式还原。

## 4. 关键 helper / 证据

| VA | 作用 | 证据 |
|---|---|---|
| 0x10d79c800 | XYSSHandle 类/单例访问器 | `ldr [0x1153262d0]`, `cmn #1` 快路径 → `[0x1153262c8]` |
| 0x10ff1e0c0 | objc_msgSend 桩，sel=`reqAuthorityWithHeaders:request:bodyData:`（selref 0x1134f13d8） | adrp x1,0x1134f000; ldr x1,[#0x3d8]; ldr x16; br |
| 0x10d797514 / 0x10d797520 | `set/get 全局槽 0x114d1e370`（last error/result） | 2 条指令即可见 |
| 0x10d79752c | 混淆核心：`w0=mode(2)`, 栈 0x7d0, 大量 CFF `br`（0x114d1e000+0x400 等表） | 见 §3 |
| 0x10d780108 / 0x10d780438 / 0x10d780dfc | 上下文/枚举构造（被 0x10d77a510–0x10d77a54c 调用） | 反汇编头：CFF 取指 + 全局表 |
| 0x10d793158 / 0x10d7933d0 / 0x10d794434 / 0x10d7945c8 / 0x10d796d68 | crypto/编码候选簇 | 0x10d7933d0 收到 w3=0x40；0x10d796d68 收到 w2=0x14 |
| 0x107c095f8 / 0x107c0a034 / 0x107c74a28 | Swift 岛（多目标跳续表） | 每 4B 一条 `b` |
| 0x10fbae164 / 0x10fbae14c / 0x10fbae188 | _objc_retain / _objc_release / _objc_retainAutoreleasedReturnValue | magic 槽反查 |
| 0x10fbab74c / 0x10fbab758 / 0x10fbab6c8 / 0x10fbac004 / 0x10fbac04c | std::string 构造/拷贝/assign、operator delete/new | magic 反查（__ZNSt3__112basic_string…） |
| 0x10fbc7ec0 / 0x10fc53460 / 0x10fe26800 / 0x10feae680 / 0x1100c9120 / 0x1100c9d60 / 0x1100e94a0 | objc_msgSend 桩：URL / bytes / length / path / stringByAppendingString: / stringWithCString:encoding: / timeOffsetMillis | 解析 selref → cstring |
| 0x1100e94a0 → `timeOffsetMillis` | 旧版 shield 时间参与签名的入口 | 同上 |
| 0x10fbaf8bc | `_time` | magic 反查 |

## 5. 静态线索（旧版 lineage，B）

- 旧项目 `projects/xiaohongshu/scripts/shield_crypto.py`（9.38/build 9380855）：`sign_str = path+query+xy-common-params+xy-direction+xy-platform-info+xy-scene+body`（iOS path/query 间无 `?`）；iOS XYData 头 `00 01 00 02 00 00 00 01 00 00 00 53 00 00 00 53`（f1=2）；app_id=ECFAAF02；材料 = device_id（+setup:build:key: key=UUID）+ currentToken(96B, b64) + build_id；白盒 AES+变种 MD5+RC4；输出 `"XY"+base64(…)`；9.38 抓包 61/61。
- 9.54 现场（`docs/SIG_WHITEBOX_9_54.md` §4.3，A 级）：`XYSSHandle.currentToken` = b64 128 字符 → 96B；`storedSsk` 32B；`storedSidSskPair=null`（legacy 模式）。406 响应头 `xy-ter-str` = 128 字符 b64（zero 窗 `4j6ZEDbx…H1H`、fullzero `QjB7VFXa…u8e`，`capture/xhs954_zero_20261107_1922.jsonl` / `xhs954_fullzero_20261107_2025.jsonl`）→ 网关侧令牌形态与客户端 header 长度一致（128）。
- 假设（B）：9.54 header 值 = "XY" + 126 字符（=base64 unpadded of 94B，或白盒输出 hex）——由 `[CFString prefix2 stringByAppendingString:coreString]` 结构 + 旧版 "XY" 前缀支持；prefix CFString 字面量在文件中被加密（见 §0），需动态 oracle 或运行时解密确认。

## 6. 未解 / 待 oracle

1. **动态 oracle（关键）**：同一请求的
   - 实际 `shield` header 值（完整 128 字符）；
   - `+[XYSSHandle reqAuthorityWithHeaders:request:bodyData:]` 的入参（headers dict、request URL/method、bodyData 明文长度/内容）与返回值（完整字符串）；
   - 同刻 `currentToken`（b64 128→96B）与 `storedSsk`；
   - （可选）`+setup:build:key:` 的 build/key。
   判定路线：header == currentToken（透传/封装）？还是 header == "XY"+core（本地白盒）？前者则 task-23 = 透传型（③），后者需继续还原 0x10d79752c 核心。
2. `CFString@0x111bb7980` 的 2 字符内容（当前文件内是密文；若动态拿到 header 首 2 字符即可反推）。
3. 核心混淆体 0x10d79752c / 0x10d780xxx / 0x10d79xxx 的 VM 语义与常量表（白盒 AES/RC4 表位置待定位；旧 9.44 table1 1024B/table2 544B 的 9.54 对应物）。
4. `[sp+0xc0]` 枚举 = 6/7/8 与 `<6` 分支的业务含义（legacy SSK 模式走哪支；需 `storedSidSskPair` 状态与 header 协同判定）。

## 7. 复现 / 脚本

- `scripts/devirt/_dbg_xyter1.py`：入口反汇编 + 字符串搜索。
- `_dbg_xyter2/3.py`：ObjC 类/方法表解析（XYSSHandle/Wrapper/SidSskPair/X25519）。
- `_dbg_xyter4/5/6.py`：selector 引用扫描、LIEF 段表、__stubs 解析。
- `_dbg_xyter7/8.py`：__const 页反查、capture 全目录 `xy-ter-str`/`shield` 搜索。
- `_dbg_xyter9/10/11.py`：0x10d77a288 全函数、BL 目标表、writer 反汇编。
- `_dbg_xyter12/13/14.py`：magic 桩反查（symbol）、objc_msgSend 选择子注解、Swift 岛解析。
- `_dbg_xyter15/16.py`：CFString 字面量 dump、0x114d181f0 密文验证、短 CFString 扫描、helper 头部。
- 产物：`artifacts/devirt954/xyter9_disasm_main.txt`、`xyter9_disasm_cands.txt`、`xyter12_annotated_main.txt`、`xyter13_annotated.txt`、`xyter13_full.txt`。


## 20. 前缀解密器完整还原 + 运行时确认（2026-11-09 02:0x）

### 20.1 Lead A 级证据（前缀 = "XY"）
Lead 静态给出：运行时解密代码在 `0x101b21128`（lazy init）。`0x101b21144`–`0x101b21194`：
- `adrp x9,#0x114d18000; add x9,x9,#0x2d8` → 源 3 字节 `0x114d182d8` = `31 00 72`；
- 逐字节 `eor`：`0x31 ^ 0x69 = 'X'`、`0x00 ^ 0x59 = 'Y'`、`0x72 ^ 0x72 = 0x00`；
- `adrp x11,#0x114d18000; add x11,x11,#0x1f0` → 写入 `0x114d181f0`，即 CFString `0x111bb7980`（len=2）的 cstr。
- 引用点：仅 `0x10d77adfc`（`adrp+add` 命中，属 reqAuthority `0x10d77a288` 的 `stringByAppendingString:` 前）。

### 20.2 我独立重建（脚本 `_dbg_xyter23/24/25.py`）
对 `0x101b21128`–`0x101b21800` 做通用指令语义重建（跟踪 adrp/add → src `x9`/dst `x11`、`ldrb`/`eor`/`strb`），解出解密 arena `0x114d181f0` 起 86 字节：

```
XY\0xy_sc_sh_tk_k\0xy_sc_sh_tk\0com.xingin.secsd\0algo%d-%@\0SEC_CTX_FINAL_FAILURE\0UNKNOWN\0
```

与之对应的 CFString（`___CFConstantStringClassReference` magic `0x660000018ca0`、flags `0x7c8`）：
| CFString | len | cstr | 解密值 |
|---|---|---|---|
| 0x111bb7980 | 2 | 0x114d181f0 | `XY` |
| 0x111bb79c0 | 16 | 0x114d1820d | `com.xingin.secsd` |
| 0x111bb79e0 | 9 | 0x114d1821e | `algo%d-%@` |
| 0x111bb7a80 | 21 | 0x114d18228 | `SEC_CTX_FINAL_FAILURE` |
| 0x111bb7aa0 | 7 | 0x114d1823e | `UNKNOWN` |

另两个 keychain account 是 C 字符串（无 CFString）：`0x114d181f3` = `xy_sc_sh_tk_k`（14B）、`0x114d18201` = `xy_sc_sh_tk`（12B）。

解密器模式（每个字符串一段 lazy init，末尾 `stlrb wzr,[flag]`）：
- flag 字节：`0x114d182db`（XY）、`0x114d182ea`、…；payload 源区：`0x114d182d8` 起连续；
- dest：`0x114d181f0`、`0x114d181f3`、`0x114d18201`、`0x114d1820d`、`0x114d1821e`、`0x114d18228`、`0x114d1823e`（全部在 __DATA 可写页）；
- CFString 常量直接指向 __DATA dest → 运行期原地解密后字符串才可用（静态文件里是密文，emu 不跑 lazy init 时仍是密文）。

### 20.3 运行时独立确认（dynamic 文件直读，A 级）
`capture/xhs954_xyter4_20261109_020738.jsonl` 第 22 行 `y4_mem`（base=0x102ea0000）：
```
str_ptr = 0x117bb81f0   # = 0x102ea0000 + 0x14d181f0
bytes32_hex = 5859 00 78795f73635f73685f746b5f6b00 78795f73635f73685f746b00 04da32
as_utf16 = "XY\u0000xy_sc_sh_tk_k"
```
即运行期 `0x114d181f0` = `XY\0` + `xy_sc_sh_tk_k\0` + `xy_sc_sh_tk\0` + 下一段密文 `04 da 32…`（当时 `com.xingin.secsd` 的 lazy init 尚未执行）。**与 20.2 静态重建逐字节一致**，同时独立证明前缀 = `XY`。

### 20.4 keychain 使用点（B 级）
- `0x101b20a3c`：Swift String("xy_sc_sh_tk_k") → `0x101b1ee0c` → … →（数据 96B/36B 处理/存储）；
- `0x101b20b78`：Swift String("xy_sc_sh_tk") → 同上；
- 二者都用解密后的 account C 字符串 + `com.xingin.secsd` service 常量，属 shield token/SSK keychain 存取层（与 `+[XYSSHandle currentToken]` 96B token 对应；`xy_sc_sh_tk_k`=36B UUID 为 shield kid）。
- `TITINY_FLOW_9_54.md` 已记录 `'com.xingin.shield.account-ssk'` xref = `0x101b224f4` ∈ `XYSSAccountSskClient +createRequestWithError:`（imp `0x101b2221c`），与本节同为 keychain 层。

### 20.5 结论（判级）
- **A 级**：`shield` 头的值 = 前缀 `XY`（2 字符，静态解密 + 运行期双重证据）+ reqAuthority core（`0x10d77a288` 尾 `0x10d77ad8c bl 0x10d79752c` 产出的 std::string；`0x10d77add4` `+[NSString stringWithCString:encoding:4]`；`0x10d77adfc` `stringByAppendingString:`）。
- **B/PENDING**：core 语义与长度（128 → 头 130，或其它）。`0x10d79752c` 为 CFF/数据内嵌混淆，capstone 仅解到 prologue（`sub sp,#0x7d0; …; br x9`），无法直接静态读出；`0x10d77a288` 内无对 `0x1135af158`/currentToken 的直接引用（已搜 annotated disasm），token 读取只可能在 `0x10d79752c` 或其支配的 Swift/C++ helper 内。
- **最短验证路径（给 dynamic）**：hook `0x10d79752c` 返回（x1 = &std::string，读 len+18 或 SSO 数据）→ 直接得到 core 字节与长度；或 hook `0x10d79cdb8` 的 `addValue:forHTTPHeaderField:` 实参（x2=值、x3=头名）拿最终 `shield` 头；或 hook `0x10d77a288` 返回（x0 = NSString "XY"+core）。
- 若动态证实 core == b64(96B token) → 完整结论 `shield = "XY" + base64(当前会话 96B shield token)`（130 字符），判 ③透传/前缀包装型，纯算本体=读 keychain token + b64 + 拼前缀。

### 20.6 新增脚本
`_dbg_xyter20.py`（全文件 qword 引用扫描）、`_dbg_xyter21.py`（fixups.npz 反查串表指针槽）、`_dbg_xyter22.py`（__TEXT 全扫 adrp+add/ldr/str → 串表页引用，得 20.2 解密器与使用点）、`_dbg_xyter23/24/25.py`（解密器反汇编与通用重建）、`_dbg_xyter26/27.py`（keychain 使用点反汇编）。


## 21. 并行核查（Lead m03390 任务 2，2026-11-09 02:1x）

脚本：`scripts/devirt/_dbg_xyter28.py`（__TEXT 全扫 BL imm26 反解调用者）、`_dbg_xyter29.py`（core BL 目标 + 调用者）、`_dbg_xyter30.py`（methname→selref→代码引用 + helper 首部）、`_dbg_xyter31.py`（pure/xyter.py self-test）。

### 21.1 core 0x10d79752c 的 BL 目标（n=25）—— 不读 keychain、不调 b64

| 目标 | 次数 | 语义 |
|---|---|---|
| 0x10fbac004 | 4 | operator new |
| 0x10fbab740 | 13 | std::string 操作（ctor/assign/append 族） |
| 0x10fbab680 | 5 | std::string 辅助 |
| 0x10fbab650 | 1 | libc++ 辅助 |
| 0x10fbac5a4 | 1 | libc++ 辅助 |
| 0x10d78f294 | 1 | dispatch_once 型保护 |

**未命中**：0x101b20a3c / 0x101b20b78（keychain loader）、0x101a02d90（Lead 的 b64 候选）、任何 `-currentToken` / b64EncodedStringWithOptions 路径。
→ 结论（A 级）：core 只做「以调用方传入结构体为输入」的变换，keychain/b64/token 读取都不在 core 内；token 若进入 core，是在 0x10d77a288 或其上游 helper（0x10d780108/438/dfc）组装结构体时放入。

### 21.2 token getter / ssk 反查（A 级）

- methname `currentToken`：0x116a40e7c、0x116bd2c50 → selrefs 0x112afbb38/0x112afbc48/0x113163d18/0x113163f90/0x11345a958/0x114499ed0；**代码 adrp+ldr 引用只有 1 处：0x10fcc36c4 → 0x11345a958**（不在 reqAuthority 0x10d77a288 及其 helper 内）→ reqAuthority 不直接 `objc_msgSend(-currentToken)`。
- `token`：96 个 methname、代码引用仅 0x10d7d0070、0x1100eeb04 → 0x113565668。
- `ssk`：selrefs 0x111ca9370/0x113163750/0x1131637e0/0x113557008；代码引用 0x101b81e30、0x1028535cc/0x102853e80/0x10285410c、0x1100b5184 → 0x113557008（shield SDK 内部 token/SSK 路径，非 reqAuthority）。
- 附带：0x101b20a3c 唯一 BL 调用者 = 0x101b1de00；0x101b20b78 唯一 BL 调用者 = 0x101b1de08；二者都在 **0x101b1dd2c** 内条件调用（先 `bl 0x101b1dfb8`，x20==0 → 补 tk_k；x19==0 → 补 tk）→ shield token bootstrap；0x101b1dd2c 自身无直接 BL 调用者（经间接派发/闭包）。

### 21.3 writer 是否从 request 已存头取值 —— 排除（A 级）

- `valueForHTTPHeaderField:`（methname VA 0x1171c295e）qword 引用 5 个：0x111f42ca8、0x1120f9f00、0x112144848、0x11357b248、0x114502d40；代码 adrp+ldr 引用仅 5 处 0x10187a718/0x10187b0f8/0x10187be18/0x10187bf94/0x10187c144 → 0x11357b248（全在 0x10187xxxx 无关区）。
- writer 0x10d79cdb8..0x10d79d1c0 capstone：adrp+ldr 只解析到 0x1153262b8/2f8/2c0/2f0、0x111f286a8、0x115b95c88、0x113597208、0x113597188 等全局；**没有 valueForHTTPHeaderField: selref 载入**。
→ writer 是「调 reqAuthority 现算 → setValue/addValue」，不存在「request 已存头透传」形态。

### 21.4 0x10d79c800 = Swift 静态属性 accessor（A 级）

快路径：`adrp 0x115326000; ldr x8,[#0x2d0]; cmn #1; b.ne slow; ldr x0,[#0x2c8]; b 0x10fbae17c(swift_retain)`；慢路径 0x10d79c81c：`adrp x0 0x1153262d0; adrp x1 0x111b4b988; bl 0x10fbac9dc`（swift_once 初始化）→ 返回全局对象（疑 XYSSHandle shared / shield provider 单例）。调用者 7 处：0x1065208e8、0x106520e84、0x10d79ca3c、0x10d79d128、0x10d79d698、0x10e4750c8、0x10e614c48。

### 21.5 A / B / PENDING 分列

| 级别 | 结论 | 证据锚 |
|---|---|---|
| **A（已闭合）** | 头名 "shield"（CFString 0x111bd7000）；写入点 0x10d79cdb8 `addValue:forHTTPHeaderField:` 与 0x10e474dd4 `setValue:forKey:`；值 = 前缀 CFString@0x111bb7980 + `stringByAppendingString(core)`；前缀静态解密 + 运行时 y4_mem 双证 = "XY" | §2/§20/§21.3 |
| **A** | core 0x10d79752c 唯一调用者 0x10d77ad8c；core 不读 keychain/不调 b64/token getter；输入由 caller 结构体传入 | §21.1/§21.2 |
| **B（推断）** | keychain 层 0x101b20a3c（account "xy_sc_sh_tk_k"，36B UUID kid）/ 0x101b20b78（"xy_sc_sh_tk"，96B token）在 0x101b1dd2c 内「缺值补齐」；服务名 com.xingin.secsd；token 是 shield 链的候选输入 | §20.2、§21.2 |
| **PENDING** | core 语义与输出编码（b64 与否）；header 总长度 128 / 130 / 134 中哪个；token 是进入 core 还是直接透传；core 的 enum w27 分支（6/7/8）语义 | 等 dynamic c 窗口真值 |

### 21.6 收口物（已落盘）

- `pure/xyter.py`：`build_shield(headers, request_url, request_method, body_data, token_b64_or_bytes, core=None, prefix="XY")` → `"XY"+token_b64`（判③候选）或 `"XY"+core`（core 可切换）；`NeedOracle` 异常；`canonical_token_b64` 支持 96B raw / 128 b64 / 已带前缀；`verify_shield` 逐字节对拍；`EVIDENCE` 常量表（13 个锚点）。
- self-test `scripts/devirt/_dbg_xyter31.py`：96B token → b64 128 → header "XY"+128=130；raw 与 b64 路径一致；带前缀去重；core bytes/str 两分支；NeedOracle 触发；verify_shield 首差位。全部 ALL OK。
- 统计：0x10d79752c 函数 0x1a00 区间内 BL=25；`currentToken` 代码引用仅 1 处且不在 reqAuthority 路径。

## 22. dynamic c 窗口真值（待填模板）

| 字段 | 值 | 备注 |
|---|---|---|
| 时间/窗口 | | Asia/Shanghai |
| 捕获文件 | | capture/*.jsonl tag |
| 触发请求 | method + url + body_len | |
| reqAuthority 入参 x0=headers | dict 键值/b64 | hook 0x10d77a288 entry |
| x1=request | method/url | |
| x2=bodyData | len/hex | |
| 返回 header 值 | 完整字符串 | hook 0x10d77a288 onLeave x0 UTF8String |
| 返回 header len | | 判 128/130/134 |
| core 长度 | | len(header)-2 |
| core 是否 == token_b64 | | 判③透传 |
| 同刻 currentToken | b64/96B | keychain |
| 对拍结果 | pure/xyter.py match | verify_shield |

判定表：header == "XY"+token_b64 → **判③ 透传+前缀包装**（task-23 交付完成，算法本体标注「无本地算法」）；header == "XY"+其它128字符 → 保留 PENDING，转 core 白盒/emu 路线。

### 21.7 v4/v5 dynamic 窗口实测（2026-11-09 02:07–02:15，尚无真值）

| 窗口 | 捕获文件 | 结果 |
|---|---|---|
| v4 | `capture/xhs954_xyter4_20261109_020738.jsonl` + `_020924.jsonl`（base 0x102ea0000） | y4_mem 又证 arena "XY\0xy_sc_sh_tk_k\0xy_sc_sh_tk\0"+密文（0x117bb81f0）；`y4_field` 24 条 field=null、`obj.utf8`=null（读串失败）；未见 reqAuthority 返回/header 值 |
| v5 | `capture/xhs954_xyter5_20261109_0221.jsonl`（base 0x104b60000，y5_ready: a=0x1122da288 b=0x1122f752c c=0x1122fcdb8，exports 10） | `y5_hdr_raw` 10 条：sel=setValue:/addValue:forHTTPHeaderField:，f/v 仅指针(raw)，fcls/vcls=null、vpre=null（未读串）；session_end held 29.2s crash=true，无 y5_reqauth 命中 |

**结论**：dynamic v4/v5 仍未产出 header 真值；瓶颈 = 在 hook 内读取 Swift String / 堆 NSString 失败（objc_msgSend(p,'UTF8String') 对 tagged/常量指针返回 null）。
**建议下个窗口（送入 Lead/dynamic）**：不 hook reqAuthority leave 的 Swift String，改 hook **writer 调用点**（地址 = image_base + (VA − 0x100000000)）：
- 0x10d79d1b0：`bl 0x10fc09880`(addValue:forHTTPHeaderField:) 前瞬间，x2=reqAuthority 返回的 NSString 值、x3=header 名（"shield"）；
- 0x10e475110 / 0x10e475124：dict setValue:forKey: 前，x2=值、x3=key（"shield"/"xy-common-params"）。
在 hook 内对 x2 执行 `objc_msgSend(x2,'UTF8String')` + `readUtf8String()`，并读 `objc_msgSend(x2,'length')`；若失败再退到 hook 0x10d77add4（NSString 刚构造点）读 x27 寄存器。

### 21.9 Lead m03590 硬事实（218 字符）后的常量扫描（脚本 _dbg_xyter40/41/42.py）

**结论：writer 与 reqAuthority 尾段没有任何 218/216/162/160/108/128/130 长度常量或长度断言。**

- **writer 0x10d79cdb8–0x10d79d1c0**（完整反汇编）：立即数只有 `sub sp,sp,#0xa0`（栈帧，非比较）、`stp ... [sp,#0x80]`（spill，非长度）、两处 `cmn x8,#1`（dispatch_once 哨兵）、`add x2,sp,#8`（"shield" 栈缓冲）、`movk w8,#0x64`（"ld"）、`mov w3,#1`（NSASCIIStringEncoding）。**无 cmp/and 对 128/130/218 的判断**；reqAuthority 返回值只 `cbz x24` 判空即 addValue。
- **reqAuthority 尾段 0x10d77ad30–0x10d77ae40**（完整反汇编）：立即数全部是 core 调用的缓冲区指针偏移——`add x8,sp,#0x10`、`add x8,sp,#0x80`（[sp]=sp+0x80）、`add x8,sp,#0x150`、`sub x1,x29,#0xe0`（std::string sret）、`add x5,sp,#0x30`、`add x6,sp,#0xa0`、`add x7,sp,#0x120`、`mov w0,#2`。**0x80/0xa0 是缓冲区指针而非长度**，无 0xda/0xd8/0xa2 比较。
- core 调用后流程：`ldrsb w8,[sp,#0x27]; tbz`（SSO 判定）→ `ldrb w9,[sp,#0x167]`（std::string SSO flag）→ x2 = heap 指针或 SSO 缓冲（`csel x2,x9,x8,lt`，x8=sp+0x150）→ `w3=4`（NSUTF8StringEncoding）→ `+[NSString stringWithCString:encoding:]` → `blr [0x114d18608]+…`（全局回调）→ `[CFString@0x111bb7980 stringByAppendingString:]`。**输出是 NUL 结尾文本；core 返回 216 字符文本**。
- core 0x10d79752c 序言：`sub sp,sp,#0x7d0`；x19=sp；参数落 [x19+8]=w0/w2、[x19+0x1c]=w3、[x19+0x20]=x4、[x19+0x48]=x5、x27=x8；随后全为 CFF 伪装常量（0x9288/0x35b、0x3c7b/0xadc5、0x77b9/0xdd08、0x2031/0x8804、0x99e0/0x3bd 等 opaque predicate 与跳转加密），无直接长度常量。
- **b64 字母表扫描**：全二进制含 20 处标准 base64 字母表 + 7 处 URL-safe 字母表；但 core 区域 0x10d79752c..0x10d79b000 内 **0 处 adrp+add 引用字母表、0 处 `0x3d`('=') 立即数** → core 的字符生成/编码不直读静态字母表（可能经 CFF GOT 间接或 VM 内建表），**padding 无法静态确定**。
- 旧 9.38 结构类比：旧 raw = 16B `_IOS_HDR` + 83B = 99B → core=132 字符（99%3==0，无 pad）。9.54 core=216 字符两候选：**162B（无 pad，216=54×4）** 或 **160B（b64 带 "=="）**；等 218 全文 decode 定。

### 22.2 header=218 实测（Lead m03590，A 级）

- dynamic 硬读 `-length` 11/11 次 = **218 字符**；capture `xhs954_xyter6_20261109_0224.jsonl` sha256 `DF9C0BC7…`；currentToken=128 字符。
- → header = "XY"(2) + core(216)；此前「"XY"+128」透传假设**不成立**（130≠218），判级改「core 未知（PENDING）」，等全文后 decode。
- `pure/xyter.py` 已同步：`EXPECTED_HEADER_LEN=218`、`EXPECTED_CORE_LEN=216`、`CANDIDATE_RAW_LENS=(160,162)`；`build_from_dynamic()` 增加 len_ok 字段；新增 `decode_core(core)`（pad/raw_len/160|162 候选/raw_head_hex/xydata_head 版本头判定）；`build_shield(..., core=<216 字符>)` 可回放真值。
- self-test `_dbg_xyter31.py` 扩展后 ALL OK：218 假值 len_ok=True、decode 162B 无 pad / 160B 带 "=="；130 透传分支仍保留但已标注「若真值 130 才启用」。

### 21.10 reqAuthority → core 0x10d79752c 入参缓冲区静态结构图（脚本 _dbg_xyter44.py）

按 capstone 全函数存储点分析，core 调用（0x10d77ad8c）的实参落点与填充来源：

| 实参 | 栈地址 | 填充证据（最近 BL/存储） |
|---|---|---|
| w0 | — | `mov w0,#2`（模式常量） |
| x1 | x29-0xe0 | std::string sret（core 写入，返回后按 SSO flag 取 buffer） |
| x2 | w26 | `ldr w26,[0x114d18508-0x6505580]`（__TEXT 代码内嵌 32-bit 常量，CFF 数据） |
| x3 | w27 | `ldr w27,[sp,#0xc0]`（enum switch 值） |
| x4 | sp+0x10 | 前段 `mov w0,#0x20; bl 0x10fbac04c`(new) → `str x0,[sp,#0x10]`；后段 `str q0,[sp,#0x10]`(16B copy) |
| x5 | sp+0x30 | `bl 0x107c74a28(w0=4/5,...)` 系列、`ldr q0,[sp,#0x150]; str q0,[sp,#0x30]`、`ldr q0,[sp,#0x120]; str q0,[sp,#0x30]` |
| x6 | sp+0xa0 | `stp xzr,xzr,[sp,#0xa0]`、`str w8,#0x10`、`str q0,[sp,#0xa0]`（std::string 赋值序列） |
| x7 | sp+0x120 | `stp x8,x8`(0x0101..填充)、`str q0,[sp,#0x120]`（多次 16B copy/初始化） |
| [sp] | sp+0x80 | `stp xzr,xzr,[sp,#0x80]`、`ldur q0,[x29,#-0xe0]; str q0,[sp,#0x80]` |
| [sp+8] | w=[sp+0x2c] | 前段 `ldr w8,[sp,#0x2c]; str w8,[sp,#8]`（标志/长度） |
| x8 | 24B struct | core 内 0x10d79765c `stp xzr,xzr,[x27]; str xzr,[x27,#0x10]` → **x8 是 24B 输出/上下文结构**（被清零后由 core 填写） |

语义判读（B 级，待真值确认）：
- 6 个栈缓冲（x4–x7、[sp]、[sp+8]）由 Swift/C++ String 组装：分别来自 headers 处理、request 的 URL/path/HTTPHeaderFields、bodyData 的 length/bytes（0x10fe26800=length、0x10fc53460=bytes 已注解），以及 0x10d780108/0x10d780438/0x10d780dfc 三个 helper 的输出；
- x2=代码内嵌 32-bit 常量（疑版本/时间域），x3=enum（0/…/8 分支）；
- x1=std::string sret 返回 216 字符文本，x8 24B 结构为副输出；
- 说明 core 是“多输入 → base64 文本”的混合器，输入包含 headers/request/body 派生量与 code 常量，这与旧 9.38 sign_str 拼装思路一致（path+query+headers+body）。
- 该表是 argv 语义的静态证据；等 218 全文后可逐字段 diff（改一个 header/body 字节看 core 输出变化）定位具体参与字段。

## §22.3 core 0x10d79752c ABI 纠正 + emu 直跑成功（假值路径）

### ABI（A 级，reqAuthority 0x10d77a288 调用点 0x10d77ad48–0x10d77ad8c 反汇编）
| 参数 | 含义 | 证据 |
|---|---|---|
| w0 | 模式常量 = 2 | `mov w0,#2` |
| x1 | **std::string\* 输入串**（reqAuthority 侧更早逻辑构造） | `sub x1,x29,#0xe0`；core 只读不写 |
| x2 | 代码内嵌 u32 常量 | `ldr w26,[x8,x9]`，x8=GOT[0x114d18508]，x9=-0x6505580 |
| x3 | enum 值（本窗=6） | `ldr w27,[sp,#0xc0]` |
| x4..x7 | **std::string\* 输入串**（4 个） | `add x4,sp,#0x10` / `#0x30` / `#0xa0` / `#0x120` |
| [sp] | **std::string\* 输入串** | `add x8,sp,#0x80; str x8,[sp]` |
| [sp+8] | u32 标志 | `ldr w8,[sp,#0x2c]; str w8,[sp,#8]` |
| **x8** | **std::string\* 输出串**（base64 文本，非"24B 结构"） | `add x8,sp,#0x150`；core 返回后按 SSO 标志读 sp+0x150/[+0x158]/[+0x167]，再 NSString→`"XY"+输出` |

> 修正 §21.10/§22.1 的旧假设：x8 不是 24B 输出结构，而是输出 std::string 指针；x1 不是 sret 而是输入串。

### emu 直跑（scripts/devirt/_dbg_xyter52.py / _dbg_xyter52e.py）
- 输入：x1=32×'P'，x4=16×'A'，x5=20×'B'，x6=24×'C'，x7=16×'D'，[sp]=16×'E'，[sp+8]=0，x2=0，x3=6，x8=空 std::string。
- 结果：**ret x0=0，12,412 blocks / 4,129 unique，输出 std::string = 428 字符 base64，raw 320B**（与设备 216/162B 不同，因输入为假值）。
- 附加 shim：`std::string::erase(pos,len)`（本次补入 emu954.py；core 路径第一次卡点 `__ZNSt3__112basic_string...5eraseEmm` 已过）。
- 证据：核心先把 6 个输入串按「1B 长度 + 内容」序列化进栈缓冲（heap 镜像可见 `10 'A'×16 14 'B'×20 18 'C'×24 10 'D'×16 10 'E'×16` 重复 8 轮），随后 b64 输出。
- 写监视：1,909 次写 / 419 个 store 站点；产物 `artifacts/devirt954/xyter52_emu_probe.json`（含全部 writes: addr,size,value,pc + 输出文本 + 排序 store PC 表 + scratch 区 hex）。
- 高频 store PC：0x10d78f2cc/2e0/2f4/2fc（各 106）、0x10d796854/858/884/888/8b4/8b8/8e8/8ec（各 64，8 路展开的字节写出）。

### 下一步
1. 等 dynamic C' 窗给六个输入 std::string 全文 + x2/x3/[sp+8] → emu 直接重跑 core，对 core 输出 216 字符与 218 header。
2. 40 状态中「写 16/20/24B 的点」已初步定位为上述序列化缓冲写点（字节/8B store），待与真值路径对齐后逐个映射输出偏移 54/70/72/92/94/118/144/147。
3. fake ObjC 环境（reqAuthority 全链）作为后备：core 直跑已验证可行，优先用 core 直跑口径。

## §22.4 core 输入→输出长度规律 + 明文布局（差分探测，A 级）

### 长度规律（_dbg_xyter52g.py，12+8 组 sweep，artifacts/devirt954/xyter52_sweep2.json）
- 固定其余输入、只改 x1 长度 L：**out_len 与 raw_len 严格线性**：`raw_len = 256 + 2L`（L=0..64 全中；out_len = b64(raw_len)，如 L=32→raw 320/out 428，L=0→raw 256/out 344）。
- 6 个输入全空：raw_len=60/out_len=80。
- 一般公式（除全空外）：`raw_len ≈ 60 + 2*(6 + Σlen_i)`（例：baseline Σ=124 → 60+2*130=320 ✓；x1 空、其余 dummy Σ=92 → 60+2*98=256 ✓）。
- x2 只改内容不改长度；x3=0..7 只改内容（头部第 5-6 字节变化），**x3=8 触发另一条路径 raw_len=332（+12）**。
- 推论：真机 core=216 字符（raw 162B）→ 若同公式：162=60+2*51 → Σlen_i+6=51 → **六输入长度总和 ≈ 45B**；与设备 var 段 16/20/24 不符，说明设备路径的 header/base 尺寸不同（或 x3/会话参数使 head 段变长，device 已知 54B 恒定段 > 60 公式的 30B 头），待动态实参验证。

### 明文布局（_dbg_xyter52h.py 差分探测，artifacts/devirt954/xyter52_diff.json）
方法：基线 = x1='P'*32、x4=16×A、x5=20×B、x6=24×C、x7=16×D、[sp]=16×E、x2=0、x3=6；每次只改一个输入的字节值（P→Q、A→a…），对 b64 解码后的 raw 做逐字节 diff。结果（100% 位置 diff 值 == 输入 XOR 值 → **逐字节流式加密/keystream XOR**，不是分组混淆）：

| 输入 | 长度 | 第 1 份位置 | 第 2 份位置 |
|---|---|---|---|
| x1 | 32 | 7–38 | 168–199 |
| x4 | 16 | 40–55 | 201–216 |
| x5 | 20 | 57–76 | 218–237 |
| x6 | 24 | 79–102 | 240–263 |
| x7 | 16 | 105–120 | 266–281 |
| [sp] | 16 | 123–138 | 284–299 |

- 6 段均为「1B 长度 + 内容」TLV（长度字节如 0x20/0x10/0x14/0x18，位于各段数据前 1–2B 处）；第 2 份 = 第 1 份 **+161** 偏移，即同一 TLV 块被处理两次。
- raw 长度 320 = 159 + 2 + 159：实测 raw[0:159] == raw[161:320]（159/159 字节全等），中间 raw[159..160] 为 0x?? 0x07 两字节 → 输出结构为「块 A(≈160B) + 分隔 + 块 B(≈160B)」，两块的输入数据段位置一致。
- 头部：raw[0:7] 恒定前缀（dummy 环境 = `8c51af859c8681`，第 6/7 字节随 x1 长度/enum 变化，呈 keystream XOR 特征）；真机 raw 头为 `8efe000755699b…`（会话不同 → keystream 不同，支持 H2/H3「会话相关 keystream」）。
- 基线 raw 320B hex（完整，见 xyter52_diff.json）：8c51af859c8681bec12cf5f49901396194ec37e0c8faf124a5d60ed60fe3e81fa7dccd2a165aa2a1e8b778058d6ef5960aab6faf0096f39308ce5fa260e1e189e79cba8f0a01dd554a563ed7e8fe42c533a3c057df13ce43779f0b3148e488265d40e91771113e0a67263649f5129b7b798f8e7fbc162f2d590afdcedbf813eeab22a8af14250b8848710973cd3c876979457479b37d6e35ce06a6fe284af1
- b64 原文（428 字符，含尾部 '='）：jFGvhZyGgb7BLPX0mQE5YZTsN+DI+vEkpdYO1g/j6B+n3M0qFlqioei3eAWNbvWWCqtvrwCW85MIzl+iYOHhieecuo8KAd1VSlY+1+j+QsUzo8BX3xPOQ3efCzFI5IgmXUDpF3ERPgpnJjZJ9RKbe3mPjn+8Fi8tWQr9ztv4E+6rIqivFCULiEhxCXPNPIdpeUV0ebN9bjXOBqb+KErxAAeMUa+FnIaBvsEs9fSZATlhlOw34Mj68SSl1g7WD+PoH6fczSoWWqKh6Ld4BY1u9ZYKq2+vAJbzkwjOX6Jg4eGJ55y6jwoB3VVKVj7X6P5CxTOjwFffE85Dd58LMUjkiCZdQOkXcRE+CmcmNkn1Ept7eY+Of7wWLy1ZCv3O2/gT7qsiqK8UJQuISHEJc808h2l5RXR5s31uNc4Gpv4oSvE=

### 判定（更新 H1/H2/H3）
- 输出 = **TLV 拼接明文 XOR 位置相关 keystream → b64**：输入字节在 raw 中直现（XOR 证据 100%），非「仅 TLV+b64」；keystream 由会话材料决定（dummy 环境恒定，真机随机/会话固定）。
- 结构上 TLV 块被处理两次（copy1/copy2 偏移 161），与「先 encrypt 后 hmac 再拼接」或「双通道（iOS/双版本）」一致，待 40 状态写点确认。
- 真机 raw 162 与 dummy 320 的长度差异主要来自输入总长度不同（公式 raw≈60+2*(6+Σlen)）→ 动态实参到手后用同公式可直接核对。


## 22.5 PT160 / KS160 定稿（36/36 逐字节重建通过，A 级）

### 22.5.1 对齐定律
- `raw[0:2] = 8e fe`（固定头）。
- `raw[i+2] = PT[i] XOR KS[i]`（i=0..159）；等价于 `raw162 = 8efe || (PT160 XOR KS160)`。
- 反向：`KS[i] = 真机raw[i+2] XOR PT[i]`。

### 22.5.2 PT160 布局（逐字节核验，以 emu PT 缓冲 dump 为准）
```
[0:5)   = 02 af fa ec 01              (5B fixed header)
[5]=0a [6]=07 + "9540813"(7B)          (x1 = build_id, 7B)
[14]=24 + device_id(36B)               (x4, len 在 14；x4 前无 type)
[51]=10 + x5(16B)                      (x5，len 在 51，内容 52..67)
[68]=04 [69]=14 + x6(20B)              (x6)
[90]=05 [91]=18 + x7(24B)              (x7)
[116]=06 [117]=16 + sid(22B)           (sid 22 位数字串)
[140]=07 [141]=08                      (tail tag)
[142:144) f2 2B                         (逐请求变化，输入项)
[144:160) trailer 16B                   (同会话恒定，输入项)
```
- 与真机 raw 的偏差说明：raw 侧 x5 内容在 54..70 是对「+2 偏移」后的位置；PT 侧 x5 在 52..68。
- **来源**：`artifacts/devirt954/xyter_pt_ks_dump2.json`（base=0x7e0000001180，emu 运行 c12 row1 输入后 dump；heap 中多份增长中间态已排除）。

### 22.5.3 KS160
- `artifacts/devirt954/xyter_ks160.json`（sha256=b0529b70276940d1b30bff48fb8794ce3d865e674b8bddff57870c4a5c86e0e2）：
  - `ks_hex`（160B）：前 142B 由 36 条真机好配对（41 条剔除 idx34-38）逐位反解，**142/142 位唯一、零冲突**；
  - KS[142:160] 采用 emu 侧锚定（PT tail=0 假设）：`79457479b3756e3dce06a6fe284a71d00007`。
  - 该 18B 的「KS/PT 拆分」是等价选择（公式不变）；当前拆分使 tail 呈现「2B 变 + 16B 常」的 PT 结构，便于 pure 端建模。
- KS 前 6B 自检：PT[0]=0x02、KS[0]=0x02 → raw[2]=0x00；PT[1]=0xaf、KS[1]=0xa8 → raw[3]=0x07 —— 与真机 `8e fe 00 07` 一致。

### 22.5.4 全量重建（36/36）
- 公式：`raw162 = 8efe + (PT160 ^ KS160)`。
- 输入项：
  - f2：2B 逐请求随机样（36 条）：`2f7d 0478 117b 7045 4e4f 44c3 4743 5cef 58c4 5b7c 5773 ad6a aa3b a0a2 a32a b9c7 b45e b0c2 b314 8f68 84d3 82cd 9ea5 994b 97c9 9251 eeaa e927 e686 e250 ffae fa41 f036 ccc4 d608 d264`；对 r7/ts/r7 各 16 位切片候选 0 命中 → 按随机输入项处理。
  - trailer：03:01 窗 36 条恒为 `8480660ddd48a03bc5fc8eb4599a7157`（会话材料输入项，跨会话会变）。
- 实测 **RECON 36/36 逐字节 MATCH**（脚本 `scripts/devirt/_dbg_xyter72.py`，产物 `artifacts/devirt954/xyter_pt160_layout.json`，sha256=1a2ba2e854b31ff6fc5ca3cb7ae4c924a59dd6a8423d386088fcbff834aafd8e）。

### 22.5.5 产物清单与 hash
| 文件 | 说明 | sha256 |
|---|---|---|
| artifacts/devirt954/xyter_ks160.json | KS160 + 唯一位 + good rows | b0529b70276940d1b30bff48fb8794ce3d865e674b8bddff57870c4a5c86e0e2 |
| artifacts/devirt954/xyter_pt160_layout.json | PT160 布局 + f2 表 + trailer + 36/36 重建统计 | 1a2ba2e854b31ff6fc5ca3cb7ae4c924a59dd6a8423d386088fcbff834aafd8e |
| artifacts/devirt954/xyter_pt_ks_dump2.json | emu PT/raw dump 原始（base/pt/raw/all_bases） | 576d78ac1dd7d28e2d3cb78549303b4d0975f084a8def030eadec02c485529bc |
| artifacts/xyter/c12_cores_20261109_030115.jsonl | 真机 41 条输入/输出（36 条好配对） | 10C0AD4DE3BC066613D0ED4B62BC88F333C16C042B8F67FAE10FAA6644155D91 |

### 22.5.6 未解 / 边界
- f2 语义：未定位生成指令，不排除随机源（arc4random 类）；当前作为输入项。
- trailer 语义：窗内恒定、跨会话变化，未定位来源；当前作为会话材料输入项。
- KS tail（142..160）拆分依赖 emu 锚定；若后续拿到 XOR 前最终 PT 的直接 dump，可把拆分进一步硬化。
- writer 0x10d79cdb8 与 reqAuthority 0x10d77a288 的外层处理（单份选择/裁剪、0007 插入）仍按「外层取第一份 + 0007 头」实现，静态未最终定罪，纯算以 36/36 对拍为准。

### 22.5.7 pure 端可实现的确定性算法
```
def xyter_raw(build_id, device_id, x5, x6, x7, sid, f2, trailer):
    pt = build_pt160(...)          # 22.5.2 布局
    ks = bytes.fromhex(KS160_HEX)  # 22.5.3
    raw = b"\x8e\xfe" + bytes(a ^ b for a, b in zip(pt, ks))
    return raw
header = "XY" + std_b64(raw162)    # 期望长度 218；f2/trailer 作为输入项
```
（std_b64 = 标准 base64 无换行；216 字符正文 + "XY" = 218。）


## 22.6 pure/xyter.py 逐字节验收（36/36，A 级）

- 验收脚本：`scripts/devirt/verify_xyter.py`；样本：`artifacts/xyter/c12_cores_20261109_030115.jsonl`（41 条中剔除 idx34-38 坏配对 = 36 条好配对）。
- 调用 `pure.xyter.build_raw(device_id, sid_digits, x5, x6, x7, f2, trailer)`（f2/trailer 取自样本 raw 对应切片，作为输入项），与真机 `out_raw_hex` 逐字节比对：
  **PURE RAW MATCH 36/36**。
- `build_shield()` 输出长度 = **218**、前缀 "XY"、`decode_shield()` 回解 raw 与样本一致。
- 产物：`artifacts/devirt954/verify_xyter.json`（sha256=e83d6723cae21b3684aad19f4874b4debab6ba9ef14f18181f49b44b9556b37b，raw_match=36、total=36、fails=[]）。
- `pure/xyter.py` sha256=93596db8cae32b5176b1c9cdc8f5c606bd73cd36e0b1b41e8408eeb78e8945c6。

### 22.6.1 判级
- shield 头 = "XY" + base64(raw162) = 218 字符（A 级：layout+KS 36/36、pure 36/36、header 长度 218 硬采样）。
- f2（2B，逐请求随机）/ trailer（16B，同 launch 恒定）已按「输入项/会话材料」处理，语义未解但不阻塞主体。
- 剩余未解：f2/trailer 的生成指令与来源；`0x10d797588` [x29+0x18] 去向；外层「单份裁剪/0007 插入」的静态定罪（纯算以 36/36 对拍为准）。


## 23. task-31：shield 收尾三点静态定罪（static，2026-11-09）

判定级别：A = 静态可复核指令/字节证据；B = 部分证据/需动态确认。

### 23.1 ③ 外层「单份裁剪 + 0007 插入」= 负结果（A 级）

- **`00 07` 不是插入，是 XOR 结果**：静态/emu 实跑证明 PT 前 5 字节 = `x2`(u32 LE) ++ `x3`(u8)。dummy（x2=0,x3=6）PT 头 = `00 00 00 00 06 0a 20`；真机（x2=0xECFAAF02,x3=1）PT 头 = `02 af fa ec 01 0a 07`。真机 `raw[2:6] = PT[0:4] XOR KS[0:4] = 00 07 55 69`；`raw[0:2] = 8e fe` 为固定信封前缀。故 `8e fe | 00 07` 中并无外层插入的 `00 07`。
- **reqAuthority 尾段（0x10d77ad8c core 调用之后）不存在裁剪/插入**：调用点后仅
  `0x10d77ad90 ldrsb w8,[sp,#0x27]`（std::string SSO 长/短判定）、
  `0x10d77ada0 ldrb w9,[sp,#0x167]`、`0x10d77adc0 ldr x9,[sp,#0x150]`（SSO 缓冲/堆指针）、
  `0x10d77adb8` 取 NSString 类（[0x113597188]）、`0x10d77add4 bl 0x1100c9d60`（+stringWithCString:encoding:4）、
  `0x10d77adf8 blr [0x114d18608]+(-0xf980|0xf517<<16)`（中间回调）、
  `0x10d77adfc/0x10d77ae00` 取前缀 CFString 0x111bb7980、`0x10d77ae08 bl 0x1100c9120`（stringByAppendingString:）。
  区间内 **无 substr/长度搬移/中间插入指令**；不读 request 的既有头、不做 `valueForHTTPHeaderField:` 透传。
- 结论：emu 输出 320/322B（双份）与真机 162B（单份）的差异发生在 **core 内部状态**（B 级，见 23.3），不是 writer/reqAuthority 外层裁剪。

### 23.2 ② sp8 消费点（A 级静态 / B 级行为）

- 写入：`0x10d797588 ldr w8,[x29,#0x18]`（caller 的 [sp+8]）→ `0x10d79758c str w8,[x19,#0x3c]`（core ctx+0x3c）。
- 唯一消费点：`0x10d798674 ldr w10,[x19,#0x3c]` → `0x10d798678 sxtb w25,w10`、`0x10d79867c sbfx w27,w10,#8,#8`、`0x10d798680 lsr w20,w10,#0x10`。
- 该消费点被不透明谓词保护（0x10d798640–0x10d798690，调用 GOT 0x114d1e000+0x650/0x654 双值 add 后与 movk 常量比较），满足时才向 std::string(ctx+0x508) 追加：`0x10d798694 mov w1,#9`、`0x10d7986a0 mov w1,#4`、`0x10d7986ac mov x1,x25`、`0x10d7986b8 mov x1,x27`（镜像块 0x10d7986d8–0x10d798704）。
- emu 直跑 core（dummy 与真机实参各一次）中 **0x10d798674 未执行**（code_pcs 13,406/14k+ 不含），即该追加分支被跳过；与 dynamic「sp8=2 / -1 六种取值输出零差异」一致。→ A 级：sp8 仅喂该谓词分支；B 级：真机该分支是否执行需动态确认（不影响输出，故非必须）。

### 23.3 ① f2 / trailer（PT[142:160)）写入点（B 级未定 + 已排除）

- PT 由 std::string 递增组装（`0x10fbab740` push_back 单字节 / `0x10fbab680` append(ptr,len)），hook 记录到 37 次 append；PT 头部 `02 af fa ec 01 0a 07` 与各 TLV 段（x1/x4/x5/x6/x7/sid）均在 core 状态块内追加。
- **PT 尾部（offset 140 起）的写入来自 helper 0x101b2fae8**（返回地址序列 lr=0x101b2fb04/0x101b2fb10/0x101b2fb1c/0x101b2fb28/0x101b2fb34/0x101b2fb40/0x101b2fb4c/0x101b2fb58/0x101b2fb64）：该 helper 语义为「push tag(x1); push 0x08; push 8 字节 x2（按有符号字节拆成 8 次 push_back）」，即写入 `<tag=0x07><len=0x08><8B value>`。
- 真机实参跑 core 时该 8B value 在 emu 中全为 0；且真机 REF PT[142:144)=f2、PT[144:160)=trailer 与 6 个输入无确定关系（已排除：静态常量 0/86、1267 组输入/摘要组合 0/36、简单摘录 0/36）→ **f2/trailer 的 2B/16B 数据源为 core 外部的全局/会话材料**（B 级未定）。
- 另：core 旁 helper 0x101b2f9e8 从 __DATA 0x115a6d7b8 读 16 字节（原文 `"   else\n        "`）XOR 常数（0x57,0xa3,0x1d,0xe8,0x6c,0x92,0x3b,0xc5,0x7e,0x14,0xd9,0x40,0xb6,0x2f,0x81,0xfa）→ `77833d8d00e15ecf5e34f960960fa1da`；与 trailer 不一致，判定为**另一路**16B 常量解密 util（不是 trailer 源）。
- 单/双份：helper 0x101b2fae8 之后在 offset 0x9f 还出现 `push 0x80`（长串模式切换）与 append(2B) 等调用；emu 输出 2 份 stream 的根因仍定位在 core 内部状态（未拿到该状态注入），未在外层。

### 23.4 产物

- `artifacts/devirt954/xyter_tail_static.json`：reqauth 尾段反汇编、core 头/ sp8 消费点、append 记录（dummy + 真机 row0）、PT/REF 对照、helper 反汇编清单。
- 脚本：`scripts/devirt/_dbg_xyter73..81.py`（PT 探针、reqauth 尾段、sp8、append hook、helper 反汇编、真机实参重跑）。

### 23.5 未解 / 下一步（≤3 条）

1) f2（PT[142:144)）与 trailer（PT[144:160)）的全局/会话材料来源：建议 dynamic 在 0x10d77ad8c 前 dump core ctx 全量（尤其 ctx+0x3c 附近、ctx+0x6e8、ctx+0x618/0x508 的 std::string 长串），或在 helper 0x101b2fae8 入口记录 x1/x2 来源寄存器。
2) 单份/双份 core 内部状态：建议在 0x10d79752c 入口对比真机与 emu 的 ctx 前 0x60 字段（尤其 +0x18/+0x1c/+0x20/+0x48），找决定份数的分支。
3) sp8 分支是否真机执行（可选）：hook 0x10d798674 记录命中次数。
