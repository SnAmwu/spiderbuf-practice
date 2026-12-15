# Keeta 3.14.200 — 48 字节 RC4 密钥派生：SAKGuard VM blob 去虚拟化 + 纯算还原

> 目标：`a5` 生产者 `0x1002e8cb8` 在 RC4 KSA 之前取到的 **48 字节 RC4 key** 从哪来、怎么算。
> 结论：来自 VM wrapper `0x100304618`（blob `0x1034e0c18`，740 字节），语义可以完全去虚拟化成一行 XOR。
> **纯算公式**：`out[i] = a1[i] ^ const48[i % 16]`（`i < strlen(a1)`，返回长度 = `strlen(a1)`）。
> 证据等级：unicorn 离线执行逐字节复现（176,657 条指令）+ 14 组 emu↔纯算对拍 + **39 条真机抓包逐条对拍全中**。

---

## 1. 结论摘要（TL;DR）

| 项 | 内容 |
|---|---|
| 目标函数 | wrapper `0x100304618`（`len=0x3c`），VM 执行器 `0x10038ff90` |
| blob | `0x1034e0c18`，`len=0x2e4`(740)，globals vtable `0x1042a3d10` |
| 入参语义 | `a0` = 48 字节 pad 源（只用前 16B）；`a1` = C 字符串；`a2` = 无影响 |
| 出参 | `malloc(strlen(a1))` 的缓冲，内容 = `a1[i] ^ a0[i % 16]` |
| 首调用实例 | `a1 = "6fa25bc1-…-b009c3b3092a" + "251794687363"`（36+12=48 字符）→ 48B key |
| 首调用 key | `deb3c1375cbca9662065bea87900e9d5dce08d645eeff37a6f66eff27b1ebfded8ec92645bebfb603462e9f32f1eebde` |
| 下游消费者 | RC4 KSA `0x10030d7ac`（`keylen=48`, `periodic=1`）→ `a5 = base64(RC4_periodic(deflate(JSON)))` |
| 纯算脚本 | `scripts/rc4_key_pure.py`（`derive_key` / `derive_key_48`） |
| 离线复现脚本 | `scripts/vm_key_uni.py`（`KeyUni.run_wrapper`） |
| 对拍脚本 | `scripts/rc4_key_pure.py --verify`、`scripts/key_device_xcheck.py` |

**关键修正**：真机抓包里"后续调用"的返回值（`d8b09366…` / `8ce19960…` / `d8ed9131…`）曾以为走了另一个 blob。
实测证明它们**完全符合同一条公式**——hook 只 dump 了 48 字节，但后续调用的 `a1` 只有 16 字符，
所以 `malloc(16)` 只在偏移 0..15 有意义，偏移 16 之后是**相邻堆块垃圾**（其中正好含明文字符串
`juice resolver`）。39/39 条真机记录的前 `strlen(a1)` 字节全部与本公式一致。

---

## 2. 调用链定位

```
0x1002e8cb8  a5 生产者 (巨大函数, 虚拟化)
  0x1002ec9f8 .. br x8                      ; 平坦化后的真实流
  0x1002eca14  ldr  x8,[x28,#0x270]
               str  x8,[x28,#0x3e0]
               str  xzr,[x8]                 ; a2 = 指向一个被清零的 qword
  0x1002eca20  bl   0x1003043c8              ; ← MTGKey 缓存 getter, 返回对象指针 = a0
  0x1002eca24  str  x0,[x28,#0x3e8]
  0x1002eca28  ldr  x8,[x28,#0x258]          ; libc++ std::string (SSO: 字节 0x17 符号位判长/短)
               add  x9,x8,#0x17
               ldrsb w9,[x8,#0x17]
               csel x8,x8,x9,lt              ; 长串取 data 指针, 短串取内联缓冲
  0x1002eca48  ldr  x1,[x8]                  ; a1 = 该字符串首 qword（内联小串）
  0x1002eca4c  ldr  x2,[x28,#0x270]          ; a2
  0x1002eca50  bl   0x100304618              ; ← 本 wrapper, x0 仍是 getter 的返回值 = a0
  0x1002eca54  str  x0,[x28,#0x810]          ; 缓存 48B key
  ...
  0x10030d7ac  RC4 KSA(key=x0, keylen=48, periodic=1)
```

`a0` 是 MTGKey 对象指针（其**前 48 字节**就是 pad 源）。真机侧 `a0` 恒为

```
e8d5a00569deca570d56dfcb182ddded abb86cef6764da63c8518b5894758ef0
436dccea0eba1034c50754938c58531d
```

**静态不可见**：把整 48B / 前 40 / 32 / 24 / 16 / 12 字节分别在 `ipa/Keeta.orig` 全段搜索，命中数均为 **0**，
说明它不是编译期常量，而是运行期由 `0x1003043c8`（`dispatch_once` 惰性 getter）那条路径产生的设备侧材料。
本工程的纯算接口因此把它作为**外部输入常量**（与任务书口径一致：喂 48B 常量 + a1 + a2）。

---

## 3. 为什么必须从 wrapper `0x100304618` 起跑（关键机制）

wrapper 自身不读参数，它只是把 `(a0,a1,a2)` 摆到栈上并把 VM 参数换掉：

```asm
0x100304618  sub   sp,sp,#0x30
0x10030461c  stp   x29,x30,[sp,#0x20]
0x100304620  add   x29,sp,#0x20
0x100304624  stp   x1,x2,[sp,#8]        ; 保存 a1,a2
0x100304628  adrp  x8,#0x1034e0000
0x10030462c  add   x8,x8,#0xc18         ; x8 = blob 0x1034e0c18
0x100304630  str   x0,[sp]              ; 保存 a0
0x100304634  adrp  x2,#0x1042a3000
0x100304638  add   x2,x2,#0xd10         ; x2 = globals 0x1042a3d10
0x10030463c  mov   w1,#0x2e4            ; x1 = 740
0x100304640  mov   x0,x8
0x100304644  bl    0x10038fd80         ; → VM 状态机入口
0x100304648  ldp   x29,x30,[sp,#0x20]
0x100304650  add   sp,sp,#0x30
0x100304654  ret                        ; 返回 x0（= VM 返回值，无二次加工）
```

VM 入口 `0x10038fd80`（状态 3 分支）派生 out 指针：

```asm
0x10038feec  sub sp,sp,#0x40 … add x29,sp,#0x30   ; x20=x2, x21=x1, x22=x0
0x10038ff0c  mov w0,#0x18 ; bl malloc            ; ctx = malloc(0x18)，清零
0x10038ff2c  add x8,x29,#0x10 ; str x8,[sp,#8]
0x10038ff38  add x4,x29,#0x10                     ; x4 = out 指针
0x10038ff40  x0=ctx x1=blob x2=len x3=globals
0x10038ff44  bl 0x10038ff90                        ; 执行器
```

栈算术：`sp_vm = sp_wrapper - 0x40`，`x29_vm = sp_vm + 0x30 = sp_wrapper`，
于是 **`x4` = wrapper 的栈帧基址 = wrapper 存 `(a0,a1,a2)` 的那三个 qword 的位置**。
VM 内推通过 `x4` 读原始 `a0/a1/a2`；这也是"直接给 `0x10038ff90` 喂 `x0/x1/x2` 必然失败"的原因。

运行后 `ctx`（`malloc(0x18)`）内容 = `{ out_ptr, 0, 0 }`，即 ctx 只是"out 句柄"。

---

## 4. VM 机制（`0x10038ff90`）

- **OLLVM 状态机**：212 个状态，唯一分派点 `0x10038ffb8 bl 0x1002d47ec`（状态表基址 `0x10038ffbc`）。
  主样本实际跑了 **176,657 条指令 / 282 次状态分派 / 50 个不同状态**（`state59` 最多，141 次）。
- **blob = 位打包字节码流**（不是纯数据表）：6-bit LEB128 chunk，`bit5` 为续位，LSB-first；
  位读取器 `0x10039d30c`（本样本被调用 770 次）。执行期从 blob 解出的类型名字符串包括
  `struct.std::__1::basic_string<…>`、`class.std::…`、**`class.mtgs::crypto::MTGKey`** 等。
  ⇒ 早前 `docs/vm_devirt.md` 里"该 blob 只是类型/符号元数据表、VM 不做 a5 加密"的结论**需修正**：
  至少这个 740 字节 blob 确实承担了 key 派生（blob 内嵌多段子流，740 是主入口 + 子表长度）。
- **外部调用**：VM 通过 globals vtable（`0x1042a3d10`，槽位：`+0x60/68/70/78/88/90/98/a0/a8` 分别指向
  `0x100304408` 等 6 个同族 wrapper）调用宿主逻辑；本样本经 GOT 的 `blr` 走了 `__Znwm`/`__Znam`/
  `_malloc`/`_calloc`/`_bzero`/`_memcpy`/`__ZdlPv`/`__ZdaPv`/`std::mutex::lock|unlock`/`__call_once`/
  `___dynamic_cast` 共 713 次桩调用（12 个符号）。
- **VM 栈**：每槽 8 字节 + tag 在 `+0x10`；堆分配用 `__Znwm`/`_malloc`。

---

## 5. 去虚拟化：核心只有两条指令

用 `artifacts/key_pcs.bin`（176,657 条 PC 序列）做静态统计（`scripts/key_loop_find.py`）：

```
指令类型(按执行次数): ldr 26158 / branch_cond 12314 / bl 7598 / str 5617 / ldrb 2820 / strb 476 / eor 48
```

**整段执行里只有一处 eor 被执行到**，且执行次数恰为 48 = 输出长度：

```asm
0x10039b3e8  ldrsb x8, [x23]      ; 取 a1 的第 i 个字节（char, 有符号扩展）
0x10039b3ec  eor   x8, x8, x20    ; 与 pad 字节异或 —— 执行 48 次
```

**唯一的输出写点**同样恰为 48 次：

```asm
0x1003a009c  strb  w9, [x8]       ; dst = 返回缓冲 + i, w9 = a1[i] ^ a0[i%16]
```

`scripts/key_xor_trace.py` 在 unicorn 里同时钩这三条指令并核对寄存器实况（真实首调用）：

```
eor 命中 48 次, x20 序列 =
  e8 d5 a0 05 69 de ca 57 0d 56 df cb 18 2d dd ed   ← 16 字节，然后整段重复 3 次
x8 == a1[i] (eor 前) : True
strb: dst == retval+i : True ;  stored == a1[i]^a0[i%16] : True
```

`x20` 每 16 次循环一轮，正好是 `a0[0:16]`；`a0[16:48]` **一次都没被读**。
（`a0` 的三个 16B 块还满足 `a0[32:48] == a0[0:16] XOR a0[16:32]`，即 16B 主 key 的 2-of-3 异或分享，
VM 只取第一块。）

**输出缓冲怎么来的**：`pc=0x1003a404c`（blob 内 opcode handler）调 `_malloc(size)`，
`size` 精确等于 `strlen(a1)`（0x5 / 0x10 / 0x14 / 0x30 / 0x3c / 0x64 六种长度都验证过）。
⇒ 说明 VM 内部先用 `strlen` 求长度再分配、再逐字节写。

---

## 6. 派生算法（伪代码）

```c
char *sub_100304618(const uint8_t a0[48], const char *a1, void *a2) {
    size_t n = strlen(a1);            // C 语义: 遇 0x00 截断
    char  *out = malloc(n);
    for (size_t i = 0; i < n; i++)
        out[i] = a1[i] ^ a0[i % 16];  // 只用 a0 的前 16 字节
    return out;
}                                     // a0[16:48]、a2 均不参与
```

Python（`scripts/rc4_key_pure.py`）：

```python
def derive_key(const48, a1, a2_zero=0):
    if isinstance(a1, str):
        a1 = a1.encode('utf-8')
    n = a1.find(b'\x00')
    if n >= 0:
        a1 = a1[:n]
    pad = const48[:16]
    return bytes(c ^ pad[i % 16] for i, c in enumerate(a1))
```

首调用实例：

```
a1 = "6fa25bc1-3aca-4845-a719-b009c3b3092a" + "251794687363"
out = deb3c1375cbca9662065bea87900e9d5dce08d645eeff37a6f66eff27b1ebfde
      d8ec92645bebfb603462e9f32f1eebde
```

---

## 7. 验证结果

### 7.1 unicorn 离线复现（不连设备）

```
python scripts/vm_key_uni.py case1
  stop=None  insn=176657  ret=0x200000001180
  out48 = deb3c1375cbca9662065bea87900e9d5dce08d645eeff37a6f66eff27b1ebfde
          d8ec92645bebfb603462e9f32f1eebde     ← 与真机逐字节一致
```

### 7.2 emu ↔ 纯算 对拍（`rc4_key_pure.py --verify`）

| 类别 | 组数 | 结果 |
|---|---|---|
| 真实首调用 48B 向量 | 1 | emu == pure == 真机 ✅ |
| 随机 `a0`(48B) × 随机 `a1`(48 字符可打印) | 8 | 逐字节全等 ✅ |
| 边界：`NUL@5` / `NUL@20` / `len16` / `len60` / `len100` | 5 | 输出长度分别 5/20/16/60/100，逐字节全等 ✅ |

（`artifacts/key_pure_verify.json`；`RESULT: PASS`）

### 7.3 真机抓包逐条对拍（`key_device_xcheck.py`）

`capture/a5probe1_device.jsonl` 里共 **39 条** `h304618` 调用（含 `a0`/`a1` 与配对返回值）：

```
h304618 calls = 39
matched=39  mismatched=0  skipped=0
```

其中 24 条 `a1` = 48 字符（首调用族，仅时间戳末位不同），15 条 `a1` = 16 字符
（`d49eac12XMYBS@He` / `0e3c7b96XMYBS@He` / `0814161eXMYBS@He` / `96a386f6XMYBS@He` /
`bbac93e4XMYBS@He` / `27838fceXMYBS@He`）。16 字符那批的返回值前 16 字节
（`8ce19960…` / `d8b09366…` / `d8ed9131…`）**全部由本公式精确算出**，之前"另一个 blob"的猜测被否证。

### 7.4 结构性质自检（不需要 emu）

- `a0 = 0` → `out == a1`（keystream 为 0）✅
- `a0` 只翻 1 位 → 输出只在 `0/16/32` 偏移处翻 1 位 ✅（周期 16）
- `a1` 半周期 → 输出半周期 ✅
- `a2 = 8×0xAA` → 输出不变 ✅（`a2` 无关）
- 翻转 `a0` 偏移 16/20/31/32/40/47 → 输出完全不变 ✅（`a0[16:48]` 无关）

---

## 8. 复现命令

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\keeta_3_14_200

# 1) unicorn 离线跑通（不需要设备）
..\..\.venv\Scripts\python.exe scripts\vm_key_uni.py case1

# 2) 纯算 + emu 对拍
..\..\.venv\Scripts\python.exe scripts\rc4_key_pure.py --verify -n 8 --json artifacts\key_pure_verify.json

# 3) 真机抓包逐条对拍（只读 capture/）
..\..\.venv\Scripts\python.exe scripts\key_device_xcheck.py

# 4) 关键指令取证（eor / strb 寄存器实况）
..\..\.venv\Scripts\python.exe scripts\key_xor_trace.py
```

---

## 9. 未解点 / 边界

1. **`a0`（48 字节 pad 源）的来源未完全静态还原。**
   - 已知：`a0` = `0x1003043c8` getter 返回的 MTGKey 对象指针，其前 48 字节即 pad 源。
     getter 逻辑：读 `__bss 0x10503faa0`；若 `cmn x8,#1`（即 == -1，未初始化）则
     `bl 0x103290430`（外部惰性初始化桩；`x0` = `0x10503faa0` 标志、`x1` = 描述符 `0x1042a3cd0`），
     随后 `ldr x0,[__bss 0x10503faa8]` 返回缓存指针。
     描述符 `0x1042a3cd0` 的原始内存（`fileoff 69876944`）：

     ```
     0x1042a3cd0  0000000000000000  0x0
     0x1042a3cd8  0000005000000000  0x50000000
     0x1042a3ce0  0844300001000000  0x100304408   ← ctor
     0x1042a3ce8  b03c2a0401000000  0x1042a3cb0
     ```

     ctor `0x100304408`：`malloc(0x60)` → `memset(+0, 0, 0x48)` → 把静态常量
     `0x10350dc20` 的 16 字节写 `+0x48`、`0x14` 写 `+0x58` → `str x19,[__bss 0x10503faa8]`。
   - 缺口：ctor 把前 48 字节**清零**，而运行期这 48 字节非零 ⇒ 该对象在 ctor 之后被别的路径回填。
     `callers.py` 对 `0x1003043c8` / `0x100304408` 都报 0 个 `bl` 调用者（只能经 CFR 间接路径到达），
     回填路径**未定位**（候选：同族 wrapper blob 或外部 SDK 注册时写入）。
   - 结论：`a0` 必须**采集一次**（本机常量，跨调用恒定，39 次真机调用完全一致）。
     本交付按任务书口径把它作为外部输入常量，不影响"给定 `a0` 即纯算"的结论。
2. **同族 wrapper 未逐个语义化**（`scripts/key_family.py` 静态提取，均已核实）：

   | wrapper | len | blob | 传入 len | 备注 |
   |---|---|---|---|---|
   | `0x100304454` | 0x3c | `0x1034ded44` | 0x30c | 与本文同构 |
   | `0x100304490` | 0x3c | `0x1034df050` | 0x13b0 | 返回 `&1`（布尔语义） |
   | `0x1003045d8` | 0x38 | `0x1034e0400` | 0x818 | |
   | **`0x100304618`** | **0x3c** | **`0x1034e0c18`** | **0x2e4** | **本文目标** |
   | `0x100304670` | 0x38 | `0x1034e0efc` | 0x240 | |
   | `0x1003046a8` | 0xc0 | `0x1034e0400` | 0x818 / 0xc9 | 体内两次调 VM |

   它们与 `a5` 加密链无直接关系（`a5` 只依赖 `0x100304618` 的返回值）。
3. **同一 blob 两个长度（已用实验澄清）**：`vmdis.py --list` 把 `0x1034e0c18` 登记为 `len=576`
   （`wrapper=0x0100304628`——其实是 wrapper 内的 `adrp` 指令地址，属该工具启发式误标），
   而真 wrapper 传 740。`scripts/key_blob_tail.py` 用 unicorn 把 blob 尾段改写后再跑：

   ```
   base                  : stop=None insn=176657 match=True
   tail 576..740 <- 0x00 : EXC READ_UNMAPPED  (pc=0x100391ed4) insn=30871  ← 尾段确被读取
   tail 576..740 <- 0xFF : ABORT at stub _abort                            ← 解码出错
   ```

   ⇒ **740 才是真实长度，尾段 164 字节参与解码**；576 只是 `vmdis` 的误登记，不是"共享表头"。

4. **`___dynamic_cast` 桩返回 0**（未实现），本样本 150 次调用未影响输出；若换输入触达 RTTI 分支则需补实现。
5. 本文只覆盖 **48B RC4 key 派生**；RC4 之后的 `deflate`/`base64`/`mtgsig` 组装不在范围内
   （下游已验证：`a5 = base64(RC4_periodic(deflate(JSON)))`，keylen=48，periodic=1）。

---

## 10. 相关文件

| 路径 | 说明 |
|---|---|
| `scripts/vm_key_uni.py` | unicorn 离线跑通 wrapper（`KeyUni.run_wrapper`），含 LIEF dyld bindings 打桩 |
| `scripts/rc4_key_pure.py` | **纯算交付**：`derive_key(const48, a1, a2_zero)` / `derive_key_48(...)` |
| `scripts/key_device_xcheck.py` | 39 条真机记录逐条对拍 |
| `scripts/key_xor_trace.py` | 抓 `0x10039b3e8/0x10039b3ec/0x1003a009c` 寄存器实况 |
| `scripts/key_confirm.py` | 13 组输入/长度语义实验（输出长度 = strlen(a1) 的证据） |
| `scripts/key_sens.py` | 输入敏感性实验（a0/a1 各字节、a2 无关） |
| `scripts/key_loop_find.py` | 从 PC 序列静态定位唯一 eor/strb 站点 |
| `scripts/key_family.py` | 静态提取同族 wrapper 的 `(blob, len)` 三元组 |
| `scripts/key_blob_tail.py` | 改写 blob 区间做实验，证明 740 是真长度 |
| `scripts/key_trace.py` / `key_write_trace.py` / `key_probe.py` | 调用直方图 / 堆写 / 堆布局取证 |
| `artifacts/key_pure_verify.json` | emu↔纯算对拍明细 |
| `artifacts/key_device_xcheck.json` | 真机逐条对拍明细 |
| `artifacts/key_pcs.bin` | 176,657 条执行 PC（uint64 LE） |
| `artifacts/key_xor_trace_stdout.txt` | 掩码循环寄存器实况输出 |
