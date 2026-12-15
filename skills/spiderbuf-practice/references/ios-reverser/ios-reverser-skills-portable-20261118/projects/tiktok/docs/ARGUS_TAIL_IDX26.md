# X-Argus：L=8 时 determined_ab_ff 的下标（2026-10-16）

本轮只读 `projects/tiktok/scripts/tk_argus_tail_xy.py` 的 `determined_ab_ff`，以及它实际调用的 `_xlen`、`w0_of_rand2`、`a_byte`、`b_byte`。输入是已记录回放：rand#2 = `0x111077db`，L = 8（观察值）。Y 本轮不搜。没有连设备。没有调用 IDA。没有调用 `sign_argus`。没有改函数，也没有为下标 2 或 6 加分支。

证据类型：对现有函数做控制流走读，并用项目 `.venv` 的 `python.exe` 调用 `determined_ab_ff(0x111077db, 8)`。强度：下面的下标、名字和字节都是这次调用的返回值。只覆盖这一组 L 与 w0。

## 进入的分支

`_xlen(8)` 得到 `16 - 8 = 8`。`w0_of_rand2(0x111077db)` 取 `LE(rand#2)[2]`，返回 `0x10`。

`a_byte(0x10)` 里 `(0x10 >> 5) & 7` 等于 0，所以 A = `0xFF ^ 0` = `0xff`。`b_byte(0x10)` 等于 `0x7f`。FF 常量是 `0xff`。

```python
old = (A, B, None, FF)
```

`old[2]` 是 `None`，对应名字 `C`。

`xlen >= 8` 成立，走这个分支，末尾 `return out`。同函数里 `xlen == 7`、`xlen == 6`，以及最后的 `for idx, src in ((0, 0), (1, 1), (3, 3))`，这次都没有执行。

该分支里 `s = xlen - 8 = 0`，`r = s & 3 = 0`。`copy` 依次为 0 和 1，`base = s + 4 * copy`。

## 函数确定的下标

`determined_ab_ff(0x111077db, 8)` 返回 6 项，顺序如下：

| 返回名 | X 下标 | 字节 |
|---|---:|---|
| A | 0 | `ff` |
| B | 1 | `7f` |
| FF | 3 | `ff` |
| A | 4 | `ff` |
| B | 5 | `7f` |
| FF | 7 | `ff` |

确定的下标是 0、1、3、4、5、7。

## 下标 2

第一格 `copy == 0`、`i == 2`。条件 `copy == 1 and i == 2` 为假，循环调用 `add(base + i, (i + r) & 3)`，即 `add(2, 2)`。

`add` 取 `sym = old[2]`。`old[2]` 是 `None`。函数在这里返回：

```python
if sym is None or not 0 <= idx < xlen:
    return
```

`sym is None` 成立，`out.append` 没有执行。下标 2 因此不在返回列表里。这次 `r = 0`，`(i + r) & 3` 等于 2，选中的就是这个 `None` 槽。

## 下标 6

第二格 `copy == 1`，`base = 4`。`i == 2` 时下面的条件成立，循环在调用 `add` 之前离开这一轮：

```python
if copy == 1 and i == 2:
    continue
```

`base + i` 等于 6。`add(6, ...)` 没有被调用。函数说明写的是：`|X|>=8` 时，第二格除局部下标 2 以外、符号为 A/B/0xFF 的位置一并返回。本次第二格局部下标 2 就是全局下标 6。

下一轮 `i == 3` 仍执行 `add(7, 3)`，所以下标 7 在结果里。

下标 2 和 6 各自对应上面一条条件：2 进了 `add` 后因 `sym is None` 返回；6 在 `continue` 处被跳过。

## 字节 0xfe 的现成式子

`determined_ab_ff` 的分支按 `xlen` 选择下标，没有一条分支把字节写成字面量 `0xfe`。`tk_argus_tail_xy.py` 里也没有 `0xfe` 这个字面量。

能算出 `0xfe` 的现成式子在 `a_byte`：

```python
return 0xFF ^ ((w0 >> 5) & 7)
```

`((w0 >> 5) & 7) == 1` 时，结果是 `0xFF ^ 1` = `0xfe`。解释器用 `w0 = 0x20` 调用 `a_byte`，返回值是 `0xfe`。该 w0 属于别的输入。本次回放的 `w0` 是 `0x10`，移位结果是 0，A 是 `0xff`，写在下标 0 和 4。这个 `0xfe` 结果留在那个别的 w0 上，不套到 L=8 的下标 2 或 6。

`b_byte` 末尾是 `| 0x07`，低 3 位恒为 7。`0xfe` 的低 3 位是 6，所以 `b_byte` 的结果不是 `0xfe`。FF 常量是 `0xff`。

`docs/ARGUS_REPLAY_TAIL_KNOWN.md` 已记下 X 下标 2 和 6 的观察字节是 `fe`。那是观察值。本轮函数没有返回这两个下标。

## 未改动

`tk_argus_tail_xy.py` 没有改。其他已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只写这份文档。
