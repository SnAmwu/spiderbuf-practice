# 231541 的 |X| 与 |Y|

只核 `artifacts/replay_snap_20261009_231541.json` 这一条 X-Argus。现有 `parse_argus` 调用一次，再对它返回的 `tail18` 调用一次现有 `split_tail`。L 用已观察到的 `0x01`，期望 `|X|=15`、`|Y|=0`。只比较长度。

`parse_argus`：`|X|=15`，`|Y|=0`

`split_tail`：`|X|=15`，`|Y|=0`

符合 15 和 0：是

这不是纯算交付。
