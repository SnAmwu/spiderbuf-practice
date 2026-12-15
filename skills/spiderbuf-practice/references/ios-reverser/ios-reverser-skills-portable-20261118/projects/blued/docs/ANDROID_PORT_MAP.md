# 安卓 ciued 项目 → iOS Blued 协议对照（2026-11-06）

> 来源：`F:\ProBlemObjectSet\APPCodeObjectdemo1\projects\ciued_源码UI`
> 这是安卓端 Blued 注册的**完整生产级实现**，直接解决了我们 iOS 端的全部卡点。

## 一、已完成映射

### 1. `/passport/name` 的正确参数（我们 422 的根因）

```python
# blued_protocol.py step_check_nick():
body = {"token": access_token, "name": nick}
# 不是 profile 字段！只是检查昵称！
```

**我们之前把 profile 参数（height/weight/birthday 等）塞进了 `/passport/name`，但它只接收 `{token, name}`。**

### 2. `reg-pre` 的正确参数

```python
# blued_protocol.py reg_pre_body():
# 第一次（只有 name）：
{"uid": uid, "name": name, "birthday": "0", "token": token}

# 后续（有完整 profile 时）：
{"uid": uid, "name": name, "weight": weight, "birthday": birthday_sec,
 "height": height, "token": token, "role": role, "tags": tags, "avatar": avatar}
```

### 3. `binding` 的正确参数

```python
# blued_protocol.py step_binding():
{"token": tok, "password": "", "dev_id": dev_id, "name": nick,
 "height": height, "weight": weight, "role": role, "birthday": birthday,
 "city_settled": "", "lat": "0", "lon": "0", "no_height_weight": "0",
 "mac": mac, "imei": imei, "channel": CHANNEL, "bld_did_enc": bld_did_enc,
 "smid": "", "boxid": boxid, "oaid": "", "android_id": android_id}
```

### 4. `/users/{uid}` PUT 的正确参数

```python
# blued_protocol.py step_new_reg_profile():
url = f"{HOSTS['social']}/users/{uid}?http_method_override=PUT"
body = {"description": "", "height": height, "weight": weight, "name": nick,
        "role": role, "tags": tags, "birthday": birthday,
        "new_user_update_profile": "1"}
# 注意：URL 是 /users/{uid} 不是 /users/！
```

### 5. 完整注册流程顺序

```
1. mint_device_stack
   ├─ POST fp-it.fengkongcloud.com/deviceprofile/v4  → boxid（数美）
   └─ POST passport.irisgw.cn/passport/device         → device_id (bld_did_enc)
2. POST auth identify                                 → 发码
3. POST auth verify                                   → token/uid
4. POST /passport/name {token, name}                   → 检查昵称
5. POST /passport/noauth/reg-pre {uid,name,birthday:0,token}  → 初始
6. POST /passport/binding {token,name,height,weight,...}      → 绑定
7. POST /share（BCEncode 握手）→ 拿服务端公钥
8. POST /passport/noauth/reg-pre {uid,name,weight,...}       → 最终 profile
9. POST /users/{uid}/avatar?http_method_override=PUT&source=new_reg  → 头像
10. PUT /users/{uid}?http_method_override=PUT                  → 完成
```

### 6. BCEncode 握手（服务端公钥来源）

```python
# blued_protocol.py step_bcencode_handshake():
extra = {"x-bcencode-client-public-key": client_pem}
return ("POST", f"{HOSTS['share']}/share", None, extra)
# 服务端在响应头返回 x-bcencode-server-public-key
```

**服务端公钥不是从配置缓存的——是每次 POST /share 时通过请求头发客户端公钥，服务端在响应头回服务端公钥！**

### 7. 数美 V4 的完整协议（sm_v4.py）

```python
key16 = 16 random A-Z
data = AES-256-CBC(MD5(key16).hexdigest(), IV=0102030405060708, raw-deflate(inner))
ep = RSA-OAEP-SHA256(org_cert, key16)
tn = RSA-OAEP-SHA256(org_cert, MD5(inner).hexdigest())
# encode=2 compress=3, Content-Type=application/octet-stream
# 响应 code=1100 + detail.deviceId → "B" + deviceId = boxid
```

### 8. x-bcsign 签名算法（bcsign.py）

```python
canonical = METHOD\n + path\n + sorted_query\n + sha256(body)\n + UA\n + ver\n + 300\n + ts
signingKey = SHA256("7" + ver + uid_or_empty + ts + "bcencode-sign-v1")
signature = HMAC-SHA256(signingKey, canonical).hex()
header x-bcsign-signature = base64("v1:" + signature + ":300")
header x-bcsign-timestamp = ts
```

### 9. 白盒 AES 信封（envelope.py）

- 4 把 key：EK1(加密)/DK1(解密)/ENC/DEC — 均为 360 hex
- `df0b` magic 信封（iOS 端 `3w` 前缀 = base64 开头 `df0b`）
- T-tables 从 `libsec_cryptor.so` 0x93340..0xF5340 切片

### 10. 数美 box 本地生成（sm_boxid.py）

```python
# B+64 盒来自 v4 服务端签发（detail.deviceId），不是本地生成
# 本地 D+64 盒 = AES-CBC(SHA-384(android_id|oaid|brand|model|...), key, IV)
# iOS 端因为不走 v4 所以拿不到 B 盒——这正是设备风险的原因
```

## 二、iOS 端需要补的（全部有参考实现）

| 缺口 | 安卓参考文件 | 预计 |
|---|---|---|
| `/passport/name` 正确调用 | `blued_protocol.py:524` | 1h |
| `reg-pre` 正确参数 | `blued_protocol.py:533` | 1h |
| `binding` 正确参数 | `blued_protocol.py:583` | 1h |
| `/users/{uid}` PUT | `blued_protocol.py:798` | 1h |
| BCEncode 握手（/share） | `blued_protocol.py:727` | 2h |
| x-bcsign 签名 | `bcsign.py` 全文 | 2h |
| 数美 V4 获取 boxid | `sm_v4.py` 全文 | 4h |
| 设备画像（113 字段采集） | `sm_inner.py` | 4h |
| 白盒 AES（3w/df0b 信封） | `envelope.py` + tables | 已有 |
| DNA（/passport/device） | `cognition.py` | 2h |

## 三、行动建议

**不要重新造轮子。** 把安卓项目的协议层移植到 iOS 项目：

1. 直接复制 `bcsign.py`、`sm_v4.py`、`sm_inner.py`（几乎不需改，只是 API 调用）
2. iOS 的 `envelope.py`（白盒 AES）参考其 T-tables 格式
3. 按正确参数重写 `/passport/name`、`reg-pre`、`binding`、`/users/` PUT
4. 数美 V4 是 iOS→安卓最大的差异点（iOS SDK 走 CFF，安卓走 Java 层），可以直接用安卓的 V4 协议在 PC 上生成 boxid，然后注入 iOS 流程
