# X-Argus：长 tk_step 里有没有 head8（2026-10-15）

只查一件事：在 `artifacts/harvest_*` 里取 3 个 `tk_step` 至少 100 条、且同轮能解析出 X-Argus 的轮次。在各自的 `tk_step` 和 `tk_buf` 里搜该轮 head8 的连续 8 字节，以及把这 8 字节按 4 字节小端拆开得到的两个 u32。三轮都是 0 次就记下轮次、step 条数和 0 命中，然后停止。有命中才记文件、行号、PC 或寄存器。三轮里至少两轮落在同一 PC，才叫同一现场。不连设备。不改 README。不改 `scripts/tk_argus_pure_final.py` 的 `sign_argus`。不打开 h41 轮 0。

## 结论

三轮命中数都是 0。连续 8 字节是 0 次，两个 u32 也是 0 次。step 行里的数值比较同样是 0 次。没有行号、PC 或寄存器可记。没有同一现场。

| 轮次 | step 条数 | buf 条数 | 连续 8 字节 | 前 4 字节 | 后 4 字节 |
|---|---:|---:|---:|---:|---:|
| `v79h220` pid 69692 轮 1 | 3692 | 0 | 0 | 0 | 0 |
| `h132` pid 57895 轮 1 | 2008 | 2048 | 0 | 0 | 0 |
| `h104` pid 52949 轮 1 | 1715 | 2048 | 0 | 0 | 0 |

因此停止。其余合格轮次没有打开。

整条 token 仍未纯算。query、body、khronos、显式 rand#2、rand#3 没有在本轮产出一条 X-Argus。没有 3 条未参与拟合的真 token 逐字节对拍。

## 选轮

`artifacts/harvest_*/.tkd/tk_step_*.bin` 共 811 个文件。h41 轮 0 的 `tk_step_37952_0.bin` 只按文件名跳过，没有打开。其余文件里，长度等于 `4 + n×280` 且 `n ≥ 100` 的有 134 个。再要求四件事同时成立：该 harvest 的 `tkdump.log` 里这个 pid 和轮次只出现一次；这条 `thread: round` 到下一条 `thread: round`（或下一次 `=== tkdump`）之间恰好一条 X-Argus，并且 `parse_argus` 能解开；日志里的 `wrote tk_step_<pid>_<round>.bin n=` 等于文件头；同轮 `tk_buf` 存在，长度等于 `4 + n×80`，`wrote` 的 n 也等于文件头。buf 的 n 可以为 0。这样的轮次有 116 个。

按 step 条数从大到小，再按 harvest 名、轮次、pid 排。取不同 harvest 的前 3 名。这 3 名本来就是全体前 3 名，没有为了换目录丢掉更长的轮次。

head8 取自该轮日志里的那条 X-Argus，用 `tk_argus_pure_final.parse_argus`。三条的 base64 都与同目录 `report.json` 的 `tokens[1]` 相同，`parsed.head8` 也是同一串。三条都是 raw 498、pieces 459。

## 针

8 字节按文件内任意对齐的连续 8 个字节计，跨字段但在文件里挨着的也计。每个 u32 先按整文件任意对齐的那 4 个小端字节计。step 再做数值比较：每条 280 字节记录的指令字、pad、PC 的低 32 位和高 32 位、R0–R31 的低 32 位和高 32 位，等于该 u32 也算。两种算法的次数都写在下面，都是 0。

### v79h220 轮 1

材料在 `artifacts/harvest_20261015_091634_v79h220/.tkd/`。`thread: round 1` 在 `tkdump.log` 第 44680 行。`wrote tk_step_69692_1.bin n=3692` 在第 44685 行。`wrote tk_buf_69692_1.bin n=0` 在第 44687 行。`X-Khronos` 在第 44757 行，值是 `1792027000`。`X-Argus` 在第 44758 行。下一条 `thread: round 2` 在第 44762 行。这一段里只有这一条 X-Argus。

| 针 | 值 |
|---|---|
| 连续 8 字节 | `e3 ea 28 3b 4b bf e6 bd` |
| 前 4 字节的小端 u32 | `0x3b28eae3`，对应字节 `e3 ea 28 3b` |
| 后 4 字节的小端 u32 | `0xbde6bf4b`，对应字节 `4b bf e6 bd` |

`parse_argus` 给出 head8 `e3ea283b4bbfe6bd`，raw 498，pieces 459，head2 `4353`。

### h132 轮 1

材料在 `artifacts/harvest_20261015_025646_h132/.tkd/`。`thread: round 1` 在第 16937 行。`wrote tk_step_57895_1.bin n=2008` 在第 16942 行。`wrote tk_buf_57895_1.bin n=2048` 在第 16944 行。`X-Khronos` 在第 17006 行，值是 `1792004213`。`X-Argus` 在第 17007 行。下一条 `thread: round 2` 在第 17011 行。这一段里只有这一条 X-Argus。

| 针 | 值 |
|---|---|
| 连续 8 字节 | `48 86 5f f0 77 44 2b 97` |
| 前 4 字节的小端 u32 | `0xf05f8648`，对应字节 `48 86 5f f0` |
| 后 4 字节的小端 u32 | `0x972b4477`，对应字节 `77 44 2b 97` |

`parse_argus` 给出 head8 `48865ff077442b97`，raw 498，pieces 459，head2 `a6f2`。

### h104 轮 1

材料在 `artifacts/harvest_20261015_000356_h104/.tkd/`。`thread: round 1` 在第 13860 行。`wrote tk_step_52949_1.bin n=1715` 在第 13865 行。`wrote tk_buf_52949_1.bin n=2048` 在第 13867 行。`X-Khronos` 在第 13929 行，值是 `1791993842`。`X-Argus` 在第 13930 行。同轮 `X-Gorgon` 在第 13931 行，日志到此结束。这一段里只有这一条 X-Argus。

| 针 | 值 |
|---|---|
| 连续 8 字节 | `ac 99 d0 c4 9a 65 b1 48` |
| 前 4 字节的小端 u32 | `0xc4d099ac`，对应字节 `ac 99 d0 c4` |
| 后 4 字节的小端 u32 | `0x48b1659a`，对应字节 `9a 65 b1 48` |

`parse_argus` 给出 head8 `ac99d0c49a65b148`，raw 498，pieces 459，head2 `b181`。

## 文件

六个文件都从第 0 字节扫到末尾。step 的长度等于 `4 + n×280`。buf 的长度等于 `4 + n×80`。表中的三个次数是整文件字节搜索：连续 8 字节、前 4 字节、后 4 字节。step 的寄存器 / 指令字 / pad / PC 数值比较另计，也是 0。

| 文件 | 字节 | 记录 | SHA-256 | 8 字节 | 前 u32 | 后 u32 |
|---|---:|---:|---|---:|---:|---:|
| `tk_step_69692_1.bin` | 1033764 | 3692 | `af05cbe037e15775447fe728ee1c3cdfbfbbe53c301e885742fa779c9a9358db` | 0 | 0 | 0 |
| `tk_buf_69692_1.bin` | 4 | 0 | `df3f619804a92fdb4057192dc43dd748ea778adc52bc498ce80524c014b81119` | 0 | 0 | 0 |
| `tk_step_57895_1.bin` | 562244 | 2008 | `afb81bf06c1907ff60e6e321a4d4ec2e2e4a8d25f03781f60f219265bfbcd3b0` | 0 | 0 | 0 |
| `tk_buf_57895_1.bin` | 163844 | 2048 | `2111020dc9a8b589a99013e92fc8b3bb5a40ee19278d97bbc9c4d36a4c29f8bd` | 0 | 0 | 0 |
| `tk_step_52949_1.bin` | 480204 | 1715 | `133b1e49e91d6fdf5601ef6318010ad74dd4d245740e1a3422b3c5faa81fecac` | 0 | 0 | 0 |
| `tk_buf_52949_1.bin` | 163844 | 2048 | `c14558c75141d8ee4fe3a879493d763c05eb3cd9efabb7d9f288cdd4c72bacd0` | 0 | 0 | 0 |

`tk_buf_69692_1.bin` 的 4 字节是 `00 00 00 00`，没有 80 字节记录。另外两个 buf 的文件头是 `00 08 00 00`，即 2048 条。

## 同一现场

三轮都是 0 次，没有 PC 可以对照。不构成同一现场。116 个合格轮次里的其余 113 个没有搜索。

## 纯算

本轮没有从 query 造出 token。整段 head8 没有被当作纯算输入送进签名函数。整条 X-Argus 纯算未交付。

## 本轮没有做的事

没有连设备。没有改 README。没有改 `sign_argus`。没有打开 h41 轮 0。没有在这三轮 0 命中之后再换一轮。
