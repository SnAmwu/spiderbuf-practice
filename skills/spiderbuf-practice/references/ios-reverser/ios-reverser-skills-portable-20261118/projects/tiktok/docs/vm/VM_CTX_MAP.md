# VM_CTX_MAP — tk_ctx 快照目录化与 token/计数器交叉关联（离线）

生成：2026-10-14（全离线，未接触设备；数据源自既有 harvest 产物）
工具：`projects/tiktok/scripts/tk_vm_ctx_map.py`
结构化结果：`projects/tiktok/artifacts/vm_re/ctx_correlation.json`

---

## 0. 结论摘要（先读这一段）

1. **采集口径确认**：`tk_ctx_<pid>_<round>.bin` = `[u32 n] + n×{u64 ns, u8[0x400]}`（`tkdump_v19.c:110-136`），
   `ns` = 相对该轮 round 起点的 CLOCK_MONOTONIC 纳秒（`tkdump_v19.c:249`），实测采样节奏中位 **400–646µs**。
   **注意**：采样线程在收到停止信号后并未真正停止（`g_samp_on=-1` 在 C 中为真值，外/内层 `while(g_samp_on)` 均继续），
   因此第 N 轮文件的样本实际覆盖 **[本轮 reset, delta 快照写完]** = 含 invoke 前/中/后三段；
   日志中 `thread: round N ... ctx=Y` 只是 invoke 返回瞬间的计数，文件 `n` 更大（如 h2 r0：日志 ctx=1，
   文件 n=205；ns 4.28→158.7ms，invoke 仅 3ms）——这是数据解读的关键前提，证据见 `tkdump_v19.c:64-107, 243-262`
   与各 `.tkd/tkdump.log`。

2. **ctx 区内容在同一会话内完全冻结**：16 个目录、49 个 ctx 文件（39 个非空、10 个 n=0），
   **每个文件内部所有样本逐字节相同**（`distinct_contents=1`，同轮内 changed offsets = 0）；
   **同一会话的 2–6 轮之间也逐字节相同**。跨轮/逐签变化 = 0（全库 0/39）。

3. **身份判定（新事实）**：`mcbase+0x3970000` 不是 VM 逐签上下文，而是
   **MusicallyCore `__DATA.LazyRegData` 段（vmaddr 0x396e2a8, size 0x9580 = 1196 条 0x20 记录）
   的内部窗口**（窗口起点在段内 +0x1d58）。运行时内容 = **文件镜像字节 + 镜像基址**：
   每轮快照全部 128 个 u64 槽 = 32 个恒零槽 + 96 个 `rt == mcbase + file_value` 指针
   （35/35 个 harvest 快照 + 2 个额外会话 100% 命中，`all_rebase_explained=true`）。
   即：**dyld rebase 后的静态表**；会话间唯一差异 = ASLR 滑移（基址）。
   记录布局 = `{u64 p1, u64 p2, u64 p3, u64 0}`：
   - p1/p2 → `__DATA._D_cstring`（字节粒度，非 4 对齐；p1 全表仅 44 个去重值，像"分组基址"）
   - p3 → `__BD_TEXT.__text`（4 字节对齐代码指针，1196/1196 去重）
   - 第 4 字段恒 0。

4. **token 交叉关联 = 零命中（强否定）**：39 个非空快照 × 同轮 token 全组件
   （head2/head8/wvar/r3f/pieces16/pieces_full/s1/tail18/tail_y、khronos 的 LE64/LE32/BE64/ASCII 三形态）
   **逐字节搜索 0 命中**（371 个 ≥4B 模式）；2B 模式（head2/wvar/seeds/tail_y）也 **0 次**碰撞；
   ctx u64/u32 槽与 head2/wvar/head8 半字/r3f/pieces 低字的数值相等匹配 **0 命中**。
   与 §21「加密中间量不在任何稳定内存域」完全一致——本区域也不除外。

5. **计数器交叉关联**：`-c28` 族 M1 计数器 = **固定模块偏移 0x3967c28（+同簇 0x396b110/0x396b114，均在
   `__data`）**，跨 14 会话逐轮读取成功（ASLR 归一化 = 用日志 mcbase 换算，delta 页内定位；
   复现了 §20 的已知序列 h6:33/36/38/3b、val1:21/22/37/39、h8:2a/3f/46）。
   **ctx 窗口不覆盖计数器**（0x3970000-0x3967c28 = 0x83d8），且窗口内任何槽都不随轮变化 →
   ctx↔计数器不存在逐槽对应；能建立的只是"同一 __data 邻域"的空间邻接（见 §7）。
   全库 Δctr0 == Δhead8[1] 的对仅 **h6 r2/r3**（Δ=+3）——独立复现 §19/§20 的 `head8[1]=ctr+f(rand)` 定律。

6. **delta 交叉验证（独立于采样）**：14 个 harvest 会话（48 轮，日志 mcbase 归一化）+ tk20（4 轮，
   推断基址 0x124a30000 归一化）中，**采样窗口页（0x3970000）从未出现在任何
   delta**；LazyRegData 全段（4 页）仅出现 1 次（h13 r0，段首页 0x396c000），
   且该页内属于 LazyRegData 的 7512 字节与 (镜像+基址) **逐字节 0 偏差**（记录 0..234）——
   变化发生在同页相邻的 ~8.7KB 活动结构区（页外属性，无 baseline 不能逐字节归因）。

7. **签署前后"VM 上下文如何变化"= 没有变化**：39/39 快照在 [invoke 前, invoke 中, invoke 后] 三段
   全部逐字节相同；23/39 个文件含 invoke 窗内样本（以 `ns ≤ invoke_ms` 计），
   其余文件的样本全部落在 invoke 之后（同一冻结内容）。ctx 不是逐签状态载体。

8. **仿真初始状态候选**：唯一需要种的是**镜像基址 B**（把 MusicallyCore 映射到 B，LazyRegData
   三列指针自动成立——本报告 37 个快照 100% 验证，含 2 个无日志会话由 `rt-fv` 推断基址
   0x124a30000 / 0x1230a4000）。窗口内容本身零额外状态；若仿真需要 M1 语义，
   计数器按 delta 观测序列种子（本报告给了 14 会话全序列）。**窗口内无时间槽、无计数器槽、
   无 token 组件**（逐字节证明，见 §5/§6）。

---

## 1. 数据与方法

| 项 | 值 |
|---|---|
| 数据 | `artifacts/harvest_*/.tkd/tk_ctx_*.bin`（14 个 harvest 目录）+ `artifacts/tk20/.tkd/` + `artifacts/tkmod/harvest/`（2 个额外汇话） |
| ctx 文件 | 49 个（39 非空，n=0 的 10 个：val1 r0 / h5 r0,r2 / h8 r0 / h9 r0 / h10 r0 / h11 r0 / h13 r0 / h14 r0 / h17 r0） |
| 会话 | 15 个 pid（harvest 13 个 + tk20 pid25076 + tkmod pid18196） |
| 样本总量 | 6949 个 1KB 快照（39 文件 × 16–321 样本/文件） |
| ns 覆盖 | 0.086ms … 1409.793ms（相对轮起点）；步长中位 400–646µs |
| token | 同轮 token 从 `.tkd/tkdump.log` 解析（X-Ladon/Khronos/Argus/Gorgon 行，按 pid+round 对齐），X-Argus 用 `delivery/TikTok_4Sign_PureComputation_v1.2/xargus/tk_argus_pure_final.py:parse_argus` 全字段解析 |
| 镜像 | `binary_analysis/MusicallyCore`（本地解密件；`__DATA` 段 fileoff==vmaddr，故 `rt = mcbase + 文件值`） |
| delta | `tk_delta_<pid>_<round>.bin`，`[u32 npages]+{u64 addr,u32 len,0x4000B}`（同 r339 解析） |

**日志对齐口径**：每个 harvest 目录的 `tkdump.log` 是**多会话追加**（越晚目录含越多历史会话）；
ctx 文件按 `<pid>` 命名，取"日志中存在同 pid 会话"的那一段做轮次对齐（`mkbase` 由该会话
`mcbase=0x...` 行给出）。n=0 文件 = 该轮 reset 后到 dump 前未凑满 8 tick（约 3.4ms）即被 dump。

---

## 2. 目录化总览（会话 → 内容摘要）

**每个会话的内容 md5 在所有轮次全同**（同一会话 = 一个 md5）：

| 会话 | 内容 md5 (全文) | 轮数(n>0) |
|---|---|---|
| val1 / pid25199 (mb 0x123264000) | `f8fb4fa9c2abc5d90ce926ac68b46c63` | r1,r2,r3 |
| h2 / pid25724 (0x123628000) | `1e63df540d766884edcd66c05da5ddb5` | r0–r3 |
| h4 / pid27127 (0x1257d8000) | `4d6562dfff89cb7359bd6884d4da760e` | r0–r2 |
| h5 / pid27889 (0x121530000) | `41f99b527c1ea9ead8404cc8d781ae31` | r1 |
| h6 / pid28706 (0x120f4c000) | `45cb7b808ad4872676ea3c1d02ff5563` | r0–r3 |
| h8 / pid29811 (0x124f7c000) | `2330f660dd6aaace19e33a1172a29082` | r1,r2 |
| h10 / pid33006 (0x124f0c000) | `b0a9c26e8bc8a1cf56fd45a3a04b19a7` | r1,r2 |
| h11 / pid33058 (0x1215fc000) | `80ac27a4d90cd42e5cdd39224769ebe3` | r1,r2 |
| h13 / pid33158 (0x1230cc000) | `64d24ff1e4cbcddc159cdc3d3b0856db` | r1,r2 |
| h14 / pid33211 (0x121768000) | `eb654310eb41220dd8380f8a526308c1` | r1,r2 |
| h15 / pid33263 (0x125118000) | `51169a15bee2e4a9368370dff48c19fc` | r0–r2 |
| h16 / pid33315 (0x122b18000) | `a4ac25bd0a0db8e554f1df0fd006abfd` | r0–r5 |
| h17 / pid33411 (0x12299c000) | `be3aa1830b9718b35ecae086b9e9b8b2` | r1 |
| tk20 / pid25076（无日志） | `d8e7ad9e8b8fd89a46f59edf854b9ede` | r0–r2 |
| tkmod/harvest / pid18196（无日志） | `059078119c591526c0107407bc911476` | r2 |

明细（每文件 n / ns 首末 / invoke_ms / 日志 ctx_n / 内容 md5 / 同轮 token 关键字段）见
`artifacts/vm_re/ctx_correlation.json → dirs[].ctx_files[]`。

---

## 3. 同轮内差分与跨轮差分（机器检查）

- 同轮：对每个非空文件，逐相邻样本对全 1024 字节比较 → **changed offsets = 0**（39/39）。
- 跨轮：同会话各轮内容 md5 全同（上表）→ **跨轮 changed offsets = 0**。
- 因此"逐轮变化偏移集合"为空；"稳定偏移集合" = 全部 1024 字节（其中 478–479 字节/快照恒非零（会话间差异 = 基址自带的零字节数），
  其余恒零——见 §4 结构）。

**采样覆盖**（用于支撑"签署前后不变"的结论）：39 个文件中 23 个含 invoke 窗内样本
（`ns ≤ invoke_ms`，例：h2 r1 invoke 41ms/141 样本中含 54 个、h13 r1 invoke 132ms/312 样本中含 55 个、
h6 r0 invoke 11ms/311 样本中含 15 个），其余 16 个文件的样本全部在 invoke 之后（同内容）。
invoke 窗内、窗后内容与其它轮 100% 相同 → **本区域在签名全流程（前/中/后）不动**。

---

## 4. 身份判定：`mcbase+0x3970000` = `__DATA.LazyRegData`（dyld rebase 静态表）

三段独立证据：

1. **地址映射**：`MusicallyCore` 的 `__DATA` 段（vmaddr=0x17bc000=foff，size 0xcc94000）内，
   section `LazyRegData` = vmaddr `0x396e2a8`、size `0x9580`（=1196×0x20）。
   `0x3970000` 落在段内 +0x1d58 处（**非 0x20 记录边界**：=记录 234 的第 4 字段槽）。
2. **rebase 检验**：对每个非空快照的 128 个 8 对齐 u64 槽：
   `rt==0 & fv==0`（32 槽）或 `rt == mcbase + fv`（96 槽），**0 个例外**；无日志会话由众数
   推断基址（tk20=0x124a30000，tkmod/18196=0x1230a4000，96/96 槽一致）。
   **跨会话归一化（rt-mcbase）15/15 会话逐槽全同** → 表内容 = 文件镜像 + 基址，无运行期改写。
3. **全表结构**（1196 条记录，section 文件镜像）：
   `col0`: 44 个去重值、字节粒度（mod4 混合）→ `__DATA._D_cstring`；
   `col1`: 1192 个去重值、字节粒度 → `__DATA._D_cstring`；
   `col2`: 1196 个去重值、**mod4==0**、0xe480c1c..0x274380dc → `__BD_TEXT.__text`；
   `col3`: 恒 0。

**勘误提示**：`ARGUS_LIVE_CAPTURE_20261013.md` §七「VM 上下文 = MusicallyCore 基址 + RVA 0x3970000（x20 实测）」
应降级读法：x20 指向的是 LazyRegData 内部地址（且不在记录边界上），
本数据不支持"该区 = VM 逐签上下文"的解释（内容与签名无关且逐会话冻结）。

---

## 5. ctx 偏移地图（窗口 1024B，按窗口坐标）

窗口 = 记录 #234 的第 4 字段槽(8B) + 记录 #235..#266 完整 32 条；`w%32` 决定槽语义：

| 窗口偏移 | u64 语义 | 证据 |
|---|---|---|
| `w % 0x20 == 0x00` | **恒 0**（记录第 4 字段） | 39/39 快照全部为 0 |
| `w % 0x20 == 0x08` | col0 指针 = B+文件值 → `__DATA._D_cstring` | 35+4 快照 96/96 命中 rebase 规则 |
| `w % 0x20 == 0x10` | col1 指针 = B+文件值 → `__DATA._D_cstring` | 同上 |
| `w % 0x20 == 0x18` | col2 指针 = B+文件值 → `__BD_TEXT.__text`（代码，mod4==0） | 同上 |

**逐类否定**（均为机器检查，非目测）：

- **无时间槽**：窗口内全部非零字节都落在上述 96 个指针槽内，其值 = 基址 + 镜像偏移（< 0x27500000），
  不存在 ns/秒级数值；`ns` 只存在于文件头的样本时间轴，不在 1024B 区域内。
- **无计数器槽**：无小整数槽；M1 计数器在 0x3967c28 等（窗口外，§7）。
- **无指针热区**：指针值全部指向镜像自身（`__DATA._D_cstring` / `__BD_TEXT.__text`），
  无一指向堆；且 37 个快照归一化后逐槽全同（连"随会话漂移的堆指针"都没有）。
- **不变值**：32 个恒零槽 + 96 个"镜像+基址"指针槽（会话内不变；跨会话仅差基址）。

---

## 6. token 交叉关联（强否定）

对 39 个非空快照 × 同轮 token（parse_argus 全字段）：

| 搜索项 | 结果 |
|---|---|
| ≥4B 原样字节（head8 8B、wvar 2B→略、r3f 9B、pieces16 16B、pieces_full 283/459B、s1 16B、tail18 18B、tail_y、khronos 的 le64/le32/be64 ASCII） | **0 命中**（371 次模式搜索） |
| 2B 模式（head2、wvar、seeds、tail_y） | **0 次碰撞**（连随机碰撞都没有） |
| u64/u32 槽数值 == 同轮 head2/wvar/head8 低半字/高半字/r3f[1:5]/pieces 低 4B/低 8B | **0 命中** |
| 差常量/XOR 常量/XOR 单调（按轮序列） | 不适用：槽值跨轮恒定，token 字段逐轮变 → 无任何非常量关系 |

结论：**窗口不承载 token 任何组件或其派生量**，与 §21 的"加密数组不在稳定内存域"边界一致。

---

## 7. 计数器交叉关联（M1 `-c28` 族，ASLR 归一化）

- 归一化口径：§19/§20 的 `@…c28` 族 = **固定模块偏移**（本报告用日志 `mcbase` 换算 + delta 页内定位验证）：
  **0x3967c28（主）/ 0x396b110 / 0x396b114**，三者在 `__data` 段（LazyRegData 起点 0x396e2a8 之前 ~0x6680/0x3198）。
  §20 的"逐轮变址"由此解释：绝对地址随 ASLR 变，模块偏移恒定。
- 14 会话逐轮 u32 全序列（JSON `counter_correlation.per_dir[*].counters`）：
  例 h6 `0x33,0x36,0x38,0x3b`；val1 `0x21,0x22,0x37,0x39`；h8 `0x2a,0x3f,0x46`——与 §20 台账逐值一致。
- **与 ctx 的关系**：(a) 窗口起点 0x3970000 与最近计数器 0x3967c28 相差 **0x83d8**，1KB 窗口不覆盖；
  (b) 窗口内无任何随轮变化槽 → 不存在"ctx 槽 = 计数器"或 XOR/差常量关系；
  (c) 可建立的仅是空间邻接：两者同属 `__data` 的同一邻域（计数器簇 → LazyRegData），
  提示该邻域为同一注册/计数子系统，但本数据不能给出因果或同帧证据。
- **定律复现**：唯一 `Δctr0 == Δhead8[1]` 的轮对 = **h6 r2/r3（Δ=+3）**；同轮对 token 亦为
  教科书同 rand 对（kh=1791920644，head2=0a99, wvar=9f0e, r3f=0d0667f80f01d01718 全同；
  head8 仅 [1] 字节 b5→b8）。即本 ctx 管线独立复现 §18/§19 的配对定律，全库无第二对。

---

## 8. delta 页交叉验证（不依赖采样线程的独立口径）

对 14 个 harvest 会话（48 轮，日志 mcbase）+ tk20（4 轮，推断基址 0x124a30000；tkmod/harvest 无同 pid delta，
不参与）逐轮扫描 delta 页地址（整轮前后 memcmp 的产物）：

- 采样窗口页（`mcbase+0x3970000` 所在页）：**在 52 轮中 0 次出现**（且 tk20 会话同样为 0）。
- LazyRegData 全段 3 页：仅 **h13 r0** 出现 1 次（页 0x126a38000 = `mcbase+0x396c000`，段首页）。
  对该页内 LazyRegData 区间（记录 0..234，7512 字节）做 (镜像+基址) 逐字节比对：**0 偏差**
  （第 4 字段槽亦全 0）→ 段内容本身未变；该页的"变化"发生在同页段前的 ~8.7KB 活动结构区
  （含 dyld cache 指针/堆指针/0x80000002… 型编码值），因 delta 只存后态、不存 baseline，
  无法逐字节归因，且该区不属于采样窗口。
- 结论：**LazyRegData 在签名轮内不被写**（两条独立口径——采样 6949 样本 + delta 52 轮整轮差分——一致）。

---

## 9. 仿真初始状态候选字段清单（交付）

| # | 字段 | 类型 | 种子方式 | 置信度 |
|---|---|---|---|---|
| 1 | 镜像基址 B（会话级唯一自由度） | u64 | 直接取会话 mcbase（ASLR） | 实证 37/37 快照 |
| 2 | LazyRegData 表（窗口 1KB = 记录 #234.slot3 + #235..#266；全表 1196 条） | 静态指针表（3 列 + 零列） | **无需额外种值**：按 B 映射镜像即自动复现 | 实证 100% 槽 |
| 3 | M1 计数器 0x3967c28 / 0x396b110 / 0x396b114 | u32×3（逐轮状态） | 若仿真需要 M1 语义：按 delta 观测序列种子（本报告已存 14 会话全序列） | 实证（delta 读取） |
| 4 | token 加密中间量（head8/pieces/rand2/rand3/s1…） | — | **不在本区域**（0 命中）；需走数据驱动差分或 VM 内部路径 | 强否定（本窗口） |
| 5 | 时间/计数器槽位 | — | **本区域不存在**（逐字节证明） | 强否定（本窗口） |

仿真注意：`LazyRegData` 三列指针是**镜像内地址**（数据→`__DATA._D_cstring`，代码→`__BD_TEXT.__text`），
第 4 列为 0；若仿真只映射 `__TEXT/__DATA`（本机 r169 记录：vm<0xe450000 恒等映射），
则 col2 目标（`__BD_TEXT`，vm 0xe450000+，fileoff≠vm）需要单独按段映射表还原。

---

## 10. 局限与未决

- **invoke 前覆盖薄**：n=0 轮（10 个）无样本；部分轮仅 invoke 后样本。结论"冻结"依赖
  跨轮同内容（含 23 个含窗内样本文件）与 delta 独立口径，不依赖单轮时序覆盖。
- **h13 r0 单页 delta 命中未逐字节归因**（无 baseline；变化在窗口外的邻区）。
- **LazyRegData 的语义**（"lazy registration"具体注册什么、col0/col1 指向的
  `_D_cstring` 内字节是字符串/指令流/JIT 模板）未在本任务定案——超出本产物边界，属静态分析任务。
- **x20=base+0x3970000 的旧读法**需复核（§4 勘误）；本报告只主张内容属性，不主张 x20 的用途。
- 采样器 post-stop 继续（§0.1）是**读 data 时的口径事实**；是否修 tkdump 属采集工程决策，不在本任务范围。

---

## 11. 复现

```powershell
cd E:\PythonCodeObject1\ios_reverser_opus
.\.venv\Scripts\python.exe projects\tiktok\scripts\tk_vm_ctx_map.py `
    --json projects\tiktok\artifacts\vm_re\ctx_correlation.json
```

- 依赖：仅标准库 + 仓库内 `tk_argus_pure_final.parse_argus`；只读 `artifacts/` 与
  `binary_analysis/MusicallyCore`，不联网、不接触设备。
- 产物：`artifacts/vm_re/ctx_correlation.json`（`dirs[]` 逐文件明细、`module`、`offset_map`、
  `token_correlation`、`counter_correlation`、`delta_ctx_region_check`、`cross_session_normalized`、
  `simulation_input_candidates`、`conclusions`）。

---

## 12. 与姊妹专题（VM_OPCODE_HANDLERS）的协调 / 对 ctx 读法的硬约束

同目录 `VM_OPCODE_HANDLERS.md`（TVM 分发/opcode 专题）§215/§257 假设
"若 ctx = 模块基址 + 0x3970000，则实例表指针槽 = `0x3970740` / `0x3970960`（文件为 0 ⇒ 运行期填充）"。
本报告对该假设给出**反向约束**（坐标核对 + 采样/delta 证据）：

- 坐标核对（模块偏移 → LazyRegData 记录）：`0x3970740` = 段内 +0x2498 = **记录 292 的第 4 字段**
  （slot3）；`0x3970960` = 段内 +0x26b8 = **记录 309 的第 4 字段**。两者都落在本报告 §4 判定的
  "恒零列"（镜像值 = 0；records 292/309 的其余三列 = 有效镜像指针）。
- 本报告对同一张表（同列）的采样切片（记录 235..266，6949 样本，含 invoke 前/中/后）：
  slot3 **恒 0**，无任何运行期填充；delta 52 轮中该页（0x3970000）**从未出现**。
- 因此：若分发表确以 `ctx+0x740/0x960` 读取指针，则 **ctx ≠ base+0x3970000**——
  实例 ctx 更可能是堆对象（旁证 `VM_PROGRESS.md` R231：签名核入口 x0=ctx=0x282e4db20 为堆地址），
  0x3970000 只是 LazyRegData 的采样落点；把该地址当实例上下文会在 0x740/0x960 读到恒零列。
- 邻域坐标（供两专题互相定位）：姊妹专题的"静态 0x396xxx 表族（0x3960428/0x3960698/0x3966560…）、
  静态槽 0x3960960/968/970/978/980"与本报告 M1 计数器簇 0x3967c28/0x396b110/0x396b114
  同处 `__data` 的同一邻域（差 < 0x7000B）；LazyRegData（0x396e2a8..0x3977828）紧随 `__data` 之后，
  其结束地址 0x3977828 正是姊妹专题"巨型块索引表（380,751×u64，全 `__BD_TEXT` 单调）"的起点。
