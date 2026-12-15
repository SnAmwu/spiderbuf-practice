# X-Argus：f15.7 第 0 字节差值（2026-10-15）

本轮只核一个字节：f15.7 与 `varint(2×khronos)` 异或后的第 0 字节，是否等于同轮 token 的 rand#2、rand#3、khronos 最低字节，这些字节的低 4 位，或该轮在当天 harvest 里的轮号 mod 16。五轮全部相等才成立。

不连设备。不改 README。不跑 `fill_piece`。没有把整段帧当输入。没有用 query、body 装配 token。

## 结论

第 0 字节差值没有来源。下面七列里，没有一列在 h41、h48、h51、h53、h56 上同时等于该轮差值。整条 token 仍未纯算。没有 3 条未见真 token。

## 掩码核对

`ARGUS_DEVICE_FRAME_VARYING.md` 已发表的 f15.7 与 `varint(2×khronos)` 逐字节异或，得到上一轮给出的 5 字节。后 4 字节都是 `00`。本轮没有重算掩码，也没有再读帧页。

| 轮 | f15.7 | varint(2×khronos) | 异或 | 第 0 字节 |
|---|---|---|---|---|
| h41 | `c49ef9ac0d` | `ca9ef9ac0d` | `0e00000000` | `0x0e` |
| h48 | `c4c9f9ac0d` | `cec9f9ac0d` | `0a00000000` | `0x0a` |
| h51 | `d0f5f9ac0d` | `daf5f9ac0d` | `0a00000000` | `0x0a` |
| h53 | `9283faac0d` | `9a83faac0d` | `0800000000` | `0x08` |
| h56 | `829efaac0d` | `8c9efaac0d` | `0e00000000` | `0x0e` |

## 同轮 token

目录与轮号沿用 `ARGUS_DEVICE_FRAME_FIELDS.md` 的五条代表切片。轮号是该 harvest 的 `tkdump.log` 里、对应 pid 的 `thread: round`。每条代表轮里，这个 pid 只有一个 `X-Khronos` 和一条 `X-Argus`。`parse_argus` 给出的 `head2`、`wvar`、`rand3field` 与 `ARGUS_DEVICE_FRAME_VARYING.md` 已发表的值相同。

rand#2 是 `head2‖wvar` 的小端整数，最低字节是这个整数的最低字节，也是 `head2` 的第 0 字节。rand#3 是 `rand3field` 第 2 到第 5 字节的小端整数，最低字节是 `rand3field` 的第 1 字节。khronos 的最低字节是该整数的最低字节。

h53 的 pid 40740 在轮 0 还有另一条 `X-Argus`，khronos 同样是 `1791967437`，`head2` 是 `1b18`。代表文件是 `tk_fr_40740_1_23.bin`，同轮是轮 1，`head2` 是 `f323`。h56 的 pid 41517 在轮 3 还有另一条，khronos 同样是 `1791969158`，`head2` 是 `ce62`。代表文件是 `tk_fr_41517_2_10.bin`，同轮是轮 2，`head2` 是 `d8dc`。下面只用这两条同轮 token。

| 轮 | 轮号 | khronos | rand#2 | rand#3 |
|---|---:|---:|---|---|
| h41 | 0 | 1791960997 | `0x67e5127c` | `0x525bb53c` |
| h48 | 1 | 1791963751 | `0x088b1873` | `0x03acd5e2` |
| h51 | 3 | 1791966573 | `0x78a4d440` | `0x0d6af3a1` |
| h53 | 1 | 1791967437 | `0x5b4c23f3` | `0x63cc5558` |
| h56 | 2 | 1791969158 | `0x0a0ddcd8` | `0x141dee10` |

## 对照

| 轮 | 差值 | rand#2 最低字节 | rand#3 最低字节 | khronos 最低字节 | rand#2 低 4 位 | rand#3 低 4 位 | khronos 低 4 位 | 轮号 mod 16 |
|---|---|---|---|---|---|---|---|---|
| h41 | `0x0e` | `0x7c` | `0x3c` | `0xa5` | `0xc` | `0xc` | `0x5` | 0 |
| h48 | `0x0a` | `0x73` | `0xe2` | `0x67` | `0x3` | `0x2` | `0x7` | 1 |
| h51 | `0x0a` | `0x40` | `0xa1` | `0x6d` | `0x0` | `0x1` | `0xd` | 3 |
| h53 | `0x08` | `0xf3` | `0x58` | `0xcd` | `0x3` | `0x8` | `0xd` | 1 |
| h56 | `0x0e` | `0xd8` | `0x10` | `0x86` | `0x8` | `0x0` | `0x6` | 2 |

## 纯算

本轮没有用 query、body、khronos、rand#2、rand#3 装配 X-Argus，也没有整段 token 的逐字节对拍。没有 3 条未见真 token。f15.7 这一个字节的差值仍没有收成这些输入的函数。整条 token 仍未纯算。
