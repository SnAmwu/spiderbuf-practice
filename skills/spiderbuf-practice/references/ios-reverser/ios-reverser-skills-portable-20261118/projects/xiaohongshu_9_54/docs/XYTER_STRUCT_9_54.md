# XYTER_STRUCT_9_54 — shield(218) 结构段归属与常量来源静态判定

- 任务：task-30（owner mua954），服务 task-23/task-28；本文件为「独立复核 + 静态补证」交付。
- 版本锚点：小红书 iOS 9.54 / build 9540813，主二进制 `binary_analysis/discover.954.bin`（sha256 d50f4fe6…）。
- 边界：只读证据（artifacts/capture/pure 只读），未连设备；未修改 `docs/XYTER_9_54.md`（devirt 作用域）与 `pure/`。
- 配套：`artifacts/mua954/xyter_struct.json`、`artifacts/mua954/xyter_struct_verify.json`、脚本 `artifacts/mua954/t30_verify_struct2.py`、`t30_c12_replay.py`、`t30_binscan.py`、`t30_b64scan.py`、`t30_f2_probe.py`。

## 0. 结论摘要

| 项 | 判级 | 证据 |
|---|---|---|
| raw162 布局 / 36 条 good 逐字节重建 | **A** | `pure/xyter.py` build_raw 36/36 与真机 raw 完全一致；devirt PT160 dump 对齐 |
| x6 = SHA1(x5‖x7) | **A** | 36/36 |
| x7 = r7(4B) ‖ SHA1(const44_ascii‖r7)(20B) | **A** | 36/36（const44_ascii = `RCQFjxiJjREgJtkZaFhBtMAUZe9mZlRB5XelAoxHE9Y=`） |
| f2 2B（raw[144:146)） | **B+** | 静态填入点已定位：core 0x10d79752c 尾段 u64 v1 低 2B 经 XOR；v1 来源=运行期 VM 状态（非静态常量） |
| trailer 16B（raw[146:162)） | **B+** | 组成=PT[144:160)（v1 高 6B‖tag08/len08‖u64 v2）XOR KS；跨 launch 变（raw[146]/raw[154]），会话材料 |
| KS160 | **B+** | 生成器=RC4 PRGA 静态定位 0x10d796140；二进制无静态表（0 命中）；key/初始 S 来源未定；值恒定，pure 内嵌抽取常量不影响 36/36 |

一句话：`shield = "XY" + b64(raw162)`，`raw162 = 8efe || (PT160 XOR KS160)`；PT160 = 常量头 + x1/x4/x5/x6/x7/sid + 尾部两个 u64（v1/v2）序列化；f2/trailer 均由 VM 尾段运行期状态生成，静态无模板；KS160 由 RC4 变体在运行期生成。

## 1. 独立复核（36 条 good 样本）

数据：`artifacts/xyter/c12_cores_20261109_030115.jsonl`（42 行：idx42 缺 out；idx35-39 五条 K5/K6/K7 全不匹配=抓取错位，排除）→ **36 条 good**。

复核项与结果（脚本 `artifacts/mua954/t30_verify_struct2.py`）：

1. `raw[54:70) = x5 XOR K5`、`raw[72:92) = x6 XOR K6`、`raw[94:118) = x7 XOR K7`：36/36（K5=`41d7b2d2…f8cd`、K6=`9f170814…34dc`、K7=`0ba7cb65…ca3b`）。
2. `x6 == SHA1(x5‖x7)`：36/36。
3. `x7[4:] == SHA1(const44_ascii‖x7[:4])`：36/36。
4. 用 pure 模型 `build_raw(device_id=x4, sid, x5, x6, x7, f2=raw[144:146), trailer=raw[146:162))` 重建 162B：**36/36 逐字节一致**。
5. `out216_utf8 = b64(raw162)`（216 字符）；`shield = "XY" + out216`（218 字符）。
6. 窗内统计：x5 36 唯一、f2 36 唯一、trailer 1 唯一；raw 常量位 100 个（=162−16−20−24−2）。

跨窗口（`ra218_samples_20261109_0226.jsonl`，86 条）：常量位 99 个；特有差异仅 raw[154]（会话材料）；trailer 出现 2 种（`1ef9d578b3756e3dfc02a6fe284a7150` ×81、`11f9d578b3756e3dfc02a6fe284a7150` ×5），与「session/launch 相关」一致。

## 2. raw162 布局定稿（raw 坐标）

| off | len | 字段 | 说明 | 来源 | 级 |
|---|---|---|---|---|---|
| 0:2 | 2 | MAGIC | `8e fe` | ①常量 | A |
| 2:7 | 5 | 常量头 | `00 07 55 69 9b`（PT[0:5)=`02 af fa ec 01` XOR KS） | ①常量 | A |
| 7:9 | 2 | 常量 | `86 a6`（PT[5]=0x0a=x1.type、PT[6]=0x07=x1.len） | ①常量 | A |
| 9:16 | 7 | x1 | `9540813`，XOR `ee917ca5a4c951` | ①常量 | A |
| 16 | 1 | 常量 | `4d`（x4 len=0x24 经 KS） | ①常量 | A |
| 17:53 | 36 | x4 | device_id UUID，XOR 33B 常量 `31c4bc67…2e` | ②设备材料 | A |
| 53 | 1 | 常量 | `fe`（x5 len=0x10） | ①常量 | A |
| 54:70 | 16 | x5 | XOR K5 | ①本地随机 | A |
| 70:72 | 2 | 常量 | `4c 57` | ①常量 | A |
| 72:92 | 20 | x6 | XOR K6；=SHA1(x5‖x7) | ①派生 | A |
| 92:94 | 2 | 常量 | `4d 6a` | ①常量 | A |
| 94:118 | 24 | x7 | XOR K7；=r7‖SHA1(const44‖r7) | ①随机+SHA1 | A |
| 118:120 | 2 | 常量 | `fe 44` | ①常量 | A |
| 120:142 | 22 | sid | 十进制 digits ASCII，XOR `6b691d0c…4c74` | ③透传 | A |
| 142:144 | 2 | 常量 | `c2 34`（PT[140]=0x07、PT[141]=0x08） | ①常量 | A |
| 144:146 | 2 | **f2** | = low2(v1) XOR KS[142:144) | ①运行期状态 | B+ |
| 146:162 | 16 | **trailer** | = (v1[2:8]‖08 08‖v2) XOR KS[144:160) | 会话材料 | B+ |

## 3. PT160 布局（明文坐标，PT = raw[2:] XOR KS160）

| off | len | 字段 | 值/说明 |
|---|---|---|---|
| 0:5 | 5 | header | `02 af fa ec 01`（94 样本恒定） |
| 5 | 1 | x1.type | `0a` |
| 6 | 1 | x1.len | `07` |
| 7:14 | 7 | x1 | `9540813` |
| 14 | 1 | x4.len | `24` |
| 15:51 | 36 | x4 | device_id |
| 51 | 1 | x5.len | `10` |
| 52:68 | 16 | x5 | 随机 |
| 68 | 1 | x6.type | `04` |
| 69 | 1 | x6.len | `14` |
| 70:90 | 20 | x6 | SHA1(x5‖x7) |
| 90 | 1 | x7.type | `05` |
| 91 | 1 | x7.len | `18` |
| 92:116 | 24 | x7 | r7‖SHA1(const44‖r7) |
| 116 | 1 | sid.type | `06` |
| 117 | 1 | sid.len | `16` |
| 118:140 | 22 | sid | digits |
| 140:150 | 10 | u64 v1 序列化 | `07 08 <v1 LE 8B>` |
| 150:160 | 10 | u64 v2 序列化 | `08 08 <v2 LE 8B>` |

（x4/x5 只有长度字节、无 type，是观测事实；x1 的 type 0x0a 在头部区。格式差异列入未解。）

## 4. f2（raw[144:146)）静态定位

- **填入指令/序列化点**：core `0x10d79752c`（XYSS shield 核心，VM/CFF；唯一 caller `0x10d77ad8c` 在 reqAuthority `0x10d77a288` 内）尾段：
  - `0x10d799f8c`：`ldr x8,[x19,#0x6a0]; ldr x8,[x8]; str x8,[x19,#0x6a8]` —— 取 8B 运行期值 v1 存入 VM 槽 ctx+0x6a8；
  - `0x10d79a064`：`ldr x2,[x19,#0x6a8]; ldr x8,[x19,#0x6c0]; add x0,x19,#0x508; mov w1,#8; blr x8` —— 调序列化 helper；
  - helper `0x101b2fae8`：函数体 `sxtb w1,w1; bl push_back; mov w1,#8; bl push_back; sbfx/sbfx… bl push_back ×8`（`0x101b2fb04/10/1c/28/34/40/4c/58/64` 8 个 push 点）⇒ 输出 `[tag][08][u64 LE 8B]` 10 字节。
- **数据来源**：VM 状态槽 ctx+0x6a8（8B，自 ctx+0x6a0 指针解引用）；emu 未模拟该全局 → v1=0；同槽值再序列化为 v2=0x8000000000000000（占位）⇒ 非静态字节。
- **相关性**：36/36 每请求唯一；窗内逐字节 distinct = byte0 72 种、byte1 24、byte2 2、byte3-7 各 1 ⇒ v1 高 6B 会话/进程级、低 2B 请求级；gettimeofday 在序列化前被调用（emu shim），但字节与 ms/us 编码不符（`t30_corr_probe.py` 0/86）。
- raw 侧：`raw[144:146) = PT[142:144) XOR KS[142:144) = low2(v1) XOR KS` ⇒ pure 把它当 2B 输入项正确；语义（时间/随机/计数）**B+ 未定**。

## 5. trailer（raw[146:162)）静态定位

- **组成**（PT 坐标）：`PT[144:160) = v1[2:8] ‖ 0x08 ‖ 0x08 ‖ v2(8B LE)`，共 16B；再 XOR KS[144:160) 得 raw[146:162)。
- **填入点**：同一 VM 尾段第二次序列化 `0x10d79a0b0–0x10d79a0c4`（`w1=8`、`x2=[x19+0x6a8]`、`blr [[x19+0x6c0]]`）；前置 `0x10d79a020–0x10d79a060` 为 VM 条件分支（读 `0x114d1e640/644` 位域 + 混淆常量 `0x7a/0x9bbd`、`0xb7a/0xdbbd`、`0xac51/0x8e81`）。
- **跨 launch**：c12(03:01) 窗恒 `f0f9d578b3756e3d6302a6fe284a7150`；02:26 窗为 `1ef9d578b3756e3dfc02a6fe284a7150`（81）/`11f9…`（5），差异位置 raw[146]（v1 派生）与 raw[154]（v2 派生）⇒ 会话/启动级材料。
- 结论：trailer 不是静态常量，也非时间戳直接编码（已排除 ms/us 编码）；具体生成源与 v1/v2 同源，**B+ 未定**。

## 6. KS160 静态归属

- **生成器（A 级静态）**：`0x10d796140` 起为标准 **RC4 PRGA** 内联展开：
  `add w12,w8,#1; and #0xff; ubfiz x12,#2` → `ldr w13,[x9,x12]`(S[i]) → `add w11,w13,w11`(j) → `and w14,w11,#0xff` → `ldr w15,[x9,x14]`(S[j]) → `str w15,[x9,x12]; str w13,[x9,x14]`（交换）→ `add w12,w15,w13; and #0xff; ldr w12,[x9,w12,uxtw#2]`（S[S[i]+S[j]]）→ `ldrb w13,[x2]; eor w12,w13,w12; strb w12,[x3]`。
  8x 展开写密文，store PC = `0x10d79617c/0x10d7961c4/0x10d7961fc/0x10d79623c/0x10d796284/0x10d7962bc/0x10d7962fc/0x10d79633c`（emu 161 次写观测一致；首写 `0x10d79976c`）。
- **函数上下文**：所在函数 prologue `0x10d796024`：`cmp x1,#0x50; b.lo`（要求长度 ≥80）、`bl 0x10fbadb34`（分配）、`bl 0x10fbadc00`（解析容器）、读 +4/+5 字段后进入 PRGA ⇒ 疑「容器解析 + RC4 变换」路径（KS 可能由该路径从内嵌密文/白盒数据导出）。
- **静态表 0 命中（复核）**：`t30_binscan.py` 对 397MB 全内存镜像（VA 按段映射）扫描：raw 常量段、b64 前缀、C26、tail15、旧 9.38 iOS 头均 n=0；KS160 全 160B / K5/K6/K7 亦 0 命中。
- **RC4 key 候选穷举（0 命中）**：const44_ascii、device_id、`9540813`、`ECFAAF02`、token128(tEuHB…96B)、0x115a6d7b8 16B 白盒常量 XOR 解码结果 `9ead4e7657c31cc7a2f380698b1aa272`，drop ∈ {0,256,768,1024,3072} ⇒ key/初始 S 来源未定位（疑白盒解密）。
- **纯算影响**：KS160 跨 launch 恒定，已恢复 160B 可直接内嵌（白盒抽取常量），不依赖设备/会话；pure 实现 36/36 不受影响。key 来源为**非阻塞未解**。

## 7. 与 Lead/devirt 结论对照

- 与 `pure/xyter.py`（Lead）一致：常量头/字段/len、x1/x4/x5/x6/x7/sid/f2/trailer 切片、K5/K6/K7 均一致；36/36 重建通过。
- 与 devirt 结论一致：PT160 布局、KS 132 位已知、f2/trailer 为运行期输入。
- 补充（本文件新增 A/B 证据）：f2/trailer 的**具体填入指令与 VM 槽**（ctx+0x6a0/0x6a8、helper 0x101b2fae8、两次序列化点）、**尾部 u64 v1/v2 结构**、**KS=RC4 PRGA** 与其容器解析函数上下文、RC4 key 候选排除清单。
- 无冲突结论；devirt 若后续给出 f2/trailer 写监视（task-31），以「本静态候选 + 其动态写入点」交叉验证即可。

## 8. 未解（字段级）

1. RC4 KSA/key 来源：KS160 = RC4 PRGA 输出，但 key/初始 S 未定位（候选 0 命中；疑白盒解密/内嵌密文区）。影响：纯算用内嵌 KS 常量即可，不影响 36/36，但「KS 可现场重算」未证。
2. u64 v1/v2 语义：v1 高 6B 会话级/低 2B 请求级、v2 8B 会话级；时间编码已排除，生成函数/来源未定（候选：会话种子、随机池、启动态）。
3. 格式差异：PT[0:5) 头 `02 af fa ec 01` 的语义（疑 x2=0xecfaaf02 的小端变体 + x3=1）；x4/x5 无 type 而 x6 起有 type=04/05/06/07，格式规则未明。

## 9. 复现

```powershell
# 独立复核（36/36）
F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe projects\xiaohongshu_9_54\artifacts\mua954\t30_verify_struct2.py
# KS 静态扫描 / b64 表扫描
...\python.exe projects\xiaohongshu_9_54\artifacts\mua954\t30_binscan.py
...\python.exe projects\xiaohongshu_9_54\artifacts\mua954\t30_b64scan.py
# emu 复跑（devirt 侧 emu954）
...\python.exe projects\xiaohongshu_9_54\artifacts\mua954\t30_c12_replay.py
```

产物：`artifacts/mua954/xyter_struct_verify.json`、`artifacts/mua954/xyter_struct.json`。

## 10. 版本与工作条件

- App：小红书 iOS 9.54（CFBundleShortVersionString 9.54 / build 9540813）。
- 二进制：`binary_analysis/discover.954.bin` sha256 `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89`。
- 证据类型：静态反汇编（A 级锚点）+ devirt PT/KS dump + 真机动态样本 36 条（A 级输入输出对）。未连设备、未新触发线上请求。
