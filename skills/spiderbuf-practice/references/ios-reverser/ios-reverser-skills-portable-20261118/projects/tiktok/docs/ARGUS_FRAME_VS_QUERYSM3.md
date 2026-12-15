# X-Argus：帧 9a718dee 与完整 SM3(query)（2026-10-16）

只查帧 `9a718dee`（197 字节，rand#2=`0x111077db`）。未定字节对照 keystream 没有重跑，铺垫起点没有改。不连设备。不调用 IDA。不改 `sign_argus`。不改 `scripts/tk_argus_pure_final.py`。

SM3 用 `projects/tiktok/scripts/tk_sm3.py`，解释器是项目 `.venv`。`SM3(b"abc")` 等于 `66c7f0f462eeedd9d1f2d46bdc10e4e24167c4875cf2f7a2297da02b8f4ba8e0`，自测通过。

## 材料

明文用 `scripts/tk_argus_frame_fields.py` 的 `frames_in_file` 从 `artifacts/r65_writes_061324.json` 抽出。这一文件只有 1 条命中。sha256 是 `9a718deef15be771081827112f63fc96e6bb097e6ef99953f0fb2cb70c72bf15`，前 16 位与 `docs/ARGUS_FRAME_FIELDS.md` 一致，长度 197，地址 `0x2200008c0`。197 字节在，没有换帧。

query 取自同一写出页。`docs/ARGUS_FRAME_FROM_QUERY.md` 写明这条帧旁边 `0x220000180` 的 17 字节是 query，长度 `0x11`。页起点是 `0x220000000`。读出的 17 字节是 `6169643d3132333326636f756e743d3130`，ASCII 是 `aid=1233&count=10`。这段非 0 区间就是 `0x180..0x191`。同页 `0x220000060` 起 16 字节是 `0x00`，与该文写的 body 槽一致。这 17 字节来自这条捕获，不是从 R301 会话抄来顶替。

f14 的 6 字节取自文档已经写出的载荷。`docs/ARGUS_FRAME_FIELDS.md` 写 `9a718dee` 的 f14 载荷是 `5f88e41a6cec`。`docs/ARGUS_FRAME_FROM_QUERY.md` 写 `7206` 在 101..103，这 6 字节在 103..109。抽出的帧 `[101:109]` 是 `72065f88e41a6cec`，`[103:109]` 是 `5f88e41a6cec`。

## f14 六字节

`SM3(query)` 全文是 `5f88e41a6cec9015a9ef722afaaaa78d64e48095f9952f4bf81cfde9d17074d0`。前 16 字节是 `5f88e41a6cec9015a9ef722afaaaa78d`。前 6 字节是 `5f88e41a6cec`。

文档给出的 f14 六字节也是 `5f88e41a6cec`。两边逐字节相同。六字节门禁通过，随后才做 32 字节搜索。

## 32 字节搜索

只做一种比较：`0 <= i <= 165`，看 `frame[i:i+32]` 是否等于完整 `SM3(query)`。窗口个数是 166。命中次数是 **0**。没有命中偏移。

第一个失败的窗口是 `i=0`。`frame[0]` 是 `08`，`SM3(query)[0]` 是 `5f`。这两个字节不同，这一窗的 32 字节不相等。其余窗口也没有整段相等。

## 结论

f14 的 6 字节与 `SM3(query)[:6]` 一致。完整 32 字节在这 197 字节里出现 0 次。`9a718dee` 仍只是发现样本。没有 3 条未参与拟合的真 token 逐字节对拍。没有改代码。整条 X-Argus 仍未纯算。
