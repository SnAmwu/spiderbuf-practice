# pieces 滞后相等比例（2026-10-16）

## 结论

`harvest_20261014_031407_h5` 轮次 0 的 pieces 长度是 459。滞后 171、187、203 的相等比例都低于 50%。三个比例记在下面，不标重复结构。同一滞后没有用轮次 1、轮次 2 核对。

整条 token 仍未纯算。本轮只数了已捕获 token 里 pieces 的字节相等。没有从 query、body、khronos、显式 rand#2、rand#3 生成整条 X-Argus，也没有未见真 token 的逐字节对拍。

## 材料

目录是 `artifacts/harvest_20261014_031407_h5`。`tkdump.log` 按出现顺序的轮次 0 是 pid 27306 线程 round 0，`X-Khronos` 1791917123，X-Argus sha256 `b749ed3dc3e01796244a02e05cca7aa7a5332f2f278e8098e0233a5d15022a44`。`scripts/tk_argus_pure_final.py` 的 `parse_argus` 给出这条的 `len(pieces)` 与 `pieces_len` 都是 459。

可比位置是 `0 <= i < len(pieces) - lag`。相等个数是其中 `pieces[i] == pieces[i + lag]` 的个数。比例是相等个数除以可比位置总数。

## 轮次 0

| 滞后 | 相等个数 | 可比位置总数 | 比例 | 达到 50% |
|---:|---:|---:|---|---|
| 171 | 1 | 288 | 1/288 | 否 |
| 187 | 1 | 272 | 1/272 | 否 |
| 203 | 0 | 256 | 0/256 | 否 |

1/288、1/272、0/256 都低于 1/2。

## 未改

未改代码。未改 README。未改 `sign_argus`。未连设备。
