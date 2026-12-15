# X-Argus：训练签 query 与 pieces（2026-10-15）

只列出训练签各自的 query 字符串。全部相同才停在这一条 query 上。至少 4 条不同 query 才在 pieces 里搜 `SM3(query)` 的前 6 字节。不连设备。没有改 README。没有改 `sign_argus`。没有反解 `fill_piece`。

材料是 `artifacts/r301_argus_session_20261012_225026.json`。query 是该条 `url` 里 `?` 后面的原文。R301-09 的 `randlog` 是空列表，跳过。R301-15、R301-16、R301-17 留作 holdout，本轮没有对它们调用 `parse_argus`。

训练签是其余 14 条。

| 签 | query |
|---|---|
| R301-00 | `aid=1233&count=10` |
| R301-01 | `aid=1233&count=10` |
| R301-02 | `aid=1233&count=10` |
| R301-03 | `aid=1233&count=10` |
| R301-04 | `aid=1233&count=10` |
| R301-05 | `aid=1233&count=11` |
| R301-06 | `aid=1233&count=12` |
| R301-07 | `aid=1233&count=10` |
| R301-08 | `aid=1233&count=10` |
| R301-10 | `aid=1233&count=10` |
| R301-11 | `aid=1233&count=10` |
| R301-12 | `aid=1233&count=10` |
| R301-13 | `aid=1233&count=10` |
| R301-14 | `aid=1233&count=10` |

这 14 条里 query 有 3 种：

| query | 条数 | 签 |
|---|---:|---|
| `aid=1233&count=10` | 12 | R301-00、R301-01、R301-02、R301-03、R301-04、R301-07、R301-08、R301-10、R301-11、R301-12、R301-13、R301-14 |
| `aid=1233&count=11` | 1 | R301-05 |
| `aid=1233&count=12` | 1 | R301-06 |

14 条并不都是同一条 query，所以没有按「全部相同」停在一条 query 上。不同 query 是 3 种，少于 4 种。没有计算 `SM3(query)`，没有在 pieces 里搜索，也没有比较偏移。R301-15、R301-16、R301-17 没有核对。

query、body、khronos、显式 rand#2、rand#3 没有独立产生一条 X-Argus。没有整段 token，也没有 3 条未参与拟合的真 token 逐字节对拍。整条 token 仍未纯算。
