# X-Argus：同一次 parse 的三个下标 0

只核 `artifacts/replay_snap_20261009_231541.json` 这一条 X-Argus。项目 `.venv` 现有 `parse_argus` 调用一次。三个字节都取这次返回的同一个 `s1`，只取下标 0。

1. `parse` 返回的 `pieces[0]`：`0xab`
2. `pieces_from_s1(s1)[0]`：`0xab`
3. `_x_of(s1, 0)`：`0x10`

相等：1 与 2 相等。3 与前两个都不相等。

未再比后续下标。未改 `.py`。

这不是纯算交付，因为 s1 仍来自 token。
