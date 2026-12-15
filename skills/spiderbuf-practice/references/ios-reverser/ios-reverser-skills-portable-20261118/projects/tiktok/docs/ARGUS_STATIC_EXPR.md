# ARGUS 静态文本中的整段计算过程

范围只包括 `projects/tiktok/binary_analysis` 与 `projects/tiktok/headers` 里的 `.c` `.h` `.md` `.txt` `.json` `.py` `.idc` `.lst`。未打开 ipa、Mach-O、idb、i64、dylib、so，未连设备，未打开 IDA，未试算。

`headers` 目录存在，这类文本文件数是 0。`binary_analysis` 有 220 个这类文本（含 `ida_out` 下已写出的报告与反编译文本；`_dbbak_20261013` 中这类文本数是 0）。

要找的是已经写出来的计算过程：输出是整段 2 字节 `seeds`、8 字节 `head8` 或 18 字节 `tail18`，输入只有 `query`、`body`、`khronos`、`rand2`、`rand3`、常量或低维整数。从 token/s2/pay 切片，以及只打印某条样本十六进制，不计入。

在这 220 个文本里，`head8`、`tail18`、`seeds`、`rand2`、`rand3` 的出现次数都是 0。没有一条满足上述输入输出。

没有。

这不是纯算交付。
