# 三条帧上整段相同的 wire type 2 载荷

`tk_argus_frame_known.py` 的 `FRAMES` 点名三条 197 字节帧。用现有 `parse_message` 解析写出页 `0x220000000` 上地址 `0x2200008c0` 的帧。解释器是项目 `.venv` 的 `python.exe`。只看 wire type 2，字段号不是 13 也不是 14，且三条都有。比较的是 `parse_message` 返回的整段 `payload`，没有改切片。

| 字段号 | 载荷长度 |
|---:|---:|
| 4 | 5 |
| 5 | 20 |
| 6 | 10 |
| 8 | 17 |
| 10 | 9 |
| 20 | 5 |
| 23 | 29 |

载荷长度是 `len(payload)`。这段字节含长度前缀，不含字段键。

这不是由 query、body、khronos、rand 算出的，也不是 X-Argus 纯算交付。没有改代码。
