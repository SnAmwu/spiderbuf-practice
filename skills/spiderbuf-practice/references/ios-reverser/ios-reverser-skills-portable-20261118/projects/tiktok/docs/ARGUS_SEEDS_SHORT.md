# X-Argus：短 pieces 两端能否推出 seeds（2026-10-15）

只核对一件事：`pieces` 长度不是 459 时，用该条自己的长度套端点公式，得到的 2 字节是否等于该 token 的 seeds。发现只用 R301-00 与 R301-01。两字节都相同才打开 R301-15、R301-16、R301-17。不连设备。不改 README。不重测 `docs/ARGUS_SEEDS_FROM_PIECES.md` 里已经否定的五条 459 字节 token。不在 pieces 里搜 `SM3(query)`。

## 结论

公式在发现轮不成立。R301-00 与 R301-01 的公式输出都与 token seeds 逐字节不同，第 0 字节和第 1 字节都不同。因此没有对 R301-15、R301-16、R301-17 调用 `parse_argus`，也没有改 `scripts/tk_argus_pure_final.py` 的 `sign_argus`。

seeds 仍须从 token 取出。pieces、head8、tail 仍须从 token 取出。整条 token 仍未纯算。

## 材料与公式

材料是 `artifacts/r301_argus_session_20261012_225026.json`。`parse_argus` 给出 S1 与 pieces。seeds 是 S1 的前 2 字节。两条的 `randlog` 都有 5 次 `fn=rand`，没有因空 randlog 跳过。R301-09 本轮没有调用 `parse_argus`。

```text
n    = len(pieces)
t    = (~(pieces[n - 1] XOR pieces[n - 2])) & 0xff
out0 = (t + pieces[0]) & 0xff
out1 = ((out0 XOR pieces[n - 1] XOR 0xfe) + pieces[1]) & 0xff
```

公式的输入只有这条 pieces 的四个端点字节。query、body、khronos、rand#2、rand#3 没有进入公式。

| 签 | khronos | head2 | raw | pieces | S1 | 端点 `n-1 n-2 0 1` | t | seeds | 公式输出 |
|---|---:|---|---:|---:|---:|---|---|---|---|
| R301-00 | 1791816651 | `1963` | 210 | 171 | 173 | `3a 72 73 a8` | `b7` | `34bd` | `2a96` |
| R301-01 | 1791816652 | `35cc` | 226 | 187 | 189 | `63 53 dd a4` | `cf` | `086f` | `acd5` |

R301-00 的下标是 `pieces[170]`、`pieces[169]`、`pieces[0]`、`pieces[1]`。R301-01 的下标是 `pieces[186]`、`pieces[185]`、`pieces[0]`、`pieces[1]`。S1 的 SHA-256 前 16 位：R301-00 `693fdd5efb015dbf`，R301-01 `9a0dc0a0efe8781a`。

第 0 字节：R301-00 是 `34` 对 `2a`，R301-01 是 `08` 对 `ac`。第 1 字节：R301-00 是 `bd` 对 `96`，R301-01 是 `6f` 对 `d5`。

## 本轮没有做的事

R301-15、R301-16、R301-17 没有核对。`sign_argus` 未改。T0–T9 未重跑。五条 459 字节长 token 没有重测。
