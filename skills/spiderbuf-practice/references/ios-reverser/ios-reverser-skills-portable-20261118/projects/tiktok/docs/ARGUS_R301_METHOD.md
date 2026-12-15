# X-Argus：R301 的 18 条 rec 有没有写明 HTTP 方法（2026-10-16）

本轮只读 `artifacts/r301_argus_session_20261012_225026.json`。看每条 `rec` 是否有明确的 HTTP 方法字段。键名以这份文件里真实出现的为准。只有某个字段的值明确是 `GET` 或 `get` 才算写明 GET。没有这个字段，不从 `url`、路径或 `params` 推断成 GET。不连设备。不调用 IDA。不改已有脚本。不改 Skills、memory、`CLAUDE.md`、`AGENTS.md`。不调用 `sign_argus`。不把 `params` 为 `null` 当成空 body。不生成 token。

证据类型：这份 JSON 的全部键名，以及全部字符串值里有没有单独等于 `GET` 或 `get`。强度：下面的条数来自这次直接读取，18 条都看过。

## 文件里的键

顶层只有 `recs`，18 条。每条的键都是 `arxcalls`、`params`、`randlog`、`sess`、`sign`、`status`、`tag`、`ts`、`url`。

整份文件出现过的键是：`recs`、`arxcalls`、`params`、`randlog`、`sess`、`sign`、`status`、`tag`、`ts`、`url`、`headers`、`ms`、`ok`、`X-Argus`、`X-Gorgon`、`X-Khronos`、`X-Ladon`、`e`、`inCore`、`rand_n`、`x`、`fn`、`r`、`tv`、`k`、`key`、`n`、`state`、`tid`、`x0`、`x1`、`out`、`x19`、`offset`、`source_type`。

没有 `method`、`verb`、`http_method`，也没有别的方法键。全文没有子串 `method`、`verb`、`http_method`、`GET`、`POST`。

`url` 18 条都是 `https://api22-normal-c-alisg.tiktokv.com/aweme/v1/feed/`，query 键只有 `aid` 和 `count`。这是 URL，不是方法字段。

`randlog` 里 `fn` 的值是 `rand`（85 次）、`mach_absolute_time`（34 次）、`gettimeofday`（34 次）。`gettimeofday` 里含有字母 `get`，字段值不是 `GET`，也不是 `get`。

`params` 在下标 0–6 与 8–16 是 `null`，在下标 7 与 17 是 `{"offset": "0", "source_type": "1"}`。这两种都不是方法字段。`null` 没有当成空 body。

## 三类条数

| 类别 | 条数 | 下标 |
|---|---:|---|
| 写明 GET | 0 | 无 |
| 写明其它方法 | 0 | 无 |
| 没有方法字段 | 18 | 0–17 |

写明 GET 的是 0 条，少于 3。因此没有列出下标、khronos、rand#2。

## 未改动

已有脚本没有改。`sign_argus` 没有调用。没有生成 token。Skills、memory、`CLAUDE.md`、`AGENTS.md` 没有改。本轮只新增这份文档。
