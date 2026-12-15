# X-Argus：另一份 body 上的 f13 式子（2026-10-16）

本轮只检验一件事：帧 `9a718dee` 上 f13 载荷等于 `bytes([6]) + SM3(body)[:6]` 的这一式，在另一份 body 上是否仍成立。样本是 `artifacts/tiktok需求.MD` 里 path 为 `/aweme/v1/commit/follow/user/`、`x-khronos` 为 `1791190352` 的那一条。这不是 3 条 holdout。不连设备。不调用 IDA。不改 `tk_argus_pure_final.py`、`tk_argus_s1_undo.py`、`tk_argus_frame_known.py`。不调用、不改 `sign_argus`。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。

证据类型：直接读该 MD 里这一条 JSON，再用项目 `.venv` 的 `python.exe` 调用现成的 `parse_argus`、`untransform`、`frame_from_s1`、`parse_message`。强度：下面的长度、hex 和 consumed 都是这一次运行的返回值。帧没有吃完，所以没有取 f13，也没有计算这条 body 的 SM3。

## 读到的输入

该文件扫出 4 个 JSON 对象。命中这一条的只有 1 个：path 以 `/aweme/v1/commit/follow/user/` 开头，`header["x-khronos"]` 是字符串 `1791190352`，`header["x-argus"]` 有值，同一对象有 `body`。前面那个 path 为 `/aweme/v1/user/follower/list/` 的对象有 `x-argus`，没有 `body` 键，没有使用。

`x-argus` 是 280 个 base64 字符。`base64.b64decode` 得到 `raw` 210 字节。

`body` 是同一对象上的表单字符串。按 UTF-8 编码后是 86 字节，原文是：

`action_time=1791190352517&is_network_available=true&type=0&user_id=6553506323073105921`

这 86 字节的 hex 是：

`616374696f6e5f74696d653d313739313139303335323531372669735f6e6574776f726b5f617661696c61626c653d7472756526747970653d3026757365725f69643d36353533353036333233303733313035393231`

该文件没有 `fn=rand`。

## 观察到的 rand#2

`parse_argus` 正常返回，字典里有 `head2` 和 `wvar`。`head2` 是 `c775`，2 字节。`wvar` 是 `51b3`，2 字节。按小端拼 4 字节时，`head2` 在前，`wvar` 在后，4 字节是 `c77551b3`。按小端读成整数，八位 hex 是 `b35175c7`。

这是从这条 token 的 `head2` 和 `wvar` 拼出来的观察值。它不是纯算输入，也不是 `fn=rand` 的返回值。

## 帧

`pay = aes_cbc_decrypt(K_ARGUS, IV_ARGUS, raw[2:])`，长 208。`pay[9:-18]` 长 181，与同一次 `parse_argus` 返回的 `s2` 相同。`U = untransform(pay[9:-18])`，长 181，第 0 字节 `0x40`。

undo 用 `tk_argus_s1_undo.frame_from_s1`。送进去的是整段 `U`，以及上面这个观察值 `0xb35175c7`。函数没有报错。第一返回值长 181，第 0 字节 `0xca`。同一次 parse 里名为 `s1` 的字段长 173，没有送进 undo。

## 帧没有吃完

`parse_message` 返回的字段列表是空的，`consumed` 是 0，帧长是 181。停止处是下标 0。从下标 0 起的前 24 字节是：

`ca8ddca9817204e01a1d7c04b42600d331de9a4d31399cef`

同一函数从下标 0 读 key。这个 varint 跨 6 字节，字段号是 489670762713，wire type 是 2。字段号大于 80，函数在把 `consumed` 向前推进之前返回。因此收下的字节数是 0。

没有改切法，没有改式子，没有取 f13。因为帧没有吃完，没有把 f13 载荷与 `bytes([6]) + SM3(body)[:6]` 比较，也没有为这条 body 调用 `sm3`。

## 未改动

`sign_argus` 没有调用，也没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
