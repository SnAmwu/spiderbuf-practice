# 签名 VM 程序 0x11097CA30 去虚拟化（task-136）

- 材料：`projects/soda_music/ipa/SchubertAppStore_21.3.0`（程序静态 VA=0x11097CA30）、np205/np207/np219 真机捕获
- 脚本：`projects/soda_music/scripts/pure_signer_vm_2130.py`（`--info/--asm/--decode/--run`）
- 产物：`devirt/vm1_2130/signer_prog_2130.disasm.txt`（5600 条 VM 汇编）、`signer_prog_2130.json`（元数据/host-call 表/帧写布局）

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **程序边界与规模**：程序区 ≈ **5376 words（0x5400B）**，之后为数据区（0x110A1E30 起，opA 分布突变/出现 (0,18) 交替数据形态）；首字节 `c1fe1bb6 924740ee…` 与真机 np219 `progHex` 逐字节一致 | 实证 |
| 2 | **签名调用只执行 43 个程序字**：np219 回放（2071 native insns → VM 返回 handler）中，程序区被读取的字 idx = **0..20 + 28..49**（跳过 21–27，疑分支跳过）⇒ 签名路径极短（86 个 VM op），其余程序区未被该调用执行（子程序/数据） | 实证（trace reads） |
| 3 | **程序内无 hash 常量**：SHA1（0x5A827999/0x6ED9EBA1/0x8F1BBCDC/0xCA62C1D6/0x67452301）、SHA256（0x6A09E667/0x428A2F98）、MD5（0xD76AA478）、CRC32（0xEDB88320）在程序区 **0 命中** ⇒ **哈希不在 VM 字节码内** | 实证 |
| 4 | **host-call 机制已定位**（VM→native 间接调用）：
  `0x10CD7B36C ldr x8,[sp,#0x30]; ldr x8,[x8]  ; x8 = out[0]（host 函数指针）`
  `ldr x9,[sp,#0x20]; ldr x0,[x9]             ; x0 = 保存的缓冲/上下文`
  `stp x7,x5,[sp,#8]; str x3,[sp]; **blr x8**; ldp x3,x7,[sp]; …`
  np219：out[0] runtime=0x10F1E7C48 → static **0x10CDE7C48**（dispatch thunk：`mov x2,x0; adrp x8,0x110869000+0x300; mov x0,x1; br x2`）
  ⇒ VM 通过 **out 结构 q0 回调** 调用 native | 实证 |
| 5 | **实际执行的 host 目标（static）**：**0x10CDA5A74**（0x13E7CCEE metadata-thunk 族，`ldp x4,x8,[x0]; … br x4`）与 **0x10CDB0048**（函数区 0x10CDB0000：读 sp 参数、调用 0x10CE38BC0/0x10CE38C3C（CFString/格式化/拷贝/append 包装：0x10E5A051C、0x10CD4A3F0、0x10CDDF748）与 0x10CE38ED0（位域格式化：`ldr w20,[x0]; and w1,w20,#0x1f; ubfx …; 0x10CE38FC4`），返回状态码 -0x12C/-0x134/-0x12D）⇒ host 层做**字符串/状态/编码类工作** | 实证 |
| 6 | **帧写布局**：200 次写 / 74 地址 = 6 个 cluster（35/2/23/9/3/2 地址，范围 0x16EB735F0–0x16EB76EF0），全部为 **VM 帧/寄存器文件 + 少量 out/回调指针槽**；**无 20B/32B/36B 连续摘要缓冲** ⇒ VM 不直接产出 trio 摘要 | 实证 |
| 7 | **编码（hex/base64）不在 VM 内**：执行路径仅 86 op、无字节循环；程序区无 hex/base64 字符表引用；hex/base64 必在 native host 链完成 | 实证 + 推理 |

---

## 1. VM 汇编产物

`devirt/vm1_2130/signer_prog_2130.disasm.txt`（5600 行）逐字给出：
```
<va> w<idx> <word> opA=<n>(<handler 语义分类> h=<handler VA>) opB=<n>(…) A B C imm
```
- opcode 语义映射来自 `opcode_semantics.json`（task-123 全解：94 handler/147 槽）；
- 程序区 5376 words 全部解码（后续为数据区，脚本中标注 data_region_va=0x110A1E30）。

## 2. 控制流（trace 实证）

- 执行字序列：`0 → 20`，随后跳到 `28 → 49`（21–27 未执行，被某分支跳过）；共 43 字 / 86 op；
- 无 BL、无 heap 读；只写 VM 帧（200 次/74 地址，6 cluster）；
- final regs（np219）：`x2=0x250`、`x22=0x7C00467`、`x27=0x1F`、`x28=frame base`、`lr=opaque`。

## 3. host-call 表（实证）

| 项 | 值 |
| --- | --- |
| blr 点（static） | **0x10CD7B384**（handler block 0x10CD7B36C，位于 VM 引擎 0x10CD7B300 段） |
| 调用源 | `x8 = *(out)`（out[0] 回调指针，np219 runtime 0x10F1E7C48 / static 0x10CDE7C48） |
| 参数 | `x0 = *(saved buf)`；`x3/x5/x7` 现场保存/恢复（说明 host 函数接收 VM 寄存器上下文） |
| 实际 host 目标 #1 | **0x10CDA5A74**（metadata-thunk 族，tag 0x13E7CCEE） |
| 实际 host 目标 #2 | **0x10CDB0048**（0x10CDB0000 函数：调 0x10CE38BC0/0x10CE38C3C/0x10CE38ED0；返回状态码） |
| 语义 | 0x10CE38BC0/C3C = CFString 构造 + memcpy(0x10CD4A3F0) + append(0x10CDDF748) 包装；0x10CE38ED0 = 位域/编码格式化（`and #0x1f`, `ubfx #0x10,#5`, 0x10CE38FC4） |

⇒ **gen_all 等 VM 内回调即走此机制**（与 lead 帧链 0x10CD7B388→wrapper 一致：该 handler 就是 host-call 点）。

## 4. 算法判定与后续

- **VM 字节码不做 hash/hex/base64**（无常量、无循环、执行仅 86 op、帧写无摘要缓冲）；
- trio 的摘要/编码由 **native host 链**完成；重点方向：
  1. **0x10CDB0000 函数族**（host 目标 #2）：追 0x10CE38BC0/C3C/ED0 的下游（0x10CE38CC8、0x10E5A051C、0x10CD4A3F0、0x10CDDF748、0x10CE38FC4）；
  2. **0x10CDA5xxx thunk 族**（host 目标 #1）：其 tag 0x13E7CCEE 指向的 vtable 目标；
  3. 在 replays 上 hook host-call（blr 0x10CD7B384）记录 **x0/x3/x5/x7 参数**并在 host 目标入口 dump 参数/返回 → 直接得到 hash 输入缓冲与输出长度；
  4. 结合 np205/np207/np219 真值（gorgon 20B tail / helios 36B）对拍 host 输出。
- 验证计划：先 hook host-call 抓参数（运行期最小动作，不改状态），得输入域后对 native 函数做 unicorn 回放（同 VM 方法），最终给纯 Python。

## 5. 复现命令

```powershell
# 元数据/host-call 表
.\.venv\Scripts\python.exe projects\soda_music\scripts\pure_signer_vm_2130.py --info
# VM 汇编（5600 words）
.\.venv\Scripts\python.exe projects\soda_music\scripts\pure_signer_vm_2130.py --asm
# 解码前 N words
.\.venv\Scripts\python.exe projects\soda_music\scripts\pure_signer_vm_2130.py --decode N=64
```

产物：`devirt/vm1_2130/signer_prog_2130.disasm.txt`、`signer_prog_2130.json`

---

## 6. 未解 / 下一步

1. host-call 参数（x0/x3/x5/x7）与返回值的运行期抓取（blr 0x10CD7B384 hook）；
2. 0x10CDB0000/0x10CE38xxx native 链算法还原（CFString/格式化/可能 hash 包装）；
3. 0x10CDA5A74 thunk 的 vtable 目标；
4. 程序区 5376 words 的其余部分用途（子程序/数据表/多入口）与 21–27 字分支条件。
