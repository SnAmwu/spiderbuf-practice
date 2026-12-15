# X-Argus：undo 后的 P 按 keystream 周期异或（2026-10-16）

本轮只做一种复合。`P` 是现成 `frame_from_s1` 作用在整段 `untransform(pay[9:-18])` 上的第一个返回值，与 `docs/ARGUS_UNDO_ON_FULL.md` 相同。`ks = fill_keystream(rand#2)`，然后

`R[i] = P[i] XOR ks[i % 32]`

下标只用 `i % 32`。不连设备。不调用 IDA。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不拟合 L。

`docs/ARGUS_INVERT_KSXOR.md` 里的 `P` 来自 `recover_a`。那不是 `fill_s1` 的逆，那次 0 次作废。本轮没有沿用那条 `P`，也没有改 XOR 周期。

## 输入

解释器是项目 `.venv` 的 `python.exe`。`untransform`、`fill_keystream`、AES 与 `parse_argus` 来自 `projects/tiktok/scripts/tk_argus_pure_final.py`。undo 来自 `projects/tiktok/scripts/tk_argus_s1_undo.py` 的 `frame_from_s1`。连续搜索用同文件的 `count_needle`。没有执行该文件的 `r301()`，也没有执行 `replay()`。

样本是 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`。token 是各条 `sign.headers["X-Argus"]`。`raw = base64.b64decode(token)`，`pay = aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])`，送进 undo 的缓冲是整段 `untransform(pay[9:-18])`。

rand#2 使用指定值：R301-00 是 `0x1eaf6319`，R301-01 是 `0x7007cc35`。两条 `randlog` 里 `fn == "rand"` 的第 2 次（下标 1），以及同一次 `parse_argus` 的 `head2 ‖ wvar` 小端整数，都与这两个值相同。两条都有 5 次 `rand`。`X-Khronos` 分别是 `1791816651`、`1791816652`，与本轮要搜的 ASCII 字节相同。

```73:75:projects/tiktok/scripts/tk_argus_s1_undo.py
def frame_from_s1(s1, rand2):
    buf, pre0 = undo_s1_transform_full(s1)
    return undo_fill(buf, rand2), buf, pre0
```

```89:90:projects/tiktok/scripts/tk_argus_pure_final.py
    from tk_sm3 import sm3
    return sm3(SIGN_KEY + int(rand2).to_bytes(4, 'little') + SIGN_KEY)
```

`count_needle` 第一次 `find` 返回 -1 时，列表是空的，次数记 0。没有把空结果记成偏移 0。

## P 的门禁

先核对 `P` 的长度和第 0 字节。与 `docs/ARGUS_UNDO_ON_FULL.md` 已写的两条不一致就停止，不做 XOR。

| 记录 | 整段长度 | 整段第 0 字节 | rand#2 | P 长度 | P 第 0 字节 | pre0 | ks 长度 |
|---|---:|---|---|---:|---|---|---:|
| R301-00（`recs[0]`） | 181 | `0x00` | `0x1eaf6319` | 181 | `0xef` | `0x3a` | 32 |
| R301-01（`recs[1]`） | 197 | `0x64` | `0x7007cc35` | 197 | `0x08` | `0xcb` | 32 |

两条都是 181/`0xef` 与 197/`0x08`，所以继续。`parse_argus` 的 `s2` 与 `pay[9:-18]` 相同，整段等于 `untransform(s2)`。`pay` 长度是 R301-00 的 208、R301-01 的 224，等于 `9 + 整段 + 18`。

两条 `ks`：

| 记录 | `fill_keystream(rand#2)` |
|---|---|
| R301-00 | `828d7bf1f74f754d8e3994f7ab140b42adda277f83f97d8adfb699c2ab2b24cc` |
| R301-01 | `ecdbea96e658feb748063f67b0d898ed0e8b48756a1e51a5305ac0fa2a05f9f4` |

`R` 的长度与各自的 `P` 相同，分别是 181 与 197。

## R 里的 ASCII khronos

只在两条 `R` 上搜连续 ASCII。R301-00 搜 `b"1791816651"`。R301-01 搜 `b"1791816652"`。没有搜小端 khronos，没有搜 `SM3(query)`，没有改周期，没有做 holdout。

| 记录 | 针 | 次数 | 偏移 |
|---|---|---:|---|
| R301-00 | `b"1791816651"` | 0 | 无 |
| R301-01 | `b"1791816652"` | 0 | 无 |

两次 `count_needle` 返回都是空列表。同一次 `bytes.find` 都是 -1。

两条都是 0 次。两条都命中才叫该复合成立，所以该复合不成立。没有正偏移，所以没有写周围字节。

## 交付

`P` 是 R301-00 的 181 字节、第 0 字节 `0xef`，以及 R301-01 的 197 字节、第 0 字节 `0x08`。两条 ASCII khronos 都是 0 次。已有脚本没有改。`sign_argus` 没有调用，也没有修改。

证据类型：对两条已保存 token 做离线 undo，再按现成 `fill_keystream` 做 `i % 32` 异或，然后做连续字节搜索。强度：长度、第 0 字节和 0 次都是这一次运行的确定性结果。0 次只说明该连续字节串在该条 `R` 里没有出现。没有外推到其它 token。

`P` 来自 token 上的这段缓冲，再经现成 undo。`R` 是在这条 `P` 上再按 `ks[i % 32]` 做的观察，不是纯算输入。query、body、khronos、rand 没有生成整条 X-Argus。整条 X-Argus 仍未纯算。
