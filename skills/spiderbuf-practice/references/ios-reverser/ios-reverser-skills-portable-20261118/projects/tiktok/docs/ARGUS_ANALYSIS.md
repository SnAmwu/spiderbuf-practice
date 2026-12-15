# X-Argus 离线静态分析（资产清单 / 结构结论 / 未决点 / 下一步实验）

> 范围：**纯离线**，零设备、零 SSH/VNC/MCP/Frida。全部结论来自磁盘材料（文档 + artifacts + scripts + binary_analysis）。
> 证据纪律：每条结论标注 **[实锤]**(有逐字节/指令级/多会话复验证据) / **[推断]**(结构性推断，未独立验证) / **[未定]**(无证据或证据冲突)。
> 分级沿用 `docs/SIGNATURE_LINEAGE.md`：**①=可纯算（逐字节验证）**；**②=含随机/会话源，结构钉死但成分须同族捕获**。
>
> **2026-10-15 勘正**：正文（含下面的任务书勘正）若仍写 count→210/226/242，或把 wvar 写成未定，以附录 A 与 `scripts/tk_argus_pure_final.py` 为准。长度族 210/226/242B 由会话累积态决定，count 三档律已作废；`wvar = LE(rand#2)[2:4]`。这是给定会话材料的重装。从 (url, body, khronos) 纯算未成立。
>
> ⚠️ **任务书基线勘正**：任务书所记「X-Argus = 210 字节 token / 同输入每次全随机 / 零恒定字节 / VM 内手写密码」
> 是本项目 2026-10-09 的**首轮观察稿**（`docs/VM_PROGRESS.md:11`），已被 R42-R78 逐轮证据**部分推翻**：
> - 「210B」只是 **count=12 那一族**的长度；同一 URL 家族实测 **242B(count=10) / 226B(count=11) / 210B(count=12)**（R49，`VM_PROGRESS.md:604`）。
> - 信封层**有恒定字节**且已整个破解：静态 `K_argus`/`IV_argus` + 标准 AES-128-CBC + b64（R44，`VM_PROGRESS.md:537-548`）。
> - 「VM 内手写密码」修正为：信封 AES 是**二进制内原生手写软件 AES**，其 T 表在**运行期**由标准 S-box 构建（所以「库级 crypto 零事件 + 文件无 S-box」）（R44，`VM_PROGRESS.md:542`）。
> - 幂等性：**受控实验**（钉住时间与 rand 序列）下连签逐字节一致（E1==E2，R233：Ladon h32 侧实证）——即「同输入全随机」的真实来源是 **libc `rand()` + 会话计数/遥测域**，而非密码学层随机化。

---

## 1. 离线资产清单（与本任务直接相关者）

| 路径 | 大小 | 用途 / 证据价值 |
|---|---|---|
| `docs/VM_PROGRESS.md` | 349,764 B | **主台账**（1666 行，R0-R297）。Argus 关键轮：R42/R43/R44/R45（装配链、AES 破译、S2 公式）→ R48（4 签公式 + 随机源图谱）→ R49（长度族 + 域记录 + key 族）→ R56/R57/R58（payload 240B、footer 域记录）→ R63/R64/R65（SM3 钉死、pieces 帧定位、arena 装配图）→ R67-R78（S1 递推、pieces 装填、fwd=[W4 W4]、端到端 5/5）。 |
| `docs/SIGNATURE_LINEAGE.md` | 13,463 B | §5 X-Argus 求实分级（①信封已解+4/4；②遥测域须同族材料；「从任意输入独立生成」尚未成立）；§5b LTC 定制 AES 套件。 |
| `scripts/tk_argus_pure.py` | 6,510 B | **当前权威装配实现**（R78 版）。含 `argus_pure` / `s2_of` / `parse_payload` / `selftest_replay` / `selftest_real_sessions`；本机实跑 **4/4 逐字节 + 重放退化 ✓**。 |
| `scripts/tk_argus_pure2.py` | 2,633 B | R56 结构修正版（`payload=[rand3field 9B][S2][10 11][footer16]` 的首次正确切分）。 |
| `scripts/tk_r44_aes_verify.py` / `tk_r44_aes_decrypt.py` | 5,325 B / 2,783 B | 纯 Python AES-128-CBC 加/解密（信封验证器；被本草案复用）。 |
| `scripts/tk_r69_formula.py`（+`tk_r68_formula.py` 3,271 B、`tk_r69_prologue.py` 7,998 B） | 3,112 B | S1 递推公式（R69 终版）+ prologue(seeds) 测绘；round-trip 6/6。 |
| `scripts/tk_sm3.py` | 2,535 B | 纯 Python SM3（标准向量 + 设备材料双验）；帧内 f13/f14 锚点用。 |
| `scripts/tk_r264_g_pure.py` | 19,012 B | LTC 定制 cipher（Ladon h32 的 KS 链）**纯算实现 + 自测 A-F**；Argus 侧**未见使用**（见 §2.9）。 |
| `scripts/tk_ladon_pure_final.py` / `tk_sign_offline.py` | 3.1KB / 4.3KB | **方法参照**：Ladon ①纯算终版；离线签名器显式声明「不可离线：X-Argus」。 |
| `artifacts/r43_real_fourpiece.json` | 2,798 B | 061324 真值四件套 + 重放退化材料（`S1_197_hex`/`S2_205_hex`/`argus_blob226_hex`/`cff_footer8`）。 |
| `artifacts/r44_argus_decrypted.json` | 977 B | 061324 真 argus **AES 解密后的 240B payload**（反解 S2 的锚）。 |
| `artifacts/arx_device_calls_20261010_094134.json` / `..._122133.json` | 18.7KB / 22KB | 设备直捕：`headers.X-Argus`(+`headers_pair` 双签) + `randlog`（每签 5 抽 rand）+ 68 次压缩调用。**4/4 复验所用的 094134/s0/s1 三签即来自此**。 |
| `artifacts/r48_s1_4signs.json` | 3,780 B | 4 签 S1 反解（061324/094134/122133s0/s1）；**注意**：其部分条目的 `s1` 字段是旧切分（含 wvar+footer，231B），不作为长度真值。 |
| `artifacts/r58_footer_seq.json` | 894 B | 同会话 4 连签 footer 序列（含 210B token 实例一条；footer 与 [W W] 不变量）。 |
| `artifacts/r78_truth_pieces.json` / `r78_state.json` | 813B / 410B | 重放侧 truth pieces（195B）+ crypto 态流 195B（R73/R75 的 `pieces=state^frame` 材料）。 |
| `artifacts/r73_states.json`（R73-R76 轮） / `r69_pieces_*.json`×5 / `r68_pieces_*.json` | — | 7 签设备 S1/pieces 实例（061324/000144/232856/235230/014237/094134/122133×2）。 |
| `artifacts/r201_randassign.json` / `r219_header_samples.json` | 2.8KB / 11.5KB | 15+ 组四件套样本（含 `arg` hex，242B/226B 两族）+ rand/时间事件序列。 |
| `artifacts/replay_snap_*.json`（39MB×N） / `full_snap_20261010_134901.json` | — | unicorn 抓态快照（0x1a7 热会话 / 0x171 管道入口），重放引擎输入。 |
| `hooks/tk_unicorn_capture.js` | 3,729 B | invoke+签名核 enter/leave 全态快照抓取（产品样式即 `artifacts/unicorn_snap_*.json`）。 |
| `hooks/tk_arx_capture.js` / `tk_full_capture.js` / `scripts/tk_replay_capture_warm.py` | — | 设备直捕密算核调用 / 全会话抓态 / 暖捕管线（14000 页 + randlog 9/9）。 |
| `hooks/tk_vcall_watch.js` / `tk_s1_capture.js` / `tk_s1input_watch*.js` | — | pieces 生产线取证钩（vcall 迭代器真值、S1 输入监视）。 |
| `binary_analysis/ida_out/decompile_0x260945d0.txt`（16.3KB）、`decompile_0x2609f678.txt`（28.8KB）、`r103_disp_0x2604870c/794_defrag.txt`（各 249KB）、`r111_sigcore_defrag.txt`、`r118_b64h_0x260254ac_defrag.txt`（793KB）、`r154_dec_*.txt`、`r44_cipher_E_0x25fc6c50.txt`、`r44_ctx_init_0x25fc6128.txt`、`r44_neon_linear.txt` | — | 签名核/派发器/密码族反编译（216 个文件）。**Argus 装配链的 `disp#` 时序证据在此**。 |
| `binary_analysis/MusicallyCore`（545.6MB）、`boringssl`（461KB）、`crypto`（1.09MB） | — | 目标 Mach-O 与静态库（密码学旁证：库级实现未被调用）。 |
| `binary_analysis/s1_prog_0x12714b1d0.bin`（464B）、`s2_prog_0x127148cf4.bin`、`arx_const_table.bin`、`vm_handler_table.json`、`keyblob_260b.bin` | — | S1/S2 VM 程序体 + VM ISA 表 + 260B keyblob（密算核材料）。 |
| `binary_analysis/libswiftMetalIODylib.dylib`（144KB）、`AAWEBootChecker.bin`（8.8MB）、`swiftMetalIO_TikTok_stub`、`swiftMetalIO_Info.plist` | — | **旁证（无关 Argus）**：属账号注参/反调试支线（R280-R297，收尾于 `artifacts/r28*-r29*`）。与 X-Argus 构造链无交集。 |

未发现：任何「**同输入/同会话多签**」的 Argus 对照集单独落盘（R78 的 5/5 真值记在台账，物理材料分散在上表 4 个真值文件 + `r69_pieces_*.json`；`r58_footer_seq.json` 是同会话 4 连签的**近替身**，但缺完整 token 明文）。

---

## 2. 结构结论（带证据索引与置信度）

### 2.0 总览（当前最完整公式，R78 定案）

```
X-Argus = b64( head2(2B) ‖ AES-128-CBC(K_argus, IV_argus, payload) )
  head2      = LE(rand#2)[0:2]
  payload    = [rand3field 9B][S2 N][wvar 2B][footer F]          # F=16(真态)/8(重放退化态)
  rand3field = 0d ‖ LE32(rand#3) ‖ tail                          # tail 随 count 变
  S2         = transform( [W4 4B][W4 4B][S1] )                   # 逆序 ⊕ mask[i&3]
  S1         = [seed0,seed1] ‖ expand(pieces)                    # R69 递推
  K_argus    = c60b435f00c0f9d0919bc78fef1d95c0                  # 静态（跨 3 boot/会话命中）
  IV_argus   = 7c02b86f5edcb8d4fd1dc342955b17e5                  # 静态
  mask       = [ff ff 7f fe]
```
证据：`VM_PROGRESS.md:920-934`（R78 完整结构定案 + 5/5 逐字节）、`:669-672`（R56 payload 240B）、`:537-548`（R44 AES）、`:560-571`（R45 S2 公式 + 真 S1 反演）、`:804`（R68/R69 递推）。置信度：**[实锤]**（每段都有独立逐字节验证）。

### 2.1 token 长度族与 payload 布局

约定：下文 "token 长" 均指 **b64 解码后的字节数**（b64 文本长 = 4·⌈n/3⌉）。`payload = [rand3field 9][S2][wvar 2][footer]`。

| 族 | token 长 | head2+payload | payload 切分 | 证据 |
|---|---|---|---|---|
| count=10（真态） | **242B** | 2 + 240 | 9 + S2(213) + 2 + footer(16) ⇒ S1=205, pieces=203 | 逐字节全切分 [实锤]（R56，`:669-672`） |
| count=11（真态） | **226B** | 2 + 224 | S2/footer 切分**未逐字节验**（若 footer=16 则 S2=197） | 长度实测 [实锤]（r201 X-Argus 解码 226B；R49 `:604`） |
| count=12（真态） | **210B** | 2 + 208 | 未验 | 长度实测 [实锤]（`r58_footer_seq.json` 记 `argus_len:210`；R49 `:604`，即任务书旧值 210B 的出处） |
| 重放退化（非真态） | 226B | 2 + 224 | 9 + S2(205) + 2 + **footer(8)** ⇒ S1=197, pieces=195 | 逐字节 [实锤]（`r43_real_fourpiece.json.replay_degenerate`） |

⚠️ 注意两处易踩坑：(a) **重放退化 226B 与 count=11 真态 226B 长度相同但构成不同**（S2 205 vs 197、footer 8 vs 16），比较时勿混；(b) `r48_s1_4signs.json` 部分条目的 `s1` 字段是旧切分（含 wvar+footer=231B），非 205B 真值。
证据汇总：`VM_PROGRESS.md:604`（长度族）、`:669-672`（240B 切分）。置信度：长度族 **[实锤]**；S2 长度对 count 的解析式 **[未定]**。

### 2.2 信封层（密码学）——①可算

- `AES-128-CBC` 手写软件实现：CBC 循环 `0x25fc6cf8`、块函数 `0x25fc6568`、ctx 初始化 `0x25fc6128`；T 表**运行期**由标准 S-box（`63 7c 77 7b f2 6b 6f c5…`）构建 → 解释「库级 crypto 零事件/文件无 S-box/无 AESE」。**[实锤]**（`VM_PROGRESS.md:537-543`；`binary_analysis/ida_out/r44_cipher_E_0x25fc6c50.txt`、`r44_ctx_init_0x25fc6128.txt`、`r44_neon_linear.txt`）。
- `K/IV` 为静态常量，跨 boot/会话恒定（4 签 + 5 签两批独立命中）。**[实锤]**（`VM_PROGRESS.md:590`；`artifacts/r44_keywatch.log`）。
- payload = `[rand3field 9B][S2][wvar 2B][footer]`；`rand3field = 0d ‖ LE32(rand#3) ‖ tail`（tail 观察值 `01d01718`(count=10) / `01501718`(count=11,12)）。**[实锤]**（`VM_PROGRESS.md:509`、`:603`）。**未定**：tail 的语义（两个观察值同解为 varint 3024，但编码形态不一致——本次分析的观察，**[推断]**，勿当结论）。
- `head2 = LE(rand#2)[0:2]`；3+ 独立会话复核。**[实锤]**（`VM_PROGRESS.md:592`、`:920`；R61 三会话）。
- 4/4 复验：反解 W4/wvar/footer 后重装 == 真 token 逐字节（061324/094134/122133s0/s1）。**[实锤]**（本机实跑 `scripts/tk_argus_pure.py`：`4/4 byte-exact`；本草案 `[D2]` 同结果）。
  - **注意其逻辑地位 [推断]**：该 4/4 是「**信封层 + 变换层**」的正确性证明；因 W4/wvar/footer/S1 由**目标密文反解**得到，它**不**证明能从请求输入生成这些材料。这正是 `SIGNATURE_LINEAGE.md` §5 的「求实分级」要义。

### 2.3 S2 变换层——①可算（双向）

`S2[i] = fwd[n-1-i] ^ mask[i&3]`，`mask=[ff ff 7f fe]`，`fwd=[W4 W4][S1]`。
- 205/205 逐字节验证（R45）；fwd 前缀 R78 由 `[8×00]` **勘正为** `[W4 W4]`（5 签全验，W4=0 的会话使旧版恰好成立）。**[实锤]**（`VM_PROGRESS.md:560`、`:922`）。
- 副产物观测 **[推断]**：因 fwd 头部 8B 被逆序搬到 S2 尾部，S2 尾部出现 `ff7ffeff ff7ffeff` 形态（W4=0 时）——即「S2 尾不变量」实为 mask 与 fwd 头的卷积假象；这也是**同一 W4 的第二条独立读数通道**。

### 2.4 S1 递推层——①可算（给定 pieces + 2B seeds）

```
i>=2:  X[i] = rotl8(out[i-1],1) ^ out[i-2] ^ i
       out[i] = pieces[i-2] - X[i] - 1  (mod 256)
反式:  pieces[i] = out[i+2] + X[i+2] + 1
```
- 三实证（out[2]/out[9] op 级 + LD 首读）+ round-trip 6/6（重放 197B + 设备 5 签 205B）。**[实锤]**（`VM_PROGRESS.md:804`、`:912`；`scripts/tk_r69_formula.py`；本草案 `[D3]` 复跑 round-trip 4/4）。
- **slots 语义 [实锤]**：`S1 = [2B 种子][pieces 展开]`；每签信息集中在种子头几字节；**seeds 由 prologue 算出**（入口栈帧参数 + pieces 尾回绕），**[未定]** 闭式（`VM_PROGRESS.md:790`、`:804`）。
- 勘正记录 **[实锤]**：R69 的 `X[i]=rotl8(out[i-1],1)^out[i-2]^i` 一度被 R76 宣告作废，R77 用 LD 首读**平反**（98/99）；R76 的「后向链」（`t=(a<<6)|a; t=(t+A)^B; t=~t; t=(t<<5)|t; t=(t+R21)^stale[i]; out[i]=~t&0xff`）是**另一 pass**（中间序列 A）的算式，非 S1 pass。**并行在案，避免误用**（`VM_PROGRESS.md:900-934`）。

### 2.5 pieces 层（L1）——②未闭式（**唯一实质缺口**）

- 结构 [实锤]：`pieces[i] = state[i] ^ frame[196-i]`（R73；生产=后向读帧、后向写 pieces）；piece 流长度 195B(replay)/203B(device)；**由 s1_prog 自身 VM 装填**（R70，非原生密算核写）。
- 态流 [推断]：`state` 为二项递推族（131/195 与设备一致），但含 **MBA 混淆的第三输入**，op 级公式未提取（R75/R76：盲拟全负）。
- 与设备的分歧面 [实锤]：diff 集中在 pieces `pos 0-2/5/11`（头）与 `pos 143+`（尾），对应**帧尾 f31/f33 域**与**帧头 2-53 域**；设备帧比 replay 帧**多 8B**（6B 中段 ~frame 44-50 + 2B 尾 f33 区）——这是 replay↔device pieces 分歧的**唯一实质结构差**（R73/R76，`VM_PROGRESS.md:868`、`:890`）。
- frame（L0）已解字段 [实锤/部分推断]：`f11=1; f12=f17=2×khronos; f13=SM3(body)[:6]; f14=SM3(query)[:6]; f15={f1,f2,f4,f6,f7≈2×(khronos−Δ)}; f20="none"; f21=846; f23⊃{"D111AP","App Store"}; f25; f28=count; f29=18; f30=8; f31=会话计数; f33=4`；帧前缀含 `"7694653513917302285"‖"466012054"‖"v05.02.03-ov-iOS"`（R64/R65/R73）。
  其中 `2×khronos`、`SM3(query/body)[:6]`、`count` 等**可由请求侧推导**（本草案已实现 `frame_derivable_fields()`）；**会话计数域（f15.f7/f31/f33 + 8B 扩展）不可推导**。
  **[实锤·本次复现]** 对 094134 捕获的请求（query=`aid=1233&count=10`、空 body）直接复算：`SM3("aid=1233&count=10")[:6]=5f88e41a6cec`，与台账（R64 f14=`5f88e41a…`）、以及该会话 f13/f14 的取值一致——可推导锚点在离线侧**可重算**。

### 2.6 遥测域（wvar / W4 / footer16）——②须捕获

- `wvar` 2B：逐签变（061324=`1011`、094134=`7c1d`、s0=`fb20`、s1=`7672`；000144=`6960`、232856=`0f22`、235230=`7708`、014237=`5a47`）。**[实锤]**（`VM_PROGRESS.md:922`；本机反解）。派生式 **[未定]**。
- `W4` 4B：逐签变且 payload 内**双写**。8 样本（本机反解 + R78 记录）：

  | 会话 | W4(hex, 存储序) | 备注 |
  |---|---|---|
  | 061324 | `00000000` | 全零（使旧 `[8×00]` 版本恰好成立） |
  | 000144 | `000bc803` | |
  | 232856 | `002cf800` | |
  | 235230 | `007d3803` | |
  | 014237 | `001e5002` | |
  | 094134 | `00636003` | |
  | 122133s0 | `00dd5807` | |
  | 122133s1 | `00063003` | |

  观察 **[推断]**：8/8 高字节恒 `0x00`（值 < 2^24），末字节落在 {00,02,03,07}；不呈单调、与 khronos 无明显线性关系。候选语义（**全部未验证**）：会话启动/uptime 类计数、遥测累计量、或某域记录的低 24 位。**不得当结论使用**。
- `footer16`：16B **域记录族**（`28a0830e38…` / `28a0810619…` / `28a0820b2d…` 头块会话内相关、后块随签变）；R57 的 protobuf 切分（f5 会话计数器 `0x381a0/0x180a0/0x2c0a0`、f7/f3 64 位、f24/f16 请求计数器）与 R58 的「[W W] 哈希块」定性**相互冲突**（同一族数据的两种读法）。**[实锤：raw 值 + 逐签变化；未定：语义与派生式]**（`VM_PROGRESS.md:675-685`；`artifacts/r58_footer_seq.json`）。

### 2.7 随机源与随机数消费位次

- 每签 libc `rand()` **5 抽**（好路径）：`rand#1`(用途未明) / **`rand#2`→head2** / **`rand#3`→rand3field** / `rand#4`→**Ladon** 头 4B / `rand#5`(用途未明)。**[实锤]**（R48/R61：4 签 + 3 会话复核；`VM_PROGRESS.md:592`、`:603`）。
- 熵源二模态 [实锤]：app 按 spawn 会话二模态选熵源（坏会话非 libc rand，需重 spawn）；usec/mach/URL 均不进 h32（Ladon 侧终证，R233/R240/R241）。
- **[实锤·本次复现]** 094134 捕获：`randlog` 第 2 抽 `0x1d7c1f85` → `LE[0:2]=851f` == 该 token 解密出的 `head2`（本草案 `--demo` 直接打印 `head2=851f`）；`randlog` 第 3 抽 `0x3ff963e2` == 解密 payload 的 `rand3` 字段。位次归属在离线侧**闭环**。
- 对 Argus 的意涵 **[推断]**：`r4` 属 Ladon 通道，**与 Argus 无已知关系**；Argus 的随机位次是 #2/#3。任务书设想的「同 r4 不同 body 的 Argus×N」只能间接测 body 通道（经 `SM3(body)`→f13），不是针对性实验（见 §4）。

### 2.8 模式码 0x171 / 0x1a7 的含义

- 二者是签名核 `sub_260945D0` 的 VM invocation **模式码**（invoke `0x2609f678` 内 hasPrefix 分流；`VM_PROGRESS.md:10`）。
- **0x1a7**：oracle/`addSecurityFactorBlock` 路径（lr=`0x2609f940`），**产四件套窗口**（4 次压缩调用 = 组 C）。**[实锤]**（R31/R36：vminv 序列 13+13+4=30）。
- **0x171**：**App 自身请求管道**（lr=`0x260dfdcc`，长查询 599B）——其产物（组 A/B 的 26 次调用输出）被缓存，在 0x1a7 invocation 内参与装配；**oracle sign 本身不触发 0x171**（fresh-query 证伪、缓存复用实证）。**[实锤]**（R31/R33/R36，`VM_PROGRESS.md:342`、`:427`）。
- 对 Argus 的意涵 **[实锤]**：pieces/frame 的材料族 = **0x171 管道产物**（注册/遥测式 protobuf + SM3 双 blob + keyblob 等），即「Argus 的会话材料来自 App 自己的管道请求」，这一归属解释了为何 oracle 单独签名时 pieces 依赖会话态。

### 2.9 与 Ladon 复用的密码组件（逐一判别）

| 组件 | Argus 侧 | Ladon 侧 | 置信度 |
|---|---|---|---|
| 标准 AES-128-CBC（运行期建表） | **信封用**（K/IV 静态） | 未作为 h32 机；Ladon 另有 `K_ladon` 候选 `f235af19…` 在案（用途未定） | Argus 用法 [实锤]；Ladon 侧 [未定] |
| LTC 定制 cipher（S 盒 `52 09 6a d5…`、key `4b4c7621…` / 逐签 ASCII-hex key） | **无任何证据使用** | **h32 的 KS 链**：`KS32=[U(seed),U²(seed)]`（U=定制 cipher 逆块） | Ladon [实锤]；Argus「不用」[推断]（基于证据缺席，非反证） |
| SM3 | **帧内锚**（f13/f14=SM3(body/query)[:6]）+ 密算核 M3 三明治 | 未用于 h32（R262 后定案） | [实锤]（R63：IV/T_j 常量铁证链） |
| MD5 | **未见用于 Argus 链** | `M=md5(r4‖"1233")`→key/seed | Ladon [实锤]；Argus 侧未见 [推断] |
| VM 字节码程序（S1/S2 生产者） | **S1 pass(disp#1232) / S2 pass(disp#1241)** 均为 VM 字节码程序产物（程序体 464B，boot 稳定） | Ladon 生产=原生 thunk 形态（R50/R79b），**非**同一 VM 程序 | [实锤]（R43/R61/R66：`s1_prog_0x12714b1d0.bin` 跨会话字节级一致） |

**结论**：Argus 与 Ladon 在**算法实现上不复用同一密码组件**；两者共享的是**同族 VM 运行时与同一份会话材料族（0x171 管道产物）**。Ladon 的 h32 之所以已达 ①纯算，恰因其 KS 链只吃 `r4`（4 字节、可任选），而 Argus 的 S1 吃 **pieces（会话材料）**——**这是两者纯度差别的根因 [推断]**。

---

## 3. 未决点清单（按对「纯算」的阻塞度排序）

1. **pieces 生产（L1）**：装填部 `f1(frame, desc, iterator)` 的 op 级算式未提取；态流第三输入被 MBA 混淆（R75/R76 盲拟全负）。
2. **设备帧 +8B 扩展**（6B 中段 + 2B f33）：设备帧不可离线获得；这是 replay 与设备 pieces 的唯一结构差（R73/R76/R77）。
3. **seeds（seed0/seed1）**：prologue 闭式未定（`f(栈帧参数, pieces 尾回绕)`）。
4. **W4 / wvar / footer16 派生式**：属会话遥测域，现只能逐签从密文反解；语义（计数器？哈希？）两种定性冲突未裁决。
5. **rand#1 / rand#5 用途**：Argus 侧未定（是否进 pieces/帧第三输入？）。
6. **count → S2/pieces 长度的解析式**：仅三档实例；`rand3field.tail` 的 count 依赖语义未定。
7. **旧材料切分不一致**：`r48_s1_4signs.json` 的 `fwd/s1` 字段对部分会话含 wvar+footer（231B），与 205B 真值混用会误判长度——使用前须按 R56 的切分重归一。
8. **`S2 尾 ff7ffeff…` 与 wvar 的关系**：R56 记「[W W][2B] 簇随签变」与 R78 的 `[W4 W4]` 双写、`wvar` 2B 三者边界需一次性对齐（本草案用 R78 切分并通过 4/4，但 count≠10 族未验）。

---

## 4. 下一步实验设计

### 4.A 纯离线（无设备，建议先做，性价比最高）

1. **帧重建差分（主打）**：以 §2.5 的已解字段 + `frame_derivable_fields()` 造 061324/000144 两个会话的帧，把「设备帧 +8B 扩展」当未知，用 `pieces[i]=state[i]^frame[196-i]` 与 7 签设备 pieces 反推该 8B 的**候选布局**（6B 段位置已知 ~frame 44-50）；判定能否用固定/低熵填充命中。产出：+8B 假设表（每假设打分）。
2. **装填部 op 级提取（R70/R71 已备料）**：用已有 `r70_optrace.txt`（42501 ops 含 LD 值）+ `tk_r74_iter.py` 对**单迭代**做全寄存器对账，把 f1 的 (frame[k], desc[idx], desc[idx+1], iterator) → pieces 字节写成闭式；R74 的 desc 索引律 `(4k) mod 32` 已钉，可直接复算验证。
3. **W4/footer 逆向拟合**：用 8 个 W4 样本 + 4 条 footer 序列，对 (boot 时刻、mach_absolute_time、khronos、rand 族、请求计数) 做相关性/电池测试；重点裁决 footer 的「计数器 vs 哈希块」两种定性（r58_footer_seq 同会话 4 连签是理想样本集）。
4. **材料归一化**：统一 S1/pieces 切分（重放 197B vs 设备 205B vs `r48` 旧切分 231B 的混用问题），重出「7 签 S1|pieces|wvar|W4|footer」一张真值表（供所有后续拟合用）。

### 4.B 需要设备 oracle 的采样清单（**精确字段/数量/意义**）

> 说明：`sign_argus` 的缺项是 **pieces(+seeds)、W4、wvar、footer**；随机数位次(#2/#3)已在案。以下按「每条新样本能裁决什么」排序。
> 纪律提醒（AGENTS.md/CLAUDE.md）：同一请求同字节最多发 3 次、漂移早停；采样应逐字节不同、单次发送。

| # | 样本 | 数量 | 字段要求 | 能裁决什么 |
|---|---|---|---|---|
| S1 | **同会话连签**（同 URL `aid=1233&count=10`，khronos 递增） | ≥5 | X-Argus 全 token + X-Khronos + randlog(5 抽/签) + r4 | footer/W4/wvar 的**逐签序列律**（计数器 vs 哈希）；seeds 变化规律；同会话 pieces 稳定性 |
| S2 | **同会话**内 argus 的 **pieces 直取**（0x220001390 缓冲 / frame @0x2200008c0，完成态或装配窗） | 1–2 | 203B pieces 原字节 + 224B 帧原字节（含 +8B） | **一次性闭合 §3.1/§3.2**：帧→pieces 的 f1 可用完整对（frame, pieces, state）反解，无需再盲拟 |
| S3 | **同 query 不同 body**（GET vs POST 同体长） | 2 | 同上 + X-Gorgon | body 通道：f13=SM3(body)[:6] 是否唯一 body 入口；W4/wvar 是否随 body 变 |
| S4 | **同 query 不同 count**（count=10/11/12 各 1） | 3 | X-Argus 全 token + URL + randlog | count→S2/pieces 长度律 + `rand3field.tail` 语义（补齐 §2.1/§3.6） |
| S5 | **跨 boot（重启后）首签** | 2（两 boot 各 1） | 同上 + 设备 uptime/mach_absolute_time | W4 是否 boot 相关（裁决 §2.6 的 uptime 候选） |
| S6 | **重放/停用型会话对照**（冷启动后未使用即签） | 1 | 同上 + pieces/frame 若可得 | pieces 的「会话态依赖」边界（材料是新签产生还是 boot 期已定） |

优先级：**S2 ≫ S1 ≈ S4 > S3 > S5 > S6**。若 S2 不可得（瞬态缓冲，R67 已三连 blocker），退而求 S1+S4，并配合 4.A.1/4.A.2 的离线反解。

其他（低优先，非阻塞）：`rand#1/#5` 归属（RPC 侧加 rand 计数即可）；`wvar` 与 S2 尾 [W W] 簇的边界的 count≠10 实例（S4 顺带）。

---

## 5. 复现命令（本机 venv，零设备）

```bash
# 既有权威实现自测（4/4 逐字节 + 重放退化）
F:/ProBlemObjectSet/ios_reverser_opus/.venv/Scripts/python.exe \
  projects/tiktok/scripts/tk_argus_pure.py

# 本次草案自测（D1 重放退化 / D2 4 会话 / D3 R69 round-trip / D4 AES 交叉）
F:/ProBlemObjectSet/ios_reverser_opus/.venv/Scripts/python.exe \
  projects/tiktok/scripts/tk_argus_pure_draft.py
# 演示：反解磁盘真 token + 帧锚点 + 缺材料报错
F:/ProBlemObjectSet/ios_reverser_opus/.venv/Scripts/python.exe \
  projects/tiktok/scripts/tk_argus_pure_draft.py --demo
```

**草案状态**（详见 `scripts/tk_argus_pure_draft.py` 头注释）：
- 已实现：信封全链（head2/rand3field/payload/S2/AES/b64）、S2↔fwd 双向、S1↔pieces 双向（R69）、
  磁盘真值复验（重放退化 + 4 会话）、frame 可推导字段、`parse_argus` 全组件反解、缺材料显式报错。
- 未实现（显式 `NotImplementedError`/`TODO`）：pieces 生产（帧→pieces）、seeds、W4/wvar/footer 派生、count→tail 表外推。
- 自测现状：**全部通过**（D1 OK / D2 4/4 byte-exact / D3 4/4 round-trip / D4 AES 交叉 OK）。

---

# 附录 A. R301 采样收官（2026-10-12，18 新签 / 全覆盖逐字节）

> 新样本：`artifacts/r301_argus_session_20261012_225026.json`（18 条，2 会话 × [同 URL count=10 连签×5 + count=11 + count=12 + POST]）。
> 终版实现：`scripts/tk_argus_pure_final.py`（`ALL PASS`）。本轮**未用任何设备/MCP**，纯离线。

## A.1 长度律勘正（旧三档结论作废）

**旧台账**（R49，`VM_PROGRESS.md:604`）：count=10→242B / count=11→226B / count=12→210B。
**R301 实测（22 样本，含旧 4 签）**：长度与 **count 无关**；三族由**会话内累积态**决定。

| 族 | token(b64 解码) | payload | S2 | pieces | tail18 末字节 |
|---|---|---|---|---|---|
| F-A | **210B** | 208 | 181 | **171** | `0x09` |
| F-B | **226B** | 224 | 197 | **187** | `0x02` |
| F-C | **242B** | 240 | 213 | **203** | `0x10` |

- 决定性反例 [实锤]：**count=10 同时出现在三族**（R301-00=F-A、R301-01=F-B、R301-04=F-C）；count=11/12 在本轮全落 F-C。
- 族在会话内的演化 [实锤]：sess1 连签 210→226→226→226→242→242…（单调不降）；sess2 在 27s 断点（1791816664→1791816691）后**回落** 242→210 再爬升 →「会话预热/累积计数」型维度（候选：累计请求/域记录数，上限 F-C）。**具体被计数的量仍未定**（见 A.5）。
- 旧台账三档的方向恰好相反 ⇒ 该条**勘正**；`210B` 只是 F-A 一族。

## A.2 新增①可纯算规则（本轮核心突破）

> 全部经 21/21 样本（R301 的 17 条有 randlog 者 + 旧 4 签）逐字节验证；终版脚本 `[T2]/[T3]/[T4]` 覆盖。

| 规则 | 内容 | 证据 |
|---|---|---|
| **R-1** | `head2(2B) = LE(rand#2)[0:2]` | 21/21（旧 4 + 新 17） |
| **R-2** | **`wvar(2B) = LE(rand#2)[2:4]`** —— 即 payload 里的「W-variant」不是独立遥测值，而是**同一个 rand 抽的高半** | 21/21（旧台账只记 061324 一例 `1011`=LE(0x111077db)[2:4]，本轮补全为通则） |
| **R-3** | `rand3field.rand3 = LE(rand#3)`；`tail = 01 d0 17 18`(count=10) / `01 50 17 18`(count=11,12) | 18/18 新 + 旧 |
| **R-4** | 密算核 **KEY96[32:36] = LE(rand#2)**（`sign_key‖LE(rand#2)‖sign_key‖28B`）——R65 的 `db771011` 即 `head2‖wvar` | R301 arxcalls：17 处 sign_key 槽中 13 处命中（其余疑属窗口内别的签）；终版 `[T6]` |
| **R-5** | **tail18 = X ‖ wvar(2B) ‖ Y ‖ L**，其中 `L = 16-|X| = |Y|+1` 且 `L` 即族标记 `{0x09,0x02,0x10}`（F-A/F-B/F-C） | 22/22；wvar 在 tail 内偏移 = `16-L`（F-C:0 / F-A:7 / F-B:14） |

**⇒ 「②遥测域」重新分级**：`head2` / `wvar` / `rand3field` 三项**降级为①（只需本签 rand#2/#3 两抽）**；
仍属②的只剩 **head8**、**tail 的 X/Y 段**、**pieces/state**（下表）。

## A.3 pieces 层：新增「frame 明文可读」能力（离线）

- **R73 关系复验 [实锤]**：`pieces[i] = state[i] ⊕ frame_plain[N-1-i]`，即 `pieces ⊕ state = reverse(frame)` —— 在重放材料上 **195/195 逐字节**（终版 `[T5]`）。
- **frame 明文已可离线读出**（本轮新增能力）：`frame = reverse(pieces ⊕ state)`，且它就是 R64/R65/R67 记的 protobuf 帧。解析实测（195B 重放帧）：
  `f10=65792 · f2=2 · f3=2010315700 · f4="1233" · f5="7694653513917302285" · f6="466012054" · f8="v05.02.03-ov-iOS" · f9=168035906 · f10(len8)=8×00 · f11=1 · …· 32B h32 …`
  —— 与台账 R64（f2/f4/f6/f8/f11）与 R67（h32 32B 在 key-descriptor）**逐字段吻合** [实锤]。
- **state 仍未闭式 [未定]**：对重放 `(frame, state)` 做了 8 类候选递推电池（R69 型减/加/异或、二项、三输入）——**全负**（最高 2/193）。R75「二项递推 193/194 一致」经复核属**弱功能检验**（R76 已自我纠错），不可当作机理。
  同签的 replay/device state 仅差帧驱动位（`r73_states.json`：~5B/96B）[实锤]，但**逐签变化**（同会话相邻两签 pieces 差 ~184/187 字节）⇒ state 必须逐签产生，非会话常量。

## A.4 终版覆盖度矩阵（`tk_argus_pure_final.py`，`ALL PASS`）

| 测试 | 内容 | 结果 |
|---|---|---|
| T0 | transform 逆 / R69 round-trip 51 例 / AES↔pycryptodome 交叉 | OK |
| T1 | 061324 重放退化 226B | **逐字节 OK** |
| T2 | 旧 4 签（061324 / 094134 / 122133s0 / s1）：链 + 随机源预测 | **4/4 逐字节** |
| T3 | R301 新 18 签：链（反解材料→重装）+ 随机源预测（head2/wvar/rand3） | **18/18 逐字节；预测 17/17**（rec09 无 randlog 跳过预测） |
| T4 | 长度族 / tail 标记不变式 / wvar=LE(rand#2)[2:4] | **22/22** |
| T5 | `pieces=state⊕reverse(frame)` + frame 字段可读性 | **195/195 + OK** |
| T6 | 密算核 KEY96 中部 4B == LE(rand#2)（旁证） | 13/17 命中（其余窗口跨签） |

**表外验收（holdout）**：`R301-15/16/17`（sess2 的 count=11 / count=12 / POST 三签）**不参与任何规则拟合**，仅作验收 —— 三签**全部逐字节复现**（T3/T4 标注 `[HOLDOUT]`）。

## A.5 未闭项与精确缺失（诚实边界）

| 项 | 状态 | 缺什么 / 下一步 |
|---|---|---|
| **M1 head8**（fwd 8B 头，旧记「W4 双写」） | 结构观察 [推断]：部分会话两半相等（`0042180300421803`）、部分仅第 2 字节差 `0x80`（`00470005/00c70005`）、部分无关；与 5 抽 rand、khronos、SM3、pieces、tail 全无匹配 | 需 8B 头的生产者现场（装填期 LD 迹）或更多样本做序列律 |
| **M2 state**（pieces 的逐签输入） | [未定] 8 类递推全负；同签 replay/device 仅差帧驱动位 | 优先 **S2' 采样**：一次签名后的 `0x220001390`(pieces)/frame 原字节（有 (frame, pieces, state) 三元组即可反解装填式）；或 `r70_optrace` 单迭代全寄存器对账（重活） |
| **M3 frame 会话域** | 字段可读且骨架已解；会话计数域 + 设备帧 +8B 扩展未钉（R73/R76） | 同上；frame 明文现已可离线直读，等价于「拿到 S2' 就拿到 frame」 |
| **M4 tail 的 X / Y 段** | 随签变（F-C 的 Y=`28a080…` 族、F-A/F-B 更短） | 与 M1/M2 同源，样本量足够后可做序列律 |
| 计数维度（族演化） | 会话累积态，具体被计量未定 | 采样时记录：每签的请求序号/累计请求数/uptime（对照 210→226→242 台阶） |

**当前能力的准确表述**：**给定会话材料（`pieces`+`seeds`、`head8`、`tail18`）与本签 rand#2/#3 → 242B（或 226/210B）token 逐字节可算**（22/22 样本已证）；
**仅给 (url, params, khronos) → 尚不可**（缺 M1/M2/M4 的生产式）。与 `SIGNATURE_LINEAGE.md` §5 的分级一致。

## A.6 验收命令

```bash
# 终版全量自测（T0-T6）
F:/ProBlemObjectSet/ios_reverser_opus/.venv/Scripts/python.exe \
  projects/tiktok/scripts/tk_argus_pure_final.py
# 反解演示（含随机源预测对照）
F:/ProBlemObjectSet/ios_reverser_opus/.venv/Scripts/python.exe \
  projects/tiktok/scripts/tk_argus_pure_final.py --demo
# 旧实现（R78 版，仍可用）
F:/ProBlemObjectSet/ios_reverser_opus/.venv/Scripts/python.exe \
  projects/tiktok/scripts/tk_argus_pure.py
```

**结论（收官）**：信封/变换/递推/随机源位次/长度族/tail 不变式 = **①纯算**（22 样本逐字节）；
`head8`、`state/frame 会话域`、`tail X/Y` = **②须会话材料**（精确缺失见 A.5，均指向同一件事：装填部/前段管道的材料位）。

---

## A.7 残项收官冲刺（M1-M4，2026-10-12 夜，**纯离线零设备**）

工具：`scripts/tk_argus_state_draft.py`（逐 op 重放装填 pass + 全寄存器/栈槽快照）。
终版脚本新增 `[T7]`（M2 链 vs trace 转储交叉验证），**旧测试与 holdout 全部继续 PASS**。

### M2（pieces 装填部 f1 / state）——大幅推进：pass 全映射 + 算式逐步实证；余 1 个子算子

**已闭（新，实锤）**
1. **迭代结构**：第 k 次 store（k=0..196）写缓冲索引 `196-k`（= pieces 索引 `194-k`，前 195 次）；
   每迭代输入 = **帧字节 `a_k = frame[k-2]`（顺序读）** + **desc32[`4k mod 32`] = `A_k`** + **desc32[`(4k+1) mod 32`] = `B_k`**；
   `R21 ≡ B_k`（R74 的 `R21(k)==B(k)` 由此得证）；帧/desc 各 1+2 次 LD 已由 trace 逐迭代定位。
2. **算式链（逐 op 与 trace 寄存器转储对账 10/10 命中）**
   ```
   t0 = (a_k << 6) | 0x20        # 0x20 = 常量寄存器 R16（= R68 公式的 |0x20）
   t1 = t0 + A_k                 t2 = t1 ^ B_k                 t3 = ~t2   (32 位)
   u  = t3 << 5                  v  = (u | X_k) + B_k
   out_k = ~( v ^ A_k ) & 0xff   # 末尾重读同一 desc 字节 A_k 参与 XOR 后取低字节
   ```
   逐步值（k=4 迭代，trace 实测）：`t0=0x20a0 → t1=0x20c6 → t2=0x207d → t3=0xffffdf82 → u=0xfffbf040
   → (u|X=0x10)=0xfffbf050 → +B=0xfffbf10b → ^A=0xfffbf12d → ~ → 0xd2 = 写入字节` ✓。
3. **desc32 = 逐签 32B key-stream**（0x2200011a0 = `6948a4ec99ad3442…`）——即 R67 的 key-descriptor 首 32B；
   装填循环以 `(4k) mod 32` / `(4k+1) mod 32` 两次**循环**取用（非一次性）。
4. **本 pass 重放逐字节复现 pieces**：写序前 30/30 与真值 `r78_truth_pieces` 一致（`220001454→220001437`，反向递增）。

**未闭（精确缺失 = 1 项）**
- **`X_k`**：`0x22-sub-0x20` 子算子（一个 `>> 3` 型移位）的输出。其**低 5 位可由数据反解**（因 `(t3<<5)` 低 5 位恒 0），
  已对 191 个可测迭代取值；但**未找到闭式**（已试 `a_k>>3`、计数器、desc 字节、与 Ladon h32/KS/r4 的复合 —— 全负）。
  该子算子的**操作数解码**（f11/src/sh 字段）与 R47 记录语义不符，需其 handler（`0x25ff3fa0` + sub 0x20）反汇编或逐迭代取值表。

**⇒ M2 捕获规格（最小集，二选一）**
- **(a) 装填现场**（可离线复算任意签）：一次签名**后立刻**读 ① `desc32 @0x2200011a0`(32B) ② 帧缓冲（`0x2200008c0/0x2200008e0` 族，195–203B）③ `[fp+72]/[fp+64]/[fp+60]` 三栈槽的逐迭代序列（= `a_k/X_k/A_k/B_k`）。
- **(b) 最省事**：直读 **`pieces @0x220001390`（195/203B）+ 帧**；因 token 已能反解 pieces，实际只缺**帧**（1 签即可，跨签验证建议 3 签含 1 条 count≠10）。
  时机：签名后立即（缓冲瞬释，R67 已三连 blocked → 建议"完成态直读"或降负 BFS）；数量：1–3 签。

### M1（head8，fwd 8B 头）——**生成式未闭**；三类结构 + 穷举负结果

2026-10-15 内存快照（`artifacts/vm_re/m1_runtime_closure/`，17 快照 / 10 会话）：`head8 = tk_argus_pure_final.untransform(s2)[0:8]`，17/17 对上。这是 s2 尾部逆变换，不是从 rand 的生成式；生成式仍开。17/17 不能写成可离线铸造 token。

22 样本分类（`h1=fwd[0:4]`, `h2=fwd[4:8]`）：**equal 7 / `h1^h2=0x8000` 6 / 无关 9**。
- 规律（新，实锤）：**类别与长度族相关** —— 全部 F-C(203) 属 equal 或单 bit15 翻转；F-A(171)/F-B(187) 全属"无关"。
  F-C 样本的 `h1` 恒为 `00 XX XX XX`（值 < 2^24，即 24 位量）。
- 穷举负结果（实锤）：head8 与 5 抽 rand、khronos、SM3(query/body)、pieces、tail、frame、arxcall(state/key/out)、
  **以及可纯算的 Ladon h32 / KS32 / r4**（21 样本）**均无匹配**。
**⇒ 捕获规格**：需 head8 的生产现场——装填期前后对 fwd 头 8B 的首次写入（`0x2200015b0` 邻域写侧观察点，
或 `[fp+…]` 源槽）；时机=签名窗口内；数量=1 签即可（附该签 rand#2 与长度族）。

### M4（tail 的 X / Y 段）——取值表在案，生成式**未闭**

22 样本取值（`tail18 = X ‖ wvar(2) ‖ Y ‖ L`，`L=16-|X|`）：

| 族 | `|X|` | X 观察（首样本） | `|Y|` | Y 观察（首样本） |
|---|---|---|---|---|
| F-C(203) | 0 | — | 15 | `28a08001061b6db6d965975c70c002`（sess1）/ `28a0800209279f7ffcf3cf3cf0c06e`（sess2） |
| F-B(187) | 14 | `806cda6546a488ffffc788ff7fc7`（含重复 4B 词族） | 1 | `c7` |
| F-A(171) | 7 | `fa874bfffa074b`（含 `fffa07` 族） | 8 | `f9e79c71c4104056` |

- 结构观察（新）：F-B 的 X = `[2B][4B][4B][4B]`，其中后两 4B 词相等或单字节差 `0x80`；F-A 的 X 含 `ff fa` 族（≈ mask 痕迹）。
  与 R58 的"[W W] 哈希块"定性同源；**与帧 f15/f31 的字段空间未见对齐**（已用重放 `frame_plain` 逐字段比对，无命中）。
**⇒ M4 捕获规格**：无需新采样即可判定"须捕获"；若要出生成式，需 ① 同会话 ≥8 连签（看 X/Y 的序列律）② 或 tail 写入点的写侧观察。

### M3（帧会话计数域 + 设备帧 +8B）——**未闭**；新增"帧明文离线可读"作为定位手段

- 重放帧已可离线解析（A.3）：`f10=65792 · f2=2 · f3=2010315700 · f4="1233" · f5="7694653513917302285" ·
  f6="466012054" · f8="v05.02.03-ov-iOS" · f9=168035906 · f11=1 · …32B h32…`（与 R64/R67 逐字段吻合）。
  帧在 arena 内**有两份**（`0x2200008c0/0x2200008e0` 族；后者以 `"9173022852"` 起头，装载器读它的 `[19]=0x34`），
  与 `pieces⊕state` 反解出的那份**字段序不同** —— 设备帧 +8B 的对齐须以**装载器实际读的那份**为基准。
- `desc32`（M2 的 key-stream）= key-descriptor 首 32B，其自身来源 = **描述符解密 pass（disp 152-394，
  `out = state32 ^ material`，state32=[fp+144] 滚动密钥，material=XOR 混淆串族 @0x220001090）**（R69/R70）。
**⇒ M3 捕获规格**：① 描述符解密 pass 的输入（material 缓冲 32B 段 + `[fp+144]` 初值）→ desc32 可离线复算；
   ② 或直读设备帧两份原文（1 签），与重放帧做 +8B 差分。

### A.7 小结（本轮净收益）

| 项 | 状态 | 净收益 |
|---|---|---|
| M1 | 生成式未闭 | 2026-10-15：`untransform(s2)[0:8]` 17/17（逆变换，不是从 rand 生成式）。22 样本穷举负结果仍在 |
| **M2** | **大幅推进**（余 `X_k`） | 装填 pass 全映射 + 算式逐步实测 + desc32 身份 + 30/30 逐字节复现 + `[T7]` 固化；精确捕获规格 |
| M3 | 未闭 | 帧明文可读 + 双份帧区分 + desc32 上游 pass 定位；捕获规格 |
| M4 | 取值表在案 | 22 样本 X/Y 表 + 结构观察；捕获规格 |

**边界复核（与 A.4 一致）**：①可纯算 = 信封/变换/S1↔pieces/随机源位次/长度族/tail 不变式（22 样本 + holdout 逐字节）；
②须会话材料 = `head8`(M1) + `state/frame`(M2/M3) + `tail X/Y`(M4) —— 四者同源，最小捕获 = **1 签的 (pieces|desc32+帧+栈槽序列)**。
