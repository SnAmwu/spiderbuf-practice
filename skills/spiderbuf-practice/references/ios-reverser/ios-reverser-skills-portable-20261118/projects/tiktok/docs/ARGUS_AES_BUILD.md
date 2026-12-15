# X-Argus AES 加密前缓冲区

调用点：`envelope`（`projects/tiktok/scripts/tk_argus_pure_final.py` 218–220）对参数 `payload` 调用 `aes_cbc_encrypt`。`sign_argus`（284）把 `assemble_payload` 的返回值作为这个 `payload`。

被加密缓冲区：`assemble_payload` 的局部变量 `pay`（211–215）。

拼接（212）：

`pay = rand3field(rand3, count) + s2_of(s1, head8) + tail18`

`s2_of`（113–116）的返回值即拼在中间的 `s2`。

入参：

- rand3
- count
- s1
- head8
- s2
- tail（参数名 tail18）

加密前缓冲区依赖这些入参
