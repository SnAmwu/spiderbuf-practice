# X-Argus：frame 与 state

只读 `projects/tiktok/scripts/tk_argus_pure_final.py` 的 `pieces_from_frame`。不连设备。没有改 `.py`。没有运行。

`pieces_from_frame`（149–152）的参数注解：

- `frame_plain: bytes`（149）。调用处的 frame 对应该参数。
- `state: bytes`（149）。

函数内 `state` 只作为已传入的字节串使用：150 行取 `len(state)`，152 行取 `state[i]`，与反转后的 `frame_plain` 逐字节异或。这里没有用 rand2、khronos、count 或静态常量给 `state` 赋值。

frame 与 state 仍是入参。

这不是纯算交付。
