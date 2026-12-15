# X-Argus 短 token：fill 往返门禁（2026-10-16）

本轮先做 fill 往返，通过之后才用 `scripts/tk_argus_tail_xy.py` 里已有的 `determined_ab_ff` 核对短 token。不连设备。不调用 IDA。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不新写等式，不新写位置规则，不自己写 fill。

head8 与长度不少于 4 的 tail X/Y 是否为 `recover_a` 明文的连续子串，已在 `docs/ARGUS_OPEN_FORMULA.md` 关闭。本轮没有在 P 里搜子串。

样本只用 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`。`S1`、`X`、`Y`、`L`、`wvar` 由现成 `parse_argus` 读出，并与 `split_tail(tail18)` 一致。下面的 `L` 与 `w0` 都是这条 token 上的观察值，不是本轮生成的。

## w0

`w0` 应为 `LE(rand#2)[2]`。给定值与小端字节先核对，再与 token 的 `wvar[0]`、`head2‖wvar` 小端整数、randlog 第二次 `rand` 对照。

- R301-00：`rand#2=0x1eaf6319`。小端是 `19 63 af 1e`，所以 `w0=0xaf`。token `wvar=af1e`。`head2‖wvar` 与 randlog 第二次 `rand` 都是这个整数。
- R301-01：`rand#2=0x7007cc35`。小端是 `35 cc 07 70`，所以 `w0=0x07`。token `wvar=0770`。`head2‖wvar` 与 randlog 第二次 `rand` 都是这个整数。

现成 `w0_of_rand2` 给出的也是 `0xaf` 与 `0x07`。两条都对上，没有在这里停止。

同一条 parse 读到的观察值：R301-00 的 `L=9`，`|X|=7`，`X=fa874bfffa074b`，`|Y|=8`，`Y=f9e79c71c4104056`，`len(S1)=173`。R301-01 的 `L=2`，`|X|=14`，`X=806cda6546a488ffffc788ff7fc7`，`|Y|=1`，`Y=c7`，`len(S1)=189`。这些长度与发现轮登记相同。`L` 没有被拿去调用位置函数。

## 往返门禁

反解用 `scripts/tk_argus_invert_ascii.py` 的 `recover_a`（内部是该文件的 `invert_fill_byte`）。`scripts/tk_argus_tail_xy.py` 里没有 invert。

缓冲级正向函数用已有的 `scripts/tk_argus_device_fill_check.py` 的 `fill_s1(frame, rand2)`。它用已有的 `fill_keystream` 与 `fill_piece` 按地址逆序写出缓冲，再返回已有的 `s1_transform_full`。没有另写一个只返回该缓冲的函数。比较的是 `fill_s1(recover_a(S1, rand#2), rand#2)` 与同一条 `S1`。

R301-00：`len(P)=173`，与 `len(S1)` 相同，正向输出也是 173 字节。整段不相等。第一处下标是 0：正向字节 `0xc5`，`S1` 字节 `0x34`。

按门禁在这里停止。没有对 R301-01 做往返。没有调用 `determined_ab_ff`。没有逐位置比较 X/Y。没有确定位置的个数，也没有相同个数。R301-15/16/17 没有打开。

## 未改动

`sign_argus` 没有调用，也没有修改。已有脚本没有改。

## 位置核对

上一节因为 fill 往返失败而停住，没有调用 `determined_ab_ff`。该往返失败已经另行解释，与 tail 里 A、B、`0xFF` 的位置无关。这一节只补当时跳过的位置核对。不重做 fill 往返。不解析 undo 明文。不连设备。不调用 IDA。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不新写位置规则。不生成 C、Y、L。函数没有返回的下标不比较。

### w0 再读

`w0` 取这条 token 的 `wvar[0]`。`parse_argus` 与 `split_tail(tail18)` 给出的 `X`、`wvar`、`Y`、`L` 一致。`w0_of_rand2` 的输入是 `head2‖wvar` 的小端整数；它与 randlog 里第二次 `rand` 相同。

- R301-00：token `w0=0xaf`，`wvar=af1e`。与已核对值相同，没有停止。
- R301-01：token `w0=0x07`，`wvar=0770`。与已核对值相同，没有停止。

### L

`L` 是 `parse_argus` 的 `tail_L`，也是 `split_tail` 返回的末字节。这是观察值。

- R301-00：`L=9`。`|X|=7`，`|Y|=8`。
- R301-01：`L=2`。`|X|=14`，`|Y|=1`。

位置用现成的 `determined_ab_ff(rand2, L)`。`L` 用上面读到的值。返回的下标都在 `X` 里，逐个与 `X` 的该下标字节比较。返回列表里没有 Y 的下标，Y 的字节没有进入相同个数。

### R301-00

已确定位置 4 个，相同 4 个。没有第一处不同。

| 名字 | X 下标 | 函数字节 | 实际字节 |
|---|---:|---|---|
| A | 0 | `0xfa` | `0xfa` |
| B | 1 | `0x87` | `0x87` |
| FF | 3 | `0xff` | `0xff` |
| A | 4 | `0xfa` | `0xfa` |

### R301-01

已确定位置 5 个，相同 5 个。没有第一处不同。

| 名字 | X 下标 | 函数字节 | 实际字节 |
|---|---:|---|---|
| FF | 7 | `0xff` | `0xff` |
| A | 8 | `0xff` | `0xff` |
| B | 9 | `0xc7` | `0xc7` |
| FF | 11 | `0xff` | `0xff` |
| B | 13 | `0xc7` | `0xc7` |

两条的已确定位置全部相同，所以做了 R301-15、R301-16、R301-17。`sign_argus` 仍未改。这三条的 `L` 同样是从 token 读出的观察值。整条 token 不是纯算。

### R301-15 / R301-16 / R301-17

`parse_argus` 与 `split_tail` 一致。三条的观察值都是 `L=16`，`|X|=0`，`|Y|=15`。`determined_ab_ff` 返回空列表。已确定位置 0 个，相同 0 个。没有第一处不同，因为没有位置可对。Y 的 15 字节不在返回列表里，没有记成相同。

| 签 | token `w0` | `wvar` | 观察 `L` | 已确定 | 相同 |
|---|---|---|---:|---:|---:|
| R301-15 | `0x73` | `7333` | 16 | 0 | 0 |
| R301-16 | `0x48` | `4857` | 16 | 0 | 0 |
| R301-17 | `0x9a` | `9a72` | 16 | 0 | 0 |

`head2‖wvar` 与各自 randlog 第二次 `rand` 相同：R301-15 是 `0x3373985b`，R301-16 是 `0x57488721`，R301-17 是 `0x729affd7`。

这一节没有改代码。`sign_argus` 没有调用，也没有修改。
