# VM#0 链 CFF 去平坦化（task-132）

- 材料：`projects/soda_music/ipa/SchubertAppStore_21.3.0`
- 脚本：`projects/soda_music/scripts/vm0_cff_devirt_2130.py`（`--all`）
- 产物：`devirt/vm1_2130/vm0_cff_blocks.json`（去平坦化控制流/状态映射/块摘要）、`vm0_cff_annotations.json`（兴趣点注解）、`vm0_cff_<base>.txt`（按函数边界的反汇编）

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **CFF 结构完全解出**：`vm0_b`（0x10CEC3FF0 所在函数，体 0x10CEC3C14–0x10CEC4230）dispatcher=**0x10CEC3C94**，**12 个状态常量 → 10 个基本块**（完整映射见 §1）；`vm0_c` dispatcher=**0x10CEC2744**（2 状态 + 13 块经 `b` 到达）；`vm0_a` dispatcher=**0x10CEC2A80**（3 状态匹配，其余待补）；`0x10CEC47F0` hub=0x10CEC48C0/0x10CEC49D4 | 实证 |
| 2 | **状态常量恢复**：prologue 里 `mov/movk` 配对给出寄存器形态状态常量（w13=0xC9AD0F31、w12=0xC54FCC91、w11=0xBF81143E、w23=0xABBF865F、w19=0xA23D7F4C、w21=0x88EEDFE、w22=0x864D14B4、w26=0x851AD70A、w27=0xA8D625FA、w28=0xB4BF217B 等），dispatcher 内联常量（0xCC416FB4、0xFB27DF92、0x546DC340、0x4B206817、0xCE6F0610…）共 12 状态全映射 | 实证 |
| 3 | **vm0_b 的块语义**：10 个块中 4 个块含调用：`0x10CD56674`（串工具，2 块）、`0x10CD43A00`（2 块）、**块 0x10CEC3E8C（30 insns）= 序列化核心**：`bl 0x10EA7EDCC(stub) / 0x10CD8532C / 0x10CD45AD4 / **0x10CEC4618** / **0x10CDD46A8**`，并访问栈 `[sp,#0x1c/0x60/0x8]`；其余块为状态/分支/成员访问 | 实证 |
| 4 | **关键否定**：在这些 CFF 函数（含恢复出的全部块）内：
  (a) **未出现 VM#1 输出读取**（无 `x11-0x120/-0x118` 类偏移、无 q1 指针解引用）；
  (b) **无 hex/base64 编码调用**（无 adrp+add 指向 hex 表 0x10EAA4150×/ base64 charset 0x10EAA4071×）；
  (c) **无 hash/AES 调用**（无 0x10CD465BC/0x10CD46618、无 AES S-box 引用；仅 XOR 0x10CD43B1C 在 vm0_c 出现） | 实证（否定） |
| 5 | ⇒ **trio 编码不在 vm0_c/b/a 三函数内**；新发现的高概率位置：**0x10CEC4618**（vm0_b 序列化块内调用的内部助手）与 **0x10CDD46A8**（序列化族）；另需追 vm0_c 的**上层调用者**（BL 扫描无直接 caller ⇒ 间接注册）与「谁把值写进 header 槽/回写 q1 缓冲 140B」 | 实证 + 推理 |
| 6 | **np205/np207 真值验证**：gorgon 20B tail / helios 36B / medusa 的字节**不在**镜像与这些函数常量中（搜索无命中）；且这些 CFF 函数不读取 VM 输出 ⇒ trio 计算层在更外层。| 实证 |

---

## 1. vm0_b 完整去平坦化（dispatcher 0x10CEC3C94 → 12 状态/10 块）

| 状态常量 | 目标块 | 块摘要 |
| --- | --- | --- |
| 0x864D14B4 / 0xCE6F0610 | 0x10CEC3C94（自身） | 默认/自环 |
| 0x851AD70A | 0x10CEC3DE8（11 insns） | `bl 0x10CD56674`（str 工具） |
| 0x889EEDFE | 0x10CEC3E14（4） | 访问 `[sp,#0x10]` |
| 0xA23D7F4C | 0x10CEC3E24（13） | `bl 0x10CD56674; bl 0x10CD43A00` |
| **0xABBF865F** | **0x10CEC3E8C（30）** | **序列化核心**：`stub; 0x10CD8532C; 0x10CD45AD4; **0x10CEC4618**; **0x10CDD46A8**`，栈 `[0x1c/0x60/0x8]` |
| 0xB4BF217B | 0x10CEC3F04（11） | `bl 0x10CD43A00` |
| 0xBF81143E | 0x10CEC3F30（7） | 栈 `[-0x60,0x10]` |
| 0xC9AD0F31 | 0x10CEC3F80（3） | 空块（转状态） |
| 0x4B206817 | 0x10CEC3F8C（8） | 栈 `[-0x60,-0x6c,0x20]` |
| 0xCC416FB4 / 0xFB27DF92 / 0x15F8ABCD / 0x27D26D72 / 0x311B77F2 / 0x38AD3492 / 0x3BF9827E / 0x446F832F / 0x5185ED8D / 0x602BE100 / 0x74687665 / 0x7CF2AC8E / 0x7D30E501 | 0x10CEC4034/4044/406C/4084/40BC/40DC/40F8/4104/4150/417C/41C0 等 | 内联常量分支块（字符串/配置取值、`[sp,#0x1c/0x20]`、`-0x60` 局部） |

> 伪代码（vm0_b）：
> ```
> str = config_string();             // 状态块 0x10CEC3DE8/E24 → 0x10CD56674/0x10CD43A00
> obj  = serialize_init(...);        // 0x10CEC3E8C → 0x10CDD46A8 + 0x10CEC4618
> ... 各配置项分支取值（0x10F51xxxx 静态字符串 / [sp+0x1c] 长度）
> return obj;                        // 0x10CEC420C: ldr x0,[sp,#0x10]; epilogue
> ```

## 2. vm0_c（dispatcher 0x10CEC2744）

- 状态：`0x588`→自环（0x10CEC2744）、`0xB1`→0x10CEC27BC；另经 `b` 到达 0x10CEC254C/25CC/25D8/25E4/25EC/270C/2720/2734/2844/2874（13 块）。
- 已知调用：仅 **0x10CD43B1C（XOR 解密）**（0x10CEC2824）；全局访问 0x115DD6290/298/2A0；字符串 0x1109BE6A4/6B2。
- 结构 = "惰性 XOR 解密 + 一次性初始化"（与 cff_a/cff_b 同款）；非 trio。

## 3. vm0_a（dispatcher 0x10CEC2A80）与 serializer 0x10CEC47F0

- vm0_a：dispatcher 匹配 3 状态（0xB88048FB/0x6FECBAB3/0x27E91758 → 均指向 hub 块 0x10CEC2A80，块 19 insns 访问 `[x29-0x60/-0x68/-0x78]`），另有块 0x10CEC2EB0/3058/32A4；完整状态表需补充解析（dispatcher 有寄存器比较 + 内联常量混合）。
- serializer 0x10CEC47F0：hub 0x10CEC48C0，块 0x10CEC49D4 调 `0x10CD854E0`；其余块待补。

## 4. 关键行为标注（任务 ①②③）

| 项 | 结果 |
| --- | --- |
| ① 读取 VM#1 输出（frame/q1） | **未发现**：这些 CFF 块无 `ldr [x11-0x120]`/q1 指针类型访问；与 np205/np207「VM 输出在 frame，native 段改 q1 140B」一致——读取发生在**其它函数** |
| ② hex/base64 编码调用 | **未发现**：块内 adrp+add 目标无 hex 表（0x10EAA4150 等）与 base64 charset（0x10EAA4071 等） |
| ③ hash/AES/混洗 | **未发现**（无 SHA 常量函数调用、无 AES S-box 引用）；仅 vm0_c 的 XOR 0x10CD43B1C |

## 5. np205/np207 真值对拍

- gorgon 20B tail（n=1 `0e7d7f59…`、n=2 `f7669d1b…`；np207 `a12c6ba3…`/`f44952be…`）、helios 36B、medusa 均**不在镜像二进制**（grep 无命中）——符合"运行期计算"。
- 这些 CFF 函数不读 VM 输出 ⇒ **计算层在更外层**（TTNet 管线 / VM#0 上层 handler / worker 主体）。

## 6. 下一步（精确锚点）

1. **0x10CEC4618**（vm0_b 序列化块调用）：反汇编它（可能是 20B/26B 组装助手）。
2. **0x10CDD46A8**（序列化族）：确认是否写 header 槽/值缓冲。
3. **vm0_c 上层调用者**：BL 扫描无 caller ⇒ 找 8B 指针注册（函数指针表）或 VM#0 dispatch 表项（state+offset 编码）。
4. **140B q1 写入者**：np207 post 差异 140B；在 VM 返回后的 native 链中搜索对 q1 指针（out[1]）的写。
5. 补充 vm0_a/serializer 的 dispatcher 全状态解析（当前解析器对寄存器-比较混合模式不完整）。

## 7. 复现命令

```powershell
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm0_cff_devirt_2130.py --all
```

产物：`devirt/vm1_2130/vm0_cff_blocks.json`、`vm0_cff_annotations.json`、`vm0_cff_<base>.txt`

## 8. 纯 Python 三头生成器（当前进度）

已确认格式：gorgon = `84 04` + 2B 变体 + 2B 0 + 20B tail(hex 共 52)；helios = base64(36B)；medusa = base64(4B LE ts + 938B)；x-argus = base64(LE32 khronos)。
**未定**：tail/36B 的输入拼接与 hash 算法（本层不含 crypto，需 §6 的 0x10CEC4618/serializer/外层链）。
