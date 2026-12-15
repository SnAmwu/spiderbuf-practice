# x-mini-mua 尾密文还原

> 状态：纯算闭合（2026-07-14）。抓包 `capture/muakdf_spawn.json` 铁证。

## 算法

```
session_priv = arc4random(32)                 # 进程 dispatch_once @ sub_102824728
mua.k        = X25519(priv, basepoint=9)      # 公钥 hex（头字段 k）★不是私钥
mua.s        = arc4random(16).hex()           # 会话盐
key || iv    = X25519(priv, PEER_PUB)         # 各 16B
plain        = zlib(env_json) + PKCS7
cipher       = AES-128-CBC(key, iv, plain)
mua          = b64url(json).b64url(cipher).
```

`PEER_PUB`（硬编码 `discover+0x155FB22E` / IDA `unk_1155FB22E`）:

```
c9b68adc9a607bd108c7b7bba0dd6b5a9eba716fb6027b52c861b838cae63637
```

管道地址：
- compress `0x27eaeb4` → pad `0x27eb47c` → encrypt `0x27eb558`
- X25519 `sub_10284908C` @ `0x284908c`
- 全局：priv `@0x14E9A490` · pub `@0x145525CE` · keyiv `@0x145525F7`

## 实现

- `scripts/mua_crypto.py` — X25519 + AES-CBC + zlib
- `scripts/xhs_sign.py` — `XHSSigner(session_priv=..., env_fp=...)` 纯算整段 mua

## 来源分型（①客户端 / ②指纹 / ③服务端）— 动态已证

抓包：`capture/peer_origin_spawn.json`（魔改 frida `:27045` spawn）。

| 材料 | 分型 | 证据 |
| --- | --- | --- |
| `PEER_PUB` | **① 二进制内嵌常量** | IDA `__const@0x1155FB22E`；进程启动 `dt=0` 已是该 32B；`MemoryAccessMonitor` **0 次 write**；首个相关网络 `dt=728` **晚于** init(`611`) 与首条 mua(`705`)；响应体无 `c9b68adc` |
| `session_priv` | **① 客户端 `arc4random`** | init 前全 0，init 内写入 |
| `mua.k` | **① 客户端派生** | `X25519(priv, 9)`，等于 init 后 pub |
| `mua.s` | **① 客户端随机** | init `arc4random(16)` |
| `AES key\|\|iv` | **① 客户端派生** | `X25519(priv, PEER_PUB)` |
| env_json | **② 设备指纹为主** | 机型/系统/安装信息等本地采集 |

结论：PEER **不是**服务器下发；是包内常量。服务器侧应持有与 `PEER_PUB` 对应的私钥做 ECDH 解密。

## 注意

- 头里的 `k` **无法**反推 AES key（公钥）；离线生成自己的 `priv` 即可（服务器用对应私钥做 ECDH）。
- `mua.o` 仍每请求随机，未进 AES 输入；语义未完全钉死。
- env_json 为设备指纹包（`x0` bundle / `x11` 机型 / `x7` 系统…），需按真机采集模板填充。
