# parse_message 对 ca 8d 消费 0

拒绝条件：首字节 `ca`、次字节 `8d` 最高位均为 1。`_read_varint` 在最高位为 1 时不返回，继续读 varint。文件 `projects/tiktok/scripts/tk_argus_frame_fields.py` 第 68–70 行。

读完 key 后，字段号 `fn > 80` 则 `break`。字段号上限是 80。同文件第 84–85 行。此时还没有字段，consumed 为 0。

这不是纯算交付。
