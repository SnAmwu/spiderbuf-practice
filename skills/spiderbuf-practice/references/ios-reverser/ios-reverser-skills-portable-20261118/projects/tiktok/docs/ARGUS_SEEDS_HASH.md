# X-Argus：seeds 是否等于四条摘要的前 2 字节（2026-10-15）

只核对四条候选。每条取摘要的前 2 字节，与该 token 的 seeds 比。发现只用 h41 轮 0 和 h48 轮 1。四式都对上这两条，才用 h51 轮 3、h53 轮 1、h56 轮 2 做逐字节核对。不连设备。不改 README。

## 结论

四式在两条发现轮上都不成立。8 个比较的第 0 字节就已经与 seeds 不同，第 1 字节也不同。因此没有打开 h51、h53、h56，也没有改 `scripts/tk_argus_pure_final.py` 的 `sign_argus`。

seeds 仍须从 token 取出。pieces、head8、tail 仍须从 token 取出。整条 X-Argus 纯算未交付。

## 材料与实现

token 取自该 pid 会话里、本轮 `thread: round N ret=` 到下一条 `thread: round` 之间的那一条 `X-Argus`。每个窗口里 `X-Argus` 与 `X-Khronos` 各一条。

| 轮 | 日志 | 会话行 | 轮标记行 | `X-Khronos` 行 | `X-Argus` 行 |
|---|---|---:|---:|---:|---:|
| h41 轮 0 | `artifacts/harvest_20261014_145632_h41/.tkd/tkdump.log` | 5652，pid 37952 | 5665 | 5728 | 5729 |
| h48 轮 1 | `artifacts/harvest_20261014_154225_h48/.tkd/tkdump.log` | 6542，pid 39234 | 6627 | 6704 | 6705 |

`parse_argus` 给出 S1。seeds 是 S1 的前 2 字节。rand#2 是 `head2‖wvar` 的小端整数。`head2_of_rand2`、`wvar_of_rand2` 与 token 里的 head2、wvar 一致。两条都是 raw 498、S1 461、pieces 459。S1 的 SHA-256 前 16 位与 `ARGUS_LONG_REPACK.md` 已发表的值一致：h41 `8a55949bcc66dad4`，h48 `ce35a17b137a4236`。

`sign_key` 是 `scripts/tk_argus_pure_final.py` 里的 `SIGN_KEY`，32 字节：

```text
b82dc67928c9669804a9bd55e5adaf6afc974e018ec91e7338cf5d80725c2433
```

MD5 用 Python `hashlib.md5`。`MD5(b"abc")` 为 `900150983cd24fb0d6963f7d28e17f72`。SM3 用 `scripts/tk_sm3.py` 的 `sm3`。`SM3(b"abc")` 为 `66c7f0f462eeedd9d1f2d46bdc10e4e24167c4875cf2f7a2297da02b8f4ba8e0`。前 2 字节是这两个函数返回值的 `[0:2]`。

四式的输入按下面的顺序拼接。`LE32` 是 4 字节小端。

1. `MD5(LE32(rand#2))`，输入 4 字节
2. `MD5(LE32(rand#2) ‖ LE32(khronos))`，输入 8 字节
3. `SM3(sign_key ‖ LE32(rand#2))`，输入 36 字节
4. `SM3(LE32(khronos) ‖ LE32(rand#2))`，输入 8 字节

| 轮 | rand#2 | LE32(rand#2) | khronos | LE32(khronos) | seeds |
|---|---|---|---:|---|---|
| h41 轮 0 | `0x67e5127c` | `7c12e567` | 1791960997 | `a527cf6a` | `077d` |
| h48 轮 1 | `0x088b1873` | `73188b08` | 1791963751 | `6732cf6a` | `3a0d` |

身份：h41 head2 `7c12`、wvar `e567`；h48 head2 `7318`、wvar `8b08`。

## 前 2 字节

| 轮 | 式 1 | 式 2 | 式 3 | 式 4 | seeds |
|---|---|---|---|---|---|
| h41 轮 0 | `cf9c` | `ba70` | `3656` | `4e4f` | `077d` |
| h48 轮 1 | `9255` | `1f9e` | `fb2a` | `f177` | `3a0d` |

第 0 字节：

| 轮 | 式 1 | 式 2 | 式 3 | 式 4 | seeds |
|---|---|---|---|---|---|
| h41 轮 0 | `cf` | `ba` | `36` | `4e` | `07` |
| h48 轮 1 | `92` | `1f` | `fb` | `f1` | `3a` |

第 1 字节：

| 轮 | 式 1 | 式 2 | 式 3 | 式 4 | seeds |
|---|---|---|---|---|---|
| h41 轮 0 | `9c` | `70` | `56` | `4f` | `7d` |
| h48 轮 1 | `55` | `9e` | `2a` | `77` | `0d` |

## 本轮没有做的事

h51 轮 3、h53 轮 1、h56 轮 2 没有计算。`sign_argus` 未改。T0–T9 未重跑。query、body、pieces、head8、tail 没有进入这四式。
