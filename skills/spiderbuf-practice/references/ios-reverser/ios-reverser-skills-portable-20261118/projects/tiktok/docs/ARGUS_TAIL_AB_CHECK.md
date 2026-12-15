# X-Argus tail A/B/0xFF 核对（2026-10-15）

## 结论

`docs/ARGUS_TAIL_XY.md` 里的 A、B、`0xFF` 规则可以执行。输入是 `w0 = LE(rand#2)[2]`，以及调用方另行给出的 `L`。

按该文档的拟合切分，harvest holdout（会话序号 `i % 5 == 4`）里、文件顺序的前 3 条 `pieces=459`，规则写出的位置与 token 的 X 逐字节相同。第一处失败：没有。

整条 token 仍未纯算。这 3 条的 `L` 来自 `parse_argus` 读到的 tail 末字节，还不是纯算输入。C、`|X|>8` 的前缀、第二份的 `0x80` 翻转、Y、pieces、seeds、head8 仍没有来源。

## 规则

字节式照 `ARGUS_TAIL_XY.md`，没有新式，也没有补 C：

```text
A  = 0xFF ^ ((w0 >> 5) & 7)
B  = (((~w0) & 0x1F) << 3) | 0x07
FF = 0xFF
```

`|X| = 16 - L`。`wvar = LE(rand#2)[2:4]`，`w0` 是其中第 1 字节。

`|X| >= 8` 时，`s = |X| - 8`，`r = s mod 4`。`[A, B, C, FF]` 左旋 `r` 字节后放在 `X[s:s+4]`，第二份在 `X[s+4:s+8]`。第二份的局部下标 2 可能再 XOR `0x80`，该字节不由 `w0` 与 `L` 决定。脚本只返回两份里符号为 A、B 或 `0xFF`、且不在这个翻转位上的字节。

`|X| = 7` 时返回 `A@0`、`B@1`、`FF@3`、第二份的 `A@4`。第二份的 B 是翻转位，不返回。`|X| = 6` 时返回 `A@0`、`B@1`、`FF@3`、第二份的 `B@5`。第二份的 A 是翻转位，不返回。`|X| < 6` 时只返回仍落在 X 里的第一格 A、B、`FF`。

## 样本

`ARGUS_TAIL_XY.md` 写明旧 4 签和 R301 全部进入训练集。本轮不用 `artifacts/r301_argus_session_20261012_225026.json` 做验收。

harvest 切分与该文档相同：`artifacts/harvest_dataset.json` 按文件顺序，空 launch 不计；同一 launch 内 `X-Khronos` 间隔大于 120 秒或倒退超过 2 秒就切开；`i % 5 == 4` 为 holdout。本轮复跑：条目 262，空条目 26，去重后可解析 790，重复跳过 13，解析失败 0，会话 237，holdout 171，harvest 训练 619。与文档的 790、重复 13、解析失败 0、holdout 171、训练 harvest 619 一致。同一套切分再核库存 `tx` / `ty` / `wvar`：核对 787，不一致 0。

holdout 里 `pieces=459` 有 167 条。验收是其中文件顺序的前 3 条。`rand#2` 由 `head2 ‖ wvar` 复原。这 3 条没有独立 randlog。

| 签 | i | khronos | rand#2 | w0 | L | \|X\| | X |
|---|---:|---:|---|---|---:|---:|---|
| `H20261014_031407-00-00` | 4 | 1791917123 | `0x4467fe1d` | `0x67` | 9 | 7 | `fcc7dffffcc7df` |
| `H20261014_031407-00-01` | 4 | 1791917125 | `0x03bd3c3e` | `0xbd` | 5 | 11 | `c1d616fffa1744fffa1744` |
| `H20261014_115901-00-00` | 9 | 1791950346 | `0x23127f74` | `0x12` | 9 | 7 | `ff6fceffff6fce` |

算术与脚本输出：

- `w0=0x67`：`(w0>>5)&7 = 3`，`A=0xFC`，`(~w0)&0x1F=0x18`，`B=0xC7`。`|X|=7`，写出 `A@0=fc B@1=c7 FF@3=ff A@4=fc`。X 上这 4 个字节相同。
- `w0=0xbd`：`(w0>>5)&7 = 5`，`A=0xFA`，`(~w0)&0x1F=0x02`，`B=0x17`。`|X|=11`，`s=3`，`r=3`，写出 `FF@3=ff A@4=fa B@5=17 FF@7=ff A@8=fa`。X 上这 5 个字节相同。前缀 `c1d616` 在格子之外，脚本没有生成。
- `w0=0x12`：`(w0>>5)&7 = 0`，`A=0xFF`，`(~w0)&0x1F=0x0D`，`B=0x6F`。`|X|=7`，写出 `A@0=ff B@1=6f FF@3=ff A@4=ff`。X 上这 4 个字节相同。

翻转位只记录、不作为脚本输出：第 1 条下标 5 为 `c7`，第 2 条下标 9 为 `17`，第 3 条下标 5 为 `6f`。这 3 个字节等于各自的 B。`ARGUS_TAIL_XY.md` 已写明翻转位没有从 rand、khronos、head8、wvar 推出，本轮不把这 3 个观察写成公式。

## 仍缺的来源

- **L。** 它决定 `|X|` 和相位。本轮从 token 读取。
- **C。** 没有字节式。
- **第二份的 `0x80` 翻转。** 脚本只给出下标，不给出字节。
- **`|X|>8` 的前缀，以及 Y。**
- **pieces、seeds、head8。** 本轮没有来源。`ARGUS_TAIL_XY.md` 已记录这些字节对不上 rand、khronos、head8、seeds、pieces 的截断哈希或固定偏移；本脚本不用它们填尾部。

`scripts/tk_argus_tail_xy.py` 只包含上述 A、B、`0xFF` 这一截。未套 `docs/ARGUS_SEEDS_SHORT.md` 的 seeds 端点公式。`sign_argus` 未改。README 未改。未连设备。
