# 231541 的 f14

文件：`artifacts/replay_snap_20261009_231541.json`

只取这条 `url` 的 query 原文。8 字节是 `72 06` 接 `SM3(query)` 的前 6 字节。逆变换用现有完整 `untransform(pay[9:-18])`，再交给 `frame_from_s1`。rand#2 是该文件 randlog 里第 2 个 `fn=rand`，`0x51caf94d`。undo 长 197，第 0 字节 `ca`。只在这 197 字节上对这 8 字节做一次 `bytes.find`。返回 -1，停止。

query 长度：17

8 字节：`72065f88e41a6cec`

find：-1

这不是纯算交付。
