# X-Argus：_x_of

只读 `projects/tiktok/scripts/tk_argus_pure_final.py` 第 124–126 行。未改 `.py`。未运行。

```124:126:projects/tiktok/scripts/tk_argus_pure_final.py
def _x_of(out: bytes, i: int) -> int:
    v = out[i - 1]
    return (((v << 1) | (v >> 7)) ^ out[i - 2] ^ (i & 0xff)) & 0xff
```

参数是 `out: bytes` 和 `i: int`。函数体只读 `out[i - 1]`、`out[i - 2]`，以及下标 `i` 与常量 `1`、`7`、`0xff`。未出现 `query`、`khronos`、`rand2`、`rand3`、`count`。

已读 `pieces_from_s1` 只把 `s1` 作为 `out` 传入。这里的 `out` 就是 `s1`。

_x_of 只变换 s1。

这不是纯算交付。

    return (((v << 1) | (v >> 7)) ^ out[i - 2] ^ (i & 0xff)) & 0xff

    v = out[i - 1]
