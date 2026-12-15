# X-Argus：两段 181 字节明文的前 16 字节（2026-10-16）

两边长度都先核对为 181，然后只比下标 0 到 15。第 0 字节不同，所以没有比较下标 16 及之后，也没有滑动。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不重测 f13。

A 是 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`。路径与 `docs/ARGUS_UNDO_ON_FULL.md` 相同：`frame_from_s1(untransform(pay[9:-18]), rand#2)`。rand#2 是该条 `randlog` 里 `fn == "rand"` 的第 2 次，值 `0x1eaf6319`，与同一次 `parse_argus` 的 `head2 ‖ wvar` 小端整数相同。解出的明文长 181，第 0 字节 `0xef`。

B 是 `artifacts/tiktok需求.MD` 里 path 以 `/aweme/v1/commit/follow/user/` 开头、`x-khronos` 为 `1791190352` 的那一条。路径与 `docs/ARGUS_F13_SECOND_BODY.md` 相同：整段 `untransform(pay[9:-18])` 送进 `frame_from_s1`，rand#2 用观察值 `0xb35175c7`。该观察值与同一次 `parse_argus` 的 `head2 ‖ wvar` 小端整数相同（`head2` 是 `c775`，`wvar` 是 `51b3`）。解出的明文长 181，第 0 字节 `0xca`。这 16 字节与该文档已写前 24 字节的前 16 字节相同。

证据类型：用项目 `.venv` 的 `python.exe` 调用现成的 `untransform`、`aes_cbc_decrypt`、`parse_argus`、`frame_from_s1`，对这两段已保存 token 再算一次。强度：下面的长度、hex 和个数都是这一次运行的返回值。

## 长度

| 段 | 明文长度 |
|---|---:|
| A（R301-00） | 181 |
| B（follow/user） | 181 |

两边都是 181，比较继续。

## 前 16 字节

A 前 16 字节：`efca962de0cf0eb1418bbe512bc610af`

B 前 16 字节：`ca8ddca9817204e01a1d7c04b42600d3`

前 16 字节里 `A[i]==B[i]` 的个数是 0。

第 0 字节不相同。A 是 `0xef`，B 是 `0xca`。

## 未改动

已有脚本没有改。`sign_argus` 没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
