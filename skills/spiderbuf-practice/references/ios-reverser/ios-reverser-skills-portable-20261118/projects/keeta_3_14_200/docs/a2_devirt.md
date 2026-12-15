# Keeta 3.14.200 `a2` 摘要器去虚拟化记录（jg_vmp VM）

- 目标版本：Keeta `3.14.200`（`CFBundleShortVersionString`）
- 目标二进制：`ipa/Keeta.orig`（thin arm64，`__TEXT` vmaddr `0x100000000`，367295 个函数）
- 范围：**纯本地静态 + unicorn 仿真**；本轮不连接设备、不使用 frida/MCP。
- 结论状态（2026-11-15）：**未复现（0/12 条真值 MATCH）**。已把整条链的静态结构、VM 机制、host-call 桥、输出写点全部定位；剩余缺口收敛为"外层 VM 在仿真里从不读取 canon 内容 ⇒ 仿真在某个 native 依赖点发生分叉"。字段级未解清单见 §10。

---

## 1. 结论摘要

| 项 | 结论 |
|---|---|
| a2 生成入口 | wrapper `0x1003855f4`（64B），`bl 0x10038fd80` 在 `0x100385624` |
| VM 引擎 | **jg_vmp**（VMP 库）。RTTI 名 `N6jg_vmp4TypeE` / `N6jg_vmp11IntegerTypeE` / `N6jg_vmp10StructTypeE` / `7LVectorIcE` |
| a2 blob | `va=0x10350a5e4`, `len=0x2080`(8320)，globals `va=0x1042ad8d0` |
| 执行器 | `0x10038ff90`（entry `0x10038fd80`；executor 内部再用 90 状态机 `0x100397a6c`） |
| 输出槽 | VM entry 返回 `ctx[0]`（`ctx=malloc(0x18)`），三条返回路径宽度不同（16/32/64 位符号扩展） |
| 输出写点 | `0x10039ae98 str x8,[x9]`（`x9=ctx`，`x8=[x20]`）；全 run 只出现 1 次 |
| 嵌套 VM | 外层 VM 经 host-call 调 helper `0x100385634` → 再调 sub-VM wrapper `0x10030eca0`（blob `0x1034E1424`, len `0x3D8`, globals `0x1042A4170`） |
| 仿真结果 | `insn=482669`，`stop=None`（正常收尾），`x0=NULL`，`ctx[0]=0`，**canon_reads=0**，外层 executor 状态码 = 3 |
| 是否纯函数 | **不是**。真机同 canon 连打 3 次：`bytes[0:8]`+`bytes[10:16]` 稳定，`bytes[8]`/`bytes[9]` 每次变化（±计数器，两字节同增同减） |
| 纯算函数 | 未产出（`scripts/a2_vm.py` 提供诚实的 `A2Unresolved` + 判据工具 + 仿真诊断入口） |

**本轮的硬结论（可复核）**：`a2` 的 16 字节不像任何标准哈希；外层 VM 在仿真中从未解引用 canon 指针；因此当前仿真路径与真机不等价，`a2` 必须靠 **jg_vmp VM 语义完整还原** 才能纯算。

---

## 2. 调用链与 wrapper 约定

### 2.1 真实调用者

`0x1002f1c3c..0x1002f1c54`（serializer 内）：

```
0x1002f1c3c ldr x0,[x28,#0x48]      ; canon ptr
0x1002f1c40 ldr x1,[x28,#0x38]      ; canon len
0x1002f1c44 mov w5,#1
0x1002f1c48 str x1,[x19,#0x48]
0x1002f1c4c mov x3,x25              ; uuid std::string*
0x1002f1c50 mov w4,#0
0x1002f1c54 bl #0x1003855f4         ; a2 wrapper
0x1002f1c68 str x0,[x28,#0x240]     ; 返回指针入对象
0x1002f1c70 str x0,[x8]             ; 与 [x28,#0x120] 双写
0x1002f1c80 cmp x9,#0 / cset w9,eq / strb w9,[x19,#0x19f]   ; 记录"返回是否为空"
```

⇒ 调用方语义：`a2 = f(canon_ptr, canon_len, ctx_str*, uuid_str*, w4, w5)`；`w4=0,w5=1` = HTTP canon，`w4=1,w5=0` = 设备指纹 KV canon。

### 2.2 wrapper `0x1003855f4`（64B）

```
sub sp,sp,#0x40
stp x29,x30,[sp,#0x30]
add x29,sp,#0x30
stp x4,x5,[sp,#0x20]        ; argblk[4],[5]
stp x2,x3,[sp,#0x10]        ; argblk[2],[3]
adrp x8,#0x10350a000 ; add x8,#0x5e4    ; blob
stp x0,x1,[sp]                          ; argblk[0],[1]
adrp x2,#0x1042ad000 ; add x2,#0x8d0    ; globals
mov w1,#0x2080                          ; blob len
mov x0,x8
bl #0x10038fd80                         ; VM entry
ldp x29,x30,[sp,#0x30]
add sp,sp,#0x40
ret
```

**关键**：`x4` 传给 VM entry 的是 `x29+0x10` = wrapper 栈帧上那 6 个 qword 的地址（`argblk`），VM 通过它读原始 6 参数。因此 **必须从 wrapper `0x1003855f4` 起跑**，不能直接调 `0x10038ff90`。

起跑设置（与 `scripts/vm_key_uni.py::run_wrapper` 一致）：

```
sp0 = STACK_BASE + STACK_SIZE - 0x800
sp  = sp0 ; x29 = sp0 ; x30 = lr = UNTIL
x0 = canon_p ; x1 = len(canon) ; x2 = ctx std::string* ; x3 = uuid std::string*
x4 = w4 ; x5 = w5
emu_start(0x1003855f4, UNTIL)
```

实测 argblk（case 0）：`[0x200000000000, 0x623, 0x200000000640, 0x200000000660, 0x0, 0x1]`，`0x623 == 1571 == len(canon)` ⇒ **起跑参数正确**。

### 2.3 VM entry `0x10038fd80`

prologue（实跑走 state 6 → `0x10038feec`）：

```
0x10038feec sub sp,sp,#0x40
0x10038fef0 x20=x2 ; x21=x1 ; x22=x0
0x10038ff10 mov w0,#0x18
0x10038ff14 bl __Znwm                 ; ctx = malloc(0x18)
0x10038ff20 stp xzr,xzr,[x19]         ; ctx[0..0x10] = 0
0x10038ff24 strb wzr,[x19,#0x10]      ; ctx tag
0x10038ff28 add x8,x29,#0x10 ; str x8,[sp,#8]
0x10038ff30 add x4,x29,#0x10          ; x4 = &argblk
0x10038ff34..40 x0=ctx x1=blob x2=blen x3=globals
0x10038ff44 bl #0x10038ff90           ; executor(ctx, blob, len, globals, argblk)
0x10038ff50 cbz w0, <state by status>
```

返回路径（三条，都读 `ctx[0]`）：

| executor 状态 | 代码 | 宽度 |
|---|---|---|
| `w0==0` | `0x10038fea8 ldr x0,[x19]; sxth x20,w0` | 16 位符号扩展 |
| `w0==2` | `0x10038fdd4 ldr x0,[x19]; sxtw x20,w0` | 32 位 |
| 其它 | `0x10038fdf8 ldr x0,[x19]; mov x20,x0` | 64 位 |

收尾：`0x10038fe70 bl _bzero(ctx)` → `0x10038fe80 bl __ZdlPv(ctx)` → `0x10038fe90 mov x0,x20; ret`。
⇒ **`a2` 指针 = `ctx[0]`**，与真机 hook 到的 `r.p/r.q0` 一致（`r.q0` = 返回指针前 8 字节）。

### 2.4 二进制内指向 wrapper 的引用

只有 2 处，均在 `__const`：`0x1042a3098`、`0x1042ada40`（后者是 globals 派发表槽）。

---

## 3. VM 机制（jg_vmp）

### 3.1 结构

| 组成 | 值 |
|---|---|
| entry | `0x10038fd80`（8 项状态表 @ `0x10038fdb0`） |
| executor | `0x10038ff90`（主状态机；内部 bl `0x100397a6c`，90 项状态表 @ `0x100397a9c`） |
| 状态分派 trampoline | `0x1002d47ec`（`target = x30 + u32ptr`） |
| 主 call 站点 | `0x100392150..0x100392188`（7 参数 → `0x100397a6c`；`0x100392170 mov x20,x0` 即状态码） |
| executor 返回 | `0x100390e24 mov x0,x20`（状态码在 x20） |
| blob | `0x10350a5e4`, `0x2080` B：**LSB-first 位流**，6-bit chunk = 5 数据位 + bit5 续位 |

blob 位流解码器（已确认）：`0x100394ad4 strb w24,[x23,x25]` 的循环（1610 次执行）——

```
x23 = calloc(len+1) ; x25 = 0 ; w26 = len
loop: w24 = getbits(6)
      while (w24 & 0x20):
          w24 = (getbits(6) & 0x1f) << w27 | (w24 & 0x1f) ; w27 += 5
      strb w24,[x23,x25++] ; until x25 == w26
```

⇒ blob 是**压缩字符串/元数据池**，不是"逐条 opcode 的明文指令流"。

### 3.2 globals 派发表

`0x1042ad8d0`（外层）与 `0x1042a4170`（sub-VM）都是**宿主函数指针表**（运行期由 unicorn 从 mach-o 段正常加载，非零）。外层关键槽：

| 偏移 | 值 | 含义 |
|---|---|---|
| `+0x80` | `0x100385634` | **native helper（uuid → 32B 材料）** |
| `+0xf0` | `0x10030eca0` | **sub-VM 调用原语** |
| `+0xe8` | `0x1003305b8` | 另一个宿主函数 |

### 3.3 jg_vmp native host-call 桥（`0x1003a4000..0x1003a40bc`）

```
0x1003a4000 stp x29,x30,[x1]              ; 保存 helper 帧
0x1003a4004 mov x9,sp ; str x9,[x1,#0x20] ; mov x29,x1 ; mov sp,x0
0x1003a4014 mov x9,x2                     ; x9 = 目标函数
0x1003a401c stp x3,x4,[x29,#0x10]
0x1003a4020 tbz w4,#7,0x1003a4034         ; bit7 = 是否恢复 SIMD 参数
0x1003a4034..40 ldp x0..x7,[sp,#0x80..]   ; ★ 参数从 VM 栈取
0x1003a4044 add sp,sp,#0xc0
0x1003a4048 blr x9                        ; ★ 调用 helper
0x1003a4060 adr x5,#0x1003a4070 ; and w4,w4,#0x1f ; add x5,x5,x4,lsl#3 ; br x5
0x1003a4070 b 0x1003a4170                 ; variant 0: 不回写
0x1003a4078 str x0,[x3]                   ; variant 1: 回写 1×u64
0x1003a4080 stp x0,x1,[x3]                ; variant 2: 回写 2×u64
0x1003a40b0 st4 {v0..v3}[0],[x3]          ; variant 8 (SIMD)
```

⇒ 桥签名：**`x0`=新 sp、`x1`=helper 栈帧、`x2`=helper 地址、`x3`=回写目的、`x4`=变体号、`x5..x7` 透传**。
**注意**：`variant` 决定 helper 返回值如何回写给 VM —— 这是理解 helper 输出的关键（外层那次 `variant=1`，只回写 1 个 u64）。

---

## 4. 外层 VM 实测行为（case 0）

### 4.1 12 次 host-call（全量枚举）

`scripts/a2_hostcalls.py`（hook `0x1003a4048`）：

```
insn=323  fn=0x1002d5248   args=[0x10504ec00 0x10350dd90 0x28 0x10 ...]   ; 字符串表懒解码
insn=342  fn=0x300000000210 args=[0x2000000118f0 0x200000000660 ...]      ; basic_string 拷贝构造(槽)
insn=347  fn=0x100385634   args=[0x200000000660 0x200000011910 0x0 0x200000000660 ...]  ; ★ helper
insn=439  fn=0x3000000069e0 (basic_string 族)
insn=444  fn=0x10030eb5c
insn=463  fn=0x100310a74
insn=479  fn=0x300000000240 (basic_string operator=)
insn=484  fn=0x300000000230 (~basic_string)
insn=489  fn=0x3000000069d0
insn=494  fn=0x3000000069e0
insn=499  fn=0x300000000230 (~basic_string)
insn=525  fn=0x3000000009a0
```

**结论：外层 VM 全程只调用 1 个业务 native 函数 `0x100385634`，且其参数里没有 canon。** 全 run 内 `canon_ptr` 只被写 2 次、被读 **0** 次：

- `insn=8   pc=0x100385610 -> [0x7ff0001ff7c0]=canon_ptr`（wrapper 存 argblk）
- `insn=404425 pc=0x100390da8 -> [0x200000000740]=canon_ptr`（VM 存进 VMLocal）

VMLocal（`0x200000000730`，size 19024）头 0x80：

```
+0x00 = 0x18
+0x08 = 0x318
+0x10 = canon_ptr (0x200000000000)
+0x28 = 0x623  (1571 = canon len)
+0x40 = 0x200000000640 (ctx std::string*)
+0x50 = 0x200000000660 (uuid std::string*)
```

⇒ **VM 确实"看见"了 canon 的指针与长度，但此后从不解引用它。**

### 4.2 helper `0x100385634` 语义（真机 + 仿真一致）

- 入参（真机 & 仿真）：`x0 = uuid std::string*`（`6fa25bc1-3aca-4845-a719-b009c3b3092a`，len 0x24）、`x1 = 空 short string`、`x2 ∈ {0,1}`、`x3 = 与 x0 同指针`（out/工作槽）、`x8 = 栈上 24B 零串`。
- 真机返回值：**非空堆指针，前 32 字节只有 2 种**（`x2=0` → `808c90ded5dc95e7e7d185a9b7f3f7d483f6ed83838ff7c8abc2ccf8a1dfb7e1`；`x2=1` → `c6b0b6d3c98d9185c1c49fd4cced878dd7d9dd82c8d1faf9a2e3c6cabfd3adc5`）⇒ **helper 是"按 uuid 派生 32B 材料"的 KDF，不是摘要本体**。
- 内部流程（仿真取证）：

```
0x100385708 strlen(0x10504EC12)                 ; 懒解码出的表名
0x1003857a0 0x1002d5248(0x10504ec20, 0x10350a5a0, 0x30, 0x43)   ; 第二张编码字符串表 key=0x43
0x1003857c8 __Znwm(x25) ; 构造 libc++ 长串 x23
0x1003857e4 _memcpy(x26, 0x10504EC12, x24)
0x100385804 x8=x19 ; x0=x23 ; x1=x22 ; bl 0x10030eca0   ; ★ 调 sub-VM
```

- **bss 表 `0x10504EC12` 在首次调用时被懒解码成 `"a0"`（2 字节）**（`scripts/a2_dbg9.py` 实测：`W 0x10504ec12=0x61('a')`、`W 0x10504ec13=0x30('0')`，随后 once 标志置 1）。⇒ sub-VM 的输入串是 `"a0"`。
- sub-VM 调用（`0x10030eca0`，48B wrapper）：
  `[sp+0]=x8(out 槽)、[sp+8]=x0(in 串)、[sp+0x10]=x1&1`；`blob=0x1034E1424 len=0x3D8 globals=0x1042A4170`；`bl 0x10038fd80` 在 `0x10030ecd0`。
- 实测 argblk：`[0x7ff0001ff3e0(out), 0x7ff0001ff3c0("a0"), 0x0, 0x0, 0x7ff0001ff440, 0x100385814]`。
- **sub-VM 返回 0，且从不写 out 槽**（out 槽 pre/post 都是 24B 全 0）⇒ helper 走 `0x10038584c cbz x3`（长度 0）→ `0x100385950` 返回 0。

### 4.3 sub-VM（`0x1034E1424`）实测

- 执行窗口 60431 条指令，内层 executor 返回 **0**（不是 3），自己的 ctx 也全 0。
- 内部 8 次 host-call：`0x3000000069e0/69d0/230/240`（libc++ basic_string 槽）、`0x10030eb5c`、`0x100310a74`，以及 `0x10030ec...` 族。
- stub 164 次 / 15 名（`__Znam 48 / __Znwm 42 / __ZdaPv 24 / _calloc 16 / _free 10 / __ZdlPv 7 / ___dynamic_cast 4 / mutex 4 / _memcpy 2 / _memset 2 / basic_string 3 / __call_once 1 / _bzero 1`）——**无任何密码学 stub**。
- 读 `0x105151558`（jg_vmp 运行期单例）的宿主函数 `0x10030ebe8` / `0x100310cc8` 都是 `cbz x8 → 走"未初始化"分支`，而该 cell 在仿真里恒为 0（写入者只有 `0x1002e8b2c`，是懒创建访问器，仿真中未被调用）。

### 4.4 输出写点 = 唯一的 ctx 写入

`0x10038ff20` 的 ctx（`0x2000000006b0`）全 run 只有 4 次写：2 次 prologue 清零 + **`insn=476893 pc=0x10039ae98 str x8,[x9]`**（`x9=ctx`，`x8=[x20]`，`x20=0x200000005168`，`*x20=0`），第 4 次是收尾读。

上游分派：`0x10039c164 cmp w0,#1 ; b.ne 0x10039ae88` —— 实跑该点 `w0=0xed`（不是 1）⇒ 走 `b.ne` 的"非成功"路径，把**空结果槽**写进 `ctx[0]`。

---

## 5. 真机侧铁证（lead 采集，供对照）

- `capture/a2dig1_device.jsonl`：12 条完整 (canon, w4=0, w5=1, 16B digest)。
- `capture/a2vmint1_device.jsonl`：30 条 `A2WRAP`（含 4 条 `w4=1`），但只有 canon 前 96 hex + 总 len。
- `capture/a2oracle2_device.jsonl`：41 条 `VEC`。
  - 空 canon（len=0）→ 返回 **NULL**。
  - **同一 97B canon 连打 3 次**：`bytes[0:8]` 稳定，`bytes[8]`/`bytes[9]` 每次变，`bytes[10:16]` 稳定（`c0f2cefc` / `c7f5cefc` / `c6f4cefc`）。
  - canon 改 1 字节 → 16 字节全变。
  - `w4/w5` 四种组合同一 canon → 四种结果。
  ⇒ **判据应改为 `mask(dig, 8, 9)` 的 14 字节**；`bytes[8:10]` 是 16-bit 计数/序号混入。
- helper 真机 hook 30 次：`x0=uuid std::string`、`x1=空串`、`x2 ∈ {0,1}`、返回值 32B 材料 2 种（见 §4.2）。

---

## 6. 已排除的假设（附证据）

| # | 假设 | 证据 | 结论 |
|---|---|---|---|
| 1 | a2 = 标准哈希（md5/sha1/sha256/sha512/sha3/blake2b/blake2s/SM3/xxh64/murmur3-128） | `scripts/a2_hash_probe.py`、`a2_hash_probe2.py`：11 哈希 × 10 输入变体 × 5 截断 = 0 命中 | 排除 |
| 2 | a2 = 标准哈希 + 逐字节常量 XOR | 同上，3 条解 9 条验，0 命中 | 排除 |
| 3 | a2 = 上述哈希的 **14 字节 mask 判据** 命中 | `scripts/a2_mask_probe.py`：11 哈希 × 11 变体做 mask 比对 + per-byte XOR，**0 命中** | 排除 |
| 4 | `___dynamic_cast` 返回 0 导致 VM 走错分支 | 实现最小 RTTI（沿 `__base_type` 链匹配）；`--dyncast rtti/this/zero` 三模式均 `canon_reads=0`、`dig=None` | 非阻塞 |
| 5 | `__call_once` 桩少设 x0（真 bug，已修 `vm_uni.py`） | 修复后行为不变 | 已修，非根因 |
| 6 | helper 返回 32B 材料形状不对 | `a2_helper_fake.py`/`a2_helper_fake2.py` 注入真机材料 4 种形状（zero/raw/str/str2）→ 仍 `canon_reads=0`、`ctxw=0`、NULL | 非根因 |
| 7 | 第一次调用不出结果、第二次才出 | `a2_twice.py` 同实例连调 3 次 → 全部 NULL | 排除 |
| 8 | globals 表全 0 / 缺 dyld bind | lead 真机 dump 对照：1024B 中仿真 466 非零；该二进制无 `LC_DYLD_CHAINED_FIXUPS`（旧式 dyld_info） | 排除 |
| 9 | r2 有 16 次 strb 的输出循环 | `a2_strloop.py`：唯一大 strb 循环 `0x100394ad4`（1610 次）是 blob 位流解码，不是输出 | 排除 |
| 10 | 16 字节是一次性写出 | 结果槽 `0x200000005168` 区间内 **writes = 0**，全 run 从未被 store 写过 | 说明摘要从未被算出 |
| 11 | 补跑 `__mod_init_func` 静态初始化器可修好 jg_vmp 单例 | `scripts/a2_initscan.py`：278 个初始化器**无一**触及 `[0x105151000,0x105152000)` 或 `bl 0x1002e8xxx` | 排除 |
| 12 | 不同 canon 会让仿真走不同路径 | 12 条真值（len 1571..3885）仿真轨迹完全相同（insn=482669、12 host-calls、canon_reads=0） | 分叉在"读 canon"之前 |

---

## 7. 仿真复现现状（失败点的定量描述）

`python scripts/vm_a2_uni.py --case 0 --full`（case 0 = `a2dig1` 第 1 条完整对，len=1571）：

```
stop=None  insn=482669  ret=None(x0=0)  digest=None
truth=4216246906ad434afee180296a063700   -> MISMATCH
```

- executor 调用 2 次：外层（`ctx=0x2000000006b0`）+ sub-VM（`ctx=0x200000011a90`）。
- 外层 executor 返回 `w0=3`；sub-VM 返回 `w0=0`。
- 两个 ctx 都没被写入 digest 指针（外层被写入 0）。
- 堆内搜真值 16 字节（full/pfx8/pfx4/sfx8）在 `[HEAP_BASE, heap_ptr+0x1000)` **全部未命中** ⇒ 真值从未被算出。
- `canon_reads = 0`。

**为何这不是"参数错"**：argblk 6 个值与真机语义完全一致（见 §2.2），VMLocal 里也正确记录了 `canon_ptr` 与 `0x623`。⇒ 分叉发生在 **VM 执行体内部**，且分叉后仍能正常收尾（不崩、不截断），只是状态码变成 3、结果槽为空。

### 7.1 决定性观察：12 条真值的仿真轨迹**完全一致**

`python scripts/a2_vm.py`（12 条完整真值，canon 长度 1571..3885 各不相同）：

```
每一条: insn=482669  stop=None  hostcalls=12  canon_reads=0  ret=None
=== RESULT: 0/12 MATCH ===
```

⇒ **仿真的工作量与 canon 的内容、长度都无关**（1571 字符与 3885 字符跑出一模一样的 482669 条指令、12 次 host-call）。
这从另一个角度印证：仿真路径在**读到 canon 之前**就已经固定（确定性地走到"非成功"分支），因此它不是"hash 算错"，而是"根本没进入做 a2 的那条路径"。

### 7.2 收尾序列（错误路径特征）

`ctx[0]=0` 写入（insn 476893）之前最后一次 host-call 是：

```
insn=476515  fn=0x3000000009a0  = __ZdlPv   args=[0x200000011a20, ...]
```

即 VM 先 `delete` 了 helper 返回的那个对象（`0x200000011a20`），再把空结果槽写进 `ctx[0]` —— 典型的**错误/失败清理路径**。

### 7.3 静态初始化器不是缺口

`scripts/a2_initscan.py` 扫 `__mod_init_func` 全部 278 个初始化器（每个反汇编到 `ret`，收集 adrp 目标与 `bl` 目标）：**没有任何一个**触及 `[0x105151000,0x105152000)` 单例区，也没有 `bl 0x1002e8xxx`（单例访问器族）。
⇒ "补跑 dyld 初始化器就能修好 jg_vmp 单例" 这条路被排除。

---

## 8. 分叉点的收敛推理

仿真是**真机 ARM64 代码**在 unicorn 里跑，只有 libc/libc++ 被桩化。因此控制流差异只能来自桩语义或运行期状态：

1. **stub 语义**：全 run 536 次 / 18 名，全部落在 malloc 族、mem 族、mutex、`__call_once`、basic_string 3 个方法、`___dynamic_cast`、`strlen`。无 crypto、无 I/O。已逐个核对（`calloc` 已清零、`realloc` 已拷贝、`free` no-op、`memcpy/memset` 已实现）。
2. **运行期状态**：jg_vmp 单例 `0x105151558` 在仿真里恒 0（懒创建访问器 `0x1002e8xxx` 未被调用）。sub-VM 的两个宿主函数对它做 `cbz → 走未初始化分支`（该分支返回 0，非崩溃）。
3. **sub-VM 失败的直接原因**：它拿到 `in="a0"`、`out=空槽`，跑 60431 条后返回 0 且不写 out。`"a0"` 形态强烈提示它是 **jg_vmp 的变量名/表达式**（`a0`、`a1`…），sub-VM 的职责是"解析并求值表达式"，而求值需要调用方 VM 的帧（argblk[4]/[5] 存放 `x29/x30`，但 sub-VM 实测**从未使用 argblk[3..5]**）。⇒ 求值上下文在真机里应由运行期单例提供，仿真中缺失。

**下一步唯一能定性的实验（需要真机一次，属 lead 范围）**：
- 在 `0x10039c164`（`cmp w0,#1`）打 hook，记录 `w0` —— 真机若为 1，则"我们走到非成功分支"这条分叉被直接证实。
- 在 `0x10039ae98` 打 hook，记录 `x9`/`x8`/`x20` 及其指向内容前 0x40 —— 唯一能确认真机结果槽内容的办法。
- 在 `0x10030ecd4`（sub-VM 返回点）记录 `x0` 与 out 槽前 0x30 —— 确认 sub-VM 真机是否成功、out 槽里是什么。

---

## 9. 纯算函数状态

`scripts/a2_vm.py` 提供：

| 接口 | 行为 |
|---|---|
| `a2_digest(canon, uuid, w4, w5, seal=None)` | **当前一律抛 `A2Unresolved`**（不伪造）。文档写明所需缺口。 |
| `a2_stable14(...)` | 同上（14 字节 stable part 亦未解） |
| `a2_mask(dig)` | 按真机判据忽略 `bytes[8:10]`，返回 14 字节；用于对拍 |
| `a2_matches(dig, truth)` | mask 后比较 |
| `a2_emu_diagnose(canon, uuid, w4, w5)` | 跑 unicorn 全流程，返回 `insn/stop/retval/canon_reads/hostcalls/digest` 诊断字典（**这是当前唯一可复跑的本地路径**） |
| `main()` | 对 12 条真值逐条跑仿真并打印 MATCH/MISMATCH + 诊断 |

---

## 10. 字段级未解清单（交付边界）

| 项 | 状态 | 证据/缺口 |
|---|---|---|
| `a2` 与 canon 的关系 | **未解** | 真机：canon 内容变 → 16 字节全变；仿真：外层 VM 从不解引用 canon ⇒ 依赖点未定位 |
| `a2` 与 `bytes[8:10]` 计数器 | 部分解 | 真机连打 3 次仅这两字节变（±2/±3，两字节同增同减）；`bytes[8] = bytes[9] ^ K(canon,w4,w5)`；K 与计数器语义未还原 |
| `a2` 与 uuid | 部分解 | helper 用 uuid 派生 32B 材料（2 种，取决于 `x2`）；材料如何进入摘要未解 |
| `a2` 与 `w4/w5` | 部分解 | 真机四种组合 → 四种结果；VM 侧未见分支语义（仿真中差异未体现） |
| helper `0x100385634` 的 32B 材料语义 | 未解 | 真机 2 种取值已知；生成算法（应是 sub-VM 求值 `"a0"`）在仿真中返回 0 |
| sub-VM `0x1034E1424` | **未解** | 输入 `"a0"`（bss 懒解码），返回 0，不写 out 槽；缺 jg_vmp 运行期单例 |
| jg_vmp 运行期单例 `0x105151558` | 未解 | 仿真中恒 0；懒创建访问器 `0x1002e8xxx` 未被触发；sub-VM 依赖它 |
| 外层 executor 状态码 3 | 未解 | `0x100390e04` 状态块；推测 = host-call 失败/类型错，未证实 |
| 结果槽 `0x200000005168` 的写入者 | 未解 | 全 run writes=0 ⇒ 摘要从未被计算 |
| `a2` 是否含进程/设备态 | 未解（倾向含） | 真机同 canon 连打仅 2 字节变 ⇒ 稳定部分应可纯算，但 stable 部分本身未解 |

**明确不可交付**：任何"a2 纯算"实现。当前产物只能做：① 判据工具（14 字节 mask 比对）；② 本地仿真诊断；③ 真机 oracle 依赖说明。

---

## 11. 复跑命令

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\keeta_3_14_200
$py = 'F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe'

# 0) 真值清单
& $py scripts\vm_a2_uni.py --list

# 1) 单条仿真（完整路径，约 0.3s + LIEF 1.6s）
& $py scripts\vm_a2_uni.py --case 0 --full

# 2) 12 条完整真值全跑（当前 0 MATCH）
& $py scripts\a2_vm.py

# 3) 标准哈希探针（含 14 字节 mask 判据）
& $py scripts\a2_mask_probe.py
& $py scripts\a2_hash_probe2.py

# 4) 全量 host-call 枚举
& $py scripts\a2_hostcalls.py --case 0

# 5) 输出写点 / ctx 写点取证
& $py scripts\a2_ctxwrite.py
& $py scripts\a2_outwrite.py

# 6) sub-VM 窗口取证
& $py scripts\a2_subvm.py
& $py scripts\a2_subvm2.py

# 7) PC 流 + 直方图（去虚拟化素材）
& $py scripts\vm_a2_uni.py --case 0 --full --pcs artifacts\a2_case0.pcs.bin
& $py scripts\a2_strloop.py
& $py scripts\a2_pcs_analyze.py

# 8) bss / 单例引用扫描
& $py scripts\a2_bss2.py
& $py scripts\a2_initrefs.py 0x105151558
& $py scripts\a2_initscan.py          # 278 个 __mod_init_func 是否碰 jg_vmp 单例
```

---

## 12. 相关文件

| 文件 | 作用 |
|---|---|
| `scripts/vm_uni.py` | unicorn 基础层：段映射、dyld bind → trampoline、malloc 堆、stub 模拟 |
| `scripts/vm_a2_uni.py` | **a2 仿真主脚本**（`A2Uni`：wrapper 起跑、RTTI、libc++ string、PC 流、CLI） |
| `scripts/a2_vm.py` | 交付 API（`a2_digest` / `a2_mask` / `a2_emu_diagnose`） |
| `scripts/a2_hostcalls.py` | 全量 host-call 枚举（证明只调 1 个业务 helper） |
| `scripts/a2_ctxwrite.py` / `a2_outwrite.py` | ctx/结果槽写点取证 |
| `scripts/a2_subvm*.py` | sub-VM 参数帧 / host-call / out 槽取证 |
| `scripts/a2_mask_probe.py` | 14 字节 mask 判据下的标准哈希探针 |
| `scripts/a2_strloop.py` | PC 流 store 直方图（找输出循环） |
| `scripts/a2_adrpscan.py` / `a2_initrefs.py` / `a2_initscan.py` | raw arm64 adrp+add/ldr/str 引用扫描（替代 capstone 全量 disasm，后者遇非法指令会停）；`__mod_init_func` 278 项扫描 |
| `scripts/a2_dbg*.py` | 阶段取证脚本（dbg1..dbg11） |
| `capture/a2dig1_device.jsonl` | 12 条完整 (canon → digest) 真值 |
| `capture/a2vmint1_device.jsonl` | 30 条 A2WRAP（含 w4=1 形态，仅前 96 hex） |
| `capture/a2oracle2_device.jsonl` | 41 条 VEC（含连打 3 次的计数器证据、helper 入参/返回） |
| `artifacts/a2_case0.pcs.bin` | case 0 的 482669×8B PC 流 |
