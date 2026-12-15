# XYSS Shield Token (`XYSSHandle.currentToken`) 来源判定

## 结论（TL;DR）

**token 不是本地生成的，无法纯离线生成。** 它是持久化在 keychain 里的「设备注册令牌」
（逆向总原则 §4-A 的 ③ 类：注册/激活流程获得的下发值，不是客户端纯算 ①，也不是硬件
密钥 ④B）。一次写入后长期复用，缺失就保持缺失 —— App 在 90s 充分运行（含网络）中不会
重新生成它。

任务前提「token 本地生成、无网络」**被证伪**：该结论源自 `shield_clear_persist.js` 第 40
行一个 svce 拼写错误（`com.xianying` 缺 `y`），使 `SecItemDelete` 永远匹配不到目标，
token 从未被真正删除 —— 所谓「清 keychain 后 token 还在」是「根本没清掉」的假象。

| 字段 | 类别 | 可纯算？ |
|------|------|---------|
| `currentToken`（xy_sc_sh_tk，96B） | ③ 注册令牌（在线获取后持久化） | **否**（非本地生成） |
| device_id（xy_sc_sh_tk_k，UUID） | 本地确定性派生 | 是（派生源待逆，疑 IDFV） |

因此：**不写 `shield_token_gen.py`**（无纯算公式可写）。伪设备获取 token 必须走在线
注册/激活路径，或复用真机已注册 token（但设备绑定 → forge did + real token = 406）。

---

## 1. token 存取机制（静态，IDA imagebase 0x100000000）

### 1.1 currentToken = `[qword_115331960 copy]`

```
+[XYSSHandle currentToken] stub @ 0x10001e43c  (1 条指令 B)
  → thunk 链 0x107c17a08 → 0x10b116884 → 0x107c17a0c → sub_100E1F094
sub_100E1F094: 构造 NSConcreteStackBlock(invoke=sub_100E2342C)，
               经 sub_100E22E84 同步派发执行 block
sub_100E2342C (block invoke):
    v2 = sub_107C1F4D0(qword_115331960)   // = [qword_115331960 copy]
    *(block_ctx+40) = v2                   // 返回
    → 最终 sub_107C1F4D0 = [obj copy]
```

`currentToken` 本身不做任何计算/生成，只返回全局 `qword_115331960`（NSString）的 copy。

### 1.2 token 的内存写入：内部 setToken 派发器

```
sub_100E23588(token) @ 0x100E23588:
    构造 block(invoke=sub_100E23A2C, 捕获=token)
    sub_100E22E84(队列, block)   // 同步派发
sub_100E23A2C (block invoke):
    v1 = [captured_token copy]
    qword_115331960 = v1         // ★ token 全局写入点（唯一的直接赋值）
    release(旧值)
```

### 1.3 token 来源链：从 keychain 读

```
sub_100E23E24() @ 0x100E23E24   // ensure-token-loaded
    v0 = off_114AE6860()();        // 当前 token (qword_115331960)
    v1 = sub_100E2388C();          // context 单例
    if (!v1 || !v0):
        if (!v1) v1 = sub_100E23ED8()    // 从 keychain 加载 context
        if (!v0) sub_100E2401C(v1)       // ★ 从 keychain 加载 token

sub_100E2401C(ctx) @ 0x100E2401C:   // token 加载路径
    __p = std::string(byte_114AE65D0)   // keychain acct key（运行时混淆/构造，非明文）
    v1 = sub_100E2396C(__p)             // ★ keychain 读取
    if (v1 有效) sub_100E1F25C(v1, 0)   // 设置 token

sub_100E2396C(key) @ 0x100E2396C:   // ★ keychain 读取 = SecItemCopyMatching
    query = { class=genp, acct=<key>, ... }
    CFDictionarySetValue(query, kSecMatchLimit, kSecMatchLimitOne)
    CFDictionarySetValue(query, kSecReturnData, kCFBooleanTrue)
    SecItemCopyMatching(query, &out)
    return out  // NSData 或 nil

sub_100E1F25C(nsdata96, a2) @ 0x100E1F25C:   // 设置 token (base64 + setToken)
    v4 = [nsdata96 base64EncodedStringWithOptions:0]   // token = base64(96B)
    sub_100E23588(v4)                                   // 内部 setToken → 写 qword_115331960
    v12 = sub_107C17A84(...)                            // 验证/解析
```

**整条链只有「读 keychain → base64 → 存全局」，没有任何生成/加密/派生逻辑。**

### 1.4 setup:build:key: 不生成 token

```
+[XYSSHandle setup:build:key:] stub @ 0x10001e448 (参数重排: X0=app,X1=build,X2=key)
  → B sub_107C179FC → thunk → sub_10B116634
sub_10B116634: retain(app,build,key)
    存 build/app 到全局 (xmmword_115331980 / qword_115331990 / off_114AE66A8)
    sub_107C17A04(key)        // 存 key(device_id)
    C++ iostream 配置读取
    release(...)
```

`setup` 只是把 app/build/key 存进全局配置，配合 C++ stream 读配置，**完全不碰 token**。
所谓「setup 的 key 参数不影响 token」属实 —— 因为 setup 根本不读不写 token。

### 1.5 keychain 实际布局（实测，agrp=6E5E8VY4L7.app.share）

| acct | svce | 内容 |
|------|------|------|
| `xy_sc_sh_tk` | `com.xinying.kysvc.tk` | token 96B raw（base64 即 currentToken） |
| `xy_sc_sh_tk_k` | `com.xinying.kysvc.tk` | device_id UUID 字符串（36B ASCII） |

注意 keychain acct/svce 字符串在二进制里**不是明文常量**（`find "xy_sc_sh_tk"` 命中 0），
运行时由混淆数据（`byte_114AE65D0` 等 std::string 对象）构造。

---

## 2. 关键发现：svce typo 推翻「本地生成」前提

`hooks/shield_clear_persist.js` 原 第 39–42 行：

```js
var before=checkExists('xy_sc_sh_tk','com.xinying.kysvc.tk');   // ✓ 正确
var q=buildQuery('xy_sc_sh_tk','com.xianying.kysvc.tk');        // ✗ typo! 缺 y
var st=f_SecItemDelete(q);                                      //   永远不匹配
var after=checkExists('xy_sc_sh_tk','com.xinying.kysvc.tk');    // ✓ 正确 → 仍能查到
```

`SecItemDelete` 用错误 svce `com.xianying` → 永远 errSecItemNotFound，**token 从未被删除**。
之后 `checkExists`（正确 svce）仍返回 0（存在），被误读成「清了还在 → 本地重新生成」。
全部基于此脚本的「清 keychain 实验」结论（含任务给定的关键事实）失效。

> 已修复：`hooks/shield_clear_persist.js` 第 40 行改回 `com.xinying.kysvc.tk`。
> 教训（再次印证 CLAUDE.md「工具默认当坏的」）：第三方/历史脚本先验证再依赖。

---

## 3. 决定性实验：真清 keychain → token 是否本地生成？

脚本：`scripts/run_shield_token_origin.py`（自包含，含正确-svce clear / 不拦截 cap / restore）
产物：`capture/shield_token_origin.json`

### 阶段 1 — 真正删除（正确 svce）

```
spawn A → Foundation 就绪 → rpc.clear():
  btok=0  bdid=0            // 删除前：token + device_id 都存在
  st_tok=0 st_did=0         // SecItemDelete 返回 0 = 成功（这次真匹配到了）
  atok=-25300 adid=-25300   // 删除后：errSecItemNotFound = 已删除 ✓
```

### 阶段 2 — 不拦截 spawn B，cap 90s（hook setToken/currentToken/SecItem/SSL）

```
SETTOK=0          // ★ setToken 从未触发
SEC_ADD=1         // 只有 xy_sc_sh_tk_k(device_id) 被重新写入
                  //   v_Data = "4C0A25A5-AAAC-4DF4-AC42-C62C53F0A87F"（与备份同一值！）
COPY=13           // xy_sc_sh_tk 读取全部 ret=-25300（不存在）
CURTOK_nonil=0    // ★ currentToken 始终 <nil>（90s 充分运行含正常网络流量）
```

**判定：token 缺失时 App 不会本地生成。** 同一实验里 device_id 缺失却被重新生成（且是
确定性的同一值），两者行为截然不同 —— 证明 token 与 device_id 走不同路径：device_id 有
本地派生逻辑，token 没有。

### 阶段 3 — restore（从 backup 恢复）

`shield_restore.js` 用 `SecItemAdd(agrp=6E5E8VY4L7.app.share)` 写回 token + device_id，
返回 `st=0`（成功）。8 秒后 app 读 `currentToken`：

```
4JF52phcdJ7sQQi8vJPTdAlcMHttdgCvGivgt/bt2OaoFUHdjzrKUnCblohFDb/h9VDL7cJRIsnnD5u5mgxNZjkmOvEel6mmKjBOCLv5ZieszXndT7JLg7y0oa5wWjYO
```

与备份/任务给定真机值**完全一致** —— 设备 token 完整恢复，存取机制理解无误。

---

## 4. token 真实来源判定

token 不本地生成（§3 铁证），又确实存在于 keychain（§1.5、restore 验证）。按逆向总原则
三分类，token 属于：

**③ 服务器下发 / 注册流程获得的设备注册令牌**（类比山姆会员的 dfp_id / 懂车帝的 device
注册 token）。它一次性写入 keychain 后长期复用；客户端只负责透传，不负责生成。

写入 keychain 的路径（`SecItemAdd(xy_sc_sh_tk)`）在**正常启动 90s 内从不触发**（实验只
观察到 device_id 的 SecItemAdd）—— 说明该写入由特定时机（首次安装/激活/注册的网络响应
回调）驱动，不在常规启动流程里。90s 启动流量（HTTP/2、DNS、版本检查）未见 token 获取
成功响应，亦印证未触发该时机。

> 这不是 §4-B 硬件墙（无 SE/attestation/keymaster 参与），只是「需要在线注册一次」。
> 离线主体可走「在线兜底取这一次下发值」的混合形态（见 §6）。

---

## 5. device_id（补充）：本地确定性派生

实验观察：清 `xy_sc_sh_tk_k` 后 App 重新 SecItemAdd 的值与原值完全相同
（`4C0A25A5-AAAC-4DF4-AC42-C62C53F0A87F`），证明 device_id 是**确定性派生**而非随机。
派生源疑似 `identifierForVendor`（IDFV，同 vendor app 内稳定、卸载重装不变）。device_id
可纯算（采集 IDFV → 派生），但派生算法未逆（非本任务核心）。这与 token（非确定性、需
在线获取）形成对照。

shield 生成链（`shield_crypto.py`）里 device_id 同时充当白盒 AES 的密钥派生输入
（`XYAes.key_expansion` 用 `bytes.hex(device_id.encode())`），所以 device_id 的正确性
对 shield 头生成是必需的 —— 这部分已纯算可用。

---

## 6. 对「伪设备离线生成 token」目标的影响

**核心目标不可达**：token 无纯算公式，无法让任意伪设备离线生成有效 token。

可行替代方向（需另立项，不在本任务范围）：

1. **在线注册获取 token（推荐）**：定位首次安装/激活时下发 token 的接口（需抓首装包或
   对比「有 token」与「无 token」设备的注册流量差集），纯协议打该接口拿 token → 喂给
   `ShieldSigner`。类比已完成的 `xhs-register-replay`（小红书设备注册闭环已 e2e）。
   - 这条路大概率成立：小红书注册接口（`/api/v1/register/ios`）已被 `test_shield_homefeed.py`
     打通，token 极可能就是注册/激活链的一环下发。
2. **token 生命周期**：实测 restore 后 token 长期有效（非强时效），一旦通过路径 1 取到，
   可持久化复用，无需每次在线。
3. **不应走硬件墙假设**：token 与 SE/SEP/attestation 无关，纯软件协议层可解，不要误判
   为 §4-B 止损。

### 已验证可用（无需改）

- `ShieldSigner`（`scripts/shield_crypto.py`）：给定 `device_id + hmac_token(currentToken)`
  能精确复现 shield 头（61/61 + 抓包对拍）—— 这是 token 的**消费**侧，已纯算。
- 本文澄清的是 token 的**生产**侧：它不是本地算出来的，是注册令牌。

---

## 7. 关键地址/文件索引

| 项 | 地址/路径 |
|----|-----------|
| currentToken stub | `0x10001e43c` |
| currentToken 真实现 | `sub_100E1F094` @ `0x100E1F094` |
| currentToken block invoke | `sub_100E2342C`（`[qword_115331960 copy]`） |
| token 全局 | `qword_115331960` @ `0x115331960` |
| 内部 setToken 派发器 | `sub_100E23588` @ `0x100E23588` |
| setToken block invoke（写全局） | `sub_100E23A2C` @ `0x100E23A2C` |
| token base64 编码 | `[ctx base64EncodedStringWithOptions:0]` via `sub_107C1E038` |
| token 设置总入口 | `sub_100E1F25C` @ `0x100E1F25C` |
| token keychain 加载 | `sub_100E2401C` @ `0x100E2401C` |
| **keychain 读取（SecItemCopyMatching）** | `sub_100E2396C` @ `0x100E2396C` |
| ensure-token-loaded | `sub_100E23E24` @ `0x100E23E24` |
| setup:build:key: stub | `0x10001e448` → `sub_10B116634`（仅存配置，不碰 token） |
| setToken: stub | `0x10001e440` → `sub_10B116898`（外部 set 路径） |
| selector "setup:build:key:" | `0x116fd8e26` |

| 产物 | 路径 |
|------|------|
| 决定性实验脚本 | `scripts/run_shield_token_origin.py` |
| 实验数据 | `capture/shield_token_origin.json` |
| keychain 备份（含 token） | `capture/shield_storage_backup.json` |
| 拦截实验（旁证） | `capture/shield_blocked_cap.json` |
| ShieldSigner（token 消费侧，已纯算） | `scripts/shield_crypto.py` |
| 白盒 AES（解密 token 出会话材料） | `downloads/rednote_shield/shield_sdk.py` |

---

## 8. 复现

```bash
# 决定性实验（真清 keychain → 不生成 → restore），约 2.5 分钟，会自动恢复 token
.venv/Scripts/python.exe projects/xiaohongshu/scripts/run_shield_token_origin.py

# 期望输出：
#   阶段1 atok=adid=-25300（真删成功）
#   阶段2 SETTOK=0 SEC_ADD=1（只device_id） CURTOK_nonil=0
#   判定: token 未本地生成
#   阶段3 RESTORE st=0
```
