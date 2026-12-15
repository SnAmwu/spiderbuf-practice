# X-Argus：回放 token 尾部已知字节（2026-10-16）

本轮只处理 `artifacts/r43_real_fourpiece.json` 的 `replay_degenerate.argus_blob226_hex`。解释器是项目 `.venv` 的 `python.exe`。`parse_argus`、`split_tail`、`build_tail` 来自 `projects/tiktok/scripts/tk_argus_pure_final.py`。`determined_ab_ff` 来自 `projects/tiktok/scripts/tk_argus_tail_xy.py`。

226 字节整段做 base64，再交给 `parse_argus`。`pay` 另由 `aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])` 算出。`pay` 长 224，`pay[-18:]` 长 18。`parse_argus` 的 `tail18` 与这份 `pay[-18:]` 相同。`split_tail` 的 `(X, wvar, Y, L)` 与 `parse_argus` 的 `tail_x`、`wvar`、`tail_y`、`tail_L` 相同。

帧 `9a718dee` 的 f13 本轮不重测。没有做 R301。没有调用 `sign_argus`。没有连设备。没有调用 IDA。没有改已有脚本。没有给 Y 或 L 写生成式。

证据类型：对这一份已保存回放 token 做离线逐字节对照。强度：下面的 hex、长度和个数都是这次调用的返回值。只覆盖这一条。

## pay[-18:] 与 build_tail

`build_tail(wvar, X, Y)` 的返回值与 `pay[-18:]` 逐字节相同。

相同个数 18，两边长度都是 18，即 18/18。

```text
ff7ffeffff7ffeff10110105165b6cb0f908
```

## X、wvar、Y、L

`split_tail` 切开的四段如下。L 是 tail 末字节读出的观察值，本轮没有为它写公式。

| 段 | hex | 长度 |
|---|---|---:|
| X | `ff7ffeffff7ffeff` | 8 |
| wvar | `1011` | 2 |
| Y | `0105165b6cb0f9` | 7 |
| L | `08` | 1 |

L 的整数值是 8。

## wvar 与 rand#2

本轮使用的 rand#2 是 `0x111077db`。它的 4 字节小端是 `db771011`。`LE(rand#2)[2:4]` 是 `1011`。现成 `wvar_of_rand2(0x111077db)` 也是 `1011`。

`split_tail` 取出的 wvar 是 `1011`。两边相同。wvar 等于 `1011`。取法没有改。

## determined_ab_ff

调用是 `determined_ab_ff(0x111077db, 8)`。传入的 8 就是上一节的观察值 L。函数返回 6 项，下标都在 X 内：

| 返回名 | X 下标 | 函数给出的字节 | 实际 X | 相同 |
|---|---:|---|---|---|
| A | 0 | `ff` | `ff` | 是 |
| B | 1 | `7f` | `7f` | 是 |
| FF | 3 | `ff` | `ff` | 是 |
| A | 4 | `ff` | `ff` | 是 |
| B | 5 | `7f` | `7f` | 是 |
| FF | 7 | `ff` | `ff` | 是 |

确定个数 6。与实际 X 相同的个数 6。这 6 项里没有第一处差异。

返回列表里没有 Y 的项。Y 的 7 字节都没有预测值可对。

## 函数没给出的字节

X 里返回列表没有的下标：

| X 下标 | hex |
|---:|---|
| 2 | `fe` |
| 6 | `fe` |

Y 的 7 字节函数都没有给出：`0105165b6cb0f9`。

这 9 个字节只按观察到的 hex 列出。本轮没有为它们补值。

## 未改动

`tk_argus_pure_final.py` 没有改。`tk_argus_tail_xy.py` 没有改。`sign_argus` 没有调用，也没有修改。其他已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只写这份文档。
