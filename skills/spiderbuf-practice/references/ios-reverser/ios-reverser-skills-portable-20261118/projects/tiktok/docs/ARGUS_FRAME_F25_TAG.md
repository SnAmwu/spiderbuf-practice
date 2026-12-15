# X-Argus：f25 的 tag 编码（2026-10-16）

只回答一件事：帧 `9a718dee`（sha256-16 `9a718deef15be771`）上，f25 从 tag 到载荷结束的原始字节，是否等于 protobuf 字段 25、wire type 0、值 4 的标准编码 `c80104`。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不给这个值编公式。

证据类型：帧来源与 `docs/ARGUS_FRAME_ONE_BYTE.md` 相同。用 `scripts/tk_argus_frame_fields.py` 的 `frames_in_file` 从 `artifacts/r65_writes_061324.json` 抽出原帧，再对抽出的字节调用一次 `parse_message`。原始字节是半开区间 `start..end`，含 tag，到载荷结束。解释器是 `E:\PythonCodeObject1\ios_reverser_opus\.venv\Scripts\python.exe`。强度：下面的字段号、`start`/`end`、原始 hex 都是这一次运行的返回值。

## 这一次 parse

文件命中 1 条。地址 `0x2200008c0`。sha256 是 `9a718deef15be771081827112f63fc96e6bb097e6ef99953f0fb2cb70c72bf15`。长度 197。`parse_message` 返回 24 个字段，`consumed` 为 197。`encode_message` 与这 197 字节相同。

f25 是字段号 25，wire type 0，值 4，载荷 `04`。区间 `175..178`。占用的原始字节是 `c80104`，长度 3。

## 是否等于 c80104

字段号 25 的 tag 数值是 `(25<<3)|0 = 200`。200 大于 127，tag 的 varint 是 `c8 01`，后面载荷 `04`。标准编码是 `c80104`。

这一次取出的原始字节是 `c80104`。相等。

3 字节里的 tag 是 `c801`，是字段 25、wire type 0 的标准编码。未解释的内容只剩值字节 `04`。这个值已经在 `docs/ARGUS_FRAME_F25.md` 里对过 khronos：`9a718dee` 上 f25 是 `04`，与该帧 khronos `1791584032` 的最低字节、次低字节、再次低字节都不相同。本轮不给 `04` 编公式。

`docs/ARGUS_FRAME_COVERED.md` 把 f25 的未解释长度记为 3。那 3 字节就是这次的 `c80104`。tag 两字节是标准编码。还没有依据的是值字节 `04`。

## 未改动

`tk_argus_frame_fields.py` 没有改。`sign_argus` 没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
