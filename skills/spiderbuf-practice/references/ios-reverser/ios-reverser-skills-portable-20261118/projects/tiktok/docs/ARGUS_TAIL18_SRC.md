# X-Argus：tail18 来源

只读 `projects/tiktok/scripts/tk_argus_pure_final.py` 的 `sign_argus` 与 `assemble_payload`。不连设备。没有改 `.py`。没有运行。

tail18 仍是入参。

`assemble_payload`（211）的参数是 `rand3`、`s1`、`head8`、`tail18`、`count`。212 行把入参 `tail18` 原样接在 `rand3field(rand3, count) + s2_of(s1, head8)` 之后。函数内没有给 `tail18` 赋值。

`sign_argus`（240–242）的关键字参数包含 `tail18=None`。261–263 行：`tail18` 为 `None` 时记入缺材料并抛 `ArgusMaterialMissing`。268 行 `split_tail(tail18)` 只拆出入参做 `wvar` 与族标记自查（267–283）。284 行把同一个入参传给 `assemble_payload(rand3, s1, head8, tail18, count=count)`。

252–260 行只从 `s1`，或从 `pieces`+`seeds`，或从 `frame`+`state`+`seeds` 建 `s1`。这些缓冲区不进入 `tail18`。248 行写明 `url` / `params` / `khronos` / `r4` 当前不参与装配。`rand2` 只经 267 行 `wvar_of_rand2` 与入参内的 `wvar` 对照，不拼 `tail18`。`count` 只进 `rand3field`。

这不是纯算交付。
