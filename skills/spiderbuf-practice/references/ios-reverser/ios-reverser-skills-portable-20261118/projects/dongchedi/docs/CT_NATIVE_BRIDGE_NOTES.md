# 懂车帝 Medusa CT cipher — native-bridge 卡点专项笔记

> 范围：只搞清楚 CT cipher VM lift 里 "native-bridge" 这一个卡点。只读静态/已有产物，未连设备。
> 目标 leaf：cipher BC `VA 0x111682490`（3072 words，`scripts` 里 `BC_VA_CIPHER_SDK`），caller `0xea5afbc`，VM 引擎 `0xeabf0a0`（nest 区间 `0xeabf000–0xeac9000`）。
> 关键证据文件：`artifacts/medusa_vm_loop_log.md`、`scripts/sign_vm_interpreter_cipher.py`、`scripts/_probe_cipher_iter9[345]_unicorn.py`、`hooks/medusa_cipher_bridge_io.js`、`artifacts/medusa_cipher_op27_bridge.json`。

---

## ★ 首要澄清：本项目有两个不同的 "native 卡点"，别混

| 卡点 | 是什么 | 谁在攻 | 现状 |
|---|---|---|---|
| **A. cipher-BC native-bridge** | cipher BC (`0x111682490`) 执行中 `op27/sub0x11(0x13)` → `ldr x8,[x1]; blr x8` 调外部 native（真正的 CT 生产/委托）。跑到 ~16% (`pc 5119`) 死循环。 | **iter32–41**（用 **python 解释器** `sign_vm_interpreter_cipher.py`，不是 unicorn） | BC 层 ISA 已全 lift（零未知 opcode），卡在 native 副作用未建模 → 死循环 |
| **B. daisy-CS bulk 发布器** | nest VM 把"已成形的 563B CT bulk 指针"写进 daisy chunk-stream 结构（`CS.src`/`CS.n`）的 store handler。 | **iter93/94/95（unicorn）** | **unicorn 结构上已跑通**（0 fault），但只搬指针不产字节 → match16=false → 转 frida 差分 |

> 任务描述里 "iter93-95 unicorn 试 cipher BC 的 blr x8 native bridge 跑到 20% 放弃" 把 A/B 合并了。实际：**A 是 iter32-41（解释器，非 unicorn）**；**B 才是 iter93-95（unicorn）**，而且 B 的 unicorn **成功了**，放弃原因不是 native 卡死，是"发布器不产真 CT 字节"。下面 4 点分别讲清。

---

## 1. iter93/94/95 的 unicorn 尝试

三脚本共用同一套骨架（`_probe_cipher_iter93_unicorn.py:121-435`），互为增量，**目标都是 B（daisy-CS 发布器），不是 cipher BC**。

**搭法（三者一致）：**
- 加载 `ipa/AutoMobile.decrypted`，`parse_macho` 取段，按 ASLR slide 映射：`slide=0x2ac0000, base=0x102ac0000`（`iter93_unicorn.json`）。
- 预映射窗口（`_probe_cipher_iter93_unicorn.py:248-261`）：nest `0xeabf000–0xeac9000`、daisy CS `0xea55500`、leaf thunk `0xeaf5600`、memcpy leaf `0xeaf1f00`、BR 表 `0x14670b00`(+0x2000)、S盒 global `0x18e02b00`、混淆表 `0x154a8f00`。
- 叠加运行时快照页 `medusa_cipher_iter93_leave_snap.json`（128KB frida 抓的 GPR + 内存页；`_at_leave` 页优先 win，`overlay_snap_pages` `iter93:263-290`），CS 用 `raw40` bootstrap。
- **起跑 VA**：`0xeac1670`（daisy BLR 后的 nest resume 落点），从 daisy pc `0xea557e4` 强制过来（`set_regs` `iter93:292-316`）。
- **按需补页**：`on_unmapped`（`iter93:371-395`）先从 macho 加载对应页；VA≥`0x100000000` 则造匿名 RW 页；否则记 fault 停机。

**跑到哪 / 结果（`artifacts/medusa_cipher_iter93_unicorn.json`）：**
- iter93：`ok:true, reached_563:true, insn_n:431, faults:[]`。**431 条指令就命中** store PC `0xeac6f38`，写 `CS.n=563`、`CS.src=0x148945620`（bulk 指针）。**unicorn 没卡在任何 native。**
- iter94（`:577-604`）：解码 store-op 语义 = `STR X11,[X10,X12] ≡ *REG[dst]+sxth(imm)=REG[src]`，handler `0xeac6eb8`，br_idx 18；`X10=CS, X12=off, X11=val`。
- iter95（`:640-672`）：追 REGFILE provenance — `R18→0x233/563`（preseed）、`R4→bulk 指针`（从 `frame+0x1c78` indexed load）。

**为何"放弃"转 frida 差分**（三份 `medusa_cipher_iter9[345]_offline_blocker.json` 全 `match16:false`）：
- store handler 只把**上游已算好的 bulk 指针**塞进 CS chunk-stream，**不生产那 563 字节 CT**。真 CT 字节要靠 cipher（=卡点 A）。
- 三份 blocker 的 `required_for_offline` 都指向"需要 same-sign cipher I/O（R4 frame / report+key / bulk563）"→ 于是转 frida 同签差分抓 live bulk563 喂 oracle。

**可复用资产：** 整套 unicorn 骨架（`parse_macho`/`va_to_file`/`load_ida_page`/`overlay_snap_pages`/`set_regs`/`on_unmapped` 按需分页）是**通用的**——喂一份 live 快照就能在 unicorn 里跑二进制任意区段，**含直接执行原生 callee**。这正是攻卡点 A 最省力的现成底座（见第 4 点）。

---

## 2. native-bridge callee 清单（卡点 A 的核心）

cipher BC `op27/sub 0x11`(NATIVE_INDIRECT@`eac1594`) 与 `sub 0x13`(ADR@`eac15b8`) 都汇入统一 bridge：
**静态 `eac1654: ldr x8,[x1]; ldr x0,[x4]; blr x8`（LR=`eac1670`，x0 返回值丢弃、靠副作用）**（log `:324`；解释器 `:3162-3166`）。

### 2a. Bridge trampoline / 闭包调用族（`[x1]`/`x8` 实际落点）
证据：log `:327-328`、解释器 `:79-104`、`hooks/medusa_cipher_bridge_io.js`、`op27_bridge.json`。

| callee VA | 形态 | 作用 / 副作用 |
|---|---|---|
| `ea60e44 / ea60e5c / ea60ea0` | `b ea5d660`（跳板） | 三个入口都尾跳到 ea5d660 |
| `ea5d660` | `ldp fn,arg,[x0]; ldp x1,x2,[x0,#0x10]; br fn`（tail，magic `0xa0223514…`） | call-struct 分发器，无对象写回 |
| `ea60e74` | `ldp fn,arg,[x0]; blr fn; str ret,[obj,#0x10]` | 内层 blr 结果写 `obj+0x10` |
| `ea60ed4` | `ldp fn,arg,[x0]; ldr x1,[obj,#0x10]; blr; str ret,[obj,#0x18]` | 内层 blr 结果写 `obj+0x18` |
| `ea60eb8` | — | 无副作用 |

- `op27_bridge.json`：wrap 入口 `ea5af50` 的 `x8=0x16eabd430`（**栈上闭包对象**，非代码），`arg0=[x4]=helper ea60e38`，`x2=0x171(369)`=report/data 长度。

### 2b. 闭包内层 fn（真正被 blr 的目标；iter35 live 抓）
证据：log `:336-337, 369, 375`。

| inner fn VA | 是什么 | I/O / 副作用 |
|---|---|---|
| `ea71b30` | `std::chrono::steady_clock::now` → `STR x0,[arg]; ret arg` | 写时间戳到 arg，**恒等返回 arg**（非 malloc）；只影响 liveness，不进 CT |
| `eaea450` | 同上"return arg"恒等写回 | ea60ed4 的内层，写 `+0x18` |

### 2c. ME/CT 组装 & 消费闭包（iter60；nest ME-window，table `0x1141bb*`）
证据：log `:533, 558-560, 723-724, 738`；解释器 `:88-104`。

| callee VA | 形态 | 作用 |
|---|---|---|
| `ea54a10` (wrap) @`0x1141bb428` | `ldp fn,arg,[x0]; blr→eaaad50; str→+0x18` | body≈pkcs7，**≠ wire CT**（037 已证伪） |
| `eaaad50` | wrap 内层 | pkcs7 中间叶，非最终 CT |
| `ea556bc`/`ea556e0` (var2) | — | 写 var2 段（2B，如 `c0c8`） |
| **`ea55844` (ME 消费)** @`0x1141bb6b0` | `LDP X9,X8,[X0]; LDR X0,[X0,#0x10]; BLR X9` → `blr→eaca6b4` | 消费**已成形的 data\***（`ME=hdr20‖var2‖0102‖CT‖T21`） |
| **`eaca6b4`** | medusa 末端 worker | **= b64 步**（log `:109,533,560` 明标"b64@eaca6b4"）；输入是已含 CT 的 ME → 输出 wire `data_full_hex`(685B) |

> **关键认知**：`eaca6b4` 是 **base64 编码**，不是 CT 生产者。**CT 在到达 `ea55844`/`eaca6b4` 之前就已在 `data*` 里成形**。真正的 CT 汇编发生在更上游的 "nest native"（live BT 稳定含 `ea4b96c`，log `:724,730,738`），VA 尚未精确钉死——这是唯一还没静态定位到具体地址的 callee。

### 2d. daisy-CS 叶（卡点 B 路径，供参考）
`eaf5610 → eaf1f5c`（memcpy 类小叶，Frida `unable to intercept`，log `:1011,1024`）；store handler `eac6eb8/eac6f38`。

---

## 3. 现有解释器怎么处理 native-bridge

`sign_vm_interpreter_cipher.py` **两层处理**：

**(1) op27 native 分派（`:3162-3266`）：**
- 有 `native_bridge` dict 时，按 `mode` 分支（`:3173-3245`）：
  - `inject_seed`：把 live 抓的 seed4 写 `outbuf+0x460`（**仅取证，不推导**，`:3189-3210`）；
  - `continue`/`splice_regs`/`adr_bridge`：**跳过 native blr 副作用，`pc+=1` 续跑**，指望后续 BC 自己写结果（`:3211-3228`）；
  - `nested_goto`：把 `R[ra]` 当 BC 指针跳转（`:3229-3245`）。
- **无 `native_bridge` 时**（`:3246-3261`）：emit `sem:"NATIVE_INDIRECT"`，`unknown["27/native"]++`，**`break` 直接 halt**。→ 默认 = 停机。

**(2) 闭包副作用 stub 表（`:616-715`，模拟 2a/2b 的写回，让控制流活下去）：**
- `stub_helper_closure`（`:676-715`）：对 `ea60e74`→写 `obj+0x10`、`ea60ed4`→写 `obj+0x18`、`ea5d660`→tail 无写回（必要时 seed +0x10）。
- `stub_inner_helper_call`（`:641-673`）：模拟内层 fn——`ea71b30`→写伪时间戳恒等返回（`:653-661`）；size-like arg→`_fake_heap_alloc`（`:664-665`）。
- `_fake_heap_alloc`（`:616-638`）：bump 分配，给 `+8/+0x10/+0x18` 播种自指针，`+12` 播 1——**纯粹为了后续 LDR≠0 / B.EQ 不误 taken**，消 iter35-40 的死循环门（B.EQ@2500/5122/2193）。

**结论**：解释器**不 halt、也不真算**——它用 stub 表**只模拟 native 的结构性副作用**（指针写回、分配、时间戳），让 BC 控制流推进；但**从不重实现内层真 crypto worker**（`eaca6b4`/上游 nest-native）。所以能越过一个个死循环门，却始终 `match16=false`（产不出真 CT 字节）。

---

## 4. 建模难度判断 & 最省力补法

**性质判定：软件可 lift（不是硬件墙）。** 依据 §5 五分法：
- callee 全在 decrypted `__TEXT`（`0x10EA00000` 区，解释器/unicorn 都已映射）；
- 唯一非纯函数是 `ea71b30 = steady_clock::now`（时间源，输出只影响 liveness，不进 CT），其余（`eaca6b4` b64、`eaaad50` pkcs7、memcpy 叶、上游 nest-native 汇编）都是**内存的纯函数**；
- **无 keystore/SE/attestation/现场硬件签名**——不满足止损线 (B)。

**还差什么**：cipher BC 的 ISA 已全 lift（`probe_run_cipher_bc.py` 合成输入下 1768 步零未知 opcode，log `:85`）。缺的**不是 opcode**，是 native 内层 worker 的**真实语义**——目前 python 只做结构 stub，产不出真字节；且上游真 CT 汇编器（BT 含 `ea4b96c`）的**具体 VA 还没静态钉死**。

**最省力补法（推荐，按性价比排序）：**

1. **★ 用 unicorn 直接原生执行 cipher BC，让 `blr x8` 真跑 callee**（不再 python 重实现）。
   - 直接复用 iter93-95 已验证 **0-fault** 的 unicorn 骨架（第 1 点：全 `__TEXT` 映射 + 按需分页 + live 快照叠加）。
   - 输入：抓一份 **cipher 入口 live 快照**（`R4` frame / report / key / nonce），复用 `medusa_ct_iter93_leave_snap.js` 那套抓法，起跑设到 cipher caller `0xea5afbc` 或 leaf 入口。
   - 需补的 shim **仅 ~3 个真外部**：`steady_clock::now`(`ea71b30`)→返常量；`malloc`/`memmove`(`eaaad50`/`eaf1f5c` 叶)→unicorn 已能按需分页，加一个 bump-malloc 拦截即可；如遇 `objc_msgSend` 再补。
   - 这样 `eaca6b4`(b64)、上游 nest-native 汇编器**全部原生跑**，无需逐一还原——**避开了 §3 stub 表产不出真字节的根本问题**。

2. 次选（若坚持 pure-python）：先静态定位上游真 CT 汇编器 VA（跟 `ea4b96c` BT / `ea55844` 之前写 `data*` 的作者），再逐函数 lift。工作量远大于 1。

3. 兜底（已是 fallback）：frida 把 `eaca6b4`/cipher leaf 当 oracle 抓 I/O（§6 混合，非纯离线但最快 e2e）。

> 一句话：**这是耗时问题不是可行性问题**，且 §3 已证 ISA 全通、无硬件墙。最省力 = **别在 python 里 stub native，改用 unicorn 让原生 callee 自己跑**，只补 steady_clock/malloc 两三个 shim。
