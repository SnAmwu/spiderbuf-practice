# X-Argus：tail 自查比较

只读 `projects/tiktok/scripts/tk_argus_pure_final.py` 第 261–280 行。未改 `.py`。未运行 `sign_argus`。

269 行 `wvar_t != w`：

- 左：`wvar_t`（268 行 `x, wvar_t, y, L = split_tail(tail18)`）
- 右：`w`（267 行 `w = wvar_of_rand2(rand2)`）

272 行 `L != 16 - len(x)`：

- 左：`L`（268 行 `split_tail(tail18)` 的第 4 个返回值）
- 右：`16 - len(x)`（`x` 是同一行的第 1 个返回值）

275 行 `len(s1) != pieces_len + 2`：

- 左：`len(s1)`
- 右：`pieces_len + 2`（274 行 `pieces_len = len(pieces_from_s1(s1))`）

这不是纯算交付。
