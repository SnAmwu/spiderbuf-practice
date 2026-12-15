# 9.54 s1 producer 静态第二意见（task-9，独立于 xvm954）

版本锚点：小红书 iOS 9.54 / build 9540813，`binary_analysis/discover.954.bin`
sha256 `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89`。
纯静态报告：不连设备、不改 `pure/`、不写 xvm 实现。判官 = 动态 L4（lr 抓取）与 oracle 语料对照。

## TL;DR

1. **sign core `0x1035b9f8c` 不是 s1 生产者**（静态无 62B/56B 缓冲、无 base64 调用、无 s1 组装；只产 sig/nsig 32B hex 与返回 dict）。与 A 窗动态帧 P1=`0x1035c7708` 未产 62B 一致。
2. **`x-mini-s1` 头名不是静态 cstring**：由一次性 XOR 解码 thunk `0x1019fdc48`（Lead 动态命中）在运行时把编码字节 `0x114727a7c+` 解码写入全局串 `0x1147266f6`，再以 `stlrb 0` 标记已解码。`vd` 名字同理：thunk `0x1019fdfd8` → `0x11472673e`。⇒ 头名拼接点只能靠 lr 动态定位，静态 xref 不可得。
3. **全二进制 base64 编码器 = `0x10358f0c8`**（唯一 BL 调用点 `0x1035ca860`，位于 encrypt+b64 包装 `0x1035ca7f4` 内）。这是 **动态 hook 首选点**：抓 (buf,len)，`len==62` 的那次调用就是 s1 的 b64 前字节。
4. s1 值生产链为「注册表分派 + 块加密 + b64」形态（见 §3），但**尚未静态证明 62B 组装**——列为 B/C 级候选；其中 `0x1035cce60` 的输出是 BE32 长度前缀拼接，与 s1 的 6B 外壳 `BE16(ctr)+00 00 00 01` 形态不符。

## 1. s1 事实（语料实证，来自 `oracle/sign_corpus.jsonl`）

- `x-mini-s1` = 标准 base64（带 `=` padding）of **62B**：`6B shell + 56B pay56`；b64 长度 84。
- shell = `BE16(ctr) + 00 00 00 01`：实例 `00ae00000001`(ctr=174)、`000100000001`(ctr=1)、`000200000001`(ctr=2)。
- `s1_ctr` 与 `mua_c` 不同源（174 vs 333；1 vs 1；2 vs 3）⇒ ctr 是独立计数器，不是 mua.c。
- pay56 每位置 ~256 不同值、无常量（Lead 统计）；样例 pay56 见 `oracle/sign_corpus.jsonl` 首条。

## 2. 名称解码 thunk（解释「静态找不到 x-mini-s1」）

- `0x1019fdc48`（'x-mini-s1'，Lead L4 动态命中）：`adrp x8,#0x114727000; add x8,#0xa86; ldarb` 取 flag；若未解码则逐字节读 `[0x114727a7c+i]`，与位置常量 XOR（实例：`[9+1]^0x33`、`[9+8]^0x5a`、`[9+3]^0x34`、`[9+10]^0x59`…）写入 `[0x1147266f6+i]`，最后 `stlrb wzr,[x8]`（置 0 = 已解码）。**BL 调用者 0（间接调用）**。
- `0x1019fdfd8`（'vd'）：同构，编码源 `0x114727aab+` → 目标 `0x11472673e`（写 `[0x73e+2]`、`[0x73e]`…）。
- 静态 xref 结果：`0x1147266f6` / `0x11472673e` 只被对应解码 thunk 自身引用；`0x114727a7c`/`0x114727aab` 为只写区 ⇒ 头名消费点在别处/由 lr 决定，静态无法闭合到 header 组装点。

## 3. s1 值侧候选链（+securityEncrypt: 门面）

### 3.1 `+securityEncrypt:` = 0x103591eb8（TITiny 类方法，`@24@0:8@16`，单参 NSData→NSString）

wrapper 流程（`dis_securityEncrypt_wrapper.txt`）：retain 参数 → 取 bytes/length（0x107cb5728 / 0x107d9d108）→
`mov x1,x0(len); add x8,sp,#8; mov x0,x20(bytes); bl 0x1035ca904` → 输出 slice{ptr,len} → `String(data:encoding:)`
（0x107cae068，编码常量 0x113597178）→ 返回 NSString/String。
**TITiny 唯一「二进制进、字符串出」的公开类方法**（OBJC 方法表见 `scripts/sig/objc.py methods TITiny`）。

### 3.2 `0x1035ca904` = 注册表分派 thunk（惰性单例）

- guard flag：`[0x114728380] + 0xFFFFFFFFF1FA1E30`（= `mov x22,#-0xe1d0; movk #0xf1fa,lsl#16`）→ `ldarb; tst #1; cset eq` 选表索引；
- 表 `0x11472d240`（本工作实测 2 槽）：
  - idx0 raw `0x001000000af56208` → rebase 后 target **`0x1035ca9b8`**（flag bit=1 快路径）
  - idx1 raw `0x001000000af561bc` → **`0x1035ca96c`**（未初始化慢路径：`0x107d9c314` 锁 → `0x1035ca764` 造单例 → `0x107d9c318` 解锁）
  - 解码式：`slot_raw = 0x100000000 + (u64 & 0xFFFFFFFFF)`，`target = slot_raw + MASK`，MASK=`0xFFFFFFFFF86747B0`（`mov #-0xb850; movk #0xf867`）。
- 分派终结：`x22 = 单例(0x114726930)`；`bl 0x1035cd1b8(self+0x9e0, self+0x18, self+0x9e0)` 得索引 w0；`x0=[单例向量[w0]]`（16B node）→ `x8=[node]`（vtable）→ `x3=[x8+0x10]` → **tail-call vtable[2]**。
- 单例构造 `0x1035cc9a0`：0x18B 头 + 0x9c8B 哈希表 + 2 个 16B node（`0x107d9c2c4` malloc(0x10)，node=[vtable,index]；vtable `0x1113d4580`/`0x1113d45c8` 在 __DATA_CONST）。

### 3.3 层二：closure operator() = `0x1035cccbc`（vtable[2]，两 node 共用）

- 调 `0x10358eedc(&out, x1, x2)` → `0x10358f49c(&out, 0x10)` → `0x10358f578(&out, key=0x114726747, 0x10, key+0x10, 0x10)`：**16B 块加密（AES-128-CBC 形态，静态 key/IV）**；
- 组装 `0x11472671e` 处 **长度 0x20 的静态字符串**；构造两个 Swift String 结构（sp-0x48 / sp+0x48）；
- `ldr x8,[x19]; ldr x9,[x8,#0x18]; ... blr x9` → **tail-call vtable[3]**（实现）。
- 实现按 node 索引二选一：**`0x1035cce60`（idx0）** / **`0x1035cd034`（idx1）**。

### 3.4 `0x1035cce60`（idx0 实现）= BE32 长度前缀拼接器

用 String builder（vtable `0x1113d45b0`，append via `bl 0x1028fb464`）依次写：
`BE32(node index)`（`rev w8`）、`BE32(lenA)` + A、`BE32(lenB)` + B（A/B = 传入两 String），最后整体拷到 out（24B String 结构）。
⇒ 输出**不含** s1 的 `BE16(ctr)+00000001` 外壳；更像另一类「dig/参数串」构造。

### 3.5 `0x1035ca7f4` = encrypt + base64 包装

- 结构：与 §3.2 同样的注册表 lookup（`add x0,x0,#0x9e0; add x1,x21,#0x18; bl 0x1035cd1b8`）→ `blr x9`（虚拟实现，out=`sp+0x28`）→ `ldp x0,x8,[sp,#0x28]; sub x1,x8,x0` → **`bl 0x10358f0c8`（base64 编码器）**（`0x1035ca860`）。
- `0x10358f0c8` 全二进制唯一 BL 调用点 = `0x1035ca860`；旧候选 `0x10358f0d4` **0 调用者**（它不是被调 b64）。
- 调用者：`0x1035ca7f4` ← 唯一 BL = `0x10359d1b4`，位于 **4 参大函数 `0x10359cc74`**（flattened，MASK `0xFFFFFFFFFFC6...`，函数入口 `stp x28,x27,[sp,#-0x60]!`，帧 0x830；**无直接 BL 调用者** → 间接调用；内部：`0x1035ca764` 单例、`0x1035ca664` 16B 块加密 helper、String 拼接 `0x103258c34`/`0x1032517ec`、尾部 `blr x8` 间接调用）。
- `0x1035ca664`：`0x10358eedc(&out,x0,x1)` → `0x10358f49c(&out,0x10)` → `0x10358f578(&out, 0x114726747, 0x10, +0x10, 0x10)` → 构 String；⇒ **16B 密文**，与 pay56=56B 不同（56 ≠ 16, 48, 64）。

## 4. 候选表

| VA | 证据 | 输入材料 | 相位关系 | 等级 |
|---|---|---|---|---|
| `0x1019fdc48` | XOR 解码 thunk，Lead L4 动态命中 'x-mini-s1'；写 `0x1147266f6` | 编码字节 `0x114727a7c+` | 任意（惰性一次） | A（名字，非值） |
| `0x10358f0c8` | 全二进制唯一被调 base64 编码器，唯一调用点 `0x1035ca860` | (bytes,len) | 请求组装期（很可能与 s1 同点） | A（编码器），**值待抓** |
| `0x1035ca7f4` | encrypt→b64 包装；唯一调用者 `0x10359cc74` | 明文 bytes/NSData | 请求组装期 | B |
| `0x10359cc74` | 4 参间接函数，内部含单例/16B 加密/b64/String 组装 | 4 参（含义待定） | 请求组装期 | B |
| `0x1035cce60` / `0x1035cd034` | 注册表实现 idx0/idx1；idx0 = BE32 长度拼接 | 两 String | 同上 | C（形态不符 62B） |
| `0x1035cccbc` | closure operator：16B 块加密（静态 key 0x114726747） | string/bytes | 同上 | C |
| `0x1035b9f8c` (sign core) | 静态无 62B/56B 缓冲、无 b64、无 s1 组装 | — | — | 排除（与 A 窗动态一致） |

## 5. 与 xvm954 结论的异同

- 一致：s1 **不在 sign core**；pay56 与 lane 的 x26 缓冲（`sp+0x1000`/`sp+0x25a8`/`sp+0x2630`）**无静态共享证据**（core 不引用 62/56 长度、不建 62B 缓冲；全部 s1 候选链都在 core 之外且不引用 core 栈帧）。
- 本报告独立新增：① `x-mini-s1` 名字由 `0x1019fdc48` 运行时解码（解释静态 cstring 缺失）；② base64 编码器 `0x10358f0c8` 与唯一调用点；③ `+securityEncrypt:` → 注册表分派 → 16B 块加密 → b64 的完整门面链；④ `0x1035cce60` 输出形态与 s1 外壳不符（排除一类「加密即 s1」假设）。

## 6. 未解 / 无证据清单

1. 未定位「写 6B shell（BE16 ctr + 00000001）+ 56B」的组装指令序列（无 `strb` 链/常量 56 专用点；全文本 movz #0x38 站点 8027 个，无判别性）。
2. 未证明 `+securityEncrypt:` 的输出就是 s1（也可能产出 vd/其他字段）；反之亦然——只能靠动态抓 (len=62) 判定。
3. ctr 计数器来源未定位（候选：全局 u16/u32，需 hook 自增点）。
4. `0x10359cc74` 四参含义、`0x1035cd1b8` 注册表 key 计算、`0x10358f578` 具体算法未展开。
5. `0x1035cd034`（idx1 实现）未反汇编完（本轮上下文边界，形状待补）。
6. 56/62 长度常量全文本扫描无判别性（0x38 站点 8027、0x3e 站点 564），不足以静态闭环。

## 7. 给动态 L4 的最小钩子清单（优先级序）

1. `0x10358f0c8`（base64 编码器）入参：x0=buf, x1=len, x8=out。**过滤 len==62**，dump 62B（= s1 b64 前字节）与 lr。这一步直接给出 s1 组装点与其上游。
2. `0x1035ca7f4` 入参 (x1=bytes?, x2=len?)：确认 encrypt 明文长度（56?）与返回。
3. `0x1035cce60` / `0x1035cd034` 出参：确认 16B/多长密文与 node index 选择。
4. `0x1019fdc48` 返回点：抓 lr = header 名组装点，随后在该 lr + 调用链上抓 s1 值（与 1/2 交叉验证）。
5. `0x10359cc74` 入口：抓 4 参，判断是否含 NSData/56B 明文。

## 8. 复现 / 文件

- 探针脚本（均在 `binary_analysis/lane954/`）：`t_s1_str.py`（bytes/refs/dis/**callers**）、`t_addrrefs.py`（adrp+add/ldr 地址材料化点）、`t_fixup_slots.py`（chained-fixup 槽反查）、`t_prologue.py`（函数序言）、`t_imm_scan.py`（movz 立即数扫描）、`t_bl_callers.py`（BL 调用者）。
- 既有转储：`dis_s1_helpers.txt`、`dis_s1_wrapper.txt`、`dis_securityEncrypt_core.txt`、`dis_securityEncrypt_wrapper.txt`、`dis_core_full.txt`。
- 证据口径：所有 VA 来自 `discover.954.bin`（vaddr 直接寻址）；静态结论等级按 CLAUDE 证据门标注（A=实测/双证，B=链式静态可核，C=形态推断）。

## 9. 变更历史

- 2026-11-08 第一版（lane954）：名称 thunk、base64 编码器、+securityEncrypt: 门面链、候选表、L4 钩子清单。
