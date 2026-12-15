# X-Argus sign_key 交叉引用（2026-10-16）

本轮只核对当前 IDB 是不是含 X-Argus `sign_key` 的那份，并在命中时列交叉引用。不连设备，不 attach，不改 `scripts/tk_argus_pure_final.py`。未关闭 IDA GUI。

## 结论

- IDB 是否对：否。`server_health` 返回的模块是 `libmtguard.so`，IDB 与输入文件都在美团 `so_analysis` 路径下。路径和模块名都不含 MusicallyCore、TikTok、Aweme、metasec、argus。
- 常量是否命中：未搜索。因此没有命中地址。
- xref 条数：0。没有对该常量做 xref。
- 是否 decompile：否。
- 有没有看到 rand#2 进入摘要：没有看到。没有反编译，也没有看到 rand 的 4 字节被拼进 SM3 或其它摘要更新。
- 整条 X-Argus 仍未纯算。本轮没有逐字节纯算 token。

## 停止原因

当前 IDB 不是 Argus 所在库，没有 xref。两个已注册插件端口的 `server_health` 都是同一份 `libmtguard.so`，关键字不符合，按步骤停止。未调用 `find_bytes`，未取 xref，未 decompile 任何函数。

## 身份来源

`GetDynamicTools` 的 `namespace=user-ida-pro-mcp` 状态是 `ready`。随后多次 `CallDynamicTool` → `server_health` 都失败，原文是：`MCP server does not exist: user-ida-pro-mcp. No MCP servers available.`

身份改从 IDA 插件自己的 MCP 读取：`POST http://127.0.0.1:<port>/mcp`，方法 `tools/call`，工具名 `server_health`，参数 `{}`。13337 与 13338 都查了。下面只记工具实际返回的字段。该响应没有架构、输入文件 hash、文件大小。

### 127.0.0.1:13337

| 字段 | 值 |
|---|---|
| status | ok |
| uptime_sec | 118099.361 |
| idb_path | `E:\PythonCodeObject1\APPCodeObjectdemo1\projects\meituan\so_analysis\lib\arm64-v8a\libmtguard.so.i64` |
| module | `libmtguard.so` |
| input_path | `E:\PythonCodeObject1\APPCodeObjectdemo1\projects\meituan\so_analysis\lib\arm64-v8a\libmtguard.so` |
| imagebase | `0x0` |
| auto_analysis_ready | true |
| hexrays_ready | true |
| strings_cache_ready | true |
| strings_cache_size | 5711 |

### 127.0.0.1:13338

| 字段 | 值 |
|---|---|
| status | ok |
| uptime_sec | 118118.839 |
| idb_path | `E:\PythonCodeObject1\APPCodeObjectdemo1\projects\meituan\so_analysis\lib\arm64-v8a\libmtguard.so.i64` |
| module | `libmtguard.so` |
| input_path | `E:\PythonCodeObject1\APPCodeObjectdemo1\projects\meituan\so_analysis\lib\arm64-v8a\libmtguard.so` |
| imagebase | `0x0` |
| auto_analysis_ready | true |
| hexrays_ready | true |
| strings_cache_ready | true |
| strings_cache_size | 5711 |

两次的 `idb_path`、`module`、`input_path`、`imagebase` 相同。`uptime_sec` 相差约 19 秒，与两次调用的间隔一致。无论 Cursor 会话落在哪一个端口，当前库都是这份 `libmtguard.so`。

## 注册文件

`%APPDATA%\Hex-Rays\IDA Pro\mcp\instances\instance_13337.json` 仍写着 `live_AAWEBootChecker.bin` 和 `projects\tiktok\artifacts\live_AAWEBootChecker.bin.i64`。这不是本次 `server_health` 的返回，不把它当作当前 IDB。`instance_13338.json` 的模块名和 IDB 路径与 13338 的 `server_health` 一致，也是 `libmtguard.so`。没有删除这些注册文件，没有结束 IDA。

## 磁盘上的 TikTok IDB

2026-10-16 只在磁盘上查 TikTok 自己的静态库。没有连接 iOS，没有调用 IDA MCP，没有 `select_instance`，没有让 IDA 打开新文件。美团 IDB 保持不动：两个端口上的 `libmtguard.so.i64` 未读取、未切换。本轮没有 xref。整条 X-Argus 仍未纯算。

### 打包库 .i64 / .idb

没有。MusicallyCore 没有 `.i64` 或 `.idb`。TikTok 主二进制也没有 `.i64` 或 `.idb`。

全库按扩展名枚举了 `.i64` 和 `.idb`（跳过 `.venv` / `venv` / `node_modules`），用 `Get-Item` 的 `Length` 记大小，没有读取内容。`projects\tiktok` 下一条都没有。文件名也没有 MusicallyCore、TikTok 主程序、metasec、argus。

注册文件里写过的 `E:\PythonCodeObject1\ios_reverser_opus\projects\tiktok\artifacts\live_AAWEBootChecker.bin.i64` 不在磁盘上。旁边的 `live_AAWEBootChecker.bin` 是 8793312 字节，不是 IDB。

同名 Mach-O 在，本轮没有读它的字节：

| 路径 | 字节 |
|---|---:|
| `E:\PythonCodeObject1\ios_reverser_opus\projects\tiktok\binary_analysis\MusicallyCore` | 545603280 |
| `E:\PythonCodeObject1\ios_reverser_opus\projects\tiktok\artifacts\vm_re\MusicallyCore` | 545603280 |

`binary_analysis\swiftMetalIO_TikTok_stub` 是 53376 字节的壳，没有配套 `.i64`/`.idb`。

未打包的 IDA 组件在 `binary_analysis`，同样只记了大小：

| 路径 | 字节 |
|---|---:|
| `E:\PythonCodeObject1\ios_reverser_opus\projects\tiktok\binary_analysis\MusicallyCore.id0` | 5604499456 |
| `E:\PythonCodeObject1\ios_reverser_opus\projects\tiktok\binary_analysis\MusicallyCore.id1` | 0 |
| `E:\PythonCodeObject1\ios_reverser_opus\projects\tiktok\binary_analysis\MusicallyCore.nam` | 6725632 |
| `E:\PythonCodeObject1\ios_reverser_opus\projects\tiktok\binary_analysis\MusicallyCore.til` | 6255356 |
| `E:\PythonCodeObject1\ios_reverser_opus\projects\tiktok\binary_analysis\_dbbak_20261013\MusicallyCore.id1` | 2116763648 |
| `E:\PythonCodeObject1\ios_reverser_opus\projects\tiktok\binary_analysis\_dbbak_20261013\MusicallyCore.id2` | 5860074 |

当前目录的 `MusicallyCore.id1` 长度是 0。非空的 `id1`/`id2` 只在 `_dbbak_20261013`。这不是一份可以拿去打开的打包 `.i64`。本轮没有打开这些文件。

`projects\tiktok` 里还有别的未打包库，都不是 MusicallyCore，也不是 TikTok 主二进制：`artifacts\live_AAWEBootChecker.bin.id0`（104783872）及同组 `id1`/`id2`/`nam`/`til`；`artifacts\farm_aawe\AAWEBootChecker.bin` 的同组文件；`artifacts\farm_main.bin.id0`（253952）及同组 `id1`/`nam`/`til`。它们都没有对应的 `.i64`。

仓库里名字沾 Aweme 的打包库是抖查查 AwemeLS（`com.ss.iphone.ugc.lifeservices`），不是 TikTok：

| 路径 | 字节 |
|---|---:|
| `E:\PythonCodeObject1\ios_reverser_opus\projects\awemels\dump\sign_slice_macho.i64` | 164644148 |
| `E:\PythonCodeObject1\ios_reverser_opus\projects\awemels\dump\sign_slice_v2.i64` | 80389428 |
| `E:\PythonCodeObject1\ios_reverser_opus\projects\awemels\dump\sign_slice_v3.i64` | 211698996 |

下一轮不能在现在两个美团端口上做 sign_key xref。这两个端口开着的是 `libmtguard.so`。磁盘上没有另一份 TikTok `.i64`/`.idb` 可以换上去，而未打包的 MusicallyCore 组件一打开就会占用 IDA。本轮没有做这件事。

### 常量 b82dc679 的文本命中

Grep 范围是 `*.h` / `*.hpp` / `*.md` / `*.py` / `*.json`。`projects\tiktok\headers` 是空目录，没有 header 地址。下面没有一条是从 IDB 读出的 sign_key 静态地址。

脚本常量：

| 文件 | 行 | 用途 |
|---|---:|---|
| `projects\tiktok\scripts\tk_argus_pure_final.py` | 78 | `SIGN_KEY = bytes.fromhex(...)`，注释写 R65/T5 旁证 |
| `projects\tiktok\scripts\tk_r315_analyze.py` | 16 | `SIGN_KEY` 字符串 |
| `projects\tiktok\scripts\tk_r260_pieces.py` | 660 | `C['S']`，注释写会话 token 串 |
| `projects\tiktok\scripts\tk_r258c_gbattery.py` | 165、586 | 断言 `SIGN_KEY`；另一处把前 4 字节 `b82dc679` 当成小端字，和 `db771011` 放在一起 |
| `projects\tiktok\scripts\tk_r49_ladon_arx.py` | 8 | `V1`，只取前 16 字节 |
| `projects\tiktok\scripts\tk_r48_arx2.py` | 10 | `V1`，前 16 字节 |
| `projects\tiktok\scripts\tk_r48_md5.py` | 9 | `V1`，前 16 字节 |
| `projects\tiktok\scripts\tk_r48_ladon_arx.py` | 10 | `V1`，前 16 字节 |
| `projects\tiktok\scripts\tk_arx_validate.py` | 25–28 | `STATE40` / `KEY` 的默认十六进制 |
| `projects\tiktok\scripts\tk_arx_pure.py` | 20–23 | `STATE40` / `KEY` 的默认十六进制 |

文档引用（密钥字节或测试向量，不是 header 地址）：

| 文件 | 行 | 用途 |
|---|---:|---|
| `projects\tiktok\docs\ARGUS_SEEDS_VS_KS.md` | 31 | 从 `SIGN_KEY` 抄出的 32 字节，给 keystream 对照 |
| `projects\tiktok\docs\ARGUS_HEAD8_SM3.md` | 22 | 同上，给 head8 的 SM3 对照 |
| `projects\tiktok\docs\ARGUS_SEEDS_HASH.md` | 25 | 同上，给 seeds 的 MD5/SM3 对照 |
| `projects\tiktok\docs\SIGNATURE_LINEAGE.md` | 222 | 把 `sign_key` 写成版本常量，并指向 `tk_argus_pure_final.py` |
| `projects\tiktok\docs\VM_PROGRESS.md` | 254、268、277、283、595、769、1144 | 运行期捕获叙述里的 32 字节或它的前缀。同一行里原有的 watch/unicorn 地址是当时记录，不是本轮从 IDB 读到的 sign_key 地址 |
| `projects\tiktok\docs\vm\H29_ENTRY_SEED_20261014.md` | 484 | 运行期缓冲内容的十六进制 |
| `projects\tiktok\docs\vm\UNICORN_TVM.md` | 50 | 仿真单测表里的输入块前缀 |

捕获 JSON。命中在 `key`、`key64`、`d1`、`snap_out`、`state_out` 或写记录的十六进制里，是当时的密钥/状态字节：

- `projects\tiktok\artifacts\r301_argus_session_20261012_225026.json`（字段 `key`）
- `projects\tiktok\artifacts\r259_coreprobe.json`（字段 `d1`）
- `projects\tiktok\artifacts\r258c_gbattery.json`（字段 `snap_out`）
- `projects\tiktok\artifacts\r72_writes.json`
- `projects\tiktok\artifacts\r65_writes_061324.json`
- `projects\tiktok\artifacts\r26_writes.json`
- `projects\tiktok\artifacts\arx_device_parsed2_20261010_122133.json`（字段 `key`）
- `projects\tiktok\artifacts\arx_device_calls2_20261010_122133.json`（字段 `key`）
- `projects\tiktok\artifacts\arx_device_parsed_20261010_094134.json`（字段 `key64`）
- `projects\tiktok\artifacts\arx_device_calls_20261010_094134.json`（字段 `key`）
- `projects\tiktok\artifacts\arx_stream_calls2.json`（字段 `key`）
- `projects\tiktok\artifacts\arx_stream_calls.json`（字段 `key`）
- `projects\tiktok\artifacts\ladon_diff_20261010_121553.json`（字段 `key`）
- `projects\tiktok\artifacts\ladon_diff_20261010_121258.json`（字段 `key`）
- `projects\tiktok\artifacts\arx_truth.json`（字段 `state_out`）
- `projects\tiktok\artifacts\uc_writes_flip.json`
- `projects\tiktok\artifacts\uc_writes_hijack_online.json`
- `projects\tiktok\artifacts\uc_writes_hijack.json`
- `projects\tiktok\binary_analysis\ida_out\r98_field_inventory.json` 第 49 行：`cross_check` 写「四条均 != sign_key(b82dc679..)」, 没有地址

`*.log` 里还有命中（`artifacts\vm_re\logs\unicorn_tvm_*.log` 以及 `r44_stackwatch.log`、`r26_nsclass.log`、`r24_watch_run.log`、`r24_watch_run2.log`）。那是仿真或 watch 日志里的输入块，不是 header 地址。

### sign_key 静态地址

没有。

`projects\tiktok\headers` 是空的。`binary_analysis` 里已导出的文本符号没有带 sign_key 地址的条目：

- `_tmp_syms.json` 是空对象 `{}`
- `lazy_slot_names.json` 是导入槽名，Grep 无 `sign_key`
- `manual_shims.json` 无 `sign_key`
- `vm_handler_table.json` 是序号到数字，键名不是 `sign_key`
- `macho_segments.json` 是段表，无 `sign_key`
- `keyblob_260b.json` 无 `sign_key`，也不含 `b82dc679`

`binary_analysis\ida_out` 有 216 个文本。对 `sign_key` / `b82dc679` 做了文本搜索，只有三处提到名字，都没有静态地址：

- `r260_report.md` 第 177 行：压缩实验的输入集合里写了 `sign_key`
- `r264_report.md` 第 148 行：词典盐列表里写了 `sign_key`
- `r98_field_inventory.json` 第 49 行：对照句。它提到代码直接引用或键结构，没有给出地址

所以下一轮仍然没有一个可以拿去 xref 的 sign_key 文件偏移或虚拟地址。美团 IDB 保持不动。本轮没有 xref。整条 X-Argus 仍未纯算。
