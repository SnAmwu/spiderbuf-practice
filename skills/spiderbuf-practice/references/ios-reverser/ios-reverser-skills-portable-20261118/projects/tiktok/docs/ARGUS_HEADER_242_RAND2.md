# X-Argus：同一条记录的 rand#2 与 head2、wvar（2026-10-16）

rand#2：`0x111077db`

head2：`parse_argus` 返回 `db77`；`head2_of_rand2(rand#2)` 为 `db77`

wvar：`parse_argus` 返回 `1011`；LE32(rand#2) 第 3、4 字节为 `1011`

这不是整 token 纯算，也不是 3 条未见 token 的逐字节交付。
