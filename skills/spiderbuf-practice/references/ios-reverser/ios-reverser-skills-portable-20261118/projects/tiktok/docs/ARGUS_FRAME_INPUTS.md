# X-Argus：三帧各自的纯算输入（2026-10-16）

只回答三帧各自是否带有 query 原文、body 原始字节、rand#2、khronos。帧来源以 `docs/ARGUS_FRAME_ONE_BYTE.md` 为准，地址都是 `0x2200008c0`。不连设备。不调用 IDA。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不生成 token。帧 A 的 197 字节覆盖不在本轮重数。

每一项只在该帧自己的写出页，以及 `docs/ARGUS_FRAME_FROM_QUERY.md` 为这一帧点名的同一条记录里查找。rand#2 沿用该文的口径：`randlog` 里 `fn` 为 `rand` 的第 2 次。`null` 与 `sign(..., null)` 不计入 body。写出页上的 16 个 0，要有这一条自己的长度记录才算 body。

| 帧 | query | body | rand#2 | khronos |
|---|---|---|---|---|
| `9a718dee` | 有 | 有 | 有 | 有 |
| `8248c141` | 有 | 缺失 | 缺失 | 有 |
| `9649976d` | 有 | 缺失 | 有 | 有 |

## `9a718dee`

写出页是 `artifacts/r65_writes_061324.json` 的 `0x220000000`。同一条记录是 `replay_snap_20261010_061324.json` 与 `replay_used_20261010_061324.json`。body 的写入和长度在该文点名的 `r43_arena16m.log`、`r61_disp_061324.log`。

| 项 | 结论 | 值与来源 |
|---|---|---|
| query | 有，并写出值的来源 | 原文 `aid=1233&count=10`，17 字节。写出页 `0x220000180` 起就是这 17 字节。`replay_snap_20261010_061324.json` 的 `url` 在 `?` 之后是同一句。`r61_disp_061324.log` 把 `0x220000180` 以长度 `0x11` 交给 `0x260d60dc` |
| body | 有，并写出值的来源 | 16 字节，全是 `0x00`。写出页 `0x220000060` 起是这 16 字节。`r43_arena16m.log` 对 `0x220000060` 与 `0x220000068` 各有一记 `W8 = 0x0`。`r61_disp_061324.log` 把 `0x220000060` 以长度 `0x10` 交给 `0x260d60dc`。`docs/ARGUS_FRAME_FROM_QUERY.md` 写的就是这 16 个 `0x00` |
| rand#2 | 有，并写出值的来源 | `0x111077db`。两份 `randlog` 都是 9 条，`fn` 为 `rand` 的有 5 次，第 2 次在下标 5，`r` 是这个数。`docs/ARGUS_FRAME_FROM_QUERY.md` 写明这条帧的 rand#2 是 `0x111077db` |
| khronos | 有，并写出值的来源 | `1791584032`。写出页 `0x220000420` 的十进制 ASCII 是这个数，旁边标着 `X-Khronos`。两份记录的头里 `X-Khronos` 也是 `1791584032`。`docs/ARGUS_FRAME_FROM_QUERY.md` 写的同页 khronos 是 `1791584032` |

## `8248c141`

写出页是 `artifacts/r26_writes.json` 的 `0x220000000`。同一条记录是 `replay_used_flip.json`。该文件与 `replay_used_20261010_061324.json` 的 sha256 前 16 位都是 `c39748de470a6280`。

| 项 | 结论 | 值与来源 |
|---|---|---|
| query | 有，并写出值的来源 | 原文 `aid=1233&count=10`，17 字节。来自这一帧自己的写出页 `0x220000180`。同页 `0x220000090` 的 URL 在 `?` 之后是同一句 |
| body | 缺失 | 写出页 `0x220000060` 起 16 字节是 0。`replay_used_flip.json` 没有 body 字段，也没有这一次自己的长度 `0x10`。`docs/ARGUS_FRAME_FROM_QUERY.md` 写的是 body 未见 |
| rand#2 | 缺失 | `replay_used_flip.json` 的 `randlog` 与 061324 那份相同，里面的 `0x111077db` 留在 `9a718dee`。写出页上的 `db771011` 在 `docs/ARGUS_FRAME_FROM_QUERY.md` 里没有标成这一帧的 `r`。该文写的是 `8248c141` 的 rand#2 未见 |
| khronos | 有，并写出值的来源 | `1791584032`。来自这一帧自己的写出页 `0x220000420`，十进制 ASCII，旁边标着 `X-Khronos`。`docs/ARGUS_FRAME_FROM_QUERY.md` 写的同页 khronos 是 `1791584032` |

## `9649976d`

写出页是 `artifacts/uc_writes_hijack_online.json` 的 `0x220000000`。同一条记录是 `replay_snap_20261010_061634.json`。这份快照的 sha256 前 16 位是 `78ff0f7c36261354`。

| 项 | 结论 | 值与来源 |
|---|---|---|
| query | 有，并写出值的来源 | 原文 `aid=1233&count=10`，17 字节。写出页 `0x220000180` 起就是这 17 字节。快照 `url` 在 `?` 之后是同一句。enter 页 `0x15cc91000` 的 `sign` 第一个参数在 `?` 之后也是这一句 |
| body | 缺失 | 快照顶层没有 body 字段。enter 页 `0x15cc91000` 的调用是 `sign`，第二个参数是 `null`。写出页 `0x220000060` 起 16 字节是 0，页内没有这一次的长度 `0x10`。`docs/ARGUS_FRAME_FROM_QUERY.md` 写的是 body 未见 |
| rand#2 | 有，并写出值的来源 | `0x0d4c84f4`。原始整数是十进制 `223118580`。`replay_snap_20261010_061634.json` 的 `randlog` 有 9 条，`fn` 为 `rand` 的有 5 次，第 2 次在下标 5，`r` 的原文是 `0xd4c84f4`，按这个整数写成 8 位小写十六进制是 `0x0d4c84f4`。这是这一份快照自己的 `randlog` |
| khronos | 有，并写出值的来源 | `1791584222`。写出页 `0x220000420` 的十进制 ASCII 是这个数，旁边标着 `X-Khronos`。快照头里的 `X-Khronos` 也是 `1791584222`。`docs/ARGUS_FRAME_FROM_QUERY.md` 写的页上 khronos 是 `1791584222` |

## 未改动

已有脚本没有改。`sign_argus` 没有调用。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
