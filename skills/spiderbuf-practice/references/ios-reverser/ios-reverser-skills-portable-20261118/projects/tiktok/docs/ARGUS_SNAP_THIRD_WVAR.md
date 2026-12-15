# 231541 的 wvar 与 LE32 第 3、4 字节

只核 `artifacts/replay_snap_20261009_231541.json` 这一条 X-Argus。现有 `parse_argus` 调用一次，只取 `wvar`。rand#2 用已给出的 `0x51caf94d`。LE32 是 `4df9ca51`，本轮只取第 3、4 字节。

wvar 两侧：

- `parse_argus`：`ca51`
- LE32 第 3、4 字节：`ca51`

第一字节都是 `ca`。第二字节都是 `51`。

两字节相符。

这不是 3 条 token 的逐字节交付。
