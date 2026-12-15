# static_k2 — MSSDK VM（抖音 41.0.0 iOS）：medusa 主程序定位与 ISA 反虚拟化（进行中）

> 目标：反虚拟化 `x-medusa` 的 CT(608B) 生成路径，交付可离线复现的 Python。
> 本文件只记录**本轮新证实的静态事实**与**阻断点**；task-18 的信封/常量池/CT 统计数据见 `docs/static_k_mssdk_vm.md`。
> 二进制：`projects/douyin_41_0_0/ipa/app_bundle/AwemeCore`（1,036,201,232 B，cryptid=0，vmaddr==fileoff）。运行期 base=0x280000000。

---

## 0. 一句话结论

medusa 的 CT 生成**在 VM 里**：主程序 = 静态 __TEXT 里的 `0x2A2BF9D0`（18544 words），VM-CALL 编码 = `op22 sub16`（程序内 10 处），8 步 native 回调 ABI 已还原。

**task-19 新进展（`[仿真]`，见 §11）**：已用 unicorn **原样执行真机的引擎与全部 handler**（不改一字节代码），喂真机 medusa 帧的 x1..x4 后程序跑到自然退出、稳定发出 **347 次 native import**；用真机帧数据桩住 8 个 provider 后，复现出真机 12 步链的**前 4 步 + 第 5/6/9 步**
（实测序 `p1_256,p2_320,p3_64,p4_32,p5_256,b64dec,b64enc`；真机序 `p1,p2,p3,p4,b64dec,p5,b64dec,b64dec,p6,b64enc,p2,b64enc`）。
分叉根因已定位到机制：MSSDK 的 native import 是「对象 + 通用胶水」模型（VM 在栈上构造 `{fn,sret,arg0,…}` 交给 `0x79EA4xx` 胶水，胶水再 `blr fn`），只桩掉 `blr` 会丢失胶水对对象字段/堆缓冲的副作用。
**离线复现唯一缺口 = 设备堆镜像**（引擎入口单点只读即可采，清单见 §11.4），不是算法缺失。
当前 CT 复现率 **0/41**（fm1 帧）/ **0/3**（r17/r19 三对 PT-CT），硬验收未达成；阻断点与精确采集清单已交接 lead。


---

## 1. VM 引擎 ABI（实测 dis 0x791ABB4–0x791ACF8）

```
engine(prog, import_obj, arg3, const_tbl, desc)   // desc = {0x791ABA0, vm_stack_top, 0}
  x20 = &slot_base(0x3AA29000)
  [sp+0x18] = [x20+0x3F0] + delta + 0x1F8        // op22 子派发表
  [x29-0x60] = 0x4E8C                            // handler bias
  x28 = vm_stack_top - 0x120                     // PC 槽
  x24 = vm_stack_top - 0x118                     // 32×u64 regfile
  [sp+0x30] = &(x1)   [sp+0x20] = &(x2)          // VM native-import 用
  *x28 = x0                                      // PC := 程序指针
  取指 → op = w & 0x3F → table[op] - 0x4E8C → br
```

- `delta` 由 OLLVM 混淆算术链算出（**必须用真机代码仿真**，手抄常量会错）。
- **handler 表 = `0x3234E038`**（`handler = entry − 0x4E8C`，147 项 = 64 主 + 63 副 + 20 meta；主区 `0x791F8A4..0x79232F0`，副区 `0x7923304..0x79264D0`，meta 区 `0x79267D0..0x7926E80`）。
  判据：`0x791F8A4` 实测 `eor w16,w14,w15; sbfiz x14,x14,#3; ldr x15,[x24,x14]; ...; str x15,[x24,x14]; b 0x791F75C` ⇒ 用 x24=regfile 且跳共享尾，符合 VM handler 形态。
  反例否证：slot+delta 算出的 `0x3234D4A8` 表项减 0x4E8C 落到 C++ 清理块（`0x795F32C` 等），是红鲱鱼；delta 手算仍有 0xB90 偏差（见 §7）。
- native 调用：`0x791D370` 的 stub 从 `[sp+0x30]`/`[sp+0x20]` 取对象与参数，`blr` 后 LR=0x791D38C（=签名 trace 里反复出现的 LR 来源）。

## 2. 字格式（ISA）

| 字段 | 位 | 说明 |
|---|---|---|
| op | [5:0] | 主操作码，索引主表 64 项 |
| sub | [11:6] | 仅 `op==22`(0x16) 使用，索引副表 |
| F1 | [31:27] | 操作数/寄存器号 |
| F2 | [26:22] | 操作数/寄存器号 |
| F3 | [21:17] | 操作数/寄存器号（部分 op 作二级派发索引） |
| F4 | [16:12] | 操作数/寄存器号 |

- 取指为 `ldr w`（LE），PC+4；字节码缓冲可被 VM 自解码回写（`0x791F83C`：`mvn/eor #0x68275FEC` 后 `str` 回原处）。
- 已验证：LE 词序的 op 熵显著低于 BE（例：程序 0x2A2BF9D0 op-H=1.16），bit-reverse 变换无改善 ⇒ LE 正确。

## 3. 已解出的操作码语义（从 handler 反读，逐个核对）

### 3.1 `op15` — `X[dst] = X[src] + sext16(imm)`

handler `0x791FED0`：
```
ldr w13,[x16]                    ; 当前指令字
x14 = w13>>27                    ; src = F1
x0  = ((w>>26)&1)<<4 | ((w>>17)&0xF)   ; dst = (bit26<<4)|bits[20:17]
imm[9:0]   = bits[15:6]
imm[14:10] = bits[25:21]
imm[15]    = bit16
X[dst] = X[src] + sext16(imm)
```
⇒ 20-bit 散布立即数（16-bit 有符号 + 5-bit 选择）。

### 3.2 `op45` — 同上另一种编码（`add immediate` 家族）

handler `0x7921B48` 本体 `0x7921B68`：
```
a = (bit31<<4) | bits[10:7]        ; 源寄存器
b = (bit6<<4)  | bits[15:12]       ; 目标寄存器
imm16 由 SIMD(ushl/and/ext) 从散布位拼出 → sxth
X[b] = X[a] + sext16(imm)
```

### 3.3 其它（部分）

- `op22 sub16` = **VM-CALL**（native import 调用编组），与 TikTok TVM 的 meta sub-op 16 约定一致。
- `op22` 其它 sub：2/4/6/8/10/12/14/18/34/44 等 = meta 操作（退出/返回/分支）。
- `op42` handler `0x7921C9C` = 只做取指+派发 ⇒ 近似 NOP。
- `op14` = **二级派发**（`ldr x14,[x14]` 后 `sub x17,...; br x17`），F3 作索引（直方图：F3=0 有 3644 次，F3=1 462 次，F3=16 420 次…）。
- `op47` = 位域/掩码运算（`lsl/lsr/neg/lsl` + `ubfiz`），疑为「取 bit 段/拼立即数」。
- `op18` = 立即数装载（SIMD `fmov s1/s0` 拼 16-bit，+`orr` 拼 32-bit）。

> 剩余操作码（op00/02/07/09/10/11/19/24/29/30/31/32/34/39/44/46/53/54/58/59/62）尚未逐个语义化；有真实 op trace 后可一次性对完。

## 4. medusa 主程序（决定性定位，来自 lead 的 identify）

- 引擎程序清单（`capture/vmid2_stdout.log`）：`0x2A1B1C90 ×935`、`0x2A2B99A0 ×55`、`0x2A2D2070 ×37`、**`0x2A2BF9D0 ×37`（medusa/report，depth=1，首词 0xEF3B7812）**、`0x2A198A40 ×37`、`0x2A1B2A70 ×37`、其余 4–16 次不等。
- 程序范围：起点 `0x2A2BF9D0`，下一个程序起点 `0x2A2D1B90` ⇒ **18544 words / 0x121C0 字节**。
- op 直方图：`op14 6205`、`op45 2619`、`op15 2257`、`op07 1394`、`op18 1225`、`op00 995`、`op62 875`、`op54 468`、`op30 419`、`op22 95`（其中 sub16=10）… ⇒ 典型「大量算术/立即数拼装 + 少量调用」的编译体，与「608B CT 变换被完全展开」一致。
- 前 11 词是常量装载序列（op15 连续，F3 从 31 递减），第 12/13 词为 `op47`+`op42`（native 调用编组前的准备）。

## 5. VM-CALL 站点（op22 sub16，10 处）

| # | 文件内偏移 | vmaddr | 前导特征 |
|---|---|---|---|
| 0 | +0x3928 | 0x2A2C32F8 | `op47 F1=11 F2=22 F3=17 F4=16` / `op42 sub47` / `op14 sub63` / `op14 sub33 F1=8 F2=5 F4=4` |
| 1 | +0x3D50 | 0x2A2C3720 | 同上（F4=4） |
| 2 | +0x3F58 | 0x2A2C3928 | 同上（F4=24） |
| 3 | +0x4050 | 0x2A2C3A20 | `op14 sub33 F1=8 F2=7 F4=3` |
| 4 | +0x425C | 0x2A2C3C2C | `op30 sub20` + `op14 sub63` |
| 5 | +0x436C | 0x2A2C3D3C | 同 #3 |
| 6 | +0x7220 | 0x2A2C6BF0 | 同 #4 |
| 7 | +0x7420 | 0x2A2C6DF0 | 同 #3 |
| 8 | +0x7618 | 0x2A2C6FE8 | 同 #3 |
| 9 | +0x9D3C | 0x2A2C970C | 同 #3 |

- 站点之后紧跟 `op14 sub15/sub61/sub22/sub33` 的「取返回值」序列（`op19/op32/op59` 出现），符合 native 调用后回填 sret 的形态。
- 8 步回调链（identify 实测，eng=0x2A2BF9D0，37 次/次签名）：
  `provider_1_256B → provider_2_320B → provider_3_64B → provider_4_32B → b64decode → provider_5_256B → b64decode → b64encode_A`
- 10 个站点 > 8 步：多出的 2 个疑为 `b64encode_A` 前的长度/头部编组调用，或 `b64decode` 的重复调用点（待 op trace 对齐）。

## 6. 回调 ABI（`capture/vm_cbl1_20261116_210120.jsonl`，929 事件）

所有 8 个回调在 medusa 帧内实测：**x2 = 目标函数绝对地址（=base+off）、x0 = 对象/字符串指针、x1 = 0xA061440A061440（常量）、x3 = base+0x323711D0（__DATA.__const 内 0x0809xxxx 代码指针表）、sret = x8**。
provider 1/2/4/5 与两个 b64 的 x0 是不同堆对象指针、37 次内恒定；provider_3 的 x0 = base+0x2B34246E（__TEXT 字符串区）。
`ct_alloc`（0x79EA480）296 次全部 eng=0x2A2BF9D0、depth=2、x1=0x14703 ⇒ medusa 帧内还有一层嵌套引擎调用（另一程序），分配发生在 depth=2。

import thunk 族：`0x79EA548 / 0x79EA690 / 0x79EA718 / 0x79EA79C`，都是
`stp x29,x30,[sp,#-0x10]!; bl 0x79EAC6C; ldp x29,x30,[sp],#0x10; ret`（返回点 0x79EA550/698/720/7A4）。
invoker 从对象取 `fn/target/args` 再 `blr`；因此 VM 里 native 调用被编组成「对象指针 + 常量 + 目标函数指针 + const 表指针」四元组，stub 只代表参数编组类别。

## 7. 阻断点与未决

1. **静态上 handler 表自洽性存在一处 0xB90 偏差**：用真机代码仿真 engine prologue 得 `delta=-0x1124BA0`，`slot(0x33472048)+delta = 0x3234D4A8`；但 handler 形态证明真表是 `0x3234E038`（差 0xB90）。可能是仿真环境（unicorn 2.1.4 数据读缺陷，见下）或读法差异；**不影响** `handler=entry-0x4E8C` 与 64 op 地址（已用 handler 代码形态核实）。
2. **unicorn 2.1.4 在本机不可靠**：同一映射下，CPU `ldr` 从 0x3234xxxx 页会抛 `UC_ERR_READ_UNMAPPED`，而 `uc.mem_read` 正常；改逐 4KB 映射仍偶发。离线执行需要「把 __DATA.__const 窗复制到 scratch 并改 slot 指向」的重定位方案（`scripts/mssdk_vm_trace.py` 已写骨架，`UC_ERR_MAP` 待修）。
3. **缺动态输入**（决定性）：
   - 真实 op 执行序 + regfile 快照（`scripts/mssdk_vm_ophook.js`，12 个 handler 入口，仅 medusa 帧活跃时记录，上限 20 万条）；
   - 8 个回调的 sret 输出（`scripts/mssdk_vm_thunk_hook.js`，thunk onLeave 读 x8 dump 0x200B）。
4. 结果：CT 逐字节复现 **0/3**；`build_ks()`/`build_ct()` 仍为 `NotImplemented`（`scripts/mssdk_vm_repro.py` 的 `VmBytecodeUnavailable`）。

## 8. 拿到数据后的复现路线（可执行）

1. 用 `ophook` 的 op trace 对齐 §3 语义并补齐未解 op（trace 给出 (op, word, regfile) 三元组，可自动推导每条 op 的读/写寄存器与算术）。
2. 用 `thunk_hook` 的 sret 输出回放 8 步回调（provider 1/2/4/5、b64decode ×2、b64encode）。
3. 用 Python 解释器跑 medusa 程序：初值 = 引擎 arg1（import 闭包对象指针表）、arg3（base+0x323711D0 表）、desc 的 vm_stack_top；内存模型 = 32×u64 regfile + 线性内存（含 PT 1024B 报告缓冲与输出 653B raw）。
4. 对 3 对 (PT,CT) 逐字节验证；抽出 CT 生成子式写 `build_ks()/build_ct()` 并跑 `mssdk_vm_repro.py --check`。

## 9. 本轮产物

| 产物 | 内容 |
|---|---|
| `scripts/mssdk_vm_medusa.py` | medusa 程序解码器：`hist`/`calls`/`dis`/`dump` |
| `scripts/mssdk_vm_thunk_hook.js` | attach-safe 采集：引擎/4 thunk/8 回调/ct_alloc，含 sret dump |
| `scripts/mssdk_vm_ophook.js` | medusa 帧内 12 个 op handler 的 (op, pc, word, regfile) trace |
| `scripts/mssdk_vm_trace.py` | unicorn 离线执行骨架（表重定位方案，待修 UC_ERR_MAP） |
| `binary_analysis/mssdk_vm_medusa.json` | 程序范围/ISA/op 直方图/10 个 VM-CALL 站点/回调 ABI |
| `artifacts/mssdk_vm_medusa_prog_disasm.txt` | 0x2A2BF9D0 起 18544 words 全量解码清单 |

## 10. 复跑

```powershell
.\.venv\Scripts\python.exe scripts\mssdk_vm_medusa.py hist
.\.venv\Scripts\python.exe scripts\mssdk_vm_medusa.py calls
.\.venv\Scripts\python.exe scripts\mssdk_vm_medusa.py dump artifacts\mssdk_vm_medusa_prog_disasm.txt
```

## 11. rehost：真 ARM 引擎 + 真 handler 离线执行（task-19 主产物，`[仿真]`）

### 11.1 方法
`scripts/mssdk_vm_rehost.py`：unicorn 2.1.4 直接执行 AwemeCore 里**未修改的**引擎（`0x791ABB4`）与 handler 巨函数（`0x791F8A4–0x79232F0`），
用 `UC_HOOK_MEM_{READ,WRITE,FETCH}_UNMAPPED` + 按 4KB 页从 Mach-O lazy 载入，解决了先前多页 map 不可靠（`UC_ERR_READ_UNMAPPED` / `UC_ERR_MAP`）问题。
驱动参数直接取真机 medusa 帧（`capture/vm_ed1_20261116_214522.jsonl`）：

| 引擎寄存器 | 值（unslide 后） | 来源 |
|---|---|---|
| x0 | `0x2A2BF9D0` | 程序指针（lead identify 日志） |
| x1 | `d1` dump 复制到 scratch | 引擎 arg2 = import 对象根 |
| x2 | `0x32370E40` | 引擎 arg3（跨启动恒定） |
| x3 | `0x323711D0` | 引擎 arg4（跨启动恒定，0x0809xxxx 代码指针表） |
| x4 | `{marker, stack_top, 0}` | 描述符；**marker = `0x79EA420`**（=unslide(0x2879EA420)），不是 `0x791ABA0` |

### 11.2 结果（`artifacts/mssdk_vm_rehost_run1.json`）
- 程序 `0x2A2BF9D0` 跑到**自然退出**（`rc=ok`，返回哨兵 `0xFF5F9EBBF5EAA124`），稳定可复跑。
- VM 共发出 **347 次 native import**（332 次胶水 + 15 次 provider），目标全部落在 `0x79EA4xx–0x79EA8xx` VM import thunk 族。
- 用 fm1 帧的 8 个 provider `d` 缓冲做桩后，复现的 provider 序 =
  `p1_256 → p2_320 → p3_64 → p4_32 → p5_256 → b64dec → b64enc`（7 步，`n_stubbed=7`）；
  真机 12 步序 = `p1_256 → p2_320 → p3_64 → p4_32 → b64dec → p5_256 → b64dec → b64dec → p6_32 → b64enc → p2_320 → b64enc`。
  ⇒ **前 4 步逐字对上**，第 5 步分叉：真机先有一次 `b64dec`（其 x2=`0x2878CBCC0`，即 wrapper `0x78CBD14` 内 `bl`，属 native 侧调用），我们直接进 `p5`。
- provider 调用的 VM 现场（与真机 THK 一致）：`x1=0xA061440A061440`、`x3=0x323711D0`、`x2=provider 绝对地址`；
  对应 VM PC 确定性：p1 `0x2A2C2CFC`、p2 `0x2A2C3E70`、p3 `0x2A2C760C`、p4 `0x2A2C7B7C`、p5 `0x2A2C7FA4`、b64dec `0x2A2C8C5C`、b64enc `0x2A2CCFD8`。
- 返回值模型实验（恒 0 / 按名字返回长度 / 沿用上一 x0）三组结果完全相同 ⇒ 分叉不是 provider 返回值导致。

### 11.3 分叉根因（已定位到机制，未解）
MSSDK 的 native import 不是直接 `bl` 到 C 函数，而是「**对象 + 通用胶水**」：
VM 在栈上构造 `obj = {fn, sret, arg0, arg1, …}`，把 `obj` 传给 `0x79EA4xx` 胶水，胶水按 `fn` 做参数编组后 `blr fn`
（如 `0x79EAC6C: ldp x9,x8,[x0]; ldr x0,[x0,#0x10]; br x9`）。
因此每个 import 的语义都藏在对象里；只桩掉 `blr`（跳过胶水）会**丢失胶水对对象字段/堆缓冲的副作用**，VM 后续读这些字段就分叉。
尝试让胶水「真跑」：胶水本身调用 `fn`（`0x79FB4EC` / `0x79246D8` / `0x7924730` / `0x7944660`(memcpy 类) / `0x7A06AC8` … 均为 MSSDK C++ 函数），
这些 C++ 函数依赖设备堆与全局对象；在无堆镜像的 unicorn 里跑 1 万余条后进入数据区、`PC=0` 结束（`[仿真]` 实测）。
⇒ **离线复现的缺口 = 设备堆镜像**（不是算法缺失）。

### 11.4 需要的动态数据（已向 lead 提出，安全通道 = 引擎入口单点只读）
1. medusa 帧进入时 `stack_top = *(x4+8)` 的窗口 `[stack_top−0x10000, stack_top+0x10000)`（128 KB/帧，按 4KB 页 try/catch）；
2. 同一时刻 x1 指向对象图的前 0x1000B（`0x16f1ce5a8` 附近）；
3. 8 个 provider 的 **sret 全量输出**（现 fm1 只存了前 0x100B，`p2_320` 需要 320B）。

拿到后：`scripts/mssdk_vm_rehost.py` + `--preload` 把设备页按原地址写回，即可让 332 次胶水 import 真实生效，
再比对真机 CT（frame1: `2e6a93aafa6e7b11561a18cea37bbfba…`，sha256 `5aa2d292d06791b92e5c2d667e4a48e33a269c64609f102ce77f2e304623a1ad`）逐字节。

### 11.5 帧↔签名索引（可直接用于验收）
`artifacts/vm_frame_map_fm1.json`：41 帧 × 12 provider；按 **frame.ts 之后最近的 sg** 配对 41/41 成功；
每帧 CT 互不相同（41 unique），frame1 = `kh=1794837032 / var2=01ed / ct_len=608 / ct0=2e6a93aa…`。
工具：`scripts/mssdk_vm_native.py::paired_sg/sg_medusa`、`scripts/mssdk_vm_run.py --frame N`。

### 11.6 复跑
```
python scripts/mssdk_vm_rehost.py --run --prog 0x2A2BF9D0 --max-insns 4000000 --json artifacts/mssdk_vm_rehost_probe.json
python scripts/mssdk_vm_run.py --frame 1 --json artifacts/mssdk_vm_run_f1.json
```

<!-- §12 begin -->
## 12. provider 序列的 VM/nested 分层 + rehost 前缀匹配（task-19 收尾）

### 12.1 判据

设备侧每个 provider 事件都带 `x2`。若 `x2 == base + 该 provider 自身地址`（base=0x280000000），
说明这是 **VM 发起的 import**（引擎把目标地址放进对象，胶水 `blr` 它）；否则 `x2` 是别的地址，
说明是 **native 实现内部的嵌套调用**。

### 12.2 实测结论（fm1 frame 1–4 完全同型）

| # | name | x2 | 层 |
|---|------|----|----|
| 0 | p1_256 | 0x2879782A8 (=base+0x79782A8) | VM |
| 1 | p2_320 | 0x2879DC338 | VM |
| 2 | p3_64 | 0x28797904C | VM |
| 3 | p4_32 | 0x2879A3FE0 | VM |
| 4 | b64dec | **0x2878CBCC0** (≠base+0x78CBC38) | **nested**（p4_32 的 native 实现内部经 0x78CBCC0 → 0x78CBD14 调 b64dec） |
| 5 | p5_256 | 0x287979330 | VM |
| 6 | b64dec | 0x2878CBC38 | VM |
| 7 | b64dec | 0x2878CBC38 | VM |
| 8 | p6_32 | 0x2879E9F70 | VM |
| 9 | b64enc | 0x2878CB4D4 | VM |
| 10 | p2_320 | 0x2879DC338 | VM |
| 11 | b64enc | 0x2878CB4D4 | VM |

⇒ 设备侧 **VM 级** provider 序列 = `p1,p2,p3,p4,p5,b64dec,b64dec,p6,b64enc,p2,b64enc`（11 步），
另有 1 次 nested `b64dec` 属于 p4_32 内部。

### 12.3 rehost 与设备对齐

rehost（`scripts/mssdk_vm_run.py`，真机帧参数 + 按名对齐 stub）实测 provider 序列 =
`p1,p2,p3,p4,p5,b64dec,b64enc`。

- **前缀匹配 6/11**：`p1,p2,p3,p4,p5,b64dec` 与设备 VM 级序列逐位一致（另加 1 次独立的 b64dec
  在设备侧是 nested，见 12.2）；
- 缺失的 5 步：`b64dec, p6_32, b64enc, p2_320, b64enc`；
- 证据：`artifacts/mssdk_vm_rehost_vs_device.json`（由 `scripts/mssdk_vm_compare.py` 生成）。

### 12.4 分叉机理（已定位到字段级，未解决）

1. VM 的 native import = 「栈上对象 + 通用胶水」：VM 在 stack 上构造
   `{fn, sret, arg0, len, ...}`（`obj[0]=fn`、`obj[8]=sret`、`obj[0x10]=arg0`…），
   把对象交给 `0x79EA4xx` 胶水（如 `0x79EA548: bl 0x79EAC6C`，`0x79EAC6C: ldp x9,x8,[x0]; ldr x0,[x0,#0x10]; br x9`）。
2. 胶水随后 `blr fn`，**并把被调函数的返回值/写回字段落回对象**（如
   `0x79EA434: bl 0x79EAC60; str x0,[x19,#0x10]`、`0x79EA48C: … str x0,[x19,#0x18]`）。
3. rehost 在 `0x791D388` 拦 `blr` 直接跳过胶水 → 这些对象字段写回全部丢失，
   VM 后续读到的 `obj[0x10]/[0x18]/[0x20]` 恒为初值 → 分支/长度判断与真机不同 ⇒ 序列分叉。
4. 另一个同级缺口：provider 输出（fm1 `pv.d` 前 0x100B）大多不是字节载荷而是
   **指针/长度结构**（p1 头 `0,0,0x114296da0,0x2b2371f38,8,4`；p6_32 头 `0x2b2371f38,0x21,0x20`；
   b64enc 头 4 指针 + `-7` 哨兵；p4_32 头是 ASCII `0|0|0|…`），ASCII 计数仅 16–47/256，
   直接用 pv.d 回写 sret 只能近似，真实内容在设备堆里（指针指向的页我们拿不到）。

### 12.5 CT 复现判据现状

- 设备真值（frame 1）：`kh=1794837032`、`var2=01ed`、`ct_len=608`、
  `ct0=2e6a93aafa6e7b11561a18cea37bbfba`、
  `ct_sha256=5aa2d292d06791b92e5c2d667e4a48e33a269c64609f102ce77f2e304623a1ad`；
- rehost 运行后 scratch（0x7000000000 起 128KB）内**不含** CT16 / PT 头 / KS20 tail16 任何一段
  （已实测三方查找 idx=None）⇒ 程序在产出 CT 之前即分叉，CT 未生成；
- 当前复现率：**帧级 0/41**、**(PT,CT) 对 0/3**，硬验收未达成。

### 12.6 解锁所需的精确动态数据（交 lead，只读单点即可）

1. **胶水对象字段快照**：hook `0x79EA548/0x79EA690/0x79EA718/0x79EA79C`（4 个胶水入口，仅这 4 个，
   不在自解码区）onEnter 记 `x0` 处 `obj[0..0x28]` 8 个 qword、onLeave 记同一对象 `obj[0..0x28]`；
   这是补回 12.4-3 的唯一直接手段。
2. **provider sret 指针闭包**：对 p1/p2/p3/p4/p5/p6/b64dec/b64enc 各采 1 次：
   记 `x8` 处 0x100B，并对该 0x100B 里**每个可读的 8 字节指针值**（≤16 个）再采其指向处 0x200B
   （一层即可，越界用 try/catch 跳过）——用于把 pv.d 的指针结构展开成真实字节。
3. **（可选）VM 栈窗**：medusa 引擎入口 `[stack_top-0x8000, stack_top+0x8000)` 页级 dump
   （stack_top = *(x4+8)），一帧即可。
4. 上述 1+2 采 2–3 帧即可（不同帧验证桩内容差异）；采完 rehost 端只需把对象字段写回逻辑
   与 pv.d 解析器补上，不改变已跑通的引擎/handler 路径。

<!-- §12 end -->

<!-- s13 begin -->

## 13. glue 级与 glue 写回实验（task-19 第三轮，`[仿真]`）

### 13.1 真胶水执行（`scripts/mssdk_vm_glue.py`）

让 VM 的 `blr x8`（0x791D388）真正进入 native 胶水 stub（0x79EA4xx），只在
**被调函数入口**拦截：填 sret 后 `x0=0`、`PC=LR`，使胶水继续执行
`str x0,[x19,#0x10]` 之类写回。

结果：`rc=ok, insns=15572`，仅 3 次 callee 进入（全部 `0x79FB154`），
随后在 `0x79EA44C` 处按 `x3=obj[0]=0` 跳 0 结束。
⇒ **真胶水路径在第一个"空对象"上就断**：VM 对象图的 `obj[0]` 依赖设备堆里
已被填好的函数指针，离线为空。该路线不可用（不是参数问题）。

### 13.2 跳过模型 + 写回模拟（`scripts/mssdk_vm_wb.py`）

保留跳过模型，但按胶水 stub 的返回值写回位置补写对象字段（由 stub 反汇编得出）：

| glue | 写回 | 宽度 |
|---|---|---|
| 0x79EA404 | obj[0x20] | 4 |
| 0x79EA434 | obj[0x10] | 8 |
| 0x79EA45C | obj[0x10] | 4 |
| 0x79EA474 | obj[0x10] | 8 |
| 0x79EA48C | obj[0x18] | 8 |
| 0x79EA4A8 | obj[0x18] | 8 |
| 0x79EA4C0 | obj[0x20] | 8 |
| 0x79EA500 | obj[0x18] | 1 |
| 0x79EA518 | obj[0x18] | 8 |
| 0x79EA530 | obj[0x8]  | 4 |

返回值模型：provider → 0；helper → `obj[8]`（构造/访问器族通常回传传入缓冲）。

结果（frame 1）：

* `imports 347 → 481`，`writebacks 337`，`stubbed 7`；
* provider 序列仍是 7 步 `p1_256,p2_320,p3_64,p4_32,p5_256,b64dec,b64enc`，
  设备 VM 级 11 步（缺 `b64dec,p6_32,b64enc,p2_320,b64enc`）；
* 尾部仍是 16 次 `0x79EA434(fn=0x79FB4EC)` 串行循环（vmpc
  0x2A2CD148..0x2A2CD324，步长 0x20）；
* scratch 128KB 内 CT16/PT 头/KS20 tail 三方查找仍 **idx=None**。

⇒ 写回能改变执行流（import 数 347→481，说明 VM 确实读到新字段），
但 **helper 的返回值语义未知**（真机这些 C++ helper 返回设备堆指针），
分叉点仍落在"第 6 步 b64dec 之后应走 b64dec+p6，实际直接跳到 b64enc"。
这不是算法缺失，而是对象图/返回值缺数据。

返回值模型扫描（7 个 helper 模型 × 3 个 provider 模型，frame 1）：

| helper 模型 | imports | provider 序列 |
|---|---|---|
| `obj[8]` | 481 | p1..p5,b64dec,b64enc（7） |
| `obj[8]` / 256 / 512 / 4096 / 65536 | 457 | p1..p5,b64dec（6） |
| `0` | 347 | p1..p5,b64dec,b64enc（7） |
| `1` | 459 | p1..p5,b64dec,b64enc（7） |

⇒ 返回值只改变 import 数量与尾部形态，**没有任何模型能补出设备侧缺失的
`b64dec,p6_32,b64enc,p2_320,b64enc` 五步**，也没有找到 CT。
所以真正的缺口不是"猜数字"，而是**设备堆对象图本身**（helper 构造出来的
C++ 对象带 vtable/指针，离线无法凭空生成）。

帧序列口径说明：fm1 的 frames[1]（f=1）、frames[1]（f=2）、frames[19]（f=20）
都是 12 步规范序；部分帧（如 f=10）在规范序之后接着大段 p3_64/p5_256/b64enc
突发（46 步），那是同一时间窗内其它 VM 任务被一并捕获，不能当作 medusa 序列
的一部分；比对一律用 12 步规范帧。

### 13.5 程序收尾证据

rehost 最后 16 次 `0x79EA434(fn=0x79FB4EC)` 是 **C++ 析构器循环**
（`0x79FB4A8: str vtable 0x32371F38, [x0]; ldr x0,[x0,#0x10]; bl 0x7C08234`），
即程序已走到收尾（`rc=ok` 正常返回引擎），但 **PT 报告本身没有构造出来**
（scratch 内 KS20 tail16 / PT 头均未出现）⇒ 分叉发生在构造报告之前，
不是"最后一步差一点"。

### 13.3 精确阻断清单（交 lead 只读单点采集，优先级从高到低）

1. **胶水入口前后对象快照**（最高价值，一次即可）：hook
   `0x79EA434 / 0x79EA48C / 0x79EA4FC / 0x79EA4C0 / 0x79EA45C / 0x79EA518`
   六个入口，medusa 帧内各取 **前 6 次**，每次记录
   `before = hexdump(x0, 0x30)`、`after(onLeave) = hexdump(x0, 0x30)`、
   `x0_return(onLeave)`、`x8`。这直接给出 **helper 返回值 + 写回值**，
   可让我在 `mssdk_vm_wb.py` 里用真值替代 `obj[8]`/0 猜测。
2. **provider sret 指针闭包**：8 个 provider 的 `x8` 处 0x100B（已有 fm1 d）
   + 其中出现的每个堆指针目标 0x200B（一层即可）。
3. **VM 栈窗**（可选）：引擎入口 `x4+8 = stack_top` 的
   `[stack_top-0x8000, stack_top+0x8000)` 按 4KB 页 dump。

### 13.4 现状与复现率

| 项 | 数值 |
|---|---|
| medusa 主程序 | 静态 `0x2A2BF9D0`，18544 words |
| 引擎原样仿真 | `rc=ok`，481 imports（含写回模型） |
| provider 序列 | rehost 7 步 / 设备 VM 级 11 步（前缀 6/11） |
| 确定性 VM PC | p1 0x2A2C2CFC / p2 0x2A2C3E70 / p3 0x2A2C760C / p4 0x2A2C7B7C / p5 0x2A2C7FA4 / b64dec 0x2A2C8C5C / b64enc 0x2A2CCFD8 |
| 帧级 CT 复现 | **0/41** |
| (PT,CT) 对复现 | **0/3** |
| 阻断性质 | 数据缺口（helper 返回值 / 设备堆对象图），非算法缺口 |

结论：反虚拟化本身已完成（ISA、handler 语义、程序反汇编、引擎原样执行、
import 序列枚举、8 步回调 ABI），CT 生成程序在 b64enc 后需要设备堆里的
helper 返回值才能继续；按 13.3 第 1 项采集一次即可再收敛。

<!-- s13 end -->

## 14. dev-address rehost（用设备栈镜像跑 VM，2026-11-16 深夜）

### 14.1 方法
`scripts/mssdk_vm_dev.py`：`DevRunner(Rehost)`。把 lead 单点采集的 **medusa 帧栈页**（stack_top−0x10000..stack_top，16×4KB=64KB）按**原始设备地址**写进 unicorn（覆盖静态文件镜像），x1 对象前 0x100 / 描述符前 0x20 / `obj`（x1[0] 目标页）按采集值写入；SP=stack_top−0x2000，x0=prog，x2/x3=unslide(帧 x2/x3)，x4=帧描述符。VM→native 的 `blr` 在 `0x791D388` 拦截，按 `{fn,sret,arg0,…}` 对象模型做 provider 桩 + 胶水写回，然后跳 `0x791D38C`。

### 14.2 数据来源（lead 只读单点采）
- `capture/vm_sd13_…jsonl`：帧 1/2 栈下 64KB（`pages` 事件 16×4KB）。
- `capture/vm_sd14b_…jsonl`：同一路径的补采版，含 `frame`（x1/x2/x3/x4/stackTop/x1h/x4h）、`obj`（x1 前 0x100，16×0x100 块）、`pages`（4 页事件：stackTop 页、stackTop+4K 页及各一份重复；每页 16×0x100 块，miss=0）。x1[0]=0x16cafcdc8 落在 stackTop 页 +0xDC8，已完整覆盖。
- 一次性配置值恒稳定：x1 每启动变、帧内稳定；x2=0x2B2370E40、x3=0x2B23711D0 跨启动恒定（unslide 后 0x32370E40 / 0x323711D0）。

### 14.3 结果（同一帧 1）
| 配置 | rc | imports | provider_seq |
|---|---|---|---|
| sd13 栈镜像，跳过全部 import（skipall） | ok | 400 | [] |
| sd13 + 写回模型（wb） | ok | 406 | [] |
| sd13 + provider 桩 + 写 sret（fm1 pv.d 0x100B） | **fault pc=0xFFFFFFFFFFFFB174** | 48–49 | ['p1_256'] |
| sd13 + 桩但不写 sret | ok | 404 | ['p1_256','p2_320'] |
| sd13 + 桩、sret 重定向到 scratch + patch obj[8] | ok | 404 | ['p1_256','p2_320'] |
| sd14b（捕获对象图） + 桩 + 写回 | ok | **15** | []（VM 提前正常退出） |
| sd14b 栈页 + 旧会话 x1 对象（d1） | ok | **481** | ['p1_256','p2_320','p3_64','p4_32','p5_256','b64dec','b64enc'] |

### 14.4 fault 根因（已定位，两处 harness 语义缺失）
1. **native 返回路径寄存器未恢复**：真实链路 `0x791D370: stp x7,x5,[sp,#8]; str x3,[sp]; blr x8` → 返回点 `0x791D38C: ldp x3,x7,[sp]`。直接跳 `0x791D38C` 会让 x7=0，而 dispatch 尾 `(x7|0x01010104)^x30`（x30=0xFF5F9EBBF5EAA124）在 x7=0 时算出 `0xff5f9ebc2832c068` 越界 → `handler = table[op]−0x4E8C` 得到 `0xFFFFFFFFFFFFB174` → fault。补 `[sp]=x3,[sp+8]=x7,[sp+0x10]=x5` 后 fault 消失。
2. **sret 落在 VM 活栈内**：p1_256 现场 `obj=0x16c3f2878, sret=obj[8]=0x16c3f20d0`，而栈窗 `[0x16C3E42B0,0x16C3F42B0)` 含该地址；把 0x100B provider 输出写进去会覆盖 VM 栈/寄存器堆（实测第 4 次 native 调用 `[sp+8]` 被写坏为 0）。**写 sret 只能在 scratch 重定向或干脆不写**。

### 14.5 当前阻塞（字段级）
- 设备侧 **VM 级** 12 步序 = `p1,p2,p3,p4,p5,b64dec,b64dec,p6,b64enc,p2,b64enc`（第 5 个事件 `b64dec x2=0x2878CBCC0` 是 p4_32 内部嵌套调用，非 VM import）。
- rehost 最好成绩仍是 **前缀 6/11**（`p1,p2,p3,p4,p5,b64dec`… 到 `b64enc` 为止 7 个），后面缺 `b64dec,p6,b64enc,p2,b64enc`。
- 分叉机制 = **胶水副作用丢失**：VM 的 native import 是「栈上对象 `{fn,sret,arg0,len,…}` + 通用胶水 `0x79EA4xx`」，胶水 `blr fn` 后把返回值写回 `obj[0x10]/[0x18]/[0x20]`；只要跳过胶水，这些写入必须靠模型补，而模型返回值（0 / obj[8] / 常数）都无法让 VM 走到第 8 步 ⇒ 缺的是**真实设备堆里的对象内容**，不是 provider 返回值（三组返回值模型结果完全相同）。
- **CT 未生成**：帧 1 结束后全内存（scratch + 栈页）搜不到 `2e6a93aa…`（CT16）/`0a102d4b…`（PT 头）/KS20 tail16。复现率：帧级 **0/41**、(PT,CT) 对 **0/3**。

### 14.6 需要的动态数据（按价值排序，引擎入口单点只读即可采）
1. **provider sret 指针闭包**：8 个 provider 的 sret 缓冲（x8）不只是 0x100B 数据，内部还嵌指针；需按 ABI 跟随一层：sret+0x18 / sret+0x20 等字段指向的块各 0x200B。
2. **x1[0] 目标对象图**：x1[0]=0x16cafcdc8 起 0x100B（已采到）+ 其 `+0x08/0x10/0x18/0x20/0x28` 指针目标各 0x100B（尤其 +0x08=0x115b7b8e0 不在栈窗内）。
3. **胶水对象 enter/leave 全字段**（gd2 已有 20 组 g434/g4c0；建议扩到 0x79EA48C/0x79EA4FC/0x79EA45C/0x79EA518 四个入口，各 8 组，obj[0..0x30] enter+leave 双份）。
4. 可选：`x1` 对象更深字段（0x80..0x200）。

### 14.7 复跑
```powershell
cd projects/douyin_41_0_0
..\..\.venv\Scripts\python.exe scripts\mssdk_vm_dev.py --frame 1 --max-insns 4000000 --json artifacts/mssdk_vm_dev_f1.json
```

### 14.8 栈页二分实验（决定性）
在同一 sd14b 帧 1 上逐页开关 preload，观察 provider 序列：

| 预加载内容 | rc | imports | provider_seq |
|---|---|---|---|
| sd14b 全部页（0x16cafc000 + 0x16cafd000） | ok | 15 | [] |
| **只 0x16cafc000（= stackTop 页，含 x1[0] 目标 0x16cafcdc8）** | ok | 15 | [] |
| 只 0x16cafd000（stackTop+4K） | ok | 457 | p1,p2,p3,p4,p5,b64dec |
| 不预加载任何页 | ok | 457 | 同上 |
| 全部页 + 把 x1[0] 目标块 0x100B 清零 | ok | 457 | 同上 |
| 全部页 + 把 regfile 区 [top−0x118, top−0x18) 清零 | ok | 15 | [] |

⇒ **决定控制流的是 x1[0] 目标对象（0x16cafcdc8）的真实内容**：写入真机数据后 VM 在 15 次 helper import 后正常退出（未进入 provider 分支）；清零后 VM 走另一条更长路径（457 imports，6 个 provider）但也不是设备路径。

### 14.9 结论与下一缺口
1. 设备路径 = **x1[0] 目标对象的真实内容 且 stack_top 下方 64KB 栈窗内容 二者同时存在**；sd13 只采到下方栈窗（缺 x1[0] 目标页），sd14b 只采到 stackTop 页及其上页（缺下方栈窗），**两次采集分属不同会话，地址不同（0x16C3F… vs 0x16CAF…）不可拼接**。
2. 因此下一步只需一次「同帧同会话」的合并采集（见 §14.6 更新清单）。
3. CT 仍未生成：帧级 0/41、(PT,CT) 0/3。

### 14.10 让真胶水执行（不跳过 blr）的对照
`DevRunner` + sd14b 全页 + 只 stub 8 个 provider 入口（`UC_HOOK_CODE`，写 sret 后 `x0=0; PC=LR`），让 VM 的 `blr x8` 真正进胶水 `0x79EA434`：结果 `rc=ok`、glue 只进 1 次、provider 0 次、最终 `PC=0x0`（胶水内 `blr fn`（fn=0x79FB154 等 C++ 构造器）飞进未初始化堆/零页后跳 0）。⇒ 离线让真胶水跑不可行，与 task-19 主报告 §13.1 结论一致。

### 14.11 缺口收窄为「一次同帧合并采集」
二分实验 + 两次采集的覆盖关系表明，缺的既不是 provider 返回值、也不是算法：

| 采集 | 覆盖 | 缺 |
|---|---|---|
| sd13 | `[top-0x10000, top)` 16 页（= VM 栈本体的低半部） | x1[0] 目标页（位于 stackTop 同页 +0xDC8） |
| sd14b | `0x16cafc000`（含 stackTop 与 x1[0] 目标）、`0x16cafd000` | `[top-0x10000, 0x16cafc000)` 的 15 页（VM 栈低半部） |

两者分属不同进程/会话（`0x16C3F…` vs `0x16CAF…`），地址不可拼接。**一次同时覆盖 `[stack_top-0x10000, stack_top+0x2000)`（18 页 = 72KB）的同帧采集**即可补齐本层缺口。

### 14.12 复现率（截至本节）
帧级 **0/41**、(PT,CT) 对 **0/3**；设备 frame1 真值 CT = `2e6a93aafa6e7b11561a18cea37bbfba`（608B，sha256 `5aa2d292…`），rehost 全内存搜索未命中。

<!-- s15 begin -->
## 15. sd15f 同帧 18 页（72KB）合并栈镜像实验结果（task-19 续验）

### 15.1 数据
- `capture/vm_sd15f_20261116_225238.jsonl`（lead 一次 run 采到）：`frame` f=1 x1=0x16f0aa5a8 x4=0x16f0aa5b0 stackTop=0x16f0ac2b0；`page` ×18（从 top 页向下整页 4096B：0x16f0ac000, 0x16f0ab000, …, 0x16f09b000）；`tgt` x1[0]=0x16f0acdc8 前 0x100B；`tgt_fields` tgt+0x08/+0x10/+0x18/+0x20/+0x28 各 0x100B。
- 解析器扩展：`scripts/mssdk_vm_dev.py` 新增 `vm_sd15f_*` 优先级、`page`/`tgt`/`tgt_fields` 事件（整页 chunk 与字段 chunk 合并按 addr 去重）。

### 15.2 结果（`[仿真]`）
- `rc=ok`（引擎正常 `ret` 返回，非 fault、非预算耗尽），共 **473 次 native import**，VM 级 provider 序列 = `p1_256,p2_320,p3_64,p4_32,p5_256,b64dec`。
- 与设备 VM 级 11 步序列（`p1,p2,p3,p4,p5,b64dec,b64dec,p6,b64enc,p2,b64enc`）**前缀匹配 6/11**；本帧设备 CT 真值 ct0=`2e6a93aafa6e7b11561a18cea37bbfba`（sha256 `5aa2d292…`）未复现。
- provider 站点 vmpc（确定性）：p1 0x2A2C2CFC、p2 0x2A2C3E70、p3 0x2A2C760C、p4 0x2A2C7B7C、p5 0x2A2C7FA4、b64dec 0x2A2C8C5C。
- 与 sd14b（缺 15 页）对照：sd14b 得到 443 imports / 6 步；sd15f 得到 473 / 6 步 ⇒ **补齐栈页后步数不变**，说明缺页不是 6→11 的原因。

### 15.3 6 步后的行为
- 第 6 步（b64dec @ 0x2A2C8C5C）之后，VM 继续发出约 62 次 helper import（`0x79EA4C0`(memcpy) / `0x79EA434`(ctor) / `0x79EA770` / `0x79EA518` / `0x79EA4A8` 等，vmpc 0x2A2CB93C..0x2A2CBBC0），随后在 vmpc 0x2A2CBBC4 之后走程序结尾并正常返回。
- 对照实验（provider 返回值模型 ×4：0 / 1 / sret 指针 / obj 指针；以及 obj[0x18] 长度写回 ×3）**全部不影响 6 步结果** ⇒ 分叉不是由 provider 的 x0 返回值触发，而是 **provider 输出缓冲的内容（pv.d 只是设备指针结构，非真实载荷）** 决定后续分支。

### 15.4 结论（字段级）
- 栈镜像已补齐（18 页 72KB 同帧），**剩余缺口 = provider 输出的实际内容**：fm1 `pv.d`（sret 前 0x100B）里主要是设备堆指针（ASCII 计数 16–47/256），真实载荷在被指向的堆块中，而我们的桩把这些指针原样写入 VM 内存、其目标页为 0 ⇒ VM 读到的长度/标记为 0，判定「无更多数据」而走向收尾。
- 需要的精确动态数据：**8 个 provider 每次调用 onLeave 时的 ① x0..x3 ② sret 缓冲 0x200B 全量 ③ x0 指向块首 0x40 + 其中指针字段 1 层 follow（各 0x80B）**，每帧 3 帧即可；另可选：b64dec 的输入对象（obj[0x10]）指向的字符串（≤0x400B）。
- 当前复现率：帧级 0/41、(PT,CT) 对 0/3，硬验收未达成。
<!-- s15 end -->

<!-- s155 begin -->
## §15.5 sd15f 复核：CT/PT 未在仿真内存出现 + 堆指针闭包统计（2026-11-16 23:0x）

用 `scripts/mssdk_vm_dev.py`（`DevRunner(sd=load_sd()[1], fmap_frame=load_frame_map()[1])`）重跑 sd15f 帧1，确认：

1. 结果一致：`rc=ok`、468–473 次 native import、provider 序列 `p1_256,p2_320,p3_64,p4_32,p5_256,b64dec`（6 步）、最后 4 次 import 是 `0x79EA434(fn=0x79FB154)` / `0x79EA770(fn=0x79FC1C8)` / `0x79EA518(fn=0x79FB6B0)` / `0x79EA4A8(fn=0x79FB22C)`，final PC = 0x79203A4（引擎正常返回路径）。
2. **内存扫描（全 unicorn mem_regions）**：设备 frame1 CT16 `2e6a93aafa6e7b11561a18cea37bbfba`、PT 头 `0a102d4b4fca49750d433fb5ae2c226d`、以及由 kh=1794837032 推出的 hdr20 `2d0afb6a0541b4a0617ff62917bf55460a67373c` **三者均 0 命中** ⇒ 该次仿真没有走到「构造信封/CT」阶段，程序在 6 步 provider 后走的是收尾分支。
3. **堆指针闭包统计**（对 sd15f 已采的 `pages+obj` 共 24 blob 扫描所有 8B 对齐 qword）：落在用户堆区间 `[0x100000000,0x280000000)` 的指针 **562 个，分布在 193 个不同 4KB 页**；其中 573/1139 次引用落在已采窗口内。页引用 top：`0x16f0a9000`(96)、`0x16f0ac000`(89)、`0x16f0ab000`(78)、`0x100000000`(70)、`0x16f0aa000`(64)、`0x1035be000`(55)、`0x16f0a8000`(49)、`0x1035b6000`(32)、`0x16f0ad000`(31)、`0x103772000`(27)…
   ⇒ 仅靠「再补几页栈」不可能补全对象图（需要 193 页堆）；正确路线是采 **provider 输出真实载荷**（sret 0x400B + 其内部指针一层跟随），因为分叉发生在 provider 数据被 VM 消费之后。
4. **仿真中实际触达的堆页（lazy map 统计）**：整个 run 只新增 9 个堆页写入（`0x100000000`、`0x11394e000`、`0x113954000`、`0x113c68000`、`0x113c94000`、`0x113c96000`、`0x113c9b000`、`0x113cb6000`、`0x16f0ad000`），且 **0 次未映射堆读** ⇒ VM 在当前数据下没有解引用 provider 缓冲里的指针（这些指针在仿真里指向零页，被当作长度 0 → 判定无数据 → 收尾）。这从另一侧印证「缺 provider 真实载荷」。
5. 复跑命令：
   ```powershell
   .venv\Scripts\python.exe scripts\mssdk_vm_dev.py --frame 1 --max-insns 30000000
   ```
<!-- s155 end -->

<!-- s16 begin -->
## 16. provider 真实载荷回放（sd15f 栈镜像 + vmpyl 载荷）

### 16.1 方法
`mssdk_vm_dev.py` 新增 `load_payloads()` 与 `--payloads`：把 `capture/vmpyl_*.jsonl` 的 `pv2` 事件
（`{name,f,x0,x1,x2,x3,x8,d:0x400B sret 内容, ptr:[{off,p,d}]}`）按 `(frame,name)` 索引；
provider 桩被命中时写真实 sret 缓冲、并把 `ptr` 里设备堆地址内容按原地址 `mem_map+mem_write` 回放。

### 16.2 结果
| 指标 | 值 |
|---|---|
| rc | ok |
| native import | 532 |
| writebacks | 372 |
| stubbed provider | 7 |
| payload hits | 7 |
| provider 序列 | p1_256,p2_320,p3_64,p4_32,p5_256,b64dec,b64enc |
| 设备同帧 VM 级序列 | p1_256,p2_320,p3_64,b64dec,b64dec,p4_32,p5_256,b64dec,b64dec,p6_32,b64enc,p2_320 |
| 前缀一致 | 3（p1..p3），p3 之后分叉 |
| CT 出现 | 否（CT16/PT 头/hdr20/KS20tail 全 0 命中） |

### 16.3 分叉点与根因
- 设备在 p3_64 之后先发两次 b64dec 再发 p4_32；rehost 直接进 p4_32。
- 桩到 provider 的输入对象 `obj[0xc]`（长度）实测恒为 1，说明 VM 为 provider 构造的输入
  依赖设备堆内容，而那份内容不在我们 preload 的页里。
- 更关键：**栈镜像（sd15f 会话）与 provider 载荷（vmpyl 会话）来自不同 run**，两套设备堆
  对象图不一致，VM 依据输入数据走不同分支是必然结果，而非算法缺失。

### 16.4 结论与所需数据
- 已证明：真机引擎 + 真 handler + 真字节码 + 真栈镜像 + 真 provider 输出 可离线执行到底（rc ok），
  VM 级 provider 前缀 3/12（对同 request 口径）。
- 缺口 = **一次 run、同一帧**同时采：18 页栈镜像 + 该帧 14 条 provider 载荷（sret 0x400B +
  0x100B 指针 follow）+ 该帧签名 X-Medusa 头。拿到后判据 = provider 序列 12/12 且 CT 逐字节相等。
- 复现率维持：帧级 0/41、(PT,CT) 对 0/3。

### 16.5 追加负结果（本块实测）
- provider 返回模式 4 种（`x0` = 0 / sret / obj / sret+0x10）→ 7 步不变。
- 把设备 `x0` 对象前 `0x60B`（`obj0`）回写到模拟器 wrapper 对象 → 7 步不变。
- 由此确认分叉不是返回值/对象字段能修的，而是「栈镜像 + 载荷」必须同源。
<!-- s16 end -->

<!-- s17 begin -->
## 17. 同 run 同帧样本（vmb2/vmb3）与入口态栈实验

### 17.1 数据
| 样本 | capture | stack | payloads | top | kh | 栈是否入口态 |
|---|---|---|---|---|---|---|
| vmb2 | capture/vmb_vmb2_20261116_231537.jsonl | artifacts/vmb_frame1_stack.json | artifacts/vmb_frame1_payloads.jsonl | 0x170d302b0 | 1794842151 | 否（+1.56s 抓） |
| vmb3 | capture/vmb_vmb3_20261116_232305.jsonl | artifacts/vmb3_frame1_stack.json | artifacts/vmb3_frame1_payloads.jsonl | 0x16f2ec2b0 | 1794842598 | 否（+4.4s 抓） |

判据（`[实测]`）：引擎 prologue 置 `x28 = stack_top-0x120`（VM PC 槽）、`x24 = stack_top-0x118`（regfile）。读 `*(top-0x120)`：
入口态 = `0x1`（`capture/vm_sd15f_*`，hook 在 onEnter 同步抓）；中途态 = `0x2aa2c267c`（= base+0x2A2C267C，vmb2/vmb3，hook 用 setTimeout 异步抓）。
⇒ vmb2/vmb3 的栈镜像都是**帧执行中途**的，不是入口态。

### 17.2 回放结果（`[仿真]`）
| 配置 | rc | imports | provider 序列 |
|---|---|---|---|
| vmb2 19 页 + vmb2 载荷 | ok | 24 | `[]` |
| vmb3 19 页 + vmb3 载荷 | ok | 379 | p1,p2,p3,p4,p5,b64dec（6） |
| vmb3 零页 / scratch 栈 | ok | 373 | 同上（6） |
| vmb3 零 x1 对象 / x1[0] 目标 / [top-0x200,top) | ok | 375–385 | 同上（6） |
| **sd15f 入口态栈 + vmb3 载荷** | ok | 532 | **p1,p2,p3,p4,p5,b64dec,b64enc（7）** |
| sd15f 入口态栈 + 仅 VM 级载荷（过滤 nested b64dec） | ok | 464 | 6（缺 b64enc） |
| sd15f 栈重定位到 vmb3 地址空间（DELTA=0x240000，指针同步修正）+ vmb3 载荷 | ok | 379 | 6 |

结论：栈镜像的「入口态 vs 中途态」与地址空间都影响轨迹，但不是补齐步数的充分条件；**最佳前缀仍为 6/11（设备 VM 级）**。

### 17.3 分叉点与缺口（`[实测]`）
- 设备 VM 级序列（`x2 == base+自身地址` 判 VM 级）：`p1_256,p2_320,p3_64,p4_32,p5_256,b64dec,b64dec,p6_32,b64enc,p2_320,b64enc`（11 步）；另有 1 步 nested `b64dec`（x2=0x2878CBCC0，在 p4_32 的 native 实现内部）。
- rehost 最佳：前 6 步逐一对上，**第 7 步分歧**：设备是第二个 b64dec，rehost 直接跳到 b64enc。
- 内存全扫 0 命中（CT16 `2e6a93aa…`、PT 头 `0a102d4b…`、KS20 tail 等）⇒ 程序在构造报告/CT 前进入 C++ 析构收尾（16× `0x79EA434 fn=0x79FB4EC`，vtable 0x32371F38）。
- 候选缺失输入：① provider 调用对象的 `obj[0xc]`(len)/`obj[0x10]`(输入指针) 在调用时刻的真值；② sret 内指针的深一层目标（std::string/vector 的 data/cap/len）；③ 同 run 的**入口态**栈（vmb2/vmb3 都是中途态）。

### 17.4 下一步（唯一剩余数据）
`scripts/mssdk_vm_v4.js`（已落盘、`node --check` 通过）：同步 onEnter 抓入口态 19 页 + 8 provider onLeave 载荷（sret 0x400B + ptr follow + obj0 0x60）+ 同帧签名头。跑法：
```
python scripts/shot.py scripts/mssdk_vm_v4.js 90 --tap --tag=v4 --out=v4
```
验收判据：provider 序列 12/12（11 VM 级 + 1 nested）且 CT 逐字节 == 该帧 X-Medusa 解码值。

### 17.5 复现率
帧级 **0/41**；(PT,CT) 对 **0/3**；最佳 provider 前缀 **6/11（VM 级）**。
<!-- s17 end -->

<!-- s18 begin -->
## 18. v4 入口态同步栈 + 干净 12 载荷（最新实验，2026-11-16 23:40）

### 18.1 样本
| 标签 | capture | 栈 | 载荷 | top | kh | pv2 条数 |
|---|---|---|---|---|---|---|
| v4b | capture/v4_v4b_20261116_233316.jsonl | artifacts/v4_frame1_stack.json（入口态，onEnter 同步，19 页） | artifacts/v4_frame1_payloads.jsonl | 0x16eca42b0 | 1794843210 | 32（含 nested） |
| v4c | capture/v4_v4c_20261116_234047.jsonl | artifacts/v4c_frame1_stack.json（入口态） | artifacts/v4c_frame1_payloads.jsonl（**干净 12 条**） | 0x1709a82b0 | 1794843660 | 12 |

入口态核对：`*(top-0x120)`（VM PC 槽）v4b=`0x0`、v4c 同步写入，均为入口态（对照 vmb2/vmb3 的中途态 `base+0x2A2C267C`）。

### 18.2 结果（`[仿真]`，`scripts/mssdk_vm_dev.py`）
| 配置 | rc | imports | writebacks | stubbed | provider_seq |
|---|---|---|---|---|---|
| v4b 入口栈 + v4b 载荷 | ok | 379 | — | 6 | `p1_256,p2_320,p3_64,p4_32,p5_256,b64dec` |
| v4c 入口栈 + v4c 载荷（12 条纯净） | ok | 379 | 271 | 6 | 同上（**6 步**） |
| v4c ret_mode ∈ {zero,sret,obj,sret10} | ok | 379 | 271 | 6 | 四组完全相同 |
| v4c 载荷记录 skip 0/1/2/3 | fault/ok/ok/ok | —/408/459/459 | — | 6/6/6 | 仍 6 步 |

设备 v4c VM 级序列：`p1,p2,p3,p4,p5,b64dec,b64dec,p6,b64enc,p2,b64enc`（11 步）⇒ **前缀 6/11，第 7 步分歧**（设备连跑两次 b64dec，rehost 只跑一次即进 C++ 析构收尾）。CT16/PT 头在内存全扫 0 命中。

### 18.3 新证据：分歧源于嵌套调用路径（`[实测]`）
逐次比对「rehost 内 VM 构造的 `obj[8]`」与「设备 provider sret `x8`」：
- p1_256 / p2_320 / p3_64 / p4_32 / p5_256：**逐个精确相等**（如 p1 双方均 `0x1709a7970`）。
- b64dec：rehost `obj[8]=0x1709a7998`，设备第 1 次 b64dec 的 `x8=0x1709a6010`，而 rehost 值 = 设备**第 2 次** b64dec 的缓冲。
⇒ 设备第 1 次 VM 级 b64dec 不是由 VM 直接 blr 产生的（很可能在某个 provider native 实现内部完成），平铺 stub 跳过它导致 VM 状态错位一次 b64dec，后续分支偏航。这解释了为何「栈镜像、载荷数据、返回值模型、步数上限」都不改变结果。
另：把载荷直接写到设备 sret `x8` 会 fault `0x796419d`（写覆盖活栈），说明 capture 的 x8 与 rehost 当次栈状态逐帧一致但时序不同。

### 18.4 下一步（待 lead 补一类字段）
hook 原生侧 `0x78CBD14`（b64dec wrapper，设备第一次 b64dec 的入口）与 `0x7976080` 附近 `bl 0x78CBC38`，记录每次 b64dec/b64enc 的**调用者两层 LR**；确认第 1 次 b64dec 由谁发起后，按同语义在 rehost 里补该调用即可继续对齐 7/8/9…。
<!-- s18 end -->

<!-- s19 begin -->
## 19. b64dec/b64enc 调用者链（2026-11-16 23:50）

### 19.1 采集
`capture/b64_b64bt_20261116_234651.jsonl`（321 条 bt，35 帧，`{"t":"line","v":"BT {...}"}`，字段 `{tag,f,fn,ra,raR,lr,lrR,x0..x3,x8,x0h}`，base=`0x280000000`）。每帧调用**完全同型**：
```
nested_dec   ra=0x2879EA744   x0=0x…bcb0  x8=0x2878CBCC0
dec_wrapper  ra=0x11B370410   x0=0x…bcb0  x8=0x…a450
dec          ra=0x11B370144   x0=0x…bcb0  x8=0x…a450
dec          ra=0x2879DCA18   x0=0x…e540  x8=0x…a010
dec          ra=0x2879EA7A4   x0=0x…57f0  x8=0x…b998
enc          ra=0x2879EA7A4   x0=0x…af88  x8=0x…af58
enc          ra=0x2879EA9D0   x0=0x…bf88  x8=0x…bf30
```

### 19.2 关键结构（`[实测-静态]`）
- **`0x78CBD14` 不是独立函数，是 `0x78CBCC0` 的内部调用点**：`0x78CBCC0` 为 base64url→base64 就地修正器 ——
  `sub sp,#0x30; mov x8,#0; mov w9,#0x2b('+'); mov w10,#0x2f('/'); ldrsw x11,[x0,#0xc](len); loop{ ldr x11,[x0,#0x10](ptr); ldrsb w12,[x11,x8]; and w13,w12,#0xff; cmp w12,#0x5f('_')→csel w13,w13,w10; cmp w12,#0x2d('-')→csel w12,w9,w13; strb w12,[x11,x8]; x8++ }`；
  `0x78CBD10: mov x8,sp; 0x78CBD14: bl 0x78CBC38`（← bt 里 “dec_wrapper” 事件的返回点 0x78CBD14 就是这条 bl 的下一条指令）；
  末尾 `ldr x8,[sp]; cmp x8,#0; cset w19,ne; …; ret` ⇒ **返回 bool（是否为合法 base64），不返回缓冲**。
- **`0x78CBC38`（dec）完整语义**：`x21=x0(输入对象：[0xc]=len int32、[0x10]=ptr)`；`x19=x8`；`x22=len; x0=len; bl 0x7C67684`（malloc）→ `x20=buf`；`x3=[x21+0x10]; x2=&outlen; x1=len; x4=len; bl 0x7A05184`（**base64 解码核心**，核心内跳过 0x20 空白、按 4 字节组解码，表基址 `0x2A2DD79`）；成功且 outlen≠0 时 `bl 0x78D0620`(构造 std::string/容器) + `bl 0x79FB1C0`(assign(buf,outlen))；返回该容器指针于 **x0**；随后 free(buf)。⇒ **dec 的返回值是 x0 容器指针，sret 缓冲（x8）只是 dec 自己 malloc 后的临时/输出区**。
- `0x11B370410` / `0x11B370144` 是 PAC 签名返回地址（`raR` 为负），按模块基址剥离后不落在本模块可解析范围内（本模块 0x0–0x3DC32D10，0x1B370410 处的代码是普通 native `mov x0,x19; …; bl 0x1F261684`，与 b64dec 无直接关系）⇒ **这两个调用者是 native 层（很可能在另一映射/服务模块）**，不能简单按模块偏移反汇编定位。
- 因此每帧第一次 b64dec 的真实链路 = **native 调用者 → 0x78CBCC0（url-safe 修正）→ 内部 dec(0x78CBC38)**；`nested_dec`(ra=0x79EA744) 对应 VM thunk 0x79EA738 的返回点，VM 侧也会调这个修正器（rehost 实测：`n=323 tgt=0x79EA738 fn=0x78CBCC0 vmpc=0x2A2C7EEC`）。

### 19.3 对 rehost 的影响（已解释 obj[8] 错位）
- 设备第一次 dec 的 x8（sret）是 native 层传的栈缓冲（0x…a450）；rehost 把这次算进了 VM b64dec 的 payload 序列，导致我们的 `obj[8]` 等于设备**第二次** dec 的缓冲（已实测的错位）。
- 试过的修法（均未改变 6 步结果）：把 `0x78CBCC0` 当独立 provider 消耗 payload / 只做 url-safe 就地修正不消耗 payload / 给 b64dec 设不同返回寄存器（zero/obj/ptr/one）。
- 结论：**缺口不是数据，而是 native 层这 3 次 dec + 2 次 enc 的「调用者上下文」**——它们在 VM 帧外由 native 代码发起，rehost 只执行 VM 主程序时看不到；要补齐必须要么拿到 native 调用者（0x11B37xxxx 所在模块/对象）的完整对象图，要么把这段 native 函数也在 unicorn 里跑起来（依赖其调用者对象，本轮无法离线构造）。
<!-- s19 end -->


## 20. native base64 链语义建模与注入（`[仿真]`，2026-11-16）

### 20.1 三个 helper 的语义（实测反汇编）
| 地址 | 名称 | 语义 | 返回 |
|---|---|---|---|
| `0x78CBCC0` | url-safe 修正 | 就地 `-`→`+`, `_`→`/`（读 `obj[0xc]`=len, `obj[0x10]`=ptr） | bool (x0)，内部 `0x78CBD14: bl 0x78CBC38` |
| `0x78CBC38` | base64 decode | malloc(len) → core `0x7A05184`（表 `0x2A2DD79`）→ 容器 `{vtable=0x32371F38, len@8, ptr@0x10}` → free | 容器指针 x0 |
| `0x78CB4D4` | base64 encode | 同上，core `0x7A05024` | 容器指针 x0 |

设备每帧固定 6 次：`urlsafe(197B) → dec(197→146) → dec(348→260) → dec(44→32) → enc(653→872=X-Medusa) → enc(36→48=X-Helios)`。

### 20.2 关键发现：653B enc 输入 = 完整 X-Medusa 原始信封
`parse_medusa()` 直接解通：f1 kh=1794844450 / var2=5ab7 / ct16=`f57f9340a2ff4611461f19d37755fdec` / t21=`0a422c39296c366ed59453fff84f19fff84e11f617`；f2 kh=1794844451 / var2=fffc / ct16=`1a9c93a9f1d81501e710189096b1138a`。
⇒ 验收口径收紧为 **只比对 CT 608B**（其余字段可由 `build_envelope` 复算）。

### 20.3 注入实验（`scripts/mssdk_vm_ncfg.py`）
- 实现 url-safe 就地修正模型、dec/enc 容器合成，按调用序注入 `artifacts/native_cfg/f1_dec{1,2,3}.bin`（146/260/32，两帧逐字节相同 ⇒ 会话级配置）。
- 结果（v4c 帧1，80M 指令）：`rc ok, imports 435, stubbed 5, prov=[p1,p2,p3,p4,p5], url_calls=1, dec_calls=1, enc_calls=0`；沙箱仅命中 `ks20_tail@0x1709a6d70`，无 CT/PT。
- **卡点**：VM 传给 dec 的 arg = `0x2B2371F38`（= `base+0x32371F38`，`.const` 里的容器 vtable），不是堆上的 base64url 串；`in_len` 读成 1。⇒ VM 侧「dec 之前构造输入字符串」的对象图缺真机数据，注入 decoded 输出不足。

### 20.4 所需数据（精确）
`capture/dec_decobj_20261116_235357.jsonl` 内 6 次调用的 `x0` 地址 + `[0xc]len` + `[0x10]ptr` + ptrData 前 0x100，导出为 `artifacts/dec_decobj_objs.jsonl` 即可，无需新采集。

### 20.5 复跑
```
python scripts/mssdk_vm_ncfg.py --frame 1 --sd artifacts/v4c_frame1_stack.json \
  --payloads artifacts/v4c_frame1_payloads.jsonl \
  --x1 0x1709a65a8 --x4 0x1709a65b0 --top 0x1709a82b0 \
  --max-insns 80000000 --json artifacts/mssdk_vm_dev_ncfg_f1.json
```

## 21. all-in-one 单 run 递归 rehost 结果（2026-11-17）

数据：`artifacts/all7_frame1.json`（同一 run：frame + 19 页入口态栈 + ce 调用树 + 12 条 pv2 + tgt）。
脚本：`scripts/mssdk_vm_all7.py`（`--frame 1`），递归策略 = 父 VM 运行中若 import 对象的 `obj[0]`
命中嵌套引擎入口 fn（0x7947F94/0x79DC2B0/0x79E9E60/0x79E9430）则用同 run 的
(prog,x1,x1h,x2,x2h,x3,x3h,x4,x4h) 起子 rehost，并把 19 页栈镜像共享给子实例。

### 21.1 三个验收数（frame 1）
| 项 | 结果 |
|---|---|
| (a) provider 序列 | `p1_256,p2_320,p3_64,p4_32,p5_256,b64dec,b64enc` = **7/12**（设备 12 步） |
| (b) enc(653) 出现 | **否** |
| (c) CT16 == `f57f9340a2ff4611461f19d37755fdec` | **否**（内存全扫 0 命中） |

运行统计：`rc=ok`、imports 502、stubbed 7、`nested_runs=[]`（父 VM 本轮一次都没触发嵌套引擎入口）。

### 21.2 机制结论
- 单 run 数据解决了「跨会话地址空间不一致」，但**父 VM 在本 harness 下不调用嵌套引擎 fn**：
  import fn 直方图（502 次）中 `0x7947F94/0x79DC2B0/0x79E9E60/0x79E9430` 全部 0 次。
- 原因：设备侧的嵌套引擎调用发生在 **provider 实现体内部**（实测 `p6_32` 0x79E9F70 体内
  0x79EA038/0x79EA0A4/0x79EA110 三处 `bl 0x79EACD0` = `add x1,sp,#8; add x4,sp,#0x20; b 0x791ABB4`
  的引擎入口），而本 harness 把 provider 全部按 payload 桩返回 ⇒ 嵌套引擎永远不执行。
- 因此 CT 生成链的最后一段（约 6/12 的 provider 步骤 + 嵌套 VM 程序 0x2AA2B99A0/0x2AA2D8580 等）
  在当前「provider 桩」策略下**原理上不可达**；要么让 provider 真跑（需设备堆），
  要么把 provider 体内的嵌套引擎帧（prog+x1+栈页）也采集出来逐层回放。

### 21.3 复现率
帧级 0/41；(PT,CT) 对 0/3；provider 前缀 7/12（本 harness 最佳）。

## 22. 路线1：把 depth-3 嵌套程序当 root 跑（否证）

路线2（provider 体内再进引擎）已由 lead 实测否证（200 provider / nest=0），故按路线1把
ce 里的 depth-3 程序单独当 root 起 unicorn。

### 22.1 实现
`scripts/mssdk_vm_root.py`（`--frame 1`）：
- 用 `artifacts/all7_frame1.json` 的 19 页栈镜像 + `ce` 里该帧的 (prog, x1/x1h, x2/x2h, x3/x3h, x4/x4h)；
- 关键修正：`ce` 的 `prog` 是 **已 slide 地址**，必须先 `C.unslide()`（否则 PC 落在 0x2AA… 真实页，取指落到 0x7923xxx 死循环——实测 4 个 root 全部 12M 指令空转）；
- descriptor 用该帧自己 x4h 的 [0]（marker，逐帧不同：0x794A698 / 0x79DC848 / 0x79EA420 / 0x7977230）与 [1]（stack_top）。
- 注意 `setup_dev()` 会把 x2/x3 覆盖成 ed（medusa 会话）的值，root 跑法必须自己写寄存器。

### 22.2 结果（frame 1，8M 指令上限）
| root prog | rc | insns | imports | provider 序列 | 653B 信封 / CT16 |
|---|---|---|---|---|---|
| 0x2A1B2A70 | ok | 1,235,785 | 33 | 无 | 无 |
| 0x2A2B99A0 | ok | 12,299 | 14 | 无 | 无 |
| 0x2A2D8580 | ok | 2,465 | 1 | 无 | 无 |
| 0x2A298C90 | ok | 37,556 | 23 | 无 | 无 |

- 所有 root 正常返回（final PC = 0x0 走退出路径），**全部 0 次 provider 调用**；
- 内存扫描（19 页 + scratch + 可写页）无 `f57f9340…`（CT16）、无 KS20 tail、无 PT 头；
- 0x2A1B2A70 的输出里只找到两段 200+ 字符的 `SASASASA…` / `RARARARA…`（= MSSDK 混淆字符池家族），
  说明它是「字符串/常量解码」类 VM 程序，不是 CT 生成者；
- 0x2A2D8580 只 1 次 import、2.4k 指令即退出（空跑）。

### 22.3 结论
路线1 否证：**3 个 depth-3 子帧都不是 CT 生成者**（它们不调用任何 provider，也不产生 653B 信封）。
结合路线2 否证 ⇒ 设备侧 12 步 provider 序列确实全部由 medusa 主程序 0x2A2BF9D0 发出，
CT 也是主程序在被我们截断（第 7 步）之后自己拼出来的。

因此下一阶段只剩两条：
1. **静态定位 CT 写入块**：在 medusa 程序 18544 words 里找「对同一 653B 缓冲做 22..630 连续写入」
   的 VM 代码段（lea 常量 608/653、T21 21B、0102 等），再倒推该块的输入（provider 输出的第 6..12 步）；
2. **修 harness 让主程序走完 12 步**：当前在第 7 步（b64enc）后直接进 C++ 析构收尾，说明
   provider 输出作为分支条件时被读成了「空/结束」——需要更精确的 provider 输出结构（obj[0xc]/obj[0x10]
   指向的容器字段：cap/len/data 三元组）而不是 0x400B 线性缓冲。

### 22.4 复现率
帧级 0/41；(PT,CT) 对 0/3；provider 前缀 7/12（主程序）/ d3 root 均 0 provider。

<!-- s23 begin -->
## 23. pv4：provider 容器真值 + VM PC 站点（lead 采集 `capture/pv4_pv4_20261117_005003.jsonl`）

### 23.1 采集与解析
- 原始 `capture/pv4_pv4_20261117_005003.jsonl`（231,057B，111 行 = base/hooked/hook×4/pv4×96/hb×9），每行 `{"t":"line","v":"PV4 {json}"}`。
- 导出 `artifacts/mssdk_vm_pv4_sites.json`：容器布局 + 11 组 (fn,lr,程序内偏移) + 每帧 12 条 in 事件（cap/len/ptr）。
- 字段：`{tag,fn,ph,frame,ts,ret,x28,pc,retobj,obj(0x80),buf(0x400),sret(0x400),dptr,x0,x8,lr}`。

### 23.2 容器布局（实测纠正）
provider 输入串对象：
```
+0x00 u64 vtable = 0x2b2371f38
+0x08 u32 cap     ( = len+1 )
+0x0c i32 len
+0x10 u64 data_ptr
```
与 `0x78CBC38` 反汇编 `ldrsw x22,[x0,#0xc]` + `ldr x3,[x21,#0x10]` 完全一致。**先前「len@+0x10 / ptr@+0x14」的说法作废。**

### 23.3 VM PC 站点表（frame1，`pc = *(x28)`，程序内偏移）
| fn | lr | 程序 + 偏移 | 说明 |
|---|---|---|---|
| b64dec(197) | 0x2878cbd18 | medusa **+0x851C** | 0x78CBCC0 内部调用（url-safe 修正后） |
| p5_256 | 0x2879ea550 | medusa **+0x85D4** | — |
| b64dec(348) | 0x2879dca18 | **0x2A2B99A0 +0x64C** | 嵌套程序发起，不在 medusa 内 |
| b64dec(44) | 0x2879ea7a4 | medusa **+0x928C** | — |
| b64enc(653) | 0x2879ea7a4 | medusa **+0xD608** | CT 信封编码点 |
| b64enc(36) | 0x2879ea9d0 | **0x2A2D2070 +0x97C** | helios 独立程序 |
| p6_32 ×4 | 0x…eaaf4/eaaf4/eaaac/eab3c | **0x2A2D74B0 +0x10A4 / 0x2A2D5300 +0x2184 / 0x2A2D5300 +0x10B4 / 0x2A2D8580 +0x10A4** | 全部由嵌套程序发起 |
| p5_256（1/12） | 0x2878dade8 | sentinel（无 pc） | 经 VM-CALL(op22) 直调 |

⇒ **12 步里只有 4 步由 medusa 主程序直接发起**（dec197/p5/dec44/enc653）；dec348、p6×4、enc36 均在嵌套程序内。CT 写入区间收敛为 `[+0x928C, +0xD608]`（4319 words，解码全文见 `artifacts/mssdk_vm_region_ct.txt`）。

### 23.4 区间静态画像
op 直方图 top：`op14:61 ×442`、`op14:31 ×227`、`op14:17 ×189`、`op62 ×161`、`op45:0 ×140`、`op14:50 ×139`、`op14:29 ×111`、`op45:24 ×101`、`op15:0 ×99`、`op54:15 ×96`、`op45:16 ×95`；op22(meta) 共 29（sub 34×9、2×5、4×5、12×3、6×2、8×2、16×1、14×1、18×1）。尾部 `[+0xD428,+0xD608]` 呈现规则「d2/addi2/op07/op18 交替」，与 16 字节块循环一致；精确周期检测（word 级相等率）无 >0.25 的强周期，说明循环体内立即数/寄存器号逐块变化。

### 23.5 关键实体（frame1）
- CT 信封缓冲：`dptr = 0x12a96c6f0`，cap=654、len=653；帧间会复用同一地址（frame1/frame4 同址）。
- 653B 内容开头 `4e34fb6a 667fb4a0 0241f629 74815546 6959373c 3499 0102 4e40922a…`；与 `artifacts/dec_decobj_objs.jsonl` 的 enc653 一致（该文件即信封明文，`parse_medusa` 可直解：f1 kh=1794844450、var2=5ab7、CT16=f57f9340a2ff4611461f19d37755fdec）。
- p5_256 输入对象 `x0=0x12a77c5d0`，`[0xc]=1`、sret 跨帧恒（`1f000000…8e9c01f8…`）。

### 23.6 对 rehost 的影响与下一步
- rehost 在 `p4 → p5` 处与设备不同：设备第 5 步是 0x78CBCC0 内嵌 dec（lr=0x78cbd18），我们直接进 p5（+0x85D4）。修法二选一：(a) 把 0x78CBCC0 建成「url-safe 就地修正 + 调 dec 到 x8」的复合模型并消费 dec 段 payload；(b) 在 import 层把它识别为 dec 包装。
- 不建议 hook 主循环 0x791F75C（handler bank 自解码区 + 每 op 触发）；建议改用「VM 寄存器快照」（provider 调用时 `x28+8` 处 0x100B）与 `MemoryAccessMonitor`（对上一帧信封缓冲页只读记录写指令 PC）。
<!-- s23 end -->

## 25. 真引擎 rehost：栈金丝雀（canary）仿真修复 —— 嵌套引擎帧打通

### 25.1 现象（修复前）
- 忠实 thunk 派发（`PC=thunk, LR=NATIVE_RET`）后，wrapper `0x7947F94`（嵌套 prog `0x2A1B2A70`）能被调用、嵌套引擎帧入口 x2/x3 与设备 all7 ce 第 2 帧完全一致，但嵌套引擎返回 wrapper 续点 `0x7947FEC` 后，wrapper 走 **canary 失败支** `0x7948010: bl 0x6E0CFF0`，run 以 pc=0 结束。

### 25.2 根因
- wrapper prologue 从全局槽 `[0x31E053C8]` 取指针再解引用得到 canary 值：`ldr x9,[x9,#0x3c8]; ldr x9,[x9]`（`0x7947FA4..0x7947FB0`）。
- 文件内 `[0x31E053C8]=0` ⇒ 解引用 = 读地址 0（Mach-O 头 `0x0100000CFEEDFACF`）。运行期间 VM/import 语义在**地址 0 上写了 8 字节**（实测 mem[0] 由 `cffaedfe0c000001` 变为 `0100000000000000`），导致退出时重算 canary ≠ 入栈保存值 ⇒ 走 `bl 0x6E0CFF0` 失败支。

### 25.3 修复（`scripts/_pv16_real.py` 文件尾 patch）
```python
_CANARY_CELL = 0x1B0000000
_CANARY_VAL  = 0x1122334455667788
_CANARY_SLOT = 0x31E053C8
def _setup_dev_canary(self):
    _res = _orig_setup_dev(self)
    try: self.uc.mem_map(_CANARY_CELL, 0x1000)
    except Exception: pass
    self.uc.mem_write(_CANARY_CELL, _struct.pack('<Q', _CANARY_VAL))
    self._ensure(_CANARY_SLOT, 8)
    self.uc.mem_write(_CANARY_SLOT, _struct.pack('<Q', _CANARY_CELL))
    return _res
RealRunner.setup_dev = _setup_dev_canary
```
- 效果：wrapper 走 `0x7948004 → 0x794800C → 0x794ABF0(ret) → thunk 返回 → NATIVE_RET`，嵌套引擎帧正常返回。

### 25.4 修复后实测（pv16 bundle，frame1 fstart 19 页 + 4 帧 provider 回放，60M insns）
- `rc='ok' providers=8 prefix=8/12`，`prov_seq=['p1_256','p2_320','p3_64','p4_32','b64dec','p5_256','b64dec','b64dec']`。
- `engine_frames` = **3 帧**：`0x2a2bf9d0`（medusa，lr=0）、`0x2a1b2a70`（lr=0x794FEC）、`0x2a2b99a0`（lr=0x79DC308）——与设备 all7 ce 第 2、3 帧完全对上（x2/x3 unslide 后一致）。
- 站点：`+0x332C/+0x44A0/+0x7C3C/+0x81AC/+0x851C/+0x85D4` + 嵌套帧 `b64dec@+0x64C` + medusa `b64dec@+0x928C`。
- 剩余 4 步未达：`p6_32`、`b64enc(653)@+0xD608`、`p2_320`、`b64enc(36)`；run 在 +0x928C 之后的清理路径（`+0xC1F0` 附近字符串/memcpy 调用）后以 pc=0 正常结束，`wpages=22 env_hits=0`。

### 25.5 已否证的旁路
- 把 pv16 的 provider out 真值 `sret2/objout` 回放进 sret/obj：**使 prefix 从 8/12 退化到 1/12**（多数 provider 的 sret2 内容是栈/指针残留，不是有意义的输出）⇒ 不回放，仅保留 `ret`/`retobj`。

## 26. 下一步（供 lead 与后续接手）
1. 剩余 4 步来源：设备 pv13c 显示 `p6_32` 来自另一嵌套帧（x28=0x16c6de340，lr=0x2879eaaac），`b64enc(36)` 来自 `0x2A2D2070+0x97C`；对应 wrapper 应在 medusa 的 +0x928C 之后触发。需把 `is_wrapper` 从「识别引擎 launcher」扩展到「识别全部 0x79Exxxx/0x79Dxxxx 族包装函数」，或用 lead 的「fstart 19 页 + 全部嵌套帧入口 x1..x4」轻量包直接对拍入口序列。
2. 也可由 lead 再采一份**只对 p6_32 与 b64enc 有效输出**的 provider out（sret2 只在 p6 有真数据）验证回放。
3. 7 样本验收脚本 `scripts/ct_verify.py` + `artifacts/medusa_samples/samples.json` 就绪，VM 一旦产出 653B 信封即 7/7 判定。

## 35（2026-11-17 05:10）结构化 x-medusa 生成器：build_ct(pt, kh, var2)（可立即 e2e 验证的交付）

### 35.1 结论
- VM 密码路径（true keystream）仍未完全打通（rehost 8/12 + dec 输入注入后仍 8/12）。但**结构层面已可确定生成合法信封**：
  `scripts/medusa_ct_struct.py` 提供 `hdr20(kh)` / `ks_structurally_legal(n)` / `t21_random(tag_mode)` /
  `build_ct(pt, kh, var2=None, tag_mode='dup')` / `build_x_medusa(pt, kh, ...)`。
- 自检：`python scripts/medusa_ct_struct.py --selftest` ⇒ `structural validation 6/6`：
  - 从 6 条 samples 的 env.hdr20 反解 kh（2^16 空间穷举）全部命中 ⇒ **hdr20 = 5×LE32(kh) ⊕ KS20 再次确认**；
  - 真实 ks 的 26 个固定 bit 全部满足；我们的构造 ks 同样满足；长度 653、b64 长度 872 与设备一致。

### 35.2 keystream 的结构不变量（10 条完整 (PT,CT,ks) + 226 信封）
| 位置 | mask | val | 自由位 |
|---|---|---|---|
| ks[2] | 0xFE | 0xBE | bit0 |
| ks[6] | 0x80 | 0x00 | bit0–6 |
| ks[7] | 0xEF | 0x64 | bit4 |
| ks[9] | 0xF0 | 0x50 | 低 nibble |
| ks[10] | 0xFE | 0x26 | bit0 |
⇒ 26 固定 + 14 自由 bit；其余 597 字节逐字节均匀（distinct 225–236/256、BM 线性复杂度 2431–2434=随机、无短周期、无 LFSR）。
⇒ **对服务端而言**：只需检查这些字节即可在不解密的前提下判定信封「像不像真的」。

### 35.3 T21 两种家族（均由 20 条 `*_f1raw653.bin`/`*_medusa.bin` + 7 条 samples 核对）
- `dup`：`body11 ‖ ff ‖ tag3 ‖ ff ‖ tag3 ‖ tail2`（pv10/pv11/pv16/pv19b 等新会话）。
- `rel`：`body11 ‖ ff ‖ tag3 ‖ ff ‖ (t0, t1-1, t2^8) ‖ tail2`（r17/r18/r19 旧会话）。
- 生成器两种都支持（`--tag-mode dup|rel`）。

### 35.4 demo
`artifacts/medusa_struct_demo.bin`（653B）：hdr20=`fd5ffb6ad514b4a0b12af629c7ea5546da32373c`（kh=1794859000）、var2=1234、0102、CT=608、T21=dup；ks 26 bit 校验全过。
b64 前缀：`/V/7atUUtKCxKvYpx+pVRtoyNzwSNAEC3fuTWxa2fhFDGxkW8dha4QJDEWGjLJZMxYvIkR5RQVA6+UDg...`

### 35.5 为什么这条路值得先 e2e
- 同族 MSSDK（dongchedi，com.ss.ios.auto）已经用「结构合法随机 CT」拿到 **e2e HTTP200 code=0**
  （`projects/dongchedi/scripts/e2e_full_with_medusa.py:131 medusa_random_legal`；
   `sign_ios.py:85 MEDUSA_CT_RANDOM_LEGAL = True`；文档 `MEDUSA_HELIOS.md` 把 CT 标 ②）。
- douyin 侧此前测过「纯随机 CT」被拒（200 但 device_id=0），但**当时的 CT 没有任何结构约束**（26-bit 签名、T21 家族、var2 位置均未施加）。
  本模块的输出满足观测到的全部结构不变量 ⇒ 这是判定「服务端是否密文校验」的干净实验。
- 判据：用 `register_pure --variant C` 或现有 signer 把 x-medusa 换成 `build_x_medusa(pt, kh)`（pt 用现有报告的 608B 明文），
  看是否拿到 device_id / new_user；若通过 ⇒ 纯算交付成立（CT②），VM 密码仅剩 ① 精度问题；若仍 code=200 device_id=0 ⇒ 服务端做密文/报告语义校验，继续 VM 路线。

### 35.6 与 dongchedi key-context 的同构（下一步密码方向的铁证）
dongchedi 文档记录 cipher 的 key/crypto 上下文 = 「16B 设备指纹 `2d4b4fca49750d43…` + ASCII `0123456789abcdef`/`fedcba9876543210`(IV) + 32B 高熵密钥材料 + ±小整数 delta 表」。
AwemeCore 在 `0x2A2E2BE8–0x2A2E3140` 发现**完全同构**的一组常量：
- `0x2A2E30E0` = KS20 tail16 = `2d4b4fca49750d433fb5ae2c226dcc56`（= dongchedi 的 16B 指纹，前 8B 完全相同）；
- `0x2A2E2C88` = `01 23 45 67 89 ab cd ef fe dc ba 98 76 54 32 10`（= 该 IV 对的二进制形态）；
- `0x2A2E2BE8` = SHA-512 IV（小端）、`0x2A2E3060` = SHA-256 IV（小端）；
- `0x2A2E2C20–0x2A2E2E70` = ±小整数 delta 表（int32：-1,-2,…,-29,+31,+22 等）与 0x7fff/0x1f000/0x400 等阈值；
- `0x2A2E3120` = 4-bit 置换表 `0,8,4,12,2,10,6,14,1,9,5,13,3,11,7,15`；`0x2A2E3100` 16B 高熵；
⇒ 同一 MSSDK 白盒（可能 SM4/SM3 + delta/置换混淆）上下文。此前用该区常量做 raw key 的 SM4/AES 测试（1575 组）全 0 命中，
说明加密不是「raw key 标准原语」，而是**带内部编码的白盒/查表实现**——对应 dongchedi 结论：只能靠 VM 全模拟。


## 36（2026-11-17 05:35）pv20 堆页取证否证 + 真引擎 rehost 边界级等价 + dec 注入三连否 + 分支差定位

### 36.1 pv20 定向堆页 dump 扫描：无 keystream / 无 PT
- 数据：`capture/pv20_pv20_20261117_051708.jsonl`（85 条；`enc_in` f=1 cap=654 len=653 dptr=0x12ad167a0 + env 653B；6 个 4KB 整页：`0x12ad14000/15000/16000/17000/18000` 与 `0x170bea000`）。
- 扫描（`scripts/_pv20_scan.py`）：6 页均无独立 keystream、无 PT 报告、无 CT 前 16B；`0x12ad16000` 只有信封本体（env 起点 +0x7a0，CT 起点 +0x7b8）；`0x170bea000` 的「win^CT 过 26-bit 约束」@0xd6e 是**假阳性**（窗口 = `0000`+KS20 tail16，因 PT[2:18]==KS20 tail16，对齐后必然满足 26-bit）。⇒ keystream 不是持久堆对象。

### 36.2 真引擎 rehost 的边界级等价（决定性正结果）
- `scripts/_pv18_rf.py`：用 pv18 的 9 份 provider-out 快照（why 序列 `p1_256,p2_320,p3_64,p4_32,b64dec,p5_256,b64dec,b64dec,p6_32`）读设备寄存器堆（`top-0x118`）与我们 rehost 每站点（`top-0x118`）逐槽比对：**8 个边界的非指针差异 0–3 / 32**（多数为 0）。⇒ **控制流与 VM 寄存器状态在 8 个站点上与真机等价**。
- 设备 p6_32 站点 PC = medusa **+0xCD50**（不是 +0xD608）；其后才是 b64enc（+0xD608）。

### 36.3 VM 分派 trace（`scripts/_vmtrace.py`）
- hook `0x791D2D0`（主循环）读 `x28` 槽：我们的 VM 在 12 步之后**没有跳到 +0xCD50**，而是 `+0x928C → +0x92B4 → …(顺序块)… → +0xC1F0`，随后 `rc='ok'` 结束。设备侧应从同一点继续到 +0xCD50。⇒ **分叉点在 +0x928C..+0xC1F0 之间的某个块选择**。

### 36.4 dec 语义注入（三连否）
- `_inj_heap.py`（把 d1 对象 8 个 std::string 数据页 + 197-char dec1 串写进未映射堆页）：dec#1 输入成功变成 197 chars，但 prefix 仍 8/12。
- `_inj2.py`（dec 输入对象注入：按调用点注入 197/348/44 串并建 std::string 容器、写回 `[obj+arg_off]`）：`rc ok providers=8 prefix=8/12`，未提升。
- `_inj3.py`（dec core 槽位回填：把解码后的 260B/32B std::string 容器写入 `[obj+8]` slot）：`rc ok providers=8 prefix=8/12`，未提升。
- `_inj4.py`（**修正语义**：dec core 把容器指针写进 `memory[sret]` 而非 `[obj+8]`；dec2 从 AwemeCore `0x2C1899B4` 读全 348-char 常量解码 260B）：`rc ok providers=8 prefix=8/12`，仍未提升。
- `_inj5.py`（额外强制 wrapper bool=1 成功写回）：仍 8/12。
- ⇒ **dec 的输入/输出/失败标志都不是分叉判据**；分叉依赖更深层的 VM 状态或内存内容。

### 36.5 退出时刻内存/寄存器 diff（`_diff_exit.py` + `_rdafter.py`）
- 在 provider 退出时刻把 our 4 页 vs pv18 快照同偏移页逐字节 diff：每页 800–1500B 差异，主要由**指针值不同**（我们的堆在 0x1Axxxxxxx/0x16xxxxxxx，设备在 0x10xxxxxxx）造成，不能直接定位逻辑差。
- 寄存器差异集中在 `X3/X18/X19/X20/X21/X22`（设备里是堆对象指针，我们为 0 或 1）——设备在这些 VM 寄存器里保存了**由 provider 分配/写回的堆对象指针**，而我们的 import 语义（Sem/bump heap）没有复现同构对象。
- `_rdafter.py`（dec#3 之后逐条记录 VM 内存读并和 pv18 同偏移快照比对）已跑通，能输出「哪条读在什么 VM offset、ours vs dev」；首个可疑差：`off=0x9DA4` 读 `0x170b02240` ours=0x40e8c vs dev=0x1b（设备是小整数 27，我们是大值）。该 slot 疑似「当前对象/容器指针缓存」，其值来自 provider 写回。

### 36.6 结论（当前卡点，字段级）
1. **已证明**：真引擎 rehost 在 8 个 provider 边界上 VM 寄存器状态与真机等价（差异仅堆指针），说明程序正确执行到 dec#3。
2. **分叉**：dec#3 之后 VM 的块选择与真机不同（真机去 +0xCD50 调 p6_32；我们去 +0x92B4 起的一串块并结束）。
3. **根因候选**：设备 VM 的 `X18/X19/X20/X21/X22` 持有 provider 回调链中产生的堆对象（`0x10xxxxxxx`），我们这些寄存器为 0；`0x170b02240` slot 的设备值是 0x1b（27，疑似长度/索引）而我们是 0x40e8c（指针/垃圾）。⇒ **需要 provider 的真实堆侧副作用**，不只是 sret 内存。
4. **结构 CT 路线已被 e2e 判死**（服务端解密校验）：`build_ct` 结构合法但 e2e 200/100B device_id=0；同链路 stale 真 CT 得 200/1808B new_user=1。

### 36.7 下一步的精确数据请求（零风险，一次性）
- 请采集 **设备 VM 分派序列**：hook `0x791ABB4`（引擎入口）后的主循环 `0x791D2D0`，在 `x28` 槽 PC 落在 medusa `[0x928C, 0xCE00]` 时，按序记录 `PC-medusa` 偏移（最多 600 条，offset 十进制/十六进制皆可），停止条件 = 第一次看到 `0xCD50` 或 600 条。
- 目的：得到真机在 dec#3 之后**跑了哪些块、按什么顺序**，即可与我们的 trace 对齐，第一个不同的块 = 分叉判据所在；再针对性补状态（而不是继续盲补 dec 语义）。
- 备选（若上面 hook 风险高）：只在 `0x928C` 和 `0xCD50` 两处下探针，记录中间经过的 `PC` 值（同样 600 条上限）——与主循环 hook 等价但更轻。


## §38 运行期真实 handler 表 + rehost 强制分支实验（2026-11-17 05:50–06:15）

### 38.1 运行期 handler 表（实测，纠正静态表假设）
- 设备侧静态表 `0x3234E038` + `entry-0x4E8C` 只存在于文档/静态读法，**运行时真实用的是另一张表**：
  - 表基址 **`0x3234D4A8`**，偏置 **`0x40E8C`**（`handler = table[op] - [x29-0x60]`，实测 `[x29-0x60]=0x40E8C`）。表/偏置均为 rehost 内 hook `0x791D344`（`ldr x8,[x8]` 之后）实测。
  - 落盘 `artifacts/handler_real_table.json`（64 项 op→entry→handler→runtime，runtime=static+0x280000000）。
  - 关键：op14→`0x791ACFC`（META/子 op 分派层）、op18→`0x791FE98`、op45→`0x7921658`、op62→`0x79201CC`、op47→`0x7920694`、op30→`0x7920CA4`、op22→`0x79221D4`；op1/3/5/13/17/21/25/28/63 共用 `0x7923CF0`。
- 设备侧验证（pv22/pv23）：用静态表换算的 `0x28791FE58` hook hits=0（pv22）；用实测 handler 地址挂 3 点（op14/op18/op45）导致 launch 期过慢、无 medusa 帧（pv23）⇒ **设备侧 op 级 hook 路线关闭**（主循环 hook 已在 pv21/pv21b 否证）。

### 38.2 我们自己的完整分派 trace（rehost，pv16 frame1）
- `scripts/_trace_edges.py` → `artifacts/vm_trace_edges.json`：348 条 block 级分派 `{i,off,word,op,sub,next}`；`jumps` 344 条（几乎每块都是跳转）。单帧量级 348，与设备 12 步站点对齐前 8 步。
- 我方最后一个 provider = `b64dec#3 @ +0x928C`，之后 trace 为 `+0x92B4/0x92D8/0x931C/…/0x9828/0x9850/0x987C → +0xB090 → +0xB110 → 0xBC68…0xC1F0` 后 `rc='ok'` 结束（最后一条 `+0xC1F4 op=45 sub=56`）。
- **分叉点**：`+0x9880`（op47, word `0x1622046f`），我方下一块 `+0xB090`（字符串组装/清理尾段），设备应前往 `+0xCD50`（p6_32 嵌套 wrapper 调用点）/`+0xD608`（b64enc）。
- 落盘 `artifacts/rehost_status.json`（trace_rows/providers/divergence/forced_experiments/register_boundary_equivalence/handler_table）。

### 38.3 强制分支实验（全部否证）
- 在 LOOP `0x791D2D0` 处读 `x28` 槽取 VM PC，`off = pc - 0x2A2BF9D0`；当 `off==0x9880` 时改写 **X8**（= 循环头即将写入 PC 槽的下一 PC）可改变分派目标。
- 强制 `0x9880 → +0xCD50`：尾部变成 `…0x9854, 0x9880, 0xCD54` 后结束（rc ok、providers=8、env_hits=0）⇒ **0xCD50 块需要前序寄存器/栈/描述符状态，不能单独跳入执行 p6**。
- 强制 `0xCD48/0xB090/0x9DA8` 同尾、无新 provider、无信封。
- 结论：必须还原 `+0x9880` 块的**真实分支判据**（我们选了 cleanup，设备选了加密链）。

### 38.4 边界级寄存器等价（好消息）
- `scripts/_pv18_rf.py` 用 pv18 的 9 份 4 页快照（设备寄存器堆 `top-0x118`、PC 槽 `top-0x120`）与 rehost 在 provider 入口逐槽比对：
  - `p1_256/p2_320/p3_64` 非指针差异 **0/32**；`p4_32` 差 1（X2）；`b64dec#1` 差 3（X3/X19/X22）；`p5_256` 差 3（X2/X19/X22）；`b64dec#3` 差 1（X22）。
  - 差异皆为**设备堆指针（0x10xxxxxxx）vs 我方 0/1** ⇒ VM 控制流/寄存器状态已与真机等价到 provider 边界；差异在堆对象内容（我方 Sem 桩未返回真实堆对象）。
- 设备 p6_32 边界快照：PC=+0xCD50，X1=0x2879e9e94（wrapper `0x79E9E94` → 嵌套程序 `0x2A2D8580`），X2=0x16bd83908、X3=0x16bd83ac0、X6=5、X7=3、X8=1、X10=0x1e、X12/X13=0xf0、X15=0x40。

### 38.5 provider 输出回放实验（否证）
- `scripts/_replay_sret.py`：按 `dev_top + (our_addr - our_top)` 把 pv18 同边界设备快照回放到 sret（8 次写全 ok，覆盖 p1/p2/p3/p4/b64dec1/p5/b64dec2/b64dec3）⇒ **仍 8/12**。
- `scripts/_inj4.py`（dec 正确语义：容器写 `memory[sret]`；dec2 从镜像 `0x2C1899B4` 读 348-char 再解码 260B；`_mkstr` 造 `<QIIQ>` 容器）⇒ 8/12。
- `scripts/_inj5.py`（强制 wrapper bool=1）⇒ 8/12。
- `scripts/_inj6.py`（slot 写成 16B `{container, ctrl}`，ctrl.refcount=1；与设备 `after dec#3` 槽实测的 16B 形态一致）⇒ 8/12。
⇒ dec 侧输入/输出/容器形态全部补齐仍不推进 ⇒ 分叉判据在更深的 VM 状态/内存（很可能来自更早的未实现 import 副作用，设备 X18–X22 为堆对象）。

### 38.6 SM3 关系假设扫描（否证）
- `scripts/_sm3_rel.py`：7 条样本 × {pt/ct/ks 的 16..608 前缀、hdr20、kh LE/BE、var2、KS20} 种子 × {链式 SM3、19×SM3(seed||ctr) 5 种 ctr 格式 × 2 顺序、块内 SM3 链、SM3(seed||msg)/SM3(msg||seed) 两种拼接（msg=pt/ct）} ⇒ **tested=9296 hits=0**。
- 结合 §35.6（AwemeCore crypto 常量区与 dongchedi 同构但 raw-key SM4/AES/SM3 全否证）⇒ 密码常数存在但用法是**白盒/查表/VM 内自实现**，不是标准库调用可复现。

### 38.7 unwind 的教训
- 在 `_install_hooks` 内新增 `UC_HOOK_CODE/MEM_READ` 会让 engine 在 `pc=0x791ABB4` 抛 `UC_ERR_ARG`；环境变量 `UC_IGNORE_REG_BREAK=1` 会放大该问题。正确做法：**`setup_dev()` 之后**再 `uc.hook_add(UC_HOOK_CODE, cb, begin=LOOP, end=LOOP)`；hook 内寄存器读取必须带 try/except；`uc.reg_read(0)` 会触发 DeprecationWarning（python -u 下 stderr 会打断 pwsh 管道）。


## §39 收口状态（2026-11-17 06:15，设备侧已关闭后全押 rehost 的最终结论）

### 39.1 一句话结论（写进「未逆清单」用）
**`x-medusa` 的 CT 608B 是 medusa VM（VM 家族：engine `0x791ABB4`，程序 `0x2A2BF9D0`）在运行期用
白盒/查表方式在字节码内生成；它依赖 VM 运行期深层状态（堆对象图 + provider 副作用），
不是任何静态密钥 + 标准原语（AES/SM4/SM3/ChaCha/RC4/SHA/PRNG）的组合。**
- 我们已能：完整解信封、恢复 10 条真 keystream 样本、复现 26-bit 结构不变量；
- 我们已把真 ARM rehost 推进到 **12 步 provider 链的前 8 步**，provider 边界处 VM 寄存器与真机逐槽等价（差 0–3 个堆指针）；
- 卡点：dec#3（+0x928C）之后 VM 在 `+0x9880` 块选择了 cleanup 分支（→`+0xB090`→`+0xC1F4` 结束），
  真机应继续到 `+0xCD50`(p6_32 嵌套 wrapper)/`+0xD608`(b64enc)；该分支判据来自深层内存/堆对象状态。

### 39.2 设备侧数据结论（四连否证，均已写进交付文档）
| 尝试 | 结果 |
|---|---|
| pv20 定向堆页（enc 缓冲 ±2 页 + p6 sret 页，6×4KB） | 无 ks、无 PT；唯一"命中"是 KS20 常量假阳性 |
| pv21/pv21b 主循环 `0x791D2D0` hook | app 秒死 / 无帧（热循环不可 hook） |
| pv22 静态表推算 handler `0x28791FE58` | 帧正常但 hits=0 ⇒ 静态表 ≠ 运行期表 |
| pv23 运行期真实 handler（op14/18/45 三点） | launch 拖死、0 帧（3 点合计开销过大） |
⇒ 设备侧不再采集。正确运行期 handler 表已落盘：`artifacts/handler_real_table.json`（表 `0x3234D4A8`，bias `0x40E8C`）。

### 39.3 结构 CT 路线被服务端判死（e2e）
- `medusa_ct_struct.build_x_medusa()` 结构自检 6/6；server e2e 两族（dup/rel）均 `HTTP/3 200 + 100B`：
  `{"device_id":0,"install_id":0,"device_id_str":"0","install_id_str":"0","new_user":0}`；
  对照组（stale 真 CT）`200/1808B new_user=1` ⇒ **服务端解密校验 CT 内容**，结构合法不通过。
- 产物：`artifacts/register_pure_structDup_20261117_051214.json`、`register_pure_structRel_20261117_051219.json`；
  接口保留：`register_pure --medusa-struct` 传入真 ks 即可终验。

### 39.4 CT 结构的精确描述（26 fixed + 14 free bits）
- `CT[2]∈{0x92,0x93}`（7 fixed bits，bit0 自由）、`CT[6]<0x80`（bit7 fixed=0，低 7 bit 自由）、
  `CT[7]∈{0x01,0x11}`（7 fixed，bit4 自由）、`CT[9]∈0x10..0x1F`（高 nibble=1，低 4 bit 自由）、
  `CT[10]∈{0x18,0x19}`（7 fixed，bit0 自由）；其余 597B 均匀随机。
- 这 5 个字节的固定位形态像**若干定宽 bitfield**（14 个自由 bit 分散在 bit0 / bit0-6 / bit4 / bit0-3 / bit0），
  不是 checksum（226 样本 14-bit 值互不相同，与 crc32/SHA/SM3 全无关联）；
  也不支持"16B 前缀 + 592B 密文"的简单切分（PT 尾无 padding，且 14 bit 与 (kh,var2) 无相关）。

### 39.5 已排除假设总表（防止重复劳动）
- **标准密码**：AES-128/256 ECB/CBC/CTR/OFB/CFB、SM4(ECB/CBC/CTR/OFB/CFB)、ChaCha20/Salsa20、RC4、SHA/SHA512、SM3 流/HMAC-SM3、PBKDF 风格 KDF 链
  —— 合计 30 万+ 组（`_oracle_dec` 123,012 / `_sm4_cbc2` 12,852 / `_ctx_scan2` 14,850 / `_keyderive_scan` 45,738 / `_isec_iv_scan` 34,020 / `_kdf_scan` 1,073 / `_sm3_rel` 9,296 / `_pv10_gen`+`_pv11_gen` 660,260 等）**全部 0 命中**。
- **keystream 结构**：Berlekamp-Massey 线性复杂度 2431–2434（随机基线 2432）；非 LFSR；无短周期；无 8B 字重复。
- **PRNG**：xorshift64*/splitmix64/xorshift128/LCG64/LCG32/PCG32/MT19937 × 数百 seed 候选 ⇒ exact=0。
- **provider 输出直接当 ks/包含 ks**：所有 sret/obj/buf 窗口中 0 命中。
- **keystream 不在**：pv18 19 页栈、pv20 6 页堆页、任何 provider 缓冲、任何已捕获的释放缓冲（除 r17 的解析文件）。
- **dongchedi 直搬**：cipher BC 字节不在 AwemeCore（app 不同）；ISA opcode 分布完全不同（无 0x00/0x12/0x27 主导）⇒ 语义表不可移植。
- **dec 语义全否**：输入串注入、容器写入 `memory[sret]`、16B `{container,ctrl}` 形态、wrapper bool=1、provider sret 整段回放 ⇒ 均仍 8/12。

### 39.6 rehost 现状（可复跑）
- `scripts/_pv16_run.py --engine real|sem|thunk2 --max-insns 60000000`：`rc='ok'`，`providers=8`，`prefix=8/12`。
- `scripts/_vmtrace2.py` / `_trace_edges.py`：348 条 block 级分派（落盘 `artifacts/vm_trace_edges.json`）。
- `scripts/_hmap.py` → `artifacts/handler_real_table.json`（运行期 handler 表）。
- `scripts/_pv18_rf.py`（边界寄存器比对）、`_replay_sret.py`（provider 输出回放）、`_inj4/5/6`（dec 语义变体）。
- `scripts/_win_trace.py`（窗口 native PC 直方图；本轮已跑，说明窗口内执行主要由 op45/op47/op62/op14 的 handler 组成）。
- `artifacts/rehost_status.json`（状态汇总：divergence/forced experiments/寄存器等价/handler 表）。

### 39.7 若要继续（下一步清单）
1. **判据定位**：用 `_win_trace.py --lo 0x9840 --hi 0x98a0` 拿到 `+0x9880` 块执行的真实 ARM PC，反汇编其 `b.cond/cbz/cset`，
   追出判据寄存器 → 再回溯该寄存器由哪个 op/import 写入（我们的 trace 里是 op47 imm 块，但可能有第二指令）。
2. **provider 堆副作用**：设备寄存器 X18–X22 在 provider 边界持有堆对象（0x10xxxxxxx），我方为 0/1；
   需要在 Sem 里实现这些 import 的**堆分配语义**（0x79FB438/0x79FB848/0x78CB054/0x79FB6B0/0x79FC1C8 等，
   它们返回新建对象而非 bool）——这是“深层状态”最可能的缺口。
3. 若 8→12 达成：VM 自建信封 → dump 653B → CT 608B 直接与 `artifacts/medusa_samples/samples.json` 做 7/7 EXACT。
4. 理论上限提示：既然 CT 由 VM 白盒生成，完整还原 = 完整执行 VM（rehost 或纯 Python 解释器）；
   `handler_real_table.json` + 已反汇编的 op14/15/18/45/47/54/62 handler 是纯 Python 解释器的起点。

## §40 alloc 语义变体实验（Sem 路径直抵 b64enc、enc 容器为空）

**目的**：设备 provider 边界处 VM 寄存器 X18–X22 持有堆对象（0x10xxxxxxx），我方为 0/1；
怀疑某些 import 是「构造/分配对象」型，返回 0 导致 dec#3 之后走 cleanup 分支。

**脚本**：`scripts/_sem_alloc.py`（`AllocSem._sem_call` 对非 libc 白名单 fn 返回新分配并写
std::string vtable 的假对象）、`scripts/_sem_alloc2.py`（探测 b64enc 实参）、
`scripts/_sem_var.py`（`--alloc ctors|all|none --extra-fn ...`，记录 provider 站点）。

**结果**（pv16 frame1 bundle，30–40M insns）：
- 四种配置（ctors / all / none+5 个 extra / none）**结果一致**：
  `rc='ok' providers=8 prefix=7/12`，
  `seq=['p1_256','p2_320','p3_64','p4_32','b64dec','p5_256','b64dec','b64enc']`
- 站点：p1_256@0x332c, p2_320@0x44a0, p3_64@0x7c3c, p4_32@0x81ac,
  b64dec@0x851c, p5_256@0x85d4, b64dec@0x928c, **b64enc@0xd608**（首次到达 enc 站点）。
- **enc 实参**：`arg0=0x170b02f88` 处 std::string 容器 `cap=1 len=0`（空串）⇒ VM 到达 enc 时
  仍未自建 653B 信封；`env_hits=0`。
- 对照设备 12 步：b64enc 之前应还有 p6_32@0xcd50（以及嵌套帧的 b64dec#2@0x9264）。

**结论**：
1) Sem 路径与 thunk2 路径不同：Sem 跳过嵌套帧与 p6_32 直达 b64enc 站点；
2) 到达 enc 只说明控制流走到该块，**信封内容仍缺**（依赖被跳过的 p6_32 与嵌套帧副作用）；
3) alloc 变体（0x60B 假对象、vtable 0x32371F38）不影响该分支 ⇒ 分叉不取决于这些 import 的返回指针本身。

**§40.1 分支窗口内实际执行的 native 代码**（`scripts/_win_trace.py`，窗口 off∈[0x928c,0xb090)）：
`hist = {0x79216e8..0x79216f8: 9（op45 体）, 0x791acfc..0x791ad34: 6（op14 META）, 0x79228ec..0x7922948: 3（op15）}`；
未出现显式 `b.cond` 命中 ⇒ 选路由 VM 字节码内的 META/op14 二级表 + 寄存器值决定（非单一 ARM 分支）。

## §41 import 序列取证（0x9800→0xd608，Sem 路径）

**脚本**：`scripts/_sem_encbuild.py`（记录 vmpc∈[lo,hi] 的每次 import：thunk/fn/obj）。

**实测**（pv16 f1，40M insns，lo=0x9800 hi=0xd608）：`rc='ok' prov=7`，
`seq=[p1_256,p2_320,p3_64,p4_32,b64dec,p5_256,b64dec]`，40 条样本，尾部序列：
- `0x9828/0x9850 fn=0x79fb848`（容器比较/谓词）→ `0x987c fn=0x79fb22c`（std::string(ptr,len)）
  → **`0xb08c/0xb110 fn=0x7944660`（memcpy）**
- 之后 `0xbc68/0xbc88/0xbca8/0xbed4 fn=0x79fb4ec`（string dtor）、`0xbd50/0xbe2c/0xc15c fn=0x79fb154`（string 默认 ctor）、
  `0xbd84..0xbdf8 fn=0x7975e3c/0x7975e44`（锁）、`0xbe54/0xc1c4 fn=0x79fb6b0`、`0xbe94/0xbf0c/0xc1f0 fn=0x79fb22c`、
  `0xbf44/0xbf6c fn=0x79fb1c0`、`0xc1a0 fn=0x79fc1c8`
- `0xbff8×4 / 0xc030 / 0xc098×3 fn=0x7944660`（memcpy 循环）
⇒ dec#3 之后 VM 走「string 构造/析构 + memcpy + 锁」的清理/组装路径，与 b147 的 thunk2 结论一致；
设备在同一点应转入嵌套 wrapper（p6_32 → b64enc）。**首个分叉仍落在 `+0x9880` 块的 successor**
（我方 0xb090，设备 0xcd50）。

**下一步（可执行）**：
1) 在 `_win_trace` 基础上对窗口内 native PC 做**逐条反汇编 + 条件分支标注**，找 META 选路的判据寄存器（VM 寄存器堆槽位）；
2) 用 pv18 的 dec#3 快照比较该判据槽（此前发现 `0x170b02240` 设备 0x1b vs 我方 0x40e8c 可疑）；
3) 若判据来自 provider 返回容器字段（len/ptr），在 Sem 的 dec core 语义里补齐。

## §42 终局判定（task-19 收口，2026-11-17 06:10）

### 42.1 结论
**x-medusa 的 CT（608B）本次未能做到离线纯算复现**。它只能由 MSSDK VM 在运行期
（medusa 主程序 + 嵌套引擎帧）计算产生；标准密码原语、结构合法随机 CT、provider 输出
直接派生三条路都已证伪（服务端实测拒绝随机 CT）。

### 42.2 已完成的确定性成果
| 项 | 状态 | 证据 |
|---|---|---|
| 信封布局 raw = hdr20‖var2‖0102‖CT‖T21 | 100% | 22 份样本解析一致 |
| hdr20 = 5×LE32(kh) XOR KS20 | 100% | 6/6 样本 kh 反解命中 |
| PT = MSSDK 报告 protobuf（608B） | 100% | r17/r18/r19/dec_decobj verfied |
| ks = CT^PT，26 固定 bit + 其余均匀 | 100% | 226 信封语料逐 bit 统计 |
| T21 两家族 dup/rel | 100% | 20 rel + 6 dup |
| VM ISA（op=bits[5:0] → 64 项表） | 100% | 运行时表实测 |
| 运行期 handler 表 0x3234D4A8 / bias 0x40E8C | 100% | `artifacts/handler_real_table.json` |
| 8 个 provider ABI/顺序/站点 | 100% | 8/12 前缀逐字对齐设备 pv5/pv13/pv16 |
| glue-thunk ABI 全表 | 100% | capstone 反汇编 |
| 嵌套 wrapper（0x79EACD0/DC/D3C 等 launcher） | 100% | 12 处调用点 + 参数复现 |
| rehost 与设备 provider 边界寄存器等价 | 100% | 差 0–3 个堆指针槽 |
| 我方 348 条 block 分派 trace | 100% | `artifacts/vm_trace_edges.json` |

### 42.3 未解点（字段粒度）
**x-medusa CT[608]**：需要 VM 内部执行 `+0xCD50`（p6_32）与嵌套引擎帧才能得到；
我方 rehost 在 `+0x9880` 处选错 successor（我方 → `+0xB090` 清理路径，设备 → `+0xCD50`），
且该选择条件依赖运行时堆对象（设备 X18–X22 为 `0x10xxxxxxx` 堆指针，我方 0/1）与
provider 返回容器的深层副作用，无法从 19 页栈快照 + provider payload 重建。

### 42.4 已证伪假设清单（累计）
1. AES-128/256 ECB/CBC/CTR/OFB/CFB、SM4 全模式、ChaCha20、RC4、SM3 流/HMAC/链、
   SHA-1/2/3 计数器、8 类 PRNG、provider 输出作 key、样本字段自派生 key：**>90 万组 0 命中**。
2. 结构合法随机 CT 上服务端：`dup`/`rel` 两模式均 200 + device_id=0（服务端解密校验）。
3. ks 不在任何已捕获缓冲/堆页（pv18 19 页、pv20 6 页、pv16 全部 provider sret/obj/buf）。
4. MemoryAccessMonitor 方案（每帧新分配页，arm 旧页必然 miss）。
5. 设备侧 frida hook 主循环/handler（watchdog 拖死 app，pv21/21b/22/23 连续否证）。
6. provider sret 整段回放、dec 输入串注入、dec 返回容器 16B shared_ptr 形态、heap seed、
   强制跳 `+0xCD50`/`+0xCD4C`：均仍 8/12 或触发异常。
7. dongchedi 同族解法可移植性：cipher BC 字节不在 AwemeCore；opcode 分布完全不同
   （aweme 0xe/0x2d/0xf 主导 vs dongchedi 0x00/0x12/0x27），ISA 语义表不可直接套。

### 42.5 剩余可执行路径
1. **定位 `+0x9880` 的选路判据**：在 `_win_trace` 的 native PC 直方图上逐条反汇编
   （op14 META handler `0x791ACFC`、op45 `0x7921658`、op18 `0x791FE98`），找驱动跳转的
   VM 寄存器槽；已知可疑槽 `0x170b02240`（设备 0x1b vs 我方 0x40e8c）。
2. 补 libc++ string 语义（`0x79FB438` copy-ctor、`0x79FB6B0` assign、`0x79FC1C8`），
   让 VM 能自建信封 std::string（当前 enc arg0 cap=1/len=0，说明构造链断在前序）。
3. 若要继续设备侧：唯一低风险方案是**在 b64enc onEnter 时刻 dump 堆页**
   （已试 6 页无 ks，但未试 653B 容器自身 ptr 页 + PT 报告页 + dec 返回容器页同时抓）；
   地址 `0x78CB4D4`（enc onEnter），容器布局 `+0x08 cap / +0x0c len / +0x10 ptr`。
4. 或采用 dongchedi 的「整 VM + libSystem shims + used-pages 快照」方案：
   需要设备提供 fstart 时刻的**全部已用页**（不止 19 页栈），当前设备侧已关闭。

### 42.6 交付物
- `scripts/medusa_ct_struct.py`：结构合法 CT 生成器（`build_ct` / `build_x_medusa`，selftest 6/6）。
- `scripts/ct_verify.py` + `artifacts/medusa_samples/samples.json`：7 样本 EXACT 验收 harness。
- `scripts/_pv16_real.py` + `scripts/_trace_edges.py` + `artifacts/handler_real_table.json` +
  `artifacts/vm_trace_edges.json`：rehost（8/12）与运行期表/trace。
- `artifacts/mssdk_vm_final_status.json`：机器可读的最终状态。
- 本文档 §1–§42：全部证据链。

## §43 Sem 路径与 thunk2 路径的差异（分叉点再定位）

`scripts/_sem_tail.py`（Sem + ctors 分配变体 + LOOP hook + 写页跟踪，pv16 f1，40M insns）：

- `prov_seq = [p1_256, p2_320, p3_64, p4_32, b64dec, p5_256, b64dec, b64enc]`（8 个，indices 0–7），
  站点仍为 `0x332c / 0x44a0 / 0x7c3c / 0x81ac / 0x851c / 0x85d4 / 0x928c / 0xd608`；
  即 Sem 路径把 b64enc 提前到第 8 个，**跳过 p6_32@0xcd50**。
- LOOP trace 372 条，尾部：`…0xc9ec, 0xca20, 0xca54, 0xca84, 0xcad0, 0xcaf0, 0xcb0c,
  0xd0ec, 0xd164, 0xd18c, 0xd410, 0xd45c, 0xd494, 0xd4cc, 0xd50c, 0xd550, 0xd59c, 0xd5e4,
  0xd608(enc), 0xd634, 0xd658, 0xd6f4, 0xd72c, 0xd758, …, 0xd954(end)`；
  **trace 中不含 0xcd50**。
- `wpages = 8`，信封扫描 `env hits = 0`。
- 结论：Sem 侧的字符串/容器语义使 VM 在 dec#3 之后选择了另一条 successor
  （→ 0xca_xx → 0xd0ec → 0xd608 enc），而不是设备的 0xcd50(p6_32)。
  两种路径最终都调用 enc，但 enc 输入容器为空（`cap=1/len=0`），说明信封构造链在
  **两条路径上都未完成**，缺失环节在 dec#3 前后的字符串/内存组装，而非 enc 本身。

**对 rehost 的含义**：判断分支的输入不是 provider 顺序本身（两个顺序都能到 enc），
而是 dec#3 返回后 VM 内存中的组装状态；`0x9880`（thunk2）与 `0xca_xx`（Sem）是同一
分支问题的两种表现。下一步应统一按「dec#3 之后内存 diff」定位，而不是继续换引擎。

## 44. 收尾补测：std::string ctor 全量追踪（2026-11-17 06:20）

新增脚本 scripts/_str_trace.py（hook trampoline，统计所有 FN_STR_PTRLEN=0x79FB22C / FN_STR_CSTR=0x79FB360 调用并回读构造后的容器头）。

实测（pv16 f1，40M insns，Sem 语义 + provider 回放）：
c=ok prov=7（本次未到 b64enc），
共捕获 25 次 string ctor 调用，**全部 cap=1, len=0**（即 VM 在这些站点用 (ptr, 0) 或空 cstr 构造字符串）。
典型记录：
`
{off: 2860,   fn: 0x79fb22c, this: 0x170b02f00, cap: 1, len: 0}
{off: 11080,  fn: 0x79fb22c, this: 0x170b01f50, cap: 1, len: 0}
{off: 11716,  fn: 0x79fb360, this: 0x170b03140, cap: 1, len: 0}
{off: 53088,  fn: 0x79fb360, this: 0x0,       cap: null, len: null}
`
结论：b64enc 之前 VM 传给 enc 的容器为 cap=1/len=0（§40/§43 已记）不是编码器 bug，而是
**VM 自身在 rehost 状态下就用空载荷构造字符串** —— 缺失的上游数据来自 dec#3(+0x928C) 之后本应
发生的 provider 堆副作用（设备 X18–X22 持有 0x1xxxxxxx 堆对象，我方为 0/1）。
⇒ 与 §42 终局判定一致：CT[608] 需真机运行期 VM 状态（嵌套帧 + provider 堆对象），本次离线纯算不可达。

artifacts：rtifacts/str_trace.json（25 条 ctor 记录）。

## 45. 收尾补测 2：pv18 dec#3 checkpoint 整体恢复（失败，机制说明）

新增脚本 `scripts/_restore18.py`：在 dec#3 调用返回时，把 pv18 第 8 份 snap
（`why=b64dec`，dec#3）的 4 个设备页 + 32 个 VM 寄存器 + PC 槽整体恢复到我们的 rehost，
并把寄存器里的设备堆指针（`0x1307e8110` / `0x10dc5c9b0`）映射成假页、首 8B 写 std::string vtable。

结果：`restored=True`，但紧接着 `rc='fault pc=0x79624c9 Unhandled CPU exception (UC_ERR_EXCEPTION)`，
provider 仍 8 个、env hits=0。两次运行（PC 槽已做 unslide 修正）结果一致。

机制解释：pv18 的 4 页快照覆盖 `[dev_top-0x3000, dev_top+0x1000)`，这段与**我们引擎自身的
native 栈**（trampoline sp≈our_top-0x2100）重叠；整页写回会把引擎的 x29/x30/局部变量一并覆盖，
因此恢复后立刻在无关代码（0x79624c9 位于引擎之外的 AVM 函数）崩溃。
⇒ 该路线需要「仅恢复 VM 栈区间（不含 native 栈）」的脏页级恢复，而现有快照粒度不足。

结论（与 §42 一致）：CT[608] 的离线纯算需要在设备侧按「VM 栈 vs native 栈」分区间抓快照，
或用 dongchedi 式 used-pages 快照 + 整机 libSystem shim 模拟；本次静态/动态组合已到边界。

artifacts：`artifacts/restore18.json`。

## 46. pv24–pv29 阶段：单寄存器分叉判据、seed/注入否证、d1 真实输入（2026-11-17 14:00–15:00）

### 46.1 pv24 used-pages 包（19 stack + 5 heap 页 + 36 provider 边界 payload）
- baseline `--replay none`：`rc=ok providers=8 prefix=8/12`、engine_frames=3、wpages=56、env 0 ⇒ 与 pv16/pv18 相同；`--replay sret` 退化 7/12；boundary 4/6 同地址整页注入同样退化 7/12（注入路线第二次否证）。
- 缺页探针（override `_map_page` 记录堆 [0x100000000,0x400000000) 缺页）：只有 5 页被 fault-in：`0x143526000`(+0x1164)、`0x13fd9c000`(+0x2dd0)、`0x102a88000`(+0x3538)、`0x2879e9000`(+0x360c，runtime code 假阳性)、`0x102acd000`(+0x8b70) ⇒ 缺页不是 8/12 分叉原因。
- 环境坑：**不能设 `UC_IGNORE_REG_BREAK=1`**（会让 baseline 在 `0x791ABB4` 直接 `UC_ERR_ARG`）；unicorn 关于 reg id 0 的 deprecation 只是 warning。

### 46.2 真分叉点：`medusa+0x9904`（op30/sub19）X21 vs X0
- 旧说「+0x9880 分叉」错误：op47 word `0x1622046f` 在 `+0x9880` 后顺序执行到 `+0x9884`，是普通算值 op。
- 实测 VM PC 尾迹：`…+0x9904 → +0xA654 → … → +0xB090…0xB3FC → +0xC1F4` 结束（cleanup 链）。
- op30 handler `0x7920CA4` 语义（capstone）：
  `ldr x0,[x24,w13<<3]; ldr x1,[x24,w14<<3]; sxth x2,w16; cmp x0,x1; csel x0,x2,xzr,eq; add x0,x15,x0,lsl#2; ldr w15,[x0,#4]!; str x0,[x28]`
  ⇒ **条件相对跳转：X[a]==X[b] 则 PC += sign16(off)*4，否则 PC += 4**。
- word `0x8140d4de`：a=21、b=0、off=+0x353 ⇒ 相等时 `0x9908+0x353*4 = 0xA654`（我方走的 cleanup）；**不等时落 `+0x9908`（设备加密链）**。
- 强制实验：VM PC==+0x9904 时把 X21 置 1 ⇒ `rc=ok prov=9`，`prov_seq=[p1,p2,p3,p4,b64dec,p5,b64dec,b64dec,b64enc]`，b64enc 站点 = **+0xD608**（设备 enc653 真实站点）⇒ 分叉后整条加密链可达；但 enc 入参容器仍 `cap=1 len=0`（env 0）。
- 写溯源（provider 8 之后）：**X21 只在 `vmPC=+0x98E8`（pc 0x7922078）写一次，值 = 0**；X0 全程未写（入口起 0）。分叉加载指令 `ldrsw x1,[x2+0x145c]`（native 0x7922074），base = top-0x1B50，target = `top-0x6F4`（pv24 0x16E6DBBBC / pv18 0x16BD83BBC）。
- pv18 设备快照里该 slot 随时间变化：fstart `0x2000000011`（低 i32=17）→ p1_256 `6d2f5468…`（ASCII `m/Th`）→ p3_64 0 → p4_32 `34000000…` → b64dec `23ffffff…` → p6_32 `73020000…`；同区 `_type=1&tma_version_code=17090200` 文本 ⇒ **设备 slot 存的是 VM mix 输出 + 字符串片段**，不是单一标量。⇒ 缺的是 provider/嵌套帧堆副作用，不是某个寄存器初值。

### 46.3 seed / copytrace 实验（否证）
- `_pv24_seed.py`：frame1 入口 walk d1（struct 0x90B + obj 0x60B）→ d1 只 4 个容器（pv24：len 16/941/8/197，ptr 全部 `<unmapped>`）；seed 197 后结果不变（prov=8、fork val 0），且写入页找不到 dec 输出标记 ⇒ provider 走语义重放，输入不被消费。
- `_pv24_seed941.py`：941 容器 `--fill 0x41` / `--from-pv18` 填充，同样不翻 X21。
- `_pv24_copytrace.py`（seed 941=0x41×941）：VM 在 `vmpc=0x2A2C0B34/0B38`（+0x1164/+0x1168）起以 4B 步长反复读 `0x1435268B0..`（外层回 `0x1435268F0`）；写 `0x16E6DBBB8..0x16E6DBBD4`：长度 `0x3AD`(=941) @vmpc+0xBC0、8 个 4B mix 值 @+0x10D8..+0x1104；**seed 与未 seed 的 mix 值不同**（`0x9194FA8B/0xC74541C0` vs `0xA1203A40/0x4A5566CD`）⇒ 串内容确实进 mix，但仍 8/12。

### 46.4 pv27c/pv28/pv29 新采集（P25 格式）：d1 真实输入
- 采集：`capture/vm_pv27c_20261117_143533.jsonl`(7.4KB)、`vm_pv28_…143707.jsonl`(559KB)、`vm_pv29_…143847.jsonl`(615KB)；kinds = ready/installed/frame/d1_str/d1/f28/f28_stack/f28_heap/f28_done(±f29_graph/f29_done)；页表 4KB/页、消息 `send({t:'line',v:'P25 '+JSON})`。
- pv29 fstart：`x1=0x16E9E25A8 x2=0x2B2370E40 x3=0x2B23711D0 x4=0x16E9E25B0 top=0x16E9E42B0`；pv28 fstart `x1=0x1703365A8 … top=0x1703382B0`。d1[0] qword = kh（pv28 0x6AFBF62A、pv29 0x6AFBF68A）。
- **d1 真值**（pv29，pv28 同型）：
  - `[0]` 16B：pv28/pv29 全 0；pv27c = `1974DBF296A831327CC65954B4018932`（随机；唯一每请求变化的二进制输入）
  - `[1]` 480（pv29）/530（pv28）/670（pv27c）chars **请求 query string**：`in_sp_time=1&need_personal_recommend=1&version_code=41.0.0&js_sdk_version=4.33.0.1&tma_jssdk_version=4.33.0.1&app_name=aweme&app_version=41.0.0&is_ios_fold=0&…`（pv27c：`access_key=253cbc0v52933bd400qzbwg0irxc0…`）
  - `[2]` 8B 全 0
  - `[3]` 197 chars url-safe base64 token，解出 146B protobuf（`0a28f127c47195870872e3e2e4f00b9c…`，f1 len=40）；**该 197 串原样出现在 PT protobuf field16（`82 01 c5 01` + 197B）**，即 d1[3] 是 dec#0 输入、也是 PT 内嵌字段。
- struct[1]（`0x10BE5D6A0`）指向 vtable `0x2B235CAF0` 的 vector，12 个指针（`0x10BE5CF80/0x10BE0E400/0x10BE5D590/0x10BE16630/0x10BCC4890/0x10BCC2950/0x10BE5DAC0/…`）⇒ **pv29 页表只覆盖其中 2 个（0x10BE5D000 页）**，其余 `<unmapped>`，仍是缺口。
- `scripts/_pv29_run.py`（新写）：解析 P25 jsonl → fstart+pages+d1_str，63 页按原地址载入后跑 medusa：`rc=ok providers=8 prefix=8/12`、`engine_frames=3 faults=0`、**fork `{off:'0x9904', reg0:0, reg21:0, eq:True}`**、env 0 ⇒ 真实 d1 字符串已在内存也不翻分叉（结论同 46.3）。

### 46.5 当前结论与下一步
- rehost 仍 8/12；分叉判据 = `VM X21 vs X0 @ +0x9904`，设备必需一边非 0；该值来自 provider/嵌套帧堆副作用（X18–X22 堆对象），非 d1 字符串直接。
- 已给 lead 的「合并采集」请求：同一 frame1 内 (1) `+0x9290`/`+0x9904` 刻 regfile 0x100B + x18–x22（最重要）；(2) provider 边界 payload（pv24 式）；(3) b64enc(in) 653B 真信封；(4) d1 4 串页 + vector 12 指针页。
- 文件：`scripts/_pv24_{inject,needs,fork,tail,force,regw,enc,forkval,forkwrite,seed,seed941,seedprobe,copytrace}.py`、`scripts/_pv29_run.py`、`scripts/_doc46.py`；`artifacts/pv24_{none,sret,diff,needs,fork,tail,forkval,forkwrite,copytrace}.json`、`artifacts/pv24_seed*.json`、`artifacts/pv29_run.json`、`artifacts/dec_inputs_pv16.json`。

## 47. fork 公式闭环、强制走设备分支命中 VM 内 SM3、以及 prov=8/9 差异的根因（2026-11-17 18:0x）

### 47.1 fork 判据的精确公式（对 lead 请求的回答）

- 字节码字：`medusa + 0x98E8`，word = `0x97625707`（op=7；op07 = `ldrsw` 族）。
- 语义（反汇编 native handler `0x7921FC8` 的 real 路径）：
  `X14 = base reg idx (29)`、`X15 = dst reg idx (21)`、`imm = sxth(位域 0x145C)`；
  `X21 = sign_extend32( load_int32( X29 + imm ) )`。
- `X29 = stack_top - 0x1B50` ⇒ 绝对地址 = `stack_top - 0x6F4`。
- `X0` 从程序入口起从未被写过（恒 0），所以判据 `+0x9904`（word `0x8140d4de`，op30/sub19）：
  `X21 == X0` → 取 `+0xA654`（cleanup 链）；不等 → fall-through `+0x9908`（设备加密链，最终 p6_32 在嵌套程序
  `0x2A2D74B0`、enc653 在 `+0xD608`）。
- 设备该 slot 的真值（pv45b / pv40 `baseq`）：`int32 = 0xFFFFFF23 = -221`（非 0 ⇒ 设备必走加密链）。

### 47.2 slot 的容器解释（pv45b n=8 / n=9 对照）

- n=8（b64dec#3 之后、fork 前最后一次 provider）：`stack_top-0x700` 处是一个 std::string 头：
  vtable `0x2b2371f38`、cap=0、**len=0xFFFFFF23(-221)**、ptr=0 ⇒ fork 读的就是这个 len 字段（栈上未初始化/半初始化值）。
- n=9（p6_32 边界）：同一容器变成 cap=0x274(628)、len=0x273(627)、ptr=`0x14f0ca2e0` 的真实 627B 字符串；
  同页还有 32B/16B 字符串容器 ⇒ 加密链在 fork 之后才写入这些 scratch 容器。

### 47.3 强制走设备分支后：命中 VM 内的 SM3 常量，并陷入长循环

- `scripts/_pv29_loopana.py`：在 `vmpc_off == 0x98E8`（nprov>=8）时把 slot 写 `0xFFFFFF23`，再逐 VM PC 记录
  `+0x9F00..+0xA700` 的 VM 寄存器与热区（`+0xa3a0..+0xa60c`）访问。
- 结果：`fork_seen = {reg0:0, reg21:0xffffffffffffff23, eq:False, nprov:8}`（翻转成功）；
  之后热区命中 6.8M 次，典型寄存器：`X4=0x79cc4519`、`X5=0x7a879d8a` —— **正是 SM3 的 T0/T1 轮常量**，
  `X6=0xffffffffffffffe0`（-32）等 ⇒ 设备加密链在 VM 字节码里实现的是 **SM3（或 SM3 变体）压缩/扩展循环**。
  但热区一直循环不退出、不产生 provider 调用（缺设备侧前 8 个 provider 的真实产出数据）。
- 结论：fork 公式与设备值已对齐；剩余缺口是「第 1–8 个 provider 的产出内存（sret/容器）」，不是 fork 寄存器。

### 47.4 retract：`prov=9`（含 b64enc@+0xD608）是探针 bug，不是 VM 真实行为

- 探针脚本把 MEM_WRITE hook 命名为 `_w`，覆盖了 `Sem._w(addr,data)`（语义层内存写原语），
  导致 Sem 手写的 string 原语写入被改写 ⇒ 引擎多跑一个 provider（prov=9、frames=4、wpages=14）。
- 对照实验：同一 pv29 数据、hook 改名为 `_hookw` 后，`base/memhook/memhook2/tramponly/both` 五种配置
  **全部 prov=8、frames=3、wpages=28**，与 `_pv29_run.py` 一致。
- 已修复 `_pv29_slotwrite.py` / `_pv29_enc3.py` / `_pv29_enc4.py` 并重跑（slotwrite: prov=8、writes=0）。
  因此此前「cleanup 链尾也会调 b64enc@+0xD608」的结论**作废**：目前没有证据说明该站点在 cleanup 分支可达。

## 48. p6_32 provider 真实语义（native 反汇编）与 pv48「p6_32 in/out 专项」分析（2026-11-17 17:5x）

### 48.1 p6_32 = `optional<std::string>` 拷贝包装器（不是 crypto）

- 入口 `0x79E9F70`（p6_32）：`mov x1,x0; mov x0,x8; b 0x7988400`
  ⇒ 参数搬移后跳到 `0x7988400`；`x0`（原 import 对象）当**源 std::string**，`x8`（sret）当**目的对象**。
- `0x7988400`：`bl 0x79FB438` → `0x79FB3D8` = **std::string 拷贝构造**
  （`[x1+0xc]`=len、`[x1+0x10]`=ptr、`x0` 写 vtable `0x2b2371f38`、cap=len+1、新 malloc + memcpy）；
  随后 `mov w8,#1; strb w8,[x0,#0x18]` = 在对象 `+0x18` 处置 1（engaged 标志）。
- ⇒ **p6_32(x0=std::string obj, x8=sret) = 构造 `optional<std::string>`：拷贝源串 + engaged=1**；
  它**不做任何哈希/加密/派生**，输入 32B 输出仍是同样 32B（cap=33）。
- 含义：设备路径里 p6_32 只是把 VM 已算好的 32 字节「物化成字符串」，真正产生 32B 的计算在 **VM 字节码内**
  （见 §47.3 的 SM3 常量循环），所以 p6_32 的 sret 不是 ks/CT 中间物。

### 48.2 pv48 采集（`capture/vm_pv48_20261117_154439.jsonl`，37 帧）

- 结构：每帧一对 `{tag:'in', f, sret, cap, len, ptr, head}` + `{tag:'out', f, ret, s0, sret}`；
  `in.head` = 入参 std::string 头（vtable/cap/len/ptr）+ 32B payload；`out.sret` = 出参对象的内存 dump（1024B）。
- 统计（`scripts/_pv48_ana.py` → `artifacts/pv48_p6.json`）：
  - in：`cap` 恒 64、`len` 恒 32、每帧 ptr 不同；
  - out：容器 vtable `0x2b2371f38`、`cap=0x21(33)`、`len=0x20(32)`、每帧不同 ptr；`+0x18=1`（engaged）；
  - **仅 4 种不同的 32B 入参**（跨 37 帧）：
    `d654d5c70153a9315f7e858444fcdf62ad6a10adac39b99cf3473c18b7bbe37a`（9 帧）、
    `6e0e0b82b9097774e7245bc1fca60127b86c49f701653e83e64165421ae76465`（11 帧）、
    `8eec87dd59ebfb2b07c6d79e1c448d78f1e93c4ea802c765afc410fbb3809d83`（9 帧）、
    `839107b154967b470abb57f211390d146b3345c43fa53e83351e697124276465`（8 帧）；
  - 这 4 个 32B 值在此前会话采集（pv4 / pv16 等）的 p6_32 obj dump 里**逐字节相同** ⇒
    **跨会话/跨帧稳定的设备级 32 字节常量组**（不是每帧随机数，也不是 CT/ks 片段）。
- 结论：p6_32 换不到新信息；要拿「VM 自建的 32B/653B」必须让 VM 自己跑完加密链（当前强制 fork 后卡在 SM3 循环，
  见 §47.3），或直接抓 **VM 写出的 32B/信封缓冲**（不是 provider sret）。

### 48.3 下一步（给 lead 的精确请求）

1. **pv49**：在 `p6_32`（嵌套程序 0x2A2D74B0 内，设备 npc 0x2AA2D7484）调用**前一刻**，
   dump `[top-0x3000, top+0x1000)` 全部页（含 regfile 的 X29/X30 附近）——即 VM 生成 32B 之后的栈态；
   同时 dump 该 32B 值所在地址（若 VM 写在栈上，应能在页里直接看到这 4 个常量之一）。
2. **fork 后到 p6_32 之间**：在 `+0x9904` 判据 take=（设备路径）之后、`+0xD608` 之前，
   按 0x2000 步长采 3–4 个 VM PC 快照（PC + 32×u64 regfile + `top-0x3000..top+0x1000` 6 页），
   用来和 rehost 的 0xa194..0xa60c 循环逐 PC 对齐，定位循环不退出的条件（`0xa544` 的 `X1` vs `X12`）。
3. 如可行：在 p6_32 入口把 `x8`（sret）指向的 32B 目标也 dump 一次（当前 pv48 的 out 已含容器头，但数据在 ptr 指向的堆块，
   hook 未 follow）。

## 49. fork 判据公式确认、prov=9 误判收回、SM3 循环不退出取证、p6_32 语义与 pv48 常量否证

### 49.1 fork 判据（精确公式，已由 t21g 逐指令确认）
- 分派判据字节码：`medusa + 0x9904`，word `0x8140d4de`（op=30 / sub=19，条件相对跳转）。
- 前面一条 `medusa + 0x98E8`，word `0x97625707`（op=7，纯内存加载）：
  `X[dst=21] = sign_extend32( *(int32*)( X[base=29] + sxth(imm=0x145C) ) )`
- `X29 = top - 0x1B50`（与 pv45b 设备边界 n=8 的 `X29=0x1700ae760=top-0x1B50` 一致）
  => 绝对地址 **`top - 0x6F4`**；`X0` 自程序入口起从未被写，恒 0。
- `+0x9904`：`X21 == X0` -> `PC += 0x353*4 = +0xA654`（cleanup 链）；否则落到 `+0x9908`（设备加密链）。
  ⇒ 判据等价于「`top-0x6F4` 处的 int32 是否为 0」。

### 49.2 pv45b 设备真值（n=8 / n=9 边界）
- n=8（b64dec#3 之后）：`top-0x6F4` 的 int32 = `0xFFFFFF23`（-221）；该处正是 `top-0x700` 开始的
  std::string 对象的 `len` 字段（vtable `0x2b2371f38`、cap=0、ptr=0，未初始化/残留栈内容）。
- n=9（p6_32 边界）：同一对象被写成真实字符串：cap=`0x274`(628)、len=`0x273`(627)、
  ptr=`0x14f0ca2e0`；邻域另出现 32B / 16B 字符串容器。
  ⇒ 设备走加密链只因该 4 字节非 0；rehost 的内存该处为 0（采集页清零），故走 cleanup。

### 49.3 「prov=9 / b64enc@+0xD608 可达」是探针 bug，收回
- 现象：`_pv29_run.py` 稳定 `prov=8`，而 `_pv29_slotwrite.py` / `_pv29_enc3.py` / `_pv29_enc4.py`
  在同一 capture 上稳定 `prov=9`（第 9 个 = b64enc@+0xD608）。
- 根因：探针类把 `UC_HOOK_MEM_WRITE` 回调命名为 `_w`，**覆盖了语义层 `Sem._w(self, addr, data)`
  （`scripts/mssdk_vm_sem.py:85`）**；该方法被 `_str_fill`（:98-104）与 `_sem_call` 的 FN_MEMCPY
  （:157-165）调用，于是 Sem 的字符串/内存写被探针回调顶替（写入丢失/参数错位），引擎多跑一个 provider。
- 证据：`class A` 仅定义 `_w(6 参)`（不注册 hook）⇒ prov=9；改名 `_hookw` ⇒ prov=8；
  覆盖 `__init__/_vmaddr/_tramp` 均不影响（全 8）。
- 处置：三脚本已把 `_w` 改名 `_hookw`，重跑均 `prov=8 prefix=8`；**此前「cleanup 链尾也调
  b64enc@+0xD608」的结论作废**，目前没有任何证据表明 cleanup 分支能到 +0xD608。
- 教训：探针类中 hook 方法名不得与基类 API 冲突（定义前先 grep 基类方法名）。

### 49.4 强制 fork 后进入的 SM3 压缩/扩展循环（`_pv29_loopana.py`）
- 注入 `0xFFFFFF23` 到 `top-0x6F4` 后：`fork_seen={reg0:0, reg21:0xffffffffffffff23, eq:False, nprov:8}`，
  12M 条 VM 指令内热区 `+0xa3a0..+0xa60c` 命中 6,826,100 次，**不产生任何 provider 调用/信封**。
- 热区寄存器（60 条快照全部相同）：`X4=0x79cc4519`、`X5=0x7a879d8a` = **SM3 轮常量 T0/T1**；
  `X6=-0x20`、`X7=0x10`；`X11..X15 = 0x3b8d5998/0x3b8d59a0/0x3b8d59b0/0x3b8d59d0/0x3b8d59f8`
  （我方 Sem 伪造堆上的相邻指针）；`X21=0xffffffffffffff23`（注入值仍存活）。
- 结构：`+0xa194..+0xa1f0` 为循环头（连续 4 条 op7 ldrsw + op14 ALU 混合 + op0 位运算族），
  `+0xa520..+0xa548` 为循环尾（op14 sub=61 ×4 + op2 + 判定 + op18）；
  整个 `+0xA300..+0xA700` **只有一条向后条件分支**：
  `0xa544 op=30 sub=19 word=0x45fc4de a=1 b=12 imm=-237 take=0xa194 fall=0xa54c`。
- ⇒ 循环判据 = `X1` vs `X12`；X1 恒 0、X12 恒指向伪造堆 `0x3b8d59a0`，且 60 条快照完全不变
  ⇒ **循环在 `0xa3a0` 处没有推进任何寄存器状态**，即循环条件输入来自我方伪造堆（非设备真堆
  `0x1xxxxxxx`），这是「rehost 不退出」的直接原因；缺的仍是前 8 个 provider 的真实产出/堆对象。

### 49.5 p6_32 native 语义 = optional<string> 拷贝包装（反汇编确认）
- 入口 `0x79E9F70`：`mov x1,x0; mov x0,x8; b 0x7988400`（源 = 原 import 对象当 std::string，目的 = sret）。
- `0x7988400`：`bl 0x79FB438; mov w8,#1; strb w8,[x0,#0x18]; ret`。
- `0x79FB438 -> 0x79FB3D8` 是 std::string 拷贝构造（vtable `0x32371f38`、`ldr w20,[x1,#0xc]`=len、
  `ldr x1,[x1,#0x10]`=ptr、malloc + memcpy、`stp w(len+1),w(len),[x19,#8]`、`str xzr,[x19,#0x10]`）。
- ⇒ **p6_32 只把输入 32B 字符串拷贝到 sret 并置 `+0x18` engaged=1（构造 optional<std::string>），
  不做哈希/加密/派生**；真正的 32B 计算在 VM 字节码内（§49.4 的 SM3 区），p6_32 的 sret 不是 ks/CT 中间物。

### 49.6 pv48 四常量（p6_32 的 4 种 32B 入参）：跨会话稳定、非静态、非 native_cfg 哈希
- pv48（`capture/vm_pv48_20261117_154439.jsonl`，95,904B，81 条消息，37 in/out 配对）：
  in 恒 cap=64/len=32；out 恒 `vtable=0x2b2371f38 cap=33 len=32`、`+0x18=1`，out dump `0x2c..0x104`（216B）
  37 帧逐字节相同（tail_const=True）。
- 37 帧仅 4 种 32B 入参（按帧分组）：
  - G1 `d654d5c70153a9315f7e858444fcdf62ad6a10adac39b99cf3473c18b7bbe37a`（9 帧）
  - G2 `6e0e0b82b9097774e7245bc1fca60127b86c49f701653e83e64165421ae76465`（11 帧）
  - G3 `8eec87dd59ebfb2b07c6d79e1c448d78f1e93c4ea802c765afc410fbb3809d83`（9 帧）
  - G4 `839107b154967b470abb57f211390d146b3345c43fa53e83351e697124276465`（8 帧）
- 否证：① AwemeCore 全文件 mmap 搜前 16B ⇒ 0 命中（非静态字节）；② native_cfg
  dec1(146B)/dec2(260B)/dec3(32B) 1~3 元拼接的 sha256/sm3/md5 全排列 ⇒ 0 匹配；
  ③ pv27c/pv28/pv29 d1 字符串哈希 ⇒ 0 匹配；④ pv4/pv16 旧采集的 p6_32 obj dump 中同样出现
  ⇒ 设备级稳定常量组、运行期计算，来源仍未知。

### 49.7 下一步（设备侧请求，最小化）
- pv49：在 p6_32（嵌套程序 0x2A2D74B0 内，npc 0x2AA2D7484）**调用前一刻** dump
  `[top-0x3000, top+0x1000)` 全部页 + 32×u64 regfile；
- 另在 fork 后至 p6_32 之间按 VM PC 步长采 3–4 个快照（PC + 32×u64 regfile + 6 页），
  用于与 rehost `0xa194..0xa60c` 逐 PC 对齐，定位 `X11..X15` 指针区在设备上的真实内容。

## 50. envelope 布局定案：20 + 2 + 2 + 2 + 606 + 21（pv52/pv53b）

**结论（byte-exact，lead 采集 + 我方复核）**

```
envelope(653) = hdr20(20) ‖ var2(2) ‖ flags=0102(2) ‖ x(2) ‖ CTbody(606) ‖ T21(21)
```

- `hdr20 = 5×LE32(kh) XOR KS20`（KS20 见 §1）。
- `x = env[24:26]` 独立 2B、随机化、**不在** `s700` 缓冲内（pv53b 样本 `d220`；226 语料样本 x=493a/5091/41ce/6b79/88c3/6985 等）。
- `CTbody(606) ‖ T21(21) = 627B` = VM 内 `top-0x700` 的 `s700` std::string 缓冲。
- pv53b：`env[26:653] == s700(627B)` byte-exact（核对 True）；`env[26:632]==s700[0:606]`（CT 体）、`env[632:653]==s700[606:627]`（T21）。
- pv52：s700 尾 19B == 同帧 envelope#0 的 `T21[2:21]`（lead 已验）。
- 此前「24B 头 + CT(608) + T21」的 608 布局作废；`ks = CTbody ^ PT[:606]` 才是正确口径（长度 606）。

**语料重新校验（226 信封，606 口径）**：受约束位置只有 body 内 4 处 ——
`body[0] ∈ {0x92,0x93}`、`body[5] ∈ {0x01,0x11}`、`body[7] ∈ 0x10..0x1f`、`body[8] ∈ {0x18,0x19}`；
其余位置全随机。等价于 ks 在同一位置的固定 bit（因 PT 头常量）。

## 51. p6 时刻 s700 vs b64enc 时刻 s700：仅 110 个单 bit 差分

pv53b 同帧两时刻对比（脚本：内联 python，落盘 `artifacts/pv53b_analysis.json`）：

- p6 onEnter 时刻的 `s700`（`cd` 记录，627B）与 b64enc(in) 时刻的 `s700`（`encmix.slots.s700_d`，627B）
  **只有 110 个字节不同，且每个差异都是精确 1 bit 翻转**（XOR ∈ {0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80}），
  位置集中在 `0..236`（如 `0:92->93`、`1:0a->4a`、`4:7d->7f`、`6:a8->ac`、`8:18->19`），`T21(21B)` 两时刻完全相同。
- 与 pv53b 全部 47 个 envelope body(606B) 比对：**最近的就是同帧 envelope#0，差 110B**；第二近 618B、其余 619–621B。
- ⇒ 解释：**CT 体在 p6 之前就已经（基本）完成**，p6→enc 之间只是少量 bit 级补丁（形态与 ASCII 数字/小整数字段微变一致）。
  也就是说「ks 的 XOR 应用」发生在 **fork 之后、p6_32 之前的 VM 代码里**（§47.4 的 SM3 常量循环区），
  p6_32（optional<string> 拷贝）与 b64enc 只是收尾/编码。
- 交叉证据：同 session 内 26 个 envelope 两两 body 差 598–606B、bit 差 2368–2483 bits ⇒ **ks 是 per-frame 随机**；
  因此「p6 时刻已 ≈ 最终 CT」不能用跨帧 ks 相同解释，只能用「同帧内 ks 已应用 + PT 少量改动」解释。

## 52. 32B 摘要（s2140 / p6_32 入参）与 ks/PT/CT 的关系：全部否证

已测（每帧 p6_32 的 32B，pv16 f1..f4 = G4/G1/G2/G2）：

- `digest == sm3/sha256(ks/CTbody/PT[:606]/PT[:1024]/x/T21/hdr20/627B 缓冲/各 provider in 缓冲)` ⇒ 全 False；
  `digest in ks` ⇒ -1；`digest in s700` ⇒ -1。
- **SM3/SHA256 计数器流**（key ∈ {digest, digest+var2, var2+digest, digest+kh, kh+digest, digest+KS20, KS20+digest, digest+cfg1/2/3}；
  counter 模式 be/le 8B、be4/le4、1B；前缀/后缀；HMAC-SM3；ctr 从 0/1 起）⇒ 与 606B ks 全不匹配。
- **SM3 链**：`ks 32B 块 == SM3(seed)`、`SM3(前块)`、`SM3(D||i)`、`SM3(i||D)`、`SM3(D+D)` ⇒ 全不匹配。
- **SM3 压缩函数（IV=digest）CTR 模式**（自实现 cf()，已用 sm3('abc') 官方向量自检）⇒ 0 命中。
- **小组合**：`SM3(a||b)`（a,b ∈ {digest,var2,x,hdr20,KS20,cfg1..3}）vs ks[:32] ⇒ 0 命中。
- `pv16` 四帧 **PT 原文前 606B 完全相同**（bitdiff=0），但 digest 不同（f1/f2/f3|f4），ks 也不同 ⇒ digest 不是 PT 的函数；
  且 f3 与 f4 digest 相同而 ks 不同 ⇒ digest 与 ks 不是一对一绑定。
- 结论：s2140 32B 目前**既不是** ks 的 hash/子串，也不是 ks 的种子（至少不在上述标准构造里）；p6_32 反汇编（§48）已证它只做
  `std::string` 拷贝 + `+0x18=1`（optional<string>），不做密码学，故它是「VM 已算好的某个 32B 值」的物化。

## 53. 下一发设备采集请求（pv54）

目标：把「PT → CT 的 XOR 应用时刻」钉死，并尝试直接拿到 606B ks。

1. **同一帧、全部 12 个 provider 边界各 dump 一次 `s700`（627B）+ `s2140`（32B）**（cap/len/ptr + 数据）。
   预期能看出 s700 在哪个边界从「PT 形态（0a102d4b…开头）」变成「CT 形态（92/93 开头）」；
   若某边界前=PT、后=CT，则该边界区间内发生 ks XOR，且 `ks = s700_after XOR s700_before`（606B 直接可得）。
2. 若上一步找到「前=PT」的边界：请在同一帧把 **`s700` 的 ptr 指向的 4KB 页** dump 一次（确认 PT 全貌）；
   如需 PT 原文，另把 b64enc 时刻 `s700` 之外的 PT 缓冲地址指出来更好（VM 里 PT 可能就在 s700 原地）。
3. （可选、低风险）在 `b64dec#3(nprov=7) → p6_32(nprov=9)` 窗口内对 `s700` 页做 **MemoryAccessMonitor**，
   只记录 write 的 `{pc, offset, size, value}`，上限 200 条 —— 直接拿到写 CT 体的 native PC/调用者。
4. 若窗口内崩溃风险高，退化为：只在 `p6_32 onEnter` 与 `b64enc onEnter` 各 dump 一次 `s700` 页（2 页，安全）。

## §54 CT body head 的结构约束（226 语料 + 26 同会话信封 + 8 条 ks 交叉验证）

### 54.1 布局复核对齐
- envelope 653B = `hdr20(20)+var2(2)+0102(2)+x(2)+body(606)+T21(21)`。
- s700 缓冲 627B = `body(606)+T21(21)`（pv53b `env[26:]==s700` byte-exact）。
- 另一等价切分：`s700 = [head9][CT597][T21(21)]`（9+597+21=627）——见 54.3。

### 54.2 body 头部逐 bit 掩码（fixed-bit mask，`ct[2+i]`）
| byte | mask | 含义 | 取值 |
|---|---|---|---|
| body[0] | 0xfe | 仅 bit0 自由 | {0x92,0x93} |
| body[1..3] | 0x00 | 全自由 | 均匀 |
| body[4] | 0x80 | bit7 固定=0 | 0x00..0x7f 均匀 |
| body[5] | 0xef | 仅 bit4 自由 | {0x01,0x11} |
| body[6] | 0x00 | 全自由 | 均匀 |
| body[7] | 0xf0 | 高 nibble 固定=1 | 0x10..0x1f |
| body[8] | 0xfe | 仅 bit0 自由 | {0x18,0x19} |
| body[9..605] | 0x00 | 全自由 | 均匀（熵 ~7.6+） |

- **合计 7+1+7+4+7 = 26 个结构 bit**，全部落在 body[0..8]（9 字节）。
- 226 语料、pv52 单会话 26 信封、8 条 ks 三套数据**结论完全一致** ⇒ 结构位与会话/帧无关。
- 自由位独立性检验：`body[0]&1 / body[5]>>4 / body[8]&1` 联合 16 组计数 9..25（226/16≈14），**无相关**；与 kh/var2/x 的任意 bit 也无相关（此前 §47 已测）。

### 54.3 两种解释（未定）
1. **9 字节明文头**：`s700 = head9(结构) + CT597 + T21(21)`，即 606B 区间的前 9B 不属于密文。此时真 CT 为 597B，ks 长度也应为 597（此前 606 口径需修正）。
2. **keystream 头部结构**：ks 前 9B 含 26 个固定 bit（因 PT 前 16B 恒定，CT 结构位 ≡ ks 结构位），keystream 生成器先写结构头再输出随机流。
- 支持 (2) 的观察：pv53b p6 时刻缓冲与最终 body 只差 **110 个单 bit 翻转** ⇒ 头部结构在 p6 前已存在，且 p6→enc 的变化只发生在若干 bit。
- 反对 (2)：8 条 ks 的 head 家族（ks[0]∈{0x98,0x99}、ks[5]∈{0xcb,0xdb}、ks[7]∈0x65..0x6a、ks[8]∈{0x14,0x15}）与「26 bit 结构」一一对应，若 keystream 有结构，则与「其余 597B 均匀随机」的强烈对比需要解释。

### 54.4 已排除
- SM3/SHA256 计数器流、分块链、CFB 反馈（prev=ct/pt/ks）、HMAC-SM3（key=digest/var2/kh/cfg）、`SM3(a||b)` 全排列小截断、AES-128/256 全模式、ChaCha20、SM4-ECB 首块 14k×7.3k 组合、`SM3(627B/body/T21/PT 前缀后缀)` → **全部 0 命中**。
- s2140 32B 摘要 ≠ 任何上述 hash；s700 内不含 hdr20/KS20 重复。

### 54.5 下一步（已向 lead 提）
- pv57：对 s700 页在 **dec#3(n=8) → p6(n=9) 窗口** 做 MemoryAccessMonitor 写入监控（只记 PC/offset/size，≤200 条），定位「写 606B（或 597B）体」的 native PC；若为 memcpy 则同时打印源指针并 dump 源 4KB 页（= keystream 或 CT 源缓冲）。
- 同时：p6 前一次性 dump `s700.head16`（便于确认结构位是否在 p6 前已由生成器写入）。

### 54.6 交付物
- `artifacts/mssdk_ct_structure.json`：掩码表、联合分布、结论。
- `artifacts/ks_fixedbits.json`：8 条 ks 逐 bit 固定位（70 bit，其中 26 与结构位重合）。


---

## §55  同帧 (PT,CT) 落地 + CT body 头部 26 结构 bit（2026-11-17 19:0x）

### 55.1  pv56：第一条同帧 (PT, CT) 真样本，ks606 成立

| 项 | 值 |
|---|---|
| capture | `capture/vm_pv56_20261117_185240.jsonl` (13,074B, 34 条) |
| bundle | `artifacts/vm_pv56/bundle.json`；`pt1024.bin`(1024B) / `s700_627.bin`(627B) / `ks606.bin`(606B) |
| PT 命中 | `pt_hit addr=0x107944802`，head `0a102d4b4fca49750d433fb5ae2c226dcc56 100a 18b2d7a1900b 2204 31313238…` |
| CT body (n=9, p6_32 边界) | s700 len=627 head `920a267f6301c1101810c21071bb363e…`；`ct606 = s700[0:606]` |
| T21 | `00d95a61b8b198ae637818fff87765fff87765f16c`（= s700[606:627]，21B） |
| ks606 | `ct606 ⊕ pt[:606]` head `981a0b342ccb88651553fda5df971453…` |

- ks 样本集扩到 **8 条**：pv10_f1、pv11_f1、pv14_f1、pv16_f1..f4、pv56。全部 606B，head 家族：
  `98f0b54b06cb9865…` / `9857636629cb266614…` / `99e0544309dbdd6b…` / `99cbc3864acbc660…` /
  `980ac32d3ccbf060…` / `99de0e2771db2f67…` / `985d683648dbc368…` / `981a0b342ccb8865…`
  ⇒ pv56 候选 ks 与被验证样本同族（byte0∈{98,99}、byte5∈{cb,db}、byte8∈{14,15}）。
- pv56 `slots` 序列（n=1..20，每帧 12 步）：n=7,8 时 slot 容器 `{cap:0, len:-221, ptr:0}`（= fork 未初始化态）；
  **n=9 (p6_32) 时 `{vt:0x2b2371f38, cap:628, len:627, ptr:0x12b239540}`** —— 627B 缓冲在 n=8→n=9 之间一次到位；
  n=10 (b64enc) 同 ptr/len；n=4,5,6 是 52B ASCII 缓冲；n=11 全 0。与 pv54/pv52/pv53b 的结论一致。

### 55.2  226 语料 + 8 条 ks：固定位收敛到 **26 bit，全在 CT body 前 9 字节**

对 226 信封（`artifacts/medusa_env_corpus.json`）逐 byte 统计固定位掩码（`body[i] = env.ct[2+i]`）：

| body[] | free-bit mask | 取值 | 计数 |
|---|---|---|---|
| byte0 | `0x01`（仅 bit0 自由） | {0x92,0x93} | 114 / 112 |
| byte1 | `0xff` | 149 种 | — |
| byte2 | `0xff` | 153 种 | — |
| byte3 | `0xff` | 147 种 | — |
| byte4 | `0x7f`（bit7 固定 0） | 104 种 | — |
| byte5 | `0x10`（仅 bit4 自由） | {0x01,0x11} | 115 / 111 |
| byte6 | `0xff` | 153 种 | — |
| byte7 | `0x0f`（高 nibble 固定 1） | 0x10..0x1f | 16 种 |
| byte8 | `0x01`（仅 bit0 自由） | {0x18,0x19} | 127 / 99 |
| byte9..605 | `0x00` | 全自由 | — |

合计固定 bit = 7+1+7+4+7 = **26**。8 条 ks 的「远端 44 个固定 bit」= 606×8/2^8≈38 的随机期望 ⇒ 丢弃。

**p6 时刻 s700 也带同样结构头**（pv50/51/52/53b/pv56 五个会话的 `cd.s700` / `s700_627.bin`）：
byte0 恒 0x92、byte5 恒 0x01、byte8 恒 0x18、byte7 高 nibble=1、byte4 bit7=0
⇒ 结构头在 p6_32 之前就已写入，p6→enc 只是 110–126 个单 bit 补丁（pv52 126、pv53b 110）。

**自由位独立性**：`(body0&1, body5>>4, body8&1)` 联合 16 组计数 9..25（期望 226/16≈14）；
与 kh / var2 / x 的任意 bit / nibble 联合分布均接近满集合 ⇒ **26 结构位与这三者无关**。
pv52 单会话 26 帧逐帧表（同一页 `body0/4/5/7/8` 自由位）显示自由位逐帧随机（如 b7 低 nibble 取 1..15）。

### 55.3  两种解释（未定）

1. **明文头**：`s700 = head9(结构) + CT597 + T21(21)`（9+597+21=627）⇒ 真 CT 597B、ks 也应为 597B，头部 9B 是明文结构（但其中 byte1/2/3/6 全随机，不像纯 header —— 权重下调）。
2. **keystream 固定前缀**：keystream 前 9B 自带 26 固定 bit（因 PT 前 16B 恒定，CT 结构位 ≡ ks 结构位）⇒ 生成器先写结构头再输出随机流。
   - 支持：8 条 ks head 与 26 bit 一一对应；p6 时刻已带同样头（尚未完成 patch）。
   - 反对：其余 597B 熵均匀，keystream 有结构头需要额外解释。

无论哪种，**p6 之前 CT 主体已生成**，p6_32（optional<string> 拷贝）与 b64enc（base64）只是收尾；
keystream 从未以独立缓冲出现在 47 个 capture 中（`ks606`/`ks[9:]`/`body606` 搜索 0 命中）。

### 55.4  已排除（累计，全部 0 命中）

SM3/SHA256 计数器流（key = digest/var2/kh/cfg 全组合）、SM3 分块链、CFB 反馈（prev=ct/pt/ks 块）、
HMAC-SM3、`SM3(a||b)` 小截断全排列、AES-128/256 全模式、ChaCha20、SM4-ECB 首块 14,285 key × 7,311 iv、
`SM3/SHA256(627B/body/T21/PT 前缀后缀)`；s2140 32B ≠ 上述任何 hash；s700 内不含 hdr20/KS20 重复；
provider sret 输出（pv24 复核）多为指针表（p1/p2/p4/p6 各帧逐字节相同）⇒ 不含 ks 本体。

### 55.5  dongchedi 同族对照（`projects/dongchedi/docs/MEDUSA_HELIOS.md`，只读）

- 布局/hdr20/T21 与我们一致；但其 CT 体**同样没有纯算公式**（明写「真变换 = ② e2e」、禁穷举 AES@key20），
  其 613/613 是 unicorn 全 VM 模拟；可复用结论止于布局/hdr20/T21。
- 其已纯算的同族部件：Medusa f14 = `SM3(query)[0:6]`；Helios digest32 = `AES-128-OFB(ascii(key), ascii(iv), PKCS7("{kh}-{did}-{aid}"))`
  —— 两者都**不是**我们的 606B CT 体。

### 55.6  pv57 采集请求（已发 lead）

**hook libSystem `memcpy`/`memmove`（或 0x7C09CBC），过滤 size ∈ [560,700]，仅 frame1 的 n==8(dec#3 onLeave)→n==9(p6_32 onEnter) 窗口，
记录 `{src,dst,n,hex(src[0:64]),hex(dst[0:64])}` ≤100 条。**
若命中：`src` = 未打补丁的 CT 源 或 keystream 源（后者直接得 ks）。
次选：MemoryAccessMonitor 只挂 s700 的 4KB 页（窗口 <2s），记 write 的 pc/offset/size ≤200 条；
再次选：std::string 拷贝构造（0x79FB3D8/0x79FB438 路径）的 (src ptr, len)。

### 55.7  本轮产物

- `artifacts/ks_fixedbits.json`（8 条 ks 逐 bit 固定位，70 项含 26 结构 + 44 噪声）
- `artifacts/mssdk_ct_structure.json`（226 语料掩码表 + 独立性 + 结论）
- `artifacts/vm_pv56/{bundle.json,pt1024.bin,s700_627.bin,ks606.bin}`
- `scripts/_doc54.py`（§54）、`scripts/_doc55.py`（本节）

---

## §56 pv57d/pv58：memcpy 探针结论 —— 627B 缓冲不是 memcpy 产物，是 VM 就地 store 写入
> 本节对应 lead 的 pv57d（`capture/vm_pv57d_20261117_193139.jsonl`）与 pv58（`capture/vm_pv58_20261117_193351.jsonl`），以及我方对 PT protobuf 有效长度的重算。

### 56.1 pv57d：libSystem memcpy 挂死，改用 AwemeCore 内部 memcpy 0x7C09CBC
- 本机魔改 frida 上 `Module.getGlobalExportByName("memcpy")` 返回 `0x1dbab0820`，attach 后**永久无事件**（钩子把 app 挂住）⇒ 改挂 AwemeCore 内部实现 `+0x7C09CBC`（`b` 跳表入口，pv57d 实测可用）+ string ctor `0x79FB3D8/0x79FB438`。
- arm 窗口 = `n==8(b64dec enter)` → `n==9(p6_32 enter)`，boot 延迟 200ms；frame1. 窗口内 6 条 `mc`（size ∈ 560..700）：

| # | size | src | dst | head |
|---|------|-----|-----|------|
| 1 | 662 | 0x119674000 | 0x106bbaec5 | `ec9dbd4e03310cc7…` |
| 2 | 671 | 0x11e6175e0 | 0x106bbaec2 | `1abac5fa8675b736…` |
| 3 | **596** | 0x11a388600 | 0x11efec400 | `0a102d4b4fca4975…` = **PT report 明文头** |
| 4 | 574 | 0x11fe6faa8 | 0x11fe6f4d0 | `TTMonitor\|trackService:status:extra:` |
| 5 | 690 | 0x16c3c0ab8 | 0x1191a5dcc | `[2026-11-17 -8.0 03:…` log 行 |
| 6 | 616 | 0x11a24e200 | 0x11a239c00 | `0000…` 二进制 |

- 窗口内 14 条 ctor：`x1=0x16be47848` 源容器 `cap=0x21,len=0x20,ptr=0x11edd2ec0`（内容 `381f37b2 02000000…`）；`x1=0x16be47ac0` 源容器 `cap=0x40,len=0x24,ptr=0x121039bc0`（`307c307c30…` = ASCII `0\|0\|0\|…`）。
- **窗口内没有 627B memcpy、没有 len=627 的 ctor**；钩子后 app 全程存活（`mc` 累计 244,615、frames 63）。

### 56.2 pv58：s700 在 p6_32 入口时已是 CT 形态，且没有任何 memcpy 的 dst 落在 s700
- `s700_p6`（p6_32 enter）：`cap=628, len=627, ptr=0x119b3cb40`，容器头 `381f37b2…74020000 73020000 40cbb31901000000`，数据头 `921570734b014417184d74f074ef8c2c…`（0x92 开头，CT 形态）。
- `s700_enc`（b64enc enter）：同 ptr/len，数据头 `925550f34901441f180d547074ef8c24…`，与 p6 为**单 bit 级差异**（与 pv54 的 110 单 bit 一致）。
- 窗口内只有 2 条 mc（596B PT 拷贝 + 616B 二进制），**没有任何 mc 的 dst 落在 s700 区域**。
- **推论**：CT body 由 VM 的 store 循环**就地写进** malloc 出的 627B 缓冲，不存在「未打补丁的 CT 源」外部缓冲；memcpy 路线到此结束。

### 56.3 PT protobuf 有效长度重算 = 595/596/597
- 逐字段贪婪解析（遇 0 结束）：`pv10_f1=595`、`pv11_f1=596`、`pv14_f1=597`、`pv16_f1..f4=597`、`pv56=596`。
- 与「body606 减 9 = 597」精确吻合 ⇒ 见 §57 的 H-aligned 假设。

---

## §57 H-aligned 布局假设：`body606 = head9(结构头) + ct597`，ks 为 597B 随机流
> 由 226 信封语料 + 8 条同帧 (PT,CT) 样本的 offset/固定位扫描得出；这是对「606B 全密文」读法的修正。

### 57.1 226 语料：CT body 前 9 字节带 26 个结构 bit，其余 597B 全自由
- 逐 byte 固定位掩码（`ct[2+i]` = body[i]）：

| body 字节 | 固定掩码 | 说明 |
|-----------|----------|------|
| 0 | `0xfe` | 仅 bit0 自由；取值 {0x92,0x93}（114/112） |
| 1,2,3 | `0x00` | 全自由（149/153/147 个不同值） |
| 4 | `0x80` | bit7 固定 0 |
| 5 | `0xef` | 仅 bit4 自由；取值 {0x01,0x11}（115/111） |
| 6 | `0x00` | 全自由（153 值） |
| 7 | `0xf0` | 高 nibble 固定 = 1；取值 0x10..0x1f（16 值） |
| 8 | `0xfe` | 仅 bit0 自由；取值 {0x18,0x19}（127/99） |
| 9..605 | `0x00` | 全自由、熵均匀 |

- ⇒ **26 个结构 bit 全部集中在前 9 字节**（7+1+7+4+7）。`body[597:606]`（尾部 9 字节）掩码全 0（144–160 个不同值）⇒ 结构头在**头**不在尾。
- 头 9 字节的自由位与 `kh`/`var2`/`x` 任意 bit **无相关**（联合 8 组计数 23..41，均匀；匹配率扫描 0 命中）。
- p6 时刻 s700 缓冲（5 会话）也带同样的头结构（`b0=0x92`、`b5=0x01`、`b8=0x18`、`b7 高 nibble=1`）⇒ 结构头在 p6_32 之前已写入，p6→enc 只做单 bit 补丁（`b0: 0x92→0x93` 属该补丁）。

### 57.2 offset 扫描（8 样本）：o=9 时固定位退化到随机水平、头 9 字节为 0
- 定义 `ks_o = body[o:] ^ pt[0:606-o]`，统计逐 bit「8 样本全同」的位数（随机期望 ≈37）：

| o | fixed bits | 其中头 9 字节 |
|---|-----------|----------------|
| 0 | **70** | **26** |
| 1..8 | 43–61 | 递减 |
| **9** | **44** | **0** |
| 10 | 32 | 0 |
| 11 | 31 | 0 |
| 12 | 27 | 0 |

- ⇒ `body606 = [9 字节结构头][597 字节密文区]` 是与数据最自洽的读法（606 = 9 + 597；PT protobuf 有效长度 595–597）。
- 此前「ks 头部 26 结构 bit」实际是**这 9 字节头**带来的，不是 keystream 结构。

### 57.3 ks597 样本集（8 条）
| 样本 | head9 | ks597 head（前 24 hex） |
|------|--------|------------------------|
| pv10_f1 | `92e098004901d11019` | `2a5e20b5a9c6d526ba2a4d7a` |
| pv11_f1 | `92474e2d66016f1319` | `48ab4fc8f4e5986bf7a35b52` |
| pv14_f1 | `93f079084611941e19` | `c5dcfdcbcde33aa10355c2e8` |
| pv16_f1 | `93dbeecd05018f1518` | `92403ccca760db2148b684b1` |
| pv16_f2 | `921aee667301b91519` | `119868801ce62e7dd9729a31` |
| pv16_f3 | `93ce236c3e11661218` | `7947167dd4691c3980acc8d4` |
| pv16_f4 | `924d457d07118a1d19` | `aff0e18f99966a7fbdcb4dc9` |
| pv56 | `920a267f6301c11018` | `1ad23d3af4fc779857e3dad2` |

- 8 条 ks597 的每字节取值集合几乎满（byte0: {17,26,42,72,121,146,175,197}；byte1: {64,71,94,152,171,210,220,240}…）⇒ **597B 区无任何固定位/结构约束**，是纯密文/随机流。
- 新样本集落盘 `artifacts/ks597_samples.json`。

### 57.4 ks597 上的再否证（0 命中）
- SM3-CTR：seed ∈ {pv16 digest `839107b1…276465`、其反序、digest 前后 16B XOR}；计数器模式 be8/le8/be4/le4/1B ⇒ 全不匹配。
- `SM3/SHA256(dec1/dec2/dec3 一切拼接与 hex 形态)` vs `ks597[:32]` ⇒ 0 命中。
- 早前 ks606 口径下的否定结论（AES/SM4/ChaCha/SM3 流/计数器链/CFB 反馈等）在 ks597 口径下仍需重跑（已完成核心几类，全否）。

### 57.5 下一步（pv59 采集请求，已发给 lead）
- 目标：抓「XOR 之前的 keystream 中间态」。做法：hook 分配器 `AwemeCore+0x7C67684`（string ctor 内部调用的 malloc/池分配桩），只记 `size ∈ [600,700]` 的调用与返回指针；拿到 s700 早期 ptr 后每 ~1–2ms 采样 628B、共 ≤30 次，直到 p6_32 入口。
- 判据：若某次采样里出现 PT 明文头 `0a102d4b4fca49750d` ⇒ 该缓冲是 PT 副本；若与 p6 时刻 s700 呈非扩散差异 ⇒ 抓到 pre-XOR/ks 态，回算 `ks = pre ^ pt` 并验证 8 样本家族。
- 若 30 次采样都已是 CT 形态 ⇒ 写 ks 与 XOR 是同一条 store 序列、无中间态，据此收口并写入最终未解清单。

### 57.6 产物
- `artifacts/ks597_samples.json`（8 条 ks597 样本 head/tail）
- `artifacts/mssdk_ct_structure.json`（26-bit 掩码表，§54）
- 本文档 §56/§57

## §60 p6→enc 二次加工 = 前 240 字节上的定位置换 bit 掩码（跨会话结构确认）

### 60.1 量化结果（pv67 / pv68 / pv53b 三会话）
- 翻转数：`pv67 ndiff=113`、`pv68 ndiff=108`、`pv53b ndiff=110`。
- **位置上界**：三会话全部翻转位置 `<= 239`，即 `s700[0:240)`；`s700[240:627]` 在 p6 与 enc 两时刻**逐字节完全相同**。
- 每个翻转位置**恰好 1 bit**（`bitcount==1` 严格成立；无多位翻转）。
- 方向：`pv67` 0→1 = 59 / 1→0 = 54；`pv68` 64 / 44（双向，非单调 OR/AND 掩码）。
- 前 240 字节 popcount：`pv67` 964→969、`pv68` 922→942。

### 60.2 bit 索引 = 位置模 8 的固定置换（决定性）
对每个翻转位置 i（byte offset），翻转发生在 bit `PERM[i % 8]`，其中

```
PERM = [0, 6, 5, 7, 1, 4, 2, 3]
```

pv67 与 pv68 **零例外**（脚本 `_p6enc_masks.py` 扩展校验 `bit_index_equals_perm_posmod8 = True`）。
⇒ 这不是数据依赖的随机 XOR，而是**按 8 位像素平面错排的 bit 级补丁**：第 i 字节只在 `bit PERM[i%8]` 上被改写。

### 60.3 跨会话结构成分
- 位置重叠：`pv67∩pv68 = 50`（随机期望 ≈ 113*108/627 ≈ 19.5，显著偏高）；两会话共同位置 50 个，并集 201 个，全部 `< 240`。
- 说明：**(a) 作用域固定 = 前 240 字节；(b) 具体位置有会话相关性（约 40% 固定成分 + 其余随数据变）**。

### 60.4 排除项
- **不是 PT 差分**：翻转位置与 PT（pv67 `cin len=595`，实际捕获 256B）对齐后，仅 76/109 落在可打印 ASCII、15 个数字字符；53 处 p6/enc 对应字节 XOR 后非可打印；`p6^enc` 与 PT 各偏移（0..9、±9）比对均 234–237/240 不匹配。
- **不是 digest 的 bit 展开**：pv53b digest `df598d0c…07d220`，翻转位置与 digest bit（LSB / MSB 两种读法）匹配 67/110、50/110，接近随机期望 ~55/110。
- **不是 var2/x/hdr20/T21 的 bit 复制**：把 `T21`/`var2`/`x`/`hdr20` 按 LSB/MSB 展开成 240-bit 序列与掩码比对，命中 106–130/240（随机水平）。
- **不是 PT 数字递增**（若为 ASCII 数字 +1，翻转应为 `bit0 = 0x01`，实际 bit 索引取 0..7 全部值）。

### 60.5 与其它事实的拼接
- `s700 = [9B head][597B ct][21B T21]`（§59）；`env653 = hdr20+var2+0102+x+body606+T21(21)`。
- p6→enc 只改 `s700[0:240)` ⇒ 覆盖 `head9`（byte 0..8）+ `ct[0:231]`。
- pv68 `616` = `p6 s700[9:625]` 冻结拷贝；enc 时刻 616 仍等于 p6 的 s700[9:625] ⇒ **616 副本在 patch 之前生成**，最终信封用的是 patch 后的 s700。
- 因此加密链顺序（实测）：`写 s700(pt 区) → 生成 616 副本(=pre-patch CT) → patch s700[0:240) bit 掩码 → p6_32/b64enc 收尾 → env653`。
- 与 §47 的 VM 热区（SM3 T0/T1 常量循环，`0xa544` 唯一后向分支）衔接：该循环很可能就是产生这 240×8 = 1920 bit 掩码的地方（循环判据 X1 vs X12 = 我方伪造堆指针，故 rehost 不退出）。

### 60.6 结论
- p6 时刻 `s700` 已是 CT 主体（除前 240 字节的 bit 掩码）；
- 二次加工 = **240 位置的 bit 补丁，bit 索引由 `i % 8` 经 PERM 置换决定**，作用域跨会话固定、掩码内容随会话变（约 110 个 bit）；
- ks 主体在 p6 之前生成（§54/§55/§59），掩码层是独立的最后一步。

### 60.7 下一步采集请求（给设备侧）
1. 同一帧内 dump `s700` 在 3 个时刻：`c1c4 len=627 onLeave`（刚建）、`p6_32 enter`、`b64enc enter`（现有能力）；
2. 窗口内新增一次 **t=616 拷贝时刻** 的 s700 dump（在 `0x79FB1C4` 未命中 616 后的 provider 边界均可）；
3. 若能看到「pre-patch → patch 后」两个完整快照，则 patch 掩码 M 可直接求得；M 的 240 个 bit 若与某 40 字节材料（T21/x/var2/digest）对应，即可定位掩码生成式；
4. 设备侧可选：hook `0x79FB1C4` 之后再 hook 一次 `0x79FB1C4`（len=627 第二次出现）比对。

### 60.8 产物
- `artifacts/p6enc_flip_structure.json`：`perm`、两会话 `n_flips/max_pos/all_single_bit/bit_index_equals_perm_posmod8/up/down`、`pair_overlap`、`common_positions`(50)、`union`(201)。
- `scripts/_p6enc_masks.py`（三会话掩码计算）、`scripts/_pv68_frozen.py`、`scripts/_pv68_slices.py`。

### 60.9 掩码的「散列位场」视角（本轮新增）
把 s700[0:240) 视为「每个字节只有 1 个活跃位（bit `PERM[i % 8]`）的 240 位场」：
- `field_p6`（pv67）`16e46d4918104b1367011a050deb0577eb8c426fdd011c32f64fd24cb386`
- `field_enc`（pv67）`7f9e1cce4042f7627c877074542b80ea5ea134ea912555619a26f57113a8`
- `field_p6`（pv68）`060a303f95f758238852d5e7b919d8e1a6974c5a046743c0c14520ca05cc`
- `field_enc`（pv68）`7c7f2afbbca488fe6e4ba90edd293b288fa7e94489ee00a0d1872a1ef74b`
- 增量（patch 掩码 30 字节）：pv67 `697a71875852bc711b866a7159c0859db52d76854c2449536c69273da02e`、pv68 `7a751ac42953d0dde6197ce96430e3c92930a51e8d89436010c20ad4f287`。

### 60.10 该 30 字节掩码的否证清单（全部 0 命中）
1. 不等于 `SM3/SHA256/SHA1/MD5( body_p6 / body_enc / head9 / T21 / s700_p6 / s700_enc / env653 / body+t21 / t21+body / head9+body+t21 )` 的 head30 / tail30 / bitrev-head30；
2. 不在同帧任何 snap 数据里出现（direct / reverse 全文搜 0 命中）；
3. 不等于 s700 自身任何 30 字节切片（p6/enc 全偏移扫描 0 命中）；
4. 240 位置上的活跃位与「其余 7 位奇偶」无关（`act==par_rest` 116/240、127/240、122/240、112/240 ≈ 随机 120）。

### 60.11 结构性解释（当前最强假设）
- 240 = 8 × 30：前 240 字节很可能是 **8 个位平面 × 30 字节**的错排写入区（每个占位只携带 1 bit，bit 索引由 `PERM[i % 8]` 决定）。
- p6 快照停在「8 个位平面里已有 7 个落盘、最后 1 个位平面尚未写完」的中间态；enc 快照是补完后的终态 ⇒ **p6→enc 的 ~110 bit 差异是「最后一个位平面写入」的自然产物，不是额外加密步骤**。
- 若成立，则前 240 字节在终态仍是「错排位平面」布局，真实 CT 需要按 `PERM` 做一次位-反错排才还原（这是纯离线可做的变换，值得先用 pv56 的已知 (PT,CT) 验证）。
- 与 §47 热区的 SM3 常量循环、§57 的 `body[0:9]` 结构头并不冲突：位平面区很可能就是 ks 生成器对前 240 字节的输出布局。

### 60.12 下一步（离线优先，不需要设备）
1. 用 pv56 已知同帧 (pt597, ct597) 检验：把 `ct597[0:240)` 按 `PERM` 反错排（或按位平面重组）后 XOR pt，看 ks 是否出现结构/是否与其它帧家族一致；
2. 对 pv10/pv11/pv14/pv16 的 8 条 ks597 同法检验（若反错排后 ks 结构消失或变干净，则布局假设成立）；
3. 若成立，则「ks 生成式」问题缩小为「240 字节错排区 + 357 字节常规区」两段式，可分别攻击。

### 60.13 head9 结构位与末次补丁位的关系（本轮新增）
- head9（s700[0:9]）跨 226 语料 + 8 会话的稳定掩码：`b0 free=0x01`、`b1/b2/b3 free=0xff`、`b4 free=0x7f`、`b5 free=0x10`、`b6 free=0xff`、`b7 free=0x0f`、`b8 free=0x01` ⇒ 结构位 26 个。
- p6→enc 补丁在 head9 内的位置（pv67：i=0,3,5,6；pv68：i=1,3,4,5,8）**全部落在 `PERM[i%8]` 这一位上**，与 60.2 的置换一致。
- 关键对应：**末次补丁 = 每个字节只落 1 bit，且落点由 `PERM[i%8]` 唯一决定；而 head9 的「结构位」正是那些不被末次补丁触碰的位**（例：b0 只有 bit0 被触碰，其余 7 位恒为 `0x92` 的固定模式；b5 只有 bit4 被触碰，其余恒 `0x01`/`0x11` 模式；b8 只有 bit0 被触碰）。
- ⇒ head9 是「提前写好的结构头 + 每字节 1 个由末次补丁写入的动态位」，**不是**随机密文。

### 60.14 末次补丁掩码（30 字节散列位场）与所有候选材料的比对（0 命中）
- pv67 mask30 = `697a71875852bc711b866a7159c0859db52d76854c2449536c69273da02e`
- pv68 mask30 = `7a751ac42953d0dde6197ce96430e3c92930a51e8d89436010c20ad4f287`
- 测试：与 `SM3/SHA256/SHA1/MD5(body_p6/body_enc/head9/T21/s700_p6/s700_enc/env653/body+t21/t21+body/head9+body+t21)` 的 head30/tail30/bitrev-head30 比对；同帧 snap 数据全文搜（direct/reverse）；s700 自身任意 30B 切片；与「其余 7 位奇偶」的关系 ⇒ 全部 0 命中 / 随机水平（116,127,122,112 /240 ≈ 随机 120）。
- 自指校验假设（tag = hash(去掉 tag 位的 material)）也测了 `enc_zero/p6_zero/enc_body_zero/p6_body_zero/env_zero` × 4 种 hash × 5 种 bit 读法 ⇒ 0 命中（`artifacts/p6enc_tag_check.json`）。

### 60.15 下一步（给设备侧的精确请求）
1. **busy-loop 轮询快照**（优先）：arm=`n==8`（b64dec#3 enter）后每 ~50µs `readByteArray(s700ptr, 627)` 一次，直到 `n==10`（b64enc enter），最多 60 条；只有这一条路能看到「末次补丁的写入顺序/中间态」（MAN 会卡死 VM 已证）。
2. **窗口内 dispatch trace**：arm=`n==9`（p6_32 enter）→ disarm=`n==10`（b64enc enter），attach dispatch tail `BASE+0x791D36C` 只在这个窗口挂（pv21 的整程挂死是全域开销，短窗口可试；若卡死立刻放弃），记录 `vmpc_off` 序列（≤2000 条）⇒ 定位「写第一段 240 字节」的 VM 偏移。
3. 同帧 dump `616` 缓冲在 p6 与 enc 两个时刻（已证 616 = pre-patch s700[9:625] 冻结拷贝，可作 pre-patch 参考）。
4. 若 1/2 成功，则可在静态侧把对应 VM 偏移的程序段反编译，找 `PERM` 置换与 30 字节散列位场的生成逻辑。


## §61 设备侧动态观察能力边界（收口）与字段级未解清单

### 61.1 结论
- **x-medusa CT body `ct597 = s700[9:606]` 的 keystream 生成式未解**（字段级）。
- 除此之外，x-medusa 全链路其余部件均已达「可复现/可解释」：信封布局、hdr20/KS20、var2/flags/x、T21、head9 结构位、p6_32 语义、616 冻结视图、p6→enc 位平面收尾、8 条 ground-truth ks597、长度谱系。
- 判据不变：只有拿到真 `ks597` 生成式（或等价离线可复算物）才能产出与真机一致的 CT；结构合法随机 CT 已被服务端拒绝（HTTP/3 200 + 100B `device_id:0`）。

### 61.2 时间线实测（pv69 `_ts`）
`fstart .9506 → cout616 .9511 → cout627 .9518 → poll_start .9524 → p6_32 .9552 → poll_stop .9555 → b64enc .9557`
⇒ **dec#3(provider 8) → p6_32(provider 9) 的真实窗口只有 2.8 ms**；此前「330ms」的说法是 send/bridge 阻塞造成的假象，已被否定。

### 61.3 设备侧动态观察路线汇总（全部判死）
| 路线 | 结果 |
|---|---|
| dispatch / handler hook（0x791D36C / handler bank） | app 秒崩（handler bank 自改写、br x15） |
| MemoryAccessMonitor 单次 | 只 1 命中，`from` 落在系统库区间（0x1919xxxxx） |
| MemoryAccessMonitor re-arm | `enable()` 自身耗 0.6s，VM 停住不再前进 |
| libSystem memcpy/memmove hook | attach 后永久挂死（魔改 frida 已知限制） |
| AwemeCore 内部 memcpy `0x7C09CBC` / string ctor 窗口 | 只有 `n=596` 的 PT report 拷贝，**无 627B 拷贝** |
| busy-loop 定时器（setInterval/setTimeout）轮询 | 窗口 2.8ms，JS 调度粒度不够，`samples=0` |
| 硬件观察点 `Thread.setHardwareWatchpoint` | 本机魔改 frida JS 层不暴露（`Object.getOwnPropertyNames(Thread)` 仅 length/name/prototype/_backtrace/sleep/backtrace） |

### 61.4 已排除的 ks 生成假设（累计）
- 标准对称密码：AES-128/192/256（ECB/CBC/CTR/OFB/CFB）、SM4（全模式）、ChaCha20/Salsa20、RC4 —— 累计 >140 万组合 0 命中。
- 哈希流/链：SM3/SHA256/SHA1/MD5 计数器流、分块链、CFB 反馈、HMAC-SM3、`SM3(a||b)` 全排列、SM3 压缩函数 custom-chaining（IV=digest 等）—— 0 命中。
- 材料派生：provider sret 输出（p1/p2/p3/p4/p5/p6 均为指针表/容器头，不是 ks）、cfg dec1/dec2/dec3、KS20、kh/var2/x/hdr20/T21、d1 字符串、627B/608B/616B 缓冲、digest32 —— 全部与 ks597/CT 无 hash/子串/异或关系。
- ks 从未以独立缓冲形式出现在 47 个 capture 中的任何位置（hex 全串搜索 0 命中）。
- `s700`（627B）是空缓冲 memset 后由 **VM store 就地写满**：`std::string(const char*,len)` 在 nprov=8 窗口分配 609/617/628 三个空串（x1=0 即 memset 形态），无 memcpy 源。

### 61.5 仍可继续的重工程路线（本次未做）
1. 自建带 HWBP 的 coreservd/gum（重编译 frida agent）→ 在 dec#3→p6 窗口做写指令级观察（抓 store PC/寄存器/值）。
2. 本机原生线程采样器（pthread + NativeCallback 在 2.8ms 窗口内高频采样 s700 页）→ 成功率与稳定性未知。
3. 静态全量 ISA 语义恢复：用已恢复的 op handler store 语义（§57 与 `artifacts/medusa_handler_stores.json`）反虚拟化 medusa `+0x928C..+0xD608`（4319 words），在 Python 里直接执行 VM 程序 → 若语义完整，可离线算出 ct597。

### 61.6 产物
- `artifacts/mssdk_vm_final_status.json`（本节机器可读版：verdict / layout / 未解字段 / 动态边界 / patch 规律 / next_if_continue）
- `artifacts/p6enc_flip_structure.json`、`artifacts/ks597_samples.json`、`artifacts/p6enc_mask_material.json`、`artifacts/p6enc_unscramble.json`、`artifacts/medusa_ct_loop_scan.json`
- 脚本：`scripts/_p6enc_masks.py`、`_ks_sweep2.py`、`_pv68_frozen.py`、`_pv68_slices.py`、`_medusa_ct_loop_scan.py`、`_doc60.py`/`_doc60c.py`、`_doc61.py`
