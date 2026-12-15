# X-Argus：pieces_from_s1 里 _x_of 的第一个参数

只读 `projects/tiktok/scripts/tk_argus_pure_final.py` 第 139–140 行。未改 `.py`。未改调用。未再算字节。未改下标。

```139:140:projects/tiktok/scripts/tk_argus_pure_final.py
def pieces_from_s1(s1: bytes) -> bytes:
    return bytes((s1[i + 2] + _x_of(s1, i + 2) + 1) & 0xff for i in range(len(s1) - 2))
```

第 140 行循环体里，`_x_of` 的第一个参数是第 139 行的形参 `s1`，即调用方传入的原始 s1。`bytes(...)` 收的是这个生成器的结果，该结果没有再作为 `_x_of` 的第一个参数。

同一次 parse 上 `pieces[0]` 与 `pieces_from_s1(s1)[0]` 都是 `0xab`，`_x_of(s1, 0)` 是 `0x10`。这个调用保持原样。

这不是纯算交付，因为 s1 仍来自 token。
