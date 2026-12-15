# X-Argus：_x_of 一个字节

只核 `artifacts/replay_snap_20261009_231541.json` 这一条 X-Argus。项目 `.venv` 现有 `parse_argus` 调用一次，取出 `s1` 和 `pieces`。两者都在。

`pieces_from_s1` 的循环是 `for i in range(len(s1) - 2)`。它计算的第一个下标是 `i = 0`。

这一字节用现有 `_x_of(s1, 0)`。式子是 `v = out[i - 1]`，返回 `(((v << 1) | (v >> 7)) ^ out[i - 2] ^ (i & 0xff)) & 0xff`。

`_x_of`：`0x10`

`pieces[0]`：`0xab`

相等：否

未再比后续下标。未改 `.py`。

这不是纯算交付，因为 s1 仍来自 token。
