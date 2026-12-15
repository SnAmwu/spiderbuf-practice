# X-Argus：f3、f31 的 tag 编码（2026-10-16）

只回答一件事：帧 `9a718dee`（sha256-16 `9a718deef15be771`）上，f3 与 f31 从 tag 到载荷结束的原始字节，是否分别等于 `18b4f7cbbe07` 与 `f801e6ee91b207`。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不给这两段载荷编公式。

证据类型：帧来源与 `docs/ARGUS_FRAME_F25_TAG.md` 相同。用 `scripts/tk_argus_frame_fields.py` 的 `frames_in_file` 从 `artifacts/r65_writes_061324.json` 抽出原帧，再对抽出的字节调用一次 `parse_message`。原始字节是半开区间 `start..end`，含 tag，到载荷结束。解释器是 `E:\PythonCodeObject1\ios_reverser_opus\.venv\Scripts\python.exe`。强度：下面的字段号、wire type、`start`/`end`、原始 hex 都是这一次运行的返回值。

## 这一次 parse

文件命中 1 条。地址 `0x2200008c0`。sha256 是 `9a718deef15be771081827112f63fc96e6bb097e6ef99953f0fb2cb70c72bf15`。长度 197。`parse_message` 返回 24 个字段，`consumed` 为 197。`encode_message` 与这 197 字节相同。

f3 是字段号 3，wire type 0，载荷 `b4f7cbbe07`。区间 `8..14`。占用的原始字节是 `18b4f7cbbe07`，长度 6。

f31 是字段号 31，wire type 0，载荷 `e6ee91b207`。区间 `187..194`。占用的原始字节是 `f801e6ee91b207`，长度 7。

## 是否等于预期

f3：字段号 3 的 tag 数值是 `(3<<3)|0 = 24`。24 小于 128，tag 是 1 字节 `18`，后面载荷 `b4f7cbbe07`。标准编码是 `18b4f7cbbe07`。这一次取出的原始字节是 `18b4f7cbbe07`。相等。

f31：字段号 31 的 tag 数值是 `(31<<3)|0 = 248`。248 大于 127，tag 的 varint 是 `f8 01`，后面载荷 `e6ee91b207`。标准编码是 `f801e6ee91b207`。这一次取出的原始字节是 `f801e6ee91b207`。相等。

两段的 tag 都是字段号加 wire type 0 的标准编码。f3 的 tag 是 `18`。f31 的 tag 是 `f801`。

## 未解释的内容

`docs/ARGUS_FRAME_COVERED.md` 把 f3、f31 的未解释长度记为 6 和 7。那 6 字节就是这次的 `18b4f7cbbe07`，那 7 字节就是这次的 `f801e6ee91b207`。两段里的 tag 是标准编码。未解释的内容只剩这两段载荷：f3 的 `b4f7cbbe07`，f31 的 `e6ee91b207`。

这两段载荷已经在 `docs/ARGUS_FRAME_VARY_VARINT.md` 和 `docs/ARGUS_FRAME_RAND_SM3.md` 里对过。前一份对的是 khronos `1791584032` 的 protobuf unsigned varint，以及该 khronos 乘 2 的 protobuf unsigned varint。后一份对的是 `SM3(LE32(rand#2))` 与 `SM3(LE32(rand#3))` 的前 5 字节。本轮不重跑这两次比较，不给这两段载荷编公式。

## 未改动

`tk_argus_frame_fields.py` 没有改。`sign_argus` 没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
