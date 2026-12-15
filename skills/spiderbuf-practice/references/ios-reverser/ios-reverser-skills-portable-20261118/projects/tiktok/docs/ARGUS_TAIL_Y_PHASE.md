# X-Argus：187 这一段里三条 Y 是否相同（2026-10-16）

本轮只读 R301-01、R301-02、R301-03 的 Y。时间顺序沿用 `docs/ARGUS_TAIL_L_FORMULA.md` 已写的 khronos 顺序，没有重排 18 条。该顺序里这三条的 pieces 长度都是 187，前面是 R301-00 的 171，后面是 R301-04 的 203。本轮没有重算 pieces 长度。

材料是 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[1]`、`recs[2]`、`recs[3]`。编号沿用 `samples_r301`：`recs[i]` 为 `R301-%02d`。这三条的 `X-Khronos` 分别是 1791816652、1791816654、1791816655，与该文档里 R301-01、R301-02、R301-03 的 khronos 相同。token 是该条 `sign.headers["X-Argus"]`。

`tail18` 的取法与 `parse_argus` 把参数交给 `split_tail` 之前相同：base64 解码 token，用 `aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])` 得到 payload，再取末 18 字节。Y 是 `split_tail(tail18)` 的第三项。函数在 `projects/tiktok/scripts/tk_argus_pure_final.py`。解释器是项目 `.venv` 的 `python.exe`。本轮没有调用 `parse_argus`，没有和 keystream 比，没有调用 `sign_argus`，没有连设备，没有调用 IDA，没有改已有脚本。

证据类型：对这三条已保存 token 做离线读取，Y 只来自这次 `split_tail` 的返回值。强度：下面的 hex 和长度都是这次返回的字节。只覆盖这三条。

## 读出的 Y

| 编号 | 记录 | Y | 长度 |
|---|---|---|---:|
| R301-01 | `recs[1]` | `c7` | 1 |
| R301-02 | `recs[2]` | `e4` | 1 |
| R301-03 | `recs[3]` | `85` | 1 |

## 这段内是否相同

三条 Y 不全同。这段内 Y 不同。

第一处不同的下标是 0。按时间顺序，R301-01 在该下标是 `c7`，R301-02 在该下标是 `e4`。R301-03 在同一下标是 `85`。三条长度都是 1，下标 0 之后没有字节。

## 未改动

`tk_argus_pure_final.py` 没有改。`sign_argus` 没有调用，也没有修改。其他已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只写这份文档。
