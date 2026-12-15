# X-Argus：S1 前 2 字节与 body 往返（2026-10-16）

本轮只做事先登记的结构核对：两条的 `S1[0:2]` 是否与 `seeds` 这 2 字节全相同。两条都全相同，才对 `body=S1[2:]` 做 `fill_s1(recover_a(body, rand#2))` 与 `body` 的往返。往返两条都逐字节全等，才在新的 `P=recover_a(body, rand#2)` 里搜索连续 ASCII khronos。不连设备。不调用 IDA。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不新写 fill，不新写逆变换。

上一轮 `docs/ARGUS_TAIL_SHORT_AB.md` 对整段 S1 做了往返。R301-00 的正向输出与 S1 都是 173 字节，下标 0 是正向 `0xc5`、S1 `0x34`，位置规则没有做。w0 已核对：R301-00=`0xaf`，R301-01=`0x07`。本轮没有重做 w0，也没有重跑整段 S1。

证据是这两条已有 token 的离线字节比较。`parse_argus` 读出 S1 与 seeds，正向和反解用上一轮已经用过的现成函数。前缀相同只覆盖这两条的前 2 字节。body 往返在 R301-00 的第一处差异处停止。这个结果不能外推到其余签。

## 长度

样本是 `artifacts/r301_argus_session_20261012_225026.json` 的 `recs[0]`、`recs[1]`。S1 与 seeds 由 `scripts/tk_argus_pure_final.py` 的 `parse_argus` 读出。该函数把 seeds 取成 S1 的前 2 字节。

- R301-00：`len(S1)=173`
- R301-01：`len(S1)=189`

与登记长度相同，没有在这里停止。

## 前缀

比较的是 `S1[0:2]` 与同一条 `parse_argus` 返回的 seeds。只取这 2 字节，没有改用偏移 1、4 或其它切法。

- R301-00：`S1[0:2]=34bd`，seeds=`34bd`。2 字节全相同。
- R301-01：`S1[0:2]=086f`，seeds=`086f`。2 字节全相同。

两条都是 2 字节全相同，前缀成立。前缀成立只说明这两条 S1 以各自的 seeds 开头。纯算交付没有成立。

## body 往返

反解用 `scripts/tk_argus_invert_ascii.py` 的 `recover_a`。正向用 `scripts/tk_argus_device_fill_check.py` 的 `fill_s1`。rand#2 用登记值：R301-00 是 `0x1eaf6319`，R301-01 是 `0x7007cc35`。这两值与本文件对应记录的第二次 `fn=rand`、以及 `head2‖wvar` 的小端整数相同。

只做了 R301-00。`body=S1[2:]`，`len(body)=171`。`recover_a` 的输出是 171 字节，`fill_s1` 的输出也是 171 字节。整段不相等。第一处下标是 0：正向字节 `0xb4`，body 字节 `0x25`。

按门禁在这里停止。没有对 R301-01 做往返，所以没有 R301-01 的 `len(body)`。没有统计 R301-00 在下标 0 之后还有多少字节相同。没有搜索 khronos `1791816651` 与 `1791816652`。没有 XOR，也没有用别的针。

## 未改动

`sign_argus` 没有调用，也没有修改。已有脚本没有改。
