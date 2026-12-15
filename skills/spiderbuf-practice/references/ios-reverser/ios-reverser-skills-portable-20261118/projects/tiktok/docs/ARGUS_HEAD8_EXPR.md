# head8 赋值表达式

文件：`projects/tiktok/scripts/tk_argus_pure_final.py`

赋值在第 230 行：`head8, s1 = fwd_of_s2(s2)`。`s2` 是同函数第 228 行已有的缓冲区。

`fwd_of_s2` 在第 119–121 行：先 `untransform(s2)`，再返回 `fwd[:8]`。

head8 来自切片

这不是纯算交付。
