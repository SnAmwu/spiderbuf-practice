# X-Argus：回放帧 fill_s1 与 recover_a（2026-10-16）

本轮只核已经逐字节对拍过的回放帧 `9a718dee`。不连设备。不调用 IDA。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不切 R301 的 S1。不搜 khronos。不做 XOR。不换别的帧。

全等才说明 `fill_s1` 与 `recover_a` 在这条回放帧上互逆。这条帧不是由 query 生成的，所以全等也不是纯算交付。本轮结果不是全等。

## 材料

原帧从 `artifacts/r65_writes_061324.json` 抽出。`scripts/tk_argus_device_fill_check.py` 的 `frames_in_text` 与 `scripts/tk_argus_frame_fields.py` 的 `frames_in_file` 各命中 1 条，地址都是 `0x2200008c0`，两条抽出的字节相同。长度 197。sha256 是 `9a718deef15be771081827112f63fc96e6bb097e6ef99953f0fb2cb70c72bf15`。前 16 位是 `9a718deef15be771`，与 `docs/ARGUS_DEVICE_FILL.md` 里这条重放帧一致。

已保存的回放 S1 是 `artifacts/r43_real_fourpiece.json` 的 `replay_degenerate.S1_197_hex`。长度 197，开头 `0588833b`。

正向函数用 `scripts/tk_argus_device_fill_check.py` 的 `fill_s1`。`docs/ARGUS_DEVICE_FILL.md` 写这条帧经该排法对重放 `S1_197` 是 197/197。没有改用别的 fill。rand#2 是 `0x111077db`。

## 第 1 步

`out = fill_s1(原帧, 0x111077db)`。`out` 长度 197。第 0 字节：`out` 是 `0x05`，已保存回放 S1 是 `0x05`。整段逐字节相同，**197/197**。

第 1 步通过，才做第 2 步。

## 第 2 步

`P = tk_argus_invert_ascii.recover_a(out, 0x111077db)`。`P` 与原帧都是 197 字节。第一处下标是 0：`P` 是 `0x62`，原帧是 `0x08`。

没有统计下标 0 之后还有多少字节相同。没有搜索 khronos。没有 XOR。

因此 `recover_a(fill_s1(原帧))` 与这条原帧不是全等。这一对函数在这条回放帧上不是互逆。设备 S1 本轮没有比较。整条 X-Argus 仍未纯算。

## 未改动

`sign_argus` 没有调用，也没有修改。已有脚本没有改。
