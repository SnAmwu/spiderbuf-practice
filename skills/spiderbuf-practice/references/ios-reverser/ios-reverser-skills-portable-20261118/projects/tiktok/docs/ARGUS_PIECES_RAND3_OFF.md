# pieces 内 rand3 的 9 字节

`artifacts/replay_snap_20261010_061324.json` 的 `headers["X-Argus"]` 调用 `parse_argus` 一次，在返回的 `pieces` 里对 `0d9dd32c5001d01718` 做一次 `find`。

- find = -1
- 000144 没有比过

这不是 3 条 token 的逐字节交付。
