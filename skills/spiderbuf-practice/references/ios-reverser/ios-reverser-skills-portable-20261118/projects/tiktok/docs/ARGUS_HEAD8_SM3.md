# X-Argus：head8 是否等于两条 SM3 的前 8 字节（2026-10-15）

只核对两条候选。每条取 SM3 的前 8 字节，与该 token 的 head8 比。发现只用 R301-00 与 R301-01。两式都对上这两条，才用 R301-15、R301-16、R301-17 做逐字节核对。两式在发现轮的第 0 字节就不同，则不核 holdout，也不改 `sign_argus`。不连设备。不改 README。不加第三式。

## 结论

两式在发现轮上都不成立。四次比较的第 0 字节都与 head8 不同，两式彼此的第 0 字节也不同。因此没有打开 R301-15、R301-16、R301-17，也没有改 `scripts/tk_argus_pure_final.py` 的 `sign_argus`。

head8 仍须从 token 取出。pieces、seeds、tail 仍须从 token 取出。整条 X-Argus 纯算未交付。

## 材料与实现

材料是 `artifacts/r301_argus_session_20261012_225026.json`，`recs` 共 18 条。发现轮是下标 0 与 1，名称按 `samples_r301` 写成 R301-00、R301-01。下标 9（R301-09）的 `randlog` 长度是 0，本轮跳过，没有对它调用 `parse_argus`。

token 取自该条 `sign.headers.X-Argus`。`parse_argus` 给出 head8、head2、wvar、rand3field。head8 是 8 字节。rand#2 是 `head2‖wvar` 的小端整数，`LE32(rand#2)` 就是这 4 字节。rand#3 是 rand3field 里已有的 4 字节，位置是 `[1:5]`，与 `parse_argus` 的 `rand3_le` 相同；没有另选切片。khronos 是该条 `X-Khronos` 的十进制整数。

这两条的 `randlog` 里，第 2 次与第 3 次 `fn=rand` 的 `r` 分别等于上述 rand#2、rand#3。公式输入仍是 token 上的这 4 字节，不是从 randlog 另取的值。

`sign_key` 是 `scripts/tk_argus_pure_final.py` 里的 `SIGN_KEY`，32 字节：

```text
b82dc67928c9669804a9bd55e5adaf6afc974e018ec91e7338cf5d80725c2433
```

SM3 用 `scripts/tk_sm3.py` 的 `sm3`。`SM3(b"abc")` 为 `66c7f0f462eeedd9d1f2d46bdc10e4e24167c4875cf2f7a2297da02b8f4ba8e0`。前 8 字节是这个函数返回值的 `[0:8]`。

两式的输入按下面的顺序拼接。`LE32` 是 4 字节小端。

1. `SM3(LE32(rand#2) ‖ LE32(rand#3) ‖ LE32(khronos))`，输入 12 字节
2. `SM3(sign_key ‖ LE32(rand#2) ‖ LE32(rand#3))`，输入 40 字节

| 签 | khronos | LE32(khronos) | head2 | wvar | LE32(rand#2) | rand#2 | rand3field | `[1:5]` | rand#3 |
|---|---:|---|---|---|---|---|---|---|---|
| R301-00 | 1791816651 | `cbf3cc6a` | `1963` | `af1e` | `1963af1e` | `0x1eaf6319` | `0d0c0e930c01d01718` | `0c0e930c` | `0xc930e0c` |
| R301-01 | 1791816652 | `ccf3cc6a` | `35cc` | `0770` | `35cc0770` | `0x7007cc35` | `0d09e5ef0f01d01718` | `09e5ef0f` | `0xfefe509` |

R301-00 的式 1 输入是 `1963af1e0c0e930ccbf3cc6a`。R301-01 的式 1 输入是 `35cc077009e5ef0fccf3cc6a`。式 2 是上面的 `sign_key` 再接该条的 `LE32(rand#2)‖LE32(rand#3)`。两条都解开了：R301-00 是 raw 210、pieces 171、S1 173；R301-01 是 raw 226、pieces 187、S1 189。

## 前 8 字节

| 签 | 式 1 | 式 2 | head8 |
|---|---|---|---|
| R301-00 | `74cd83fe1f37e814` | `41ca222588ca9752` | `0083cef325fb2152` |
| R301-01 | `da32fd55b62f0184` | `9caa6eba6b8a8030` | `648147cfbc721bdb` |

第 0 字节：

| 签 | 式 1 | 式 2 | head8 |
|---|---|---|---|
| R301-00 | `74` | `41` | `00` |
| R301-01 | `da` | `9c` | `64` |

四次与 head8 的第 0 字节比较都不同。同一条上式 1 与式 2 的第 0 字节也不同。8 字节整体同样不相等：R301-00 两式都不是 `0083cef325fb2152`，R301-01 两式都不是 `648147cfbc721bdb`。

## 本轮没有做的事

R301-15、R301-16、R301-17 没有调用 `parse_argus`，没有做逐字节核对。R301-09 没有调用 `parse_argus`。`sign_argus` 未改。自测未重跑。query、body、pieces、seeds、tail 没有进入这两式。没有第三式。

本轮没有从 query、body、khronos 与显式 rand#2、rand#3 造出一条 X-Argus。没有 3 条未参与拟合的真 token 逐字节对拍。整段 head8 没有被当作纯算输入送进签名函数。整条 token 仍未纯算。
