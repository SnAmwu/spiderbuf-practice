# X-Argus：state 调用处

只读 `projects/tiktok/scripts` 里 `pieces_from_frame(` 与 `sign_argus(` 的调用。不连设备。没有改 `.py`。没有运行。

state 仍是整段字节入参。没有一处用 rand2、khronos、count 或静态常量给 `state` 赋值。

调用处：

- `tk_argus_pure_final.py` 256：`pieces_from_frame(frame, state)`。`state` 是 `sign_argus`（241）的参数，原样传入。
- `tk_argus_pure_final.py` 437：`pieces_from_frame(fr, st[:n])`。`st` 来自 434 行 `_load('r78_state.json')['state_stream']` 经 `bytes.fromhex` 得到的字节，再取前 `n` 字节。`_load`（288–290）只读 artifact JSON。
- `tk_argus_pure_final.py` 617：`sign_argus(...)` 未传 `state`。
- `tk_argus_pure_draft.py` 336：`sign_argus(...)`。该函数（261–263）没有 `state` 参数。
- `tk_argus_pure_draft.py` 398：`sign_argus(...)`。同样未传 `state`。

定义行 149、240、237、261，以及文档字符串 247，不是调用。

这不是纯算交付。
