# X-Argus：follow/user 的 181 字节帧按 keystream 异或后再搜（2026-10-16）

本轮只做 `R[i] = frame[i] XOR fill_keystream(rand#2)[i % 32]`。帧的取法与 `docs/ARGUS_FRAME_181_BODY.md` 相同。先核对帧长是 181、第 0 字节是 `ca`，核对通过后才在 `R` 里搜索。不在裸帧上再搜。下标只用 `i % 32`。不改周期。循环之外没有移位。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。

`R` 里只搜两段。两次 `bytes.find` 的返回值都小于 0，所以没有偏移。没有做 R301。没有改代码。

证据类型：直接读 `artifacts/tiktok需求.MD` 里这一条 JSON，再用项目 `.venv` 的 `python.exe` 调用现成的 `parse_argus`、`aes_cbc_decrypt`、`untransform`、`frame_from_s1`、`fill_keystream`，以及 `tk_sm3.py` 的 `sm3`。强度：下面的长度、hex 和 `find` 返回值都是这一次运行的返回值。rand#2 是观察值。这不是纯算交付。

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

这与本轮指定的观察值相同。送进 `frame_from_s1` 和 `fill_keystream` 的都是 `0xb35175c7`。它是从这条 token 的 `head2` 和 `wvar` 拼出来的观察值。

## 帧门禁

`pay = aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])`，长 208。`pay[9:-18]` 长 181，与同一次 `parse_argus` 返回的 `s2` 相同。`U = untransform(pay[9:-18])`，长 181，第 0 字节 `0x40`。

undo 用 `tk_argus_s1_undo.frame_from_s1`。送进去的是整段 `U`，以及观察值 `0xb35175c7`。函数没有报错。第一返回值长 181，第 0 字节 `0xca`。核对通过。同一次 parse 里名为 `s1` 的字段长 173，没有送进 undo。

## keystream 与 R

`fill_keystream` 用 `tk_argus_pure_final.py` 里的现成函数。这一次返回 32 字节：

`e2decf90cc58f3c9879ddb6d35ade2b662a8b9b741194ef59df43952742c489c`

前 4 字节是 `e2decf90`。

`R` 长 181。每个下标只做 `R[i] = frame[i] XOR ks[i % 32]`。没有改周期，循环之外没有移位。

## 两次 find

`SM3(body)` 是 32 字节：

`561e0abd22e0658e99471744a1a8f4747997e26796d1ef8884ea34127ee7dc27`

`bytes([6]) + SM3(body)[:6]` 是 7 字节：`06561e0abd22e0`。

每次只用 `bytes.find` 找第一次出现。返回值小于 0 时记 0 次。没有把 -1 写成偏移 0。

| 次序 | 搜索内容 | 长度 | find 返回值 | 次数 | 偏移 |
|---|---|---:|---:|---:|---|
| 1 | body 原文 | 86 | -1 | 0 | 无 |
| 2 | `bytes([6]) + SM3(body)[:6]` | 7 | -1 | 0 | 无 |

两次都是 0 次。没有偏移。`R` 上没有搜完整的 32 字节 `SM3(body)`。搜索窗口没有改。R301 没有做。

## 未改动

`sign_argus` 没有调用，也没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。

rand#2 仍是这条 token 的观察值。`R` 是在这条已解出的帧上再按 `ks[i % 32]` 做的观察。这不是纯算交付。
