# iOS `shield` 本地纯算（XYSS）

## 结论

业务 HTTP 头 `shield` 由 **`XYSSHandle`** 生成（不是「只采一次的 Turing 指纹」）。

| 边界 | 内容 |
|------|------|
| ② 一次采集 | `deviceId`（`setup:build:key:` 的 key）、`currentToken`（base64 ≈ Android `main_hmac`）、`build`/`app_id` |
| ① 每请求纯算 | `path + query + xy-common + xy-direction + xy-platform + xy-scene + body` → shield |

入口脚本：`scripts/shield_crypto.py`（`ShieldSigner`）。

## 管线

```
hmac_token + device_id
        → 白盒 AES-128-CBC 解出 96B 会话材料
        → 变种 HMAC-MD5（自定义 K 表）吃 sign_str
        → RC4 变种打包 + 头 `XY` + Base64
```

iOS 相对 Android 公开实现的差异（已对拍）：

1. 明文首字段 **f1=2**（Android=1）
2. `s_app_id = 0xECFAAF02`
3. 结果头 dword0 = `00 01 00 02`（Android=`00 00 00 01`）
4. **sign_str 不含 `?`**：`path + query + …`

形态：base64 以 `XYAA…` 开头；decode 后 100B（或 `XY`+inner≈99B 再包一层时注意解析）。  
同会话内 **前 84B 静态**，**后 16B 随请求变**。

## 验证

抓包：`capture/shield_io_c_spawn.json`（deviceId + token + 完整 xy 头）。

```text
.venv\Scripts\python.exe projects\xiaohongshu\scripts\shield_crypto.py
→ OK N pairs matched (skipped truncated bodies)
```

POST 若 body 在 hook 里被截断，尾 16B 会 mismatched——属样本问题，不是算法问题。

## 用法

```python
from shield_crypto import ShieldSigner, build_sign_str_from_url

signer = ShieldSigner(
    device_id="4C0A25A5-....",
    hmac_token="<currentToken base64>",
    build_id="9380855",
    app_id="ECFAAF02",
)
shield = signer.sign_request(
    path="/api/sns/v6/homefeed",
    query="client_volume=0.5&...",
    headers={
        "xy-common-params": "...",
        "xy-direction": "47",
        "xy-platform-info": "...",
        "xy-scene": "point=0&fs=1",
    },
    body="",
)
```

## 依赖与纪律

- 白盒表来自 `downloads/rednote_shield/shield_sdk.py`（Android v9.19 同源表，已与本机 iOS 9.38 抓包验证 AES/身份段一致）。
- 默认「第三方实现不可信」——以本仓库抓包对拍为准；表失效时回 `XYSSHandle` dump 再对齐。
