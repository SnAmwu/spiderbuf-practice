# X-Argus：seeds 是否等于 fill_keystream 的五个 2 字节窗口（2026-10-16）

只比较 seeds 的第 0 字节是否等于下面某一处的第 0 字节。发现只用 R301-00 与 R301-01。同一窗口在两条签上第 0 字节都相同，该窗口才成立。五个窗口的第 0 字节都要在两条发现签上相同，才允许拿 R301-15、R301-16、R301-17 做 holdout。不连设备。不改 README。不比较 Gorgon、Ladon。不再加窗口。

## 结论

五个窗口在发现轮都不成立。R301-00 与 R301-01 在这五处的第 0 字节都和各自 seeds 的第 0 字节不同。第 1 字节也不同。因此没有窗口成立，没有把 R301-15、R301-16、R301-17 当作接受核对，也没有改 `scripts/tk_argus_pure_final.py` 的 `sign_argus`。

seeds 仍须从 token 取出。整条 token 仍未纯算。五个窗口里没有一个在发现轮全中，holdout 也没有做，所以不存在「发现轮全中并且 holdout 逐字节通过」。

## 材料

记录按 `recs` 下标编号，R301-00 是下标 0，R301-01 是下标 1。材料是 `artifacts/r301_argus_session_20261012_225026.json`，共 18 条。本轮只对这两条调用 `parse_argus` 和 `fill_keystream`。

`parse_argus` 给出 S1。seeds 是 S1 的前 2 字节。两条的 S1 SHA-256 前 16 位与 `ARGUS_SEEDS_SHORT.md` 已发表的值一致：R301-00 `693fdd5efb015dbf`，R301-01 `9a0dc0a0efe8781a`。seeds 与 `ARGUS_SEEDS_VS_CT.md` 已发表的值一致：R301-00 `34bd`，R301-01 `086f`。

两条的 `randlog` 里 `fn=rand` 都是 5 次。rand#2 是第 2 次的 `r`，rand#3 是第 3 次的 `r`。khronos 是该条 `X-Khronos` 的十进制整数。两条都齐：rand#2、khronos、rand#3 都在这条自己的记录里，没有用别的签的 rand 顶替。

token 上的对照也一致，只作核对，没有改取值。`head2‖wvar` 的小端整数等于该签 rand#2。`rand3field[1:5]` 的小端整数等于该签 rand#3。

| 签 | khronos | rand#2 | LE32(rand#2) | rand#3 | LE32(rand#3) | S1 | seeds |
|---|---:|---|---|---|---|---:|---|
| R301-00 | 1791816651 | `0x1eaf6319` | `1963af1e` | `0x0c930e0c` | `0c0e930c` | 173 | `34bd` |
| R301-01 | 1791816652 | `0x7007cc35` | `35cc0770` | `0x0fefe509` | `09e5ef0f` | 189 | `086f` |

## keystream

`sign_key` 从 `scripts/tk_argus_pure_final.py` 的 `SIGN_KEY` 抄出，32 字节：

```text
b82dc67928c9669804a9bd55e5adaf6afc974e018ec91e7338cf5d80725c2433
```

keystream 调用该文件已有的 `fill_keystream(rand#2)`，即 `SM3(sign_key ‖ LE32(rand#2) ‖ sign_key)`。没有改这个文件。

同一函数对两个已发表 rand#2 的 32 字节与登记值逐字节相同：`0x111077db` → `6948a4ec99ad3442bfb90d1671165fc626bbdbe837aa0294f110941d61915f29`；`0x0d4c84f4` → `e693bf2cfde18dd30dbfc926645f9bd8172b1d9413feb8077c1a434ddaa8dc84`。这两条只核对函数，不拿去对 R301 的 seeds，也不代替 R301-15/16/17。

R301-00 的 32 字节是 `828d7bf1f74f754d8e3994f7ab140b42adda277f83f97d8adfb699c2ab2b24cc`。

R301-01 的 32 字节是 `ecdbea96e658feb748063f67b0d898ed0e8b48756a1e51a5305ac0fa2a05f9f4`。

五个窗口都是事先固定的 2 字节。窗口 4、窗口 5 的异或对象是整数的低 16 位，按小端 2 字节，不是 `X-Khronos` 的 ASCII。

1. `ks[0:2]`
2. `ks[2:4]`
3. `ks[30:32]`
4. `ks[0:2] XOR` khronos 低 16 位的小端 u16
5. `ks[0:2] XOR` 该签 rand#3 低 16 位的小端 u16。两条都有自己的 rand#3，所以窗口 5 都算了。

异或用的小端 u16：R301-00 的 khronos 是 `cbf3`（低 16 位 `0xf3cb`），rand#3 是 `0c0e`（低 16 位 `0x0e0c`）。R301-01 的 khronos 是 `ccf3`（低 16 位 `0xf3cc`），rand#3 是 `09e5`（低 16 位 `0xe509`）。

## 五个窗口

| 签 | seeds | `ks[0:2]` | 第 0 字节相同 | `ks[2:4]` | 第 0 字节相同 | `ks[30:32]` | 第 0 字节相同 | `ks[0:2] XOR khronos u16` | 第 0 字节相同 | `ks[0:2] XOR rand#3 u16` | 第 0 字节相同 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R301-00 | `34bd` | `828d` | 否 | `7bf1` | 否 | `24cc` | 否 | `497e` | 否 | `8e83` | 否 |
| R301-01 | `086f` | `ecdb` | 否 | `ea96` | 否 | `f9f4` | 否 | `2028` | 否 | `e53e` | 否 |

第 0 字节：R301-00 的 seeds 是 `34`，五处是 `82`、`7b`、`24`、`49`、`8e`。R301-01 的 seeds 是 `08`，五处是 `ec`、`ea`、`f9`、`20`、`e5`。十条第 0 字节比较都不同。同一窗口上两条都相同的次数是 0。五个窗口都不成立。

第 1 字节：R301-00 的 seeds 是 `bd`，五处是 `8d`、`f1`、`cc`、`7e`、`83`。R301-01 的 seeds 是 `6f`，五处是 `db`、`96`、`f4`、`28`、`3e`。这十次也不同。判定只看第 0 字节；第 1 字节没有把任何一个窗口救回来。

## 本轮没有做的事

R301-15、R301-16、R301-17 没有进入接受核对。`sign_argus` 未改。没有新增窗口，没有改公式。未连设备。未改 README。未改代码。
