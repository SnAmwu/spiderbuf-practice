# X-Argus tail 末字节 L 与 X-Khronos（2026-10-15）

## 结论

前 2 轮里，`L` 不等于同轮 `X-Khronos` 的最低字节，也不等于次低字节。两种字节都不成立。`khronos mod 16` 只在轮 1 等于 `L`，轮 0 不等于。因此没有用最后 3 轮核对这三式。

整条 token 仍未纯算。本轮没有从 query、body、khronos、显式 rand#2、rand#3 生成整条 X-Argus，也没有未见真 token 的逐字节对拍。

## 材料

目录是 `artifacts/harvest_20261014_031407_h5`。`tkdump.log` 按出现顺序有 5 条 X-Argus，记为轮次 0..4。`scripts/tk_argus_pure_final.py` 的 `parse_argus` 给出这 5 条的 `len(pieces)` 与 `pieces_len` 都是 459。`L` 是返回值里的 `tail_L`，与 `tail18` 末字节相同。khronos 是同一轮日志里的 `X-Khronos`。

前 2 轮是轮次 0、1（pid 27306 的线程 round 0、1）。后 3 轮是轮次 2、3、4，本轮只列出 khronos 和 `L`，没有拿来核对式子。

最低字节是 `khronos & 0xFF`。次低字节是 `(khronos >> 8) & 0xFF`。

## 前 2 轮

| 轮次 | khronos | 十六进制 | 最低字节 | 次低字节 | mod 16 | L | 等于最低字节 | 等于次低字节 | 等于 mod 16 |
|---:|---:|---|---:|---:|---:|---:|---|---|---|
| 0 | 1791917123 | `0x6ace7c43` | 67 (`0x43`) | 124 (`0x7c`) | 3 | 9 | 否 | 否 | 否 |
| 1 | 1791917125 | `0x6ace7c45` | 69 (`0x45`) | 124 (`0x7c`) | 5 | 5 | 否 | 否 | 是 |

## 5 轮的 khronos 与 L

| 轮次 | pid | 线程 round | khronos | L | X-Argus sha256 |
|---:|---:|---:|---:|---:|---|
| 0 | 27306 | 0 | 1791917123 | 9 | `b749ed3dc3e01796244a02e05cca7aa7a5332f2f278e8098e0233a5d15022a44` |
| 1 | 27306 | 1 | 1791917125 | 5 | `e273056b8936f3cddf25ca53d8a41224272b702c40dfba56ee005e1378e3a0f2` |
| 2 | 27889 | 0 | 1791918852 | 9 | `53b2ba6c48711f51509218d3d79d1ae068ad5dff431d5740229d88174cfb0c79` |
| 3 | 27889 | 1 | 1791918853 | 8 | `fe41caeeabb7212112a8746a704d4606153ce106ccd3f7ba453dbac83d843fbf` |
| 4 | 27889 | 2 | 1791918853 | 8 | `51c3e5a81291cd23dd47bcd1bf1b800176c3e0c36e1b1a4c680b7efb3b5b617b` |

轮次 3 和轮次 4 的 khronos 都是 1791918853，`L` 都是 8。两条 X-Argus 不同，sha256 不同。

## 未改

未改代码。未改 README。未改 `sign_argus`。未连设备。
