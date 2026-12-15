# X-Argus：seeds 是否等于 Gorgon CT / Ladon h32 的 2 字节（2026-10-16）

只比较 seeds 的第 0 字节是否等于下面某一处的第 0 字节。发现只用 R301-00 与 R301-01。两签第 0 字节都相同，该处才成立。不连设备。不改 README。不比较 Gorgon `[0:2]`、Ladon `[0:2]`、Ladon `[4:6]`。不做 pieces 滞后 171/187/203。

## 结论

`artifacts/r301_argus_session_20261012_225026.json` 共 18 条记录。R301-00 与 R301-01 的 `sign.headers` 键都是 `X-Argus`、`X-Gorgon`、`X-Khronos`、`X-Ladon`。

三处在发现轮都不成立。R301-00 与 R301-01 在这三处的第 0 字节都和各自 seeds 的第 0 字节不同，第 1 字节也不同。因此没有把 R301-15、R301-16、R301-17 当作接受核对，也没有改 `scripts/tk_argus_pure_final.py` 的 `sign_argus`。没有用 `tk_sign_pure` 或 `tk_ladon_pure_final` 从 query、khronos、显式 rand 去算这 2 字节。

seeds 仍须从 token 取出。整条 token 仍未纯算。

## 材料与切片

记录按 `recs` 下标编号，R301-00 是下标 0，R301-01 是下标 1。`parse_argus` 给出 S1。seeds 是 S1 的前 2 字节。两条的 S1 SHA-256 前 16 位与 `ARGUS_SEEDS_SHORT.md` 已发表的值一致：R301-00 `693fdd5efb015dbf`，R301-01 `9a0dc0a0efe8781a`。

三处切片：

1. `X-Gorgon` 按十六进制解码后的 `[6:8]`。两条解码后都是 26 字节。
2. 同一段 Gorgon 解码结果的 `[8:10]`。
3. `X-Ladon` 按标准 base64 解码，h32 从偏移 4 开始共 32 字节，比较的是 h32 的 `[8:10]`。两条 Ladon 解码后都是 36 字节，h32 都是 32 字节。

| 签 | khronos | S1 | seeds | Gorgon `[6:8]` | Gorgon `[8:10]` | h32 `[8:10]` |
|---|---:|---:|---|---|---|---|
| R301-00 | 1791816651 | 173 | `34bd` | `72c0` | `68a5` | `63b2` |
| R301-01 | 1791816652 | 189 | `086f` | `242e` | `4e69` | `a07a` |

R301-00 的 Gorgon 解码 26 字节是 `8404205d008072c068a5d8f6786aafe34d05bfe2f3a665c8c4a1`。`[6:8]` 是 `72c0`，`[8:10]` 是 `68a5`。Ladon 解码 36 字节是 `473c7f0a17fa8f3378959a7663b2cf890acd3cc55ba2e8c6ed5afac684251dffb89e84b8`。h32 是 `17fa8f3378959a7663b2cf890acd3cc55ba2e8c6ed5afac684251dffb89e84b8`，`[8:10]` 是 `63b2`。

R301-01 的 Gorgon 解码 26 字节是 `840440690080242e4e69277a26378d69926183301c106dca118a`。`[6:8]` 是 `242e`，`[8:10]` 是 `4e69`。Ladon 解码 36 字节是 `0bbaa54e49369ec8b36dac8ca07abd637b6e581a703db28770a54a3c001c8c43c20c00dc`。h32 是 `49369ec8b36dac8ca07abd637b6e581a703db28770a54a3c001c8c43c20c00dc`，`[8:10]` 是 `a07a`。

第 0 字节：R301-00 的 seeds 是 `34`，三处是 `72`、`68`、`63`。R301-01 的 seeds 是 `08`，三处是 `24`、`4e`、`a0`。第 1 字节：R301-00 的 seeds 是 `bd`，三处是 `c0`、`a5`、`b2`。R301-01 的 seeds 是 `6f`，三处是 `2e`、`69`、`7a`。

## 本轮没有做的事

R301-15、R301-16、R301-17 没有进入接受核对。`sign_argus` 未改。没有从 query、khronos 或显式随机数改写 seeds 的取值。未连设备。未改 README。未改代码。
