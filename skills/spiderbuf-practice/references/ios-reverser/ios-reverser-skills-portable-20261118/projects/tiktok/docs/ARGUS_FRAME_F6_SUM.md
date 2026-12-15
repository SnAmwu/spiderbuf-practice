# X-Argus：197 加 URL 长度是否等于 f15 内层字段 6（2026-10-16）

只回答两件事。第一件：回放帧 `9a718dee` 的已有长度 197，加上 `docs/ARGUS_FRAME_F6_LEN.md` 那条 URL 的字节长度 87，是否等于 f15 内层字段 6 的整数 284。加数只用这两个。第二件只在第一件相等时做：`9649976d` 的字段 6 整数是 288，该帧按已有记录已被 `parse_message` 吃完、长度 197，只在它自己的写出文件里找 URL 原文，判断该 URL 的字节长度是否等于 `288 - 197 = 91`。不再加第三个数。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。

## 三个已有数

帧长度 197 用已有记录，没有重抽帧。`docs/ARGUS_FRAME_ONE_BYTE.md` 写 `9a718dee` 在 `artifacts/r65_writes_061324.json`，长度 197，`parse_message` 吃完 197 字节。

URL 原文用 `docs/ARGUS_FRAME_F6_LEN.md` 写出的这一句，按 UTF-8 重数字节数：

`https://api22-normal-c-alisg.tiktokv.com/aweme/v1/user/follower/list/?aid=1233&count=10`

这句是 ASCII。字节数是 87。

字段 6 的载荷用 `docs/ARGUS_FRAME_F15_INNER.md` 里 khronos `1791584032` 的字段 6：`9c02`。按 varint 重算：`0x9c` 的低 7 位是 28，`0x02` 的低 7 位是 2，`28 + (2 << 7) = 284`。

## 197 + 87

| 加数 | 值 | 来源 |
|---|---:|---|
| 帧 `9a718dee` 长度 | 197 | 已有记录，`parse_message` 吃完 |
| 该条 URL 字节长度 | 87 | `docs/ARGUS_FRAME_F6_LEN.md` 的 URL 原文，本轮重数 |
| 二者之和 | 284 | `197 + 87` |
| f15 内层字段 6 | 284 | 载荷 `9c02` 的 varint |

`197 + 87 = 284`。与字段 6 的整数相等。没有改用 path、query 或签名头解码长度。

## `9649976d` 的 URL 长度

字段 6 用 `docs/ARGUS_FRAME_F15_INNER.md` 里 khronos `1791584222` 的载荷 `a002`。varint 重算：`0xa0` 的低 7 位是 32，`0x02` 的低 7 位是 2，`32 + (2 << 7) = 288`。

帧长度用已有记录。`docs/ARGUS_FRAME_ONE_BYTE.md` 点名 `artifacts/uc_writes_hijack_online.json`：sha 前缀 `9649976d`，长度 197，`parse_message` 吃完。`288 - 197 = 91`。比较只用这个差。

URL 只在这份写出文件里找。`pages` 里 `va` 为 `0x220000000` 的页，偏移 `0x90` 起是以 `0x00` 结束的 ASCII：

`https://api22-normal-c-alisg.tiktokv.com/aweme/v1/user/follower/list/?aid=1233&count=10`

字节数是 87。同一文件其他页上的 URL 没有拿来当这一帧的原文。没有读 `replay_snap_20261010_061324.json`。

| 项 | 值 |
|---|---:|
| 字段 6 | 288 |
| 已有帧长度 | 197 |
| `288 - 197` | 91 |
| 写出页 URL 字节数 | 87 |

87 不等于 91。这一复核失败。

## 未改动

没有改代码。`sign_argus` 没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
