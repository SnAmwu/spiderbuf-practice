# BCEncode 逆向结论（2026-11-05）

> 判官：**纯算入参→3w 逐字节一致**。真机 hook 只用于取证对拍，不进交付。
> 二进制：`projects/blued/bin/Blued`（IPA 解出，146,894,272 B）。
> 地址约定：文中 `0x10161xxxx` 是 **VA**；`0x161xxxx` 是文件偏移（`__TEXT` vmaddr=0x100000000, fileoff=0）。

## 1. 一句话结论

**BCEncode = secp256k1 ECDH + AES-256-GCM + base64(iv‖ct‖tag)**，
服务端公钥由**响应头**下发，不是内嵌常量。

## 2. 证据链（逐条带地址）

| # | 结论 | 证据 |
|---|---|---|
| 1 | 类名 `_TtC5Blued13BCEncodeSwift`；实现来自 CocoaPod `BCEncode.c` | 串 `0x105da8310`；`/Users/zhoujun/.../Pods/BCEncode/BCEncode/Classes/BCEncode.c` @0x105db79b1 |
| 2 | 本地生成 **secp256k1** 临时密钥对 | `0x10161a3d8`: `mov w1,#0x2ca` → `EC_GROUP_new_by_curve_name(NID_secp256k1=714)`；`0x10161a554` 同样用 `0x2ca` |
| 3 | 公钥为 **65 字节未压缩点** `04‖X32‖Y32` | `0x10161a3d8` 尾部 `mov w2,#0x41`(65) 的 memcpy |
| 4 | **服务端公钥来自响应头** | `xref "x-bcencode-server-public-key"` → 唯一引用 `0x10173d418`；上下文 `cmp w28,#0xc8`(HTTP 200) 成立后取出两个头写回 |
| 5 | 共享密钥以 **hex 字符串**保存 | 错误串 `BCENCODE [error] 无效的共享密钥十六进制字符串` @0x105da8440；`无效的十六进制字符`、`共享密钥为空` 同组；`0x10161a8b4` 用 `strlen>>1` + `sscanf("%2hhx")` |
| 6 | 对称算法 = **EVP_aes_256_gcm** | `0x10161a74c`: `EVP_CIPHER_CTX_new` → `EVP_aes_256_gcm()` → `EVP_EncryptInit_ex(ctx,cipher,0,0,0)` → **`EVP_CIPHER_CTX_ctrl(ctx, 9, 12, NULL)`**（9 = `EVP_CTRL_GCM_SET_IVLEN`，12 = IV 长度）→ `EVP_EncryptInit_ex(ctx,NULL,NULL,key,iv)` |
| 7 | key = **hex(sharedSecret) 直接作为 32 字节 AES 密钥**，无额外 KDF | 同上 `EVP_EncryptInit_ex` 的 key 参数 = `0x10161a8b4` 里 `%2hhx` 解码出来的缓冲（ECDH 的 X 坐标 32B） |
| 8 | 信封 = **iv(12) ‖ ct ‖ tag(16)** | `0x10161a950`: `w21 = ct_len + 0x1c`(28)；`str x8,[x0]`+`str w8,[x0,#8]` 写 12B iv；`memcpy(x0+0xc, ct)`；`str q0,[x23+ct_len]` 写 16B tag |
| 9 | 最终 base64 | `0x10161a280(buf,len)`；日志 `BCENCODE [info] 加密后的密文：\n%s` @0x105db7a67 |
| 10 | 请求头三件套 | 串 `x-bcencode-client-public-key` / `x-bcencode-server-public-key` / `x-bcencode-version`；配置键 `bcencode_client_pk` / `bcencode_server_pk` / `bcencode_version` / `bcencode_local_version_list` |
| 11 | 事件点 | `S_GKP`(生成密钥对) `S_GSSK`(生成共享密钥) `S_SPKE` `S_REQ` `S_F`；日志格式 `server_key:%@, version:%@` |
| 12 | 非内嵌 PEM | 全二进制扫 `MFYwEAYHKoZIzj0CAQYFK4EEAAoDQgAE`(secp256k1 SPKI) = **0 命中**；6 处 `BEGIN PUBLIC KEY` 全是 RSA（百度/BEACON 等无关模块） |

## 3. 协议流程（纯协议可实现）

```
① 任一 200 响应  → 读响应头 x-bcencode-server-public-key / x-bcencode-version
② 本地生成 secp256k1 临时对（一次性/会话级）
③ sharedSecret = hex( ECDH_X(临时私钥, 服务端公钥) )        # 64 hex
④ 请求头: x-bcencode-client-public-key: <客户端公钥>, x-bcencode-version: <版本>
⑤ body: "3w" = base64( iv12 ‖ AES-256-GCM(key=hexdecode(sharedSecret), iv) ‖ tag16 )
```

**服务端公钥属③类透传值**（服务端下发），不需要也无法本地合成——这与 duId 的处置一致，不违反"纯算"约束。

## 4. 已交付代码

`scripts/bchencode_pure.py`（纯 Python，无第三方曲线库）：
- `gen_keypair()` → (d, pub65)
- `shared_secret(d, server_pub)` → 64 hex（`%064x` 补零）
- `encode(shared_hex, plaintext, iv=None)` → `3w`
- `decode(shared_hex, b64)` → 明文（带 tag 校验）
- `parse_pubkey()` 接受 hex / base64 / PEM 三种形态
- `envelope_shape()` 验证 `total = 12 + ct + 16`
- `selftest`：ECDH 两侧一致 / 加解密回环 / 2G 已知点 / 公钥三形态解析 **全部通过**

## 5. 待验证（唯一缺口）

用真机取一组 **(server_pk, sharedSecret, plaintext, 3w)** 做逐字节对拍。
取证脚本已就绪：`hooks/bchencode_capture.js`（按 `模块基址 + 偏移` 挂，绕开 ObjC 动态派发）：
- `generate_keypair` / `computeShareSecret:` / `client_public_key` / `encode:` / `decode:`
- 请求头 `x-bcencode-*`、响应头 `x-bcencode-*`

**对拍判据**：给定 hook 到的 `sharedSecret` 与 `plaintext`，`bchencode_pure.encode()` 输出的 `3w` 与真机 `encode:` 返回值逐字节相同（iv 需取真机那 12 字节）。

## 6. 下一步

1. 注入 hook → App 内走一次注册 → 拿到四元组 → 对拍（若不一致，先查 hex 大小写/补零、iv 位置、tag 位置）
2. 确认客户端公钥头的编码形态（hex 还是 base64）——hook `req-header` 直接给答案
3. 确认 `3w` 出现在哪些请求（`/passport/name`、`/passport/noauth/reg-pre`）以及明文 JSON 的具体结构
4. 用真实 `3w` 的 iv/tag 长度反验信封（`envelope_shape`）

---

## 7. 2026-11-05 验证进展（含两个卡点）

### 7.1 已实测排除的下发点

| 端点 | 结果 | 备注 |
|---|---|---|
| `POST argo.blued.cn/passport/device`（首登，200） | **无** `x-bcencode-*` 响应头 | 三种姿势都试过：裸请求 / 带 `x-bcencode-client-public-key` / 带 `x-bcencode-version: 1` |
| `/blued/config/client`、`/blued/config`、`/blued/config_data`、`/api/config` | 401（补 `Authorization: Basic Og==` 后 400 HTML） | 未定位到正确宿主/路径组合，暂不猜 |

`/passport/device` 的完整响应头（实测）：`date / content-type / content-encoding / strict-transport-security / server / x-via / x-ws-request-id`——只有这 7 个。

### 7.2 静态证据指向 BDChainRequest 链

`x-bcencode-*` 三个串与下列内容同处一个字符串块（0x105dc2a13 附近）：

```
com.blued.request.validation
<%@: %p>{ URL: %@ } { method: %@ } { arguments: %@ }
x-bcencode-client-public-key / x-bcencode-server-public-key / x-bcencode-version
bcencode_client_pk / bcencode_server_pk / bcencode_version / bcencode_local_version_list
S_GKP  S_GSSK  S_SPKE  S_REQ  S_F
v24@?0@"BDChainRequest"8@"BDBaseRequest"16   /   -[BDChainRequest start]
```

→ BCEncode 挂在 **BDChainRequest 链式请求**里，`S_SPKE` = 服务端公钥交换是链上的一步。
因此 **pk 由同一条链中更早的响应下发**，而不是 `/passport/device`。

最可能的落点：`register_profile_guide`（verify 之后、`/passport/name` 之前）。
验证方式：用现有 token 调一次 `register_profile_guide`，看响应头。
**前置阻塞**：uid 120174144 的 token 调业务接口仍 401（未解）。

### 7.3 真机 hook 卡点

`ios_frida` 对 Blued（pid 58046，App 在运行）**spawn 与 attach 都返回 `NotSupportedError`**：

```
{"phase":"attach","error_type":"NotSupportedError"}
{"phase":"spawn","error_type":"NotSupportedError"}
```

设备侧 modded frida 只跑 `coreservd`（56038，frida 2.0），该 core service 不支持对目标进程注入。
→ 真机取证需先恢复可注入的 frida-server（或换 `debugserver`+lldb 路线），这不影响静态结论。

### 7.4 因此当前 A 线的状态

| 项 | 状态 |
|---|---|
| 算法（ECDH/secp256k1/AES-256-GCM/信封/base64） | **闭合**，纯算实现自检全绿 |
| 服务端公钥来源 | **定位到"BDChainRequest 链中更早响应头"**，具体端点未实证（被 401 与 frida 注入双阻塞） |
| 逐字节对拍 | **待做**，需要一组真机 (sharedSecret, plaintext, 3w) |
| `3w` 明文 JSON 结构 | **待做** |

**下一步（按可行性排序）**
1. 先解 401（业务接口 token 用法）→ 才能拿到 register_profile_guide 的响应头
2. 恢复 frida 可注入 → 用 `hooks/bchencode_capture.js` 一次取齐四元组
3. 若 1、2 都卡：用 `/passport/name` 直接试发一个 `3w`，以"服务端是否报解密失败"作为弱判官

---

## 8. 2026-11-05 第二轮排查（三条新证据）

### 8.1 服务端公钥确实不在二进制里（更正一次误判）

扫到两处「130 hex 以 04 开头」的疑似未压缩 EC 点，定位后发现是**误判**：
`0x105dc2600` 起是一整块**三把 Bangcle SK 的连体 hex**：

```
0acc7b0a3e4e3afc2e0f114f5f0d306e641d8711 41 04c4ff...   ← AUTH_SK 头 + 后续
9120739097acf1f84504259d5c0e6d3f6b4bdfd6ca1c6dccd00b51...
```
同块内还有独立串 `ac7d`（Bangcle 信封 magic）、`hTFBGbJ1w2kD9W3S9a6QAA==`（dev_id key）、
`abcdefghijklmnopqrstuvwxyz...`（字母表），以及 bcencode 的 4 个配置键与 3 个请求头名。

**结论**：这块是 Bangcle 安全模块的字符串池，不是 BCEncode 的密钥材料。
`X-Cloud-*`（Client/Server-Public-Key-MD5）属另一套 cloud 加密，与 BCEncode 无关。
→ **服务端公钥仍然只能是运行时响应头下发**，静态里没有。

### 8.2 frida 注入失败的精确定位

主机侧直连 `127.0.0.1:27045` 完全正常（frida 17.15.3，枚举到 346 个进程，含 Blued 58046），
但：

| 目标 | 结果 |
|---|---|
| `enumerate_processes` | **OK** |
| `attach(55560)` cfprefsd | `ProcessNotRespondingError: unexpected early end-of-stream`（注入真正在尝试） |
| `attach(58046)` Blued | **`NotSupportedError: unexpected error while probing dyld of target process`** |

即 frida-server 本体可用来枚举，但对 Blued 连 dyld 都探不到 → 拿不到任务端口级别的上下文。
这条与 anti-debug 无关（anti-debug 会表现为进程退出/超时），更像 frida 在该进程上的 dyld 读取受限。

**可能的解法（按成本）**
1. 换一个 frida-server 版本（frida-gadget 或官方 frida-server），确认 dyld 探测能力
2. 走 `debugserver`（设备上已装 `/var/jb/usr/lib/llvm-16/bin/debugserver`）：
   设备端 `debugserver 127.0.0.1:12345 --attach=58046`，主机 `ssh -L 12345:127.0.0.1:12345` 后接 lldb/gdb-RSP
3. 放弃注入，改 MITM 抓响应头（需把设备代理切到 Charles/Reqable 并信任 CA）

### 8.3 401 的成因收缩

- 抓包/日志里 `Authorization` **只有一个值**：`Basic Og==`（空 basic auth），业务鉴权不走它
- `access_token` 在二进制里是**方法参数**：`requestWithMessage:authInfo:access_token:`，
  以及多个类的 `T@"NSString",&,N,Vaccess_token` 属性 → 说明 token 作为**请求参数**传递，不是固定头
- 业务头集合（`chain_apis.json` 统计）里有 `X-i X-j X-l X-m X-s X-u X-v X-x` 这组签名头
  → 401 很可能是「缺 token 参数 + 缺 X-* 签名头」共同导致，不是单纯 token 格式问题

**下一步**：解 `requestWithMessage:authInfo:access_token:` 的实现（哪个位置放 token），
以及 X-* 这组头的生成算法（大概率就是项目里待做的「签名」线，与 E 线合并）。

---

## 9. 2026-11-05 第三轮：真机内省（注入已修好）

### 9.1 frida 注入其实可用——之前是进程僵死

干净重启后 `attach` 正常（同一台机、同一份 coreservd）。所以上一轮"frida 坏了"的结论**只对僵死进程成立**，不是环境问题。

```
killall Blued → uiopen --bundleid com.danlan.xiaolan → attach pid → OK
```
配 `scripts/frida_run.py`（主机侧驱动器，绕开 MCP 内联 JS 限制）。

### 9.2 BCEncodeManager 的真实 API（运行时枚举，非推测）

```
实例方法(13)：keypair  client_public_key  computeShareSecret:  generate_keypair
              setKeypair:  sharedSecret  setSharedSecret:  encode:  decode:
              init  copy  mutableCopy  dealloc
类方法(3) ：initialize  sharedInstance  allocWithZone:
```

`Blued.BCEncodeSwift`（Swift 类）另有类方法：
```
decryptMessageWithSharedSecretHex:base64EncodedText:aad:url:
```
→ **AAD 与 url 是同一层的参数**，说明 GCM 的 AAD 很可能绑定请求 URL（协议细节，待实证）。

### 9.3 关键实证：客户端公钥 = base64(PEM)

`[BCEncodeManager.sharedInstance client_public_key]` 实测返回：

```
LS0tLS1CRUdJTiBQVUJMSUMgS0VZLS0tLS0KTUZZd0VBWUhLb1pJemowQ0FRWUZLNEVFQUFvRFFnQUVNRXFk...
```
base64 解出即：
```
-----BEGIN PUBLIC KEY-----
MFYwEAYHKoZIzj0CAQYFK4EEAAoDQgAEMEqd/iLxnxddjXSG91o/PEC15ZMpKbqG
MjZ5L1azBRH2TRfdde54GZxlOHRb9oOUNLlcJgmA7YqfOPOx4FNACg==
-----END PUBLIC KEY-----
```
- `MFYwEAYHKoZIzj0CAQYFK4EEAAoDQgAE` = **secp256k1 SPKI 前缀**（与静态侧 `NID 714` 一致）
- **这条直接证实了任务书里的「bcencode_client_pk = secp256k1 公钥 base64(PEM)」**

### 9.4 关键实证：sharedSecret 在启动后为 nil

`[sharedInstance sharedSecret]` 返回 `0x0`（nil），而 `client_public_key` 已有值 →
**App 启动即生成密钥对，但 ECDH 要等服务端公钥到达才做**。
这从运行时侧再次确认：服务端公钥是外部输入，不是本地常量。

### 9.5 驱动式对拍不可行的原因（已记录，避免重复踩）

直接 `objc_msgSend` 调这些方法会失败，均非算法问题：

| 调用 | 现象 |
|---|---|
| `[sharedInstance generate_keypair]` | `access violation accessing 0x0`（内部依赖未初始化全局） |
| `[sharedInstance computeShareSecret:]` | 同上 |
| `[sharedInstance setSharedSecret:]` | `access violation accessing 0x12b4a8db0`（Swift 属性 copy 语义） |
| `[BCEncodeSwift decryptMessage...]` | 脚本 load 超时（Swift 方法需要主线程/runloop） |

**结论：对拍要回到"hook App 自己的调用"**，即等它走到真实注册流程时抓 (sharedSecret, plaintext, 3w)。
不做驱动式调用。

### 9.6 下一步

1. 登录一次（需要号码+验证码）→ hook `computeShareSecret:` / `encode:` → 一次拿齐四元组 + 顺带看响应头里的服务端公钥
2. 同时 hook `setValue:forHTTPHeaderField:` 全量（不过滤 bcencode），把业务请求的鉴权头与 `X-*` 签名头一起抓出来，解 401
3. 拿到 pk 后，用 `bc_setsecret_test.py` 的思路（同一 key/iv）做逐字节对拍

---

## 10. 2026-11-05 第四轮：再排除两个端点 + 方法 IMP 定位

### 10.1 `/passport/name` 与 `/passport/noauth/reg-pre` 也不在未授权时下发 pk

用最小/无效体各打一次（1 次/端点），响应头全量：

```
/passport/name            -> 400 {"code":400,"message":"非法请求"}
   headers: date, content-type, strict-transport-security, server, x-via, x-ws-request-id
/passport/noauth/reg-pre  -> 400 同上
```

**没有任何 `x-bcencode-*` 头**。结合 `/passport/device`(200) 也没有，
说明 pk 只在**业务成功（200 且已认证）**的响应里下发——与 `cmp w28,#0xc8` 的拦截器条件一致。

→ 结论收紧：**pk 下发必须有有效登录态**，无法在未授权路径上白拿。

### 10.2 关键方法 IMP 已定位（可用于静态/动态互查）

运行期 base = `0x104c2c000`（ASLR），slide = `0x4c2c000`。换算到静态 VA：

| 方法 | 运行期 | 静态 VA |
|---|---|---|
| `BCEncodeManager.generate_keypair` | 0x106246ff0 | **0x10161aff0** ✓ 与任务书一致 |
| `BCEncodeManager.encode:` | 0x106247354 | **0x10161b354** ✓ |
| `BCEncodeManager.setSharedSecret:` | 0x10624768c | 0x10161b68c（新，任务书没有） |
| `BCEncodeSwift.decryptMessageWithSharedSecretHex:base64EncodedText:aad:url:` | 0x10610afa8 | **0x1014e3fa8**（新） |

`0x1014e3fa8` 反汇编是 Swift 元数据派发 thunk（`ldr x16,[x16,#0x48]; blr x16` +
`fmov d0,#30.0` 之类常量），方法体在别处 → 静态读 Swift 性价比低，AAD 语义改由运行时确定。

工具：`hooks/bc_imps.js`（一次列出所有关键 IMP）。

---

## 11. 2026-11-05 第五轮：ivar 注入成功，但 encode: 仍缺前置

### 11.1 `_sharedSecret` ivar 已定位并可写入

```
class_getInstanceVariable(BCEncodeManager, "_sharedSecret") → offset = 8
写入后 [sharedInstance sharedSecret] 能读回我们注入的 64 hex
```

→ **可以直接改 App 内状态**（绕过会崩的 `setSharedSecret:`）。这条能力后面有用。

### 11.2 但 `encode:` 仍然 `access violation accessing 0x0`

已排除的嫌疑：

| 嫌疑 | 结论 |
|---|---|
| `_sharedSecret` 为 nil | 已注入，读回正确 → 排除 |
| `_sharedSecret` 是 C 串而非 NSString | 两种都试了，都崩 → 排除（getter 只认 NSString） |
| `0x108022000` 一带全局为 nil | 实测 +8=`NSString` / +0x10=`BDMediator` / +0x30=`NSNotificationCenter` / +0x58=`NSData` / +0x430=`BDEncrypt`，**全部非空** → 排除 |

**结论**：`encode:` 还依赖别的状态（最可能是 `_keypair`——`generate_keypair` 我们调不动；
或 Swift 侧的实例在 `sharedInstance` 之后另有初始化步骤）。
这条不再用"直调"硬啃，等真实流程跑起来用 hook 观察。

### 11.3 本轮净收益

- 拿到 `_sharedSecret` 的 ivar 偏移与写入方法（可复用于"给定 sharedSecret 测 encode"这一天，只要 keypair 也补上）
- 排除了三类 0x0 崩溃原因，缩小到 `_keypair`/初始化顺序
- 工具：`hooks/bc_ivar_set.js`、`hooks/bc_globals.js`、`scripts/bc_ivar_test.py`
