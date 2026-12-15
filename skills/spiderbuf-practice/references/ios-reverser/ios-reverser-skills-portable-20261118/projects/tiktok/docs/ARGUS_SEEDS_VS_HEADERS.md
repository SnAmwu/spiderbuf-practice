# X-Argus：seeds 是否等于 Gorgon / Ladon 的 2 字节（2026-10-15）

只比较 seeds 是否等于下面某一处的 2 字节。发现只用 R301-00 与 R301-01。两签都逐字节相同，该处才成立。不连设备。不改 README。不把 `L` 去对 khronos 低字节。

## 结论

`artifacts/r301_argus_session_20261012_225026.json` 的 18 条记录都有 `X-Gorgon` 和 `X-Ladon`。每条 `sign.headers` 的键都是 `X-Argus`、`X-Gorgon`、`X-Khronos`、`X-Ladon`。

三处在发现轮都不成立。R301-00 与 R301-01 的 seeds 和下面三处的 2 字节都不同，第 0 字节和第 1 字节都不同。因此没有把 R301-15、R301-16、R301-17 当作接受核对，也没有改 `scripts/tk_argus_pure_final.py` 的 `sign_argus`。

seeds 仍须从 token 取出。pieces、head8、tail 仍须从 token 取出。整条 token 仍未纯算。

## 材料与切片

记录按 `recs` 下标编号，R301-00 是下标 0，R301-01 是下标 1。`parse_argus` 给出 S1。seeds 是 S1 的前 2 字节。两条的 S1 SHA-256 前 16 位与 `ARGUS_SEEDS_SHORT.md` 已发表的值一致：R301-00 `693fdd5efb015dbf`，R301-01 `9a0dc0a0efe8781a`。

三处切片：

1. `X-Gorgon` 按十六进制解码后的前 2 字节，即解码结果的 `[0:2]`。两条解码后都是 26 字节。
2. `X-Ladon` 按标准 base64 解码后的前 2 字节，即解码结果的 `[0:2]`。两条解码后都是 36 字节。
3. 同一段 Ladon 解码结果跳过前 4 字节后的接下来 2 字节，即 `[4:6]`。

| 签 | khronos | head2 | raw | S1 | pieces | seeds | Gorgon `[0:2]` | Ladon `[0:2]` | Ladon `[4:6]` |
|---|---:|---|---:|---:|---:|---|---|---|---|
| R301-00 | 1791816651 | `1963` | 210 | 173 | 171 | `34bd` | `8404` | `473c` | `17fa` |
| R301-01 | 1791816652 | `35cc` | 226 | 189 | 187 | `086f` | `8404` | `0bba` | `4936` |

R301-00 的 Gorgon 解码 26 字节是 `8404205d008072c068a5d8f6786aafe34d05bfe2f3a665c8c4a1`。Ladon 解码 36 字节是 `473c7f0a17fa8f3378959a7663b2cf890acd3cc55ba2e8c6ed5afac684251dffb89e84b8`。前 4 字节是 `473c7f0a`，`[4:6]` 是 `17fa`。

R301-01 的 Gorgon 解码 26 字节是 `840440690080242e4e69277a26378d69926183301c106dca118a`。Ladon 解码 36 字节是 `0bbaa54e49369ec8b36dac8ca07abd637b6e581a703db28770a54a3c001c8c43c20c00dc`。前 4 字节是 `0bbaa54e`，`[4:6]` 是 `4936`。

第 0 字节：R301-00 的 seeds 是 `34`，三处是 `84`、`47`、`17`。R301-01 的 seeds 是 `08`，三处是 `84`、`0b`、`49`。第 1 字节：R301-00 的 seeds 是 `bd`，三处是 `04`、`3c`、`fa`。R301-01 的 seeds 是 `6f`，三处是 `04`、`ba`、`36`。

## 本轮没有做的事

R301-15、R301-16、R301-17 没有进入接受核对。`sign_argus` 未改。没有从 query、khronos 或显式随机数改写 seeds 的取值。未连设备。未改 README。
