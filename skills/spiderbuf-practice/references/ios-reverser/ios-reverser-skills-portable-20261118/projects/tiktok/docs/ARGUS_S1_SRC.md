# X-Argus：s1 来源

只读 `projects/tiktok/scripts/tk_argus_pure_final.py` 的 `s2_of` 与 `sign_argus`。不连设备。没有改 `.py`。没有运行。

s1 来自入参或这些缓冲区。

`sign_argus`（240–242）的关键字参数包含 `s1`、`pieces`、`seeds`、`frame`、`state`。赋值在 252–260：

- 入参 `s1` 已给出时，252 行的 `if s1 is None` 不进入，沿用该入参。
- `pieces` 与 `seeds` 都有：254 行，`s1 = s1_from_pieces(pieces, seeds)`。`s1_from_pieces` 在 129–136。
- 否则 `frame` 与 `state` 都有，且 `seeds` 有：256 行，`s1 = s1_from_pieces(pieces_from_frame(frame, state), seeds)`。`pieces_from_frame` 在 149–152。
- 否则记缺材料（258–260）。

248 行写明 `url` / `params` / `khronos` / `r4` 当前不参与装配。`sign_argus` 与 `s2_of` 没有读取 `streamA`。

`s2_of`（113–116）要求 `head8` 为 8 字节，返回 `transform(head8 + s1)`。`s1` 接在 `head8` 之后，作为 `transform` 的输入。

这不是纯算交付。
