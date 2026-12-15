# x106 字段分析(小红书 iOS 设备指纹锚)

> 结论先行:**x106 = 苹果 `DCAppAttestService` 的 keyId**(App Attest 密钥标识符)。
> 格式 = `base64(SHA256(0x04\|\|X\|\|Y))` = 44 字符。keyId **不是** `urandom(32)`：金样本 `credId==x106==SHA256(uncompressed P-256)`。
> `base64(random(32))` 只是格式像，和 COSE 公钥对不上，vat 本地结构必拒(F2 就是这样)。

---

## 0. 一句话结论

| 项 | 内容 |
|----|------|
| **来源** | `[KeychainStore loadStringForKey:@"tiny_app_attest_key_id"]` = `DCAppAttestService generateKey` 的 keyId |
| **格式** | `base64(32 字节)` = 44 字符(标准 base64,含 1 个 `=` padding;非 base64url) |
| **本质** | App Attest P-256 公钥的 keyId,持久化在 keychain `tiny_app_attest_key_id` |
| **配套** | `attestKey:clientDataHash:completionHandler:` 上传 attestation 给服务器 |
| **派生关系** | **`x106 = SHA256(0x04 \|\| X \|\| Y)`**。不派生自 u/did/build,但必须和 COSE/叶子公钥同一把键 |
| **正确伪造** | 本地生成 P-256,`x106=b64(sha256(uncompressed))`,私钥随设备持久化 |
| **register/内容访问** | 服务器对 register 只看格式时 `random(32)` 也能过; vat 要对上公钥 |
| **敏感操作风险** | 乱数 x106 是 attestation 孤儿。软件 attObj 已能过 vat HTTP,清挑战仍 OPEN |

---

## 1. 关键字符串与地址(discover.decrypted, imagebase 0x100000000)

| 字符串 | 地址 | 用途 |
|--------|------|------|
| `x106` | `0x115cde277` | d env 字段名 |
| `tiny_app_attest_key_id` | `0x115cde21f` | keychain key(存 keyId) |
| `DCAppAttestService` | `0x115cde206` | 苹果 App Attest 类 |
| `generateKeyWithCompletionHandler:` | `0x116c87974` | 生成 keyId 的 selector |
| `attestKey:clientDataHash:completionHandler:` | `0x116b5fcfc` | attestation selector |
| `loadStringForKey:` | `0x116d84576`(sel) | KeychainStore 读 selector |

---

## 2. 静态代码路径(IDA 反编译铁证)

### 2.1 x106 读取 —— gch 发送函数 sub_1027F8184
`/api/v1/dvf/gch/ios` 请求构建。反汇编 @ `0x1027f8588-0x1027f85a8`:
```asm
BL  sub_102403CC8                      ; 上一段清理
ADRP X8, #off_1133924F8@PAGE
LDR  X0, [X8,#off_1133924F8@PAGEOFF]   ; _OBJC_CLASS_$_KeychainStore  (self)
ADRL X2, cfstr_TinyAppAttestK          ; "tiny_app_attest_key_id"      (key 参数)
BL   sub_107C24364                     ; → [KeychainStore loadStringForKey:@"tiny_app_attest_key_id"]
MOV  X29, X29
BL   j__objc_retainAutoreleasedReturnValue
MOV  X28, X0                           ; x106 = 返回的 NSString
```

`sub_107C24364` 是 ObjC 桥(thunk 链 sub_107C24364 → sub_10F8B5BBC → `sub_10FE4DB00`):
```c
id sub_10FE4DB00(void *a1) {
    return _objc_msgSend(a1, sel_loadStringForKey_);  // [KeychainStore loadStringForKey:]
}
```
反编译高层(sub_1027F8184 节选):
```c
v35 = sub_107C24364(&OBJC_CLASS___KeychainStore);  // [KeychainStore loadStringForKey:@"tiny_app_attest_key_id"]
if (!(sub_1027F5184(v35) & 1)) v35 = &stru_111ACFF48;  // fallback
v61 = sub_107C1CFC0(v36);                          // → UTF8 C string
sub_102826BF0(v64, &v61);                           // → std::string
v37 = sub_102402D90(v68, "x106");                   // dict["x106"]
sub_102408C24(v37, v64);                            // = keyId 字符串
```

### 2.2 keyId 生成 + attestation —— 编排 sub_1027F6FA0 + completion sub_1027F73F0
- `sub_107C2121C` → `sub_10FDBA6A0` = `[DCAppAttestService generateKeyWithCompletionHandler:]`
- `sub_107C1DE4C` → `sub_10FCFD1E0` = `[DCAppAttestService attestKey:clientDataHash:completionHandler:]`
- `sub_107C279C4` = keychain 写入(存 keyId)

generateKey completion(sub_1027F73F0 节选):
```c
// a2 = keyId (NSData), a3 = error
if (error || !valid(keyId)) {
    // 失败:存 error,signal semaphore
} else {
    objc_storeStrong(..., a2);            // 存 keyId 到结果
    sub_107C279C4(&KeychainStore);        // ★ keyId 写 keychain "tiny_app_attest_key_id"
    sub_107C1DE4C(v11);                   // ★ attestKey(keyId) → attestation
}
```

编排 sub_1027F6FA0 节选:
```c
v32 = sub_107C24364(&KeychainStore);      // 先读 keychain 看有没有 keyId
...
v6 = [DCAppAttestService sharedService];  // sub_107C2BFC4
if (已有 keyId) sub_107C1DE4C(v6);        // attestKey / generateSignature
else           sub_107C2121C(v6);         // generateKey(首次)
dispatch_semaphore_wait(v5, 30s);         // 等异步完成
return [keyId结果, 状态];                  // NSArray
```

### 2.3 设备验证三阶段(dvf) —— x106 都来自 keychain keyId
| 阶段 | 函数 | 端点 | d env 字段 |
|------|------|------|-----------|
| gch | sub_1027F8184 | `/api/v1/dvf/gch/ios` | x106 + x297 + x |
| vas | sub_1027FB2D0 | `/api/v1/dvf/vas/ios` | x106 + x109 + x110 + x111 + r |
| vat | sub_1027FB928 | `/api/v1/dvf/vat/ios` | x106 + x107 + x109 + r |

> 注:`ECFAAF02` / `2263C712`(sub_1027FB928 比较 qword_114E9A558)是 **challenge-type magic**,不是 keychain key。`ECFAAF02` 也出现在 register body 的 `a` 字段(project_id 标识)。

---

## 3. App Attest 完整流程(实证还原)

```
首次安装/密钥过期:
  [DCAppAttestService sharedService]
    └─ generateKeyWithCompletionHandler: → keyId(随机字节, EC P-256 密钥标识)
         │
         ├─ base64(keyId) 存 keychain "tiny_app_attest_key_id"
         └─ attestKey:keyId clientDataHash:hash → attestation(含苹果硬件 attestation 证书链)
              └─ attestation 在 dvf/gch|vas|vat 请求上传服务器
                  └─ 服务器验证 attestation 证书链 → keyId 关联为"可信 attested 设备密钥"

后续每次(冷启动/请求):
  gch/vas/vat/register 的 d.env.x106 = [KeychainStore loadStringForKey:@"tiny_app_attest_key_id"]
  (读持久化 keyId,不重新 generate)

敏感操作(如需要):
  [DCAppAttestService generateSignature:clientDataHash:] 用 keyId 对应私钥签名
  (私钥在苹果 Secure Enclave / keychain,永不出芯片 → 硬件绑定)
```

关键:`register/ios` 的 d 明文 `{"x106": base64(32字节)}` 里的 x106,就是上述持久化的 **attest keyId**(gch 和 register 用同一个 keyId)。

---

## 4. 动态实证(真机对拍,2026-08-08)

设备:iPhone 7 Plus / iOS 15.7.2 / rootless + 魔改 frida systemagentd:27045(反检测,线程名已藏)。
方法:spawn `com.xingin.discover`,native Interceptor hook(主二进制 + libboringssl,安全;读 NSString 用 CoreFoundation C API `CFStringGetCStringPtr`,裸注入可用)。

### Run 1:App Attest 流程触发时机
hook `attest_orch`(sub_1027F6FA0) / `genkey_cb`(sub_1027F73F0) / `genkey_br`(sub_107C2121C) / `attest_br`(sub_107C1DE4C) / `gch_send`/`vas_send`/`vat_send` + SSL_write 网络对照:
```
t=0.04  hookok SSL_write
t=0.04  ready base=0x104cc4000
t=1.71  call gch_send  n=1  bt=[280b520, 7b68f094, 7b690094]   ← 冷启动首波触发 dvf/gch
t=3.29  ssl n=1 ret=202 / n=2 ret=9 / n=3 ret=193 ...           ← 网络正常
（attest_orch / genkey_br / attest_br / genkey_cb：0 命中）
```
**含义**:真机已有持久化 attested keyId → 冷启动只发 gch 读 keyId,**不触发 generateKey/attestKey**(keyId 早已 attested)。

### Run 2:抓 x106 真实值
hook `sub_107C24364`(`[KeychainStore loadStringForKey:]`)onLeave,过滤 key=tiny_app_attest_key_id:
```
t=1.33  call gch_send
t=1.33  x106_read  val="DDHfspf/5GvXQi6vuFxzVVjv0ICZ2cJd4gmt1S8rQtc="  len=44   ← 与 gch_send 同时
t=1.82  ssl n=1 ret=193 ...                                                     ← 网络正常
```
**铁证**:
- 真机读出的 x106 = `DDHfspf/5GvXQi6vuFxzVVjv0ICZ2cJd4gmt1S8rQtc=`(len=44)
- = base64(`0c31dfb297ffe46bd7422eafb85c735558efd08099d9c25de209add52f2b42d7`) = **32 字节**
- 与任务给的真机样本**完全一致**(keyId 跨会话稳定,符合持久化特性)
- 与 gch_send 同时触发 → 证明 gch/dvf 的 x106 = keychain keyId

---

## 5. 格式

- **x106 = base64(keyId 32 字节)** = 44 字符
- 标准 base64(含 `+` `/` 和 1 个 `=` padding),**非** base64url(d 字段整体用 base64url,但 x106 内部值是标准 base64)
- keyId = 苹果 `generateKey` 输出的随机字节(高熵;已验过非 u/did 的 sha256/hmac)
- keyId 在 keychain 以 base64 字符串形式存(NSString,非 NSData 原始字节)

---

## 6. 正确伪造方法

### 6.1 关键事实(纠正"派生"误解)

逆向原则:先实证再结论。实证表明 **x106 是苹果 generateKey 的随机输出,不派生自任何设备材料**。所以:

- **不存在 `x106 = f(设备材料)` 的纯算公式**(真机也不这么算)
- 强行派生(如 `sha256(u+did)`)反而**偏离真机**(真机 keyId 就是随机字节)
- 当前 `base64(random(32))` 与真机**同源同格式**(都是随机 32 字节)

### 6.2 伪造公式

```python
x106 = base64.b64encode(os.urandom(32)).decode()   # 标准 base64, 44 字符
# 每台伪设备生成一次,持久化(load 复用同一 x106);不与设备材料派生
```

### 6.3 内部一致性
- **每台伪设备**:一个固定 x106(持久化),跨请求/跨会话不变(`XHSDevice.to_dict/load` 已保证)
- **多台伪设备**:各自独立随机 x106(不聚类;真机每台设备 keyId 也各不相同)
- **签名一致性**:x106 不参与内容签名(sig/nsig/s1/mua 算法不含 x106),x106 值不影响签名链
- x106 同时出现在 `d.env`(register body)和 `env_fp`(签名用的 env),两者用同一个 `self.x106`(`xhs_device.py` line 78/91 一致)

### 6.4 风险档位 —— attestation 孤儿

| 场景 | 服务器校验 | `random(32)` 表现 | 处置 |
|------|-----------|------------------|------|
| `register/ios` | x106 格式 + 流程 | `result:0` ✓(3/3 baseline) | **无需改** |
| `homefeed`/内容访问 | chained gid 签名 | `code:0` ✓(3/3, HTTP 406+code:0 正常) | **无需改** |
| `dvf/gch` 设备挑战 | x106 存在 + 格式 | 格式对,应通过 | 观察 |
| `dvf/vas|vat` 深度验证 | attestation + generateSignature | **孤儿 keyId 无 attestation → 可能失败** | 设备 oracle 兜底 |
| 敏感操作(发帖/支付/登录) | `generateSignature`(keyId 私钥签) | **硬件墙(§4B)**,伪 keyId 无私钥 | 设备 oracle |

**attestation 墙判定**(对照《签名/加密参数可离线性判定》§4):
- 真机 keyId 配套 attestKey 上传 attestation(苹果硬件 attestation 证书链,含设备唯一标识 + Google/Apple 签名的证书链)
- 伪设备 `random(32)` 是**孤儿 keyId**(服务器侧无 attestation 关联)
- register/内容访问:服务器**不 gate** attestation(实证 result:0/code:0)→ 孤儿 keyId 可用 ✓
- 深度 dvf / 敏感操作:若服务器要求 `generateSignature`(用 keyId 对应私钥签),伪 keyId 无对应私钥(私钥在苹果 Secure Enclave/keychain,永不出芯片,**与设备编号无函数关系,采标识也拼不出**)→ 失败
- **这是 §4(B) 硬件 attestation 墙**。唯一破法:每台伪设备在真机 `generateKey + attestKey` 拿 attested keyId(设备 oracle,非纯协议);或先验证目标接口是否真的 gate attestation(很多接口标称用 App Attest 但实际宽松,gate 在协议层可绕)

### 6.5 结论:当前实现评估
`xhs_device.py` line 51 / `batch_forge.py` line 32 的 `base64.b64encode(os.urandom(32)).decode()`:
- 格式:✓ 与真机完全一致(base64 32 字节)
- 一致性:✓ 每台持久化(`xhs_device.py` to_dict 含 x106)
- 不聚类:✓ 各台独立随机
- **生成逻辑无需修改**(改了反而错 —— 派生会偏离真机)

唯一改进点:加注释说明 x106 = App Attest keyId 的本质 + attestation 孤儿风险(已在 `xhs_device.py` 落地,见 §7)。

---

## 7. 代码改动

### 7.1 `scripts/xhs_device.py`
- line 51 加注释:x106 = DCAppAttestService keyId(随机,非派生),attestation 孤儿风险
- 生成逻辑**不改**(`base64.b64encode(os.urandom(32)).decode()` 保持)

### 7.2 baseline(`artifacts/batch_forge_result.json`,改前现状)
```json
[
  {"reg_result":0, "gid":"7c9232f4c3...", "home_status":406, "home_code":0},
  {"reg_result":0, "gid":"7c9232f6a...", "home_status":406, "home_code":0},
  {"reg_result":0, "gid":"7c9232f97...", "home_status":406, "home_code":0}
]
```
3/3 register `result:0` + 3/3 homefeed `code:0`(HTTP 406+code:0 = 小红书正常态,业务层成功)。

---

## 8. 复核要点(给后续工作者)

1. 想复核 x106 来源:IDA `select_instance(port=13337)`,decompile `sub_1027F8184`,看 `0x1027f8594` 处 `ADRL X2, "tiny_app_attest_key_id"`。
2. 想抓真机 x106:frida spawn + hook `sub_107C24364`(偏移 `0x7C24364`)onLeave,过滤 key=`tiny_app_attest_key_id`,用 `CFStringGetCStringPtr` 读返回值(裸注入可用,无需 ObjC bridge)。
3. 想确认 attestation 强制度:抓 `dvf/gch` 响应看是否要求 vas/vat;或长期跑批量伪设备观察是否被风控(孤儿 keyId 聚类)。
4. **不要**把 x106 改成设备材料派生(sha256/hmac)——真机是随机的,派生会偏离格式一致性。
5. 敏感操作若被 attestation 卡(响应要求 generateSignature/attestation),转设备 oracle:真机 `generateKey+attestKey` 拿 attested keyId,每台伪设备一个,不可纯协议批量。
