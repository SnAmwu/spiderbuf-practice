# 安卓 ciued 项目完整审计 → iOS 移植差异清单

## 已确认的 6 个问题（必须在发码前修复）

### ❌ 问题 1：Gson HTML-safe 序列化
**安卓**: `gson_dumps()` 会转义 `&` `<` `>` `'` `=` 为 `\u00XX`
**我们**: `json.dumps()` 不做转义
**影响**: 信封 base64 里的 `=` 和 `+/` 会导致服务端解析不一致
**修复**: 添加 `.replace("&","\\u0026").replace("<","\\u003c").replace(">","\\u003e").replace("'","\\u0027").replace("=","\\u003d")`

### ❌ 问题 2：auth verify 字段顺序
**安卓 build_map() 顺序**:
```
smid → boxid → bld_did_enc → identity → type → stage → captcha → [rid] → authcode → bcencode_client_pk → channel → multiple_account
```
**我们当前顺序**: `channel` 在 `authcode` 之前（错）
**修复**: 严格按安卓顺序排列

### ❌ 问题 3：bcencode_client_pk 格式
**安卓**: `new_client_keypair()` 返回 **PEM 文本**（不是 base64!）
```python
pub = key.public_key().public_bytes(PEM, SPKI).decode("ascii")  # ← 直接 PEM 字符串
```
**我们**: 返回 `base64(PEM)` — 多了一层 base64
**修复**: 直接用 PEM 文本，不要 base64 包装

### ❌ 问题 4：/users/ PUT 的 Authorization
**安卓**: `basic_auth(uid, session_auth_token(access_token))` 
其中 `session_auth_token = aes_crypto_e(access_token)` = AES-CBC 加密后再 df0b 信封封装
**我们**: 直接用 raw token
**修复**: 实现 `aes_crypto_e()` 用 `AESCRYPTO_KEY = base64.b64decode("VlEc5qsEDXWChrWJ0AzMXQ==")` 加密 token

### ❌ 问题 5：`dev_id` 字段
**安卓**: `p.dev_id` 有值（设备 UUID 的 MD5 派生）
**我们**: 发空字符串
**修复**: 用设备栈中的 dev_id

### ❌ 问题 6：envelope wrap 格式
**安卓**: `wrap_cryptor_frame(ct, iv)` = hex(df0b + ct_hex[:13] + iv_hex + ct_hex[13:])
**我们 wb_envelope.py**: `wrap(ct, iv, magic)` = hex(df0b + ct_hex[:4+13] + iv_hex + ct_hex[4+13:])
**差异**: 安卓是 `hx[:13]` (hex chars)，wb_envelope 是 `hx[:4+POS]` 其中 POS=13，所以是 `hx[:17]`
**实际检查**: 安卓 `IV_NIBBLE = int("d", 16) = 13`，切的是 hex 字符位置 13。wb_envelope `POS = int("d", 16) = 13`，也是 hex 位置。但 wb_envelope 的 `wrap` 用 `hx[:4+pos]` = `hx[:17]`，而安卓用 `hx[:13]`。
**这是错误的！** 安卓的 `hx` 不包含 magic 前缀（`hx = ct.hex()`），但 wb_envelope 的 `hx` 包含 magic（`hx = magic + ct.hex()`）。所以 `hx[:4+13]` 实际上等于 `(magic + ct_hex)[:17]` = `df0b + ct_hex[:13]`。✓ 一致！

但让我再验证... 安卓: `hx, ivh = ct.hex(), iv.hex()` — `hx` 纯 ct 的 hex，不含 magic。然后 `body = APP_KEY_HEX + hx[:IV_NIBBLE] + ivh + hx[IV_NIBBLE:]`。
wb_envelope: `hx = magic + ct.hex()` — 含 magic。然后 `body = hx[:4+pos] + iv.hex() + hx[4+pos:]`。

安卓: `df0b` + `ct_hex[:13]` + `iv_hex` + `ct_hex[13:]`
wb_env: `df0b` + `ct_hex[:13]` + `iv_hex` + `ct_hex[13:]`

✓ 一致（`hx[:4+13]` = `df0b` 的 4 chars + ct 的 13 chars）

## AESCRYPTO_KEY 详细信息
```python
AESCRYPTO_KEY = base64.b64decode("VlEc5qsEDXWChrWJ0AzMXQ==")  # 16 bytes AES-128
```

## aescrypto_encrypt (用于 session_auth_token)
```python
def aescrypto_encrypt(plaintext, iv=None):
    iv = iv or os.urandom(16)
    padded = PKCS7(128).pad(plaintext)
    ct = AES.new(AESCRYPTO_KEY, AES.MODE_CBC, iv).encrypt(padded)
    return wrap_cryptor_frame(ct, iv)  # df0b nibble-13 wrap
```

## 修复后的完整字段顺序

### auth verify:
```python
{
    "smid": "",
    "boxid": boxid,
    "bld_did_enc": dna,
    "identity": identity,
    "type": "mobile",
    "stage": "verify",
    "captcha": "",
    "authcode": code,
    "bcencode_client_pk": pem_text,  # ← PEM 文本，不是 base64
    "channel": "a0001i",
    "multiple_account": "0",
}
```

### binding (Android binding_map 顺序):
```python
{
    "token": reg_token,
    "password": "",
    "name": nick,
    "height": height,
    "weight": weight,
    "role": role,
    "birthday": birthday,
    "city_settled": "",
    "lat": "0",
    "lon": "0",
    "no_height_weight": "0",
    "mac": mac,
    "imei": "",
    "channel": "a0001i",
    "bld_did_enc": dna,
    "smid": "",
    "boxid": boxid,
    "oaid": "",
}
```
