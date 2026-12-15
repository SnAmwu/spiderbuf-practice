# 231541 的已确定 A/B/0xFF

只核 `artifacts/replay_snap_20261009_231541.json` 这一条 X-Argus。现有 `parse_argus` 调用一次，取出 `tail_x`。`determined_ab_ff` 按现有签名 `determined_ab_ff(rand2, L)` 调用一次。rand#2 用 `0x51caf94d`，L 用已观察到的 `0x01`。只比较函数返回的已确定位置，按下标从小到大。未确定位置不填值。

X 长度：15

X：`48e5cca5cf70e8fff9af62fff9af62`

已确定位置：5 个

| 下标 | 名字 | 函数字节 | X 字节 |
|---:|---|---|---|
| 7 | FF | `ff` | `ff` |
| 8 | A | `f9` | `f9` |
| 9 | B | `af` | `af` |
| 11 | FF | `ff` | `ff` |
| 12 | A | `f9` | `f9` |

全部已确定位置相符。

这不是纯算交付，因为 L 是观察到的。
