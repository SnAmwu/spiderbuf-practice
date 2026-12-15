# Argus tail：`tk_argus_tail_xy.py` 里没有从 w0 / rand#2 算 L 的式子（2026-10-16）

只读 `projects/tiktok/scripts/tk_argus_tail_xy.py`。没有改脚本，没有回放样本，没有连设备，没有调用 IDA，没有调用 `sign_argus`。

## 结论

该文件里**没有**另一段已经写好的、从 `w0` 或 `rand#2` 算出 `L` 或 `|X|` 的式子。因此本轮不检验 `w0=0x10` / `rand#2=0x111077db` / 观察 `L=8`，也不检验 R301-00、R301-01。

`determined_ab_ff(rand2, L)` 接收 `L`，不算 `L`，不计入。

## 文件里实际有的运算

| 位置 | 输入 | 算出的量 |
|---|---|---|
| `a_byte` | `w0` | A |
| `b_byte` | `w0` | B |
| `w0_of_rand2` | `rand#2` | `w0 = LE(rand#2)[2]` |
| `_xlen` | 调用方传入的 `L` | `\|X\| = 16 - L` |
| `optional_flip_index` | 调用方传入的 `L` | 第二份里可能 XOR `0x80` 的下标 |
| `determined_ab_ff` | `rand#2` 与调用方传入的 `L` | X 里已由 `w0` 与 `L` 决定的 A / B / `0xFF` 槽位 |
| `_scan_harvest` | token，经 `parse_argus` | 读出的 `tail_L`，不是从 `w0` 或 `rand#2` 纯算 |

模块说明写明：`L` 必须由调用方传入；从 token 读出的 `L` 不是纯算输入。`_xlen` 的错误信息也写明该函数不从 token 推导 `L`。`|X| = 16 - L` 的输入是 `L`，不是 `w0` 或 `rand#2`。

## 边界

本文件只记录上述源文件里没有这段式子。不把别处文档或普查表里的对照当成这里的计算公式。

## 其它 `.py`（2026-10-16）

本轮在 `projects/tiktok/scripts` 检索计算 `L` 或 tail 长度的可执行语句。`tk_argus_tail_xy.py` 已在上一节。`split_tail`、`parse_argus` 只读取 token 里已有的 `L`，排除。注释和文档字符串排除。没有连设备，没有调用 IDA，没有调用 `sign_argus`，没有改脚本。

### 搜过的文件名模式

- `projects/tiktok/scripts/*.py`（该目录 452 个 `.py`）
- `projects/tiktok/scripts/tk_argus*.py`

内容模式包括：`L =`、`L = len(`、`16 - L`、`16 - len`、`xlen =`、`tail_L`、`tail_len`、`FAMILY_MARKER`、`tail_marker`、`build_tail`、`wvar_of_rand2`、函数名含 `tail` / `marker` / `xlen` / `w0`，以及参数为 `w0` 或 `rand2` 的 `def`。

### 结果

没有函数以 `rand#2` 或 `w0` 为输入并返回 `L`。因此没有回放 `w0=0x10`、`rand#2=0x111077db`，也没有测 R301-00、R301-01。

同一次检索里，下面三处会算出一个长度，输入都不是 `rand#2` 或 `w0`：

| 位置 | 可执行语句 | 输入 |
|---|---|---|
| `tk_argus_pure_final.build_tail` | `L = len(y_bytes) + 1`，并要求 `L == 16 - len(x_bytes)` | 调用方已给出的 X、Y |
| `tk_argus_pure_final.tail_marker_of` | `FAMILY_MARKER.get(pieces_len)`，表为 `{171: 0x09, 187: 0x02, 203: 0x10}` | `pieces` 长度 |
| `tk_argus_tail_src.check_case` | `n = len(s2) + len(x)` | `parse_argus` 已经读出的 `s2` 与 `tail_x` |

`wvar_of_rand2` 返回 `LE(rand#2)[2:4]`。`sign_argus` 与 `t4_length_law_and_tail` 拿 `split_tail` 读出的 `L` 做相等检查。

## `tail_marker_of` 对一次回放 token（2026-10-16）

只读 `projects/tiktok/scripts/tk_argus_pure_final.py` 里的 `tail_marker_of`，并用 `r43_real_fourpiece.json` 的 `replay_degenerate.argus_blob226_hex` 经 `parse_argus` 取 pieces 长度后调用一次。没有改脚本，没有改表，没有连设备，没有调用 IDA，没有调用 `sign_argus`。

### 定义

`tail_marker_of(pieces_len: int) -> int` 在 `projects/tiktok/scripts/tk_argus_pure_final.py`。

参数 `pieces_len` 是 pieces 的长度。查不到时抛 `ArgusMaterialMissing`，错误信息写明已知族只有 171 / 187 / 203。输入不是 `w0`，也不是 `rand#2`。

返回值是 `FAMILY_MARKER.get(pieces_len)`。表是 `{171: 0x09, 187: 0x02, 203: 0x10}`。表上方注释把这个整数称为 tail 末字节标记。模块说明 [F] 写明：该标记等于 tail18 的末字节，并且等于 18 字节 tail 里从 wvar 起点到 tail 末尾的字节数。`build_tail` 与 `split_tail` 把这个末字节记为 `L`。注释把返回值说成族标记，并把它和 `L` 当成同一个字节，没有说它是另一个不同的字节。

### 观察与调用

`parse_argus` 的第一行是 `base64.b64decode`。材料字段是 hex，因此先 `bytes.fromhex` 得到 226 字节，再 `base64.b64encode` 送入。这是调用前的编码转换，没有改函数。

`parse_argus` 返回的 `pieces_len` 是 187，`len(pieces)` 也是 187。这个 187 是这次回放 token 的观察值。

`tail_marker_of(187)` 返回整数 `2`（表项 `187: 0x02`）。`2` 不等于观察到的 `L=8`。

注释没有把返回值说成 `L` 以外的另一个字节，所以没有再拿别的字段比。到此停止，没有改表，也没有改去对别的字段凑数。

## `tail_marker_of` 对 R301-00 与 R301-01（2026-10-16）

同一对照用 `projects/tiktok/scripts/tk_argus_pure_final.py` 里的 `parse_argus`、`tail_marker_of`、`split_tail`。解释器是项目 `.venv` 的 `python.exe`。材料是 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`，即 R301-00、R301-01。token 是该条 `sign.headers["X-Argus"]`，原样交给 `parse_argus`。没有重测上一节的回放 token。没有做 R301-15。没有改脚本，没有改 `FAMILY_MARKER`，没有连设备，没有调用 IDA，没有调用 `sign_argus`。

`pieces` 长度用 `parse_argus` 返回的 `pieces_len`，并与 `len(pieces)` 对照。`tail_marker_of` 的参数就是这个 `pieces_len`。`L` 是 `split_tail(tail18)` 返回的第四项；该函数把这一项取成 `tail18` 的末字节。这个 `L` 是从 token 读出的观察值。

### R301-00（recs[0]）

`pieces_len` 是 171，`len(pieces)` 也是 171。`tail_marker_of(171)` 返回整数 `9`（表项 `171: 0x09`）。`split_tail` 给出的 `L` 是 `9`，`tail18` 末字节也是 `9`。返回值与观察到的 `L` 相等。

### R301-01（recs[1]）

`pieces_len` 是 187，`len(pieces)` 也是 187。`tail_marker_of(187)` 返回整数 `2`（表项 `187: 0x02`）。`split_tail` 给出的 `L` 是 `2`，`tail18` 末字节也是 `2`。返回值与观察到的 `L` 相等。

两条都是返回值等于观察到的 `L`。没有改表。

## R301 会话全部 18 条（2026-10-16）

材料是 `artifacts/r301_argus_session_20261012_225026.json` 的全部 `recs`，共 18 条。编号沿用 `samples_r301`：`recs[i]` 为 `R301-%02d`。token 是该条 `sign.headers["X-Argus"]`，原样交给 `parse_argus`。

函数是 `projects/tiktok/scripts/tk_argus_pure_final.py` 里现成的 `parse_argus`、`tail_marker_of`、`split_tail`。解释器是项目 `.venv` 的 `python.exe`。没有重跑上一节的回放 token。R301-00、R301-01 只作为这 18 条里的第 0、1 条计入，不另写计算过程。没有改脚本，没有改 `FAMILY_MARKER`，没有改 `sign_argus`，没有连设备，没有调用 IDA。

`pieces` 长度是 `parse_argus` 返回的 `pieces_len`，并与 `len(pieces)` 对照；18 条两者相同。`tail_marker_of` 的参数就是这个 `pieces_len`。18 条都返回整数，没有抛异常，也没有返回 `None`。`L` 是 `split_tail(tail18)` 的第四项；18 条都与 `tail18` 末字节、以及 `parse_argus` 的 `tail_L` 相同。`L` 和 `pieces` 长度都是从 token 读出的观察值。返回值与 `L` 是否相等，是这两项观察的对照，不是纯算交付。

| 编号 | pieces 长度 | marker | L | 对照 |
|---|---:|---:|---:|---|
| R301-00 | 171 | 9 | 9 | 相等 |
| R301-01 | 187 | 2 | 2 | 相等 |
| R301-02 | 187 | 2 | 2 | 相等 |
| R301-03 | 187 | 2 | 2 | 相等 |
| R301-04 | 203 | 16 | 16 | 相等 |
| R301-05 | 203 | 16 | 16 | 相等 |
| R301-06 | 203 | 16 | 16 | 相等 |
| R301-07 | 203 | 16 | 16 | 相等 |
| R301-08 | 203 | 16 | 16 | 相等 |
| R301-09 | 203 | 16 | 16 | 相等 |
| R301-10 | 171 | 9 | 9 | 相等 |
| R301-11 | 171 | 9 | 9 | 相等 |
| R301-12 | 187 | 2 | 2 | 相等 |
| R301-13 | 187 | 2 | 2 | 相等 |
| R301-14 | 187 | 2 | 2 | 相等 |
| R301-15 | 203 | 16 | 16 | 相等 |
| R301-16 | 203 | 16 | 16 | 相等 |
| R301-17 | 203 | 16 | 16 | 相等 |

总条数 18。相等 18。不相等 0。没有不相等记录。没有改代码，也没有改表。

这 18 条只覆盖本文件里的 `recs`。上一节回放 token（pieces 187，marker 返回 2，观察到的 `L` 为 8，不相等）不在这 18 条里，本轮没有重测。

## URL 的 count 与 pieces 长度（2026-10-16）

材料仍是 `artifacts/r301_argus_session_20261012_225026.json` 的全部 `recs`，共 18 条。编号沿用 `samples_r301`：`recs[i]` 为 `R301-%02d`。没有重测上一节的回放 token。没有改脚本，没有改 `FAMILY_MARKER`，没有改 `sign_argus`，没有连设备，没有调用 IDA。

pieces 长度是 `projects/tiktok/scripts/tk_argus_pure_final.py` 里现成 `parse_argus` 返回的 `pieces_len`。token 是该条 `sign.headers["X-Argus"]`，原样交给 `parse_argus`。18 条的 `pieces_len` 都与 `len(pieces)` 相同。这个长度是从 token 读出的观察值。

`count` 从该条 `url` 的 query 参数 `count` 读取。18 条的 query 都是 `aid=1233&count=<值>`，参数 `count` 各出现一次。没有缺失。

解释器是项目 `.venv` 的 `python.exe`。

| 编号 | count | pieces 长度 |
|---|---:|---:|
| R301-00 | 10 | 171 |
| R301-01 | 10 | 187 |
| R301-02 | 10 | 187 |
| R301-03 | 10 | 187 |
| R301-04 | 10 | 203 |
| R301-05 | 11 | 203 |
| R301-06 | 12 | 203 |
| R301-07 | 10 | 203 |
| R301-08 | 10 | 203 |
| R301-09 | 10 | 203 |
| R301-10 | 10 | 171 |
| R301-11 | 10 | 171 |
| R301-12 | 10 | 187 |
| R301-13 | 10 | 187 |
| R301-14 | 10 | 187 |
| R301-15 | 11 | 203 |
| R301-16 | 12 | 203 |
| R301-17 | 10 | 203 |

每个 `count` 值对应的 pieces 长度：

| count | pieces 长度 | 条数 |
|---|---|---:|
| 10 | 171、187、203 | 14 |
| 11 | 203 | 2 |
| 12 | 203 | 2 |

`count=10` 对应 171、187、203 三种 pieces 长度。count 不能唯一决定 pieces 长度。到此停止，没有再查别的原因。没有改代码。

## 按 khronos 排列后 pieces 长度是否各占一段（2026-10-16）

材料仍是 `artifacts/r301_argus_session_20261012_225026.json` 的全部 `recs`，共 18 条。编号沿用 `samples_r301`：`recs[i]` 为 `R301-%02d`。`khronos` 是该条 `sign.headers["X-Khronos"]` 的整数值，与 `samples_r301` 相同。pieces 长度是 `projects/tiktok/scripts/tk_argus_pure_final.py` 里 `parse_argus` 返回的 `pieces_len`。token 是该条 `sign.headers["X-Argus"]`，原样交给 `parse_argus`。解释器是项目 `.venv` 的 `python.exe`。18 条的 `pieces_len` 都与 `len(pieces)` 相同。没有重算上一节的 count 表。没有改脚本，没有改 `sign_argus`，没有连设备，没有调用 IDA。

18 个 `khronos` 互不相同。按 `khronos` 从小到大排列后，顺序与 `recs` 下标顺序相同。

| 编号 | khronos | pieces 长度 |
|---|---:|---:|
| R301-00 | 1791816651 | 171 |
| R301-01 | 1791816652 | 187 |
| R301-02 | 1791816654 | 187 |
| R301-03 | 1791816655 | 187 |
| R301-04 | 1791816656 | 203 |
| R301-05 | 1791816657 | 203 |
| R301-06 | 1791816659 | 203 |
| R301-07 | 1791816660 | 203 |
| R301-08 | 1791816663 | 203 |
| R301-09 | 1791816664 | 203 |
| R301-10 | 1791816691 | 171 |
| R301-11 | 1791816692 | 171 |
| R301-12 | 1791816693 | 187 |
| R301-13 | 1791816694 | 187 |
| R301-14 | 1791816696 | 187 |
| R301-15 | 1791816697 | 203 |
| R301-16 | 1791816698 | 203 |
| R301-17 | 1791816699 | 203 |

按这个顺序，同一种 pieces 长度的记录之间有另一种长度。

结论：穿插。

第一处是 R301-00 与 R301-10，pieces 长度都是 171。按 khronos 从小到大，R301-00 在前，R301-10 在后，两条之间有 pieces 长度不是 171 的记录。187 要到 R301-12 才再次出现并被隔开，203 要到 R301-15 才再次出现并被隔开。没有改代码。

## sess 在 pieces 长度回到 171 的边界（2026-10-16）

材料仍是 `artifacts/r301_argus_session_20261012_225026.json` 的全部 `recs`，共 18 条。编号沿用 `samples_r301`：`recs[i]` 为 `R301-%02d`。时间顺序沿用上一节已写的 khronos 顺序，与 `recs` 下标顺序相同。上一节里 R301-09 的 pieces 长度是 203，下一条 R301-10 是 171。本轮只读每条顶层字段 `sess`，记录它是否与上一条相同。没有重比 Y。没有重算 pieces 长度。没有改脚本，没有改 `sign_argus`，没有连设备，没有调用 IDA。

证据类型：对这 18 条已保存记录做离线字段比较。强度：下面的相同或不同来自 `json` 读出的 `sess` 彼此是否相等。只覆盖这 18 条。

18 条的 `sess` 都存在，没有缺失。类型都是整数，不是长字符串，也不像 cookie，所以不写原文，也不写长度。

| 编号 | 与上一条 |
|---|---|
| R301-00 | 无上一条 |
| R301-01 | 相同 |
| R301-02 | 相同 |
| R301-03 | 相同 |
| R301-04 | 相同 |
| R301-05 | 相同 |
| R301-06 | 相同 |
| R301-07 | 相同 |
| R301-08 | 不同 |
| R301-09 | 相同 |
| R301-10 | 相同 |
| R301-11 | 相同 |
| R301-12 | 相同 |
| R301-13 | 相同 |
| R301-14 | 相同 |
| R301-15 | 相同 |
| R301-16 | 相同 |
| R301-17 | 相同 |

18 条里不同的 `sess` 有 2 个。

R301-09 与 R301-10 的 `sess` 相同。pieces 长度从 203 回到 171 的这条边界上，`sess` 没有变化。相邻比较里，唯一一次不同是 R301-08 相对 R301-07。没有改代码。
