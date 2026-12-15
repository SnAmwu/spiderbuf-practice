# X-Argus：pieces_from_s1 输出下标 0 的源码表达式

## 进程枚举

复用已有 relay：`tidevice -u RETIRED_DEVICE_UDID relay 27045 27045`，本机 27045 正在监听。UDID 与这一台一致，未新起 relay。主机 Frida 为项目 `.venv` 17.15.3。连接只用 `connect.get_modded_device()`，随后只做 `enumerate_processes` / `enumerate_applications`。未 attach，未 spawn。

名称或 bundle 含 musically / TikTok / Aweme 的命中：

| PID | 进程名 | bundle |
|---|---|---|
| 87050 | TikTok | com.zhiliaoapp.musically |

没有新进程。76559 不在本次命中里。到此停止设备相关动作。

## 下标 0

只读 `projects/tiktok/scripts/tk_argus_pure_final.py` 的 `_x_of` 与 `pieces_from_s1`。未跑函数，未换输入，未调用 `_x_of`，未改 `.py`。

```124:126:projects/tiktok/scripts/tk_argus_pure_final.py
def _x_of(out: bytes, i: int) -> int:
    v = out[i - 1]
    return (((v << 1) | (v >> 7)) ^ out[i - 2] ^ (i & 0xff)) & 0xff
```

```139:140:projects/tiktok/scripts/tk_argus_pure_final.py
def pieces_from_s1(s1: bytes) -> bytes:
    return bytes((s1[i + 2] + _x_of(s1, i + 2) + 1) & 0xff for i in range(len(s1) - 2))
```

源码不是 `bytes(_x_of(s1, i+2) for i in ...)`。`pieces_from_s1` 的返回值是生成器 `(s1[i + 2] + _x_of(s1, i + 2) + 1) & 0xff`，`i` 取自 `range(len(s1) - 2)`。该 range 非空时第一项的 `i` 为 0，所以输出下标 0 的表达式是：

`(s1[2] + _x_of(s1, 2) + 1) & 0xff`

`ARGUS_X_OF_I2.md` 记录同一次 parse 上 `pieces[0]=0xab`、`_x_of(s1, 2)=0x27`。那次对照的是 `_x_of` 的返回值。按上面的函数体，下标 0 还要加上 `s1[2]` 与 `1`，再 `& 0xff`。本轮不再换 i、偏移、XOR 周期或模数。

这不是纯算交付。
