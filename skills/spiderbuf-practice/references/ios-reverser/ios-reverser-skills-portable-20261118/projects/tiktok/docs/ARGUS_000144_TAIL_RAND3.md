# 000144 tail 中的 9 字节

只核 `artifacts/replay_snap_20261011_000144.json` 这一条 X-Argus。现有 `parse_argus` 调用一次。函数返回的 tail 是 `tail18`，长度 18，也就是 `split_tail` 使用的那一段。9 字节 `0de45a6a3a01d01718` 只在这段里做一次 `bytes.find`。

tail 长度：18

find：-1

这不是 3 条 token 的逐字节交付。
