# pieces 与 state 逆出 frame

只用 `projects/tiktok/artifacts/r78_truth_pieces.json` 的 `truth_pieces` 和 `projects/tiktok/artifacts/r78_state.json` 的 `state_stream`。关系是 `projects/tiktok/scripts/tk_argus_pure_final.py` 第 149–152 行 `pieces_from_frame`：`n` 取 frame 与 state 长度的较小值，frame 整段反转后，`pieces[i] = fr[i] XOR state[i]`。

`truth_pieces` 长度 195。`state_stream` 长度 195。两段长度一致。

逆运算在等长时是 `frame = reverse(pieces[i] XOR state[i])`。还原长度 195。把还原结果再送回这四行，得到的字节与 `truth_pieces` 相同。

还原结果第 1 字节是 `0x50`。没有调用 `parse_message`。没有修改 `.py`。

frame 与 state 仍是捕获字节，这不是纯算交付。
