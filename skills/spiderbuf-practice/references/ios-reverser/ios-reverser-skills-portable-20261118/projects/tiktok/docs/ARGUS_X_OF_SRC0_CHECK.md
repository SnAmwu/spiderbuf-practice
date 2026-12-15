# X-Argus：pieces_from_s1 下标 0 与 pieces[0]

只读 `projects/tiktok/scripts/tk_argus_pure_final.py` 的 `pieces_from_s1`。函数体与 `ARGUS_X_OF_SRC0.md` 一致：

```139:140:projects/tiktok/scripts/tk_argus_pure_final.py
def pieces_from_s1(s1: bytes) -> bytes:
    return bytes((s1[i + 2] + _x_of(s1, i + 2) + 1) & 0xff for i in range(len(s1) - 2))
```

输出下标 0 对应 `i = 0`，表达式是 `(s1[2] + _x_of(s1, 2) + 1) & 0xff`。

只核 `artifacts/replay_snap_20261009_231541.json` 这一条 X-Argus。项目 `.venv` 现有 `parse_argus` 调用一次。表达式和 `pieces[0]` 都取这次返回的同一个 `s1`。

1. `(s1[2] + _x_of(s1, 2) + 1) & 0xff`：`0xab`
2. `pieces[0]`：`0xab`

相等：是

未再比 `pieces[1]`。未改 `.py`。

这不是纯算交付，因为 s1 仍来自 token。
