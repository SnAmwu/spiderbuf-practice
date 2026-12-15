# X-Argus：未确定 X 拼成的 S 是否在 fill_keystream(rand#2) 里（2026-10-16）

本轮只核对已关闭的 `docs/ARGUS_TAIL_X_FE.md` 里 R301-00、R301-01 的未确定 X 字节。每条按下标从小到大拼成一条串 S，再看 S 是否作为连续子串出现在该条自己的 `fill_keystream(rand#2)` 的 32 字节里。不循环铺，不异或，不把窗口滑到 X 的原始下标上。不测 `0xfe`。不和 rand#3 比。

材料是 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`。token 是该条 `sign.headers["X-Argus"]`。解释器是项目 `.venv` 的 `python.exe`。`parse_argus`、`split_tail`、`fill_keystream` 来自 `projects/tiktok/scripts/tk_argus_pure_final.py`。`determined_ab_ff` 来自 `projects/tiktok/scripts/tk_argus_tail_xy.py`。没有调用 `sign_argus`。没有连设备。没有调用 IDA。没有改已有脚本。

证据类型：对这两份已保存 token 做离线逐字节对照，再对现成 `fill_keystream` 的 32 字节做一次 `bytes.find`。强度：下面的 hex、下标和次数都是这次调用的返回值。只覆盖这两条。

## 重算 S

`parse_argus` 与 `split_tail(tail18)` 给出的 X、wvar、L 相同。传入 `determined_ab_ff` 的整数是该条 `head2 ‖ wvar` 的小端值，L 是这条 token 读出的末字节。未确定下标是 X 下标里、这次返回列表没有的那些。S 是这些字节按下标从小到大直接拼接。

| 签 | rand#2 | L | X | 已确定下标 | 未确定下标与字节 | S |
|---|---|---:|---|---|---|---|
| R301-00 | `0x1eaf6319` | 9 | `fa874bfffa074b` | 0、1、3、4 | 2=`4b`，5=`07`，6=`4b` | `4b074b` |
| R301-01 | `0x7007cc35` | 2 | `806cda6546a488ffffc788ff7fc7` | 7、8、9、11、13 | 0=`80`，1=`6c`，2=`da`，3=`65`，4=`46`，5=`a4`，6=`88`，10=`88`，12=`7f` | `806cda6546a488887f` |

上表与 `docs/ARGUS_TAIL_X_FE.md` 的未确定字节一致，没有在这里停止。这些字节都不是 `0xfe`。本轮没有再测 `0xfe`。

## keystream

`fill_keystream` 用的就是现成函数。两条都是 32 字节。rand#2 用上表的观察值。

| 签 | 前 8 字节 | 32 字节 |
|---|---|---|
| R301-00 | `828d7bf1f74f754d` | `828d7bf1f74f754d8e3994f7ab140b42adda277f83f97d8adfb699c2ab2b24cc` |
| R301-01 | `ecdbea96e658feb7` | `ecdbea96e658feb748063f67b0d898ed0e8b48756a1e51a5305ac0fa2a05f9f4` |

## find

在该条自己的 32 字节上调用 `find(S)`。没有命中时返回 `-1`，这里记 0 次，不把 `-1` 写成偏移。

| 签 | S | find 返回 | 次数 |
|---|---|---|---:|
| R301-00 | `4b074b` | `-1` | 0 |
| R301-01 | `806cda6546a488887f` | `-1` | 0 |

两条都是 0 次。这一观察不成立。没有两条共同的偏移可写。没有做 holdout。

## 未改动

`tk_argus_pure_final.py` 没有改。`tk_argus_tail_xy.py` 没有改。`sign_argus` 没有调用，也没有修改。其他已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只写这份文档。
