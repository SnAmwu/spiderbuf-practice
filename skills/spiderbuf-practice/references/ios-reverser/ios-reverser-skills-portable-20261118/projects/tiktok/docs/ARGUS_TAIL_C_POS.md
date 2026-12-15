# X-Argus：三条样本的空槽下标（2026-10-16）

本轮只读 `projects/tiktok/scripts/tk_argus_tail_xy.py` 的 `determined_ab_ff`，以及它实际调用的 `_xlen`、`w0_of_rand2`、`a_byte`、`b_byte`。解释器是项目 `.venv` 的 `python.exe`。对每条先调用 `determined_ab_ff(rand#2, L)`，再按同一函数源码把 X 里没返回的下标分成两类。

空槽只计源码里实际走到的两处跳过：

- `add` 里 `sym = old[src]`，`old[2]` 是 `None`，`sym is None` 成立后返回，`out.append` 没有执行。
- `xlen >= 8` 的循环里 `copy == 1 and i == 2` 成立，`continue`，`add` 没有被调用。

X 里没返回、又不是这两处跳过的下标，单独列为其余未确定。不并进空槽。不给这些字节写式子。没有做 holdout。没有连设备。没有调用 IDA。没有调用 `sign_argus`。没有改函数。

`L` 使用各条已记录的观察值。`_xlen(L)` 是函数内部的 `16 - L`。

证据类型：对现有函数做控制流走读，并用同一次进程调用 `determined_ab_ff`。X 字节来自已保存 token 的 `parse_argus` 与 `split_tail`。强度：下面的下标、跳过原因和 hex 都是这次走读与这次读取的结果。只覆盖这三条。

## 回放

材料是 `artifacts/r43_real_fourpiece.json` 的 `replay_degenerate.argus_blob226_hex`。`parse_argus` 与 `split_tail` 给出的 X 是 `ff7ffeffff7ffeff`，长度 8。观察值 L 是 8。rand#2 用 `0x111077db`。`w0_of_rand2` 返回 `0x10`。

`_xlen(8)` 得到 8，进入 `xlen >= 8`。`s = 0`，`r = 0`。

`determined_ab_ff(0x111077db, 8)` 返回 6 项，下标 0、1、3、4、5、7。与 `docs/ARGUS_TAIL_IDX26.md` 已写的返回下标相同。

| 跳过 | X 下标 | 源码 | X 字节 |
|---|---:|---|---|
| `old[2]` 为 `None` | 2 | `copy == 0`，`i == 2`，调用 `add(2, 2)` 后返回 | `fe` |
| `copy == 1 and i == 2` | 6 | `base = 4`，`continue`，`add(6, ...)` 没有调用 | `fe` |

X 长度 8，返回列表以外只有这两个下标。其余未确定下标没有。

空槽下标是 2、6。字节是 `fe`、`fe`。这条的空槽字节是同一个。

## R301-00

材料是 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`。token 是 `sign.headers["X-Argus"]`。`parse_argus` 与 `split_tail` 给出的 X 是 `fa874bfffa074b`，长度 7。观察值 L 是 9。`head2 ‖ wvar` 的小端值是 `0x1eaf6319`。`wvar[0]` 与 `w0_of_rand2` 都是 `0xaf`。

`_xlen(9)` 得到 7，进入 `xlen == 7`。该分支只调用 `add(0, 0)`、`add(1, 1)`、`add(3, 3)`、`add(4, 0)`，然后 `return out`。四次 `src` 都不是 2，`old[2]` 没有被读取。`copy == 1 and i == 2` 写在 `xlen >= 8` 里，这次没有执行。

`determined_ab_ff(0x1eaf6319, 9)` 返回 4 项，下标 0、1、3、4。

空槽下标没有。没有空槽字节，所以这条没有「空槽字节是否同一个」可比较。

其余未确定下标是 2、5、6。字节与 `docs/ARGUS_TAIL_X_FE.md` 已写的相同：

| X 下标 | 字节 |
|---:|---|
| 2 | `4b` |
| 5 | `07` |
| 6 | `4b` |

## R301-01

材料是同一 JSON 的 `recs[1]`。X 是 `806cda6546a488ffffc788ff7fc7`，长度 14。观察值 L 是 2。`head2 ‖ wvar` 的小端值是 `0x7007cc35`。`wvar[0]` 与 `w0_of_rand2` 都是 `0x07`。

`_xlen(2)` 得到 14，进入 `xlen >= 8`。`s = 6`，`r = 2`。

`determined_ab_ff(0x7007cc35, 2)` 返回 5 项，下标 7、8、9、11、13。

循环从下标 6 开始。返回列表以外的下标是 0、1、2、3、4、5、6、10、12，与 `docs/ARGUS_TAIL_X_FE.md` 已写的未确定下标相同。其中只有下面三处走到空槽跳过：

| 跳过 | X 下标 | 源码 | X 字节 |
|---|---:|---|---|
| `old[2]` 为 `None` | 6 | `copy == 0`，`i == 0`，`(i + r) & 3` 等于 2，调用 `add(6, 2)` 后返回 | `88` |
| `old[2]` 为 `None` | 10 | `copy == 1`，`i == 0`，`base = 10`，调用 `add(10, 2)` 后返回 | `88` |
| `copy == 1 and i == 2` | 12 | `base = 10`，`continue`，`add(12, ...)` 没有调用 | `7f` |

空槽下标是 6、10、12。字节是 `88`、`88`、`7f`。这三个不全相同：下标 6 和 10 是 `88`，下标 12 是 `7f`。

其余未确定是循环没有访问的前缀下标 0、1、2、3、4、5。字节是 `80`、`6c`、`da`、`65`、`46`、`a4`。

## 三条对照

| 样本 | 空槽下标 | 空槽字节 | 空槽字节是否同一个 | 其余未确定下标 |
|---|---|---|---|---|
| 回放 | 2、6 | `fe`、`fe` | 是 | 无 |
| R301-00 | 无 | 无 | 无空槽字节可比 | 2、5、6 |
| R301-01 | 6、10、12 | `88`、`88`、`7f` | 否 | 0、1、2、3、4、5 |

## 未改动

`tk_argus_tail_xy.py` 没有改。`sign_argus` 没有调用，也没有修改。其他已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只写这份文档。
