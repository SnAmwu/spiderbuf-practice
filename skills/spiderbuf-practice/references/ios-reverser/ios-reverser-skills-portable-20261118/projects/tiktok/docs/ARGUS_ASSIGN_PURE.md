# X-Argus：赋值右值是否只含允许输入

只查 `projects/tiktok/scripts` 与 `projects/tiktok/hooks` 里对变量 `head8`、`seeds`、`tail18`、`s1` 的赋值（`=`，以及下标或 `push` 这类参数外写入）。不查函数签名。不连设备，不改 `.py`。

允许出现在右值里的名字只有 query、body、khronos、rand2、rand3，外加常量或低维整数。形参原样传递、token/s2/pay 切片、调用方传入的整段 bytes、`rand3field`、`head2_of_rand2`、`wvar_of_rand2`、`fill_keystream`、AES 封装，以及右值仍含 s1、pieces、head8、tail、tail18、frame、state、stream、s2、seeds 整段的，都不算。

## 1. 右值只含允许输入的赋值

scripts 里没有。

hooks 里有 6 条。右值都是空容器常量：

| 文件 | 行 | 右值 |
|---|---|---|
| `projects/tiktok/hooks/tk_r206_finltc.js` | 90 | `{}` |
| `projects/tiktok/hooks/tk_r197_finarena.js` | 90 | `{}` |
| `projects/tiktok/hooks/tk_r194_stroparena.js` | 90 | `{}` |
| `projects/tiktok/hooks/tk_r190_arena.js` | 81 | `{}` |
| `projects/tiktok/hooks/tk_replay_capture.js` | 215 | `[]` |
| `projects/tiktok/hooks/tk_full_capture.js` | 110 | `[]` |

这 6 条是指针集合的初值（arena 扫描或栈窗 BFS），随后写入的是寄存器指针。条数不是 1，因此没有取 `replay_snap_20261009_231541.json`，没有比第 0 字节，没有试算。

## 2. 同名赋值但右值不合格

scripts 里见到的 `=` 都带有允许集以外的名字，或落在上面的排除项里：从 `pay` / `s2` / `fwd` 切开，`s1_from_pieces(pieces, seeds)`，`bytes.fromhex` 读已有 hex，`load_replay` / `parsed["s1"]`，`np.arange`，`rnd.randrange`，以及 VM 轨迹里的 `ops`。关键字默认值 `seeds=None`、`head8=None`、`tail18=None`、`s1=None` 是形参，不算赋值。

hooks 里其余写入也不合格：`seeds=seeds.concat(...)` 与 `seeds = seeds.concat(...)` 的右值含 seeds；`var seeds=regSeeds(ctx)` 含 `regSeeds` 与 `ctx`；`seeds.push(...)` 与 `seeds[p.toString()] = p` 写入指针；`r.s1 = tryRead(this._x0.add(8), 0x20)` 读的是内存。

未改代码。

这不是纯算交付。
