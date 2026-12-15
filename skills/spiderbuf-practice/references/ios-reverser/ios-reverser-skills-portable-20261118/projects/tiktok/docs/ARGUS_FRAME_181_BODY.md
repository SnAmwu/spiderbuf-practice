# X-Argus：follow/user 的 181 字节帧里搜 body（2026-10-16）

本轮只在 follow/user 这一条解出的 181 字节帧里做三次连续 `find`。样本是 `artifacts/tiktok需求.MD` 里 path 为 `/aweme/v1/commit/follow/user/` 的对象。取帧方法与 `docs/ARGUS_F13_SECOND_BODY.md` 相同。先核对帧长是 181、第 0 字节是 `ca`，核对通过后才搜索。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不滑动帧去对 protobuf。不重比前 16 字节。三次都是 0 次，所以没有改搜索窗口，也没有做 R301-00。

证据类型：直接读该 MD 里这一条 JSON，再用项目 `.venv` 的 `python.exe` 调用现成的 `parse_argus`、`aes_cbc_decrypt`、`untransform`、`frame_from_s1`，以及 `tk_sm3.py` 的 `sm3`。强度：下面的长度、hex 和次数都是这一次运行的返回值。rand#2 是观察值。这不是纯算交付。

## SM3 自测

`sm3(b"abc")` 为 32 字节，hex 是 `66c7f0f462eeedd9d1f2d46bdc10e4e24167c4875cf2f7a2297da02b8f4ba8e0`，与 `tk_sm3.py` 里的标准测试向量相同。自测通过。

## 读到的输入

该文件扫出 4 个 JSON 对象。命中这一条的只有 1 个：path 以 `/aweme/v1/commit/follow/user/` 开头，`header["x-khronos"]` 是字符串 `1791190352`，同一对象有 `body`。

`x-argus` 是 280 个 base64 字符。`base64.b64decode` 得到 `raw` 210 字节。

`body` 是同一对象上的表单字符串。按 UTF-8 编码后是 86 字节，原文是：

`action_time=1791190352517&is_network_available=true&type=0&user_id=6553506323073105921`

这 86 字节的 hex 是：

`616374696f6e5f74696d653d313739313139303335323531372669735f6e6574776f726b5f617661696c61626c653d7472756526747970653d3026757365725f69643d36353533353036333233303733313035393231`

## 观察到的 rand#2

`parse_argus` 正常返回。`head2` 是 `c775`，2 字节。`wvar` 是 `51b3`，2 字节。按小端拼 4 字节时，`head2` 在前，`wvar` 在后，4 字节是 `c77551b3`。按小端读成整数，八位 hex 是 `b35175c7`。

这与本轮指定的观察值相同。送进 `frame_from_s1` 的就是 `0xb35175c7`。它是从这条 token 的 `head2` 和 `wvar` 拼出来的观察值。

## 帧

`pay = aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])`，长 208。`pay[9:-18]` 长 181，与同一次 `parse_argus` 返回的 `s2` 相同。`U = untransform(pay[9:-18])`，长 181，第 0 字节 `0x40`。

undo 用 `tk_argus_s1_undo.frame_from_s1`。送进去的是整段 `U`，以及观察值 `0xb35175c7`。函数没有报错。第一返回值长 181，第 0 字节 `0xca`。核对通过，下面三次搜索都在这 181 字节上。同一次 parse 里名为 `s1` 的字段长 173，没有送进 undo。

## 三次 find

`SM3(body)` 是 32 字节：

`561e0abd22e0658e99471744a1a8f4747997e26796d1ef8884ea34127ee7dc27`

`bytes([6]) + SM3(body)[:6]` 是 7 字节：`06561e0abd22e0`。

每次只用 `bytes.find` 找第一次出现。返回值小于 0 时记 0 次。

| 次序 | 搜索内容 | 长度 | 次数 |
|---|---|---:|---:|
| 1 | body 原文 | 86 | 0 |
| 2 | SM3(body) 完整 32 字节 | 32 | 0 |
| 3 | `bytes([6]) + SM3(body)[:6]` | 7 | 0 |

三次都是 0 次。没有偏移。搜索窗口没有改。R301-00 没有做。

## 未改动

`sign_argus` 没有调用，也没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
