# X-Argus：v79h223 轮 4 同轮有没有 query（2026-10-15）

只打开 `v79h223` 轮 4 的日志，找这一轮请求自己的 query。没有 query 就不算 SM3，也不把别的轮的 query 配过来。不连设备。不改 README。不改 `sign_argus`。

针仍是 `ARGUS_STREAMA_PREFIX.md` 里的 `streamA[8:12] = 22eeb866`。`X-Khronos = 1792027623`。本轮没有用这 4 字节去对 SM3 窗。

## 日志在哪

`artifacts/harvest_20261015_092655_v79h223/.tkd/tkdump.log` 共 46126 行。`pid=70162` 从 `=== tkdump v19 pid=70162` 起到文件末尾，465 行。轮 4 从 `thread: round 4 ret=0x2869b0120` 到下一条 `thread: round 5`，83 行。这 83 行写出的头是：

```text
X-Ladon   = 5XSWApe/ZklZ8yKIrb2Jf7nmNEiZ05eVBPcaj3ASh6Y/Egg6
X-Khronos = 1792027623
X-Argus   = report.json tokens[4] 的同一条
X-Gorgon  = 8404c0b80000e38e1b08d172765f69637a4fb80e93e6e1c99fe8
```

同文件 `report.json` 顶层键是 `files`、`launch`、`tag`、`tokens`、`tokens_all`、`ts`。6 条 token 的键都是 `X-Argus`、`X-Gorgon`、`X-Khronos`、`X-Ladon`、`parsed`。下标 4 的 `X-Khronos` 是 `1792027623`，与上面这行头是同一条。没有 `query` 键，也没有 `body`。

## 扫过的字

在 `pid=70162` 这 465 行里数过：`query`、`Query`、`QUERY`、`aid=`、`count=`、`http`、`https`、`aweme`、`device_id`、`version_code`、`?`、`&`、`body`、`params`、`url`，都是 0。整份 `tkdump.log` 里 `query`、`aid=`、`count=`、`http://`、`https://`、`aweme`、`device_id` 也是 0。轮 4 那 83 行里，请求相关的只有上面四行头。

## 停在这里

这一轮没有 query 字符串。没有计算 `SM3(query)`，也没有计算 `SM3(query 的 UTF-8 ‖ LE32(khronos))`。`22eeb866` 没有拿去对偏移 0、4、8、12。没有前 16 字节可写。没有到其他 harvest 里找第二条。没有把别的轮的 query 配到 `v79h223`。

4 字节没有对上，因为没有同轮 query，窗比较没有做。整条 X-Argus 仍未纯算。
