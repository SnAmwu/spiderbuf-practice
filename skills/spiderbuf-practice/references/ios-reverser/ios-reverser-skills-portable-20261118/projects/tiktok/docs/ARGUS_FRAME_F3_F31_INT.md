# X-Argus：帧 9a718dee 的 f3、f31 整数与 khronos、rand 的异或及相加（2026-10-16）

只回答一件事：khronos `1791584032` 这一条回放上，f3 载荷 `b4f7cbbe07` 与 f31 载荷 `e6ee91b207` 按 protobuf unsigned varint 解出的整数 V3、V31，是否等于 `khronos XOR rand#2`、`khronos XOR rand#3`、`khronos + rand#2` 或 `khronos + rand#3`。相加是普通整数相加，不截断。只比这四个整数。不连设备。不调用 IDA。不改已有脚本。不改 `sign_argus`。

`docs/ARGUS_FRAME_RAND_VARINT.md` 已关闭。那里的 `varint(rand#2)=dbefc18801`、`varint(rand#3)=9da7b38105` 与这两段载荷的第 0 字节已经对不上。本轮没有再把载荷字节和那两段 varint 比较。

证据类型：V3、V31 是项目 `.venv` 的 `python.exe` 调用 `projects/tiktok/scripts/tk_argus_frame_fields.py` 里已有 `_read_varint` 的返回值。四个右边的值是同一次进程里对给定整数做的异或与相加。强度：下面的十进制是这次调用的结果。f3、f31 载荷取自 `docs/ARGUS_FRAME_VARY_VARINT.md` 里 khronos `1791584032` 的对应行。rand#2、rand#3 取自同一条回放：`docs/ARGUS_COMPLETE_INPUTS.md` 与 `docs/ARGUS_REPLAY_TAIL_RAND3.md` 写出的 `0x111077db`、`0x502cd39d`。本轮导入后调用，没有改那个文件，也没有执行它的 `main`。

## 解码

编码规则与已有 `encode_varint` 相同：低 7 位一组，后面还有数据时该字节最高位置 1。`_read_varint` 从载荷第 0 字节读到结束。两段都是 5 字节，两次都读完 5 字节。

同一文件的 `encode_varint` 再编码这两个整数，回到原来的载荷。V3、V31 就是这两段载荷的标准 varint 整数。

| 段 | 载荷 | 读完字节 | 整数 | 再编码 |
|---|---|---:|---:|---|
| f3 | `b4f7cbbe07` | 5 | 2010315700 | `b4f7cbbe07` |
| f31 | `e6ee91b207` | 5 | 1984198502 | `e6ee91b207` |

V3 是 `2010315700`。V31 是 `1984198502`。

同一 `encode_varint` 对 `0x111077db` 仍返回 `dbefc18801`，对 `0x502cd39d` 仍返回 `9da7b38105`，对 `1791584032` 仍返回 `a0cea5d606`。后一段与 `docs/ARGUS_FRAME_VARY_VARINT.md` 已写的值相同。这三段没有拿去和 f3、f31 载荷比较。

## 四个右边的值

`rand#2` 是 `0x111077db`，十进制 `286291931`。`rand#3` 是 `0x502cd39d`，十进制 `1345115037`。khronos 是 `1791584032`。相加用 Python 整数，没有按 32 位或其他宽度截断。

| 次 | 运算 | 十进制 |
|---|---|---:|
| 1 | khronos XOR rand#2 | 2077823227 |
| 2 | khronos XOR rand#3 | 988132541 |
| 3 | khronos + rand#2 | 2077875963 |
| 4 | khronos + rand#3 | 3136699069 |

## 八次整数比较

每一边都是上面写出的十进制。相等才算命中。

| 次 | 左边 | 右边 | 左边十进制 | 右边十进制 | 相等 |
|---|---|---|---:|---:|---|
| 1 | V3 | khronos XOR rand#2 | 2010315700 | 2077823227 | 否 |
| 2 | V31 | khronos XOR rand#2 | 1984198502 | 2077823227 | 否 |
| 3 | V3 | khronos XOR rand#3 | 2010315700 | 988132541 | 否 |
| 4 | V31 | khronos XOR rand#3 | 1984198502 | 988132541 | 否 |
| 5 | V3 | khronos + rand#2 | 2010315700 | 2077875963 | 否 |
| 6 | V31 | khronos + rand#2 | 1984198502 | 2077875963 | 否 |
| 7 | V3 | khronos + rand#3 | 2010315700 | 3136699069 | 否 |
| 8 | V31 | khronos + rand#3 | 1984198502 | 3136699069 | 否 |

四个右边的值都不等于 V3，也不等于 V31。没有相等。

## 未做

四个右边的值都没有命中，所以停在这里。没有再确认某个右边整数的标准 varint 是否等于载荷。没有再乘、移位或取模。没有做第二帧。没有测 khronos `1791584222`。没有重做已关闭的载荷与 `varint(rand)` 的字节比较，也没有重做已关闭的 khronos varint 比较和 SM3 比较。

## 未改动

本轮没有成立的 f3 或 f31 载荷公式。这里比的只是这两个字段解出的整数与这四个运算结果，不是整条 token。`sign_argus` 没有改。已有脚本没有改。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
