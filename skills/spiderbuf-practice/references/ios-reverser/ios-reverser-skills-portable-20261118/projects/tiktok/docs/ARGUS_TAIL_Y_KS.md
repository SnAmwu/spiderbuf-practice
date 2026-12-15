# X-Argus：Y 是否在 fill_keystream(rand#2) 里（2026-10-16）

本轮只核对两条样本自己的 Y，是否作为连续子串出现在该条自己的 `fill_keystream(rand#2)` 的 32 字节里。`docs/ARGUS_TAIL_X_KS.md` 已关闭，本轮没有再测 X。R301-01 的 `|Y|=1`，本轮跳过。

材料：回放 token 是 `artifacts/r43_real_fourpiece.json` 的 `replay_degenerate.argus_blob226_hex`，226 字节整段做 base64 后交给 `parse_argus`。R301-00 是 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`，token 是该条 `sign.headers["X-Argus"]`。解释器是项目 `.venv` 的 `python.exe`。`parse_argus`、`split_tail`、`fill_keystream` 来自 `projects/tiktok/scripts/tk_argus_pure_final.py`。没有调用 `sign_argus`。没有连设备。没有调用 IDA。没有改已有脚本。

证据类型：对这两份已保存 token 做离线逐字节对照，再对现成 `fill_keystream` 的 32 字节做一次 `bytes.find`。强度：下面的 hex 和次数都是这次调用的返回值。只覆盖这两条。

## 读出的 Y

回放这条的 `split_tail(tail18)` 给出 `Y=0105165b6cb0f9`，长度 7。`parse_argus` 的 `tail_y` 与这次 `split_tail` 的 Y 相同，也与本轮给定的 `0105165b6cb0f9` 相同。rand#2 用给定的 `0x111077db`。

R301-00 的 `split_tail(tail18)` 给出 `Y=f9e79c71c4104056`，长度 8。`parse_argus` 的 `tail_y` 与这次 `split_tail` 的 Y 相同。这串与 `docs/ARGUS_OPEN_FORMULA`、`docs/ARGUS_TAIL_VS_KS` 写过的 `f9e79c71c4104056` 一致，所以没有在这里停止。该条 randlog 里第二次 `rand` 是 `0x1eaf6319`，与本轮使用的 rand#2 相同。

| 签 | rand#2 | Y | \|Y\| |
|---|---|---|---:|
| 回放 | `0x111077db` | `0105165b6cb0f9` | 7 |
| R301-00 | `0x1eaf6319` | `f9e79c71c4104056` | 8 |

## keystream

`fill_keystream` 用的就是现成函数。两条都是 32 字节。比较范围就是这 32 字节，没有把 keystream 接长后再找。

回放的前 4 字节是 `6948a4ec`，与本轮要求的开头相同。

| 签 | 前 8 字节 | 32 字节 |
|---|---|---|
| 回放 | `6948a4ec99ad3442` | `6948a4ec99ad3442bfb90d1671165fc626bbdbe837aa0294f110941d61915f29` |
| R301-00 | `828d7bf1f74f754d` | `828d7bf1f74f754d8e3994f7ab140b42adda277f83f97d8adfb699c2ab2b24cc` |

## find

在该条自己的 32 字节上调用 `find(Y)`。没有命中时返回 `-1`，这里记 0 次，不把 `-1` 写成偏移。

| 签 | Y | find 返回 | 次数 |
|---|---|---|---:|
| 回放 | `0105165b6cb0f9` | `-1` | 0 |
| R301-00 | `f9e79c71c4104056` | `-1` | 0 |

两条都是 0 次。Y 作为该条自己 32 字节 keystream 连续子串这一观察不成立。没有两条共同的偏移可写。没有做别的切片。

## 未改动

`tk_argus_pure_final.py` 没有改。`tk_argus_tail_xy.py` 没有改。`sign_argus` 没有调用，也没有修改。其他已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只写这份文档。
