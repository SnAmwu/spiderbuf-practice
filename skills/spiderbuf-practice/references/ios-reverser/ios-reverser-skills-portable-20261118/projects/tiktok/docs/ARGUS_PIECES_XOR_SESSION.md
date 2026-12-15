# 同目录 pieces 逐字节异或（2026-10-15）

目录是 `artifacts/harvest_20261014_031407_h5`。`tkdump.log` 里按轮次出现 5 条 X-Argus，互不相同。`scripts/tk_argus_pure_final.py` 的 `parse_argus` 给出这 5 条的 `len(pieces)` 都是 459，返回值里的 `pieces_len` 也都是 459。没有换目录。

按日志轮次取前 3 条：pid 27306 轮 0（`X-Khronos` 1791917123，sha256 `b749ed3dc3e01796244a02e05cca7aa7a5332f2f278e8098e0233a5d15022a44`）、pid 27306 轮 1（`X-Khronos` 1791917125，sha256 `e273056b8936f3cddf25ca53d8a41224272b702c40dfba56ee005e1378e3a0f2`）、pid 27889 轮 0（`X-Khronos` 1791918852，sha256 `53b2ba6c48711f51509218d3d79d1ae068ad5dff431d5740229d88174cfb0c79`）。三条 pieces 长度都是 459。

第 0 条与第 1 条 pieces 逐字节异或：`0x00` 有 2 个，最长连续 `0x00` 是 1。连续长度没有达到 16，所以没有检查第 2 条，也不标常量。

整条 token 不是由 query 生成的。这次异或的输入是两条已捕获 token 的 pieces。`sign_argus` 仍要求 pieces 或等价会话材料，url、params、khronos 不参与装配。没有由 query、body、khronos、显式 rand#2、rand#3 逐字节生成的未见真 token。整条 X-Argus 纯算未交付。未改 README。未改 `sign_argus`。未连设备。
