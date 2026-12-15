# X-Argus：pieces_from_s1

只读 `projects/tiktok/scripts/tk_argus_pure_final.py` 第 139–140 行。未改 `.py`。未运行。

```139:140:projects/tiktok/scripts/tk_argus_pure_final.py
def pieces_from_s1(s1: bytes) -> bytes:
    return bytes((s1[i + 2] + _x_of(s1, i + 2) + 1) & 0xff for i in range(len(s1) - 2))
```

入参只有 `s1`。函数体对 `s1` 做下标读取，并调用 `_x_of(s1, ...)`。未出现 `query`、`khronos`、`rand2`、`rand3`、`count`。

pieces 由 s1 变换得到，s1 仍是入参。

这不是纯算交付。
