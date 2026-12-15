# 小红书设备指纹 — 全字段分析与伪造策略(2026-08-08)

> 目标: 批量伪造设备, 每台独立身份不被聚类为"同设备"。
> 依据: register body 实样 + d 明文(已解密) + env 模板 + e2e 实证。

## 字段三分类(签名总原则)

- **① 客户端纯算**: 可任意生成, 无聚类风险。
- **② 采集指纹/会话**: 一次性从真机采, 跨设备复用=聚类风险。
- **③ 服务器下发**: 上游接口取, 透传。

## register/ios body 字段

| 字段 | 分类 | 实样/结构 | 聚类风险 | 伪造策略 |
|---|---|---|---|---|
| `a` | ① | "ECFAAF02" app_id 恒定 | 无 | 固定 |
| `v` | ① | "2.2.27" SDK 版本 | 无 | 固定 |
| `p` | ① | "i" 平台 | 无 | 固定 |
| `x` | ① | "2" | 无 | 固定 |
| `u` | **关键②** | 40hex 安装id(设备级, 服务器在 profile/ios 下发确认) | **高**: 服务器以此为主设备标识 | **每伪造设备独立随机 40hex**; 真机 u 复用=必聚类 |
| `e.device_id` | ② | UUID 大写 | 中(同 u 易联动) | 每设备独立随机 UUID |
| `e.sid` | ③ | "session.<ms>" | 低(会话级) | 每设备独立时间戳生成 |
| `e.uid` | ② | 26hex | 中 | 每设备独立随机 |
| `k` | **关键①** | 64hex = X25519(priv,9) 公钥 | **高**: 即设备会话公钥, 服务器用它解 d/mua | 每设备**独立随机 priv** → k=X25519(priv,9) |
| `s` | ① | 32hex salt(arc4random) | 低 | 每设备独立随机 |
| `g` | ③ | 56hex gid(注册轮换) | 中 | 首次随机; 服务器下发后用它 |
| **`d`** | **① 已破** | b64url(AES-128-CBC(keyiv[:16],[16:32], zlib(env_json))) | **极高**: 含设备指纹 x106 | 见下"d 明文字段"; 每设备独立 priv→keyiv 重加密 + 独立 x106 |
| `vd` | ②? | 62B 结构化密文(头 `00<len>00000001`) | 中(未完全逆) | 当前可空(homefeed 仍 code:0); 完整注册待逆 |

**d 加密管线(已字节级解密确认)**: 与 mua 完全同款:
```
priv = random(32)
k    = X25519(priv, 9)                         # body.k / mua.k(公钥)
keyiv= X25519(priv, PEER_PUB)                  # PEER=c9b68adc...(硬编码)
d    = b64url( AES-128-CBC(keyiv[:16], keyiv[16:32], pkcs7(zlib(env_json))) )
```
→ **d 可纯算**: 只要独立 priv, d 自动独立加密。服务器用 X25519(server_priv, k) 派生同款 keyiv 解密。

## d 明文字段(解密实证)

refresh 注册的 d 明文极简: `{"x106":"<32B b64>"}`。
- `x106`: 32 字节 = **苹果 DCAppAttestService keyId**(App Attest, 子Agent 静态+动态铁证): `[KeychainStore loadStringForKey:@"tiny_app_attest_key_id"]`;生成 `[DCAppAttestService generateKey]`→**随机32字节**→base64。**keyId 本身随机, 非设备材料派生** → 伪造 `base64(random(32))` 与真机同源同格式(正确)。风险: 伪 keyId 是"attestation 孤儿", register/内容访问不校验; 敏感操作(generateSignature)撞硬件墙。详见 `docs/X106_ANALYSIS.md`。
- 首次完整注册的 d 明文字段更多(类比 mua env 的 x0..x99, 见下)。

## mua env 字段(mua_env_template.json, mua/d 共用结构)

| 字段 | 值 | 分类 | 伪造 |
|---|---|---|---|
| x0 | "com.xingin.discover" bundle | ① | 固定 |
| x1/x2/x10 | "9.38"/"9380855"/"19H218" 版本build | ① | 固定 |
| x6/x7/x8/x9 | "iOS"/"15.7.2"/内核串/"21.6.0" 系统 | ① | 固定(或按目标 iOS 版本) |
| x11 | "iPhone9,4" 机型 | ② | 可换机型池(iOS版本要匹配) |
| x20 | "unknown" | ① | 固定 |
| x4/x21/x46 | ms 时间戳 | ③ | 运行时 now() |
| x30 | 109(电量?) | ② | 随机 0-100 |
| x81 | gid | ③ | = 当前 g |
| x87 | "eigcdp" | ① | 固定 |
| x97 | 空字段JSON | ① | 固定 |
| x99 | "000000"+序列 | ② | 随机 |
| x14/x15/x16/x115/x131 | -1/1 传感器占位 | ① | 随机/固定 |
| x106 | 32B 设备 token | **关键②** | 见上 |

**env 绝大多数字段是通用 iPhone 信息(低聚类风险)**; 真正的设备唯一性集中在: **u / k(=priv) / x106 / device_id**。

## 聚类向量(服务器判"同设备"的依据, 实证)

1. **u(40hex)** + **k 公钥(=priv)**: Forge-3 真机 u/k/d 复用 → 空 gid(被识别)。**换 u+priv 即分离**。
2. **x106**(d 内): 真机 x106 → 下发 gid; 随机 → 空 gid。
3. **device_id/sid/uid**: Forge-3 换这些没用(u/k/d 没换) → **不是主键**, 但仍应每设备独立(防联动)。
4. **IP**: 所有主机侧请求同 IP; 真机 replay 同 IP 仍拿新 gid → **IP 非主键**, 但批量建议配代理(防 IP 频控)。

## 已实证 e2e(2026-08-08)

- **纯算签名** (sig/nsig/s1/mua/gid/xy): 服务器接受, homefeed `code:0`(406+code0 已知成功基线)。
- **伪造设备**(独立 priv/u/did + 纯算 sig + 伪造 d): register `result:0` + homefeed `code:0` → **批量内容访问可行**。
- register 对伪造设备返回**空 gid**(x106 未建立); 内容访问不依赖 gid。

## 批量伪造配方(每台伪设备)

```
priv = random(32)
k    = X25519(priv, 9)
keyiv= X25519(priv, PEER)              # key=keyiv[:16], iv=keyiv[16:32]
u    = random_hex(40)                  # 独立
did  = random_UUID(); sid=session.<ms>; uid=random_hex(26)
g    = random_hex(56)
x106 = base64(random(32))              # 独立设备 token
d_env= {"x106":x106, ...(首次注册补全字段)}
d    = b64url(AES-128-CBC(key,iv,pkcs7(zlib(d_env_json))))
mua  = b64url(JSON_head)+"."+b64url(AES-128-CBC(key,iv,pkcs7(zlib(env_fp))))+"."
sig/nsig/s1 = XHSSigner(priv, u, g, ...)   # 项目已有
→ POST register → result:0; → GET homefeed → code:0
```

## 剩余 gap(拿到独立 gid, 即"完整注册")

register 对随机 x106 返空 gid。要独立 gid, 需 x106 服务器建立:
- **路径1(纯协议)**: 走完整首装流程 cfg→dvf/gch→register→profile, 用 dvf 下发的 `r`(UUID 票据)建立 x106。待验证哪步建立 gid。
- **路径2(采集)**: 每真机采一组 x106(②), 喂进纯算 d。规模=可采真机。
- 当前 homefeed 已 code:0 → 内容批量已可用; gid 是账号级动作(发帖/登录)才必需。
