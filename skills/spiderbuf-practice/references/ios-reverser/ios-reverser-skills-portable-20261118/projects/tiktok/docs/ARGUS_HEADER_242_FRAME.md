# X-Argus：242 字节头做一次 undo 后能否解析（2026-10-16）

材料是 `artifacts/replay_snap_20261010_061324.json` 的 `headers["X-Argus"]`。`parse_argus` 取出这条头之后，逆变换的输入是完整的 `untransform(pay[9:-18])`，长度 213。随后调用 `tk_argus_s1_undo.py` 的 `frame_from_s1`。`rand2` 用已经给出的 `head2=db77`、`wvar=1011`，小端为 `0x111077db`。没有把 `parse_argus` 丢掉前 8 字节后的 `s1` 送去 undo。没有调用 `recover_a`。没有改用别的逆变换。

undo 长度：213

首字节：`08`

消费字节数：4

`parse_message` 消费了 4 字节，只得到 f1。首字节 `08` 是字段 1、wire type 0，能构成合法 protobuf，消费字节数也不是 0，所以没有在这一步停止。下一字节是 `6f`，wire type 7，解析在这里停下。结果里没有 f14，因此没有和 `72 06` 后面接 `SM3(query)` 前 6 字节比较。f14 未比。f14 没有全等，所以没有核对 f12 或 f17。f12 未比。

没有改代码。

这不是 3 条 token 的逐字节交付。
