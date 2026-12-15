# UNICORN_TVM — MusicallyCore TVM 的 unicorn 仿真骨架与单测（纯离线）

> 目的：把 `docs/vm/VM_INTERPRETER_SPEC.md` 的表链/双核/程序 blob 结论落成**可运行骨架**，
> 并对三个 native 原语 + 派发机制做逐字节单测。全过程**零设备动作**（读数一律来自既有离线产物）。
> 姊妹产物（不改动，仅交叉引用）：`docs/vm/VM_OPCODE_HANDLERS.md`、`docs/vm/VM_CTX_MAP.md`、
> `docs/vm/VM_HANDLER_CENSUS.md`（Agent-3 普查，coordinator 转发）。
> 产物：本文件 + `artifacts/vm_re/unicorn_tvm.py` + 运行日志 `artifacts/vm_re/logs/unicorn_tvm_*.log`。

---

## 0. 运行方法（项目根，项目 venv；unicorn 2.1.4 已装）

```bash
P=/e/PythonCodeObject1/ios_reverser_opus/.venv/Scripts/python.exe
$P artifacts/vm_re/unicorn_tvm.py tables      # 派发表体系清点（Core-A/B keyed + 0x189C4C8 raw + h19 运行期一致性）
$P artifacts/vm_re/unicorn_tvm.py sm3         # 单测1：SM3 压缩 0x260D5C54（r259 设备向量 8 组）
$P artifacts/vm_re/unicorn_tvm.py aes         # 单测2：AES T 表核 0x25FC68BC（r212 设备向量 15 组）
$P artifacts/vm_re/unicorn_tvm.py strb        # 单测3：字节写算子 op0x2c handler 0x25FFC444（直调）
$P artifacts/vm_re/unicorn_tvm.py micro       # 端到端微程序（引擎入口 0x25FF3D90 + [STRB][RET]）
$P artifacts/vm_re/unicorn_tvm.py dispatch 200 # 派发循环：s1_prog 静态解码 + 运行轨迹
$P artifacts/vm_re/unicorn_tvm.py all         # 全部（每次运行落一份日志）
```

最近一次全绿日志：`artifacts/vm_re/logs/unicorn_tvm_20261014_132338.log`（**7/7 PASS**：tables/sm3/aes/strb/micro/regcheck/dispatch；含 s1 静态解码 116 行）。

## 1. 仿真架构

| 部件 | 实现 | 依据/说明 |
|---|---|---|
| 段映射 | **load-map 语义**：按 `vmsize` 映射（页对齐），只写 `filesize` 的文件字节；其余为 unicorn 零初始化 | `__TEXT` 0x0+0x17BC000 / `__DATA` 0x17BC000+**0xCC94000**（file=0x2AB8000）/ `__BD_TEXT` 0xE450000+0x190B0000 / `__LTC_DATA` / `__LINKEDIT`。**关键**：`__DATA` 的 [filesize, vmsize) 是零填充区（运行期由 app 写）——仿真必须按 0 铺并注意下述外部依赖 |
| 宿主空间 | scratch 4MB @0x100000000（RWX）：宿主栈顶 0x100300000、VM 栈顶 0x100200000、程序区 0x100060000、返回哨兵（含 `ret`） | 与模块 RVA 空间无重叠 |
| 派发模型 | 直接按代码执行：引擎入口 0x25FF3D90 建 x19(PC 单元)/x21(寄存器堆)/x20(ctx 页) → `handler = (*(ctx+0x740)−0x12C7E18)[op] − 0x9A189` → `br`，handler 链自取指（PC+4） | 与 SPEC §2 一致；表链算术在仿真里**原样执行**，不旁路 |
| 导入 shim（新） | 解析 `LC_SYMTAB`/`LC_DYSYMTAB` → 扫描 **26,044 个 `br x16` 位点**，对 `adrp x16,p; ldr x16,[x16,#o]; br x16` 三重式解析出槽→符号名；命中 7 个已实现 shim（`_memset_pattern16/_memset/_bzero/_memcpy/_memmove/_memcmp/_strlen`）。命中时执行 Python 实现，置 `x16=ret桩` 使 thunk 的 `br x16` 自然返回调用者 | 缺 shim 的导入会在 `__stub_helper`(0x8CD4..) 处停止并报 "UNSHIMMED_IMPORT" |
| 停止条件/取证 | ① handler 级轨迹：PC ∈ 表内 handler 集时记 `(handler, op, word, word_addr)`（word 经 `[x19]` 二次间接读）；② 段外访问 fault（READ/WRITE/FETCH）记 `pc/lr` 现场；③ 到哨兵 = 正常返回；④ 步数上限 | 不编造跳转；任何异常一律停并落盘现场 |

## 2. 单测结果（全部可在上面的命令复现）

### 单测 1：SM3 压缩原语 `0x260D5C54`（设备向量 = `artifacts/r259_coreprobe.json` 的 `r=='core'` 记录）

- 现场复刻：`x0 → state 对象（[0]=0x40 计数, +8..0x28 = 32B state(LE u32), +0x28.. = 消息）`，`x1 = x0+0x28`（64B 块）。
- 运行期依赖（本轮新钉）：函数在 0x260D5D68 调 **`memset_pattern16(dst=sp+0x48, src=0x48B7390, 0xC0)`**；
  `0x48B7390` 在 `__DATA` 零填充区（**文件无字节**）。该 16B pattern 用**有界候选搜索恢复** =
  **`0x7A879D8A`(LE) ×4**（SM3 第二轮常量；9 候选 1 中，并对全部 8 个设备向量成立）。
- 结果：**仿真相位 = returned（全程执行到 ret）**；`仿真 vs 设备 8/8`；独立参考实现（本脚本内标准 SM3 压缩）`vs 设备 8/8`。

| # | 输入块（前 12B） | 期望 = 设备 s1（前 16B） | 仿真输出（前 16B） | 判定 |
|---|---|---|---|---|
| 0 | 636f756e743d313026 | c32fa8147b3f576e8341cc | c32fa8147b3f576e8341cc | MATCH |
| 1 | 0000000000000000 | a2346e1013bbc7b8d0fd | a2346e1013bbc7b8d0fd | MATCH |
| 2 | b82dc67928c96698 | 5a3ff42943b534bed3ae | 5a3ff42943b534bed3ae | MATCH |
| 3 | 725c243380000000 | c819f1bb9e483a765775 | c819f1bb9e483a765775 | MATCH |
| 4-7 | （见日志） | … | … | MATCH ×4 |

### 单测 2：AES-128 T 表核 `0x25FC68BC`（设备向量 = `artifacts/r212_aeswatch.json`）

- 现场复刻：`x0 → 密钥对象（+0xF0..+0x1A0 = 176B 轮密钥（含 +0x11C 字）、+0x1E0 = rounds=10）`；`x1 = 16B 输入`；`x2 = 16B 输出`。
- 运行期依赖：4 张 T 表 @`0x489750C/0x489790C/0x4897D0C/0x489810C`（含末轮字节表 @0x489850C），
  同样位于 `__DATA` 零填充区 ⇒ 注入 **r212 设备直读 dump**（`ttables` 字段，0x2000B @0x4897000）。
- 结果：**15/15 逐字节 MATCH**（16 条 aes_in 记录中 1 条无配对 out，故 15 组）。
- 附带判定：**该核不是标准 AES-128**——用标准 AES(key=4b4c76…, ECB) 对同输入的输出与设备全不匹配（0/16），
  与既有"自定义 S 盒/T 表变体"结论一致；仿真以**设备输出**为准绳（非标准向量）。

### 单测 3：字节写算子 op0x2c（handler 0x25FFC444 体 @0x25FFC4DC）

- 构造：`word = 0x0880502c`（`base=R2, val=R5, imm16=0x40`，构造式与 handler 解码式**互逆校验通过**）；
  `[x19]→word`，下一字 = 0x00（op RET）；寄存器堆 x21 预置 `R2=目标缓冲, R5=0x41`；`[x29-0x58]=0x9A189`。
- 期望：目标缓冲 +0x40 处出现 0x41，且尾派发链落到 RET 处理器。
- 仿真输出：目标 `@+0x3C..0x48 = 00 00 00 00 41 00 …` ✓；轨迹 `['0x25ffc444','0x25ffcdbc']` ✓。
- **判定：字节写 PASS；尾派发链 PASS（表查算术在仿真里端到端成立）**。

### 微程序端到端：引擎入口 `0x25FF3D90` + [STRB][RET]（合成输入，仅验机制连通）

- 程序字 = `[STRB R1←R3 imm=16][RET]`；VM 寄存器堆预填（`R1=目标, R3=0x5A`）。
- 轨迹：`0x25FF3D90 → 0x25FFC444（STRB）→ 0x25FFCDBC（RET）`；写出 `@+0x10 = 0x5a` ✓。
- **判定：PASS**（引擎初始化 → ctx/表链 → handler → 内存效应 → RET 全通）。

### 派发循环：`s1_prog`（设备直读 464B / 116 字）

- **静态解码（不依赖执行）**：116 字全解 = `(offset, word, op, 主表 handler[, META sub → 副表 handler])`，
  完整清单在日志尾部（`s1[i]` 行）。样例：`s1[0]=0x04419462 op=0x22 sub=0x11 → 0x25FF3FA0 →(副表) 0x25FF5DC4`；
  `s1[1]=0xfe400422 op=0x22 sub=0x10 → 0x25FF61F8`（LINKJ/VM CALL）；`s1[3]=0x895006b6 op=0x36 → 0x25FFAA00`（LDR64）。
- **运行轨迹（handler 级，6 拍，相位=stopped_at）**：

| step | handler | word @prog | 说明 |
|---|---|---|---|
| 0 | 0x25FF3D90 | — | 引擎入口（ctx/表链建立） |
| 1 | 0x25FF3FA0 | 0x04419462 @+0x0 | META（bits[11:6]=0x11 → 副表） |
| 2 | 0x25FF5DC4 | 0x04419462 @+0x0 | 副表 op 0x11 = OR |
| 3 | 0x25FF3FA0 | 0xfe400422 @+0x4 | META |
| 4 | 0x25FF61F8 | 0xfe400422 @+0x4 | 副表 op 0x10 = LINKJ（VM 调用/跳转） |
| 5 | 0x25FFCDBC | 0xfe400422 @+0x4 | **VM RET（共享槽）** |

- **停点与缺口（如实）**：LINKJ 把 PC 置为 `reg[R?]`；本运行中该寄存器 = 0，且入口 `x4'=[x4+0x10]=0`
  恰是引擎的动态跳转哨兵之一（`cmp x4,x8` 命中 → RET）⇒ 程序在**第 2 条指令即"返回"**。
  根因 = **未提供入口寄存器初值**（s1_prog 的 R25/R29/… 由调用方/前驱程序装载，见 SPEC §6.1 #7/#8）。
  这正是"无法继续即停、不编造跳转"的预期行为；静态解码清单因此并列给出，保证 116 字全有 handler 映射。

### 表体系清点（`tables`）——含 coordinator 的 h19 新证据

| 表 | 槽/存储 | 表 RVA | 条目语义 | 判定 |
|---|---|---|---|---|
| Core-A 主/副 | `[0x3968740]`=0x2B649F0 / `[0x3968748]`=0x2B64BF0 | 0x189CBD8 / 0x189CDD8 | **keyed**：条目−0x9A189 = 已知 handler（64/64） | 仿真直接可用（file-only） |
| Core-B 主/副 | `[0x3960960]`=0x1FF50A0 / `[0x3960968]`=0x1FF52A0 | 0x188ADF0 / 0x188BFF0 | **keyed**：条目−0xDDFC4 → 0x25E4xxxx（64/64） | 同上 |
| `0x189C4C8`（h19 堆对象 `+0x740` 指向） | — | — | **raw 直接指针数组**：条目本身=函数入口（38/50 经"前一条 ret/b"判定），与已知 handler 集**0 交集**；重复值索引呈 9 步长族（0x2606BF1C@27,36,45,54,63 等）⇒ 9×u64 描述符记录区 | **不是 keyed 派发表**；任何已验证 delta 都落不到合法 handler ⇒ 不进入 Core-A/B 派发链。运行期字节 vs 文件同址：**一致**（h19 dump 非零条目 2/2；与 coordinator "0/64 mismatch" 同结论）⇒ 静态数据，1:1 映射即可 |
| 状态观察点 | — | — | `0x189C4C8+0x530..0x548` | h19 报告的**运行期改写槽**（文件值 0x012E9248×4）；仿真若要保真需运行期快照，已作为观察点列出 |

- 兼容 coordinator 的判别力警告：本脚本的**keyed 判定锚定"槽指针 + delta + 已知 handler 集"**，不用"(值−key)∈核区"这类弱谓词（后者在 __DATA 内会误中上千窗口）。

## 2.5 register-trajectory 对拍（h28 v37 逐拍寄存器轨迹 ↔ unicorn 仿真）

数据：`artifacts/harvest_20261014_131423_h28/.tkd/tk_regs_35032_{0..5}.bin`（6×384 拍 @~50µs；
记录 = `{u64 ns; u64 pc; u64 x0..x28; u64 fp; u64 lr; u64 sp}`；本轮 **mcbase=0x120E7C000**）。
本仓库提取物：`artifacts/vm_re/h28_handler_invariants.json`（**按轮 + 池化**两套：`by_file[轮]` = 该轮内跨帧恒定寄存器；`pooled` = 6 轮池化。生成器 `artifacts/vm_re/tk_h28_regtraj.py`；模块内值已 −mcbase 归一化）。
命令：`$P artifacts/vm_re/unicorn_tvm.py regcheck`（**10/10 PASS**；口径：同 PC 不变量按"任意一轮"满足即 PASS——各轮 VM 现场不同，池化会稀释不变量）。

### 2.5.1 ★设备对文件模型的直接验证（本轮最强证据）

| 寄存器/位置 | 设备实测（h28，归一化） | 规范值（本仓库文件侧） | 判定 |
|---|---|---|---|
| `x20`（VM ctx 页） | **0x3968000**（= mcbase+0x3968000，全部 VM 帧恒定） | 0x3968000（VM_INTERPRETER_SPEC §2.2，引擎入口 `adrp`） | ✅ 一致（此前 r322 的"0x3970000"读法就此作废） |
| `x2`（shim thunk） | **0x260D6748** | 0x260D6748（§5.3 模块 arm64 shim 块） | ✅ 一致（引擎入口 `mov x2,x12` 语义成立） |
| `x5`（自址地标） | **0x25FF3D90** | 0x25FF3D90（§4.4 不透明谓词/MBA 输入） | ✅ 一致 |
| `x9`（handler 键） | **0x9A189** | 0x9A189（`[x29−0x58]` 减常量） | ✅ 一致 |
| `x10`（主表存储指针）；`x8`（handler 入口） | **0x2B649F0**；`x8`=当前 handler | §4.2（`[0x3968740]`=0x2B649F0） | ✅ 一致 |
| `x11`/`x16`（MBA 常量） | **0xFF5F9EBBF5D494AC** | §2.2 x16 常量 | ✅ 一致 |
| `x12`/`x22`（MBA 掩码） | **0xA061440A061440** | §2.2 x22 掩码族 | ✅ 一致 |
| **指令级 0x25FF3FD0**（META 子派发尾，`ldur x9,[x29,#-0x58]` 处） | `x9`=**0x189CDD8**、`x10`=**0xFFFFFFFFFED381E8**(−0x12C7E18) | §4.2 副表 RVA 0x189CDD8；MBA delta −0x12C7E18 | ✅ **设备直接命中副表与 delta**；unicorn 在同一条指令处复现同值（regcheck PASS） |
| `x19`/`x21`（PC 单元/寄存器堆） | `x21 − x19 == 8`（恒定） | §2.2（x19=x13−0x120、x21=x13−0x118） | ✅ 一致（设备值为堆地址，仿真为 scratch） |
| `x7/x23/x24/x25/x26`（帧槽） | 5 个堆地址，间隔 0x10 | §2.1 入口"8×16B 槽"雕刻 | ✅ 同构 |

另：设备帧里还反复出现 **`x27` = VM 指令字**（R258d 旧结论在 h28 复现）：`0xFE400422`=s1[1]（LINKJ，274 拍）、`0x04419462`=s1[0]、`0x18C1F6CF`=s1[14]、`0x518015E2`=s1[34] ⇒ **本轮签名现场执行的就是已知 s1_prog 程序**（程序身份设备侧确认）。

### 2.5.2 ⚠模型更正：CPU PC 不会"落入程序 blob"

VM 的字节码游标存放在 **PC 单元 `[x19]`**（§2.2），CPU 的 pc 始终在模块 handler 代码里；
因此"pc 首次落入 blob 地址"在本 VM 上不会出现。本轨迹里的"heap pc 帧"（如 0x1DB920xxx、0x1BAE96xxx）
不是字节码，而是**可执行匿名映射（JIT/VM_ALLOCATE）**上的代码；其 `lr` 家族为
**0x1008B1E8C**（×978，pc=0x1DB920DE4 配对）与 0xA820DDE8（×1）——均非模块、非常规堆。
（coordinator 转述的 `lr=0x4F3A7560` 未在本 h28 数据集中出现，按"另一轮/另一字段"记录，不作结论。）
仿真侧对策：`_on_bad_mem` 已加 **EXTERNAL_RET 分类**——取指目标 == LR 时按"返回到外部/JIT 代码"记录并停止，
便于后续把这类返回当作外部边界处理（`unicorn_tvm.py` 已实现）。

### 2.5.3 缺口①（s1_prog 入口初值）当前状态：**部分闭合**

- **已得**：①同 PC 寄存器不变量全表（17 个 handler PC）；②关键常量与表链的设备实测锚定（上表）；
  ③程序身份（x27 词流 = s1_prog）；④LINKJ 的**执行证据**：设备帧命中 `0x25FF6364`
  （= `blr x8` 之后的返回点，35 拍）⇒ 该轮 LINKJ 走了 **VM-CALL 原生调用路径**（x2 哨兵命中），
  且返回后寄存器恢复现场（x2=thunk 等）与规范一致。
- **仍缺**：**引擎入口帧未被采到**（`[0x25FF3D90,0x25FF3F40)` 0 命中，入口段过短/采样相位错过）⇒
  调用点 `x0`(程序基址)/`x1`(帧数据) 的具体值仍缺；blob 的**堆地址**也仍缺（`[x19]` 单元内容未被采样）。
- **下一步（精确可执行建议，v38）**：①采样时对识别为 VM 上下文的线程**同时读 `[x19]`（PC 单元）与 `[x21..]`**，
  直接把字节码游标与寄存器堆落盘 → 一次拿到 blob 地址 + 逐拍 VM 指令；②或在 launcher/sig-core 调用点
  （`0x260D1F18` 类 / `0x26097B94`）序言挂钩取 `x0..x4`；③拿到后即可把 `run_program()` 的入口
  （x0/x1/x2/x3/x4）换成设备真值，实现**全寄存器对齐的逐拍复算**。

## 3. 缺口清单（按对"直取 M1-M4"的优先级）

1. **s1_prog 入口寄存器初值**（R25=LINKJ 目标、R29=帧基等）——本轮 h28 已给出"同 PC 寄存器不变量 + 表链常量 + 程序身份"设备锚定（§2.5），但入口帧未采到 ⇒ 仍缺调用点 x0/x1 与 blob 堆地址；见 §2.5.3 的 v38 采样建议。
2. **A/B/C 段程序**（签名链首程序与描述符解密 pass）——只有 E(s1)/D 邻域(s2) 可跑；其余需 r331 描述符扫描类产物。
3. **逐请求输入材料**（sig-core 调用点 x1 帧数据、768B 上下文、64B 记录）——VM 程序真正的输入。
4. **零填充区的其它运行期常量**：本论已解决 2 个（AES T 表=设备 dump；SM3 模式表=恢复值）；
   仍未知：`0x48B14B0`（launcher 程序缓冲的**运行期**内容；文件无字节）、以及其余被构造器写入的页。
5. **运行期改写槽快照**（`0x189C4C8+0x530..+0x548` 等）——已列观察点。
6. **libc 依赖**：`rand`/`mach_absolute_time`（每签 5 抽 rand；VM/native 读取处需喂定值或 shim）。
7. **native callee 密钥态**：AES round keys、SM3 IV/块等逐签材料（r327 的 768B/64B 为候选载体）。

## 4. 诚实边界（本轮明确更正的读法）

- **`__DATA` 零填充区（RVA 0x4278000..0xE450000）文件无字节**。此前把"文件偏移处字节"当作该 RVA 运行期内容的读法作废
  （已修 `vm_dis.py` 的 `va2off` 使其尊重 `filesize`，返回 None 而非跨段误读）。
  受影响的具体地址：`0x48B7390`（SM3 模式表，本轮恢复）、`0x4897000..`（AES T 表，有 r212 设备 dump）、
  `0x48B14B0`（launcher 程序缓冲；**更正 SPEC §5.1**：其"文件内容为 arm64"是跨段误读——运行期内容由 app 写入，
  反而更强地支持"程序运行时生成"的结论）。
- **SM3 模式表是"恢复值"**：`0x7A879D8A`×4 由有界候选搜索得到（9 候选 1 中，8/8 设备向量通过，且与 SM3 常量语义吻合）；
  它**不是**从设备/文件直接读到的字节。若要零假设，需要设备端一次 16B/192B 只读 dump。写入者搜索状态（如实）：
  ① `add xR,xR,#0x390` + 前一条 `adrp→0x48B7000` 的全对偶扫描**已完成**——全文件仅 1 处命中，即 SM3 自身引用点（0x260D5C5C）；
  ② 放宽到 `ldr/str/stp/ldp/str q/stp q imm=0x390` 全寄存器对偶的扫描**未跑完**（后台任务空输出），
  结论按"未执行"处理、不作为负证据。
- **AES T 表注入自 r212 设备直读**（0x2000B @0x4897000）；非文件字节。
- 其余参与仿真的数据（4 张 keyed 表、ctx 页 0x3968000、Core-A/B 代码、s1/s2 blob）均为文件/设备直读原件，
  且 4 张 keyed 表已由引擎入口算术 + h19 运行期复核双重锚定。
- 本骨架**不做**：完整 app 初始化、ObjC/CF 交互、网络栈；导入 shim 只覆盖已验证需要的 7 个 libc 谓词（其余以"停止+报告"处理）。

## 5. 结论摘要

- **三个 native 原语单测**：SM3 8/8 ✅（含独立参考 8/8）、AES 15/15 ✅、字节写算子 ✅；
  机制端到端（engine→handler→RET）✅；s1_prog 静态解码 116/116 全解、运行轨迹 6 拍并**如实停在缺输入处** ✅。
- **两个核的运行期表依赖被逐一钉死并提供注入路径**（AES=设备 dump；SM3=恢复值），这是"最少可仿真集合"相较 SPEC §6 的**实质新增**：
  仿真不仅需要程序 blob 与帧数据，还需要 `__DATA` 零填充区里由构造器写入的常量表。
- 派发表体系三族（Core-A keyed / Core-B keyed / `0x189C4C8` raw 描述符）已在仿真内区分并给出锚定判据；
  `0x189C4C8` 与 h19 运行期数据一致、不参与派发，其 5 个运行期改写槽已列为状态观察点。
