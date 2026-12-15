# X-Argus：seeds / head8 是否在设备帧字段里（2026-10-15）

只核对一件事：同轮 token 的 seeds（S1 前 2 字节）和 head8（8 字节），是否整段连续出现在该轮设备帧的 f3、f15、f24、f25、f26 及其子字段载荷里。h41 轮 0、h48 轮 1、h51 轮 3、h53 轮 1、h56 轮 2 用 `ARGUS_DEVICE_FRAME_FIELDS.md` 已发表的代表切片。不连设备。不改 README。不套 pieces 端点公式。五轮没有同一字段、同一偏移的整段命中，所以不取另外 3 条长 token，也不改 `scripts/tk_argus_pure_final.py` 的 `sign_argus`。

## 结论

seeds 与 head8 都不在这五轮的上述载荷里。第一处是 h41 轮 0：seeds `077d` 与 head8 `00c2223c0e0717cd` 在 f3、f15、f24、f25、f26 及其子字段载荷中都没有整段连续出现。后面四轮同样没有整段连续出现，因此不存在五轮共用的字段和偏移。

没有把任何字段偏移写成 seeds 或 head8。帧仍是采集页上的消息，不是从 query 生成的。整条 token 仍未纯算。pieces、seeds、head8、tail 仍须从 token 取出。

## 搜索范围

token 来自各 harvest 的 `report.json`。选出条件是已发表的 khronos，加上 `head2`。每条只有一个命中。`parse_argus` 给出的 S1，其 SHA-256 前 16 位与 `ARGUS_LONG_REPACK.md` 的表一致。seeds 取 S1 前 2 字节。五条都是 pieces 459、S1 461、raw 498。

帧从发表的文件和页内偏移读出。切片 SHA-256 与 `ARGUS_DEVICE_FRAME_FIELDS.md` 一致。`parse_message` 从该起点吃完发表的长度，`encode_message` 与原文一致。载荷是键之后、下一字段之前的字节，与 `parse_message` 的 `payload` 一致；wire type 2 的载荷含长度前缀。内层只在值本身能被 `parse_message` 吃完、并且重编码等于原值时才拆。本轮拆开的是 f15 与 f26。f24 的值不能这样重编码，整段载荷参与搜索。

只认 needles 的全部字节连续出现。2 字节里只对上 1 字节，或 8 字节里只对上一段，都不算命中。

| 轮 | seeds | head8 | 整段连续命中 |
|---|---|---|---|
| h41 轮 0 | `077d` | `00c2223c0e0717cd` | 无 |
| h48 轮 1 | `3a0d` | `9be9dce54d10d81c` | 无 |
| h51 轮 3 | `8783` | `14d2210c4d42ada2` | 无 |
| h53 轮 1 | `d925` | `7e9383817e4b0c63` | 无 |
| h56 轮 2 | `1d9b` | `a8744edfa4c87bf3` | 无 |

身份：h41 khronos `1791960997`、head2 `7c12`、S1 `8a55949bcc66dad4`；h48 khronos `1791963751`、head2 `7318`、S1 `ce35a17b137a4236`；h51 khronos `1791966573`、head2 `40d4`、S1 `5a3112265b5364b7`；h53 khronos `1791967437`、head2 `f323`、S1 `fc53e407319b450d`；h56 khronos `1791969158`、head2 `d8dc`、S1 `e674a5d1ae98293d`。

## 本轮没有做的事

没有取 3 条未使用的长 token 做偏移核对。`sign_argus` 未改。T0–T9 未重跑。
