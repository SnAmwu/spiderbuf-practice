# X-Argus：docs 与 artifacts 里已写的整段等式

只查 `projects/tiktok/docs` 与 `projects/tiktok/artifacts` 的 `.md`、`.json`、`.txt`、`.log`。不连设备。不改 `.py`。未打开 `replay_snap_20261009_231541.json`。

左值只认整段 `seeds`、整段 `head8`、整段 `tail18`。右值只认 query、body、khronos、rand2、rand3、常量或低维整数。从 token、s2、pay 切开的式子，空数组，空对象，以及 `ARGUS_SEEDS_PURE.md`、`ARGUS_HEAD8_TAIL_PURE.md`、`ARGUS_PURE_CENSUS.md`、`ARGUS_CENSUS_OR_PID.md`、`ARGUS_ASSIGN_PURE.md` 不计入。

没有。

见到的赋值都不是这一条。`tail18 = pay[-18:]`、`head8 = untransform(s2)[0:8]`、`head8 = out[0:8]`、`head8 = rev(pay[470:478]) …` 是从 pay 或 s2 切开。`tail18 = X ‖ wvar ‖ Y ‖ L`、`seeds = f(栈帧参数, pieces 尾)`、`head8 = reverse(streamA[468..475]) ^ F[(pos-1)&3]` 的右值还有允许集以外的名字。样本行里的 `head8=<十六进制>` 以及 `seeds=34bd`、`seeds=086f` 是该条已经观测到的字节，彼此取值不同，不是由允许输入写成的等式。大于 80MB 的 21 个文本里没有 `seeds`、`head8`、`tail18` 的赋值。

没有比第 0 字节。没有试算。

未改代码。

这不是纯算交付。
