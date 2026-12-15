# X-Argus：R301-00 与 R301-01 未确定 X 是否都是 0xfe（2026-10-16）

本轮只核对 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`，即 R301-00、R301-01。解释器是项目 `.venv` 的 `python.exe`。`parse_argus`、`split_tail` 来自 `projects/tiktok/scripts/tk_argus_pure_final.py`。`determined_ab_ff`、`w0_of_rand2` 来自 `projects/tiktok/scripts/tk_argus_tail_xy.py`。

token 是该条 `sign.headers["X-Argus"]`。`parse_argus` 取出 `tail18`、`head2`、`wvar`、`tail_x`、`tail_L`。再对这份 `tail18` 调用 `split_tail`。两边的 `X`、`wvar`、`L` 相同。`Y` 没有读取。没有做 R301-15、R301-16、R301-17。没有调用 `sign_argus`。没有连设备。没有调用 IDA。没有改已有脚本。没有给这些字节写生成式。没有和 rand#3 比较。

证据类型：对这两份已保存 token 做离线逐字节对照。强度：下面的 hex、下标和个数都是这次调用的返回值。只覆盖这两条。

## L 与 w0

`L` 是 `split_tail` 返回的末字节，也是 `parse_argus` 的 `tail_L`。这是观察值。

`w0` 是同一条 token 的 `wvar[0]`。这是观察值。传入 `determined_ab_ff` 的整数是该条 `head2 ‖ wvar` 的小端值。`w0_of_rand2` 对这个整数给出的字节与 `wvar[0]` 相同。

| 签 | 观察 L | 观察 w0 | wvar | head2 ‖ wvar 小端 | 预期 w0 | 相同 |
|---|---:|---|---|---|---|---|
| R301-00 | 9 | `0xaf` | `af1e` | `0x1eaf6319` | `0xaf` | 是 |
| R301-01 | 2 | `0x07` | `0770` | `0x7007cc35` | `0x07` | 是 |

两条 w0 都与预期相同，没有在这里停止。

## 未确定的 X

`|X|` 是 `split_tail` 给出的 X 长度。R301-00 的 X 是 `fa874bfffa074b`，长度 7。R301-01 的 X 是 `806cda6546a488ffffc788ff7fc7`，长度 14。

调用是 `determined_ab_ff(0x1eaf6319, 9)` 与 `determined_ab_ff(0x7007cc35, 2)`。传入的 9 和 2 就是上表的观察值 L。未确定下标是 X 下标里、这次返回列表没有的那些。只要有一个这样的字节不是 `0xfe`，该条失败。

R301-00 返回 4 项，下标 0、1、3、4。未确定 3 个：

| X 下标 | 字节 |
|---:|---|
| 2 | `4b` |
| 5 | `07` |
| 6 | `4b` |

这 3 个都不是 `0xfe`。R301-00 失败。

R301-01 返回 5 项，下标 7、8、9、11、13。未确定 9 个：

| X 下标 | 字节 |
|---:|---|
| 0 | `80` |
| 1 | `6c` |
| 2 | `da` |
| 3 | `65` |
| 4 | `46` |
| 5 | `a4` |
| 6 | `88` |
| 10 | `88` |
| 12 | `7f` |

这 9 个都不是 `0xfe`。R301-01 失败。

两条都不是全部 `0xfe`。这些字节只按读到的 hex 列出。`L` 仍是从 token 读出的观察值。

## 未改动

`tk_argus_pure_final.py` 没有改。`tk_argus_tail_xy.py` 没有改。`sign_argus` 没有调用，也没有修改。其他已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只写这份文档。
