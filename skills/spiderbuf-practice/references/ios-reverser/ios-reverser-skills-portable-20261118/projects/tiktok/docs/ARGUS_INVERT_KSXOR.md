# X-Argus：逆变换输出按 keystream 周期异或（2026-10-16）

只做一种复合，两条都做，起点不换。`P = recover_a(S1, rand#2)`，`ks = fill_keystream(rand#2)`，然后

`R[i] = P[i] XOR ks[i % 32]`

不连设备。不调用 IDA。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。已关闭的按头对齐异或和裸 `P` 上的针没有重做。

## 输入

`recover_a` 来自 `projects/tiktok/scripts/tk_argus_invert_ascii.py`。`fill_keystream` 来自 `projects/tiktok/scripts/tk_argus_pure_final.py`。`S1` 来自同仓库 `parse_argus`。样本是 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`。传入的 rand#2 是 R301-00 `0x1eaf6319`、R301-01 `0x7007cc35`。这两条 `fn=rand` 的第 2 次，以及 token 上 `head2‖wvar` 的小端整数，都与上述数值相同。`X-Khronos` 分别是 `1791816651`、`1791816652`。

`recover_a` 按原函数使用 keystream，下标仍是 `(4k) mod 32` 与 `(4k+1) mod 32`。外面这一层异或另取同一条 `ks`，下标是 `i % 32`。两条 `ks` 都是 32 字节。

| 签 | len(S1) | len(P) | len(ks) | 期望 len(P) | ks |
|---|---:|---:|---:|---:|---|
| R301-00 | 173 | 173 | 32 | 173 | `828d7bf1f74f754d8e3994f7ab140b42adda277f83f97d8adfb699c2ab2b24cc` |
| R301-01 | 189 | 189 | 32 | 189 | `ecdbea96e658feb748063f67b0d898ed0e8b48756a1e51a5305ac0fa2a05f9f4` |

两条长度与期望相同，所以继续。`R` 的长度与各自的 `P` 相同，分别是 173 与 189。

## R 里的 ASCII khronos

只搜连续 ASCII。`bytes.find` 返回 -1 时记 0 次，不记成偏移 0。每条只记第一次偏移。

| 签 | 针 | 第一次偏移 |
|---|---|---|
| R301-00 | `b"1791816651"` | 0 次 |
| R301-01 | `b"1791816652"` | 0 次 |

两条都是 0 次。没有正偏移，所以没有写周围 16 字节。两条都没有命中，这个复合不成立。

## 交付

`len(P)` 是 R301-00 的 173 与 R301-01 的 189。两条 ASCII khronos 都是 0 次。已有脚本没有改。

`P` 来自该条 token 的 S1 逆变换。`R` 是在这条 `P` 上再按 `ks[i % 32]` 做的观察，不是纯算输入。query、body、khronos、rand 没有生成整条 X-Argus。整条 X-Argus 仍未纯算。

`sign_argus` 没有调用。
