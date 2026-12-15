# X-Argus：seeds 能否由 pieces 两端推出（2026-10-15）

只核对一件事：459 字节 `pieces` 的两端，套重放路径的 S1 端点公式，得到的 2 字节是否等于该 token 的 seeds。h41 轮 0、h48 轮 1 做发现，h51 轮 3、h53 轮 1、h56 轮 2 用同一公式核对。不连设备。不改 README。公式未成立，所以不改 `scripts/tk_argus_pure_final.py` 的 `sign_argus`。

## 结论

seeds 不能由这 459 字节 `pieces` 推出。h41 与 h48 的公式输出都与 token seeds 逐字节不同，第一处都是第 0 字节。同一公式在 h51、h53、h56 上也是第 0 字节就不同。五条都不是逐字节相同。

因此没有用 `pieces`、seeds、rand 去核 `head8`，也没有在 `sign_argus` 里补 seeds 或 `head8` 的缺省计算。`head8` 仍未推出。整条 token 仍未纯算。pieces、seeds、head8、tail 仍须从 token 取出。

## 下标与公式

`s1_from_pieces` 不调用 `tk_r260_pieces`。它对 `pieces` 的读法是：

```text
n = len(pieces) + 2
for i in range(2, n):
    使用 pieces[i - 2]
```

`len(pieces) = 459` 时，`n = 461`，`i - 2` 从 0 到 458。这段下标的两端是 `pieces[0]`、`pieces[1]` 与 `pieces[457]`、`pieces[458]`。

`tk_r260_pieces.s1_transform_full` 的 prologue 把同一组位置写成 `inp[n-1]`、`inp[n-2]`、`inp[0]`、`inp[1]`。套在这 459 字节上，`n-1 = 458`，`n-2 = 457`。重放文档里的 `buf[196]`、`buf[195]` 是输入长度为 197 时的 `n-1`、`n-2`。本轮用的是 458 与 457。

```text
t      = (~(pieces[458] ^ pieces[457])) & 0xff
out[0] = (t + pieces[0]) & 0xff
out[1] = ((out[0] ^ pieces[458] ^ 0xfe) + pieces[1]) & 0xff
```

token 来自各 harvest 的 `report.json`。选出条件是已发表的 khronos，加上 `head2 = LE(rand#2)[0:2]`。每条只有一个命中。`parse_argus` 给出的 S1，其 SHA-256 前 16 位与 `ARGUS_LONG_REPACK.md` 的表一致。五条都是 pieces 459、S1 461。

## 五条对照

| 轮 | 角色 | pieces[458] pieces[457] pieces[0] pieces[1] | t | token seeds | 公式输出 | 第 0 字节 |
|---|---|---|---|---|---|---|
| h41 轮 0 | 发现 | `48 55 c9 b9` | `e2` | `077d` | `abd6` | `07` 对 `ab` |
| h48 轮 1 | 发现 | `d7 5f ae f3` | `77` | `3a0d` | `25ff` | `3a` 对 `25` |
| h51 轮 3 | 核对 | `02 77 36 2b` | `8a` | `8783` | `c067` | `87` 对 `c0` |
| h53 轮 1 | 核对 | `58 a0 69 e5` | `07` | `d925` | `70bb` | `d9` 对 `70` |
| h56 轮 2 | 核对 | `62 18 ae 18` | `85` | `1d9b` | `33c7` | `1d` 对 `33` |

五条的第 1 字节也不相同。发现轮已经两端都对不上，核对三轮没有拿来改公式。

身份：h41 khronos `1791960997`、head2 `7c12`、S1 `8a55949bcc66dad4`；h48 khronos `1791963751`、head2 `7318`、S1 `ce35a17b137a4236`；h51 khronos `1791966573`、head2 `40d4`、S1 `5a3112265b5364b7`；h53 khronos `1791967437`、head2 `f323`、S1 `fc53e407319b450d`；h56 khronos `1791969158`、head2 `d8dc`、S1 `e674a5d1ae98293d`。

## 本轮没有做的事

`sign_argus` 未改。T0–T9 未重跑。上一份长 token 重装记录里的 `VERDICT: ALL PASS` 仍是改族检查放行之后的那次，本轮没有新的自测输出。

`head8` 没有拿 `untransform(s2)[0:8]` 做核对。那一步的前提是五条 seeds 都由 pieces 推出，这一步没有发生。
