# X-Argus：长 token 重装核对（2026-10-15）

只核对现有重装是否还能把长 token 逐字节拼回去。不连设备。不改 README。不改 `scripts/tk_argus_pure_final.py`。不搜 459/461 立即数，不做帧异或。370 字节帧不作为 461 字节 S1 的装填输入。

材料从同一条 token 解析出来再喂回去。这不是纯算。

## 结论

自测仍是 ALL PASS。`sign_argus` 对这 5 条长 token 的重装是 **0/5**：喂回 pieces、seeds、head8、tail、rand#2、rand#3 之后，五条都在族检查抛出 `ValueError`，没有产出可比较的 token。再传入 count=11 仍然是同一条族错误。

自测 T2 用的 `s1_from_pieces` + `assemble_payload` + `envelope` 是另一条现有链。count 保持函数默认 10 时，5 条 raw 都与原 token 不同，第一处都在下标 2，也是 **0/5**。count 取 11 或 12 时，这两档的 rand3 尾都是该 token 里的 `01501718`，5 条 raw 与原 token 逐字节相同，**5/5**。11 和 12 在这 5 条上写出同一条 token，分不开。

这个 count 来自 token 的 rand3 尾，不来自 query。`sign_argus` 即使带上它也不接受 pieces=459。整条 token 仍未纯算。没有从 query、body、khronos 独立生成的未见真 token。

## 自测

命令：`.venv\Scripts\python.exe projects\tiktok\scripts\tk_argus_pure_final.py`。退出码 0，打印 `VERDICT: ALL PASS`。

| 项 | 结果 |
|---|---|
| T0 | transform / R69 round-trip 通过，AES 交叉通过 |
| T1 | 重放退化 226B 通过 |
| T2 | 4/4 逐字节，head2 / wvar / rand3 预测通过 |
| T3 | 18/18 逐字节；随机源预测 17/17；1 条无 randlog，跳过预测 |
| T4 | 22/22 |
| T5 | pieces 与帧关系 195/195，帧关键字段通过 |
| T6 | sign_key 槽位 17 次，其中中部 4 字节等于 LE(rand#2) 的签 13 个；该测按脚本原样返回通过 |
| T7 | 通过 |
| T8 | `fill_piece` 对 r70 写出 197/197；`\|0x20` 常量中 3/197；重放 pieces 失败下标 `[0, 194]` |
| T9 | `fill_keystream` 061324 与 061634 通过 |

## 五条 token

解析用 `parse_argus`。rand#2 是该 token 的 `head2‖wvar` 小端整数。rand#3 是 `rand3field` 里的 4 字节小端。核对三条沿用装填对照里已经点名的下一批，并在本轮 harvest 报告里复核长度：h51 轮 3、h53 轮 1、h56 轮 2。

每一轮的 `tkdump.log` 里，这个 pid 只有一个会话、一个该轮标记、一个 `X-Khronos`、一条 `X-Argus`。这条 `X-Argus` 都在对应 `report.json` 的 `tokens` 里。h53 的报告里 khronos `1791967437` 有两条，本轮用的是轮 1，`head2` 是 `f323`。h56 的同一 khronos 也有两条，本轮用的是轮 2，`head2` 是 `d8dc`。

五条都是 base64 664、raw 498、S1 461、pieces 459。`pieces_len` 与 `len(pieces)` 一致。`s1_from_pieces(pieces, seeds)` 与解析出的 S1 一致。`head2_of_rand2`、`wvar_of_rand2` 与 token 里的 head2、wvar 一致。

| 轮 | harvest | pid | khronos | rand#2 | rand#3 | tail L | \|X\| | S1 sha16 |
|---|---|---:|---:|---|---|---:|---:|---|
| h41 轮 0 | `harvest_20261014_145632_h41` | 37952 | 1791960997 | `0x67e5127c` | `0x525bb53c` | `0x09` | 7 | `8a55949bcc66dad4` |
| h48 轮 1 | `harvest_20261014_154225_h48` | 39234 | 1791963751 | `0x088b1873` | `0x03acd5e2` | `0x08` | 8 | `ce35a17b137a4236` |
| h51 轮 3 | `harvest_20261014_162925_h51` | 40412 | 1791966573 | `0x78a4d440` | `0x0d6af3a1` | `0x03` | 13 | `5a3112265b5364b7` |
| h53 轮 1 | `harvest_20261014_164351_h53` | 40740 | 1791967437 | `0x5b4c23f3` | `0x63cc5558` | `0x07` | 9 | `fc53e407319b450d` |
| h56 轮 2 | `harvest_20261014_171231_h56` | 41517 | 1791969158 | `0x0a0ddcd8` | `0x141dee10` | `0x05` | 11 | `e674a5d1ae98293d` |

五条的 `rr3_tail` 都是 `01501718`。`RAND3_TAIL_BY_COUNT` 里等于这 4 字节的是 count=11 和 count=12。count=10 的尾是 `01d01718`。

## 重装

空调用 `sign_argus()` 抛 `ArgusMaterialMissing`，缺的是 s1 或 (pieces+seeds) 或 (frame+state+seeds)，以及 head8、tail18、rand2、rand3。这个拒绝保持原样。

喂回解析出的 pieces、seeds、head8、tail18、rand#2、rand#3 之后：

| 轮 | `sign_argus` | 再加 count=11 | count=10 的装配链 | count=11 与 count=12 的装配链 |
|---|---|---|---|---|
| h41 轮 0 | `ValueError`：pieces=459，期望标记 `0x-1`，实得 `0x09` | 同一条族错误 | raw 下标 2：`0x23` 对 `0x35` | 逐字节相同 |
| h48 轮 1 | 实得 `0x08` | 同一条族错误 | raw 下标 2：`0xaf` 对 `0x38` | 逐字节相同 |
| h51 轮 3 | 实得 `0x03` | 同一条族错误 | raw 下标 2：`0xb6` 对 `0xe2` | 逐字节相同 |
| h53 轮 1 | 实得 `0x07` | 同一条族错误 | raw 下标 2：`0x52` 对 `0x79` | 逐字节相同 |
| h56 轮 2 | 实得 `0x05` | 同一条族错误 | raw 下标 2：`0xea` 对 `0x6d` | 逐字节相同 |

`FAMILY_MARKER` 仍是 `{171: 0x09, 187: 0x02, 203: 0x10}`。459 不在表里，错误字符串里的期望标记是格式化缺省 `0x-1`。五条的 L 分别是 `0x09`、`0x08`、`0x03`、`0x07`、`0x05`，所以 L 在这 5 条上不是 pieces 长度的单值函数。

count=10 时，`rand3field` 与 token 只差下标 6：重建是 `01d01718`，token 是 `01501718`。同一条上 `s2_of(s1, head8)` 与解析出的 S2 相同，tail18 原样使用。raw 下标 2 是 AES 密文的首字节；head2 两字节在这之前。

## 仍须从 token 取出的字段

这 5 个会话的 `tkdump.log` 和 `report.json` 都没有 query、body、`count=`。下面各项本轮都是从 token 解析出来再喂回去的，没有从 query 算出：

- pieces，459 字节
- seeds，2 字节
- head8，8 字节
- tail18 里的 X、Y 和末字节 L。wvar 在 rand#2 已知时等于 `LE(rand#2)[2:4]`；本轮的 rand#2 本身也取自这条 token
- rand#2
- rand#3
- count，或等价的 rand3 尾 `01501718`。默认 count=10 写不出这个尾。11 与 12 写出来相同

整条 X-Argus 纯算未交付。

## 族检查放行 459（同日续）

`sign_argus` 的族检查现已放行 pieces 长度 459。对应 S1 长度沿用 `s1_from_pieces` 的现有关系 `|S1| = |pieces| + 2`，即 461。`FAMILY_MARKER` 仍是 `{171: 0x09, 187: 0x02, 203: 0x10}`。459 没有写入该表：这 5 条的末字节仍分别是 `0x09`、`0x08`、`0x03`、`0x07`、`0x05`，不是该长度的单值。其它 pieces 长度仍走原检查。抽查 200、283、299、427、458、460、461、462，仍抛原来的族 `ValueError`。`RAND3_TAIL_BY_COUNT` 未改。下面的重装显式传 `count=11`。

自测命令仍是 `.venv\Scripts\python.exe projects\tiktok\scripts\tk_argus_pure_final.py`。退出码 0，`VERDICT: ALL PASS`。另外用 `sign_argus` 重装旧样本里带 rand#2 的 21 条（pieces 为 171、187 或 203，count 用各条自己的值），21/21 逐字节相同。

同一 5 条，材料仍从该 token 的 `parse_argus` 取出（pieces、seeds、head8、tail18、rand#2、rand#3），再调用 `sign_argus(..., count=11)`。选出的 token 与上表的 khronos、head2、rand#2、rand#3、S1 sha16 一致。5 条 base64 与原 token 逐字节相同，**5/5**。这是重装，不是纯算。query、body、khronos 没有进入装配。

仍须从 token 取出的字段与上一节相同，名单不改：

- pieces，459 字节
- seeds，2 字节
- head8，8 字节
- tail18 里的 X、Y 和末字节 L。wvar 在 rand#2 已知时等于 `LE(rand#2)[2:4]`；本轮的 rand#2 本身也取自这条 token
- rand#2
- rand#3
- count，或等价的 rand3 尾 `01501718`。默认 count=10 写不出这个尾。11 与 12 写出来相同

整条 X-Argus 纯算未交付。没有从 query、body、khronos 独立生成的未见真 token。
