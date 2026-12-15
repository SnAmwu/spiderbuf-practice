# 快看漫画 接口签名 / 鉴权机制分析

## 抓包来源
系统 `libboringssl.dylib` 的 `SSL_read`/`SSL_write`(NSURLSession h2)+ App `Tquic`,frida hook,
HTTP/2 + HPACK 离线解析。样本: `capture/kuaikan_20260712_200632.jsonl`(60s spawn 启动+首页流量)。

## 每个 kkmh.com 请求携带的固定 header
| header | 示例 | 说明 |
|---|---|---|
| `x-device` | `I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A` | 设备标识(IDFV,`I:` 前缀)|
| `kkdid` | `I20260712193643930233334420545599` | 快看设备ID(时间戳+随机)|
| `muid` | `9f89c84a559f573636a47ff8daed0d33` | 32hex 机器唯一ID(MD5 风格)|
| `package-id` | `com.kuaikan.comic` | 包名 |
| `hw-model` | `iPhone9,4` | 机型 |
| `user-agent` | `Kuaikan/8.18.0/818000(iPhone;iOS 15.7.2;Scale/3.00;WiFi;2208*1242)` | 版本 8.18.0 |
| `app-info` | base64(JSON) | **主签名载体**,见下 |
| `cipher-key` | base64url(~172B) | 仅部分敏感接口:请求体加密密钥(疑 RSA)|
| `config-env` | base64(JSON) | 环境信息(sdk_version/platform/network)|

## app-info(base64 → JSON)—— 主签名载体
```json
{"user_group":"normal","dpi":401,"ca":0,"bd":"Apple",
 "app_secret_sign":"08abe85306b9b7bb62984d8a4f21eb3d",   // ← 每请求变,32hex(MD5)
 "aegis_app_id":"1000001800","visitor_id":"54707A20-...","ct":20,
 "kk_c_t":"1783857993902",     // 客户端时间戳(ms);app_secret_sign 随它变(其余字段不变时)
 "gender":1,"devt":1,"idfv":"54707A20-...","height":2208,"model":"iPhone9,4","width":1242,
 "visitor_sign":"816e32338a22b6b59f41c62f5c38896c",  // ← 多请求相同,32hex(MD5,设备派生)
 "ov":"15.7.2","kk_s_t":"1783857954075","rec_forbid":false,"idfa":"00000000-..."}
```
> 判据:两个仅隔 3ms 的请求,除 `kk_c_t` 外字段全同,而 `app_secret_sign` 完全不同 →
> **app_secret_sign = MD5(含 kk_c_t 的拼接串 + salt/密钥)**,是客户端纯算的时效签名。

## config-env(base64 → JSON)
```json
{"sdk_version_name":"68690","system_version":"15.7.2","sdk_name":"kuaikan",
 "platform":"IOS","sdk_version_code":"818000","network":"WIFI","app_name":"Kuaikan"}
```

## 签名字段分类(对照「逆向签名总原则」①客户端纯算 ②设备指纹 ③服务器下发)
| 字段 | 类型 | 判据 | 还原路径 |
|---|---|---|---|
| **app_secret_sign** | ① 客户端纯算(MD5) | 仅 kk_c_t 变→值就变,余不变 | 定位拼接串+salt:hook CC_MD5,→ ios-protocol-signature |
| visitor_sign | ② 设备指纹派生(MD5) | 多请求相同,基于 idfv/visitor_id | 采设备信息即可复现 |
| kkdid / muid / x-device / idfv | ② 设备指纹 | 相对固定 | 采集一次 |
| cipher-key | ①或③ 请求体加密密钥 | 仅 device/did/create、cloud_config 等敏感接口;base64url 定长 | 看 body 加密:对称算法 + RSA 公钥协商 |
| kk_c_t / kk_s_t | 时间戳(明文) | 明文毫秒 | 直接生成 |

## 下一步(→ ios-protocol-signature,依赖砸壳产物)
1. **还原 app_secret_sign**:砸壳后 IDA 搜 `"app_secret_sign"` 字符串 xref → 定位构造函数;运行时 hook `CC_MD5`/`CCHmac` 看输入串拼接规则(哪些字段 + salt/密钥)。
2. **cipher-key + 加密 body**:分析 `/v1/device/did/create` 的 body 加密(对称算法 + RSA 密钥协商),定位公钥。
3. **visitor_sign 输入**:同法 hook MD5。
4. 字节级验证:构造请求头 e2e 打非关键接口(单次、间隔久、先存 code=0 基线),严禁高频无效重试。

---

## ✅ 砸壳后定位结果(2026-07-12,已到函数级)

砸壳产物 `ipa/Kuaikan.decrypted`(cryptid=0)+ IDA `binary_analysis/Kuaikan.decrypted.i64`。
用 `scripts/find_sign_xref.py`(cstring/cfstring 交叉引用)+ `scripts/find_selector_callers.py`
(`__objc_stubs` 直调模型回溯 caller)定位到签名计算链(IDA imagebase 0x100000000):

```
+[ACKNetworkHelper appInfoForHttpHeaderWithParams:needGPS:] @0x10385306c
   getServerTimeStamp()               → kk_s_t
   +[NSString kk_millisecondSince1970] → kk_c_t
   getParamsWithDictionary:           → paramsString
   └► +[ACKNetworking getAppSecretSignWithParamsString:serverTimeStamp:localTimeStamp:] @0x1036de764  ★
        appXDeviceId + 硬编码盐 "bta27GgC6VD1RNfpg5RkG3pzhrX9tgfr"  (file off 0x4BF7EDC)
        getBytesString: / getBytesStringOfLongValue:  → 字节串编码
        [NSString stringWithFormat:@"%@%@%@%@%@", ...]  → 5 段拼接
        → -[NSString kk_MD5] @0x103fbc964  = CC_MD5 → %02X×16 → lowercaseString = 32hex
```

**算法骨架**:
`app_secret_sign = kk_MD5( f(paramsString)+f(serverTS)+f(localTS)+f(appXDeviceId)+f(secretKey) )`

- `kk_MD5` 已反编译确认 = 标准 **CommonCrypto `CC_MD5`** → 32 位小写 hex(印证 §"32hex MD5")。
- 两套等价实现:`ACKNetworking`(盐硬编码 `bta27GgC6VD1RNfpg5RkG3pzhrX9tgfr`)/ `ACKNetworkHelper`@0x103853768(盐取 `+[ACKNetworkConfig shareInstance].appSecretKey`)。
- 属 **① 客户端纯算 MD5 时效签名**,无 OLLVM/VMP/加固阻碍(见 `docs/hardening_analysis.md`),**可纯协议离线复现**。

---

## ✅✅ 已完全还原(frida hook + 离线 Python,字节级 83/83 通过,2026-07-12)

frida 纯原生 hook(按 IDA 地址 attach,CFStringGetCString 读 NSString,不依赖 ObjC bridge)抓 `getAppSecretSign` 入参 + `kk_MD5` 输入/输出;离线 Python 重构对齐,**83/83 样本字节级一致**。

### 最终算法

    app_secret_sign = MD5_hex_lower( gbs(x_device) + gbs(SALT) + longenc(serverTS) + longenc(localTS) + params )

- `gbs(s)`     = s.utf8 逐字节 **signed int8(-128..127)** 十进制拼接,无分隔(= getBytesString:)
- `longenc(v)` = int64 **大端 `>q` 8 字节**,每字节 signed int8 十进制拼接(= getBytesStringOfLongValue:)
- `params`     = 参数 `key+value` 顺序拼接的明文再 gbs;GET 多为空;实测明文如 `new_devicefalse`、`non_iap_supported0`
- `SALT`       = `bta27GgC6VD1RNfpg5RkG3pzhrX9tgfr`(硬编码;ACKNetworkHelper 变体取 `ACKNetworkConfig.appSecretKey`)
- `x_device`   = `"I:" + IDFV`,如 `I:54707A20-A70B-4B63-B9F7-0AA447D9CF8A`(= 请求头 x-device)
- MD5 = 标准 CC_MD5 → `%02x`×16(32 hex 小写);`kk_MD5 == hashlib.md5(utf8)` 已验证
- 拼接顺序:`x_device + salt + serverTS + localTS + params`(空 params 46 条 + 非空 37 条全过)

### 复现脚本
- 生成器:`scripts/gen_app_secret_sign.py` → `app_secret_sign(x_device, server_ts, local_ts, params="")`
- hook:`hooks/sign_hook.js` + 驱动 `scripts/sign_capture.py`(spawn 抓真实拼接串)
- 拆解/校验:`scripts/reconstruct_sign.py`(逐样本字节级 83/83)

### frida 17 坑(已记录)
- 裸脚本无 ObjC bridge / `require` → 纯原生 Interceptor + CoreFoundation C API(CFStringGetCString)读 NSString。
- NativeFunction 返回 `'long'` 是 **Int64,无 `.toInt32()`,须 `.toNumber()`**(否则 "not a function")。
- 按 IDA 地址 attach:`runtime = 主模块.base + (IDA_VA - 0x100000000)`。

### 剩余(可选深化)
- `getParamsWithDictionary` 的字段集合与排序规则(需多参接口样本);
- `visitor_sign`(同为设备派生 MD5,同法可还原);
- `cipher-key`(敏感接口请求体加密,RSA 公钥 + 对称算法)。
