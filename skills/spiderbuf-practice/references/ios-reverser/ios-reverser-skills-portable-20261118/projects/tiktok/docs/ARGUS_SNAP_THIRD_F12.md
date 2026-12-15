# 231541 的 f12 varint

文件：`artifacts/replay_snap_20261009_231541.json`

`headers["X-Khronos"]` 的十进制字符串是 `1791558961`。本轮只查 `encode_varint(2*1791558961)`。逆变换用现有完整 `untransform(pay[9:-18])`，再交给 `frame_from_s1`。rand#2 是该文件 randlog 里第 2 个 `fn=rand`，`0x51caf94d`。undo 长 197，第 0 字节 `ca`。只在这 197 字节上对这个 varint 做一次 `bytes.find`。

varint：`e294c8ac0d`

find：-1

这不是纯算交付。
