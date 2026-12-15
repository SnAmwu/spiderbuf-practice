# X-Argus：pieces[0] 与 _x_of(s1, 2)

只核 `artifacts/replay_snap_20261009_231541.json` 这一条 X-Argus。项目 `.venv` 现有 `parse_argus` 调用一次。两个字节都取这次返回的同一个 `s1`。

`pieces_from_s1` 第 140 行是 `_x_of(s1, i + 2)`。循环从 `i = 0` 开始，所以第一个输出字节对应 `_x_of(s1, 2)`。

1. `pieces[0]`：`0xab`
2. `_x_of(s1, 2)`：`0x27`

相等：否

未再比 `pieces[1]`。未改 `.py`。

这不是纯算交付，因为 s1 仍来自 token。
