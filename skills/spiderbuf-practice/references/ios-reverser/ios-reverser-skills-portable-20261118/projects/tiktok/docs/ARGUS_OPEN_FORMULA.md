# X-Argus：fill 输入等式检索（2026-10-16）

本轮只在已有文本里找：`fill_piece` 的输入字节 `a` 是否已经写成等式，且该等式的输入只可能是 query、body、khronos、rand#2、rand#3 和常量。不连设备。不调用 IDA。不读 MusicallyCore。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不新写等式。

## 搜过的目录

- `projects/tiktok/docs`：`.md`，以及该目录中小于 2MB 的 `.py` / `.json` / `.txt`。检索词在 `.md` 上有命中。
- `projects/tiktok/scripts`：`.md` 与小于 2MB 的 `.py` / `.json` / `.txt`。
- `projects/tiktok/binary_analysis/ida_out`：按目录打开被 `.cursorignore` 滤掉。改在 `projects/tiktok/binary_analysis` 上对 `.md` / `.py` / `.txt` / `.json` 检索同一组词，没有命中。没有读 `.id0` / `.id1` / `.i64` / Mach-O。

检索词：`fill_piece`、`recover_a`、`输入字节`、`明文帧`。`明文帧` 在 docs 与 scripts 中是 0 次。

## 判定

0 条。没有一篇已有文档把 fill 输入写成可执行等式，并且这条等式尚未执行、输入又只落在上面的允许集合里。

词附近看到的式子都不算这一条。正向 `fill_piece` 写的是输出，`a` 仍是帧字节，而且已经对过重放迹。`docs/ARGUS_FILL_INVERT.md` 的反解和 `recover_a` 都要吃写出字节或 S1，不是只吃 query、body、khronos、rand#2、rand#3 和常量，并且已经执行过。`docs/ARGUS_FRAME_FROM_QUERY.md` 里已定的 76 个字节那一轮已经算过；同一文写明未定区间还在，没有把整段 fill 输入写成可执行等式。该文末尾的帧切片两式已经执行并且不成立。keystream 铺垫、SM3(query) 整段连续出现、tail 等于 keystream 前缀、seeds 等于 rand 切片、P 里的 khronos/rand 针、两条 P 的对齐异或，按本轮要求排除，没有重做。

因此没有在 R301-00 与 R301-01 上执行。没有第 0 字节的预测。

## 仍开放的原文

只引用 `docs/SIGNATURE_LINEAGE.md` 现状剩项第 1 条里的这一句。该文件没有改：

> 装填单字节与 32B keystream 已闭（见下方最新一节）；帧、head8 生成式、tail X/Y 仍开。

已有脚本没有改。`sign_argus` 没有调用。

## head8 是否在 P 中

样本只用 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`。`S1` 与 `head8` 都由现成 `parse_argus` 从该条 `X-Argus` 读出，没有手写常量。`P = recover_a(S1, rand#2)`。`rand#2` 是这两条的第二次 `rand`：`0x1eaf6319`、`0x7007cc35`。它们与 token 的 `head2‖wvar` 小端整数相同。

长度先核对通过：`len(P)` 为 173 与 189，与 `len(S1)` 相同。然后在整段 `P` 里搜索连续的 `head8`（8 字节），不是只比 `P[0:8]`。

- `recs[0]`：`len(P)=173`，`head8=0083cef325fb2152`，整段出现 0 次。
- `recs[1]`：`len(P)=189`，`head8=648147cfbc721bdb`，整段出现 0 次。

两条都是 0 次，没有第一次偏移。没有做 XOR，没有换样本，没有改代码。`sign_argus` 没有调用。

`P` 和 `head8` 都来自同一条 token。这次搜索不是纯算，也没有新写等式。

## tail X/Y 是否在 P 中

样本仍只用 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`。`S1` 由现成 `parse_argus` 从该条 `X-Argus` 读出。`X`、`Y` 由同一 `parse_argus` 给出，并与 `split_tail(tail18)` 的返回一致。`P = recover_a(S1, rand#2)`。`rand#2` 仍是 `0x1eaf6319`、`0x7007cc35`，与这两条第二次 `rand` 相同。

长度先核对通过：`len(P)` 为 173 与 189，与 `len(S1)` 相同。这次 parse 的长度与发现轮登记相同：R301-00 `|X|=7`、`|Y|=8`；R301-01 `|X|=14`、`|Y|=1`。

在整段 `P` 里搜索连续字节。`|Y|<4` 的不搜索。R301-01 的 `Y` 是 1 字节 `c7`，已跳过。

- `recs[0]`：`len(P)=173`。`X=fa874bfffa074b`（7 字节）整段出现 0 次。`Y=f9e79c71c4104056`（8 字节）整段出现 0 次。
- `recs[1]`：`len(P)=189`。`X=806cda6546a488ffffc788ff7fc7`（14 字节）整段出现 0 次。`Y` 未搜索。

搜过的三段都是 0 次，没有第一次偏移。没有做 XOR，没有换样本，没有改代码。`sign_argus` 没有调用。

`P` 与 `X`/`Y` 都来自同一条 token。这次搜索不是纯算，也没有新写等式。
