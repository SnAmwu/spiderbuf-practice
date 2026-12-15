# X-Argus：回放自己的 rand#3 与尾部两处比较（2026-10-16）

本轮只找 `docs/ARGUS_REPLAY_TAIL_KNOWN.md` 这条回放自己的 rand#3。rand#2 沿用该文的 `0x111077db`。没有重测 wvar。没有和 keystream 比。没有做别的切片。没有给 Y 或 L 写公式。没有调用 `sign_argus`。没有连设备。没有调用 IDA。没有改已有脚本。没有用 R301 的 rand#3。

证据类型：同一份已保存 `randlog` 的相邻条目，再与已知尾部字节做离线对照。强度：`r` 是 JSON 原文；比较只覆盖下面两处。这不是整条 token。

## randlog

`docs/ARGUS_FRAME_INPUTS.md` 把帧 `9a718dee` 的 rand#2 记在同一次重放的两份记录里：`artifacts/replay_snap_20261010_061324.json` 与 `artifacts/replay_used_20261010_061324.json`。`artifacts/r65_writes_061324.json` 没有 `randlog`。`artifacts/r65_replay.log` 只写 `randlog consumed=9/9`，没有返回值。

两份 JSON 的 `randlog` 都是 9 条，条目相同。`fn` 为 `rand` 的有 5 次。第 2 次在下标 5，原文 `r` 是 `0x111077db`。下标 6 仍是 `fn=rand`，中间没有别的条目。按本轮定义，这次就是 rand#3。

| 下标 | fn | JSON `r` |
|---:|---|---|
| 5 | `rand` | `0x111077db` |
| 6 | `rand` | `0x502cd39d` |

rand#3 是 `0x502cd39d`。原文已经是 8 位十六进制，没有补零。两份文件这一格相同。

## 小端

`0x502cd39d` 的 4 字节小端是 `9dd32c50`。前 2 字节是 `9dd3`。

## 比较 1：Y 的前 4 字节

Y 的前 4 字节是 `0105165b`。rand#3 的小端 4 字节是 `9dd32c50`。

第 0 字节：Y 是 `01`，小端是 `9d`。不同。这一处失败。

## 比较 2：X 里未确定的两字节

X 下标 2 和 6 是 `fe`、`fe`。拿来比的是 `fefe`。rand#3 小端的前 2 字节是 `9dd3`。

第 0 字节：X 这处是 `fe`，小端是 `9d`。不同。这一处失败。

## 结果

两处都失败。没有做别的切片。没有改代码。`sign_argus` 没有调用，也没有修改。这仍不是整条 token。
