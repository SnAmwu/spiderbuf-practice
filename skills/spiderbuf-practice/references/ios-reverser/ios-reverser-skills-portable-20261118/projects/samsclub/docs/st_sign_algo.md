# 山姆请求头 `st` / `n` 签名算法（已还原）

- **日期**: 2026-08-03
- **样本**: `capture/sams_xargs_20260803_191915.jsonl` / `artifacts/xargs_20260803_191915.json`
- **离线实现**: [`scripts/sams_sign.py`](../scripts/sams_sign.py)
- **验证**:
  - 外层 `st`：CC_MD5 hook **82/82**；本轮 outer 样本 **7/7**
  - 内层 `X`：custom MD5 preimage **20/20**（parts），完整链路复算 **11/12**（1 条 A 截断噪声）
  - `key72`：`derive_key72(ssk,siv,srd)` **字节级命中**

## 1. 字段角色

| 头 | 形态 | 角色 |
|----|------|------|
| `n` | 32 hex 大写 | 每请求 nonce = UUID 去横线 |
| `t` | 毫秒时间戳 | 每请求时间 |
| `p` | `1656120300` | 固定常量 |
| `sny`/`spv`/`sy` | `c` / `2.0` / `0` | 固定 |
| `st` | 32 hex 小写 | 请求签名 |
| `device-id` | ~36 hex | 进外层预像 |
| `auth-token` | ~104 hex | **即内层 D**，进 X 预像（type ③ 会话令牌） |
| `X-UNIQ` | base64 16B | **不进** st |

响应 / 本地 `sbtDict`：

| 材料 | 角色 |
|------|------|
| `ssk` | base64(AES-CBC 密文) → 解出 `key72` |
| `siv` | **16 字节** ASCII IV（勿截成 8） |
| `srd` | base64(`start_len_...`) → 切 `KEY_TABLE` 得 AES key |
| `sbt` | 会话批次标记（与 st 无直接拼接） |

> 首包 get_ticket 的 `st` 用的是**本地已持久化**的 ssk/siv/srd（登录保留时已有），不是当次响应。

## 2. 总公式

```
key72 = PKCS7_unpad( AES-128-CBC-Decrypt(
            ct  = b64decode(ssk),
            key = KEY_TABLE 按 srd 切片拼接,   # 通常 16 字节
            iv  = siv                           # 必须 16 字节
        ) )

X  = MD5_hex( n || t || key72 || body || auth_token )
st = MD5_hex( X || device-id || "ios" || app-version || "B6@N7#M8$Q9%W1^E" )
```

- `body`：GET 为空串 `""`；POST 为**原始 body 字符串**（如 `{"keyId":"info"}` / `{}`）
- 内层 MD5 是二进制自带实现，IV 标准，**≡ 系统 MD5**
- 外层用系统 `CC_MD5`，预像长 96 ASCII

### 2.1 key72 派生（`cryptoManager_setKey_ssk_siv_srd` @ `0x1037C0DB8`）

```
srd_plain = b64decode(srd)           # e.g. "10_3_148_8_215_5"
pairs     = (start,len) * N
aes_key   = concat( KEY_TABLE[start:start+len] for each pair )
key72     = AES_CBC_Decrypt(b64decode(ssk), key=aes_key, iv=siv) 去 PKCS#7
```

- `KEY_TABLE`：512 字节硬编码，init 字符串 `a4aQ5sd0fg7hj2k` @ `0x103AD1A73`  
  全文见 `scripts/sams_sign.py` 的 `KEY_TABLE`
- 实测：`srd=MTBfM18xNDhfOF8yMTVfNQ==` → `10_3_148_8_215_5`  
  → `Fg)e%85@1TzPn(0A`（16B AES key）  
  → `siv=%8LpHj&20Kz@g1MF`  
  → `key72=11&^F&3^1W2xp)M&gzx$%&##zY&z4j^g`

> Frida 读 std::string 时若把 siv 截成 8 字节（`%8LpHj&2`），CBC 会错。服务器下发的 siv 是 **16 字符**。

### 2.2 内层 X（`cryptoManager_sign4` @ `0x1037C0AC0`）

拼接顺序（与 append 一致）：

```
C = n
B = t
key = cm+72   # key72
A = body
D = auth-token
X = hex_lower( MD5(C||B||key||A||D) )
```

桥接：`-[SCCryptoBridge signatureReqWithA:b:c:d:]` @ `0x101b35a50`

### 2.3 外层 st

```python
def st_sign(x, device_id, app_ver="5.0.149.0"):
    return hashlib.md5(f"{x}{device_id}ios{app_ver}B6@N7#M8$Q9%W1^E".encode()).hexdigest()
```

盐 @ 二进制约 `0x1039a5440`，在 `sub_101D54C34` / `SCNetConfig` 路径使用。

## 3. 离线用法

```bash
.venv/Scripts/python.exe projects/samsclub/scripts/sams_sign.py   # self_test
```

```python
from projects.samsclub.scripts.sams_sign import build_sign_headers, derive_key72

h = build_sign_headers(
    device_id="9dc03dd0...",
    auth_token="740d926b...",   # header auth-token
    ssk="B7uk/...",
    siv="%8LpHj&20Kz@g1MF",     # 16 chars
    srd="MTBfM18xNDhfOF8yMTVfNQ==",
    body="",                    # GET get_ticket
)
# h["n"], h["t"], h["st"] → 填请求头
```

## 4. 关键地址（imagebase `0x100000000`）

| 符号 | EA |
|------|-----|
| `cryptoManager_sign4` | `0x1037C0AC0` |
| `cryptoManager_setKey_ssk_siv_srd` | `0x1037C0DB8` |
| b64decode `sub_1037BEA00` | `0x1037BEA00` |
| AES-CBC derive `sub_1037BF774` | `0x1037BF774` |
| custom MD5 update/final/hex | `0x1037C54B4` / `0x1037C5B08` / `0x1037C59A8` |
| KEY_TABLE 字符串 | `0x103AD1A73` |
| 外层盐 `B6@N7#M8$Q9%W1^E` | `0x1039A5440` |
| `-[SCCryptoBridge signatureReqWithA:b:c:d:]` | `0x101B35A50` |
| `-[SCNetConfig configPublicRequestHeaderDicWithRequest:]` | `0x100478DF0` |

## 5. 材料分类（对照全局签名原则）

| 参数 | 分类 | 离线策略 |
|------|------|----------|
| `st` / `X` / `key72` | ① 客户端纯算 | 本文件公式 + `sams_sign.py` |
| `KEY_TABLE` / 外层盐 | ① 硬编码 | 已提取 |
| `ssk/siv/srd` | ③ 服务器下发 | 打上游 / 读本地 sbtDict；有时效 |
| `auth-token` | ③ 登录会话 | 登录接口下发后透传 |
| `device-id` | ③ 服务器下发（QIMEI q36） | 见 [device_id_qimei.md](device_id_qimei.md)；请求加密① + 指纹②可伪造 |
| `n`/`t` | ① 本地 | UUID / 当前毫秒 |

> **device-id 已定**：`getSamsQimei` → Beacon `qimeiNew`（appKey `0IOS0P4HN247MTHR`）。  
> 非 FCUUID（FCUUID 只做 `treq-id` 前缀）。离线注册：`scripts/sams_qimei.py` → POST `snowflake.qq.com/ola/ios`。

## 6. 下一步（批量设备注册）

1. ~~**device-id / QIMEI**~~ ✅ 离线协议 + **e2e code=0** 拿新 q36；见 [device_id_qimei.md](device_id_qimei.md)
2. ~~**同盾包装层**~~ ✅ `jsonTD`/`forge_blackbox` 见 [tongdun_blackbox.md](tongdun_blackbox.md)；长 box/profile 待补
3. ~~**sbt / ssk bootstrap**~~ ✅ 响应头 type ③，无客户端生成器；种子三元组可复用；见 [sbt_bootstrap.md](sbt_bootstrap.md)
4. ~~**纯协议 get_ticket 客户端**~~ ✅ `scripts/sams_client.py`  
   - 登录态种子 e2e：**code=Success**（`artifacts/get_ticket_e2e_local.json`）  
   - 伪造 q36 + 空 auth：网关仍收签并回 sbt，body=`AUTH_FAIL`（需登录链路才出 ticket）
5. **待续**：登录/发码协议（`authorization/send_code` / `mobile_sim_auth` / 微信）+ 同盾长 box；会员绑设备 `/sams-user/device/*`

## 7. 复现抓取

```bash
.venv/Scripts/python.exe projects/samsclub/scripts/capture_x_args.py 40
# hooks/dump_x_args_hook.js — sign4 + md5_update + setkey + CC_MD5 + SSL
```
