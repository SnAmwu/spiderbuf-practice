# X-Argus：tail 的 X/Y 与 keystream 前缀（2026-10-16）

事先只留两个模式，都从 keystream 下标 0 取与 X 或 Y 等长的前缀。只查 R301-00 与 R301-01。不连设备。不调用 IDA。不改 `sign_argus`。不改 `scripts/tk_argus_pure_final.py`。帧内滑窗、未定字节 `U[0]`、seeds 都没有重跑。

## 材料

`artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`。第二条 `fn=rand` 分别是 `0x1eaf6319`、`0x7007cc35`，与事先登记的 rand#2 相同。seeds 没有进入 `fill_keystream`。

解释器是仓库 `.venv\Scripts\python.exe`。X、Y、L 来自 `scripts/tk_argus_pure_final.py` 的 `parse_argus`，并与同文件 `split_tail(tail18)` 的返回对过，两边一致。`scripts/tk_argus_tail_xy.py` 没有另一套拆 X/Y/L 的函数，它调用的也是 `parse_argus`。

`fill_keystream` 复用同文件已有实现，没有另写 SM3。两条 keystream 都是 32 字节。

`sign_argus` 没有被调用。`pieces`、`head8`、`tail`、`frame` 没有送进 `sign_argus`。

## 格子 C

现成函数拆得出 X、Y、L，拆不出 C。

`split_tail` 的返回是 `(x_bytes, wvar, y_bytes, L)`。`parse_argus` 里对应的键是 `tail_x`、`wvar`、`tail_y`、`tail_L`，没有 C。`tk_argus_tail_xy.determined_ab_ff` 写明不含 C，C 槽是 `None`，不返回该字节。

本轮没有按格子相位手写取 C 的下标。C 未读出。L 和 C 都没有生成。

## 对照表

Y 不足 4 字节时，表里只写实际存在的字节。R301-01 的 `|Y|=1`，该格就是这 1 字节。

| 签 | \|X\| | \|Y\| | L | X 前 4 字节 | Y 前 4 字节 | ks 前 4 字节 | X[0] 与 ks[0] | Y[0] 与 ks[0] |
|---|---:|---:|---:|---|---|---|---|---|
| R301-00 | 7 | 8 | 9 | `fa874bff` | `f9e79c71` | `828d7bf1` | 不同：`fa` / `82` | 不同：`f9` / `82` |
| R301-01 | 14 | 1 | 2 | `806cda65` | `c7` | `ecdbea96` | 不同：`80` / `ec` | 不同：`c7` / `ec` |

读出的全长，供核对上表，没有拿去拟合：

| 签 | rand#2 | X | Y | keystream |
|---|---|---|---|---|
| R301-00 | `0x1eaf6319` | `fa874bfffa074b` | `f9e79c71c4104056` | `828d7bf1f74f754d8e3994f7ab140b42adda277f83f97d8adfb699c2ab2b24cc` |
| R301-01 | `0x7007cc35` | `806cda6546a488ffffc788ff7fc7` | `c7` | `ecdbea96e658feb748063f67b0d898ed0e8b48756a1e51a5305ac0fa2a05f9f4` |

## 模式 1

`X` 等于 `ks[0:len(X)]`。

R301-00 的 `X[0]` 是 `fa`，`ks[0]` 是 `82`。R301-01 的 `X[0]` 是 `80`，`ks[0]` 是 `ec`。两条的第 0 字节都不同。模式 1 不成立。没有统计第 0 字节之后的命中个数。

## 模式 2

`Y` 等于 `ks[0:len(Y)]`。

R301-00 的 `Y[0]` 是 `f9`，`ks[0]` 是 `82`。R301-01 的 `Y[0]` 是 `c7`，`ks[0]` 是 `ec`。两条的第 0 字节都不同。模式 2 不成立。没有统计第 0 字节之后的命中个数。

## 结论

两个模式都在第 0 字节失败，本轮在此停止。没有做 XOR，没有换起点，没有打开 R301-15、R301-16、R301-17。没有改 `sign_argus`，没有改 `scripts/tk_argus_pure_final.py`，也没有改 `scripts/tk_argus_tail_xy.py`。

这两条仍只是发现样本。本轮没有把它们写成 holdout，也没有用 holdout 凑交付。X 与 Y 都不是各自 keystream 的前缀。整条 X-Argus 仍未纯算。
