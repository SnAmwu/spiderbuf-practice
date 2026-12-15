# X-Argus：head8 是否等于 X-Ladon 的 h32 前 8 字节（2026-10-15）

只比较 `parse_argus` 给出的 head8 是否等于 X-Ladon 解码后 h32 的前 8 字节。发现只用 R301-00 与 R301-01。两签都逐字节相同，该关系才成立。不连设备。不改 README。本轮不比较 seeds。

## 结论

发现轮不成立。R301-00 与 R301-01 的 head8 和 `h32[0:8]` 都不同，各自 8 个字节全部不同。因此 R301-15、R301-16、R301-17 没有进入接受核对。这 5 条的 r4 也没有去对 `LE32(rand#2)` 或 `LE32(rand#3)`。`scripts/tk_argus_pure_final.py` 的 `sign_argus` 未改。

head8 仍须从 token 取出。整条 token 仍未纯算。

## 材料与切片

记录按 `recs` 下标编号，R301-00 是下标 0，R301-01 是下标 1。材料是 `artifacts/r301_argus_session_20261012_225026.json`。两条 `sign.headers` 都有 `X-Argus` 与 `X-Ladon`。

head8 来自 `scripts/tk_argus_pure_final.py` 的 `parse_argus`，即 `untransform(S2)` 的前 8 字节，长度 8。

X-Ladon 按标准 base64 解码。两条解码后都是 36 字节。前 4 字节记为 r4，后面 32 字节记为 h32。比较的是 `h32[0:8]`，也就是整段解码的 `[4:12]`。r4 只用来切开 h32，本轮没有拿它去对显式 rand。

| 签 | khronos | head8 | h32[0:8] | 不同字节数 |
|---|---:|---|---|---:|
| R301-00 | 1791816651 | `0083cef325fb2152` | `17fa8f3378959a76` | 8 |
| R301-01 | 1791816652 | `648147cfbc721bdb` | `49369ec8b36dac8c` | 8 |

R301-00 逐字节（head8 / h32[0:8]）：`00/17` `83/fa` `ce/8f` `f3/33` `25/78` `fb/95` `21/9a` `52/76`。

R301-01 逐字节（head8 / h32[0:8]）：`64/49` `81/36` `47/9e` `cf/c8` `bc/b3` `72/6d` `1b/ac` `db/8c`。

R301-00 的 Ladon 解码 36 字节是 `473c7f0a17fa8f3378959a7663b2cf890acd3cc55ba2e8c6ed5afac684251dffb89e84b8`。r4 是 `473c7f0a`。h32 是 `17fa8f3378959a7663b2cf890acd3cc55ba2e8c6ed5afac684251dffb89e84b8`，前 8 字节是 `17fa8f3378959a76`。

R301-01 的 Ladon 解码 36 字节是 `0bbaa54e49369ec8b36dac8ca07abd637b6e581a703db28770a54a3c001c8c43c20c00dc`。r4 是 `0bbaa54e`。h32 是 `49369ec8b36dac8ca07abd637b6e581a703db28770a54a3c001c8c43c20c00dc`，前 8 字节是 `49369ec8b36dac8c`。

## 本轮没有做的事

R301-15、R301-16、R301-17 没有进入接受核对。r4 与 `LE32(rand#2)`、`LE32(rand#3)` 的比较没有执行。`sign_argus` 未改。没有从 query、body、khronos 或显式随机数改写 head8 的取值。未连设备。未改 README。
