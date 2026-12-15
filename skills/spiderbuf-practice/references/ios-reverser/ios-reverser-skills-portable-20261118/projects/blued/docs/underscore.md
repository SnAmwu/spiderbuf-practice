# `/passport/device` 的 `_` 是什么

结论先说：**`_` 不是签名，是 Bangcle 把整份设备指纹 JSON 封进 AES 密文。**  
明文来自 `DLDeviceFingerprint` SDK `0.6.0`，再经 `DLBangcleEncrypt` + `BangcleCryptoTool` 封装。HTTP 头上没有 sign。

完整明文（本机 2026-08-19 spawn）：`artifacts/underscore_plain_full.json`。

## 封装（① 客户端纯算，SK 写死在 Mach-O）

```
明文 JSON
  → BangcleCryptoTool aesEncryptData:secureKey:iv:     // 自带 AES，不走 CCCrypt
  → 拼包：  0xAC 0x7D  ||  ct[0:5]  ||  IV(16)  ||  ct[5:]
  → Base64  → JSON 字段 "_"
```

| 项 | 值 | 分类 |
|---|---|---|
| magic / `ak` | ASCII `ac7d` → 字节 `AC 7D`（所以 b64 总是 `rH…`） | ① 常量 |
| 请求 `sk` | 360 hex（180B）Mach-O 常量，`bangcleAESEncrypt*:ak:sk:` 传入 | ① |
| 解密 `sk` | 另一条 360 hex，二进制里挨着 `device_id` / `0.6.0` | ① |
| IV | 每请求随机 16B，**插在密文第 5 字节之后** | ① 随机 |
| 算法入口 | `-[DLBangcleEncrypt bangcleAESEncryptStringWithBase64:ak:sk:]` | — |

## 已观测（本包，禁止写成猜测）

- 请求 `_` 在发 HTTP **之前**由本机算出：hook `aesEncryptData:secureKey:iv:` 进参是明文 JSON + 360-hex SK + 16B IV，出参是密文；同一轮 `CCCrypt` 没有对应这次加密。
- SK 是 Mach-O 常量（请求/解密各一条 360 hex），不是本次启动从网上拉下来的。
- 信封拼包已对上：`0xAC 0x7D || ct[:5] || IV(16) || ct[5:]` → b64。
- `aesEncryptData` IMP fileoff `0x1dc9e20`。包装层 `bl`：`parameter_check:secureKey:iv:` → `mainBundle` / `bundleIdentifier` → `check_package_name:getID:` → `length` → `alloc`/`init` → **`dataFromHexNSString:`** → `c1`(`0x1dc719c`) → 核 `0x1dc730c` → `dataWithBytes:length:`。
- `dataFromHexNSString:` 已对拍：360 hex → 180 字节，就是 SK unhex，不再哈希。
- 核函数 ABI（已 hook）：`in, inlen, out, outmeta, iv(16), 16, key(180), 180`。`a4`=IV，`a6`=180B SK。
- key-setup `0x1dc7f40`：`malloc(176)`；`sk[0]^sk[3]` 选算法；本包请求 SK 的 selector=0（AES-128 / block=16）。解开：**`rk[j] = sk[4+j] XOR sk[(4+j)%3]`**（REQ/DEC 各 176/176）。
- CBC 是标准的：`out = pt XOR iv` 再进块函数，下一块 IV=密文。填充 PKCS7。
- 块函数**不是**标准 AES（`AES(rk[:16])` 和「把 176B 当 AES-128 schedule」都 miss）。本包用 64KB 查表 + 4 张 Te：
  - 首轮：`s[i] = Tin[(pt[i]<<8) | rk[i]]`
  - 中间 9 轮：Te0[s0,4,8,12] / Te1[s5,9,13,1] / Te2[s10,14,2,6] / Te3[s15,3,7,11] 展开成 16B，两两 `Tcomb[(a<<8)|b]`，再 `s[i] = Tcomb[(mixed[i]<<8) | rk[16*r+i]]`
  - 末轮：ShiftRows 后 `ct[i] = Tlast[(s'[i]<<8) | rk[160+i]]`
- **已还原（加密）**：块函数 3/3；整包 `f(pt, sk, iv)==ct` **3/3**（10618 / 10619 / 10620 字节）。脚本 `scripts/bangcle_block.py`，表 `artifacts/bangcle_tables/tin_span.bin`。
- **已还原（解密）**：`rndd` + 解密表 `din_span.bin`；CBC 先块解密再 XOR IV；`f(ct, SK_DEC, iv)==pt` **3/3**。Te 下标是 InvShiftRows，轮密钥顺序与加密相同（`r=1..9`，末轮 `rk[160:]`）。
- 解密表**不是**加密表的逆：三条请求密文用 SK_REQ + 解密表全 miss。请求 `_` 只能加密复现，不能用客户端解密路径解开。
- 本包 `laesEncryptData` 是空壳，冷启动走 `aesEncryptData`。

## 未证实 / 未做

- 嵌套 `device_id` / 响应内层 `rH` / `encryptToken` 短包：4 条 SK + 解密表全 miss，不是 A2 外层这条路径。
- 看雪文章的具体公式没有当成本包公式用；本包是上面这条已对拍的查表实现。
- e2e：合成首登 `check=0` → 同身份回传 `check=1`（`scripts/register_offline.py --step first|reuse`）。**不要再打这个口。**

请求 SK 头：`9858c9984d145e76…fc02`  
解密 SK 头：`2890c029740dd329…bef36`

## 明文长什么样

顶层：

```json
{
  "user_agent": "… ibb/1.0.0 app/7",
  "channel": "a0001i",
  "event_time": 1787125817696.131,
  "data": { "extra", "cpu", "system", "sim", "display", "battery",
            "sensor", "application", "memory", "kern", "network",
            "hardware", "risk" },
  "server_domain": "https://argo.blued.cn/",
  "platform": "ios",
  "device_id": "rH3…",
  "package_name": "Blued",
  "sdk_version": "0.6.0",
  "app_name": "blued"
}
```

### 字段谱系

| 字段 | 分类 | 说明 |
|---|---|---|
| `user_agent` / `channel` / `event_time` | ① | 本地 UA、渠道 `a0001i`、客户端时间 |
| `data.extra.smId` | ②（同步后带 ③） | **数美** `smid`，首启可能空，二次启动已有 |
| `data.extra.duId` | ② | **数盟** 设备 ID |
| `data.extra.userId` | ① | 未登录为空 |
| `data.extra.channel` / `action` | ① | `AppStore` / `0` |
| `data.cpu` / `system` / `hardware` / `kern` / `memory` / `display` / `battery` / `sim` / `sensor` / `network` | ② | 采集项：内核 UUID、沙盒 inode、开机时间、网卡、机型 `iPhone9,4`… |
| `data.application` | ② | bundle / IDFV / OpenUDID / 安装时间 / Mach-O UUID |
| `data.risk` | ② | 越狱/hook/调试/非商店安装；本机 `isJailbreak=true`、`isNonAppStoreInstalled=true`，其余 false |
| `device_id` | ③ | keychain 缓存的服务端信封（`rH3YUOAh…`）；不是本地再封一层。见 `register_portrait.md` §3 A3 |
| `sdk_version` | ① | 指纹 SDK `0.6.0` |

响应 `_`（`/passport/device` 200）同样是 Bangcle 信封，解密 SK 解开是 `{"check":1,"device_id":"rH…"}`。  
内层 `rH` **每次请求都换**，是响应 JSON 的 `device_id`（③），`check==1` 时不写 keychain。  
请求 JSON 里那条稳定 `device_id=rH3YUOAh…` 也是同一类 ③：`p_requestParams` 仅在 `data.system.s0|s1==1` 且 `getDeviceFingerprint` 非空时写入，空则**整键省略**（不本地造）。全包唯一写入点 `-[DLDeviceFingerRequest requestCompleteFilter]`（fileoff `0x1a28634`）从某次响应的 `data[0]._` 解开后 `saveFigerprint:` 进 `com.danlan.fingerprint`；之后只读回传。`saveFigerprint:` 本身只做 `DLKeychainWrapper` + NSKeyedArchiver，不加密。已知本机 ID × 4 条 Bangcle SK 加密对不上这条信封；`encryptDeviceID` 是另一条 SHA256 hex。

`/blued/device_token` 的 `_` 是 `BDEncrypt encryptToken:` → `BDBaseEncrypt AESBase64Encrypt:`：

```
AES-128-CBC(key=b64("hTFBGbJ1w2kD9W3S9a6QAA=="), iv, PKCS7(pt))
  → 同一套信封 0xAC7D || ct[:5] || iv || ct[5:] → Base64
```

已对拍 5/5（`0` 两轮、`apple:<apns>`、OpenUDID、IDFV）。这把 key **解不开** A3 / A2 内层 `rH`。脚本 `scripts/verify_encrypt_token.py`。

## 和数美/数盟的关系

- **风控画像主体在 `_` 的 `data.*` + `risk`**，不是数美单独 POST `fp-it.fengkongcloud.com`（那次冷启动只有 DNS）。
- 数美贡献 **`smId`**，数盟贡献 **`duId`**，塞进 `data.extra` 再一起加密上传。
- IUNI 是另一条上报，不在 `_` 里。

## 未做（不要写成已还原）

- 请求 `_` 加密路径 **已还原**；响应 `_` 外层 **已还原**（`decrypt_b64` + SK_DEC）。
- 嵌套 `device_id` / 响应内层 `rH` 已定性为 ③，不是客户端可还原的 ①。

## 复现 hook

```text
.venv\Scripts\python.exe projects\blued\scripts\capture_encrypt.py 40
```

`hooks/encrypt_underscore.js`：objc runtime 钩 `BDEncrypt` / `DLBangcleEncrypt` / `BangcleCryptoTool`（无 ObjC bridge）。
