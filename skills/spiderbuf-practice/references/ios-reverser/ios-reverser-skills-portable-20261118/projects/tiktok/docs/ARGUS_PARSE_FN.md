# 231541 undo 开头的字段号

文件：`artifacts/replay_snap_20261009_231541.json`

逆变换用现有完整 `untransform(pay[9:-18])`，再交给 `frame_from_s1`。rand#2 是该文件 randlog 里第 2 个 `fn=rand`，`0x51caf94d`。undo 长 197，第 0 字节 `ca`。随后只调用一次现有 `_read_varint`。没有解析 key 后面的载荷。

字段号：687527985348825

wire type：2

大于 80：是

这不是纯算交付。
