# SAKGuard VM 去虚拟化分析（Keeta 3.14.200 / arm64）

> 目标二进制：`projects/keeta_3_14_200/ipa/Keeta.orig`
> SHA-256 `D67AFF9D6928B726A36951E80803BE58D3661B52B15ACB29A56AC92742A411BD`，89,374,256 B，arm64 thin Mach-O，imagebase `0x100000000`。
> 本文所有地址均为**静态虚拟地址**（`0x100xxxxxx`），与 frida 里看到的 `Keeta+K` 偏移关系是 `静态 = 0x100000000 + K`。
> 证据类型：全部为**静态反汇编 + unicorn 全指令仿真**（`scripts/vm_uni*.py`），未连接设备。

---

## 0. 一页结论（TL;DR）

| 问题 | 结论 | 关键证据 |
|---|---|---|
| VM 入口 | `0x10038fd80`(wrapper) → `0x10038ff90`(执行器, len `0x3a80`) | `0x10038feec` |
| 参数 | `x0=blob(__const 指针)`、`x1=字节长度`、`x2=globals=0x1042a2d80` | `0x1002e88b0`：`mov w1,#0xa30` |
| 分派机制 | **212 状态 OLLVM 状态机**（唯一分派点 `0x10038ffb8 bl 0x1002d47ec`，状态表 `0x10038ffbc`）+ 状态内部**227 项原生 opcode 跳表** `0x100393684` | §3、§4 |
| 取指方式 | **不是字节码**：blob 是**位打包流**，由位读取器 `0x10039d30c` 按 `nbits` 取；基本元素是 **6-bit chunk**（bit5=续位，低 5 位 payload）= LEB128 变长整数 | §6 |
| 机模型 | **栈机**：VM 栈每槽 8 字节，cell = 8B value + 1B tag@`+0x10`；`globals` 是**操作 vtable**（字符串解密、VM 调用等原语） | §7 |
| blob 内容 | **SAKGuard 的类型/符号元数据表**（DWARF 风格 C++/ObjC 类型名字符串 + 标量），**不是**数值算法字节码 | §9 |
| 对 a5/a7/a9 的影响 | **该 VM 大概率不直接做 a5 载荷加密**；它是 SAKGuard 的元数据引擎，且 blob 里出现 `Twofish_key`/`Twofish_context`/`MdsTableInfo`/`tk_aes_key_st` —— 但二进制里**没有 Twofish/AES 静态表**（只有 SM4 S 盒 `0x103557e30`）⇒ 它是**扫描外部密码上下文**的引擎，不是密码实现 | §9.1、§10 |

**最重要的修正（给 mtgsig 主线）**：把「a5 加密在 SAKGuard VM 里」当成既定前提是有风险的。本 VM 的 75 个 blob 解出来全是类型名/符号描述（`struct._objc_cache`、`class.std::__1::basic_string<...>`、`struct.Twofish_context`、`struct.tk_aes_key_st` …），执行期间除分配器与 `memcpy` 外**零外部调用**，没有任何 S 盒/常量表。它更像"用类型元数据驱动内存扫描/自校验"的引擎。
与此同时发现两条**更高价值的新线索**（§10.2）：SAKGuard 自己解出 `maoyan_aes_key` / `owl_aes_key` 两个字符串（0x1002e5940 / 0x1002e5978 / 0x1002f35f4 / 0x1002f362c），由函数 `0x1002e4c00`(len `0xe44`) 使用 —— 这指向 **Keychain 里 AES 密钥的 account 名**，比硬啃 VM 的收益高。

---

## 1. 调用链与入口

```
0x1002e88b0  (len 0x38, 唯一直接准备 blob 的 wrapper)
    adrp x8, 0x1034da000 ; add x8,x8,#0xa94   -> blob = 0x1034daa94
    adrp x2, 0x1042a2000 ; add x2,x2,#0xd80   -> globals = 0x1042a2d80
    mov  w1, #0xa30                            -> len = 2608
    mov  x0, x8
    bl   0x10038fd80
```

* `0x1002e88b0` 在 `__text` 内**没有任何 bl/b 调用者**；全文件只有 1 个 u64 指针指向它，位于 `__const 0x1042a2e38`，即 `globals[0xb8/8]`（见 §7.3）⇒ 通过 **globals 操作表间接调用**进入。
* `0x10038fd80`(len `0x210`) 本身是 8 状态的 OLLVM 状态机；状态 3（`0x10038feec`）是真正主体：
  ```
  mov  w0, #0x18 ; bl malloc      ; ctx = malloc(0x18)
  stp  xzr,xzr,[x19] ; strb wzr,[x19,#0x10]   ; 清零 ctx
  add  x4, x29, #0x10             ; 第 5 参数 = 栈上 out 指针
  x0=ctx(x19) x1=blob(x22) x2=len(x21) x3=globals(x20)
  bl   0x10038ff90
  cbz  w0, 0x10038fea8            ; 返回 0 => 成功路径
  ```
* mtgsig 侧另一条链：`0x10030ecd4 → 0x1002e4bb4 → 0x1003a404c(closure trampoline) → 0x1003a17e8 → 0x100397a6c → 0x10038ff90 → 0x10038fd80`（同一执行器被多入口复用）。

### 1.1 VM 缓存：`std::map<blob_ptr, Compiled>`

| 地址 | 作用 |
|---|---|
| `0x10038fab4` | 全局单例 getter（`pthread_once 0x10328f410`；once 标志 `0x105151688`，对象指针 `0x105151680`） |
| `0x10038fb10` | `map.find(blob)`，命中返回 node `+0x28` 的 value，未命中返回 0 |
| `0x10038fba8` | `map.insert`（node `0x30` 字节，`+0x20` 存 key，重平衡 `0x103331d0c`） |
| `0x10038fd38` | 单例 init：`malloc(0x58)`，magic `0x32aaaba7` 存在 `+0x18` |

⇒ **同一个 blob 指针只解析一次**，编译结果缓存在 map 里；这解释了动态侧"同一 blob 被调用 428 次但只有 50 组不同 (blob,len)"。

---

## 2. 执行器 `0x10038ff90` 的入口结构与栈帧

```
0x10038ff90  stp  x0, x30, [sp,#-0x10]!
0x10038ff94  bl   0x10038ff98
0x10038ff98  adr  x0, 0x10038ffa4
0x10038ff9c  mov  x30, x0
0x10038ffa0  ret                     ; PC-anchor 惯用法 => 跳到 0x10038ffa4
0x10038ffa4  stp  x0, x30, [sp,#-0x50]
0x10038ffa8  ldr  w0, =0x3c          ; 状态号 60 = VM 主体
0x10038ffac  b    0x10038ffb8
```

* `stp/ldp x0,x30,[sp,#-0x50]` 是本函数反复出现的**无副作用混淆对**（压栈再弹栈，不改变语义），阅读时可直接忽略。
* 状态 60 的块（`0x100391668`）才是真正的 prologue：

```
0x100391668  ldp  x0, x30, [sp,#-0x50]      ; 抵消混淆配对
             sub  sp, sp, #0xe0
             stp  x28,x27,[sp,#0x80] ... stp x29,x30,[sp,#0xd0]
             add  x29, sp, #0xd0
             mov  x28, x3          ; globals
             mov  x25, x2          ; len
             mov  x21, x1          ; blob
             mov  x26, x0          ; ctx
             stur x4, [x29,#-0x58] ; 第 5 参数 = out 指针
             bl   0x10038fab4      ; 全局单例
             mov  x27, x0
             mov  x1, x21
             bl   0x10038fb10      ; map.find(blob)
             mov  x22, x0          ; 缓存的 Compiled（可能为 0）
             str  x26, [sp,#0x30]  ; ctx 落栈
             cbz  x22, 0x100390310 ; 未命中 => 首次解析
             b    0x1003916c0
```

**参数映射（已确证）**

| 寄存器 | 含义 | 落位 |
|---|---|---|
| `x0` | `ctx`（`malloc(0x18)`，全零） | `x26` → `[sp,#0x30]` |
| `x1` | `blob`（`__const` 指针） | `x21` → `[sp,#0x50]` |
| `x2` | `len`（**字节数**） | `x25` → `[sp,#0x58]` |
| `x3` | `globals = 0x1042a2d80` | `x28` |
| `x4` | `out` 指针 | `[x29,#-0x58]` |

> **关于 `w1` 的争议（回答 lead）**：`w1` 就是**字节长度**，不是枚举/句柄。铁证是 `0x1002e88b0` 里硬编码 `mov w1,#0xa30` 且同函数硬编码了 blob 地址；把 `0xa30` 改成 `0xa28` 会让 VM 在 `0x100391fb8` 的"已消费字节 ≤ len"检查处 `bl abort`。动态侧 `blen=-1` 是埋点记录缺陷（未初始化的 int），不是真值。

### 2.1 首次解析（缓存未命中）

```
0x100390310  stp  x21,x25,[sp,#0x50]   ; 存 blob / len
             str  xzr,[sp,#0x60]       ; 位流 buf = 0
             str  wzr,[sp,#0x68]       ; avail = 0
             str  xzr,[sp,#0x70]       ; 已消费字节 = 0
             cbz  x25, 0x100390e54     ; len==0 => abort
             b    (状态 206)
```

`0x100390e54` = `bl _abort`，是全函数的**错误出口**（越界/非法编码的统一兜底）。全部 212 状态里大量 `b.lo/b.hs/b.ls` 汇入这里。

---

## 3. 一级分派：212 状态 OLLVM 状态机

| 项 | 地址 |
|---|---|
| 唯一分派点 | `0x10038ffb8  bl 0x1002d47ec`（全函数只有这一处） |
| 状态表基址 | `0x10038ffbc`（= bl 返回地址） |
| 状态表长度 | **212 项**（`0x10038ffbc`..`0x100390308`），表项在 `__TEXT` 里编码成 `udf #imm16` |
| 跳板 | `0x1002d47ec`：`ldr w0,[x30,w0,uxtw#2] / add x30,x30,w0,uxtw / ret` |
| 算术 | `target = (bl_addr+4) + u32(table + 4*state)` |

状态号由 bl 之前最后一条 `mov x0,#imm`（或 `ldr w0,=literal` 后紧跟 `mov x0,#imm`）给出；状态 0（`0x100390e14`）是正常返回路径：

```
0x100390e14  ldr  x0, [sp,#0x40]
             bl   0x10328fc50          ; operator delete[](内部缓冲)
0x100390e24  mov  x0, x20             ; 返回值
             ldp  x29,x30,[sp,#0xd0]
             ldp  x20,x19,[sp,#0xc0]
             ret
```

完整 212 项状态表（idx → 块地址）见 `artifacts/vm_fsm.txt`，重建工具 `scripts/vmcfg.py states`。关键状态：

| state | 地址 | 语义 |
|---|---|---|
| 0 | `0x100390e14` | 正常返回（delete[] 缓冲） |
| 37 | `0x100391264` | **二级 opcode 跳表分派**（`br x8`） |
| 60 | `0x100391668` | VM 主体 prologue |
| 61 | `0x1003916d0` | 登记编译结果到 map |
| 102/106/114/20/47/101 | — | 取指/译码内层循环（动态稳定出现 `20→106→114→101→47→20`） |
| 206 | — | 首次解析入口 |

### 3.1 记录编译结果的缓存对象布局（`x22`，由状态 61 写入）

```
0x1003916d0   str  x0,  [x22,#0x18]    ; 内嵌 blob 副本（memcpy 目标）
             bl   memcpy(0x103291384) ; src=[sp,#0x18] dst=[sp,#0x48] n=0xe40
             stp  w27,w26,[x22,#0xc]  ; +0x0c/+0x10 两个 u32（w27=单例, w26）
             ldp  x8, x28 -> stp x8,x28,[x22,#0x20]  ; +0x20=blob 指针, +0x28=globals
             str  x19,[x22,#0x30]
             mov  x1,x21 ; mov x2,x22 ; bl 0x10038fba8   ; map.insert(blob, x22)
```

内部表示大小 **`0xe40` = 3648 字节**（由 unicorn 抓到的唯一一次 `memcpy` 确认）。

---

## 4. 二级分派：227 项原生 opcode 跳表 `0x100393684`

```
0x100391ecc  ldr  x8, [x23,#0x20]      ; 对象数组
             ldr  x0, [x8, x20, lsl#3]
             ldr  w8, [x0,#8]          ; 类型/长度字段
             sub  w8, w8, #1
             cmp  w8, #0xe             ; 1..15
             b.hi <err>
...
0x100391ec0  add  x24, x24, #0x684     ; 配合 adrp => x24 = 0x100393684
0x100391264  ldrsw x8, [x24, x8, lsl#2]
0x100391268  add   x8, x8, x24
0x100391274  br    x8
```

| 项 | 值 |
|---|---|
| 表基址 | `0x100393684`（恰好是函数尾部 `0x100393a10` 之前的 227×4 字节） |
| 项数 | **227** |
| 项格式 | `s32` 相对偏移，`target = 0x100393684 + s32(entry)` |
| 唯一目标数 | 217（其余槽位重复） |
| **未定义槽位** | `op 3..9` 等大量槽位直接指向 `0x100390e54`（abort）⇒ **真实 opcode 数远小于 227** |

已确认的 handler：

| op | handler | 语义（反汇编证据） |
|---|---|---|
| 0, 1 | `0x100391278` | `ldur x8,[x29,#-0x58]; ldr d0,[x8]; fcvt s0,d0; str s0,[x25]` = 取 8B double → 转 float 写入 VM 栈槽 |
| 2 | `0x100390d74` | `ldr d0,[x8]; str d0,[x25]` = double 立即数压栈 |
| 10 | `0x100390dc4` | `ldr x8,[x0]; ldr x8,[x8,#0x20]; blr x8; sub w8,w0,#1; cmp w8,#2; b.lo ...` = 虚函数调用 + 返回值 1..3 分类 |
| 14 | `0x100390d98` | `ldr x8,[x8]; str x8,[x25]; strb wzr,[x25,#0x10]` = 8B 值压栈并清 tag 字节 |
| 15 | `0x100390dd8` | 同族（tag 写入变体） |

> **重要限制（诚实标注）**：在 unicorn 跑 blob `0x1034daa94` 的完整执行中，`br x8` 这条二级分派**只命中 2 次**（op=10、op=14），且都发生在返回前的收尾阶段。也就是说 227 表**不是**该 blob 的主执行路径；真正的主路径是 §6 的位流解析循环。227 表更可能是"某些对象/子操作"的内部 switch。

---

## 5. 解析器 `0x100393d0c`（len `0x1874`）：位流的真正消费者

* 自身也是 OLLVM 状态机：入口 PC-anchor → `0x100393d28 ldr w0,=0x2a(42)` → **`0x100393d3c bl 0x1002d47ec`**，状态表基址 **`0x100393d40`**，共 **75 项**（`0x9d0,0x16b4,0x9f4,...`）。
* 二级跳表：`0x100394b98 adrp x24,#0x100395000; 0x100394b9c add x24,x24,#0x454` ⇒ **表 `0x100395454`，75 项**，分派点 `0x100394f30 ldrsw x8,[x24,x8,lsl#2] / add x8,x8,x24 / br x8`。
  用 `scripts/vm_table.py 0x100395454` 可导出完整 75 项映射（前 38 项见 §11 工具输出样例）。
* 另有一张**指针表**：`0x100394f10 ldr x26,[x19,w27,uxtw #3]`（基址 `x19` + varint 索引 ×8），取到 0 就跳 `0x100393e18` ⇒ 符号/类型表查找。
* handler 内部通过 `mov x0,#状态号; b 0x100393d3c` 切换状态（如 `0x100394f20 mov x0,#0xb`、`0x100394368 mov x0,#0x2d`）。

### 5.1 变长整数解码（决定性证据）

同一段内联解码器在函数内被复制了 41 份（lr 分布 `0x100394a90 / 0x100394ab8 / 0x100394bb0 / 0x1003949dc / 0x100394380 / 0x10039422c / 0x100394254 / …`）：

```
0x100394a84  mov  w1, #6
0x100394a88  mov  x0, x21              ; 位读取器 this
0x100394a8c  bl   0x10039d30c
0x100394a90  mov  x24, x0              ; 第一个 chunk
0x100394a94  tst  w24, #0x20
0x100394a9c  b.eq 0x100394ad4          ; bit5==0 => 结束
0x100394aa0  and  w24, w24, #0x1f
0x100394aa4  mov  w27, #5
0x100394ab8  and  w8,  w0, #0x1f
0x100394abc  lsl  w8,  w8, w27
0x100394ac0  orr  w24, w8, w24
0x100394ac4  add  w27, w27, #5
0x100394ac8  tst  w0, #0x20
0x100394acc  b.ne 0x100394ab8          ; 继续
```

⇒ **`value = Σ (chunk_i & 0x1f) << (5*i)`，`bit5` 是续位，LSB-first** —— 标准 LEB128 变体，只是"字节"换成了 6-bit chunk。

---

## 6. 位流编码规范（blob 的真实格式）

### 6.1 位读取器 `0x10039d30c(this, nbits)`（len `0x134`，蓝牙级还原）

结构体（`this`，实证地址 `0x7FF0001FEF70` = VM 原生栈上）：

| 偏移 | 含义 |
|---|---|
| `+0x00` | 数据基址（= blob 指针） |
| `+0x08` | 字节上界（= len） |
| `+0x10` | 当前 64-bit 位缓冲 |
| `+0x18` | 缓冲中可用位数 |
| `+0x20` | 已装载字节数 |

```asm
0x10039d314  ldr  w9, [x0,#0x18]        ; avail
0x10039d318  cmp  w9, w1
0x10039d31c  b.hs 0x10039d33c           ; 够 => 直接用缓冲
             ; ---- 慢路径: refill ----
0x10039d374  ...
0x10039d3d8  ldr  x13, [x14]            ; 取 8 字节
0x10039d3dc  str  x13, [x0,#0x10]       ; buf = data[pos..pos+8]
0x10039d3e0  mov  w12, #8
0x10039d3ec  add  x11, x11, w12, uxtw   ; 位偏移 += 8*8=64
0x10039d43c  bl   0x10328ff80           ; 越界 => 抛异常/abort
             ; ---- 快路径 ----
0x10039d33c  ldr  x10, [x0,#0x10]
             mov  w8, #0x40
             sub  w8, w8, w1
0x10039d348  mov  x11, #-1
             lsr  x8, x11, x8
             and  x8, x10, x8           ; ret = buf & ((1<<nbits)-1)
0x10039d354  and  w11, w1, #0x3f
             lsr  x10, x10, x11
             str  x10, [x0,#0x10]       ; buf >>= nbits
0x10039d360  sub  w9, w9, w1
             str  w9, [x0,#0x18]        ; avail -= nbits
             mov  x0, x8
             ret
```

⇒ 语义 = **LSB-first 位流读取**。由于 refill 用 8 字节整块装载且顺序不变，按全局 bit 索引取值与之**完全等价**（已用 unicorn 地面真值逐字段对拍，见 §6.3）。

### 6.2 实测字段宽度分布（blob `0x1034daa94`，len `0xa30`=2608，共 20864 bit）

用"监听栈上位流结构体写事件"的精确方法（`scripts/vm_bitfields.py`）测得：

| 指标 | 值 |
|---|---|
| 总字段数 | **3477** |
| 消费 bit 数 | **20210**（≤ 20864） |
| fast refill / slow refill | 326 / 0 |
| 宽度直方图 | **6-bit × 3260，2-bit × 109，4-bit × 108** |

⇒ blob 由三类字段组成：**6-bit chunk（主要用于 LEB128 varint）+ 少量 2-bit / 4-bit 短字段**（tag 类）。字段流落盘 `artifacts/vm_bitfields.txt`（`<seq> <bitoff> <width> <value> <pc>`）。

### 6.3 对拍结果（静态 vs unicorn）

`scripts/vm_verify.py 0x1034daa94` + `scripts/vm_emu.py selftest`：

* **前 10 个字段（bit0..bit60）逐位一致** ⇒ 位序/边界正确。
* 之后失步：因为静态"全 6-bit"模式不知道 2-bit/4-bit 短字段何时出现（记录语法未完全还原），会多吃 1 个字段；累计不一致 3201/3477。
* **但字符串区完全不受影响**：静态解码在 blob `0x1034daa94` 上恢复出 **25 段**真实类型名（见 §9），且与 75 个 blob 的交叉验证一致 ⇒ **vmdis.py 的默认模式对该 blob 的语义解读是可信的**。

### 6.4 头字段（推理，非定论）

`0x1034daa94` 头 8 字节 `38 c1 09 48 a2 2c 0c 65`，按 6-bit LEB 解码前几个 varint 是 `0x98, 0x1c, 0x02, 0x08, 0x09, 0x0a, 0x0b, 0x0c …`。`0x98`=152 像是"条目数/表大小"，随后 `0x1c`… 递增序列像是偏移表。**未证实**。

---

## 7. 内存模型

### 7.1 VM 栈（模拟栈）

* 每槽 **8 字节**；`x19` = 模拟栈顶地址，`[sp,#0x70]` 存栈顶，`[sp,#0x68]` 存"字节数"。
  ```
  0x100391e88  str x19, [sp,#0x70]
  0x100391e8c  lsl w16, w17, #3      ; 槽数 * 8
  0x100391e90  str w16, [sp,#0x68]
  ```
* 越界检查：`0x100391fb4 ldr x0,[sp,#0x58]; subs x17,x0,x16; b.ls 0x100390e54`（`[sp,#0x58]`=上界，`[sp,#0x70]`=已消费）。
* **cell 布局：8 字节 value + 1 字节 tag @ `+0x10`**。证据 `0x100390d98`：`str x8,[x25]; strb wzr,[x25,#0x10]`。

### 7.2 ctx（`malloc(0x18)`，全零）

* `+0x00` / `+0x08` = 两个 u64；`+0x10` = 1 字节。全零初值。
* 在 blob `0x1034daa94` 的整次执行中 **ctx 全程保持全零**（`artifacts/vm_uni_dump.txt`）⇒ 该 blob 不读写 ctx，是纯函数式解析。
* ctx 的语义未完全确定（假设：外部调用方注入的"用户上下文/handle"，当前入口路径不用）。

### 7.3 `globals = 0x1042a2d80` 是**操作 vtable**（本轮新增关键发现）

`scripts/gtab.py 0x1042A2D80 40` 实测：

| 槽 | 值 | 含义 |
|---|---|---|
| `+0x00` | `0x1034daa50` | `__const` 数据指针（blob `0x1034daa94` 前 0x44 字节 ⇒ 可能是 blob 描述头） |
| `+0x08`,`+0x10` | `0x10503f110`,`0x10503f120` | `__bss` 工作区 |
| `+0x20` | `0x1002e8c04` (len `0xb0`) | SAKGuard 原语 |
| `+0x28` | `0x1002e5b0c` (len `0x68`) | SAKGuard 原语 |
| `+0x40` | `0x1002de06c` (len `0xd8`) | SAKGuard 原语 |
| `+0x50` | **`0x1002de144`** (len `0xf94`) | **mtgsig mount hook 所在函数（lead 的 hook 点）** |
| `+0x58` | `0x1002df548` (len `0xa3c`) | SAKGuard 原语 |
| `+0x68` | `0x1002e45f4` (len `0x60c`) | SAKGuard 原语 |
| `+0xa0` | **`0x1002d5248`** (len `0xc8`) | **字符串解密器**（`out[i]=in[i]^((seed+3i)&0xFF)`） |
| `+0xb8` | **`0x1002e88b0`** (len `0x38`) | **VM 调用 wrapper（本 blob 入口）** |

⇒ `x3=globals` 不是"数据区"，而是**一组 SAKGuard 原语的函数指针表**：VM handler 通过它调用字符串解密、其它 VM、各种自检原语。这直接解释了"VM 里几乎没有 bl 到 __text 的调用"。

---

## 8. blob 清单（静态枚举，75 个）

枚举方法（`scripts/vm_blobs.py`）：扫 `__TEXT` 所有 `adrp` → 目标页 ∈ `0x1034d0000..0x103600000` → 紧随 6 条内 `add Xd,Xd,#off` → 后 30 条内出现 `mov w1,#len` + `bl 0x10038fd80`。结果 raw hits 7002，唯一三元组 **75 个**。

完整 `(wrapper, blob, len)` 列表见 `scripts/vmdis.py` 的 `BLOBS` 常量（`vmdis.py --list` 可打印），摘要按长度分档：

| 区间 | wrapper 示例 | blob 示例 | len |
|---|---|---|---|
| 小 | `0x1003619f0` | `0x1034f1edc` | 144 |
| 小 | `0x100367250/0x100367284/0x100367e20` | `0x1034ff180`/`0x1034ffdf8` | 184 |
| 中 | `0x1003046d8` | `0x1034dec12` | 201 |
| 中 | `0x100304360/0x10030439c` | `0x1034deab8`（含 `struct.tk_aes_key_st`） | 308 |
| 中 | `0x1002e88bc` | `0x1034daa94`（本文主样本） | 2608 |
| 大 | `0x100346230` | `0x1034ed774` | 6004 |
| 大 | `0x100385608` | `0x10350a5e4` | 8320 |
| 特大 | `0x1003302e4` | `0x1034e6714` | 17980 |
| 特大 | `0x100339284` | `0x1034ebaf4` | 22528 |

注意：同一 blob 可被多个 wrapper 以**不同 len** 调用（如 `0x1034db634` 有 4312 与 1600 两个长度；`0x1034e0400` 有 740 与 201）⇒ **blob 是共享 `__const` 池，len 决定解析多少**（前缀是公共表头）。

> 动态侧曾有 50 组不同 (blob,len) 组合，与静态 75 个（含共享池的不同 len 组合）相容。

---

## 9. blob 内容语义：SAKGuard 的类型/符号元数据表

`0x1034daa94` 的静态解码（`vmdis.py`）恢复出的 25 段字符串（节选，完整见 `artifacts/vm_dis_1034daa94.txt` / `artifacts/vm_blob_strings.txt`）：

```
bit936    'dstruct'
bit1026   'std::__1::basic_string<char, std::__1::char_tr'
bit1722   'std::__1::allocator<char> >::__l'
bit2178   'union.anon'
bit2322   'cstruct.s'
bit2460   ':__1::basic_string<char, std::__1::char_traits<char>, std:'
bit3546   "'struct.st"
bit4050   '!class.std:'
bit4488   'class.std::__1::basic_string'
bit5568   'struct._objc_cache'
bit5916   'struct._objc_method'
```

对 75 个 blob 全量扫描（`scripts/vm_strings.py` → `artifacts/vm_blob_strings.txt`）得到的**结构词**：

* C++：`std::__1::basic_string<char, std::__1::char_traits<char>, std::__1::allocator<char> >`（`__short`/`__long`/`__rep` 三种表示）、`std::__1::__compressed_pair_elem`、`std::__1::condition_variable`
* ObjC：`struct._objc_method`、`struct._objc_cache`、`struct._objc_protocol_list`、`struct._prop_t`、`struct._ivar_t`、`struct._class_t`、`struct.__method_list_t`、`struct.__NSConstantString_tag`、`struct.__block_descriptor`、`struct.__block_byref_ipAddress`、`struct.__objcFastEnumerationState`
* 明文类名：`class.sakg::guard::SAKHornConfig`、`class.sakg::collector::SAKGuardCollector`
* **密码学类型**：`struct.Twofish_context`（blob `0x10350c834`/`0x10350c948`/`0x10350cc04`）、`struct.tk_aes_key_st`（blob `0x1034deab8`）
* 与 `artifacts/static_crypto/sak_strs.txt` 里 `opcode`/`fname`/`fbase`/`sname`/`saddr`/`oc_hook_detail`/`c_hook`/`protection:`/`sus_dylib`/`sus_f`/`sus_d`/`sus_p` 等 key 属**同一套自检体系**。

**结论**：这套 VM 是 SAKGuard 的**类型/符号元数据引擎**——把 bit 打包的类型描述表解成内存结构，供 hook 自检 / 内存扫描（按 `Twofish_context`、`tk_aes_key_st`、`_objc_cache` 等类型特征定位并检查）使用。它**不包含**数值算法字节码，执行期除 `malloc/free/memcpy/memset/mutex` 外零外部调用（`artifacts/vm_uni_dump.txt` 桩直方图：`__Znwm`×107、`__Znam`×83、`_calloc`×22、`__ZdaPv`×8、`_free`×4、`_realloc`×3、mutex×2/2、`__call_once`×1、`_bzero`×1、`_memcpy`×1、objc retain/release×1/1）。

### 9.1 密码学相关的三个 blob（**新发现，值得优先**）

`vmdis.py` 对下列三个小 blob 直接解出密码学结构名（**这是二进制里唯一出现 Twofish 的地方**）：

| blob | len | wrapper | 解出的类型名 |
|---|---|---|---|
| `0x1034deab8` | 308 | `0x100304360` / `0x10030439c` | `struct.tk_aes_key_st`（bit330） |
| `0x10350c834` | 276 | `0x10038b7c4` | `struct.Twofish_key`（bit264）、`struct.Twofish_context`（bit522）、`struct.MdsTableInfo`（bit942） |
| `0x10350c948` | 436 | `0x10038d36c` | `struct.Twofish_key`（bit396）、`struct.Twofish_context`（bit654） |
| `0x10350cc04` | 436 | `0x10038d3ac` | `struct.Twofish_key`（bit282）、`struct.Twofish_context`（bit540） |

**关键交叉验证**（`scripts/vm_cipher_scan.py`）：全二进制扫已知分组密码常量表 ——

```
twofish_q0_head    NOT FOUND      twofish_q1_head    NOT FOUND
twofish_mds_row0   NOT FOUND      twofish_rs_head    NOT FOUND
aes_sbox_head      NOT FOUND      des_sbox_head      NOT FOUND
sm4_sbox_head      0x103557e30 (__const)
```

⇒ **本 App 没有 Twofish / AES 的静态表，只有 SM4 的 S 盒**。因此 `Twofish_key`/`Twofish_context`/`MdsTableInfo` 这些类型名**不是** SAKGuard 自己的密码实现，而是它要去**外部/其它库的内存里按类型布局定位并读取的"目标结构"**。

即：SAKGuard 具备**按类型特征扫描进程内存、定位并读取其它模块的密码上下文（Twofish / `tk_aes_key_st` 这类 app 自有 AES 密钥结构）的能力**。这解释了为什么 blob 里塞满了 DWARF 风格类型名，也解释了执行期为什么只需要 `malloc/memcpy` 而不需要密码学调用。

> 对 mtgsig 主线的含义：如果 a5/a7/a9 用的是 AES，那么**密钥很可能就活在内存里某个 `tk_aes_key_st` 实例中**，SAKGuard 自己就在读它。可沿此线索做一次内存扫描（hook 该 VM 的扫描结果，或按 `tk_aes_key_st` 布局在堆里搜）。


---

## 10. 对 mtgsig / a5/a7/a9 的影响（给主线）

### 10.1 该 VM 大概率不是 a5 加密器

* blob 内容 = 类型元数据，不是算法字节码（§9）。
* 执行期零密码学调用、二进制中无 S 盒/常量表被该路径引用。
* 227 项 opcode 表在主样本里只命中 2 次（收尾阶段），主路径是解析循环。

⇒ 建议把 a5/a7/a9 的搜索重点从"SAKGuard VM"移开；VM 更像是**反分析/自校验**模块（与 `sus_dylib`/`c_hook`/`protection:` 同一体系）。

### 10.2 更值钱的新线索（本轮意外发现，建议优先）

`artifacts/static_crypto/sak_strs.txt` 中 SAKGuard 自己解出的明文：

```
0x1002e5940  seed=0x64 len=14  b'maoyan_aes_key'
0x1002e5978  seed=0x33 len=11  b'owl_aes_key'
0x1002f35f4  seed=0x33 len=11  b'owl_aes_key'
0x1002f362c  seed=0x64 len=14  b'maoyan_aes_key'
```

使用它们的函数 = **`0x1002e4c00`（len `0xe44`）**：内部 18 次调用字符串解密器 `0x1002d5248`、6 次调用 `0x100387f5c`(len `0x80`)、并引用 `0x10503ef58/0xf68/0xf71/0xf83/0xf86/0xf92/0xf95/0xf9b/0xfa0` 一组相邻 `__bss` 缓冲区。

⇒ **这两个 account 名指向 Keychain/本地存储里的 AES 密钥**（`maoyan`=猫眼、`owl`，与 Keeta/美团同族 SDK）。若 a5/a7/a9 用的是 AES，密钥很可能就在这两条记录里，而不是在 VM 字节码里。建议主线：
1. 在 oracle 调用窗口内 hook 常见 Keychain API（`SecItemCopyMatching`/`SecItemAdd`）或直接 hook `0x1002e4c00`，抓它返回的密钥材料；
2. 同时 hook `0x100387f5c` 看它对该 key 做什么（KDF/AES 上下文初始化）。

> 这两条属**推断**（字符串语义 + 调用位置），尚未动态验证；标注为待验证线索，不作为结论。

### 10.3 三条可执行的下一步（按性价比）

1. **`tk_aes_key_st` 内存定位**（最高性价比）：该结构名由 blob `0x1034deab8` 描述，SAKGuard 自己就在扫它。用 frida 在 oracle 窗口内 `Memory.scan` 堆区找该布局，或在 `0x100304360` 的 wrapper 的 VM 返回处读扫描结果。
2. **hook `0x1002e4c00`**（len `0xe44`）：它持有 `maoyan_aes_key` / `owl_aes_key` 明文，返回的应是密钥材料或已初始化的 AES 上下文。
3. **hook `0x100387f5c`**（len `0x80`）：`0x1002e4c00` 调它 6 次，最可能是 KDF / AES 上下文初始化 —— 若 a5 是 AES，密钥流经此处。

（本文仅做静态归因；上述 1–3 需动态验证，属建议而非结论。）

---

## 11. 工具清单（均在 `projects/keeta_3_14_200/scripts/`）

| 脚本 | 作用 |
|---|---|
| **`vmdis.py`** | **blob 反汇编器（纯静态）**。`--list` 列 75 blob；`vmdis.py 0x1034daa94` 输出标量+字符串流；`--raw` 逐 varint；`--out` 落盘；`--trace` 渲染 unicorn 地面真值字段流 |
| **`vm_emu.py`** | **VM 解码层 Python 参考实现**（纯算化积木）：`BitReader`(=0x10039d30c)、`ChunkStream`、`strings()`、`FieldStream`；`selftest` 自检 |
| `vm_verify.py` | 静态位读取器 vs unicorn 地面真值逐字段对拍 |
| `vm_blobs.py` | 静态枚举 75 个 blob + len |
| `vm_blob_strings` → `vm_strings.py` | 对 75 个 blob 逐 bit 偏移扫明文串 |
| `vm_table.py` | dump 任意 `ldrsw/add/br` 相对跳表（已知：`0x100393684` 227 项、`0x100395454` 75 项） |
| `vmcfg.py` | 212 状态表 / 369 基本块 / FSM 重建；`states`/`fsm`/`blocks`/`trace`/`handler` |
| `vmwalk.py` | 注解反汇编（`range`/`dump`/`table`/`consts`） |
| `vm_bitfields.py`,`vm_bitfields2.py` | 监听位流结构体写事件 → 精确字段序列（**地面真值**） |
| `vm_uni.py` | unicorn 执行器（全段映射 + bindings trampoline + stub 模拟），`run()` 可跑完 blob |
| `vm_uni_ops.py`/`_bits.py`/`_dump.py`/`_heap.py`/`_watch.py`/`_ring.py`/`_calls.py` | unicorn 侧取证变体（状态/opcode/位读/堆/寄存器/环形反汇编/调用） |
| `xref.py`/`hunt.py`/`gtab.py` | 全 __TEXT 交叉引用、字面量搜索、全局表 dump |
| `vm_cipher_scan.py` | 扫已知分组密码常量表（Twofish q0/q1/MDS/RS、AES S-box、SM4 S-box、DES）
| `vm_chunks.py`/`vm_varint.py`/`vm_fields_view.py`/`vm_fieldstr.py`/`vm_ascan.py`/`vm_strings.py` | 分析期探查工具 |

主要产物（`projects/keeta_3_14_200/artifacts/`）：
`vm_dis_1034daa94.txt`（blob 反汇编）、`vm_blob_strings.txt`（75 blob 明文串）、`vm_bitfields.txt`（3477 字段地面真值）、`vm_uni_ops.txt`、`vm_uni_bits.txt`、`vm_uni_dump.txt`、`vm_uni_heap.txt`、`vm_fn_ann.txt`(210KB 全函数注解)、`vm_blocks.txt`、`vm_fsm.txt`。

### 11.1 快速上手

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\keeta_3_14_200
$py = "..\..\.venv\Scripts\python.exe"
& $py scripts\vmdis.py --list
& $py scripts\vmdis.py 0x1034daa94
& $py scripts\vmdis.py 0x1034daa94 --out artifacts\vm_dis_1034daa94.txt
& $py scripts\vm_emu.py selftest
& $py scripts\vm_verify.py 0x1034daa94
& $py scripts\vm_table.py 0x100395454
& $py scripts\vmcfg.py states
```

---

## 12. 未解点（诚实清单）

1. **2-bit / 4-bit 短字段的出现条件**（记录语法）：这是 vmdis.py 全静态"全 6-bit"模式失步的唯一原因。109 个 2-bit + 108 个 4-bit 字段散在 3477 个字段中，需要把 41 个内联解码器站点的上下文状态化才能预测下一个字段宽度。
2. **字符串长度前缀是否就是 varint 本身**：目前用"varint 值 = 后续 ASCII 个数"的启发式，恢复率很高但仍会把少量非串误判为串（如 `"'struct.st"` 这类跨界截断）。需要在 handler 层确证。
3. **`x19` 指向的指针表基址**（`0x100394f10 ldr x26,[x19,w27,uxtw#3]`）：符号表/类型表的实际数据源未定位。
4. **blob 头 8 字节语义**（`0x98`=152 等）与"同一 blob 不同 len"的关系（前缀共享表）。
5. **227 项 opcode 表 `0x100393684` 的调用条件**：主样本只命中 2 次，需换 blob 或换输入才能覆盖更多 handler。
6. **ctx(0x18) 的语义**：本路径全程全零，需找到真正使用 ctx 的 blob/入口。
7. **75 项表 `0x100395454` 的索引来源**：是 6-bit varint 还是短字段。
8. **其余 74 个 blob 未逐个语义化**（只做了明文串扫描）；其中 `0x1034deab8`（`tk_aes_key_st`）与 `0x10350c834`/`0x10350c948`/`0x10350cc04`（`Twofish_key`/`Twofish_context`/`MdsTableInfo`）值得优先 —— 需要把这些 blob 的标量字段（疑似结构体成员偏移/大小，形如 `0x40`/`0x3c`/`0x25`）解释成结构布局。
9. `0x1002e4c00` → `maoyan_aes_key`/`owl_aes_key` 的**动态验证**（§10.2，属推断）。
10. **SM4 S 盒 `0x103557e30` 的使用者未定位**（`docs/mtgsig_static.md` 说 SM4 与 SAKGuard 无 xref；本 VM 链路也不引用它）——这是 a5 分组加密的唯一静态候选，值得单独一条线。

---

## 13. 版本锚点与边界

* App：Keeta 3.14.200；二进制 SHA-256 `D67AFF9D6928B726A36951E80803BE58D3661B52B15ACB29A56AC92742A411BD`。
* 本文所有结论仅对该 hash 有效；升级后地址全部失效（VM 与状态表都是 OLLVM 生成的，重建成本高）。
* 全程**纯静态 + unicorn 离线仿真**，未连接设备、未注入 App、未发起任何网络请求。
