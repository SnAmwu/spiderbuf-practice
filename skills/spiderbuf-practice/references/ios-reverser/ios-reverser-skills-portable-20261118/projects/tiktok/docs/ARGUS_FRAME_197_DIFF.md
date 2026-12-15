# X-Argus：两段 197 字节已解开明文的逐字节比较（2026-10-16）

本轮只比较两段都是 197 字节的缓冲。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不搜 ASCII khronos、khronos 小端、`SM3(query)[:8]`。不新写等式。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。

A 是 `9a718dee` 原帧。B 是 `docs/ARGUS_UNDO_ON_FULL.md` 同一路径得到的 R301-01 的 P。R301-00 的 undo 结果不进入本轮。

证据类型：对两条已经落盘、并已按现成 undo 解开的缓冲做离线逐字节计数。强度：下面的个数、长度和下标是这一次运行的确定性结果。单字节相等不记成字段。整条 X-Argus 仍未纯算。

## 两条缓冲

A 来自 `tk_argus_s1_undo.load_replay()`，也就是 `artifacts/r65_writes_061324.json` 地址 `0x2200008c0` 的那一帧。

B 来自 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[1]`（`samples_r301()` 的 `R301-01`）。token 是该条 `sign.headers["X-Argus"]`。`pay` 用 `tk_argus_pure_final` 里已经写出的 `aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])`。送进 undo 的是整段 `untransform(pay[9:-18])`。undo 用 `tk_argus_s1_undo.frame_from_s1` 的第一返回值。rand#2 是该条 `randlog` 里 `fn == "rand"` 的第 2 次，并与同一次 `parse_argus` 的 `head2 ‖ wvar` 小端整数核对。`parse_argus` 只做这两项核对。名为 `s1` 的 189 字节字段没有送进 undo。

路径标记与 `docs/ARGUS_UNDO_ON_FULL.md` 已写的 R301-01 一致：`raw` 226，`pay` 224，整段 197，整段第 0 字节 `0x64`，rand#2 `0x7007cc35`，`pre0` `0xcb`。

## 门禁

| 缓冲 | 长度 | 第 0 字节 | sha256-16 |
|---|---:|---|---|
| A | 197 | `0x08` | `9a718deef15be771` |
| B | 197 | `0x08` | 本轮不要求 |

四项都对上，才数下面三项。解释器是项目 `.venv` 的 `python.exe`。

## 事先登记的统计

197 个下标里 `A[i]==B[i]` 的个数是 **2**。

最长连续相等的长度是 **1**。这个长度有两处，起始下标是 **0** 和 **147**。

前 16 字节：

```text
A 08d2a4808204100218b4f7cbbe072204
B 0836e618b82e5d8a635c0eb6f919e684
```

## 长度门

最长连续相等是 1，小于 8。比较停在上面三项。单字节相等不记成字段。没有滑动对齐。没有做 R301-00。没有做 holdout。没有把共有字节写成 khronos 公式，也没有改 `sign_argus`。

## 未改动

`tk_argus_s1_undo.py` 没有改。`tk_argus_pure_final.py` 没有改。`sign_argus` 没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
